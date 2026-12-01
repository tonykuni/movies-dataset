#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_ENG397_PluginHub v0101 — 薄尾(v0100 一字不動):全插件自動註冊 · 一庫單跑 · 任兩庫互核 · 擷取函式庫全景 · 插件名冊自動出版(VRN-REQ033)

操作員 2026-12-01:「use vcgc token-saving tools … panorama scanning and analysis to check all the libraries like extractor are implemented
to OCR and non-OCR engines without missing · all libraries can be used individually and as dual extractors · apply all of their functions ·
auto registered in modularized」。
全景(VCGC 省 Token 工具 read / slice / chain + 語法樹匯入):擷取函式庫散在 ENG058 / ENG060 / SUP_MDL747 / ENG398 的車道裡;插件名冊 v0102 是手寫的
17 支、全 SINGLE;本中樞 v0100 的 13 支外部積木只有 3 支接得上。本版(其餘動詞照 v0100):
  ① 自動註冊:同夾每個 VRN_*Plugins 家族取尾版(LibPlugins · NewPlugins · OCRPlugins · PyLibPlugins …,以後新增的插件檔也自動收),
     一支插件 = 一塊執行期積木(register;categories → 階段);計畫有點名才跑,預設計畫行為不變。
  ② single <插件> --in <pdf> [--task t] [--pages 1,2]:任一支函式庫單獨跑(座位制 CLI 由本中樞注入有界 runner:shell=False · 逾時 · 輸出落檔)。
  ③ dual <甲> <乙> --in <pdf> [--task t]:任兩支同 task 的插件當雙引擎互核 —— 文字用 VRN_ENG082 尾版的 xcheck(字袋 + 序列,門檻照 SSOT);
     表格比表數 + 格值字袋;中繼資料比欄名。一邊缺件 = SINGLE(照實,不冒充互核)。
  ④ libs [--json]:擷取函式庫全景 —— 宇集 = 插件宣告的函式庫 ∪ 本中樞規則冊的外部積木 ∪ VRN 現役尾版語法樹真的匯入的擷取庫;
     逐庫列 單跑插件 · task · OCR / 非 OCR · 匯入它的引擎 · 雙引擎夥伴數 · 本機在不在;沒有單跑插件 = 紅 · 沒有互核夥伴 = 黃;三數 應掃 / 已掃 / 略過。
  ⑤ registry [--apply]:由插件檔自動產生 VIA_LayoutPlugins_Registry 下一版(v0102 的列欄照留、補新插件 · 加 dual 段);
     內容跟尾版一樣就不出新版(冪等);乾跑只印差異。
零網路 · 不裝件 · 不設同意閘 · 不用 TA-Lib。新動詞不只認別的系統的入口旗標(VRN 自己的入口;v0100 的動詞照舊)。
用法:python <本檔> plugins | libs [--json] | single <id> --in <pdf> | dual <a> <b> --in <pdf> | registry [--apply] | --selftest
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
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

VERSION = "v0101"
FAMILY = "VRN_ENG397_PluginHub"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0100
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


VIA, REG, OUT = PRIOR.VIA, PRIOR.REG, PRIOR.OUT
PLUGIN_FILE_RE = re.compile(r"^(VRN_\w*Plugins)_v(\d{4})\.py$")
REGISTRY_GLOB = "VIA_LayoutPlugins_Registry_v*.json"
STAGE_OF = {"TEXT": "text", "TABLE": "table", "LAYOUT": "layout", "GRAPH": "render", "OCR": "ocr", "OTHERS": "render"}
#: 插件 task → 中樞階段(計畫在哪個階段點名這塊積木,就跑對應的 task;PR 828 Codex P2)
TASK_STAGE = {"text": "text", "tables": "table", "layout": "layout", "ocr_text": "ocr", "metadata": "render", "objects": "render",
              "images": "render", "image": "render", "chart_basic": "render", "extract": "render"}
#: 既有插件(Lib / New / OCR)沒宣告函式庫名 → 照 key 對(只補對照,不改那幾支插件檔)
LIB_OF_KEY = {"new.pdfium": "pypdfium2", "new.pdfrw": "pdfrw", "new.pikepdf": "pikepdf", "new.xpdf": "xpdf", "new.qpdf": "qpdf",
              "new.pdfcpu": "pdfcpu", "new.exiftool": "exiftool", "new.ghostscript": "ghostscript", "new.pdf2json": "pdf2json",
              "lib.mutool": "mutool", "lib.pdfbox": "pdfbox", "lib.borb": "borb", "lib.lopdf": "lopdf", "lib.itext": "itext",
              "ocr.image_extract": "pymupdf", "ocr.text_recognition": "pytesseract", "ocr.chart_restore": "pytesseract"}
#: 匯入名 → 函式庫名(語法樹掃引擎用;只收擷取類)
IMPORT_LIB = {"fitz": "pymupdf", "pymupdf": "pymupdf", "pdfplumber": "pdfplumber", "pdfminer": "pdfminer", "pypdf": "pypdf",
              "PyPDF2": "pypdf", "pypdfium2": "pypdfium2", "borb": "borb", "markitdown": "markitdown", "docling": "docling",
              "unstructured": "unstructured", "textract": "textract", "tika": "tika", "superextract": "superextract",
              "camelot": "camelot", "tabula": "tabula", "img2table": "img2table", "pytesseract": "pytesseract", "easyocr": "easyocr",
              "paddleocr": "paddleocr", "rapidocr_onnxruntime": "rapidocr", "rapidocr": "rapidocr", "pikepdf": "pikepdf", "pdfrw": "pdfrw",
              "ocrmypdf": "ocrmypdf", "surya": "surya", "marker": "marker", "magic_pdf": "mineru", "mineru": "mineru", "nougat": "nougat",
              "ultralytics": "yolo", "docx": "python-docx", "pptx": "python-pptx", "openpyxl": "openpyxl", "transkribus": "transkribus"}
#: 規則冊外部積木 id → 函式庫名
EXT_LIB = {"ext.tesseract": "pytesseract", "ext.tatr": "transformers", "ext.yolo": "yolo"}
#: 函式庫名 → 偵測名(find_spec 或 which)
PROBE = {"pymupdf": "fitz", "python-docx": "docx", "python-pptx": "pptx", "rapidocr": "rapidocr_onnxruntime", "mineru": "magic_pdf",
         "yolo": "ultralytics", "transformers": "transformers"}
CLI_LIBS = {"xpdf", "qpdf", "pdfcpu", "exiftool", "ghostscript", "pdf2json", "mutool", "pdfbox", "lopdf", "itext", "pandoc"}


# ── ① 插件來源:同夾每個 VRN_*Plugins 家族的尾版 ──
def plugin_files(folder: Path = HERE) -> dict:
    fam = {}
    for p in folder.glob("VRN_*Plugins_v*.py"):
        m = PLUGIN_FILE_RE.match(p.name)
        if m and (m.group(1) not in fam or _vnum(p) > _vnum(fam[m.group(1)])):
            fam[m.group(1)] = p
    return dict(sorted(fam.items()))


def _load_file(p: Path):
    spec = importlib.util.spec_from_file_location("hub101_" + p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def plugins(folder: Path = HERE) -> dict:
    """全部插件(正規化:method · libs · source);一支插件檔載不起來 = 照實記在 _errors,不擋其他檔。"""
    out, errors = {}, {}
    for fam, p in plugin_files(folder).items():
        try:
            got = _load_file(p).get_plugins()
        except Exception as exc:  # noqa: BLE001  錯誤隔離:記下來,不擋其他插件檔
            errors[p.name] = f"{type(exc).__name__}: {str(exc)[:160]}"
            continue
        for k, d in got.items():
            row = dict(d)
            row.setdefault("method", "OCR_BASIC" if d.get("ocr") else "NON_OCR")
            row.setdefault("resource_tier", "LIGHT")
            libs = d.get("libs") or ([LIB_OF_KEY[k]] if k in LIB_OF_KEY else [k.split(".", 1)[-1]])
            row["libs"] = tuple(dict.fromkeys(IMPORT_LIB.get(x, x) for x in libs))      # 匯入名 → 函式庫名(ultralytics → yolo …)
            row["source"] = p.name
            out[k] = row
    out["_errors"] = errors
    return out


def auto_register(folder: Path = HERE) -> int:
    """每支插件掛成一塊執行期積木(計畫有點名才跑;預設計畫不變)。"""
    n = 0
    for k, d in plugins(folder).items():
        if k == "_errors":
            continue
        stages = sorted({TASK_STAGE.get(t, "render") for t in d.get("tasks", ())})

        def fn(path, ko, _k=k, _d=d):
            return run_brick("plugin." + _k, _d, path, ko)
        PRIOR.register("plugin." + k, stages, fn, d.get("description", ""))
        n += 1
    return n


def stage_tasks(pid: str, d: dict, ko: dict) -> list:
    """計畫在哪幾個階段點名這塊積木 → 對應的 task(沒點名階段 = 第一個 task)。"""
    try:
        plan = (PRIOR.book().get("plans") or {}).get((ko or {}).get("plan") or "default") or {}
    except Exception:  # noqa: BLE001  規則冊讀不到:退回第一個 task(照實,不擋)
        plan = {}
    named = {s for s, v in plan.items() if v == pid or (isinstance(v, list) and pid in v)}
    tasks = [t for t in d.get("tasks", ()) if TASK_STAGE.get(t, "render") in named]
    return tasks or list(d.get("tasks", ())[:1])


def run_brick(pid: str, d: dict, path, ko: dict) -> dict:
    """計畫選的頁(ko['pages'],1 起算)照樣交給插件,範圍跟 single / dual 一致(PR 828 Codex P2)。"""
    cfg = {"pages": list((ko or {}).get("pages") or [])} if (ko or {}).get("pages") else None
    out = {}
    for t in stage_tasks(pid, d, ko):
        with tempfile.TemporaryDirectory() as td:
            out[t] = _summary(call_plugin(pid, d, t, path, td, cfg))   # 舊插件也在邊界先切頁(同 single;PR 828 Codex P2)
    return out


_REG = {"done": False}


def ensure_registered(folder: Path = HERE) -> int:
    """正式路徑(run / 計畫)用之前先自動註冊一次;重複呼叫不重掛。"""
    if _REG["done"]:
        return 0
    n = auto_register(folder)
    _REG["done"] = True
    return n


def run(path, plan: str = "default", pages: str = "1") -> dict:
    """前版 run 的轉接:先確定插件都掛成積木,計畫點名 plugin.* 才跑得到(PR 828 Codex P2)。"""
    ensure_registered()
    return PRIOR.run(path, plan, pages)


# ── ② 單跑 ──
def bounded_runner(argv, wd, cfg, accepted=(0,)):
    """宿主有界 runner(插件契約 run_cli(argv, work, config, accepted) -> stdout 字串):shell=False · 逾時 · stdout / stderr 落檔 · 不下載依賴。"""
    wd = Path(wd)
    r = subprocess.run([str(a) for a in argv], cwd=str(wd), capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=int((cfg or {}).get("timeout_seconds", 600)), shell=False)
    (wd / "stdout.log").write_text(r.stdout or "", encoding="utf-8")
    (wd / "stderr.log").write_text(r.stderr or "", encoding="utf-8")
    if r.returncode not in accepted:
        raise RuntimeError(f"{Path(str(argv[0])).name} rc {r.returncode}")
    return r.stdout or ""


#: 自己會照 config['pages'] 切頁的插件家族;其餘(Lib / New / OCR 舊插件)由中樞在邊界先切頁(PR 828 Codex P2)
PAGE_AWARE_SOURCES = ("VRN_PyLibPlugins",)


def page_subset(pdf, pages: list, wd: Path) -> Path:
    """只含 pages(1 起算)的暫存 PDF(切法同 PyLibPlugins.subset_pdf;pypdf)。"""
    from pypdf import PdfReader, PdfWriter
    r, w = PdfReader(str(pdf)), PdfWriter()
    for p in pages:
        if 1 <= int(p) <= len(r.pages):
            w.add_page(r.pages[int(p) - 1])
    Path(wd).mkdir(parents=True, exist_ok=True)
    out = Path(wd) / "hub_pages_subset.pdf"
    with out.open("wb") as fh:
        w.write(fh)
    return out


def single(pid: str, pdf, task: str | None = None, config: dict | None = None, work=None, folder: Path = HERE, out_root: Path | None = None) -> dict:
    """一庫單跑。沒給 work = 落在 OUT/single/<插件>_<時戳>(不刪,產物路徑回來還在;PR 828 Codex P2)。"""
    P = plugins(folder)
    if pid not in P or pid == "_errors":
        return {"plugin_id": pid, "state": "UNKNOWN", "light": "RED", "error": "沒有這支插件"}
    d = P[pid]
    task = task or d["tasks"][0]
    if work is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        work = Path(out_root or OUT) / "single" / f"{pid.replace('.', '_')}_{stamp}"
    return call_plugin(pid, d, task, pdf, work, config)


def call_plugin(pid: str, d: dict, task: str, pdf, work, config: dict | None = None) -> dict:
    """叫一支插件(single 與計畫積木共用):舊插件(不讀 config['pages'])由中樞在邊界先切頁。"""
    Path(work).mkdir(parents=True, exist_ok=True)
    cfg = dict(config or {})
    src = pdf
    if cfg.get("pages") and not str(d.get("source", "")).startswith(PAGE_AWARE_SOURCES) and Path(pdf).suffix.lower() == ".pdf":
        try:
            src = page_subset(pdf, cfg["pages"], Path(work) / "_hub")
        except ImportError:
            return {"plugin_id": pid, "task": task, "state": "UNAVAILABLE", "light": "YELLOW", "error": "指定頁碼要 pypdf 切頁(本機缺)"}
        except Exception as exc:  # noqa: BLE001  切頁失敗(壞檔)= 這支插件照實 ERROR,不拖垮中樞
            return {"plugin_id": pid, "task": task, "state": "ERROR", "light": "RED", "error": f"切頁失敗:{type(exc).__name__}: {str(exc)[:160]}"}
        cfg.pop("pages")
    r = d["call"](task, src, work, cfg or None, bounded_runner)
    if src is not pdf:
        r["page_subset"] = list(config["pages"])
    return r


def save_result(r: dict, out_root: Path | None = None) -> Path | None:
    """single 的完整結果(全文 · 表 · 中繼資料 · 產物路徑)落成 result.json(本機,不進倉;PR 828 Codex P2)。"""
    wd = Path(r.get("work_dir") or Path(out_root or OUT) / "single")
    try:
        wd.mkdir(parents=True, exist_ok=True)
        p = wd / "result.json"
        p.write_text(json.dumps(r, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        return p
    except OSError:
        return None


def _summary(r: dict) -> dict:
    return {k: r.get(k) for k in ("plugin_id", "task", "state", "light", "error")} | {
        "chars": len(r.get("text") or ""), "tables": len(r.get("tables") or []), "metadata_keys": len(r.get("metadata") or {})}


# ── ③ 雙引擎互核 ──
def _xcheck_text(a: str, b: str) -> dict:
    eng = PRIOR.load("VRN_ENG082_ExtractionLogic")
    if eng is None or not hasattr(eng, "xcheck"):
        raise RuntimeError("VRN_ENG082_ExtractionLogic 尾版沒有 xcheck")
    return eng.xcheck(a, b)


def _cells(tables) -> Counter:
    vals = (c.get("text", "") if isinstance(c, dict) else c for t in tables or [] for r in (t.get("rows") or []) for c in r)
    return Counter(s for s in (str(v).strip() for v in vals) if s)


def _obj_count(r: dict):
    """物件數:插件給整數就用;給原始 JSON(lopdf 自備接頭)就數清單 / 字典長度;讀不出 = None。"""
    md = r.get("metadata") or {}
    if isinstance(md.get("objects"), int):
        return md["objects"]
    raw = md.get("objects_raw") or md.get("objects")
    try:
        v = json.loads(raw) if isinstance(raw, str) else raw
    except ValueError:
        return None
    v = v.get("objects", v) if isinstance(v, dict) else v
    return len(v) if isinstance(v, (list, dict)) else None


def compare(task: str, ra: dict, rb: dict) -> dict:
    ok = ("EXTRACTED_UNVERIFIED",)
    if ra.get("state") not in ok or rb.get("state") not in ok:
        return {"state": "SINGLE" if (ra.get("state") in ok or rb.get("state") in ok) else "NONE"}
    if task == "tables":
        ca, cb = _cells(ra.get("tables")), _cells(rb.get("tables"))
        union = sum((ca | cb).values())
        bag = sum((ca & cb).values()) / union if union else 0.0
        same_n = len(ra.get("tables") or []) == len(rb.get("tables") or [])
        return {"state": "AGREE" if same_n and bag >= 0.9 else "PARTIAL" if bag >= 0.5 else "DISAGREE",
                "tables": [len(ra.get("tables") or []), len(rb.get("tables") or [])], "cell_bag": round(bag, 3)}
    if task == "objects":
        na, nb = _obj_count(ra), _obj_count(rb)
        if na is None or nb is None:
            return {"state": "SINGLE", "objects": [na, nb], "why": "有一邊的物件清單讀不出數量"}
        return {"state": "AGREE" if na == nb else "PARTIAL" if abs(na - nb) <= max(1, 0.1 * max(na, nb)) else "DISAGREE", "objects": [na, nb]}
    if task == "metadata":                                  # 欄名重疊不算一致:共有欄的值要對得上(PR 828 Codex P2)
        ma, mb = ra.get("metadata") or {}, rb.get("metadata") or {}
        ka, kb = set(ma), set(mb)
        shared = ka & kb
        norm = lambda v: (re.sub(r"\s+", " ", v).strip().lower() if isinstance(v, str)  # noqa: E731
                          else json.dumps(v, sort_keys=True, ensure_ascii=False, default=str))
        same = [k for k in shared if norm(ma[k]) == norm(mb[k])]
        conflicts = sorted(shared - set(same))
        j = len(shared) / len(ka | kb) if (ka | kb) else 0.0
        state = ("AGREE" if shared and not conflicts and j >= 0.5 else "PARTIAL" if same else "DISAGREE")
        return {"state": state, "key_jaccard": round(j, 3), "shared": len(shared), "same_values": len(same), "conflict_keys": conflicts}
    return _xcheck_text(ra.get("text") or "", rb.get("text") or "")


def dual(a: str, b: str, pdf, task: str = "text", config: dict | None = None, folder: Path = HERE) -> dict:
    with tempfile.TemporaryDirectory() as td:
        ra = single(a, pdf, task, config, Path(td) / "a", folder)
        rb = single(b, pdf, task, config, Path(td) / "b", folder)
    return {"task": task, "a": _summary(ra), "b": _summary(rb), "xcheck": compare(task, ra, rb)}


def dual_pairs(P: dict) -> dict:
    """每個 task 能互核的插件與配對數(任兩支同 task 都能配)。"""
    by = {}
    for k, d in P.items():
        if k != "_errors":
            for t in d.get("tasks", ()):
                by.setdefault(t, []).append(k)
    return {t: {"plugins": sorted(v), "pairs": len(v) * (len(v) - 1) // 2} for t, v in sorted(by.items())}


# ── ④ 擷取函式庫全景 ──
def _imports(path: Path) -> set:
    tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            names.add(n.module.split(".")[0])
        elif (isinstance(n, ast.Call) and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)
              and (getattr(n.func, "attr", None) in ("import_module", "find_spec") or getattr(n.func, "id", None) in ("__import__", "import_module"))):
            names.add(n.args[0].value.split(".")[0])
    return names


def engine_tails(folder: Path = HERE) -> dict:
    """VRN 現役尾版:VRN_SystemManager 尾版自己的引擎清單(sm_engines);載不到就同夾 glob 家族尾版(退路)。"""
    root = folder.parent.parent
    try:
        sm = max((p for p in folder.glob("VRN_SystemManager_v*.py") if _vnum(p) >= 0), key=_vnum)
        mod = _load_file(sm)
        base = next(m for m in mod.chain_modules() if "sm_engines" in vars(m))
        return {fam: root / f["tail"] for fam, f in base.sm_engines(root).items()}
    except Exception:  # noqa: BLE001  管理器缺 / 載不起來 → 退路:同夾家族尾版
        fam = {}
        for p in folder.glob("VRN_*_v*.py"):
            m = re.match(r"^(.*)_v(\d{4})$", p.stem)
            if m and (m.group(1) not in fam or _vnum(p) > _vnum(fam[m.group(1)])):
                fam[m.group(1)] = p
        return fam


def _installed(lib: str) -> bool:
    name = PROBE.get(lib, lib)
    if lib in CLI_LIBS:
        return bool(shutil.which(name))
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


def panorama(folder: Path = HERE, book: dict | None = None) -> dict:
    P = plugins(folder)
    errors = P.pop("_errors")
    by_lib = {}
    for k, d in P.items():
        for lib in d["libs"]:
            by_lib.setdefault(lib, []).append(k)
    tails = engine_tails(folder)
    skipped, used_by = [], {}
    for fam, p in tails.items():
        try:
            for name in _imports(p):
                if name in IMPORT_LIB:
                    used_by.setdefault(IMPORT_LIB[name], set()).add(fam)
        except (OSError, SyntaxError, ValueError) as exc:
            skipped.append(f"{p.name}:{type(exc).__name__}")
    book = book if book is not None else PRIOR.book()
    ext = {EXT_LIB.get(x["id"], x["id"].split(".", 1)[-1]) for x in book.get("providers", []) if x.get("kind") == "external"}
    universe = sorted(set(by_lib) | set(used_by) | ext)
    pairs = dual_pairs(P)
    rows = []
    for lib in universe:
        ks = sorted(by_lib.get(lib, []))
        tasks = sorted({t for k in ks for t in P[k]["tasks"]})
        partners = max((pairs[t]["pairs"] and len(pairs[t]["plugins"]) - 1 for t in tasks), default=0)
        methods = sorted({P[k]["method"] for k in ks})
        lamp = "RED" if not ks else "YELLOW" if partners == 0 else "GREEN"
        rows.append({"lib": lib, "lamp": lamp, "plugins": ks, "tasks": tasks, "methods": methods,
                     "ocr": any(m != "NON_OCR" for m in methods), "engines": sorted(used_by.get(lib, [])),
                     "dual_partners": partners, "installed_here": _installed(lib), "in_hub_book": lib in ext})
    n_scan = len(tails)
    lamp = "RED" if any(r["lamp"] == "RED" for r in rows) or errors else "YELLOW" if any(r["lamp"] == "YELLOW" for r in rows) else "GREEN"
    methods = Counter(d["method"] for d in P.values())
    return {"engine": TAG, "lamp": lamp, "libs": len(rows), "plugins": len(P), "methods": dict(methods),
            "counts": {"應掃": n_scan, "已掃": n_scan - len(skipped), "略過": skipped},
            "missing_individual": [r["lib"] for r in rows if r["lamp"] == "RED"],
            "no_dual_partner": [r["lib"] for r in rows if r["lamp"] == "YELLOW"],
            "plugins_without_partner": sorted(k for k, d in P.items() if all(pairs[t]["pairs"] == 0 for t in d["tasks"])),  # 資訊:庫層有夥伴、這支插件自己的 task 沒人配
            "plugin_file_errors": errors, "dual": pairs, "rows": rows,
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds")}


# ── ⑤ 插件名冊自動出版 ──
def registry_doc(folder: Path = HERE, reg_dir: Path = REG) -> tuple:
    """回 (新冊內容, 尾版路徑, 有沒有實質變更)。v0102 的列欄照留;新插件補列;加 dual 段。"""
    hits = sorted((p for p in reg_dir.glob(REGISTRY_GLOB) if _vnum(p) >= 0), key=_vnum)
    last = json.loads(hits[-1].read_text(encoding="utf-8")) if hits else {}
    old = {r["plugin_id"]: r for r in last.get("plugins", [])}
    P = plugins(folder)
    P.pop("_errors")
    rows = []
    for k, d in sorted(P.items()):
        base = dict(old.get(k) or {})
        base.update({"plugin_id": k, "key": k, "version": d.get("version"), "updated_at": d.get("updated_at"),
                     "method": d["method"], "mode": d.get("mode", "SINGLE"), "resource_tier": d["resource_tier"],
                     "categories": list(d.get("categories", ())), "operations": list(d.get("tasks", ())),
                     "input_kind": list(d.get("input_kind") or base.get("input_kind") or ["pdf"]),
                     "dependencies": list(base.get("dependencies") or d["libs"]), "libs": list(d["libs"]),
                     "source": d["source"], "description": d.get("description", "")})
        base.setdefault("central_id", None)
        base.setdefault("output_kind", ["json", "text"])
        base.setdefault("supports_region", False)
        base.setdefault("validation_status", d.get("validation", "REAL_PDF_NOT_CERTIFIED"))
        rows.append(base)
    body = {"plugins": rows, "dual": dual_pairs(P), "source": sorted(p.name for p in plugin_files(folder).values())}
    same = bool(last) and {k: last.get(k) for k in body} == body
    nxt = (_vnum(hits[-1]) + 1) if hits else 100
    doc = {"version": f"v{nxt:04d}", "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "generated_by": TAG, "source": body["source"], "contract": last.get("contract", ""), "apply": last.get("apply", 0),
           "plugins": rows, "dual": body["dual"], "prior": hits[-1].name if hits else None,
           **{k: v for k, v in last.items() if k.startswith("lib_coverage") or k.startswith("why_")}}
    return doc, (hits[-1] if hits else None), not same


def registry(apply: bool = False, folder: Path = HERE, reg_dir: Path = REG) -> dict:
    doc, last, changed = registry_doc(folder, reg_dir)
    new_ids = sorted({r["plugin_id"] for r in doc["plugins"]} - ({r["plugin_id"] for r in json.loads(last.read_text(encoding="utf-8"))["plugins"]} if last else set()))
    res = {"changed": changed, "next": doc["version"], "prior": last.name if last else None, "plugins": len(doc["plugins"]),
           "new": new_ids, "dual_tasks": {t: v["pairs"] for t, v in doc["dual"].items()}, "written": None}
    if apply and changed:
        out = reg_dir / f"VIA_LayoutPlugins_Registry_{doc['version']}.json"
        out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        res["written"] = out.name
    return res


def write_panorama(rep: dict, out: Path = OUT) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    p = out / "LIBS_latest.json"
    p.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def parse_pages(spec: str) -> list | None:
    """single / dual 的 --pages:1,3 · 2-4 · all(= 全部)。"""
    if not spec or spec == "all":
        return None
    out = []
    for part in spec.split(","):
        a, _, b = part.strip().partition("-")
        out += list(range(int(a), int(b or a) + 1))
    return out


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    verb = args[0] if args else ""
    given = [args[i + 1] for i, a in enumerate(args) if a == "--in" and i + 1 < len(args)]
    task = args[args.index("--task") + 1] if "--task" in args else None
    pages = parse_pages(args[args.index("--pages") + 1]) if verb in ("single", "dual") and "--pages" in args else None   # 前版 run 的 --pages 1|all|1-2 原樣交前版
    if verb == "plugins":
        P = plugins()
        err = P.pop("_errors")
        for k, d in sorted(P.items()):
            print(f"  {k:<24} {d['method']:<10} {'/'.join(d['tasks']):<16} {d['source']}")
        print(f"[{TAG}] 插件 {len(P)} 支 · 插件檔 {len(plugin_files())} · 載不起來 {len(err)} {err or ''}")
        return 1 if err else 0
    if verb == "libs":
        rep = panorama()
        p = write_panorama(rep)
        if "--json" in args:
            print(json.dumps({k: v for k, v in rep.items() if k != "rows"} | {"rows": rep["rows"]}, ensure_ascii=False, indent=1))
        else:
            for r in rep["rows"]:
                print(f"  {r['lamp']:<6} {r['lib']:<16} {'OCR' if r['ocr'] else '非OCR':<5} 單跑 {len(r['plugins'])} · 互核夥伴 {r['dual_partners']:>2} · "
                      f"引擎 {len(r['engines']):>2} · 本機 {'在' if r['installed_here'] else '缺'} · {','.join(r['plugins'])[:60]}")
            c = rep["counts"]
            print(f"[{TAG}] libs {rep['lamp']} · 函式庫 {rep['libs']} · 插件 {rep['plugins']} · {rep['methods']} · "
                  f"應掃 {c['應掃']} · 已掃 {c['已掃']} · 略過 {len(c['略過'])} · 缺單跑 {rep['missing_individual']} · 沒夥伴 {rep['no_dual_partner']} · "
                  f"插件層沒配對(資訊){rep['plugins_without_partner']} · {p}")
        return {"GREEN": 0, "YELLOW": 2}.get(rep["lamp"], 1)
    if verb == "single" and len(args) > 1 and given:
        r = single(args[1], given[0], task, {"pages": pages} if pages else None)
        res = save_result(r)
        print(json.dumps(_summary(r) | {"result": str(res) if res else None, "artifacts": r.get("artifacts") or []}, ensure_ascii=False))
        return 0 if r.get("state") == "EXTRACTED_UNVERIFIED" else 2 if r.get("state") in ("UNAVAILABLE", "EMPTY") else 1
    if verb == "dual" and len(args) > 2 and given:
        r = dual(args[1], args[2], given[0], task or "text", {"pages": pages} if pages else None)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["xcheck"].get("state") == "AGREE" else 2
    if verb == "registry":
        r = registry(apply="--apply" in args)
        print(json.dumps(r, ensure_ascii=False))
        return 0
    if verb == "run":
        ensure_registered()                                    # 前版 run 從 RUNTIME 取積木:先掛上
    return PRIOR.main(args)


def selftest() -> int:
    import contextlib
    import io
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print(f"=== {TAG} 自測(零網路 · 暫存夾造插件檔 / PDF / 名冊)===", flush=True)
    skips = []
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc0 = PRIOR.selftest()
        chk("① 直接前版 v0100 自測過(整條前版原封不動)", rc0 == 0, buf.getvalue()[-240:])
    except ModuleNotFoundError as exc:                       # 前版自測要的件本機沒有 = 略過(黃,不是綠;主機複驗)
        skips.append(f"① 前版自測要 {exc.name},本機缺(主機複驗)")
        print("  [SKIP] " + skips[-1], flush=True)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        fx = td / "functional modules" / "VRN"
        fx.mkdir(parents=True)
        tmpl = ("PLUGINS = {}\n"
                "def _mk(k, tasks, ocr, text):\n"
                "    def call(task, pdf, work, config=None, run_cli=None):\n"
                "        if task not in tasks:\n"
                "            return {'plugin_id': k, 'state': 'ERROR', 'light': 'RED', 'error': 'Unsupported'}\n"
                "        return {'plugin_id': k, 'task': task, 'state': 'EXTRACTED_UNVERIFIED', 'light': 'YELLOW', 'text': text,\n"
                "                'tables': [{'rows': [['a', '1'], ['b', '2']]}] if task == 'tables' else [], 'metadata': {}}\n"
                "    PLUGINS[k] = {'plugin_id': k, 'mode': 'SINGLE', 'categories': ('TEXT',), 'tasks': tuple(tasks), 'ocr': ocr,\n"
                "                  'description': k, 'call': call, 'version': '0.1.0'}\n"
                "def get_plugins():\n    return PLUGINS\n")
        (fx / "VRN_AlphaPlugins_v0100.py").write_text(tmpl + "_mk('a.one', ['text', 'tables'], False, 'Revenue 2025 grew 12 percent')\n"
                                                      "_mk('a.two', ['text'], False, 'Revenue 2025 grew 12 percent')\n", encoding="utf-8")
        (fx / "VRN_AlphaPlugins_v0099.py").write_text("raise SystemExit('舊版不該被載')\n", encoding="utf-8")
        (fx / "VRN_BetaPlugins_v0100.py").write_text(tmpl + "_mk('b.ocr', ['text', 'tables'], True, 'totally different words here')\n"
                                                     "_mk('b.solo', ['images'], False, '')\n", encoding="utf-8")
        (fx / "VRN_ENG900_Fake_v0100.py").write_text("import fitz\nimport camelot\nfrom pdfminer.high_level import extract_text\n", encoding="utf-8")
        P = plugins(fx)
        chk("② 自動收插件檔:每個 VRN_*Plugins 家族只取尾版 · 新插件檔不用改中樞就被收", sorted(k for k in P if k != "_errors") == ["a.one", "a.two", "b.ocr", "b.solo"]
            and not P["_errors"] and P["b.ocr"]["method"] == "OCR_BASIC", sorted(P))
        pdf = td / "x.pdf"
        pdf.write_bytes(b"%PDF-1.4\n%fixture\n")
        d1 = dual("a.one", "a.two", pdf, "text", folder=fx)
        d2 = dual("a.one", "b.ocr", pdf, "text", folder=fx)
        d3 = dual("a.one", "b.ocr", pdf, "tables", folder=fx)
        d4 = dual("a.one", "b.solo", pdf, "text", folder=fx)
        chk("③ 任兩支互核:同文字 AGREE(ENG082 xcheck)· 不同文字 DISAGREE · 表格比表數 + 格值 · 一邊不支援 = SINGLE(不冒充互核)",
            d1["xcheck"]["state"] == "AGREE" and d2["xcheck"]["state"] == "DISAGREE" and d3["xcheck"]["state"] == "AGREE"
            and d4["xcheck"]["state"] == "SINGLE", (d1["xcheck"], d2["xcheck"], d3["xcheck"], d4["xcheck"]))
        rep = panorama(fx, book={"providers": [{"id": "ext.camelot", "kind": "external"}]})
        rows = {r["lib"]: r for r in rep["rows"]}
        chk("④ 全景:引擎語法樹匯入的擷取庫(pymupdf · camelot · pdfminer)沒有單跑插件 = 紅並點名;有插件有夥伴 = 綠;沒夥伴 = 黃;三數對得上",
            rep["lamp"] == "RED" and {"pymupdf", "camelot", "pdfminer"} <= set(rep["missing_individual"])
            and rows["one"]["lamp"] == "GREEN" and rows["solo"]["lamp"] == "YELLOW" and rows["camelot"]["in_hub_book"]
            and rep["counts"]["應掃"] == rep["counts"]["已掃"] + len(rep["counts"]["略過"]), (rep["missing_individual"], rep["counts"]))
        reg = td / "reg"
        reg.mkdir()
        (reg / "VIA_LayoutPlugins_Registry_v0102.json").write_text(json.dumps({"version": "v0102", "contract": "C", "apply": 0, "plugins": [
            {"plugin_id": "a.one", "central_id": "X-1", "container_check": "IMPORT_OK", "dependencies": ["one-cli"]}]}), encoding="utf-8")
        r1 = registry(False, fx, reg)
        r2 = registry(True, fx, reg)
        new = json.loads((reg / "VIA_LayoutPlugins_Registry_v0103.json").read_text(encoding="utf-8")) if r2["written"] else {}
        r3 = registry(True, fx, reg)
        keep = next((x for x in new.get("plugins", []) if x["plugin_id"] == "a.one"), {})
        chk("⑤ 名冊自動出版:乾跑不寫 · --apply 出下一版(舊列欄照留 · 新插件補列 · dual 段)· 內容沒變就不再出版(冪等)",
            r1["written"] is None and r2["written"] == "VIA_LayoutPlugins_Registry_v0103.json" and r3["written"] is None and not r3["changed"]
            and keep.get("central_id") == "X-1" and keep.get("container_check") == "IMPORT_OK" and keep.get("dependencies") == ["one-cli"]
            and r2["new"] == ["a.two", "b.ocr", "b.solo"] and new["dual"]["text"]["pairs"] == 3, (r1, r2, r3))
        PRIOR.RUNTIME.clear()
        n = auto_register(fx)
        real_book = PRIOR._BOOK
        PRIOR._BOOK = {"plans": {"tab": {"table": "plugin.a.one"}, "both": {"table": "plugin.a.one", "text": "plugin.a.one"}}, "providers": []}
        try:
            r_tab = PRIOR.RUNTIME["plugin.a.one"]["fn"](pdf, {"plan": "tab"})
            r_both = PRIOR.RUNTIME["plugin.a.one"]["fn"](pdf, {"plan": "both"})
        finally:
            PRIOR._BOOK = real_book
        two = td / "two.pdf"
        try:
            from pypdf import PdfWriter
            w2 = PdfWriter()
            w2.add_blank_page(width=200, height=200)
            w2.add_blank_page(width=200, height=300)
            with two.open("wb") as fh:
                w2.write(fh)
            (fx / "VRN_GammaPlugins_v0100.py").write_text(
                "from pathlib import Path\nPLUGINS = {}\n"
                "def call(task, pdf, work, config=None, run_cli=None):\n"
                "    from pypdf import PdfReader\n"
                "    art = Path(work) / 'img.bin'\n"
                "    art.write_bytes(b'x')\n"
                "    return {'plugin_id': 'g.legacy', 'state': 'EXTRACTED_UNVERIFIED', 'text': 'x', 'artifacts': [str(art)],\n"
                "            'metadata': {'pages_seen': len(PdfReader(str(pdf)).pages), 'cfg': config}}\n"
                "PLUGINS['g.legacy'] = {'plugin_id': 'g.legacy', 'tasks': ('text',), 'categories': ('TEXT',), 'call': call, 'description': 'g'}\n"
                "def get_plugins():\n    return PLUGINS\n", encoding="utf-8")
            rg = single("g.legacy", two, "text", {"pages": [2]}, folder=fx, out_root=td / "out")
            ok_g = rg["metadata"]["pages_seen"] == 1 and rg["metadata"]["cfg"] is None and rg.get("page_subset") == [2] \
                and all(Path(a).is_file() for a in rg["artifacts"]) and str(td / "out" / "single") in rg["artifacts"][0]
        except ImportError:
            ok_g, rg = False, {"error": "pypdf 缺"}
        try:
            PRIOR.RUNTIME.clear()
            auto_register(fx)
            rb2 = PRIOR.RUNTIME["plugin.g.legacy"]["fn"](two, {"plan": "none", "pages": [2]})
            ok_rb = rb2["text"]["metadata_keys"] == 2
            got_pages = call_plugin("g.legacy", plugins(fx)["g.legacy"], "text", two, td / "cp", {"pages": [2]})["metadata"]["pages_seen"]
            PRIOR.RUNTIME.clear()
            auto_register(fx)                                  # 還原給後面的 ⑥ 用
        except Exception as exc:  # noqa: BLE001  自測照實記
            ok_rb, got_pages = False, repr(exc)
        m1 = compare("metadata", {"state": "EXTRACTED_UNVERIFIED", "metadata": {"pages": 1, "info": "A"}},
                     {"state": "EXTRACTED_UNVERIFIED", "metadata": {"pages": 999, "info": "B"}})
        m2 = compare("metadata", {"state": "EXTRACTED_UNVERIFIED", "metadata": {"pages": 2, "info": "A "}},
                     {"state": "EXTRACTED_UNVERIFIED", "metadata": {"pages": 2, "info": "a"}})
        chk("⑥f 計畫積木叫舊插件也先切頁(共用 call_plugin)· metadata 互核比共有欄的值:值衝突 = DISAGREE、值一致 = AGREE(PR 828 Codex P2 ×2)",
            ok_rb and got_pages == 1 and m1["state"] == "DISAGREE" and m1["conflict_keys"] == ["info", "pages"] and m2["state"] == "AGREE",
            (ok_rb, got_pages, m1, m2))
        chk("⑥e 舊插件(不讀 config['pages'])由中樞在邊界先切頁 · single 預設落在 OUT/single(產物路徑回來還在)(PR 828 Codex P2 ×2)",
            ok_g, rg.get("metadata") or rg.get("error"))
        real_single = globals()["single"]
        try:
            globals()["single"] = lambda *a, **k: {"plugin_id": "x", "state": "EXTRACTED_UNVERIFIED", "text": "full text 42",
                                                   "tables": [{"rows": [["a"]]}], "artifacts": [str(td / "img.bin")], "work_dir": str(td / "sw")}
            buf2 = io.StringIO()
            with contextlib.redirect_stdout(buf2):
                rc_s = main(["single", "x", "--in", str(pdf)])
        finally:
            globals()["single"] = real_single
        line = json.loads(buf2.getvalue().strip().splitlines()[-1])
        saved = json.loads(Path(line["result"]).read_text(encoding="utf-8")) if line.get("result") else {}
        chk("⑥g single 指令把完整結果落成 result.json 並印出路徑與產物路徑(不只印計數;PR 828 Codex P2)",
            rc_s == 0 and saved.get("text") == "full text 42" and saved.get("tables") and line["artifacts"] == [str(td / "img.bin")], line)
        cfgs = []
        aware = {"tasks": ("text",), "source": "VRN_PyLibPlugins_v0100.py", "call": lambda t, p, w, c, r: cfgs.append(c) or {"state": "EXTRACTED_UNVERIFIED"}}
        rb = run_brick("plugin.x", aware, pdf, {"plan": "none", "pages": [2]})
        rb0 = run_brick("plugin.x", aware, pdf, {"plan": "none"})
        chk("⑥d 正式計畫選的頁(ko['pages'])照樣交給插件;沒選頁 = 不帶設定(整份)(PR 828 Codex P2)",
            cfgs == [{"pages": [2]}, None] and list(rb) == ["text"] and list(rb0) == ["text"], cfgs)
        chk("⑥ 自動註冊成中樞積木(task → 階段;預設計畫不點名就不跑)· 計畫在 table 階段點名就跑 tables、兩階段都點名就兩個都跑(PR 828 Codex P2)",
            n == 4 and PRIOR.RUNTIME["plugin.a.one"]["stages"] == ["table", "text"] and list(r_tab) == ["tables"]
            and r_tab["tables"]["tables"] == 1 and sorted(r_both) == ["tables", "text"], (PRIOR.RUNTIME["plugin.a.one"]["stages"], r_tab, r_both))
        PRIOR.RUNTIME.clear()
        seen, real_main, real_ens = [], PRIOR.main, globals()["ensure_registered"]
        try:
            PRIOR.main = lambda a: 0
            globals()["ensure_registered"] = lambda folder=HERE: seen.append("reg") or 0
            main(["run", "--in", str(pdf)])
        finally:
            PRIOR.main, globals()["ensure_registered"] = real_main, real_ens
        _REG["done"] = False
        n1, n2 = ensure_registered(fx), ensure_registered(fx)
        got = []
        try:
            PRIOR.main = lambda a: got.append(a) or 0
            globals()["ensure_registered"] = lambda folder=HERE: 0
            rc_all = main(["run", "--in", str(pdf), "--pages", "all"])
            rc_rng = main(["run", "--in", str(pdf), "--pages", "1-2"])
        finally:
            PRIOR.main, globals()["ensure_registered"] = real_main, real_ens
        chk("⑥c 正式路徑會自動註冊:run 動詞先掛積木 · ensure_registered 只掛一次 · 前版 run 的 --pages all / 1-2 原樣交前版 · single / dual 的頁碼支援 1,3 · 2-4(PR 828 Codex P2)",
            seen == ["reg"] and n1 == len(plugins(fx)) - 1 and n2 == 0 and "plugin.b.ocr" in PRIOR.RUNTIME and rc_all == 0 and rc_rng == 0
            and got[0][-1] == "all" and got[1][-1] == "1-2" and parse_pages("1,3-4") == [1, 3, 4] and parse_pages("all") is None,
            (seen, n1, n2, got))
        PRIOR.RUNTIME.clear()
        _REG["done"] = False
        out = bounded_runner([sys.executable, "-c", "print('hub-ok')"], td, {"timeout_seconds": 60})
        oc = compare("objects", {"state": "EXTRACTED_UNVERIFIED", "metadata": {"objects": 12}},
                     {"state": "EXTRACTED_UNVERIFIED", "metadata": {"objects_raw": json.dumps([{"id": i} for i in range(12)])}})
        chk("⑥b 有界 runner 照插件契約回 stdout 字串(落 stdout.log / stderr.log)· objects 互核比物件數(lopdf 原始 JSON 也數得出)",
            out.strip() == "hub-ok" and (td / "stderr.log").is_file() and oc["state"] == "AGREE", (out, oc))
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    body = src.split("def selftest", 1)[0]
    consts = [n.value for n in ast.walk(ast.parse(body)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]   # 自測夾具名不算
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    chk("⑦ 尾版保有前版公開名稱(TAILAPI)· 前版靠 glob(不釘檔名)",
        all(getattr(sys.modules[__name__], n, None) is not None for n in names)
        and not any(re.search(r"_v\d{4}\.py", c) for c in consts), f"{len(names)} 支")
    chk("⑧ 第 3 行標記 · 加速器真匯入且載到(VIA_ACCEL is not None)· 零網路匯入 · 不用 TA-Lib · 不設同意閘 · 不替別的系統設入口旗標",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib", "httpx"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src)
        and not re.search(r"environ(?:\[[\"']VIA_FROM_(VCGC|VDFSM)[\"']\]\s*=|\.setdefault\([\"']VIA_FROM_)", body))
    print(f"  [計] {TAG} 本版 {'PASS' if all(ok) else 'FAIL'} · {sum(ok)}/{len(ok)}" + (f" · SKIP {len(skips)}(黃:{';'.join(skips)})" if skips else ""), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
