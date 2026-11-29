#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL183_CeleritasPolicyGate v0109 — 薄尾:實樹掃描行程內記憶(自測不再逐層重掃整棵樹)

實錄(2026-11-29 晨間串測 test --quick):站 upd:CGC_MDL183_CeleritasPolicyGate_v0108 自測 600 秒逾時(紅)。
根因:v0108 的自測照跑整條前版鏈(v0101 … v0107),每一層的實樹檢查都呼叫一次 scan(),每次都從頭掃整棵 VIA 樹,
共約 11 分鐘(ReworkGuard R5「前版鏈太深太慢」)。
做法:本版把各層的模組層 scan 換成同一支「實樹記憶版」:root 是 None(實樹)時,同一行程只掃一次、之後回傳結果的深拷貝;
給了 root(自測夾具)一律照算、不記憶。判法一字不改(內層仍是 v0108 的 scan),整條前版鏈照樣驗。其餘全照 v0108。
只收 VCGC 呼叫。零網路。只讀。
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
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import copy
import importlib.util
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL183_CeleritasPolicyGate"
PRIOR_PATH = [p for p in sorted(HERE.glob(STEM + "_v*.py")) if p.name < Path(__file__).name][-1]
_spec = importlib.util.spec_from_file_location("cgc_mdl183_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V0101 = PRIOR.V0101
VERSION = "v" + Path(__file__).stem.rsplit("_v", 1)[-1]
_SCAN_V0108 = PRIOR.scan
_MEMO: dict = {}
STATS = {"real_scans": 0, "memo_hits": 0}


def __getattr__(name):
    return getattr(PRIOR, name)


def scan(root: Path | None = None) -> dict:
    """同 v0108;實樹(root 為 None)同一行程只掃一次,之後回深拷貝;夾具(給 root)照算。"""
    if root is not None:
        return _SCAN_V0108(root)
    if "real" not in _MEMO:
        STATS["real_scans"] += 1
        _MEMO["real"] = _SCAN_V0108(None)
    else:
        STATS["memo_hits"] += 1
    return copy.deepcopy(_MEMO["real"])


def forget() -> None:
    """清記憶(樹改了要重掃時用)。"""
    _MEMO.clear()


def _layers() -> list:
    out, m = [PRIOR], PRIOR
    while m is not None:
        m = getattr(m, "PRIOR", None) if hasattr(m, "scan") else None
        if m is None or m in out:
            break
        out.append(m)
    if V0101 not in out:
        out.append(V0101)
    return out


def _install_v0109() -> None:
    for m in _layers():                    # v0108 … v0101:各層模組層 scan 都換成記憶版
        m.scan = scan


_install_v0109()


def report() -> int:
    return PRIOR.report()


def selftest() -> int:
    t0 = time.time()
    rc = PRIOR.selftest()                  # v0108 自測照跑(它再照整條前版鏈跑)· 實樹只掃一次
    took = time.time() - t0
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' (' + note + ')') if note else ''}")

    print(f"=== {STEM} {VERSION} 薄尾加檢(實樹掃描行程內記憶)===")
    chk("㊹ 整條前版鏈自測只掃實樹一次(其餘命中記憶)", STATS["real_scans"] == 1 and STATS["memo_hits"] >= 1, f"{STATS}")
    a, b = scan(), scan()
    a["__probe__"] = 1
    chk("㊺ 記憶回傳深拷貝:改一份不汙染下一次", "__probe__" not in b and "__probe__" not in scan())
    calls = []
    keep, globals()["_SCAN_V0108"] = globals()["_SCAN_V0108"], (lambda r=None: calls.append(r) or {"state": "GREEN"})
    try:
        scan(Path("x"))
        scan(Path("x"))
    finally:
        globals()["_SCAN_V0108"] = keep
    chk("㊻ 給 root(夾具)不記憶:每次照算", len(calls) == 2)
    chk("㊼ 各層 scan 同一把尺(v0101 … v0108 都是本版記憶版)", all(m.scan is scan for m in _layers()) and len(_layers()) >= 8, f"{len(_layers())} 層")
    chk("㊽ 整條自測 < 300 秒(串測站時限 600 秒)", took < 300, f"{took:.0f}s")
    chk("㊾ 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ok = rc == 0 and all(results)
    print(f"  [計] {STEM} {VERSION} 本版 {sum(results)}/{len(results)} · 前版 {'PASS' if rc == 0 else 'FAIL'} · 合計 {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    print(f"=== Celeritas 產出契約閘 {VERSION}(薄尾 · 實樹記憶 · 執法 L102)===")
    return report()


if __name__ == "__main__":
    raise SystemExit(main())
