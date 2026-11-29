#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG244_AsOfISORepair v0101 — 薄尾(v0100 一字不動):庫與單元檔照 VDF 資料家律各自往下找,一次一起修

主機實錄(2026-11-29):庫 vdf_tw_market.duckdb 在 <資料家>/output_hub/mega/,單元檔 tw__etf_book.parquet 在 <資料家>/ 本層。
v0100 兩個都只認 --home 那一層 → --home 給 mega 只修到庫(收據「單元檔 無」)、給上一層又找不到庫而拒跑,庫和單元檔對不上。
本版:
  ① 庫 / 單元檔先看 --home 本層,沒有就往下找(VDF 資料家律:散在多夾 → 往下找);略過 _backup / _quarantine / _tmp / selftest。
  ② 同名找到兩個以上 = 拒跑並逐一列出(不猜哪一份是正本);--db 檔 / --unit 檔 可以直接指定。
  ③ 換算、撞鍵、認不出、乾跑、備份、交易後核對、收據全照 v0100(同一支 run,只把庫夾與單元檔夾各自指對)。
  ④ 單元檔在 --home 底下找不到:照 v0100 只修庫,另印一行提示(給上一層 --home 或 --unit)。
用法:py VDF_ENG244_AsOfISORepair_v0101.py scan|fix [--home 夾] [--db 檔] [--unit 檔] [--apply] [--backup-dir 夾] | --selftest
不碰 TA-Lib · 不出網 · 不載 VCGC 程式。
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
import ast
import importlib.util
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

STEM = "VDF_ENG244_AsOfISORepair"
HERE = Path(__file__).resolve()
VERSION = "v" + HERE.stem.rsplit("_v", 1)[-1]
TAG = f"{STEM} {VERSION}"
SKIP_PARTS = ("_backup", "_quarantine", "_tmp", "selftest", ".sdd_tmp", ".probe-")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + HERE.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
DB_NAME, UNIT = PRIOR.DB_NAME, PRIOR.UNIT
_ORIG_SYNC = PRIOR.sync_unit


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def locate(home: Path, name: str) -> tuple:
    """回 (路徑 | None, 候選清單)。本層有就用本層;沒有才往下找;同名兩個以上 = 不選(候選全列)。"""
    direct = home / name
    if direct.is_file():
        return direct, [direct]
    hits = sorted(p for p in home.rglob(name) if p.is_file() and not any(x in str(p) for x in SKIP_PARTS))
    return (hits[0] if len(hits) == 1 else None), hits


def run(verb: str, home_arg=None, apply: bool = False, backup_dir=None, db_arg=None, unit_arg=None) -> int:
    home, why = PRIOR.resolve_home(home_arg)
    if home is None and not db_arg:
        print(f"[{TAG}] 拒跑 · 找不到資料家:{why}(給 --home 或 --db)")
        return 2
    if db_arg:
        db = Path(db_arg)
        if not db.is_file():
            print(f"[{TAG}] 拒跑 · --db {db} 不在")
            return 2
        if db.name != DB_NAME:                              # v0100 的 run 照檔名開庫:換名的副本會被同夾的正名檔頂替 → 寫入前就拒跑(PR #791 Codex P2)
            print(f"[{TAG}] 拒跑 · --db 檔名要是 {DB_NAME}(給的是 {db.name});換名的副本先放到單獨的夾並改回原名")
            return 2
    else:
        db, cands = locate(home, DB_NAME)
        if db is None:
            if cands:
                print(f"[{TAG}] 拒跑 · {home} 底下有 {len(cands)} 份 {DB_NAME},不猜哪份是正本(用 --db 指定):")
                for c in cands:
                    print(f"  [候選] {c}")
            else:
                print(f"[{TAG}] 拒跑 · {home} 底下都找不到 {DB_NAME}")
            return 2
    unit, ucands = (Path(unit_arg), [Path(unit_arg)]) if unit_arg else (locate(home, UNIT) if home else (None, []))
    if unit_arg and not unit.is_file():
        print(f"[{TAG}] 拒跑 · --unit {unit} 不在")
        return 2
    if unit_arg and unit.name != UNIT:                       # 同上:單元檔也是照檔名重組路徑
        print(f"[{TAG}] 拒跑 · --unit 檔名要是 {UNIT}(給的是 {unit.name});換名的副本先放到單獨的夾並改回原名")
        return 2
    if unit is None and len(ucands) > 1:
        print(f"[{TAG}] 拒跑 · 底下有 {len(ucands)} 份 {UNIT},不猜(用 --unit 指定):")
        for c in ucands:
            print(f"  [候選] {c}")
        return 2
    print(f"[{TAG}] 庫 {db}" + (f" · 單元檔 {unit}" if unit else f" · 單元檔:{home} 底下找不到(要一起修就給上一層 --home 或 --unit)"))
    bdir = Path(backup_dir) if backup_dir else (home or db.parent) / "_backup" / "asof_repair"

    def sync_here(_home, apply_, bdir_, stamp):            # 單元檔改看它自己的夾;找不到就給一個沒有單元檔的夾(= v0100 的「無」)
        return _ORIG_SYNC(unit.parent if unit else db.parent / "_no_unit_here", apply_, bdir_, stamp)
    PRIOR.sync_unit = sync_here
    try:
        return PRIOR.run(verb, str(db.parent), apply=apply, backup_dir=str(bdir))
    finally:
        PRIOR.sync_unit = _ORIG_SYNC


def selftest() -> int:
    import duckdb
    rc0 = PRIOR.selftest()
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)
    print(f"=== {TAG} 薄尾自測(庫與單元檔分層;暫存夾具)===", flush=True)
    chk("⓪ 前版 v0100 自測照過(rc 0 或只有 SKIP)", rc0 in (0, 2))
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    td = Path(tempfile.mkdtemp(prefix="vdf_eng244_v0101_"))
    old_out = os.environ.get("VIA_ASOF_REPAIR_OUT")
    os.environ["VIA_ASOF_REPAIR_OUT"] = str(td / "rep")
    try:
        home = td / "vdf_database"
        mega = home / "output_hub" / "mega"
        mega.mkdir(parents=True)
        db = mega / DB_NAME
        con = duckdb.connect(str(db))
        con.execute("CREATE TABLE etf_book(fund_code VARCHAR, fund_name VARCHAR, as_of VARCHAR)")
        con.executemany("INSERT INTO etf_book VALUES (?,?,?)", [("0050", "A", "1150913"), ("00981A", "B", "20260901"), ("0056", "C", "2026-09-20")])
        con.execute(f"COPY etf_book TO {PRIOR._lit(home / UNIT)} (FORMAT PARQUET)")
        con.close()
        (home / "_backup").mkdir()
        shutil.copy2(db, home / "_backup" / DB_NAME)               # 備份夾裡的同名庫不算候選
        rc_scan = run("scan", str(home))
        chk("② 庫在 output_hub/mega、單元檔在本層:都找得到;scan 只讀 rc 2(有可轉)", rc_scan == 2)
        rc_fix = run("fix", str(home), apply=True, backup_dir=str(td / "bk"))
        con = duckdb.connect(str(db), read_only=True)
        dbv = sorted(r[0] for r in con.execute("SELECT as_of FROM etf_book").fetchall())
        con.close()
        con = duckdb.connect()
        uv = sorted(r[0] for r in con.execute(f"SELECT CAST(as_of AS VARCHAR) FROM read_parquet({PRIOR._lit(home / UNIT)})").fetchall())
        con.close()
        want = ["2026-09-01", "2026-09-13", "2026-09-20"]
        chk("③ fix --apply 一次修到庫與單元檔(兩邊都轉成 ISO)· rc 0", rc_fix == 0 and dbv == want and uv == want, (rc_fix, dbv, uv))
        chk("④ 再 scan → 兩邊都已是 ISO · rc 0", run("scan", str(home)) == 0)
        chk("⑤ 前版 sync_unit 換回原樣(不留勾子)", PRIOR.sync_unit is _ORIG_SYNC)
        dup = home / "other"
        dup.mkdir()
        shutil.copy2(db, dup / DB_NAME)
        chk("⑥ 同名庫兩份 → 拒跑 rc 2(不猜);--db 指定就照跑", run("scan", str(home)) == 2 and run("scan", str(home), db_arg=str(db)) == 0)
        odd = td / "odd"
        odd.mkdir()
        shutil.copy2(db, odd / "copy_of_market.duckdb")
        shutil.copy2(home / UNIT, odd / "copy_unit.parquet")
        before = (db.read_bytes(), (home / UNIT).read_bytes())
        chk("⑥b --db / --unit 換名的檔 → 寫入前就拒跑 rc 2(不會改到同夾正名的那份)",
            run("fix", str(home), apply=True, db_arg=str(odd / "copy_of_market.duckdb")) == 2
            and run("fix", str(home), apply=True, db_arg=str(db), unit_arg=str(odd / "copy_unit.parquet")) == 2
            and (db.read_bytes(), (home / UNIT).read_bytes()) == before)
        shutil.rmtree(odd)
        shutil.rmtree(dup)
        rc_mega = run("scan", str(mega))
        chk("⑦ --home 給 mega:找不到單元檔 → 照 v0100 只看庫(不拒跑)", rc_mega == 0)
        chk("⑧ 找不到庫 → 拒跑 rc 2", run("scan", str(td / "rep")) == 2)
    finally:
        if old_out is None:
            os.environ.pop("VIA_ASOF_REPAIR_OUT", None)
        else:
            os.environ["VIA_ASOF_REPAIR_OUT"] = old_out
        shutil.rmtree(td, ignore_errors=True)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    chk("⑨ 本版沒有 eval / exec、不 import 別的系統;第 3 行是加速器橋標記",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"eval", "exec"} for n in ast.walk(tree))
        and not any(isinstance(n, (ast.Import, ast.ImportFrom)) and any(x in ast.unparse(n) for x in ("CGC_", "VRN", "VQG_", "VAP_", "talib")) for n in ast.walk(tree)))
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    chk("⑩ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in pub), f"{len(pub)} 支")
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · 合計 {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()

    def opt(k):
        return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    if a[:1] in (["scan"], ["fix"]):
        return run(a[0], opt("--home"), apply=(a[0] == "fix" and "--apply" in a), backup_dir=opt("--backup-dir"),
                   db_arg=opt("--db"), unit_arg=opt("--unit"))
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
