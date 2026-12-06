"""主動式台股 ETF 清單。每次從證交所主檔重建，不用手寫代號。"""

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
from datetime import date, timedelta
from pathlib import Path

from tw_quote import MASTER, _get, fetch_tw_etf_feed


def diff_codes(previous, current):
    old = set(previous or [])
    new = set(current or [])
    return sorted(new - old), sorted(old - new)


def roc_to_iso(text):
    digits = "".join(ch for ch in str(text or "") if ch.isdigit())
    if len(digits) != 7:
        return None
    year = int(digits[:3]) + 1911
    return date(year, int(digits[3:5]), int(digits[5:])).isoformat()


def _rows(master):
    domestic = []
    other_a = []
    for row in master:
        code = str(row.get("基金代號") or "").strip().upper()
        if not code.endswith("A"):
            continue
        item = {
            "etf": code,
            "name": row.get("基金簡稱") or "",
            "kind": row.get("基金類型") or "",
            "listed": roc_to_iso(row.get("上市日期")),
            "has_foreign": row.get("是否包含國外成分股") or "",
        }
        if "國內成分" in item["kind"]:
            domestic.append(item)
        else:
            other_a.append(item)
    return domestic, other_a


def load_state(path):
    file = Path(path)
    if not file.exists():
        return {"codes": []}
    return json.loads(file.read_text(encoding="utf-8"))


def refresh_universe(state_path, today=None):
    master = json.loads(_get(MASTER))
    domestic, other_a = _rows(master)
    feed_codes = {row["etf"] for row in fetch_tw_etf_feed()}
    domestic_codes = [row["etf"] for row in domestic]
    master_a = set(domestic_codes) | {row["etf"] for row in other_a}
    added, removed = diff_codes(load_state(state_path).get("codes"), domestic_codes)
    feed_a = {code for code in feed_codes if str(code).endswith("A")}
    unknown = sorted(feed_a - master_a)
    not_quoting = sorted(set(domestic_codes) - feed_codes)
    anchor = today or date.today()
    cutoff = (anchor - timedelta(days=14)).isoformat()
    recent = [
        {"etf": row["etf"], "name": row["name"], "listed": row["listed"]}
        for row in domestic
        if row["listed"] and row["listed"] >= cutoff
    ]
    names = {row["etf"]: row["name"] for row in domestic}
    state = {
        "source": MASTER,
        "asof": anchor.isoformat(),
        "codes": domestic_codes,
        "added": added,
        "removed": removed,
        "added_names": {code: names.get(code, "") for code in added},
        "recent_listings": recent,
        "unknown_on_feed": unknown,
        "not_quoting": not_quoting,
        "overseas_active_a": [row["etf"] for row in other_a],
        "pass": not unknown,
    }
    Path(state_path).parent.mkdir(parents=True, exist_ok=True)
    Path(state_path).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    return state, domestic
