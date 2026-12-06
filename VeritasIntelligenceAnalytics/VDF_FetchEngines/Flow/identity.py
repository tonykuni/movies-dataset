"""AUM、申贖、個股淨買賣。公式只放這裡。"""


def primary_cash(unit_change, nav_prev):
    """現金腿用前日 NAV。回傳 (申購, 贖回, 淨額)。缺值回傳 None。"""
    if unit_change is None or nav_prev is None:
        return None, None, None
    cash_in = max(unit_change, 0.0) * nav_prev
    cash_out = min(unit_change, 0.0) * nav_prev
    return cash_in, cash_out, cash_in + cash_out


def aum(units, nav):
    if units is None or nav is None:
        return None
    return units * nav


def stock_net_amount(shares_today, shares_prev, price):
    """股數變動乘價格。同日買賣會抵掉，所以這不是毛額。"""
    if shares_today is None or shares_prev is None or price is None:
        return None
    return (shares_today - shares_prev) * price


def secondary_notional(price, volume):
    """二級市場成交名目。不是申贖，也不是投信買賣超。"""
    if price is None or volume is None:
        return None
    return price * volume
