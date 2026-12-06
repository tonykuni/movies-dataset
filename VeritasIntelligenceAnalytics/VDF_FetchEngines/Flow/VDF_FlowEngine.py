#!/usr/bin/env python3
"""可勾選的主動式台股 ETF，加上 20 個指數代表 ETF 的量價。

python VDF_FlowEngine.py catalog
python VDF_FlowEngine.py nav
python VDF_FlowEngine.py flow --etf 00981A,00406A
python VDF_FlowEngine.py indices
python VDF_FlowEngine.py selftest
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


import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from active_flow import diff_holdings, fetch_holdings, previous_asof, save_snapshot
from identity import aum, primary_cash, secondary_notional, stock_net_amount
from index_etf import fetch_index_quotes
from registry import load_params, module_index
from tw_quote import fetch_domestic_active_codes, fetch_tw_etf_feed, select_codes
from universe import diff_codes, refresh_universe

STORE = ROOT / "store"


def _yi(value):
    if value is None:
        return ""
    return round(value / 1e8, 3)


def _write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _selected(params, explicit):
    if explicit:
        return [item.strip().upper() for item in explicit.split(",") if item.strip()]
    return list(params["active_tw"]["selected"])


def command_catalog(params):
    print(json.dumps({"modules": module_index(params), "macro": params["macro_engines"]}, ensure_ascii=False, indent=2))


def command_nav(params, explicit):
    domestic = fetch_domestic_active_codes()
    if explicit:
        picked = _selected(params, explicit)
        codes, rejected = select_codes(picked, domestic)
    else:
        codes, rejected = domestic, []
    feed = {row["etf"]: row for row in fetch_tw_etf_feed()}
    rows = []
    for code in codes:
        row = feed.get(code)
        if not row:
            continue
        rows.append(
            {
                "date": row["date"],
                "etf": code,
                "name": row["name"],
                "units": row["units"],
                "nav_prev": row["nav_prev"],
                "inav": row["inav"],
                "price": row["price"],
                "aum_prev_yi": _yi(row["aum_prev"]),
                "aum_inav_yi": _yi(row["aum_inav"]),
                "cash_in_yi": _yi(row["cash_in"]),
                "cash_out_yi": _yi(row["cash_out"]),
                "official_nav_today": "",
            }
        )
    _write(STORE / "active_nav_aum.csv", rows)
    print(json.dumps({"n": len(rows), "rejected": rejected, "path": str(STORE / "active_nav_aum.csv")}, ensure_ascii=False))


def command_flow(params, explicit):
    domestic = fetch_domestic_active_codes()
    picked = _selected(params, explicit)
    codes, rejected = select_codes(picked, domestic) if picked else (domestic, [])
    saved = []
    diffs = []
    for code in codes:
        asof, rows = fetch_holdings(code)
        if not rows:
            saved.append({"etf": code, "asof": asof, "rows": 0})
            continue
        save_snapshot(STORE, rows)
        prior = previous_asof(STORE, code, asof)
        item = {"etf": code, "asof": asof, "rows": len(rows), "prior": prior}
        if prior:
            previous = []
            path = STORE / "holdings" / code / f"{prior}.csv"
            with path.open(encoding="utf-8") as handle:
                previous = list(csv.DictReader(handle))
            change = diff_holdings(rows, previous, {})
            diffs.extend(change)
            item["changed"] = sum(1 for line in change if line["share_change"])
        saved.append(item)
    if diffs:
        _write(STORE / "active_stock_flow.csv", diffs)
    print(json.dumps({"saved": saved, "rejected": rejected, "flow_rows": len(diffs)}, ensure_ascii=False))


def command_indices(params):
    rows = fetch_index_quotes(params["index_etf"])
    flat = []
    for row in rows:
        flat.append(
            {
                "index": row["index"],
                "etf": row["etf"],
                "issuer": row["issuer"],
                "asof": row["asof"],
                "currency": row["currency"],
                "price": row["price"],
                "volume": row["volume"],
                "secondary_notional": row["secondary_notional"],
                "nav": "",
                "aum": "",
                "cash_in": "",
                "cash_out": "",
                "msci_level": "",
            }
        )
    _write(STORE / "index_etf_quotes.csv", flat)
    print(json.dumps({"n": len(flat), "path": str(STORE / "index_etf_quotes.csv")}, ensure_ascii=False))


def command_universe():
    state, _rows = refresh_universe(STORE / "active_universe.json")
    public = {key: state[key] for key in ("pass", "added", "removed", "unknown_on_feed", "not_quoting", "added_names")}
    public["n"] = len(state["codes"])
    public["overseas_active_a"] = len(state["overseas_active_a"])
    print(json.dumps(public, ensure_ascii=False))


def command_selftest():
    cash_in, cash_out, net = primary_cash(100.0, 10.0)
    assert (cash_in, cash_out, net) == (1000.0, 0.0, 1000.0)
    cash_in, cash_out, net = primary_cash(-40.0, 10.0)
    assert (cash_in, cash_out, net) == (0.0, -400.0, -400.0)
    assert primary_cash(None, 10.0) == (None, None, None)
    assert aum(5, 2.5) == 12.5
    assert aum(None, 2.5) is None
    assert stock_net_amount(10, 4, 3) == 18
    assert stock_net_amount(4, 10, 3) == -18
    assert secondary_notional(2, 5) == 10
    assert diff_codes(["00981A"], ["00981A", "00419A"]) == (["00419A"], [])
    assert diff_codes(["00981A", "00400A"], ["00981A"]) == ([], ["00400A"])
    print("selftest ok")


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("catalog", "universe", "nav", "flow", "indices", "selftest"))
    parser.add_argument("--etf", default="")
    args = parser.parse_args(argv)
    if args.command == "selftest":
        command_selftest()
        return 0
    params = load_params()
    if args.command == "catalog":
        command_catalog(params)
    elif args.command == "universe":
        command_universe()
    elif args.command == "nav":
        command_nav(params, args.etf)
    elif args.command == "flow":
        command_flow(params, args.etf)
    else:
        command_indices(params)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
