#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG082_FinStatements v0108 — 薄尾:不再呼叫 MOPS(VDF-REQ076)· yfinance 最大回補 · 只增不刪 · Yahoo 代號取官方清單

操作員 2026-12-03:「mops不要使用改以twse tpex api yfinance為來源」;同日裁定「Max yfinance backfill」。
換在本體(v0105,持有 gate_open / MOPS_TABLE 的那一版)的模組全域,run() 叫到的就是本版:
  ① mops_probe:前版在每次 run 結尾打一次 MOPS t164sb04 探路 → 本版不出網,照實回 NODATA。
     最新一季的整市場彙總財報照舊走交易所 OpenAPI 車道(run --mops:TWSE t187ap06/07_L_* · TPEx mopsfin_t187ap06/07_O_*;
     TPEx 的 mopsfin_* 主機是 www.tpex.org.tw,不是 MOPS)。
  ② write_rows:前版同 Ticker 先 DELETE 再重寫 → yfinance 只給近幾年,一重跑就會刪掉庫裡較早的期別。
     本版只增:(Ticker, Period, Period_Type) 已在庫裡就不插、不改;新期別才插。回傳值照前版(本批處理列數),新插另計。
  ③ norm_ticker:台股代號的 Yahoo 後綴改取官方上市 / 上櫃清單(VDF 0-1-TWStockList 的 tw_stock_list_latest.csv:
     ticker → yf_ticker;環境變數 VIA_TW_STOCK_LIST 可指定),不再一律先猜 .TW;清單沒有的代號(ETF · 美股)照前版;
     清單不在 = 黃(照前版規則,不崩)。
  ④ run 沒給 --years 時用最大回補(不切年份,yfinance 有多早就收多早);給了 --years 照給的。範圍(--only / --limit)照前版。
前版檔一字不動;本支不寫同意閘、不用 TA-Lib;資料不離開本機。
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

# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(VDF 全導入令;惰性載入=import 時零網路、零行為變更) =====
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
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT;網路只認 AegisNexus);缺席回 None(誠實)"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        _nb_spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        _nb_mod = _nb_ilu.module_from_spec(_nb_spec)
        _nb_spec.loader.exec_module(_nb_mod)
        return _nb_mod
    except Exception:
        return None
# ===== [VIA:NET-BRIDGE:END] =====

import csv
import importlib.util
import os
import re
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VDF_ENG082_FinStatements"
VERSION = "v0108"
TAG = f"{_STEM} {VERSION}"
LIST_REL = Path("0-1-TWStockList") / "tw_stock_list_latest.csv"
MAX_YEARS = 100                                              # 「最大回補」= 不切年份(yfinance 有多早收多早)
NOTE_MOPS_OFF = "MOPS 停用(VDF-REQ076);最新一季走 run --mops(TWSE / TPEx OpenAPI)"


def _vnum(p: Path) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


_PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location("finstmt_prior_for_" + Path(__file__).stem, _PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
BODY = PRIOR.BODY                                            # v0107 用 _owner 找到的本體(v0105)
STATS = {"inserted": 0, "kept": 0, "symbol_list": None}
_SYMS: dict = {}


def __getattr__(name: str):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# ---------------------------------------------------------------- ① 不打 MOPS
def mops_probe(code: str) -> dict:
    """取代 v0105:不出網,照實回 NODATA。"""
    return {"state": "NODATA", "why": NOTE_MOPS_OFF}


# ---------------------------------------------------------------- ③ 官方清單 → Yahoo 代號
def symbol_list_path():
    env = os.environ.get("VIA_TW_STOCK_LIST")
    cands = ([Path(env)] if env else []) + [BODY.VIA / "VIA_Reports" / "vdf_fetch" / "dict" / LIST_REL, BODY.VDF / "output_hub" / LIST_REL]
    return next((p for p in cands if p.is_file()), None)


def load_symbols(path=None) -> tuple:
    """官方清單 ticker → yf_ticker(只讀一次,存在 _SYMS)。回 ({代號: Yahoo 代號}, 狀態)。"""
    p = Path(path) if path else symbol_list_path()
    out, state = {}, "ABSENT"
    if p is not None and p.is_file():
        try:
            with open(p, encoding="utf-8-sig", newline="") as fh:
                for r in csv.DictReader(fh):
                    t, y = str(r.get("ticker") or "").strip(), str(r.get("yf_ticker") or "").strip()
                    if t and y:
                        out[t] = y
            state = p.name if out else "EMPTY"
        except (OSError, csv.Error, UnicodeDecodeError) as exc:
            state = f"UNREADABLE:{type(exc).__name__}"
    _SYMS.clear()
    _SYMS.update(out)
    STATS["symbol_list"] = state
    return dict(out), state


def norm_ticker(t: str) -> str:
    """台股代號 → 官方清單的 yf_ticker;已帶後綴 / 清單沒有(ETF · 美股)/ 清單不在 → 照前版。"""
    t = str(t or "").strip().upper()
    if not t or "." in t:
        return _ORIG_NORM(t)
    if STATS["symbol_list"] is None:
        load_symbols()
        if not _SYMS:
            print(f"  [YELLOW] 官方上市 / 上櫃清單 {STATS['symbol_list']}:台股 Yahoo 後綴照前版規則(設 VIA_TW_STOCK_LIST 指到 tw_stock_list_latest.csv)", flush=True)
    return _SYMS.get(t) or _ORIG_NORM(t)


# ---------------------------------------------------------------- ② 只增不刪
def write_rows(con, rows: list, cols: list) -> int:
    """取代 v0105:(Ticker, Period, Period_Type) 已在庫 → 不插不改;新鍵才插。回本批處理列數(同前版語意)。"""
    table = BODY.TABLE
    con.execute("CREATE TABLE IF NOT EXISTS " + table + " (" + ", ".join(f'"{c}" ' + ("VARCHAR" if c in ("Date", "Ticker", "Period", "Period_Type", "Source") else "DOUBLE") for c in cols)
                + ", fetched_at VARCHAR)")
    keys = [c for c in ("Ticker", "Period", "Period_Type") if c in cols]
    have = set()
    tickers = sorted({str(r.get("Ticker")) for r in rows if r.get("Ticker")})
    if keys and tickers:
        q = f"SELECT {', '.join(chr(34) + k + chr(34) for k in keys)} FROM {table} WHERE \"Ticker\" IN ({','.join('?' * len(tickers))})"
        have = {tuple(str(x) for x in r) for r in con.execute(q, tickers).fetchall()}
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ph = ",".join("?" for _ in cols) + ",?"
    new = []
    for r in rows:
        k = tuple(str(r.get(c)) for c in keys)
        if keys and k in have:
            STATS["kept"] += 1
            continue
        have.add(k)
        new.append([r.get(c) for c in cols] + [now])
    if new:
        con.executemany(f"INSERT INTO {table} VALUES ({ph})", new)
    STATS["inserted"] += len(new)
    return len(rows)


# ---------------------------------------------------------------- ④ 最大回補
def run_args(a: list) -> list:
    """run(非 --mops)沒給 --years → 補 --years MAX_YEARS(不切年份)。"""
    a = list(a)
    if a[:1] == ["run"] and "--mops" not in a and "--years" not in a:
        a += ["--years", str(MAX_YEARS)]
    return a


_ORIG_PROBE = BODY.mops_probe
_ORIG_NORM = BODY.norm_ticker
_ORIG_WRITE = BODY.write_rows


def _install():
    BODY.mops_probe, BODY.norm_ticker, BODY.write_rows = mops_probe, norm_ticker, write_rows


def _uninstall():
    BODY.mops_probe, BODY.norm_ticker, BODY.write_rows = _ORIG_PROBE, _ORIG_NORM, _ORIG_WRITE


_install()


def main() -> int:
    if "--selftest" in sys.argv[1:2] or sys.argv[1:2] == ["selftest"]:
        return selftest()
    saved = sys.argv
    sys.argv = [saved[0]] + run_args(saved[1:])
    try:
        rc = PRIOR.main()
    finally:
        sys.argv = saved
    if STATS["inserted"] or STATS["kept"]:
        print(f"  [{TAG}] 只增:新插 {STATS['inserted']} 列 · 已在庫照留 {STATS['kept']} 列 · 官方清單 {STATS['symbol_list']}", flush=True)
    return rc


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)

    print(f"=== {TAG} · 薄尾自測(暫存庫 · 假 yfinance 車道 · 零網路)===", flush=True)
    chk("① 加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 換在本體 v0105 的模組全域(run 叫到的是本版)", BODY.mops_probe is mops_probe and BODY.norm_ticker is norm_ticker and BODY.write_rows is write_rows,
        getattr(BODY, "__file__", "?"))
    net_calls, pulls = [], []

    class _RecNet:
        def __getattr__(self, name):
            def f(url, *a, **k):
                net_calls.append(url)
                return {"state": "OK", "data": ""}
            return f
    keep = {k: getattr(BODY, k) for k in ("net", "_pull", "gate_open", "OUT", "fetcher")}
    BODY.net = lambda: _RecNet()
    try:
        mp = BODY.mops_probe("2330")
        chk("③ MOPS 探路不出網 → NODATA", mp["state"] == "NODATA" and not net_calls, mp)
        with tempfile.TemporaryDirectory(prefix="vdf_eng082_v0108_") as td:
            t = Path(td)
            lst = t / "tw_stock_list_latest.csv"
            lst.write_text("﻿date,ticker,yf_ticker,market\n2026-12-03,2330,2330.TW,TWSE\n2026-12-03,3324,3324.TWO,TPEX\n", encoding="utf-8")
            load_symbols(t / "absent.csv")
            chk("④ 清單不在 → 照前版規則(不崩)", norm_ticker("3324") == "3324.TW" and STATS["symbol_list"] == "ABSENT")
            load_symbols(lst)
            chk("⑤ 官方清單:3324 → 3324.TWO · 2330 → 2330.TW · NVDA / 0050.TW 照前版", [norm_ticker(x) for x in ("3324", "2330", "nvda", "0050.TW")]
                == ["3324.TWO", "2330.TW", "NVDA", "0050.TW"])
            import duckdb
            dbp = t / "m.duckdb"
            cols = ["Date", "Ticker", "Period", "Period_Type", "Revenue", "EPS", "Source"]
            con = duckdb.connect(str(dbp))
            BODY.write_rows(con, [{"Date": "x", "Ticker": "3324.TWO", "Period": "2019-12-31", "Period_Type": "annual", "Revenue": 1.0, "EPS": 1.0, "Source": "old"}], cols)
            con.close()
            BODY.OUT = t / "out"
            BODY.gate_open = lambda: (True, "自測假閘")

            def fake_pull(ticker, years):
                pulls.append((ticker, years))
                return ([{"Date": "y", "Ticker": ticker, "Period": p, "Period_Type": "annual", "Revenue": 9.0, "EPS": 2.0, "Source": "yf"}
                         for p in ("2019-12-31", "2023-12-31", "2024-12-31")], "fake")
            BODY._pull = fake_pull
            BODY.fetcher = lambda: None
            STATS["inserted"] = STATS["kept"] = 0
            col_keep = BODY.columns
            BODY.columns = lambda: cols
            try:
                rc = BODY.run(["3324"], 5, MAX_YEARS, str(dbp), False)
            finally:
                BODY.columns = col_keep
            con = duckdb.connect(str(dbp), read_only=True)
            got = con.execute("SELECT Period, Revenue, Source FROM tw_financial WHERE Ticker = '3324.TWO' ORDER BY Period").fetchall()
            con.close()
            chk("⑥ run 端到端:代號取清單(3324.TWO)· 舊期別一列不刪不改 · 新期別插入 · 結束碼 0",
                rc == 0 and pulls and pulls[0][0] == "3324.TWO" and got == [("2019-12-31", 1.0, "old"), ("2023-12-31", 9.0, "yf"), ("2024-12-31", 9.0, "yf")], (rc, pulls, got))
            chk("⑦ 只增計數:新插 2 · 已在庫照留 1", STATS["inserted"] == 2 and STATS["kept"] == 1, STATS)
            chk("⑧ 整輪經網路工具的請求 0 個(MOPS 主機 0)", not net_calls, net_calls)
    finally:
        for k, v in keep.items():
            setattr(BODY, k, v)
        STATS.update(inserted=0, kept=0, symbol_list=None)
        _SYMS.clear()
    chk("⑨ 最大回補:run 沒給 --years → 補 --years 100;--mops / 已給 --years 照原樣",
        run_args(["run", "--only", "2330"])[-2:] == ["--years", "100"] and run_args(["run", "--mops"]) == ["run", "--mops"]
        and run_args(["run", "--years", "3"]) == ["run", "--years", "3"] and run_args(["status"]) == ["status"])
    _uninstall()
    try:
        rc0 = PRIOR.selftest()
    finally:
        _install()
    chk("⑩ 前版 v0107 自測(本版換裝卸下)照過 · 跑完裝回", rc0 == 0 and BODY.write_rows is write_rows, f"rc {rc0}")
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑪ 檔面:雙橋在 · 零 TA-Lib · 不設同意閘 · 不含本機路徑",
        "[VIA:ACCEL-BRIDGE:v0100]" in src and "[VIA:NET-BRIDGE:v0100]" in src
        and not re.search(r"^\s*(import|from)\s+(talib|requests|cv2|finmind)", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and ("C:" + "\\Users") not in src)
    good = all(ok)
    print(f"  [計] {TAG} 薄尾 {sum(ok)}/{len(ok)} · 合計 {'PASS' if good else 'FAIL'}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
