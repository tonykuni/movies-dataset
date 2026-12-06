#!/usr/bin/env python3
"""前 20 大股票指數 ETF：AUM 分解清點。功能全在本檔。Python 3.10+。

python VIA_Top20IndexEtfEngine.py inventory
python VIA_Top20IndexEtfEngine.py selftest

ΔAUM = 注資 + 贖回 + 淨值漲 + 淨值跌
現金腿用前日 NAV（台股契約）。改用當日 NAV 只搬 Δ單位×ΔNAV，總 ΔAUM 不變。
市價、折溢價、二級市場成交、費用、配息都不得另立一條現金流。
2026-09-03 右欄金額是 CACHE 種子，LIVE 關，不是發行人公告。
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
from decimal import Decimal, ROUND_HALF_UP

D = Decimal
Q = Decimal("0.0000001")
MILLION = Decimal("0.1")


def money(value):
    return D(str(value)).quantize(Q)


def shown(value):
    return format(D(value).quantize(MILLION), "f")


# 分享只點名這四檔的 |ΔAUM| 占比。其餘 16 檔沒有代號與金額，不補。
SEED_ASOF = "2026-09-03"
SEED_LIVE = False
SEED_UNIT = "USD million"
SEED_BOOK = {
    "cash_in": "2877.7",
    "cash_out": "-1327.7",
    "nav_up": "9188.1",
    "nav_down": "-3962.0",
    "delta_aum": "6776.1",
}
SEED_ABS_SHARE = {
    "VOO": "0.193",
    "SPY": "0.149",
    "IVV": "0.145",
    "QQQ": "0.142",
}
SEED_NOTES = {
    "QQQ": "這顆占比來自贖回加淨值跌，不是淨申購。",
    "VOO": "19.3% 是占 |ΔAUM|，不是占淨增加 6776.1。",
}

# 台股報價欄。官方 NAV 不在 a–j。h 不是 MIS 最高價。
TW_FEED = {
    "f": {"role": "inav", "official_nav": False, "mis_high": False},
    "h": {"role": "nav_prev", "official_nav": False, "mis_high": False},
    "a-j": {"role": "quote_fields", "official_nav": False},
}

# 進 ΔAUM 的只有這四欄。其餘只列。
LEDGER = (
    {
        "id": "cash_in",
        "zh": "注資",
        "enters_delta_aum": True,
        "sign": "+",
        "formula": "max(Δ單位, 0) × 前日NAV",
        "means": "初級市場淨申購，按前日淨值計的申購籃對價",
        "not": "不是毛申購；不是電匯現金；不是二級市場買進",
    },
    {
        "id": "cash_out",
        "zh": "贖回",
        "enters_delta_aum": True,
        "sign": "−",
        "formula": "min(Δ單位, 0) × 前日NAV",
        "means": "初級市場淨贖回，按前日淨值計",
        "not": "不是毛贖回；不是配息",
    },
    {
        "id": "nav_up",
        "zh": "淨值漲",
        "enters_delta_aum": True,
        "sign": "+",
        "formula": "當日單位 × max(ΔNAV, 0)",
        "means": "在外單位的淨值上漲。費用已含在淨值裡",
        "not": "不是收盤價漲幅",
    },
    {
        "id": "nav_down",
        "zh": "淨值跌",
        "enters_delta_aum": True,
        "sign": "−",
        "formula": "當日單位 × min(ΔNAV, 0)",
        "means": "在外單位的淨值下跌。除息造成的下跌留在這裡",
        "not": "不是贖回",
    },
    {
        "id": "delta_aum",
        "zh": "ΔAUM",
        "enters_delta_aum": True,
        "sign": "=",
        "formula": "四欄加總 = Δ單位×前日NAV + 當日單位×ΔNAV",
        "means": "AUM 用單位×淨值。殘差必須是 0",
        "not": "不是單位×市價",
    },
    {
        "id": "price_change",
        "zh": "市價漲跌",
        "enters_delta_aum": False,
        "sign": "列",
        "formula": "單位 × Δ市價",
        "means": "只列，不進 ΔAUM",
        "not": "市價不得回寫淨值",
    },
    {
        "id": "premium",
        "zh": "折溢價",
        "enters_delta_aum": False,
        "sign": "列",
        "formula": "市價 / 官方NAV − 1",
        "means": "盤中改用市價 / iNAV − 1，仍不進帳",
        "not": "不使用昨日 NAV 當分母",
    },
    {
        "id": "market_value",
        "zh": "市值",
        "enters_delta_aum": False,
        "sign": "列",
        "formula": "單位 × 市價",
        "means": "含折溢價，所以不是 AUM",
        "not": "不得拿來對帳",
    },
    {
        "id": "secondary_turnover",
        "zh": "二級市場成交",
        "enters_delta_aum": False,
        "sign": "除外",
        "formula": "成交量 × 市價",
        "means": "單位沒變時現金流是 0",
        "not": "不是基金流入",
    },
    {
        "id": "expense",
        "zh": "費用",
        "enters_delta_aum": False,
        "sign": "已含",
        "formula": "無獨立欄",
        "means": "從淨值扣，已在淨值漲跌裡",
        "not": "不得再減一次",
    },
    {
        "id": "dividend",
        "zh": "配息",
        "enters_delta_aum": False,
        "sign": "已含",
        "formula": "除息日淨值下跌 = −單位 × 每單位配息",
        "means": "可從淨值跌拆出，但仍屬於淨值腿",
        "not": "不是贖回",
    },
    {
        "id": "cross_term",
        "zh": "交叉項",
        "enters_delta_aum": False,
        "sign": "搬移",
        "formula": "Δ單位 × ΔNAV",
        "means": "前日 NAV 契約時留在淨值腿；改乘當日 NAV 時搬去現金腿",
        "not": "不改變 ΔAUM",
    },
)


def inventory():
    named = {k: shown(D(v) * 100) + "%" for k, v in SEED_ABS_SHARE.items()}
    remainder = D(1) - sum(D(v) for v in SEED_ABS_SHARE.values())
    return {
        "asof": SEED_ASOF,
        "live": SEED_LIVE,
        "unit": SEED_UNIT,
        "identity": "ΔAUM = 注資 + 贖回 + 淨值漲 + 淨值跌",
        "cash_nav": "前日NAV",
        "aum_definition": "單位 × 官方NAV",
        "seed": {k: shown(v) for k, v in SEED_BOOK.items()},
        "abs_share_named": named,
        "abs_share_other_16": shown(remainder * 100) + "%",
        "notes": SEED_NOTES,
        "tw_feed": TW_FEED,
        "rows": list(LEDGER),
        "enters": [row["id"] for row in LEDGER if row["enters_delta_aum"]],
        "listed_only": [row["id"] for row in LEDGER if not row["enters_delta_aum"]],
    }


def _split_cash(delta_units, nav_for_cash):
    cash = delta_units * nav_for_cash
    if cash > 0:
        return cash, D(0)
    if cash < 0:
        return D(0), cash
    return D(0), D(0)


def _split_nav(units_for_price, delta_nav):
    price = units_for_price * delta_nav
    if price > 0:
        return price, D(0)
    if price < 0:
        return D(0), price
    return D(0), D(0)


def decompose(row, cash_basis="prior_nav"):
    """一檔一日。cash_basis 只決定交叉項坐在現金腿或淨值腿。"""
    if cash_basis not in {"prior_nav", "same_day_nav"}:
        raise ValueError(f"未知現金契約 {cash_basis}")
    units_prev = money(row["units_prev"])
    units = money(row["units"])
    nav_prev = money(row["nav_prev"])
    nav = money(row["nav"])
    if units_prev < 0 or units < 0 or nav_prev <= 0 or nav <= 0:
        raise ValueError("單位不可為負，淨值必須為正")
    delta_units = units - units_prev
    delta_nav = nav - nav_prev
    created = row.get("units_created")
    redeemed = row.get("units_redeemed")
    if created is not None or redeemed is not None:
        created = money(created or 0)
        redeemed = money(redeemed or 0)
        if created < 0 or redeemed < 0:
            raise ValueError("毛申購與毛贖回不可為負")
        if created - redeemed != delta_units:
            raise ValueError("毛申贖與 Δ單位不一致")
    else:
        created = redeemed = None
    if cash_basis == "prior_nav":
        cash_in, cash_out = _split_cash(delta_units, nav_prev)
        nav_up, nav_down = _split_nav(units, delta_nav)
    else:
        cash_in, cash_out = _split_cash(delta_units, nav)
        nav_up, nav_down = _split_nav(units_prev, delta_nav)
    aum_prev = units_prev * nav_prev
    aum = units * nav
    delta_aum = aum - aum_prev
    residual = delta_aum - (cash_in + cash_out + nav_up + nav_down)
    if residual.copy_abs() > Q:
        raise ValueError(f"恆等式殘差 {residual}")
    dividend = money(row.get("dividend_per_unit") or 0)
    if dividend < 0:
        raise ValueError("配息不可為負")
    dividend_aum = -(units * dividend)
    nav_ex_dividend = nav_down - dividend_aum if dividend else nav_down
    price = row.get("price")
    price_prev = row.get("price_prev")
    inav = row.get("inav")
    premium = None
    inav_premium = None
    price_pnl = None
    market_value = None
    if price is not None:
        price = money(price)
        premium = price / nav - 1
        market_value = units * price
        if price_prev is not None:
            price_pnl = units * (price - money(price_prev))
    if inav is not None and price is not None:
        inav_premium = price / money(inav) - 1
    turnover = None
    if row.get("secondary_volume") is not None and price is not None:
        turnover = money(row["secondary_volume"]) * price
    return {
        "ticker": row.get("ticker"),
        "cash_basis": cash_basis,
        "live": bool(row.get("live", False)),
        "aum_prev": aum_prev,
        "aum": aum,
        "delta_aum": delta_aum,
        "cash_in": cash_in,
        "cash_out": cash_out,
        "nav_up": nav_up,
        "nav_down": nav_down,
        "residual": residual,
        "cross_term": delta_units * delta_nav,
        "units_created": created,
        "units_redeemed": redeemed,
        "net_not_gross": created is None,
        "dividend_inside_nav": dividend_aum,
        "nav_down_ex_dividend": nav_ex_dividend,
        "premium": premium,
        "inav_premium": inav_premium,
        "price_pnl": price_pnl,
        "market_value": market_value,
        "secondary_turnover": turnover,
        "secondary_is_flow": False,
    }


def book(rows, cash_basis="prior_nav"):
    parts = [decompose(row, cash_basis) for row in rows]
    total = {
        "cash_in": D(0),
        "cash_out": D(0),
        "nav_up": D(0),
        "nav_down": D(0),
        "delta_aum": D(0),
    }
    for part in parts:
        for key in total:
            total[key] += part[key]
    residual = total["delta_aum"] - sum(total[k] for k in ("cash_in", "cash_out", "nav_up", "nav_down"))
    abs_base = sum(part["delta_aum"].copy_abs() for part in parts)
    shares = []
    for part in parts:
        weight = None if abs_base == 0 else part["delta_aum"].copy_abs() / abs_base
        net_weight = None if total["delta_aum"] == 0 else part["delta_aum"] / total["delta_aum"]
        shares.append({"ticker": part["ticker"], "abs_share": weight, "net_share": net_weight})
    return {"rows": parts, "total": total, "residual": residual, "abs_shares": shares}


def seed_identity():
    total = sum(D(SEED_BOOK[k]) for k in ("cash_in", "cash_out", "nav_up", "nav_down"))
    delta = D(SEED_BOOK["delta_aum"])
    if total != delta:
        raise ValueError(f"種子帳不平 {total} != {delta}")
    named = sum(D(v) for v in SEED_ABS_SHARE.values())
    if named >= 1:
        raise ValueError("點名占比已超過 100%，其餘 16 檔沒有位置")
    return {"delta_aum": delta, "residual": total - delta, "other_16": D(1) - named}


def read_tw_quote(fields):
    """f = iNAV，h = 昨日 NAV。兩者都不是官方 NAV，h 也不是最高價。"""
    unknown = set(fields) - {"f", "h"}
    if unknown:
        raise ValueError(f"a–j 不含官方 NAV，拒絕把 {sorted(unknown)} 當成淨值")
    out = {}
    if "f" in fields:
        out["inav"] = money(fields["f"])
        out["inav_is_official_nav"] = False
    if "h" in fields:
        out["nav_prev"] = money(fields["h"])
        out["nav_prev_is_official_nav"] = False
        out["h_is_mis_high"] = False
    out["official_nav"] = None
    return out


def _check(name, cond):
    if not cond:
        raise AssertionError(name)


def selftest():
    seed = seed_identity()
    _check("seed residual", seed["residual"] == 0)
    _check("seed delta", seed["delta_aum"] == D("6776.1"))
    _check("other 16", seed["other_16"] == D("0.371"))

    row = {
        "ticker": "DEMO",
        "units_prev": 100,
        "units": 110,
        "nav_prev": 10,
        "nav": 11,
        "price_prev": 10.2,
        "price": 11.4,
        "inav": 10.8,
        "secondary_volume": 50,
        "units_created": 15,
        "units_redeemed": 5,
    }
    prior = decompose(row, "prior_nav")
    same = decompose(row, "same_day_nav")
    _check("prior cash", prior["cash_in"] == 100 and prior["cash_out"] == 0)
    _check("prior nav", prior["nav_up"] == 110 and prior["nav_down"] == 0)
    _check("same cash", same["cash_in"] == 110)
    _check("same nav", same["nav_up"] == 100)
    _check("same delta", prior["delta_aum"] == same["delta_aum"] == 210)
    _check("cross moved", prior["cross_term"] == 10)
    _check("gross net", prior["net_not_gross"] is False)
    _check("premium out", prior["premium"] == D("11.4") / 11 - 1)
    _check("turnover not flow", prior["secondary_turnover"] == D("570") and not prior["secondary_is_flow"])
    _check("market value out", prior["market_value"] == D("1254") and prior["aum"] == 1210)

    flat = decompose(
        {"ticker": "FLAT", "units_prev": 10, "units": 10, "nav_prev": 5, "nav": 6, "secondary_volume": 1000, "price": 6},
        "prior_nav",
    )
    _check("no unit change", flat["cash_in"] == 0 and flat["cash_out"] == 0 and flat["delta_aum"] == 10)

    ex = decompose(
        {"ticker": "EX", "units_prev": 10, "units": 10, "nav_prev": 20, "nav": 18, "dividend_per_unit": 1},
        "prior_nav",
    )
    _check("dividend not redemption", ex["cash_out"] == 0 and ex["dividend_inside_nav"] == -10)
    _check("nav split", ex["nav_down"] == -20 and ex["nav_down_ex_dividend"] == -10)

    creation = money(10)
    nav_after = (100 * D(10) + creation * D(10)) / (100 + creation)
    _check("creation leaves nav", nav_after == 10)

    quote = read_tw_quote({"f": "10.1", "h": "10"})
    _check("feed", quote["inav"] == D("10.1") and quote["official_nav"] is None and quote["h_is_mis_high"] is False)
    try:
        read_tw_quote({"h": "10", "a": "11"})
    except ValueError:
        pass
    else:
        raise AssertionError("a 欄不得當成官方 NAV")

    bad = dict(row)
    bad["units_created"] = 12
    try:
        decompose(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("毛額與淨額衝突應拒絕")

    panel = book(
        [
            {"ticker": "VOO", "units_prev": 10, "units": 12, "nav_prev": 100, "nav": 110},
            {"ticker": "QQQ", "units_prev": 8, "units": 7, "nav_prev": 100, "nav": 90},
        ]
    )
    _check("book residual", panel["residual"] == 0)
    weights = {row["ticker"]: row["abs_share"] for row in panel["abs_shares"]}
    _check("abs not net", weights["VOO"] != panel["abs_shares"][0]["net_share"])
    catalog = inventory()
    _check("four legs", catalog["enters"] == ["cash_in", "cash_out", "nav_up", "nav_down", "delta_aum"])
    _check("price stays out", "price_change" in catalog["listed_only"])
    return {"ok": True, "seed_delta_aum": shown(seed["delta_aum"]), "other_16": "37.1%"}


def main(argv):
    command = (argv[1] if len(argv) > 1 else "inventory").lower()
    if command == "selftest":
        print(json.dumps(selftest(), ensure_ascii=False))
        return 0
    if command == "inventory":
        print(json.dumps(inventory(), ensure_ascii=False, indent=2))
        return 0
    if command == "decompose":
        payload = json.loads(sys.stdin.read() or "{}")
        rows = payload["rows"] if isinstance(payload, dict) and "rows" in payload else payload
        basis = payload.get("cash_basis", "prior_nav") if isinstance(payload, dict) else "prior_nav"
        result = book(rows, basis)
        def conv(value):
            if isinstance(value, Decimal):
                return format(value, "f")
            if isinstance(value, list):
                return [conv(item) for item in value]
            if isinstance(value, dict):
                return {key: conv(item) for key, item in value.items()}
            return value
        print(json.dumps(conv(result), ensure_ascii=False, indent=2))
        return 0
    raise SystemExit("指令只接受 inventory、selftest、decompose")


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv))
    except (ValueError, KeyError, AssertionError, json.JSONDecodeError) as error:
        print(f"{type(error).__name__}: {error}", file=sys.stderr)
        raise SystemExit(2)
