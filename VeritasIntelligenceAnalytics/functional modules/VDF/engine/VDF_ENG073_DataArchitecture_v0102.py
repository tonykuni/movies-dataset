#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG073_DataArchitecture v0102 — 薄尾(v0100 / v0101 一字不動):對映冊台股財報一類不再寫 MOPS 車道(VDF-REQ076)

操作員 2026-12-03:「mops不要使用改以twse tpex api yfinance為來源」。
v0101 的 SSOT 12 類對映冊(MAP)在 tw_financials 一類寫的網路車道是「http_json(MOPS)」,缺口寫「MOPS t164sb04 候源」;
本支只是對映 / 盤點 / 計畫頁,本身不連網,但頁面與冊會把 MOPS 當現役來源顯示。本版只換這一類的兩欄:
  · 車道:TWSE / TPEx OpenAPI(最新期:月營收 t187ap05 · 財報 t187ap06/07)+ yfinance 年 / 季報表回補。
  · 缺口:照實寫 yfinance 沒有的早期期別 = NODATA(不填假值),MOPS 停用。
表 · 引擎 · 欄群與其他 11 類一字不改;換在定義 MAP 的 v0101 模組全域(classify / build 讀的就是它)。
本支不連網、不寫同意閘、不用 TA-Lib。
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

# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(批115 VDF 全導入令;graceful 零行為變更) =====
VIA_NET_TOOL_PATH = None
try:
    from pathlib import Path as _nb_Path
    _nb_p = _nb_Path(__file__).resolve()
    while _nb_p.parent != _nb_p:
        _nb_dir = _nb_p / "supportive modules" / "network"
        if _nb_dir.exists():
            _nb_hits = sorted(_nb_dir.glob("via_net_unified_v*.py"))
            if _nb_hits:
                VIA_NET_TOOL_PATH = str(_nb_hits[-1])
            break
        _nb_p = _nb_p.parent
except Exception:
    VIA_NET_TOOL_PATH = None


def _via_net():
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT);缺席回 None(誠實)。本支不連網。"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        module = _nb_ilu.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None
# ===== [VIA:NET-BRIDGE:END] =====

import copy
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "VDF_ENG073_DataArchitecture"
VERSION = "v0102"
TAG = f"{STEM} {VERSION}"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
CAT = "tw_financials"
LANES = ["http_json(TWSE / TPEx OpenAPI 最新期:月營收 t187ap05 · 財報 t187ap06/07)", "yf_statements(yfinance 年 / 季報表回補)"]
GAP = ("季報 23 欄(tw_financial 群)= yfinance 年 / 季回補(ENG082)+ 交易所 OpenAPI 最新一季;"
       "MOPS 停用(VDF-REQ076),yfinance 沒有的早期期別照實 NODATA(不填假值)")
_ORIG_MAP = PRIOR.MAP


def new_map(old: dict) -> dict:
    m = copy.deepcopy(old)
    if CAT in m:
        m[CAT]["lanes"], m[CAT]["gap"] = list(LANES), GAP
    return m


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _install():
    PRIOR.MAP = new_map(_ORIG_MAP)


def _uninstall():
    PRIOR.MAP = _ORIG_MAP


_install()


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    return PRIOR.main()


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {str(note)[:300]}" if note and not cond else ""), flush=True)

    print(f"=== {TAG} 薄尾自測(只換對映冊一類;零網路)===", flush=True)
    chk("① 加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    m = PRIOR.MAP
    chk("② 換在定義 MAP 的 v0101 模組全域(classify / build 讀的就是它)", m is not _ORIG_MAP and m[CAT]["lanes"] == LANES and m[CAT]["gap"] == GAP)
    chk("③ 對映冊沒有任何一類的車道 / 缺口再寫 MOPS 當來源(只剩「MOPS 停用」說明)",
        not [k for k, v in m.items() for x in v["lanes"] if "MOPS" in x.upper()] and all("候源" not in v["gap"] or k != CAT for k, v in m.items()))
    same = {k for k in _ORIG_MAP if k != CAT and json.dumps(_ORIG_MAP[k], sort_keys=True) == json.dumps(m[k], sort_keys=True)}
    chk("④ 其他 11 類一字不改 · 本類表 / 引擎 / 欄群不改 · 前版的冊沒有被改到(深拷貝)",
        len(same) == len(_ORIG_MAP) - 1 and all(m[CAT][k] == _ORIG_MAP[CAT][k] for k in ("tables", "engines", "headers"))
        and _ORIG_MAP[CAT]["lanes"] != LANES, sorted(set(_ORIG_MAP) - same))
    st, rows = PRIOR.classify(CAT, {}, None)
    chk("⑤ classify 照跑(庫不在 = 照實 PLANNED 類狀態,不崩)", isinstance(st, str) and isinstance(rows, list), st)
    _uninstall()
    try:
        rc = PRIOR.selftest()
    finally:
        _install()
    chk("⑥ 前版 v0101 自測(本版換裝卸下)照過 · 跑完裝回", rc == 0 and PRIOR.MAP[CAT]["lanes"] == LANES, rc)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑦ 檔面:雙橋在 · 零 TA-Lib · 不設同意閘 · 不含本機路徑",
        "[VIA:ACCEL-BRIDGE:v0100]" in src and "[VIA:NET-BRIDGE:v0100]" in src
        and not re.search(r"^\s*(import|from)\s+(talib|requests|cv2|finmind)", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and ("C:" + "\\Users") not in src)
    good = all(ok)
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if good else 'FAIL'}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
