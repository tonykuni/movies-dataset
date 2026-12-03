#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL195_FetchMatrix v0101 — thin tail (v0100 untouched): read the newest fetch-matrix book; Yahoo symbols from the official list.

VDF-REQ077 / VCGC-REQ329 (operator 2026-12-03, "Resolve from official list"):
  v0100 pins VIA_VDF_FetchMatrix_v0100.json, which says 3324 = TWSE / 3324.TW; Yahoo has no 3324.TW (it is TPEx, 3324.TWO).
  This version
  (a) reads the newest VIA_VDF_FetchMatrix_v####.json by glob (no pinned name);
  (b) for a Taiwan code handed to Yahoo, takes yf_ticker / market from VDF's verified official list
      (VDF_MDL009 output 0-1-TWStockList/tw_stock_list_latest.csv under the VDF fetch home); code not in the list
      (ETFs such as 0050) keeps the book value; list absent / its verify report RED -> book value + honest YELLOW, never a crash.
  The resolver (official_list · resolve_yf · newest_book) is the one copy VCGC uses; CGC_MDL237 v0125 loads it from here.
VCGC only READS VDF books and VDF output; nothing is written outside the self-test temp folder.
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
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIA = HERE.parent.parent
VDF = VIA / "functional modules" / "VDF"
_STEM = "CGC_MDL195_FetchMatrix"
BOOK_STEM = "VIA_VDF_FetchMatrix"
TAG = f"{_STEM} v{Path(__file__).stem.rsplit('_v', 1)[-1]}"
LIST_DIR, LIST_FILE, LIST_REPORT = "0-1-TWStockList", "tw_stock_list_latest.csv", "verify_report.json"
HOME_ENV, HOME_DEFAULT = "VIA_VDF_FETCH_HOME", "VIA_Reports/vdf_fetch/dict"      # = VDF_FetchSystem_SSOT home_env / home_default
TW_CODE_RX = re.compile(r"^[0-9]{4}$")
TW_YF_RX = re.compile(r"^([0-9]{4})\.(TW|TWO)$")
MARKET_SUFFIX = {"TWSE": "TW", "TPEX": "TWO"}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
PINNED_V0100 = PRIOR.BOOK.name


def __getattr__(name: str):  # TAILAPI: names this tail does not override come from the prior version
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# ---------------------------------------------------------------- shared resolver (VCGC's one copy)
def newest_book(folder: Path, stem: str, suffix: str = ".json") -> Path | None:
    """Newest <stem>_v####<suffix> in folder (exactly four digits; _sha / candidate names never match)."""
    rx = re.compile(r"^" + re.escape(stem) + r"_v(\d{4})" + re.escape(suffix) + r"$")
    hits = [p for p in Path(folder).glob(stem + "_v*" + suffix) if rx.match(p.name)]
    return max(hits, key=lambda p: int(rx.match(p.name).group(1))) if hits else None


def fetch_home(via: Path = VIA) -> Path:
    """VDF fetch home: env VIA_VDF_FETCH_HOME, else VDF_FetchSystem_SSOT tail home_default (read-only), else the documented default."""
    env = os.environ.get(HOME_ENV)
    if env:
        return Path(env)
    rel = HOME_DEFAULT
    book = newest_book(Path(via) / "functional modules" / "VDF", "VDF_FetchSystem_SSOT")
    if book is not None:
        try:
            rel = json.loads(book.read_text(encoding="utf-8-sig")).get("home_default") or rel
        except (OSError, ValueError):
            pass
    p = Path(rel)
    return p if p.is_absolute() else Path(via) / p


def official_list(home: Path | None = None) -> dict:
    """VDF's verified official TW list -> {state, path, codes{code: {yf, market}}, n, why}. state OK / ABSENT / RED / EMPTY."""
    folder = Path(home if home is not None else fetch_home()) / LIST_DIR
    path = folder / LIST_FILE
    res = {"state": "ABSENT", "path": str(path), "codes": {}, "n": 0, "why": ""}
    if not path.is_file():
        res["why"] = "official list not on this machine (container / CI / list not fetched yet)"
        return res
    rep = folder / LIST_REPORT
    try:
        lamp = json.loads(rep.read_text(encoding="utf-8-sig")).get("lamp") if rep.is_file() else None
    except (OSError, ValueError):
        lamp = "UNREADABLE"
    if lamp in ("RED", "UNREADABLE"):
        res.update(state="RED", why=f"verify_report lamp {lamp}: list not trusted")
        return res
    codes, bad = {}, 0
    try:
        with path.open(encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                code = str(r.get("ticker") or "").strip()
                yf = str(r.get("yf_ticker") or "").strip()
                mk = str(r.get("market") or "").strip().upper()
                m = TW_YF_RX.match(yf)
                if TW_CODE_RX.match(code) and m and m.group(1) == code and MARKET_SUFFIX.get(mk) == m.group(2):
                    codes[code] = {"yf": yf, "market": mk}
                else:
                    bad += 1
    except (OSError, csv.Error, UnicodeDecodeError) as exc:
        res.update(state="RED", why=f"list unreadable: {exc}")
        return res
    res.update(codes=codes, n=len(codes), skipped=bad, report_lamp=lamp or "NONE")
    res.update(state="OK" if codes else "EMPTY", why="" if codes else "list has no usable row")
    return res


def resolve_yf(code, book_yf, book_market, lk: dict) -> dict:
    """Yahoo symbol for one code. Official list wins for a listed Taiwan code; otherwise the book value."""
    c = str(code or "").strip()
    if not TW_CODE_RX.match(c):
        m = TW_YF_RX.match(str(book_yf or ""))
        c = m.group(1) if m else c
    out = {"code": c, "yf": book_yf, "market": book_market, "source": "book", "lamp": "GREEN"}
    if not TW_CODE_RX.match(c):
        out["source"] = "book:not_tw"
        return out
    if lk.get("state") != "OK":
        out.update(source="book:list_" + str(lk.get("state", "ABSENT")).lower(), lamp="YELLOW")
        return out
    hit = lk["codes"].get(c)
    if hit is None:
        out["source"] = "book:not_listed"
        return out
    out.update(yf=hit["yf"], market=hit["market"], source="official")
    if hit["yf"] != book_yf or (book_market in MARKET_SUFFIX and hit["market"] != book_market):
        out["book_was"] = {"yf": book_yf, "market": book_market}
    return out


def worst(lamps) -> str:
    lamps = list(lamps)
    return "RED" if "RED" in lamps else "YELLOW" if "YELLOW" in lamps else "GREEN"


# ---------------------------------------------------------------- the door
def check(book: Path | None = None, home: Path | None = None) -> dict:
    keep = PRIOR.BOOK
    PRIOR.BOOK = Path(book) if book is not None else (newest_book(HERE, BOOK_STEM) or keep)
    try:
        card = PRIOR.check()
        data = json.loads(PRIOR.BOOK.read_text(encoding="utf-8"))
        used = PRIOR.BOOK.name
    finally:
        if book is not None:
            PRIOR.BOOK = keep
    lk = official_list(home)
    tests = []
    for row in data["tests"]:
        r = resolve_yf(row["id"], row.get("yfinance"), row.get("market"), lk)
        tests.append({"id": row["id"], "market": r["market"], "class_id": row["class_id"], "yfinance": r["yf"],
                      "yf_source": r["source"], **({"book_was": r["book_was"]} if "book_was" in r else {})})
    card.update(door=Path(__file__).stem, book=used, pinned_before=PINNED_V0100, tests=tests,
                official_list={k: lk.get(k) for k in ("state", "n", "why")}, yf_lamp=worst(r["lamp"] for r in
                                                                                     (resolve_yf(t["id"], t["yfinance"], t["market"], lk) for t in tests)))
    return card


PRIOR.BOOK = newest_book(HERE, BOOK_STEM) or PRIOR.BOOK        # rebinding in the defining module: v0100 check() reads its global BOOK


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        return selftest()
    if os.environ.get("VIA_FROM_VCGC") != "YES":
        print(json.dumps({"via": "vcgc", "state": "DENY"}, ensure_ascii=False))
        return 2
    card = check()
    print(json.dumps(card, ensure_ascii=False, indent=1))
    return 0 if len(card["ids"]) == len(set(card["ids"])) else 2


# ---------------------------------------------------------------- self-test (temp folder only, zero network)
def _fixture(td: Path) -> tuple:
    reg, home = td / "registry", td / "home"
    reg.mkdir()
    (home / LIST_DIR).mkdir(parents=True)
    book = {"default_since": "2023-01-01", "store": {"read": "r", "write": "w"}, "knobs": {}, "do_not": [],
                    "classes": [{"id": "VDF-TW-EQ", "since": None, "forms": ["quarter"]}, {"id": "VDF-TW-FIN", "since": None,
                                                                                         "symbol_since": True, "forms": ["quarter"]}]}
    book["tests"] = [{"id": "3324", "class_id": "VDF-TW-EQ", "market": "TWSE", "yfinance": "3324.TW"},
                     {"id": "1597", "class_id": "VDF-TW-EQ", "market": "TPEX", "yfinance": "1597.TWO"},
                     {"id": "0050", "class_id": "VDF-TW-EQ", "market": "TWSE", "yfinance": "0050.TW"},
                     {"id": "NVDA", "class_id": "VDF-GL-EQ", "market": "US", "yfinance": "NVDA"}]
    (reg / f"{BOOK_STEM}_v0100.json").write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")
    book2 = json.loads(json.dumps(book))
    book2["default_since"] = "2024-01-01"
    (reg / f"{BOOK_STEM}_v0101.json").write_text(json.dumps(book2, ensure_ascii=False), encoding="utf-8")
    (reg / f"{BOOK_STEM}_v0102_sha1234.json").write_text("{}", encoding="utf-8")          # decoy: never picked
    with (home / LIST_DIR / LIST_FILE).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["date", "ticker", "yf_ticker", "market"])
        w.writerows([["2026-12-03", "3324", "3324.TWO", "TPEX"], ["2026-12-03", "1597", "1597.TW", "TWSE"],
                     ["2026-12-03", "2330", "2330.TW", "TWSE"], ["2026-12-03", "9999", "9999.TW", "TPEX"]])
    (home / LIST_DIR / LIST_REPORT).write_text(json.dumps({"lamp": "GREEN"}), encoding="utf-8")
    return reg, home


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:240]) if note else ''}", flush=True)

    print(f"=== {TAG} · self-test (temp folder only · zero network) ===")
    with tempfile.TemporaryDirectory(prefix="cgc195_v0101_") as td:
        reg, home = _fixture(Path(td))
        nb = newest_book(reg, BOOK_STEM)
        chk("① newest-version glob: v0101 picked over v0100; _sha decoy ignored", nb is not None and nb.name == f"{BOOK_STEM}_v0101.json", nb)
        lk = official_list(home)
        chk("② official list read: 3 consistent rows, the suffix/market mismatch row (9999) skipped",
            lk["state"] == "OK" and lk["n"] == 3 and lk["skipped"] == 1 and "9999" not in lk["codes"], {k: lk[k] for k in ("state", "n")})
        card = check(nb, home)
        t = {x["id"]: x for x in card["tests"]}
        chk("③ .TW -> .TWO: book 3324 TWSE/3324.TW resolves to TPEX/3324.TWO from the official list",
            t["3324"]["yfinance"] == "3324.TWO" and t["3324"]["market"] == "TPEX" and t["3324"]["yf_source"] == "official"
            and t["3324"]["book_was"]["yf"] == "3324.TW", t["3324"])
        chk("④ .TWO -> .TW: book 1597 TPEX/1597.TWO resolves to TWSE/1597.TW",
            t["1597"]["yfinance"] == "1597.TW" and t["1597"]["market"] == "TWSE", t["1597"])
        chk("⑤ not in list keeps book value (0050 ETF) · non-TW untouched (NVDA) · lamp GREEN · book = newest",
            t["0050"]["yfinance"] == "0050.TW" and t["0050"]["yf_source"] == "book:not_listed" and t["NVDA"]["yfinance"] == "NVDA"
            and t["NVDA"]["yf_source"] == "book:not_tw" and card["yf_lamp"] == "GREEN" and card["book"] == nb.name
            and card["default_since"] == "2024-01-01", card["yf_lamp"])
        empty = Path(td) / "nohome"
        card2 = check(nb, empty)
        t2 = {x["id"]: x for x in card2["tests"]}
        chk("⑥ list absent: book value kept (3324.TW), honest YELLOW, no crash",
            card2["official_list"]["state"] == "ABSENT" and t2["3324"]["yfinance"] == "3324.TW"
            and t2["3324"]["yf_source"] == "book:list_absent" and card2["yf_lamp"] == "YELLOW", card2["official_list"])
        (home / LIST_DIR / LIST_REPORT).write_text(json.dumps({"lamp": "RED"}), encoding="utf-8")
        chk("⑦ list whose verify report is RED is not trusted -> book value + YELLOW",
            official_list(home)["state"] == "RED" and resolve_yf("3324", "3324.TW", "TWSE", official_list(home))["lamp"] == "YELLOW")
        chk("⑧ check(book=...) restores the module binding afterwards", PRIOR.BOOK != nb)
    chk("⑨ live binding: v0100 module global BOOK points at the newest VIA_VDF_FetchMatrix_v#### in this tree (not the pin)",
        PRIOR.BOOK == (newest_book(HERE, BOOK_STEM) or PRIOR.BOOK) and PRIOR.BOOK.name.startswith(BOOK_STEM + "_v"), PRIOR.BOOK.name)
    me = sys.modules[__name__]
    miss = [n for n in dir(PRIOR) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑩ TAILAPI: every public name of v0100 reachable from this tail", not miss, miss[:5])
    chk("⑪ accelerator loaded at run time (VIA_ACCEL is not None)", VIA_ACCEL is not None)
    good = all(ok)
    print(f"[{'PASS' if good else 'FAIL'}] {TAG} selftest · {sum(ok)}/{len(ok)}")
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
