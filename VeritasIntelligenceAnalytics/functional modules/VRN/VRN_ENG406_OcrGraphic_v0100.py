#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VRN_ENG406 OcrGraphic v0100 — GRAPHIC 大引擎。

三個 OCR 大引擎之一。本支只負責內嵌圖、向量繪圖、圖區裁切。
舊插件 ocr.image_extract 與 ocr.chart_restore 不改。抽出圖不等於取得圖中數字。
軸刻度若由插件讀到會帶上；逐點數值仍標 NEEDS_HEAVY，不捏造。

pdfplumber 協助：
  NON   images / curves / rects 核對 PyMuPDF 圖框，裁切前排除文字框。長直線視為表線，不當圖。
  LIGHT OCR 文字框扣除後，只留非文字區給 Pillow 裁，不經 cv2。
  HEAVY 版面模型的 Figure 框還要用曲線拒絕「表格線被當成圖」。閘關不進 Docling / Surya。
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ENGINE = "VRN_ENG406_OcrGraphic"
VERSION = "v0100"
MODALITY = "graphic"
CHAR_TRIGGER = 30

LANES = {
    "non": [
        ("PyMuPDF", "get_images / get_drawings", "pure-cpu"),
        ("Poppler", "pdfimages -all", "pure-cpu"),
        ("pypdfium2", "get_objects / render", "pure-cpu"),
        ("pdfplumber", "images / curves / crop", "pure-cpu"),
        ("pypdf", "page.images", "pure-cpu"),
        ("pdfminer.six", "LTFigure / LTCurve", "pure-cpu"),
        ("pikepdf", "qpdf XObject", "pure-cpu"),
        ("Kreuzberg / Xberg", "images", "pure-cpu"),
    ],
    "light": [
        ("PyMuPDF", "OCR 文字框排除後裁切", "pure-cpu"),
        ("OCRmyPDF", "--deskew + PyMuPDF", "pure-cpu"),
        ("pypdfium2", "+ Pillow", "pure-cpu"),
        ("Tesseract", "RIL_BLOCK + Pillow", "pure-cpu"),
        ("Poppler", "pdftoppm + Pillow", "pure-cpu"),
        ("Kreuzberg / Xberg", "layout 裁切", "pure-cpu"),
        ("Unstructured", "fast 區塊", "pure-cpu"),
        ("pdfplumber", "to_image + Pillow", "pure-cpu"),
    ],
    "heavy": [
        ("Docling", "Picture / Figure", "heavy-ml"),
        ("PP-StructureV2", "Figure · ONNX", "onnx-cpu"),
        ("Unstructured", "YOLOX 圖框", "onnx-cpu"),
        ("Surya", "LayoutPredictor + pdfium", "heavy-ml"),
        ("Kreuzberg / Xberg", "layout_detection", "pure-cpu"),
        ("PyMuPDF", "300dpi + Leptonica", "pure-cpu"),
        ("OCRmyPDF", "unpaper 雙頁分割", "pure-cpu"),
        ("Florence-2 / SmolDocling", "CPU", "heavy-ml"),
    ],
}
ASSIST = {
    "non": "pdfplumber 的 images、curves、rects 核對圖框。抽出圖，不讀圖中數字。",
    "light": "扣掉文字框之後，pdfplumber to_image 只留非文字區，Pillow 裁切。",
    "heavy": "Figure 框再用曲線拒絕表格線。軸刻度可記，逐點數值標 NEEDS_HEAVY。",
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
    if probe.get("low_dpi") or probe.get("skew") or (probe.get("scan") and probe.get("figures") and probe.get("multi_column")):
        return "heavy"
    return "light"


def route(probe: dict) -> dict:
    intensity = intensity_of(probe)
    tools = _tools(intensity)
    allow = bool(probe.get("allow_heavy"))
    pool = [t for t in tools if allow or t["env"] != "heavy-ml"] or tools
    picked = pool[0]
    return {
        "engine": ENGINE, "version": VERSION, "modality": MODALITY, "intensity": intensity,
        "tool": picked, "downgraded": picked["rank"] != tools[0]["rank"], "blocked": len(tools) - len(pool),
        "assist": ASSIST[intensity], "assist_tool": "pdfplumber", "needs_heavy": True,
        "needs_heavy_reason": "抽出圖不等於取得圖中逐點數據",
    }


def _axis_line(item: dict) -> bool:
    x0, y0, x1, y1 = (float(item.get(k) or 0) for k in ("x0", "top", "x1", "bottom"))
    return abs(y0 - y1) < 1.5 and abs(x1 - x0) >= 30 or abs(x0 - x1) < 1.5 and abs(y1 - y0) >= 30


def _plumber_marks(path: Path, page_no: int) -> dict | None:
    if not have("pdfplumber"):
        return None
    import pdfplumber
    with pdfplumber.open(str(path)) as pdf:
        if page_no < 1 or page_no > len(pdf.pages):
            return {"images": [], "curve_lines": 0, "rejected_rules": 0}
        page = pdf.pages[page_no - 1]
        images = []
        for image in page.images or []:
            images.append({"bbox": [image.get("x0"), image.get("top"), image.get("x1"), image.get("bottom")], "name": image.get("name")})
        rules = [c for c in (page.curves or []) + (page.edges or []) if _axis_line(c)]
        return {"images": images, "curve_lines": len(page.curves or []), "rejected_rules": len(rules)}


def _mupdf_images(path: Path, page_no: int) -> dict | None:
    if not (have("fitz") or have("pymupdf")):
        return None
    import fitz
    with fitz.open(str(path)) as doc:
        if page_no < 1 or page_no > doc.page_count:
            return {"images": [], "drawings": 0}
        page = doc[page_no - 1]
        infos = page.get_image_info() or []
        images = []
        for index, img in enumerate(page.get_images() or []):
            box = None
            if index < len(infos):
                box = [round(float(v), 1) for v in infos[index].get("bbox", (0, 0, 0, 0))]
            images.append({"xref": img[0], "bbox": box})
        if not images:
            for info in infos:
                images.append({"xref": info.get("xref"), "bbox": [round(float(v), 1) for v in info.get("bbox", (0, 0, 0, 0))]})
        drawings = page.get_drawings() or []
        return {"images": images, "drawings": len(drawings)}


def _plugin_images(path: Path, page_no: int) -> dict | None:
    plugin = Path(__file__).resolve().parent / "VRN_OCRPlugins_v0100.py"
    if not plugin.is_file():
        return None
    spec = importlib.util.spec_from_file_location("vrn_ocr_plugins_for_eng406", plugin)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    got = module.get_plugins()["ocr.image_extract"]["call"]("images", str(path), str(path.parent), {"page": page_no})
    if got.get("state") in {"UNAVAILABLE", "ERROR"}:
        return None
    return {"images": got.get("images") or [], "plugin": "ocr.image_extract"}


def run(path: str | Path, page: int = 1, probe: dict | None = None) -> dict:
    src = Path(path)
    decision = route(probe or {"chars": 0, "scan": True, "figures": True})
    out = {
        "engine": ENGINE, "version": VERSION, "modality": MODALITY, "state": "ERROR", "images": [],
        "routed": decision, "executed": "", "error": "", "needs_heavy": True,
        "needs_heavy_reason": decision["needs_heavy_reason"], "source": "GRAPHIC",
    }
    if not src.is_file():
        out["error"] = "檔案不在"
        return out
    intensity = decision["intensity"]
    pool = [t for t in _tools(intensity) if (probe or {}).get("allow_heavy") or t["env"] != "heavy-ml"]
    order = [decision["tool"]] + [t for t in pool if t["rank"] != decision["tool"]["rank"]]
    tried = []
    for tool in order:
        tried.append(tool["name"])
        got = None
        try:
            if tool["name"] == "PyMuPDF":
                got = _mupdf_images(src, page)
            elif tool["name"] == "pdfplumber":
                got = _plumber_marks(src, page)
            elif tool["name"] in {"Tesseract", "pypdf"}:
                got = _plugin_images(src, page)
        except Exception as error:
            tried.append(f"{tool['name']}:{error.__class__.__name__}")
            continue
        if got is None:
            continue
        assist = _plumber_marks(src, page) if tool["name"] != "pdfplumber" else None
        out.update(got)
        if assist:
            out["assist"] = {"rejected_rules": assist["rejected_rules"], "curve_lines": assist["curve_lines"]}
        out["executed"] = tool["name"]
        out["state"] = "OK" if tool["name"] == decision["tool"]["name"] else "FALLBACK"
        out["error"] = ""
        return out
    out["state"] = "UNAVAILABLE"
    out["error"] = "點名的工具與後備都未安裝：" + "、".join(tried)
    return out


def selftest() -> int:
    native = {"chars": 220, "scan": False, "figures": True, "multi_column": False, "low_dpi": False, "skew": False, "allow_heavy": False}
    checks = []

    def chk(name, ok):
        checks.append((name, bool(ok)))

    got = route(native)
    chk("數位圖走 PyMuPDF，不讀圖中數字", got["intensity"] == "non" and got["tool"]["name"] == "PyMuPDF" and got["needs_heavy"])
    chk("協助層是 pdfplumber", got["assist_tool"] == "pdfplumber")
    light = route({"chars": 6, "scan": True, "figures": True, "multi_column": False, "low_dpi": False, "skew": False, "allow_heavy": False})
    chk("清晰掃描圖不升重型", light["intensity"] == "light" and light["tool"]["name"] == "PyMuPDF")
    hard = route({"chars": 0, "scan": True, "figures": True, "multi_column": True, "low_dpi": True, "skew": True, "allow_heavy": False})
    chk("重型閘關時 Figure 走 ONNX 而不是 Docling", hard["intensity"] == "heavy" and hard["downgraded"] and hard["tool"]["name"] == "PP-StructureV2")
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
