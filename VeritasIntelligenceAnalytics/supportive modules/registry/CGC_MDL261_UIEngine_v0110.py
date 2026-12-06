#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL261_UIEngine v0110 — thin tail (v0100–v0109 untouched): member candidates read the newest VDF focus universe.

VCGC-REQ329 (2026-12-03, with VDF-REQ077): v0101 member_candidates() pins VDF_TW_Focus_Universe_v0100.json, so a corrected
book version never reaches the UI pick list. This tail swaps only member_candidates, rebound in its defining module (v0101,
found by walking the PRIOR chain) and in v0102 / v0103, which hold name-copies of it (v0103 calls PRIOR.member_candidates()):
it reads the newest VDF_TW_Focus_Universe_v#### (glob, exactly four digits). The pick list
carries code / name / group only (no Yahoo symbol), so no symbol resolution is needed here. Everything else is v0109.
VCGC only reads the VDF book; the self-test writes only inside a temp folder.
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

HERE = Path(__file__).resolve().parent
_STEM = "CGC_MDL261_UIEngine"
FOCUS_STEM = "VDF_TW_Focus_Universe"
TAG = f"{_STEM} v{Path(__file__).stem.rsplit('_v', 1)[-1]}"


def _vnum_v0110(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum_v0110(p) < _vnum_v0110(__file__)), key=_vnum_v0110)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0110", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
BASE = PRIOR.BASE
TK_ROOT = PRIOR.TK_ROOT


def _home_of(name: str):
    """The module in the PRIOR chain whose own globals define `name` (the defining module)."""
    m, seen = PRIOR, set()
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        fn = vars(m).get(name)
        if fn is not None and getattr(fn, "__globals__", None) is vars(m):
            return m
        m = vars(m).get("PRIOR")
    return None


V0101 = _home_of("member_candidates")
_PRIOR_MEMBER_CANDIDATES = V0101.member_candidates


def __getattr__(name: str):
    """TAILAPI: names this tail does not override come from the prior version."""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def newest_focus(folder: Path) -> Path | None:
    rx = re.compile(r"^" + re.escape(FOCUS_STEM) + r"_v(\d{4})\.json$")
    hits = [p for p in Path(folder).glob(FOCUS_STEM + "_v*.json") if rx.match(p.name)]
    return max(hits, key=lambda p: int(rx.match(p.name).group(1))) if hits else None


def member_candidates() -> dict:
    """v0101 member_candidates with the pinned focus universe replaced by its newest version."""
    tw, intl = [], []
    p = newest_focus(V0101.VDF)
    if p is not None and p.is_file():
        for m in json.loads(p.read_text(encoding="utf-8")).get("members", []):
            tw.append({"code": str(m.get("ticker")), "name": m.get("name", ""), "group": m.get("group", "")})
    g = V0101.REG / "VIA_Global_Universe_v0100.json"
    if g.is_file():
        for c in json.loads(g.read_text(encoding="utf-8")).get("categories", []):
            if c.get("cat") in ("us_jp", "etf", "idx"):
                for s in c.get("symbols") or []:
                    intl.append({"code": s, "name": c.get("zh", ""), "group": c.get("cat")})
    return {"TW": tw, "INTL": intl}


def _rebind() -> list:
    """Rebind in the defining module (v0101) and in every chain module that copied the v0101 function by name
    (v0102 / v0103 forward-copied it; v0103 calls PRIOR.member_candidates() on v0102)."""
    hit, m, seen = [], PRIOR, set()
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        if vars(m).get("member_candidates") is _PRIOR_MEMBER_CANDIDATES:
            m.member_candidates = member_candidates
            hit.append(Path(m.__file__).stem)
        m = vars(m).get("PRIOR")
    return hit


REBOUND = _rebind()


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--selftest"]:
        return selftest()
    return PRIOR.main(argv)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:240]) if note else ''}", flush=True)

    print(f"=== {TAG} · self-test (temp folder only · zero network) ===")
    chk("① defining module found: member_candidates lives in %s · rebound in %s" % (Path(V0101.__file__).stem, ", ".join(REBOUND)),
        Path(V0101.__file__).stem == _STEM + "_v0101" and _STEM + "_v0101" in REBOUND, REBOUND)
    keep = {k: getattr(V0101, k) for k in ("VDF", "REG")}
    with tempfile.TemporaryDirectory(prefix="cgc261_v0110_") as td:
        vdf = Path(td)
        (vdf / f"{FOCUS_STEM}_v0100.json").write_text(json.dumps({"members": [{"ticker": "3324", "name": "雙鴻", "group": "散熱"}]},
                                                                 ensure_ascii=False), encoding="utf-8")
        (vdf / f"{FOCUS_STEM}_v0101.json").write_text(json.dumps({"members": [{"ticker": "3324", "name": "雙鴻", "group": "散熱"},
                                                                             {"ticker": "1597", "name": "直得", "group": "機器人"}]},
                                                                 ensure_ascii=False), encoding="utf-8")
        (vdf / f"{FOCUS_STEM}_v0102_sha1.json").write_text("{}", encoding="utf-8")
        chk("② newest-version glob: v0101 picked; v0100 pin and _sha decoy ignored", newest_focus(vdf).name == f"{FOCUS_STEM}_v0101.json")
        try:
            V0101.VDF, V0101.REG = vdf, vdf
            got = V0101.member_candidates()
            via_chain = PRIOR.member_candidates()
            chk("③ the candidates come from the newest book (2 members) via the v0101 global and via the PRIOR chain",
                [m["code"] for m in got["TW"]] == ["3324", "1597"] and via_chain == got and got["INTL"] == [], got)
        finally:
            for k, v in keep.items():
                setattr(V0101, k, v)
        chk("④ bindings restored after the probe · no module in the chain still holds the v0101 original",
        all(getattr(V0101, k) is v for k, v in keep.items()) and PRIOR.member_candidates is member_candidates)
    me = sys.modules[__name__]
    miss = [n for n in dir(PRIOR) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑤ TAILAPI: every public name of %s reachable from this tail" % PRIOR_PATH.stem, not miss, miss[:5])
    chk("⑥ accelerator loaded at run time (VIA_ACCEL is not None)", VIA_ACCEL is not None)
    good = all(ok)
    print(f"[{'PASS' if good else 'FAIL'}] {TAG} selftest · {sum(ok)}/{len(ok)}(前版鏈自測不在這裡重跑)")
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
