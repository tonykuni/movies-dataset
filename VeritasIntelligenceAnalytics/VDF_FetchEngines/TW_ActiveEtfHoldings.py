#!/usr/bin/env python3
"""國內成分、股票型主動式 ETF 的台股持股。

證交所開放資料 t187ap47_L 認定母體：基金類型含「國內成分」且代號末碼 A。
持股來自 MoneyDJ 完整持股頁，該頁只有最新揭露日，沒有自上市日起的歷史。
只留下 .TW / .TWO 股票；期貨、現金、債券不進這張表。

python TW_ActiveEtfHoldings.py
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


import json
import re
import time
import urllib.request
from datetime import date
from pathlib import Path

OUT = Path(__file__).resolve().parent / "tw_active_etf_holdings"
MASTER = "https://openapi.twse.com.tw/v1/opendata/t187ap47_L"
HOLDING = "https://www.moneydj.com/etf/x/basic/basic0007b.xdjhtm?etfid={code}.tw"
ROW = re.compile(
    r"etfid=([0-9A-Za-z]+)\.(TW|TWO).*?>\s*([^<(]+)\(\1\.\2\)</a></td>"
    r'<td class="col06">\s*([0-9.]+)\s*</td><td class="col07">\s*([0-9,]+)\s*</td>',
    re.S,
)
ASOF = re.compile(r"資料日期：(\d{4}/\d{2}/\d{2})")


def roc_date(text):
    digits = re.sub(r"\D", "", text or "")
    if len(digits) != 7:
        return None
    year = int(digits[:3]) + 1911
    return date(year, int(digits[3:5]), int(digits[5:])).isoformat()


def get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=40) as response:
        return response.read().decode("utf-8", "replace")


def universe(rows):
    funds = []
    for row in rows:
        code = row["基金代號"].strip().upper()
        kind = row["基金類型"]
        if not (code.endswith("A") and "國內成分" in kind and "股票" in kind):
            continue
        funds.append(
            {
                "etf": code,
                "name": row["基金簡稱"],
                "full_name": row["基金中文名稱"],
                "kind": kind,
                "foreign_holdings": row["是否包含國外成分股"],
                "inception": roc_date(row["成立日期"]),
                "listed": roc_date(row["上市日期"]),
                "issuer_phone": row["經理公司總機"],
            }
        )
    return funds


def holdings(code):
    html = get(HOLDING.format(code=code.lower()))
    found = ASOF.search(html)
    asof = found.group(1).replace("/", "-") if found else None
    book = []
    for ticker, market, name, weight, shares in ROW.findall(html):
        if not ticker.isdigit():
            continue
        book.append(
            {
                "etf": code,
                "asof": asof,
                "ticker": ticker,
                "market": market,
                "name": name.strip(),
                "weight_pct": float(weight),
                "shares": int(shares.replace(",", "")),
            }
        )
    return asof, book


def main():
    import pandas as pd

    master = json.loads(get(MASTER))
    funds = universe(master)
    books = []
    status = []
    for fund in funds:
        try:
            asof, rows = holdings(fund["etf"])
            books.extend(rows)
            status.append({"etf": fund["etf"], "asof": asof, "stocks": len(rows), "status": "OK"})
        except Exception as exc:
            status.append({"etf": fund["etf"], "asof": None, "stocks": 0, "status": str(exc)})
        time.sleep(0.35)
    OUT.mkdir(parents=True, exist_ok=True)
    fund_frame = pd.DataFrame(funds)
    hold_frame = pd.DataFrame(books)
    status_frame = pd.DataFrame(status)
    fund_frame.to_csv(OUT / "universe.csv", index=False, encoding="utf-8-sig")
    hold_frame.to_csv(OUT / "holdings_latest.csv", index=False, encoding="utf-8-sig")
    status_frame.to_csv(OUT / "fetch_status.csv", index=False, encoding="utf-8-sig")
    for frame, name in (
        (fund_frame, "universe.parquet"),
        (hold_frame, "holdings_latest.parquet"),
        (status_frame, "fetch_status.parquet"),
    ):
        frame.to_parquet(OUT / name, index=False)
    summary = {
        "funds": len(funds),
        "holding_rows": len(books),
        "listed_from": min(fund["listed"] for fund in funds),
        "listed_to": max(fund["listed"] for fund in funds),
        "asof": sorted({row["asof"] for row in status if row["asof"]}),
        "failed": [row for row in status if row["status"] != "OK"],
        "history": "MoneyDJ 完整持股頁不接受日期參數，只回最新揭露日。自上市日起的逐日部位不在證交所這支開放資料裡。",
        "path": str(OUT),
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
