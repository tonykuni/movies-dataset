#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG053_ParamEngineMap v0107 — thin tail (v0100–v0106 untouched): the orders book is read at its newest version.

VDF-REQ077 (operator 2026-12-03, "Resolve from official list"): VDF_Fetch_Orders_v0100.json carries a wrong Yahoo symbol
(order #002: 3324.TW; 3324 is TPEx = 3324.TWO). The corrected book is VDF_Fetch_Orders_v0101.json (only that field changed).
v0102 pins the orders book twice — BOOKS["orders"] (load_books / build_map "books") and _ready_lanes() — and v0104 only
re-pointed books ① ②, so the corrected version would never reach the parameter-engine map.
This version, rebinding in the defining module (v0102, found by walking the P chain):
  ① BOOKS["orders"] = newest VDF_Fetch_Orders_v#### (glob, exactly four digits); no file on disk → v0102's pin stays (load_books marks it missing);
  ② _ready_lanes() reads BOOKS["orders"] instead of the literal v0100 name.
ENG053 does not hand codes to Yahoo (VDF_ENG050 OrderFetch does, and it already loads VDF_Fetch_Orders_v*.json by glob), so no
symbol resolution is needed here. Everything else (unify · derive · consolidate · run) is v0106. No VCGC import (system independence).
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

import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

STEM = "VDF_ENG053_ParamEngineMap"
VERSION = "v0107"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve().parent
ORDERS_STEM = "VDF_Fetch_Orders"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + VERSION, PRIOR_PATH)
P = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = P
_spec.loader.exec_module(P)
UNIFIED_ALIAS = P.UNIFIED_ALIAS                                            # VDF_SSOTSync harvests the alias table from the tail: forward as-is
VDF = HERE.parent


def __getattr__(name):  # TAILAPI: names this tail does not override come from the prior version
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(P, name)


def _home_of(name: str):
    """The module in the P chain whose own globals define `name` (the defining module)."""
    m, seen = P, set()
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        fn = vars(m).get(name)
        if fn is not None and getattr(fn, "__globals__", None) is vars(m):
            return m
        m = vars(m).get("P")
    return None


V0102 = _home_of("_ready_lanes")
ORDERS_PINNED = V0102.BOOKS["orders"]
_PRIOR_READY_LANES = V0102._ready_lanes


def newest_orders(folder: Path) -> Path | None:
    rx = re.compile(r"^" + re.escape(ORDERS_STEM) + r"_v(\d{4})\.json$")
    hits = [p for p in Path(folder).glob(ORDERS_STEM + "_v*.json") if rx.match(p.name)]
    return max(hits, key=lambda p: int(rx.match(p.name).group(1))) if hits else None


def repoint_orders() -> str:
    """BOOKS['orders'] of v0102 = newest orders book in v0102's VDF folder (pin kept when none is on disk)."""
    nb = newest_orders(V0102.VDF)
    V0102.BOOKS["orders"] = nb.name if nb is not None else ORDERS_PINNED
    return V0102.BOOKS["orders"]


def _ready_lanes() -> set:
    """v0102 _ready_lanes reading BOOKS['orders'] (newest version) instead of the literal v0100 file."""
    try:
        d = json.loads((V0102.VDF / V0102.BOOKS["orders"]).read_text(encoding="utf-8-sig"))
        out = set()
        for o in d.get("orders", []):
            lanes = o.get("lanes") or {}
            if isinstance(lanes, dict):
                for name, spec in lanes.items():
                    if str(spec.get("state", "READY")).startswith("READY"):
                        out.add(name)
            else:
                out.update(str(x) for x in lanes)
        return out
    except Exception:  # noqa: BLE001 — same contract as v0102: unreadable book = no READY lane
        return set()


repoint_orders()                                                           # ①
V0102._ready_lanes = _ready_lanes                                          # ② rebinding in the defining module (build_map calls it by global name)


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        return selftest()
    return P.main()


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:240]) if note else ''}", flush=True)

    print(f"=== {TAG} · self-test (temp folder only · zero network) ===", flush=True)
    chk("① defining module found: _ready_lanes / BOOKS live in %s" % Path(V0102.__file__).stem,
        Path(V0102.__file__).stem == STEM + "_v0102" and ORDERS_PINNED == "VDF_Fetch_Orders_v0100.json", ORDERS_PINNED)
    keep_vdf, keep_orders = V0102.VDF, V0102.BOOKS["orders"]
    with tempfile.TemporaryDirectory(prefix="eng053_v0107_") as td:
        vdf = Path(td)
        (vdf / "VDF_Fetch_Orders_v0100.json").write_text(json.dumps({"orders": [{"lanes": {"old_lane": {"state": "READY"}}}]}), encoding="utf-8")
        (vdf / "VDF_Fetch_Orders_v0101.json").write_text(json.dumps({"orders": [{"lanes": {"yfinance": {"state": "READY"},
                                                                                         "spec": {"state": "NEEDS_KEY"}}}]}), encoding="utf-8")
        (vdf / "VDF_Fetch_Orders_v0102_sha7.json").write_text("{}", encoding="utf-8")
        try:
            V0102.VDF = vdf
            name = repoint_orders()
            chk("② newest-version glob: orders v0101 picked (v0100 pin and _sha decoy ignored)", name == "VDF_Fetch_Orders_v0101.json", name)
            lanes = V0102._ready_lanes()
            chk("③ READY lanes come from the newest orders book (yfinance; NEEDS_KEY lane not counted; old_lane gone)",
                lanes == {"yfinance"}, lanes)
            got = V0102.load_books()
            chk("④ load_books reads the newest orders book", (got.get("orders") or {}).get("orders", [{}])[0].get("lanes", {}).get("spec") is not None)
            V0102.VDF = vdf / "empty"
            chk("⑤ no orders book on disk → pin kept · _ready_lanes empty set, no crash",
                repoint_orders() == ORDERS_PINNED and V0102._ready_lanes() == set())
        finally:
            V0102.VDF = keep_vdf
            V0102.BOOKS["orders"] = keep_orders
    live = newest_orders(V0102.VDF)
    chk("⑥ live: BOOKS['orders'] = newest VDF_Fetch_Orders_v#### in this tree (was pinned %s)" % ORDERS_PINNED,
        live is not None and V0102.BOOKS["orders"] == live.name, V0102.BOOKS["orders"])
    me = sys.modules[__name__]
    miss = [n for n in dir(P) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑦ TAILAPI: every public name of %s reachable from this tail · alias table forwarded" % PRIOR_PATH.stem,
        not miss and UNIFIED_ALIAS == P.UNIFIED_ALIAS, miss[:5])
    chk("⑧ accelerator loaded at run time (VIA_ACCEL is not None)", VIA_ACCEL is not None)
    good = all(ok)
    print(f"[{'PASS' if good else 'FAIL'}] {TAG} selftest · {sum(ok)}/{len(ok)}(前版鏈自測不在這裡重跑;要看請 v0106 --selftest)", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
