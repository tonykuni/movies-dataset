#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
# [VIA:NET-BRIDGE:v0100] 本引擎只讀本機 VDF 資料庫 · 不連網
"""VRN2_VDFBridge v0101 — 薄尾(v0100 一字不動):VRN-2 → VDF 唯讀上下文(context)+ 唯讀連線 open_readonly()

操作員 2026-11-30 同意「跨系統唯讀交接橋:把 VDF 產出的 ZSTD Parquet 與 DuckDB 視圖封裝成 VRN 報告引擎可安全讀取的只讀上下文」。
同功能已有 v0100(探測模式)→ 不另做 VIA_CrossSystem_ReceiptBridge,照「重複功能先併」在 VRN 自己的家族出新版號。
  context  掃 VDF 資料夾的 *.parquet(只讀檔尾 metadata:欄名 · 型別 · 列數)與 *.duckdb(read_only 開:表 / 視圖 · 欄 · 列數),
           每檔 sha256(大檔只記大小與時間,標 SKIPPED_LARGE)→ 收據寫 VRN 自己的夾(VIA_Reports/vrn2/vdf_bridge/VRN2_VDFContext_latest.json)。
           收據只有結構與 schema,不含任何資料內容(資料邊界)。
  open_readonly(data_home) → 記憶體 DuckDB 連線:每個 parquet 一個視圖、每個 .duckdb 以 READ_ONLY 掛上;VRN 引擎只讀用。
  VDF 不在(資料夾沒有 / 空)→ VDF_ABSENT(灰,rc 2),不丟例外(系統獨立:VRN 不靠 VDF 也要載得起來)。
  不匯入任何 VCGC / VDF 模組;不寫 VDF 任何檔。
用法:python VRN2_VDFBridge_v0101.py --context --data-home <VDF 資料夾> [--out 夾] [--json] | 其餘照 v0100(--probe · --selftest)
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import datetime
import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "VRN2_VDFBridge"
VERSION = "v0101"
TAG = "VRN2_VDFBridge v0101"
VERBS = ("--context", "--probe", "--selftest")
SHA_MAX_BYTES = 256 * 1024 * 1024                              # 超過只記大小與時間(不為算雜湊讀整個大檔)
MAX_FILES = 6000


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0101", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0100
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _sha(p: Path) -> str:
    if p.stat().st_size > SHA_MAX_BYTES:
        return "SKIPPED_LARGE"
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _view_name(rel: str) -> str:
    return "v_" + re.sub(r"\W+", "_", re.sub(r"\.parquet$", "", rel, flags=re.I)).strip("_").lower()


def _unique(name: str, rel: str, used: set) -> str:
    """名字撞了(tw/prices.parquet 與 tw_prices.parquet 都成 v_tw_prices)→ 加路徑雜湊尾碼,保證唯一且穩定(PR #816 Codex P2)。"""
    out = name
    if out in used:
        h = hashlib.sha1(rel.encode("utf-8")).hexdigest()[:8]
        out, n = "%s_%s" % (name, h), 2
        while out in used:                                   # 尾碼名也可能已被別的檔佔走(A_B_<雜湊>.parquet)→ 再加序號直到沒人用
            out, n = "%s_%s_%d" % (name, h, n), n + 1
    used.add(out)
    return out


def _files(home: Path) -> tuple:
    """→ (parquet 檔, duckdb 檔, 是否被上限截斷)。超過 MAX_FILES 不默默略過:回 truncated=True(PR #816 Codex P2)。"""
    pq, db, truncated = [], [], False
    for p in sorted(home.rglob("*")):
        if p.is_file() and not p.is_symlink() and p.suffix.lower() in (".parquet", ".duckdb"):
            if len(pq) + len(db) >= MAX_FILES:
                truncated = True
                break
            (pq if p.suffix.lower() == ".parquet" else db).append(p)
    return pq, db, truncated


def context(data_home: Path, out_dir: Path | None = None, write: bool = True) -> dict:
    """VDF 資料夾 → 結構收據(只有 schema · 列數 · sha256);不讀資料內容、不寫 VDF。"""
    home = Path(data_home) if data_home else None
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    if home is None or not home.is_dir():
        return {"version": VERSION, "ts": now, "status": "VDF_ABSENT", "lamp": "GRAY", "data_home": str(home), "datasets": []}
    pq, db, truncated = _files(home)
    if not pq and not db:
        return {"version": VERSION, "ts": now, "status": "VDF_ABSENT", "lamp": "GRAY", "data_home": str(home), "datasets": [], "why": "沒有 parquet / duckdb"}
    duck = importlib.util.find_spec("duckdb") and __import__("duckdb")
    pa = importlib.util.find_spec("pyarrow") and __import__("pyarrow.parquet", fromlist=["parquet"])
    sets, errors, used = [], [], set()
    for p in pq:
        rel = p.relative_to(home).as_posix()
        try:
            if pa:
                md = pa.ParquetFile(str(p))
                cols = [{"name": f.name, "type": str(f.type)} for f in md.schema_arrow]
                rows = md.metadata.num_rows
            elif duck:
                with duck.connect() as c:
                    cols = [{"name": r[0], "type": r[1]} for r in c.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(p)]).fetchall()]
                    rows = c.execute("SELECT COUNT(*) FROM read_parquet(?)", [str(p)]).fetchone()[0]
            else:
                raise RuntimeError("NO_PARQUET_READER")
            sets.append({"kind": "parquet", "file": rel, "view": _unique(_view_name(rel), rel, used), "columns": cols, "rows": int(rows),
                         "bytes": p.stat().st_size, "sha256": _sha(p)})
        except Exception as e:  # noqa: BLE001 — 一檔壞了照實記,不拖垮別檔
            errors.append({"file": rel, "error": type(e).__name__})
    for p in db:
        rel = p.relative_to(home).as_posix()
        if not duck:
            errors.append({"file": rel, "error": "NO_DUCKDB"})
            continue
        try:
            with duck.connect(str(p), read_only=True) as c:
                objs = c.execute("SELECT table_schema, table_name, table_type FROM information_schema.tables "
                                 "WHERE table_schema NOT IN ('information_schema','pg_catalog') AND table_catalog = current_database() "
                                 "ORDER BY table_schema, table_name").fetchall()
                tables = []
                for schema, name, typ in objs:                  # 保留 schema(VDF 有表放在 canon 之類的 schema 下,PR #816 Codex P2)
                    q = '"%s"."%s"' % (schema.replace('"', '""'), name.replace('"', '""'))
                    cols = [{"name": r[0], "type": r[1]} for r in c.execute("DESCRIBE " + q).fetchall()]
                    rows = c.execute("SELECT COUNT(*) FROM " + q).fetchone()[0] if typ == "BASE TABLE" else None
                    tables.append({"schema": schema, "name": name, "type": "view" if typ == "VIEW" else "table", "columns": cols, "rows": rows})
            sets.append({"kind": "duckdb", "file": rel, "alias": _unique(_view_name(rel.replace(".duckdb", "")).replace("v_", "db_", 1), rel, used),
                         "tables": tables, "bytes": p.stat().st_size, "sha256": _sha(p)})
        except Exception as e:  # noqa: BLE001
            errors.append({"file": rel, "error": type(e).__name__})
    status = ("PARTIAL" if truncated else "READY") if sets else "UNREADABLE"
    rep = {"version": VERSION, "ts": now, "status": status,
           "lamp": "GREEN" if sets and not errors and not truncated else ("YELLOW" if sets else "RED"),
           "data_home": str(home), "parquet": len(pq), "duckdb": len(db), "datasets": sets, "errors": errors,
           "truncated": truncated, "file_limit": MAX_FILES,
           "boundary": "只有結構與 schema(欄名 · 型別 · 列數 · sha256);不含資料內容"}
    if write:
        out = Path(out_dir) if out_dir else HERE.parents[2] / "VIA_Reports" / "vrn2" / "vdf_bridge"
        out.mkdir(parents=True, exist_ok=True)
        tmp = out / "VRN2_VDFContext_latest.json.sdd_tmp"
        tmp.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(out / "VRN2_VDFContext_latest.json")
        rep["receipt"] = str(out / "VRN2_VDFContext_latest.json")
    return rep


def open_readonly(data_home: Path, ctx: dict | None = None, allow_partial: bool = False):
    """VRN 引擎用:記憶體 DuckDB · 每個 parquet 一個視圖 · 每個 .duckdb READ_ONLY 掛上。VDF 不在 → None(由呼叫端走退路)。
    掃描被上限截斷(PARTIAL)→ 預設也回 None,呼叫端明說 allow_partial=True 才給不完整的集合。"""
    ctx = ctx or context(data_home, write=False)
    ok = ctx["status"] == "READY" or (allow_partial and ctx["status"] == "PARTIAL")
    if not ok or not importlib.util.find_spec("duckdb"):
        return None
    import duckdb  # noqa: PLC0415
    con = duckdb.connect()
    home = Path(data_home)
    for s in ctx["datasets"]:
        path = str(home / s["file"]).replace("'", "''")
        if s["kind"] == "parquet":
            con.execute("CREATE VIEW \"%s\" AS SELECT * FROM read_parquet('%s')" % (s["view"], path))
        else:
            con.execute("ATTACH '%s' AS \"%s\" (READ_ONLY)" % (path, s["alias"]))
    return con


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    if "--context" in a:
        dh = a[a.index("--data-home") + 1] if "--data-home" in a else os.environ.get("VRN_VDF_DATA_HOME")
        out = a[a.index("--out") + 1] if "--out" in a else None
        rep = context(Path(dh) if dh else None, Path(out) if out else None)
        if "--json" in a:
            print(json.dumps(rep, ensure_ascii=False))
        else:
            print("[計] VRN2 唯讀上下文 · %s · %s · parquet %s · duckdb %s · 資料集 %d · 錯 %d · 收據 %s" % (
                rep["lamp"], rep["status"], rep.get("parquet", 0), rep.get("duckdb", 0), len(rep["datasets"]), len(rep.get("errors", [])),
                rep.get("receipt", "—")))
        return {"GREEN": 0, "YELLOW": 2, "GRAY": 2}.get(rep["lamp"], 1)
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    import subprocess
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 零網路 · 不寫 VDF)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    absent = context(None, write=False)
    with tempfile.TemporaryDirectory() as td:
        empty = context(Path(td), write=False)
    chk("② VDF 不在 / 空夾 → VDF_ABSENT 灰,不丟例外 · open_readonly 回 None(VRN 走退路)",
        absent["status"] == empty["status"] == "VDF_ABSENT" and absent["lamp"] == "GRAY" and open_readonly(Path("/nonexistent_vdf")) is None, (absent, empty))
    if not (importlib.util.find_spec("duckdb") and importlib.util.find_spec("polars")):
        chk("③ duckdb / polars 在(本境沒有 → 黃)", False, "missing")
    else:
        import duckdb
        import polars as pl
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "vdf_database"
            (home / "tw").mkdir(parents=True)
            pl.DataFrame({"ticker": ["2330", "8358"], "px": [1130.0, 50.0]}).write_parquet(home / "tw" / "VDF_TW_PriceDaily.parquet", compression="zstd")
            with duckdb.connect(str(home / "vdf_catalog.duckdb")) as c:
                c.execute("CREATE TABLE listing AS SELECT * FROM (VALUES ('2330','TWSE'),('8358','TPEX'),('2317','TWSE')) t(ticker, market)")
                c.execute("CREATE VIEW v_twse AS SELECT * FROM listing WHERE market='TWSE'")
                c.execute("CREATE SCHEMA canon")
                c.execute("CREATE TABLE canon.sector AS SELECT * FROM (VALUES ('IT', 0.3), ('FIN', 0.1)) t(sector, w)")
            before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in home.rglob("*") if p.is_file()}
            out = Path(td) / "out"
            rep = context(home, out)
            pqs = [s for s in rep["datasets"] if s["kind"] == "parquet"]
            dbs = [s for s in rep["datasets"] if s["kind"] == "duckdb"]
            tbl = {t["name"]: t for t in dbs[0]["tables"]} if dbs else {}
            canon = tbl.get("sector", {})
            chk("③ context:parquet 欄名 · 列數 · sha256 · duckdb 表 + 視圖都列出(含非預設 schema canon 的表,PR #816 Codex P2)· 收據寫 VRN 自己的夾 · 綠",
                rep["lamp"] == "GREEN" and pqs and pqs[0]["rows"] == 2 and [c["name"] for c in pqs[0]["columns"]] == ["ticker", "px"]
                and len(pqs[0]["sha256"]) == 64 and tbl.get("listing", {}).get("rows") == 3 and tbl.get("v_twse", {}).get("type") == "view"
                and (out / "VRN2_VDFContext_latest.json").is_file() and canon.get("schema") == "canon" and canon.get("rows") == 2
                and not rep["errors"], rep)
            receipt = (out / "VRN2_VDFContext_latest.json").read_text(encoding="utf-8")
            chk("④ 收據只有結構,不含資料內容(1130.0 · TPEX 這類值不在收據裡)", "1130" not in receipt and "TPEX" not in receipt, receipt[:200])
            con = open_readonly(home, rep)
            got = con.execute("SELECT COUNT(*) FROM %s" % pqs[0]["view"]).fetchone()[0]
            got2 = con.execute("SELECT COUNT(*) FROM %s.v_twse" % dbs[0]["alias"]).fetchone()[0]
            try:
                con.execute("CREATE TABLE %s.hack AS SELECT 1" % dbs[0]["alias"])
                wrote = True
            except Exception:  # noqa: BLE001
                wrote = False
            con.close()
            after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in home.rglob("*") if p.is_file()}
            chk("⑤ open_readonly:parquet 視圖與 duckdb 視圖讀得到 · 寫入被擋(READ_ONLY)· VDF 檔前後 sha256 一字不變",
                got == 2 and got2 == 2 and not wrote and before == after, (got, got2, wrote))
    if importlib.util.find_spec("polars"):
        import polars as pl
        global MAX_FILES
        keep = MAX_FILES
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            for k in range(3):
                pl.DataFrame({"a": [k]}).write_parquet(home / ("p%d.parquet" % k))
            MAX_FILES = 2
            try:
                part = context(home, write=False)
                con_none = open_readonly(home, part)
                con_ok = open_readonly(home, part, allow_partial=True)
            finally:
                MAX_FILES = keep
            chk("⑦ 檔數超過上限 → PARTIAL 黃 · truncated=True(不冒稱 READY 綠)· open_readonly 預設拒給、allow_partial 才給(PR #816 Codex P2)",
                part["status"] == "PARTIAL" and part["lamp"] == "YELLOW" and part["truncated"] and len(part["datasets"]) == 2
                and con_none is None and con_ok is not None, {k: part[k] for k in ("status", "lamp", "truncated")})
            if con_ok is not None:
                con_ok.close()
    if importlib.util.find_spec("polars") and importlib.util.find_spec("duckdb"):
        import polars as pl
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            (home / "tw").mkdir()
            pl.DataFrame({"a": [1]}).write_parquet(home / "tw" / "prices.parquet")
            pl.DataFrame({"a": [1, 2]}).write_parquet(home / "tw_prices.parquet")
            cx = context(home, write=False)
            views = [d["view"] for d in cx["datasets"]]
            con = open_readonly(home, cx)
            counts = sorted(con.execute("SELECT COUNT(*) FROM %s" % v).fetchone()[0] for v in views) if con else []
            if con:
                con.close()
        chk("⑧ 路徑正規化撞名(tw/prices · tw_prices)→ 加穩定雜湊尾碼 · 兩個視圖都開得起來(PR #816 Codex P2)",
            len(set(views)) == 2 and counts == [1, 2], (views, counts))
    used, h = set(), hashlib.sha1(b"a_b.parquet").hexdigest()[:8]
    names = [_unique(_view_name(r), r, used) for r in ("A_B_%s.parquet" % h.upper(), "a/b.parquet", "a_b.parquet")]
    chk("⑨ 尾碼名已被別的檔佔走(A_B_<雜湊>.parquet 先掃到)→ 再加序號,三個名字仍各不相同(PR #816 Codex P2)",
        len(set(names)) == 3, names)
    env = dict(os.environ, PYTHONUTF8="1")
    rr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", env=env, timeout=600)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    cross = [n for n in names if re.match(r"(CGC_|VCGC|VDF_|vcgc)", n or "")]
    chk("⑥ 直接前版 v0100 自測 rc 0 · 第 3 行標記 · 語法樹真匯入加速器 · 不出網 · 不匯入 VCGC / VDF 模組(系統獨立)",
        rr.returncode == 0 and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names) and not cross, (rr.returncode, cross, rr.stdout[-200:]))
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
