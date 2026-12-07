#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VeritasCeleritas v1146 — 最新加速器接上已補完的網路工具，名字去重。

底是 v1144。網路工具用 v1655（v1653 再加上 20 個原本沒寫的功能）。
兩邊都有的名字留下加速器那一個，不覆蓋。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load(path: Path, name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _find(name: str) -> Path | None:
    found = [_HERE / name, _HERE.parent / "network" / name, _HERE.parent / "accelerator" / name]
    cursor = _HERE
    while cursor.parent != cursor:
        found.append(cursor / "network" / name)
        found.append(cursor / "accelerator" / name)
        cursor = cursor.parent
    for path in found:
        if path.is_file():
            return path
    return None


_CEL = _load(_find("VeritasCeleritas_v1144.py"), "VeritasCeleritas_v1144_body")
_NET = _load(_find("VeritasAegisNexus_v1655.py"), "VeritasAegisNexus_v1655_body")

_g = globals()
for _name, _value in vars(_CEL).items():
    if _name.startswith("__") and _name not in ("__version__", "__all__"):
        continue
    _g[_name] = _value

_ADDED = []
_KEPT = {}
for _name, _value in vars(_NET).items():
    if _name.startswith("_"):
        continue
    if _name in _g:
        _KEPT[_name] = _g[_name]
        continue
    _g[_name] = _value
    _ADDED.append(_name)


def accel_map(func, items, **kw):
    """原本加速器的名字。順序照 xmap，不去重。"""
    kw.setdefault("dedupe", False)
    return xmap(func, list(items), **kw)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("OK " if cond else "FAIL ") + name + ((" · " + str(note)) if note else ""))

    chk("version stays 1.18.0", __version__ == "1.18.0", __version__)
    chk("extra 20 still there", extra20_registry()["n"] == 20)
    chk("network version kept", ENGINE_VERSION == "1.67.0")
    chk("twenty new tools added", all(name in _ADDED for name in ("net_yarl", "net_bs4", "net_tenacity", "net_hyperlink")))
    chk("xmap was not replaced", xmap.__module__ == "VeritasCeleritas_v1144_body")
    owned = [name for name, value in _KEPT.items() if getattr(value, "__module__", "") == "VeritasCeleritas_v1144_body"]
    chk("collisions keep the accelerator object", len(owned) > 10, len(owned))
    chk("accel_map keeps duplicates", list(accel_map(lambda n: n + 1, [1, 1, 3])) == [2, 2, 4])
    chk("new parser runs", net_bs4()["value"] == "台積電" and net_bs4()["backend"] == "bs4")
    print(f"{sum(ok)}/{len(ok)} added {len(_ADDED)} kept {len(_KEPT)}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
