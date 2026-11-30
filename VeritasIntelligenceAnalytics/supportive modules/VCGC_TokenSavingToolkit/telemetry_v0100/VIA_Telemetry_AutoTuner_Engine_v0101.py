#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_Telemetry_AutoTuner_Engine v0101 — 薄尾(v0100 一字不動):bottleneck 動詞 = 遙測瓶頸三榜(DuckDB 視圖)

操作員 2026-11-30 貼的「遙測瓶頸 SQL 視圖包」逐項對過現役引擎後的正確版:
  · 欄名照 v0100 validate_event 的真欄位:observed_peak_rss_mb · rss_end_mb − rss_start_mb · process_cpu_pct · work_units
    (原稿 peak_rss_mb / rss_delta_mb / cpu_percent / rows_processed 在真資料上不存在 → 原稿直接報錯);欄位缺就給 NULL,不報錯。
  · 失敗 = FAILED + TIMEOUT(原稿只算 FAILED,TIMEOUT 是 v0100 的合法狀態;CANCELLED 是人為取消,不算失敗)。
  · 路徑 = 設定檔 state_root/parquet/**(v0100 export 落湖處;預設 %LOCALAPPDATA%\\VIA\\TelemetryAutoTuner),不寫死 via_database。
  · 視圖建在遙測自己的 state_root/telemetry.duckdb(VCGC 自己的庫);不寫 VDF 的 vdf_catalog.duckdb(系統獨立:只寫自己的冊與庫)。
  · 燈號門檻在設定檔 bottleneck 鍵(fail_red_pct · rss_red_mb · p95_yellow_ms · top),沒給就用下面的預設常數(零寫死在 SQL)。
  · 沒有任何 parquet → NO_TELEMETRY(rc 2,黃),不建空視圖、不冒稱綠。
視圖:v_via_telemetry_action_summary · v_via_telemetry_top10_slowest · v_via_telemetry_top10_memory · v_via_telemetry_top10_failures
用法:python VIA_Telemetry_AutoTuner_Engine_v0101.py bottleneck [--config 檔] [--state 夾] [--top N] [--json]
      其餘動詞照 v0100(init · status · tune · export · run · three · hooks · observe-python · daemon · selftest)· --selftest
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

import importlib.util
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "VIA_Telemetry_AutoTuner_Engine"
TAG = "VIA_Telemetry_AutoTuner_Engine v0101"
VERBS = ("bottleneck", "init", "status", "tune", "export", "run", "three", "hooks", "observe-python", "daemon", "selftest", "--selftest")
BOTTLENECK_DEFAULTS = {"fail_red_pct": 20.0, "rss_red_mb": 3072.0, "p95_yellow_ms": 5000.0, "top": 10}
FAILED = ("FAILED", "TIMEOUT")
VIEWS = ("v_via_telemetry_action_summary", "v_via_telemetry_top10_slowest", "v_via_telemetry_top10_memory", "v_via_telemetry_top10_failures")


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


def thresholds(cfg: dict) -> dict:
    """設定檔 bottleneck 鍵蓋過預設;數字要有限且 > 0(top 是正整數)。"""
    t = {**BOTTLENECK_DEFAULTS, **(cfg.get("bottleneck") or {})}
    for k in ("fail_red_pct", "rss_red_mb", "p95_yellow_ms"):
        v = t[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0:
            raise ValueError("BOTTLENECK_THRESHOLD:" + k)
        t[k] = float(v)
    if type(t["top"]) is not int or not 1 <= t["top"] <= 100:
        raise ValueError("BOTTLENECK_TOP")
    return t


def _col(cols: set, name: str, expr: str | None = None, cast: str = "DOUBLE") -> str:
    return (expr or name) if name in cols else "CAST(NULL AS %s)" % cast


def view_sql(glob: str, cols: set, t: dict) -> list:
    """依 parquet 真有的欄位組 SQL(缺欄給 NULL);門檻值已驗過是有限數字才內嵌。"""
    g = glob.replace("'", "''")
    # instrument() 收的事件 module_name / func_name 常全是 None → parquet 欄型別是 NULL(DuckDB 讀成 INTEGER),先轉 VARCHAR 再 COALESCE
    sysx = "CAST(system AS VARCHAR)" if "system" in cols else "'unknown'"
    actx = "CAST(action AS VARCHAR)" if "action" in cols else "'unknown'"
    mod = "COALESCE(CAST(module_name AS VARCHAR), %s)" % sysx if "module_name" in cols else sysx
    fn = "COALESCE(CAST(func_name AS VARCHAR), %s)" % actx if "func_name" in cols else actx
    rss = "rss_end_mb - rss_start_mb" if {"rss_end_mb", "rss_start_mb"} <= cols else None
    fail = " OR ".join("status = '%s'" % s for s in FAILED)
    rate = "100.0 * SUM(CASE WHEN %s THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0)" % fail
    summary = f"""CREATE OR REPLACE VIEW v_via_telemetry_action_summary AS
WITH raw AS (
  SELECT {mod} AS module_name, {fn} AS func_name, CAST(started_utc AS TIMESTAMPTZ) AS started_ts,
         {_col(cols, 'work_units', cast='BIGINT')} AS work_units, duration_ms,
         {_col(cols, 'process_cpu_pct')} AS cpu_pct, {rss or 'CAST(NULL AS DOUBLE)'} AS rss_delta_mb,
         {_col(cols, 'observed_peak_rss_mb')} AS peak_rss_mb, status
  FROM read_parquet('{g}', union_by_name = true))
SELECT module_name, func_name, COUNT(*) AS total_runs,
  SUM(CASE WHEN status = 'SUCCESS' THEN 1 ELSE 0 END) AS success_runs,
  SUM(CASE WHEN {fail} THEN 1 ELSE 0 END) AS failed_runs,
  ROUND({rate}, 2) AS failure_rate_pct,
  ROUND(AVG(duration_ms), 2) AS avg_duration_ms, ROUND(QUANTILE_CONT(duration_ms, 0.95), 2) AS p95_duration_ms,
  ROUND(MAX(duration_ms), 2) AS max_duration_ms, ROUND(AVG(rss_delta_mb), 2) AS avg_rss_delta_mb,
  ROUND(MAX(peak_rss_mb), 2) AS max_peak_rss_mb, ROUND(AVG(cpu_pct), 2) AS avg_cpu_pct,
  ROUND(SUM(work_units) / NULLIF(SUM(duration_ms) / 1000.0, 0.0), 2) AS avg_units_per_sec,
  MAX(started_ts) AS last_executed_utc,
  CASE WHEN {rate} >= {t['fail_red_pct']} OR COALESCE(MAX(peak_rss_mb), 0) >= {t['rss_red_mb']} THEN 'RED'
       WHEN {rate} > 0 OR QUANTILE_CONT(duration_ms, 0.95) >= {t['p95_yellow_ms']} THEN 'YELLOW'
       ELSE 'GREEN' END AS health_badge
FROM raw GROUP BY module_name, func_name"""
    n = t["top"]
    slow = f"""CREATE OR REPLACE VIEW v_via_telemetry_top10_slowest AS
SELECT ROW_NUMBER() OVER (ORDER BY avg_duration_ms DESC, p95_duration_ms DESC) AS rank_no, health_badge, module_name, func_name,
  total_runs, avg_duration_ms, p95_duration_ms, max_duration_ms, avg_units_per_sec, last_executed_utc
FROM v_via_telemetry_action_summary WHERE success_runs > 0 ORDER BY avg_duration_ms DESC, p95_duration_ms DESC LIMIT {n}"""
    mem = f"""CREATE OR REPLACE VIEW v_via_telemetry_top10_memory AS
SELECT ROW_NUMBER() OVER (ORDER BY max_peak_rss_mb DESC NULLS LAST, avg_rss_delta_mb DESC NULLS LAST) AS rank_no, health_badge,
  module_name, func_name, total_runs, max_peak_rss_mb, avg_rss_delta_mb, avg_cpu_pct, avg_duration_ms, last_executed_utc
FROM v_via_telemetry_action_summary WHERE max_peak_rss_mb IS NOT NULL
ORDER BY max_peak_rss_mb DESC NULLS LAST, avg_rss_delta_mb DESC NULLS LAST LIMIT {n}"""
    failv = f"""CREATE OR REPLACE VIEW v_via_telemetry_top10_failures AS
SELECT ROW_NUMBER() OVER (ORDER BY failure_rate_pct DESC, failed_runs DESC) AS rank_no, health_badge, module_name, func_name,
  total_runs, failed_runs, failure_rate_pct, avg_duration_ms, last_executed_utc
FROM v_via_telemetry_action_summary WHERE failed_runs > 0 ORDER BY failure_rate_pct DESC, failed_runs DESC LIMIT {n}"""
    return [summary, slow, mem, failv]


def bottleneck(cfg: dict) -> dict:
    """遙測自己的 parquet → 自己的 telemetry.duckdb 建四個視圖 → 回三榜(只有 metadata:動作名 · 耗時 · 記憶體 · 狀態)。"""
    root = Path(cfg["state_root"])
    duck = PRIOR.optional("duckdb")
    if duck is None:
        return {"status": "PENDING_LIBRARIES", "missing": ["duckdb"], "lamp": "YELLOW"}
    files = sorted((root / "parquet").glob("**/*.parquet"))
    if not files:
        return {"status": "NO_TELEMETRY", "lamp": "YELLOW", "state_root": str(root), "why": "parquet 夾沒有檔:先 run / observe-python 收遙測,再 export"}
    t = thresholds(cfg)
    glob = str((root / "parquet").as_posix()) + "/**/*.parquet"
    with PRIOR.file_lock(root / "export.lock"):                # 跟 v0100 export 同一把鎖:不在寫入中途讀
        with duck.connect(str(root / "telemetry.duckdb")) as db:
            cols = {r[0] for r in db.execute("DESCRIBE SELECT * FROM read_parquet(?, union_by_name = true)", [glob]).fetchall()}
            need = {"started_utc", "duration_ms", "status"} - cols
            if need:
                return {"status": "SCHEMA_MISSING", "lamp": "RED", "missing": sorted(need)}
            for sql in view_sql(glob, cols, t):
                db.execute(sql)
            out = {}
            for v in VIEWS[1:]:
                cur = db.execute("SELECT * FROM " + v)
                names = [d[0] for d in cur.description]
                out[v] = [dict(zip(names, [str(x) if hasattr(x, "isoformat") else x for x in row])) for row in cur.fetchall()]
            total = db.execute("SELECT COUNT(*), SUM(total_runs), "
                               "SUM(CASE WHEN health_badge='RED' THEN 1 ELSE 0 END), "
                               "SUM(CASE WHEN health_badge='YELLOW' THEN 1 ELSE 0 END) FROM v_via_telemetry_action_summary").fetchone()
    lamp = "RED" if total[2] else ("YELLOW" if total[3] else "GREEN")
    return {"status": "BOTTLENECK_READY", "lamp": lamp, "state_root": str(root), "db": str(root / "telemetry.duckdb"),
            "files": len(files), "actions": total[0], "runs": int(total[1] or 0), "red": int(total[2] or 0), "yellow": int(total[3] or 0),
            "thresholds": t, "views": list(VIEWS), "top": out}


def _say(r: dict) -> None:
    print("[遙測瓶頸] %s · %s · 動作 %s · 次數 %s · 紅 %s · 黃 %s · 庫 %s" % (r.get("lamp"), r.get("status"), r.get("actions", 0), r.get("runs", 0),
                                                              r.get("red", 0), r.get("yellow", 0), r.get("db") or r.get("why") or r.get("missing")), flush=True)
    for v, title, keys in ((VIEWS[1], "慢", ("avg_duration_ms", "p95_duration_ms")), (VIEWS[2], "記憶體", ("max_peak_rss_mb", "avg_rss_delta_mb")),
                           (VIEWS[3], "失敗", ("failure_rate_pct", "failed_runs"))):
        for row in (r.get("top") or {}).get(v, []):
            print("  %-4s #%-2s %-6s %s.%s · %s" % (title, row["rank_no"], row["health_badge"], row["module_name"], row["func_name"],
                                                   " · ".join("%s=%s" % (k, row.get(k)) for k in keys)), flush=True)


def _opt(a: list, name: str):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest-v0101"]):
        return selftest()
    i, opts = 0, {"--config", "--state", "--project-root"}             # 前版全域選項(各帶一個值)可放在動詞前
    while i < len(a) and a[i] in opts:
        i += 2
    if a[i:i + 1] == ["bottleneck"]:
        cfg_path = _opt(a, "--config")
        cfg = PRIOR.validate_config(PRIOR.read_json(Path(cfg_path)) if cfg_path and Path(cfg_path).exists() else None)
        if _opt(a, "--state"):
            cfg["state_root"] = str(Path(_opt(a, "--state")).resolve())
        if _opt(a, "--top"):
            cfg["bottleneck"] = {**(cfg.get("bottleneck") or {}), "top": int(_opt(a, "--top"))}
        r = bottleneck(cfg)
        if "--json" in a:
            sys.stdout.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
        else:
            _say(r)
        return {"GREEN": 0, "YELLOW": 2}.get(r["lamp"], 1)
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    import os
    import subprocess
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 零網路 · 不碰 via_database)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    pl, duck = PRIOR.optional("polars"), PRIOR.optional("duckdb")
    if pl is None or duck is None:
        chk("② polars / duckdb 在(本境沒有 → 黃,不冒稱綠)", False, "missing")
    else:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = PRIOR.validate_config({"state_root": str(root)})
            r0 = bottleneck(cfg)
            chk("② 沒有 parquet → NO_TELEMETRY 黃(不建空視圖、不冒稱綠)", r0["status"] == "NO_TELEMETRY" and r0["lamp"] == "YELLOW", r0)

            def ev(mod, fn, ms, st="SUCCESS", peak=None, units=100, day="01"):
                row = {"module_name": mod, "func_name": fn, "action": fn, "system": "VCGC", "started_utc": "2026-11-%sT01:00:00+00:00" % day,
                       "duration_ms": float(ms), "status": st, "work_units": units, "rss_start_mb": 100.0, "rss_end_mb": 150.0, "process_cpu_pct": 50.0}
                if peak is not None:
                    row["observed_peak_rss_mb"] = float(peak)
                return row
            a = [ev("M", "slow", 9000, peak=500), ev("M", "slow", 8000, peak=520), ev("M", "fast", 50, peak=200), ev("M", "fast", 60, peak=210),
                 ev("M", "hog", 100, peak=4000), ev("M", "flaky", 100, "FAILED"), ev("M", "flaky", 100, "TIMEOUT"), ev("M", "flaky", 100)]
            b = [{k: v for k, v in ev("N", "old", 30, day="02").items() if k not in ("observed_peak_rss_mb", "process_cpu_pct")}]
            nul = [dict(ev(None, None, 40, day="03"), action="inst_act", system="VCGC")]        # instrument() 路徑:module / func 全 None
            for i, rows in enumerate((a, b, nul)):
                p = root / "parquet" / ("ym=2026-1%d" % i)
                p.mkdir(parents=True)
                pl.DataFrame(rows).write_parquet(p / "seg.parquet", compression="zstd")
            r = bottleneck(cfg)
            top = r["top"]
            badge = {(x["module_name"], x["func_name"]): x["health_badge"] for x in top[VIEWS[1]] + top[VIEWS[2]] + top[VIEWS[3]]}
            chk("③ 三榜照真欄位算:慢榜第一 slow(平均 8500ms)· 記憶體第一 hog(4000MB)· 失敗榜 flaky(FAILED + TIMEOUT 都算 → 66.67%)",
                top[VIEWS[1]][0]["func_name"] == "slow" and top[VIEWS[2]][0]["func_name"] == "hog"
                and top[VIEWS[3]][0]["func_name"] == "flaky" and abs(top[VIEWS[3]][0]["failure_rate_pct"] - 66.67) < 0.01, top)
            chk("④ 燈號:hog 紅(記憶體 ≥ 3072)· flaky 紅(失敗 ≥ 20%)· slow 黃(P95 ≥ 5000ms)· fast 綠 · 總燈紅",
                badge.get(("M", "hog")) == "RED" and badge.get(("M", "flaky")) == "RED" and badge.get(("M", "slow")) == "YELLOW"
                and badge.get(("M", "fast")) == "GREEN" and r["lamp"] == "RED" and r["actions"] == 6 and r["runs"] == 10, (badge, r["lamp"], r.get("actions")))
            cfg2 = dict(cfg, bottleneck={"p95_yellow_ms": 10000.0, "rss_red_mb": 5000.0, "fail_red_pct": 90.0, "top": 2})
            r2 = bottleneck(cfg2)
            b2 = {(x["module_name"], x["func_name"]): x["health_badge"] for x in r2["top"][VIEWS[1]] + r2["top"][VIEWS[2]] + r2["top"][VIEWS[3]]}
            chk("⑤ 門檻從設定檔來(不寫死):放寬後 slow 綠 · hog 綠 · flaky 黃 · top 2 只回兩列 · 欄位缺(old 段沒有峰值 / CPU)照算不報錯",
                b2.get(("M", "slow")) == "GREEN" and b2.get(("M", "hog")) == "GREEN" and b2.get(("M", "flaky")) == "YELLOW"
                and len(r2["top"][VIEWS[1]]) == 2, b2)
            with duck.connect(str(root / "telemetry.duckdb"), read_only=True) as db:
                have = {x[0] for x in db.execute("SELECT view_name FROM duckdb_views() WHERE NOT internal").fetchall()}
            bad = None
            try:
                thresholds({"bottleneck": {"rss_red_mb": float("nan")}})
            except ValueError as e:
                bad = str(e)
            with duck.connect(str(root / "telemetry.duckdb"), read_only=True) as db:
                inst = db.execute("SELECT module_name, func_name FROM v_via_telemetry_action_summary WHERE func_name='inst_act'").fetchall()
            chk("⑥ 四個視圖建在遙測自己的 telemetry.duckdb(不碰 VDF 庫)· 壞門檻(NaN)擋下 · module / func 全 None 的段(instrument 路徑)退回 system / action(PR #816 Codex P2)",
                set(VIEWS) <= have and bad == "BOTTLENECK_THRESHOLD:rss_red_mb" and inst == [("VCGC", "inst_act")], (have, bad, inst))
    if pl is not None and duck is not None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "parquet" / "ym=2026-11").mkdir(parents=True)
            pl.DataFrame([{"module_name": None, "func_name": None, "action": "inst_act", "system": "VCGC",
                           "started_utc": "2026-11-03T01:00:00+00:00", "duration_ms": 40.0, "status": "SUCCESS"}] * 2
                         ).write_parquet(root / "parquet" / "ym=2026-11" / "seg.parquet", compression="zstd")
            try:
                rn = bottleneck(PRIOR.validate_config({"state_root": str(root)}))
                rows = rn["top"][VIEWS[1]]
            except Exception as e:  # noqa: BLE001
                rn, rows = {"status": type(e).__name__ + ": " + str(e)[:80]}, []
            chk("⑥b 只有 instrument() 路徑的段(module / func 全 None → parquet NULL 型別)照樣出榜:退回 system / action(PR #816 Codex P2)",
                rn.get("status") == "BOTTLENECK_READY" and rows and rows[0]["module_name"] == "VCGC" and rows[0]["func_name"] == "inst_act", rn.get("status"))
    runner = HERE.with_name("VIA_Telemetry_AccelRunner_v0101.py")
    if runner.is_file():
        code = ("import importlib.util,sys;p=%r;s=importlib.util.spec_from_file_location('ar',p);m=importlib.util.module_from_spec(s);"
                "sys.modules['ar']=m;s.loader.exec_module(m);e=m.load_engine();"
                "pr=e.PRIOR;print(e.__file__.endswith('v0101.py'), e.run_job.__globals__['subprocess'] is e.subprocess, "
                "pr.dispatch_jobs is e.dispatch_jobs, pr.file_lock is e.file_lock, pr.LeaseBusy is e.LeaseBusy, pr.main is not e.main)") % str(runner)
        ar = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, encoding="utf-8", errors="replace",
                            env=dict(os.environ, PYTHONUTF8="1"), timeout=300)
        chk("⑧ 經 AccelRunner v0101 load_engine 載本版:subprocess / file_lock / LeaseBusy / dispatch_jobs 的換名也寫進 v0100(run_job 等委派函式吃得到)· main 不往下寫(PR #816 Codex P1)",
            ar.stdout.strip().endswith("True True True True True True"), (ar.stdout[-200:], ar.stderr[-300:]))
    env = dict(os.environ, PYTHONUTF8="1")
    rr = subprocess.run([sys.executable, str(HERE), "--config", str(Path(tempfile.mkdtemp()) / "none.json"), "--state", tempfile.mkdtemp(), "bottleneck", "--json"], capture_output=True, text=True,
                        encoding="utf-8", errors="replace", env=env, timeout=300)
    j = json.loads(rr.stdout.strip().splitlines()[-1]) if rr.stdout.strip() else {}
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑦ CLI --config 檔 --state 夾 bottleneck --json(全域選項在動詞前,PR #816 Codex P2)空夾 rc 2 NO_TELEMETRY · 第 3 行標記 · 語法樹真匯入加速器 · 不出網 · 吃 --selftest",
        rr.returncode == 2 and j.get("status") == "NO_TELEMETRY" and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and "VIA_SuperAccel_Module" in names and not ({"requests", "urllib.request", "http.client", "socket"} & names), (rr.returncode, rr.stdout[-200:]))
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


class _ForwardPatches(type(sys)):
    """AccelRunner 等外掛會在「載入的引擎模組」上換名字(subprocess · file_lock · LeaseBusy · dispatch_jobs)。
    本版多數函式仍住在 v0100 的命名空間 → 只換本模組換不到它們(PR #816 Codex P1)。
    本版沒自己定義的名字(含 v0100 原本沒有的新名字),賦值時一併寫進 v0100;本版自己定義的(main · bottleneck …)只改本模組,不往下寫(避免 main 互叫成迴圈)。"""

    def __setattr__(self, name, value):
        own = self.__dict__.get("_OWN_NAMES", ())
        if name not in own and not name.startswith("__"):               # 新名字(LeaseBusy 等)也要寫下去:換過的函式在 v0100 裡要找得到
            setattr(PRIOR, name, value)
        super().__setattr__(name, value)


_OWN_NAMES = frozenset(k for k in list(globals()) if not k.startswith("__"))
sys.modules[__name__].__class__ = _ForwardPatches


if __name__ == "__main__":
    raise SystemExit(main())
