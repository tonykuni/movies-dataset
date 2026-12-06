#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL285_SharedSsotRead v0100 — 只讀 VCGC 共用 SSOT，不另造同義字。

冊是 supportive modules/ssot/knowledge/VIA_SSOT_Schema_Registry 的最新版。
本檔不寫冊、不收私冊、不代跑 via-vcgc ssot verify。
對不上印 UNMAPPED，不填 0。

  probe <文字>
  --selftest
"""
from __future__ import annotations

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
    VIA_ACCEL = None

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ENGINE = "CGC_MDL285_SharedSsotRead_v0100"
HERE = Path(__file__).resolve().parent
VIA = HERE.parents[1]
KNOW = Path("supportive modules") / "ssot" / "knowledge"
REG_GLOB = "VIA_SSOT_Schema_Registry_v[0-9][0-9][0-9][0-9].json"
NEED = (
    "VRN_Integrated_DateTicker_Regex_SSOT",
    "VRN_Master_SSOT_By_Category",
    "VRN_Financial_Accounts_Formulas_SSOT",
    "VRN_Accounting_Regex_Validation_SSOT",
)
FORMULA_SECTIONS = (
    "balance_sheet",
    "income_statement",
    "cash_flow",
    "ratios",
    "per_share",
    "dupont",
)
CASES = (
    ("2330", "GREEN", "stock"),
    ("2330.TW", "GREEN", "stock"),
    ("2330 TT", "GREEN", "stock"),
    ("0050", "YELLOW", "passive_equity_etf"),
    ("006208", "YELLOW", "passive_equity_etf"),
    ("00981A", "GREEN", "active_equity_etf"),
    ("00713T", "GREEN", "balanced_etf"),
    ("2026-12-06", "GREEN", "2026-12-06"),
    ("2024-02-29", "GREEN", "2024-02-29"),
    ("2023-02-29", "YELLOW", "2023-02-29"),
    ("2025-12", "GREEN", "2025-12"),
    ("20261206", "GREEN", "2026-12-06"),
    ("民國114年12月2日", "GREEN", "2025-12-02"),
    ("2025年12月", "UNMAPPED", "UNMAPPED"),
    ("2025", "YELLOW", "CONFLICT"),
    ("FY2026Q2", "GREEN", "FY2026Q2"),
    ("2Q26", "UNMAPPED", "UNMAPPED"),
    ("roe", "GREEN", "roe"),
    ("eps", "YELLOW", "eps"),
    ("diluted eps", "UNMAPPED", "UNMAPPED"),
    ("BVPS", "GREEN", "bvps"),
    ("收盤價", "UNMAPPED", "UNMAPPED"),
    ("close", "UNMAPPED", "UNMAPPED"),
)


def _vnum(path: Path) -> int:
    found = re.search(r"_v(\d{4})$", path.stem)
    return int(found.group(1)) if found else -1


def registry_path(via: Path = VIA) -> Path | None:
    hits = sorted((via / KNOW).glob(REG_GLOB), key=_vnum)
    return hits[-1] if hits else None


def load_books(via: Path = VIA) -> dict:
    reg = registry_path(via)
    if reg is None:
        raise FileNotFoundError(f"{KNOW / REG_GLOB} 不在")
    book = json.loads(reg.read_text(encoding="utf-8"))
    loaded = {"registry": book}
    missing = []
    for entry in book.get("entries") or []:
        sid = entry.get("schema_id")
        if sid not in NEED or entry.get("status") == "superseded":
            continue
        path = via / (entry.get("path") or "")
        if not path.is_file():
            missing.append(f"{sid} 檔不在 {entry.get('path')}")
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        if (data.get("schema_id"), data.get("version")) != (sid, entry.get("version")):
            missing.append(f"{sid} 檔內版號與登記冊不同")
            continue
        loaded[sid] = data
    for sid in NEED:
        if sid not in loaded:
            missing.append(f"{sid} 未載入")
    if missing:
        raise FileNotFoundError(" · ".join(missing))
    return loaded


def _pad(value) -> str:
    return f"{int(value):02d}"


def _valid(year: int, month: int, day: int) -> bool:
    try:
        return datetime(year, month, day, tzinfo=timezone.utc).date().isoformat() == f"{year:04d}-{month:02d}-{day:02d}"
    except ValueError:
        return False


def _covers(source: str, text: str) -> bool:
    try:
        return re.fullmatch(source, text, re.I) is not None
    except re.error:
        return False


def _forms(text: str) -> list[str]:
    upper = re.sub(r"\s+", " ", text.upper())
    return [text] if text == upper else [text, upper]


def _ticker_specs(books: dict) -> list[dict]:
    specs = []

    def push(sid, ver, slot, label, source):
        if isinstance(source, str) and source.startswith("^"):
            specs.append({"schemaId": sid, "version": ver, "slot": slot, "label": label, "grain": "CODE"})

    date = books["VRN_Integrated_DateTicker_Regex_SSOT"]
    local = date["TW_TICKER_REGEX"]
    for group, block in (("TW_TICKER", local["TW_TICKER"]), ("TW_YF_TICKER", local["TW_YF_TICKER"]), ("TW_BB_TICKER", local["TW_BB_TICKER"])):
        for name, source in block.items():
            if name in ("platform", "description"):
                continue
            label = "stock" if name == "stock_only" else "unified" if name == "unified_regex" else name
            push(date["schema_id"], date["version"], f"{group}.{name}", label, source)
    master = books["VRN_Master_SSOT_By_Category"]
    cat2 = master["categories"]["2_TW_TICKER_REGEX"]
    for name, source in cat2["by_security_type"].items():
        push(master["schema_id"], master["version"], f"2_TW_TICKER_REGEX.by_security_type.{name}", name, source)
    for name, source in cat2["unified_with_etf"].items():
        push(master["schema_id"], master["version"], f"2_TW_TICKER_REGEX.unified_with_etf.{name}", "unified", source)
    for name, source in master["categories"]["3_ETF_IDENTIFICATION"]["rules"].items():
        push(master["schema_id"], master["version"], f"3_ETF_IDENTIFICATION.rules.{name}", name, source)
    return specs


def _refine(text: str, label: str) -> tuple[str, str, bool]:
    if label == "FISCAL_YEAR":
        return ("QUARTER" if re.search(r"[QHqh][1-4]", text) else "YEAR"), text, True
    if label == "PARTIAL_DATE":
        month = re.fullmatch(r"(\d{4})[-/](\d{2})", text)
        if not month:
            return "MONTH", text, False
        value = int(month.group(2))
        return "MONTH", f"{month.group(1)}-{_pad(value)}", 1 <= value <= 12
    if label == "RO_ERA":
        roc = re.fullmatch(r"民國\s?(\d{1,3})\s?年(?:\s?(\d{1,2})\s?月(?:\s?(\d{1,2})\s?日)?)?", text)
        if not roc:
            return "DAY", text, False
        year = int(roc.group(1)) + 1911
        if not roc.group(2):
            return "YEAR", str(year), True
        if not roc.group(3):
            return "MONTH", f"{year}-{_pad(roc.group(2))}", 1 <= int(roc.group(2)) <= 12
        ok = _valid(year, int(roc.group(2)), int(roc.group(3)))
        shown = f"{year}-{_pad(roc.group(2))}-{_pad(roc.group(3))}" if ok else text
        return "DAY", shown, ok
    if label == "PURE_DIGITAL":
        if re.fullmatch(r"\d{8}", text):
            year, month, day = int(text[:4]), int(text[4:6]), int(text[6:8])
            ok = _valid(year, month, day)
            return "DAY", (f"{year}-{_pad(month)}-{_pad(day)}" if ok else text), ok
        if re.fullmatch(r"\d{7}", text):
            year, month, day = int(text[:3]) + 1911, int(text[3:5]), int(text[5:7])
            ok = _valid(year, month, day)
            return "DAY", (f"{year}-{_pad(month)}-{_pad(day)}" if ok else text), ok
        return "RAW", text, False
    if label in ("STANDARD_DIGITAL", "STRICT_DATE_LEAP", "ENGLISH_DATE"):
        ymd = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
        if not ymd:
            return "DAY", text, label == "ENGLISH_DATE"
        ok = _valid(int(ymd.group(1)), int(ymd.group(2)), int(ymd.group(3)))
        shown = f"{ymd.group(1)}-{_pad(ymd.group(2))}-{_pad(ymd.group(3))}" if ok else text
        return "DAY", shown, ok
    return "DAY", text, True


def resolve_probe(raw: str, books: dict) -> dict:
    text = raw.strip()
    if not text:
        return {"input": text, "lamp": "UNMAPPED", "canonical": "UNMAPPED", "grain": "—", "note": "空字串不對。", "readings": []}
    readings = []
    for spec in _ticker_specs(books):
        source = _source(books, spec)
        if source and any(_covers(source, form) for form in _forms(text)):
            readings.append(spec)
    date = books["VRN_Integrated_DateTicker_Regex_SSOT"]
    date_hits = []
    for name, source in date["DATE_REGEX"].items():
        if not _covers(source, text):
            continue
        grain, shown, valid = _refine(text, name)
        row = {"schemaId": date["schema_id"], "version": date["version"], "slot": f"DATE_REGEX.{name}", "label": name, "grain": grain, "shown": shown, "valid": valid}
        date_hits.append(row)
        readings.append(row)
    formulas = books["VRN_Financial_Accounts_Formulas_SSOT"]
    keys = {}
    for section in FORMULA_SECTIONS:
        for key, expr in formulas[section].items():
            keys[key] = (section, expr)
    key = re.sub(r"[\s-]+", "_", text.lower())
    formula = keys.get(key)
    division = books["VRN_Accounting_Regex_Validation_SSOT"]["validation_methods"]["DIVISION"]
    division_hit = next((name for name in division if name.lower() == key), None)
    if formula:
        readings.append({"schemaId": formulas["schema_id"], "version": formulas["version"], "slot": f"formula.{formula[0]}.{key}", "label": key, "grain": "ACCOUNT"})
    if division_hit:
        acct = books["VRN_Accounting_Regex_Validation_SSOT"]
        readings.append({"schemaId": acct["schema_id"], "version": acct["version"], "slot": f"validation_methods.DIVISION.{division_hit}", "label": key, "grain": "ACCOUNT"})

    def specific(row):
        return row["grain"] == "CODE" and "unified" not in row["slot"] and not row["slot"].endswith("any_etf") and row["label"] != "unified"

    specs = [row for row in readings if specific(row)]
    labels = list(dict.fromkeys(row["label"] for row in specs))
    books_hit = list(dict.fromkeys(row["schemaId"] for row in specs))
    umbrellas = list(dict.fromkeys(row["schemaId"] for row in readings if row["grain"] == "CODE" and (row["label"] == "unified" or row["slot"].endswith("any_etf"))))
    if re.fullmatch(r"(19|20)\d{2}", text) and any(row["grain"] == "CODE" for row in readings):
        readings.append({"schemaId": date["schema_id"], "version": date["version"], "slot": "notes.ticker_policy", "label": "calendar_year", "grain": "YEAR"})
        return {"input": text, "lamp": "YELLOW", "canonical": "CONFLICT", "grain": "CODE · YEAR", "readings": readings, "note": "四碼西元年同時是合法個股形。不代選。"}
    if formula or division_hit:
        if any(row["grain"] != "ACCOUNT" for row in readings):
            return {"input": text, "lamp": "YELLOW", "canonical": "CONFLICT", "grain": "ACCOUNT · OTHER", "readings": readings, "note": "同一個字同時撞上科目鍵與別的形。不合併。"}
        expr = formula[1] if formula else division.get(division_hit or "", "")
        if key == "eps":
            return {"input": text, "lamp": "YELLOW", "canonical": "eps", "grain": "ACCOUNT", "readings": readings, "note": f"命中共用公式「{expr}」。冊上只有一條 eps，沒有 basic / diluted。"}
        return {"input": text, "lamp": "GREEN", "canonical": key, "grain": "ACCOUNT", "readings": readings, "note": f"公式 {expr}" if expr else "科目鍵命中。"}
    if len(labels) > 1:
        return {"input": text, "lamp": "YELLOW", "canonical": "CONFLICT", "grain": "CODE", "readings": readings, "note": "分式互相不同意：" + " / ".join(labels) + "。不代選。"}
    if len(labels) == 1:
        attested = len(books_hit) >= 2 or any(item != books_hit[0] for item in umbrellas)
        return {"input": text, "lamp": "GREEN" if attested else "YELLOW", "canonical": labels[0], "grain": "CODE", "readings": readings, "note": "分式一致。" if attested else "只有一本登記冊的分式吃到。不塗綠。"}
    usable = [row for row in date_hits if row["label"] not in ("WEEKDAY", "ENGLISH_MONTH_ONLY")]
    if usable:
        valid = [row for row in usable if row["valid"]]
        chosen = valid or usable
        grains = list(dict.fromkeys(row["grain"] for row in chosen))
        shown = " · ".join(dict.fromkeys(row["shown"] for row in chosen))
        if not valid:
            return {"input": text, "lamp": "YELLOW", "canonical": shown, "grain": " · ".join(grains) or "DAY", "readings": readings, "note": "抽取式吃到了，但日曆不成立。不補成另一天。"}
        if len(grains) > 1:
            return {"input": text, "lamp": "YELLOW", "canonical": "CONFLICT", "grain": " · ".join(grains), "readings": readings, "note": "同一寫法被兩種粒度吃到。不把年月補成一日。"}
        roc = any(row["label"] == "RO_ERA" or (row["label"] == "PURE_DIGITAL" and len(text) == 7) for row in valid)
        note = "民國換算是年數 + 1911。缺日或缺月的不補。" if roc else "時間只採用冊上吃到的粒度。"
        return {"input": text, "lamp": "GREEN", "canonical": shown, "grain": grains[0], "readings": readings, "note": note}
    if umbrellas:
        return {"input": text, "lamp": "YELLOW", "canonical": "unified", "grain": "CODE", "readings": readings, "note": "只有統式吃到，沒有分式。型別不猜。"}
    note = "共用冊沒有這個鍵。不回退到引擎私冊，不填 0。"
    if "eps" in key:
        note = "冊上有鍵 eps，但輸入不是那個鍵。basic / diluted 沒有分列，所以留 UNMAPPED。"
    elif re.fullmatch(r"\dQ\d{2}", text, re.I) or re.fullmatch(r"20\d{2}Q[1-4]", text, re.I):
        note = "這幾本沒有 2Q26 這種季度形。FISCAL_YEAR 要 FY 前綴。"
    elif "年" in text and "月" in text:
        note = "冊上的日期式沒有整句吃到「年月」。不補成該月 1 日。"
    return {"input": text, "lamp": "UNMAPPED", "canonical": "UNMAPPED", "grain": "—", "readings": readings, "note": note}


def _source(books: dict, spec: dict) -> str:
    slot = spec["slot"]
    if slot.startswith("TW_"):
        group, name = slot.split(".", 1)
        return books["VRN_Integrated_DateTicker_Regex_SSOT"]["TW_TICKER_REGEX"][group][name]
    if slot.startswith("2_TW_TICKER_REGEX.by_security_type."):
        return books["VRN_Master_SSOT_By_Category"]["categories"]["2_TW_TICKER_REGEX"]["by_security_type"][slot.rsplit(".", 1)[-1]]
    if slot.startswith("2_TW_TICKER_REGEX.unified_with_etf."):
        return books["VRN_Master_SSOT_By_Category"]["categories"]["2_TW_TICKER_REGEX"]["unified_with_etf"][slot.rsplit(".", 1)[-1]]
    if slot.startswith("3_ETF_IDENTIFICATION.rules."):
        return books["VRN_Master_SSOT_By_Category"]["categories"]["3_ETF_IDENTIFICATION"]["rules"][slot.rsplit(".", 1)[-1]]
    return ""


def selftest(via: Path = VIA) -> int:
    books = load_books(via)
    failed = 0
    for text, lamp, canonical in CASES:
        got = resolve_probe(text, books)
        if (got["lamp"], got["canonical"]) != (lamp, canonical):
            failed += 1
            print(f"  [FAIL] {text} · {got['lamp']} {got['canonical']} · 要 {lamp} {canonical}", flush=True)
        else:
            print(f"  [OK] {text} · {lamp} · {canonical}", flush=True)
    print(f"[selftest] {'GREEN' if failed == 0 else 'RED'} · {len(CASES) - failed}/{len(CASES)} · {ENGINE}", flush=True)
    return 0 if failed == 0 else 1


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "help"):
        print(__doc__)
        return 0
    if args[0] in ("--selftest", "selftest"):
        return selftest()
    if args[0] == "probe" and len(args) > 1:
        got = resolve_probe(" ".join(args[1:]), load_books())
        print(f"{got['lamp']}\t{got['canonical']}\t{got['grain']}\t{got['note']}")
        return 0 if got["lamp"] != "UNMAPPED" else 2
    print("[RED] 動詞：probe <文字> · --selftest")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
