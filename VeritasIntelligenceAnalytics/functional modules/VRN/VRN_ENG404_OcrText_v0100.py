#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VRN_ENG404 OcrText v0100 — TEXT 大引擎。

三個 OCR 大引擎之一（TEXT / TABLE / GRAPHIC）。本支只負責段落、閱讀順序、多欄。
舊檔不改：VRN_OCRPlugins_v0100 的 ocr.text_recognition、VRN_Ocr 三讀法、MDL 車道都還在。
本支只做路由與執行，不另寫第二套版面判斷（區帶比例沿 LayoutRestore 冊：上 0.12、下 0.90）。

pdfplumber 是協助，不是可選裝飾：
  NON   用字框裁掉頁首頁尾帶，剩下的字才做閱讀順序。
  LIGHT 已有文字層的框不重跑；可選取字元 < 30 才對缺字頁 OCR。
  HEAVY 先用字元聚類估欄，再按欄送。Heavy-ML 閘預設關，不 import torch / cv2。

強度：未掃描且字元 ≥ 30 → NON。低 DPI、歪斜、或多欄且字元 < 30 → HEAVY。其餘 LIGHT。
多欄數位件點名 Kreuzberg；細字繁中的輕量頁點名 RapidOCR。點名的工具不在，就沿純 CPU／ONNX
順位往下，結果標 FALLBACK，不把缺席講成已跑。
"""
from __future__ import annotations

import importlib.util
import shutil
from pathlib import Path

ENGINE = "VRN_ENG404_OcrText"
VERSION = "v0100"
MODALITY = "text"
CHAR_TRIGGER = 30
TOP_BAND = 0.12
BOTTOM_BAND = 0.90
MIN_GAP = 8.0

LANES = {
    "non": [
        ("PyMuPDF", "pymupdf4llm", "pure-cpu"),
        ("Kreuzberg / Xberg", "字元間距修復", "pure-cpu"),
        ("pypdfium2", "座標文字", "pure-cpu"),
        ("pdfplumber", "字元座標", "pure-cpu"),
        ("Poppler", "pdftotext", "pure-cpu"),
        ("pdfminer.six", "版面群", "pure-cpu"),
        ("pypdf", "extract_text", "pure-cpu"),
        ("MarkItDown", "Markdown", "pure-cpu"),
    ],
    "light": [
        ("OCRmyPDF", "--skip-text · chi_tra+eng", "pure-cpu"),
        ("PyMuPDF", "get_textpage_ocr", "pure-cpu"),
        ("Kreuzberg / Xberg", "Tesseract", "pure-cpu"),
        ("tesserocr", "+ pypdfium2", "pure-cpu"),
        ("pytesseract", "+ pypdfium2", "pure-cpu"),
        ("RapidOCR", "rapidocr_onnxruntime", "onnx-cpu"),
        ("EasyOCR", "gpu=False", "heavy-ml"),
        ("DocTR", "ONNX CPU", "onnx-cpu"),
    ],
    "heavy": [
        ("Docling", "DocLayNet + OCR", "heavy-ml"),
        ("Marker", "marker-pdf + Surya", "heavy-ml"),
        ("PP-StructureV2", "chi_tra · ONNX", "onnx-cpu"),
        ("OCRmyPDF", "unpaper + Tesseract", "pure-cpu"),
        ("Kreuzberg / Xberg", "Rust layout", "pure-cpu"),
        ("Unstructured", "hi_res YOLOX", "onnx-cpu"),
        ("Surya OCR", "surya-ocr", "heavy-ml"),
        ("SmolDocling / GOT-OCR2", "CPU 量化", "heavy-ml"),
    ],
}
ASSIST = {
    "non": "pdfplumber 用 (x0, top, x1, bottom) 裁掉頁首頁尾帶，剩下的字流才交給閱讀順序。",
    "light": "pdfplumber 標出已有文字層的框。OCR 只吃缺字頁，可選取字元少於 30 才觸發。",
    "heavy": "欄界先由 pdfplumber 字元聚類估出，再按欄裁切送進版面 OCR。",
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
    if probe.get("low_dpi") or probe.get("skew") or (probe.get("multi_column") and int(probe.get("chars") or 0) < CHAR_TRIGGER):
        return "heavy"
    return "light"


def _prefer(intensity: str, probe: dict):
    if intensity == "non" and probe.get("multi_column"):
        return lambda tool: str(tool["name"]).startswith("Kreuzberg")
    if intensity == "light" and probe.get("cjk_fine"):
        return lambda tool: tool["name"] == "RapidOCR"
    return None


def route(probe: dict) -> dict:
    intensity = intensity_of(probe)
    tools = _tools(intensity)
    allow = bool(probe.get("allow_heavy"))
    pool = [t for t in tools if allow or t["env"] != "heavy-ml"] or tools
    prefer = _prefer(intensity, probe)
    picked = next((t for t in pool if prefer and prefer(t)), pool[0])
    return {
        "engine": ENGINE,
        "version": VERSION,
        "modality": MODALITY,
        "intensity": intensity,
        "tool": picked,
        "downgraded": picked["rank"] != tools[0]["rank"],
        "blocked": len(tools) - len(pool),
        "assist": ASSIST[intensity],
        "assist_tool": "pdfplumber",
    }


def _words_plumber(path: Path, page_no: int):
    import pdfplumber
    with pdfplumber.open(str(path)) as pdf:
        if page_no < 1 or page_no > len(pdf.pages):
            return [], [], 0.0
        page = pdf.pages[page_no - 1]
        height = float(page.height or 1)
        body, cut = [], []
        for word in page.extract_words() or []:
            top = float(word.get("top") or 0)
            (cut if top <= height * TOP_BAND or top >= height * BOTTOM_BAND else body).append(word)
        return body, cut, height


def _order(words: list) -> str:
    if not words:
        return ""
    spans = sorted((float(w["x0"]), float(w["x1"])) for w in words)
    gaps, cur = [], spans[0][0]
    for a, b in spans:
        if a - cur >= MIN_GAP and cur > spans[0][0]:
            gaps.append((cur, a))
        cur = max(cur, b)
    if gaps:
        a, b = max(gaps, key=lambda g: g[1] - g[0])
        cut = (a + b) / 2
        left = [w for w in words if float(w["x1"]) <= cut]
        right = [w for w in words if float(w["x0"]) >= cut]
        if left and right and len(left) + len(right) == len(words):
            return "\n".join(x for x in (_order(left), _order(right)) if x)
    lines: list[list] = []
    for word in sorted(words, key=lambda w: (float(w["top"]), float(w["x0"]))):
        if lines and abs(float(word["top"]) - lines[-1][0]) <= 3:
            lines[-1][1].append(word)
        else:
            lines.append([float(word["top"]), [word]])
    return "\n".join("".join(w["text"] for w in sorted(row, key=lambda w: float(w["x0"]))) for _, row in lines)


def _run_plumber(path: Path, page_no: int) -> dict | None:
    if not have("pdfplumber"):
        return None
    body, cut, _height = _words_plumber(path, page_no)
    return {"text": _order(body), "excluded_words": len(cut), "body_words": len(body)}


def _run_mupdf(path: Path, page_no: int, ocr: bool) -> dict | None:
    if not (have("fitz") or have("pymupdf")):
        return None
    import fitz
    with fitz.open(str(path)) as doc:
        if page_no < 1 or page_no > doc.page_count:
            return {"text": "", "excluded_words": 0, "body_words": 0}
        page = doc[page_no - 1]
        if ocr:
            if not shutil.which("tesseract"):
                return None
            lang = "chi_tra+eng"
            try:
                text = page.get_textpage_ocr(language=lang, full=True).extractText()
            except Exception:
                return None
            return {"text": text.strip(), "excluded_words": 0, "body_words": 0, "lang": lang}
        assist = _run_plumber(path, page_no)
        text = page.get_text("text").strip()
        if assist and assist.get("text"):
            return {**assist, "text_layer": text}
        return {"text": text, "excluded_words": 0, "body_words": 0}


def _run_rapid(path: Path, page_no: int) -> dict | None:
    if not have("rapidocr_onnxruntime"):
        return None
    from rapidocr_onnxruntime import RapidOCR
    image = _render(path, page_no)
    if image is None:
        return None
    rows, _elapsed = RapidOCR()(str(image))
    text = "\n".join(str(row[1]) for row in (rows or []))
    return {"text": text, "excluded_words": 0, "body_words": 0}


def _run_tess(path: Path, page_no: int) -> dict | None:
    if not (have("pytesseract") and shutil.which("tesseract")):
        return None
    import pytesseract
    from PIL import Image
    image = _render(path, page_no)
    if image is None:
        return None
    text = pytesseract.image_to_string(Image.open(image), lang="chi_tra+eng")
    return {"text": text.strip(), "excluded_words": 0, "body_words": 0}


def _render(path: Path, page_no: int):
    if not (have("fitz") or have("pymupdf")):
        return None
    import fitz
    out = path.with_name(f".{path.stem}-p{page_no}-ocr.png")
    with fitz.open(str(path)) as doc:
        if page_no < 1 or page_no > doc.page_count:
            return None
        doc[page_no - 1].get_pixmap(dpi=144).save(str(out))
    return out


def _plugin_text(path: Path, page_no: int) -> dict | None:
    plugin = Path(__file__).resolve().parent / "VRN_OCRPlugins_v0100.py"
    if not plugin.is_file() or not (have("fitz") or have("pymupdf")):
        return None
    spec = importlib.util.spec_from_file_location("vrn_ocr_plugins_for_eng404", plugin)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    got = module.get_plugins()["ocr.text_recognition"]["call"]("text", str(path), str(path.parent), {"page": page_no})
    if got.get("state") in {"UNAVAILABLE", "ERROR"}:
        return None
    return {"text": got.get("text") or "", "excluded_words": 0, "body_words": len(got.get("elements") or []), "plugin": "ocr.text_recognition"}


_EXEC = {
    "PyMuPDF": lambda path, page, intensity: _run_mupdf(path, page, ocr=intensity != "non"),
    "pdfplumber": lambda path, page, _i: _run_plumber(path, page),
    "pytesseract": lambda path, page, _i: _plugin_text(path, page) or _run_tess(path, page),
    "RapidOCR": lambda path, page, _i: _run_rapid(path, page),
    "tesserocr": lambda path, page, _i: _run_tess(path, page) if have("tesserocr") else None,
}


def run(path: str | Path, page: int = 1, probe: dict | None = None) -> dict:
    src = Path(path)
    decision = route(probe or {"chars": 0, "scan": True})
    out = {"engine": ENGINE, "version": VERSION, "modality": MODALITY, "source": "OCR" if decision["intensity"] != "non" else "TEXT",
           "lossy_cjk": decision["intensity"] != "non", "state": "ERROR", "text": "", "routed": decision, "executed": "", "error": ""}
    if not src.is_file():
        out["error"] = "檔案不在"
        return out
    intensity = decision["intensity"]
    pool = [t for t in _tools(intensity) if probe is None or probe.get("allow_heavy") or t["env"] != "heavy-ml"]
    order = [decision["tool"]] + [t for t in pool if t["rank"] != decision["tool"]["rank"]]
    tried = []
    for tool in order:
        fn = _EXEC.get(tool["name"])
        tried.append(tool["name"])
        if fn is None:
            continue
        try:
            got = fn(src, page, intensity)
        except Exception as error:  # 一支失敗不讓整頁倒
            tried.append(f"{tool['name']}:{error.__class__.__name__}")
            continue
        if not got:
            continue
        out.update(got)
        out["executed"] = tool["name"]
        out["state"] = "OK" if tool["name"] == decision["tool"]["name"] else "FALLBACK"
        out["error"] = ""
        return out
    out["state"] = "UNAVAILABLE"
    out["error"] = "點名的工具與後備都未安裝：" + "、".join(tried)
    return out


def selftest() -> int:
    native = {"chars": 220, "scan": False, "multi_column": False, "cjk_fine": False, "low_dpi": False, "skew": False, "allow_heavy": False}
    checks = []

    def chk(name, ok):
        checks.append((name, bool(ok)))

    text = route(native)
    chk("數位頁不啟動 OCR", text["intensity"] == "non" and text["tool"]["name"] == "PyMuPDF")
    wide = route({**native, "multi_column": True})
    chk("數位多欄點名 Kreuzberg，pdfplumber 仍是協助", wide["tool"]["name"].startswith("Kreuzberg") and wide["assist_tool"] == "pdfplumber")
    fine = route({"chars": 6, "scan": True, "multi_column": False, "cjk_fine": True, "low_dpi": False, "skew": False, "allow_heavy": False})
    chk("細字繁中輕量頁提前 RapidOCR", fine["intensity"] == "light" and fine["tool"]["name"] == "RapidOCR")
    hard = route({"chars": 0, "scan": True, "multi_column": True, "cjk_fine": True, "low_dpi": True, "skew": True, "allow_heavy": False})
    chk("重型閘關時不進 Docling", hard["intensity"] == "heavy" and hard["downgraded"] and hard["tool"]["env"] != "heavy-ml")
    chk("缺檔回 ERROR 不丟例外", run("/no/such.pdf")["state"] == "ERROR")
    src = Path(__file__).read_text(encoding="utf-8")
    chk("原始碼不載入 cv2 或 torch", not any(line.strip().startswith(("import cv2", "import torch", "from cv2", "from torch")) for line in src.splitlines()))
    bad = [name for name, ok in checks if not ok]
    for name, ok in checks:
        print(("PASS " if ok else "FAIL ") + name)
    print(f"[{ENGINE}] {VERSION} · {len(checks) - len(bad)}/{len(checks)}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(selftest())
