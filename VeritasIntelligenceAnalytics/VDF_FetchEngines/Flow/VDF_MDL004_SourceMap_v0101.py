#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VDF_MDL004_SourceMap v0101 — 同一檔 ETF 多來源對到一列。不丟列。

來源可以同時有：上市主檔、MIS 行情、上櫃收盤、Yahoo 量價。
同一代號合成一列。對不上角色的列留著，狀態寫 SHELL / TPEX / OVERSEAS，不刪。
單位數優先用當日 MIS，主檔單位數留在另一欄做對照。

  python3 VDF_MDL004_SourceMap_v0101.py --selftest
  python3 VDF_MDL004_SourceMap_v0101.py live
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
import sys
import urllib.request
from pathlib import Path

def _load_map():
    here = Path(__file__).resolve().parent
    for folder in (here, *here.parents):
        candidate = folder / "VDF_EtfFieldMap_SSOT_v0100.json"
        if candidate.is_file():
            return json.loads(candidate.read_text(encoding="utf-8"))["fields"]
    raise FileNotFoundError("VDF_EtfFieldMap_SSOT_v0100.json")


FIELD_MAP = _load_map()

MIS_URL = "https://mis.twse.com.tw/stock/data/all_etf.txt"
MASTER_URL = "https://openapi.twse.com.tw/v1/opendata/t187ap47_L"
TPEX_URL = "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes"


def _num(value):
    if value is None:
        return None
    text = str(value).replace(",", "").strip()
    if text in ("", "--", "None", "nan"):
        return None
    try:
        return float(text)
    except ValueError:
        return None


def iso_date(value):
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if len(digits) == 7:
        return f"{int(digits[:3]) + 1911:04d}-{digits[3:5]}-{digits[5:7]}"
    if len(digits) == 8:
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    return None


def pick(raw, names):
    for name in names:
        if name in raw and raw[name] not in (None, ""):
            return raw[name]
    return None


def canon(source, raw):
    row = {"source": source}
    for field, names in FIELD_MAP.items():
        row[field] = pick(raw, names)
    row["ticker"] = str(row["ticker"] or "").strip().upper()
    for field in ("units_master", "units_mis", "unit_change", "price", "inav", "premium_vs_inav_pct", "nav_prev", "volume"):
        row[field] = _num(row[field])
    row["quote_date"] = iso_date(row["quote_date"])
    return row


def _role(item):
    ticker = item["ticker"]
    fund_type = item.get("fund_type") or ""
    name = item.get("name") or ""
    foreign = str(item.get("has_foreign") or "")
    active = ticker.endswith("A") and ("主動" in name or "主動" in fund_type)
    if active and "國內成分" in fund_type and not foreign.startswith("是"):
        return "ACTIVE_DOMESTIC"
    if active:
        return "ACTIVE_OTHER"
    return "OTHER"


def merge(rows):
    """rows 是 canon() 的結果。同一來源同一代號出現兩次 = RED，不靜默刪。"""
    grouped = {}
    dups = []
    for row in rows:
        ticker = row["ticker"]
        if not ticker:
            continue
        bucket = grouped.setdefault(ticker, [])
        if any(old["source"] == row["source"] for old in bucket):
            dups.append(ticker)
        bucket.append(row)
    merged = []
    for ticker in sorted(grouped):
        parts = grouped[ticker]
        sources = [part["source"] for part in parts]
        item = {
            "ticker": ticker,
            "sources": sources,
            "name": next((part["name"] for part in parts if part["name"]), ""),
            "fund_type": next((part["fund_type"] for part in parts if part["fund_type"]), ""),
            "has_foreign": next((part["has_foreign"] for part in parts if part["has_foreign"]), ""),
            "units_master": next((part["units_master"] for part in parts if part["units_master"] is not None), None),
            "units_mis": next((part["units_mis"] for part in parts if part["units_mis"] is not None), None),
            "unit_change": next((part["unit_change"] for part in parts if part["unit_change"] is not None), None),
            "price": next((part["price"] for part in parts if part["price"] is not None), None),
            "inav": next((part["inav"] for part in parts if part["inav"] is not None), None),
            "premium_vs_inav_pct": next((part["premium_vs_inav_pct"] for part in parts if part["premium_vs_inav_pct"] is not None), None),
            "nav_prev": next((part["nav_prev"] for part in parts if part["nav_prev"] is not None), None),
            "volume": next((part["volume"] for part in parts if part["volume"] is not None), None),
            "quote_date": next((part["quote_date"] for part in parts if part["quote_date"]), None),
        }
        item["units"] = item["units_mis"] if item["units_mis"] is not None else item["units_master"]
        item["aum_prev"] = item["units"] * item["nav_prev"] if item["units"] is not None and item["nav_prev"] is not None else None
        if item["unit_change"] is None or item["nav_prev"] is None:
            item["cash_in"] = item["cash_out"] = None
        else:
            item["cash_in"] = max(item["unit_change"], 0.0) * item["nav_prev"]
            item["cash_out"] = min(item["unit_change"], 0.0) * item["nav_prev"]
        if "TPEX_QUOTE" in sources and "TWSE_MASTER" not in sources:
            item["market"] = "TPEX"
        elif "TWSE_MASTER" in sources:
            item["market"] = "TWSE"
        elif item["units"] is None and item["price"] is None:
            item["market"] = "SHELL"
        else:
            item["market"] = "MIS"
        item["role"] = _role(item)
        item["dup"] = ticker in dups
        merged.append(item)
    state = "RED" if dups else "OK"
    return {"state": state, "n": len(merged), "dups": sorted(set(dups)), "rows": merged}


def accounted(feed_tickers, merged_rows):
    """行情檔出現過的代號必須全在合併結果裡。"""
    have = {row["ticker"] for row in merged_rows}
    missing = sorted(set(feed_tickers) - have)
    return missing


def _get(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=40) as response:
        return json.loads(response.read().decode("utf-8"))


def live():
    master = [canon("TWSE_MASTER", row) for row in _get(MASTER_URL)]
    feed = _get(MIS_URL)
    mis_raw = []
    for block in feed["a1"]:
        mis_raw.extend(block.get("msgArray") or [])
    mis = [canon("MIS_ETF", row) for row in mis_raw]
    tpex = [canon("TPEX_QUOTE", row) for row in _get(TPEX_URL)]
    tpex = [row for row in tpex if row["ticker"].endswith("A")]
    report = merge(master + mis + tpex)
    feed_ids = [row["ticker"] for row in mis if row["ticker"]]
    missing = accounted(feed_ids, report["rows"])
    report["missing_from_feed"] = missing
    report["state"] = "RED" if missing or report["dups"] else "OK"
    by = {row["ticker"]: row for row in report["rows"]}
    focus = []
    for code in ("00981A", "00411A", "00423A", "00425A", "00998A"):
        row = by.get(code)
        focus.append(None if row is None else {
            "ticker": code,
            "market": row["market"],
            "role": row["role"],
            "sources": row["sources"],
            "units": row["units"],
        })
    return {
        "state": report["state"],
        "n": report["n"],
        "missing": missing,
        "active_domestic": sum(row["role"] == "ACTIVE_DOMESTIC" for row in report["rows"]),
        "shell": sum(row["market"] == "SHELL" for row in report["rows"]),
        "tpex": sum(row["market"] == "TPEX" for row in report["rows"]),
        "focus": focus,
    }


def selftest():
    ok = []

    def chk(name, cond):
        ok.append(bool(cond))
        print(("OK " if cond else "FAIL ") + name)

    rows = [
        canon("TWSE_MASTER", {
            "出表日期": "1151203", "基金代號": "00981A", "基金簡稱": "主動統一台股增長",
            "基金類型": "國內成分證券主動式", "是否包含國外成分股": "否", "發行單位數/轉換數": "100",
        }),
        canon("MIS_ETF", {
            "a": "00981A", "b": "主動統一台股增長", "c": "12409709000", "d": "-18500000",
            "e": "23.13", "f": "23.24", "h": "24.15", "i": "20261204",
        }),
        canon("MIS_ETF", {"a": "00411A", "b": "主動統一前沿科技", "c": "490576000", "e": "9.11", "i": "20261204"}),
        canon("TPEX_QUOTE", {"Date": "1151204", "SecuritiesCompanyCode": "00411A", "CompanyName": "主動統一前沿科技", "Close": "9.11", "TradingShares": "13288096"}),
        canon("MIS_ETF", {"a": "00423A", "b": "主動聯博全球高息"}),
        canon("TPEX_QUOTE", {"Date": "1151204", "SecuritiesCompanyCode": "8349A", "CompanyName": "恒耀甲特", "Close": "44.60"}),
        canon("TWSE_MASTER", {"基金代號": "0050", "基金簡稱": "元大台灣50", "基金類型": "指數股票型", "發行單位數/轉換數": "9", "出表日期": "1151203"}),
        canon("MIS_ETF", {"a": "00981A", "b": "重複", "c": "1"}),
    ]
    report = merge(rows)
    by = {row["ticker"]: row for row in report["rows"]}
    chk("duplicate same source is RED", report["state"] == "RED" and "00981A" in report["dups"])
    clean = merge(rows[:-1])
    by = {row["ticker"]: row for row in clean["rows"]}
    chk("00981A units prefer MIS over master", by["00981A"]["units"] == 12409709000 and by["00981A"]["units_master"] == 100)
    chk("00981A cash uses prior NAV", by["00981A"]["cash_out"] == -18500000 * 24.15 and by["00981A"]["role"] == "ACTIVE_DOMESTIC")
    chk("TPEx active is kept", by["00411A"]["market"] == "TPEX" and "TPEX_QUOTE" in by["00411A"]["sources"])
    chk("shell without price is kept", by["00423A"]["market"] == "SHELL")
    chk("passive is kept as OTHER", by["0050"]["role"] == "OTHER" and by["0050"]["market"] == "TWSE")
    chk("suffix A without 主動 is not an active ETF", by["8349A"]["role"] == "OTHER")
    chk("feed tickers are all accounted", accounted(["00981A", "00411A", "00423A", "0050"], clean["rows"]) == [])
    chk("a feed ticker cannot vanish", accounted(["00999A"], clean["rows"]) == ["00999A"])
    print(f"{sum(ok)}/{len(ok)}")
    return 0 if all(ok) else 1


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or "--selftest" in args or args == ["selftest"]:
        return selftest()
    if "live" in args:
        print(json.dumps(live(), ensure_ascii=False))
        return 0
    return selftest()


if __name__ == "__main__":
    raise SystemExit(main())
