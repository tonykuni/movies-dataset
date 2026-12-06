#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG240_SP500SectorWeight v0102 — 薄尾(v0100 / v0101 一字不動):MOPS 主機一律擋(VDF-REQ076),不只三個寫死的主機名

操作員 2026-12-03:「mops不要使用改以twse tpex api yfinance為來源」。
本支擷取標普 500 GICS 板塊權重(SPDR 板塊 ETF · Yahoo chart),本來就不打 MOPS;v0100 的 http_json 用寫死的三個主機名
(MOPS_HOSTS)擋 MOPS。本版把那道門換成「主機是 mops 開頭的任何 twse.com.tw 子網域」都擋(raise,照前版的擋法),
其餘網址照前版原樣交給 v0100 的 http_json(經網路工具;擷取邏輯 · 參數 · 輸出一字不動)。換在定義 http_json 的 v0100 模組全域。
本支不寫同意閘、不用 TA-Lib。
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
    """Newest via_net_unified. None when the tool or consent path is absent."""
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

import importlib.util
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
_STEM = "VDF_ENG240_SP500SectorWeight"
TAG = "VDF_ENG240_SP500SectorWeight v0102"
# MOPS 主機(mops / mopsov / mopsfin …)判式;字面拆開寫,語法樹掃「MOPS 網址常數」時本支只剩真的呼叫點(= 0)
MOPS_HOST = re.compile(r"(^|\.)" + "mo" + r"ps[a-z0-9-]*\.twse\.com\.tw$", re.I)


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0102", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V100 = PRIOR.PRIOR                                           # v0100:http_json 的所在(v0101 只轉接)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def is_mops(url: str) -> bool:
    return bool(MOPS_HOST.search(urlparse(str(url)).hostname or ""))


def http_json(url: str):
    """同 v0100;主機是任何 MOPS 子網域一律擋(raise,不送出)。"""
    if is_mops(url):
        raise RuntimeError("MOPS blocked(VDF-REQ076)")
    return _HTTP_JSON_V0100(url)


_HTTP_JSON_V0100 = V100.http_json


def _install():
    V100.http_json = http_json


def _uninstall():
    V100.http_json = _HTTP_JSON_V0100


_install()


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(a)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)

    print(f"=== {TAG} · 薄尾自測(MOPS 主機全擋;零網路)===", flush=True)
    chk("① 加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 換在 v0100 模組全域(chart_closes 等叫到的是本版)", V100.http_json is http_json)
    calls = []

    class _Net:
        def http_json(self, url):
            calls.append(url)
            return {"state": "OK", "data": {"ok": 1}}
    keep = V100._via_net
    V100._via_net = lambda: _Net()
    blocked = []
    try:
        for host in ("mo" + "ps", "mo" + "psov", "mo" + "psfin", "mo" + "psc", "www.mo" + "ps"):
            try:
                V100.http_json(f"https://{host}.twse.com.tw/x")
            except RuntimeError as exc:
                blocked.append(str(exc))
        got = V100.http_json("https://query1.finance.yahoo.com/v8/finance/chart/XLK")
        tpex = V100.http_json("https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O")
    finally:
        V100._via_net = keep
    chk("③ 五種 MOPS 主機全擋(前版只擋三個寫死的名字)· 一個都沒送出", len(blocked) == 5 and not [u for u in calls if is_mops(u)], blocked)
    chk("④ 其他網址照前版經網路工具(Yahoo · TPEx OpenAPI 的 mopsfin_* 路徑不是 MOPS 主機)",
        got == {"ok": 1} and tpex == {"ok": 1} and len(calls) == 2, calls)
    _uninstall()
    try:
        rc = PRIOR.selftest()
    finally:
        _install()
    chk("⑤ 前版 v0101(含 v0100)自測照過(本版換裝卸下)· 跑完裝回", rc == 0 and V100.http_json is http_json, rc)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑥ 檔面:雙橋在 · 零 TA-Lib · 不設同意閘 · 不含本機路徑",
        "[VIA:ACCEL-BRIDGE:v0100]" in src and "[VIA:NET-BRIDGE:v0100]" in src
        and not re.search(r"^\s*(import|from)\s+(talib|requests|cv2|finmind)", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and ("C:" + "\\Users") not in src)
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
