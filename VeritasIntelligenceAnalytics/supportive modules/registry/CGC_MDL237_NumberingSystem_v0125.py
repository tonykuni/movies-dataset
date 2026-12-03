#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL237_NumberingSystem v0125 — thin tail (v0100–v0124 untouched): FM instrument rows read the newest VDF books;
Taiwan Yahoo symbols come from VDF's verified official list.

VCGC-REQ329 / VDF-REQ077 (operator 2026-12-03, "Resolve from official list"):
  v0100 instrument_items() pins VDF_TW_Focus_Universe_v0100.json and VDF_Fetch_Orders_v0100.json, both of which carry
  wrong Yahoo suffixes (22 codes in the focus universe, 3324 in the orders book). A corrected book version never reached
  the FM numbering rows.
This version swaps only instrument_items (rebound in the defining module, v0100 = BASE, whose collect() calls it by global name):
  (a) the focus universe and the orders book are the newest VDF_TW_Focus_Universe_v#### / VDF_Fetch_Orders_v#### (glob);
  (b) every Taiwan code handed to the yfinance column takes yf_ticker / market from the official list when listed, else the
      book value; list absent (container / CI) -> book value and an honest YELLOW note, never a crash.
  The resolver is CGC_MDL195_FetchMatrix (tail by glob, v0101+: official_list · resolve_yf · newest_book) — one copy in VCGC.
  If that tail cannot be loaded, the book value is kept and the note says so (YELLOW).
Everything else (assign · realign · audit · main verbs) is v0124. VCGC only reads VDF books; nothing written outside the self-test temp folder.
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
try:
    import os as _sa_os
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_hit = None
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.append(_sa_Path(_sa_os.environ["VIA_REPO"]).resolve())
    for _sa_r in _sa_roots:
        for _sa_q in (_sa_r, *_sa_r.parents):
            for _sa_c in (_sa_q / "supportive modules", _sa_q / "VeritasIntelligenceAnalytics" / "supportive modules"):
                if (_sa_c / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit:
                break
        if _sa_hit:
            break
    if _sa_hit and str(_sa_hit) not in _sa_sys.path:
        _sa_sys.path.insert(0, str(_sa_hit))
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測會把它記成黃)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import csv
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIA = HERE.parents[1]
_STEM = "CGC_MDL237_NumberingSystem"
ENGINE = _STEM + "_v0125"
RESOLVER_STEM = "CGC_MDL195_FetchMatrix"
FOCUS_STEM, ORDERS_STEM = "VDF_TW_Focus_Universe", "VDF_Fetch_Orders"


def _vnum_v0125(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


def _load_v0125(path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum_v0125(p) < _vnum_v0125(__file__)), key=_vnum_v0125)
PRIOR = _load_v0125(PRIOR_PATH, _STEM + "_prior_for_" + ENGINE)        # v0124
BASE = PRIOR.BASE                                                     # v0100: collect() calls instrument_items() by global name
BASE.ENGINE = ENGINE
_PRIOR_INSTRUMENT_ITEMS = BASE.instrument_items


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def resolver():
    """CGC_MDL195_FetchMatrix tail (v0101+) = VCGC's one resolver copy. Absent / broken -> None (caller keeps the book value, YELLOW)."""
    hits = [p for p in HERE.glob(RESOLVER_STEM + "_v*.py") if _vnum_v0125(p) >= 101]
    if not hits:
        return None
    try:
        mod = _load_v0125(max(hits, key=_vnum_v0125), RESOLVER_STEM + "_for_" + ENGINE)
        return mod if all(callable(getattr(mod, n, None)) for n in ("official_list", "resolve_yf", "newest_book")) else None
    except Exception:  # noqa: BLE001 — another module failing to load must not stop numbering
        return None


_RES = resolver()


def _newest(folder: Path, stem: str):
    if _RES is not None:
        return _RES.newest_book(folder, stem)
    rx = re.compile(r"^" + re.escape(stem) + r"_v(\d{4})\.json$")
    hits = [p for p in Path(folder).glob(stem + "_v*.json") if rx.match(p.name)]
    return max(hits, key=lambda p: int(rx.match(p.name).group(1))) if hits else None


def _resolve(code, book_yf, book_market, lk) -> dict:
    if _RES is None:
        return {"code": code, "yf": book_yf, "market": book_market, "source": "book:resolver_absent", "lamp": "YELLOW"}
    return _RES.resolve_yf(code, book_yf, book_market, lk)


def instrument_items(home=None) -> tuple:
    """v0100 instrument_items with the two pinned books replaced by their newest versions and TW Yahoo symbols from the official list."""
    B = BASE
    inst, syn, notes = {}, [], []
    lk = _RES.official_list(home) if _RES is not None else {"state": "RESOLVER_ABSENT", "codes": {}, "n": 0}
    stats = {}

    def put(key, src, api, upd, cat, **cols):
        row = inst.setdefault(key, {"cols": {c: None for c in B.INS_COLS}, "sources": [], "names": set(), "cat": cat,
                                    "api": api, "updated": upd, "lamp": "GREEN", "note": ""})
        for c, v in cols.items():
            if v in (None, ""):
                continue
            if c == "name":
                row["names"].add(str(v))
            if row["cols"].get(c) in (None, ""):
                row["cols"][c] = v
            elif c in ("yfinance", "exchange") and str(row["cols"][c]) != str(v):
                row["lamp"], row["note"] = "RED", f"{c} 兩源不一:{row['cols'][c]} / {v}"
        row["sources"].append(src)
        if upd and upd > str(row["updated"]):
            row["updated"] = upd

    def tw(code, yf, mk):
        r = _resolve(code, yf, mk, lk)
        stats[r["source"]] = stats.get(r["source"], 0) + 1
        return r
    eng = B._eng087()
    for fn, cat_of in (("load_stock_list", None), ("load_active_etfs", "主動式台股ETF")):
        res = getattr(eng, fn)() if eng is not None and hasattr(eng, fn) else {"state": "ABSENT", "why": "VDF_ENG087 尾版不在"}
        notes.append(f"{fn}: {res.get('state')} · {res.get('why') or ''}"[:160])
        for r in res.get("rows") or []:
            code = str(r.get("code") or r.get("ticker"))
            mk = r.get("market") or ("TWSE" if code.endswith("A") else None)
            put(code, "VDF_ENG087." + fn, B.TW_API.get("ETF" if cat_of else mk, "—"), str(res.get("as_of") or res.get("ts") or res.get("db") or "—"), cat_of or
                ("台股上市股票" if mk == "TWSE" else "台股上櫃股票"), ticker=code, yfinance=r.get("yf_ticker") or
                (code + (".TWO" if mk == "TPEX" else ".TW")), name=r.get("name"), exchange=mk, currency="TWD",
                unit="TWD/股" if not cat_of else "TWD/單位", instrument="Active ETF" if cat_of else "Stock",
                bloomberg=(code + " TT") if mk == "TWSE" or cat_of else None)
    fu = _newest(B.FM / "VDF", FOCUS_STEM)
    for m in (B._json(fu) or {}).get("members") or []:
        r = tw(str(m.get("ticker")), m.get("yfinance"), m.get("market"))
        put(str(m.get("ticker")), B._rel(fu), B.TW_API.get(r["market"], "—"), B.updated(B._rel(fu)),
            "台股上市股票" if r["market"] == "TWSE" else "台股上櫃股票", ticker=m.get("ticker"), yfinance=r["yf"],
            bloomberg=m.get("bloomberg"), name=m.get("name"), exchange=r["market"], instrument="Stock", currency="TWD",
            unit="TWD/股")
    ae = B.VIA / "supportive modules" / "VIA_FlowSystem" / "FlowSystem_v2" / "config" / "TW_Active_ETF_Registry_v0100.json"
    for e in (B._json(ae) or {}).get("etfs") or []:
        t = str(e.get("ticker"))
        put(t, B._rel(ae), B.TW_API["ETF"], B.updated(B._rel(ae)), "主動式台股ETF", ticker=t, yfinance=t + ".TW", bloomberg=t + " TT",
            name=e.get("name"), exchange="TWSE", instrument="Active ETF", currency="TWD", unit="TWD/單位")
        if e.get("matrix_name") and e.get("matrix_name") != e.get("name"):
            inst[t]["lamp"] = "AMBER" if inst[t]["lamp"] == "GREEN" else inst[t]["lamp"]
            inst[t]["note"] = f"名稱兩源不一(候 TWSE 實連驗證):{e.get('name')} / {e.get('matrix_name')}"
    un = B.VIA / "supportive modules" / "VIA_FlowSystem" / "FlowSystem_v2" / "config" / "universe.json"
    for e in (B._json(un) or {}).get("etfs") or []:
        t = str(e.get("ticker"))
        put(t, B._rel(un), "yfinance Ticker(" + t + ")", B.updated(B._rel(un)), "美股ETF/" + str(e.get("asset_class") or ""),
            ticker=t, yfinance=t, bloomberg=t + " US", name=e.get("name"), exchange=e.get("exchange"), instrument="ETF",
            currency=e.get("currency") or "USD", unit=(e.get("currency") or "USD") + "/股")
    fo = _newest(B.FM / "VDF", ORDERS_STEM)
    for order in (B._json(fo) or {}).get("orders") or []:
        for t in (((order.get("lanes") or {}).get("yfinance") or {}).get("targets") or []):
            yf = str(t.get("yf"))
            if re.match(r"^[0-9]{4}\.TWO?$", yf):
                yf = str(tw(yf[:4], yf, None)["yf"])
            kind = ("期貨商品" if yf.endswith("=F") else "匯率" if yf.endswith("=X") else "指數" if yf.startswith("^") or
                    yf.endswith(".NYB") else "股票/ETF")
            if kind == "股票/ETF" and "ETF" in str(t.get("zh") or ""):
                kind = "ETF"
            region = B.region_of("FM", {"key": yf, "cols": {"yfinance": yf}})
            cur = B.FX_QUOTE.get(yf) or B.CCY.get(region)
            put(yf, B._rel(fo), "yfinance Ticker(" + yf + ")", B.updated(B._rel(fo)), kind, ticker=yf, yfinance=yf,
                name=t.get("zh"), instrument={"期貨商品": "Commodity Future", "匯率": "FX", "指數": "Index", "ETF": "ETF"}.get(kind, "Equity"),
                currency=cur, unit=B.UNIT_OF.get(yf) or B.FX_UNIT.get(yf) or ("點" if kind == "指數" else f"{cur}/單位" if kind == "ETF"
                                                                              else f"{cur}/股" if kind == "股票/ETF" and cur else None))
    yellow = any(k.startswith(("book:list_", "book:resolver")) for k in stats)
    notes.append((f"yf_official_list: {lk.get('state')} · {lk.get('n', 0)} 檔 · " + " · ".join(f"{k} {v}" for k, v in sorted(stats.items()))
                  + (" · YELLOW(書上值,未經官方清單核)" if yellow else "") + f" · books {getattr(fu, 'name', None)} / {getattr(fo, 'name', None)}")[:240])
    out = []
    for key, r in sorted(inst.items()):
        names = sorted(r["names"])
        if len(names) > 1:
            syn.append(("ins|" + key, [key] + names + [r["cols"].get("yfinance"), r["cols"].get("bloomberg")], "商品名稱多源",
                        ", ".join(sorted(set(r["sources"])))[:120], "GREEN" if r["lamp"] == "GREEN" else "AMBER"))
        elif r["cols"].get("yfinance") and r["cols"]["yfinance"] != key:
            syn.append(("ins|" + key, [key, r["cols"].get("yfinance"), r["cols"].get("bloomberg")] + names, "商品代號對照",
                        r["sources"][0], "GREEN"))
        nulls = [c for c in B.INS_COLS if r["cols"].get(c) in (None, "")]
        out.append(B.item("FM", key, r["cols"].get("name") or key, r["cat"], ", ".join(sorted(set(r["sources"])))[:160],
                          r["api"], r["updated"], "VDF", "—", r["lamp"], r["note"] or (("空欄 " + "/".join(nulls)) if nulls else ""),
                          **{"cols": r["cols"]}))
    return out, syn, notes


BASE.instrument_items = instrument_items          # rebinding in the defining module (v0100 collect() → this)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a == ["--selftest"]:
        return selftest()
    return PRIOR.main(a)


# ---------------------------------------------------------------- self-test (temp folder only, zero network, no git)
def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:260]) if note else ""), flush=True)

    print(f"[計] {ENGINE} 自測開始(暫存資料 · 不碰真冊 · 零網路 · 不跑 git)", flush=True)
    chk("① resolver loaded from the CGC_MDL195_FetchMatrix tail (v0101+)", _RES is not None, getattr(_RES, "__file__", None))
    keep = {k: getattr(BASE, k) for k in ("FM", "VIA", "_eng087", "updated")}
    with tempfile.TemporaryDirectory(prefix="cgc237_v0125_") as td:
        root = Path(td)
        vdf, home = root / "functional modules" / "VDF", root / "home"
        vdf.mkdir(parents=True)
        (home / "0-1-TWStockList").mkdir(parents=True)
        old = {"members": [{"ticker": "3324", "name": "雙鴻", "market": "TWSE", "yfinance": "3324.TW", "bloomberg": "3324 TT"}]}
        new = {"members": [{"ticker": "3324", "name": "雙鴻", "market": "TWSE", "yfinance": "3324.TW", "bloomberg": "3324 TT"},
                           {"ticker": "1597", "name": "直得", "market": "TPEX", "yfinance": "1597.TWO", "bloomberg": "1597 TT"},
                           {"ticker": "6562", "name": "冊外", "market": "TPEX", "yfinance": "6562.TWO", "bloomberg": "6562 TT"}]}
        (vdf / f"{FOCUS_STEM}_v0100.json").write_text(json.dumps(old, ensure_ascii=False), encoding="utf-8")
        (vdf / f"{FOCUS_STEM}_v0101.json").write_text(json.dumps(new, ensure_ascii=False), encoding="utf-8")
        orders = {"orders": [{"lanes": {"yfinance": {"targets": [{"yf": "3324.TW", "zh": "雙鴻"}, {"yf": "NVDA", "zh": "輝達"}]}}}]}
        (vdf / f"{ORDERS_STEM}_v0100.json").write_text(json.dumps({"orders": []}), encoding="utf-8")
        (vdf / f"{ORDERS_STEM}_v0101.json").write_text(json.dumps(orders, ensure_ascii=False), encoding="utf-8")
        with (home / "0-1-TWStockList" / "tw_stock_list_latest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["date", "ticker", "yf_ticker", "market"])
            w.writerows([["2026-12-03", "3324", "3324.TWO", "TPEX"], ["2026-12-03", "1597", "1597.TW", "TWSE"]])
        try:
            BASE.FM, BASE.VIA, BASE._eng087, BASE.updated = root / "functional modules", root, (lambda: None), (lambda rel: "fixture")
            nb = _newest(vdf, FOCUS_STEM)
            chk("② newest-version glob: focus v0101 / orders v0101 picked, not the v0100 pins",
                nb.name == f"{FOCUS_STEM}_v0101.json" and _newest(vdf, ORDERS_STEM).name == f"{ORDERS_STEM}_v0101.json")
            rows, _syn, notes = instrument_items(home)
            c = {r["key"] if "key" in r else r.get("code"): r for r in rows}
            cols = {k: (v.get("cols") or {}) for k, v in c.items()}
            chk("③ .TW -> .TWO: focus 3324 (book TWSE/3324.TW) → yfinance 3324.TWO · exchange TPEX",
                cols.get("3324", {}).get("yfinance") == "3324.TWO" and cols["3324"].get("exchange") == "TPEX", cols.get("3324"))
            chk("④ .TWO -> .TW: focus 1597 (book TPEX/1597.TWO) → 1597.TW · TWSE",
                cols.get("1597", {}).get("yfinance") == "1597.TW" and cols["1597"].get("exchange") == "TWSE", cols.get("1597"))
            chk("⑤ not in list keeps book value (6562.TWO) · orders target 3324.TW → 3324.TWO · NVDA untouched",
                cols.get("6562", {}).get("yfinance") == "6562.TWO" and "3324.TWO" in c and "3324.TW" not in c and "NVDA" in c, sorted(c))
            chk("⑥ note says GREEN source counts (official 3 · not_listed 1)",
                any("yf_official_list: OK" in n and "official 3" in n and "YELLOW" not in n for n in notes), notes[-1:])
            rows2, _s2, notes2 = instrument_items(root / "no_home")
            cols2 = {r.get("key"): (r.get("cols") or {}) for r in rows2}
            chk("⑦ list absent: book value kept (3324.TW · TWSE) · honest YELLOW note · no crash",
                cols2.get("3324", {}).get("yfinance") == "3324.TW" and any("ABSENT" in n and "YELLOW" in n for n in notes2), notes2[-1:])
        finally:
            for k, v in keep.items():
                setattr(BASE, k, v)
    chk("⑧ v0100 collect() reaches this version: BASE.instrument_items is this tail's · bindings restored",
        BASE.instrument_items is instrument_items and all(getattr(BASE, k) is v for k, v in keep.items()))
    me = sys.modules[__name__]
    miss = [n for n in dir(PRIOR) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑨ TAILAPI: every public name of v0124 reachable from this tail · door reports this tail", not miss and BASE.ENGINE == ENGINE, miss[:5])
    chk("⑩ accelerator loaded at run time (VIA_ACCEL is not None)", VIA_ACCEL is not None)
    good = all(ok)
    print(f"[{'PASS' if good else 'FAIL'}] {ENGINE} selftest · {sum(ok)}/{len(ok)}(前版鏈自測不在這裡重跑;要看請 v0124 --selftest)")
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
