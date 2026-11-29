#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_ENG071_CnyesFusion v0104 — 薄尾(v0103 一字不動):鉅亨「資料更新日」併進共識日表的視圖 consensus_daily_asof

操作員 2026-11-29:「consensus_daily 也帶鉅亨更新日,出新版」→ 裁定「另開視圖」(不加欄)。
  鉅亨 targetPrice 回包的 rateDate(頁面上那個灰色「資料更新」日期)v0103 起已存在 consensus_observations.provider_asof_raw;
  consensus_daily 是 ENG069 / ENG070 / ENG071 三支照位置寫的 14 欄舊表(ENG069 明訂不加欄;加欄會弄壞三支寫入)。
本版:
  ① run 寫完庫之後(不論 rc)重建視圖 consensus_daily_asof = consensus_daily 全欄 + provider_asof
     (同 snapshot_date · code · source 的 consensus_observations.provider_asof_raw;一天多個修訂取最大;沒有 = NULL,不拿擷取日頂替)。
     consensus_observations 還不在 → 視圖照建,provider_asof 一律 NULL。consensus_daily 還不在 → 不建(照實)。
  ② 新動詞 --asof(唯讀):近 N 次擷取日的 鉅亨列數 · 有更新日的列數 · 最早 / 最晚更新日(給操作員一行查,取代貼不進 PowerShell 的 python -c)。
  ③ 呼叫端設在尾版上的 os / DB_TW / _store / _net / _get(CI 測試的慣例)每次進 run / status 前寫到本體 v0103(同 VRN_ENG070 v0106 的做法)。
其餘全照 v0103(全名冊 · 正確市場 · rateDate 與抓取時點分存 · 完整回包 · 同日增量 · 雙同意閘 fail-closed · 網路經 SUP_MDL740)。
用法:python VRN_ENG071_CnyesFusion_v0104.py run [codes…] | --status | --asof [N] | --selftest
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
import importlib.util
import re
import sys
from pathlib import Path

VERSION = "v0104"
_STEM = "VRN_ENG071_CnyesFusion"
TAG = f"{_STEM} {VERSION}"
HERE = Path(__file__).resolve()
VIEW = "consensus_daily_asof"
SOURCE = "CNYES_FACTSET"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + HERE.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
_SYNC = ("os", "DB_TW", "_store", "_net", "_get")
os = PRIOR.os                                  # noqa: A001 — 呼叫端(CI 測試)會換掉這幾個名稱,run 前寫回本體
DB_TW = PRIOR.DB_TW
_store = PRIOR._store
_net = PRIOR._net
_get = PRIOR._get


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _sync():
    g = globals()                              # 不經 sys.modules:CI 測試用 spec_from_file_location 載入、沒登記進 sys.modules
    for n in _SYNC:
        setattr(PRIOR, n, g[n])


def view_sql(have_obs: bool) -> str:
    if not have_obs:
        return f"CREATE OR REPLACE VIEW {VIEW} AS SELECT d.*, CAST(NULL AS VARCHAR) AS provider_asof FROM consensus_daily d"
    return (f"CREATE OR REPLACE VIEW {VIEW} AS "
            "SELECT d.*, o.provider_asof FROM consensus_daily d LEFT JOIN ("
            "  SELECT snapshot_date, code, source, max(provider_asof_raw) AS provider_asof "
            "  FROM consensus_observations WHERE provider_asof_raw IS NOT NULL GROUP BY 1, 2, 3) o "
            "ON CAST(d.date AS VARCHAR) = o.snapshot_date AND d.code = o.code AND d.source = o.source")


def ensure_view(db) -> str:
    """→ 'BUILT' · 'BUILT_NO_OBS'(觀測表還不在,provider_asof 全 NULL)· 'NO_DAILY'(日表還不在,不建)· 'NO_DB'。"""
    import duckdb
    if not Path(db).exists():
        return "NO_DB"
    con = duckdb.connect(str(db))
    try:
        tabs = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
        if "consensus_daily" not in tabs:
            return "NO_DAILY"
        have_obs = "consensus_observations" in tabs
        con.execute(view_sql(have_obs))
        return "BUILT" if have_obs else "BUILT_NO_OBS"
    finally:
        con.close()


def run(codes=None) -> int:
    _sync()
    rc = PRIOR.run(codes)
    try:
        st = ensure_view(DB_TW)
    except Exception as exc:  # noqa: BLE001 — 視圖建不起來不改擷取的 rc,照實印
        st = f"ERROR {type(exc).__name__}: {str(exc)[:80]}"
    print(f"[鉅亨共識] 視圖 {VIEW}:{st}")
    return rc


def status() -> int:
    _sync()
    return PRIOR.status()


def asof(n: int = 5) -> int:
    """唯讀:近 n 個擷取日,鉅亨列數 · 有更新日的列數 · 最早 / 最晚更新日。"""
    import duckdb
    if not Path(DB_TW).exists():
        print(f"[鉅亨更新日] 庫不在:{DB_TW}")
        return 2
    con = duckdb.connect(str(DB_TW), read_only=True)
    try:
        tabs = {r[0] for r in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
        if "consensus_observations" not in tabs:
            print("[鉅亨更新日] consensus_observations 還不在(v0103 起的 run 才會建)")
            return 2
        rows = con.execute(
            "SELECT snapshot_date, count(*), count(provider_asof_raw), min(provider_asof_raw), max(provider_asof_raw) "
            "FROM consensus_observations WHERE source = ? GROUP BY 1 ORDER BY 1 DESC LIMIT ?", [SOURCE, int(n)]).fetchall()
        has_view = VIEW in tabs
    finally:
        con.close()
    print(f"[鉅亨更新日] {DB_TW.name} · 視圖 {VIEW} {'在' if has_view else '還沒建(下次 run 會建)'}")
    if not rows:
        print("  沒有鉅亨的觀測列")
        return 2
    for d, total, with_asof, lo, hi in rows:
        print(f"  擷取日 {d} · 列 {total} · 有更新日 {with_asof} · 更新日 {lo} → {hi}")
    return 0 if all(r[2] == r[1] for r in rows) else 2


def selftest() -> int:
    import contextlib
    import io
    import shutil
    import tempfile
    from types import SimpleNamespace
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        note = "" if note is None else str(note)
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + note[:300]) if note and not cond else ''}", flush=True)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc0 = PRIOR.selftest()
    print(f"=== {TAG} · 薄尾自測(暫存庫 · 假網路 · 零觸網)===", flush=True)
    chk("⓪ 前版 %s 自測照過" % PRIOR_PATH.name, rc0 == 0, buf.getvalue()[-300:])
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    try:
        import duckdb
    except ImportError:
        print("  [SKIP] ②–⑥ 需 duckdb(本機缺件)→ 黃", flush=True)
        print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · SKIP 5", flush=True)
        return 2
    g = globals()
    saved = {n: g[n] for n in _SYNC}
    td = Path(tempfile.mkdtemp(prefix="vrn_eng071_v0104_"))
    try:
        db = td / "market.duckdb"
        with duckdb.connect(str(db)) as con:
            con.execute("CREATE TABLE tw_listings(code VARCHAR, market VARCHAR)")
            con.executemany("INSERT INTO tw_listings VALUES (?,?)", [("2330", "TWSE"), ("6488", "TPEX")])
            con.execute("CREATE TABLE tw_listings_industry(code VARCHAR, market VARCHAR)")
        store_path = sorted(HERE.parent.glob("VRN_ENG069_ConsensusDB_v*.py"), key=_vnum)[-1]
        sp = importlib.util.spec_from_file_location("vrn069_for_eng071_v0104", store_path)
        store = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(store)
        store.snapshot_day = lambda: "2026-11-28"

        def fake_get(net, url):
            if "targetPrice" in url:
                return {"feMedian": 100, "feHigh": 120, "feLow": 80, "feMean": 100, "numEst": 5,
                        "rateDate": "2026-11-21", "last": 90}
            return [{"financialYear": 2026, "feMean": 5}, {"financialYear": 2027, "feMean": 7}]
        g.update(DB_TW=db, _store=(lambda: store), _net=(lambda: object()), _get=fake_get,
                 os=SimpleNamespace(environ={"VIA_NET_CONSENT": "YES"}))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = run(["2330", "6488"])
        with duckdb.connect(str(db), read_only=True) as con:
            rows = con.execute(f"SELECT code, CAST(date AS VARCHAR), provider_asof FROM {VIEW} WHERE source='{SOURCE}' ORDER BY code").fetchall()
            ncols_daily = len(con.execute("SELECT * FROM consensus_daily LIMIT 0").description)
        chk("② run 後視圖帶鉅亨更新日:每列 provider_asof = 回包 rateDate(2026-11-21),date 仍是擷取日",
            rc == 0 and rows == [("2330", "2026-11-28", "2026-11-21"), ("6488", "2026-11-28", "2026-11-21")], (rc, rows, out.getvalue()[-200:]))
        chk("③ consensus_daily 照舊 14 欄(不加欄;ENG069 / ENG070 照位置寫入不受影響)", ncols_daily == 14, ncols_daily)
        with duckdb.connect(str(db)) as con:
            con.execute("INSERT INTO consensus_daily VALUES ('2026-11-28','1101','YAHOO_QS',1,1,1,1,1,1,1,1,NULL,NULL,'FIXTURE')")
        with contextlib.redirect_stdout(io.StringIO()):
            ensure_view(db)
        with duckdb.connect(str(db), read_only=True) as con:
            other = con.execute(f"SELECT provider_asof FROM {VIEW} WHERE code='1101'").fetchall()
        chk("④ 照位置的 14 值寫入仍可用;沒有更新日的列 provider_asof = NULL(不拿擷取日頂替)", other == [(None,)], other)
        out2 = io.StringIO()
        with contextlib.redirect_stdout(out2):
            rc_asof = asof(5)
        chk("⑤ --asof 唯讀印出 擷取日 · 列數 · 有更新日 · 最早 / 最晚更新日", rc_asof == 0
            and "擷取日 2026-11-28 · 列 2 · 有更新日 2 · 更新日 2026-11-21 → 2026-11-21" in out2.getvalue(), out2.getvalue()[-300:])
        db2 = td / "only_daily.duckdb"
        with duckdb.connect(str(db2)) as con:
            con.execute("CREATE TABLE consensus_daily(date VARCHAR, code VARCHAR, source VARCHAR)")
            con.execute("INSERT INTO consensus_daily VALUES ('2026-11-28','2330','CNYES_FACTSET')")
        st2 = ensure_view(db2)
        with duckdb.connect(str(db2), read_only=True) as con:
            r2 = con.execute(f"SELECT provider_asof FROM {VIEW}").fetchall()
        chk("⑥ 觀測表還不在 → 視圖照建、provider_asof 全 NULL;日表不在 → 不建", st2 == "BUILT_NO_OBS" and r2 == [(None,)]
            and ensure_view(td / "missing.duckdb") == "NO_DB", (st2, r2))
    finally:
        g.update(saved)
        _sync()
        shutil.rmtree(td, ignore_errors=True)
    src = HERE.read_text(encoding="utf-8")
    import ast
    tree = ast.parse(src)
    chk("⑦ 本版沒有 eval / exec;第 3 行是加速器橋標記", src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and not any(isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id in ("eval", "exec") for x in ast.walk(tree)))
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    chk("⑧ 尾版保有前版公開名稱(TAILAPI)", all(g.get(n) is not None or __getattr__(n) is not None for n in pub), f"{len(pub)} 支")
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main() -> int:
    args = sys.argv[1:]
    if "--selftest" in args:
        return selftest()
    if "--asof" in args:
        i = args.index("--asof")
        n = int(args[i + 1]) if i + 1 < len(args) and args[i + 1].isdigit() else 5
        return asof(n)
    if "--status" in args:
        return status()
    if args and args[0] == "run":
        return run(args[1:] or PRIOR.DEFAULT_CODES)
    return status()


if __name__ == "__main__":
    sys.exit(main())
