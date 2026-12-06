"""上市 ETF 每日單位、前日 NAV、iNAV。沒有當日官方 NAV。"""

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


import json
import urllib.request

from identity import aum, primary_cash

FEED = "https://mis.twse.com.tw/stock/data/all_etf.txt"
MASTER = "https://openapi.twse.com.tw/v1/opendata/t187ap47_L"


def _get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=40) as response:
        return response.read()


def _num(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def fetch_tw_etf_feed():
    payload = json.loads(_get(FEED))
    rows = []
    for block in payload["a1"]:
        for item in block.get("msgArray") or []:
            units = _num(item.get("c"))
            change = _num(item.get("d"))
            nav_prev = _num(item.get("h"))
            inav = _num(item.get("f"))
            cash_in, cash_out, net = primary_cash(change, nav_prev)
            rows.append(
                {
                    "etf": str(item.get("a") or "").strip().upper(),
                    "name": item.get("b") or "",
                    "date": str(item.get("i") or ""),
                    "units": units,
                    "unit_change": change,
                    "price": _num(item.get("e")),
                    "inav": inav,
                    "premium_vs_inav_pct": _num(item.get("g")),
                    "nav_prev": nav_prev,
                    "aum_prev": aum(units, nav_prev),
                    "aum_inav": aum(units, inav),
                    "cash_in": cash_in,
                    "cash_out": cash_out,
                    "net_cash": net,
                    "official_nav_today": None,
                }
            )
    return rows


def fetch_domestic_active_codes():
    master = json.loads(_get(MASTER))
    codes = []
    for row in master:
        code = str(row.get("基金代號") or "").strip().upper()
        kind = row.get("基金類型") or ""
        if code.endswith("A") and "國內成分" in kind:
            codes.append(code)
    return sorted(set(codes))


def select_codes(selected, domestic):
    if not selected:
        return list(domestic)
    domestic_set = set(domestic)
    picked = []
    rejected = []
    for code in selected:
        item = str(code).strip().upper()
        if item in domestic_set:
            picked.append(item)
        else:
            rejected.append(item)
    return picked, rejected
