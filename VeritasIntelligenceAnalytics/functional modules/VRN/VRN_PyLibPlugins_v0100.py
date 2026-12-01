#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_PyLibPlugins v0100 — 擷取函式庫「一庫一插件」:每支函式庫都能單獨叫、也能兩兩互核(VRN-REQ033)

全景(2026-12-01 容器 · VCGC 省 Token 工具 read / slice + 語法樹匯入掃描 VRN 87 支現役尾版):VRN 已經在用的擷取函式庫,
大多只活在某一支引擎的車道裡(ENG058 表格 9 道 · ENG060 文字 10 道 · SUP_MDL747 OCR 9 支轉接器 · ENG398 兩條隔離車道),
插件名冊(VIA_LayoutPlugins_Registry v0102)只收了 17 支 CLI / 基礎 OCR 插件、全是 SINGLE;外掛中樞(ENG397)的外部積木
13 支裡只有 3 支(pdfplumber · Camelot · Tabula)真的接得上,其餘只偵測。→ 函式庫不能「單獨叫」,也沒有「任兩支互核」的入口。

本檔照 VRN_LibPlugins / VRN_NewPlugins 的插件契約(call(task, pdf, work, config=None, run_cli=None) -> dict · 同一份結果表 ·
錯誤隔離 · 缺依賴誠實 UNAVAILABLE · 擷取完成只標 EXTRACTED_UNVERIFIED 黃燈交宿主驗),一庫一插件,**不重寫擷取**:
  py.*     Python 函式庫:轉接到既有車道 —— 表格 = VRN_ENG058_TableOmni 尾版的 _lane_<庫>;文字 = VRN_ENG060_TextOmni 尾版的 _t_<庫>;
           只有 pdfplumber / pdfminer / pypdf / pypdfium2 的「全文」各一行官方 API(兩支引擎沒有現成文字道)。
  lane.*   OCR 轉接器:自動照 SUP_MDL747_OcrLaneRunner 尾版的 ADAPTER_REQ 一支一插件(那張表加一支,這裡就多一支),
           走同一個 run(pdf, [名], [])(GLE 編排器 · 隔離境照舊)。
  praddle.* RapidOCR / PaddleOCR 兩條隔離車道:VRN_ENG398_PraddleExtractor run_pdf(ocr="force", lane_map 只留那一條)。
  seat.*   沒有 Python 轉接的重型工具(Marker · MinerU · Surya · Nougat · YOLO · TATR):座位制(同 LibPlugins 的 lopdf / iText),
           經宿主注入的有界 runner 跑本機 CLI / 自備接頭,沒有就誠實 UNAVAILABLE,不假造。
網路與模型:本檔不出網、不裝件、不設同意閘;要下載模型的車道(Docling · PP-Structure · img2table 的 EasyOCR)沿用 ENG058 的
「模型已快取或同意閘已開」判準,Unstructured 補同一道判準;Tika 只收本機 tika-server jar(不讓 tika-python 自己下載)。
用法:python <本檔> --selftest | list(插件清單)· 呼叫由宿主(VRN_ENG397_PluginHub 尾版 single / dual)做。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0100] SuperAccel 加速器橋(批102 全樹導入令;graceful 零行為變更) =====
try:
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_p = _sa_Path(__file__).resolve()
    while _sa_p.parent != _sa_p:
        if (_sa_p / "supportive modules" / "VIA_SuperAccel_Module.py").exists():
            _sa_sys.path.insert(0, str(_sa_p / "supportive modules"))
            break
        _sa_p = _sa_p.parent
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import ast
import copy
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
from functools import wraps
from pathlib import Path

VERSION = "0.1.0"
UPDATED_AT = "2026-12-01T00:00:00+00:00"
TAG = "VRN_PyLibPlugins v0100"
HERE = Path(__file__).resolve().parent
VIA = HERE.parent.parent
DEFAULT_CONFIG = {"binary_paths": {}, "timeout_seconds": 600, "pages": None, "max_output_bytes": 32 * 1024 * 1024}
PLUGINS: dict = {}
_MODS: dict = {}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


def tail(folder: Path, stem: str):
    """家族尾版(glob 取版號最大;尾版律)· 載入一次快取;缺 = None。"""
    key = str(folder / stem)
    if key not in _MODS:
        hits = [p for p in folder.glob(stem + "_v*.py") if _vnum(p) >= 0]
        mod = None
        if hits:
            p = max(hits, key=_vnum)
            spec = importlib.util.spec_from_file_location("pylib_" + p.stem, p)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
        _MODS[key] = mod
    return _MODS[key]


def table_engine():
    return tail(HERE, "VRN_ENG058_TableOmni")


def text_engine():
    return tail(HERE, "VRN_ENG060_TextOmni")


def ocr_runner():
    return tail(VIA / "supportive modules" / "70_VRN_Rules", "SUP_MDL747_OcrLaneRunner")


def praddle():
    return tail(VIA / "VTK" / "praddle", "VRN_ENG398_PraddleExtractor")


def def_result(key: str, task: str, ocr_used: bool = False) -> dict:
    """統一結果表(同 LibPlugins);成功呼叫 ≠ 完整擷取驗證(黃燈交宿主驗)。"""
    return {"plugin_id": key, "central_id": None, "tool": key.split(".", 1)[-1], "version": VERSION, "task": task,
            "state": "EXTRACTED_UNVERIFIED", "light": "YELLOW", "text": "", "elements": [], "tables": [], "images": [],
            "metadata": {}, "artifacts": [], "warnings": [], "ocr_used": ocr_used}


class Unavailable(RuntimeError):
    """本機缺件 / 缺模型 / 閘關著:誠實 UNAVAILABLE(不是壞)。"""


def plugin(key, method, tier, categories, tasks, libs, description, cli=False, input_kind=("pdf",)):
    """註冊一支插件;錯誤隔離同 VRN_NewPlugins 契約;執行順序與雙引擎搭配交宿主決定。"""
    def decorate(function):
        @wraps(function)
        def guarded(task, pdf, work, config=None, run_cli=None):
            row = def_result(key, task, method != "NON_OCR")
            try:
                if task not in tasks:
                    raise ValueError(f"Unsupported task: {task}; allowed: {tasks}")
                merged = copy.deepcopy(DEFAULT_CONFIG)
                merged.update(copy.deepcopy(config or {}))
                pdf = Path(pdf).expanduser().resolve(strict=True)
                if not pdf.is_file():
                    raise ValueError("input path must be a file")
                root = Path(work).expanduser().resolve()
                root.mkdir(parents=True, exist_ok=True)
                wd = Path(tempfile.mkdtemp(prefix=key.replace(".", "_") + "-", dir=root))
                if cli and run_cli is None:
                    raise ValueError("Inject the host bounded CLI runner; no implicit subprocess")
                out = function(task, pdf, wd, merged, run_cli)
                row.update(out or {})
                row["work_dir"], row["source"] = str(wd), str(pdf)
                if not (row["text"] or row["tables"] or row["elements"] or row["metadata"]):
                    row.update(state="EMPTY", light="YELLOW")
            except (ImportError, FileNotFoundError, Unavailable) as exc:
                row.update(state="UNAVAILABLE", light="YELLOW", error=f"{type(exc).__name__}: {str(exc)[:300]}")
            except Exception as exc:  # noqa: BLE001  錯誤隔離:一支插件壞不拖垮宿主;照實標 ERROR
                if type(exc).__name__ == "_ConsentGate":      # ENG058 的「模型未快取 + 同意閘關」= 誠實略過
                    row.update(state="UNAVAILABLE", light="YELLOW", error=str(exc)[:300])
                else:
                    row.update(state="ERROR", light="RED", error=f"{type(exc).__name__}: {str(exc)[:300]}")
            return row
        if key in PLUGINS:
            raise ValueError("Duplicate plugin: " + key)
        PLUGINS[key] = {"plugin_id": key, "central_id": None, "version": VERSION, "updated_at": UPDATED_AT,
                        "method": method, "mode": "SINGLE", "resource_tier": tier, "categories": tuple(categories),
                        "tasks": tuple(tasks), "libs": tuple(libs), "description": description, "call": guarded,
                        "cli": cli, "input_kind": tuple(input_kind), "validation": "REAL_PDF_NOT_CERTIFIED",
                        "ocr": method != "NON_OCR"}
        return guarded
    return decorate


def _pages0(cfg) -> list | None:
    """宿主給 1 起算頁碼;ENG058 車道吃 0 起算索引。"""
    pg = cfg.get("pages")
    return [int(p) - 1 for p in pg] if pg else None


def subset_pdf(pdf: Path, wd: Path, cfg) -> Path:
    """宿主給了 pages:先切一份只含那幾頁的暫存 PDF,再交給吃整份文件的車道(全文 / OCR / 座位),互核才比同一個範圍。"""
    if not cfg.get("pages") or Path(pdf).suffix.lower() != ".pdf":
        return Path(pdf)
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError as exc:
        raise Unavailable("指定頁碼要 pypdf 切頁(本機缺)") from exc
    r, w = PdfReader(str(pdf)), PdfWriter()
    for i in _pages0(cfg):
        if 0 <= i < len(r.pages):
            w.add_page(r.pages[i])
    Path(wd).mkdir(parents=True, exist_ok=True)
    out = Path(wd) / "pages_subset.pdf"
    with out.open("wb") as fh:
        w.write(fh)
    return out


#: ENG058 v0105 裡真的吃 pages 參數的車道;其餘(Docling · Unstructured · PP-Structure)讀整份 → 先切頁(PR 828 Codex P2)
PAGE_AWARE_LANES = {"_lane_pymupdf", "_lane_pdfplumber", "_lane_camelot", "_lane_tabula", "_lane_img2table"}


def _tables(lane: str):
    def run(task, pdf, wd, cfg, run_cli):
        eng = table_engine()
        if eng is None or not hasattr(eng, lane):
            raise Unavailable(f"VRN_ENG058_TableOmni 尾版沒有 {lane}")
        if lane in PAGE_AWARE_LANES or not cfg.get("pages"):
            return {"tables": list(getattr(eng, lane)(pdf, _pages0(cfg)) or [])}
        sel = [int(p) for p in cfg["pages"]]
        tabs = list(getattr(eng, lane)(subset_pdf(pdf, wd, cfg), None) or [])
        for t in tabs:                                         # 切頁後的頁碼對回原文件頁碼
            if isinstance(t, dict) and isinstance(t.get("page"), int) and 1 <= t["page"] <= len(sel):
                t["page"] = sel[t["page"] - 1]
        return {"tables": tabs}
    return run


def _text(fn: str):
    def run(task, pdf, wd, cfg, run_cli):
        eng = text_engine()
        if eng is None or not hasattr(eng, fn):
            raise Unavailable(f"VRN_ENG060_TextOmni 尾版沒有 {fn}")
        return {"text": getattr(eng, fn)(subset_pdf(pdf, wd, cfg)) or ""}
    return run


def _gate_models(*rel_dirs):
    """沿用 ENG058 的判準:模型已快取或同意閘已開才跑(本檔不設閘、不下載)。"""
    eng = table_engine()
    if eng is not None and hasattr(eng, "_model_cached") and hasattr(eng, "_consent"):
        if not eng._model_cached(*rel_dirs) and not eng._consent():
            raise Unavailable("模型未快取且同意閘關(不下載;由操作員開閘或先放模型)")


# ── py.*:Python 函式庫(表格 → ENG058 車道 · 文字 → ENG060 車道 · 四支全文一行官方 API)──
def _both(text_fn, table_lane):
    t, tb = (_text(text_fn) if text_fn else None), (_tables(table_lane) if table_lane else None)

    def run(task, pdf, wd, cfg, run_cli):
        return (t if task == "text" else tb)(task, pdf, wd, cfg, run_cli)
    return run


plugin("py.pymupdf", "NON_OCR", "LIGHT", ["TEXT", "TABLE"], ["text", "tables"], ["pymupdf"],
       "PyMuPDF:全文(ENG060 _t_pymupdf)· find_tables 表格(ENG058 _lane_pymupdf)")(_both("_t_pymupdf", "_lane_pymupdf"))


@plugin("py.pdfplumber", "NON_OCR", "LIGHT", ["TEXT", "TABLE"], ["text", "tables"], ["pdfplumber"],
        "pdfplumber:全文(extract_text)· 向量幾何表格(ENG058 _lane_pdfplumber)")
def _pdfplumber(task, pdf, wd, cfg, run_cli):
    if task == "tables":
        return _tables("_lane_pdfplumber")(task, pdf, wd, cfg, run_cli)
    import pdfplumber
    with pdfplumber.open(str(pdf)) as d:
        idx = _pages0(cfg) or range(len(d.pages))
        return {"text": "\n".join((d.pages[i].extract_text() or "") for i in idx if i < len(d.pages))}


@plugin("py.pdfminer", "NON_OCR", "LIGHT", ["TEXT"], ["text"], ["pdfminer"], "pdfminer.six:high_level.extract_text 全文")
def _pdfminer(task, pdf, wd, cfg, run_cli):
    from pdfminer.high_level import extract_text
    return {"text": extract_text(str(pdf), page_numbers=_pages0(cfg)) or ""}


@plugin("py.pypdf", "NON_OCR", "LIGHT", ["TEXT", "OTHERS"], ["text", "metadata", "objects"], ["pypdf"],
        "pypdf:逐頁 extract_text · 文件資訊 · 間接物件清單(objects:跟 lopdf 座位互核)")
def _pypdf(task, pdf, wd, cfg, run_cli):
    from pypdf import PdfReader
    r = PdfReader(str(pdf))
    if task == "objects":
        kinds = {}
        for num in range(1, int(r.trailer.get("/Size", 0))):
            try:
                o = r.get_object(num)
            except Exception:  # noqa: BLE001  壞物件 / 空號照實記一類,不擋整份
                kinds["(unreadable)"] = kinds.get("(unreadable)", 0) + 1
                continue
            if o is None:
                continue
            k = str(o.get("/Type", type(o).__name__)) if hasattr(o, "get") else type(o).__name__
            kinds[k] = kinds.get(k, 0) + 1
        return {"metadata": {"objects": sum(v for k, v in kinds.items() if k != "(unreadable)"), "types": kinds}}
    if task == "metadata":
        return {"metadata": {"pages": len(r.pages), **{str(k): str(v) for k, v in (r.metadata or {}).items()}}}
    idx = _pages0(cfg) or range(len(r.pages))
    return {"text": "\n".join((r.pages[i].extract_text() or "") for i in idx if i < len(r.pages))}


@plugin("py.pypdfium2", "NON_OCR", "LIGHT", ["TEXT"], ["text"], ["pypdfium2"], "pypdfium2:PDFium 文字頁 get_text_range")
def _pypdfium2(task, pdf, wd, cfg, run_cli):
    import pypdfium2 as pdfium
    d = pdfium.PdfDocument(str(pdf))
    try:
        idx = _pages0(cfg) or range(len(d))
        return {"text": "\n".join(d[i].get_textpage().get_text_range() for i in idx if i < len(d))}
    finally:
        d.close()


plugin("py.camelot", "NON_OCR", "MEDIUM", ["TABLE"], ["tables"], ["camelot"], "Camelot lattice / stream 表格(ENG058 _lane_camelot)")(_tables("_lane_camelot"))
plugin("py.tabula", "NON_OCR", "MEDIUM", ["TABLE"], ["tables"], ["tabula"], "Tabula 表格(需 Java;ENG058 _lane_tabula)")(_tables("_lane_tabula"))
plugin("py.img2table", "OCR_BASIC", "MEDIUM", ["TABLE"], ["tables"], ["img2table"],
       "img2table 表格(掃描件走 EasyOCR / Tesseract;ENG058 _lane_img2table)")(_tables("_lane_img2table"))
plugin("py.docling", "NON_OCR", "HEAVY", ["LAYOUT", "TABLE"], ["tables"], ["docling"],
       "Docling TableFormer 表格(模型快取或同意閘;ENG058 _lane_docling)")(_tables("_lane_docling"))
plugin("py.ppstructure", "OCR_HEAVY", "HEAVY", ["TABLE", "LAYOUT"], ["tables"], ["paddleocr"],
       "PaddleOCR PP-Structure 表格鏈(模型快取或同意閘;ENG058 _lane_ppstructure)")(_tables("_lane_ppstructure"))


@plugin("py.unstructured", "NON_OCR", "HEAVY", ["LAYOUT", "TABLE"], ["tables"], ["unstructured"],
        "Unstructured partition_pdf 表格(hi_res 模型;本檔補模型判準;ENG058 _lane_unstructured)")
def _unstructured(task, pdf, wd, cfg, run_cli):
    _gate_models(".cache/huggingface", ".cache/unstructured")
    return _tables("_lane_unstructured")(task, pdf, wd, cfg, run_cli)


plugin("py.markitdown", "NON_OCR", "LIGHT", ["TEXT"], ["text"], ["markitdown"], "MarkItDown → Markdown(ENG060 _t_markitdown)",
       input_kind=("pdf", "office"))(_text("_t_markitdown"))
plugin("py.textract", "NON_OCR", "MEDIUM", ["TEXT"], ["text"], ["textract"], "textract 聚合器(ENG060 _t_textract)",
       input_kind=("pdf", "office"))(_text("_t_textract"))
plugin("py.superextract", "NON_OCR", "MEDIUM", ["TEXT"], ["text"], ["superextract"], "superextract extract_any(ENG060 _t_sdx)",
       input_kind=("pdf", "office"))(_text("_t_sdx"))
plugin("py.python_docx", "NON_OCR", "LIGHT", ["TEXT"], ["text"], ["python-docx"], "python-docx(ENG060 _t_pydocx)",
       input_kind=("office",))(_text("_t_pydocx"))
plugin("py.openpyxl", "NON_OCR", "LIGHT", ["TEXT", "TABLE"], ["text"], ["openpyxl"], "openpyxl(ENG060 _t_openpyxl)",
       input_kind=("office",))(_text("_t_openpyxl"))
plugin("py.python_pptx", "NON_OCR", "LIGHT", ["TEXT"], ["text"], ["python-pptx"], "python-pptx(ENG060 _t_pypptx)",
       input_kind=("office",))(_text("_t_pypptx"))
plugin("py.pandoc", "NON_OCR", "LIGHT", ["TEXT"], ["text"], ["pandoc"], "pandoc(ENG060 _t_pandoc)",
       input_kind=("office",))(_text("_t_pandoc"))


@plugin("py.tika", "NON_OCR", "MEDIUM", ["TEXT", "OTHERS"], ["text"], ["tika"], "Apache Tika(只收本機 tika-server jar,不讓它下載;ENG060 _t_tika)",
        input_kind=("pdf", "office"))
def _tika(task, pdf, wd, cfg, run_cli):
    jar = cfg["binary_paths"].get("tika_jar") or os.environ.get("TIKA_SERVER_JAR", "")
    if not jar or not Path(jar.replace("file://", "")).is_file():
        raise Unavailable("沒有本機 tika-server jar(binary_paths['tika_jar'] 或 TIKA_SERVER_JAR);不讓 tika-python 自己下載")
    os.environ["TIKA_SERVER_JAR"] = "file://" + str(Path(jar.replace("file://", "")))
    return _text("_t_tika")(task, pdf, wd, cfg, run_cli)


# ── lane.*:OCR 轉接器,照 SUP_MDL747 尾版的 ADAPTER_REQ 自動一支一插件 ──
_HEAVY_OCR = re.compile(r"paddle|transkribus")


def _lane(name: str):
    def run(task, pdf, wd, cfg, run_cli):
        m = ocr_runner()
        if m is None:
            raise Unavailable("SUP_MDL747_OcrLaneRunner 尾版不在")
        ok, why = m.adapter_ready(name)
        if ok is False:
            raise Unavailable(f"{name} 本境不就緒:{why}")
        r = m.run(str(subset_pdf(pdf, wd, cfg)), [name], [])
        if r.get("err") and not r.get("text"):
            raise Unavailable(r["err"][:300])
        return {"text": r.get("text", ""), "metadata": {k: r.get(k) for k in ("route", "adapters", "secs", "python", "pages")}}
    return run


def _register_lanes() -> list:
    m = None
    try:
        m = ocr_runner()
    except Exception:  # noqa: BLE001  執行器載不起來 = 這一組照實 0 支,不擋其餘插件
        m = None
    names = sorted(getattr(m, "ADAPTER_REQ", {}) or {})
    for n in names:
        req = m.ADAPTER_REQ[n]
        heavy = bool(_HEAVY_OCR.search(n))
        plugin("lane." + n, "OCR_HEAVY" if heavy else "OCR_BASIC", "HEAVY" if heavy else "MEDIUM", ["TEXT", "OCR"], ["text"],
               [x for x in req.get("modules", ()) if x not in ("paddle", "torch")] or [n],
               f"OCR 轉接器 {n}(SUP_MDL747 run;隔離境照舊)")(_lane(n))
    return names


LANES = _register_lanes()


# ── praddle.*:ENG398 兩條隔離車道(只留那一條)──
def _praddle(k: str):
    def run(task, pdf, wd, cfg, run_cli):
        m = praddle()
        if m is None:
            raise Unavailable("VRN_ENG398_PraddleExtractor 尾版不在")
        ln = (m.lanes() or {}).get(k) or {}
        if ln.get("state") != "READY":
            raise Unavailable(f"{k} 車道 {ln.get('state') or 'ABSENT'}({ln.get('env') or m.lanes().get('_why', '')})")
        sel = [int(p) for p in cfg["pages"]] if cfg.get("pages") else None
        src = subset_pdf(pdf, wd, cfg)                         # run_pdf 的原生表分支讀整份 → 先切頁(PR 828 Codex P2)
        rep = m.run_pdf(Path(src), ocr="force", pages=None, out_root=wd, lane_map={k: ln})
        tabs = rep.get("tables") or []
        if sel:                                                # 切頁後的頁碼對回原文件
            back = lambda n: sel[n - 1] if isinstance(n, int) and 1 <= n <= len(sel) else n  # noqa: E731
            for t in tabs:
                if isinstance(t, dict):
                    if "page" in t:
                        t["page"] = back(t["page"])
                    if isinstance(t.get("pages"), list):
                        t["pages"] = [back(n) for n in t["pages"]]
        return {"tables": tabs, "metadata": {x: rep.get(x) for x in ("verdict", "ocr_lines", "native_lines", "sec", "out")},
                "artifacts": [str(Path(rep.get("out", wd)) / "PRADDLE.json")]}
    return run


plugin("praddle.rapidocr", "OCR_BASIC", "MEDIUM", ["TABLE", "OCR"], ["tables"], ["rapidocr"], "RapidOCR 隔離車道(ENG398 run_pdf)")(_praddle("rapidocr"))
plugin("praddle.paddleocr", "OCR_HEAVY", "HEAVY", ["TABLE", "OCR"], ["tables"], ["paddleocr"], "PaddleOCR 隔離車道(ENG398 run_pdf)")(_praddle("paddleocr"))


# ── seat.*:重型工具座位制(本機 CLI / 自備接頭;宿主注入有界 runner)──
SEATS = {
    "marker": (["marker_single", "{pdf}", "--output_dir", "{work}"], "marker", ["marker"], "LAYOUT"),
    "mineru": (["mineru", "-p", "{pdf}", "-o", "{work}"], "mineru", ["mineru", "magic_pdf"], "LAYOUT"),
    "surya": (["surya_ocr", "{pdf}", "--output_dir", "{work}"], "surya_ocr", ["surya"], "OCR"),
    "nougat": (["nougat", "{pdf}", "-o", "{work}"], "nougat", ["nougat"], "TEXT"),
    "yolo": (["{bridge}", "{pdf}", "{work}"], None, ["ultralytics"], "LAYOUT"),
    "tatr": (["{bridge}", "{pdf}", "{work}"], None, ["transformers"], "TABLE"),
}


def _seat(name: str):
    argv_t, exe, _libs, _cat = SEATS[name]

    def run(task, pdf, wd, cfg, run_cli):
        bp = cfg["binary_paths"]
        binary = bp.get(name) or (shutil.which(exe) if exe else None)
        if not binary:
            raise Unavailable(f"沒有本機 {exe or name + ' 自備接頭'}(binary_paths['{name}'])")
        src = subset_pdf(pdf, wd, cfg)
        argv = [x.format(pdf=str(src), work=str(wd), bridge=binary) for x in argv_t]
        argv[0] = binary
        run_cli(argv, wd, cfg)
        texts = [p for p in sorted(wd.rglob("*")) if p.suffix.lower() in (".md", ".mmd", ".txt") and p.name not in ("stdout.log", "stderr.log")]
        jsons = [p for p in sorted(wd.rglob("*.json"))]
        return {"text": "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in texts)[:cfg["max_output_bytes"]],
                "artifacts": [str(p) for p in texts + jsons]}
    return run


for _n, (_argv, _exe, _libs, _cat) in SEATS.items():
    plugin("seat." + _n, "OCR_HEAVY" if _cat in ("OCR", "LAYOUT") else "NON_OCR", "HEAVY", [_cat, "TEXT"], ["text"], _libs,
           f"{_n} 座位制(本機 CLI / 自備接頭;宿主注入有界 runner)", cli=True)(_seat(_n))


def get_plugins() -> dict:
    """回可自行增刪的描述字典;僅匯入不執行、不改中央註冊(同 LibPlugins)。"""
    return PLUGINS


def ast_catalog() -> list:
    """用語法樹列本檔函式(含巢狀);不執行第三方套件。"""
    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    out = []

    def visit(node, prefix=""):
        for n in getattr(node, "body", []):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append({"name": prefix + n.name, "line": n.lineno, "doc": (ast.get_docstring(n) or "").split("\n")[0]})
                visit(n, prefix + n.name + ".")
    visit(tree)
    return out


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print(f"=== {TAG} 自測(零網路 · 暫存夾造 PDF)===", flush=True)
    keys = set(PLUGINS)
    want_py = {"py.pymupdf", "py.pdfplumber", "py.pdfminer", "py.pypdf", "py.pypdfium2", "py.camelot", "py.tabula", "py.img2table",
               "py.docling", "py.ppstructure", "py.unstructured", "py.markitdown", "py.textract", "py.superextract", "py.tika"}
    chk("① 擷取函式庫一庫一插件都在(py 15 · praddle 2 · seat 6)",
        want_py <= keys and {"praddle.rapidocr", "praddle.paddleocr"} <= keys and {"seat." + s for s in SEATS} <= keys, sorted(want_py - keys))
    m = ocr_runner()
    req = sorted(getattr(m, "ADAPTER_REQ", {}) or {})
    chk("② OCR 轉接器照 SUP_MDL747 ADAPTER_REQ 自動一支一插件(表加一支這裡就多一支)",
        req and LANES == req and all("lane." + n in keys for n in req), (req, LANES))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        pdf = td / "fixture.pdf"
        try:
            from reportlab.pdfgen import canvas
            c = canvas.Canvas(str(pdf))
            c.drawString(72, 760, "VRN fixture Revenue 2025 1234")
            c.drawString(72, 740, "second line 5678")
            c.showPage()
            c.save()
            made = True
        except ImportError:
            made = False
        real = {}
        for k in ("py.pdfplumber", "py.pdfminer", "py.pypdf", "py.pypdfium2"):
            spec_ok = importlib.util.find_spec(PLUGINS[k]["libs"][0]) is not None
            r = PLUGINS[k]["call"]("text", pdf, td / "w", None, None) if made else {"state": "SKIP"}
            real[k] = (spec_ok, r.get("state"), "1234" in r.get("text", "") and "5678" in r.get("text", ""))
        chk("③ 有裝的函式庫單獨叫真的抽到字(pdfplumber · pdfminer · pypdf · pypdfium2;沒裝的照實 UNAVAILABLE)",
            made and all((st == "EXTRACTED_UNVERIFIED" and hit) if have else st == "UNAVAILABLE" for have, st, hit in real.values()), real)
        ro = PLUGINS["py.pypdf"]["call"]("objects", pdf, td / "w", None, None) if made else {}
        chk("③b pypdf 物件清單(objects;給 lopdf 當互核夥伴)數得出來", made and ro.get("state") == "EXTRACTED_UNVERIFIED"
            and ro["metadata"]["objects"] >= 3 and "/Page" in ro["metadata"]["types"], ro.get("metadata") or ro.get("error"))
        miss = next((k for k in sorted(PLUGINS) if k.startswith("py.") and PLUGINS[k]["libs"][0] in ("camelot", "tabula", "docling")
                     and importlib.util.find_spec(PLUGINS[k]["libs"][0]) is None), None)
        r = PLUGINS[miss]["call"]("tables", pdf, td / "w", None, None) if miss and made else {"state": "UNAVAILABLE"}
        chk("④ 缺套件的插件誠實 UNAVAILABLE(不是 ERROR、不假造表)", r.get("state") == "UNAVAILABLE" and not r.get("tables"), (miss, r.get("state"), r.get("error")))
        r = PLUGINS["seat.marker"]["call"]("text", pdf, td / "w", None, None)
        r2 = PLUGINS["py.pdfminer"]["call"]("tables", pdf, td / "w", None, None)
        chk("⑤ 契約:座位制沒注入有界 runner 拒跑 · 不支援的 task 拒跑(都是 ERROR 紅、錯誤隔離)",
            r.get("state") == "ERROR" and "runner" in r.get("error", "") and r2.get("state") == "ERROR" and "Unsupported" in r2.get("error", ""))
        calls = []
        fake = td / "fakebin"
        fake.write_text("", encoding="utf-8")
        (td / "w").mkdir(exist_ok=True)

        def runner(argv, wd, cfg):
            calls.append(argv)
            (Path(wd) / "out.md").write_text("seat text 42", encoding="utf-8")
        r = PLUGINS["seat.nougat"]["call"]("text", pdf, td / "w", {"binary_paths": {"nougat": str(fake)}}, runner)
        chk("⑥ 座位制注入 runner 會照 argv 範本跑、讀回輸出", calls and calls[0][0] == str(fake) and str(pdf) in calls[0] and "seat text 42" in r.get("text", ""), (calls, r.get("state")))
        two = td / "two.pdf"
        if made:
            c = canvas.Canvas(str(two))
            c.drawString(72, 760, "ALPHA111")
            c.showPage()
            c.drawString(72, 760, "BETA222")
            c.showPage()
            c.save()
        rm = PLUGINS["py.markitdown"]["call"]("text", two, td / "w", {"pages": [2]}, None) if made else {}
        rp = PLUGINS["py.pdfplumber"]["call"]("text", two, td / "w", {"pages": [2]}, None) if made else {}
        ok_m = rm.get("state") == "UNAVAILABLE" or ("BETA222" in rm.get("text", "") and "ALPHA111" not in rm.get("text", ""))
        chk("⑥b 指定頁碼也套到吃整份文件的車道(ENG060 全文 · OCR · 座位先切頁)· 跟 pdfplumber 同範圍(PR 828 Codex P2)",
            made and ok_m and "BETA222" in rp.get("text", "") and "ALPHA111" not in rp.get("text", ""), (rm.get("state"), rm.get("text", "")[:60], rp.get("text", "")[:60]))
        key = str(HERE / "VRN_ENG058_TableOmni")
        real_eng = _MODS.get(key, "__absent__")

        class _FakeEng:                                        # 不吃 pages 的車道:收到幾頁就回幾頁的表
            @staticmethod
            def _lane_docling(p, pages):
                from pypdf import PdfReader
                return [{"page": i + 1, "rows": [["p", str(i + 1)]]} for i in range(len(PdfReader(str(p)).pages))]
        _MODS[key] = _FakeEng
        try:
            rt = _tables("_lane_docling")("tables", two, td / "w2", {"pages": [2]}, None) if made else {}
        finally:
            if real_eng == "__absent__":
                _MODS.pop(key, None)
            else:
                _MODS[key] = real_eng
        chk("⑥c 不吃 pages 的表格車道(Docling · Unstructured · PP-Structure)先切頁、頁碼對回原文件(PR 828 Codex P2)",
            made and [t["page"] for t in rt.get("tables", [])] == [2], rt)
        pkey = str(VIA / "VTK" / "praddle" / "VRN_ENG398_PraddleExtractor")
        real_pr = _MODS.get(pkey, "__absent__")

        class _FakePraddle:                                    # run_pdf 讀到幾頁就回幾頁的原生表
            @staticmethod
            def lanes():
                return {"rapidocr": {"state": "READY", "env": "x"}}

            @staticmethod
            def run_pdf(p, ocr="auto", pages=None, out_root=None, lane_map=None):
                from pypdf import PdfReader
                n = len(PdfReader(str(p)).pages)
                return {"tables": [{"page": i + 1, "pages": [i + 1]} for i in range(n)], "out": str(out_root), "pages_arg": pages}
        _MODS[pkey] = _FakePraddle
        try:
            rq = PLUGINS["praddle.rapidocr"]["call"]("tables", two, td / "w3", {"pages": [2]}, None) if made else {}
        finally:
            if real_pr == "__absent__":
                _MODS.pop(pkey, None)
            else:
                _MODS[pkey] = real_pr
        chk("⑥d praddle 車道先切頁再交 run_pdf(原生表分支不讀整份)· 頁碼對回原文件(PR 828 Codex P2)",
            made and [(t["page"], t["pages"]) for t in rq.get("tables", [])] == [(2, [2])], rq.get("tables") or rq.get("error"))
        os.environ.pop("TIKA_SERVER_JAR", None)
        r = PLUGINS["py.tika"]["call"]("text", pdf, td / "w", None, None)
        chk("⑦ Tika 沒有本機 jar 就 UNAVAILABLE(不讓它自己下載)", r.get("state") == "UNAVAILABLE" and "jar" in r.get("error", ""), r.get("error"))
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    body = src.split("def selftest", 1)[0]
    chk("⑧ 第 3 行標記 · 加速器真匯入且載到(VIA_ACCEL is not None)· 零網路匯入 · 不用 TA-Lib · 不設同意閘 · 不替別的系統設入口旗標",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib", "httpx"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src)
        and not re.search(r"environ(?:\[[\"']VIA_FROM_(VCGC|VDFSM)[\"']\]\s*=|\.setdefault\([\"']VIA_FROM_)", body))
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main() -> int:
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    if args[:1] == ["list"]:
        for k, p in sorted(PLUGINS.items()):
            print(f"  {k:<22} {p['method']:<10} {p['resource_tier']:<7} {'/'.join(p['tasks']):<16} {p['description'][:70]}")
        print(f"[{TAG}] {len(PLUGINS)} 支")
        return 0
    print(json.dumps({"usage": "--selftest | list", "plugins": len(PLUGINS)}, ensure_ascii=False))
    return 2


if __name__ == "__main__":
    sys.exit(main())
