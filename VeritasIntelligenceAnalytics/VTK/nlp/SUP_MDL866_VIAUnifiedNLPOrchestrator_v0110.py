#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0110 — 16 個舊工具加 30 個本機庫，清單置頂。安裝與功能一起看。不取代 v0109。

無參數或 census：先印清單。每一列有安裝、有沒有寫進功能。
未寫功能的排最上面，其次是沒安裝的。不連網、不代裝、不啟動瀏覽器。
"""
from __future__ import annotations

# ===== [VIA:ACCEL-BRIDGE:v0100] SuperAccel 加速器橋（缺席不影響） =====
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
except Exception:
    VIA_ACCEL = None

import ast
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

STDLIB = {"threading", "asyncio", "sys", "os", "re", "json", "pathlib", "math", "time", "random", "hashlib", "sqlite3", "ssl", "contextlib"}


def _strings(node):
    found = set()
    for item in ast.walk(node):
        if isinstance(item, ast.Constant) and isinstance(item.value, str) and 1 < len(item.value) < 120 and "://" not in item.value:
            found.add(item.value)
    return found


def _tokens(fn):
    found = set()
    for item in ast.walk(fn):
        if isinstance(item, ast.Name):
            found.add(item.id)
        elif isinstance(item, ast.Attribute):
            found.add(item.attr)
        elif isinstance(item, ast.Import):
            for alias in item.names:
                found.add(alias.name)
        elif isinstance(item, ast.ImportFrom) and item.module:
            found.add(item.module)
        elif isinstance(item, ast.Constant) and isinstance(item.value, str) and len(item.value) < 120:
            found.add(item.value)
    return found


def _written(fn):
    body = [node for node in fn.body if not (isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant) and isinstance(node.value.value, str))]
    return not (len(body) == 1 and isinstance(body[0], (ast.Pass, ast.Raise)))


def collect_tokens(paths):
    catalogs = {}
    refs = []
    for path in paths:
        if not path.is_file():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        catalogs[target.id] = _strings(node.value)
            elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
                catalogs[node.target.id] = _strings(node.value)
            elif isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, ast.AnnAssign) and getattr(item.target, "id", "") == "LIBRARIES" and item.value is not None:
                        catalogs["LIBRARIES"] = _strings(item.value)
                        catalogs["LibraryRegistry"] = catalogs["LIBRARIES"]
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _written(node):
                refs.append(_tokens(node))
    reached = set()
    for bag in refs:
        reached |= bag
    changed = True
    while changed:
        changed = False
        extra = set()
        for name in list(reached):
            if name in catalogs:
                extra |= catalogs[name]
        if not extra <= reached:
            reached |= extra
            changed = True
    return reached


def reached(tokens, module):
    top = module.split(".")[0]
    for token in tokens:
        head = token.split(".")[0].replace("-", "_")
        if token in {module, top} or head == top or token.startswith(top + ".") or token.startswith(module + "."):
            return True
    return False


def installed(module):
    top = module.split(".")[0].replace("-", "_")
    if top in STDLIB or module in STDLIB:
        return "STDLIB"
    try:
        return "YES" if importlib.util.find_spec(module.split(".")[0]) is not None else "NO"
    except (ValueError, ModuleNotFoundError):
        return "NO"


def emit(title, rows):
    missing_fn = [row for row in rows if row["function"] != "WRITTEN"]
    not_in = [row for row in rows if row["installed"] == "NO"]
    print(f"清單 {len(rows)} · {title}")
    print(f"安裝 YES {sum(row['installed']=='YES' for row in rows)} · NO {len(not_in)} · STDLIB {sum(row['installed']=='STDLIB' for row in rows)}")
    print(f"功能 WRITTEN {sum(row['function']=='WRITTEN' for row in rows)} · MISSING {len(missing_fn)}")
    print("未寫功能的在最上面，其次是沒安裝的。")
    rows = sorted(rows, key=lambda row: (row["function"] == "WRITTEN", row["installed"] in {"YES", "STDLIB"}, row["name"]))
    print(f"{'功能':<8} {'安裝':<7} {'名稱'}")
    for row in rows:
        print(f"{row['function']:<8} {row['installed']:<7} {row['name']}")
    return {"rows": len(rows), "missing_function": len(missing_fn), "not_installed": len(not_in)}

ENGINE = "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0110"


def _pairs():
    pairs = []
    prior = HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0107.py"
    latest = HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0109.py"
    if prior.is_file():
        tree = ast.parse(prior.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and any(getattr(target, "id", "") == "TOOL_MODULES" for target in node.targets):
                table = ast.literal_eval(node.value)
                pairs.extend(table.items())
    if latest.is_file():
        tree = ast.parse(latest.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and any(getattr(target, "id", "") == "LIBS" for target in node.targets):
                for elt in node.value.elts:
                    if isinstance(elt, ast.Tuple) and len(elt.elts) >= 2:
                        pairs.append((elt.elts[0].value, elt.elts[1].value))
    return pairs


def census():
    files = [
        HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0107.py",
        HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0109.py",
        Path(__file__),
    ]
    tokens = collect_tokens(files)
    rows = []
    for name, module in _pairs():
        rows.append({"name": name, "module": module, "installed": installed(module), "function": "WRITTEN" if reached(tokens, module) else "MISSING"})
    return emit("NLP／Markdown SUP_MDL866 v0110", rows)


def selftest():
    files = [
        HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0107.py",
        HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0109.py",
        Path(__file__),
    ]
    tokens = collect_tokens(files)
    pairs = _pairs()
    missing = [name for name, module in pairs if not reached(tokens, module)]
    ok = len(pairs) == 46 and missing == []
    print(f"[selftest] {'PASS' if ok else 'FAIL'} · 清單 {len(pairs)} · 功能未寫 {missing or '0'}")
    return 0 if ok else 1


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"census", "清單"}:
        census()
        return 0
    if args[0] in {"--selftest", "selftest"}:
        return selftest()
    print("跑清洗與 30 庫請叫 v0109。這支只負責清單。")
    return 2


if __name__ == "__main__":
    sys.exit(main())
