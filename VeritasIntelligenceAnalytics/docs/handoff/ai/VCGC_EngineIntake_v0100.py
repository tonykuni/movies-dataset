#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_EngineIntake v0100 — 下載件(檔 · 夾 · zip)的引擎清點 + 注入檢視 + AST 類別分類 + 模塊化計畫(只讀)。

操作員 2026-12-11:「用 vcgc 工具去清點並模塊化這些 NLP 引擎,情景是檢視注入 AST 類別分類 …
一個 PS TO HANDLE ALL 20 個加速器 動態進度條 不卡斷」。
缺口:DeployCheck 只比「有沒有部署」、ModuFuse plan 只吃一個 import 根、注入器只會寫不會出盤點表 → 本檔把這幾件事串成一個只讀動詞。
規則正本 = 冊 `VCGC_EngineIntake_SSOT` 尾版(supportive modules/registry):十五類關鍵字 · 情景提示 · 橋標記 · 上限。

做什麼(每一支 .py;zip 在記憶體裡讀成員,巢狀 zip 最多兩層;不執行、不寫回、不解壓到來源旁):
  ① 清點    來源 · 家族(去版號 / (1) / _sha)· 版號 · 正規化雜湊(去 BOM · CRLF → LF)· 行數
  ② 注入    加速器橋 REAL(有標記且語法樹真的匯入 VIA_SuperAccel_Module)/ MARKER_ONLY / IMPORT_ONLY(只匯入沒標記 = 沒注入)/ NONE;網路橋同理;
            MOPS 檔(名稱或字串常值,用語法樹判)掛網路橋 = 紅;import talib = 紅
  ③ AST 分類 類別 · 函式 · 匯入 → 十五類打分,取主類別(每支檔一類,每個類別也各一類);情景(nlp)命中另記
  ④ 對倉    同內容已在倉 = SAME · 倉裡同家族有較新版 = REPO_NEWER · 這批較新 = NEWER · 同版號內容不同 = CONFLICT(黃)· 倉裡沒有 = NEW
  ⑤ 模塊化  家族取尾版 · 完全重複的檔 · 跨檔同一個函式(語法樹雜湊相同 → 可抽成共用模組)· 同名不同內容(分岔)·
            依主類別排出建議模組
燈:紅 = 語法剖不過 · TA-Lib · MOPS 掛網路橋 · zip 讀不到;黃 = 沒有真加速器橋 · 只有標記 · 倉裡沒有(NEW / NEWER)· 有分岔;
    綠 = 已在倉(SAME / REPO_NEWER)且橋在;灰 = 非程式檔(只清點)。
輸出:VIA_Reports/vcgc/intake/INTAKE_latest.{json,html} + paste 包(≤ 60 行,末行 NEXT:);進度在 stderr 印 `[PROGRESS:NN%] ACCnn …`
(12-08 PS 進度條範本)。零網路 · 不碰 TA-Lib · 不讀寫同意閘;能離開本機的只有結構(檔名 · 名稱 · 雜湊),不含內文。
用法:run --src <檔|夾|zip> … [--list <清單檔>] [--scenario nlp] [--repo <倉的 VeritasIntelligenceAnalytics>] [--out <夾>] [--open]
      --selftest
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(graceful;執行時載得到才算) =====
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

import argparse
import ast
import hashlib
import html
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve()
VIA = HERE.parents[3]
REG = VIA / "supportive modules" / "registry"
TAG = "VCGC_EngineIntake v0100"
BOOK_STEM = "VCGC_EngineIntake_SSOT"
LAMPS = ("GREEN", "YELLOW", "RED", "GRAY")
VER_RX = re.compile(r"(?:[_-]v(\d{4})|[_-]v(\d+(?:[._]\d+){1,3}))$", re.I)
NOISE_RX = re.compile(r"(\s*\(\d+\)|_sha[0-9a-f]{8,}|[_-]FINAL|[_-]bundle|[_-]latest)$", re.I)
ACC = ("ACC01_AST", "ACC07_PANO", "ACC08_SSOT", "ACC10_CLUSTER", "ACC12_SYNC", "ACC13_ROLLBACK", "ACC15_ORDER", "ACC09_MATRIX")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


def load_book(reg: Path = REG) -> dict:
    xs = sorted(reg.glob(BOOK_STEM + "_v*.json"), key=_vnum)
    if not xs:
        raise FileNotFoundError(f"找不到 {BOOK_STEM}_v*.json({reg})")
    d = json.loads(xs[-1].read_text(encoding="utf-8"))
    d["_path"] = xs[-1].name
    return d


def progress(pct: float, msg: str) -> None:
    print(f"[PROGRESS:{max(0, min(100, int(pct))):d}%] {msg}", file=sys.stderr, flush=True)


def norm_bytes(raw: bytes) -> bytes:
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    return raw.replace(b"\r\n", b"\n")


def family_of(name: str) -> tuple[str, str]:
    """檔名 → (家族, 版號字串)。去 .py / .zip、(1) 複本、_sha、FINAL / bundle 後綴,再拆版號。"""
    stem = re.sub(r"\.(py|zip|json|md|txt|ps1)$", "", name, flags=re.I)
    for _ in range(3):
        stem = NOISE_RX.sub("", stem)
    m = VER_RX.search(stem)
    if not m:
        return stem, ""
    ver = m.group(1) or m.group(2).replace("_", ".")
    return stem[:m.start()], ver


FETCH_LIBS = ["requests", "httpx", "aiohttp", "urllib3", "httplib2", "pycurl", "websocket", "websockets", "selenium", "playwright", "scrapy",
              "urllib.request", "http.client", "ftplib"]


def family_key(label: str, name: str) -> tuple[str, str]:
    """兩邊(下載件 · 倉)同一套家族鍵:沒版號的套件內模組(__init__ · cli …)以「上層夾/名」當家族。"""
    fam, ver = family_of(name)
    if not ver:
        parts = re.split(r"[!/\\]", label)
        parent = parts[-2] if len(parts) > 1 else ""
        fam = f"{parent}/{fam}" if parent else fam
    return fam, ver


def _ver_key(v: str) -> tuple:
    return tuple(int(x) for x in re.findall(r"\d+", v)) if v else ()


# ---------------------------------------------------------------- 展開來源(只讀)
def iter_items(src: Path, book: dict, errors: list):
    """產生 (顯示路徑, 檔名, bytes 或 None)。夾走 os.walk;zip 在記憶體讀成員(巢狀兩層)。"""
    lim = book["limits"]
    skip = set(book["skip_dirs"])
    keep = set(book["code_ext"]) | set(book["inventory_ext"]) | {".zip"}

    def from_zip(label: str, data: bytes, depth: int):
        try:
            z = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile as ex:
            errors.append({"src": label, "why": f"zip 讀不到:{ex}"})
            yield (label, Path(label).name, None)
            return
        n = 0
        for info in z.infolist():
            if info.is_dir() or any(p in skip for p in info.filename.split("/")):
                continue
            n += 1
            if n > lim["max_zip_members"]:
                errors.append({"src": label, "why": f"zip 成員超過 {lim['max_zip_members']},其餘沒讀"})
                break
            ext = Path(info.filename).suffix.lower()
            if ext not in keep:
                continue
            if info.file_size > lim["max_py_bytes"] and ext != ".zip":
                yield (f"{label}!{info.filename}", Path(info.filename).name, None)
                continue
            member = f"{label}!{info.filename}"
            if ext == ".zip" and depth >= lim["nested_zip_depth"]:
                errors.append({"src": member, "why": f"巢狀 zip 超過 {lim['nested_zip_depth']} 層,沒展開(清點不完整)"})
                yield (member, Path(info.filename).name, None)
                continue
            try:
                raw = z.read(info)
            except (zipfile.BadZipFile, OSError, RuntimeError, ValueError, EOFError) as ex:   # 壞 CRC · 加密 · 截斷
                errors.append({"src": member, "why": f"zip 成員讀不到:{ex}"})
                yield (member, Path(info.filename).name, None)
                continue
            if ext == ".zip":
                yield from from_zip(member, raw, depth + 1)
            else:
                yield (f"{label}!{info.filename}", Path(info.filename).name, raw)

    if src.is_file():
        if src.suffix.lower() == ".zip":
            try:
                yield from from_zip(str(src), src.read_bytes(), 1)
            except (OSError, zipfile.BadZipFile) as ex:
                errors.append({"src": str(src), "why": f"讀不到:{ex}"})
        else:
            try:
                yield (str(src), src.name, src.read_bytes() if src.stat().st_size <= lim["max_py_bytes"] else None)
            except OSError as ex:
                errors.append({"src": str(src), "why": f"讀不到:{ex}"})
        return
    if not src.is_dir():
        errors.append({"src": str(src), "why": "來源不在"})
        return
    n = 0
    for root, dirs, files in os.walk(src, onerror=lambda e: errors.append({"src": str(getattr(e, 'filename', src)), "why": f"夾走不進:{e}"})):
        dirs[:] = [d for d in dirs if d not in skip]
        for f in files:
            p = Path(root) / f
            if p.suffix.lower() not in keep:
                continue
            n += 1
            if n > lim["max_files"]:
                errors.append({"src": str(src), "why": f"檔數超過 {lim['max_files']},其餘沒讀"})
                return
            yield from iter_items(p, book, errors)


# ---------------------------------------------------------------- 單檔分析
def analyze_py(raw: bytes, name: str, book: dict, scenario: str | None) -> dict:
    text = norm_bytes(raw).decode("utf-8", errors="replace")
    out = {"lines": text.count("\n") + 1, "classes": [], "functions": [], "imports": [], "fn_hash": {}, "syntax": None}
    try:
        tree = ast.parse(text)
    except SyntaxError as ex:
        out["syntax"] = f"L{ex.lineno}: {ex.msg}"
        return out
    imports, strings, names = set(), [], []
    qual = set()                                                  # 完整點路徑:urllib.request · http.client …
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imports.update(a.name.split(".")[0] for a in n.names)
            qual.update(a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            imports.add(n.module.split(".")[0])
            qual.add(n.module)
            qual.update(f"{n.module}.{a.name}" for a in n.names)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 300:
            strings.append(n.value)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(n.name)
    for n in tree.body:
        if isinstance(n, ast.ClassDef):
            out["classes"].append({"name": n.name, "methods": [m.name for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]})
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out["functions"].append(n.name)
            out["fn_hash"][n.name] = fn_fingerprint(n)
    out["imports"] = sorted(imports)
    b = book["bridges"]

    def bridge(key):
        has_mark = b[key]["marker"] in text
        real = any(imp == t or imp.startswith(t + "_") for imp in imports for t in b[key]["imports"])   # 版號形也算:VeritasAegisNexus_v1652 · SUP_MDL740_…
        if has_mark and real:
            return "REAL"
        return "MARKER_ONLY" if has_mark else ("IMPORT_ONLY" if real else "NONE")
    out["accel"], out["net"] = bridge("accel"), bridge("net")
    low_names = [x.lower() for x in names] + [name.lower()]
    out["mops"] = any(m in x for m in b["mops"]["names"] for x in low_names) or any(h in s for h in b["mops"]["hosts"] for s in strings)
    out["talib"] = any(i in imports for i in b["talib"]["imports"])
    libs = b["net"].get("fetch_libs", FETCH_LIBS)
    out["fetch"] = sorted({lib for lib in libs for q in (qual | imports) if q == lib or q.startswith(lib + ".")})   # 對外擷取函式庫(語法樹匯入,含標準庫 urllib.request · http.client)
    doc = (ast.get_docstring(tree) or "")[:600].lower()
    bag = " ".join(low_names + [i.lower() for i in imports] + [doc])
    scores = []
    for c in book["categories"]:
        hit = [k for k in c["kw"] if k.lower() in bag]
        scores.append((len(hit), c["key"], hit))
    if scenario and scenario in book.get("scenarios", {}):   # 情景命中加權到「分析與 NLP」(情景 = NLP 引擎時,它的主類別才不被 argparse 之類的設定字拉走)
        sc = book["scenarios"][scenario]
        sh = len({i for i in imports if i in sc["hint_imports"]} | {h for h in sc["hint_names"] if h in bag})
        scores = [(s + (sh if k == "analytics_nlp" else 0), k, hit) for s, k, hit in scores]
    scores.sort(key=lambda x: -x[0])
    out["category"] = scores[0][1] if scores[0][0] else "utility"
    out["category_hits"] = scores[0][2]
    out["category_scores"] = {k: s for s, k, _ in scores if s}
    out["class_category"] = {}
    for c in out["classes"]:
        cb = " ".join([c["name"].lower()] + [m.lower() for m in c["methods"]])
        best = max(((sum(1 for k in cc["kw"] if k.lower() in cb), cc["key"]) for cc in book["categories"]), default=(0, "utility"))
        out["class_category"][c["name"]] = best[1] if best[0] else out["category"]
    if scenario and scenario in book.get("scenarios", {}):
        sc = book["scenarios"][scenario]
        out["scenario_hits"] = sorted({i for i in imports if i in sc["hint_imports"]} | {h for h in sc["hint_names"] if h in bag})
    return out


# ---------------------------------------------------------------- 對倉
def fn_fingerprint(n) -> str:
    """函式指紋:節點型別(def/async def)+ 簽名(含預設值)+ 裝飾器 + 回傳註記 + 本體;不含名字與行號。"""
    parts = [type(n).__name__,
             ast.dump(n.args, annotate_fields=False, include_attributes=False),
             "|".join(ast.dump(d, annotate_fields=False, include_attributes=False) for d in n.decorator_list),
             ast.dump(n.returns, annotate_fields=False, include_attributes=False) if n.returns is not None else "",
             ast.dump(ast.Module(body=n.body, type_ignores=[]), annotate_fields=False, include_attributes=False)]
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()[:16]


def repo_index(repo_via: Path | None) -> dict:
    """倉內 .py:正規化雜湊集合 + 家族 → 最大版號。"""
    idx = {"sha": set(), "fam": {}, "vers": defaultdict(set), "root": str(repo_via) if repo_via else None, "files": 0}
    if not repo_via or not repo_via.is_dir():
        return idx
    files = []
    try:
        top = subprocess.run(["git", "-C", str(repo_via), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=30)
        if top.returncode == 0:
            ls = subprocess.run(["git", "-C", str(repo_via), "ls-files", "-z", "--", "*.py"], capture_output=True, timeout=120)
            files = [repo_via / Path(x.decode("utf-8", "replace")) for x in ls.stdout.split(b"\0") if x]
    except (OSError, subprocess.SubprocessError):
        files = []
    if not files:
        files = [p for p in repo_via.rglob("*.py") if "_archive" not in p.parts and "__pycache__" not in p.parts]
    for k, p in enumerate(files):
        if k % 500 == 0:
            progress(2 + 8 * k / max(1, len(files)), f"ACC05_TOPO 對倉索引 {k}/{len(files)}")
        try:
            idx["sha"].add(hashlib.sha256(norm_bytes(p.read_bytes())).hexdigest())
        except OSError:
            continue
        fam, ver = family_key(p.as_posix(), p.name)
        idx["vers"][fam].add(_ver_key(ver))
        if _ver_key(ver) > _ver_key(idx["fam"].get(fam, "")) or fam not in idx["fam"]:
            idx["fam"][fam] = ver
        idx["files"] += 1
    return idx


# ---------------------------------------------------------------- 主流程
def run(srcs: list, scenario: str | None = "nlp", repo_via: Path | None = None, reg: Path = REG) -> dict:
    book = load_book(reg)
    errors, rows = [], []
    progress(2, f"{ACC[2]} 讀規則冊 {book['_path']}")
    idx = repo_index(repo_via)
    progress(10, f"{ACC[4]} 對倉索引 {idx['files']} 支 .py")
    total = max(1, len(srcs))
    for i, s in enumerate(srcs):
        src = Path(s).expanduser()
        progress(10 + 70 * i / total, f"{ACC[0]} 清點 {src.name}")
        for label, name, raw in iter_items(src, book, errors):
            ext = Path(name).suffix.lower()
            fam, ver = family_key(label, name)
            r = {"source": str(src), "item": label, "name": name, "ext": ext, "family": fam, "version": ver}
            if raw is None:
                if label.endswith(".zip"):
                    r.update(lamp="RED", why="讀不到 / 沒展開(只記名)")
                elif ext in book["code_ext"]:
                    r.update(lamp="YELLOW", why="太大沒剖析(清點不完整:橋 · 對倉都沒查)")
                else:
                    r.update(lamp="GRAY", why="太大(只記名)")
                rows.append(r)
                continue
            r["sha"] = hashlib.sha256(norm_bytes(raw)).hexdigest()
            if ext not in book["code_ext"]:
                r.update(lamp="GRAY", why="非程式檔(只清點)", bytes=len(raw))
                rows.append(r)
                continue
            a = analyze_py(raw, name, book, scenario)
            r.update({k: v for k, v in a.items()})
            if idx["root"]:
                if r["sha"] in idx["sha"]:
                    r["repo"] = "SAME"
                elif fam in idx["fam"] and _ver_key(ver) in idx["vers"].get(fam, ()):
                    r["repo"] = "CONFLICT"                                   # 同家族同版號、內容不同 → 要人看
                    r["repo_tail"] = idx["fam"][fam]
                elif fam in idx["fam"]:
                    r["repo"] = "REPO_NEWER" if _ver_key(idx["fam"][fam]) > _ver_key(ver) else "NEWER"
                    r["repo_tail"] = idx["fam"][fam]
                else:
                    r["repo"] = "NEW"
            else:
                r["repo"] = "NO_REPO"
            reds = []
            if a["syntax"]:
                reds.append("語法剖不過 " + a["syntax"])
            if a.get("talib"):
                reds.append("import talib")
            if a.get("mops") and a.get("net") != "NONE":
                reds.append("MOPS 檔掛了網路橋")
            yel = []
            if not a["syntax"] and a.get("accel") != "REAL":
                yel.append("加速器橋 " + a.get("accel", "NONE"))
            if a.get("fetch") and not a.get("mops") and a.get("net") != "REAL":
                yel.append("對外擷取(" + "/".join(a["fetch"][:3]) + ")沒掛網路橋 " + a.get("net", "NONE"))
            if r["repo"] in ("NEW", "NEWER"):
                yel.append("倉裡沒有這版(" + r["repo"] + ")")
            elif r["repo"] == "NO_REPO":
                yel.append("沒對倉(NO_REPO · 比對不完整)")
            elif r["repo"] == "CONFLICT":
                yel.append("同版號內容不同(CONFLICT)· 要人看")
            r["lamp"] = "RED" if reds else ("YELLOW" if yel else "GREEN")
            r["why"] = " · ".join(reds or yel) or "已在倉 · 橋在"
            rows.append(r)
    progress(82, f"{ACC[3]} 分群:家族 · 重複 · 共用函式")
    plan = modular_plan(rows, book)
    for r in rows:
        if r.get("ext") == ".py" and r["lamp"] == "GREEN" and r["name"] in plan["divergent_files"]:
            r.update(lamp="YELLOW", why="同名函式在別支內容不同(分岔)")
    counts = {k: sum(1 for r in rows if r["lamp"] == k) for k in LAMPS}
    py = [r for r in rows if r.get("ext") == ".py"]
    summary = {
        "files": len(rows), "py": len(py), "syntax_fail": sum(1 for r in py if r.get("syntax")),
        "accel": {k: sum(1 for r in py if r.get("accel") == k) for k in ("REAL", "MARKER_ONLY", "IMPORT_ONLY", "NONE")},
        "net": {k: sum(1 for r in py if r.get("net") == k) for k in ("REAL", "MARKER_ONLY", "IMPORT_ONLY", "NONE")},
        "mops_net_violation": sum(1 for r in py if r.get("mops") and r.get("net") != "NONE"),
        "talib": sum(1 for r in py if r.get("talib")),
        "repo": {k: sum(1 for r in py if r.get("repo") == k) for k in ("SAME", "REPO_NEWER", "NEWER", "CONFLICT", "NEW", "NO_REPO")},
        "category": {c["key"]: sum(1 for r in py if r.get("category") == c["key"]) for c in book["categories"]},
        "scenario_hit_files": sum(1 for r in py if r.get("scenario_hits")),
    }
    lamp = "RED" if counts["RED"] or errors else ("YELLOW" if counts["YELLOW"] else "GREEN")
    progress(95, f"{ACC[7]} 矩陣頁與 paste 包")
    return {"tool": TAG, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "book": book["_path"], "scenario": scenario,
            "repo": idx["root"], "repo_files": idx["files"], "sources": [str(s) for s in srcs], "rows": rows, "errors": errors,
            "counts": counts, "summary": summary, "plan": plan, "lamp": lamp,
            "categories": [{k: c[k] for k in ("key", "zh", "en")} for c in book["categories"]],
            "accelerator": "載到" if VIA_ACCEL is not None else "沒載到(黃)"}


def modular_plan(rows: list, book: dict) -> dict:
    py = [r for r in rows if r.get("ext") == ".py" and "sha" in r and not r.get("syntax")]   # 超過大小只清點(灰),不進計畫
    fams = defaultdict(list)
    for r in py:
        fams[r["family"]].append(r)
    families = []
    for fam, rs in sorted(fams.items()):
        rs_sorted = sorted(rs, key=lambda r: _ver_key(r["version"]))
        uniq = {r["sha"] for r in rs}
        families.append({"family": fam, "copies": len(rs), "distinct": len(uniq), "tail": rs_sorted[-1]["item"],
                         "tail_version": rs_sorted[-1]["version"], "category": rs_sorted[-1].get("category"),
                         "repo": rs_sorted[-1].get("repo")})
    dup = defaultdict(list)
    for r in py:
        dup[r["sha"]].append(r["item"])
    duplicates = [v for v in dup.values() if len(v) > 1]
    by_hash, by_name = defaultdict(set), defaultdict(dict)
    for r in py:
        for fn, h in r.get("fn_hash", {}).items():
            if fn.startswith("_") or fn in ("main", "selftest"):
                continue
            by_hash[(fn, h)].add(r["family"])
            by_name[fn][h] = by_name[fn].get(h, set()) | {r["name"]}
    shared = sorted(({"function": fn, "families": sorted(fs)} for (fn, h), fs in by_hash.items() if len(fs) > 1),
                    key=lambda x: (-len(x["families"]), x["function"]))
    divergent = sorted(({"function": fn, "variants": len(v), "files": sorted(set().union(*v.values()))}
                        for fn, v in by_name.items() if len(v) > 1), key=lambda x: (-x["variants"], x["function"]))
    zh = {c["key"]: c["zh"] for c in book["categories"]}
    modules = defaultdict(list)
    for f in families:
        modules[f["category"] or "utility"].append(f["family"])
    proposals = [{"module": k, "zh": zh.get(k, k), "families": sorted(v)} for k, v in sorted(modules.items(), key=lambda kv: -len(kv[1]))]
    return {"families": families, "duplicates": duplicates, "shared_functions": shared[:200], "divergent": divergent[:200],
            "divergent_files": sorted({f for d in divergent for f in d["files"]}), "modules": proposals}


# ---------------------------------------------------------------- 輸出
STRUCT_CSS = """*{box-sizing:border-box}
body{margin:0;background:var(--vl-bg);color:var(--vl-ink);font-family:var(--vl-font-cjk);font-size:var(--vl-size-base);line-height:1.45}
header{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:8px 16px;background:var(--vl-white);border-bottom:1px solid var(--vl-border)}
header h1{margin:0;font-size:var(--vl-size-title);color:var(--vl-title);font-weight:600}.meta{margin-left:auto;color:var(--vl-muted);font-size:var(--vl-size-label);overflow-wrap:anywhere}
main{max-width:1400px;margin:0 auto;padding:10px 16px 24px}h2{margin:14px 0 6px;font-size:var(--vl-size-primary);color:var(--vl-title)}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0}.chip{padding:2px 8px;border:1px solid var(--vl-border);border-radius:999px;background:var(--vl-white);font-size:var(--vl-size-label)}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;table-layout:fixed;font-size:var(--vl-size-base)}
th,td{padding:4px 6px;border-bottom:1px solid var(--vl-border);text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{color:var(--vl-muted);font-size:var(--vl-size-label);font-weight:600}td.l{width:22px}td.n,th.n{text-align:right;font-family:var(--vl-font-mono);font-size:var(--vl-size-numeric)}
.lt{font-size:var(--vl-size-status);font-weight:600;color:var(--vl-muted)}.s{color:var(--vl-muted);font-size:var(--vl-size-label)}
code{font-family:var(--vl-font-mono);font-size:var(--vl-size-numeric)}details{margin:4px 0}summary{cursor:pointer;color:var(--vl-title);font-size:var(--vl-size-primary)}
@media(max-width:700px){th.h,td.h{display:none}}
"""


def theme(via: Path = VIA) -> dict:
    t = {"css": "", "lamp": "", "src": []}
    tails = sorted((via / "docs" / "handoff" / "ai").glob("VIA_VisualSpecLock_v*.py"), key=_vnum)
    if tails:
        try:
            spec = importlib.util.spec_from_file_location("VIA_VisualSpecLock_for_Intake", tails[-1])
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            t["css"] = m.theme_css() or ""
            t["src"].append("視覺鎖 " + tails[-1].name)
        except BaseException as ex:  # noqa: BLE001 - 視覺鎖找不到根會 SystemExit;頁面照出,色字退回瀏覽器預設
            t["src"].append(f"視覺鎖載不到({type(ex).__name__})")
    books = sorted((via / "supportive modules" / "registry").glob("VIA_UI_FormatLock_v*.json"), key=_vnum)
    if books:
        try:
            t["lamp"] = json.loads(books[-1].read_text(encoding="utf-8")).get("lamp_css", "")
            t["src"].append("燈 " + books[-1].name)
        except (OSError, ValueError) as ex:
            t["src"].append(f"燈鎖讀不到({type(ex).__name__})")
    return t


def _lamp(k: str) -> str:
    return '<span class="lamp %s"></span><span class="lt">%s</span>' % (k, k)


def to_html(res: dict, via: Path = VIA) -> str:
    e = html.escape
    th = theme(via)
    s = res["summary"]
    zh = {c["key"]: c["zh"] for c in res["categories"]}
    o = ["<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         "<title>引擎清點 · 注入 · 分類</title><style>%s\n%s\n%s</style></head><body>" % (th["css"], th["lamp"], STRUCT_CSS),
         "<header>%s<h1>引擎清點 · 注入檢視 · AST 類別分類</h1><span class='meta'>%s · 情景 %s · %s · %s</span></header><main>"
         % (_lamp(res["lamp"]), e(res["at"][:16]), e(str(res["scenario"])), e(res["book"]), e(" · ".join(th["src"]))),
         "<div class='chips'>" + "".join(f"<span class='chip'>{_lamp(k)} {res['counts'][k]}</span>" for k in LAMPS)
         + f"<span class='chip'>檔 {s['files']} · .py {s['py']} · 剖不過 {s['syntax_fail']}</span>"
         + f"<span class='chip'>加速器橋 真 {s['accel']['REAL']} · 只有標記 {s['accel']['MARKER_ONLY']} · 只有匯入 {s['accel']['IMPORT_ONLY']} · 沒有 {s['accel']['NONE']}</span>"
         + f"<span class='chip'>網路橋 真 {s['net']['REAL']} · MOPS 違規 {s['mops_net_violation']} · TA-Lib {s['talib']}</span>"
         + f"<span class='chip'>對倉 同 {s['repo']['SAME']} · 倉較新 {s['repo']['REPO_NEWER']} · 這批較新 {s['repo']['NEWER']} · 同版不同內容 {s['repo']['CONFLICT']} · 倉沒有 {s['repo']['NEW']}</span></div>"]
    if res["errors"]:
        o.append("<details open><summary>%s 讀不到 · 沒讀完 %d</summary><ul>%s</ul></details>"
                 % (_lamp("RED"), len(res["errors"]), "".join(f"<li class='s'>{e(x['src'])} — {e(x['why'])}</li>" for x in res["errors"])))
    o.append("<h2>建議模組(依主類別)</h2><div class='wrap'><table><thead><tr><th style='width:160px'>模組</th><th class='n' style='width:60px'>家族</th><th>家族</th></tr></thead><tbody>")
    for m in res["plan"]["modules"]:
        o.append(f"<tr><td>{e(m['zh'])}<div class='s'><code>{e(m['module'])}</code></div></td><td class='n'>{len(m['families'])}</td><td class='s'>{e(' · '.join(m['families']))}</td></tr>")
    o.append("</tbody></table></div>")
    o.append("<h2>逐檔(燈在第一欄)</h2><div class='wrap'><table><thead><tr><th style='width:22px'></th><th>檔</th><th style='width:120px'>家族 · 版</th>"
             "<th style='width:110px'>主類別</th><th class='h' style='width:90px'>加速器 / 網路</th><th class='h' style='width:90px'>對倉</th>"
             "<th class='h'>類別(主類別)</th><th>說明</th></tr></thead><tbody>")
    order = {"RED": 0, "YELLOW": 1, "GREEN": 2, "GRAY": 3}
    for r in sorted(res["rows"], key=lambda r: (order[r["lamp"]], r.get("family", ""), r["item"])):
        cls = " · ".join(f"{c['name']}({zh.get(r.get('class_category', {}).get(c['name']), '')})" for c in r.get("classes", [])[:8])
        o.append(f"<tr><td class='l'><span class='lamp {r['lamp']}' title='{r['lamp']}'></span></td><td>{e(r['name'])}<div class='s'>{e(r['item'][-120:])}</div></td>"
                 f"<td>{e(r.get('family', ''))}<div class='s'>{e(r.get('version') or '—')}</div></td><td>{e(zh.get(r.get('category'), r.get('ext', '')))}"
                 + (f"<div class='s'>{e(' · '.join(r.get('scenario_hits', [])[:6]))}</div>" if r.get("scenario_hits") else "")
                 + f"</td><td class='h s'>{e(r.get('accel', '—'))} / {e(r.get('net', '—'))}</td><td class='h s'>{e(r.get('repo', '—'))}</td>"
                 f"<td class='h s'>{e(cls)}</td><td class='s'>{e(r.get('why', ''))}</td></tr>")
    o.append("</tbody></table></div>")
    p = res["plan"]
    o.append(f"<details><summary>家族 {len(p['families'])} · 完全重複 {len(p['duplicates'])} 組</summary><div class='wrap'><table><thead><tr><th>家族</th>"
             "<th class='n' style='width:60px'>份</th><th class='n' style='width:60px'>不同</th><th style='width:90px'>尾版</th><th>尾版來源</th></tr></thead><tbody>")
    for f in p["families"]:
        o.append(f"<tr><td>{e(f['family'])}</td><td class='n'>{f['copies']}</td><td class='n'>{f['distinct']}</td><td>{e(f['tail_version'] or '—')}</td><td class='s'>{e(f['tail'][-120:])}</td></tr>")
    o.append("</tbody></table></div></details>")
    o.append(f"<details><summary>跨家族同一函式(可抽共用)· {len(p['shared_functions'])}</summary><ul class='s'>"
             + "".join(f"<li><code>{e(x['function'])}</code> — {e(' · '.join(x['families']))}</li>" for x in p["shared_functions"][:100]) + "</ul></details>")
    o.append(f"<details><summary>同名不同內容(分岔)· {len(p['divergent'])}</summary><ul class='s'>"
             + "".join(f"<li><code>{e(x['function'])}</code> × {x['variants']} — {e(' · '.join(x['files'][:8]))}</li>" for x in p["divergent"][:100]) + "</ul></details>")
    o.append(f"<p class='s'>只讀 · 不執行 · 零網路;對倉 {e(str(res['repo']))}({res['repo_files']} 支 .py)· 加速器 {e(res['accelerator'])}</p></main></body></html>")
    return "".join(o)


def paste_pack(res: dict, files: list) -> list:
    s = res["summary"]
    lines = [f"[{TAG}] {res['lamp']} · 檔 {s['files']} · .py {s['py']} · 紅 {res['counts']['RED']} · 黃 {res['counts']['YELLOW']} · 綠 {res['counts']['GREEN']} · 灰 {res['counts']['GRAY']}",
             f"  注入:加速器 真 {s['accel']['REAL']} / 標記 {s['accel']['MARKER_ONLY']} / 只匯入 {s['accel']['IMPORT_ONLY']} / 無 {s['accel']['NONE']} · 網路 真 {s['net']['REAL']} · MOPS 違規 {s['mops_net_violation']} · TA-Lib {s['talib']} · 剖不過 {s['syntax_fail']}",
             f"  對倉:同 {s['repo']['SAME']} · 倉較新 {s['repo']['REPO_NEWER']} · 這批較新 {s['repo']['NEWER']} · 同版不同內容 {s['repo']['CONFLICT']} · 倉沒有 {s['repo']['NEW']}",
             "  主類別:" + " · ".join(f"{c['zh']} {s['category'][c['key']]}" for c in res["categories"] if s["category"][c["key"]]),
             f"  模組化:家族 {len(res['plan']['families'])} · 完全重複 {len(res['plan']['duplicates'])} 組 · 可抽共用函式 {len(res['plan']['shared_functions'])} · 分岔 {len(res['plan']['divergent'])}"]
    for x in res["errors"][:5]:
        lines.append(f"  [讀不到] {x['src'][-90:]} — {x['why']}")
    hot = sorted((r for r in res["rows"] if r["lamp"] in ("RED", "YELLOW") and r.get("ext") == ".py"), key=lambda r: (r["lamp"] != "RED", r.get("family", "")))
    body = [f"  {r['lamp']:6} {('…' + r['item'][-56:]) if len(r['item']) > 57 else r['item']:<57} {r.get('why', '')[:60]}" for r in hot]
    room = 60 - len(lines) - 2 - len(files)
    if len(body) > room:
        body = body[:max(0, room - 1)] + [f"  …其餘 {len(body) - max(0, room - 1)} 列見 HTML / JSON"]
    lines += body + ["  [頁] " + f for f in files]
    nxt = ("紅 = 先修(語法 / TA-Lib / MOPS 網路橋)再收" if res["counts"]["RED"] else
           "清點不完整:先處理上面的 [讀不到](來源不在 / 讀不到 / 沒展開)再重跑" if res["errors"] else
           "黃 = 倉裡沒有的版本走 VCGC 收件(CGC_MDL057_Intake)→ 薄尾新版號;沒有真加速器橋的新檔照 §2 補橋" if res["counts"]["YELLOW"] else
           "全綠:都已在倉" if res.get("lamp") == "GREEN" else "清點不完整:看 HTML 再重跑")
    lines.append("NEXT: " + nxt)
    return lines[:60]


def write(res: dict, out: Path, via: Path = VIA) -> list:
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for nm, text in (("INTAKE_latest.json", json.dumps(res, ensure_ascii=False, indent=1)), ("INTAKE_latest.html", to_html(res, via))):
        tmp = out / (nm + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(out / nm)
        files.append(str(out / nm))
    return files


def find_repo_via(start: Path = VIA) -> Path | None:
    """倉的 VeritasIntelligenceAnalytics:先看本檔所在的根;分家的 01_VCGC 就往上找 movies-dataset 也不強求(找不到 = NO_REPO,照實)。"""
    if (start / "supportive modules").is_dir():
        return start
    return None


# ---------------------------------------------------------------- 自測
def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  ← {note}"))

    chk("家族:版號 · (1) · FINAL · bundle 都剝掉",
        family_of("SUP_MDL866_VIAUnifiedNLPOrchestrator_v0114.py") == ("SUP_MDL866_VIAUnifiedNLPOrchestrator", "0114")
        and family_of("VIA_NLP_OneEngine_v1_9_0_bundle.zip") == ("VIA_NLP_OneEngine", "1.9.0")
        and family_of("Veritas_X_v0100_FINAL.zip") == ("Veritas_X", "0100")
        and family_of("pasted_file_A(1).zip")[0] == "pasted_file_A")
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        reg = t / "reg"
        reg.mkdir()
        (reg / f"{BOOK_STEM}_v0100.json").write_text((REG / f"{BOOK_STEM}_v0100.json").read_text(encoding="utf-8")
                                                      if (REG / f"{BOOK_STEM}_v0100.json").is_file() else "{}", encoding="utf-8")
        good = ("# [VIA:ACCEL-BRIDGE:v0111]\nimport VIA_SuperAccel_Module\nimport jieba\n"
                "def segment_text(x):\n    return x.split()\n\ndef keyword_rank(x):\n    return sorted(x)\n\nclass NLPEngine:\n    def summarize(self):\n        pass\n")
        marker = "# [VIA:ACCEL-BRIDGE:v0111]\ndef segment_text(x):\n    return x.split()\n"
        diverge = "def keyword_rank(x):\n    return list(reversed(x))\n"
        bad = "def x(:\n"
        mops = "# [VIA:NET-BRIDGE]\nimport VeritasAegisNexus\nURL = 'https://mops.twse.com.tw/x'\n"
        mops_v = "import VeritasAegisNexus_v1652\nURL = 'https://mops.twse.com.tw/y'\n"          # 版號形網路工具 · 沒標記
        tal = "import talib\n"
        fetch = ("# [VIA:ACCEL-BRIDGE:v0111]\nimport VIA_SuperAccel_Module\nimport requests\n"
                 "def pull(u):\n    return requests.get(u)\n")                                  # 真加速橋 · 對外擷取 · 沒網路橋
        imponly = "import VIA_SuperAccel_Module\ndef keyword_rank(x=1):\n    return sorted(x)\n"   # 只匯入沒標記 · 預設值不同
        src = t / "in"
        (src / "pkg").mkdir(parents=True)
        (src / "NLP_Good_v0101.py").write_text(good, encoding="utf-8")
        (src / "pkg" / "NLP_Good_v0100.py").write_bytes(good.replace("\n", "\r\n").encode())       # 同內容(CRLF)
        (src / "NLP_Marker_v0100.py").write_text(marker, encoding="utf-8")
        (src / "NLP_Diverge_v0100.py").write_text(diverge, encoding="utf-8")
        (src / "Broken_v0100.py").write_text(bad, encoding="utf-8")
        (src / "Mops_v0100.py").write_text(mops, encoding="utf-8")
        (src / "MopsVer_v0100.py").write_text(mops_v, encoding="utf-8")
        (src / "Ta_v0100.py").write_text(tal, encoding="utf-8")
        (src / "Fetch_v0100.py").write_text(fetch, encoding="utf-8")
        (src / "FetchStd_v0100.py").write_text("# [VIA:ACCEL-BRIDGE:v0111]\nimport VIA_SuperAccel_Module\nfrom urllib.request import urlopen\n"
                                              "def pull(u):\n    return urlopen(u).read()\n", encoding="utf-8")
        (src / "FetchStd2_v0100.py").write_text("# [VIA:ACCEL-BRIDGE:v0111]\nimport VIA_SuperAccel_Module\nfrom urllib import request, parse\n", encoding="utf-8")
        (src / "ParseOnly_v0100.py").write_text("# [VIA:ACCEL-BRIDGE:v0111]\nimport VIA_SuperAccel_Module\nfrom urllib.parse import quote\n", encoding="utf-8")
        (src / "pkgx").mkdir()
        (src / "pkgx" / "engine.py").write_text("x = 'download'\n", encoding="utf-8")
        (src / "ImpOnly_v0100.py").write_text(imponly, encoding="utf-8")
        (src / "Huge_v0100.py").write_text("x = 1\n" + "#" * 4000, encoding="utf-8")   # 自測把上限壓低 → 只清點
        (src / "notes.md").write_text("# x", encoding="utf-8")
        zb = io.BytesIO()
        with zipfile.ZipFile(zb, "w") as z:
            z.writestr("eng/NLP_Zip_v0100.py", good.replace("segment_text", "seg_other"))
            inner = io.BytesIO()
            with zipfile.ZipFile(inner, "w") as z2:
                z2.writestr("deep/NLP_Deep_v0100.py", marker)
            z.writestr("inner.zip", inner.getvalue())
        (src / "bundle_v1_9_0.zip").write_bytes(zb.getvalue())
        (src / "broken.zip").write_bytes(b"not a zip")
        crc = io.BytesIO()
        with zipfile.ZipFile(crc, "w", zipfile.ZIP_STORED) as z:
            z.writestr("Crc_v0100.py", "x = 1\n")
            z.writestr("Ok_v0100.py", "y = 2\n")
        cb = bytearray(crc.getvalue())
        cb[cb.index(b"x = 1")] = ord("z")                                  # 改內文不改 CRC → 壞 CRC
        (src / "badcrc.zip").write_bytes(bytes(cb))
        l3 = io.BytesIO()
        with zipfile.ZipFile(l3, "w") as z3:
            z3.writestr("L3_v0100.py", "x = 3\n")
        l2 = io.BytesIO()
        with zipfile.ZipFile(l2, "w") as z2:
            z2.writestr("lvl3.zip", l3.getvalue())
        l1 = io.BytesIO()
        with zipfile.ZipFile(l1, "w") as z1:
            z1.writestr("lvl2.zip", l2.getvalue())
        (src / "deep3.zip").write_bytes(l1.getvalue())
        repo = t / "repo"
        (repo / "supportive modules").mkdir(parents=True)
        (repo / "supportive modules" / "NLP_Good_v0101.py").write_text(good, encoding="utf-8")
        (repo / "supportive modules" / "Fetch_v0100.py").write_text(fetch, encoding="utf-8")       # 已在倉 · 仍要黃
        (repo / "supportive modules" / "NLP_Marker_v0102.py").write_text("x=1\n", encoding="utf-8")
        (repo / "supportive modules" / "pkgx").mkdir()
        (repo / "supportive modules" / "pkgx" / "engine.py").write_text("x = 'repo'\n", encoding="utf-8")
        (repo / "supportive modules" / "NLP_Diverge_v0100.py").write_text("x = 'repo'\n", encoding="utf-8")   # 同版號、不同內容
        before = {p: p.read_bytes() for p in src.rglob("*") if p.is_file()}
        bk = json.loads((reg / f"{BOOK_STEM}_v0100.json").read_text(encoding="utf-8") or "{}")
        if bk.get("limits"):
            bk["limits"]["max_py_bytes"] = 2000
            (reg / f"{BOOK_STEM}_v0100.json").write_text(json.dumps(bk, ensure_ascii=False), encoding="utf-8")
        res = run([str(src)], "nlp", repo, reg)
        by = {r["name"]: r for r in res["rows"]}
        chk("清點:夾 + zip + 巢狀 zip 都讀到(含 NLP_Deep)", {"NLP_Good_v0101.py", "NLP_Zip_v0100.py", "NLP_Deep_v0100.py", "notes.md"} <= set(by), sorted(by))
        chk("注入:真橋 REAL · 只有標記 MARKER_ONLY · 沒有 NONE",
            by["NLP_Good_v0101.py"]["accel"] == "REAL" and by["NLP_Marker_v0100.py"]["accel"] == "MARKER_ONLY" and by["NLP_Diverge_v0100.py"]["accel"] == "NONE")
        chk("zip 成員壞 CRC:記錯誤、同包其他成員照讀、批次不中斷",
            any("Crc_v0100.py" in x["src"] for x in res["errors"]) and "Ok_v0100.py" in by, [x for x in res["errors"] if "badcrc" in x["src"]])
        chk("巢狀超過深度:不默默消失 → 記錯誤 + 列一筆(不算全看過)",
            any("lvl3.zip" in x["src"] and "超過" in x["why"] for x in res["errors"]) and "lvl3.zip" in by, [x for x in res["errors"] if "deep3" in x["src"]])
        chk("注入:只匯入沒標記 = IMPORT_ONLY(不是 REAL,黃燈不放行)",
            by["ImpOnly_v0100.py"]["accel"] == "IMPORT_ONLY" and by["ImpOnly_v0100.py"]["lamp"] != "GREEN", by["ImpOnly_v0100.py"].get("accel"))
        chk("超過大小的 .py:黃(清點不完整)· 不進模塊化計畫 · 批次沒中斷",
            by["Huge_v0100.py"]["lamp"] == "YELLOW" and all("Huge_v0100" not in f["tail"] for f in res["plan"]["families"]), by["Huge_v0100.py"])
        chk("指紋含簽名:keyword_rank(x) vs keyword_rank(x=1) 本體相同仍算分岔",
            any(x["function"] == "keyword_rank" and x.get("variants", 0) >= 3 for x in res["plan"]["divergent"]), res["plan"]["divergent"])
        chk("版號形網路工具匯入:IMPORT_ONLY(不是 NONE)· MOPS 掛它 = 紅",
            by["MopsVer_v0100.py"]["net"] == "IMPORT_ONLY" and by["MopsVer_v0100.py"]["lamp"] == "RED", (by["MopsVer_v0100.py"].get("net"), by["MopsVer_v0100.py"].get("lamp")))
        chk("紅:語法剖不過 · TA-Lib · MOPS 掛網路橋 · 壞 zip",
            by["Broken_v0100.py"]["lamp"] == "RED" and by["Ta_v0100.py"]["lamp"] == "RED" and by["Mops_v0100.py"]["lamp"] == "RED"
            and any(x["src"].endswith("broken.zip") for x in res["errors"]))
        chk("AST 分類:主類別 analytics_nlp · 類別 NLPEngine 有分類 · 情景命中 jieba",
            by["NLP_Good_v0101.py"]["category"] == "analytics_nlp" and "NLPEngine" in by["NLP_Good_v0101.py"]["class_category"]
            and "jieba" in by["NLP_Good_v0101.py"].get("scenario_hits", []), by["NLP_Good_v0101.py"].get("category_scores"))
        chk("對倉:同內容(CRLF 也算)= SAME · 倉較新 = REPO_NEWER",
            by["NLP_Good_v0101.py"]["repo"] == "SAME" and by["NLP_Marker_v0100.py"]["repo"] == "REPO_NEWER")
        chk("對倉:同家族同版號但內容不同 = CONFLICT(黃,不當成已在倉)",
            by["NLP_Diverge_v0100.py"]["repo"] == "CONFLICT" and by["NLP_Diverge_v0100.py"]["lamp"] == "YELLOW", by["NLP_Diverge_v0100.py"].get("repo"))
        chk("沒版號套件模組:兩邊同一家族鍵 pkgx/engine → 內容不同 = CONFLICT(不是 NEW)",
            any(r["family"] == "pkgx/engine" and r.get("repo") == "CONFLICT" for r in res["rows"]),
            [(r["family"], r.get("repo")) for r in res["rows"] if r["name"] == "engine.py"])
        chk("對倉:倉裡沒有這家族 = NEW", by["ImpOnly_v0100.py"]["repo"] == "NEW", by["ImpOnly_v0100.py"].get("repo"))
        p = res["plan"]
        chk("模塊化:完全重複一組(CRLF 版)· 跨家族同一函式 segment_text · keyword_rank 分岔",
            any(len(d) == 2 for d in p["duplicates"]) and any(x["function"] == "segment_text" for x in p["shared_functions"])
            and any(x["function"] == "keyword_rank" for x in p["divergent"]), (p["duplicates"], p["shared_functions"][:3], p["divergent"][:3]))
        chk("非程式檔 = 灰(只清點)", by["notes.md"]["lamp"] == "GRAY")
        chk("只讀:來源一個位元組都沒變", before == {p: p.read_bytes() for p in src.rglob("*") if p.is_file()})
        files = write(res, t / "out")
        h = Path(files[1]).read_text(encoding="utf-8")
        pk = paste_pack(res, files)
        chk("輸出:JSON + HTML(一段 <style> · 燈在第一欄)· paste 包 ≤ 60 行末行 NEXT",
            Path(files[0]).is_file() and h.count("<style>") == 1 and "class='l'" in h and len(pk) <= 60 and pk[-1].startswith("NEXT:"))
        miss = run([str(t / "nope_v0100.py")], "nlp", repo, reg)
        mp = paste_pack(miss, [])
        chk("來源不在:燈紅 · NEXT 不會說全綠", miss["lamp"] == "RED" and "全綠" not in mp[-1], mp[-1])
        chk("標準庫 HTTP(urllib.request · from urllib import request)也算對外擷取;只有 urllib.parse 不算",
            by["FetchStd_v0100.py"]["fetch"] == ["urllib.request"] and by["FetchStd2_v0100.py"]["fetch"] == ["urllib.request"]
            and by["ParseOnly_v0100.py"]["fetch"] == [] and "網路橋" in by["FetchStd_v0100.py"]["why"],
            (by["FetchStd_v0100.py"].get("fetch"), by["FetchStd2_v0100.py"].get("fetch"), by["ParseOnly_v0100.py"].get("fetch")))
        chk("對外擷取引擎沒掛網路橋:就算已在倉也黃",
            by["Fetch_v0100.py"]["repo"] == "SAME" and by["Fetch_v0100.py"]["lamp"] == "YELLOW" and "網路橋" in by["Fetch_v0100.py"]["why"], by["Fetch_v0100.py"].get("why"))
        nr = run([str(src / "NLP_Good_v0101.py")], "nlp", None, reg)
        npk = paste_pack(nr, [])
        chk("沒給倉(NO_REPO):黃 · 不說已在倉 · NEXT 不說全綠",
            nr["rows"][0]["repo"] == "NO_REPO" and nr["rows"][0]["lamp"] == "YELLOW" and "已在倉" not in nr["rows"][0]["why"] and "全綠" not in npk[-1],
            (nr["rows"][0].get("why"), npk[-1]))
        chk("JSON 不含原始碼內文(只結構)", "return x.split()" not in Path(files[0]).read_text(encoding="utf-8"))
        chk("骨架 CSS 沒有色碼 · 字級只用 var(--…)",
            not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", STRUCT_CSS)
            and all(v.strip().startswith("var(") for v in re.findall(r"font-size:([^;}]+)", STRUCT_CSS)))
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    n = sum(ok)
    print("%s selftest %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"))
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=TAG)
    ap.add_argument("verb", nargs="?", choices=["run"], default="run")
    ap.add_argument("--src", nargs="*", default=[])
    ap.add_argument("--list", default=None, help="清單檔:一行一個路徑(# 開頭當註解)")
    ap.add_argument("--scenario", default="nlp")
    ap.add_argument("--repo", default=None, help="對倉用的 VeritasIntelligenceAnalytics(預設 = 本檔所在的根)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    srcs = list(a.src)
    if a.list:
        srcs += [ln.strip().strip('"') for ln in Path(a.list).read_text(encoding="utf-8-sig").splitlines() if ln.strip() and not ln.strip().startswith("#")]
    if not srcs:
        print(f"[{TAG}] RED 沒有來源(--src 或 --list)")
        return 2
    repo = Path(a.repo) if a.repo else find_repo_via()
    res = run(srcs, a.scenario, repo)
    out = Path(a.out) if a.out else VIA / "VIA_Reports" / "vcgc" / "intake"
    files = write(res, out)
    progress(100, "ACC16_PROG 完成")
    for ln in paste_pack(res, files):
        print(ln)
    if a.open:
        import webbrowser  # noqa: PLC0415
        webbrowser.open(Path(files[1]).as_uri())
    return 1 if res["lamp"] == "RED" else 0


if __name__ == "__main__":
    sys.exit(main())
