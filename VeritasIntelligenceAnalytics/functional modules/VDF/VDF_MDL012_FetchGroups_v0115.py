#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_MDL012_FetchGroups v0115 — 薄尾(v0100–v0114 一字不動):每支引擎掛計時 · 各道快慢搭配(最長先起)· --jobs auto = 三道

操作員 2026-12-04「掛上運作時間每個引擎都掛 · 都三部最佳化跑 · 一起跑引擎可快慢搭配全部一起考量」。
  ① 計時:每支擷取引擎起跑前後各印一行「[時]」(開始 · 結束 · 秒 · rc · 等站名額秒),並只增寫一列到計時帳
     (資料家旁 _fetch_groups/<timing_ledger>;不入倉、不入湖)。包在 v0114 的站名額外層,站名額照舊。
  ② 快慢搭配:各道的預估秒數 = 道內每支引擎計時帳最近 history_runs 次 live · rc 0 的中位數合計(沒紀錄 = default_sec);
     由長到短交給道工人(LPT:慢的先起、快的補空檔 → 總牆鐘最短)。道內順序照相依(不動)、清單引擎照舊先跑。
  ③ --jobs auto = 參數冊 lane_schedule.jobs_auto(3);有指定數字照用。
  跑完印「最慢 N 支」與每支「這次 / 預估」秒數。
  ④ 掛點修正:v0112(列 env)· v0114(站名額)當初掛到 v0108 抄來的副本模組,run 動詞實際用的是 v0107 本體
     (run_parallel 定義所在),所以兩者在實跑從沒生效。本版改掛本體,並在載入時把各層接成一條:
     本版計時 → v0114 站名額 → v0112 列 env → v0109 串流 · 心跳(前版檔一字不動)。自測 ⑧ ⑪ 驗這件事。
參數全在 VDF_Unified_Params 尾版頂層 lane_schedule;讀不到 = run 不起子行程、rc 3(fail closed,VCGC-REQ339)。
其他動詞(hosts · 頁 · usertest …)照前版。不改擷取引擎、不改網路工具;不碰 TA-Lib;不設同意閘。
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
import json
import re
import statistics
import sys
import tempfile
import threading
import time
import types
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VDF_MDL012_FetchGroups"
TAG = f"{_STEM} v0115"
PARAMS_GLOB = "VDF_Unified_Params_v*.json"
SECTION = "lane_schedule"
NEED = ("policy", "jobs_auto", "history_runs", "default_sec", "timing_ledger", "show_slowest")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


def _load_prior(stem: str):
    path = max((p for p in HERE.glob(stem + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
    spec = importlib.util.spec_from_file_location(stem + "_prior_for_" + Path(__file__).stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


PRIOR = _load_prior(_STEM)                                     # v0114(站名額)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# 實際跑 run 動詞的那一層 = run_parallel 定義所在的模組(v0107 本體)。v0112 · v0114 當初掛到的是 v0108 抄來的副本
# (副本裡也有 LAUNCH · launch_child),實跑走的是本體 → 站名額(v0114)與列 env(v0112)從沒生效、本體 LAUNCH 一直是 v0109 串流版。
# 本版改掛本體,並把前版各層接成一條:本版計時 → v0114 站名額 → v0112 列 env → v0109 串流 · 心跳(檔都不改,只在載入時接)。
_COPY = PRIOR.V0107                                            # v0114 找到的那一層(v0108 副本)
_RUN_PARALLEL_PRIOR = vars(_COPY)["run_parallel"] if _COPY is not None else None
REAL = _RUN_PARALLEL_PRIOR.__globals__ if _RUN_PARALLEL_PRIOR is not None else None    # v0107 本體的模組全域
V0107 = sys.modules.get(REAL["__name__"]) if REAL is not None else None
_STREAM_V0109 = REAL.get("LAUNCH") if REAL is not None else None                       # 本體現在的 LAUNCH(v0109 串流)
_LAUNCH_V0114 = vars(PRIOR).get("launch_child_v0114")
_V0112 = sys.modules.get(getattr(vars(PRIOR).get("_LAUNCH_PRIOR"), "__module__", ""), None)
_V0112_BOTTOM = vars(_V0112).get("_LAUNCH_PRIOR") if _V0112 is not None else None    # v0112 原本接的(v0107 原始 launch_child,不串流)
_AUTO_JOBS_PRIOR = REAL.get("_auto_jobs") if REAL is not None else None


# ---------------------------------------------------------------- 參數冊(JSON)
def load_schedule(folder: Path = HERE) -> tuple:
    """(lane_schedule dict | None, 冊名 | None, 原因)。冊不在 / 段不在 / 缺鍵 / 型別不對 = None(fail closed)。"""
    p = PRIOR.tail_book(folder, PARAMS_GLOB)
    if p is None:
        return None, None, f"找不到 {PARAMS_GLOB}"
    try:
        sec = json.loads(p.read_text(encoding="utf-8")).get(SECTION)
    except Exception as e:  # noqa: BLE001
        return None, p.name, f"冊讀不出來:{type(e).__name__}"
    if not isinstance(sec, dict):
        return None, p.name, f"冊沒有 {SECTION}"
    miss = [k for k in NEED if k not in sec]
    if miss:
        return None, p.name, f"{SECTION} 缺鍵 {miss}"
    ok = (sec["policy"] == "lpt" and isinstance(sec["jobs_auto"], int) and 1 <= sec["jobs_auto"] <= 6
          and isinstance(sec["history_runs"], int) and sec["history_runs"] >= 1 and isinstance(sec["default_sec"], (int, float))
          and sec["default_sec"] > 0 and isinstance(sec["timing_ledger"], str) and sec["timing_ledger"].endswith(".jsonl")
          and "/" not in sec["timing_ledger"] and "\\" not in sec["timing_ledger"] and isinstance(sec["show_slowest"], int) and sec["show_slowest"] >= 0)
    if not ok:
        return None, p.name, f"{SECTION} 值不對(policy 只收 lpt · jobs_auto 1~6 · 帳名只收檔名 .jsonl)"
    return dict(sec), p.name, ""


SCHED = {"cfg": None, "book": None, "why": "尚未讀冊", "loaded": False}
_SCHED_LOCK = threading.Lock()
_LEDGER_LOCK = threading.Lock()


def _sched():
    with _SCHED_LOCK:
        if not SCHED["loaded"]:
            cfg, book, why = load_schedule()
            SCHED.update(cfg=cfg, book=book, why=why, loaded=True)
        return SCHED["cfg"]


# ---------------------------------------------------------------- ① 計時帳
def ledger_path(home, cfg: dict) -> Path:
    return Path(home).parent / "_fetch_groups" / cfg["timing_ledger"]


def read_ledger(path: Path) -> list:
    rows = []
    try:
        with Path(path).open(encoding="utf-8") as fh:
            for ln in fh:
                try:
                    rows.append(json.loads(ln))
                except ValueError:
                    continue                                    # 壞列略過照實(不補值)
    except OSError:
        return []
    return rows


def append_ledger(path: Path, row: dict) -> bool:
    try:
        with _LEDGER_LOCK:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            with Path(path).open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        return True
    except OSError as e:
        print(f"  [時] 計時帳沒寫成 {type(e).__name__}: {e}(擷取結果不受影響)", flush=True)
        return False


def _hms(ts: float) -> str:
    return datetime.fromtimestamp(ts).strftime("%H:%M:%S")


def launch_child_v0115(mdl008, r, mode, home, logs, timeout, env, *a, **k):
    eid = (r or {}).get("id", "?")
    cfg = _sched()
    if cfg is None:
        return {"id": eid, "mdl": (r or {}).get("mdl"), "rc": 3, "sec": 0.0, "log": None, "timeout_s": None,
                "tail": [f"[{TAG}] 不起子行程:{SCHED['why']}(參數冊 {SECTION} 是排程與計時的正本;fail closed)"]}
    t0 = time.time()
    print(f"  [時] {eid:<8} 開始 {_hms(t0)}", flush=True)
    res = _LAUNCH_V0114(mdl008, r, mode, home, logs, timeout, env, *a, **k)
    t1 = time.time()
    res = res if isinstance(res, dict) else {"id": eid, "rc": None}
    wall = round(t1 - t0, 1)
    row = {"ts_start": datetime.fromtimestamp(t0, timezone.utc).isoformat(timespec="seconds"),
           "ts_end": datetime.fromtimestamp(t1, timezone.utc).isoformat(timespec="seconds"),
           "id": eid, "mdl": (r or {}).get("mdl"), "mode": mode, "rc": res.get("rc"), "sec": res.get("sec"),
           "wall_s": wall, "host_wait_s": res.get("host_wait_s"), "hosts": res.get("hosts"), "tool": TAG}
    res["wall_s"] = wall
    res["ts_start"], res["ts_end"] = row["ts_start"], row["ts_end"]
    append_ledger(ledger_path(home, cfg), row)
    print(f"  [時] {eid:<8} 結束 {_hms(t1)} · rc {res.get('rc')} · 跑 {float(res.get('sec') or 0):.1f}s · 含等站名額 {wall:.1f}s", flush=True)
    return res


# ---------------------------------------------------------------- ② 快慢搭配(LPT)
def estimates(rows: list, cfg: dict) -> dict:
    """每支引擎:最近 history_runs 次 live · rc 0 的秒數中位數。"""
    by = {}
    for x in rows:
        if x.get("mode") == "live" and x.get("rc") == 0 and isinstance(x.get("sec"), (int, float)):
            by.setdefault(x.get("id"), []).append(float(x["sec"]))
    return {k: round(statistics.median(v[-cfg["history_runs"]:]), 1) for k, v in by.items()}


def lane_estimate(L: dict, est: dict, cfg: dict) -> float:
    return round(sum(est.get(r.get("id"), float(cfg["default_sec"])) for r in L.get("rows") or []), 1)


def lpt_order(lanes: list, est: dict, cfg: dict) -> list:
    """預估合計由長到短;同秒照原順序(穩定排序)。"""
    return sorted(lanes, key=lambda L: -lane_estimate(L, est, cfg))


def run_parallel_v0115(plan, mdl008, mode, home, logs, timeout, jobs, *a, **k):
    cfg = _sched()
    if cfg is None:                                             # LAUNCH 也會擋;這裡先說清楚,不起任何道
        print(f"[排程] 不起子行程:{SCHED['why']}(fail closed)", flush=True)
        return {"lists": [], "lanes": [], "aborted": True, "wall_s": 0.0, "events": []}
    led = ledger_path(home, cfg)
    est = estimates(read_ledger(led), cfg)
    lanes = [L for L in plan.get("lanes") or [] if L.get("rows")]
    order = lpt_order(lanes, est, cfg)
    plan = dict(plan, lanes=order + [L for L in plan.get("lanes") or [] if not L.get("rows")])
    known = sum(1 for L in lanes for r in L["rows"] if r.get("id") in est)
    total = sum(len(L["rows"]) for L in lanes)
    print(f"[排程] 快慢搭配(LPT 最長先起)· 道 {len(order)} · 同時 {jobs} 道 · 有實測秒數 {known}/{total} 支(其餘預估 {cfg['default_sec']}s)· 帳 {led}", flush=True)
    for i, L in enumerate(order, 1):
        print(f"  {i:>2}. 道 {L['id']:<22} 預估 {lane_estimate(L, est, cfg):>8.1f}s · 引擎 {' · '.join(r['id'] for r in L['rows'])}", flush=True)
    out = _RUN_PARALLEL_PRIOR(plan, mdl008, mode, home, logs, timeout, jobs, *a, **k)
    allr = list(out.get("lists") or []) + [x for L in out.get("lanes") or [] for x in L.get("engines") or []]
    slow = sorted((x for x in allr if isinstance(x.get("sec"), (int, float))), key=lambda x: -x["sec"])[: cfg["show_slowest"]]
    if slow:
        print(f"[時] 最慢 {len(slow)} 支(這次 / 預估):", flush=True)
        for x in slow:
            e = est.get(x["id"])
            print(f"  {x['id']:<8} {x['sec']:>8.1f}s / {('%.1fs' % e) if e is not None else '—':>8} · rc {x.get('rc')} · 道 {x.get('lane', '—')}", flush=True)
    out["schedule"] = {"policy": "lpt", "order": [L["id"] for L in order], "estimates": est, "ledger": str(led), "book": SCHED["book"]}
    return out


def _auto_jobs_v0115() -> int:
    cfg = _sched()
    return int(cfg["jobs_auto"]) if cfg else _AUTO_JOBS_PRIOR()


def _install() -> None:
    if REAL is None:
        return
    if _V0112 is not None and _STREAM_V0109 is not None and _STREAM_V0109 is not launch_child_v0115:
        vars(_V0112)["_LAUNCH_PRIOR"] = _STREAM_V0109           # v0112 列 env → v0109 串流(原本接到不串流的 v0107 原始版)
    REAL["LAUNCH"] = launch_child_v0115
    REAL["run_parallel"] = run_parallel_v0115
    REAL["_auto_jobs"] = _auto_jobs_v0115


def _restore() -> None:
    if REAL is None:
        return
    if _V0112 is not None:
        vars(_V0112)["_LAUNCH_PRIOR"] = _V0112_BOTTOM
    REAL["LAUNCH"] = _STREAM_V0109
    REAL["run_parallel"] = _RUN_PARALLEL_PRIOR
    REAL["_auto_jobs"] = _AUTO_JOBS_PRIOR


_install()


# ---------------------------------------------------------------- 自測(零網路 · 暫存夾造資料)
def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print(f"[selftest] {TAG}(零網路 · 暫存夾 · 合成子行程)", flush=True)
    _restore()
    try:
        rc_prior = PRIOR.selftest()
    finally:
        _install()
    chk("⓪ 直接前版 v0114 自測 PASS(本版卸下時跑)", rc_prior == 0)
    cfg, book, why = load_schedule()
    chk("① 參數冊尾版 lane_schedule:lpt · 三道 · 近 5 次 · 預設 120s · 帳名", cfg is not None and cfg["policy"] == "lpt"
        and cfg["jobs_auto"] == 3 and cfg["history_runs"] == 5 and cfg["default_sec"] == 120, (book, why))
    with tempfile.TemporaryDirectory(prefix="mdl012_115_") as td:
        t = Path(td)
        none1 = load_schedule(t)[0]
        (t / "VDF_Unified_Params_v0999.json").write_text(json.dumps({SECTION: {"policy": "lpt"}}), encoding="utf-8")
        none2 = load_schedule(t)[0]
        bad = dict(cfg or {}, timing_ledger="../x.jsonl")
        (t / "VDF_Unified_Params_v0999.json").write_text(json.dumps({SECTION: bad}), encoding="utf-8")
        none3 = load_schedule(t)[0]
    chk("② fail closed:沒冊 · 缺鍵 · 帳名帶路徑 都回 None", none1 is None and none2 is None and none3 is None)
    c = {"history_runs": 3, "default_sec": 100}
    rows = [{"id": "a", "mode": "live", "rc": 0, "sec": s} for s in (10, 500, 20, 30, 40)] + \
           [{"id": "b", "mode": "live", "rc": 1, "sec": 999}, {"id": "b", "mode": "fixture", "rc": 0, "sec": 5}, {"id": "c", "mode": "live", "rc": 0, "sec": 300}]
    est = estimates(rows, c)
    chk("③ 預估:最近 3 次 live · rc 0 中位數(a = 30)· 失敗與 fixture 不算(b 沒預估)· c = 300", est == {"a": 30.0, "c": 300.0}, est)
    lanes = [{"id": "L1", "rows": [{"id": "a"}]}, {"id": "L2", "rows": [{"id": "c"}]}, {"id": "L3", "rows": [{"id": "b"}, {"id": "a"}]},
             {"id": "L4", "rows": [{"id": "x"}]}]
    order = [L["id"] for L in lpt_order(lanes, est, c)]
    chk("④ LPT:預估合計由長到短(c 300 → b100+a30 130 → x 100 → a 30)", order == ["L2", "L3", "L4", "L1"], order)
    # 模擬:4 道 · 2 個工人 · 照計畫順序 vs LPT 的牆鐘(合成秒數,不睡)
    def makespan(seq, workers):
        load = [0.0] * workers
        for L in seq:
            i = load.index(min(load))
            load[i] += lane_estimate(L, est, c)
        return max(load)
    fast_first = [lanes[0], lanes[3], lanes[2], lanes[1]]          # 快的先起(30 · 100 · 130 · 300)
    chk("⑤ 牆鐘(合成):2 道同時 · 快的先起 400 → LPT 300(慢的先起、快的補空檔)",
        makespan(fast_first, 2) == 400.0 and makespan(lpt_order(fast_first, est, c), 2) == 300.0,
        (makespan(fast_first, 2), makespan(lpt_order(fast_first, est, c), 2)))
    with tempfile.TemporaryDirectory(prefix="mdl012_115_") as td:
        home = Path(td) / "dict"
        calls = []

        def fake(mdl008, r, mode, home_, logs, timeout, env, *a, **k):
            calls.append(r["id"])
            return {"id": r["id"], "rc": 0, "sec": 1.5, "hosts": ["x"], "host_wait_s": 0.0}
        keep = _LAUNCH_V0114
        globals()["_LAUNCH_V0114"] = fake
        SCHED.update(cfg=dict(cfg or {}), book="t", why="", loaded=True)
        try:
            r1 = launch_child_v0115(None, {"id": "e1", "mdl": "ENG001"}, "live", home, None, 10, {})
            r2 = launch_child_v0115(None, {"id": "e2"}, "live", home, None, 10, {})
            led = read_ledger(ledger_path(home, cfg))
            SCHED.update(cfg=None, why="測試:冊不齊", loaded=True)
            r3 = launch_child_v0115(None, {"id": "e3"}, "live", home, None, 10, {})
        finally:
            globals()["_LAUNCH_V0114"] = keep
            SCHED.update(cfg=None, book=None, why="尚未讀冊", loaded=False)
    chk("⑥ 計時:每支起跑寫一列(開始 · 結束 · 秒 · rc · 等名額)· 回傳帶 wall_s · 冊不齊不起子行程 rc 3",
        calls == ["e1", "e2"] and [x["id"] for x in led] == ["e1", "e2"] and all(x["sec"] == 1.5 and x["rc"] == 0 and x["ts_start"] and x["ts_end"] for x in led)
        and "wall_s" in r1 and r2["rc"] == 0 and r3["rc"] == 3, (calls, led[:1], r3.get("rc")))
    with tempfile.TemporaryDirectory(prefix="mdl012_115_") as td:
        home = Path(td) / "dict"
        lp = home.parent / "_fetch_groups" / (cfg or {}).get("timing_ledger", "x.jsonl")
        lp.parent.mkdir(parents=True)
        lp.write_text("\n".join(json.dumps({"id": i, "mode": "live", "rc": 0, "sec": s}) for i, s in (("s1", 400), ("f1", 5), ("f2", 6))) + "\nbad line\n", encoding="utf-8")
        seen = {}

        def fake_rp(plan, *a, **k):
            seen["order"] = [L["id"] for L in plan["lanes"]]
            return {"lists": [], "lanes": [{"id": "Ls", "engines": [{"id": "s1", "sec": 401.0, "rc": 0, "lane": "Ls"}]}], "aborted": False, "wall_s": 1, "events": []}
        keep = _RUN_PARALLEL_PRIOR
        globals()["_RUN_PARALLEL_PRIOR"] = fake_rp
        SCHED.update(cfg=dict(cfg or {}), book="t", why="", loaded=True)
        try:
            plan = {"lists": [], "lanes": [{"id": "Lf", "rows": [{"id": "f1"}, {"id": "f2"}]}, {"id": "Le", "rows": []}, {"id": "Ls", "rows": [{"id": "s1"}]}]}
            out = run_parallel_v0115(plan, None, "live", home, None, 10, 3)
        finally:
            globals()["_RUN_PARALLEL_PRIOR"] = keep
            SCHED.update(cfg=None, book=None, why="尚未讀冊", loaded=False)
    chk("⑦ run_parallel:讀計時帳(壞列略過)→ 慢道先交出去 · 空道排最後 · 結果帶排程摘要",
        seen.get("order") == ["Ls", "Lf", "Le"] and out["schedule"]["order"] == ["Ls", "Lf"] and out["schedule"]["estimates"].get("s1") == 400.0, seen)
    chk("⑧ 掛在 run_parallel 本體所在那一層(不是 v0108 副本)· LAUNCH · run_parallel · _auto_jobs 都是本版 · --jobs auto = 3",
        REAL is not None and _RUN_PARALLEL_PRIOR.__globals__ is REAL and REAL is not vars(_COPY)
        and REAL["LAUNCH"] is launch_child_v0115 and REAL["run_parallel"] is run_parallel_v0115
        and REAL["_auto_jobs"]() == 3, (REAL or {}).get("__name__"))
    chk("⑪ 前版各層接成一條:本版 → v0114 站名額 → v0112 列 env → v0109 串流(不再落到不串流的原始版)",
        _LAUNCH_V0114 is not None and vars(PRIOR).get("_LAUNCH_PRIOR").__name__ == "launch_child_v0112" and _V0112 is not None
        and vars(_V0112)["_LAUNCH_PRIOR"] is _STREAM_V0109 and getattr(_STREAM_V0109, "__name__", "") == "launch_child_v0109",
        (getattr(_STREAM_V0109, "__name__", None), getattr(vars(_V0112 or PRIOR).get("_LAUNCH_PRIOR"), "__name__", None)))
    names = [n for n in vars(PRIOR) if not n.startswith("_")]
    chk("⑨ TAILAPI:前版公開名稱經本檔都拿得到", all(hasattr(sys.modules[__name__], n) for n in names), len(names))
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑩ 加速器真的載到 · 第 3 行標記 · 網路橋在 · 不碰 TA-Lib", VIA_ACCEL is not None and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and VIA_NET_TOOL_PATH is not None and not re.search(r"^\s*(import|from)\s+talib", src, re.M))
    SCHED.update(cfg=None, book=None, why="尚未讀冊", loaded=False)
    print(f"[selftest] {TAG} {sum(ok)}/{len(ok)} {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--selftest"]:
        return selftest()
    SCHED.update(cfg=None, book=None, why="尚未讀冊", loaded=False)
    if argv[:1] == ["run"] and _sched() is None:
        print(f"[FAIL-CLOSED] {TAG}:{SCHED['why']}(參數冊 {SECTION} 是排程與計時的正本)· 不起子行程 · rc 3", flush=True)
        return 3
    return PRIOR.main(argv)


if __name__ == "__main__":
    sys.exit(main())
