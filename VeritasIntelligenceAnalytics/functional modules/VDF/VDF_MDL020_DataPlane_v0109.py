#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_MDL020_DataPlane v0109 — 薄尾(v0100–v0108 一字不動):sync 把範圍冊 engine_dbs 列名的專用庫也收進資料家 parquet(VDF-REQ084)

主機 2026-12-14 fix46 / fix47 / fix48(唯讀盤點 → v0108 sync → 唯讀比對):
  正典庫(vdf_tw_market / vdf_global_market)缺口經 v0108 sync 已收(總目錄缺口 27 → 22);剩下的都在引擎自己的 DuckDB(專用庫)。
  其中 10 張表在資料家完全沒有 parquet(MDL006 財報 4 · 大宗商品 / 運價 / 能源 5 · EIA 1),總目錄查不到 → 違 REQ339「parquet 為本體」。
本版(sync / status / update_manifest 換裝,名稱照舊;其餘動詞照 v0108):
  ① sync 跑完前版(正典庫 · 群組起始日 · 分月批 · 無日期列)後,照範圍冊尾版 engine_dbs:在資料家底下找那本庫(深度 ≤ 4,略過備份 /
     自測 / 暫存,同名取最大),唯讀掛上,只收冊上列名的表 → <prefix>__<表>.parquet(分月批 + 無日期列,同 v0108 的做法與檢查);
     起始日 = 冊上該庫的群組起始日(有 --start 用 --start)。寫了檔才重寫清單與總目錄(每檔一個 view,同前版)。
     庫不在這台 = 略過(黃,點名);冊上的表在庫裡找不到 · 庫被鎖 · 與正典庫同前綴同表名(撞檔)= 錯(紅,不寫)。
  ② update_manifest:專用庫來的檔,清單的 db 記真正的來源庫(前版照前綴一律記成正典庫)。
  ③ status:專用庫來的檔記來源庫,另算「專用庫比 parquet 多 N 個鍵(起始日內)」→ 黃;庫不在 = 照前版只看 parquet。
  engine_dbs_pending(主機比對對不上的表)照列不收,要收 = 出範圍冊新版。
不代設同意閘;零外呼;不碰 TA-Lib;不改前版任何檔;只讀專用庫(READ_ONLY),只寫資料家 parquet / 清單 / 總目錄。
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
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "VDF_MDL020_DataPlane"
TAG = "VDF_MDL020_DataPlane v0109"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0109", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                                # v0108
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
V1 = next(m for m in MODS if "start_month" in vars(m) and "book" in vars(m))         # v0101:範圍冊 · 起始月
V2 = next(m for m in MODS if "table_start" in vars(m))                                 # v0102:群組起始日
_ORIG_SYNC = PRIOR.sync                                                                # v0108(正典庫 + 無日期列)
_ORIG_STATUS = PRIOR.status                                                            # v0108(起始日前的鍵不算缺)
_ORIG_MANIFEST = P.update_manifest
SKIP_EXTRA = ("temp", "tmp", "_archive", "_retired", "_self_test")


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


# ---------------------------------------------------------------- 範圍冊 engine_dbs
def engine_book(book: dict | None = None) -> tuple:
    """→ (專用庫清單, 冊問題)。每項 {db, prefix, group, start, tables, writer}。冊不合 = 問題列(呼叫端判紅,不猜)。"""
    b = V1.book() if book is None else book
    gs = b.get("groups") or {}
    protos = set(((b.get("params") or {}).get("protocol") or P.PROTO).values())
    out, bad, seen = [], [], set()
    for i, e in enumerate(b.get("engine_dbs") or []):
        db, pre, grp, tabs = e.get("db"), e.get("prefix"), e.get("group"), e.get("tables") or []
        if not db or not str(db).endswith(".duckdb") or "/" in str(db) or "\\" in str(db):
            bad.append("engine_dbs[%d] db 名不合:%r" % (i, db))
            continue
        if db in P.PROTO:
            bad.append("engine_dbs[%d] %s 是正典庫,不能再列成專用庫" % (i, db))
            continue
        if pre not in protos:
            bad.append("engine_dbs[%d] %s prefix %r 不在 protocol %s" % (i, db, pre, sorted(protos)))
            continue
        if grp not in gs:
            bad.append("engine_dbs[%d] %s group %r 不在 groups" % (i, db, grp))
            continue
        if not tabs or not all(isinstance(t, str) and re.fullmatch(r"[A-Za-z0-9_]+", t) for t in tabs):
            bad.append("engine_dbs[%d] %s tables 空或名不合" % (i, db))
            continue
        for t in tabs:
            if (pre, t) in seen:
                bad.append("engine_dbs %s__%s 列了兩次" % (pre, t))
            seen.add((pre, t))
        out.append({"db": db, "prefix": pre, "group": grp, "start": (gs.get(grp) or {}).get("start"), "tables": list(tabs),
                    "writer": e.get("writer")})
    return out, bad


def _file_map(engines: list) -> dict:
    """parquet 檔名 → 專用庫名(清單 / status 記來源用)。"""
    return {"%s__%s.parquet" % (e["prefix"], t): e["db"] for e in engines for t in e["tables"]}


def find_engine_db(home: Path, name: str):
    cands = []
    for pat in (name, "*/" + name, "*/*/" + name, "*/*/*/" + name, "*/*/*/*/" + name):
        for p in home.glob(pat):
            rel = [s.lower() for s in p.relative_to(home).parts[:-1]]
            if p.is_file() and not any(x in p.parts for x in P.SKIP_DIRS) and not any(x in rel for x in SKIP_EXTRA):
                cands.append(p)
    return sorted(set(cands), key=lambda p: -p.stat().st_size)[0] if cands else None


# ---------------------------------------------------------------- ① sync:專用庫
def sync(home, pq_dir=None, only=None, dedup=False, start=None, stop_after=None, engines=None) -> dict:
    r = _ORIG_SYNC(home, pq_dir, only, dedup, start, stop_after)
    if dedup:
        return r
    home = Path(home)
    pq_dir = Path(pq_dir or home)
    if engines is None:
        engines, bad = engine_book()
    else:
        engines, bad = engine_book({"groups": V2.groups(), "params": {"protocol": P.PROTO}, "engine_dbs": engines})
    res, notes = [], list(bad)
    work = home / V1.SYNC_DIR
    work.mkdir(parents=True, exist_ok=True)
    con = P._duck().connect()
    con.execute("SET temp_directory = %s" % P._lit(work))
    try:
        canon = set()
        for name, alias in P._attach(con, P.find_dbs(home)).items():
            if not alias.startswith("ERR"):
                canon |= {(P.PROTO[name], t) for t in P._src_tables(con, alias)}
        for i, e in enumerate(engines):
            want = [t for t in e["tables"] if not only or t in only]
            if not want:
                continue
            path = find_engine_db(home, e["db"])
            if path is None:
                notes.append("專用庫 %s 不在資料家(這台沒有)→ 略過 %d 表" % (e["db"], len(want)))
                res += [{"table": t, "file": "%s__%s.parquet" % (e["prefix"], t), "db": e["db"], "action": "略過 · 專用庫不在"} for t in want]
                continue
            alias = "eng%d" % i
            try:
                con.execute("ATTACH %s AS %s (READ_ONLY)" % (P._lit(path), alias))
            except Exception as exc:  # noqa: BLE001 — 被鎖 / 壞檔:這本整本記錯
                res += [{"table": t, "file": "%s__%s.parquet" % (e["prefix"], t), "db": e["db"], "action": "略過",
                         "error": "掛不上 %s: %s: %s" % (e["db"], type(exc).__name__, str(exc)[:140])} for t in want]
                continue
            have = set(P._src_tables(con, alias))
            st = start or e["start"]
            for t in want:
                dst = pq_dir / ("%s__%s.parquet" % (e["prefix"], t))
                x = {"table": t, "file": dst.name, "db": e["db"], "start": st}
                if t not in have:
                    x.update(action="略過", error="冊上列名的表 %s 不在 %s" % (t, e["db"]))
                elif (e["prefix"], t) in canon:
                    x.update(action="略過", error="與正典庫同名表撞檔 %s(只認一個擁有者 → 改冊)" % dst.name)
                else:
                    try:
                        b = PRIOR.sync_table_batched(con, alias, t, dst, work, st, stop_after)
                        u = PRIOR.sync_undated(con, alias, t, dst, work)
                        x.update({k: v for k, v in b.items() if k not in ("table", "file")})
                        x["added"] = (b.get("added") or 0) + ((u or {}).get("added") or 0)
                        if u:
                            x["undated"] = u.get("action")
                            if u.get("error"):
                                x["error"] = u["error"]
                        if b.get("error"):
                            x["error"] = b["error"]
                    except Exception as exc:  # noqa: BLE001 — 一張表壞不擋其他表
                        x.update(action="略過", error="%s: %s" % (type(exc).__name__, str(exc)[:160]))
                res.append(x)
            con.execute("DETACH %s" % alias)
    finally:
        con.close()
    wrote = [x for x in res if (x.get("added") or 0) > 0 and not x.get("error")]
    errs = [x for x in res if x.get("error")]
    r["results"] = list(r.get("results") or []) + res
    r["written"] = r.get("written", 0) + len(wrote)
    r["added_rows"] = r.get("added_rows", 0) + sum(x["added"] for x in wrote)
    r["errors"] = r.get("errors", 0) + len(errs) + len(bad)
    r["engine_dbs"] = {"dbs": len(engines), "tables": len(res), "written": len(wrote), "rows": sum(x["added"] for x in wrote),
                       "errors": len(errs) + len(bad), "notes": notes}
    if errs or bad:
        r["lamp"] = "RED"
    elif any(x.get("action", "").startswith("略過 · 專用庫不在") for x in res):
        r["lamp"] = P.worst([r.get("lamp") or "GREEN", "YELLOW"])
    if wrote:
        files = sorted(p.name for p in pq_dir.glob("*.parquet") if P.PROTO_RX.match(p.name))
        r["manifest"] = P.update_manifest(pq_dir, files, r["results"])
        r["catalog"] = P.write_catalog(pq_dir, work, files)
    return r


# ---------------------------------------------------------------- ② 清單記真正的來源庫
def update_manifest(pq_dir, files, results=None) -> str:
    out = _ORIG_MANIFEST(pq_dir, files, results)
    fm = _file_map(engine_book()[0])
    fm.update({x["file"]: x["db"] for x in results or [] if x.get("file") and x.get("db") and x["db"] not in P.PROTO})   # 本輪 sync 傳進來的專用庫
    p = Path(out)
    try:
        man = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return out
    hit = False
    for f, rec in (man.get("files") or {}).items():
        if f in fm and (rec.get("db") != fm[f] or rec.get("source") != "engine_db"):
            rec["db"], rec["source"] = fm[f], "engine_db"
            hit = True
    if hit:
        man["engine"] = TAG
        tmp = p.with_name(p.name + ".tmp")
        tmp.write_text(json.dumps(man, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, p)
    return out


# ---------------------------------------------------------------- ③ status:專用庫的檔對專用庫
def status(home, pq_dir=None, today=None, dups=True) -> dict:
    r = _ORIG_STATUS(home, pq_dir, today, dups)
    engines, bad = engine_book()
    fm = {f: e for e in engines for f in _file_map([e])}
    rows = [x for x in r.get("rows") or [] if x.get("file") in fm]
    if bad:
        r.setdefault("notes", []).extend(bad)
    if not rows:
        if bad:
            r["lamp"] = "RED"
        return r
    con = P._duck().connect()
    try:
        att = {}
        for i, e in enumerate(engines):
            path = find_engine_db(Path(home), e["db"])
            if path is None:
                continue
            try:
                con.execute("ATTACH %s AS %s (READ_ONLY)" % (P._lit(path), "eng%d" % i))
                att[e["db"]] = "eng%d" % i
            except Exception as exc:  # noqa: BLE001
                att[e["db"]] = "ERR:%s" % type(exc).__name__
        for x in rows:
            e = fm[x["file"]]
            x["db"], x["source"] = e["db"], "engine_db"
            alias = att.get(e["db"])
            if alias is None:
                x["notes"].append("專用庫 %s 不在這台 → 只看 parquet" % e["db"])
                continue
            if alias.startswith("ERR"):
                x["notes"].append("讀不了:專用庫 %s 掛不上(%s)" % (e["db"], alias[4:]))
                x["lamp"] = "RED"
                continue
            try:
                src = "%s.main.%s" % (alias, P._q(x["table"]))
                cols = [c for c, _t in P._cols(con, src)]
                skeys = [k for k in (x.get("key") or []) if k in cols] or cols
                kcols = ", ".join("s." + P._q(k) for k in skeys)
                dc, sm = P.date_col(cols), V1.start_month(e["start"])
                scope, args = "TRUE", []
                if dc and sm:
                    mk = V1._mk(dc, "s.")
                    scope, args = "NOT COALESCE(length(%s) = 6 AND %s < ?, FALSE)" % (mk, mk), [sm]
                pq = Path(r.get("pq_dir") or home) / x["file"]
                miss = con.execute("SELECT COUNT(*) FROM (SELECT DISTINCT %s FROM %s s WHERE %s AND NOT EXISTS (SELECT 1 FROM read_parquet(%s) d "
                                   "WHERE %s))" % (kcols, src, scope, P._lit(pq), PRIOR._keys_cond(skeys)), args).fetchone()[0]
            except Exception as exc:  # noqa: BLE001
                x["notes"].append("讀不了:專用庫 %s 的 %s: %s: %s" % (e["db"], x["table"], type(exc).__name__, str(exc)[:120]))
                x["lamp"] = "RED"
                continue
            x["missing_in_scope_keys"] = miss
            if miss:
                x["notes"].insert(0, "專用庫比 parquet 多 %d 個鍵(起始日 %s 內)→ parquet sync" % (miss, e["start"] or "整份"))
                x["lamp"] = P.worst([x["lamp"], "YELLOW"])
    finally:
        con.close()
    lamps = [x["lamp"] for x in r["rows"]] + (["RED"] if bad else [])
    r["lamp"] = P.worst(lamps) if lamps else "GRAY"
    r["counts"] = {lp: lamps.count(lp) for lp in ("GREEN", "YELLOW", "RED")}
    return r


_PATCHED = {"sync": _swap(_ORIG_SYNC, sync), "status": _swap(_ORIG_STATUS, status), "update_manifest": _swap(_ORIG_MANIFEST, update_manifest)}
for _m in MODS:
    if "TAG" in vars(_m) and _m is not PRIOR:
        _m.TAG = TAG                                                                   # 報告記本版


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(args)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else ""


def _rows(f: Path) -> list:
    c = P._duck().connect()
    try:
        return sorted(tuple(str(v) for v in r) for r in c.execute("SELECT * FROM read_parquet(%s)" % P._lit(f)).fetchall())
    finally:
        c.close()


def _fixture(home: Path, start: str) -> None:
    from datetime import date, timedelta
    s0 = date.fromisoformat(start)
    canon = home / "output_hub" / "mega" / "vdf_global_market.duckdb"
    canon.parent.mkdir(parents=True, exist_ok=True)
    c = P._duck().connect(str(canon))
    c.execute("CREATE TABLE fx_canon(date DATE, ticker VARCHAR, close DOUBLE)")
    c.execute("INSERT INTO fx_canon VALUES (?, 'A', 1.0)", [s0 + timedelta(days=1)])
    c.execute("CREATE TABLE fx_clash(date DATE, v DOUBLE)")
    c.close()
    eng = home / "engines" / "FX_Engine.duckdb"
    eng.parent.mkdir(parents=True, exist_ok=True)
    c = P._duck().connect(str(eng))
    c.execute("CREATE TABLE fx_px(date DATE, ticker VARCHAR, close DOUBLE)")
    c.executemany("INSERT INTO fx_px VALUES (?, ?, ?)", [(s0 - timedelta(days=5), "A", 1.0), (s0 + timedelta(days=2), "A", 2.0),
                  (s0 + timedelta(days=40), "B", 3.0)])
    c.execute("CREATE TABLE fx_fin(period VARCHAR, ticker VARCHAR, metric VARCHAR, value DOUBLE)")
    c.execute("INSERT INTO fx_fin VALUES ('FY2025', 'A', 'EPS', 1.0), (NULL, 'B', 'EPS', 2.0)")
    c.execute("CREATE TABLE fx_clash(date DATE, v DOUBLE)")
    c.execute("CREATE TABLE fx_notlisted(v DOUBLE)")
    c.close()
    bk = home / "backup" / "FX_Engine.duckdb"                                     # 備份夾的同名庫不該被選到
    bk.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(eng, bk)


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
    chk("② 換裝到前版鏈:sync · status · update_manifest 都換到", all(v > 0 for v in _PATCHED.values()), _PATCHED)
    real, bad = engine_book()
    b = V1.book()
    outs = {str(o.get("file") or o.get("name") or "") for o in b.get("outputs") or []}
    fm = _file_map(real)
    chk("③ 範圍冊尾版 engine_dbs 合規:%d 庫 %d 表 · prefix 在 protocol · group 在 groups · 不撞 outputs · pending 不在收編清單"
        % (len(real), len(fm), ), real and not bad and not (set(fm) & outs)
        and not ({(p["db"], t) for p in b.get("engine_dbs_pending") or [] for t in p.get("tables") or []}
                 & {(e["db"], t) for e in real for t in e["tables"]}), bad)
    start = "2018-01-01"
    eng = [{"db": "FX_Engine.duckdb", "prefix": "gl", "group": next(iter(V2.groups())), "tables": ["fx_px", "fx_fin"]}]
    gstart = (V2.groups()[eng[0]["group"]] or {}).get("start") or start
    tmp = Path(tempfile.mkdtemp(prefix="vdf_dp_v0109_"))
    try:
        h = tmp / "h"
        _fixture(h, gstart)
        r1 = sync(h, engines=eng)
        f_px, f_fin = h / "gl__fx_px.parquet", h / "gl__fx_fin.parquet"
        chk("④ 專用庫收進 parquet:gl__fx_px 2 列(起始日前 1 列不收)· gl__fx_fin 2 列(含無日期)· 沒列名的表不收",
            len(_rows(f_px)) == 2 if f_px.is_file() else False, (r1.get("engine_dbs"), [(x.get("table"), x.get("action"), x.get("error"))
                                                                    for x in r1["results"]]))
        chk("④b gl__fx_fin 2 列 · gl__fx_notlisted 不存在 · 本輪 0 錯", f_fin.is_file() and len(_rows(f_fin)) == 2
            and not (h / "gl__fx_notlisted.parquet").exists() and r1["engine_dbs"]["errors"] == 0, r1.get("engine_dbs"))
        cat = h / P.CATALOG
        c = P._duck().connect(str(cat), read_only=True)
        views = {x[0] for x in c.execute("SELECT view_name FROM duckdb_views() WHERE NOT internal").fetchall()}
        n_px = c.execute("SELECT COUNT(*) FROM gl__fx_px").fetchone()[0] if "gl__fx_px" in views else -1
        c.close()
        chk("⑤ 總目錄有 gl__fx_px / gl__fx_fin / gl__fx_canon 三個 view,經 view 查得到 2 列", {"gl__fx_px", "gl__fx_fin", "gl__fx_canon"} <= views
            and n_px == 2, sorted(views))
        man = json.loads((h / P.MANIFEST).read_text(encoding="utf-8"))
        chk("⑥ 清單記真正的來源庫:gl__fx_px → FX_Engine.duckdb · gl__fx_canon 照舊記正典庫",
            man["files"]["gl__fx_px.parquet"]["db"] == "FX_Engine.duckdb" and man["files"]["gl__fx_px.parquet"].get("source") == "engine_db"
            and man["files"]["gl__fx_canon.parquet"]["db"] == "vdf_global_market.duckdb", {k: v.get("db") for k, v in man["files"].items()})
        before = {f.name: _sha(f) for f in (f_px, f_fin)}
        r2 = sync(h, engines=eng)
        chk("⑦ 重跑冪等:專用庫補 0 列 · 兩檔位元不變", r2["engine_dbs"]["rows"] == 0 and before == {f.name: _sha(f) for f in (f_px, f_fin)},
            r2.get("engine_dbs"))
        from datetime import date, timedelta
        c = P._duck().connect(str(h / "engines" / "FX_Engine.duckdb"))
        c.execute("INSERT INTO fx_px VALUES (?, 'C', 9.0)", [date.fromisoformat(gstart) + timedelta(days=90)])
        c.close()
        import unittest.mock as um
        _eb = engine_book
        with um.patch.object(sys.modules[__name__], "engine_book", lambda book=None: _eb({"groups": V2.groups(),
                             "params": {"protocol": P.PROTO}, "engine_dbs": eng})):
            st = status(h)
            row = next((x for x in st["rows"] if x["file"] == "gl__fx_px.parquet"), {})
            chk("⑧ status:專用庫新列 → 「專用庫比 parquet 多 1 個鍵」黃 · 記來源庫", row.get("db") == "FX_Engine.duckdb"
                and row.get("missing_in_scope_keys") == 1 and row.get("lamp") == "YELLOW", row.get("notes"))
            r3 = sync(h, engines=eng)
            st2 = status(h)
            row2 = next((x for x in st2["rows"] if x["file"] == "gl__fx_px.parquet"), {})
        chk("⑨ 新列 sync 補 1 列 · 再看 status 不再缺", r3["engine_dbs"]["rows"] == 1 and len(_rows(f_px)) == 3
            and row2.get("missing_in_scope_keys") == 0, (r3.get("engine_dbs"), row2.get("notes")))
        r4 = sync(h, engines=eng + [{"db": "FX_Engine.duckdb", "prefix": "gl", "group": eng[0]["group"], "tables": ["fx_clash", "fx_nothere"]}])
        errs = {x["table"]: x.get("error") or "" for x in r4["results"] if x.get("db") == "FX_Engine.duckdb" and x.get("error")}
        chk("⑩ 撞正典庫同名表 · 冊上列名卻不在庫 = 紅,不寫", r4["lamp"] == "RED" and "撞檔" in errs.get("fx_clash", "")
            and "不在" in errs.get("fx_nothere", "") and not (h / "gl__fx_nothere.parquet").exists(), errs)
        r5 = sync(h, engines=[{"db": "Gone_Engine.duckdb", "prefix": "gl", "group": eng[0]["group"], "tables": ["x"]}])
        chk("⑪ 庫不在這台 = 黃(略過並點名),不是紅", r5["lamp"] == "YELLOW" and any("不在資料家" in n for n in r5["engine_dbs"]["notes"]),
            (r5["lamp"], r5["engine_dbs"]))
        _o, bad2 = engine_book({"groups": V2.groups(), "params": {"protocol": P.PROTO},
                                "engine_dbs": [{"db": "vdf_tw_market.duckdb", "prefix": "tw", "group": eng[0]["group"], "tables": ["a"]},
                                               {"db": "X.duckdb", "prefix": "zz", "group": eng[0]["group"], "tables": ["a"]},
                                               {"db": "../X.duckdb", "prefix": "gl", "group": eng[0]["group"], "tables": ["a"]}]})
        chk("⑫ 冊不合照實點名(正典庫當專用庫 · 不在 protocol 的前綴 · 帶路徑的庫名)", len(bad2) == 3 and not _o, bad2)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑬ 前版 v0108 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    import subprocess
    pr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                        timeout=900, env=dict(os.environ, PYTHONWARNINGS="ignore::SyntaxWarning"))
    last = [ln for ln in pr.stdout.splitlines() if ln.startswith("[計]")]
    chk("⑭ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, pr.returncode == 0, (last[-1:] or pr.stdout[-300:]))
    good = all(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
