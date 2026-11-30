#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_FastRun v0110 — 薄尾(v0100–v0109 一字不動):host5 改「先降壓 → 3~6 道 → 監工」

主機實跑 2026-11-30 12:59Z(操作員貼回):五道一起起跑、沒有降壓也沒有監工,五道各跑 6~16 分鐘;
  總結裡 doctor 的錯誤行是心跳(err=[心跳] … envmgr);主控台殘字「閘)712s」(外層進度列用字數清行,中文一字佔兩格);
  boots 紅段(SUBSYS-VDF)總結只寫 RED,看不到為什麼。操作員:「各自先降壓 → 3~6 道 → 監工」。
本版(不另做一支:沿用 VCGC 自己的 CGC_MDL134_ParallelLanes 尾版的降壓 / 道數 / 監工零件):
  ① 先降壓:本行程降優先權(子行程繼承)→ wait_calm 等系統靜下來(上限 --calm-wait,預設 120 秒)。
  ② 3~6 道:auto_slots 依核數與可用記憶體取道數(夾 3~6,步數少就用步數);沒靜下來 → 從下限起。
  ③ 監工:每 2 秒取樣,過熱(MDL134 HOT)減一道、不起新道;只暫停自己宣告 pause_safe 且已 exec 的道(host5 五道的引擎含巢狀子行程
     都用牆鐘逾時 → host5 一律只減道不暫停;至少留一道在跑 · 只剩暫停道就立刻恢復一道),冷卻(COOL)恢復一道 / 加回一道;各道逾時都扣掉被暫停的時間;
     20 秒內必有一行心跳。沒有 psutil → 只減道不暫停,總燈記黃(照實)。MDL134 載不到 → 退回 v0109 並行,記黃。
  ④ 錯誤行不取心跳行;boots 紅段把「哪一家 · rc · 最後一行」寫進總結;外層進度列清行改用顯示寬度(中文兩格)。
其餘(步驟 0 同步 · 經 VCGC 重入 · 五道內容 · 環境閘 · 防九頭龍 · 逐段備份 · 剪貼簿)全照 v0109。
用法:python VIA_FastRun_v0110.py --set host5 [--timeout 秒] [--calm-wait 秒] [--open] | 其餘照前版 | --selftest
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
import os
import re
import sys
import threading
import time
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "VIA_FastRun"
TAG = "VIA_FastRun v0110"
CALM_WAIT = 120.0
SUPERVISOR = "監工"
_HB = re.compile(r"心跳|heartbeat", re.I)


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0110", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0109
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
P2, BASE, TRK, V108 = PRIOR.P2, PRIOR.BASE, PRIOR.TRK, PRIOR.PRIOR
VIA, MARK = PRIOR.VIA, PRIOR.MARK
_PRIOR_PARALLEL, _PRIOR_RENDER, _PRIOR_BOOTS = PRIOR._parallel, P2.render, PRIOR.boots_to_json
INFO: dict = {}


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def disp_width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in s)


def render(snap, waited, width: int = 118) -> str:
    """外層進度列:前版字串補足到顯示寬度(中文兩格),讓前版用字數清行時清得乾淨(主機殘字「閘)712s」)。"""
    cur = _PRIOR_RENDER(snap, waited, width) if (snap or waited < 30) else ("%s %s 執行中 %ds(各道心跳見上)" % (MARK, "|/-\\"[int(waited * 2) % 4], waited))[:width]
    return cur + " " * (disp_width(cur) - len(cur))


def _install():
    """經 VCGC 重入 · boots 子行程都跑本檔(LL-20261130-03);host5 的並行換成監工版;進度列清行改顯示寬度。"""
    PRIOR.TAG = V108.TAG = TAG
    BASE.HERE, BASE.TAG = HERE, TAG
    P2.HERE = PRIOR.HERE = HERE                               # PRIOR.HERE:host_jobs 的 boots 道改叫本檔
    PRIOR._parallel = _host5_parallel
    P2.render = render


def lanes_mod(via: Path = VIA):
    """VCGC 自己的 CGC_MDL134_ParallelLanes 尾版(降壓 · 道數 · 監工零件);載不到回 None(退路)。"""
    t = V108.tail_of(via / "supportive modules" / "registry", "CGC_MDL134_ParallelLanes")
    if t is None:
        return None
    try:
        spec = importlib.util.spec_from_file_location("CGC_MDL134_for_fastrun_v0110", t)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        return mod if all(hasattr(mod, n) for n in ("wait_calm", "auto_slots", "resources", "ProcCtl", "HOT", "COOL")) else None
    except Exception:  # noqa: BLE001 — 退路:載不到照前版跑,總燈記黃
        return None


def _lane_pids(paused: list) -> list:
    """本行程直屬子行程(= 各道)· 沒被暫停的 · 依起跑先後。"""
    try:
        import psutil  # noqa: PLC0415
        kids = psutil.Process().children(recursive=False)
        return [k.pid for k in sorted(kids, key=lambda k: k.create_time()) if k.pid not in paused]
    except Exception:  # noqa: BLE001
        return []


def _doctor_why(via: Path, since: float) -> str:
    """doctor 紅:讀這一輪寫的 DOCTOR_latest.json,點名紅的外掛與它第一條紅發現。"""
    p = via / "VIA_Reports" / "vcgc_hub" / "doctor" / "DOCTOR_latest.json"
    try:
        if p.stat().st_mtime < since:
            return ""
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    bad = []
    for x in (d.get("plugins") or []) + (d.get("builtin") or []):
        if isinstance(x, dict) and x.get("lamp") == "RED":
            f = next((str(y) for y in x.get("findings") or [] if str(y).startswith("RED")), "")
            bad.append("%s rc %s%s" % (x.get("key"), x.get("rc"), (" · " + re.sub(r"\s*│\s*", " · ", f)[:90]) if f else ""))
    return ("red=" + "; ".join(bad))[:170] + ((" · next=" + str(d.get("next"))[:60]) if d.get("next") else "") if bad else ""


def _err_line(r: dict, out: Path, via: Path = VIA, since: float = 0.0) -> dict:
    """紅道寫出為什麼:doctor 讀 DOCTOR_latest.json · envgov 取 LKGC 那一行 · 其餘 err= 不取心跳行(取 stderr 最後一行真錯)。"""
    bits = r.get("bits") or []
    if r.get("lamp") != "RED":
        return r
    safe = re.sub(r"[^\w.-]+", "_", r["name"])
    try:
        text = (Path(out) / ("%s.log.txt" % safe)).read_text(encoding="utf-8", errors="replace")
    except OSError:
        text = ""
    so, _, se = text.partition("## stderr")
    why = _doctor_why(via, since) if r["name"].endswith(":doctor") else ""
    if not why and r["name"].endswith(":envgov"):
        why = next((ln.strip()[:170] for ln in reversed(so.splitlines()) if "LKGC:" in ln), "")
    if why:
        r["bits"] = [b for b in bits if not b.startswith("err=")] + [why]
        return r
    if not any(b.startswith("err=") and _HB.search(b) for b in bits):
        return r
    good = [ln.strip() for ln in se.splitlines() if ln.strip() and not _HB.search(ln) and "Warning" not in ln]
    r["bits"] = [b for b in bits if not b.startswith("err=")] + ["err=" + (good[-1][:140] if good else "(stderr 只有心跳;看全文夾 %s.log.txt)" % safe)]
    return r


class _LaneClock:
    """給前版 run_job 的時鐘:各道(執行緒名 = 道名)扣掉被監工暫停的時間 → 暫停不吃逾時預算(PR #815 Codex P2)。"""

    def __init__(self, real):
        self._real, self.total, self.since = real, {}, {}

    def time(self):
        name, now = threading.current_thread().name, self._real.time()
        return now - self.total.get(name, 0.0) - (now - self.since[name] if name in self.since else 0.0)

    def paused(self, name):
        if name and name not in self.since:
            self.since[name] = self._real.time()

    def resumed(self, name):
        if name in self.since:
            self.total[name] = self.total.get(name, 0.0) + self._real.time() - self.since.pop(name)

    def __getattr__(self, n):
        return getattr(self._real, n)


def _job_of(pid: int, jobs: list):
    """子行程 pid → 道名(比對命令列);比不到回 None。"""
    try:
        import psutil  # noqa: PLC0415
        cmd = [str(x) for x in psutil.Process(pid).cmdline()]
    except Exception:  # noqa: BLE001
        return None
    return next((j["name"] for j in jobs if [str(x) for x in j.get("argv", [])] == cmd), None)


def supervised(jobs: list, out: Path, cap: int, say, sampler=None, ctl=None, runner=None, sleep=time.sleep,
               interval: float = 2.0, beat: float = 20.0, calm_wait: float | None = None, L=None) -> list:
    """先降壓 → 3~6 道 → 監工;每道仍走前版 run_job(各自環境 · 日誌 · 逾時停整棵樹 · 取燈)。"""
    runner = runner or P2.run_job
    L = L if L is not None else lanes_mod()
    if L is None:
        say("監工 · CGC_MDL134_ParallelLanes 載不到 → 照 v0109 並行(黃)")
        INFO.update(lamp="YELLOW", bits=["MDL134 載不到 → 沒降壓也沒監工"])
        return _PRIOR_PARALLEL(jobs, out, cap, say)
    sampler = sampler or L.resources
    ctl = ctl or L.ProcCtl()
    prio = L.lower_priority()
    calm = L.wait_calm(CALM_WAIT if calm_wait is None else calm_wait, sampler=sampler, sleep=sleep,
                       echo=lambda s: say(s.replace("[降壓] ", "降壓 · ")))
    res0 = calm.get("last") or {}
    slots = L.auto_slots(res0, len(jobs)) if calm.get("calm") is not False else min(L.MIN_SLOTS, len(jobs))
    ceiling, measured = slots, res0.get("cpu") is not None
    say("降壓 · 優先權 %s · %s · 等了 %ds(CPU %s%% · DRAM %s%%)· 道數 %d(3~6 · 核 %s · 可用 %s GB)· 監工 %s"
        % (prio, calm.get("note"), int(calm.get("waited") or 0), res0.get("cpu"), res0.get("mem"), slots, res0.get("cpu_n"),
           res0.get("mem_avail_gb"), "psutil 取樣 · 過熱暫停最新一道" if measured else "沒有量測工具 → 只減道不暫停(黃)"))
    pending, threads, results, lock = list(jobs), {}, {}, threading.Lock()
    paused0, reduced, peak, t0 = [], 0, 0, time.time()
    clock, keep_time, pid_job = _LaneClock(time), P2.time, {}
    jobs_by = {j["name"]: j for j in jobs}
    P2.time = clock                                           # 前版 run_job 的逾時改用「扣掉暫停」的時鐘
    last = t0

    def work(j):
        try:
            r = runner(j, out, cap)
        except Exception as e:  # noqa: BLE001 — 一道壞了不拖垮別道
            r = {"name": j["name"], "rc": 1, "secs": 0.0, "lamp": "RED", "bits": ["err=%s: %s" % (type(e).__name__, str(e)[:120])]}
        with lock:
            results[j["name"]] = r
    try:
        while pending or threads:
            for name, th in list(threads.items()):
                if not th.is_alive():
                    th.join()
                    del threads[name]
                    results[name] = _err_line(results[name], out, VIA, t0)
                    say(BASE.line_of(results[name]))
            while pending and len(threads) < slots:
                j = pending.pop(0)
                th = threading.Thread(target=work, args=(j,), daemon=True, name=j["name"])
                th.start()
                threads[j["name"]] = th
                peak = max(peak, len(threads))
                say("起 · %s · 同時 %d/%d" % (j["name"], len(threads), slots))
            if not (pending or threads):
                break
            if ctl.paused and len(ctl.paused) >= len(threads):          # 沒有一道在跑:不等冷卻,先恢復一道(PR #815 Codex P2)
                pid = ctl.resume_one()
                if pid is not None:
                    clock.resumed(pid_job.pop(pid, None))
                    say("監工 · 沒有一道在跑 → 恢復 pid %s(至少留一道在跑)" % pid)
            s = sampler() if measured else {}
            if s.get("cpu") is not None:
                if s["cpu"] >= L.HOT["cpu"] or s["mem"] >= L.HOT["mem"]:
                    slots = max(1, slots - 1)
                    active = _lane_pids(ctl.paused)
                    names = {pid: _job_of(pid, jobs) for pid in active}
                    # 只暫停「命令列已是該道」的子行程:剛 vfork 還沒 exec 的子行程還握著別道 Popen 的錯誤管道,
                    # 暫停它會把別道一起卡住(自測實錄:兩道都停、監工等不到)→ 認不出是哪一道就不暫停
                    safe = [pid for pid in active if names[pid] and (jobs_by.get(names[pid]) or {}).get("pause_safe", True)]
                    if len(active) > 1 and safe and ctl.pause(safe[-1]):          # 至少留一道在跑;只暫停內層逾時扣得掉暫停的道
                        paused0.append(safe[-1])
                        pid_job[safe[-1]] = names[safe[-1]]
                        clock.paused(names[safe[-1]])
                        say("監工 · 過熱(CPU %s%% · DRAM %s%%)→ 道數 %d · 暫停最新可暫停的一道 %s(pid %s)"
                            % (s["cpu"], s["mem"], slots, names[safe[-1]], safe[-1]))
                    elif len(active) > 1:
                        say("監工 · 過熱(CPU %s%% · DRAM %s%%)→ 道數 %d · 不起新道;在跑的道內層逾時是牆鐘,不暫停"
                            % (s["cpu"], s["mem"], slots))
                    reduced += 1
                elif s["cpu"] <= L.COOL["cpu"] and s["mem"] <= L.COOL["mem"]:
                    pid = ctl.resume_one()
                    if pid is not None:
                        clock.resumed(pid_job.pop(pid, None))
                        say("監工 · 冷卻 → 恢復 pid %s" % pid)
                    elif slots < ceiling:
                        slots += 1
            if time.time() - last >= beat:
                last = time.time()
                say("心跳 · 進行中 %s · 道數 %d · 暫停 %d · 已完 %d/%d · 經過 %.0f 秒"
                    % (" · ".join(threads) or "—", slots, len(ctl.paused), len(results), len(jobs), time.time() - t0))
            sleep(interval)
    finally:
        ctl.resume_all()
        for name in list(clock.since):
            clock.resumed(name)
        P2.time = keep_time
    INFO.update(lamp="GREEN" if measured else "YELLOW",
                bits=["降壓 %s" % calm.get("note"), "道數 %d→峰值 %d" % (ceiling, peak), "過熱減道 %d 次" % reduced,
                      "暫停過 %d 道" % len(paused0), "優先權 %s" % prio] + ([] if measured else ["沒有 psutil(黃)"]))
    return [results[j["name"]] for j in jobs]


def _host5_parallel(jobs, out, cap, say):
    """給 v0109 host5 的 parallel:監工版結果 + 一列「監工」(燈照實:沒量測工具 = 黃,寫進 HOST5.txt)。"""
    INFO.clear()
    for j in jobs:                                            # host5 五道的引擎(含 boots 各段裡 VDF / VRN 管理器自己的子行程)都用牆鐘逾時,
        j["pause_safe"] = False                               # 暫停會讓健康的工作逾時變紅、關掉備份閘 → host5 監工只減道 · 不起新道,不暫停
                                                              # (PR #815 Codex P2 第 3 · 4 輪;暫停只留給自己宣告 pause_safe 的道)
    rows = supervised(jobs, out, cap, say)
    return rows + [{"name": SUPERVISOR, "rc": 0 if INFO.get("lamp") == "GREEN" else 2, "secs": 0.0,
                    "lamp": INFO.get("lamp", "YELLOW"), "bits": INFO.get("bits", [])}]


def pause_aware_run(argv, cwd=None, env=None, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=None,
                    _clock=time.monotonic, _sleep=time.sleep, poll: float = 0.25, step_cap: float = 1.0):
    """boots 各段的 subprocess.run 替身:逾時只算「真的在跑」的時間。整道被監工暫停時本行程也停,醒來時鐘一次跳很多 →
    每次輪詢最多算 step_cap 秒,跳掉的那段(= 被暫停)不吃預算(PR #815 Codex P2:內層逾時也要扣暫停)。"""
    import subprocess as sp  # noqa: PLC0415
    import tempfile as tf  # noqa: PLC0415
    with tf.TemporaryFile() as fo, tf.TemporaryFile() as fe:
        p = sp.Popen(argv, cwd=cwd, env=env, stdout=fo if capture_output else None, stderr=fe if capture_output else None)
        active, last = 0.0, _clock()
        while p.poll() is None:
            _sleep(poll)
            now = _clock()
            active += min(max(0.0, now - last), step_cap)
            last = now
            if timeout is not None and active > timeout:
                try:
                    import psutil  # noqa: PLC0415
                    for c in psutil.Process(p.pid).children(recursive=True):
                        c.kill()
                except Exception:  # noqa: BLE001 — 沒 psutil 就只收本身
                    pass
                p.kill()
                p.wait()
                raise sp.TimeoutExpired(argv, timeout)
        out = err = None
        if capture_output:
            fo.seek(0)
            fe.seek(0)
            out, err = fo.read(), fe.read()
            if text:
                out, err = out.decode(encoding or "utf-8", errors or "strict"), err.decode(encoding or "utf-8", errors or "strict")
        return sp.CompletedProcess(argv, p.returncode, out, err)


def boots_with_why(path: Path, cap: int = 1800, via: Path = VIA, runner=None) -> int:
    """boots 道:照 v0109 跑;紅 / 黃段把「哪一家 · rc · 最後一行」寫進 note(總結看得到為什麼)。"""
    rc = _PRIOR_BOOTS(path, cap, via, runner or pause_aware_run)
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return rc
    for s in d.get("stages", []):
        bad = [x for x in s.get("steps", []) if x.get("rc") not in (0, None)]
        if s.get("lamp") in ("RED", "YELLOW") and bad and not s.get("note"):
            b = bad[0]
            s["note"] = ("%s rc %s · %s" % (b.get("tail") or b.get("family"), b.get("rc"), b.get("note") or ""))[:200]
    Path(path).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return rc


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    global CALM_WAIT
    if "--calm-wait" in a:
        i = a.index("--calm-wait")
        CALM_WAIT = float(a[i + 1])                           # 不從 argv 拿掉:經 VCGC 重入時要原樣帶過去(PR #815 Codex P2)
    _install()
    if a[:1] == ["--boots-json"]:
        return boots_with_why(Path(a[1]), TRK._cap(a))
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    import subprocess
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(假取樣 · 假道 · 零網路 · 零安裝)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    L = lanes_mod()
    chk("② VCGC 自己的 CGC_MDL134_ParallelLanes 尾版載得到(降壓 · 3~6 道 · 監工零件)· 道數夾 3~6",
        L is not None and L.auto_slots({"cpu_n": 64, "mem_avail_gb": 64}) == 6 and L.auto_slots({"cpu_n": 2, "mem_avail_gb": 1}) == 3
        and L.auto_slots({"cpu_n": 64, "mem_avail_gb": 64}, 5) == 5, L)

    class Ctl:
        def __init__(self):
            self.paused, self.log = [], []

        def pause(self, pid):
            self.paused.append(pid)
            self.log.append(("pause", pid))
            return True

        def resume_one(self):
            if not self.paused:
                return None
            pid = self.paused.pop()
            self.log.append(("resume", pid))
            return pid

        def resume_all(self):
            while self.paused:
                self.resume_one()

    seq = iter([{"cpu": 30, "mem": 40, "cpu_n": 16, "mem_avail_gb": 32}] * 2 + [{"cpu": 97, "mem": 50}] * 3 + [{"cpu": 20, "mem": 30}] * 400)
    live, maxlive, starts = [0], [0], []

    def fake_run(j, out, cap):
        live[0] += 1
        maxlive[0] = max(maxlive[0], live[0])
        starts.append(j["name"])
        time.sleep(0.15)
        live[0] -= 1
        return {"name": j["name"], "rc": 0, "secs": 0.15, "lamp": "GREEN", "bits": []}
    said = []
    jobs = [{"name": "j%d" % i} for i in range(8)]
    keep, keep_jo = globals()["_lane_pids"], globals()["_job_of"]
    globals()["_lane_pids"] = lambda paused: [111, 222, 333]
    globals()["_job_of"] = lambda pid, jobs: {111: "j0", 222: "j1", 333: "j2"}.get(pid)
    try:
        with tempfile.TemporaryDirectory() as td:
            INFO.clear()
            rows = supervised(jobs, Path(td), 30, said.append, sampler=lambda: next(seq), ctl=(c := Ctl()), runner=fake_run,
                              sleep=lambda s: time.sleep(0.01), interval=0.01, beat=0.05, calm_wait=5, L=L)
    finally:
        globals()["_lane_pids"], globals()["_job_of"] = keep, keep_jo
    text = "\n".join(said)
    chk("③ 先降壓(等靜)→ 道數依能力取 3~6(8 步取 6)· 同時跑的不超過道數 · 結果順序照工作順序 · 全綠",
        "降壓 · 優先權" in text and "道數 6" in text and maxlive[0] <= 6 and [r["name"] for r in rows] == [j["name"] for j in jobs]
        and all(r["lamp"] == "GREEN" for r in rows), (maxlive[0], text[:300]))
    chk("④ 監工:過熱 → 減道 + 暫停最新一道(至少留一道)· 冷卻 → 恢復 · 收尾全部恢復 · 監工列記綠",
        ("pause", 333) in c.log and ("resume", 333) in c.log and not c.paused and "監工 · 過熱" in text and "監工 · 冷卻" in text
        and INFO.get("lamp") == "GREEN" and any("過熱減道" in b for b in INFO["bits"]), (c.log, INFO))
    with tempfile.TemporaryDirectory() as td:
        said2 = []
        INFO.clear()
        rows2 = supervised(jobs[:3], Path(td), 30, said2.append, sampler=lambda: {"cpu": None, "mem": None, "cpu_n": 4, "mem_avail_gb": None},
                           ctl=Ctl(), runner=fake_run, sleep=lambda s: None, interval=0, beat=99, calm_wait=1, L=L)
        out = Path(td)
        (out / "host_doctor.log.txt").write_text("# x\n\n## stdout\n\n## stderr\nModuleNotFoundError: No module named 'zz'\n[心跳] 21:15:51 執行中:envmgr\n",
                                                encoding="utf-8")
        r = _err_line({"name": "host:doctor", "lamp": "RED", "bits": ["err=[心跳] 21:15:51 執行中:envmgr"]}, out, out / "nv", 0)
        dj = out / "via" / "VIA_Reports" / "vcgc_hub" / "doctor"
        dj.mkdir(parents=True)
        (dj / "DOCTOR_latest.json").write_text(json.dumps({"lamp": "RED", "next": "via-install(照計畫裝)", "plugins": [
            {"key": "envmgr", "rc": 1, "lamp": "RED", "findings": ["AMBER │ x", "RED │ Ⓐ 輔助工具 │ ④ LAYOUT 載入 │ 缺件"]},
            {"key": "accel", "rc": 2, "lamp": "RED", "findings": []}, {"key": "envgov", "rc": 0, "lamp": "GREEN"}], "builtin": []}), encoding="utf-8")
        rd = _err_line({"name": "host:doctor", "lamp": "RED", "bits": ["err=[心跳] x"]}, out, out / "via", 0)
        stale = _err_line({"name": "host:doctor", "lamp": "RED", "bits": ["err=[心跳] x"]}, out, out / "via", time.time() + 60)
        (out / "host_envgov.log.txt").write_text("## stdout\n  模擬:S02 GREEN\n  LKGC:RED eligible=False 衝突 1 條\n  存證:x\n## stderr\n", encoding="utf-8")
        re_ = _err_line({"name": "host:envgov", "lamp": "RED", "bits": []}, out, out / "nv", 0)
    chk("⑤ 沒有量測工具 → 照跑、監工列記黃 · 紅道寫出為什麼:err= 跳過心跳行 · doctor 讀這一輪 DOCTOR_latest.json 點名紅外掛(舊檔不吃)· envgov 取 LKGC 行",
        len(rows2) == 3 and INFO.get("lamp") == "YELLOW" and r["bits"] == ["err=ModuleNotFoundError: No module named 'zz'"]
        and rd["bits"][0].startswith("red=envmgr rc 1 · RED · Ⓐ 輔助工具") and "accel rc 2" in rd["bits"][0] and "next=via-install" in rd["bits"][0]
        and stale["bits"][0].startswith("err=") and re_["bits"] == ["LKGC:RED eligible=False 衝突 1 條"], (INFO, r, rd, stale, re_))
    with tempfile.TemporaryDirectory() as td:
        bj = Path(td) / "b.json"
        stages = {"stages": [{"id": "SUBSYS-VDF", "lamp": "RED", "note": "", "steps": [{"family": "VDF_SystemManager", "tail": "VDF_SystemManager_v0213.py", "rc": 1, "note": "FileNotFoundError: x.parquet"}]},
                             {"id": "SUBSYS-VRN", "lamp": "SKIP", "note": "前一段紅 → 不跑", "steps": []}]}
        keep_b = globals()["_PRIOR_BOOTS"]
        globals()["_PRIOR_BOOTS"] = lambda p, c, v, *x: (Path(p).write_text(json.dumps(stages), encoding="utf-8"), 1)[1]
        try:
            rc_b = boots_with_why(bj, 5)
        finally:
            globals()["_PRIOR_BOOTS"] = keep_b
        st = json.loads(bj.read_text(encoding="utf-8"))["stages"]
    chk("⑥ boots 紅段的 note 寫出「哪一支尾版 · rc · 最後一行」(總結看得到為什麼)· 灰 / 略段不動",
        rc_b == 1 and st[0]["note"] == "VDF_SystemManager_v0213.py rc 1 · FileNotFoundError: x.parquet" and st[1]["note"] == "前一段紅 → 不跑", st)
    cur, early = render(None, 712), render(None, 5)
    chk("⑦ 進度列補到顯示寬度(前版用字數清行也清得乾淨 · 主機殘字「閘)712s」)· 30 秒後不再寫「開場中」",
        len(cur) == disp_width(cur.rstrip()) and "開場中" not in cur and "執行中 712s" in cur and "開場中" in early
        and len(early) == disp_width(early.rstrip()) and disp_width("閘a") == 3, (len(cur), disp_width(cur)))
    _install()
    seen = []

    class _Stop(Exception):
        pass

    def _fake_popen(cmd, **kw):
        seen.append(list(cmd))
        raise _Stop()
    keep_p = P2.subprocess.Popen
    P2.subprocess.Popen = _fake_popen
    try:
        P2.via_vcgc(["--set", "host5"])
    except _Stop:
        seen.append("stop")
    finally:
        P2.subprocess.Popen = keep_p
    with tempfile.TemporaryDirectory() as td:
        jobs5, _, _ = PRIOR.host_jobs(VIA, sys.executable, 60, Path(td), {"exe": sys.executable, "python": "3.x", "source": "selftest", "lamp": "GREEN", "expected": ""})
    boots = [j for j in jobs5 if j["name"] == "host:boots"]
    chk("⑧ 一般啟動經 VCGC 重入本檔 · boots 道子行程也叫本檔(LL-20261130-03)· host5 的並行換成監工版",
        seen and seen[0][3] == HERE.relative_to(VIA).as_posix() and boots and boots[0]["argv"][1] == str(HERE)
        and PRIOR._parallel is _host5_parallel and P2.render is render, (seen[:1], boots[:1]))
    global CALM_WAIT
    keep_cw, keep_sync, keep_p, keep_env = CALM_WAIT, TRK.git_sync, P2.subprocess.Popen, os.environ.pop("VIA_FROM_VCGC", None)
    seen2 = []

    def _fake_popen2(cmd, **kw):
        seen2.append(list(cmd))
        raise _Stop()
    TRK.git_sync = lambda *x, **k: ("GREEN", "selftest")
    P2.subprocess.Popen = _fake_popen2
    try:
        main(["--set", "host5", "--calm-wait", "7"])
    except _Stop:
        pass
    finally:
        cw = CALM_WAIT
        CALM_WAIT, TRK.git_sync, P2.subprocess.Popen = keep_cw, keep_sync, keep_p
        if keep_env is not None:
            os.environ["VIA_FROM_VCGC"] = keep_env
    chk("⑩ --calm-wait 經 VCGC 重入原樣帶到執行的那個行程(PR #815 Codex P2)",
        cw == 7.0 and seen2 and seen2[0][-2:] == ["--calm-wait", "7"], seen2[:1])
    with tempfile.TemporaryDirectory() as td:
        jj = [{"name": "lane:%s" % k, "argv": [sys.executable, "-c", "import time; time.sleep(0.8)  # " + k], "env": "vcgc", "timeout": 2}
              for k in ("a", "b")]
        samples = iter([{"cpu": 10, "mem": 10, "cpu_n": 8, "mem_avail_gb": 16}] * 2 + [{"cpu": 99, "mem": 10}] * 40
                       + [{"cpu": 10, "mem": 10}] * 400)
        said3 = []
        INFO.clear()
        rows3 = supervised(jj, Path(td), 2, said3.append, sampler=lambda: next(samples), interval=0.1, beat=99, calm_wait=1, L=L)
    paused_ok = any("暫停最新可暫停的一道" in x for x in said3)
    chk("⑪ 被監工暫停的時間不吃逾時預算:2 秒上限的 0.8 秒道被暫停約 3.5 秒仍 rc 0(前版時鐘會 rc 124)· 收尾還原時鐘",
        paused_ok and [r["rc"] for r in rows3] == [0, 0] and P2.time is time, ([r["rc"] for r in rows3], said3[-6:]))
    import itertools
    with tempfile.TemporaryDirectory() as td:
        jj = [{"name": "lane:%s" % k, "argv": [sys.executable, "-c", "import time; time.sleep(%s)  # %s" % (d, k)], "env": "vcgc", "timeout": 30}
              for k, d in (("a", "0.5"), ("b", "0.8"))]
        smp = itertools.chain([{"cpu": 10, "mem": 10, "cpu_n": 8, "mem_avail_gb": 16}] * 2, [{"cpu": 99, "mem": 10}] * 6,
                              itertools.repeat({"cpu": 80, "mem": 85}))
        said4, t_s = [], time.time()
        INFO.clear()
        rows4 = supervised(jj, Path(td), 30, said4.append, sampler=lambda: next(smp), interval=0.1, beat=99, calm_wait=1, L=L)
        took = time.time() - t_s
    chk("⑫ 暫停中、其餘道都跑完、負載卡在 COOL 與 HOT 之間 → 不會卡死:立刻恢復一道跑完(PR #815 Codex P2)",
        any("暫停最新可暫停的一道" in x for x in said4) and any("沒有一道在跑 → 恢復" in x for x in said4)
        and [r["rc"] for r in rows4] == [0, 0] and took < 20, ([r["rc"] for r in rows4], round(took, 1), said4[-5:]))
    jump = {"off": 0.0, "n": 0}

    def j_sleep(x):
        time.sleep(x)
        jump["n"] += 1
        if jump["n"] == 2:
            jump["off"] += 10.0                               # 模擬整道被暫停 10 秒後醒來
    sleeper = [sys.executable, "-c", "import time, sys; time.sleep(1.0); print('ok'); sys.stderr.write('e')"]
    r13 = pause_aware_run(sleeper, timeout=3, _clock=lambda: time.monotonic() + jump["off"], _sleep=j_sleep)
    try:
        pause_aware_run([sys.executable, "-c", "import time; time.sleep(5)"], timeout=1)
        killed = False
    except subprocess.TimeoutExpired:
        killed = True
    chk("⑬ boots 各段內層逾時也扣暫停:醒來時鐘跳 10 秒、真跑 1 秒的段(上限 3 秒)照樣 rc 0 並收得到輸出 · 真的跑太久照樣逾時收掉(PR #815 Codex P2)",
        r13.returncode == 0 and r13.stdout.strip() == "ok" and r13.stderr == "e" and killed, (r13, killed))
    with tempfile.TemporaryDirectory() as td:
        jj = [{"name": "lane:%s" % k, "argv": [sys.executable, "-c", "import time; time.sleep(1.2)  # " + k], "env": "vcgc", "timeout": 30,
               "pause_safe": k == "safe"} for k in ("safe", "wall")]
        smp = itertools.chain([{"cpu": 10, "mem": 10, "cpu_n": 8, "mem_avail_gb": 16}] * 2, [{"cpu": 99, "mem": 10}] * 8,
                              itertools.repeat({"cpu": 10, "mem": 10}))
        said5 = []
        INFO.clear()
        rows5 = supervised(jj, Path(td), 30, said5.append, sampler=lambda: next(smp), interval=0.1, beat=99, calm_wait=1, L=L)
    t5 = "\n".join(said5)
    pj = [{"name": n, "argv": ["x"]} for n in PRIOR.LANES5]
    keep_sup = globals()["supervised"]
    globals()["supervised"] = lambda jobs, *a, **k: [{"name": j["name"], "rc": 0, "secs": 0, "lamp": "GREEN", "bits": []} for j in jobs]
    try:
        _host5_parallel(pj, Path("."), 1, lambda *_: None)
    finally:
        globals()["supervised"] = keep_sup
    chk("⑭ 只暫停宣告 pause_safe 的道;host5 五道(含 boots 巢狀子行程)都是牆鐘逾時 → 全部只減道不暫停(PR #815 Codex P2 第 3 · 4 輪)",
        "暫停最新可暫停的一道 lane:safe" in t5 and "lane:wall(" not in t5 and [r["rc"] for r in rows5] == [0, 0]
        and {j["name"]: j["pause_safe"] for j in pj} == {n: False for n in PRIOR.LANES5}, (t5[-400:], pj))
    e2 = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1")
    e2.pop("VIA_NET_CONSENT", None)
    rr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", env=e2, timeout=1500)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑨ 直接前版 v0109 自測 rc 0 · 第 3 行標記 · 語法樹真匯入加速器 · 本檔不出網",
        rr.returncode == 0 and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names), rr.stdout[-300:])
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
