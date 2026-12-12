#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_TemporalSecurity v0100 — 時間格式 + 台股代號(個股 / ETF)的統一控管:驗冊 · 辨識 · 正規化。

操作員 2026-12-12 19:31:貼 VIA_TEMPORAL_REGEX_SCHEMA + TW_SECURITY_SCHEMA,令「VCGC建立系統統一控管」(VCGC-REQ386)。
冊:supportive modules/registry/VCGC_TemporalSecurity_SSOT_v* 尾版(兩份 schema 照原文;AI 的話只在 rulings / notes)。
中央冊:VCGC_SsotUnion 把兩份 schema 的樣式併進 VIA_Central_Synonym_Regex(TEMPORAL_* · SEC_* · SEC_TYPE_*)。
缺口:倉內沒有一支同時照 schema 優先序辨識時間、正規化成 canonical_format、又照 ETF 尾碼分類代號的工具
  (VRN 的日期正規化在 VRN 自己的引擎裡,VCGC 不寫也不代跑);最接近的是 VCGC_SsotUnion(只併冊,不辨識)。
動詞:
  check                 冊自檢:樣式編譯 · 每個範例被自己那條全中 · 優先序不搶 · 正規化對照表全對 ·
                        代號範例三平台都過 · 筆記三平台表的通用正則比 schema 少抓哪些 · 中央冊有沒有收齊
  classify <字串…>      一個字串整段是代號 → 平台 / 交易所 / 個股或 ETF / 尾碼類別;否則照優先序找時間 → canonical
  --roster <檔>         代號冊(每行一碼,或 csv 第一欄)——4 碼 19xx / 20xx 要拿冊對帳(操作員批 472 裁示 A)
  --json · --selftest · --via
年份 vs 股號:YEAR 樣式只看字形,2002 / 2015 / 2023 / 2027 / 2030 這些鋼鐵股號也會中。照中央冊 YEAR_BY_ROSTER:
  冊在且不在冊上 → 年份;在冊上 → 代號;冊不可得 → 不判年份,roster_state=未經庫對帳。帶 年 / A E F P 尾的不算模糊。
零網路 · 不寫任何檔(check / classify 都只讀)。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(graceful;執行時載得到才算) =====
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
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import argparse
import json
import re
import sys
from pathlib import Path

TAG = "VCGC_TemporalSecurity v0100"
HERE = Path(__file__).resolve().parent
BOOK_GLOB = "VCGC_TemporalSecurity_SSOT_v[0-9][0-9][0-9][0-9].json"
CENTRAL_GLOB = "VIA_Central_Synonym_Regex_v[0-9][0-9][0-9][0-9].json"
MONTHS = {m: i for i, ms in enumerate([("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"),
                                       ("may",), ("jun", "june"), ("jul", "july"), ("aug", "august"),
                                       ("sep", "sept", "september"), ("oct", "october"), ("nov", "november"),
                                       ("dec", "december")], 1) for m in ms}
ZH_NUM = {"一": 1, "二": 2, "三": 3, "四": 4}
NOTE_TABLE_KEYS = ("TW", "YF", "BB")


def find_via(start: Path = HERE) -> Path:
    p = start
    while p.parent != p:
        if (p / "supportive modules").is_dir():
            return p
        p = p.parent
    return start


def _ver(p: Path) -> int:
    m = re.search(r"_v(\d{4})\.\w+$", p.name)
    return int(m.group(1)) if m else -1


def tail(base: Path, glob: str) -> Path | None:
    c = [q for q in base.glob(glob) if q.is_file()]
    return max(c, key=_ver) if c else None


def load_book(via: Path) -> tuple[dict, Path]:
    cands = [q for q in (tail(via / "supportive modules" / "registry", BOOK_GLOB),
                         tail(find_via() / "supportive modules" / "registry", BOOK_GLOB)) if q]
    if not cands:
        raise SystemExit(f"[{TAG}] RED · 找不到冊 {BOOK_GLOB}")
    p = max(cands, key=_ver)
    return json.loads(p.read_text(encoding="utf-8")), p


class Engine:
    def __init__(self, book: dict, roster: set | None = None):
        t = book["VIA_TEMPORAL_REGEX_SCHEMA"]
        flags = re.I if "IGNORECASE" in [str(x).upper() for x in t.get("default_flags", [])] else 0
        self.order = list(t["MATCH_PRIORITY_ORDER"])
        self.P = t["PATTERNS"]
        self.rx = {k: re.compile(v["regex"], flags) for k, v in self.P.items()}
        s = book["TW_SECURITY_SCHEMA"]
        self.S = s
        self.tick = {"TW": re.compile(s["TW_TICKER"]["regex"]), "YF": re.compile(s["TW_YF_TICKER"]["regex"]),
                     "BBG": re.compile(s["TW_BBG_TICKER"]["regex"])}
        self.type_rx = {k: re.compile(v["regex"]) for k, v in s["SECURITY_TYPE_RULES"].items()}
        self.suffix = s["ETF_SUFFIX_CLASSIFICATION"]
        self.roster = roster

    # ---------- 代號 ----------
    def ticker(self, text: str) -> dict | None:
        t = text.strip()
        for plat in ("TW", "YF", "BBG"):
            if not self.tick[plat].fullmatch(t):
                continue
            code = t.split(".")[0].split(" ")[0]
            exch = {".TW": "TWSE", ".TWO": "TPEx"}.get(t[len(code):]) if plat == "YF" else None
            kind = next((k for k, r in self.type_rx.items() if r.fullmatch(code)), None)
            out = {"input": text, "kind": "TICKER", "platform": plat, "code": code, "exchange": exch,
                   "security_type": kind, "bbg": f"{code} TT",
                   "yf": f"{code}.TW" if exch == "TWSE" else f"{code}.TWO" if exch == "TPEx" else None}
            if kind == "ETF":
                suf = code[-1] if code[-1].isalpha() else "NONE"
                out.update(suffix=suf, **self.suffix.get(suf, {}))
            if kind == "STOCK" and plat == "TW" and self._yearish(code):
                out["ambiguous_with_year"] = True
                out["roster_state"] = self._roster_state(code)
            return out
        return None

    @staticmethod
    def _yearish(code: str) -> bool:
        return bool(re.fullmatch(r"(?:19|20)\d{2}", code))

    def _roster_state(self, code: str) -> str:
        if self.roster is None:
            return "未經庫對帳"
        return "在代號冊上" if code in self.roster else "不在代號冊上"

    # ---------- 時間 ----------
    def scan(self, text: str) -> list:
        taken, hits = [], []
        for name in self.order:
            for m in self.rx[name].finditer(text):
                a, b = m.span()
                if a == b or any(a < y and x < b for x, y in taken):
                    continue
                taken.append((a, b))
                h = {"span": [a, b], "raw": m.group(0), "rule": name, "category": self.P[name]["category"]}
                h.update(self.normalize(name, m.group(0)))
                hits.append(h)
        return sorted(hits, key=lambda h: h["span"][0])

    def classify(self, text: str) -> dict:
        tk = self.ticker(text)
        if tk and not tk.get("ambiguous_with_year"):
            return tk
        hits = self.scan(text)
        if tk:                                   # 4 碼 19xx / 20xx:冊說了算
            st = tk["roster_state"]
            if st == "不在代號冊上":
                return {"input": text, "kind": "TEMPORAL", "hits": hits, "roster_state": st}
            if st == "在代號冊上":
                return tk
            return {"input": text, "kind": "AMBIGUOUS", "ticker": tk, "hits": hits, "roster_state": st,
                    "why": "4 碼 19xx / 20xx:字形判不了(批 472 裁示 A),冊不可得 → 不判年份"}
        return {"input": text, "kind": "TEMPORAL" if hits else "UNKNOWN", "hits": hits}

    # ---------- 正規化 ----------
    @staticmethod
    def _year(s: str, roc: bool = False) -> int:
        y = int(s)
        if roc:
            return y + 1911
        return 2000 + y if len(s) <= 2 else y

    @staticmethod
    def _qual(raw: str) -> str | None:
        m = re.search(r"\d([AEFP])$", raw.strip(), re.I)
        return m.group(1).upper() if m else None

    def normalize(self, rule: str, raw: str) -> dict:
        try:
            return getattr(self, "_n_" + rule.lower())(raw)
        except Exception as e:  # noqa: BLE001 — 正規化失敗不吞:回報原因
            return {"canonical": None, "error": f"{type(e).__name__}: {e}"}

    def _ymd(self, y: int, m: int, d: int) -> dict:
        return {"canonical": f"{y:04d}-{m:02d}-{d:02d}"}

    def _n_datetime_iso8601(self, raw):
        m = re.match(r"(\d{4})[-/](\d{2})[-/](\d{2})[T\s](\d{2}):(\d{2})(?::(\d{2})(\.\d+)?)?\s*(Z|[+-]\d{2}:?\d{2})?$", raw.strip(), re.I)
        y, mo, d, hh, mm, ss, _, tz = m.groups()
        tzs = ""
        if tz:
            tzs = "+00:00" if tz.upper() == "Z" else f"{tz[:3]}:{tz[-2:]}"
        return {"canonical": f"{y}-{mo}-{d}T{hh}:{mm}:{ss or '00'}{tzs}"}

    def _n_date_iso_delimited(self, raw):
        y, mo, d = re.split(r"[-/.]", raw.strip())
        return self._ymd(int(y), int(mo), int(d))

    def _n_date_compact_digital(self, raw):
        s = raw.strip()
        y = int(s[:4]) if len(s) == 8 else 2000 + int(s[:2])
        return self._ymd(y, int(s[-4:-2]), int(s[-2:]))

    def _n_date_roc_era(self, raw):
        n = re.findall(r"\d+", raw)
        if len(n) == 1:
            s = n[0]
            n = [s[:-4], s[-4:-2], s[-2:]]
        return self._ymd(int(n[0]) + 1911, int(n[1]), int(n[2]))

    def _n_date_zh_western(self, raw):
        n = re.findall(r"\d+", raw)
        return self._ymd(int(n[0]), int(n[1]), int(n[2]))

    def _n_date_english(self, raw):
        mon = next(MONTHS[w.lower()] for w in re.findall(r"[A-Za-z]+", raw) if w.lower() in MONTHS)
        n = re.findall(r"\d+", raw)
        return self._ymd(self._year(n[1]), mon, int(n[0]))

    def _n_year_month_numeric_zh(self, raw):
        s = raw.strip()
        n = re.findall(r"\d+", s)
        if "年" in s:
            roc = "民國" in s or len(n[0]) <= 3
            return {"canonical": f"{self._year(n[0], roc):04d}-{int(n[1]):02d}"}
        if len(n) == 1:
            return {"canonical": f"{n[0][:4]}-{n[0][4:]}"}
        return {"canonical": f"{int(n[0]):04d}-{int(n[1]):02d}"}

    def _n_year_month_english(self, raw):
        mon = next(MONTHS[w.lower()] for w in re.findall(r"[A-Za-z]+", raw) if w.lower() in MONTHS)
        return {"canonical": f"{self._year(re.findall(r'\d+', raw)[-1]):04d}-{mon:02d}"}

    def _period(self, raw: str, letter: str, zh: str) -> dict:
        s = raw.strip()
        q = qual = None
        rest = s
        if letter == "Q":
            m = re.search(r"第\s?([1-4一二三四])\s?季", s)
            if m:
                q = ZH_NUM.get(m.group(1)) or int(m.group(1))
                rest = s[:m.start()]
        else:
            m = re.search(r"([上下])半年", s)
            if m:
                q = 1 if m.group(1) == "上" else 2
                rest = s[:m.start()]
        if q is None:
            m = re.match(r"([1-4])" + letter, s, re.I)       # 券商寫法 1Q25E / 2H2025E 先認(不然 Q2 會被當季別)
            if m:
                q, rest = int(m.group(1)), s[m.end():]
            else:
                m = re.search(letter + r"([1-4])", s, re.I)
                q, rest = int(m.group(1)), s[:m.start()] + " " + s[m.end():]
            qual = self._qual(s)
        ys = re.findall(r"\d+", re.sub(r"(?i)\bFY", " ", rest))[0]
        roc = "民國" in s or ("年" in s and len(ys) == 3) or len(ys) == 3
        out = {"canonical": f"{self._year(ys, roc):04d}-{letter}{q}"}
        if qual:
            out["qualifier"] = qual
        return out

    def _n_quarter_year(self, raw):
        return self._period(raw, "Q", "季")

    def _n_half_year(self, raw):
        return self._period(raw, "H", "半年")

    def _n_fiscal_year(self, raw):
        s = raw.strip()
        pre = s[:2].upper()
        ys = re.findall(r"\d+", s)[0]
        out = {"canonical": f"{pre}-{self._year(ys):04d}"}
        if self._qual(s):
            out["qualifier"] = self._qual(s)
        return out

    def _n_year(self, raw):
        s = raw.strip()
        ys = re.findall(r"\d+", s)[0]
        roc = "民國" in s or len(ys) == 3
        out = {"canonical": f"{self._year(ys, roc):04d}"}
        if self._qual(s):
            out["qualifier"] = self._qual(s)
        if not roc and "年" not in s and not out.get("qualifier"):
            out["ambiguous_with_ticker"] = True             # 4 碼裸數字:可能是股號(批 472),交給 classify 拿冊對帳
        return out

    def _n_time_24h(self, raw):
        m = re.match(r"(\d{2}):(\d{2})(?::(\d{2}))?(\.\d+)?\s*(.*)$", raw.strip())
        out = {"canonical": f"{m.group(1)}:{m.group(2)}:{m.group(3) or '00'}"}
        if m.group(5):
            out["tz"] = m.group(5).upper()
        return out

    def _n_time_12h(self, raw):
        m = re.match(r"(\d{1,2}):(\d{2})(?::(\d{2}))?\s*([AP])", raw.strip(), re.I)
        h = int(m.group(1)) % 12 + (12 if m.group(4).upper() == "P" else 0)
        return {"canonical": f"{h:02d}:{m.group(2)}:{m.group(3) or '00'}"}


# ---------------------------------------------------------------- check
def check(via: Path, roster: set | None = None) -> dict:
    book, bp = load_book(via)
    E = Engine(book, roster)
    rows = []

    def row(area, item, ok, why=""):
        rows.append({"area": area, "item": item, "lamp": "GREEN" if ok is True else ("GRAY" if ok is None else ("YELLOW" if ok == "Y" else "RED")), "why": why})

    t = book["VIA_TEMPORAL_REGEX_SCHEMA"]
    row("時間", "優先序 = 樣式清單", set(t["MATCH_PRIORITY_ORDER"]) == set(t["PATTERNS"]), "")
    for name, v in t["PATTERNS"].items():
        miss = [e for e in v["examples"] if not E.rx[name].fullmatch(e)]
        steal = [(e, w) for e in v["examples"] for w in [next((o for o in E.order if E.rx[o].fullmatch(e)), None)] if w != name]
        bad = [e for e in v["examples"] if E.normalize(name, e).get("canonical") is None]
        row("時間", name, not (miss or steal or bad),
            f"範例沒全中 {miss} · 被別條先吃 {steal} · 正規化失敗 {bad}" if (miss or steal or bad) else f"{len(v['examples'])} 範例全中 · 正規化成 {v['canonical_format']}")
    for ex in t.get("NORMALIZATION_MAPPING_EXAMPLES", []):
        got = E.normalize(ex["matched_rule"], ex["raw"])
        ok = got.get("canonical") == ex["canonical"] and got.get("qualifier") == ex.get("qualifier")
        row("對照表", ex["raw"], ok, f"→ {got.get('canonical')}{' + ' + got['qualifier'] if got.get('qualifier') else ''}"
            + ("" if ok else f"(冊說 {ex['canonical']})"))
    s = book["TW_SECURITY_SCHEMA"]
    for plat, key in (("TW", "TW_TICKER"), ("YF", "TW_YF_TICKER"), ("BBG", "TW_BBG_TICKER")):
        miss = [e for e in s[key]["examples"] if not E.tick[plat].fullmatch(e)]
        row("代號", key, not miss, f"沒過 {miss}" if miss else f"{len(s[key]['examples'])} 範例全過")
    typed = [(e, E.ticker(e)) for e in s["TW_TICKER"]["examples"]]
    nocls = [e for e, r in typed if not r or (r["security_type"] == "ETF" and "category" not in r)]
    row("代號", "ETF 尾碼分類", not nocls, f"分不出 {nocls}" if nocls else
        " · ".join(f"{e}={r.get('category') or r['security_type']}" for e, r in typed))
    yr = [c for c in book.get("notes", {}).get("stock_vs_year_codes_hit", [])]
    row("代號", "年份 vs 股號(批 472)", None if roster is None else True,
        f"YEAR 字形會中股號 {yr};classify 照 YEAR_BY_ROSTER 拿冊對帳" + ("(這次沒帶 --roster → 未經庫對帳)" if roster is None else ""))
    nt = book.get("rulings", {}).get("note_table", {}).get("regex", {})
    if nt:
        rx = re.compile(nt["TW"])
        miss = [e for e in s["TW_TICKER"]["examples"] if not rx.fullmatch(e)]
        row("對照", "筆記三平台表通用正則", None, f"以 schema 為準;表的寫法抓不到 {miss}")
    cp = tail(via / "supportive modules" / "registry", CENTRAL_GLOB)
    if cp:
        c = json.loads(cp.read_text(encoding="utf-8"))
        pats = {(v.get("pattern") if isinstance(v, dict) else v) for v in c.get("regex", {}).values()}
        need = [v["regex"] for v in t["PATTERNS"].values()] + [s[k]["regex"] for k in ("TW_TICKER", "TW_YF_TICKER", "TW_BBG_TICKER")] \
            + [v["regex"] for v in s["SECURITY_TYPE_RULES"].values()]
        lack = len([p for p in need if p not in pats])
        q = (c.get("date_formats") or {}).get("quarter", {}).get("store")
        row("中央冊", cp.name, "Y" if lack or q != "YYYY-Qn" else True,
            f"schema 樣式 {len(need) - lack}/{len(need)} 已收 · 季存法 {q}" + (" → 跑 VCGC_SsotUnion run" if lack or q != "YYYY-Qn" else ""))
    else:
        row("中央冊", CENTRAL_GLOB, "Y", "找不到中央冊")
    rank = {"GREEN": 0, "GRAY": 0, "YELLOW": 1, "RED": 2}
    lamp = max((r["lamp"] for r in rows), key=lambda x: rank[x])
    return {"tool": TAG, "verb": "check", "book": bp.name, "lamp": "GREEN" if lamp == "GRAY" else lamp, "rows": rows,
            "tally": {k: sum(r["lamp"] == k for r in rows) for k in ("GREEN", "YELLOW", "RED", "GRAY")}}


def load_roster(p: str | None) -> set | None:
    if not p:
        return None
    codes = set()
    for line in Path(p).read_text(encoding="utf-8-sig").splitlines():
        f = line.split(",")[0].strip().strip('"')
        if re.fullmatch(r"\d{4,6}[A-Z]?", f):
            codes.add(f)
    return codes


def selftest() -> int:
    ok = fail = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok, fail = ok + bool(cond), fail + (not cond)
        print(f"  {'✓' if cond else '✗'} {name}" + ("" if cond else f" · {str(note)[:300]}"))

    via = find_via()
    book, _ = load_book(via)
    E = Engine(book)
    r = check(via)
    chk("check:冊自檢沒有紅燈(樣式 · 範例 · 優先序 · 對照表 · 三平台 · 尾碼分類)", r["tally"]["RED"] == 0,
        [x for x in r["rows"] if x["lamp"] == "RED"])
    want = {"250312": "2025-03-12", "1140312": "2025-03-12", "2025/03": "2025-03", "FY-25": "FY-2025", "4:15 PM": "16:15:00",
            "Q1/25": "2025-Q1", "Q2'25": "2025-Q2", "114年Q3": "2025-Q3", "2025年第1季": "2025-Q1", "2H2025E": "2025-H2",
            "2025上半年": "2025-H1", "12-Mar-25": "2025-03-12", "15th March 2025": "2025-03-15", "Mar '25": "2025-03",
            "2025-03-15T08:10:00Z": "2025-03-15T08:10:00+00:00", "民國114年": "2025", "114年3月": "2025-03", "CY2026F": "CY-2026"}
    got = {k: (E.scan(k) or [{}])[0].get("canonical") for k in want}
    chk("正規化:民國 +1911 · 兩碼年補 20 · 季 YYYY-Q# · 半年 YYYY-H# · 12 時制 · Z → +00:00", got == want,
        {k: (got[k], v) for k, v in want.items() if got[k] != v})
    chk("限定字:1Q25E → 2025-Q1 + E;2026F → 2026 + F", E.scan("1Q25E")[0].get("qualifier") == "E"
        and E.scan("2026F")[0].get("qualifier") == "F")
    hits = E.scan("2025年3月12日 09:30 法說會,1Q25E EPS 預估;FY25 全年")
    chk("一段文字:照優先序各抓各的、不重疊", [h["rule"] for h in hits] == ["DATE_ZH_WESTERN", "TIME_24H", "QUARTER_YEAR", "FISCAL_YEAR"],
        [(h["raw"], h["rule"]) for h in hits])
    c = E.classify("00980A.TW")
    chk("代號:00980A.TW → YF · TWSE · 主動股票 ETF · 台幣;BBG 寫法 00980A TT", c["kind"] == "TICKER" and c["exchange"] == "TWSE"
        and c["category"] == "ACTIVE_EQUITY_ETF" and c["currency"] == "TWD" and c["bbg"] == "00980A TT", c)
    chk("代號:0050(4 碼)· 006208(6 碼)→ 被動股票 ETF;00636K → 外幣", E.classify("0050")["category"] == "PASSIVE_EQUITY_ETF"
        and E.classify("006208")["suffix"] == "NONE" and E.classify("00636K")["currency"] == "FX")
    chk("代號:2330 → 個股(不是年份);2330 TT → BBG", E.classify("2330")["security_type"] == "STOCK"
        and E.classify("2330 TT")["platform"] == "BBG" and not E.classify("2330").get("ambiguous_with_year"))
    a = E.classify("2027")
    chk("年份 vs 股號(批 472):2027 沒冊 → AMBIGUOUS · 未經庫對帳", a["kind"] == "AMBIGUOUS" and a["roster_state"] == "未經庫對帳", a)
    E2 = Engine(book, {"2027", "2330"})
    chk("帶冊:2027 在冊 → 個股;2025 不在冊 → 年份;2025年 本來就不模糊",
        E2.classify("2027")["kind"] == "TICKER" and E2.classify("2025")["kind"] == "TEMPORAL"
        and Engine(book).classify("2025年")["kind"] == "TEMPORAL")
    chk("壞寫法不當代號:2330.TT · 0050 TT(雙空格)· 02330", all(E.ticker(x) is None for x in ("2330.TT", "0050  TT", "02330")))
    chk("加速器橋:執行時載得到(容器沒有 SuperAccel = 灰,不算)", VIA_ACCEL is not None or not (via / "supportive modules" / "VIA_SuperAccel_Module.py").exists())
    print(f"[{TAG}] selftest {'PASS' if not fail else 'FAIL'} {ok}/{ok + fail}")
    return 0 if not fail else 1


def report(res: dict) -> str:
    out = [f"[{TAG}] {res['verb']} {res['lamp']} · 冊 {res['book']} · " + " · ".join(f"{k} {v}" for k, v in res["tally"].items())]
    for r in res["rows"]:
        out.append(f"  {r['lamp']:<6} {r['area']:<4} {r['item']:<26} {r['why']}")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=TAG)
    ap.add_argument("verb", nargs="?", choices=["check", "classify"])
    ap.add_argument("text", nargs="*")
    ap.add_argument("--via")
    ap.add_argument("--roster")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    via = Path(a.via).resolve() if a.via else find_via()
    roster = load_roster(a.roster)
    if a.verb == "check":
        res = check(via, roster)
        print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else report(res))
        return {"GREEN": 0, "YELLOW": 2, "RED": 1}[res["lamp"]]
    if a.verb == "classify":
        if not a.text:
            ap.error("classify 要給字串")
        book, _ = load_book(via)
        E = Engine(book, roster)
        res = [E.classify(t) for t in a.text]
        if a.json:
            print(json.dumps(res, ensure_ascii=False, indent=1))
        else:
            for r in res:
                if r["kind"] == "TICKER":
                    print(f"  {r['input']:<14} 代號 {r['code']} · {r['platform']} · {r.get('exchange') or '—'} · "
                          f"{r.get('name_zh') or ('個股' if r['security_type'] == 'STOCK' else r['security_type'])} · BBG {r['bbg']}")
                else:
                    hs = " ; ".join(f"{h['raw']}→{h.get('canonical')}{'+' + h['qualifier'] if h.get('qualifier') else ''}({h['rule']})" for h in r.get("hits", []))
                    print(f"  {r['input']:<14} {r['kind']} {hs}" + (f" · {r['roster_state']}" if r.get("roster_state") else ""))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
