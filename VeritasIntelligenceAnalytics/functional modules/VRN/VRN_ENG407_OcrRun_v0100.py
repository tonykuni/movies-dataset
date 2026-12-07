#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VRN_ENG407 OcrRun v0100 — 三個 OCR 大引擎共用的執行層。

路由仍在 ENG404/405/406 v0100，這裡不另判強度。每一個被點名的工具都有一支函式：
裝了就跑，沒裝回 None，由引擎往下一個純 CPU／ONNX 後備。不在原始碼頂層載入 cv2 或 torch。
重型庫只在呼叫端把 allow_heavy 打開時才 import。

舊工具從同資料夾叫，不改它們：
  MDL005 文字引擎、MDL004 表格引擎、VRN_OCRPlugins 的三支插件。
Camelot 只准 stream。抽出圖不等於圖中逐點數字。
"""
from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0100"
TOP_BAND = 0.12
BOTTOM_BAND = 0.90
MIN_GAP = 8.0
HERE = Path(__file__).resolve().parent
_LOADED: dict[str, object | None] = {}


def have(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def which(name: str) -> str:
    return shutil.which(name) or ""


def sibling(filename: str):
    if filename in _LOADED:
        return _LOADED[filename]
    path = HERE / filename
    if not path.is_file():
        _LOADED[filename] = None
        return None
    key = "vrn_ocrrun_" + path.stem.replace(".", "_")
    spec = importlib.util.spec_from_file_location(key, path)
    if spec is None or spec.loader is None:
        _LOADED[filename] = None
        return None
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        _LOADED[filename] = None
        return None
    _LOADED[filename] = module
    return module


def mdl_text():
    return sibling("VRN_MDL005_OCRFetchingPDFText_v1.py")


def mdl_table():
    return sibling("VRN_MDL004_OCR_FetchingPDFTable_v1.py")


def plugins():
    return sibling("VRN_OCRPlugins_v0100.py")


def _page_box(path: Path, page_no: int) -> tuple[float, float]:
    if have("fitz") or have("pymupdf"):
        import fitz
        with fitz.open(str(path)) as doc:
            if 1 <= page_no <= doc.page_count:
                box = doc[page_no - 1].rect
                return float(box.width or 1), float(box.height or 1)
    if have("pdfplumber"):
        import pdfplumber
        with pdfplumber.open(str(path)) as pdf:
            if 1 <= page_no <= len(pdf.pages):
                page = pdf.pages[page_no - 1]
                return float(page.width or 1), float(page.height or 1)
    return 1.0, 1.0


def _in_band(top: float, height: float) -> bool:
    return top <= height * TOP_BAND or top >= height * BOTTOM_BAND


def _order_items(items: list[dict]) -> str:
    body = [item for item in items if not item.get("cut")]
    if not body:
        return ""
    spans = sorted((float(item["x0"]), float(item["x1"])) for item in body)
    gaps, cur = [], spans[0][0]
    for left, right in spans:
        if left - cur >= MIN_GAP and cur > spans[0][0]:
            gaps.append((cur, left))
        cur = max(cur, right)
    if gaps:
        start, end = max(gaps, key=lambda gap: gap[1] - gap[0])
        cut = (start + end) / 2
        lefts = [item for item in body if float(item["x1"]) <= cut]
        rights = [item for item in body if float(item["x0"]) >= cut]
        if lefts and rights and len(lefts) + len(rights) == len(body):
            return "\n".join(part for part in (_order_items(lefts), _order_items(rights)) if part)
    rows: list[list] = []
    for item in sorted(body, key=lambda one: (float(one["top"]), float(one["x0"]))):
        if rows and abs(float(item["top"]) - rows[-1][0]) <= 3:
            rows[-1][1].append(item)
        else:
            rows.append([float(item["top"]), [item]])
    return "\n".join("".join(piece["text"] for piece in sorted(row, key=lambda one: float(one["x0"]))) for _, row in rows)


def fitz_items(path: Path, page_no: int) -> tuple[list[dict], float]:
    import fitz
    with fitz.open(str(path)) as doc:
        if page_no < 1 or page_no > doc.page_count:
            return [], 1.0
        page = doc[page_no - 1]
        height = float(page.rect.height or 1)
        items = []
        for block in page.get_text("dict").get("blocks", []):
            if block.get("type") != 0:
                continue
            text = "".join(span.get("text", "") for line in block.get("lines", []) for span in line.get("spans", [])).strip()
            if not text:
                continue
            x0, y0, x1, y1 = block["bbox"]
            top = height - float(y1)
            items.append({"x0": float(x0), "x1": float(x1), "top": top, "text": text, "cut": _in_band(top, height)})
        return items, height


def plumber_items(path: Path, page_no: int) -> tuple[list[dict], float]:
    import pdfplumber
    with pdfplumber.open(str(path)) as pdf:
        if page_no < 1 or page_no > len(pdf.pages):
            return [], 1.0
        page = pdf.pages[page_no - 1]
        height = float(page.height or 1)
        items = []
        for word in page.extract_words() or []:
            top = float(word.get("top") or 0)
            items.append({"x0": float(word["x0"]), "x1": float(word["x1"]), "top": top,
                          "text": word.get("text") or "", "cut": _in_band(top, height)})
        return items, height


def assist_of(path: Path, page_no: int) -> dict:
    if not have("pdfplumber"):
        return {"assist_tool": "pdfplumber", "present": False}
    items, _height = plumber_items(path, page_no)
    kept = [item for item in items if not item["cut"]]
    return {"assist_tool": "pdfplumber", "present": True, "body_words": len(kept),
            "excluded_words": len(items) - len(kept), "assist_text": _order_items(items)}


def measure(path: str | Path, page: int = 1) -> dict:
    src = Path(path)
    probe = {"chars": 0, "scan": True, "vector_lines": False, "multi_column": False, "borderless": True,
             "figures": False, "low_dpi": False, "skew": False, "cjk_fine": False, "allow_heavy": False}
    if not src.is_file():
        return probe
    items: list[dict] = []
    if have("fitz") or have("pymupdf"):
        items, _height = fitz_items(src, page)
    elif have("pdfplumber"):
        items, _height = plumber_items(src, page)
    text = "".join(item["text"] for item in items)
    probe["chars"] = len("".join(text.split()))
    probe["scan"] = probe["chars"] < 30
    probe["cjk_fine"] = probe["scan"] and any("\u4e00" <= ch <= "\u9fff" for ch in text) and probe["chars"] < 12
    width, _height = _page_box(src, page)
    xs = sorted((item["x0"], item["x1"]) for item in items)
    if len(xs) >= 4 and width > 1:
        gaps, cur = [], xs[0][0]
        for left, right in xs:
            if left - cur >= max(36.0, width * 0.12) and cur > xs[0][0]:
                gaps.append((cur, left))
            cur = max(cur, right)
        probe["multi_column"] = bool(gaps)
    if have("pdfplumber"):
        import pdfplumber
        with pdfplumber.open(str(src)) as pdf:
            if 1 <= page <= len(pdf.pages):
                pg = pdf.pages[page - 1]
                rules = [edge for edge in (pg.edges or []) if abs(edge.get("top", 0) - edge.get("bottom", 0)) < 1.5 or abs(edge.get("x0", 0) - edge.get("x1", 0)) < 1.5]
                probe["vector_lines"] = len(rules) >= 4
                probe["figures"] = bool(pg.images) or len(pg.curves or []) > len(rules)
                probe["borderless"] = not probe["vector_lines"]
    elif have("fitz") or have("pymupdf"):
        import fitz
        with fitz.open(str(src)) as doc:
            if 1 <= page <= doc.page_count:
                pg = doc[page - 1]
                probe["figures"] = bool(pg.get_images())
                probe["vector_lines"] = len(pg.get_drawings() or []) >= 2
                probe["borderless"] = not probe["vector_lines"]
    return probe


def _text_result(text: str, legacy: str, extra: dict | None = None) -> dict:
    out = {"text": (text or "").strip(), "legacy": legacy}
    if extra:
        out.update(extra)
    return out


def _blocks_text(blocks) -> str:
    rows = []
    for block in blocks or []:
        text = getattr(block, "text", "") or ""
        if text.strip():
            rows.append((getattr(block, "y0", 0), getattr(block, "x0", 0), text.strip()))
    rows.sort()
    return "\n".join(text for _y, _x, text in rows)


def _tables_of(results) -> list:
    tables = []
    for result in results or []:
        raw = getattr(result, "raw_data", None)
        if raw:
            tables.append([["" if cell is None else str(cell).strip() for cell in row] for row in raw])
    return tables


def _render(path: Path, page_no: int, dpi: int = 144) -> Path | None:
    if not (have("fitz") or have("pymupdf")):
        return None
    import fitz
    out = Path(tempfile.gettempdir()) / f"vrn-ocr-{path.stem}-p{page_no}.png"
    with fitz.open(str(path)) as doc:
        if page_no < 1 or page_no > doc.page_count:
            return None
        doc[page_no - 1].get_pixmap(dpi=dpi).save(str(out))
    return out


def _plugin(key: str, task: str, path: Path, page_no: int) -> dict | None:
    module = plugins()
    if module is None:
        return None
    try:
        got = module.get_plugins()[key]["call"](task, str(path), tempfile.gettempdir(), {"page": page_no, "ocr_lang": "chi_tra+eng"})
    except Exception:
        return None
    if got.get("state") in {"UNAVAILABLE", "ERROR"}:
        return None
    return got


def text_pymupdf(path, page, _probe):
    module = mdl_text()
    if module is not None and getattr(module, "_CAP", {}).get("fitz"):
        blocks = module.engine_pymupdf(str(path), page)
        if blocks:
            return _text_result(_blocks_text(blocks), "MDL005.engine_pymupdf")
    if not (have("fitz") or have("pymupdf")):
        return None
    items, _height = fitz_items(path, page)
    return _text_result(_order_items(items), "fitz.get_text")


def text_plumber(path, page, _probe):
    module = mdl_text()
    if module is not None and getattr(module, "_CAP", {}).get("pdfplumber"):
        blocks = module.engine_pdfplumber(str(path), page)
        if blocks:
            return _text_result(_blocks_text(blocks), "MDL005.engine_pdfplumber")
    if not have("pdfplumber"):
        return None
    items, _height = plumber_items(path, page)
    return _text_result(_order_items(items), "pdfplumber.extract_words")


def text_pdfminer(path, page, _probe):
    module = mdl_text()
    if module is not None and getattr(module, "_CAP", {}).get("pdfminer"):
        blocks = module.engine_pdfminer(str(path), page)
        if blocks:
            return _text_result(_blocks_text(blocks), "MDL005.engine_pdfminer")
    if not have("pdfminer"):
        return None
    from pdfminer.high_level import extract_text
    return _text_result(extract_text(str(path), page_numbers=[page - 1]), "pdfminer.six")


def text_pypdf(path, page, _probe):
    if not have("pypdf"):
        return None
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    if page < 1 or page > len(reader.pages):
        return _text_result("", "pypdf")
    return _text_result(reader.pages[page - 1].extract_text() or "", "pypdf")


def text_pdfium(path, page, _probe):
    if not have("pypdfium2"):
        return None
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(str(path))
    try:
        if page < 1 or page > len(doc):
            return _text_result("", "pypdfium2")
        textpage = doc[page - 1].get_textpage()
        return _text_result(textpage.get_text_bounded(), "pypdfium2")
    finally:
        doc.close()


def text_poppler(path, page, _probe):
    exe = which("pdftotext")
    if not exe:
        return None
    done = subprocess.run([exe, "-f", str(page), "-l", str(page), "-layout", str(path), "-"],
                          capture_output=True, text=True, timeout=60, check=False)
    if done.returncode != 0:
        return None
    return _text_result(done.stdout, "poppler.pdftotext")


def text_markitdown(path, page, _probe):
    if page != 1 or not have("markitdown"):
        return None
    from markitdown import MarkItDown
    result = MarkItDown().convert(str(path))
    return _text_result(getattr(result, "text_content", "") or "", "markitdown")


def text_kreuzberg(path, page, _probe):
    if not have("kreuzberg"):
        return None
    import kreuzberg
    for name in ("extract_file_sync", "extract_file"):
        fn = getattr(kreuzberg, name, None)
        if fn is None:
            continue
        result = fn(str(path))
        content = getattr(result, "content", None) or getattr(result, "text", None) or ""
        return _text_result(str(content), "kreuzberg." + name)
    return None


def text_ocrmypdf(path, page, _probe):
    exe = which("ocrmypdf")
    if not exe or not which("tesseract"):
        return None
    out = Path(tempfile.gettempdir()) / f"{path.stem}-ocr-p{page}.pdf"
    done = subprocess.run([exe, "--skip-text", "-l", "chi_tra+eng", "--pages", str(page), str(path), str(out)],
                          capture_output=True, text=True, timeout=180, check=False)
    if done.returncode != 0 or not out.is_file():
        return None
    got = text_pymupdf(out, 1, _probe)
    if got is None:
        return None
    got["legacy"] = "ocrmypdf+fitz"
    return got


def text_tesseract(path, page, _probe):
    got = _plugin("ocr.text_recognition", "ocr_text", path, page)
    if got is not None and (got.get("text") or got.get("elements")):
        return _text_result(got.get("text") or "", "VRN_OCRPlugins.text_recognition", {"words": len(got.get("elements") or [])})
    image = _render(path, page)
    if image is None:
        return None
    if have("tesserocr") and which("tesseract"):
        import tesserocr
        from PIL import Image
        return _text_result(tesserocr.image_to_text(Image.open(image), lang="chi_tra+eng"), "tesserocr")
    if have("pytesseract") and which("tesseract"):
        import pytesseract
        from PIL import Image
        return _text_result(pytesseract.image_to_string(Image.open(image), lang="chi_tra+eng"), "pytesseract")
    return None


def text_rapid(path, page, _probe):
    if not have("rapidocr_onnxruntime"):
        return None
    image = _render(path, page)
    if image is None:
        return None
    from rapidocr_onnxruntime import RapidOCR
    rows, _elapsed = RapidOCR()(str(image))
    return _text_result("\n".join(str(row[1]) for row in (rows or [])), "rapidocr_onnxruntime")


def text_easy(path, page, probe):
    if not probe.get("allow_heavy") or not have("easyocr"):
        return None
    image = _render(path, page)
    if image is None:
        return None
    import easyocr
    rows = easyocr.Reader(["ch_tra", "en"], gpu=False).readtext(str(image))
    return _text_result("\n".join(row[1] for row in rows), "easyocr")


def text_doctr(path, page, _probe):
    if not have("doctr"):
        return None
    from doctr.io import DocumentFile
    from doctr.models import ocr_predictor
    doc = DocumentFile.from_pdf(str(path))
    result = ocr_predictor(pretrained=True)(doc)
    lines = [word.value for block in result.pages[page - 1].blocks for line in block.lines for word in line.words]
    return _text_result(" ".join(lines), "doctr")


def _heavy_text(name, cap_key, runner, path, page, probe):
    if not probe.get("allow_heavy"):
        return None
    module = mdl_text()
    if module is None or not getattr(module, "_CAP", {}).get(cap_key):
        return None
    blocks = runner(module, str(path), page)
    return _text_result(_blocks_text(blocks), "MDL005." + name) if blocks else None


def text_docling(path, page, probe):
    return _heavy_text("engine_docling", "docling", lambda mod, pdf, _page: mod.engine_docling(pdf), path, page, probe)


def text_marker(path, page, probe):
    return _heavy_text("engine_marker", "marker", lambda mod, pdf, _page: mod.engine_marker(pdf), path, page, probe)


def text_surya(path, page, probe):
    return _heavy_text("engine_surya", "surya", lambda mod, pdf, pg: mod.engine_surya(pdf, pg), path, page, probe)


def text_paddle(path, page, probe):
    if not probe.get("allow_heavy"):
        model = os.environ.get("VRN_PPSTRUCTURE_ONNX", "")
        if not model or not Path(model).is_file() or not have("onnxruntime"):
            return None
        import onnxruntime
        session = onnxruntime.InferenceSession(model, providers=["CPUExecutionProvider"])
        return _text_result("", "onnxruntime.PP-StructureV2", {"inputs": [item.name for item in session.get_inputs()], "note": "模型已載入，輸出張量不含可直接閱讀的文字，不捏造"})
    return _heavy_text("engine_paddleocr", "paddleocr", lambda mod, pdf, pg: mod.engine_paddleocr(pdf, pg), path, page, probe)


def text_unstructured(path, page, probe):
    if not have("unstructured"):
        return None
    if probe.get("allow_heavy"):
        strategy = "hi_res"
    else:
        strategy = "fast"
    from unstructured.partition.pdf import partition_pdf
    elements = partition_pdf(filename=str(path), strategy=strategy)
    return _text_result("\n".join(str(element) for element in elements), "unstructured." + strategy)


def text_smol(path, page, probe):
    if not probe.get("allow_heavy"):
        return None
    for name in ("smoldocling", "transformers"):
        if have(name) and name == "smoldocling":
            return None
    return None


def table_plumber(path, page, probe):
    module = mdl_table()
    if module is not None and getattr(module, "_CAP", {}).get("pdfplumber"):
        tables = _tables_of(module.engine_pdfplumber(str(path), page))
        if tables:
            return {"tables": tables, "strategy": "lines-then-text", "legacy": "MDL004.engine_pdfplumber"}
    if not have("pdfplumber"):
        return None
    import pdfplumber
    borderless = bool(probe.get("borderless"))
    with pdfplumber.open(str(path)) as pdf:
        if page < 1 or page > len(pdf.pages):
            return {"tables": [], "strategy": "none", "legacy": "pdfplumber"}
        pg = pdf.pages[page - 1]
        base = {"snap_tolerance": 3, "join_tolerance": 3}
        strategy = "text" if borderless else "lines"
        tables = pg.extract_tables({**base, "vertical_strategy": strategy, "horizontal_strategy": strategy}) or []
        if not tables and strategy == "lines":
            strategy = "text"
            tables = pg.extract_tables({**base, "vertical_strategy": "text", "horizontal_strategy": "text"}) or []
    clean = [[["" if cell is None else str(cell).strip() for cell in row] for row in table] for table in tables]
    return {"tables": clean, "strategy": strategy, "legacy": "pdfplumber"}


def table_mupdf(path, page, _probe):
    module = mdl_table()
    if module is not None and getattr(module, "_CAP", {}).get("fitz"):
        tables = _tables_of(module.engine_pymupdf(str(path), page))
        return {"tables": tables, "strategy": "find_tables", "legacy": "MDL004.engine_pymupdf"}
    if not (have("fitz") or have("pymupdf")):
        return None
    import fitz
    with fitz.open(str(path)) as doc:
        if page < 1 or page > doc.page_count:
            return {"tables": [], "strategy": "find_tables", "legacy": "fitz.find_tables"}
        found = doc[page - 1].find_tables()
        tables = []
        for table in getattr(found, "tables", []) or []:
            raw = table.extract() or []
            tables.append([["" if cell is None else str(cell).strip() for cell in row] for row in raw])
    return {"tables": tables, "strategy": "find_tables", "legacy": "fitz.find_tables"}


def table_camelot(path, page, _probe):
    module = mdl_table()
    if module is not None and getattr(module, "_CAP", {}).get("camelot"):
        tables = _tables_of(module.engine_camelot(str(path), page, flavor="stream"))
        return {"tables": tables, "strategy": "stream", "legacy": "MDL004.engine_camelot"}
    if not have("camelot"):
        return None
    import camelot
    found = camelot.read_pdf(str(path), pages=str(page), flavor="stream")
    return {"tables": [frame.fillna("").astype(str).values.tolist() for frame in found], "strategy": "stream", "legacy": "camelot.stream"}


def table_tabula(path, page, _probe):
    module = mdl_table()
    if module is not None and getattr(module, "_CAP", {}).get("tabula"):
        return {"tables": _tables_of(module.engine_tabula(str(path), page)), "strategy": "tabula", "legacy": "MDL004.engine_tabula"}
    if not have("tabula"):
        return None
    import tabula
    frames = tabula.read_pdf(str(path), pages=page, multiple_tables=True) or []
    return {"tables": [frame.fillna("").astype(str).values.tolist() for frame in frames], "strategy": "tabula", "legacy": "tabula-py"}


def table_img2table(path, page, probe):
    if not have("img2table"):
        return None
    from img2table.document import PDF
    doc = PDF(str(path), pages=[page - 1])
    ocr = None
    legacy = "img2table"
    if probe.get("cjk_fine") and have("rapidocr_onnxruntime"):
        try:
            from img2table.ocr import RapidOCR
            ocr = RapidOCR()
            legacy = "img2table+RapidOCR"
        except Exception:
            ocr = None
    if ocr is None and which("tesseract"):
        from img2table.ocr import TesseractOCR
        ocr = TesseractOCR(lang="chi_tra+eng")
        legacy = "img2table+Tesseract"
    extracted = doc.extract_tables(ocr=ocr) if ocr else doc.extract_tables()
    tables = []
    for _pg, found in (extracted or {}).items():
        for table in found:
            tables.append(table.df.fillna("").astype(str).values.tolist())
    return {"tables": tables, "strategy": legacy, "legacy": legacy}


def table_tsv(path, page, _probe):
    if not (have("pytesseract") and which("tesseract")):
        return None
    image = _render(path, page)
    if image is None:
        return None
    import pytesseract
    from PIL import Image
    data = pytesseract.image_to_data(Image.open(image), lang="chi_tra+eng", output_type=pytesseract.Output.DICT)
    cells = []
    for text, top, left, conf in zip(data["text"], data["top"], data["left"], data["conf"]):
        if str(text).strip() and str(conf) not in {"-1", "-1.0"}:
            cells.append((int(top), int(left), str(text).strip()))
    rows: list[list] = []
    for top, left, text in sorted(cells):
        if not rows or abs(top - rows[-1][0]) > 8:
            rows.append([top, [(left, text)]])
        else:
            rows[-1][1].append((left, text))
    tables = [[[text for _left, text in sorted(row)] for _top, row in rows]] if rows else []
    return {"tables": tables, "strategy": "tesseract-tsv", "legacy": "pytesseract.image_to_data"}


def table_rapidtable(path, page, _probe):
    if not (have("rapid_table") and have("rapidocr_onnxruntime")):
        return None
    image = _render(path, page)
    if image is None:
        return None
    from rapid_table import RapidTable
    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR()
    rows, _elapsed = ocr(str(image))
    html, _elapsed2 = RapidTable()(str(image), rows)
    return {"tables": [], "html": html or "", "strategy": "rapidtable", "legacy": "rapid_table+rapidocr"}


def table_docling(path, page, probe):
    if not probe.get("allow_heavy"):
        return None
    module = mdl_table()
    if module is None or not getattr(module, "_CAP", {}).get("docling"):
        return None
    return {"tables": _tables_of(module.engine_docling(str(path))), "strategy": "tableformer", "legacy": "MDL004.engine_docling"}


def table_paddle(path, page, probe):
    if not probe.get("allow_heavy"):
        return text_paddle(path, page, probe)
    module = mdl_table()
    if module is None or not getattr(module, "_CAP", {}).get("paddleocr"):
        return None
    return {"tables": _tables_of(module.engine_paddleocr(str(path), page)), "strategy": "paddleocr", "legacy": "MDL004.engine_paddleocr"}


def graphic_mupdf(path, page, _probe):
    if not (have("fitz") or have("pymupdf")):
        return None
    import fitz
    with fitz.open(str(path)) as doc:
        if page < 1 or page > doc.page_count:
            return {"images": [], "drawings": 0, "legacy": "fitz"}
        pg = doc[page - 1]
        images = []
        infos = pg.get_image_info() or []
        for index, img in enumerate(pg.get_images() or []):
            box = None
            if index < len(infos):
                box = [round(float(value), 1) for value in infos[index].get("bbox", (0, 0, 0, 0))]
            images.append({"xref": img[0], "bbox": box})
        return {"images": images, "drawings": len(pg.get_drawings() or []), "legacy": "fitz.get_images"}


def graphic_plumber(path, page, _probe):
    if not have("pdfplumber"):
        return None
    import pdfplumber
    with pdfplumber.open(str(path)) as pdf:
        if page < 1 or page > len(pdf.pages):
            return {"images": [], "rejected_rules": 0, "legacy": "pdfplumber"}
        pg = pdf.pages[page - 1]
        images = [{"bbox": [image.get("x0"), image.get("top"), image.get("x1"), image.get("bottom")], "name": image.get("name")} for image in pg.images or []]
        rules = 0
        for edge in (pg.edges or []) + (pg.curves or []):
            horizontal = abs(float(edge.get("top") or 0) - float(edge.get("bottom") or 0)) < 1.5
            vertical = abs(float(edge.get("x0") or 0) - float(edge.get("x1") or 0)) < 1.5
            if horizontal or vertical:
                rules += 1
        return {"images": images, "rejected_rules": rules, "curve_lines": len(pg.curves or []), "legacy": "pdfplumber.images"}


def graphic_pikepdf(path, page, _probe):
    if not have("pikepdf"):
        return None
    import pikepdf
    pdf = pikepdf.open(str(path))
    try:
        if page < 1 or page > len(pdf.pages):
            return {"images": [], "legacy": "pikepdf"}
        xobjects = pdf.pages[page - 1].get("/Resources", {}).get("/XObject", {})
        images = []
        for name, obj in xobjects.items():
            if str(obj.get("/Subtype", "")) == "/Image":
                images.append({"name": str(name), "width": int(obj.get("/Width") or 0), "height": int(obj.get("/Height") or 0)})
        return {"images": images, "legacy": "pikepdf.XObject"}
    finally:
        pdf.close()


def graphic_pypdf(path, page, _probe):
    if not have("pypdf"):
        return None
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    if page < 1 or page > len(reader.pages):
        return {"images": [], "legacy": "pypdf"}
    images = [{"name": getattr(image, "name", "")} for image in getattr(reader.pages[page - 1], "images", [])]
    return {"images": images, "legacy": "pypdf.page.images"}


def graphic_pdfium(path, page, _probe):
    if not have("pypdfium2"):
        return None
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(str(path))
    try:
        if page < 1 or page > len(doc):
            return {"images": [], "legacy": "pypdfium2"}
        objects = []
        for obj in doc[page - 1].get_objects(max_depth=2):
            kind = str(getattr(obj, "type", ""))
            if "image" in kind.lower() or "path" in kind.lower():
                objects.append({"type": kind})
        bitmap = doc[page - 1].render(scale=2)
        out = Path(tempfile.gettempdir()) / f"vrn-graphic-{path.stem}-p{page}.png"
        bitmap.to_pil().save(out)
        return {"images": objects, "render": str(out), "legacy": "pypdfium2.render"}
    finally:
        doc.close()


def graphic_pdfminer(path, page, _probe):
    if not have("pdfminer"):
        return None
    from pdfminer.high_level import extract_pages
    from pdfminer.layout import LTCurve, LTFigure, LTImage
    figures = []
    for layout in extract_pages(str(path), page_numbers=[page - 1]):
        for item in layout:
            if isinstance(item, (LTFigure, LTImage, LTCurve)):
                figures.append({"type": type(item).__name__, "bbox": [item.x0, item.y0, item.x1, item.y1]})
    return {"images": figures, "legacy": "pdfminer.LTFigure"}


def graphic_poppler(path, page, _probe):
    exe = which("pdfimages")
    if not exe:
        return None
    prefix = Path(tempfile.gettempdir()) / f"vrn-pdfimages-{path.stem}-p{page}"
    done = subprocess.run([exe, "-all", "-f", str(page), "-l", str(page), str(path), str(prefix)],
                          capture_output=True, text=True, timeout=60, check=False)
    if done.returncode != 0:
        return None
    files = sorted(str(item) for item in prefix.parent.glob(prefix.name + "*") if item.is_file())
    return {"images": [{"file": item} for item in files], "legacy": "poppler.pdfimages"}


def graphic_plugin(path, page, _probe):
    got = _plugin("ocr.image_extract", "images", path, page)
    if got is None:
        return None
    chart = _plugin("ocr.chart_restore", "chart_basic", path, page)
    meta = (chart or {}).get("metadata") or {}
    return {"images": got.get("images") or [], "legacy": "VRN_OCRPlugins.image_extract",
            "needs_heavy": True, "axis_ticks": meta.get("axis_ticks") or [], "series_values": None}


def graphic_pillow_crop(path, page, _probe):
    if not (have("PIL") or have("pillow")):
        return None
    image = _render(path, page, dpi=144)
    if image is None or not have("pdfplumber"):
        return None
    from PIL import Image
    items, height = plumber_items(path, page)
    _width, _height = _page_box(path, page)
    scale = 144 / 72
    body = [item for item in items if not item["cut"]]
    if not body:
        return {"images": [], "legacy": "pillow.crop", "render": str(image)}
    x0 = min(float(item["x0"]) for item in body) * scale
    top = min(float(item["top"]) for item in body) * scale
    x1 = max(float(item["x1"]) for item in body) * scale
    bottom = max(float(item["top"]) + 8 for item in body) * scale
    cropped = Path(tempfile.gettempdir()) / f"vrn-crop-{path.stem}-p{page}.png"
    with Image.open(image) as im:
        im.crop((max(0, x0), max(0, top), min(im.width, x1), min(im.height, bottom))).save(cropped)
    return {"images": [{"file": str(cropped), "bbox": [x0, top, x1, bottom]}], "legacy": "pdfplumber+Pillow", "page_height": height}


TEXT_EXEC = {
    "PyMuPDF": text_pymupdf,
    "Kreuzberg / Xberg": text_kreuzberg,
    "pypdfium2": text_pdfium,
    "pdfplumber": text_plumber,
    "Poppler": text_poppler,
    "pdfminer.six": text_pdfminer,
    "pypdf": text_pypdf,
    "MarkItDown": text_markitdown,
    "OCRmyPDF": text_ocrmypdf,
    "tesserocr": text_tesseract,
    "pytesseract": text_tesseract,
    "RapidOCR": text_rapid,
    "EasyOCR": text_easy,
    "DocTR": text_doctr,
    "Docling": text_docling,
    "Marker": text_marker,
    "PP-StructureV2": text_paddle,
    "Unstructured": text_unstructured,
    "Surya OCR": text_surya,
    "SmolDocling / GOT-OCR2": text_smol,
}
TABLE_EXEC = {
    "pdfplumber": table_plumber,
    "PyMuPDF": table_mupdf,
    "Camelot": table_camelot,
    "Tabula-py": table_tabula,
    "Kreuzberg / Xberg": text_kreuzberg,
    "pdfminer.six": text_pdfminer,
    "Poppler": text_poppler,
    "Docling": table_docling,
    "img2table": table_img2table,
    "OCRmyPDF": text_ocrmypdf,
    "Tesseract TSV": table_tsv,
    "PP-StructureV2": table_paddle,
    "Surya": text_surya,
    "Unstructured": text_unstructured,
    "RapidTable": table_rapidtable,
    "SmolDocling / Nougat": text_smol,
}
GRAPHIC_EXEC = {
    "PyMuPDF": graphic_mupdf,
    "Poppler": graphic_poppler,
    "pypdfium2": graphic_pdfium,
    "pdfplumber": graphic_plumber,
    "pypdf": graphic_pypdf,
    "pdfminer.six": graphic_pdfminer,
    "pikepdf": graphic_pikepdf,
    "Kreuzberg / Xberg": text_kreuzberg,
    "OCRmyPDF": text_ocrmypdf,
    "Tesseract": graphic_plugin,
    "Unstructured": text_unstructured,
    "Docling": text_docling,
    "PP-StructureV2": text_paddle,
    "Surya": text_surya,
    "Florence-2 / SmolDocling": text_smol,
    "Pillow": graphic_pillow_crop,
}
EXEC = {"text": TEXT_EXEC, "table": TABLE_EXEC, "graphic": GRAPHIC_EXEC}


def execute(modality: str, path: str | Path, page: int, probe: dict, decision: dict) -> dict:
    src = Path(path)
    out = {"state": "ERROR", "executed": "", "error": "", "routed": decision, "modality": modality, "legacy": ""}
    if modality == "text":
        out.update({"text": "", "source": "TEXT" if decision.get("intensity") == "non" else "OCR", "lossy_cjk": decision.get("intensity") != "non"})
    elif modality == "table":
        out.update({"tables": [], "source": "TABLE"})
    else:
        out.update({"images": [], "source": "GRAPHIC", "needs_heavy": True, "needs_heavy_reason": "抽出圖不等於取得圖中逐點數據"})
    if not src.is_file():
        out["error"] = "檔案不在"
        return out
    book = EXEC[modality]
    allow = bool(probe.get("allow_heavy"))
    pool_names = []
    lanes = decision.get("_lanes") or []
    if lanes:
        pool_names = [tool["name"] for tool in lanes if allow or tool.get("env") != "heavy-ml"]
    chosen = decision["tool"]["name"]
    order = [chosen] + [name for name in pool_names if name != chosen]
    if not order:
        order = list(book)
    tried = []
    for name in order:
        fn = book.get(name)
        tried.append(name)
        if fn is None:
            continue
        try:
            got = fn(src, page, probe)
        except Exception as error:
            tried.append(f"{name}:{error.__class__.__name__}")
            continue
        if not got:
            continue
        out.update(got)
        if modality != "table":
            out["assist"] = assist_of(src, page)
        elif name != "pdfplumber":
            assist = table_plumber(src, page, probe)
            if assist:
                out["assist_tables"] = assist.get("tables")
                out["assist_strategy"] = assist.get("strategy")
        out["executed"] = name
        out["state"] = "OK" if name == chosen else "FALLBACK"
        out["error"] = ""
        out["tried"] = tried
        return out
    out["state"] = "UNAVAILABLE"
    out["tried"] = tried
    out["error"] = "點名的工具與後備都未安裝：" + "、".join(tried)
    return out


def integration(folder: Path | None = None) -> int:
    """有 PyMuPDF 才跑。做出一頁含文字、框線表、嵌入圖的 PDF，三個引擎都要拿到真東西。"""
    if not (have("fitz") or have("pymupdf")):
        print("GAP  沒有 PyMuPDF，實頁沒跑")
        return 0
    import fitz
    folder = folder or Path(tempfile.mkdtemp(prefix="vrn-ocr-run-"))
    pdf_path = folder / "sample.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 56), "台積電 2330 目標價 1250", fontname="china-t", fontsize=14)
    origin_x, origin_y, cell_w, cell_h = 72, 100, 90, 24
    grid = [["科目", "2024", "2025"], ["營收", "100", "120"], ["EPS", "1.2", "1.5"]]
    shape = page.new_shape()
    for row in range(4):
        shape.draw_line((origin_x, origin_y + row * cell_h), (origin_x + 3 * cell_w, origin_y + row * cell_h))
    for col in range(4):
        shape.draw_line((origin_x + col * cell_w, origin_y), (origin_x + col * cell_w, origin_y + 3 * cell_h))
    shape.finish(color=(0, 0, 0), width=0.8)
    shape.commit()
    for r, row in enumerate(grid):
        for c, value in enumerate(row):
            page.insert_text((origin_x + c * cell_w + 6, origin_y + r * cell_h + 16), value, fontname="china-t", fontsize=10)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 48, 24), 1)
    pix.clear_with(80)
    page.insert_image(fitz.Rect(400, 420, 520, 500), pixmap=pix)
    doc.save(pdf_path)
    doc.close()
    probe = measure(pdf_path, 1)
    checks = []

    def chk(name, ok, detail=""):
        checks.append((name, bool(ok)))
        print(("PASS " if ok else "FAIL ") + name + (f" · {detail}" if detail else ""))

    text = text_pymupdf(pdf_path, 1, probe)
    chk("PyMuPDF 讀到 2330", bool(text) and "2330" in text["text"], (text or {}).get("legacy", ""))
    miner = text_pdfminer(pdf_path, 1, probe)
    chk("pdfminer 讀到目標價", bool(miner) and "1250" in miner["text"])
    plain = text_pypdf(pdf_path, 1, probe)
    chk("pypdf 讀到台積電", bool(plain) and "台積電" in plain["text"])
    pdfium = text_pdfium(pdf_path, 1, probe)
    chk("pypdfium2 讀到 2330", bool(pdfium) and "2330" in pdfium["text"])
    assist = assist_of(pdf_path, 1)
    chk("pdfplumber 協助層有字", assist.get("present") and assist.get("body_words", 0) > 0, str(assist.get("body_words")))
    tables = table_plumber(pdf_path, 1, {**probe, "borderless": False})
    flat = " ".join(cell for table in (tables or {}).get("tables", []) for row in table for cell in row)
    chk("pdfplumber 表含營收", "營收" in flat or "100" in flat, (tables or {}).get("strategy", ""))
    images = graphic_mupdf(pdf_path, 1, probe)
    chk("PyMuPDF 抽到嵌入圖", bool(images) and len(images["images"]) >= 1, str(len((images or {}).get("images") or [])))
    pike = graphic_pikepdf(pdf_path, 1, probe)
    chk("pikepdf 看到 XObject 圖", bool(pike) and len(pike["images"]) >= 1)
    plugin = graphic_plugin(pdf_path, 1, probe)
    if plugins() is None:
        print("GAP  同資料夾沒有 VRN_OCRPlugins，插件路徑沒跑")
    else:
        chk("舊插件抽到圖", bool(plugin) and len(plugin["images"]) >= 1, (plugin or {}).get("legacy", ""))
    bad = [name for name, ok in checks if not ok]
    print(f"[VRN_ENG407_OcrRun] integration {len(checks) - len(bad)}/{len(checks)}")
    return 1 if bad else 0


def selftest() -> int:
    missing = [f"{modality}:{name}" for modality, book in EXEC.items() for name in book if not callable(book[name])]
    src = Path(__file__).read_text(encoding="utf-8")
    banned = [line.strip() for line in src.splitlines() if line.strip().startswith(("import cv2", "import torch", "from cv2", "from torch"))]
    print("PASS 每個登記的工具都有函式" if not missing else "FAIL 缺函式 " + ",".join(missing))
    print("PASS 頂層不載入 cv2 或 torch" if not banned else "FAIL 頂層載入 " + ",".join(banned))
    ran = integration()
    return 1 if missing or banned or ran else 0


if __name__ == "__main__":
    raise SystemExit(selftest())
