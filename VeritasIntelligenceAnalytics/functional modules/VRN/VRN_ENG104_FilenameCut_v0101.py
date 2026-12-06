#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_ENG104_FilenameCut v0101 — thin tail (v0100 untouched): cut a report filename, then confirm what each piece is.

Operator orders 2026-12-03 (VRN-REQ041 · VCGC-REQ339):
  ① Cut the filename where Chinese / English / digits / punctuation meet → separate Chinese runs, English runs, digit runs
     (full-width folded to half-width first, so ２３３０ is 2330).
  ② Four digits = Taiwan stock code; longer digits are usually a date. A longer run that is not a date but is a listed code
     (ETF) is a code. A year-like four-digit code only counts when a name token confirms it; otherwise it is YEAR.
  ③ Code → Chinese / English names: --names file · VDF's stock list file (read-only) · VDF's list engine VDF_MDL009 tail
     collect() + its fetch_json_v0100 on the two basic-data URLs for the English short name (TWSE 英文簡稱 · TPEx Symbol)
     · Yahoo shortName (yfinance, --yf, behind VIA_NET_CONSENT). No source → GRAY, never guessed.
  ④ A Chinese / English run is the company when it partly equals that code's name (one contains the other); a whole-name
     match beats a broker alias inside it; partial + broker = CONFLICT (both listed); a run naming another code is reported.
  ⑤ Otherwise a broker: hub broker synonym book → broker code; past VRN output rows → how often seen.
  ⑥ Generic report words (個股報告 · Update …) and market suffixes (TT · TW · TWO) are DOC_WORD / SUFFIX, not unexplained.
Logic in JSON, engine in py: every threshold, word list, field map, source order and output name is read from the newest
registry/VRN_FilenameIdentity_Rules_v####.json (missing book = fail closed). The methods proven so far are listed in that book.
Output data = parquet (files + parts, dated and _latest); DuckDB only holds views over the parquet; every run appends one
line to the JSONL success ledger; the JSON summary carries counts only. Other formats are a separate conversion step.
VRN-own engine: no VCGC import. VDF is only read (its list file, or its engine's functions); VDF missing = GRAY, not a crash.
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
# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(操作員 2026-11-25「網路工具也要強制加入」;從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
VIA_NET_TOOL_PATH = None
try:
    import os as _nb_os
    from pathlib import Path as _nb_Path
    _nb_roots = [_nb_Path(__file__).resolve(), _nb_Path.cwd().resolve()]
    if _nb_os.environ.get("VIA_REPO"):
        _nb_roots.append(_nb_Path(_nb_os.environ["VIA_REPO"]).resolve())
    for _nb_r in _nb_roots:
        for _nb_q in (_nb_r, *_nb_r.parents):
            for _nb_dir in (_nb_q / "supportive modules" / "network", _nb_q / "VeritasIntelligenceAnalytics" / "supportive modules" / "network"):
                _nb_hits = sorted(_nb_dir.glob("via_net_unified_v*.py")) if _nb_dir.is_dir() else []
                if _nb_hits:
                    VIA_NET_TOOL_PATH = str(_nb_hits[-1])
                    break
            if VIA_NET_TOOL_PATH:
                break
        if VIA_NET_TOOL_PATH:
            break
except Exception:  # noqa: BLE001
    VIA_NET_TOOL_PATH = None


def _via_net():
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT:載入不出網,真的連線才看閘);缺席回 None(誠實)"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        _nb_spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        _nb_mod = _nb_ilu.module_from_spec(_nb_spec)
        _nb_spec.loader.exec_module(_nb_mod)
        return _nb_mod
    except Exception:  # noqa: BLE001
        return None
# ===== [VIA:NET-BRIDGE:END] =====

import csv
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

STEM = "VRN_ENG104_FilenameCut"
VERSION = "v0101"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve().parent
VIA = HERE.parent.parent
RULES_STEM = "VRN_FilenameIdentity_Rules"
RULES_DIR = HERE / "registry"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + VERSION, PRIOR_PATH)
P = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = P
_spec.loader.exec_module(P)


def __getattr__(name):  # TAILAPI: names this tail does not override come from the prior version
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(P, name)


# ---------- rule book (logic in JSON) ----------
_STATE: dict = {"rules": None, "rules_path": None, "hub": None}
_NOTES: list = []


def rules_path(folder: Path | None = None) -> Path | None:
    rx = re.compile(r"^" + re.escape(RULES_STEM) + r"_v(\d{4})\.json$")
    hits = [p for p in Path(folder or RULES_DIR).glob(RULES_STEM + "_v*.json") if rx.match(p.name)]
    return max(hits, key=lambda p: int(rx.match(p.name).group(1))) if hits else None


def use_rules(folder: Path | None = None) -> dict:
    """Load the newest rule book (fail closed: no book = RuntimeError, nothing is guessed)."""
    p = rules_path(folder)
    if p is None:
        raise RuntimeError(f"{RULES_STEM}_v####.json missing in {folder or RULES_DIR} (fail closed)")
    _STATE["rules"] = json.loads(p.read_text(encoding="utf-8"))
    _STATE["rules_path"] = p
    return _STATE["rules"]


def R() -> dict:
    return _STATE["rules"] if _STATE["rules"] is not None else use_rules()


def hub():
    if _STATE["hub"] is None:
        _STATE["hub"] = P._hub()
    return _STATE["hub"]


def _rel(s: str) -> Path:
    return VIA / s


# ---------- ① cut ----------
def _kind(ch: str) -> str:
    o = ord(ch)
    for lo, hi in R()["cut"]["cjk_ranges"]:
        if int(lo, 16) <= o <= int(hi, 16):
            return "C"
    if ch.isascii() and ch.isalpha():
        return "E"
    if ch.isascii() and ch.isdigit():
        return "N"
    return "S"


def _stem(name: str) -> str:
    text = unicodedata.normalize(R()["cut"]["normalize"], str(name or "")).strip()
    m = re.search(r"\.([A-Za-z0-9]{1,%d})$" % int(R()["cut"]["strip_extension_max_len"]), text)
    return text[: m.start()].strip() if m and not m.group(1).isdigit() else text


def cut(name: str) -> list[str]:
    """Full-width folded, then cut at every Chinese / English / digit / punctuation boundary."""
    parts, buf, prev = [], [], ""
    for ch in _stem(name):
        k = _kind(ch)
        if k == "S":
            if buf:
                parts.append("".join(buf))
            buf, prev = [], ""
            continue
        if prev and k != prev:
            parts.append("".join(buf))
            buf = []
        buf.append(ch)
        prev = k
    if buf:
        parts.append("".join(buf))
    return [x for x in parts if x]


def cut_kinds(name: str) -> list[dict]:
    return [{"text": t, "kind": _kind(t[0])} for t in cut(name)]


# ---------- ③ names: code → {zh, en, en_yf, market} ----------
def _read_rows(p: Path) -> list:
    try:
        if p.suffix == ".parquet":
            import pandas as pd
            return pd.read_parquet(p).to_dict("records")
        if p.suffix == ".csv":
            with open(p, encoding="utf-8-sig", newline="") as fh:
                return list(csv.DictReader(fh))
        if p.suffix == ".json":
            d = json.loads(p.read_text(encoding="utf-8-sig"))
            return d if isinstance(d, list) else list(d.get("rows") or d.get("stocks") or [])
    except Exception as exc:  # noqa: BLE001 — unreadable source = no rows; the reason is kept in the note
        _NOTES.append(f"{p.name}: {type(exc).__name__}")
    return []


def _first(r: dict, fields) -> str:
    return next((str(r.get(f)).strip() for f in fields if r.get(f) not in (None, "")), "")


def _table_from_rows(rows) -> dict:
    ns = R()["name_sources"]
    out = {}
    for r in rows or []:
        code = re.sub(r"\.(TW|TWO)$", "", _first(r, ns["code_fields"]).upper())
        if code:
            out[code] = {"zh": _first(r, ns["zh_fields"]), "en": _first(r, ns["en_fields"]), "en_yf": "",
                         "market": str(r.get(ns["market_field"]) or "").strip()}
    return out


def _vdf_engine():
    hits = [p for p in VIA.glob(R()["name_sources"]["vdf_engine_glob"]) if re.search(r"_v\d{4}$", p.stem)]
    if not hits:
        return None
    tail = max(hits, key=_vnum)
    spec = importlib.util.spec_from_file_location("vrn104_vdf_mdl009_" + tail.stem[-5:], tail)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _en_names(mod) -> dict:
    """{code: English short name} through VDF's own fetch_json_v0100 on its basic-data URLs (collect keeps only the Chinese
    short name). Closed gate / missing function = empty, reason kept."""
    out, src, fj = {}, getattr(mod, "SRC", None) or {}, getattr(mod, "fetch_json_v0100", None)
    for spec in R()["name_sources"]["en_from_vdf_basic"]:
        key = spec["src"]
        if fj is None or not src.get(key):
            _NOTES.append(f"{key} english names: no VDF fetch function / URL")
            continue
        st, data = fj(src[key])
        if st != "OK":
            _NOTES.append(f"{key} english names: {st}")
            continue
        for r in data or []:
            code, en = _first(r, spec["code"]), unicodedata.normalize("NFKC", _first(r, spec["en"])).strip()
            if code and en:
                out[code] = en
    return out


def load_names(names_file: str | None = None, vdf_dir: str | Path | None = None, fetch: bool = False,
               engine=None) -> tuple[dict, str]:
    """(table, source) in the rule book's order: --names file → VDF stock list file → VDF list engine (fetch=True). Empty = GRAY."""
    ns = R()["name_sources"]
    if names_file:
        t = _table_from_rows(_read_rows(Path(names_file)))
        if t:
            return t, f"file:{Path(names_file).name}"
    d = Path(vdf_dir) if vdf_dir else _rel(ns["vdf_dir_default"])
    lists = sorted((d / ns["vdf_list_dir"]).glob(ns["vdf_list_glob"])) if d.is_dir() else []
    latest = [p for p in lists if p.stem.endswith("_latest")] or lists[-1:]
    if latest:
        t = _table_from_rows(_read_rows(latest[-1]))
        if t:
            return t, f"vdf_list:{latest[-1].name}"
    if fetch:
        try:
            mod = engine if engine is not None else _vdf_engine()
        except Exception as exc:  # noqa: BLE001 — VDF missing or broken = no source (system independence), reason kept
            mod = None
            _NOTES.append(f"VDF_MDL009 load: {type(exc).__name__}")
        if mod is not None:
            got = mod.collect(datetime.now(timezone.utc).date().isoformat())
            rows, states = got[0], got[2] if len(got) > 2 else {}
            t = _table_from_rows(rows)
            if t:
                if not any(v["en"] for v in t.values()):
                    for c, en in _en_names(mod).items():
                        if c in t and not t[c]["en"]:
                            t[c]["en"] = en
                return t, "vdf_engine:VDF_MDL009.collect" + ("+en" if any(v["en"] for v in t.values()) else "")
            _NOTES.append("VDF_MDL009.collect: no rows · " + ",".join(f"{k}={v}" for k, v in sorted((states or {}).items())))
    return {}, ""


def add_yf_names(table: dict, codes, yf_mod=None) -> int:
    """Yahoo shortName → table[code]['en_yf'] for codes seen in the filenames. Gate closed / net tool absent / yfinance
    missing = 0 calls, reason kept. Returns how many names were filled."""
    yc = R()["name_sources"]["yfinance"]
    if any(os.environ.get(k) != v for k, v in yc["gate_env"].items()):
        _NOTES.append("yfinance: consent gate closed")
        return 0
    if _via_net() is None:
        _NOTES.append("yfinance: locked network tool absent")
        return 0
    if yf_mod is None:
        try:
            import yfinance as yf_mod
        except ImportError:
            _NOTES.append("yfinance: not installed in this environment")
            return 0
    filled, calls, errs = 0, 0, Counter()
    for c in sorted(set(codes)):
        e = table.get(c)
        if not e or e.get("en_yf") or calls >= int(yc["max_calls_per_run"]):
            continue
        sym = c + yc["suffix"].get(e.get("market") or "", ".TW")
        calls += 1
        try:
            sn = str((yf_mod.Ticker(sym).get_info() or {}).get(yc["field"]) or "").strip()
        except Exception as exc:  # noqa: BLE001 — one symbol failing does not stop the run; counted per error type
            errs[type(exc).__name__] += 1
            continue
        if sn:
            e["en_yf"] = unicodedata.normalize("NFKC", sn)
            filled += 1
    _NOTES.append(f"yfinance: calls {calls} · filled {filled}" + (f" · errors {dict(errs)}" if errs else ""))
    return filled


# ---------- ⑤ past broker records ----------
def load_history(files=None) -> dict:
    """{broker code: times seen} from past VRN output rows (read-only). Missing files = empty."""
    h, keys, seen = hub(), R()["history"]["broker_keys"], {}

    def walk(x):
        if isinstance(x, dict):
            for k in keys:
                v = str(x.get(k) or "").strip()
                if v:
                    canon = (h.broker_of(v) or ("", ""))[0] or v.upper()
                    seen[canon] = seen.get(canon, 0) + 1
                    break
            for v in x.values():
                if isinstance(v, (list, dict)):
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for f in files if files is not None else [_rel(s) for s in R()["history"]["files"]]:
        p = Path(f)
        if p.is_file():
            try:
                walk(json.loads(p.read_text(encoding="utf-8-sig")))
            except (OSError, ValueError) as exc:
                _NOTES.append(f"{p.name}: {type(exc).__name__}")
    return seen


# ---------- ④ partial name match ----------
def _norm(s: str, en: bool) -> str:
    nm = R()["name_match"]
    t = unicodedata.normalize("NFKC", str(s or "")).upper()
    if en:
        words = re.findall(r"[A-Z0-9]+", t)
        while len(words) > 1 and words[-1] in nm["en_suffix"]:
            words = words[:-1]
        return "".join(words)
    t = re.sub(r"[^\w]", "", t).replace("_", "")
    for suf in nm["zh_suffix"]:
        if t.endswith(suf) and len(t) - len(suf) >= 2:
            t = t[: -len(suf)]
    return t


def name_hit(token: str, entry: dict) -> str:
    """'' or which name field matched: one contains the other after normalising (局部相同)."""
    nm, en = R()["name_match"], token.isascii()
    tok = _norm(token, en)
    if len(tok) < int(nm["min_len_en"] if en else nm["min_len_zh"]):
        return ""
    for field in nm["en_fields"] if en else nm["zh_fields"]:
        name = _norm(entry.get(field) or "", field != "zh")
        if name and (tok in name or name in tok):
            return field
    return ""


def name_exact(token: str, entry: dict) -> bool:
    """The run is the whole name (after normalising) — stronger than a broker alias found inside it (元大金 · 國泰…)."""
    nm, en = R()["name_match"], token.isascii()
    tok = _norm(token, en)
    return bool(tok) and any(tok == _norm(entry.get(f) or "", f != "zh") for f in (nm["en_fields"] if en else nm["zh_fields"]))


def doc_word(token: str) -> str:
    dw = R()["doc_words"]
    up = unicodedata.normalize("NFKC", token).upper()
    if up in dw["market_suffix"]:
        return "SUFFIX"
    if token.isascii():
        return "DOC_WORD" if up in dw["en"] else ""
    if token in dw["zh"] or (dw.get("zh_contains") and any(w in token for w in dw["zh"])):
        return "DOC_WORD"
    return ""


# ---------- ②④⑤⑥ read one filename ----------
def read_name(name: str, names: dict | None = None, history: dict | None = None, source: str = "") -> dict:
    h, rd, nm = hub(), R()["digits"], R()["name_match"]
    names = names or {}
    parts = cut_kinds(name)
    for p in parts:
        t, k = p["text"], p["kind"]
        if k == "N":
            if len(t) == int(rd["ticker_len"]) and (h.ticker_platform(t) or {}).get("canonical"):
                p.update(role="TICKER", code=t, year_like=bool(h.parse_year_any(t)))
                continue
            if len(t) >= int(rd["date_min_len"]):
                found = h.parse_date_any(t) or {}
                if found.get("iso"):
                    p.update(role="DATE", iso=found["iso"], gran=found.get("gran"))
                    continue
                if rd["long_digits_listed_code_is_ticker"] and t in names:
                    p.update(role="TICKER", code=t, year_like=False)
                    continue
            p["role"] = "NUMBER"
            continue
        p["role"] = "TEXT"
    codes = [p["code"] for p in parts if p.get("role") == "TICKER"]
    company_tokens: dict = {c: [] for c in codes}
    for p in parts:
        if p["role"] != "TEXT":
            continue
        t = p["text"]
        own = [(c, name_hit(t, names[c])) for c in codes if c in names]
        own = [(c, f) for c, f in own if f]
        canon, how = h.broker_of(t) or ("", "")
        if own and canon and nm["whole_name_beats_broker_alias"] and any(name_exact(t, names[c]) for c, _ in own):
            p.update(role="COMPANY", code=own[0][0], matched=own[0][1], broker_also=canon)
            for c, _ in own:
                company_tokens[c].append(t)
        elif own and canon:
            p.update(role="CONFLICT", company_of=[c for c, _ in own], broker=canon)
        elif own:
            p.update(role="COMPANY", code=own[0][0], matched=own[0][1])
            for c, _ in own:
                company_tokens[c].append(t)
        elif canon:
            p.update(role="BROKER", canon=canon, how=how, seen=int((history or {}).get(canon, 0)))
        elif doc_word(t):
            p["role"] = doc_word(t)
        else:
            other = [c for c, e in names.items() if c not in codes and name_hit(t, e)][: int(nm["report_other_code_names_max"])]
            p.update(role="OTHER_CODE_NAME", other_codes=other) if other else p.update(role="OTHER")
    if rd["year_like_ticker_needs_name"]:
        for p in parts:
            if p.get("role") == "TICKER" and p.get("year_like") and names and not company_tokens.get(p["code"]):
                p.update(role="YEAR")
                company_tokens.pop(p["code"], None)
    codes = [p["code"] for p in parts if p.get("role") == "TICKER"]
    loose = any(p["role"] in ("OTHER", "OTHER_CODE_NAME") for p in parts)
    checks = []
    for c in codes:
        e = names.get(c)
        base = {"code": c, "zh": (e or {}).get("zh", ""), "en": (e or {}).get("en", ""), "en_yf": (e or {}).get("en_yf", ""),
                "market": (e or {}).get("market", "")}
        if not names:
            checks.append({**base, "state": "GRAY", "why": "no name source"})
        elif e is None:
            checks.append({**base, "state": "YELLOW", "why": "code not in the name table"})
        elif company_tokens.get(c):
            checks.append({**base, "state": "GREEN", "why": "name token matches", "tokens": company_tokens[c]})
        elif loose:
            checks.append({**base, "state": "YELLOW", "why": "text in the filename does not match this code's name"})
        else:
            checks.append({**base, "state": "GREEN", "why": "no name token in the filename"})
    brokers = [p for p in parts if p.get("role") == "BROKER"]
    date = next((p for p in parts if p.get("role") == "DATE"), None)
    have = {"code": bool(codes), "broker": bool(brokers), "date": date is not None}
    why = [] if names else ["no name source"]
    why += [f"missing: {k}" for k in R()["lamp"]["required"] if not have.get(k)]
    why += [f"{p['text']}: names code {','.join(p['other_codes'])}" for p in parts if p.get("role") == "OTHER_CODE_NAME"]
    why += [f"{p['text']}: company and broker" for p in parts if p.get("role") == "CONFLICT"]
    why += [f"{c['code']}: {c['why']}" for c in checks if c["state"] == "YELLOW"]
    lamp = "GRAY" if not names else ("YELLOW" if why else "GREEN")
    return {"name": name, "parts": parts, "codes": codes, "code_checks": checks,
            "broker": brokers[0] if brokers else None, "date": date, "lamp": lamp, "why": why, "source": source}


def scan(indir: str, names: dict, history: dict, source: str, yf: bool = False, yf_mod=None) -> dict:
    files = sorted(p for p in Path(indir).rglob("*") if p.is_file() and p.suffix.lower() in (".pdf", ".docx", ".txt", ".jpg", ".png"))
    if yf and names:
        tl = int(R()["digits"]["ticker_len"])
        add_yf_names(names, [t for f in files for t in cut(f.name) if t.isdigit() and len(t) == tl], yf_mod)
    rows = [read_name(p.name, names, history, source) for p in files]
    lamps = {k: sum(1 for r in rows if r["lamp"] == k) for k in ("GREEN", "YELLOW", "GRAY")}
    return {"tag": TAG, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": source or "none",
            "rules": _STATE["rules_path"].name if _STATE["rules_path"] else "", "should_scan": len(files), "scanned": len(rows),
            "skipped": [], "lamps": lamps, "rows": rows, "notes": list(_NOTES)}


# ---------- output: parquet + DuckDB views + JSONL success ledger + JSON summary (counts) ----------
def _atomic_parquet(df, dst: Path) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".fc_", suffix=".parquet", dir=dst.parent)
    os.close(fd)
    try:
        df.to_parquet(tmp, index=False)
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def _atomic_text(text: str, dst: Path) -> None:
    fd, tmp = tempfile.mkstemp(prefix=".fc_", suffix=".tmp", dir=dst.parent)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    os.replace(tmp, dst)


def _frames(rep: dict):
    import pandas as pd
    files, parts = [], []
    for i, r in enumerate(rep["rows"]):
        b = r.get("broker") or {}
        files.append({"run_at": rep["at"], "file_idx": i, "filename": r["name"], "lamp": r["lamp"], "codes": "|".join(r["codes"]),
                      "code_states": "|".join(c["state"] for c in r["code_checks"]), "broker": b.get("canon", ""),
                      "broker_seen": int(b.get("seen", 0) or 0), "report_date": (r.get("date") or {}).get("iso", ""),
                      "why": "; ".join(r["why"]), "name_source": r["source"], "engine": TAG, "rules": rep["rules"]})
        for j, p in enumerate(r["parts"]):
            parts.append({"run_at": rep["at"], "file_idx": i, "part_idx": j, "text": p["text"], "kind": p["kind"], "role": p["role"],
                          "code": p.get("code", ""), "matched": p.get("matched", ""), "broker": p.get("canon") or p.get("broker", ""),
                          "broker_also": p.get("broker_also", ""), "seen": int(p.get("seen", 0) or 0), "iso": p.get("iso", ""),
                          "other_codes": "|".join(p.get("other_codes") or p.get("company_of") or [])})
    return pd.DataFrame(files), pd.DataFrame(parts)


def write_outputs(rep: dict, out: Path) -> dict:
    o = R()["output"]
    out.mkdir(parents=True, exist_ok=True)
    stamp = re.sub(r"[^0-9]", "", rep["at"])[:14]
    fdf, pdf = _frames(rep)
    written = []
    for df, stem in ((fdf, o["files_parquet"]), (pdf, o["parts_parquet"])):
        for dst in (out / f"{stem}_{stamp}.parquet", out / f"{stem}_latest.parquet"):
            _atomic_parquet(df, dst)
            written.append(dst.name)
    db_state = "OK"
    try:
        import duckdb
        con = duckdb.connect(str(out / o["duckdb"]))
        try:
            q = lambda p: "'" + p.as_posix().replace("'", "''") + "'"  # noqa: E731
            for view, stem, kind in (("fn_files", o["files_parquet"], "hist"), ("fn_parts", o["parts_parquet"], "hist"),
                                     ("fn_files_latest", o["files_parquet"], "latest"), ("fn_parts_latest", o["parts_parquet"], "latest")):
                src = out / (f"{stem}_2*.parquet" if kind == "hist" else f"{stem}_latest.parquet")
                con.execute(f"CREATE OR REPLACE VIEW {view} AS SELECT * FROM read_parquet({q(src)}, union_by_name=true)")
            n = con.execute("SELECT count(*) FROM fn_files_latest").fetchone()[0]
            db_state = "OK" if n == len(fdf) else f"COUNT_MISMATCH {n}≠{len(fdf)}"
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001 — parquet is the data; a DuckDB failure (lock, missing module) is reported, not hidden
        db_state = f"FAIL:{type(exc).__name__}"
    roles = Counter(p["role"] for r in rep["rows"] for p in r["parts"])
    rb = _STATE["rules_path"]
    line = {"run_at": rep["at"], "engine": TAG, "rules": rb.name if rb else "",
            "rules_sha256": hashlib.sha256(rb.read_bytes().replace(b"\r\n", b"\n")).hexdigest() if rb else "",
            "name_source": rep["source"], "should_scan": rep["should_scan"], "scanned": rep["scanned"], "skipped": len(rep["skipped"]),
            "lamps": rep["lamps"], "roles": dict(roles), "duckdb": db_state,
            "methods_hit": {"M1-cut": rep["scanned"], "M2-digits": roles["TICKER"] + roles["DATE"] + roles["YEAR"],
                            "M3-names-vdf": int(rep["source"].startswith(("vdf_list", "vdf_engine"))),
                            "M4-names-en": int(rep["source"].endswith("+en")), "M5-company": roles["COMPANY"],
                            "M6-other-code": roles["OTHER_CODE_NAME"], "M7-broker": roles["BROKER"],
                            "M8-yfinance": sum(1 for r in rep["rows"] for c in r["code_checks"] if c.get("en_yf"))}}
    with open(out / o["success_ledger"], "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(line, ensure_ascii=False) + "\n")
    summary = {k: v for k, v in rep.items() if k != "rows"}
    summary.update(parquet=written, duckdb={"file": o["duckdb"], "state": db_state, "views": list(o["views"])},
                   ledger=o["success_ledger"])
    _atomic_text(json.dumps(summary, ensure_ascii=False, indent=1), out / o["summary"])
    return summary


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--selftest"]:
        return selftest()

    def opt(k):
        return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    if opt("--rules-dir"):
        use_rules(Path(opt("--rules-dir")))
    if a[:1] in (["scan"], ["one"]) and len(a) > 1:
        names, src = load_names(opt("--names"), opt("--vdf-dir"), "--fetch" in a)
        hist = load_history([opt("--history")] if opt("--history") else None)
        if a[0] == "one":
            if "--yf" in a and names:
                add_yf_names(names, [t for t in cut(a[1]) if t.isdigit()])
            print(json.dumps(read_name(a[1], names, hist, src), ensure_ascii=False, indent=1))
            return 0
        rep = scan(a[1], names, hist, src, yf="--yf" in a)
        summ = write_outputs(rep, Path(opt("--out") or _rel(R()["output"]["dir"])))
        # counts only on screen (filenames and codes stay in the parquet files)
        print(f"[{TAG}] source={rep['source']} · 應掃 {rep['should_scan']} · 已掃 {rep['scanned']} · 略過 {len(rep['skipped'])} · "
              f"GREEN {rep['lamps']['GREEN']} · YELLOW {rep['lamps']['YELLOW']} · GRAY {rep['lamps']['GRAY']} · duckdb {summ['duckdb']['state']}")
        return 0 if rep["scanned"] == rep["should_scan"] and summ["duckdb"]["state"] == "OK" else 1
    print(f"{TAG}: scan <folder> | one <filename>  [--names F] [--vdf-dir D] [--fetch] [--yf] [--history F] [--out D] [--rules-dir D] | --selftest")
    return 2


def selftest() -> int:
    ok = []

    def chk(n, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {n}{(' · ' + str(note)[:240]) if note else ''}", flush=True)

    print(f"=== {TAG} · self-test (temp folder only · zero network) ===", flush=True)
    use_rules()
    chk("⓪ rule book loaded (logic in JSON): %s" % _STATE["rules_path"].name, R().get("book") == RULES_STEM and R().get("methods"))
    names = {"2330": {"zh": "台積電", "en": "TSMC", "en_yf": "", "market": "TWSE"},
             "2606": {"zh": "裕民", "en": "U-Ming", "en_yf": "", "market": "TWSE"},
             "6768": {"zh": "志強-KY", "en": "Sports Gear", "en_yf": "", "market": "TWSE"},
             "2885": {"zh": "元大金", "en": "Yuanta Financial Holding Co., Ltd.", "en_yf": "", "market": "TWSE"},
             "00878": {"zh": "國泰永續高股息", "en": "", "en_yf": "", "market": "TWSE"},
             "2025": {"zh": "千興", "en": "", "en_yf": "", "market": "TWSE"},
             "6488": {"zh": "環球晶", "en": "", "en_yf": "", "market": "TPEX"}}
    hist = {"YUANTA": 3}
    roles = lambda r: [p["role"] for p in r["parts"]]  # noqa: E731
    chk("① cut: full-width folded · cut at Chinese / English / digit / punctuation",
        cut("元大投顧_２３３０台積電ＴＳＭＣ20251204.pdf") == ["元大投顧", "2330", "台積電", "TSMC", "20251204"],
        cut("元大投顧_２３３０台積電ＴＳＭＣ20251204.pdf"))
    r = read_name("元大投顧_2330台積電20251204.pdf", names, hist, "fixture")
    chk("② four digits = code · long digits = date · Chinese run = company · broker from synonym book",
        roles(r) == ["BROKER", "TICKER", "COMPANY", "DATE"] and r["date"]["iso"] == "2025-12-04", roles(r))
    chk("③ code confirmed by name · broker seen in past records · lamp GREEN",
        r["code_checks"][0]["state"] == "GREEN" and r["broker"]["canon"] == "YUANTA" and r["broker"]["seen"] == 3 and r["lamp"] == "GREEN",
        (r["broker"], r["lamp"], r["why"]))
    r = read_name("GS-6768 Sports Gear 20251205.pdf", names, {}, "fixture")
    chk("④ English run matches the English name partly · broker never seen before = seen 0",
        any(p["role"] == "COMPANY" and p["matched"] == "en" for p in r["parts"]) and r["broker"]["seen"] == 0 and r["lamp"] == "GREEN", roles(r))
    r = read_name("凱基-2330-裕民-20251204.pdf", names, hist, "fixture")
    oc = [p for p in r["parts"] if p["role"] == "OTHER_CODE_NAME"]
    chk("⑤ name of another code → reported (2606), code not confirmed, lamp YELLOW, nothing re-assigned",
        oc and oc[0]["other_codes"] == ["2606"] and r["code_checks"][0]["state"] == "YELLOW" and r["codes"] == ["2330"]
        and r["lamp"] == "YELLOW", r["why"])
    r = read_name("元大 2025展望 台積電 2330.pdf", names, hist, "fixture")
    chk("⑥ year-like four digits without a confirming name = YEAR · 2330 still a code · 展望 = DOC_WORD",
        roles(r) == ["BROKER", "YEAR", "DOC_WORD", "COMPANY", "TICKER"] and r["codes"] == ["2330"], roles(r))
    r = read_name("元大-2885-元大.pdf", names, hist, "fixture")
    chk("⑦ a run that is both a partial company match and a broker = CONFLICT, both listed, lamp YELLOW",
        roles(r).count("CONFLICT") == 2 and r["lamp"] == "YELLOW", roles(r))
    r = read_name("元大投顧-2885-元大金.pdf", names, hist, "fixture")
    chk("⑧ 元大投顧 is the broker, 元大金 the company (whole name beats the broker alias inside it)",
        roles(r) == ["BROKER", "TICKER", "COMPANY"] and r["lamp"] == "GREEN", (roles(r), r["why"]))
    r = read_name("元大_00878國泰永續高股息_20251204.pdf", names, hist, "fixture")
    chk("⑨ longer digits that are not a date but a listed code (ETF) = code", r["codes"] == ["00878"] and r["lamp"] == "GREEN",
        (roles(r), r["why"]))
    r = read_name("元大投顧_2330台積電20251204.pdf", {}, hist, "")
    chk("⑩ no name source → GRAY (cut · code · date still work)", r["lamp"] == "GRAY" and r["codes"] == ["2330"]
        and r["date"]["iso"] == "2025-12-04", r["lamp"])
    r = read_name("元大投顧_個股報告_Company Update 2330 TT.pdf", names, hist, "fixture")
    chk("⑪ report words = DOC_WORD · TT = SUFFIX · not unexplained text", roles(r) == ["BROKER", "DOC_WORD", "DOC_WORD", "DOC_WORD", "TICKER", "SUFFIX"]
        and r["lamp"] == "GREEN", (roles(r), r["why"]))
    r = read_name("產業報告_半導體.pdf", names, hist, "fixture")
    chk("⑫ required target missing (no code, no broker) → YELLOW, each named", r["lamp"] == "YELLOW"
        and {"missing: code", "missing: broker"} <= set(r["why"]), r["why"])
    with tempfile.TemporaryDirectory(prefix="eng104_v0101_") as td:
        d = Path(td)
        (d / "vdf" / "0-1-TWStockList").mkdir(parents=True)
        import pandas as pd
        pd.DataFrame([{"ticker": "2330", "name": "台積電", "name_en": "TSMC", "market": "TWSE"}]).to_parquet(
            d / "vdf" / "0-1-TWStockList" / "tw_stock_list_latest.parquet", index=False)
        t, s = load_names(None, d / "vdf")
        chk("⑬ VDF stock list file read (read-only) → code → zh / en", t.get("2330", {}).get("en") == "TSMC" and s.startswith("vdf_list"), s)

        class _Eng:
            SRC = {"twse_basic": "u1", "tpex_basic": "u2"}

            def collect(self, day):
                return ([{"ticker": "6488", "name": "環球晶", "market": "TPEX"}, {"ticker": "2330", "name": "台積電", "market": "TWSE"}],
                        [], {"twse_basic": "OK"}, "Z")

            def fetch_json_v0100(self, url):
                return "OK", ([{"公司代號": "2330", "英文簡稱": "TSMC"}] if url == "u1"
                              else [{"SecuritiesCompanyCode": "6488", "Symbol": "ＧｌｏｂａｌＷａｆｅｒｓ"}])
        t, s = load_names(None, d / "none", fetch=True, engine=_Eng())
        chk("⑭ VDF list engine (collect 4-tuple) · English from TWSE 英文簡稱 / TPEx Symbol (full-width folded)",
            t["6488"]["en"] == "GlobalWafers" and t["2330"]["en"] == "TSMC" and s == "vdf_engine:VDF_MDL009.collect+en", s)

        class _Deny:
            def collect(self, day):
                return [], [], {"twse_basic": "DENY", "tpex_basic": "DENY"}
        t, s = load_names(None, d / "none", fetch=True, engine=_Deny())
        chk("⑮ gate closed → empty table, source '' (GRAY), reason kept", t == {} and s == "" and "DENY" in _NOTES[-1], _NOTES[-1:])

        class _YF:
            calls = []

            class Ticker:
                def __init__(self, sym):
                    _YF.calls.append(sym)
                    self.sym = sym

                def get_info(self):
                    return {"shortName": "GLOBALWAFERS CO LTD"} if self.sym == "6488.TWO" else {}
        keep = {k: os.environ.get(k) for k in R()["name_sources"]["yfinance"]["gate_env"]}
        try:
            for k in keep:
                os.environ.pop(k, None)
            n0 = add_yf_names(names, ["6488"], _YF)
            for k, v in R()["name_sources"]["yfinance"]["gate_env"].items():
                os.environ[k] = v
            n1 = add_yf_names(names, ["6488", "6488"], _YF)
        finally:
            for k, v in keep.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        r = read_name("元大-6488 GlobalWafers.pdf", names, hist, "fixture")
        chk("⑯ yfinance shortName: gate closed = 0 calls · gate open = suffix by market (.TWO) · English run matches en_yf",
            n0 == 0 and _YF.calls == ["6488.TWO"] and n1 == 1 and any(p["role"] == "COMPANY" and p["matched"] == "en_yf" for p in r["parts"]),
            (_YF.calls, n0, n1, roles(r)))
        (d / "hist.json").write_text(json.dumps({"rows": [{"BROKER": "元大投顧"}, {"broker": "元大"}, {"BROKER": "GS"}]},
                                                ensure_ascii=False), encoding="utf-8")
        hh = load_history([d / "hist.json", d / "missing.json"])
        chk("⑰ past records: broker names folded to broker codes and counted; missing file ignored", hh.get("YUANTA") == 2, hh)
        (d / "in").mkdir()
        for f in ("元大投顧_2330台積電20251204.pdf", "凱基-2330-裕民-20251204.pdf", "notes.tmp"):
            (d / "in" / f).write_bytes(b"x")
        out = d / "out"
        rep = scan(str(d / "in"), names, hist, "fixture")
        s1 = write_outputs(rep, out)
        rep2 = scan(str(d / "in"), names, hist, "fixture")
        rep2["at"] = "2099-01-01T00:00:00+00:00"
        s2 = write_outputs(rep2, out)
        import duckdb
        con = duckdb.connect(str(out / R()["output"]["duckdb"]), read_only=True)
        nf, nh, np_ = (con.execute(f"SELECT count(*) FROM {v}").fetchone()[0] for v in ("fn_files_latest", "fn_files", "fn_parts_latest"))
        con.close()
        led = (out / R()["output"]["success_ledger"]).read_text(encoding="utf-8").splitlines()
        summ = json.loads((out / R()["output"]["summary"]).read_text(encoding="utf-8"))
        chk("⑱ output: parquet (dated + latest) · DuckDB views over parquet (latest 2 · history 4 · parts) · JSONL ledger +1 per run · "
            "summary counts only · no temp left",
            rep["should_scan"] == rep["scanned"] == 2 and s1["duckdb"]["state"] == s2["duckdb"]["state"] == "OK" and nf == 2 and nh == 4
            and np_ == sum(len(r["parts"]) for r in rep["rows"]) and len(led) == 2 and json.loads(led[-1])["methods_hit"]["M5-company"] == 1
            and "rows" not in summ and not list(out.glob(".fc_*")), (nf, nh, np_, len(led), s2["duckdb"]))
        (d / "rules").mkdir()
        rb = json.loads(_STATE["rules_path"].read_text(encoding="utf-8"))
        rb["version"] = "v0101"
        rb["doc_words"]["en"].append("SPECIAL")
        (d / "rules" / f"{RULES_STEM}_v0101.json").write_text(json.dumps(rb, ensure_ascii=False), encoding="utf-8")
        live = _STATE["rules_path"]
        try:
            use_rules(d / "rules")
            r = read_name("元大 2330 Special.pdf", names, hist, "fixture")
            changed = any(p["role"] == "DOC_WORD" for p in r["parts"])
            try:
                use_rules(d / "empty")
                closed = False
            except RuntimeError:
                closed = True
        finally:
            use_rules(live.parent)
        chk("⑲ behaviour comes from the rule book (a word added in a newer book changes the role) · no book = fail closed",
            changed and closed, (changed, closed))
    me = sys.modules[__name__]
    miss = [n for n in dir(P) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑳ TAILAPI: every public name of %s reachable from this tail" % PRIOR_PATH.stem, not miss, miss[:5])
    chk("㉑ accelerator loaded at run time (VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("㉒ locked network tool loads at run time (yfinance path is gated on it)", _via_net() is not None, VIA_NET_TOOL_PATH)
    good = all(ok)
    print(f"[{'PASS' if good else 'FAIL'}] {TAG} selftest · {sum(ok)}/{len(ok)}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
