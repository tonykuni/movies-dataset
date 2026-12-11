#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_VCGC_ENG01_SystemManager v0100 — VCGC 區的系統管理器:把 NLP 十套展開成 CLS / FNC-LIB、改名、按功能重組、統一註冊。

操作員 2026-12-11 17:24:「先把所有功能展開模塊化 CLS FNC-LIB 全部展開 … 01_VCGC 裡的從新命名按功能重組統一,
有一個 VIA_VCGC_ENG01_SystemManager 來統合註冊,註冊 json 掛在他身上,這區重新編號」;17:25「用 vcgc 工具進行」。
裁示(AskUserQuestion):範圍 NLP 10 套先做 · 做法 直接改名搬動 · 編號 擬定號(#902 合併後轉正)· 分岔 全部保留以 來源::名 區分。
缺口:VIA_ModuFuse 只會把一個匯入根熔成單檔 fnc_lib(不分 CLS / FNC、不改名、不按功能分夾);VCGC_EngineIntake 只盤點不搬 → 本檔補「改名搬家 + 註冊」。

邊界(CLAUDE.md §0):原檔在 VRN / VDF 的夾裡,VCGC 只讀 → 「搬動」= 在本夾產生改名後的副本(位元組只改三處:匯入改指新名、
三條路徑錨改指 RES/、檔頭加加速器橋),原檔一字不動;改了什麼逐條記在註冊冊 edits。L05–L08 · L10 只登記不搬(理由在規則冊)。

規則正本 = 同夾 `VIA_VCGC_ENG01_BuildRules` 尾版(功能分類正則 · 庫清單 · 路徑錨 · 資源 · 測試組);
註冊冊 = 同夾 `VIA_VCGC_ENG01_Registry_v0100.json`(build --apply 產出,掛在本管理器上)。
編號:ENG01 · CLS## · FNC## 一律 PROPOSED(CLAUDE.md §4:#902 帶號冊還開著),不寫任何號冊。

動詞:
  plan                    乾跑:每支原檔 → 新名 · CLS/FNC · 功能 · 號(零寫入)
  build [--apply]         產生改名模組 + RES + 註冊冊(不帶 --apply = 乾跑)
  list [--cap X] [--kind CLS|FNC]   列註冊冊
  show <號|新名|原檔名>    一支模組的類別 · 函式 · 原檔 · 改動
  check                   註冊冊 ↔ 檔:雜湊 · 語法 · 每支都匯入得了 · 原檔符號一個不少
  verify                  原件自己的測試組改跑新位置(相容別名 via_nlp_engine / VUSIPE / v5 …),比對基線
  compat                  印出在自己程式裡掛相容別名的兩行寫法
  vcgc                    交給 VCGC 省 Token 工具(鎖冊 token 那支):pack 索引 + hydra 乾跑,發現分 要修 / 改良候選 / 預期;不自動改搬家副本
  local --src <夾> [--out <夾>]   本地處理:來源夾(散檔 · 夾 · zip · 巢狀 zip)只讀 → zip 解到 <輸出>/_staging →
                          依檔名定位十套 → 改名重組 → 註冊 → check → verify;在來源夾留一份「VIA_VCGC_ENG01_指令說明.txt」
                          (--no-guide 不留);之後 list / show / check / verify 加 --reg <本地註冊冊>
  --selftest              受控測資自測
進度:stderr 印 `[PROGRESS:NN%] ACCxx …`(12-08 PS 進度條範本)。零網路 · 不碰 TA-Lib · 不讀寫同意閘。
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
import importlib
import importlib.abc
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types
from collections import Counter
from pathlib import Path

TAG = "VIA_VCGC_ENG01_SystemManager v0100"
HERE = Path(__file__).resolve().parent
RULES_STEM = "VIA_VCGC_ENG01_BuildRules"
REGISTRY_NAME = "VIA_VCGC_ENG01_Registry_v0100.json"
ACC = ["ACC01_AST", "ACC02_SEMANTIC", "ACC03_HYDRA", "ACC04_TOPO", "ACC05_SANDBOX", "ACC06_AUTOFIX", "ACC07_PANORAMA",
       "ACC08_SSOT", "ACC09_MATRIX", "ACC10_CLUSTER", "ACC11_PERF", "ACC12_SYNC", "ACC13_ROLLBACK", "ACC14_COVERAGE",
       "ACC15_FIXORDER", "ACC16_PROGRESS", "ACC17_NARRATE", "ACC18_NONBLOCK", "ACC19_MULTIENGINE", "ACC20_DEPLOY"]
BRIDGE = '''# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(VIA_VCGC_ENG01 搬家時注入;graceful) =====
try:
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_p = _sa_Path(__file__).resolve()
    while _sa_p.parent != _sa_p:
        if (_sa_p / "supportive modules" / "VIA_SuperAccel_Module.py").exists():
            if str(_sa_p / "supportive modules") not in _sa_sys.path:
                _sa_sys.path.insert(0, str(_sa_p / "supportive modules"))
            break
        _sa_p = _sa_p.parent
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None
# ===== [VIA:ACCEL-BRIDGE:END] =====
'''


def progress(pct: float, msg: str) -> None:
    print(f"[PROGRESS:{max(0, min(100, int(pct))):d}%] {msg}", file=sys.stderr, flush=True)


def _vkey(p: Path) -> int:
    m = re.search(r"_v(\d{4})\.json$", p.name)
    return int(m.group(1)) if m else -1


def load_rules(here: Path = HERE) -> dict:
    books = sorted(here.glob(f"{RULES_STEM}_v*.json"), key=_vkey)
    if not books:
        raise FileNotFoundError(f"找不到 {RULES_STEM}_v*.json({here})")
    d = json.loads(books[-1].read_text(encoding="utf-8"))
    d["_path"] = books[-1].name
    return d


def find_via(start: Path = HERE) -> Path | None:
    p = start
    while p.parent != p:
        if (p / "supportive modules").is_dir():
            return p
        p = p.parent
    return None


def resolve_src(via: Path, rel: str) -> Path | None:
    """原檔位置:倉內 VIA 根;分家副本(01_VCGC)時退到同層 03_VRN / 02_VDF 唯讀副本。"""
    for base in (via, via.parent / "03_VRN", via.parent / "02_VDF", via.parent / "00_Shared"):
        q = base / rel
        if q.exists():
            return q
    return None


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- 功能分類
def categorizer(rules: dict):
    caps = [(k, tag, zh, re.compile(rx)) for k, tag, zh, rx in rules["capabilities"]]
    first = re.compile(rules["system_first"])
    over = rules.get("name_overrides", {})

    def cat(name: str, cls: str = "") -> str:
        n = name.lower()
        if name in over:
            return over[name]
        if first.match(n):
            return "system"
        hay = n + " " + cls.lower()
        for k, _t, _z, rx in caps:
            if rx.search(hay):
                return k
        return "system"
    return cat, caps


def symbols(tree: ast.Module) -> dict:
    fns, clss = [], []
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            fns.append(n.name)
        elif isinstance(n, ast.ClassDef):
            clss.append({"name": n.name, "methods": [m.name for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]})
    return {"functions": fns, "classes": clss}


def fingerprint(n) -> str:
    return hashlib.sha256(ast.dump(n, annotate_fields=False, include_attributes=False).encode()).hexdigest()[:16]


def camel(stem: str) -> str:
    s = re.sub(r"^(via_|VIA_)", "", stem)
    s = re.sub(r"_v\d[\d_]*$", "", s)
    return "".join(w[:1].upper() + w[1:] for w in re.split(r"[_\-.]+", s) if w) or "Module"


# ---------------------------------------------------------------- 計畫
def scan(rules: dict, via: Path, pinned: dict | None = None) -> tuple[list, list]:
    cat, caps = categorizer(rules)
    order = {k: i for i, (k, *_r) in enumerate(caps)}
    items, missing = [], []
    for lib in rules["libs"]:
        root = resolve_src(via, lib["root"])
        if root is None:
            missing.append({"lib": lib["code"], "root": lib["root"], "why": "原檔夾不在(倉 / 03_VRN / 02_VDF 都沒有)"})
            continue
        rels = lib.get("files") or sorted(p.relative_to(root).as_posix() for p in root.glob(lib.get("glob", "*.py")) if p.is_file())
        for rel in rels:
            p = root / rel
            if not p.is_file():
                missing.append({"lib": lib["code"], "root": lib["root"], "file": rel, "why": "檔不在"})
                continue
            raw = p.read_bytes()
            tree = ast.parse(raw.decode("utf-8-sig"))
            sy = symbols(tree)
            pw = float(rules.get("private_weight", 1.0))
            votes = Counter()
            for f in sy["functions"]:
                votes[cat(f)] += pw if f.startswith("_") else 1.0
            for c in sy["classes"]:
                for m in c["methods"]:
                    if not m.startswith("__"):
                        votes[cat(m, c["name"])] += pw if m.startswith("_") else 1.0
            if votes:
                top = max(votes.values())
                capk = min((k for k, v in votes.items() if v == top), key=lambda k: order[k])
            else:
                capk = "system"
            nmeth = sum(len(c["methods"]) for c in sy["classes"])
            kind = "CLS" if sy["classes"] and nmeth >= len(sy["functions"]) else "FNC"
            stem = (lib.get("stem_override") or {}).get(rel) or camel(Path(rel).stem)
            items.append({"lib": lib["code"], "lib_title": lib["title"], "origin": f"{lib['root']}/{rel}", "rel": rel,
                          "origin_sha256": sha(raw), "kind": kind, "cap": capk, "cap_tag": caps[order[capk]][1],
                          "cap_zh": caps[order[capk]][2], "stem": stem, "functions": sy["functions"], "classes": sy["classes"],
                          "votes": {k: round(v, 1) for k, v in votes.items()}, "_tree": tree, "_raw": raw})
    items.sort(key=lambda r: (r["kind"], order[r["cap"]], r["lib"], r["stem"]))
    z = rules["zone"]
    pinned = pinned or {}                       # 舊註冊冊已有的號:同一原檔同一類型 → 號不變(擬定號穩定)
    used = {k: {n for (kk, n) in pinned.values() if kk == k} for k in ("CLS", "FNC")}
    seq = Counter({k: max(v, default=0) for k, v in used.items()})
    for r in items:
        pin = pinned.get(f"{r['lib']}:{r['rel']}")
        if pin and pin[0] == r["kind"]:
            r["num"] = pin[1]
        else:
            seq[r["kind"]] += 1
            r["num"] = seq[r["kind"]]
        r["id"] = f"VIA_VCGC_{r['kind']}{r['num']:02d}"
        r["new_name"] = z["name_pattern"].format(kind=r["kind"], num=r["num"], cap=r["cap_tag"], stem=r["stem"], ver=z["version_tag"])
        r["folder"] = z["cls_dir"] if r["kind"] == "CLS" else z["fnc_dir"]
        r["module"] = f"{z['package']}.{r['folder']}.{r['new_name']}"
        r["path"] = f"{r['folder']}/{r['new_name']}.py"
    return items, missing


def module_maps(rules: dict, items: list) -> dict:
    """每個庫:原匯入名 → 新模組全名。"""
    maps = {}
    for lib in rules["libs"]:
        m = {}
        own = [r for r in items if r["lib"] == lib["code"]]
        if lib.get("package"):
            for r in own:
                stem = Path(r["rel"]).stem
                if stem == "__init__":
                    m[lib["package"]] = r["module"]
                else:
                    m[f"{lib['package']}.{stem}"] = r["module"]
        for old, rel in (lib.get("abs_modules") or {}).items():
            for r in own:
                if r["rel"] == rel:
                    m[old] = r["module"]
        maps[lib["code"]] = m
    return maps


# ---------------------------------------------------------------- 改寫(匯入 · 路徑錨 · 橋)
def rewrite(item: dict, mapping: dict, lib: dict, edits: list) -> tuple[str, list]:
    src = item["_raw"].decode("utf-8-sig")
    lines = src.splitlines(keepends=True)
    log = []
    pkg = lib.get("package")
    is_pkg_mod = bool(pkg)
    own_parent = pkg if is_pkg_mod else None
    repl = []
    for n in ast.walk(item["_tree"]):
        if isinstance(n, ast.ImportFrom):
            if n.level and own_parent:
                base = own_parent if n.level == 1 else None
                if base is None:
                    continue
                old = f"{base}.{n.module}" if n.module else base
                if n.module is None:
                    # from . import x, y → 每個名字各自是子模組
                    new_names = []
                    for a in n.names:
                        tgt = mapping.get(f"{base}.{a.name}")
                        if not tgt:
                            break
                        new_names.append((tgt, a.asname or a.name))
                    else:
                        stmt = "; ".join(f"import {t} as {al}" for t, al in new_names)
                        repl.append((n, stmt, f"from . import {', '.join(a.name for a in n.names)}"))
                    continue
                tgt = mapping.get(old)
                if tgt:
                    node = ast.ImportFrom(module=tgt, names=n.names, level=0)
                    repl.append((n, ast.unparse(node), ast.unparse(n)))
            elif not n.level and n.module and n.module in mapping:
                node = ast.ImportFrom(module=mapping[n.module], names=n.names, level=0)
                repl.append((n, ast.unparse(node), ast.unparse(n)))
        elif isinstance(n, ast.Import):
            if any(a.name in mapping for a in n.names):
                parts = []
                for a in n.names:
                    if a.name in mapping:
                        parts.append(f"import {mapping[a.name]} as {a.asname or a.name.split('.')[-1]}")
                    else:
                        parts.append(f"import {a.name}" + (f" as {a.asname}" if a.asname else ""))
                repl.append((n, "; ".join(parts), ast.unparse(n)))
    for n, new, old in sorted(repl, key=lambda x: -x[0].lineno):
        first, last = n.lineno - 1, n.end_lineno - 1
        indent = lines[first][: n.col_offset]
        head, tail = lines[first][: n.col_offset], lines[last][n.end_col_offset:]
        comment = tail.strip() if tail.strip().startswith("#") else ""
        if head.strip() or (tail.strip() and not comment):
            raise RuntimeError(f"{item['origin']} L{n.lineno}:匯入和別的敘述擠同一行,不自動改")
        lines[first:last + 1] = [indent + new + ("  " + comment if comment else "") + "\n"]
        log.append({"line": n.lineno, "kind": "import", "old": old, "new": new})
    text = "".join(lines)
    for e in edits:
        if e["lib"] == item["lib"] and e["file"] == item["rel"]:
            cnt = text.count(e["old"])
            if cnt != 1:
                raise RuntimeError(f"{item['origin']}:路徑錨 '{e['old'][:40]}' 出現 {cnt} 次(要剛好 1 次)")
            text = text.replace(e["old"], e["new"])
            log.append({"kind": "anchor", "old": e["old"], "new": e["new"], "why": e["why"]})
    text = inject_bridge(text)
    log.append({"kind": "bridge", "new": "[VIA:ACCEL-BRIDGE:v0111] 第 3 行標記 + 橋區塊"})
    ast.parse(text)
    compile(text, item["new_name"], "exec")
    return text, log


def inject_bridge(text: str) -> str:
    tree = ast.parse(text)
    body = tree.body
    after = 0
    i = 0
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) and isinstance(body[0].value.value, str):
        after = body[0].end_lineno
        i = 1
    while i < len(body) and isinstance(body[i], ast.ImportFrom) and body[i].module == "__future__":
        after = body[i].end_lineno
        i += 1
    lines = text.splitlines(keepends=True)
    lines[after:after] = [BRIDGE]
    head = []
    rest = lines
    while rest and (rest[0].startswith("#!") or re.match(r"#.*coding[:=]", rest[0])):
        head.append(rest.pop(0))
    if not head or not head[0].startswith("#!"):
        head.insert(0, "#!/usr/bin/env python3\n")
    if len(head) < 2:
        head.append("# -*- coding: utf-8 -*-\n")
    return "".join(head[:2]) + "# [VIA:ACCEL-BRIDGE:v0111]\n" + "".join(head[2:]) + "".join(rest)


# ---------------------------------------------------------------- 分岔(同名不同內容,全部保留以 來源::名 區分)
def variants(items: list, rulings: dict | None = None, by: str = "") -> list:
    seen = {}
    for r in items:
        for n in r["_tree"].body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                seen.setdefault(n.name, {}).setdefault(fingerprint(n), []).append(f"{r['lib']}::{r['id']}::{n.name}")
    out = []
    for name, by in sorted(seen.items()):
        if len(by) > 1:
            r = (rulings or {}).get(name)
            out.append({"name": name, "variants": len(by), "where": sorted(x for v in by.values() for x in v),
                        "ruling": r["ruling"] if r else "PENDING · 全部保留(操作員 12-11:分岔不自動合併,以 來源::名 區分)",
                        "why": r["why"] if r else ""})
    return out


# ---------------------------------------------------------------- build
def build(rules: dict, via: Path, out: Path, apply: bool) -> dict:
    progress(5, f"{ACC[0]} 讀規則冊 {rules['_path']}")
    pinned = {}
    old_reg = out / REGISTRY_NAME
    if old_reg.is_file():
        try:
            pinned = {f"{m['lib']}:{m['rel']}": (m["kind"], m["num"]) for m in json.loads(old_reg.read_text(encoding="utf-8"))["modules"]}
        except (ValueError, KeyError):
            pinned = {}
    items, missing = scan(rules, via, pinned)
    progress(35, f"{ACC[9]} 分類 {len(items)} 支 → CLS / FNC")
    maps = module_maps(rules, items)
    libs = {l["code"]: l for l in rules["libs"]}
    mods, errors, staged = [], [], []
    for k, r in enumerate(items):
        progress(35 + 45 * k / max(1, len(items)), f"{ACC[5]} 改名 {r['new_name']}")
        try:
            text, log = rewrite(r, maps[r["lib"]], libs[r["lib"]], rules["edits"])
        except (SyntaxError, RuntimeError) as ex:
            errors.append({"origin": r["origin"], "why": str(ex)})
            continue
        data = text.encode("utf-8")
        staged.append((r["path"], data))
        mods.append({k2: r[k2] for k2 in ("id", "num", "kind", "new_name", "module", "path", "lib", "lib_title", "origin",
                                           "rel", "origin_sha256", "cap", "cap_tag", "cap_zh", "functions", "classes")}
                    | {"sha256": sha(data), "edits": log, "status": "PROPOSED",
                       "entry_only": Path(r["rel"]).name == "__main__.py"})
    res = []
    for rr in rules.get("resources", []):
        src = resolve_src(via, rr["from"])
        if src is None:
            if not rr.get("optional"):
                errors.append({"origin": rr["from"], "why": "資源夾不在"})
            continue
        for p in (sorted(src.rglob("*")) if src.is_dir() else [src]):
            if p.is_file():
                tail = p.relative_to(src).as_posix() if src.is_dir() else p.name
                rel = f"{rr['to']}/{tail}"
                staged.append((rel, p.read_bytes()))
                res.append({"lib": rr["lib"], "path": rel, "origin": f"{rr['from']}/{tail}" if src.is_dir() else rr["from"], "sha256": sha(p.read_bytes())})
    progress(85, f"{ACC[7]} 註冊冊")
    caps = Counter(m["cap"] for m in mods)
    reg = {"schema": "VIA_VCGC_ENG01_Registry", "version": "v0100", "manager": "VIA_VCGC_ENG01_SystemManager_v0100.py",
           "built_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "rules": rules["_path"], "zone": rules["zone"], "numbering": rules["numbering"],
           "boundary": rules["boundary"], "package_import": "sys.path 加入 VIA_VCGC_NLP 的上一層(supportive modules/registry)後 import VIA_VCGC_NLP.<CLS|FNC_LIB>.<新名>",
           "counts": {"modules": len(mods), "CLS": sum(m["kind"] == "CLS" for m in mods), "FNC": sum(m["kind"] == "FNC" for m in mods),
                      "functions": sum(len(m["functions"]) for m in mods), "classes": sum(len(m["classes"]) for m in mods),
                      "methods": sum(len(c["methods"]) for m in mods for c in m["classes"]), "resources": len(res),
                      "by_cap": dict(sorted(caps.items())), "errors": len(errors), "missing": len(missing)},
           "manager_entry": {"id": "VIA_VCGC_ENG01", "file": "VIA_VCGC_ENG01_SystemManager_v0100.py", "status": "PROPOSED",
                             "verbs": ["plan", "build", "list", "show", "check", "verify", "compat", "--selftest"]},
           "alias_map": {k: v for m in maps.values() for k, v in m.items()},
           "modules": mods, "resources": res, "resource_roots": sorted({rr["to"] for rr in rules.get("resources", [])}),
           "linked_not_moved": rules["linked_not_moved"], "variants": variants(items, rules.get("variant_rulings"), rules.get("variant_ruling_by", "")),
           "variant_ruling_by": rules.get("variant_ruling_by", ""),
           "missing": missing, "errors": errors}
    reg["refused"] = bool(missing or errors)
    if reg["refused"]:
        reg["refused_why"] = "來源不全或改寫失敗:一個檔都不寫,舊模組與舊註冊冊原樣保留(號碼不會被別支頂替)"
    elif apply:
        for rel, data in staged:                  # 兩段式:全部算好、沒有缺漏才落檔
            dest = out / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        reg["retired_resources"] = retire_stale_resources(out, reg)
        (out / REGISTRY_NAME).write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    progress(100, f"{ACC[19]} 完成")
    return reg


def stale_resources(out: Path, reg: dict) -> list:
    """資源根(RES/…)底下、新註冊冊沒列的檔:舊交付留下的,模組讀固定路徑會照用 → 不能留在作用中位置。"""
    keep = {r["path"] for r in reg.get("resources", [])}
    found = []
    for root in reg.get("resource_roots", []):
        base = out / root
        if base.is_dir():
            found += [p.relative_to(out).as_posix() for p in sorted(base.rglob("*")) if p.is_file()
                      and p.relative_to(out).as_posix() not in keep]
    return found


def retire_stale_resources(out: Path, reg: dict) -> list:
    """以搬代刪:舊資源搬到 <輸出>/_retired/<時間>/ 原相對路徑,回搬了哪些。"""
    stale = stale_resources(out, reg)
    if stale:
        bin_ = out / "_retired" / time.strftime("%Y%m%d_%H%M%S")
        for rel in stale:
            dst = bin_ / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(out / rel), str(dst))
    return stale


# ---------------------------------------------------------------- 相容別名(原匯入名 → 新模組)
class _Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    def __init__(self, amap: dict):
        self.amap = amap
        self.pkgs = {k.rsplit(".", 1)[0] for k in amap if "." in k}

    def find_spec(self, fullname, path=None, target=None):
        if fullname in self.amap or fullname in self.pkgs:
            return importlib.util.spec_from_loader(fullname, self, is_package=fullname in self.pkgs)
        return None

    def create_module(self, spec):
        name = spec.name
        if name in self.amap and name not in self.pkgs:
            return importlib.import_module(self.amap[name])
        mod = types.ModuleType(name)
        mod.__path__ = []
        if name in self.amap:                      # 套件根(via_nlp_engine)= 原 __init__ 的公開名字
            api = importlib.import_module(self.amap[name])
            mod.__dict__.update({k: v for k, v in vars(api).items() if not k.startswith("__")})
            mod.__doc__ = api.__doc__
        return mod

    def exec_module(self, module):
        return None


def install_compat(reg_path: Path | None = None) -> dict:
    """在目前行程掛別名:之後 import via_nlp_engine / VUSIPE / v5.… 都指到改名後的模組。"""
    reg_path = reg_path or HERE / REGISTRY_NAME
    reg = json.loads(Path(reg_path).read_text(encoding="utf-8"))
    root = str(Path(reg_path).resolve().parent.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    if not any(isinstance(f, _Alias) for f in sys.meta_path):
        sys.meta_path.insert(0, _Alias(reg["alias_map"]))
    return reg["alias_map"]


# ---------------------------------------------------------------- check
def check(reg_path: Path) -> dict:
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    base = reg_path.parent
    via = find_via(base)
    root = str(base.parent)
    if root not in sys.path:
        sys.path.insert(0, root)
    rows = []
    for k, m in enumerate(reg["modules"]):
        progress(100 * k / max(1, len(reg["modules"])), f"{ACC[13]} 檢 {m['new_name']}")
        p = base / m["path"]
        r = {"id": m["id"], "new_name": m["new_name"], "lamp": "GREEN", "why": []}
        if not p.is_file():
            r.update(lamp="RED")
            r["why"].append("檔不在")
            rows.append(r)
            continue
        data = p.read_bytes()
        if sha(data) != m["sha256"]:
            r["lamp"] = "RED"
            r["why"].append("雜湊與註冊冊不同(被改過)")
        try:
            tree = ast.parse(data.decode("utf-8"))
            sy = symbols(tree)
            lost = sorted(set(m["functions"]) - set(sy["functions"])) + sorted({c["name"] for c in m["classes"]} - {c["name"] for c in sy["classes"]})
            if lost:
                r["lamp"] = "RED"
                r["why"].append("符號少了 " + ", ".join(lost[:5]))
        except SyntaxError as ex:
            r["lamp"] = "RED"
            r["why"].append(f"語法 {ex}")
        o = resolve_src(via, m["origin"]) if via else None
        if o is None:
            r["why"].append("原檔不在(只比註冊冊)")
        elif sha(o.read_bytes()) != m["origin_sha256"]:
            if r["lamp"] == "GREEN":
                r["lamp"] = "YELLOW"
            r["why"].append("原檔已變(要重跑 build)")
        try:
            if m.get("entry_only"):                 # __main__ 一匯入就執行,只編譯不匯入
                compile(data.decode("utf-8"), m["path"], "exec")
            else:
                importlib.import_module(m["module"])
        except Exception as ex:  # noqa: BLE001 — 匯入失敗照實記
            if r["lamp"] == "GREEN":
                r["lamp"] = "YELLOW" if isinstance(ex, ImportError) and "No module named" in str(ex) else "RED"
            r["why"].append(f"匯入 {type(ex).__name__}: {str(ex)[:120]}")
        rows.append(r)
    for rel in stale_resources(base, reg):
        rows.append({"id": "RES", "new_name": rel, "lamp": "RED", "why": ["資源根裡有註冊冊沒列的檔(舊交付留下,模組會照讀)"]})
    for res in reg["resources"]:
        rp = base / res["path"]
        if not rp.is_file():
            rows.append({"id": "RES", "new_name": res["path"], "lamp": "RED", "why": ["資源檔不在"]})
        elif sha(rp.read_bytes()) != res.get("sha256"):
            rows.append({"id": "RES", "new_name": res["path"], "lamp": "RED", "why": ["資源雜湊與註冊冊不同(設定 / 字庫被改過)"]})
    cnt = Counter(r["lamp"] for r in rows)
    lamp = "RED" if cnt["RED"] else ("YELLOW" if cnt["YELLOW"] else "GREEN")
    return {"lamp": lamp, "counts": dict(cnt), "rows": rows}


# ---------------------------------------------------------------- verify(原件測試組改跑新位置)
CONFTEST = '''import sys
sys.path.insert(0, {mgr_dir!r})
import importlib.util as _u
_s = _u.spec_from_file_location("_vcgc_eng01", {mgr!r})
_m = _u.module_from_spec(_s)
_s.loader.exec_module(_m)
_m.install_compat(__import__("pathlib").Path({reg!r}))
'''


def suite_fails(rep: dict | None, out_dir: Path) -> list:
    """CLI 自測寫的結果檔(冊 suites[].report):列出沒過的項目「名稱 — 說明」;沒有結果檔 / 讀不到回空。"""
    if not rep:
        return []
    f = out_dir / rep["file"]
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeDecodeError):
        return []
    items = data.get(rep.get("items", "tests"), []) if isinstance(data, dict) else []
    return [f"{t.get(rep.get('name', 'name'), '?')}" + (f" — {t.get(rep.get('detail', 'detail'))}" if t.get(rep.get("detail", "detail")) else "")
            for t in items if isinstance(t, dict) and t.get(rep.get("status", "status")) != rep.get("ok", "PASS")]


def verify(reg_path: Path, rules: dict) -> dict:
    reg_path = Path(reg_path).resolve()                 # 寫進 conftest 的路徑要是絕對路徑(pytest 在暫存夾跑)
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    via = find_via(reg_path.parent)
    out = []
    for k, s in enumerate(rules.get("suites", [])):
        progress(100 * k / max(1, len(rules["suites"])), f"{ACC[4]} 測 {s['lib']}")
        row = {"lib": s["lib"], "kind": s["kind"], "baseline": s["baseline"]}
        if s["kind"] == "cli":
            m = next((m for m in reg["modules"] if m["lib"] == s["lib"]), None)
            with tempfile.TemporaryDirectory() as td:
                args = [a.replace("{tmp}", td) for a in s["args"]]
                cp = subprocess.run([sys.executable, str(reg_path.parent / m["path"]), *args], capture_output=True, text=True, timeout=900)
                fails = suite_fails(s.get("report"), Path(td))
            row.update(rc=cp.returncode, tail=[ln[:240] for ln in (cp.stdout + "\n" + cp.stderr).splitlines() if ln.strip()][-12:])   # 紅時要看得到原因
            if fails:
                row["fails"] = fails
                row["tail"] = [f"FAIL {x}" for x in fails[:12]]                 # 有結果檔就列失敗項目,比輸出尾巴有用
            row["lamp"] = "GREEN" if cp.returncode == s["baseline"].get("rc", 0) else "RED"
            out.append(row)
            continue
        sr = (reg.get("suite_roots") or {}).get(s["lib"])
        src = Path(sr) if sr and Path(sr).is_dir() else (resolve_src(via, s["root"]) if via else None)
        if src is None:
            row.update(lamp="GRAY", why="原件測試組不在(分家副本沒帶 VRN 夾)")
            out.append(row)
            continue
        if importlib.util.find_spec("pytest") is None:
            row.update(lamp="YELLOW", why="沒有 pytest(走 via-install)")
            out.append(row)
            continue
        with tempfile.TemporaryDirectory() as td:
            dst = Path(td) / "suite"
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
            for h in s.get("hide", []):
                hp = dst / h
                if hp.is_dir():
                    shutil.rmtree(hp)
                elif hp.exists():
                    hp.unlink()
            (dst / "conftest.py").write_text(CONFTEST.format(mgr_dir=str(reg_path.parent), mgr=str(Path(__file__).resolve()), reg=str(reg_path)), encoding="utf-8")
            env = {k2: v for k2, v in os.environ.items() if k2 != "PYTHONPATH"}
            cp = subprocess.run([sys.executable, "-m", "pytest", s["tests"], "-o", "addopts=", "-q", "--tb=short", "-rf", "-p", "no:cacheprovider", "--rootdir", str(dst)],
                                cwd=dst, capture_output=True, text=True, timeout=1800, env=env)
        tail = (cp.stdout or "").strip().splitlines()
        summ = tail[-1] if tail else (cp.stderr or "").strip()[-200:]
        p = int(m.group(1)) if (m := re.search(r"(\d+) passed", summ)) else 0
        f = int(m.group(1)) if (m := re.search(r"(\d+) failed", summ)) else 0
        e = int(m.group(1)) if (m := re.search(r"(\d+) error", summ)) else 0
        row.update(passed=p, failed=f, errors=e, summary=summ)
        b = s["baseline"]
        want = b.get("passed", 0) + b.get("failed", 0)
        if p + f + e == 0 or (want and p + f + e < want):
            row["lamp"] = "RED"
            row["why"] = f"只跑到 {p + f + e} 項(基線 {want} 項):測試組不全或沒收集到,不能算過"
            out.append(row)
            continue
        ok_e = e <= b.get("errors", 0)       # 設定 / 收集錯誤 ≠ 斷言失敗:測試本體沒跑,不能拿來抵基線的「預期失敗」
        row["lamp"] = ("GREEN" if p >= b.get("passed", 0) and f <= b.get("failed", 0) and ok_e
                       else ("YELLOW" if p >= b.get("passed", 0) and ok_e else "RED"))
        if not ok_e:
            row["why"] = f"設定 / 收集錯誤 {e} 項(基線 {b.get('errors', 0)}):測試本體沒跑,不能算過"
        if p > b.get("passed", 0) and f + e < b.get("failed", 0):
            row["better"] = "比原件基線好(本地來源較完整)"
        fl = s.get("env_flake")
        if row["lamp"] == "RED" and fl and f + e > b.get("failed", 0):
            extra = f + e - b.get("failed", 0)
            failed_lines = [ln for ln in (cp.stdout or "").splitlines() if ln.startswith(("FAILED", "ERROR"))]
            pressure = (cp.stdout or "").count(fl["pattern"])
            if p + extra == b.get("passed", 0) and pressure >= extra and len(failed_lines) <= extra:   # 少掉的那幾項全是資源守門拒收
                row["lamp"] = fl.get("lamp", "YELLOW")
                row["env_flake"] = f"{extra} 敗屬環境:{fl['why']}"
        out.append(row)
    progress(100, f"{ACC[13]} 測完")
    cnt = Counter(r["lamp"] for r in out)
    return {"lamp": "RED" if cnt["RED"] else ("YELLOW" if cnt["YELLOW"] or cnt["GRAY"] else "GREEN"), "suites": out}



# ---------------------------------------------------------------- 本地處理(local):來源夾 / zip → 暫存 → 定位各庫 → 建到本地輸出夾
LOCAL_GUIDE = """VIA_VCGC_ENG01 本地處理指令(VCGC 工具;本檔由 local 動詞寫入,可刪)
來源夾:{src}
輸出夾:{out}
管理器:{mgr}

一行跑全部(暫存解壓 → 定位十套 → 改名重組 → 註冊 → check → verify):
  python "{mgr}" local --src "{src}"

看結果:
  python "{mgr}" list  --reg "{reg}"              列 49 支新名模組(--cap Markdown / --kind CLS 可篩)
  python "{mgr}" show  VIA_VCGC_CLS05 --reg "{reg}"   一支的類別 · 函式 · 原檔 · 改動
  python "{mgr}" check  --reg "{reg}"             雜湊 · 語法 · 匯入 · 符號不少
  python "{mgr}" verify --reg "{reg}"             原件測試組改跑新位置,比基線
  python "{mgr}" vcgc   --reg "{reg}"             交給 VCGC 省 Token 工具:pack 索引 + hydra 乾跑(要修 / 改良候選 / 預期)
燈:綠 = 好 · 黃 = 環境或比基線差一點(看說明)· 紅 = 要修 · 灰 = 沒有可比的
規矩:來源一個位元組都不改;zip 只解到輸出夾下的 _staging(不解到來源旁);號碼是擬定號(PROPOSED)。
"""


def _safe_extract(zf, dest: Path, errors: list, label: str) -> None:
    import zipfile
    root = dest.resolve()
    for info in zf.infolist():
        target = (dest / info.filename).resolve()
        if not target.is_relative_to(root):              # 比路徑元件,不比字串開頭(同名前綴的兄弟夾擋下)
            errors.append({"origin": f"{label}!{info.filename}", "why": "zip 路徑跳出暫存夾,略過"})
            continue
        if info.is_dir():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            target.write_bytes(zf.read(info))
        except Exception as ex:  # noqa: BLE001 — 壞成員記錯誤、繼續
            errors.append({"origin": f"{label}!{info.filename}", "why": f"zip 成員讀不到:{ex}"})


def stage_sources(src: Path, staging: Path, errors: list) -> list:
    """來源夾只讀;zip(含第二層 zip)解到 staging。回搜尋根清單。"""
    import zipfile
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    zips = [src] if src.is_file() and src.suffix.lower() == ".zip" else sorted(p for p in src.rglob("*.zip") if "_staging" not in p.parts)
    used = set()
    for z in zips:
        rel = z.relative_to(src).with_suffix("") if src.is_dir() else Path(z.stem)
        base = re.sub(r"[^\w.\-]+", "_", "_".join(rel.parts))[:60] or "zip"
        name, k = base, 2
        while name in used:                  # 不同子夾的同名 zip 各給一個暫存夾,不互相覆蓋、不拼成一套
            name, k = f"{base}_{k}", k + 1
        used.add(name)
        dest = staging / name
        try:
            with zipfile.ZipFile(z) as zf:
                _safe_extract(zf, dest, errors, str(z))
        except (zipfile.BadZipFile, OSError) as ex:
            errors.append({"origin": str(z), "why": f"zip 讀不到:{ex}"})
            continue
        for inner in sorted(dest.rglob("*.zip")):
            try:
                with zipfile.ZipFile(inner) as zf:
                    _safe_extract(zf, inner.with_suffix(""), errors, str(inner))
            except (zipfile.BadZipFile, OSError) as ex:
                errors.append({"origin": str(inner), "why": f"巢狀 zip 讀不到:{ex}"})
    return [src, staging] if src.is_dir() else [staging]   # 指定單一 zip:只找它解出來的內容,不看旁邊的其他交付件


def locate_libs(rules: dict, roots: list, old_reg: dict | None) -> tuple[dict, list]:
    """每套找一個夾 D:規則冊 files(或舊註冊冊記的檔)全在 D 底下;多個候選取路徑尾巴最像規則冊 root、再取路徑最短。"""
    want = {}
    for lib in rules["libs"]:
        req = lib.get("files") or sorted({m["rel"] for m in (old_reg or {}).get("modules", []) if m["lib"] == lib["code"]})
        want[lib["code"]] = (lib, req)
    dirs = []
    for r in roots:
        for d, sub, _f in os.walk(r):
            sub[:] = [x for x in sub if x not in ("__pycache__", ".git", ".venv", "node_modules")]
            dirs.append(Path(d))
    found, miss = {}, []
    for code, (lib, req) in want.items():
        tail = "/".join(Path(lib["root"]).parts[-2:])
        name = Path(lib["root"]).name
        cands = [d for d in dirs if (req and all((d / q).is_file() for q in req)) or (not req and d.name == name and any(d.glob("*.py")))]
        if not cands:
            miss.append({"lib": code, "why": f"本地來源找不到這套(要有 {', '.join(req[:4]) or name})"})
            continue
        cands.sort(key=lambda d: (not d.as_posix().endswith(tail), d.name != name, len(d.as_posix())))
        found[code] = cands[0]
    return found, miss


def run_local(rules: dict, via: Path, a) -> int:
    if not a.src:
        print(f"[{TAG}] local 要 --src <來源夾>")
        return 2
    src = Path(a.src).expanduser().resolve()
    if not src.exists():
        print(f"[{TAG}] 來源不在:{src}")
        return 2
    out_root = Path(a.out).expanduser().resolve() if a.out else (via or HERE) / "VIA_Reports" / "vcgc" / "eng01_local"
    out = out_root / rules["zone"]["package"]
    errors = []
    progress(3, f"{ACC[17]} 暫存解壓(只讀來源)")
    roots = stage_sources(src, out_root / "_staging", errors)
    old = out / REGISTRY_NAME
    old_reg = json.loads(old.read_text(encoding="utf-8")) if old.is_file() else json.loads((HERE / REGISTRY_NAME).read_text(encoding="utf-8")) if (HERE / REGISTRY_NAME).is_file() else None
    progress(15, f"{ACC[3]} 定位十套")
    found, miss = locate_libs(rules, roots, old_reg)
    r2 = json.loads(json.dumps({k: v for k, v in rules.items()}))
    r2["_path"] = rules["_path"] + "(local)"
    for lib in r2["libs"]:
        if lib["code"] in found:
            lib["root"] = str(found[lib["code"]])
    res = []
    for rr in r2.get("resources", []):
        if rr["lib"] in found and rr.get("local_from"):
            res.append(dict(rr, **{"from": str((found[rr["lib"]] / rr["local_from"]).resolve())}))
    r2["resources"] = res
    if old_reg and not old.is_file() and not miss:          # 第一次本地跑:沿用倉內註冊冊的擬定號
        out.mkdir(parents=True, exist_ok=True)
        old.write_text(json.dumps({"modules": old_reg["modules"]}, ensure_ascii=False), encoding="utf-8")
    if miss:
        r2["libs"] = [l for l in r2["libs"] if l["code"] in found]
    reg = build(r2, via, out, apply=not miss)
    if miss:
        reg["missing"] = miss + reg["missing"]
        reg["refused"] = True
        reg["refused_why"] = "本地來源少了整套:一個檔都不寫"
    suite_roots = {}
    for s in rules.get("suites", []):
        if s["lib"] in found and "local_root" in s:
            suite_roots[s["lib"]] = str((found[s["lib"]] / s["local_root"]).resolve())
    if not reg.get("refused"):
        reg["suite_roots"] = suite_roots
        reg["local"] = {"src": str(src), "found": {k: str(v) for k, v in found.items()}, "stage_errors": errors}
        (out / REGISTRY_NAME).write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print_plan(reg)
    for k, v in found.items():
        print(f"  定位 {k} ← {v}")
    for x in miss + errors:
        print(f"  [缺/錯] {x}")
    if reg.get("refused"):
        print(f"  [拒寫] {reg['refused_why']}")
        print("NEXT: 把缺的那套放進來源夾(原 zip 也可以)再跑一次 local")
        return 1
    c = check(out / REGISTRY_NAME)
    print(f"[{TAG}] check {c['lamp']} · {c['counts']}")
    for x in c["rows"]:
        if x["lamp"] != "GREEN":
            print(f"  {x['lamp']:6} {x['new_name']} — {' · '.join(x['why'])}")
    v = verify(out / REGISTRY_NAME, rules)
    print(f"[{TAG}] verify {v['lamp']}")
    for s in v["suites"]:
        base = {k: val for k, val in s["baseline"].items() if k != "why"}
        print(f"  {s['lamp']:6} {s['lib']} {s['kind']} 基線 {base} → " + (s.get("summary") or (f"rc {s.get('rc')}" if "rc" in s else s.get("why", "")))
              + (f" · {s['env_flake']}" if s.get("env_flake") else "") + (f" · {s['better']}" if s.get("better") else ""))
        if s["lamp"] == "RED" and s.get("tail"):
            for ln in s["tail"][-4:]:
                print(f"           RED ↳ {ln}")
    t = vcgc_optimize(out / REGISTRY_NAME, via)
    print_vcgc(t)
    (out_root / "VIA_VCGC_ENG01_TokenReport_latest.json").write_text(json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    if not a.no_guide:
        guide = LOCAL_GUIDE.format(src=src, out=out, mgr=Path(__file__).resolve(), reg=out / REGISTRY_NAME)
        try:
            (src if src.is_dir() else src.parent).joinpath("VIA_VCGC_ENG01_指令說明.txt").write_text(guide, encoding="utf-8")
            print(f"  [指令說明] {(src if src.is_dir() else src.parent) / 'VIA_VCGC_ENG01_指令說明.txt'}")
        except OSError as ex:
            print(f"  [指令說明] 寫不進來源夾:{ex}")
    print(f"  [註冊冊] {out / REGISTRY_NAME}")
    lamp = "RED" if "RED" in (c["lamp"], v["lamp"], t["lamp"]) else ("YELLOW" if "YELLOW" in (c["lamp"], v["lamp"], t["lamp"]) else "GREEN")
    print("NEXT: " + {"GREEN": "全綠:本地結果可用;要進倉再把來源交給 VCGC 收件", "YELLOW": "黃:看上面說明(環境 / 灰 = 沒可比的)",
                      "RED": "紅:把上面紅那幾行貼回 AI"}[lamp])
    return 0 if lamp != "RED" else 1


# ---------------------------------------------------------------- 交給 VCGC 省 Token 工具(鎖冊 token 那支):pack 索引 + hydra 乾跑 → 分類
def token_tool(via: Path) -> Path | None:
    """鎖冊 token 那支;分家副本的鎖冊路徑前綴是 01_VCGC/,倉內是 VeritasIntelligenceAnalytics/;都找不到就取同夾 CGC_MDL158 尾版。"""
    lock = via / "supportive modules" / "registry" / "VIA_ToolVersion_Lock_v0100.json"
    if lock.is_file():
        try:
            rel = json.loads(lock.read_text(encoding="utf-8"))["token"]["path"]
            for cand in (via.parent / rel, via / Path(*Path(rel).parts[1:])):
                if cand.is_file():
                    return cand
        except (ValueError, KeyError, TypeError) as ex:
            print(f"[{TAG}] 鎖冊讀不到 token 路徑({type(ex).__name__}),改取同夾 CGC_MDL158 尾版", file=sys.stderr)
    tails = sorted((via / "supportive modules" / "registry").glob("CGC_MDL158_VIAPanoramaAuditRepair_v*.py"), key=lambda p: p.name)
    return tails[-1] if tails else None


def _binary_open(path: Path, line) -> bool:
    """那一行的每個 open(...):不是二進位模式的都有給 encoding → 真的不用改(工具把 'rb' 當 'r')。"""
    try:
        text = path.read_text(encoding="utf-8").splitlines()[int(line) - 1]
    except (OSError, ValueError, IndexError, TypeError):
        return False
    calls = re.findall(r"open\(\s*[\"']([^\"']*)[\"']([^)]*)\)", text)
    return bool(calls) and all("b" in mode or "encoding" in rest for mode, rest in calls)


def vcgc_optimize(reg_path: Path, via: Path) -> dict:
    """只讀:pack(省 Token 索引)+ hydra(不帶 --apply)。搬家副本不自動改(位元組規則);發現分成 要修 / 改良候選 / 預期(灰)。"""
    reg = json.loads(reg_path.read_text(encoding="utf-8"))
    zone = reg_path.parent
    tool = token_tool(via) if via else None
    out = {"tool": str(tool) if tool else None, "lamp": "GRAY", "pack": None, "hydra": None, "buckets": {}, "rows": []}
    if tool is None:
        out["why"] = "找不到鎖冊 token 工具(CGC_MDL158)"
        return out
    env = dict(os.environ, VIA_FROM_VCGC="YES")
    progress(20, f"{ACC[10]} 省 Token 索引 pack")
    cp = subprocess.run([sys.executable, "-W", "ignore", str(tool), "pack", str(zone)], capture_output=True, text=True, timeout=900, env=env)
    m = re.search(r"索引≈(\d+).*?位元組≈(\d+)", cp.stdout or "")
    out["pack"] = {"rc": cp.returncode, "index_tokens": int(m.group(1)) if m else None, "bytes": int(m.group(2)) if m else None}
    progress(50, f"{ACC[2]} 九頭龍掃描 hydra(乾跑)")
    cp = subprocess.run([sys.executable, "-W", "ignore", str(tool), "hydra", str(zone)], capture_output=True, text=True, timeout=1800, env=env)
    rp = re.search(r"戰報 → (\S+\.json)", cp.stdout or "")
    if not rp or not Path(rp.group(1)).is_file():
        out.update(lamp="YELLOW", why=f"hydra 沒產戰報(rc {cp.returncode})")
        return out
    rep_ = json.loads(Path(rp.group(1)).read_text(encoding="utf-8"))
    out["hydra"] = {"report": rp.group(1), "lamp": rep_["report"].get("lamp"), "by_class": rep_["report"].get("by_class")}
    aliases = set(reg.get("alias_map", {})) | {"mypkg", "mypkg.engine", "adapter", "Core"}
    for f in rep_["before"].get("findings", []):
        name = f["file"]
        moved = name.startswith(("CLS/", "FNC_LIB/"))
        mod = re.search(r"匯入 (\S+) 找不到", f.get("detail", ""))
        if f["cls"] == "UNRESOLVED" and mod and (mod.group(1).split(".")[0] in {a.split(".")[0] for a in aliases} or not moved):
            b = "expected"
            why = "原名經相容別名 / 自測假模組 / 主幹執行期才解出的套件"
        elif f["cls"] == "UNRESOLVED" and mod and not mod.group(1).startswith("VIA_VCGC"):
            b = "expected"
            why = "選配套件(原件包在 try 裡,沒裝走退路)"
        elif f["cls"] == "ENCODING" and _binary_open(zone / name, f.get("line")):
            b = "expected"
            why = "那一行是二進位模式 open(\"rb\"/\"wb\"/\"a+b\"),不需要 encoding(工具誤判)"
        elif moved:
            b = "candidate"
            why = "原件寫法;搬家只改匯入 · 錨 · 橋,不改其餘位元組 → 列入下一版(v0101)改良候選"
        else:
            b = "fix"
            why = "管理器自己的碼,要修"
        out["buckets"][b] = out["buckets"].get(b, 0) + 1
        out["rows"].append({"id": f.get("id"), "file": name, "line": f.get("line"), "cls": f["cls"], "detail": f.get("detail"), "bucket": b, "why": why})
    out["lamp"] = "RED" if out["buckets"].get("fix") else ("YELLOW" if out["buckets"].get("candidate") else "GREEN")
    return out

# ---------------------------------------------------------------- 顯示
def print_plan(reg: dict) -> None:
    c = reg["counts"]
    print(f"[{TAG}] 模組 {c['modules']}(CLS {c['CLS']} · FNC {c['FNC']})· 函式 {c['functions']} · 類別 {c['classes']}(方法 {c['methods']})· 資源 {c['resources']} · 錯 {c['errors']} · 缺 {c['missing']}")
    print("  功能:" + " · ".join(f"{k} {v}" for k, v in c["by_cap"].items()))
    print(f"  編號:{reg['numbering']['status']} — {reg['numbering']['why']}")
    for m in reg["modules"]:
        print(f"  {m['id']:14} {m['new_name']:62} ← {m['lib']} {m['rel']}")
    for x in reg["linked_not_moved"]:
        print(f"  只登記 {x['code']} {x['path']} — {x['why']}")
    for x in reg["errors"] + reg["missing"]:
        print(f"  [錯] {x}")
    pend = sum(1 for v in reg["variants"] if v["ruling"].startswith("PENDING"))
    print(f"  分岔 {len(reg['variants'])} 個名字(全部保留;已裁 {len(reg['variants']) - pend} · 待裁 {pend})")



def print_vcgc(r: dict) -> None:
    p = r.get("pack") or {}
    print(f"[{TAG}] VCGC 省 Token 工具 {r['lamp']} · 工具 {Path(r['tool']).name if r.get('tool') else '—'}"
          + (f" · 索引 ≈{p.get('index_tokens')} token 涵蓋 {p.get('bytes', 0):,} 位元組" if p.get("index_tokens") else ""))
    if r.get("hydra"):
        b = r["buckets"]
        print(f"  hydra(乾跑){r['hydra']['lamp']} · {r['hydra']['by_class']} → 要修 {b.get('fix', 0)} · 改良候選 {b.get('candidate', 0)} · 預期 {b.get('expected', 0)}")
        for x in r["rows"]:
            if x["bucket"] != "expected":
                print(f"  {('紅' if x['bucket'] == 'fix' else '黃')} {x['cls']:10} {x['file']}:{x['line']} — {x['detail'][:70]}")
    elif r.get("why"):
        print(f"  {r['why']}")

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=TAG)
    ap.add_argument("verb", nargs="?", choices=["plan", "build", "list", "show", "check", "verify", "compat", "local", "vcgc"], default="plan")
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--cap")
    ap.add_argument("--kind", choices=["CLS", "FNC"])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--src", help="local:本地來源夾(檔 · 夾 · zip 都行),例 C:\\新增資料夾\\新增資料夾\\NLP")
    ap.add_argument("--out", help="local:輸出夾(預設 <VIA>/VIA_Reports/vcgc/eng01_local)")
    ap.add_argument("--reg", help="list / show / check / verify 改用這本註冊冊(local 產的)")
    ap.add_argument("--no-guide", action="store_true", help="local:不在來源夾寫指令說明")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    rules = load_rules()
    via = find_via()
    regp = Path(a.reg).expanduser().resolve() if a.reg else HERE / REGISTRY_NAME
    if a.verb == "local":
        return run_local(rules, via, a)
    if a.verb == "vcgc":
        if not regp.is_file():
            print(f"[{TAG}] 註冊冊還沒產生:先 build --apply 或 local")
            return 2
        r = vcgc_optimize(regp, via)
        print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else "", end="")
        if not a.json:
            print_vcgc(r)
        (regp.parent / "VIA_VCGC_ENG01_TokenReport_latest.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8") if a.reg else None
        return 0 if r["lamp"] != "RED" else 1
    if a.verb in ("plan", "build"):
        reg = build(rules, via, HERE, apply=(a.verb == "build" and a.apply))
        print(json.dumps(reg, ensure_ascii=False, indent=1) if a.json else "", end="")
        if not a.json:
            print_plan(reg)
            print("NEXT: " + ("check → verify" if a.apply else "確認上表後 build --apply"))
        if reg.get("refused"):
            print(f"  [拒寫] {reg['refused_why']}")
        return 1 if reg.get("refused") else 0
    if not regp.is_file():
        print(f"[{TAG}] 註冊冊還沒產生:先 build --apply")
        return 2
    reg = json.loads(regp.read_text(encoding="utf-8"))
    if a.verb == "list":
        for m in reg["modules"]:
            if (not a.cap or a.cap in (m["cap"], m["cap_tag"])) and (not a.kind or m["kind"] == a.kind):
                print(f"{m['id']:14} {m['cap_zh']:18} {m['new_name']:62} 類別 {len(m['classes'])} · 函式 {len(m['functions'])} · {m['status']}")
        return 0
    if a.verb == "show":
        hit = [m for m in reg["modules"] if a.arg and (a.arg in (m["id"], m["new_name"]) or m["rel"].endswith(a.arg))]
        for m in hit:
            print(json.dumps({k: m[k] for k in ("id", "new_name", "module", "origin", "cap_zh", "classes", "functions", "edits", "status")}, ensure_ascii=False, indent=1))
        return 0 if hit else 1
    if a.verb == "check":
        r = check(regp)
        print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else f"[{TAG}] check {r['lamp']} · {r['counts']}")
        if not a.json:
            for x in r["rows"]:
                if x["lamp"] != "GREEN":
                    print(f"  {x['lamp']:6} {x['new_name']} — {' · '.join(x['why'])}")
        return 0 if r["lamp"] != "RED" else 1
    if a.verb == "verify":
        r = verify(regp, rules)
        print(json.dumps(r, ensure_ascii=False, indent=1) if a.json else f"[{TAG}] verify {r['lamp']}")
        if not a.json:
            for s in r["suites"]:
                base = {k: v for k, v in s["baseline"].items() if k != "why"}
                print(f"  {s['lamp']:6} {s['lib']} {s['kind']} 基線 {base} → " + (s.get("summary") or f"rc {s.get('rc')}" if "why" not in s else s["why"])
                      + (f" · {s['env_flake']}" if s.get("env_flake") else ""))
                if s["lamp"] == "RED" and s.get("tail"):
                    for ln in s["tail"][-4:]:
                        print(f"           RED ↳ {ln}")
        return 0 if r["lamp"] != "RED" else 1
    if a.verb == "compat":
        print("import importlib.util as u; s = u.spec_from_file_location('eng01', r'%s'); m = u.module_from_spec(s); s.loader.exec_module(m)" % Path(__file__).resolve())
        print("m.install_compat()   # 之後 import via_nlp_engine / VUSIPE / v5.via_nlp_reconstruction_v5 … 都指到新名模組")
        return 0
    return 0


# ---------------------------------------------------------------- 自測
def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  ← {note}"))

    rules = load_rules()
    chk("規則冊載到 · 13 類功能 · 5 套搬 · 5 套只登記", len(rules["capabilities"]) == 13 and len(rules["libs"]) == 5 and len(rules["linked_not_moved"]) == 5)
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        via = t / "VIA"
        (via / "supportive modules").mkdir(parents=True)
        pk = via / "src" / "mypkg"
        pk.mkdir(parents=True)
        (pk / "__init__.py").write_text('"""api"""\nfrom .engine import Engine\nfrom .text_ops import split_sentences\n__all__ = ["Engine", "split_sentences"]\n', encoding="utf-8")
        (pk / "text_ops.py").write_text('"""t"""\nfrom __future__ import annotations\nimport re\n\ndef split_sentences(s):\n    return [x for x in re.split(r"[.!?]", s) if x]\n\ndef normalize_text(s):\n    return s.strip()\n', encoding="utf-8")
        (pk / "engine.py").write_text('from .text_ops import split_sentences\nfrom pathlib import Path\nROOT = Path(__file__).resolve().parents[1]\n\nclass Engine:\n    def process(self, s):\n        from . import text_ops\n        return text_ops.normalize_text(" ".join(split_sentences(s)))\n    def summarize(self, s):\n        return s[:5]\n', encoding="utf-8")
        flat = via / "flat"
        flat.mkdir()
        (flat / "Core.py").write_text("def tokenize(s):\n    return s.split()\n", encoding="utf-8")
        (flat / "adapter.py").write_text("from Core import tokenize\n\ndef run(s):\n    return tokenize(s)\n", encoding="utf-8")
        r2 = dict(rules)
        r2["libs"] = [{"code": "L02", "title": "t", "root": "src/mypkg", "glob": "*.py", "package": "mypkg", "stem_override": {"__init__.py": "PackageApi"}},
                      {"code": "L04", "title": "f", "root": "flat", "files": ["Core.py", "adapter.py"], "abs_modules": {"Core": "Core.py", "adapter": "adapter.py"}}]
        r2["edits"] = [{"lib": "L02", "file": "engine.py", "old": "ROOT = Path(__file__).resolve().parents[1]", "new": "ROOT = Path(__file__).resolve().parents[1] / 'RES'", "why": "t"}]
        (via / "src" / "res").mkdir()
        (via / "src" / "res" / "default.json").write_text('{"a": 1}', encoding="utf-8")
        r2["resources"] = [{"lib": "L02", "from": "src/res", "to": "RES/L02/config"}]
        r2["_path"] = "selftest"
        r2["zone"] = dict(rules["zone"], package="VIA_VCGC_STNLP")
        out = t / "registry" / "VIA_VCGC_STNLP"
        out.mkdir(parents=True)
        before = {p: p.read_bytes() for p in via.rglob("*.py")}
        reg = build(r2, via, out, apply=True)
        names = {m["rel"]: m for m in reg["modules"]}
        chk("改名:VIA_VCGC_{CLS|FNC}##_{功能}_{原名}_v0100 · Engine 檔 = CLS · text_ops = FNC",
            names["engine.py"]["kind"] == "CLS" and names["text_ops.py"]["kind"] == "FNC" and names["engine.py"]["new_name"].startswith("VIA_VCGC_CLS01_")
            and names["__init__.py"]["new_name"].endswith("_PackageApi_v0100"), [m["new_name"] for m in reg["modules"]])
        eng = (out / names["engine.py"]["path"]).read_text(encoding="utf-8")
        chk("匯入改指新模組全名(含 from . import x 與函式內的匯入)· 路徑錨照冊改",
            f"from {names['text_ops.py']['module']} import split_sentences" in eng and f"import {names['text_ops.py']['module']} as text_ops" in eng
            and "parents[1] / 'RES'" in eng, eng[:600])
        chk("檔頭第 3 行橋標記 · 橋在 __future__ 之後", eng.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
            and (out / names["text_ops.py"]["path"]).read_text(encoding="utf-8").index("from __future__") < (out / names["text_ops.py"]["path"]).read_text(encoding="utf-8").index("[VIA:ACCEL-BRIDGE:v0111] SuperAccel"))
        chk("原檔一個位元組都沒變", before == {p: p.read_bytes() for p in via.rglob("*.py")})
        regp = out / REGISTRY_NAME
        chk("註冊冊:號碼 PROPOSED · 別名表 · 編輯紀錄", regp.is_file() and all(m["status"] == "PROPOSED" for m in reg["modules"])
            and reg["alias_map"].get("mypkg") == names["__init__.py"]["module"] and reg["alias_map"].get("Core") and names["engine.py"]["edits"])
        c = check(regp)
        chk("check:每支匯入得了 · 雜湊對 · 符號不少 → 綠", c["lamp"] == "GREEN", c)
        install_compat(regp)
        import mypkg  # noqa: F401 — 走別名
        from mypkg.engine import Engine as E2
        import adapter as ad
        chk("相容別名:import mypkg / mypkg.engine / adapter 都拿到新名模組且能跑",
            E2().process("a. b") == "a  b" and ad.run("x y") == ["x", "y"] and mypkg.split_sentences("a.b") == ["a", "b"], E2().process("a. b"))
        chk("分岔帳:同名不同內容全部保留(待裁決)", isinstance(reg["variants"], list))
        old_ids = {m["origin"]: m["id"] for m in reg["modules"]}
        reg_bytes = regp.read_bytes()
        (flat / "adapter.py").rename(flat / "adapter.py.bak")
        reg_miss = build(r2, via, out, apply=True)
        chk("來源少一支:拒寫(refused)· 舊註冊冊一位元組不變", reg_miss["refused"] and regp.read_bytes() == reg_bytes, reg_miss.get("missing"))
        (flat / "adapter.py.bak").rename(flat / "adapter.py")
        (flat / "Extra.py").write_text("def keyword_rank(x):\n    return sorted(x)\n", encoding="utf-8")
        r2["libs"][1]["files"].insert(0, "Extra.py")
        reg_add = build(r2, via, out, apply=True)
        new_ids = {m["origin"]: m["id"] for m in reg_add["modules"]}
        chk("加一支新檔:舊的號一個都不變,新檔拿下一個號", all(new_ids[o] == i for o, i in old_ids.items())
            and new_ids["flat/Extra.py"] not in old_ids.values(), (old_ids, new_ids))
        reg = reg_add
        names = {m["rel"]: m for m in reg["modules"]}
        (out / names["text_ops.py"]["path"]).write_text("x = 1\n", encoding="utf-8")
        c2 = check(regp)
        chk("改壞一支:check 紅(雜湊 · 符號少了)", c2["lamp"] == "RED")
        (out / "RES" / "L02" / "config" / "default.json").write_text("{}", encoding="utf-8")
        c3 = check(regp)
        chk("改了資源(設定 / 字庫):check 紅(資源雜湊)", any(r["id"] == "RES" and r["lamp"] == "RED" and "雜湊" in r["why"][0] for r in c3["rows"]), c3["rows"][-2:])
        stray = out / "RES" / "L02" / "config" / "old_delivery.json"
        stray.write_text('{"from": "previous delivery"}', encoding="utf-8")
        c4 = check(regp)
        reg_rb = build(r2, via, out, apply=True)
        c5 = check(regp)
        chk("舊交付留下的資源:check 紅;重建把它搬到 _retired(不刪)· 重建後不再作用 · check 回綠",
            any(r["id"] == "RES" and "old_delivery.json" in r["new_name"] for r in c4["rows"] if r["lamp"] == "RED")
            and not stray.exists() and reg_rb.get("retired_resources") == ["RES/L02/config/old_delivery.json"]
            and any((out / "_retired").rglob("old_delivery.json")) and c5["lamp"] != "RED", (reg_rb.get("retired_resources"), c5["lamp"]))
        import zipfile
        hs = t / "host" / "新增資料夾"
        hs.mkdir(parents=True)
        with zipfile.ZipFile(hs / "flat_pkg.zip", "w") as zf:
            for p in flat.glob("*.py"):
                zf.write(p, f"deliv/flat/{p.name}")
            zf.writestr("../evil.py", "x=1")
            zf.writestr("../flat_pkg2/sib.py", "x=1")        # 同名前綴的兄弟夾(字串開頭比對會放行)
        before_src = {p: p.read_bytes() for p in hs.rglob("*") if p.is_file()}
        errs = []
        roots = stage_sources(hs, t / "work" / "_staging", errs)
        found, miss = locate_libs(r2, roots, {"modules": reg["modules"]})
        hs2 = t / "host2"
        sib = hs2 / "old" / "flat"
        sib.mkdir(parents=True)
        shutil.copyfile(hs / "flat_pkg.zip", hs2 / "flat_pkg.zip")
        for p in flat.glob("*.py"):
            (sib / p.name).write_text("# old\n" + p.read_text(encoding="utf-8"), encoding="utf-8")
        roots1 = stage_sources(hs2 / "flat_pkg.zip", t / "work1" / "_staging", [])
        f1, _m1 = locate_libs(r2, roots1, {"modules": reg["modules"]})
        chk("local:指定單一 zip 只找它的內容(旁邊舊交付件不會被選)", "_staging" in str(f1.get("L04", "")) and roots1 == [t / "work1" / "_staging"], (roots1, f1))
        chk("local:zip 解到暫存(不解到來源旁 · 跳出路徑擋下)· 依檔名定位 L04 · 缺 L02 照實列 · 來源不變",
            found.get("L04", Path()).name == "flat" and "_staging" in str(found["L04"]) and any(x["lib"] == "L02" for x in miss)
            and sum("跳出" in e["why"] for e in errs) >= 2 and not (t / "work" / "_staging" / "flat_pkg2").exists()
            and before_src == {p: p.read_bytes() for p in hs.rglob("*") if p.is_file()}, (found, miss, errs))
        hs3 = t / "host3"
        for sub, fn in (("a", "core.py"), ("b", "adapter.py")):
            (hs3 / sub).mkdir(parents=True)
            with zipfile.ZipFile(hs3 / sub / "delivery.zip", "w") as zf:
                zf.writestr(f"pkg/{fn}", "x = 1\n")
        stage_sources(hs3, t / "work3" / "_staging", [])
        pk = [sorted(p.name for p in d.glob("*.py")) for d in (t / "work3" / "_staging").rglob("pkg")]
        chk("local:不同子夾的同名 zip 各解一個暫存夾(不拼成一套)", sorted(pk) == [["adapter.py"], ["core.py"]], pk)
        if importlib.util.find_spec("pytest") is not None:
            st = t / "suite_err"
            st.mkdir()
            (st / "test_x.py").write_text("import pytest\n@pytest.fixture\ndef boom():\n    raise RuntimeError('setup')\n"
                                          "@pytest.mark.parametrize('i', [1, 2, 3])\ndef test_a(boom, i):\n    assert False\n", encoding="utf-8")
            rp = t / "vreg" / REGISTRY_NAME
            rp.parent.mkdir()
            rp.write_text(json.dumps({"modules": [], "alias_map": {}, "suite_roots": {"LX": str(st)}}), encoding="utf-8")
            vr = verify(rp, {"suites": [{"lib": "LX", "kind": "pytest", "root": "nope", "tests": ".", "baseline": {"passed": 0, "failed": 3}}]})
            row = vr["suites"][0]
            chk("verify:設定錯誤不能抵基線的預期失敗(0 過 · 3 錯 → 紅)", row["lamp"] == "RED" and row.get("errors") == 3, row)
        (t / "rep").mkdir()
        (t / "rep" / "selftest.json").write_text(json.dumps({"tests": [{"name": "a", "status": "PASS"}, {"name": "checkpoint_resume", "status": "FAIL", "detail": "x"}]}), encoding="utf-8")
        sf = suite_fails({"file": "selftest.json"}, t / "rep")
        chk("verify:CLI 自測結果檔 → 列出 FAIL 項目(名稱 — 說明)", sf == ["checkpoint_resume — x"] and suite_fails(None, t) == [], sf)
        bo = t / "bo.py"
        bo.write_text('with p.open("rb") as s:\nwith p.open("r") as s:\nwith a.open("wb") as k, c.open("w", encoding="utf-8") as l:\n', encoding="utf-8")
        chk("vcgc:二進位 open 不算缺 encoding(工具誤判分到預期)· 文字模式沒給照算",
            _binary_open(bo, 1) and not _binary_open(bo, 2) and _binary_open(bo, 3))
        sys.meta_path[:] = [f for f in sys.meta_path if not isinstance(f, _Alias)]
        for k in [k for k in sys.modules if k.startswith(("mypkg", "adapter", "Core", "VIA_VCGC_STNLP"))]:
            del sys.modules[k]
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    n = sum(ok)
    print("%s selftest %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"))
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
