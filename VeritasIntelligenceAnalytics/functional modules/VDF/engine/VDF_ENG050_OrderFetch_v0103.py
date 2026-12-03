#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_ENG050_OrderFetch v0103 — 薄尾:擷取單財報車道的台股標的不再走 MOPS(VDF-REQ076)→ yfinance(官方清單代號)

操作員 2026-12-03:「mops不要使用改以twse tpex api yfinance為來源」;同日裁定「Max yfinance backfill」。
v0101 fetch_financials_lane 把冊上 mops_targets(2330 · 3324 …)一律記 MOPS「VERIFY_PENDING」(MOPS t164sb03/04/05 候實連)。本版:
  ① mops_targets 改查 yfinance 年 / 季三表(balance_sheet · financials · cashflow 與 quarterly_*),Yahoo 代號只取官方上市 / 上櫃
     清單(VDF 0-1-TWStockList 的 tw_stock_list_latest.csv:ticker → yf_ticker;環境變數 VIA_TW_STOCK_LIST 可指定),不自己拼後綴。
  ② 冊上每個期別(2024_FY · 2025Q3_SINGLE · 2025Q2_CUM)× 報表(BS / IS / CF)逐格判 OK / NODATA:
     FY = 年報那一年有欄;Qn_SINGLE = 季報那一季有欄;Qn_CUM = 損益 / 現流要第 1–n 季都有、資產負債要第 n 季。
     yfinance 沒有的格照實 NODATA(不算紅、不填假值);清單不在 = 黃 + NODATA(不崩)。
  ③ yf_targets(NVDA 等)照 v0101 原樣。冊上的 MOPS 端點欄位不讀、不打;本支零 MOPS 請求。
換在 v0101 模組全域(run() 走這支);其餘照 v0102。不匯入他系統程式;同意閘不讀不寫;不碰 TA-Lib。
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
    """統包唯一網路工具惰性載入;本檔的連網全經 MDL008 子行程改道。"""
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
import importlib.util
import json
import os
import re
import sys
import tempfile
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VDF_ENG050_OrderFetch"
TAG = f"{_STEM} v{Path(__file__).stem.rsplit('_v', 1)[-1]}"
LIST_REL = Path("0-1-TWStockList") / "tw_stock_list_latest.csv"
LIST_PATH_OVERRIDE = None                                   # 自測用(指到暫存清單);正式路徑照環境變數 → 倉內清單夾
YF_ATTRS = {"BS": ("quarterly_balance_sheet", "balance_sheet"), "IS": ("quarterly_financials", "financials"),
            "CF": ("quarterly_cashflow", "cashflow")}
NOTE_MOPS_OFF = "MOPS 停用(VDF-REQ076)→ yfinance(官方清單代號)"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V101 = PRIOR.PRIOR                                           # v0101:fetch_financials_lane · run 的所在
_YF_FRAMES = None                                            # 自測替身;None = 真的 yfinance


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def symbol_list_path():
    env = os.environ.get("VIA_TW_STOCK_LIST")
    via = HERE.parents[2]
    cands = [Path(x) for x in (LIST_PATH_OVERRIDE, env) if x] + [via / "VIA_Reports" / "vdf_fetch" / "dict" / LIST_REL,
                                                                    HERE.parent / "output_hub" / LIST_REL]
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
    out = {str(r.get("ticker") or "").strip(): str(r.get("yf_ticker") or "").strip() for r in rows}
    out = {k: v for k, v in out.items() if k and v}
    return out, (p.name if out else "EMPTY")


def yf_frames(sym: str) -> dict:
    """{屬性: [期末日 'YYYY-MM-DD', …]}(只看有哪些期,不取值);yfinance 惰性匯入。"""
    if _YF_FRAMES is not None:
        return _YF_FRAMES(sym)
    import yfinance as yf
    tk = yf.Ticker(sym)
    out = {}
    for pair in YF_ATTRS.values():
        for attr in pair:
            try:
                df = getattr(tk, attr)
                out[attr] = [] if df is None or getattr(df, "empty", True) else sorted(str(c)[:10] for c in df.columns)
            except Exception:  # noqa: BLE001 - 某一表拿不到 = 那一表 NODATA(照實),不擋另外幾表
                out[attr] = None
    return out


def _quarters(dates) -> set:
    return {(int(d[:4]), (int(d[5:7]) - 1) // 3 + 1) for d in (dates or []) if len(d) >= 7 and d[:4].isdigit()}


def cell(period: str, statement: str, frames: dict) -> str:
    """一格(期別 × 報表)→ OK / NODATA / BADPERIOD。"""
    qa, aa = YF_ATTRS.get(statement, (None, None))
    m = re.fullmatch(r"(\d{4})(?:Q([1-4])_(SINGLE|CUM)|_FY)", str(period))
    if not m or qa is None:
        return "BADPERIOD"
    y = int(m.group(1))
    if m.group(2) is None:
        return "OK" if any(d[:4] == str(y) for d in (frames.get(aa) or [])) else "NODATA"
    q, kind, have = int(m.group(2)), m.group(3), _quarters(frames.get(qa))
    need = [(y, q)] if kind == "SINGLE" or statement == "BS" else [(y, k) for k in range(1, q + 1)]
    return "OK" if all(x in have for x in need) else "NODATA"


def fetch_financials_lane(lane: dict, http=None, tk_fn=None) -> dict:
    """財報車道(取代 v0101):mops_targets → yfinance(官方清單代號)逐格 OK / NODATA;yf_targets 照 v0101。"""
    results = []
    targets = lane.get("mops_targets", [])
    symmap, sym_state = yf_symbols() if targets else ({}, "UNUSED")
    for t in targets:
        code = str(t.get("ticker") or "").strip()
        periods, sts = list(t.get("periods") or []), list(t.get("statements") or ["BS", "IS", "CF"])
        sym = symmap.get(code)
        if not sym:
            why = f"官方清單沒有 {code}" if symmap else f"官方清單 {sym_state}(黃):Yahoo 代號無從決定,不自己拼後綴"
            results.append({"ticker": code, "src": "YF", "state": "NODATA", "periods": {p: {s: "NODATA" for s in sts} for p in periods},
                            "symbol_list": sym_state, "lamp": "YELLOW" if not symmap else "GREEN", "note": why})
            continue
        try:
            frames = yf_frames(sym)
        except Exception as exc:  # noqa: BLE001 - 一檔抓不到照實 FAIL,不擋其他檔
            results.append({"ticker": code, "yf": sym, "src": "YF", "state": "FAIL", "note": f"{type(exc).__name__}: {str(exc)[:100]}"})
            continue
        grid = {p: {s: cell(p, s, frames) for s in sts} for p in periods}
        n_ok = sum(v == "OK" for g in grid.values() for v in g.values())
        n_all = sum(len(g) for g in grid.values())
        results.append({"ticker": code, "yf": sym, "src": "YF", "state": "OK" if n_ok == n_all and n_all else ("PARTIAL" if n_ok else "NODATA"),
                        "periods": grid, "frames": [k for k, v in frames.items() if v], "symbol_list": sym_state,
                        "note": f"{NOTE_MOPS_OFF} · {n_ok}/{n_all} 格有資料,其餘 NODATA"})
    if lane.get("yf_targets"):
        results += _FETCH_FIN_V0101({"yf_targets": lane["yf_targets"]}, http=http, tk_fn=tk_fn)["results"]
    return {"results": results}


_FETCH_FIN_V0101 = V101.fetch_financials_lane


def _install():
    V101.fetch_financials_lane = fetch_financials_lane


def _uninstall():
    V101.fetch_financials_lane = _FETCH_FIN_V0101


_install()


def _fake_yfinance():
    m = types.ModuleType("yfinance")

    class Ticker:                                            # 自測替身:任何表都是空的(零網路)
        def __init__(self, sym, *a, **k):
            self.sym = sym

        def __getattr__(self, name):
            return None
    m.Ticker = Ticker
    return m


def own_checks() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    global LIST_PATH_OVERRIDE, _YF_FRAMES
    chk("① 加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 換在 v0101 模組全域(run() 走這支)", V101.fetch_financials_lane is fetch_financials_lane)
    asked, http_calls = [], []

    def frames(sym):
        asked.append(sym)
        q = ["2025-03-31", "2025-06-30", "2025-09-30"]
        return {"quarterly_balance_sheet": q, "balance_sheet": ["2024-12-31", "2023-12-31"], "quarterly_financials": q,
                "financials": ["2024-12-31"], "quarterly_cashflow": q[1:], "cashflow": ["2024-12-31"]}
    keep = (LIST_PATH_OVERRIDE, _YF_FRAMES, V101.OUT, sys.modules.get("yfinance"))
    try:
        with tempfile.TemporaryDirectory(prefix="vdf_eng050_v0103_") as td:
            t = Path(td)
            lst = t / "tw_stock_list_latest.csv"
            lst.write_text("﻿date,ticker,yf_ticker,market\n2026-12-03,2330,2330.TW,TWSE\n2026-12-03,3324,3324.TWO,TPEX\n", encoding="utf-8")
            LIST_PATH_OVERRIDE, _YF_FRAMES = str(lst), frames
            tg = {"ticker": "3324", "periods": ["2025Q2_CUM", "2025Q3_SINGLE", "2024_FY", "2021_FY"], "statements": ["BS", "IS", "CF"],
                  "endpoint": "https://" + "mo" + "ps.twse.com.tw/mops/web/ajax_t164sb0{3,4,5}"}
            r = fetch_financials_lane({"mops_targets": [tg, {"ticker": "9999", "periods": ["2024_FY"]}]})["results"]
            g = r[0]["periods"]
            chk("③ Yahoo 代號取官方清單(3324 → 3324.TWO;冊上 MOPS 端點不讀不打)", asked == ["3324.TWO"] and r[0]["yf"] == "3324.TWO", (asked, r[0]))
            chk("④ 逐格判:FY 有欄 = OK · Q3 單季 OK · Q2 累計現流缺 Q1 = NODATA · 資產負債看第 2 季 = OK · 2021 年 = NODATA",
                g["2024_FY"] == {"BS": "OK", "IS": "OK", "CF": "OK"} and g["2025Q3_SINGLE"] == {"BS": "OK", "IS": "OK", "CF": "OK"}
                and g["2025Q2_CUM"] == {"BS": "OK", "IS": "OK", "CF": "NODATA"} and set(g["2021_FY"].values()) == {"NODATA"}
                and r[0]["state"] == "PARTIAL", g)
            chk("⑤ 清單沒有的 9999 = NODATA(不自己拼後綴、不算紅)", r[1]["state"] == "NODATA" and r[1]["lamp"] == "GREEN" and "9999" not in "".join(asked), r[1])
            LIST_PATH_OVERRIDE = str(t / "absent.csv")
            r2 = fetch_financials_lane({"mops_targets": [tg]})["results"][0] if symbol_list_path() is None else None
            chk("⑥ 清單不在 = 黃 + NODATA(不崩、不打)", r2 is None or (r2["state"] == "NODATA" and r2["lamp"] == "YELLOW" and len(asked) == 1), r2)
            LIST_PATH_OVERRIDE = str(lst)
            V101.OUT = t / "orders"
            sys.modules["yfinance"] = _fake_yfinance()

            def fake_http(url):
                http_calls.append(url)
                if "STOCK_DAY_ALL" in url or "tpex" in url or "highlight" in url:
                    return [{"Code": "2330", "Name": "台積電", "ClosingPrice": "1000"}]
                return {"data": [["r"]], "date": "ok"}

            def fake_yf(ts):
                return {"rows": [{"date": "2026-08-22", "ticker": ts[0], "open": 1, "high": 1, "low": 1, "close": 1, "adj_close": 1, "volume": 1}],
                        "ok": ts[:1], "fail": ts[1:]}
            book = V101.get_order("002")
            if book is None or "financials" not in book.get("lanes", {}):
                chk("⑦ 擷取單 002 端到端(冊上沒有 002 財報車道 → 略過,照實記黃)", False, "002 不在冊")
            else:
                rc = V101.run("002", False, env={"VIA_NET_CONSENT": "YES"}, http=fake_http, yf_fn=fake_yf)
                runs = sorted((t / "orders").glob("ORDER_002_*/run.json"))
                d = json.loads(runs[-1].read_text(encoding="utf-8")) if runs else {}
                fin = (d.get("financials") or {}).get("results") or []
                mops_like = [u for u in http_calls if re.search(r"(^|//|\.)mo" + r"ps[a-z0-9-]*\.twse\.com\.tw", u)]
                chk("⑦ 擷取單 002 端到端(暫存夾):財報車道台股標的走 yfinance、沒有 VERIFY_PENDING;整輪 MOPS 主機請求 0",
                    rc == 0 and fin and not [x for x in fin if x.get("state") == "VERIFY_PENDING"]
                    and [x["yf"] for x in fin if x.get("yf") and x.get("src") == "YF" and "periods" in x] and not mops_like,
                    (rc, [(x.get("ticker"), x.get("yf"), x.get("state")) for x in fin], mops_like))
    finally:
        LIST_PATH_OVERRIDE, _YF_FRAMES, V101.OUT = keep[0], keep[1], keep[2]
        if keep[3] is None:
            sys.modules.pop("yfinance", None)
        else:
            sys.modules["yfinance"] = keep[3]
    src = Path(__file__).read_text(encoding="utf-8")
    imports = re.findall(r"^\s*(?:import|from)\s+([A-Za-z_][\w.]*)", src, re.M)
    chk("⑧ 檔面:雙橋在 · 不匯入他系統程式 · 零 TA-Lib · 不設同意閘 · 不含本機路徑",
        "[VIA:ACCEL-BRIDGE:v0100]" in src and "def _via_net" in src
        and not [x for x in imports if x.startswith(("CGC_", "VRN_", "VRN2_", "VCGC"))]
        and not re.search(r"^\s*(import|from)\s+(talib|requests|cv2|finmind)", src, re.M)
        and not re.search(r"\[[\"']VIA_(NET|SCRAPE)_" + r"CONSENT[\"']\]\s*=(?!=)", src) and ("C:" + "\\Users") not in src)
    good = all(ok)
    print("  [計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


def selftest() -> int:
    rc = own_checks()
    _uninstall()
    keep_out, keep_yf = V101.OUT, sys.modules.get("yfinance")
    try:
        with tempfile.TemporaryDirectory(prefix="vdf_eng050_prior_") as td:
            V101.OUT = Path(td)                               # 前版自測的存證也落暫存夾(不寫倉內)
            sys.modules["yfinance"] = _fake_yfinance()        # 前版財報車道會建 yf.Ticker:換成空替身 = 零網路
            rc0 = PRIOR.selftest()
    finally:
        V101.OUT = keep_out
        if keep_yf is None:
            sys.modules.pop("yfinance", None)
        else:
            sys.modules["yfinance"] = keep_yf
        _install()
    print("  [%s] 前版 v0102(含 v0101 十檢)自測照過(本版換裝卸下 · 存證落暫存夾 · yfinance 空替身)· 跑完裝回" % ("OK" if rc0 == 0 else "FAIL"), flush=True)
    return rc or rc0 or (0 if V101.fetch_financials_lane is fetch_financials_lane else 1)


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        print("=== %s · 薄尾自測(財報車道不走 MOPS;沙盒零網路)===" % TAG, flush=True)
        return selftest()
    return PRIOR.main()


if __name__ == "__main__":
    sys.exit(main())
