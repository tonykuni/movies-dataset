#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_MDL020_DataPlane v0108 — 薄尾(v0100–v0107 一字不動):sync 不再漏「日期欄空 / 不是日期」的列 · status 不把起始日前的鍵算成缺 · sync 只重寫有新鍵的月

桌機 2026-12-01 實跑(parquet align → sync 424.5s → status 59 檔 綠 32 黃 27):
  ① gl__factset_earnings(日期欄 period = 'CY2026' / 'Q3')· tw__vrn_report_*(日期欄全空)· tw__tw_financial_mops_log:
     status 說「parquet 還沒有 → sync 會建」/「正典庫比 parquet 多 N 個鍵」,sync 卻回「沒新鍵 · 不動檔」——
     v0101 分月批只收 YYYYMM 六碼的月,日期欄 NULL 或不是日期的列一律不進任何一批,靜默漏掉(違 FAIL_CLOSED)。
  ② gl__us_macro「正典庫比 parquet 多 195354 個鍵」· tw__tw_rates_cbc 多 204:都是 2018-01-01 之前的列 ——
     sync 照群組起始日本來就不收,status 卻算成缺 → 假黃,看不出哪些是真缺。
  ③ 慢:v0101 每張表每個月都對正典庫與既有 parquet 各掃一次(107 月 × 2 次全表),沒有新鍵的月也照掃。
本版(sync / status 換裝,名稱照舊;其餘動詞照 v0107):
  ① sync 跑完前版(群組起始日 · 分月批)後,多一道「無日期列」:日期欄 NULL 或取不出 YYYYMM 的列,依同一套鍵只補 parquet
     沒有的鍵(來源同鍵多列取擷取時間最新一列),併檔後核列數與重複鍵、原子換檔;沒有日期就判不了起始日,照收並在結果點名
     「無日期列 N」。--dedup 走 v0100 整檔路徑(本來就不濾日期),不加這一道。
  ② status:「正典庫比 parquet 多 N 個鍵」只算起始日內(含無日期列)的鍵;起始日前的鍵改記「起始日前 N 個鍵(範圍外,不進 parquet)」,
     不再單獨把燈拉黃。燈照剩下的備註重算(讀不了 = 紅;parquet 還沒有 · 重複鍵 · 多鍵 · 落後 = 黃)。
  ③ 分月批:每月來源列數一次 GROUP BY 算完;有新鍵的月用一次反連接(鍵 + 同月)一起找出來,只對那些月做批(結果與逐月掃相同:
     同一套鍵 · 同月比對 · DISTINCT ON · TRY_CAST 投影 · 檢查點);沒新鍵的月不掃、不寫批,殘留的批檔照舊清掉。
不代設同意閘;零外呼;不碰 TA-Lib;不改前版任何檔。
用法同前版:parquet status | sync [--dedup] [--only a,b] [--start …] | align | view · --selftest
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
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT);缺席回 None(誠實)"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        _nb_spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        _nb_mod = _nb_ilu.module_from_spec(_nb_spec)
        _nb_spec.loader.exec_module(_nb_mod)
        return _nb_mod
    except Exception:
        return None
# ===== [VIA:NET-BRIDGE:END] =====

import hashlib
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "VDF_MDL020_DataPlane"
TAG = "VDF_MDL020_DataPlane v0108"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0108", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                                # v0107
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _chain(root) -> list:
    """沿前版鏈收模組(PRIOR · V2 · V1 · P · _V4 這些屬性;不寫死檔名)。"""
    seen, out, todo = set(), [], [root]
    while todo:
        m = todo.pop()
        if not isinstance(m, types.ModuleType) or id(m) in seen:
            continue
        seen.add(id(m))
        out.append(m)
        for k in ("PRIOR", "V2", "V1", "P", "_V4"):
            todo.append(vars(m).get(k))
    return out


MODS = _chain(PRIOR)
P = next(m for m in MODS if "find_dbs" in vars(m) and "status" in vars(m))           # v0100:資料家 · 正典庫 · 鍵律 · 原子替換
V1 = next(m for m in MODS if "sync_table_batched" in vars(m))                         # v0101:分月批 · 投影 · 檢查點
V2 = next(m for m in MODS if "table_start" in vars(m))                                 # v0102:群組起始日
_ORIG_BATCHED = V1.sync_table_batched
_ORIG_SYNC = PRIOR.sync                                                                # v0102 群組版(前版鏈經 TAILAPI 轉到它)
_ORIG_STATUS = P.status
YELLOW_MARKS = ("parquet 還沒有", "重複鍵", "正典庫比 parquet 多", "落後")


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _swap(old, new) -> int:
    n = 0
    for m in MODS:
        for k, v in list(vars(m).items()):
            if v is old:
                setattr(m, k, new)
                n += 1
    return n


def _keys_cond(keys) -> str:
    return " AND ".join("CAST(s.%s AS VARCHAR) IS NOT DISTINCT FROM CAST(d.%s AS VARCHAR)" % (P._q(k), P._q(k)) for k in keys)


# ---------------------------------------------------------------- ③ 分月批:只做有新鍵的月
def sync_table_batched(con, alias: str, table: str, dst: Path, work: Path, start: str | None = None, stop_after: int | None = None) -> dict:
    src = "%s.main.%s" % (alias, P._q(table))
    names = [c for c, _t in P._cols(con, src)]
    dc = P.date_col(names)
    if not dc:
        return _ORIG_BATCHED(con, alias, table, dst, work, start, stop_after)          # 沒日期欄:照 v0101(一次做)
    keys, rule = P.pick_key(names, V1._declared_key_v0101(con, alias, table))
    res = {"table": table, "file": dst.name, "key": keys, "key_rule": rule, "added": 0, "action": None, "error": None, "batches": 0, "resumed": 0}
    if dst.is_file():
        miss = [k for k in keys if k not in dict(P._cols(con, "read_parquet(%s)" % P._lit(dst)))]
        if miss:
            res.update(action="略過", error="鍵欄 %s 不在既有 parquet(欄位改過?先人工看)" % miss)
            return res
    sel, err = V1._projection(con, src, dst)
    if err:
        res.update(action="略過", error=err)
        return res
    sm = V1.start_month(start)
    mk_s, mk_d = V1._mk(dc, "s."), V1._mk(dc, "d.")
    counts = dict(con.execute("SELECT m, COUNT(*) FROM (SELECT %s m FROM %s s WHERE %s IS NOT NULL) GROUP BY m" % (mk_s, src, mk_s)).fetchall())
    months = sorted(m for m in counts if m and len(m) == 6 and (sm is None or m >= sm))
    rel = "read_parquet(%s)" % P._lit(dst) if dst.is_file() else None
    cond = _keys_cond(keys)
    if rel and months:
        dirty = {r[0] for r in con.execute(
            "SELECT DISTINCT %s FROM %s s WHERE length(%s) = 6 AND %s >= ? AND NOT EXISTS (SELECT 1 FROM %s d WHERE %s = %s AND %s)"
            % (mk_s, src, mk_s, mk_s, rel, mk_d, mk_s, cond), [months[0]]).fetchall()}
    else:
        dirty = set(months)
    parts = work / (dst.name + ".parts")
    jpath = work / (dst.name + ".journal.jsonl")
    parts.mkdir(parents=True, exist_ok=True)
    done = V1._journal(jpath)
    kq = ", ".join(P._q(k) for k in keys)
    vol = [c for c in names if c.lower() in P.VOLATILE]
    order_new = ", ".join([P._q(k) for k in keys] + ["%s DESC NULLS LAST" % P._q(v) for v in vol])
    n_batches = 0
    for m in months:
        pf = parts / ("%s.parquet" % m)
        src_n = counts[m]
        j = done.get(m)
        if j and j.get("src_n") == src_n and (j.get("rows", 0) == 0 or pf.is_file()):
            res["resumed"] += 1
            continue
        if m not in dirty:
            if pf.exists():                                                             # 上一輪換檔後沒清掉的批:已在 parquet
                pf.unlink()
            continue
        anti = (" AND NOT EXISTS (SELECT 1 FROM %s d WHERE %s = ? AND %s)" % (rel, mk_d, cond)) if rel else ""
        params = [m, m] if rel else [m]
        con.execute("CREATE OR REPLACE TEMP TABLE _b AS SELECT DISTINCT ON (%s) * FROM (SELECT %s FROM %s s WHERE %s = ?%s) ORDER BY %s"
                    % (kq, ", ".join(sel), src, mk_s, anti, order_new), params)
        n = con.execute("SELECT COUNT(*) FROM _b").fetchone()[0]
        if n:
            tmp = parts / ("%s.parquet.tmp" % m)
            con.execute("COPY _b TO %s (FORMAT PARQUET, COMPRESSION ZSTD)" % P._lit(tmp))
            os.replace(tmp, pf)
        elif pf.exists():
            pf.unlink()
        with open(jpath, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"month": m, "rows": n, "src_n": src_n, "at": P.utc_now()}, ensure_ascii=False) + "\n")
        res["batches"] += 1
        n_batches += 1
        if stop_after and n_batches >= stop_after:
            raise KeyboardInterrupt("模擬中斷(自測):已做 %d 批" % n_batches)
    res["months_scanned"] = len(dirty & set(months))
    return _merge_parts(con, res, dst, work, parts, jpath, rel, dc, kq, len(months))


def _merge_parts(con, res, dst, work, parts, jpath, rel, dc, kq, n_months) -> dict:
    """批檔併回 parquet(照 v0101:核列數與重複鍵 → 原子換檔 → 清批)。"""
    part_files = sorted(parts.glob("*.parquet"))
    add = sum(con.execute("SELECT COUNT(*) FROM read_parquet(%s)" % P._lit(f)).fetchone()[0] for f in part_files) if part_files else 0
    if not add:
        jpath.unlink(missing_ok=True)
        for f in parts.glob("*"):
            f.unlink()
        parts.rmdir()
        res.update(action="沒新鍵 · 不動檔", existing=(con.execute("SELECT COUNT(*) FROM %s" % rel).fetchone()[0] if rel else 0))
        return res
    old_n = con.execute("SELECT COUNT(*) FROM %s" % rel).fetchone()[0] if rel else 0
    lst = "[%s]" % ", ".join(P._lit(f) for f in part_files)
    body = ("SELECT * FROM %s UNION ALL BY NAME SELECT * FROM read_parquet(%s, union_by_name = true)" % (rel, lst)) if rel else \
           ("SELECT * FROM read_parquet(%s, union_by_name = true)" % lst)
    ok, got, got_d, err = _write_checked(con, body, dst, work, dc, kq, rel, old_n + add)
    if not ok:
        res.update(action="略過", error=err + " · 批留在 temp")
        return res
    jpath.unlink(missing_ok=True)
    for f in parts.glob("*"):
        f.unlink()
    parts.rmdir()
    res.update(action=("新建" if not rel else "補新鍵") + "(分批 %d 月 · 掃 %d 月)" % (n_months, res.get("months_scanned", n_months)),
               added=add, rows=got, dups=got_d)
    return res


def _write_checked(con, body, dst, work, dc, kq, rel, want) -> tuple:
    tmp = work / (dst.name + ".vdfsync.tmp")
    tmp.unlink(missing_ok=True)
    con.execute("COPY (SELECT * FROM (%s) ORDER BY %s NULLS LAST) TO %s (FORMAT PARQUET, COMPRESSION ZSTD)" % (body, P._q(dc), P._lit(tmp)))
    chk = "read_parquet(%s)" % P._lit(tmp)
    got = con.execute("SELECT COUNT(*) FROM %s" % chk).fetchone()[0]
    dq = "SELECT COALESCE(SUM(c - 1), 0) FROM (SELECT COUNT(*) c FROM %s GROUP BY %s HAVING COUNT(*) > 1)"
    old_d = con.execute(dq % (rel, kq)).fetchone()[0] if rel else 0
    got_d = con.execute(dq % (chk, kq)).fetchone()[0]
    if got != want or got_d != old_d:
        tmp.unlink(missing_ok=True)
        return False, got, got_d, "合併新檔驗不過:列 %d(該 %d)· 重複鍵 %d(該 %d)→ 原檔不動" % (got, want, got_d, old_d)
    e = P._replace(tmp, dst)
    if e:
        tmp.unlink(missing_ok=True)
        return False, got, got_d, e
    return True, got, got_d, None


# ---------------------------------------------------------------- ① 無日期列
def sync_undated(con, alias: str, table: str, dst: Path, work: Path) -> dict | None:
    """日期欄 NULL 或取不出 YYYYMM 的列:依同一套鍵只補 parquet 沒有的鍵。沒有這種列 → None。"""
    src = "%s.main.%s" % (alias, P._q(table))
    names = [c for c, _t in P._cols(con, src)]
    dc = P.date_col(names)
    if not dc:
        return None
    mk_s = V1._mk(dc, "s.")
    inv = "(s.%s IS NULL OR length(%s) <> 6)" % (P._q(dc), mk_s)
    n_inv = con.execute("SELECT COUNT(*) FROM %s s WHERE %s" % (src, inv)).fetchone()[0]
    if not n_inv:
        return None
    keys, rule = P.pick_key(names, V1._declared_key_v0101(con, alias, table))
    res = {"table": table, "file": dst.name, "key": keys, "key_rule": rule, "added": 0, "action": None, "error": None,
           "batches": 1, "resumed": 0, "undated_src": n_inv, "pass": "無日期列"}
    if dst.is_file():
        miss = [k for k in keys if k not in dict(P._cols(con, "read_parquet(%s)" % P._lit(dst)))]
        if miss:
            res.update(action="略過", error="無日期列:鍵欄 %s 不在既有 parquet" % miss)
            return res
    sel, err = V1._projection(con, src, dst)
    if err:
        res.update(action="略過", error="無日期列:" + err)
        return res
    rel = "read_parquet(%s)" % P._lit(dst) if dst.is_file() else None
    kq = ", ".join(P._q(k) for k in keys)
    vol = [c for c in names if c.lower() in P.VOLATILE]
    order_new = ", ".join([P._q(k) for k in keys] + ["%s DESC NULLS LAST" % P._q(v) for v in vol])
    anti = (" AND NOT EXISTS (SELECT 1 FROM %s d WHERE %s)" % (rel, _keys_cond(keys))) if rel else ""
    con.execute("CREATE OR REPLACE TEMP TABLE _u AS SELECT DISTINCT ON (%s) * FROM (SELECT %s FROM %s s WHERE %s%s) ORDER BY %s"
                % (kq, ", ".join(sel), src, inv, anti, order_new))
    n = con.execute("SELECT COUNT(*) FROM _u").fetchone()[0]
    if not n:
        res.update(action="無日期列已在 parquet · 不動檔", batches=0)
        return res
    old_n = con.execute("SELECT COUNT(*) FROM %s" % rel).fetchone()[0] if rel else 0
    body = ("SELECT * FROM %s UNION ALL BY NAME SELECT * FROM _u" % rel) if rel else "SELECT * FROM _u"
    ok, got, got_d, e = _write_checked(con, body, dst, work, dc, kq, rel, old_n + n)
    if not ok:
        res.update(action="略過", error="無日期列:" + e)
        return res
    res.update(action=("新建" if not rel else "補新鍵") + "(無日期列 %d)" % n, added=n, rows=got, dups=got_d)
    return res


def sync(home, pq_dir=None, only=None, dedup=False, start=None, stop_after=None) -> dict:
    r = _ORIG_SYNC(home, pq_dir, only, dedup, start, stop_after)
    if dedup:
        return r
    home = Path(home)
    pq_dir = Path(pq_dir or home)
    work = home / V1.SYNC_DIR
    work.mkdir(parents=True, exist_ok=True)
    con = P._duck().connect()
    con.execute("SET temp_directory = %s" % P._lit(work))
    att = P._attach(con, P.find_dbs(home))
    extra = []
    try:
        for name, alias in sorted(att.items()):
            if alias.startswith("ERR"):
                continue
            for t in P._src_tables(con, alias):
                if only and t not in only:
                    continue
                dst = pq_dir / ("%s__%s.parquet" % (P.PROTO[name], t))
                try:
                    x = sync_undated(con, alias, t, dst, work)
                except Exception as exc:  # noqa: BLE001 — 一張表壞不擋其他表
                    x = {"table": t, "file": dst.name, "action": "略過", "error": "無日期列:%s: %s" % (type(exc).__name__, str(exc)[:160])}
                if x:
                    extra.append(x)
    finally:
        con.close()
    r["results"] = list(r.get("results") or []) + extra
    wrote = [x for x in extra if str(x.get("action", "")).startswith(("新建", "補新鍵"))]
    errs = [x for x in extra if x.get("error")]
    names_w = {x["table"] for x in wrote}
    r["unchanged"] = r.get("unchanged", 0) - sum(1 for x in r["results"] if x.get("table") in names_w and not x.get("pass")
                                                 and x.get("action") == "沒新鍵 · 不動檔")
    r["written"] = r.get("written", 0) + len(wrote)
    r["added_rows"] = r.get("added_rows", 0) + sum(x.get("added") or 0 for x in wrote)
    r["errors"] = r.get("errors", 0) + len(errs)
    r["undated"] = {"tables": len(extra), "written": len(wrote), "rows": sum(x.get("added") or 0 for x in wrote),
                    "src_rows": sum(x.get("undated_src") or 0 for x in extra)}
    if errs:
        r["lamp"] = "RED"
    if wrote:
        files = sorted(p.name for p in pq_dir.glob("*.parquet") if P.PROTO_RX.match(p.name))
        r["manifest"] = P.update_manifest(pq_dir, files, r["results"])
        P.write_catalog(pq_dir, work, files)
    return r


# ---------------------------------------------------------------- ② status:起始日前的鍵不算缺
def _relamp(notes) -> str:
    if any(n.startswith("讀不了") for n in notes):
        return "RED"
    return "YELLOW" if any(any(k in n for k in YELLOW_MARKS) for n in notes) else "GREEN"


def status(home, pq_dir=None, today=None, dups=True) -> dict:
    r = _ORIG_STATUS(home, pq_dir, today, dups)
    todo = [x for x in r.get("rows") or [] if any(n.startswith("正典庫比 parquet 多") for n in x["notes"]) and x.get("db") and x.get("key")]
    if not todo:
        return r
    con = P._duck().connect()
    try:
        att = P._attach(con, P.find_dbs(Path(home)))
        gs = V2.groups()
        for x in todo:
            alias = att.get(x["db"], "ERR")
            if alias.startswith("ERR"):
                continue
            src = "%s.main.%s" % (alias, P._q(x["table"]))
            cols = [c for c, _t in P._cols(con, src)]
            dc = P.date_col(cols)
            _g, start = V2.table_start(x["table"], gs)
            sm = V1.start_month(start)
            if not dc or not sm:
                continue
            skeys = [k for k in x["key"] if k in cols] or cols
            mk = V1._mk(dc, "s.")
            scope = "NOT COALESCE(length(%s) = 6 AND %s < ?, FALSE)" % (mk, mk)        # 起始日內 + 無日期(NULL / 非日期)
            kcols = ", ".join("s." + P._q(k) for k in skeys)
            ins = con.execute("SELECT COUNT(*) FROM (SELECT DISTINCT %s FROM %s s WHERE %s)" % (kcols, src, scope), [sm]).fetchone()[0]
            out = x["src"]["keys"] - ins
            if out <= 0:
                continue
            pq = Path(r.get("pq_dir") or home) / x["file"]
            miss = con.execute("SELECT COUNT(*) FROM (SELECT DISTINCT %s FROM %s s WHERE %s AND NOT EXISTS (SELECT 1 FROM read_parquet(%s) d WHERE %s))"
                               % (kcols, src, scope, P._lit(pq), _keys_cond(skeys)), [sm]).fetchone()[0]
            notes = [n for n in x["notes"] if not n.startswith("正典庫比 parquet 多")]
            if miss:
                notes.insert(0, "正典庫比 parquet 多 %d 個鍵(起始日 %s 內)→ parquet sync" % (miss, start))
            notes.append("起始日前 %d 個鍵(範圍外,不進 parquet)" % out)
            x["missing_in_scope_keys"] = miss
            x["notes"], x["lamp"], x["out_of_range_keys"] = notes, _relamp(notes), out
    finally:
        con.close()
    lamps = [x["lamp"] for x in r["rows"]]
    r["lamp"] = P.worst(lamps) if lamps else "GRAY"
    r["counts"] = {lp: lamps.count(lp) for lp in ("GREEN", "YELLOW", "RED")}
    return r


_PATCHED = {"sync_table_batched": _swap(_ORIG_BATCHED, sync_table_batched), "sync": _swap(_ORIG_SYNC, sync),
            "status": _swap(_ORIG_STATUS, status)}
for _m in (P, V1, V2):
    _m.TAG = TAG                                                                       # 報告記本版


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(args)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else ""


def _fixture(home: Path, start: str) -> Path:
    from datetime import date, timedelta
    s0 = date.fromisoformat(start)
    db = home / "output_hub" / "mega" / "vdf_tw_market.duckdb"
    db.parent.mkdir(parents=True, exist_ok=True)
    c = P._duck().connect(str(db))
    c.execute("CREATE TABLE fx_prices(date DATE, ticker VARCHAR, close DOUBLE)")
    c.executemany("INSERT INTO fx_prices VALUES (?, ?, ?)", [(s0 - timedelta(days=3), "A", 1.0), (s0 + timedelta(days=1), "A", 2.0),
                  (s0 + timedelta(days=1), "B", 3.0), (s0 + timedelta(days=60), "A", 4.0), (s0 + timedelta(days=120), "A", 5.0)])
    c.execute("CREATE TABLE fx_earn(period VARCHAR, metric VARCHAR, value DOUBLE)")
    c.execute("INSERT INTO fx_earn VALUES ('CY2026', 'EPS', 1.0), ('Q3', 'EPS', 2.0)")
    c.execute("CREATE TABLE fx_mixed(date VARCHAR, item VARCHAR, v DOUBLE)")
    c.execute("INSERT INTO fx_mixed VALUES (?, 'a', 1.0), (NULL, 'b', 2.0), (NULL, 'c', 3.0)", [(s0 + timedelta(days=31)).isoformat()])
    c.close()
    return db


def _rows(f: Path) -> list:
    c = P._duck().connect()
    try:
        return sorted(tuple(str(v) for v in r) for r in c.execute("SELECT * FROM read_parquet(%s)" % P._lit(f)).fetchall())
    finally:
        c.close()


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存資料家;不讀本機狀態)===" % TAG, flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器 · 網路工具橋在且執行時載到 · 零 TA-Lib · 不設同意閘 · 不含本機路徑", VIA_ACCEL is not None and VIA_NET_TOOL_PATH is not None
        and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M) and "C:\\Users\\" + "tonyk" not in src)
    chk("② 換裝到前版鏈:sync_table_batched · sync · status 都換到", all(v > 0 for v in _PATCHED.values()), _PATCHED)
    _g, start = V2.table_start("fx_prices")
    start = start or "2018-01-01"
    tmp = Path(tempfile.mkdtemp(prefix="vdf_dp_v0108_"))
    try:
        h1, h2 = tmp / "h1", tmp / "h2"
        db1, db2 = _fixture(h1, start), _fixture(h2, start)
        r1 = sync(h1, start=start)
        f_px, f_earn, f_mix = h1 / "tw__fx_prices.parquet", h1 / "tw__fx_earn.parquet", h1 / "tw__fx_mixed.parquet"
        chk("③ 無日期列不再漏:period = CY2026 / Q3 建檔 2 列 · 日期空 2 列 + 有日期 1 列 = 3 列 · 起始日前 1 列不收(4 列)",
            f_earn.is_file() and len(_rows(f_earn)) == 2 and f_mix.is_file() and len(_rows(f_mix)) == 3 and len(_rows(f_px)) == 4
            and r1["errors"] == 0, (r1.get("undated"), [(x["table"], x.get("action"), x.get("error")) for x in r1["results"]]))
        before = {f.name: _sha(f) for f in (f_px, f_earn, f_mix)}
        r2 = sync(h1, start=start)
        chk("④ 重跑冪等:補 0 列 · 三檔位元不變", r2["added_rows"] == 0 and before == {f.name: _sha(f) for f in (f_px, f_earn, f_mix)},
            (r2["added_rows"], r2.get("undated")))
        V1.sync_table_batched = _ORIG_BATCHED                                        # 對照組:v0101 原本的逐月掃
        try:
            V2._SYNC_V0101(h2, None, None, False, start)
        finally:
            V1.sync_table_batched = sync_table_batched
        chk("⑤ 分月批結果與 v0101 逐月掃逐列相同(有日期的表)", _rows(h2 / "tw__fx_prices.parquet") == _rows(f_px))
        from datetime import date, timedelta
        c = P._duck().connect(str(db1))
        c.execute("INSERT INTO fx_prices VALUES (?, 'C', 9.0)", [date.fromisoformat(start) + timedelta(days=200)])
        c.close()
        r3 = sync(h1, start=start)
        px = next(x for x in r3["results"] if x.get("table") == "fx_prices" and not x.get("pass"))
        chk("⑥ 只重寫有新鍵的月:新月 +1 列 · 只做 1 批 · %s" % str(px.get("action")), px.get("added") == 1 and px.get("batches") == 1
            and px.get("months_scanned") == 1 and len(_rows(f_px)) == 5, px)
        st = status(h1)
        row = next(x for x in st["rows"] if x["table"] == "fx_prices")
        chk("⑦ status:起始日前的鍵記「起始日前 N 個鍵(範圍外)」,不再算成「正典庫比 parquet 多」",
            any(n.startswith("起始日前 1 個鍵") for n in row["notes"]) and not any(n.startswith("正典庫比 parquet 多") for n in row["notes"]),
            row["notes"])
        c = P._duck().connect()                                                      # PR 831 Codex P2 ×2:parquet 也有起始日前的鍵 · 無日期的缺鍵
        c.execute("COPY (SELECT * FROM read_parquet(%s) WHERE ticker = 'A' AND date = ?::DATE + 1 UNION ALL SELECT * FROM "
                  "(SELECT * FROM (SELECT ?::DATE - 3 AS date, 'A' AS ticker, 1.0 AS close))) TO %s (FORMAT PARQUET)"
                  % (P._lit(f_px), P._lit(tmp / "px.parquet")), [start, start])
        c.execute("COPY (SELECT * FROM read_parquet(%s) WHERE date IS NOT NULL) TO %s (FORMAT PARQUET)" % (P._lit(f_mix), P._lit(tmp / "mx.parquet")))
        c.close()
        os.replace(tmp / "px.parquet", f_px)
        os.replace(tmp / "mx.parquet", f_mix)
        st2 = status(h1)
        px2 = next(x for x in st2["rows"] if x["table"] == "fx_prices")
        mx2 = next(x for x in st2["rows"] if x["table"] == "fx_mixed")
        chk("⑦b status:parquet 也有起始日前的鍵時照樣點名起始日內的缺鍵(4)· 無日期的缺鍵(2)不算範圍外",
            px2.get("missing_in_scope_keys") == 4 and any(n.startswith("正典庫比 parquet 多 4 個鍵") for n in px2["notes"])
            and any(n.startswith("正典庫比 parquet 多 2 個鍵") for n in mx2["notes"]) and not any(n.startswith("起始日前") for n in mx2["notes"])
            and px2["lamp"] != "GREEN" and mx2["lamp"] != "GREEN", (px2["notes"], mx2["notes"]))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑧ 前版 v0107 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    import subprocess
    pr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                        timeout=900, env=dict(os.environ, PYTHONWARNINGS="ignore::SyntaxWarning"))
    last = [ln for ln in pr.stdout.splitlines() if ln.startswith("[計]")]
    chk("⑨ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, pr.returncode == 0, (last[-1:] or pr.stdout[-300:]))
    good = all(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
