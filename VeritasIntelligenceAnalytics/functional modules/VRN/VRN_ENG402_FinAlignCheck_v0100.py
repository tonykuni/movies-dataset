#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VRN_ENG402 FinAlignCheck v0100 — VRN2 財報產出:列標 → 標準鍵(三系統對齊)· 期別對齊 · 重疊對齊 · 同年驗算 · rich HTML 矩陣

緣由(操作員 2026-12-03):「ssot regex 同義字只增不減去除衝突三系統先對齊一次 尤其是財報資料名稱 … 歷史預估值名稱對齊 重疊對齊
同義字增加維護不衝突 同一年份加減法驗算兩個 除法驗算兩個 只加年份 輸出再檢查一次 自動跳出 html matrix summary by rich lib」。
容器量測:VRN2_FinancialData_latest.json 3009 列 · 原文列標 392 個,只有 34%(列數)對得到 VRN_FinLexicon 標準鍵,產出本身沒有標準鍵欄。

本引擎只讀、只報不改原值(不連網 · 不碰 TA-Lib):
  ① 列標 → std:VRN_FinLexicon_SSOT 尾版(本系統的冊)。順序 resolve(定案表)→ 原字 → 去單位尾(label_unit_strip);
     equivalents 把同義兩鍵收成代表鍵;一個別名對到兩個不等價鍵 = 衝突(紅,不猜)。
  ② 期別 → 年份 + 種類(period_rules:A 歷史 · E/F/T 預估 · CT 共識 · MM/YY);只加年份,不刪任何列(沒對上的列照留,STD 空)。
  ③ 重疊對齊:同代號 · 同鍵 · 同年 · 同種類出現多個值 → 倍率自動(×1 · ×1000)比對,±3% 內算一致。
  ④ 同一年份驗算:冊上 checks 的加減兩條(AS1 · AS2)+ 除法兩條(DV1 · DV2),每條取第一個算得出的式子。
  ⑤ 三系統對齊:冊上 crosswalk 的 VCGC / VDF 目標鍵,逐一在對方的冊裡找得到(只讀他冊;他冊不在 = 灰,不當錯)。
輸出(VIA_Reports/vrn2):VRN2_FinAlign_latest.json(收據)· VRN2_FinAligned_latest.parquet(長表 = 資料庫)·
VRN2_FinAlign_latest.html(rich 匯出;字小、自動換行),跑完自動開頁(VIA_NO_OPEN=1 或 --no-open 不開)。
燈:輸入不在 / 冊內衝突 > 0 / 對到兩鍵的列 > 0 = RED;有驗算不過、重疊不一致或有沒對上的列 = YELLOW;全過 = GREEN。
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
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import argparse
import collections
import datetime
import io
import json
import os
import re
import sys
import tempfile
import unicodedata
import webbrowser
from pathlib import Path

VERSION = "v0100"
STEM = "VRN_ENG402_FinAlignCheck"
HERE = Path(__file__).resolve().parent
VIA = HERE.parent.parent
LEX_GLOB = "VRN_FinLexicon_SSOT_v*.json"
FIN_DEFAULT = VIA / "VIA_Reports" / "vrn2" / "output" / "VRN2_FinancialData_latest.json"
OUT_DEFAULT = VIA / "VIA_Reports" / "vrn2"
VCGC_GLOB = ("supportive modules/registry", "VIA_Central_Synonym_Regex_v*.json")
VDF_GLOB = ("functional modules/VDF", "VDF_ParamControl_SSOT_v*.json")
SCALES = (1.0, 1000.0, 0.001)
NULLS = {"", "-", "–", "—", "n.a.", "na", "n/a", "n.m.", "nm", "nil", "none", "null"}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})\.json$", Path(p).name)
    return int(m.group(1)) if m else -1


def _tail(folder: Path, pattern: str):
    hits = [p for p in Path(folder).glob(pattern) if _vnum(p) >= 0]
    return max(hits, key=_vnum) if hits else None


def norm(s) -> str:
    """NFKC + casefold + 去全部空白(全形轉半形;同 VRN 冊 rule)。"""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(s or ""))).casefold()


# ---------------------------------------------------------------- 冊
class Lexicon:
    def __init__(self, book: dict, name: str = ""):
        self.name = name
        self.book = book
        self.equiv = {k: v for k, v in (book.get("equivalents") or {}).items() if not k.startswith("_")}
        self.resolve = {norm(k): self.rep(v) for k, v in (book.get("resolve") or {}).items() if not k.startswith("_")}
        self.strip_rx = re.compile(book.get("label_unit_strip") or r"$^")
        self.cat = {}
        self.exact = collections.defaultdict(set)
        self.stripped = collections.defaultdict(set)
        for r in book.get("rows") or []:
            std = self.rep(r["std"])
            self.cat.setdefault(std, r.get("cat", ""))
            for a in (r.get("zh") or []) + (r.get("en") or []):
                self.exact[norm(a)].add(std)
                self.stripped[norm(self.strip(a))].add(std)

    def rep(self, std: str) -> str:
        seen = set()
        while std in self.equiv and std not in seen:
            seen.add(std)
            std = self.equiv[std]
        return std

    def strip(self, label: str) -> str:
        s = unicodedata.normalize("NFKC", str(label or "")).strip()
        for _ in range(3):
            t = self.strip_rx.sub("", s).strip()
            if t == s:
                break
            s = t
        return s

    def lookup(self, label: str):
        """回 (std 或 None, 方式, 候選)。方式:resolve · exact · strip · ambiguous · miss。"""
        k = norm(label)
        if k in self.resolve:
            return self.resolve[k], "resolve", [self.resolve[k]]
        for how, table, key in (("exact", self.exact, k), ("strip", self.stripped, norm(self.strip(label)))):
            if key in self.resolve:
                return self.resolve[key], "resolve", [self.resolve[key]]
            c = sorted(table.get(key) or ())
            if len(c) == 1:
                return c[0], how, c
            if len(c) > 1:
                return None, "ambiguous", c
        return None, "miss", []

    def conflicts(self) -> list:
        """冊內衝突:同一別名(原字或去單位尾)對到兩個不等價代表鍵,且沒進 resolve。"""
        out = []
        for how, table in (("exact", self.exact), ("strip", self.stripped)):
            for k, c in sorted(table.items()):
                if len(c) > 1 and k not in self.resolve:
                    out.append({"alias": k, "how": how, "std": sorted(c)})
        return out


def load_lexicon(folder: Path = HERE / "SSOT"):
    p = _tail(folder, LEX_GLOB)
    if p is None:
        return None, None
    return Lexicon(json.loads(p.read_text(encoding="utf-8")), p.name), p


# ---------------------------------------------------------------- 值 / 期別
def parse_value(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = unicodedata.normalize("NFKC", str(v)).strip()
    if s.casefold() in NULLS:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()").replace(",", "").replace("%", "").replace("x", "").replace("X", "").strip()
    if s.startswith("+"):
        s = s[1:]
    try:
        f = float(s)
    except ValueError:
        return None
    return -abs(f) if neg else f


def parse_period(p: str, rules: dict):
    """→ (年份 或 None, 種類碼)。"""
    s = unicodedata.normalize("NFKC", str(p or "")).strip().upper().replace(" ", "")
    m = re.match(rules.get("year_kind") or r"^(\d{4})([AEFT]|CT)?$", s)
    if m:
        y = int(m.group(1))
        y = y + 2000 if y < 100 else y
        return (y if 1990 <= y <= 2100 else None), (m.group(2) or "")
    m = re.match(rules.get("month_year") or r"^(\d{1,2})/(\d{2})$", s)
    if m and 1 <= int(m.group(1)) <= 12:
        return 2000 + int(m.group(2)), ""
    return None, ""


def kind_class(k: str) -> str:
    return "歷史" if k in ("A", "") else ("共識" if k == "CT" else "預估")


def measure_of(std, cat: str, section: str, subcol: str, raw: str, rules: dict):
    """→ (MEASURE, SUBKIND)。MEASURE:level 本量 · yoy 成長段 · pct 本量欄出現的百分比;SUBKIND:house 本家 · previous 舊估 · consensus 共識 · change 差異。"""
    sub = str(subcol or "").strip()
    subkind = ""
    if sub:
        subkind = "house"
        for k in ("change", "previous", "consensus"):
            rx = (rules.get("subcol") or {}).get(k)
            if rx and re.search(rx, sub):
                subkind = k
                break
    measure = "level"
    if std and cat in (rules.get("level_cats") or ["IS", "BS", "CF"]):
        if rules.get("growth_section") and re.search(rules["growth_section"], str(section or "")):
            measure = "yoy"
        elif str(raw or "").strip().endswith("%"):
            measure = "pct"
    return measure, subkind


# ---------------------------------------------------------------- 驗算
def _close(a: float, b: float, tol_rel: float) -> bool:
    return abs(a - b) <= tol_rel * max(abs(a), abs(b), 1e-9)


def eval_check(chk: dict, vals: dict):
    """vals: std → [float…]。回 {"id","state","expr","resid"};同一式子的值組合任一過即過(倍率 ×1/×1000 自動)。
    取第一個算得出的式子;mode=any 時再加上「與它同左項」的其他算得出的寫法,任一過即過(不跨左項,不拿別條恆等式頂替)。"""
    pct = bool(chk.get("pct"))
    ready = [alt for alt in chk.get("alts") or []
             if all(vals.get(n) for n in [alt[0]] + [alt[1:][i] for i in range(1, len(alt) - 1, 2)])]
    if ready and chk.get("mode") == "any":
        ready = [a for a in ready if a[0] == ready[0][0]]
    else:
        ready = ready[:1]
    overall = None
    for alt in ready:
        lhs, ops = alt[0], alt[1:]
        best = None
        for lv in vals[lhs]:
            for sc in SCALES:
                terms = [(ops[i - 1], vals[ops[i]]) for i in range(1, len(ops), 2)]
                combos = [[]]
                for op, cand in terms:
                    combos = [c + [(op, x)] for c in combos for x in cand][:64]
                for c in combos:
                    acc = None
                    for op, x in c:
                        x2 = abs(x) if op == "-" else x
                        if acc is None:
                            acc = x
                        elif op == "+":
                            acc += x2
                        elif op == "-":
                            acc -= x2
                        elif op == "/":
                            acc = acc / x if x else None
                        if acc is None:
                            break
                    if acc is None:
                        continue
                    if pct:
                        l2 = lv * 100 if abs(lv) <= 1.5 < abs(acc * 100) else lv
                        rhs = acc * 100
                        ok = abs(l2 - rhs) <= float(chk.get("tol_abs", 0.5))
                        resid = l2 - rhs
                    else:
                        rhs = acc * sc
                        ok = _close(lv, rhs, float(chk.get("tol_rel", 0.01)))
                        resid = (lv - rhs) / (abs(rhs) or 1)
                    cand = (ok, -abs(resid), resid)
                    if best is None or cand > best[0]:
                        best = (cand, " ".join(alt))
                if pct:
                    break
        if best is not None and (overall is None or best[0] > overall[0]):
            overall = best
    if overall is not None:
        (ok, _, resid), expr = overall
        return {"id": chk["id"], "state": "PASS" if ok else "FAIL", "expr": expr, "resid": round(resid, 4)}
    return {"id": chk["id"], "state": "NA", "expr": "", "resid": None}


# ---------------------------------------------------------------- 主流程
def _xwalk(book: dict, via: Path) -> dict:
    """crosswalk 目標鍵在 VCGC 中央冊 / VDF 參數冊找得到幾個(只讀他冊;不在 = GRAY)。"""
    xw = (book.get("crosswalk") or {}).get("map") or {}
    out = {}
    vc = _tail(via / VCGC_GLOB[0], VCGC_GLOB[1])
    vd = _tail(via / VDF_GLOB[0], VDF_GLOB[1])
    have = {}
    try:
        if vc:
            C = json.loads(vc.read_text(encoding="utf-8"))
            have["VCGC"] = {(m or {}).get("canonical") for k, m in (C.get("synonyms_meta") or {}).items() if k.startswith("FINANCIAL_FIELD_")} | \
                {k[len("FINANCIAL_FIELD_"):].lower() for k in (C.get("synonyms") or {}) if k.startswith("FINANCIAL_FIELD_")}
        if vd:
            D = json.loads(vd.read_text(encoding="utf-8"))
            have["VDF"] = {k for p in D.get("params") or [] if p.get("name") == "財報科目對照" for k in (p.get("value") or {})}
    except Exception as e:  # noqa: BLE001 — 他冊壞了照實記,不擋本系統
        return {"lamp": "GRAY", "why": f"他冊讀不了:{type(e).__name__}: {e}"}
    for sysname in ("VCGC", "VDF"):
        tg = {s: m[sysname] for s, m in xw.items() if sysname in m}
        if sysname not in have:
            out[sysname] = {"lamp": "GRAY", "targets": len(tg), "found": None, "missing": [], "book": None}
            continue
        miss = sorted(f"{s}→{t}" for s, t in tg.items() if t not in have[sysname])
        out[sysname] = {"lamp": "GREEN" if tg and not miss else ("YELLOW" if tg else "GRAY"), "targets": len(tg),
                        "found": len(tg) - len(miss), "missing": miss, "book": (vc if sysname == "VCGC" else vd).name}
    return out


def _extract_methods(fin: Path) -> dict:
    """⓪ 擷取方式盤點(只讀同批收據):基本資料逐欄的來源(檔名 · 首頁 · 原文 · 兩條讀法驗過 · 待 VDF · 缺)+ 原文對位驗證。不在 = GRAY。"""
    fin = Path(fin)
    out = {"basic": None, "verbatim": None}
    b = fin.parent / "VRN2_BasicInfo_latest.json"
    if b.is_file():
        try:
            rows = json.loads(b.read_text(encoding="utf-8"))

            def src(v: str) -> str:
                v = str(v or "")
                for k, lab in (("MISSING", "缺"), ("檔名", "檔名"), ("首頁", "首頁"), ("VERIFIED", "兩讀驗過"), ("原文", "原文"),
                               ("待 VDF", "待 VDF"), ("推算", "推算"), ("計算", "計算"), ("缺", "缺")):
                    if k in v:
                        return lab
                return "其他"
            per = []
            for r in rows:
                st = r.get("_STATUS") or {}
                c = collections.Counter(src(v) for v in st.values())
                per.append({"FILENAME": r.get("FILENAME") or "", "TICKER": str(r.get("TICKER") or ""), "fields": len(st), **dict(c),
                            "missing": sorted(k for k, v in st.items() if "MISSING" in str(v) or str(v).startswith("缺"))})
            out["basic"] = {"lamp": "YELLOW" if any(p["missing"] for p in per) else "GREEN", "files": per}
        except Exception as e:  # noqa: BLE001
            out["basic"] = {"lamp": "GRAY", "why": f"{type(e).__name__}: {e}"}
    v = fin.parent.parent / "VRN2_VerbatimVerify_latest.json"
    if v.is_file():
        try:
            d = json.loads(v.read_text(encoding="utf-8"))
            out["verbatim"] = {"lamp": "GREEN" if d.get("verdict") == "PASS" else "RED", "verdict": d.get("verdict"), "counts": d.get("counts"),
                               "points": len(d.get("rows") or []), "readers": sorted({x.get("reader") for x in d.get("rows") or []})}
        except Exception as e:  # noqa: BLE001
            out["verbatim"] = {"lamp": "GRAY", "why": f"{type(e).__name__}: {e}"}
    return out


def run(fin: Path = FIN_DEFAULT, out: Path = OUT_DEFAULT, lex_dir: Path = HERE / "SSOT", via: Path = VIA, open_page: bool = True) -> dict:
    lex, lex_path = load_lexicon(lex_dir)
    rec = {"engine": f"{STEM} {VERSION}", "at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
           "fin": str(fin), "lexicon": lex_path.name if lex_path else None, "where": "容器" if not os.environ.get("VIA_HOST") else "主機"}
    if lex is None or not Path(fin).is_file():
        rec.update(lamp="RED", why=("沒有 VRN_FinLexicon 冊" if lex is None else f"產出不在:{fin}"))
        return _write(rec, [], out, None, open_page)
    rows = json.loads(Path(fin).read_text(encoding="utf-8"))
    rules = lex.book.get("period_rules") or {}
    mrules = lex.book.get("measure_rules") or {}
    check_sub = set(mrules.get("check_subkinds") or ["", "house"])
    long, how_ct, miss_ct, amb = [], collections.Counter(), collections.Counter(), collections.Counter()
    for r in rows:
        std, how, cand = lex.lookup(r.get("ITEM"))
        how_ct[how] += 1
        if how == "miss":
            miss_ct[r.get("ITEM")] += 1
        if how == "ambiguous":
            amb[(r.get("ITEM"), tuple(cand))] += 1
        y, k = parse_period(r.get("PERIOD"), rules)
        cat = lex.cat.get(std, "") if std else ""
        meas, subkind = measure_of(std, cat, r.get("SECTION"), r.get("SUBCOL"), r.get("VALUE"), mrules)
        long.append({"SECTION": r.get("SECTION") or "", "SUBCOL": r.get("SUBCOL") or "", "MEASURE": meas if std else "", "SUBKIND": subkind,
                     **{"TICKER": str(r.get("TICKER") or ""), "BROKER": r.get("BROKER_EN") or r.get("BROKER") or "", "FILENAME": r.get("FILENAME") or "",
                     "REPORT_DATE": r.get("REPORT_DATE") or "", "PAGE": r.get("PAGE"), "TABLE": r.get("TABLE") or "", "ROW": r.get("ROW"),
                     "ITEM": r.get("ITEM") or "", "STD": std, "CAT": lex.cat.get(std, "") if std else "", "MATCH": how,
                     "PERIOD": r.get("PERIOD") or "", "YEAR": y, "KIND": k, "KIND_CLASS": kind_class(k) if y else "",
                     "VALUE_RAW": "" if r.get("VALUE") is None else str(r.get("VALUE")), "VALUE": parse_value(r.get("VALUE")),
                     "VERIFY": r.get("VERIFY") or "", "SOURCE": r.get("SOURCE") or ""}})
    # ④ 同一年份驗算(同檔 · 同年 · 同種類;只用本家最新的本量,舊估 / 共識 / 差異 / 成長段不進)
    grp = collections.defaultdict(lambda: collections.defaultdict(list))
    for x in long:
        if x["STD"] and x["YEAR"] and x["VALUE"] is not None and x["SUBKIND"] in check_sub and x["MEASURE"] == "level":
            grp[(x["FILENAME"], x["TICKER"], x["YEAR"], x["KIND"])][x["STD"]].append(x["VALUE"])
    checks = (lex.book.get("checks") or {})
    defs = list(checks.get("add_sub") or []) + list(checks.get("div") or [])
    chk_rows = []
    for (f, t, y, k), vals in sorted(grp.items(), key=lambda z: (z[0][0], z[0][2], z[0][3])):
        res = [eval_check(c, vals) for c in defs]
        chk_rows.append({"FILENAME": f, "TICKER": t, "YEAR": y, "KIND": k, "results": res})
    tally = collections.Counter(r["state"] for c in chk_rows for r in c["results"])
    # ③ 重疊對齊(同代號 · 同鍵 · 同年 · 同種類 · 同量別 · 同子欄;只差正負號算一致 —— 例:折舊在損益表記負、現金流量表加回記正)
    ov = collections.defaultdict(list)
    for x in long:
        if x["STD"] and x["YEAR"] and x["VALUE"] is not None:
            ov[(x["TICKER"], x["STD"], x["YEAR"], x["KIND_CLASS"], x["MEASURE"], x["SUBKIND"])].append(x)
    overlaps, disagree = 0, []
    for key, xs in ov.items():
        vs = sorted({abs(x["VALUE"]) for x in xs})
        if len(xs) < 2:
            continue
        overlaps += 1
        base = vs[0]
        if not all(any(_close(v, base * s, 0.03) for s in SCALES) for v in vs[1:]):
            disagree.append({"TICKER": key[0], "STD": key[1], "YEAR": key[2], "KIND": key[3], "MEASURE": key[4], "SUBKIND": key[5], "values": vs[:6],
                             "where": sorted({f"{x['FILENAME'][:24]}·{x['TABLE']}·{x['ITEM'][:24]}" for x in xs})[:4]})
    # 歷史 / 預估 名稱對齊:同鍵同時有歷史年與預估年
    hk = collections.defaultdict(set)
    for x in long:
        if x["STD"] and x["YEAR"]:
            hk[(x["TICKER"], x["STD"])].add(x["KIND_CLASS"])
    both = sum(1 for v in hk.values() if "歷史" in v and (v - {"歷史"}))
    # 分檔:頁 · 表 · 雙讀 · 空值記號 · 對上率
    per = collections.defaultdict(lambda: {"rows": 0, "mapped": 0, "pages": set(), "tables": set(), "dual": 0, "nullmark": 0, "years": set(), "ticker": "", "broker": ""})
    for x in long:
        p = per[x["FILENAME"]]
        p["rows"] += 1
        p["mapped"] += bool(x["STD"])
        p["pages"].add(x["PAGE"])
        p["tables"].add(x["TABLE"])
        p["dual"] += ("pdfplumber" in x["VERIFY"] or "兩條讀法" in x["VERIFY"])
        p["nullmark"] += ("空值記號" in x["VERIFY"])
        if x["YEAR"]:
            p["years"].add(x["YEAR"])
        p["ticker"], p["broker"] = x["TICKER"], x["BROKER"]
    files = [{"FILENAME": f, "TICKER": p["ticker"], "BROKER": p["broker"], "rows": p["rows"], "mapped": p["mapped"],
              "pages": sorted(v for v in p["pages"] if v is not None), "tables": len(p["tables"]), "dual_read": p["dual"],
              "null_marks": p["nullmark"], "years": [min(p["years"]), max(p["years"])] if p["years"] else []} for f, p in sorted(per.items())]
    lex_conf = lex.conflicts()
    mapped = sum(1 for x in long if x["STD"])
    rec.update({
        "three_numbers": {"should": len(rows), "scanned": len(long), "skipped": []},
        "mapping": {"rows": len(long), "mapped": mapped, "rate": round(mapped / len(long), 4) if long else 0.0, "by_how": dict(how_ct),
                    "ambiguous": [{"ITEM": i, "std": list(c), "rows": n} for (i, c), n in amb.most_common()],
                    "unmapped_distinct": len(miss_ct), "unmapped_top": [{"ITEM": i, "rows": n} for i, n in miss_ct.most_common(25)]},
        "lexicon_conflicts": lex_conf,
        "periods": {"with_year": sum(1 for x in long if x["YEAR"]), "kinds": dict(collections.Counter(x["KIND_CLASS"] or "未解析" for x in long)),
                    "std_with_history_and_estimate": both},
        "checks": {"defs": [c["id"] for c in defs], "tally": dict(tally), "groups": len(chk_rows), "rows": chk_rows},
        "overlap": {"groups": overlaps, "disagree": len(disagree), "disagree_top": disagree[:15]},
        "crosswalk": _xwalk(lex.book, via),
        "extract": _extract_methods(Path(fin)),
        "files": files,
    })
    red = (lex_conf or amb)
    yellow = tally.get("FAIL") or disagree or miss_ct
    rec["lamp"] = "RED" if red else ("YELLOW" if yellow else "GREEN")
    rec["why"] = ("冊內衝突 %d · 對到兩鍵的列 %d" % (len(lex_conf), sum(amb.values()))) if red else \
        ("驗算不過 %d · 重疊不一致 %d · 沒對上的列 %d(%d 種列標)" % (tally.get("FAIL", 0), len(disagree), sum(miss_ct.values()), len(miss_ct)) if yellow else "全過")
    return _write(rec, long, out, chk_rows, open_page)


def _write(rec: dict, long: list, out: Path, chk_rows, open_page: bool) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pq = out / "output" / "VRN2_FinAligned_latest.parquet"
    rec["parquet"] = None
    if long:
        try:
            import pandas as pd
            pq.parent.mkdir(parents=True, exist_ok=True)
            df = pd.DataFrame(long)
            tmp = pq.with_suffix(".parquet.tmp")
            df.to_parquet(tmp, index=False)
            os.replace(tmp, pq)
            rec["parquet"] = {"path": str(pq), "rows": int(len(df)), "cols": list(df.columns)}
        except Exception as e:  # noqa: BLE001 — 寫不了照實記,燈不因此變綠
            rec["parquet"] = {"error": f"{type(e).__name__}: {e}"}
    html = out / "VRN2_FinAlign_latest.html"
    rec["html"] = str(html)
    html.write_text(render_html(rec), encoding="utf-8")
    js = out / "VRN2_FinAlign_latest.json"
    tmp = js.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(rec, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, js)
    rec["json"] = str(js)
    if open_page and os.environ.get("VIA_NO_OPEN") != "1":
        try:
            rec["opened"] = bool(webbrowser.open(html.resolve().as_uri()))
        except Exception:  # noqa: BLE001 — 沒有瀏覽器(容器)= 照實 False
            rec["opened"] = False
    return rec


# ---------------------------------------------------------------- rich HTML
_TPL = """<!DOCTYPE html><html lang="zh-Hant"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VRN2 FinAlign</title><style>
:root{{color-scheme:light dark}} body{{margin:0;padding:12px 16px;background:{background};color:{foreground}}}
pre{{font-family:"Cascadia Mono",Consolas,"Noto Sans Mono CJK TC",monospace;font-size:11px;line-height:1.35;white-space:pre-wrap;word-break:break-word;overflow-wrap:anywhere}}
</style></head><body><pre><code>{code}</code></pre></body></html>"""


def render_html(rec: dict) -> str:
    from rich import box
    from rich.console import Console
    from rich.table import Table
    lampc = {"GREEN": "bold green", "YELLOW": "bold yellow", "RED": "bold red", "GRAY": "dim"}
    con = Console(record=True, width=150, file=io.StringIO(), color_system="truecolor")
    con.print(f"[{lampc.get(rec.get('lamp'), 'bold')}]● {rec.get('lamp')}[/] VRN2 財報對齊與驗算 · {rec.get('engine')} · {rec.get('at')} · {rec.get('where')} · 冊 {rec.get('lexicon')}")
    con.print(f"  {rec.get('why', '')}")
    tn = rec.get("three_numbers") or {}
    con.print(f"  應掃 {tn.get('should', 0)} · 已掃 {tn.get('scanned', 0)} · 略過 {len(tn.get('skipped') or [])}")
    ex = rec.get("extract") or {}
    if (ex.get("basic") or {}).get("files"):
        cols = ["檔名", "首頁", "原文", "兩讀驗過", "推算", "計算", "待 VDF", "缺", "其他"]
        t = Table(title=f"⓪ 擷取方式(基本資料逐欄來源:檔名 · 首頁 · 本文原文 · 兩條讀法驗過)· 燈 {ex['basic']['lamp']}", box=box.SIMPLE_HEAVY, expand=True)
        for c in ["檔", "代號", "欄"] + cols + ["缺的欄"]:
            t.add_column(c, overflow="fold")
        for p in ex["basic"]["files"]:
            t.add_row(p["FILENAME"], p["TICKER"], str(p["fields"]), *[str(p.get(c, 0) or "·") for c in cols],
                      f"[yellow]{', '.join(p['missing'])}[/]" if p["missing"] else "[green]0[/]")
        con.print(t)
    if ex.get("verbatim"):
        vb = ex["verbatim"]
        con.print(f"⓪b 原文對位驗證(獨立讀取器回原文框):[{lampc.get(vb.get('lamp'), '')}]{vb.get('verdict') or vb.get('lamp')}[/] · 點 {vb.get('points')} · "
                  f"{vb.get('counts')} · 讀取器 {', '.join(vb.get('readers') or [])}")
    if rec.get("files"):
        t = Table(title="① 分檔 · 版面切割(頁 · 表 · 雙讀 · 空值記號)· 列標對上率", box=box.SIMPLE_HEAVY, show_lines=False, expand=True)
        for c in ("檔", "代號", "券商", "頁", "表", "列", "雙讀", "空值", "對上", "年份"):
            t.add_column(c, overflow="fold")
        for f in rec["files"]:
            rate = f["mapped"] / f["rows"] if f["rows"] else 0
            t.add_row(f["FILENAME"], f["TICKER"], f["BROKER"], ",".join(map(str, f["pages"])), str(f["tables"]), str(f["rows"]),
                      f"{f['dual_read']}", str(f["null_marks"]), f"[{'green' if rate >= .8 else 'yellow'}]{rate:.0%}[/]",
                      "–".join(map(str, f["years"])))
        con.print(t)
        m = rec["mapping"]
        t = Table(title="② 列標 → 標準鍵(三系統對齊)", box=box.SIMPLE_HEAVY, expand=True)
        for c in ("列", "對上", "比率", "方式", "對到兩鍵", "冊內衝突", "沒對上(種)"):
            t.add_column(c, overflow="fold")
        t.add_row(str(m["rows"]), str(m["mapped"]), f"{m['rate']:.1%}", " · ".join(f"{k} {v}" for k, v in sorted(m["by_how"].items())),
                  f"[{'red' if m['ambiguous'] else 'green'}]{sum(a['rows'] for a in m['ambiguous'])}[/]",
                  f"[{'red' if rec['lexicon_conflicts'] else 'green'}]{len(rec['lexicon_conflicts'])}[/]", str(m["unmapped_distinct"]))
        con.print(t)
        xw = rec.get("crosswalk") or {}
        t = Table(title="③ 三系統對齊(crosswalk 目標鍵在他冊找得到幾個;只讀)", box=box.SIMPLE_HEAVY, expand=True)
        for c in ("系統", "燈", "冊", "目標", "找到", "缺"):
            t.add_column(c, overflow="fold")
        t.add_row("VRN", "[green]GREEN[/]", str(rec.get("lexicon")), "—", "—", "—")
        for s in ("VCGC", "VDF"):
            x = xw.get(s) or {}
            t.add_row(s, f"[{lampc.get(x.get('lamp'), '')}]{x.get('lamp')}[/]", str(x.get("book")), str(x.get("targets")), str(x.get("found")), ", ".join(x.get("missing") or []) or "0")
        con.print(t)
        pr = rec["periods"]
        con.print(f"④ 期別:有年份 {pr['with_year']} 列 · 種類 " + " · ".join(f"{k} {v}" for k, v in pr["kinds"].items()) +
                  f" · 同鍵同時有歷史與預估 {pr['std_with_history_and_estimate']} 組(只加年份,不刪列)")
        ck = rec["checks"]
        t = Table(title="⑤ 同一年份驗算(加減 AS1 · AS2 + 除法 DV1 · DV2;✓ 過 ✗ 不過 – 算不出)", box=box.SIMPLE_HEAVY, expand=True)
        for c in ["檔", "年", "種類"] + ck["defs"]:
            t.add_column(c, overflow="fold")
        sym = {"PASS": "[green]✓[/]", "FAIL": "[red]✗[/]", "NA": "[dim]–[/]"}
        for c in ck["rows"]:
            t.add_row(c["FILENAME"][:34], str(c["YEAR"]), c["KIND"] or "·",
                      *[sym[r["state"]] + (f" {r['resid']:+.2%}" if r["state"] == "FAIL" and "/" not in r["expr"] else (f" {r['resid']:+.2f}pp" if r["state"] == "FAIL" else "")) for r in c["results"]])
        con.print(t)
        con.print("  驗算計 " + " · ".join(f"{k} {v}" for k, v in sorted(ck["tally"].items())) + f" · 組 {ck['groups']}")
        ov = rec["overlap"]
        t = Table(title=f"⑥ 重疊對齊:同代號同鍵同年同種類多值 {ov['groups']} 組 · 不一致 {ov['disagree']}", box=box.SIMPLE_HEAVY, expand=True)
        for c in ("代號", "鍵", "年", "種類", "值", "出處"):
            t.add_column(c, overflow="fold")
        for d in ov["disagree_top"]:
            t.add_row(d["TICKER"], d["STD"], str(d["YEAR"]), d["KIND"], ", ".join(f"{v:g}" for v in d["values"]), " | ".join(d["where"]))
        con.print(t)
        t = Table(title="⑦ 沒對上的列標(前 25;照留在資料庫,STD 空)", box=box.SIMPLE_HEAVY, expand=True)
        t.add_column("列標", overflow="fold")
        t.add_column("列", justify="right")
        for u in m["unmapped_top"]:
            t.add_row(u["ITEM"], str(u["rows"]))
        con.print(t)
    con.print(f"輸出:{rec.get('parquet') and (rec['parquet'].get('path') or rec['parquet'].get('error'))} · 收據 VRN2_FinAlign_latest.json")
    return con.export_html(code_format=_TPL, inline_styles=True)


# ---------------------------------------------------------------- 自測
def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)) if note else ""), flush=True)

    print(f"=== {STEM} {VERSION} 自測(暫存夾造資料;不連網 · 不寫倉內檔)===", flush=True)
    chk("① 加速器橋執行時載到", VIA_ACCEL is not None)
    book = {"rows": [{"std": "revenue", "cat": "IS", "zh": ["營業收入"], "en": ["Revenue", "Sales"]},
                     {"std": "cogs", "cat": "IS", "zh": [], "en": ["COGS"]},
                     {"std": "gross_profit", "cat": "IS", "zh": ["營業毛利"], "en": ["Gross profit"]},
                     {"std": "gross_margin", "cat": "RATIO", "zh": [], "en": ["GM"]},
                     {"std": "net_income", "cat": "IS", "zh": [], "en": ["Net income"]},
                     {"std": "net_margin", "cat": "RATIO", "zh": [], "en": ["NM"]},
                     {"std": "total_assets", "cat": "BS", "zh": [], "en": ["Total assets"]},
                     {"std": "total_liabilities", "cat": "BS", "zh": [], "en": ["Total liabilities"]},
                     {"std": "total_equity", "cat": "BS", "zh": [], "en": ["Total equity"]},
                     {"std": "share_capital", "cat": "BS", "zh": ["股本"], "en": ["Share capital"]},
                     {"std": "common_stock", "cat": "BS", "zh": ["股本"], "en": ["Common stock"]},
                     {"std": "nonop_income", "cat": "IS", "zh": [], "en": ["Non-operating income"]},
                     {"std": "non_operating_income", "cat": "IS", "zh": [], "en": ["Non-operating income"]}],
            "equivalents": {"common_stock": "share_capital"}, "resolve": {"Non-operating income": "nonop_income"},
            "label_unit_strip": r"(?i)\s*(\((nt\$|twd|%|x|m)\)|\*+)\s*$",
            "period_rules": {"year_kind": r"^(?:FY)?(\d{4}|\d{2})\s*([AEFT]|CT)?$", "month_year": r"^(\d{1,2})/(\d{2})$"},
            "checks": {"add_sub": [{"id": "AS1", "alts": [["gross_profit", "=", "revenue", "-", "cogs"]], "tol_rel": 0.01},
                                   {"id": "AS2", "alts": [["total_assets", "=", "total_liabilities", "+", "total_equity"]], "tol_rel": 0.01}],
                       "div": [{"id": "DV1", "alts": [["gross_margin", "=", "gross_profit", "/", "revenue"]], "pct": True, "tol_abs": 0.5},
                               {"id": "DV2", "alts": [["net_margin", "=", "net_income", "/", "revenue"]], "pct": True, "tol_abs": 0.5}]},
            "crosswalk": {"map": {"revenue": {"VCGC": "revenue", "VDF": "revenue"}}}}
    L = Lexicon(book, "fixture")
    got = [L.lookup(x)[:2] for x in ("Sales", "Revenue (NT$)", "股本", "Common stock", "Non-operating income", "Nope", "GM (%)")]
    chk("② 列標:原字 · 去單位尾 · 同義兩鍵收代表鍵 · resolve 定案 · 沒有 = miss",
        got == [("revenue", "exact"), ("revenue", "strip"), ("share_capital", "exact"), ("share_capital", "exact"),
                ("nonop_income", "resolve"), (None, "miss"), ("gross_margin", "strip")], got)
    bad = dict(book, resolve={})
    chk("②b 沒定案的一詞兩鍵 = 冊內衝突(紅,不猜)", Lexicon(bad).conflicts() and Lexicon(bad).lookup("Non-operating income")[1] == "ambiguous" and not L.conflicts())
    pr = book["period_rules"]
    per = [parse_period(p, pr) for p in ("2025E", "2024A", "12/25", "FY24", "2026CT", "2024", "Q3")]
    chk("③ 期別 → 年份 + 種類(只加年份)", per == [(2025, "E"), (2024, "A"), (2025, ""), (2024, ""), (2026, "CT"), (2024, ""), (None, "")], per)
    vals = [parse_value(v) for v in ("22,673", "(1,234)", "-", "12.5%", "n.a.", "3.2x", 7)]
    chk("④ 值:千分位 · 括號負數 · 空值記號 · % · x", vals == [22673.0, -1234.0, None, 12.5, None, 3.2, 7.0], vals)
    good = {"revenue": [100.0], "cogs": [-60.0], "gross_profit": [40.0], "gross_margin": [40.0], "net_income": [10.0], "net_margin": [0.1],
            "total_assets": [200.0], "total_liabilities": [120.0], "total_equity": [80.0]}
    defs = book["checks"]["add_sub"] + book["checks"]["div"]
    r1 = [eval_check(c, good)["state"] for c in defs]
    r2 = [eval_check(c, dict(good, gross_profit=[45.0]))["state"] for c in defs]
    r3 = [eval_check(c, dict(good, total_assets=[200000.0]))["state"] for c in defs]
    r4 = [eval_check(c, {"revenue": [1.0]})["state"] for c in defs]
    chk("⑤ 驗算:全過 · 毛利錯 → AS1/DV1 不過 · 倍率 ×1000 自動 · 缺項 = NA(不當過)",
        r1 == ["PASS"] * 4 and r2 == ["FAIL", "PASS", "FAIL", "PASS"] and r3[1] == "PASS" and r4 == ["NA"] * 4, (r1, r2, r3, r4))
    any2 = {"id": "AS2", "mode": "any", "alts": [["total_assets", "=", "total_liabilities", "+", "total_equity"],
                                                  ["total_assets", "=", "total_liabilities", "+", "parent_equity", "+", "minorities_equity"],
                                                  ["pretax_income", "=", "operating_income", "+", "nonop_income"]], "tol_rel": 0.01}
    bs = {"total_assets": [34453.0], "total_liabilities": [12186.0], "total_equity": [21637.0], "parent_equity": [21637.0], "minorities_equity": [630.0],
          "pretax_income": [999.0], "operating_income": [1.0], "nonop_income": [1.0]}
    e_any = eval_check(any2, bs)
    e_first = eval_check(dict(any2, mode="first"), bs)
    e_cross = eval_check(any2, {"pretax_income": [2.0], "operating_income": [1.0], "nonop_income": [1.0]})
    chk("⑤b mode=any:同左項幾種寫法任一過即過(含非控制)· 不開 any 只看第一式 · 不跨左項頂替",
        e_any["state"] == "PASS" and "minorities_equity" in e_any["expr"] and e_first["state"] == "FAIL"
        and e_cross["state"] == "PASS" and e_cross["expr"].startswith("pretax_income")
        and eval_check(any2, dict(bs, minorities_equity=[5000.0]))["state"] == "FAIL", (e_any, e_first, e_cross))
    mr = {"subcol": {"change": r"(?i)chg|change|diff|%", "previous": r"(?i)prev|old|prior", "consensus": r"(?i)cons"},
          "growth_section": r"(?i)yoy|growth", "level_cats": ["IS", "BS", "CF"]}
    ms = [measure_of("revenue", "IS", "", "New", "1,000", mr), measure_of("revenue", "IS", "", "Previous", "900", mr),
          measure_of("revenue", "IS", "", "%Diff", "4.0%", mr), measure_of("revenue", "IS", "", "Cons.", "950", mr),
          measure_of("revenue", "IS", "YoY growth (%)", "", "12.0", mr), measure_of("gross_margin", "RATIO", "Margins (%)", "", "40%", mr),
          measure_of("revenue", "IS", "", "", "25.2%", mr)]
    chk("⑤c 子欄 / 段落分量:新 = house · 舊 = previous · %Diff = change · Cons. = consensus · 成長段 = yoy · 比率鍵照 level · 本量欄的 % = pct",
        ms == [("level", "house"), ("level", "previous"), ("pct", "change"), ("level", "consensus"), ("yoy", ""), ("level", ""), ("pct", "")], ms)
    book["measure_rules"] = dict(mr, check_subkinds=["", "house"])
    with tempfile.TemporaryDirectory(prefix="eng402_") as td:
        td = Path(td)
        (td / "SSOT").mkdir()
        (td / "SSOT" / "VRN_FinLexicon_SSOT_v0100.json").write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")
        fx = []
        for item, per_, val in (("Revenue", "2024A", "1,000"), ("COGS", "2024A", "(600)"), ("Gross profit", "2024A", "400"), ("GM (%)", "2024A", "40.0"),
                                ("Net income", "2024A", "100"), ("NM", "2024A", "10.0"), ("Total assets", "2024A", "2,000"), ("Total liabilities", "2024A", "1,200"),
                                ("Total equity", "2024A", "800"), ("Revenue", "2025E", "1,100"), ("Mystery line", "2025E", "5"), ("Revenue", "2024", "1.0")):
            fx.append({"REPORT_DATE": "2025-01-01", "FILENAME": "X-1234 20250101.pdf", "TICKER": "1234", "BROKER": "X", "BROKER_EN": "X", "PAGE": 5,
                       "TABLE": "P5·F·01·TB", "ITEM": item, "PERIOD": per_, "VALUE": val, "VERIFY": "對欄(pypdfium2) · pdfplumber 再驗", "ROW": 1, "SECTION": "", "SOURCE": "報告實際"})
        (td / "fin.json").write_text(json.dumps(fx, ensure_ascii=False), encoding="utf-8")
        rec = run(td / "fin.json", td / "out", td / "SSOT", td, open_page=False)
        c0 = rec["checks"]["rows"]
        a = next(c for c in c0 if c["YEAR"] == 2024 and c["KIND"] == "A")
        chk("⑥ 端到端:三數對得上 · 驗算 4 過 · 沒對上 1 列照留 · 倍率重疊算一致 · parquet/json/html 都在 · 燈 YELLOW(有沒對上的列)",
            rec["three_numbers"] == {"should": 12, "scanned": 12, "skipped": []} and [r["state"] for r in a["results"]] == ["PASS"] * 4
            and rec["mapping"]["unmapped_distinct"] == 1 and rec["overlap"]["disagree"] == 0 and rec["overlap"]["groups"] == 1
            and (rec.get("parquet") or {}).get("rows") == 12 and Path(rec["json"]).is_file()
            and "<pre" in Path(rec["html"]).read_text(encoding="utf-8") and rec["lamp"] == "YELLOW" and rec["crosswalk"]["VCGC"]["lamp"] == "GRAY",
            (rec["lamp"], rec["why"], a["results"], rec["overlap"]))
        rec2 = run(td / "nope.json", td / "out2", td / "SSOT", td, open_page=False)
        chk("⑥b 產出不在 = RED(不假綠)", rec2["lamp"] == "RED")
    lx, lp = load_lexicon()
    if lx is None:
        chk("⑦ 本系統冊尾版(VRN_FinLexicon)在且冊內衝突 0 · checks 加減 2 + 除法 2", False, "冊不在")
    else:
        ck = lx.book.get("checks") or {}
        chk("⑦ 本系統冊尾版(VRN_FinLexicon)在且冊內衝突 0 · checks 加減 2 + 除法 2",
            not lx.conflicts() and len(ck.get("add_sub") or []) == 2 and len(ck.get("div") or []) == 2, f"{lp.name} · 衝突 {lx.conflicts()[:3]}")
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑧ 不碰 TA-Lib · 不連網(語法樹無 urllib/requests/socket/http 匯入)",
        not re.search(r"^\s*(import|from)\s+(talib|urllib|requests|socket|http)\b", src, re.M))
    n = sum(ok)
    print("[%s] %s %s selftest · 本版 %d/%d" % ("PASS" if n == len(ok) else "FAIL", STEM, VERSION, n, len(ok)), flush=True)
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=STEM, description="VRN2 財報列標對齊 · 期別 / 重疊對齊 · 同年驗算 · rich HTML")
    ap.add_argument("verb", nargs="?", default="run", choices=("run",))
    ap.add_argument("--fin", default=str(FIN_DEFAULT))
    ap.add_argument("--out", default=str(OUT_DEFAULT))
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    rec = run(Path(a.fin), Path(a.out), open_page=not a.no_open)
    m = rec.get("mapping") or {}
    ck = (rec.get("checks") or {}).get("tally") or {}
    print(f"[{STEM} {VERSION}] {rec['lamp']} · {rec.get('why')} · 對上 {m.get('mapped')}/{m.get('rows')} · 驗算 {ck} · 頁 {rec.get('html')} · 開頁 {rec.get('opened')}")
    return 0 if rec["lamp"] in ("GREEN", "YELLOW") else 1


if __name__ == "__main__":
    sys.exit(main())
