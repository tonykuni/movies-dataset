"""各主動式台股 ETF 對個股的淨股數。需要兩天持股才有買賣超。"""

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


import csv
import re
import urllib.request
from pathlib import Path

from identity import stock_net_amount

HOLDING = "https://www.moneydj.com/etf/x/basic/basic0007b.xdjhtm?etfid={code}.tw"
ROW = re.compile(
    r"etfid=([0-9A-Za-z]+)\.(TW|TWO).*?>\s*([^<(]+)\(\1\.\2\)</a></td>"
    r'<td class="col06">\s*([0-9.]+)\s*</td><td class="col07">\s*([0-9,]+)\s*</td>',
    re.S,
)
ASOF = re.compile(r"資料日期：(\d{4}/\d{2}/\d{2})")


def fetch_holdings(code):
    url = HOLDING.format(code=code.lower())
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=40) as response:
        html = response.read().decode("utf-8", "replace")
    found = ASOF.search(html)
    asof = found.group(1).replace("/", "-") if found else None
    rows = []
    for ticker, market, name, weight, shares in ROW.findall(html):
        if not ticker.isdigit():
            continue
        rows.append(
            {
                "etf": code.upper(),
                "asof": asof,
                "ticker": ticker,
                "market": market,
                "name": name.strip(),
                "weight_pct": float(weight),
                "shares": int(shares.replace(",", "")),
            }
        )
    return asof, rows


def _path(store, etf, asof):
    return Path(store) / "holdings" / etf.upper() / f"{asof}.csv"


def save_snapshot(store, rows):
    if not rows:
        return None
    path = _path(store, rows[0]["etf"], rows[0]["asof"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    return path


def load_snapshot(store, etf, asof):
    path = _path(store, etf, asof)
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def previous_asof(store, etf, asof):
    folder = Path(store) / "holdings" / etf.upper()
    if not folder.exists():
        return None
    dates = sorted(path.stem for path in folder.glob("*.csv") if path.stem < asof)
    return dates[-1] if dates else None


def diff_holdings(today_rows, prev_rows, prices):
    """prices: ticker -> 成交價。沒有價格就只給股數差，金額留空。"""
    previous = {row["ticker"]: int(row["shares"]) for row in prev_rows}
    current = {row["ticker"]: row for row in today_rows}
    tickers = sorted(set(previous) | set(current))
    out = []
    for ticker in tickers:
        now = current.get(ticker)
        shares_today = int(now["shares"]) if now else 0
        shares_prev = previous.get(ticker, 0)
        price = prices.get(ticker) if prices else None
        name = now["name"] if now else ""
        etf = now["etf"] if now else prev_rows[0]["etf"]
        out.append(
            {
                "etf": etf,
                "ticker": ticker,
                "name": name,
                "shares_today": shares_today,
                "shares_prev": shares_prev,
                "share_change": shares_today - shares_prev,
                "price": price,
                "net_amount": stock_net_amount(shares_today, shares_prev, price),
            }
        )
    return out
