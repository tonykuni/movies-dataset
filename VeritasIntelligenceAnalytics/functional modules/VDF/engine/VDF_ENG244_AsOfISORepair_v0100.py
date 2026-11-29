#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG244_AsOfISORepair v0100 — etf_book 舊列的 as_of 民國七碼 / 緊湊八碼 → ISO(一次性遷移;預設乾跑;備份只增;零網路)

來源:2026-11-28 主機實跑 hostrun ③ outputs:OUT-03 etf_book「as_of 型別 str≠date · 2426 筆轉不了(樣式 9999999×2426)」。
  ENG055 v0112 起 etf_book 新列已寫 ISO(TWSE「出表日期」民國七碼經 _iso_date 轉);v0112 當時選「舊的民國列只增不減照留(不 UPDATE)」,
  所以 v0106–v0111 寫進去的舊列一直是 1150913 這種字串,表頭冊(as_of = date)實測永遠黃。
  操作員 2026-11-28 裁定 A:出一次性轉換動作,先備份、先乾跑列數,撞鍵的跳過並列出,主機加 --apply 才寫。
動作:
  scan [--home 夾]                    只讀:列出可轉筆數 · 撞鍵筆數(轉完會跟既有 ISO 列同 fund_code + as_of)· 認不出的值(不猜)
  fix  [--home 夾] [--apply] [--backup-dir 夾]
                                       乾跑 = 同 scan + 列計畫;--apply:
                                       ① 整個 vdf_tw_market.duckdb 先複製到 <備份夾>/vdf_tw_market.pre_asof_<UTC>.duckdb(已在 = 不覆蓋,改名再試)
                                       ② 同一個交易裡 UPDATE 可轉且不撞鍵的列;撞鍵的原樣留著、逐筆列在收據
                                       ③ 交易後重數:總列數不變、可轉列歸零(撞鍵的除外),對不上就 ROLLBACK、庫不動
                                       資料家旁的單元檔 tw__etf_book.parquet 若在,同樣先備份再原子重寫(暫存檔 + os.replace)
  --selftest                           暫存夾造庫(含民國七碼 · 緊湊八碼 · 已是 ISO · 撞鍵 · 認不出的值)驗全部路徑,不碰正式資料
資料家照 VDF_MDL020 尾版的 resolve_home(--home > env VIA_VDF_DB_HOME > VDF_DataHome_SSOT);找不到 = 拒跑(rc 2),不猜路徑。
收據:<資料家>/../VIA_Reports 不碰;寫在本倉 VIA_Reports/vdf/asof_repair/ASOF_REPAIR_latest.json(+ _runs.jsonl 只增)。
換算只認兩種形狀:民國七碼 YYYMMDD(民國 80–200 年)與西元緊湊八碼 YYYYMMDD,而且要是真的日期;其餘一律「認不出」、不改、照實列。
不碰 TA-Lib · 不碰 MOPS · 不載 VCGC 程式 · 不出網。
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
import datetime as _dt
import importlib.util
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

VERSION = "v0100"
TAG = f"VDF_ENG244_AsOfISORepair {VERSION}"
HERE = Path(__file__).resolve()
VDF_DIR = HERE.parents[1]
VIA = HERE.parents[3]
DB_NAME = "vdf_tw_market.duckdb"
TABLE = "etf_book"
UNIT = "tw__etf_book.parquet"
KEYS = ("fund_code", "as_of")
ROC7 = re.compile(r"^\d{7}$")
YMD8 = re.compile(r"^\d{8}$")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


def to_iso(v):
    """民國七碼 / 西元緊湊八碼 → 'YYYY-MM-DD';其他形狀或不是真日期 = None(不猜)。已是 ISO 的值回 None(不用轉)。"""
    s = str(v).strip() if v is not None else ""
    try:
        if ROC7.match(s):
            y = int(s[:3])
            if not 80 <= y <= 200:
                return None
            return _dt.date(y + 1911, int(s[3:5]), int(s[5:7])).isoformat()
        if YMD8.match(s):
            return _dt.date(int(s[:4]), int(s[4:6]), int(s[6:8])).isoformat()
    except ValueError:
        return None
    return None


def resolve_home(home=None):
    """VDF 自己的資料家判法(MDL020 尾版);它載不起來才只認 --home / env(不猜路徑)。"""
    tails = sorted(VDF_DIR.glob("VDF_MDL020_DataPlane_v*.py"), key=_vnum)
    if tails:
        try:
            spec = importlib.util.spec_from_file_location("vdf_dp_for_eng244", tails[-1])
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            fn = getattr(mod, "resolve_home", None) or getattr(getattr(mod, "P", None), "resolve_home", None)
            if fn:
                return fn(home)
        except Exception as exc:  # noqa: BLE001 — 資料平面模組壞了照實說,退回只認明給的路徑
            why = f"MDL020 載不起來:{type(exc).__name__}"
        else:
            why = "MDL020 沒有 resolve_home"
    else:
        why = "找不到 VDF_MDL020_DataPlane"
    if home:
        return (Path(home), "--home 指定") if Path(home).is_dir() else (None, f"--home {home} 不在")
    env = os.environ.get("VIA_VDF_DB_HOME")
    if env:
        return (Path(env), "env VIA_VDF_DB_HOME") if Path(env).is_dir() else (None, f"env VIA_VDF_DB_HOME={env} 不在")
    return None, why


def plan_rows(rows: list) -> dict:
    """rows = [(fund_code, as_of)]。回 {convert: [(fund, old, new)], collide: [...], unknown: [(fund, old)], iso: n}。"""
    have = {(f, a) for f, a in rows}
    convert, collide, unknown, iso, seen = [], [], [], 0, set()
    for f, a in rows:
        s = "" if a is None else str(a).strip()
        if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
            iso += 1
            continue
        new = to_iso(s)
        if new is None:
            unknown.append((f, a))
        elif (f, new) in have or (f, new) in seen:
            collide.append((f, a, new))
        else:
            seen.add((f, new))
            convert.append((f, a, new))
    return {"convert": convert, "collide": collide, "unknown": unknown, "iso": iso, "total": len(rows)}


def _report(r: dict) -> Path:
    out = Path(os.environ.get("VIA_ASOF_REPAIR_OUT") or VIA / "VIA_Reports" / "vdf" / "asof_repair")
    out.mkdir(parents=True, exist_ok=True)
    (out / "ASOF_REPAIR_latest.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out / "ASOF_REPAIR_runs.jsonl", "a", encoding="utf-8") as fh:
        fh.write(json.dumps({k: v for k, v in r.items() if k not in ("collide", "unknown")}, ensure_ascii=False) + "\n")
    return out / "ASOF_REPAIR_latest.json"


def _backup(src: Path, bdir: Path, stamp: str) -> Path:
    bdir.mkdir(parents=True, exist_ok=True)
    dst = bdir / f"{src.stem}.pre_asof_{stamp}{src.suffix}"
    n = 1
    while dst.exists():                                   # 已在 = 不覆蓋
        dst = bdir / f"{src.stem}.pre_asof_{stamp}_{n}{src.suffix}"
        n += 1
    shutil.copy2(src, dst)
    if dst.stat().st_size != src.stat().st_size:
        raise OSError(f"備份大小不符:{dst}")
    return dst


def _lit(p: Path) -> str:
    return "'" + str(p).replace("'", "''") + "'"


def sync_unit(home: Path, apply: bool, bdir: Path, stamp: str) -> dict:
    """單元檔 tw__etf_book.parquet 自己規劃、自己對帳(不靠庫這一輪有沒有改):每次跑都重讀它、算可轉 / 撞鍵 / 認不出;
    --apply 才備份 + 暫存檔 + os.replace。庫先轉好、單元檔那次失敗 → 下一次 fix --apply 照樣補(#786 Codex P2)。"""
    import duckdb
    unit = home / UNIT
    if not unit.is_file():
        return {"file": None}
    con = duckdb.connect()
    try:
        rows = con.execute(f"SELECT fund_code, CAST(as_of AS VARCHAR) FROM read_parquet({_lit(unit)})").fetchall()
    finally:
        con.close()
    p = plan_rows(rows)
    info = {"file": str(unit), "total": p["total"], "convertible": len(p["convert"]), "collide": len(p["collide"]),
            "unknown": len(p["unknown"]), "state": "DRY"}
    print(f"  [單元檔] {unit.name} · 總 {p['total']} · 可轉 {len(p['convert'])} · 撞鍵 {len(p['collide'])} · 認不出 {len(p['unknown'])}")
    if not apply or not p["convert"]:
        info["state"] = "DRY" if not apply else "NOTHING"
        return info
    ubk = _backup(unit, bdir, stamp)
    tmp = unit.with_name(unit.name + ".sdd_tmp")
    con = duckdb.connect()
    try:
        con.execute(f"CREATE TABLE u AS SELECT * FROM read_parquet({_lit(unit)})")
        con.executemany("UPDATE u SET as_of = ? WHERE fund_code = ? AND CAST(as_of AS VARCHAR) = ?",
                        [(n, f, a) for f, a, n in p["convert"]])
        con.execute(f"COPY u TO {_lit(tmp)} (FORMAT PARQUET, COMPRESSION ZSTD)")
        n1 = con.execute(f"SELECT COUNT(*) FROM read_parquet({_lit(tmp)})").fetchone()[0]
    finally:
        con.close()
    if n1 != p["total"]:
        tmp.unlink(missing_ok=True)
        raise OSError(f"單元檔列數不符 {n1} vs {p['total']}(原檔沒動)")
    os.replace(tmp, unit)
    info.update(state="APPLIED", backup=str(ubk), updated=len(p["convert"]))
    print(f"  [單元檔] 已轉 {len(p['convert'])} 筆(備份 {ubk.name})")
    return info


def run(verb: str, home_arg=None, apply: bool = False, backup_dir=None) -> int:
    """庫與單元檔各自規劃、各自轉;任一邊還有沒轉成 ISO 的列(撞鍵或認不出)= rc 2,不假綠(#786 Codex P2)。"""
    import duckdb
    home, why = resolve_home(home_arg)
    if home is None:
        print(f"[{TAG}] 拒跑 · 找不到資料家:{why}(給 --home)")
        return 2
    db = home / DB_NAME
    if not db.is_file():
        print(f"[{TAG}] 拒跑 · {db} 不在")
        return 2
    apply = bool(apply and verb == "fix")
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    bdir = Path(backup_dir) if backup_dir else home / "_backup" / "asof_repair"
    con = duckdb.connect(str(db), read_only=True)
    try:
        if TABLE not in {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}:
            print(f"[{TAG}] 拒跑 · {DB_NAME} 沒有 {TABLE} 表")
            return 2
        rows = con.execute(f'SELECT fund_code, CAST(as_of AS VARCHAR) FROM "{TABLE}"').fetchall()
    finally:
        con.close()
    p = plan_rows(rows)
    res = {"tool": TAG, "verb": verb, "apply": apply, "home": str(home), "db": str(db), "at": stamp,
           "total": p["total"], "iso_already": p["iso"], "convertible": len(p["convert"]), "collide": [list(x) for x in p["collide"]],
           "unknown": [list(x) for x in p["unknown"][:200]], "unknown_n": len(p["unknown"])}
    print(f"[{TAG}] {verb} · {db.name}.{TABLE} · 總 {p['total']} · 已是 ISO {p['iso']} · 可轉 {len(p['convert'])} · "
          f"撞鍵 {len(p['collide'])}(不動) · 認不出 {len(p['unknown'])}(不動)")
    for f, a, n in p["collide"][:10]:
        print(f"  [撞鍵] {f} · {a} → {n} 已有同鍵 ISO 列,留原樣")
    for f, a in p["unknown"][:10]:
        print(f"  [認不出] {f} · {a!r}")
    if not apply:
        res["state"] = "DRY"
        if verb == "fix":
            print(f"  [乾跑] 沒寫任何東西。要寫:fix --apply(會先把整個 {DB_NAME} 備份)")
    elif not p["convert"]:
        res["state"] = "NOTHING"
    else:
        bk = _backup(db, bdir, stamp)
        res["db_backup"] = str(bk)
        print(f"  [備份] {bk}")
        con = duckdb.connect(str(db))
        try:
            con.execute("BEGIN TRANSACTION")
            try:
                con.executemany(f'UPDATE "{TABLE}" SET as_of = ? WHERE fund_code = ? AND CAST(as_of AS VARCHAR) = ?',
                                [(n, f, a) for f, a, n in p["convert"]])
                after = con.execute(f'SELECT fund_code, CAST(as_of AS VARCHAR) FROM "{TABLE}"').fetchall()
                p2 = plan_rows(after)
                if len(after) != p["total"] or p2["convert"] or len(p2["collide"]) != len(p["collide"]):
                    con.execute("ROLLBACK")
                    res["state"] = "ROLLED_BACK"
                    print(f"[{TAG}] RED · 交易後核對不符(列 {len(after)} vs {p['total']} · 剩可轉 {len(p2['convert'])})→ 已 ROLLBACK,庫沒動")
                    print(f"[收據] {_report(res)}")
                    return 1
                con.execute("COMMIT")
            except Exception:
                con.execute("ROLLBACK")
                raise
        finally:
            con.close()
        res.update(state="APPLIED", updated=len(p["convert"]))
        print(f"  [庫] 已轉 {len(p['convert'])} 筆 · 還原:把 {bk.name} 複製回 {db.name}")
    unit = sync_unit(home, apply, bdir, stamp)
    res["unit"] = unit
    left = bool(p["collide"] or p["unknown"] or (not apply and p["convert"])
                or (unit.get("file") and (unit["collide"] or unit["unknown"] or (not apply and unit["convertible"]))))
    lamp = "YELLOW" if left else "GREEN"
    print(f"[{TAG}] {lamp} · 庫 {res['state']} · 單元檔 {unit.get('state', '無')}"
          + (" · 還有沒轉成 ISO 的列(撞鍵 / 認不出 / 未 --apply)" if left else ""))
    print(f"[收據] {_report(res)}")
    return 2 if left else 0


def selftest() -> int:
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)

    print(f"=== {TAG} · 自測(暫存夾造庫;不碰正式資料 · 零網路)===", flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 換算:民國七碼 · 緊湊八碼 → ISO;假日期 / 其他形狀 / 已是 ISO → None(不猜)",
        to_iso("1150913") == "2026-09-13" and to_iso("20260913") == "2026-09-13" and to_iso("1151332") is None
        and to_iso("0750101") is None and to_iso("2026-09-13") is None and to_iso("abc") is None and to_iso(None) is None)
    try:
        import duckdb
    except ImportError:
        print("  [SKIP] ③–⑧ 需 duckdb(本機缺件)→ 黃", flush=True)
        print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · SKIP 6", flush=True)
        return 1 if not all(ok) else 2
    td = Path(tempfile.mkdtemp(prefix="vdf_eng244_"))
    old_out = os.environ.get("VIA_ASOF_REPAIR_OUT")
    os.environ["VIA_ASOF_REPAIR_OUT"] = str(td / "rep")
    try:
        home = td / "home"
        home.mkdir()
        db = home / DB_NAME
        con = duckdb.connect(str(db))
        con.execute("CREATE TABLE etf_book(fund_code VARCHAR, fund_name VARCHAR, fund_type VARCHAR, is_active BOOLEAN, tracking_index VARCHAR, as_of VARCHAR)")
        data = [("0050", "A", "x", False, "i", "1150913"), ("0050", "A", "x", False, "i", "2026-09-20"),
                ("00981A", "B", "x", True, "i", "20260901"), ("0056", "C", "x", False, "i", "1150920"),
                ("0056", "C", "x", False, "i", "2026-09-20"), ("9999", "D", "x", False, "i", "115/09/13")]
        con.executemany("INSERT INTO etf_book VALUES (?,?,?,?,?,?)", data)
        con.execute(f"COPY etf_book TO '{home / UNIT}' (FORMAT PARQUET)")
        con.close()
        sha0 = db.read_bytes()
        rc_scan = run("scan", str(home))
        chk("③ scan 只讀:庫位元不變;有可轉 / 撞鍵 / 認不出 → rc 2", rc_scan == 2 and db.read_bytes() == sha0)
        rep = json.loads((td / "rep" / "ASOF_REPAIR_latest.json").read_text(encoding="utf-8"))
        chk("④ 計畫:可轉 2(民國七碼 + 緊湊八碼)· 撞鍵 1(0056 1150920 → 已有 2026-09-20)· 認不出 1 · 已是 ISO 2",
            rep["convertible"] == 2 and len(rep["collide"]) == 1 and rep["unknown_n"] == 1 and rep["iso_already"] == 2, rep)
        rc_dry = run("fix", str(home), apply=False)
        chk("⑤ fix 沒帶 --apply = 乾跑,庫位元不變", rc_dry == 2 and db.read_bytes() == sha0)
        rc_ap = run("fix", str(home), apply=True, backup_dir=str(td / "bk"))
        c2 = duckdb.connect(str(db), read_only=True)
        rows = sorted(c2.execute("SELECT fund_code, as_of FROM etf_book").fetchall())
        c2.close()
        chk("⑥ --apply:可轉的改成 ISO;撞鍵與認不出的原樣留著;總列數不變",
            rows == sorted([("0050", "2026-09-13"), ("0050", "2026-09-20"), ("00981A", "2026-09-01"), ("0056", "1150920"),
                            ("0056", "2026-09-20"), ("9999", "115/09/13")]) and rc_ap == 2, rows)
        bks = list((td / "bk").glob("vdf_tw_market.pre_asof_*.duckdb"))
        chk("⑦ 寫入前整庫備份(位元與原庫相同)· 單元檔也備份並同步", len(bks) == 1 and bks[0].read_bytes() == sha0
            and len(list((td / "bk").glob("tw__etf_book.pre_asof_*.parquet"))) == 1
            and sorted(duckdb.connect().execute(f"SELECT as_of FROM read_parquet('{home / UNIT}') WHERE fund_code='00981A'").fetchall()) == [("2026-09-01",)])
        rc_again = run("fix", str(home), apply=True, backup_dir=str(td / "bk"))
        chk("⑧ 冪等:再跑一次沒有可轉的 → 不再備份、不寫", rc_again == 2 and len(list((td / "bk").glob("vdf_tw_market.pre_asof_*.duckdb"))) == 1)
        h2 = td / "home2"
        h2.mkdir()
        c3 = duckdb.connect(str(h2 / DB_NAME))
        c3.execute("CREATE TABLE etf_book(fund_code VARCHAR, as_of VARCHAR)")
        c3.executemany("INSERT INTO etf_book VALUES (?,?)", [("0050", "1150913"), ("0050", "2026-09-13")])
        c3.close()
        chk("⑧b 只剩撞鍵(沒有認不出)→ scan 與 fix --apply 都回 rc 2,不假綠(#786 Codex P2)",
            run("scan", str(h2)) == 2 and run("fix", str(h2), apply=True, backup_dir=str(td / "bk2")) == 2)
        h3 = td / "home3"
        h3.mkdir()
        c4 = duckdb.connect(str(h3 / DB_NAME))
        c4.execute("CREATE TABLE etf_book(fund_code VARCHAR, as_of VARCHAR)")
        c4.executemany("INSERT INTO etf_book VALUES (?,?)", [("0050", "2026-09-13")])     # 庫已轉好
        c4.execute(f"COPY (SELECT '0050' AS fund_code, '1150913' AS as_of) TO {_lit(h3 / UNIT)} (FORMAT PARQUET)")  # 單元檔上次沒同步到
        c4.close()
        rc_u = run("fix", str(h3), apply=True, backup_dir=str(td / "bk3"))
        u_after = duckdb.connect().execute(f"SELECT as_of FROM read_parquet({_lit(h3 / UNIT)})").fetchall()
        chk("⑧c 庫已轉好、單元檔上次失敗沒同步 → 再跑 fix --apply 照樣補好單元檔(#786 Codex P2)",
            rc_u == 0 and u_after == [("2026-09-13",)], (rc_u, u_after))
        chk("⑨ 找不到資料家 → 拒跑 rc 2(不猜路徑)", run("scan", str(td / "nope")) == 2)
    finally:
        if old_out is None:
            os.environ.pop("VIA_ASOF_REPAIR_OUT", None)
        else:
            os.environ["VIA_ASOF_REPAIR_OUT"] = old_out
        shutil.rmtree(td, ignore_errors=True)
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()

    def opt(k):
        return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else None
    if a[:1] in (["scan"], ["fix"]):
        return run(a[0], opt("--home"), apply=(a[0] == "fix" and "--apply" in a), backup_dir=opt("--backup-dir"))
    print(__doc__)
    return 0


if __name__ == "__main__":
    sys.exit(main())
