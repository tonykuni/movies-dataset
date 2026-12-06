#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VeritasCeleritas v1145 — 一支引擎。

底是 v1144（EXTRA 20 與先前每一個名字都留著，一個都不改寫）。
原本加速器有、v1144 沒有的 accel_map，補上。
網路工具 v1653 有、v1144 沒有的公開名字，補上。兩邊都有的名字留下加速器那一個。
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


_CEL = _load(_HERE / "VeritasCeleritas_v1144.py", "VeritasCeleritas_v1144_body")
_NET = _load(_HERE / "VeritasAegisNexus_v1653.py", "VeritasAegisNexus_v1653_body")

_g = globals()
for _name, _value in vars(_CEL).items():
    if _name.startswith("__") and _name not in ("__version__", "__all__"):
        continue
    _g[_name] = _value

_ADDED = []
for _name, _value in vars(_NET).items():
    if _name.startswith("_") or _name in _g:
        continue
    _g[_name] = _value
    _ADDED.append(_name)

if hasattr(_NET, "selftest"):
    net_selftest = _NET.selftest


def accel_map(func, items, **kw):
    """原本加速器的名字。順序照 xmap，不去重。"""
    kw.setdefault("dedupe", False)
    return xmap(func, list(items), **kw)


def celeritas():
    cross_init(silent=True)
    return sys.modules[__name__]


def selftest() -> int:
    ok = []

    def chk(name, cond):
        ok.append(bool(cond))
        print(("OK " if cond else "FAIL ") + name)

    chk("version stays 1.18.0", __version__ == "1.18.0")
    chk("extra 20 still there", extra20_registry()["n"] == 20)
    chk("network version kept", ENGINE_VERSION == "1.67.0")
    chk("http_json added", callable(http_json))
    chk("net20 added", net20_selftest().get("ok") is True)
    chk("accel_map keeps duplicates", list(accel_map(lambda n: n + 1, [1, 1, 3])) == [2, 2, 4])
    chk("xmap was not replaced", xmap.__module__ == "VeritasCeleritas_v1144_body")
    chk("added without clobber", "http_json" in _ADDED and "xmap" not in _ADDED and len(_ADDED) > 100)
    print(f"{sum(ok)}/{len(ok)} added {len(_ADDED)}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
