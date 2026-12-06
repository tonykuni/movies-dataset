#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG053_ParamEngineMap v0108 — thin tail (v0100–v0107 untouched): the network-tool bridge is back.

v0107 (VDF-REQ077) was written as a short thin tail and left out the [VIA:NET-BRIDGE] block that v0105 and v0106 carry.
The VDF all-import order (batch 115: every VDF live tail carries the unified network-tool bridge) then failed on one file,
and CGC_MDL156 accelerator control went RED, which stops the daily backup (Fail-Closed).
This version only adds that bridge, copied word for word from v0106; ENG053 still makes no network call (the bridge loads
lazily and does not connect). Everything else (orders book at its newest version · unify · derive · consolidate · run) is v0107.
No VCGC import (system independence).
用法:python VDF_ENG053_ParamEngineMap_v0108.py unify|derive [--apply] | consolidate | run | --selftest
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
try:
    import os as _sa_os
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_hit = None
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.append(_sa_Path(_sa_os.environ["VIA_REPO"]).resolve())
    for _sa_r in _sa_roots:
        for _sa_q in (_sa_r, *_sa_r.parents):
            for _sa_c in (_sa_q / "supportive modules", _sa_q / "VeritasIntelligenceAnalytics" / "supportive modules"):
                if (_sa_c / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit:
                break
        if _sa_hit:
            break
    if _sa_hit and str(_sa_hit) not in _sa_sys.path:
        _sa_sys.path.insert(0, str(_sa_hit))
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測會把它記成黃)
# ===== [VIA:ACCEL-BRIDGE:END] =====
# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(操作員 2026-11-25「網路工具也要強制加入」;從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
VIA_NET_TOOL_PATH = None
try:
    import os as _nb_os
    from pathlib import Path as _nb_Path
    _nb_roots = [_nb_Path(__file__).resolve(), _nb_Path.cwd().resolve()]
    if _nb_os.environ.get("VIA_REPO"):
        _nb_roots.append(_nb_Path(_nb_os.environ["VIA_REPO"]).resolve())
    for _nb_r in _nb_roots:
        for _nb_q in (_nb_r, *_nb_r.parents):
            for _nb_dir in (_nb_q / "supportive modules" / "network", _nb_q / "VeritasIntelligenceAnalytics" / "supportive modules" / "network"):
                _nb_hits = sorted(_nb_dir.glob("via_net_unified_v*.py")) if _nb_dir.is_dir() else []
                if _nb_hits:
                    VIA_NET_TOOL_PATH = str(_nb_hits[-1])
                    break
            if VIA_NET_TOOL_PATH:
                break
        if VIA_NET_TOOL_PATH:
            break
except Exception:  # noqa: BLE001
    VIA_NET_TOOL_PATH = None


def _via_net():
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT:載入不出網,真的連線才看閘);缺席回 None(誠實)"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        _nb_spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        _nb_mod = _nb_ilu.module_from_spec(_nb_spec)
        _nb_spec.loader.exec_module(_nb_mod)
        return _nb_mod
    except Exception:  # noqa: BLE001
        return None
# ===== [VIA:NET-BRIDGE:END] =====

import importlib.util
import re
import sys
from pathlib import Path

STEM = "VDF_ENG053_ParamEngineMap"
VERSION = "v0108"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + VERSION, PRIOR_PATH)
P = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = P
_spec.loader.exec_module(P)
UNIFIED_ALIAS = P.UNIFIED_ALIAS                                            # VDF_SSOTSync harvests the alias table from the tail: forward as-is


def __getattr__(name):  # TAILAPI: names this tail does not override come from the prior version
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(P, name)


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        return selftest()
    return P.main()


def selftest() -> int:
    import ast
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:240]) if note else ''}", flush=True)

    print(f"=== {TAG} · self-test (zero network) ===", flush=True)
    chk("① prior loaded by glob: %s" % PRIOR_PATH.name, _vnum(PRIOR_PATH) == _vnum(__file__) - 1,
        PRIOR_PATH.name)
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {t.id for n in ast.walk(tree) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    funcs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    chk("② AST: network-tool bridge present (VIA_NET_TOOL_PATH assigned · _via_net defined · marker before END)",
        "VIA_NET_TOOL_PATH" in names and "_via_net" in funcs and "[VIA:NET-BRIDGE:v0100]" in src and "[VIA:NET-BRIDGE:END]" in src)
    tool = _via_net()
    chk("③ network tool loads at run time (no connection made)", VIA_NET_TOOL_PATH is not None and tool is not None,
        Path(VIA_NET_TOOL_PATH).name if VIA_NET_TOOL_PATH else "missing")
    v0102 = P.V0102
    chk("④ v0107 rebinding still active (orders book at its newest version)",
        v0102._ready_lanes is P._ready_lanes, v0102.BOOKS["orders"])
    me = sys.modules[__name__]
    miss = [n for n in dir(P) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑤ TAILAPI: every public name of %s reachable from this tail · alias table forwarded" % PRIOR_PATH.stem,
        not miss and UNIFIED_ALIAS == P.UNIFIED_ALIAS, miss[:5])
    chk("⑥ accelerator loaded at run time (VIA_ACCEL is not None)", VIA_ACCEL is not None)
    good = all(ok)
    print(f"[{'PASS' if good else 'FAIL'}] {TAG} selftest · {sum(ok)}/{len(ok)}(前版鏈自測不在這裡重跑;要看請 v0107 --selftest)", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
