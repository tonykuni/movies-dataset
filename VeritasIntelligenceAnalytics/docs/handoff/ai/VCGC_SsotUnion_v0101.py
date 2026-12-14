#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_SsotUnion v0101(前版 v0100 一字不動;REQ391 加:評等清單 + 代碼 · 同義字清單收法 · 券商 category · 拒絕名單只略過被拒的名字)— 把散在 VCGC / VRN / VDF 的 SSOT(正則 · 同義字 · 日期 · email · 券商 · 評等)併進中央冊,只增不減除衝突。

操作員 2026-12-12 18:11:「將所有 ssot regex 同義字 date year/quarter yyyy-mm 全部整合 email broker dict rating list
sync vrn vdf 只增不減除非衝突」(VCGC-REQ385)。
缺口:CGC_MDL176 SynonymUnion 只併券商 / 評等別名(聯集冊),不碰正則、日期格式、email、財報同義字,也不寫中央冊 →
  本檔把那本聯集冊當來源之一(拒絕名單 · 正典鍵對映都照它),其餘來源照冊 `VCGC_SsotUnion_SSOT` 尾版的 sources 欄。
規則:
  中央冊 VIA_Central_Synonym_Regex 尾版是正本,它有的鍵一個字都不改。別冊的條目只補沒有的:
  SAME(同一條已經在)· ADD(補進來)· CONFLICT(同名不同內容 / 同一別名指到兩個正典鍵 → 不收,列出待裁)·
  DENIED(聯集冊拒絕名單)· BAD(正則編譯不過)· MISSING(來源冊找不到 → 灰,不擋)。
寫:只出中央冊新版號檔(前版不動);主機 01_VCGC 有固定檔名共用冊就只補鍵,舊檔先搬 _retired/ssot_union_<時間>/。
VRN / VDF 的冊只讀(主機上到旁邊 03_VRN · 02_VDF 照檔名找);VCGC 不寫它們的夾,它們自己重讀共用冊。
動詞:plan(只算不寫)· run · --selftest   (--via <VIA 或 01_VCGC> 可覆寫;預設從本檔往上找)
零網路 · 不碰 TA-Lib · 不裝任何東西。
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
import copy
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

TAG = "VCGC_SsotUnion v0101"
HERE = Path(__file__).resolve().parent
RULES_GLOB = "VCGC_SsotUnion_SSOT_v[0-9][0-9][0-9][0-9].json"
META = ("version", "prior", "ts", "batch")             # 冊頭欄:新版本來就要改
RANK = {"GREEN": 0, "GRAY": 0, "YELLOW": 1, "RED": 2}
FINE = ("STRONG_BUY", "BUY", "ADD", "HOLD", "SELL", "STRONG_SELL", "NOT_RATED")
SET_TO_FINE = {"strong_buy": "STRONG_BUY", "buy": "BUY", "add": "ADD", "hold": "HOLD", "sell": "SELL",
               "strong_sell": "STRONG_SELL", "not_rated": "NOT_RATED"}


def find_via(start: Path = HERE) -> Path:
    p = start
    while p.parent != p:
        if (p / "supportive modules").is_dir():
            return p
        p = p.parent
    return start


def progress(pct: float, msg: str) -> None:
    print(f"[PROGRESS:{max(0, min(100, int(pct))):d}%] {msg}", file=sys.stderr, flush=True)


def _ver(p: Path) -> int:
    m = re.search(r"_v(\d{4})\.\w+$", p.name)
    return int(m.group(1)) if m else -1


def tail(base: Path, glob: str) -> Path | None:
    c = [q for q in base.glob(glob) if q.is_file()]
    return max(c, key=_ver) if c else None


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def jload(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def dig(d, path: str):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def load_rules(via: Path) -> dict:
    """本檔旁邊的冊(整合包帶來的)版號不低於 via 裡的就用它;否則用 via 的。"""
    cands = [q for q in (tail(via / "supportive modules" / "registry", RULES_GLOB),
                         tail(find_via() / "supportive modules" / "registry", RULES_GLOB)) if q]
    if not cands:
        raise SystemExit(f"[{TAG}] RED · 找不到規則冊 {RULES_GLOB}")
    return jload(max(cands, key=_ver))


def _write_atomic(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".ssotunion_", dir=str(dest.parent))
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.replace(tmp, dest)


def locate(via: Path, src: dict, rules: dict) -> Path | None:
    """倉內:照 rel 找。主機分家:VRN / VDF 的冊在旁邊 03_VRN · 02_VDF,夾排法可能不同 → 照檔名往下找(跳過退役 / 參考 / 收件)。"""
    p = via / src["rel"]
    if p.is_file():
        return p
    name = Path(src["rel"]).name
    fam = re.sub(r"_v\d{4}(\.\w+)$", r"_v[0-9][0-9][0-9][0-9]\1", name)   # 主機上的冊可能是同家族別的版號(v0101 …)
    if fam != name:
        hits = [q for q in (via / src["rel"]).parent.glob(fam) if q.is_file()]
        if hits:
            return max(hits, key=_ver)
    sd = rules.get("sibling_dirs", {}).get(src.get("system", ""))
    root = via.parent / sd if sd else None
    if not root or not root.is_dir():
        return None
    skip = set(rules.get("sibling_skip", []))

    def ok(q: Path) -> bool:
        return q.is_file() and not (skip & set(q.relative_to(root).parts[:-1]))
    c = [q for q in root.rglob(name) if ok(q)]
    if c:
        return sorted(c, key=lambda q: (len(q.parts), str(q)))[0]
    c = [q for q in root.rglob(fam) if ok(q)] if fam != name else []
    return max(c, key=lambda q: (_ver(q), -len(q.parts))) if c else None      # 同家族取最高版號(主機分家的冊名常比倉新)


def _pat(v) -> str | None:
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        for f in ("pattern", "regex"):                     # 操作員 schema 用 "regex" 欄(VIA_TEMPORAL / TW_SECURITY)
            if isinstance(v.get(f), str):
                return v[f]
    return None


CARRY = ("category", "canonical_format", "normalization_note", "flags")     # schema 條目跟著樣式一起帶進中央冊的欄


class Union:
    def __init__(self, central: dict, union_book: dict | None, rulings: dict | None = None):
        self.book = copy.deepcopy(central)
        self.rows: list = []
        self.ruled: set = set()                            # 操作員 / 聯集冊已裁定而改指向的路徑(只增檢查放行,逐條列 RULED)
        ub = union_book or {}
        rulings = rulings or {}
        self.deny = {str(x).strip().lower() for x in ub.get("deny", [])}
        self.key_alias = {}                                # 聯集冊 key_alias 兩種寫法都收:"X": "Y" 或 "X": {"canonical": "Y", "why": …}
        for k, v in (ub.get("key_alias") or {}).items():
            c = v.get("canonical") if isinstance(v, dict) else v
            if isinstance(c, str) and c.strip():
                self.key_alias[str(k).upper()] = c.strip().upper()
        for k, c in (rulings.get("canonical") or {}).items():  # 操作員這一輪的裁定蓋過聯集冊
            if str(k).upper() != str(c).upper():
                self.key_alias[str(k).upper()] = str(c).upper()
        self.ruling_order = rulings.get("order", "")
        self.extra_aliases = rulings.get("extra_aliases") or {}
        self.fine_of = {str(k).upper(): str(v).upper() for k, v in (ub.get("fine_of") or {}).items() if isinstance(v, str)}
        self.union_broker: dict[str, set] = {}
        for alias, ents in ((ub.get("scopes") or {}).get("broker") or {}).items():
            keys = {self.canon(e.get("canonical")) for e in ents if isinstance(e, dict) and e.get("canonical")
                    and e.get("inclusion") != "DENIED"}
            if keys:
                self.union_broker[alias.strip().lower()] = keys
        self.union_rating: dict[str, set] = {}
        for alias, ents in ((ub.get("scopes") or {}).get("rating") or {}).items():
            fine = {self.fine_of.get(str(e.get("canonical")).upper(), str(e.get("canonical")).upper())
                    for e in ents if isinstance(e, dict) and e.get("canonical")}
            fine &= set(FINE)
            if fine:
                self.union_rating[alias.strip().lower()] = fine

    def canon(self, k) -> str:
        k = str(k).upper()
        seen = set()
        while k in self.key_alias and k not in seen:
            seen.add(k)
            k = self.key_alias[k]
        return k

    def row(self, src: str, sec: str, key: str, status: str, why: str = "") -> None:
        self.rows.append({"src": src, "section": sec, "key": key, "status": status, "why": why})

    # ---- 正則:同一條樣式已在 = SAME;同名不同樣式 = CONFLICT;編譯不過 = BAD
    def add_regex(self, src: dict, data: dict) -> None:
        rx = self.book.setdefault("regex", {})
        have = {}
        for k, v in rx.items():
            p = _pat(v)
            if p is not None:
                have.setdefault(p, k)
        for name, v in data.items():
            p = _pat(v)
            key = src.get("prefix", "") + str(name)
            if p is None:
                self.row(src["key"], "regex", key, "BAD", "不是樣式字串")
                continue
            flags = (v.get("flags") if isinstance(v, dict) else None) or src.get("flags")
            try:
                re.compile(p, re.I if flags and "IGNORECASE" in str(flags).upper() else 0)
            except re.error as e:
                self.row(src["key"], "regex", key, "BAD", f"編譯不過:{e}")
                continue
            if p in have:
                self.row(src["key"], "regex", key, "SAME", f"中央冊已有同一條(鍵 {have[p]})")
                continue
            if key in rx:
                self.row(src["key"], "regex", key, "CONFLICT", f"同名不同樣式:中央 {(_pat(rx[key]) or '')[:60]} ≠ 來源 {p[:60]}")
                continue
            note = (v.get("note") or v.get("why") or v.get("description")) if isinstance(v, dict) else None
            rx[key] = {"pattern": p, "owner": src.get("system"), "domain": src.get("domain"), "source": src["rel"],
                       **({"note": note} if note else {}),
                       **({f: v[f] for f in CARRY if f in v} if isinstance(v, dict) else {}),
                       **({"flags": src["flags"]} if src.get("flags") and not (isinstance(v, dict) and v.get("flags")) else {})}
            have[p] = key
            self.row(src["key"], "regex", key, "ADD")

    # ---- 整段抄進來:中央沒有這段 = ADD;有就逐鍵補,同鍵不同值 = CONFLICT
    def add_copy(self, src: dict, data, into: str, ruled_keys=(), why: str = "") -> None:
        """ruled_keys:操作員已裁定要換值的鍵 → 改成新值、列 RULED、舊值留 prior_store(只增檢查只放行這些路徑)。"""
        if into not in self.book:
            self.book[into] = copy.deepcopy(data)
            self.row(src["key"], into, "*", "ADD", f"整段 {len(data) if isinstance(data, (dict, list)) else 1} 項")
            return
        cur = self.book[into]
        if not (isinstance(cur, dict) and isinstance(data, dict)):
            if cur == data:
                self.row(src["key"], into, "*", "SAME")
            else:
                self.row(src["key"], into, "*", "CONFLICT", "中央冊已有這一段,型別或內容不同")
            return
        for k, v in data.items():
            if k not in cur:
                cur[k] = copy.deepcopy(v)
                self.row(src["key"], into, k, "ADD")
            elif cur[k] == v or (k in ruled_keys and isinstance(cur[k], dict) and isinstance(v, dict)
                                 and {a: b for a, b in cur[k].items() if a != "prior_store"} == v):
                self.row(src["key"], into, k, "SAME")
            elif k in ruled_keys:
                old = cur[k]
                cur[k] = dict(copy.deepcopy(v), **({"prior_store": old.get("store")} if isinstance(old, dict) and old.get("store") else {}))
                self.ruled.add(f"/{into}/{k}")
                self.row(src["key"], into, k, "RULED", why or "操作員裁定")
            else:
                self.row(src["key"], into, k, "CONFLICT", "同鍵不同值;中央冊照舊")

    # ---- 券商:一家一條正典鍵(照聯集冊的正典鍵對映);別名指到兩家 = CONFLICT;拒絕名單 = DENIED
    def _broker_key(self, aliases: list, fallback: str) -> str:
        IX = (self.book.get("brokers") or {}).get("alias_index", {})
        R = (self.book.get("brokers") or {}).get("records", {})
        have = Counter(IX[str(a).strip().lower()] for a in aliases if str(a).strip().lower() in IX and IX[str(a).strip().lower()] in R)
        if have:                                           # 同一家已經有紀錄(別的冊先到 / 前一版已收)→ 用同一條正典鍵,重跑才穩;聯集冊不在也一樣
            return self.canon(have.most_common(1)[0][0])
        votes = Counter()
        for a in aliases:
            ks = self.union_broker.get(str(a).strip().lower(), set())
            for k in ks:
                votes[k] += 2 if len(ks) == 1 else 1      # 只指一家的別名票較重(聯集冊自己有爭議的別名不主導)
        if not votes:
            return self.canon(fallback)
        top = max(votes.values())
        best = sorted(k for k, v in votes.items() if v == top)
        return self.canon(fallback) if self.canon(fallback) in best else best[0]

    def add_brokers(self, src: dict, recs: list) -> None:
        sec = self.book.setdefault("brokers", {"records": {}, "alias_index": {}})
        R, IX = sec.setdefault("records", {}), sec.setdefault("alias_index", {})
        for rec in recs:
            aliases = [a for a in rec.get("aliases", []) if isinstance(a, str) and a.strip()]
            names = [rec.get(x) for x in ("zh", "en", "chinese_name", "english_name") if isinstance(rec.get(x), str)]
            allnames = list(dict.fromkeys(aliases + names))
            denied = [a for a in allnames if a.strip().lower() in self.deny]
            heads = [str(rec.get(x)) for x in ("code", "abbr", "zh", "en", "chinese_name", "english_name") if rec.get(x)]
            if denied and (len(denied) == len(allnames) or any(h.strip().lower() in self.deny for h in heads)):
                # 這家本身在拒絕名單(代碼 / 正名被拒)或名字全被拒 → 整條不收
                self.row(src["key"], "brokers", rec.get("code") or rec.get("abbr") or allnames[0], "DENIED", "聯集冊拒絕名單")
                continue
            for a in denied:                                # 只有幾個名字在拒絕名單 → 只略過那幾個,其餘照收
                self.row(src["key"], "brokers", a, "DENIED", "聯集冊拒絕名單(只略過這個名字)")
            allnames = [a for a in allnames if a not in denied]
            key = self._broker_key(allnames, rec.get("code") or rec.get("abbr") or allnames[0])
            r = R.setdefault(key, {"aliases": [], "sources": []})
            for f, v in (("zh", rec.get("zh") or rec.get("chinese_name")), ("en", rec.get("en") or rec.get("english_name")),
                         ("country", rec.get("country")), ("type", rec.get("type")), ("category", rec.get("category"))):
                if v and f not in r:
                    r[f] = v
                elif v and r.get(f) != v and f in ("zh", "en"):
                    pass                                   # 名稱寫法不同 = 多一個別名(下面照別名收),不是衝突
                elif v and r.get(f) != v:
                    self.row(src["key"], "brokers", f"{key}.{f}", "CONFLICT", f"中央 {r.get(f)} ≠ 來源 {v}")
            if src["key"] not in r["sources"]:
                r["sources"].append(src["key"])
            for a in allnames:
                low = a.strip().lower()
                ks = self.union_broker.get(low, set())
                other = ks - {key}
                if ks and key not in ks:                   # 聯集冊說這個別名是別家 = 衝突;聯集冊自己多拼法(含本家)不算
                    self.row(src["key"], "brokers", a, "CONFLICT", f"同一別名在聯集冊指到 {sorted(other)} 不是 {key}")
                    continue
                if low in IX and IX[low] != key:
                    self.row(src["key"], "brokers", a, "CONFLICT", f"別名已指到 {IX[low]}")
                    continue
                if a in r["aliases"]:
                    self.row(src["key"], "brokers", a, "SAME")
                    continue
                r["aliases"].append(a)
                IX.setdefault(low, key)
                self.row(src["key"], "brokers", a, "ADD", key)

    # ---- 評等:最細一級(STRONG_BUY…NOT_RATED);一個字指到兩級 = CONFLICT(聯集冊的粗細兩尺照它的 fine_of)
    def add_ratings(self, src: dict, sets: dict) -> None:
        sec = self.book.setdefault("ratings", {"levels": list(FINE), "keywords": {}})
        KW = sec.setdefault("keywords", {})
        for name, words in sets.items():
            lv = SET_TO_FINE.get(str(name).lower(), str(name).upper())
            if lv not in FINE:
                self.row(src["key"], "ratings", name, "BAD", "不是已知的評等級")
                continue
            for w in words if isinstance(words, list) else []:
                low = str(w).strip().lower()
                if low in self.deny:
                    continue
                union_lv = self.union_rating.get(low, set())
                if union_lv and lv not in union_lv:
                    self.row(src["key"], "ratings", str(w), "CONFLICT", f"來源判 {lv},聯集冊判 {sorted(union_lv)}")
                    continue
                if low in KW and KW[low] != lv:
                    self.row(src["key"], "ratings", str(w), "CONFLICT", f"已判 {KW[low]},來源判 {lv}")
                    continue
                if low in KW:
                    self.row(src["key"], "ratings", str(w), "SAME")
                    continue
                KW[low] = lv
                self.row(src["key"], "ratings", str(w), "ADD", lv)

    # ---- 評等清單([{standard, code, aliases}]):別名照最細一級收(同 add_ratings);code 收進 rating_codes(只補)
    def add_rating_list(self, src: dict, items: list) -> None:
        sets, codes = {}, {}
        for it in items:
            if not isinstance(it, dict):
                continue
            std = str(it.get("standard", ""))
            sets.setdefault(std, []).extend(a for a in it.get("aliases", []) if isinstance(a, str))
            lv = SET_TO_FINE.get(std.lower())
            if lv and it.get("code") is not None:
                codes[lv] = it["code"]
        self.add_ratings(src, sets)
        if codes:
            self.add_copy(src, codes, "rating_codes")

    # ---- 同義字清單:鍵沒有 = 整條新增;有就把沒有的字接在後面;字已在別的鍵 = CONFLICT(不收)
    def add_synonyms(self, src: dict, mapping: dict) -> None:
        syn = self.book.setdefault("synonyms", {})
        owner = {}
        for k, ws in syn.items():
            for w in ws if isinstance(ws, list) else []:
                owner.setdefault(str(w).strip().lower(), k)
        for key, words in mapping.items():
            cur = syn.get(key)
            if cur is not None and not isinstance(cur, list):
                self.row(src["key"], "synonyms", key, "BAD", "中央冊這個鍵不是清單")
                continue
            for w in words if isinstance(words, list) else []:
                low = str(w).strip().lower()
                o = owner.get(low)
                if o is not None and o != key:
                    self.row(src["key"], "synonyms", f"{key}:{w}", "CONFLICT", f"同一字已在 {o}")
                    continue
                cur = syn.setdefault(key, [])
                if w in cur:
                    self.row(src["key"], "synonyms", f"{key}:{w}", "SAME")
                    continue
                cur.append(w)
                owner[low] = key
                self.row(src["key"], "synonyms", f"{key}:{w}", "ADD")

    def apply_rulings(self) -> None:
        """已裁定的正典鍵(聯集冊 key_alias + 操作員裁定):舊紀錄併進正典鍵那條,舊條留著加 superseded_by;
        別名索引改指正典鍵。這是『除非衝突』那條路:每一處改指都列 RULED,只增檢查只放行這些路徑。"""
        sec = self.book.setdefault("brokers", {"records": {}, "alias_index": {}})
        if not isinstance(sec, dict):
            return
        R, IX = sec.setdefault("records", {}), sec.setdefault("alias_index", {})
        why = self.ruling_order or "聯集冊 key_alias 已裁定"
        for k in list(R):
            c = self.canon(k)
            if c == k or not isinstance(R[k], dict):
                continue
            old, tgt = R[k], R.setdefault(c, {"aliases": [], "sources": []})
            tgt.setdefault("aliases", [])
            tgt.setdefault("sources", [])
            for a in [k] + list(old.get("aliases", [])):
                if a not in tgt["aliases"]:
                    tgt["aliases"].append(a)
            for s_ in old.get("sources", []):
                if s_ not in tgt["sources"]:
                    tgt["sources"].append(s_)
            for f in ("zh", "en", "country", "type"):
                if old.get(f) and f not in tgt:
                    tgt[f] = old[f]
            if old.get("superseded_by") != c:
                old["superseded_by"] = c
                self.row("rulings", "brokers", f"{k} → {c}", "RULED", why)
        for a, k in list(IX.items()):
            c = self.canon(k)
            if c != k:
                IX[a] = c
                self.ruled.add(f"/brokers/alias_index/{a}")
                self.row("rulings", "brokers", f"{a}: {k} → {c}", "RULED", why)
        for c, als in self.extra_aliases.items():
            c = self.canon(c)
            tgt = R.setdefault(c, {"aliases": [], "sources": []})
            for a in als if isinstance(als, list) else []:
                low = str(a).strip().lower()
                if IX.get(low, c) != c:
                    self.row("rulings", "brokers", a, "CONFLICT", f"裁定要收進 {c},但別名已指到 {IX[low]}")
                    continue
                if a not in tgt.setdefault("aliases", []):
                    tgt["aliases"].append(a)
                    IX[low] = c
                    self.row("rulings", "brokers", a, "ADD", f"{c}(操作員裁定加收的別名)")

    def seed_union(self) -> None:
        """聯集冊裡沒爭議(只指一家 / 一級)的別名也收進索引,有爭議的照聯集冊自己的裁定不重判。"""
        sec = self.book.setdefault("brokers", {"records": {}, "alias_index": {}})
        IX = sec.setdefault("alias_index", {})
        for low, keys in self.union_broker.items():
            if len(keys) == 1 and low not in self.deny and low not in IX:
                IX[low] = next(iter(keys))
        rs = self.book.setdefault("ratings", {"levels": list(FINE), "keywords": {}})
        KW = rs.setdefault("keywords", {})
        for low, lvs in self.union_rating.items():
            if len(lvs) == 1 and low not in KW:
                KW[low] = next(iter(lvs))


def preserved(old, new, allow: set | None = None) -> list:
    """只增不減的證明:舊冊每一條 (路徑, 值) 都要在新冊原封不動。回不符的路徑。allow = 已裁定改指的路徑(列 RULED 的那些)。"""
    bad = []
    allow = allow or set()

    def walk(a, b, path):
        if path in allow:
            return
        if isinstance(a, dict):
            if not isinstance(b, dict):
                bad.append(path or "/")
                return
            for k, v in a.items():
                if k not in b:
                    bad.append(f"{path}/{k}")
                else:
                    walk(v, b[k], f"{path}/{k}")
        elif isinstance(a, list):
            if not (isinstance(b, list) and b[:len(a)] == a):    # 清單只准往後加(別名 · 來源),原有的順序與內容不動
                bad.append(path or "/")
        elif a != b:
            bad.append(path or "/")
    walk(old, new, "")
    return bad


def _deep_add(cur, new, path: str, rows: list, canon=None, ruled: set | None = None):
    """只增:缺的鍵補上;清單把沒有的項目接在後面;同位置不同的值不動、記 CONFLICT。
    例外只有已裁定的券商正典鍵:別名索引舊值照裁定就是新值(canon(舊) == 新)→ 改指、記 RULED。"""
    if isinstance(cur, dict) and isinstance(new, dict):
        for k, v in new.items():
            if k not in cur:
                cur[k] = copy.deepcopy(v)
                rows.append({"section": path.split("/")[1] if "/" in path else path, "key": f"{path}/{k}", "status": "ADD"})
            else:
                cur[k] = _deep_add(cur[k], v, f"{path}/{k}", rows, canon, ruled)
        return cur
    if isinstance(cur, list) and isinstance(new, list):
        add = [x for x in new if x not in cur]
        if add:
            rows.append({"section": path.split("/")[1] if "/" in path else path, "key": path, "status": "ADD", "why": f"清單補 {len(add)} 項"})
        return cur + copy.deepcopy(add)
    if cur != new and canon and ruled is not None and path.startswith("/brokers/alias_index/") \
            and isinstance(cur, str) and canon(cur) == new:
        ruled.add(path)
        rows.append({"section": "brokers", "key": path, "status": "RULED", "why": f"{cur} → {new}(已裁定正典鍵)"})
        return new
    if cur != new:
        rows.append({"section": path.split("/")[1] if "/" in path else path, "key": path, "status": "CONFLICT", "why": "共用冊已有不同值,照舊"})
    return cur


def merge_fixed(old: dict, central_new: dict, sections: list, canon=None, ruled: set | None = None) -> tuple[dict, list]:
    """固定檔名共用冊:只補(新段整段補;已有的段逐層補鍵 · 清單接後面);同位置不同值不動、記 CONFLICT。"""
    out, rows = copy.deepcopy(old), []
    for s in sections:
        if s in central_new:
            if s not in out:
                out[s] = copy.deepcopy(central_new[s])
                rows.append({"section": s, "key": "*", "status": "ADD"})
            else:
                out[s] = _deep_add(out[s], central_new[s], f"/{s}", rows, canon, ruled)
    return out, rows


def run(verb: str, via: Path, rules: dict | None = None, fixed_only: bool = False) -> dict:
    rules = rules or load_rules(via)
    ts = time.strftime("%Y%m%d_%H%M%S")
    reg = via / "supportive modules" / "registry"
    cpath = tail(via, rules["central"]["glob"])
    if cpath is None:
        return {"tool": TAG, "lamp": "RED", "why": f"找不到中央冊 {rules['central']['glob']}", "rows": []}
    central = jload(cpath)
    upath = tail(via, rules["central"]["union_glob"])
    U = Union(central, jload(upath) if upath else None, rules.get("broker_rulings"))
    progress(10, f"中央冊 {cpath.name} · 聯集冊 {upath.name if upath else '—'}")
    U.apply_rulings()                                       # 先照已裁定的正典鍵整理中央冊,再收各來源(來源別名才不會被當成衝突)
    if not upath:
        U.row("union_book", "brokers", rules["central"]["union_glob"], "MISSING",
              "聯集冊不在 → 券商正典鍵照中央已收的紀錄,沒收過的用來源自己的代碼(拒絕名單也沒有)")
    srcs = []
    for i, s in enumerate(rules["sources"]):
        p = locate(via, s, rules)
        progress(15 + 60 * i / max(1, len(rules["sources"])), f"{s['key']} {p.name if p else '找不到'}")
        if p is None:
            U.row(s["key"], s.get("into") or s.get("kind"), "*", "MISSING", f"{s.get('system')} {s['rel']} 找不到(只讀;不擋)")
            srcs.append({"key": s["key"], "found": False})
            continue
        b = p.read_bytes()
        srcs.append({"key": s["key"], "found": True, "path": str(p), "sha256": sha(b)})
        data = dig(json.loads(b.decode("utf-8")), s["path"])
        if data is None:
            U.row(s["key"], s.get("into") or s.get("kind"), s["path"], "MISSING", "冊裡沒有這一段")
            continue
        k = s["kind"]
        if k == "regex" and isinstance(data, dict):
            U.add_regex(s, data)
        elif k == "copy":
            U.add_copy(s, data, s["into"])
        elif k == "schema_patterns" and isinstance(data, dict):
            U.add_regex(s, {n: v for n, v in data.items() if isinstance(v, dict) and _pat(v) is not None})    # 沒有 regex 欄的(分類表 · 說明)不算樣式
        elif k == "broker_records" and isinstance(data, dict):
            U.add_brokers(s, [dict(v, code=kk) for kk, v in data.items() if isinstance(v, dict)])
        elif k == "broker_zh" and isinstance(data, dict):
            U.add_brokers(s, [dict(v, zh=kk, code=v.get("abbr")) for kk, v in data.items() if isinstance(v, dict)])
        elif k == "broker_ext" and isinstance(data, list):
            U.add_brokers(s, [v for v in data if isinstance(v, dict)])
        elif k == "rating_sets" and isinstance(data, dict):
            U.add_ratings(s, data)
        elif k == "rating_list" and isinstance(data, list):
            U.add_rating_list(s, data)
        elif k == "synonyms_map" and isinstance(data, dict):           # map:來源段的鍵 → 中央同義字鍵
            U.add_synonyms(s, {syn: data[sk] for sk, syn in (s.get("map") or {}).items() if sk in data})
        elif k == "synonyms_from_list" and isinstance(data, list):     # [{aliases}] 攤平收進 into_key 那條
            U.add_synonyms(s, {s["into_key"]: [a for it in data if isinstance(it, dict) for a in it.get("aliases", [])]})
        else:
            U.row(s["key"], k, s["path"], "BAD", "冊的形狀對不上")
    U.seed_union()
    dfr = rules.get("date_formats_ruling") or {}
    U.add_copy({"key": "rules.date_formats"}, {k: v for k, v in rules.get("date_formats", {}).items() if k != "why"}, "date_formats",
               dfr.get("keys", ()), dfr.get("order", ""))
    if rules.get("regex_supersede"):
        U.add_copy({"key": "rules.regex_supersede"}, {k: v for k, v in rules["regex_supersede"].items() if k != "why"}, "regex_supersede")
    tally = Counter(r["status"] for r in U.rows)
    lost = preserved(central, U.book, U.ruled)
    changed = U.book != central
    newver = None
    res = {"tool": TAG, "verb": verb, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "via": str(via), "central": cpath.name,
           "union_book": upath.name if upath else None, "sources": srcs, "tally": dict(tally), "lost": lost,
           "conflicts": [r for r in U.rows if r["status"] in ("CONFLICT", "BAD")],
           "rows": U.rows, "fixed": None}
    if lost:
        res.update(lamp="RED", why=f"只增不減檢查不過:{len(lost)} 處舊值變了(不寫)")
        return res
    if changed and fixed_only:
        res["new_central"] = None
        res["fixed_only"] = "主機分家:中央冊照整合包帶來的版號,不在主機另出新版(免得跟倉撞號);新東西只補進固定檔名共用冊"
    elif changed:
        n = _ver(cpath) + 1
        newver = reg / f"VIA_Central_Synonym_Regex_v{n:04d}.json"
        U.book.update(version=f"v{n:04d}", prior=cpath.name, ts=time.strftime("%Y-%m-%d %H:%M"))
        U.book[f"union_v{n:04d}"] = {"req": rules.get("req"), "order": rules.get("order"), "tool": TAG,
                                     "tally": dict(tally), "sources": srcs, "conflicts": res["conflicts"],
                                     "policy": rules.get("policy"), "date_formats_why": rules.get("date_formats", {}).get("why"),
                                     "broker_rulings": rules.get("broker_rulings"),
                                     "ruled": [r for r in U.rows if r["status"] == "RULED"]}
        res["new_central"] = newver.name
    fx = via / rules["shared_fixed"].get("where", ".") / rules["shared_fixed"]["name"]
    if fx.is_file():
        old = jload(fx)
        fruled: set = set()
        new, frows = merge_fixed(old, U.book, [s for s in U.book if s not in ("schema", "policy", "version", "prior", "batch", "ts")
                                               and not s.startswith(("why", "union_v"))], U.canon, fruled)
        res["fixed"] = {"path": str(fx), "added": sum(r["status"] == "ADD" for r in frows),
                        "conflict": sum(r["status"] == "CONFLICT" for r in frows), "rows": frows[:200],
                        "ruled": sum(r["status"] == "RULED" for r in frows), "lost": preserved(old, new, fruled)}
    if verb == "run":
        if newver:
            _write_atomic(newver, (json.dumps(U.book, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
        if res["fixed"] and res["fixed"]["added"] and not res["fixed"]["lost"]:
            bk = via / rules["backup_dir"].format(ts=ts) / rules["shared_fixed"]["name"]
            bk.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(fx, bk)                     # 舊檔原樣留一份(以搬代刪:原位換新前先搬出副本)
            _write_atomic(fx, (json.dumps(new, ensure_ascii=False, indent=1) + "\n").encode("utf-8"))
            res["fixed"]["backup"] = str(bk)
        sib = rules.get("sibling_dirs", {}).get("VDF")
        if res["fixed"] and sib and (via.parent / sib).is_dir():
            cps = [q for q in (via.parent / sib).rglob(rules["shared_fixed"]["name"]) if q.is_file()]
            now = sha(fx.read_bytes())
            res["vdf_copy"] = [{"path": str(q), "same": sha(q.read_bytes()) == now} for q in cps[:5]]
    miss = tally.get("MISSING", 0)
    nconf = len(res["conflicts"])
    res["lamp"] = "YELLOW" if (nconf or miss or (res["fixed"] and res["fixed"]["conflict"])) else "GREEN"
    res["why"] = (f"新增 {tally.get('ADD', 0)} · 相同 {tally.get('SAME', 0)} · 衝突待裁 {tally.get('CONFLICT', 0)} · 照裁定改指 {tally.get('RULED', 0)} · "
                  f"拒絕 {tally.get('DENIED', 0)} · 壞樣式 {tally.get('BAD', 0)} · 找不到來源 {miss}")
    if verb == "run":
        od = via / rules["out_dir"]
        od.mkdir(parents=True, exist_ok=True)
        (od / "SSOT_UNION_latest.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    progress(100, "完成")
    return res


def report(res: dict) -> str:
    L = [f"[{TAG}] {res['lamp']} · {res.get('why', '')}",
         f"  中央冊 {res.get('central')} → {res.get('new_central') or '沒有新東西,不出新版'} · 聯集冊 {res.get('union_book')}"]
    for s in res.get("sources", []):
        if not s.get("found"):
            L.append(f"  GRAY 來源找不到:{s['key']}")
    if res.get("fixed"):
        f = res["fixed"]
        L.append(f"  共用冊 {Path(f['path']).name}:補 {f['added']} · 衝突 {f['conflict']}" + (f" · 舊檔副本 {f['backup']}" if f.get("backup") else ""))
    for c in res.get("vdf_copy", []) or []:
        L.append(f"  {'GREEN' if c['same'] else 'YELLOW'} VDF 副本 {c['path']}" + ("" if c["same"] else " 跟新版不同 → 由 VDF 自己重抄(VCGC 不寫 VDF 的夾)"))
    for c in res.get("conflicts", [])[:12]:
        L.append(f"  YELLOW {c['status']} {c['section']}/{c['key']} · {c['src']} · {c['why'][:120]}")
    if res.get("lost"):
        L.append(f"  RED 舊值變了:{res['lost'][:5]}")
    L.append("NEXT: " + ("衝突那幾條請裁定(留中央 / 改用來源),出冊新版" if res.get("conflicts") else "VRN 重跑 VRN_SharedSSOTLink 讀新共用冊"))
    return "\n".join(L)


def selftest() -> int:
    ok = fail = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok, fail = ok + bool(cond), fail + (not cond)
        print(f"  {'✓' if cond else '✗'} {name}" + ("" if cond else f" · {str(note)[:300]}"))

    rules = load_rules(find_via())
    with tempfile.TemporaryDirectory(prefix="vcgc_ssotunion_") as td:
        root = Path(td)
        via = root / "01_VCGC"
        reg = via / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        central = {"schema": "x", "version": "v0100", "regex": {"RX_EMAIL_STD": {"pattern": r"[a-z]+@[a-z]+\.com"}, "YEAR_MONTH": r"\d{4}-\d{2}"},
                   "synonyms": {"RATING_BUY": ["買進"]}}
        (reg / "VIA_Central_Synonym_Regex_v0100.json").write_text(json.dumps(central), encoding="utf-8")
        (reg / "VIA_SSOT_SynonymUnion_v0100.json").write_text(json.dumps({
            "deny": ["中金", "CICC"], "key_alias": {"MEGABANK": "MEGA"}, "fine_of": {"BUY": "BUY", "ADD": "ADD"},
            "scopes": {"broker": {"兆豐": [{"canonical": "MEGA", "inclusion": "BASELINE"}],
                                  "megabank": [{"canonical": "MEGABANK", "inclusion": "BASELINE"}],
                                  "jp": [{"canonical": "GS"}], "j.p. morgan": [{"canonical": "JPM"}]},
                       "rating": {"accumulate": [{"canonical": "ADD"}]}}}), encoding="utf-8")
        vrn = root / "03_VRN" / "VRN_Modules" / "knowledge"     # 主機分家:VRN 夾排法跟倉不同
        vrn.mkdir(parents=True)
        (vrn / "VRN_TickerDate_Regex_v0100.json").write_text(json.dumps({
            "datetime_patterns": {"YEAR_MONTH": r"\d{4}-\d{2}", "QUARTER_EN": r"\b[Qq]([1-4])\b", "BROKEN": "(", "RX_EMAIL_STD": "x"},
            "ticker_patterns": {}, "normalization_notes_20260925": {"minguo": "民國年 + 1911"}}), encoding="utf-8")
        (vrn / "VRN_Contact_Regex_v0100.json").write_text(json.dumps({"patterns": {"email": r"[a-z]+@[a-z]+\.com"}}), encoding="utf-8")
        (vrn / "VRN_Rating_Dict_v0100.json").write_text(json.dumps({"keyword_sets": {"buy": ["買進", "Accumulate"], "strong_buy": ["強力買進"]}}), encoding="utf-8")
        (vrn / "VRN_Broker_Dict_v0100.json").write_text(json.dumps({"brokers": {"兆豐": {"abbr": "MEGABANK", "aliases": ["兆豐", "Megabank"]},
                                                                                "中金": {"abbr": "CICC", "aliases": ["中金"]}},
                                                                     "brokers_extended": [{"code": "JPM", "en": "J.P. Morgan", "aliases": ["JP", "摩根大通"]}]}),
                                                         encoding="utf-8")
        r = dict(rules, sources=[s for s in rules["sources"] if s["system"] == "VRN" and s["key"] in
                                 ("vrn_date", "vrn_contact", "vrn_rating", "vrn_broker_v0100", "vrn_broker_ext", "vrn_date_norm")],
                 sibling_dirs={"VRN": "03_VRN", "VDF": "02_VDF"})
        (via / r["shared_fixed"]["name"]).write_text(json.dumps({"regex": {"OLD": "a"}, "fin_ratio_codebook": {"ROE": "x"}}), encoding="utf-8")
        p = run("plan", via, r)
        chk("plan:只算不寫(沒有新版號 · 共用冊沒動 · 沒有報告夾)",
            not (reg / "VIA_Central_Synonym_Regex_v0101.json").exists() and json.loads((via / r["shared_fixed"]["name"]).read_text())["regex"] == {"OLD": "a"}
            and not (via / r["out_dir"]).exists(), p["tally"])
        res = run("run", via, r)
        st = {(x["section"], x["key"]): x["status"] for x in res["rows"]}
        newb = json.loads((reg / "VIA_Central_Synonym_Regex_v0101.json").read_text(encoding="utf-8"))
        chk("正則:同一條樣式已在 = SAME(不同名也算)· 新的加前綴 ADD · 同名不同樣式 = CONFLICT · 編譯不過 = BAD",
            st.get(("regex", "DATE_YEAR_MONTH")) == "SAME" and st.get(("regex", "DATE_QUARTER_EN")) == "ADD"
            and st.get(("regex", "CONTACT_email")) == "SAME" and st.get(("regex", "DATE_BROKEN")) == "BAD"
            and "DATE_QUARTER_EN" in newb["regex"] and newb["regex"]["DATE_QUARTER_EN"]["owner"] == "VRN", st)
        body = {k: v for k, v in central.items() if k not in META}
        chk("只增不減:中央冊舊的每一條原封不動(版號 / 時間這些冊頭欄除外);前版檔一字不動", preserved(body, newb) == []
            and json.loads((reg / "VIA_Central_Synonym_Regex_v0100.json").read_text()) == central, preserved(body, newb))
        chk("券商:別名照聯集冊歸到正典鍵(Megabank → MEGA);拒絕名單 DENIED;一個別名指兩家 = CONFLICT",
            "MEGA" in newb["brokers"]["records"] and st.get(("brokers", "CICC")) == "DENIED"
            and st.get(("brokers", "JP")) == "CONFLICT" and newb["brokers"]["alias_index"].get("兆豐") == "MEGA", st)
        chk("評等:跟聯集冊判的級不同 = CONFLICT(Accumulate:來源 BUY · 聯集冊 ADD);新字 ADD",
            st.get(("ratings", "Accumulate")) == "CONFLICT" and newb["ratings"]["keywords"].get("強力買進") == "STRONG_BUY", st)
        chk("日期格式段 + 換算規則(民國)整段補進來", newb.get("date_formats", {}).get("quarter", {}).get("store") == "YYYY-Qn"
            and newb.get("date_norm", {}).get("minguo") == "民國年 + 1911", newb.get("date_formats"))
        fx = json.loads((via / r["shared_fixed"]["name"]).read_text(encoding="utf-8"))
        chk("固定檔名共用冊:只補鍵(舊鍵原樣)· 舊檔副本留在 _retired", fx["regex"].get("OLD") == "a" and "DATE_QUARTER_EN" in fx["regex"]
            and fx["fin_ratio_codebook"] == {"ROE": "x"} and res["fixed"].get("backup") and Path(res["fixed"]["backup"]).is_file(), res["fixed"])
        (reg / "VIA_Central_Synonym_Regex_v0101.json").unlink()
        fo = run("run", via, r, fixed_only=True)
        chk("--fixed-only(主機):有新東西也不出中央冊新版號,只補共用冊", not (reg / "VIA_Central_Synonym_Regex_v0101.json").exists()
            and fo.get("fixed_only") and fo["tally"].get("ADD", 0) > 0, fo.get("fixed"))
        run("run", via, r)
        r2 = run("run", via, r)
        chk("只增檢查:清單往後加 = 沒少;清單少一項或換順序 = 抓得到", preserved({"a": [1, 2]}, {"a": [1, 2, 3]}) == []
            and preserved({"a": [1, 2]}, {"a": [2, 1]}) == ["/a"] and preserved({"a": [1, 2]}, {"a": [1]}) == ["/a"])
        mf, mrows = merge_fixed({"brokers": {"records": {"X": {"aliases": ["a"], "zh": "甲"}}}},
                                {"brokers": {"records": {"X": {"aliases": ["a", "b"], "zh": "乙"}, "Y": {"aliases": ["c"]}}}}, ["brokers"])
        chk("共用冊逐層只補:別名接後面 · 新券商補上 · 同欄不同值照舊記衝突",
            mf["brokers"]["records"]["X"] == {"aliases": ["a", "b"], "zh": "甲"} and "Y" in mf["brokers"]["records"]
            and any(x["status"] == "CONFLICT" for x in mrows), mrows)
        chk("重跑:全是 SAME / 已裁的衝突,不再出新版號", not (reg / "VIA_Central_Synonym_Regex_v0102.json").exists()
            and r2["tally"].get("ADD", 0) == 0, r2["tally"])
        cen2 = {"regex": {}, "brokers": {"records": {"MACQUARIE": {"aliases": ["Macquarie", "MQ"], "sources": ["s"]}},
                                         "alias_index": {"macquarie": "MACQUARIE", "mq": "MACQUARIE"}}}
        u2 = Union(cen2, {"key_alias": {"MQ": {"canonical": "MCQ", "why": "x"}, "MACQUARIE": {"canonical": "MCQ"}},
                          "scopes": {"broker": {"macquarie research": [{"canonical": "MAQ"}]}}},
                   {"canonical": {"MAQ": "MCQ"}, "extra_aliases": {"MCQ": ["MQC"]}})
        u2.apply_rulings()
        u2.add_brokers({"key": "t"}, [{"code": "MAQ", "aliases": ["Macquarie Research", "Macquarie"]}])
        B2 = u2.book["brokers"]
        chk("裁定正典鍵:聯集冊 key_alias(字典寫法)+ 操作員裁定 → 舊條併進 MCQ、舊條留 superseded_by、索引改指 RULED、只增檢查放行、來源別名不衝突",
            B2["records"]["MACQUARIE"].get("superseded_by") == "MCQ" and "MACQUARIE" in B2["records"]["MCQ"]["aliases"]
            and "MQC" in B2["records"]["MCQ"]["aliases"] and B2["alias_index"]["mq"] == "MCQ"
            and B2["alias_index"].get("macquarie research") == "MCQ" and preserved(cen2, u2.book, u2.ruled) == []
            and preserved(cen2, u2.book) != [] and not any(x["status"] == "CONFLICT" for x in u2.rows), u2.rows)
        fb, frw = merge_fixed({"brokers": {"alias_index": {"mq": "MACQUARIE", "x": "OTHER"}}}, u2.book, ["brokers"], u2.canon, fr := set())
        chk("共用冊:索引舊值照裁定改指(RULED,放行);不是裁定的不同值照舊記衝突",
            fb["brokers"]["alias_index"]["mq"] == "MCQ" and fr == {"/brokers/alias_index/mq"}
            and fb["brokers"]["alias_index"]["x"] == "OTHER", frw)
        u3 = Union({"date_formats": {"quarter": {"store": "YYYYQn"}, "year": {"store": "YYYY"}}}, None)
        u3.add_copy({"key": "t"}, {"quarter": {"store": "YYYY-Qn"}, "year": {"store": "Y"}}, "date_formats", ("quarter",), "op")
        q3 = u3.book["date_formats"]
        chk("日期格式裁定:季存法照操作員 schema 改 YYYY-Qn(RULED · 舊值留 prior_store · 只增檢查只放行這格);沒裁的格不同 = 衝突照舊",
            q3["quarter"] == {"store": "YYYY-Qn", "prior_store": "YYYYQn"} and q3["year"] == {"store": "YYYY"}
            and u3.ruled == {"/date_formats/quarter"} and [x["status"] for x in u3.rows] == ["RULED", "CONFLICT"], u3.rows)
        ub = reg / "VIA_SSOT_SynonymUnion_v0100.json"
        ub.rename(root / "ub.json")                         # 主機沒帶聯集冊:中央已收的券商照原正典鍵,不得滿地衝突
        r3 = run("plan", via, r)
        ub3 = [x for x in r3["rows"] if x["src"] == "union_book"]
        chk("聯集冊不在:已收的券商照中央原鍵(Megabank 仍歸 MEGA,不衝突)· 記一列 MISSING",
            not any(x["status"] == "CONFLICT" and x["key"] in ("Megabank", "兆豐") for x in r3["rows"])
            and ub3 and ub3[0]["status"] == "MISSING", [x for x in r3["rows"] if x["section"] == "brokers"][:6])
        (root / "ub.json").rename(ub)
        famd = root / "03_VRN" / "ssot"
        famd.mkdir(parents=True)
        (famd / "VRN_Rating_Dict_v0103.json").write_text("{}", encoding="utf-8")
        (famd / "VRN_Rating_Dict_v0102.json").write_text("{}", encoding="utf-8")
        lf = locate(via, {"key": "x", "system": "VRN", "rel": "functional modules/VRN/knowledge/VRN_Rating_Dict_v0100.json"},
                    dict(r, sibling_dirs={"VRN": "03_VRN"}, sibling_skip=[]))
        chk("主機冊名是同家族別的版號:照家族找、取最高版號(先找原檔名)", lf is not None and lf.name in ("VRN_Rating_Dict_v0100.json",), lf)
        (vrn / "VRN_Rating_Dict_v0100.json").rename(vrn / "VRN_Rating_Dict_v0100.bak")
        lf2 = locate(via, {"key": "x", "system": "VRN", "rel": "functional modules/VRN/knowledge/VRN_Rating_Dict_v0100.json"},
                     dict(r, sibling_dirs={"VRN": "03_VRN"}, sibling_skip=[]))
        (vrn / "VRN_Rating_Dict_v0100.bak").rename(vrn / "VRN_Rating_Dict_v0100.json")
        chk("原檔名不在:同家族最高版號(v0103)", lf2 is not None and lf2.name == "VRN_Rating_Dict_v0103.json", lf2)
        u4 = Union({"synonyms": {"TARGET_PRICE": ["目標價", "TP"], "EPS": ["每股盈餘"]},
                    "ratings": {"levels": list(FINE), "keywords": {"outperform": "STRONG_BUY"}},
                    "brokers": {"records": {"JPM": {"aliases": ["JPM"], "sources": ["s"]}}, "alias_index": {"jpm": "JPM"}}},
                   {"deny": ["摩通"]})
        u4.add_rating_list({"key": "t"}, [{"standard": "Buy", "code": 2, "aliases": ["Outperform", "買進"]},
                                          {"standard": "Not_Rated", "code": 0, "aliases": ["Under Review"]}])
        u4.add_synonyms({"key": "t"}, {"TARGET_PRICE": ["TP", "目標價位", "每股盈餘"], "TARGET_PRICE_PREVIOUS": ["前次目標價"]})
        u4.add_brokers({"key": "t"}, [{"code": "JPM", "category": "FOREIGN", "english_name": "J.P. Morgan", "aliases": ["JPM", "摩通", "小摩"]}])
        u4.deny.add("cicc")
        u4.add_brokers({"key": "t2"}, [{"code": "CICC", "aliases": ["CICC", "CICC Research"]}])
        s4 = {(x["section"], x["key"]): x["status"] for x in u4.rows}
        b4 = u4.book
        chk("評等清單:別名照最細一級收、已判不同級 = CONFLICT(中央照舊)· code 收進 rating_codes",
            b4["ratings"]["keywords"] == {"outperform": "STRONG_BUY", "買進": "BUY", "under review": "NOT_RATED"}
            and s4.get(("ratings", "Outperform")) == "CONFLICT" and b4["rating_codes"] == {"BUY": 2, "NOT_RATED": 0}, u4.rows)
        chk("同義字:舊鍵只接新字 · 新鍵整條新增 · 字已在別的鍵 = CONFLICT 不收",
            b4["synonyms"]["TARGET_PRICE"] == ["目標價", "TP", "目標價位"] and b4["synonyms"]["TARGET_PRICE_PREVIOUS"] == ["前次目標價"]
            and s4.get(("synonyms", "TARGET_PRICE:每股盈餘")) == "CONFLICT" and s4.get(("synonyms", "TARGET_PRICE:TP")) == "SAME", u4.rows)
        chk("券商:拒絕名單只略過那個名字(摩通),同條其餘別名與 category 照收",
            s4.get(("brokers", "摩通")) == "DENIED" and "小摩" in b4["brokers"]["records"]["JPM"]["aliases"]
            and b4["brokers"]["records"]["JPM"].get("category") == "FOREIGN" and "摩通" not in b4["brokers"]["alias_index"], u4.rows)
        chk("券商:代碼本身被拒(CICC)→ 整條不收,不會靠別的拼法(CICC Research)混進來",
            [x["status"] for x in u4.rows if x["src"] == "t2"] == ["DENIED"] and "CICC" not in b4["brokers"]["records"]
            and "cicc research" not in b4["brokers"]["alias_index"], u4.rows)
        chk("找不到的來源 = MISSING(灰,不擋)", any(x["status"] == "MISSING" for x in run(
            "plan", via, dict(r, sources=[{"key": "nope", "system": "VDF", "rel": "x/none.json", "kind": "copy", "path": "a", "into": "z"}]))["rows"]))
    chk("加速器橋:執行時載得到(容器沒有 SuperAccel = 灰,不算)", VIA_ACCEL is not None or not (find_via() / "supportive modules" / "VIA_SuperAccel_Module.py").exists())
    print(f"[{TAG}] selftest {'PASS' if not fail else 'FAIL'} {ok}/{ok + fail}")
    return 0 if not fail else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=TAG)
    ap.add_argument("verb", nargs="?", choices=["plan", "run"])
    ap.add_argument("--via")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fixed-only", action="store_true", help="主機用:不出中央冊新版號,只補固定檔名共用冊")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.verb:
        ap.print_help()
        return 2
    via = Path(a.via).resolve() if a.via else find_via()
    res = run(a.verb, via, fixed_only=a.fixed_only)
    print(json.dumps(res, ensure_ascii=False, indent=1) if a.json else report(res))
    return {"GREEN": 0, "GRAY": 0, "YELLOW": 2, "RED": 1}[res["lamp"]]


if __name__ == "__main__":
    sys.exit(main())
