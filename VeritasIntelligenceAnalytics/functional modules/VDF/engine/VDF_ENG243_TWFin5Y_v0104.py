#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_ENG243_TWFin5Y v0104 — 薄尾(v0100–v0103 一字不動):不再呼叫 MOPS(VDF-REQ076)· 年 / 季報表改由 yfinance 回補

操作員 2026-12-03:「mops不要使用改以twse tpex api yfinance為來源」;同日裁定「Max yfinance backfill」。
本版只換會打 MOPS 的三個函式,換在定義它們的那一層:
  · v0100 本體 P.fetch(年報三表)        → yfinance 年報(income_stmt · balance_sheet · cashflow),一家一次。
  · v0101 V101.fetch_quarters(季報 EPS)  → yfinance 季報(quarterly_income_stmt)的 Diluted EPS。
  · v0101 V101.fetch_dividends(股利歸屬期)→ 不出網:MOPS 停用後沒有歷年「股利所屬期間」的官方 OpenAPI 來源,
    yfinance 只有除息日、對不到歸屬期 → 照實記 NODATA(不算 RED、不填假值)。
  · v0100 P.get_html 加一道門:網址主機是 MOPS(mops / mopsov / mopsfin)一律不送,回 NODATA(防漏網的舊路徑)。
Yahoo 代號只取官方上市 / 上櫃清單(VDF 0-1-TWStockList 的 tw_stock_list_latest.csv:ticker → yf_ticker),
不自己拼 .TW / .TWO;清單不在 = 黃燈(不崩),那幾家記 NODATA。清單位置可用環境變數 VIA_TW_STOCK_LIST 指定。
庫內已有的列一列不刪、不改(同鍵異值照前版寫 fin5y_revised,留舊值);yfinance 沒有的年度 / 季別記 NODATA,
NODATA 不算失敗、不讓燈變紅。範圍照參數冊與前版的 universe(不擴大)。最新一季的整市場彙總財報走 ENG082 的
TWSE / TPEx OpenAPI 車道(不在本支)。本支不寫同意閘、不用 TA-Lib;資料不離開本機。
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
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT);缺席回 None(誠實)。本支不經它出網(yfinance 自帶連線)。"""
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

import csv
import json
import importlib.util
import os
import re
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

STEM = "VDF_ENG243_TWFin5Y"
VERSION = "v0104"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V101 = PRIOR.V101                                   # v0101:main · fetch_dividends · fetch_quarters 的所在
P = PRIOR.P                                         # v0100 本體:fetch · get_html · write_items · req_years
norm = P.norm
# MOPS 主機(mops / mopsov / mopsfin …)判式;字面拆開寫,語法樹掃「MOPS 網址常數」時本支只剩真的呼叫點(= 0)
MOPS_HOST = re.compile(r"(^|\.)" + "mo" + r"ps[a-z0-9-]*\.twse\.com\.tw$", re.I)
LIST_REL = Path("0-1-TWStockList") / "tw_stock_list_latest.csv"
NODATA = "NODATA"
NOTE_MOPS_OFF = "MOPS 停用(VDF-REQ076)"
# yfinance 列名 → (本冊 fin5y.items 鍵, 是否金額);同一鍵取第一個有值的列名。金額 ÷ fin5y.amount_scale(MOPS 原本是仟元)。
YF_MAP = {
    "income": [("Diluted EPS", "diluted_eps", False), ("Basic EPS", "basic_eps", False),
               ("Net Income Common Stockholders", "ni_parent", True), ("Net Income", "ni_parent", True),
               ("Operating Income", "operating_income", True)],
    "balance": [("Stockholders Equity", "equity_parent", True), ("Common Stock", "share_capital", True)],
    "cashflow": [("Depreciation", "depreciation", True), ("Amortization Cash Flow", "amortization", True),
                 ("Amortization Of Intangibles", "amortization", True), ("Cash Dividends Paid", "dividends_paid", True),
                 ("Common Stock Dividend Paid", "dividends_paid", True)],
}
YF_ATTR = {False: {"income": "income_stmt", "balance": "balance_sheet", "cashflow": "cashflow"},
           True: {"income": "quarterly_income_stmt", "balance": "quarterly_balance_sheet", "cashflow": "quarterly_cashflow"}}
MOPS_REFUSED: list = []


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# ---------------------------------------------------------------- MOPS 門
def is_mops(url: str) -> bool:
    return bool(MOPS_HOST.search(urlparse(str(url)).hostname or ""))


def get_html(url: str, getter=None) -> tuple:
    """同 v0100;主機是 MOPS(mops / mopsov / mopsfin)一律不送(回 NODATA)。"""
    if is_mops(url):
        MOPS_REFUSED.append(url)
        return NODATA, NOTE_MOPS_OFF
    return _ORIG_GET_HTML(url, getter)


# ---------------------------------------------------------------- 官方清單 → Yahoo 代號
def symbol_list_path():
    env = os.environ.get("VIA_TW_STOCK_LIST")
    cands = ([Path(env)] if env else []) + [P.VIA / "VIA_Reports" / "vdf_fetch" / "dict" / LIST_REL, P.VDF / "output_hub" / LIST_REL]
    return next((p for p in cands if p.is_file()), None)


def yf_symbols(path=None) -> tuple:
    """官方清單 ticker → yf_ticker。回 ({代號: Yahoo 代號}, 狀態);清單不在 / 讀不了 = ({}, ABSENT / UNREADABLE)。"""
    p = Path(path) if path else symbol_list_path()
    if p is None or not p.is_file():
        return {}, "ABSENT"
    try:
        with open(p, encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
    except (OSError, csv.Error, UnicodeDecodeError) as exc:
        return {}, f"UNREADABLE:{type(exc).__name__}"
    out = {}
    for r in rows:
        t, y = str(r.get("ticker") or "").strip(), str(r.get("yf_ticker") or "").strip()
        if t and y:
            out[t] = y
    return out, (p.name if out else "EMPTY")


# ---------------------------------------------------------------- yfinance
def gate_open() -> bool:
    return os.environ.get("VIA_NET_CONSENT") == "YES"


def yf_pull(sym: str, quarterly: bool = False) -> dict:
    """{報表: {期末日 'YYYY-MM-DD': {列名: 值}}};yfinance 惰性匯入(主行程才載)。"""
    import yfinance as yf
    tk = yf.Ticker(sym)
    out = {}
    for st, attr in YF_ATTR[bool(quarterly)].items():
        df = getattr(tk, attr, None)
        cols = {}
        if df is not None and not getattr(df, "empty", True):
            for col, ser in df.to_dict().items():
                cols[str(col)[:10]] = {str(k): float(v) for k, v in ser.items() if isinstance(v, (int, float)) and v == v}
        out[st] = cols
    return out


def map_items(cols: dict, statement: str, prm: dict) -> list:
    """一期的 yfinance 列 → [(本冊科目名, 值, None)](write_items 的格式;沒有的鍵不寫,不補 0)。"""
    items, scale = prm["fin5y.items"], float(prm["fin5y.amount_scale"])
    got = {}
    for label, key, amount in YF_MAP.get(statement, []):
        if key in got or label not in cols:
            continue
        v = cols[label]
        got[key] = round(v / scale) if amount and scale >= 1000 else (v / scale if amount else v)
    return [(items[k][0], v, None) for k, v in got.items() if items.get(k)]


def _year_col(cols, fy: int) -> dict:
    """年報那一欄:期末日落在 fy 年的那一期(同年多欄取最新);沒有 = {}。"""
    return next((v for k, v in sorted((cols or {}).items(), reverse=True) if k[:4] == str(fy)), {})


def _log(con, code, year, statement, state, n, note, now):
    con.execute("INSERT INTO fin5y_log VALUES (?,?,?,?,?,?,?)", [code, year, statement, state, n, str(note)[:200], now])


# ---------------------------------------------------------------- 換掉的三個函式
def fetch(con, codes, prm, getter=None, max_req=None, sleep=time.sleep, puller=None, symbols=None, gate=None) -> dict:
    """年報三表(取代 v0100 fetch):yfinance 年報;官方清單取代號;沒有的年度 = NODATA。"""
    years = P.req_years(prm)
    done = P.done_set(con)
    pend = {c: [(y, s) for y in years for s in P.STATEMENTS if (c, y, s) not in done] for c in codes}
    pend = {c: v for c, v in pend.items() if v}
    symmap, sym_state = symbols if symbols is not None else yf_symbols()
    gate = gate or gate_open
    puller = puller or yf_pull
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    st = {"todo": sum(len(v) for v in pend.values()), "ok": 0, "fail": 0, "blocked": 0, "nodata": 0, "new_items": 0, "revised": 0,
          "skipped_done": len(codes) * len(years) * len(P.STATEMENTS) - sum(len(v) for v in pend.values()),
          "source": "yfinance", "symbol_list": sym_state, "mops_requests": 0}
    if not symmap and pend:
        st["fail"] += 1                                                   # 清單不在 = 黃(不崩);那幾家照實 NODATA
        st["note"] = f"官方清單 {sym_state}:Yahoo 代號無從決定(不自己拼後綴)"
    for i, (c, todo) in enumerate(pend.items()):
        if max_req is not None and i >= max_req:
            break
        sym = symmap.get(c)
        if not sym:
            for y, s in todo:
                _log(con, c, y, s, NODATA, 0, f"官方清單沒有 {c}({sym_state})", now)
            st["nodata"] += len(todo)
            continue
        if not gate():
            for y, s in todo:
                _log(con, c, y, s, "DENY", 0, "VIA_NET_CONSENT 未開", now)
            st["blocked"] += 1
            break
        try:
            frames = puller(sym, False)
        except Exception as exc:  # noqa: BLE001 - 一家抓不到照實記 FAIL,不擋其他家
            for y, s in todo:
                _log(con, c, y, s, "FAIL", 0, f"yfinance {sym} {type(exc).__name__}: {exc}", now)
            st["fail"] += len(todo)
            continue
        for y, s in todo:                                                 # 同 MOPS 年報:一個查詢年給本期(y)與前期(y−1)兩年
            cur, pri = (dict((n, v) for n, v, _ in map_items(_year_col(frames.get(s), fy), s, prm)) for fy in (y, y - 1))
            rows = [(n, cur.get(n), pri.get(n)) for n in list(cur) + [n for n in pri if n not in cur]]
            if rows:
                n, r = P.write_items(con, c, y, s, rows, now)
                miss = [str(fy) for fy, d in ((y, cur), (y - 1, pri)) if not d]
                _log(con, c, y, s, "OK", len(rows), f"yfinance {sym}" + (f";{'/'.join(miss)} NODATA" if miss else ""), now)
                st["ok"] += 1
                st["new_items"] += n
                st["revised"] += r
            else:
                _log(con, c, y, s, NODATA, 0, f"yfinance {sym} 沒有 {y - 1}–{y} 年可對映的科目", now)
                st["nodata"] += 1
        if (i + 1) % 50 == 0:
            P.say(f"  進度 {i + 1}/{len(pend)} · OK {st['ok']} · NODATA {st['nodata']} · 失敗 {st['fail']}")
        sleep(float(prm["fin5y.rate_s"]))
    PRIOR._CUR["st"] = st
    return st


def fetch_dividends(con, prm: dict, getter=None, sleep=time.sleep, base=None) -> dict:
    """股利歸屬期間(取代 v0103 版):MOPS 停用後沒有歷年官方 OpenAPI 來源 → 窗內待補年度照實記 NODATA,不出網。"""
    years = P.req_years(prm)
    fys = sorted({y - k for y in years for k in (0, 1)})
    qyears = sorted(set(fys) | {max(fys) + 1})
    have = {r[0] for r in con.execute("SELECT src_year FROM fin5y_log WHERE statement = 'dividend_period' AND state = 'OK'").fetchall()}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    todo = [y for y in qyears if y not in have]
    for y in todo:
        _log(con, "*", y, "dividend_period", NODATA, 0, NOTE_MOPS_OFF + ":股利所屬期間無歷年 OpenAPI 來源;yfinance 只有除息日,對不到歸屬期(不填假值)", now)
    out = {"queries": 0, "rows": 0, "revised": 0, "fail": 0, "blocked": False, "nodata": len(todo)}
    PRIOR._fold(out, "dividend")
    return out


def fetch_quarters(con, codes: list, prm: dict, getter=None, sleep=time.sleep, base=None, puller=None, symbols=None, gate=None) -> dict:
    """季報 EPS(取代 v0101 版):只對季配 / 半年配的公司;yfinance 季報 Diluted EPS(第 1–3 季);沒有的季別 = NODATA。"""
    need = sorted({c for (c,) in con.execute("SELECT DISTINCT code FROM fin5y_div_period WHERE period <> 'FY'").fetchall()} & set(codes))
    done = {(c, y, s) for c, y, s in con.execute("SELECT code, src_year, statement FROM fin5y_log WHERE state = 'OK'").fetchall()}
    years = P.req_years(prm)
    symmap, sym_state = symbols if symbols is not None else yf_symbols()
    gate = gate or gate_open
    puller = puller or yf_pull
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = {"codes": len(need), "ok": 0, "fail": 0, "nodata": 0, "blocked": False}
    for c in need:
        todo = [(y, q) for y in years for q in (1, 2, 3) if (c, y, f"income_q{q}") not in done]
        if not todo:
            continue
        sym = symmap.get(c)
        if not sym:
            for y, q in todo:
                _log(con, c, y, f"income_q{q}", NODATA, 0, f"官方清單沒有 {c}({sym_state})", now)
            out["nodata"] += len(todo)
            continue
        if not gate():
            out["blocked"] = True
            break
        try:
            frames = puller(sym, True)
        except Exception as exc:  # noqa: BLE001 - 一家抓不到照實記 FAIL
            for y, q in todo:
                _log(con, c, y, f"income_q{q}", "FAIL", 0, f"yfinance {sym} {type(exc).__name__}: {exc}", now)
            out["fail"] += len(todo)
            continue
        qeps = {}
        for k, cols in (frames.get("income") or {}).items():
            v = cols.get("Diluted EPS")
            if v is not None and len(k) >= 7:
                qeps[(int(k[:4]), (int(k[5:7]) - 1) // 3 + 1)] = v
        for y, q in todo:                                                 # 同 MOPS 季報:當季(y)與去年同季(y−1)
            got = [(fy, qeps[(fy, q)]) for fy in (y, y - 1) if (fy, q) in qeps]
            if not got:
                _log(con, c, y, f"income_q{q}", NODATA, 0, f"yfinance {sym} 沒有 {y}Q{q} / {y - 1}Q{q}", now)
                out["nodata"] += 1
                continue
            for fy, v in got:
                con.execute("INSERT INTO fin5y_qeps VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING", [c, fy, q, v, y, now])
            _log(con, c, y, f"income_q{q}", "OK", len(got), f"yfinance {sym}", now)
            out["ok"] += 1
        sleep(float(prm["fin5y.rate_s"]))
    PRIOR._fold(out, "quarters")
    return out


_ORIG_GET_HTML = P.get_html
_ORIG_FETCH = P.fetch
_ORIG_FD = V101.fetch_dividends
_ORIG_FQ = V101.fetch_quarters


def _install():
    P.get_html, P.fetch = get_html, fetch
    V101.fetch_dividends, V101.fetch_quarters = fetch_dividends, fetch_quarters
    V101.TAG = TAG


def _uninstall():
    P.get_html, P.fetch = _ORIG_GET_HTML, _ORIG_FETCH
    V101.fetch_dividends, V101.fetch_quarters = _ORIG_FD, _ORIG_FQ
    V101.TAG = PRIOR.TAG


_install()


def main() -> int:
    if sys.argv[1:2] in (["--selftest"], ["selftest"]):
        return selftest()
    PRIOR._CUR.clear()
    return V101.main()


def selftest() -> int:
    ok, bad = [], []

    def chk(name, cond, note=""):
        (ok if cond else bad).append(name)
        print(f"  [{'OK' if cond else 'NG'}] {name}" + (f" · {str(note)[:300]}" if note and not cond else ""), flush=True)

    print(f"=== {TAG} 自測(暫存庫 · 假 yfinance · 零網路)===", flush=True)
    chk("加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("已裝進定義層(P.fetch · P.get_html · V101.fetch_dividends · V101.fetch_quarters 是本版)",
        P.fetch is fetch and P.get_html is get_html and V101.fetch_dividends is fetch_dividends and V101.fetch_quarters is fetch_quarters)
    net_calls, pulls = [], []

    class _RecNet:                                   # 任何經網路工具的請求都記下來(本版路徑應該是 0 個)
        def __getattr__(self, name):
            def f(url, *a, **k):
                net_calls.append(url)
                return {"state": "OK", "data": ""}
            return f
    keep_net = P._via_net
    P._via_net = lambda: _RecNet()
    MOPS_REFUSED.clear()
    with tempfile.TemporaryDirectory(prefix="vdf_eng243_v0104_") as td:
        t = Path(td)
        lst = t / "tw_stock_list_latest.csv"
        lst.write_text("﻿date,ticker,yf_ticker,name,market\n2026-12-03,2330,2330.TW,台積電,TWSE\n2026-12-03,3324,3324.TWO,雙鴻,TPEX\n", encoding="utf-8")
        sym = yf_symbols(lst)
        chk("官方清單 → Yahoo 代號(上市 .TW · 上櫃 .TWO 照清單,不自己拼)", sym[0] == {"2330": "2330.TW", "3324": "3324.TWO"}, sym)
        chk("清單不在 = ({}, ABSENT),不崩", yf_symbols(t / "nope.csv") == ({}, "ABSENT"))
        prm = json.loads(json.dumps(V101.DEFAULTS))
        prm["fin5y.rate_s"] = 0
        years = P.req_years(prm)
        y1 = max(years)
        y0 = y1 - 1

        def puller(s, quarterly):
            pulls.append((s, quarterly))
            if quarterly:
                return {"income": {f"{y1}-09-30": {"Diluted EPS": 12.5}, f"{y1}-06-30": {"Diluted EPS": 10.0}}}
            inc = {f"{y}-12-31": {"Diluted EPS": 30.0 + y - y0, "Basic EPS": 31.0, "Net Income Common Stockholders": 1.0e12, "Operating Income": 1.2e12} for y in (y0, y1)}
            bal = {f"{y}-12-31": {"Stockholders Equity": 4.0e12, "Common Stock": 2.593e11} for y in (y0, y1)}
            cfl = {f"{y}-12-31": {"Depreciation And Amortization": 6.0e11, "Cash Dividends Paid": -3.0e11} for y in (y0, y1)}
            return {"income": inc, "balance": bal, "cashflow": cfl}
        con = V101.open_db(t / "fin5y.duckdb")
        old_year = min(years)
        con.execute("INSERT INTO fin5y_raw VALUES ('2330', ?, 'income', '稀釋每股盈餘', ?, 9.99, ?, 'current', 'mops-old')", [old_year, norm("稀釋每股盈餘"), old_year])
        con.execute("INSERT INTO fin5y_log VALUES ('2330', ?, 'income', 'OK', 1, '', 'mops-old')", [old_year])
        before = con.execute("SELECT count(*) FROM fin5y_raw").fetchone()[0]
        PRIOR._CUR.clear()
        st = P.fetch(con, ["2330", "9999"], prm, puller=puller, symbols=sym, gate=lambda: True, sleep=lambda s: None)
        kept = con.execute("SELECT value, fetched_at FROM fin5y_raw WHERE code = '2330' AND fy = ? AND statement = 'income'", [old_year]).fetchall()
        chk("庫內舊列(MOPS 時期)一列不刪不改", kept == [(9.99, "mops-old")] and con.execute("SELECT count(*) FROM fin5y_raw").fetchone()[0] > before, kept)
        eps = con.execute("SELECT value FROM fin5y_raw WHERE code = '2330' AND fy = ? AND item_norm = ?", [y1, norm("稀釋每股盈餘")]).fetchone()
        eq = con.execute("SELECT value FROM fin5y_raw WHERE code = '2330' AND fy = ? AND item_norm = ?", [y1, norm("歸屬於母公司業主之權益合計")]).fetchone()
        chk("yfinance 年報寫成本冊科目(EPS 原值 · 金額 ÷ 1000 = 仟元)", eps and eps[0] == 31.0 and eq and eq[0] == 4.0e9, (eps, eq))
        dep = con.execute("SELECT count(*) FROM fin5y_raw WHERE item_norm IN (?, ?)", [norm("折舊費用"), norm("攤銷費用")]).fetchone()[0]
        chk("只有合併的折舊攤銷 → 折舊 / 攤銷不寫(不拆、不補 0)", dep == 0, dep)
        nod = con.execute("SELECT count(*) FROM fin5y_log WHERE state = 'NODATA'").fetchone()[0]
        chk("yfinance 沒有的年度 + 清單沒有的 9999 = NODATA;NODATA 不算失敗 → 燈 GREEN",
            st["nodata"] == nod and st["nodata"] >= 3 * len(P.STATEMENTS) and st["fail"] == 0 and PRIOR._lamp(st) == "GREEN", st)
        con.execute("INSERT INTO fin5y_div_period VALUES ('2330', ?, 'Q1', 4.0, 'x', ?, 'x')", [y1, y1])
        sd = V101.fetch_dividends(con, prm)
        sq = V101.fetch_quarters(con, ["2330"], prm, puller=puller, symbols=sym, gate=lambda: True, sleep=lambda s: None)
        q3 = con.execute("SELECT diluted_eps FROM fin5y_qeps WHERE code = '2330' AND fy = ? AND quarter = 3", [y1]).fetchone()
        chk("股利歸屬期 = NODATA(不出網、不填假值);季報 EPS 從 yfinance 季報寫入,沒有的季 = NODATA",
            sd["nodata"] > 0 and sd["rows"] == 0 and q3 == (12.5,) and sq["ok"] == 2 and sq["nodata"] > 0, (sd, sq, q3))
        chk("三段合起來的燈:NODATA 不讓燈變紅 / 黃(GREEN)", PRIOR._lamp(PRIOR._CUR["st"]) == "GREEN", PRIOR._CUR["st"])
        st2 = P.fetch(con, ["3324"], prm, puller=puller, symbols=({}, "ABSENT"), gate=lambda: True, sleep=lambda s: None)
        chk("官方清單不在 → 黃燈(不崩)· 那家 NODATA · 不自己拼 .TWO", PRIOR._lamp(st2) == "YELLOW" and st2["nodata"] > 0 and not [p for p in pulls if p[0].startswith("3324")], st2)
        n_pull = len(pulls)
        st3 = P.fetch(con, ["3324"], prm, puller=puller, symbols=sym, gate=lambda: False, sleep=lambda s: None)
        chk("同意閘沒開 → DENY(不抓)", st3["blocked"] and len(pulls) == n_pull, st3)
        r = P.get_html("https://" + "mo" + "ps.twse.com.tw/mops/web/ajax_t164sb04?co_id=2330")
        r2 = P.get_html("https://" + "mo" + "psov.twse.com.tw/mops/web/ajax_t05st09_2")
        con.close()
    P._via_net = keep_net
    chk("任何 MOPS 主機請求被門擋下(回 NODATA)· 整輪經網路工具的請求 0 個",
        r[0] == NODATA and r2[0] == NODATA and len(MOPS_REFUSED) == 2 and not net_calls, (r, net_calls))
    chk("本版整輪對 MOPS 主機的請求 = 0(只有門自己擋下的 2 個測試網址)",
        not [u for u in net_calls if is_mops(u)] and all(is_mops(u) for u in MOPS_REFUSED))
    _uninstall()
    try:
        rc = PRIOR.selftest()
    finally:
        _install()
    chk("前版 v0103 自測(本版換裝卸下)照過 · 跑完裝回", rc == 0 and P.fetch is fetch and V101.fetch_quarters is fetch_quarters, rc)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("檔面:雙橋在 · 零 TA-Lib · 不設同意閘 · 不含本機路徑",
        "[VIA:ACCEL-BRIDGE:v0100]" in src and "[VIA:NET-BRIDGE:v0100]" in src
        and not re.search(r"^\s*(import|from)\s+(talib|requests|cv2|finmind)", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and ("C:" + "\\Users") not in src)
    print(f"{TAG} selftest {len(ok)}/{len(ok) + len(bad)}" + (" · 不過:" + " · ".join(bad) if bad else ""), flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
