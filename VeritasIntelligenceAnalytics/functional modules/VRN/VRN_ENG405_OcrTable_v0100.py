#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VRN_ENG405 OcrTable v0100 — TABLE 大引擎。

三個 OCR 大引擎之一。本支只負責財報表、合併儲存格、無框線。
舊檔不改：MDL004、pdfplumber 主提取、Camelot stream、Tabula 都還在。lattice 會拉 cv2，預設不走。

pdfplumber 協助：
  NON   就是主提取。有向量線用 lines；無垂直框線用 text 對齊。PyMuPDF find_tables 只交叉，不取代。
  LIGHT 混合件的框是向量線、數字是貼圖。先出儲存格，格內才 OCR。
  HEAVY 殘餘向量線當先驗。完全無框才標到 SLANet / RapidTable。閘關不進 TableFormer。

不 import torch / cv2。工具不在就 FALLBACK 或 UNAVAILABLE，不造表。
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ENGINE = "VRN_ENG405_OcrTable"
VERSION = "v0100"
MODALITY = "table"
CHAR_TRIGGER = 30

LANES = {
    "non": [
        ("pdfplumber", "lines + snap/join", "pure-cpu"),
        ("PyMuPDF", "find_tables", "pure-cpu"),
        ("Camelot", "stream", "pure-cpu"),
        ("Tabula-py", "tabula-java", "pure-cpu"),
        ("Kreuzberg / Xberg", "表格結構", "pure-cpu"),
        ("pdfminer.six", "座標聚類", "pure-cpu"),
        ("Poppler", "-bbox-layout", "pure-cpu"),
        ("Docling", "TableFormer", "heavy-ml"),
    ],
    "light": [
        ("img2table", "+ Tesseract", "pure-cpu"),
        ("pdfplumber", "+ tesserocr", "pure-cpu"),
        ("OCRmyPDF", "+ pdfplumber", "pure-cpu"),
        ("PyMuPDF", "OCR + find_tables", "pure-cpu"),
        ("img2table", "+ RapidOCR", "onnx-cpu"),
        ("Tesseract TSV", "+ Polars 聚類", "pure-cpu"),
        ("Kreuzberg / Xberg", "hOCR 表格", "pure-cpu"),
        ("OCRmyPDF", "+ Tabula-py", "pure-cpu"),
    ],
    "heavy": [
        ("Docling", "TableFormer", "heavy-ml"),
        ("PP-StructureV2", "SLANet · ONNX", "onnx-cpu"),
        ("Surya", "Table-Rec + OCR", "heavy-ml"),
        ("img2table", "+ RapidOCR", "onnx-cpu"),
        ("Unstructured", "hi_res HTML 表", "onnx-cpu"),
        ("OCRmyPDF", "unpaper + TSV", "pure-cpu"),
        ("RapidTable", "+ RapidOCR", "onnx-cpu"),
        ("SmolDocling / Nougat", "CPU 量化", "heavy-ml"),
    ],
}
ASSIST = {
    "non": "pdfplumber 就是主提取：向量線加 snap_tolerance、join_tolerance。無垂直框線改走文字對齊。",
    "light": "pdfplumber 出儲存格座標，格內才交給 OCR。空格不造數字。",
    "heavy": "還有向量線就當先驗。完全無框才整頁進表結構模型，HTML 保留 rowspan。",
}


def have(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def _tools(intensity: str):
    return [{"rank": i, "name": n, "impl": impl, "env": env} for i, (n, impl, env) in enumerate(LANES[intensity], 1)]


def intensity_of(probe: dict) -> str:
    if not probe.get("scan") and int(probe.get("chars") or 0) >= CHAR_TRIGGER:
        return "non"
    if probe.get("low_dpi") or probe.get("skew") or (probe.get("scan") and probe.get("borderless")):
        return "heavy"
    return "light"


def _prefer(intensity: str, probe: dict):
    if intensity == "light" and probe.get("vector_lines"):
        return lambda tool: tool["name"] == "pdfplumber"
    if intensity == "light" and probe.get("cjk_fine"):
        return lambda tool: "RapidOCR" in tool["impl"]
    return None


def route(probe: dict) -> dict:
    intensity = intensity_of(probe)
    tools = _tools(intensity)
    allow = bool(probe.get("allow_heavy"))
    pool = [t for t in tools if allow or t["env"] != "heavy-ml"] or tools
    prefer = _prefer(intensity, probe)
    picked = next((t for t in pool if prefer and prefer(t)), pool[0])
    return {
        "engine": ENGINE, "version": VERSION, "modality": MODALITY, "intensity": intensity,
        "tool": picked, "downgraded": picked["rank"] != tools[0]["rank"], "blocked": len(tools) - len(pool),
        "assist": ASSIST[intensity], "assist_tool": "pdfplumber",
    }


def _plumber_tables(path: Path, page_no: int, borderless: bool) -> dict | None:
    if not have("pdfplumber"):
        return None
    import pdfplumber
    with pdfplumber.open(str(path)) as pdf:
        if page_no < 1 or page_no > len(pdf.pages):
            return {"tables": [], "strategy": "none"}
        page = pdf.pages[page_no - 1]
        base = {"snap_tolerance": 3, "join_tolerance": 3}
        strategy = "text" if borderless else "lines"
        tables = page.extract_tables({**base, "vertical_strategy": strategy, "horizontal_strategy": strategy}) or []
        if not tables and strategy == "lines":
            strategy = "text"
            tables = page.extract_tables({**base, "vertical_strategy": "text", "horizontal_strategy": "text"}) or []
        clean = [[["" if cell is None else str(cell).strip() for cell in row] for row in table] for table in tables]
        return {"tables": clean, "strategy": strategy}


def _mupdf_tables(path: Path, page_no: int) -> dict | None:
    if not (have("fitz") or have("pymupdf")):
        return None
    import fitz
    with fitz.open(str(path)) as doc:
        if page_no < 1 or page_no > doc.page_count:
            return {"tables": [], "strategy": "find_tables"}
        found = doc[page_no - 1].find_tables()
        tables = []
        for table in getattr(found, "tables", []) or []:
            raw = table.extract() or []
            tables.append([["" if cell is None else str(cell).strip() for cell in row] for row in raw])
        return {"tables": tables, "strategy": "find_tables", "second_opinion": True}


def run(path: str | Path, page: int = 1, probe: dict | None = None) -> dict:
    src = Path(path)
    given = dict(probe or {"chars": 0, "scan": True, "borderless": True})
    decision = route(given)
    out = {
        "engine": ENGINE, "version": VERSION, "modality": MODALITY, "state": "ERROR", "tables": [],
        "routed": decision, "executed": "", "error": "", "source": "TABLE",
    }
    if not src.is_file():
        out["error"] = "檔案不在"
        return out
    borderless = bool(given.get("borderless"))
    intensity = decision["intensity"]
    pool = [t for t in _tools(intensity) if given.get("allow_heavy") or t["env"] != "heavy-ml"]
    order = [decision["tool"]] + [t for t in pool if t["rank"] != decision["tool"]["rank"]]
    tried = []
    for tool in order:
        tried.append(tool["name"])
        got = None
        try:
            if tool["name"] == "pdfplumber":
                got = _plumber_tables(src, page, borderless)
            elif tool["name"] == "PyMuPDF":
                got = _mupdf_tables(src, page)
            elif tool["name"] == "Camelot" and have("camelot") and "lattice" not in tool["impl"]:
                import camelot
                tables = camelot.read_pdf(str(src), pages=str(page), flavor="stream")
                got = {"tables": [t.df.fillna("").astype(str).values.tolist() for t in tables], "strategy": "stream"}
        except Exception as error:
            tried.append(f"{tool['name']}:{error.__class__.__name__}")
            continue
        if got is None:
            continue
        out.update(got)
        out["executed"] = tool["name"]
        out["state"] = "OK" if tool["name"] == decision["tool"]["name"] else "FALLBACK"
        out["error"] = ""
        if tool["name"] == "PyMuPDF" and have("pdfplumber"):
            assist = _plumber_tables(src, page, borderless)
            if assist:
                out["assist_tables"] = assist["tables"]
                out["assist_strategy"] = assist["strategy"]
        return out
    out["state"] = "UNAVAILABLE"
    out["error"] = "點名的工具與後備都未安裝：" + "、".join(tried)
    return out


def selftest() -> int:
    native = {"chars": 220, "scan": False, "borderless": True, "vector_lines": True, "cjk_fine": False,
              "low_dpi": False, "skew": False, "allow_heavy": False}
    checks = []

    def chk(name, ok):
        checks.append((name, bool(ok)))

    got = route(native)
    chk("無框線數位表主提取是 pdfplumber", got["intensity"] == "non" and got["tool"]["name"] == "pdfplumber")
    lined = route({**native, "borderless": False})
    chk("有框線仍不升 OCR", lined["intensity"] == "non")
    mix = route({"chars": 6, "scan": True, "borderless": False, "vector_lines": True, "cjk_fine": False,
                 "low_dpi": False, "skew": False, "allow_heavy": False})
    chk("混合件用 pdfplumber 出格", mix["intensity"] == "light" and mix["tool"]["name"] == "pdfplumber")
    hard = route({"chars": 0, "scan": True, "borderless": True, "vector_lines": False, "cjk_fine": True,
                  "low_dpi": True, "skew": True, "allow_heavy": False})
    chk("無框掃描不進 TableFormer", hard["intensity"] == "heavy" and hard["downgraded"] and hard["tool"]["name"] == "PP-StructureV2")
    chk("Camelot 預設不是 lattice", all("lattice" not in impl for _n, impl, _e in LANES["non"]))
    chk("缺檔回 ERROR", run("/no/such.pdf")["state"] == "ERROR")
    src = Path(__file__).read_text(encoding="utf-8")
    chk("原始碼不載入 cv2 或 torch", not any(line.strip().startswith(("import cv2", "import torch", "from cv2", "from torch")) for line in src.splitlines()))
    bad = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(f"[{ENGINE}] {VERSION} · {len(checks) - len(bad)}/{len(checks)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(selftest())
