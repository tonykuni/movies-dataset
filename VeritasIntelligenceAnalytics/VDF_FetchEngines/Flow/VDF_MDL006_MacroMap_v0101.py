#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VDF_MDL006_MacroMap v0101 — 總經同一概念多來源。不丟列。

FRED、AKShare、央行可以指到同一個概念。
單位族相同才可比數字。CPI 指數和年增率只掛在同一概念，不互減。
對照表沒有的系列留 UNMAPPED，不刪、不填 0。

  python3 VDF_MDL006_MacroMap_v0101.py --selftest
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
from pathlib import Path


def _load_book():
    here = Path(__file__).resolve().parent
    for folder in (here, *here.parents):
        candidate = folder / "VDF_MacroFieldMap_SSOT_v0100.json"
        if candidate.is_file():
            return json.loads(candidate.read_text(encoding="utf-8"))
    raise FileNotFoundError("VDF_MacroFieldMap_SSOT_v0100.json")


BOOK = _load_book()


def _index(book):
    found = {}
    for row in book["concepts"]:
        found[(row["source"], row["ticker"])] = row
    return found


def month_of(day):
    text = str(day or "")
    return text[:7] if len(text) >= 7 else ""


def map_rows(rows, book=None):
    book = book or BOOK
    index = _index(book)
    out = []
    for row in rows:
        source = str(row.get("source") or "")
        ticker = str(row.get("ticker") or "")
        spec = index.get((source, ticker))
        out.append({
            "date": str(row.get("date") or "")[:10],
            "month": month_of(row.get("date")),
            "concept": spec["concept"] if spec else "UNMAPPED",
            "unit_family": spec["unit_family"] if spec else "",
            "source": source,
            "ticker": ticker,
            "name": row.get("name") or "",
            "value": row.get("value"),
            "country": row.get("country") or "",
        })
    return out


def shift_month(month, delta):
    year, mon = (int(part) for part in month.split("-"))
    mon += delta
    year += (mon - 1) // 12
    mon = (mon - 1) % 12 + 1
    return f"{year:04d}-{mon:02d}"


def derive_yoy(mapped, book=None):
    """指數年增率 = (本期 / 十二個月前 - 1) × 100。沒有十二個月前就不算，不填 0。"""
    book = book or BOOK
    yoy_ok = {
        (row["concept"], row["source"])
        for row in book["concepts"]
        if row["unit_family"] == "yoy_percent"
    }
    levels = {}
    for row in mapped:
        if row["unit_family"] == "index" and row["value"] not in (None, 0) and row["month"]:
            levels[(row["concept"], row["source"], row["month"])] = row
    extra = []
    for (concept, source, month), row in levels.items():
        if (concept, source) not in yoy_ok:
            continue
        prev = levels.get((concept, source, shift_month(month, -12)))
        if prev is None:
            continue
        extra.append({
            "date": row["date"],
            "month": month,
            "concept": concept,
            "unit_family": "yoy_percent",
            "source": source,
            "ticker": row["ticker"] + "__YOY",
            "name": (row.get("name") or row["ticker"]) + " 年增率",
            "value": (row["value"] / prev["value"] - 1.0) * 100.0,
            "country": row.get("country") or "",
            "derived": True,
        })
    return mapped + extra


def compare(mapped, book=None, tol=0.15):
    """同一概念、同一月、同一單位族、對照表裡的兩個來源才比。缺一方是 ABSENT，不是 0。"""
    book = book or BOOK
    declared = {}
    for spec in book["concepts"]:
        declared.setdefault((spec["concept"], spec["unit_family"]), set()).add(spec["source"])
    have = {}
    for row in mapped:
        if row["concept"] == "UNMAPPED" or row["value"] is None or not row["month"]:
            continue
        have[(row["concept"], row["month"], row["unit_family"], row["source"])] = row
    verdicts = []
    seen = set()
    for (concept, month, family, source), row in have.items():
        for peer in sorted(declared.get((concept, family), set()) - {source}):
            mark = (concept, month, family, tuple(sorted((source, peer))))
            if mark in seen:
                continue
            seen.add(mark)
            other = have.get((concept, month, family, peer))
            if other is None:
                verdicts.append({
                    "concept": concept, "month": month, "unit_family": family,
                    "left": source, "right": peer, "state": "ABSENT", "gap": None,
                })
                continue
            gap = row["value"] - other["value"]
            verdicts.append({
                "concept": concept, "month": month, "unit_family": family,
                "left": source, "right": peer,
                "state": "OK" if abs(gap) <= tol else "CHECK",
                "gap": gap,
            })
    return verdicts


def month_range(start, end):
    year, month = (int(part) for part in start.split("-"))
    end_year, end_month = (int(part) for part in end.split("-"))
    out = []
    while (year, month) <= (end_year, end_month):
        out.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            month = 1
            year += 1
    return out


def yoy_window(mapped, start, end, tol=0.15):
    """區間內每個月都有一列。指數缺失或沒有十二個月前，年增率留空，不跳月。"""
    derived = {row["month"]: row for row in derive_yoy(mapped) if row.get("derived")}
    index = {
        row["month"]: row
        for row in mapped
        if row.get("unit_family") == "index" and row.get("ticker") == "CPIAUCSL" and row.get("value") is not None
    }
    peers = {
        row["month"]: row
        for row in mapped
        if row.get("source") == "AKSHARE" and row.get("unit_family") == "yoy_percent" and row.get("value") is not None
    }
    out = []
    for month in month_range(start, end):
        level = index.get(month)
        yoy = derived.get(month)
        peer = peers.get(month)
        gap = None
        if level is None:
            state, value = "MISSING_INDEX", None
        elif yoy is None:
            state, value = "NO_LAG", None
        else:
            value = yoy["value"]
            if peer is None:
                state = "ABSENT"
            else:
                gap = value - peer["value"]
                state = "OK" if abs(gap) <= tol else "CHECK"
        out.append({
            "month": month,
            "index": None if level is None else level["value"],
            "yoy": value,
            "peer": None if peer is None else peer["value"],
            "gap": gap,
            "state": state,
        })
    return out
    left = [(r.get("source"), r.get("ticker"), str(r.get("date") or "")[:10]) for r in src_rows]
    right = {(r["source"], r["ticker"], r["date"]) for r in mapped}
    return [item for item in left if item not in right]


def accounted(src_rows, mapped):
    left = [(r.get("source"), r.get("ticker"), str(r.get("date") or "")[:10]) for r in src_rows]
    right = {(r["source"], r["ticker"], r["date"]) for r in mapped}
    return [item for item in left if item not in right]


def selftest():
    ok = []

    def chk(name, cond):
        ok.append(bool(cond))
        print(("OK " if cond else "FAIL ") + name)

    rows = [
        {"date": "2026-09-01", "source": "FRED", "ticker": "UNRATE", "value": 4.2, "name": "美國失業率"},
        {"date": "2026-09-01", "source": "AKSHARE", "ticker": "macro_usa_unemployment_rate__今值", "value": 4.5, "name": "今值"},
        {"date": "2026-09-01", "source": "FRED", "ticker": "CPIAUCSL", "value": 321.0, "name": "美國 CPI"},
        {"date": "2026-09-01", "source": "AKSHARE", "ticker": "macro_usa_cpi_yoy__今值", "value": 2.6, "name": "今值"},
        {"date": "2026-09-01", "source": "FRED", "ticker": "WALCL", "value": 6500000, "name": "聯準會總資產"},
        {"date": "2026-09-01", "source": "FRED", "ticker": "FEDFUNDS", "value": 4.22, "name": "有效聯邦基金利率"},
    ]
    mapped = map_rows(rows)
    by = {(r["source"], r["ticker"]): r for r in mapped}
    chk("unemployment shares one concept and one unit family",
        by[("FRED", "UNRATE")]["concept"] == by[("AKSHARE", "macro_usa_unemployment_rate__今值")]["concept"] == "US_UNEMPLOYMENT"
        and by[("FRED", "UNRATE")]["unit_family"] == "percent")
    chk("CPI index and yoy stay different families",
        by[("FRED", "CPIAUCSL")]["concept"] == "US_CPI"
        and by[("FRED", "CPIAUCSL")]["unit_family"] != by[("AKSHARE", "macro_usa_cpi_yoy__今值")]["unit_family"])
    chk("unknown series is kept as UNMAPPED", by[("FRED", "WALCL")]["concept"] == "UNMAPPED")
    chk("every input row is still present", accounted(rows, mapped) == [])
    verdicts = {(v["concept"], v["unit_family"]): v for v in compare(derive_yoy(mapped), tol=0.15)}
    chk("same-family gap is CHECK not dropped", verdicts[("US_UNEMPLOYMENT", "percent")]["state"] == "CHECK")
    chk("raw CPI index is not subtracted", ("US_CPI", "index") not in verdicts)
    chk("CPI yoy without a 12-month lag is ABSENT", verdicts[("US_CPI", "yoy_percent")]["state"] == "ABSENT")
    history = []
    for month, level in (("2025-09", 100.0), ("2026-09", 103.0)):
        history.append({"date": month + "-01", "source": "FRED", "ticker": "CPIAUCSL", "value": level, "name": "美國 CPI"})
    history.append({"date": "2026-09-01", "source": "AKSHARE", "ticker": "macro_usa_cpi_yoy__今值", "value": 3.1, "name": "今值"})
    derived = [row for row in derive_yoy(map_rows(history)) if row.get("derived")]
    yoy_verdict = {(v["concept"], v["unit_family"]): v for v in compare(derive_yoy(map_rows(history)), tol=0.15)}
    chk("FRED CPI index becomes 3.0 percent yoy", len(derived) == 1 and abs(derived[0]["value"] - 3.0) < 1e-9)
    chk("derived yoy against AKShare is OK", yoy_verdict[("US_CPI", "yoy_percent")]["state"] == "OK")
    chk("missing peer is ABSENT, not zero", any(v["concept"] == "US_POLICY_RATE" and v["state"] == "ABSENT" for v in compare(mapped)))
    hole = []
    for month, level in (("2024-10", 315.631), ("2025-09", 324.245), ("2025-11", 325.063), ("2026-09", 336.298), ("2026-10", 337.476)):
        hole.append({"date": month + "-01", "source": "FRED", "ticker": "CPIAUCSL", "value": level, "name": "美國 CPI"})
    window = yoy_window(map_rows(hole), "2025-09", "2026-10")
    by_month = {row["month"]: row for row in window}
    chk("every month in the window is present", [row["month"] for row in window] == month_range("2025-09", "2026-10"))
    chk("missing index stays in the window with no yoy", by_month["2025-10"]["state"] == "MISSING_INDEX" and by_month["2025-10"]["yoy"] is None)
    chk("next October is not invented", by_month["2026-10"]["state"] == "NO_LAG" and by_month["2026-10"]["index"] == 337.476)
    print(f"{sum(ok)}/{len(ok)}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
