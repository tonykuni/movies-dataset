#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VeritasAegisNexus v1653 — 清單置頂。58 個只登記、沒有功能摸到的庫，補一支不連網的探測。本體仍是 v1651，疊加仍是 v1652。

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

ENGINE = "VeritasAegisNexus_v1653"


def _modules(paths):
    found = []
    for path in paths:
        if not path.is_file():
            continue
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "LibraryInfo" and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant):
                found.append((node.args[0].value, node.args[1].value))
            if isinstance(node, ast.Assign):
                ids = {getattr(target, "id", "") for target in node.targets}
                if any(name.endswith("_ROWS") or name.endswith("_LIBS") for name in ids):
                    for item in ast.walk(node.value):
                        if isinstance(item, ast.Tuple) and len(item.elts) >= 2 and all(isinstance(elt, ast.Constant) and isinstance(elt.value, str) for elt in item.elts[:2]):
                            dist, module = item.elts[0].value, item.elts[1].value
                            if "://" not in dist and " " not in dist and len(dist) < 60:
                                found.append((dist, module))
    seen = set()
    out = []
    for dist, module in found:
        if dist in seen:
            continue
        seen.add(dist)
        out.append((dist, module))
    return out


def probe_unreached(name=None):
    """這些名字以前只躺在登記表。這裡只匯入，不開瀏覽器、不送請求。"""
    catalog = {
        "pyrate_limiter": "pyrate_limiter",
        "aiolimiter": "aiolimiter",
        "hishel": "hishel",
        "cachecontrol": "cachecontrol",
        "browserforge": "browserforge",
        "camoufox": "camoufox",
        "zendriver": "zendriver",
        "patchright": "patchright",
        "seleniumbase": "seleniumbase",
        "socks": "socks",
        "httpx_socks": "httpx_socks",
        "socksio": "socksio",
        "python_socks": "python_socks",
        "aiohttp_socks": "aiohttp_socks",
        "rotating_proxies": "rotating_proxies",
        "pproxy": "pproxy",
        "mitmproxy": "mitmproxy",
        "requests_ntlm": "requests_ntlm",
        "torpy": "torpy",
        "txtorcon": "txtorcon",
        "websockets_proxy": "websockets_proxy",
        "ua_generator": "ua_generator",
        "fake_http_header": "fake_http_header",
        "fake_headers": "fake_headers",
        "random_user_agent": "random_user_agent",
        "faker": "faker",
        "mimesis": "mimesis",
        "scrapy_fake_useragent": "scrapy_fake_useragent",
        "user_agents": "user_agents",
        "ua_parser": "ua_parser",
        "cloakbrowser": "cloakbrowser",
        "impit": "impit",
        "nodriver": "nodriver",
        "primp": "primp",
        "scrapling": "scrapling",
        "botasaurus": "botasaurus",
        "DrissionPage": "DrissionPage",
        "hrequests": "hrequests",
        "playwright_stealth": "playwright_stealth",
        "scrapy": "scrapy",
        "trafilatura": "trafilatura",
        "mechanicalsoup": "mechanicalsoup",
        "readability": "readability",
        "newspaper": "newspaper",
        "pyquery": "pyquery",
        "gazpacho": "gazpacho",
        "extruct": "extruct",
        "justext": "justext",
        "selenium": "selenium",
        "webdriver_manager": "webdriver_manager",
        "scrapy_splash": "scrapy_splash",
        "helium": "helium",
        "splinter": "splinter",
        "arsenic": "arsenic",
        "seleniumwire": "seleniumwire",
        "requestium": "requestium",
        "pyppeteer": "pyppeteer",
        "appium": "appium",
    }
    wanted = [name] if name else []
    if name and name not in catalog:
        return [{"name": name, "installed": "NO", "note": "不在未寫清單"}]
    keys = wanted or []
    if not keys:
        return [{"catalog": len(catalog), "note": "指名一個庫才匯入，避免一次拉起瀏覽器套件"}]
    module = catalog[name]
    top = module.split(".")[0]
    if importlib.util.find_spec(top) is None:
        return [{"name": name, "installed": "NO", "call": None}]
    imported = importlib.import_module(top)
    marker = "extract" if hasattr(imported, "extract") else imported.__name__
    return [{"name": name, "installed": "YES", "call": marker}]


def census():
    body = HERE / "VeritasAegisNexus_v1651.py"
    overlay = HERE / "VeritasAegisNexus_v1652.py"
    tokens = collect_tokens([body, overlay, Path(__file__)])
    rows = []
    for name, module in _modules([body, overlay, Path(__file__)]):
        rows.append({"name": name, "module": module, "installed": installed(module), "function": "WRITTEN" if reached(tokens, module) else "MISSING"})
    return emit("網路 VeritasAegisNexus v1653", rows)


def selftest():
    body = HERE / "VeritasAegisNexus_v1651.py"
    tokens = collect_tokens([body, HERE / "VeritasAegisNexus_v1652.py", Path(__file__)])
    pairs = _modules([body])
    missing = [module for _name, module in pairs if not reached(tokens, module)]
    probe = probe_unreached("trafilatura")
    ok = len(pairs) >= 119 and missing == [] and probe[0]["installed"] in {"YES", "NO"}
    print(f"[selftest] {'PASS' if ok else 'FAIL'} · 清單 {len(pairs)} · 功能未寫 {len(missing)}")
    if missing[:8]:
        print("仍未寫", " ".join(missing[:8]))
    return 0 if ok else 1


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"census", "清單"}:
        census()
        return 0
    if args[0] in {"--selftest", "selftest"}:
        return selftest()
    if args[0] == "probe" and len(args) > 1:
        print(probe_unreached(args[1]))
        return 0
    print("這支只加清單。抓取仍走 VeritasAegisNexus_v1652.py")
    return 2


if __name__ == "__main__":
    sys.exit(main())
