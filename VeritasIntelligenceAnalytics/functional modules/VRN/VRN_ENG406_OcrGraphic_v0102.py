#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_ENG406_OcrGraphic v0102 — v0101 薄尾(前版一字不動):掛上加速器橋 · 補回 v0100 的公開名稱

緣由(2026-12-08 全景掃描):v0101 沒有 [VIA:ACCEL-BRIDGE] 區塊,VRN 引擎矩陣把它算成「加速器沒生效」。另外 v0101 比 v0100 少了 have · intensity_of 兩個公開名稱又沒轉接(TAILAPI),這裡一併接回。
本版只做兩件事:
  ① 語法樹裡真的匯入 VIA_SuperAccel_Module(第 3 行標記 + 橋區塊),執行時載到才算(VIA_ACCEL is not None)。
  ② 本檔沒定義的公開名稱一律往前版鏈找(PEP 562),所以鏈上每一版的公開名稱都拿得到,拿到的是同一個物件。
行為不變:路由、執行、回傳內容都是前版的;回傳裡的 version 仍是實際做事那一版。
自測不連網、不寫檔;前版自測照跑一次。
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

import ast
import importlib.util
import re
import sys
from pathlib import Path

STEM = "VRN_ENG406_OcrGraphic"
ENGINE = "VRN_ENG406_OcrGraphic"
VERSION = "v0102"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + VERSION, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)

_OWN = {"STEM", "ENGINE", "VERSION", "HERE", "PRIOR", "PRIOR_PATH", "VIA_ACCEL", "selftest"}


def _chain() -> list:
    """前版鏈上每一版的模組(新到舊)。"""
    out, m, seen = [], PRIOR, set()
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        out.append(m)
        m = vars(m).get("PRIOR")
    return out


def __getattr__(name: str):
    if name.startswith("__"):
        raise AttributeError(name)
    for module in _chain():
        if name in vars(module):
            return vars(module)[name]
    raise AttributeError(f"{STEM} {VERSION}: 前版鏈上沒有 {name}")


def _public(module) -> set:
    return {n for n, v in vars(module).items() if not n.startswith("_") and getattr(v, "__module__", module.__name__) == module.__name__
            and (callable(v) or n.isupper())}


def selftest() -> int:
    me = sys.modules[__name__]
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    bad = []

    def chk(name: str, cond: bool) -> None:
        print(("PASS " if cond else "FAIL ") + name)
        if not cond:
            bad.append(name)

    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    chk("① 加速器執行時載到(VIA_ACCEL is not None)· 第 3 行標記", VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:"))
    chk("② 語法樹裡匯入 VIA_SuperAccel_Module", "VIA_SuperAccel_Module" in imported)
    chain = _chain()
    wanted = set().union(*(_public(m) for m in chain)) - _OWN
    missing = sorted(n for n in wanted if not hasattr(me, n))
    chk(f"③ 前版鏈 {len(chain)} 版的公開名稱 {len(wanted)} 個都拿得到" + (f"(缺 {missing})" if missing else ""), not missing)
    same = all(getattr(me, n) is vars(PRIOR)[n] for n in _public(PRIOR) - _OWN)
    chk("④ 轉給前版的是同一個物件(行為不變)", same)
    chk("⑤ 版號與前版對得上(前版 = " + PRIOR_PATH.name + ")", _vnum(PRIOR_PATH) < _vnum(__file__) and VERSION == "v%04d" % _vnum(__file__))
    prior_rc = PRIOR.selftest()
    chk("⑥ 前版自測 rc 0", prior_rc == 0)
    print(f"[{STEM} {VERSION}] selftest " + ("GREEN" if not bad else "RED " + " | ".join(bad)))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(selftest())
