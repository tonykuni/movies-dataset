#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_MDL012_FetchGroups v0114 — 薄尾(v0100–v0113 一字不動):族群道起每支引擎前先拿「站」的名額

操作員 2026-12-04「依照你建議速度優化完整性 · 參數 json 統一管理 · 掛上原本排程優化引擎來進行優化」。
排程優化引擎 = VDF_MDL022_SafeParallelLaunch(降壓 → 3~6 道 → 監工)→ ActivateVDF → 本家族 run(族群分道並行)。
v0107 的分道只看 DuckDB 庫 / 類 / 引擎 / 相依,不看引擎打哪個站:台股庫道(e056 · e057)和指數庫道(e232)會同時打
www.twse.com.tw → 挑戰頁 → 重試 → 更慢(容器 2026-12-04 實量:同時打失敗約 27–30%,e057 單獨跑 3/228)。
本版只改一件事:並行道的 LAUNCH 先照 VDF 參數冊尾版 host_lanes 拿站的名額(同站同時最多 max_concurrent 支,
要好幾站就照站名排序一次全拿,不會互卡),拿到才交前版 LAUNCH 起子行程,跑完全還。不同站照族群道平行,道數與守門照前版。
  · 參數冊沒有 host_lanes = fail closed:不起子行程,該支回 rc 3 並寫明原因(不退回寫死的站表)。
  · 擷取冊有、參數冊沒登的引擎 = 自成一站 _unmapped(上限 unmapped_cap)並在 hosts 動詞列黃,不猜站名。
  · [] = 不出網的引擎,不拿名額。
新動詞 hosts [--json]:印站 → 上限 → 引擎;rc 0 全登 · 2 有沒登的 · 3 參數冊缺段。
零網路自測(暫存夾 · 替身子行程);不設同意閘;不用 TA-Lib。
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
import sys
import threading
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VDF_MDL012_FetchGroups"
TAG = f"{_STEM} v0114"
PARAMS_GLOB = "VDF_Unified_Params_v*.json"
FETCH_GLOB = "VDF_FetchSystem_SSOT_v*.json"
SECTION = "host_lanes"
UNMAPPED = "_unmapped"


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


PRIOR = _load_prior(_STEM)                                     # v0113


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _chain() -> list:
    out, m = [], PRIOR
    while isinstance(m, types.ModuleType) and m not in out:
        out.append(m)
        m = vars(m).get("PRIOR")
    return out


def _v0107():
    """前版鏈裡持有並行道 LAUNCH 的那一層(v0107 本體;v0112 已把 LAUNCH 換成它的版本)。"""
    for m in _chain():
        v = vars(m).get("V0107")
        if isinstance(v, types.ModuleType) and "LAUNCH" in vars(v):
            return v
    for m in _chain():
        if "LAUNCH" in vars(m) and callable(vars(m).get("launch_child")):
            return m
    return None


V0107 = _v0107()
_LAUNCH_PRIOR = vars(V0107)["LAUNCH"] if V0107 is not None else None


# ---------------------------------------------------------------- 參數冊(JSON)
def tail_book(folder: Path, pattern: str):
    c = [p for p in Path(folder).glob(pattern) if _vnum(p) >= 0]
    return max(c, key=_vnum) if c else None


def load_host_lanes(folder: Path = HERE) -> tuple:
    """(host_lanes dict | None, 參數冊路徑 | None, 原因)。冊不在 / 段不在 / 形狀不對 = None(fail closed,不退回寫死的站表)。"""
    p = tail_book(folder, PARAMS_GLOB)
    if p is None:
        return None, None, f"找不到 {PARAMS_GLOB}"
    try:
        sec = json.loads(p.read_text(encoding="utf-8")).get(SECTION)
    except (OSError, ValueError) as exc:
        return None, p, f"{p.name} 讀不了:{type(exc).__name__}"
    if not isinstance(sec, dict) or not isinstance(sec.get("hosts"), dict) or not isinstance(sec.get("engine_hosts"), dict):
        return None, p, f"{p.name} 沒有 {SECTION}.hosts / {SECTION}.engine_hosts"
    for h, cfg in sec["hosts"].items():
        if not isinstance(cfg, dict) or not isinstance(cfg.get("max_concurrent"), int) or cfg["max_concurrent"] < 1:
            return None, p, f"{p.name} {SECTION}.hosts.{h}.max_concurrent 要是 ≥ 1 的整數"
    return sec, p, "OK"


class HostGate:
    """站名額:同站同時最多 max_concurrent 支;要好幾站照站名排序一次全拿(不互卡),跑完全還。"""

    def __init__(self, sec: dict):
        self.sec = sec
        self.caps = {h: int(c["max_concurrent"]) for h, c in sec["hosts"].items()}
        self.caps.setdefault(UNMAPPED, int(sec.get("unmapped_cap") or 1))
        self.sems = {h: threading.BoundedSemaphore(n) for h, n in self.caps.items()}
        self.lock = threading.Lock()
        self.busy = {h: 0 for h in self.caps}
        self.peak = {h: 0 for h in self.caps}

    def hosts_of(self, eid: str) -> list:
        eh = self.sec["engine_hosts"]
        if eid not in eh:
            return [UNMAPPED]
        return sorted({h if h in self.caps else UNMAPPED for h in (eh.get(eid) or [])})

    def acquire(self, hosts: list) -> float:
        t0 = time.time()
        for h in hosts:
            self.sems[h].acquire()
            with self.lock:
                self.busy[h] += 1
                self.peak[h] = max(self.peak[h], self.busy[h])
        return round(time.time() - t0, 1)

    def release(self, hosts: list) -> None:
        for h in reversed(hosts):
            with self.lock:
                self.busy[h] -= 1
            self.sems[h].release()


GATE = {"gate": None, "book": None, "why": None, "loaded": False}
_GATE_LOCK = threading.Lock()


def _gate():
    """每輪 run 讀一次參數冊尾版(冊換版不用重開行程);同一輪共用一把。
    各道工人可能同時第一次叫到這裡(--no-lists-first):查與建整段在鎖裡,只讀一次冊、只建一把(PR #874 Codex P2)。"""
    with _GATE_LOCK:
        if not GATE["loaded"]:
            sec, p, why = load_host_lanes()
            GATE.update(gate=HostGate(sec) if sec else None, book=p.name if p else None, why=why, loaded=True)
        return GATE["gate"]


def launch_child_v0114(mdl008, r, mode, home, logs, timeout, env, *a, **k):
    gate = _gate()
    eid = (r or {}).get("id", "?")
    if gate is None:
        return {"id": eid, "mdl": (r or {}).get("mdl"), "rc": 3, "sec": 0.0, "log": None, "timeout_s": None,
                "tail": [f"[{TAG}] 不起子行程:{GATE['why']}(參數冊 {SECTION} 是站名額的正本;fail closed)"], "hosts": None, "host_wait_s": 0.0}
    hosts = gate.hosts_of(eid)
    waited = gate.acquire(hosts)
    try:
        res = _LAUNCH_PRIOR(mdl008, r, mode, home, logs, timeout, env, *a, **k)
    finally:
        gate.release(hosts)
    if isinstance(res, dict):
        res["hosts"] = hosts
        res["host_wait_s"] = waited
    return res


def _install() -> None:
    if V0107 is not None:
        vars(V0107)["LAUNCH"] = launch_child_v0114


def _restore() -> None:
    if V0107 is not None:
        vars(V0107)["LAUNCH"] = _LAUNCH_PRIOR


_install()


# ---------------------------------------------------------------- hosts 動詞
def host_plan(folder: Path = HERE) -> dict:
    sec, p, why = load_host_lanes(folder)
    fb = tail_book(folder, FETCH_GLOB)
    ids = []
    if fb is not None:
        try:
            ids = [e["id"] for e in json.loads(fb.read_text(encoding="utf-8")).get("engines") or []]
        except (OSError, ValueError, KeyError, TypeError):
            ids = []
    if sec is None:
        return {"ok": False, "why": why, "params": p.name if p else None, "fetch_book": fb.name if fb else None}
    g = HostGate(sec)
    by_host, offline, unmapped = {}, [], []
    for eid in ids:
        hs = g.hosts_of(eid)
        if eid in sec["engine_hosts"] and not sec["engine_hosts"][eid]:
            offline.append(eid)
            continue
        if UNMAPPED in hs:
            unmapped.append(eid)
        for h in hs:
            by_host.setdefault(h, []).append(eid)
    return {"ok": True, "params": p.name, "fetch_book": fb.name if fb else None, "engines": len(ids),
            "hosts": {h: {"cap": g.caps[h], "engines": by_host.get(h, [])} for h in sorted(g.caps) if by_host.get(h) or h != UNMAPPED},
            "offline": offline, "unmapped": unmapped}


def cmd_hosts(argv: list) -> int:
    rep = host_plan()
    if "--json" in argv:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    elif not rep["ok"]:
        print(f"[{TAG}] hosts RED · {rep['why']}")
    else:
        print(f"[{TAG}] hosts · 參數冊 {rep['params']} · 擷取冊 {rep['fetch_book']} · 引擎 {rep['engines']} · 不出網 {len(rep['offline'])} · 沒登 {len(rep['unmapped'])}")
        for h, v in rep["hosts"].items():
            print(f"  {h:13} 上限 {v['cap']} · {len(v['engines']):2} 支 · {' '.join(v['engines'])}")
        if rep["unmapped"]:
            print(f"  [黃] 參數冊沒登站的引擎(自成一站、上限 {rep['hosts'].get(UNMAPPED, {}).get('cap', 1)}):{' '.join(rep['unmapped'])}")
    if not rep["ok"]:
        return 3
    return 2 if rep["unmapped"] else 0


# ---------------------------------------------------------------- 自測
def selftest() -> int:
    import contextlib
    import io
    import subprocess
    import tempfile
    global _LAUNCH_PRIOR
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {str(note)[:300]}" if note and not cond else ""), flush=True)

    print(f"=== {TAG} · 薄尾自測(暫存夾 · 替身子行程;零網路)===", flush=True)
    chk("① 加速器真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 網路工具橋在位(載入不出網)", VIA_NET_TOOL_PATH is not None)
    chk("③ 已換裝:並行道 LAUNCH = 本版 · 前版 LAUNCH 在下一層", V0107 is not None and vars(V0107)["LAUNCH"] is launch_child_v0114
        and callable(_LAUNCH_PRIOR) and _LAUNCH_PRIOR is not launch_child_v0114)
    sec = {"hosts": {"twse_www": {"max_concurrent": 1}, "tpex": {"max_concurrent": 1}, "yahoo": {"max_concurrent": 2}},
           "engine_hosts": {"a": ["twse_www"], "b": ["twse_www", "tpex"], "c": ["tpex"], "y1": ["yahoo"], "y2": ["yahoo"], "y3": ["yahoo"], "off": []},
           "unmapped_cap": 1}
    events, ev_lock = [], threading.Lock()

    def fake(mdl008, r, mode, home, logs, timeout, env, *a, **k):
        with ev_lock:
            events.append(("in", r["id"], time.time()))
        time.sleep(0.15)
        with ev_lock:
            events.append(("out", r["id"], time.time()))
        return {"id": r["id"], "rc": 0, "sec": 0.15}

    def overlap(ids):
        live, peak = set(), 0
        for kind, eid, _ in sorted(events, key=lambda e: (e[2], e[0] == "in")):
            if eid not in ids:
                continue
            (live.add if kind == "in" else live.discard)(eid)
            peak = max(peak, len(live))
        return peak

    keep_prior, keep_gate = _LAUNCH_PRIOR, dict(GATE)
    try:
        _LAUNCH_PRIOR = fake
        GATE.update(gate=HostGate(sec), book="fixture", why="OK", loaded=True)
        ths = [threading.Thread(target=launch_child_v0114, args=(None, {"id": e}, "fixture", Path("."), Path("."), 30, {}))
               for e in ("a", "b", "c", "y1", "y2", "y3", "off", "zz")]
        t0 = time.time()
        for t in ths:
            t.start()
        for t in ths:
            t.join(10)
        wall = time.time() - t0
        chk("④ 同站上限 1:twse_www 的 a · b 從不同時", overlap({"a", "b"}) == 1, overlap({"a", "b"}))
        chk("⑤ 多站一次拿:b 要 twse_www + tpex,跟 c(tpex)不同時、也不互卡(全部收完)",
            overlap({"b", "c"}) == 1 and len([e for e in events if e[0] == "out"]) == 8, (overlap({"b", "c"}), len(events)))
        chk("⑥ 上限 2:yahoo 三支最多兩支同時 · 不同站照樣平行(全體 < 串跑時間)",
            overlap({"y1", "y2", "y3"}) == 2 and overlap({"a", "y1", "y2", "off"}) >= 2 and wall < 8 * 0.15, (overlap({"y1", "y2", "y3"}), round(wall, 2)))
        g = GATE["gate"]
        chk("⑦ 沒登的引擎自成一站 _unmapped · [] 不出網不拿名額", g.hosts_of("zz") == [UNMAPPED] and g.hosts_of("off") == [], (g.hosts_of("zz"), g.hosts_of("off")))
        r = launch_child_v0114(None, {"id": "a"}, "fixture", Path("."), Path("."), 30, {})
        chk("⑧ 結果帶站名與等候秒數(交回道報表)", r.get("hosts") == ["twse_www"] and isinstance(r.get("host_wait_s"), float), r)

        def boom(*a, **k):
            raise RuntimeError("child failed to start")
        _LAUNCH_PRIOR = boom
        try:
            launch_child_v0114(None, {"id": "a"}, "fixture", Path("."), Path("."), 30, {})
        except RuntimeError:
            pass
        chk("⑨ 子行程丟例外也還名額(不卡死後面的引擎)", g.busy["twse_www"] == 0 and g.sems["twse_www"].acquire(timeout=1), g.busy)
        g.sems["twse_www"].release()
        GATE.update(gate=None, book=None, why=None, loaded=False)
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            (td / "VDF_Unified_Params_v0101.json").write_text(json.dumps({"fetch": {}}), encoding="utf-8")
            s1, _, why1 = load_host_lanes(td)
            (td / "VDF_Unified_Params_v0102.json").write_text(json.dumps({SECTION: {"hosts": {"x": {"max_concurrent": 0}}, "engine_hosts": {}}}), encoding="utf-8")
            s2, _, why2 = load_host_lanes(td)
            (td / "VDF_Unified_Params_v0103.json").write_text(json.dumps({SECTION: sec}), encoding="utf-8")
            s3, p3, _ = load_host_lanes(td)
            s4, _, why4 = load_host_lanes(td / "none")
        chk("⑩ 參數冊缺段 / 上限 0 / 冊不在 = None(fail closed)· 取尾版",
            s1 is None and SECTION in why1 and s2 is None and "max_concurrent" in why2 and s3 == sec and p3.name.endswith("v0103.json") and s4 is None, (why1, why2, why4))
        keep_load = globals()["load_host_lanes"]
        globals()["load_host_lanes"] = lambda folder=HERE: (None, None, "fixture 缺段")
        _LAUNCH_PRIOR = fake
        n_before = len(events)
        try:
            r = launch_child_v0114(None, {"id": "a"}, "fixture", Path("."), Path("."), 30, {})
        finally:
            globals()["load_host_lanes"] = keep_load
        chk("⑪ 缺段時不起子行程:rc 3 並寫明原因", r.get("rc") == 3 and "fail closed" in r["tail"][0] and len(events) == n_before, (r, len(events) - n_before))
    finally:
        _LAUNCH_PRIOR = keep_prior
        GATE.clear()
        GATE.update(keep_gate)
    rep = host_plan()
    chk("⑫ 本倉參數冊尾版有 host_lanes · 擷取冊每支引擎都登了站", rep["ok"] and rep["engines"] > 0 and not rep["unmapped"], rep.get("unmapped") or rep.get("why"))
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            rc = PRIOR.selftest()
    except Exception as exc:  # noqa: BLE001 — 前版自測丟例外照實記紅
        rc = 1
        print(f"  [註] 前版自測丟例外:{type(exc).__name__}: {str(exc)[:120]}", flush=True)
    alone = subprocess.run([sys.executable, str(PRIOR.__file__), "--selftest"], capture_output=True, text=True, timeout=900).returncode
    chk("⑬ 直接前版 v0113 自測(裁定甲):在本版下與單獨跑同結果且為綠", rc == 0 and alone == 0, (rc, alone))
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑭ 檔面:第 3 行加速器標記 · 雙橋 · glob 取前版 · 零 TA-Lib · 不設同意閘 · 站表不寫死",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and "[VIA:NET-BRIDGE:v0100]" in src and "HERE.glob(stem" in src
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and "www.twse.com.tw" not in src.split("def selftest", 1)[0].split('"""', 2)[-1])
    keep_load, loads = globals()["load_host_lanes"], []

    def slow_load(folder=HERE):
        loads.append(1)
        time.sleep(0.2)
        return keep_load(folder)
    globals()["load_host_lanes"] = slow_load
    GATE.update(gate=None, book=None, why=None, loaded=False)
    got = []
    try:
        ths = [threading.Thread(target=lambda: got.append(_gate())) for _ in range(8)]
        for t in ths:
            t.start()
        for t in ths:
            t.join(10)
    finally:
        globals()["load_host_lanes"] = keep_load
        GATE.update(gate=None, book=None, why=None, loaded=False)
    chk("⑯ 八道工人同時第一次取閘:冊只讀一次、拿到的是同一把(名額不會被各自的新閘繞過)",
        len(got) == 8 and len(loads) == 1 and got[0] is not None and all(g is got[0] for g in got), (len(got), len(loads)))
    names = [n for n in vars(PRIOR) if not n.startswith("_")]
    chk("⑮ TAILAPI:前版公開名稱經本檔都拿得到", all(hasattr(sys.modules[__name__], n) for n in names), len(names))
    print(f"[selftest] {TAG} {sum(ok)}/{len(ok)} {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--selftest"]:
        return selftest()
    if argv[:1] == ["hosts"]:
        return cmd_hosts(argv[1:])
    GATE.update(gate=None, book=None, why=None, loaded=False)
    return PRIOR.main(argv)


if __name__ == "__main__":
    sys.exit(main())
