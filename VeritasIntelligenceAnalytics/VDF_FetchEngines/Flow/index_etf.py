"""20 個股票指數的代表 ETF。Yahoo 只給量價，不給單位數，所以申贖留空。"""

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
from datetime import datetime, timezone

from identity import secondary_notional

CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?interval=1d&range=5d"


def fetch_yahoo_bar(symbol):
    url = CHART.format(symbol=symbol)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        payload = json.loads(response.read())
    result = payload["chart"]["result"][0]
    meta = result["meta"]
    price = meta.get("regularMarketPrice")
    volume = meta.get("regularMarketVolume")
    stamp = meta.get("regularMarketTime")
    asof = None
    if stamp:
        asof = datetime.fromtimestamp(int(stamp), timezone.utc).date().isoformat()
    return {
        "yahoo": symbol,
        "asof": asof,
        "currency": meta.get("currency"),
        "price": price,
        "volume": volume,
        "secondary_notional": secondary_notional(price, volume),
        "nav": None,
        "units": None,
        "aum": None,
        "cash_in": None,
        "cash_out": None,
        "cash_reason": "Yahoo 沒有單位數與 NAV，不能算申贖",
    }


def fetch_index_quotes(catalog):
    rows = []
    for item in catalog:
        quote = fetch_yahoo_bar(item["yahoo"])
        quote.update(
            {
                "index": item["index"],
                "etf": item["etf"],
                "issuer": item["issuer"],
                "msci_level": None,
                "msci_reason": "MSCI 指數點數需授權，不用 ETF 市價填",
            }
        )
        rows.append(quote)
    return rows
