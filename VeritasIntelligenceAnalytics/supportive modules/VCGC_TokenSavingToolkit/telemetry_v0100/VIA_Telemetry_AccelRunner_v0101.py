#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VIA_Telemetry_AccelRunner v0101 — v0100 的薄尾:同樣先載加速器再交原件 main,另修原件排程器的兩個缺陷

為什麼有這版(PR #803 Codex 兩則 P2 · 2026-11-29):
  ① 逾時只殺 launcher:原件 run_job 逾時只 terminate / kill launcher 的 PID;launcher 自己開的 worker 繼續跑、繼續寫,
     而 run_job 一返回就放掉 exclusive_resources 的租約,別的 job 會在孤兒 worker 還在用時拿到同一個資源。
     → 本版讓每個 job 開在自己的程序群組(POSIX:新 session;Windows:Job Object + 新程序群組),
       逾時時對整個群組送訊號,並在 wait() 返回(= 租約放掉)之前把群組收乾淨(POSIX 先 SIGTERM、寬限後 SIGKILL)。
  ② 共用資源的 job 被當失敗:兩支 ready 的 job 共用一個 exclusive_resources 時會一起送出;租約鎖是非阻塞的,
     後到的那支當場 BlockingIOError,原件把它記成終態 BLOCKED,依賴它的 job 也可能被跳過。
     → 本版的 dispatch_jobs 挑 ready job 時避開「執行中 job 已租走的資源」;仍撞到外面持有的租約(LeaseBusy)就退避重排,
       不當終態;重排 LEASE_RETRY_MAX 次還拿不到才記 BLOCKED_LEASE。其餘(依賴 · 循環 · 結果 · 收據 · 維護)照原件。
原件 VIA_Telemetry_AutoTuner_Engine_v0100.py 仍一位元都不動(SHA-256 由 VIA_Telemetry_Release_Manifest_v0100.json 鎖著);
  本版只在同一個行程裡、載入原件之後換掉它的 subprocess(只換 Popen)· file_lock(撞鎖改丟 LeaseBusy,仍是 BlockingIOError 子類)· dispatch_jobs。
  python VIA_Telemetry_AccelRunner_v0101.py <原件的參數…>
  python VIA_Telemetry_AccelRunner_v0101.py --runner-selftest      # 本檔自測(零網路 · 只寫暫存夾 · 會起幾支本機 python 子行程)
前版 v0100 不改(經 PRIOR 鏈載入,公開名稱經 __getattr__ 轉接);不改原件、不改測試、不改清冊;不 import VDF / VRN;零 TA-Lib。
Windows 的 Job Object 路徑只在容器裡做過語法與分支檢查,沒有在 Windows 上實跑(容器是 Linux)。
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
import contextlib
import errno
import importlib.util
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FAMILY = "VIA_Telemetry_AccelRunner"
VERSION = "v0101"
TAG = FAMILY + " " + VERSION
HERE = Path(__file__).resolve().parent
PRIOR_GLOB = FAMILY + "_v*.py"
ENGINE_GLOB = "VIA_Telemetry_AutoTuner_Engine_v*.py"   # 與 v0100 相同(工具矩陣靠這行認出本檔載的原件)
GROUP_GRACE_SECONDS = 2.0      # 群組收到 SIGTERM 後的寬限;到了還活著就 SIGKILL
GROUP_REAP_SECONDS = 3.0       # SIGKILL 後最多再等多久
LEASE_RETRY_MAX = 40           # 撞到外面持有的租約:最多重排幾次
LEASE_BACKOFF_CAP = 5.0        # 退避上限(秒):0.25 · 0.5 · 1 · 2 · 4 · 5 · 5 …


def _prior_path() -> Path:
    """前版 = 同夾同家族、版號比自己小的最大那支(不寫死檔名;換版不斷鏈)。"""
    me = int(VERSION[1:])
    best, bv = None, -1
    for q in HERE.glob(PRIOR_GLOB):
        m = re.search(r"_v(\d{4})\.py$", q.name)
        v = int(m.group(1)) if m else -1
        if bv < v < me:
            best, bv = q, v
    if best is None:
        raise FileNotFoundError(PRIOR_GLOB + " < " + VERSION)
    return best


def _load_prior():
    p = _prior_path()
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PRIOR = _load_prior()


def __getattr__(name):  # 前版公開名稱轉接(engine_path · sha_lf · manifest_sha …)
    return getattr(PRIOR, name)


# ───────────────────────── ① 程序群組:逾時收整個群組 ─────────────────────────
def _posix_group_alive(pgid: int) -> bool:
    """群組裡還有沒有「活著」的行程(殭屍不算:它已經不能用資源)。有 /proc 就逐一看,沒有就 killpg(0)。"""
    proc = Path("/proc")
    if proc.is_dir():
        for d in proc.iterdir():
            if not d.name.isdigit():
                continue
            try:
                stat = (d / "stat").read_text()
            except OSError:
                continue
            rest = stat[stat.rfind(")") + 2:].split()
            if len(rest) > 2 and rest[2] == str(pgid) and rest[0] != "Z":
                return True
        return False
    try:
        os.killpg(pgid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class _WinJob:
    """Windows Job Object(只用 ctypes;任何一步失敗 → None,改用 taskkill /T)。"""

    def __init__(self, process_handle):
        import ctypes
        self.k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self.handle = self.k32.CreateJobObjectW(None, None)
        if not self.handle or not self.k32.AssignProcessToJobObject(self.handle, int(process_handle)):
            raise OSError("JOB_OBJECT_UNAVAILABLE")

    def active(self) -> int:
        import ctypes

        class _Acct(ctypes.Structure):  # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
            _fields_ = [("u", ctypes.c_int64), ("k", ctypes.c_int64), ("pu", ctypes.c_int64), ("pk", ctypes.c_int64),
                        ("faults", ctypes.c_uint32), ("total", ctypes.c_uint32), ("active", ctypes.c_uint32), ("ended", ctypes.c_uint32)]
        info = _Acct()
        if not self.k32.QueryInformationJobObject(self.handle, 1, ctypes.byref(info), ctypes.sizeof(info), None):
            return -1
        return int(info.active)

    def terminate(self) -> bool:
        return bool(self.k32.TerminateJobObject(self.handle, 1))

    def close(self):
        with contextlib.suppress(Exception):
            self.k32.CloseHandle(self.handle)


class GroupPopen(subprocess.Popen):
    """每個 job 自成一個程序群組;terminate / kill 對整個群組;被訊號停掉後 wait() 會先把群組收乾淨才返回。"""

    def __init__(self, *args, **kwargs):
        if os.name == "nt":
            kwargs["creationflags"] = kwargs.get("creationflags", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200)
        elif "process_group" not in kwargs:
            kwargs.setdefault("start_new_session", True)
        super().__init__(*args, **kwargs)
        self.via_group_signalled = False
        self.via_group_state = "RUNNING"
        self._via_job = None
        if os.name == "nt":
            try:
                self._via_job = _WinJob(self._handle)
            except Exception:  # noqa: BLE001
                self._via_job = None
        self._via_pgid = None if os.name == "nt" else self.pid

    def _signal_group(self, sig) -> None:
        self.via_group_signalled = True
        if os.name == "nt":
            if self._via_job is not None and self._via_job.terminate():
                return
            with contextlib.suppress(Exception):
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
            return
        with contextlib.suppress(ProcessLookupError, PermissionError):
            os.killpg(self._via_pgid, sig)

    def terminate(self) -> None:
        self._signal_group(signal.SIGTERM)

    def kill(self) -> None:
        self._signal_group(getattr(signal, "SIGKILL", signal.SIGTERM))

    def _group_alive(self) -> bool:
        if os.name == "nt":
            return self._via_job is not None and self._via_job.active() > 0
        return _posix_group_alive(self._via_pgid)

    def reap_group(self) -> str:
        """群組收乾淨:寬限 → SIGKILL → 再等;回 REAPED / SURVIVORS。"""
        end = time.monotonic() + GROUP_GRACE_SECONDS
        while self._group_alive() and time.monotonic() < end:
            time.sleep(0.05)
        if self._group_alive():
            self._signal_group(getattr(signal, "SIGKILL", signal.SIGTERM))
            end = time.monotonic() + GROUP_REAP_SECONDS
            while self._group_alive() and time.monotonic() < end:
                time.sleep(0.05)
        self.via_group_state = "SURVIVORS" if self._group_alive() else "REAPED"
        if self._via_job is not None:
            self._via_job.close()
            self._via_job = None
        return self.via_group_state

    def wait(self, timeout=None):
        rc = super().wait(timeout)
        if self.via_group_signalled and self.via_group_state == "RUNNING":
            self.reap_group()
        return rc


class _SubprocessShim:
    """原件的 `subprocess` 名稱改指這裡:只換 Popen,其餘(run · DEVNULL · TimeoutExpired …)照真的 subprocess。"""
    Popen = GroupPopen

    def __getattr__(self, name):
        return getattr(subprocess, name)


# ───────────────────────── ② 租約:撞鎖可辨識 · 排程避開 ─────────────────────────
class LeaseBusy(BlockingIOError):
    """exclusive_resources 的租約被別人拿著(仍是 BlockingIOError,原件既有的 except 照接得到)。"""


def _wrap_file_lock(orig):
    @contextlib.contextmanager
    def file_lock(path):
        cm = orig(path)
        try:
            cm.__enter__()
        except BlockingIOError as exc:
            raise LeaseBusy(errno.EAGAIN, "LEASE_BUSY", str(path)) from exc
        except OSError as exc:  # Windows msvcrt.LK_NBLCK 撞鎖 = EACCES / EDEADLOCK
            if os.name == "nt" and exc.errno in (errno.EACCES, getattr(errno, "EDEADLOCK", 36)):
                raise LeaseBusy(errno.EAGAIN, "LEASE_BUSY", str(path)) from exc
            raise
        try:
            yield
        except BaseException:
            if not cm.__exit__(*sys.exc_info()):
                raise
        else:
            cm.__exit__(None, None, None)
    file_lock.__wrapped__ = orig
    file_lock.via_lease_busy = True
    return file_lock


def _make_dispatch(eng):
    """原件 dispatch_jobs 的同一份流程,只多兩件事:避開執行中 job 已租走的資源 · LeaseBusy 退避重排。"""
    import concurrent.futures

    def dispatch_jobs(config: dict, identifiers=None, quiet: bool = False) -> dict:
        cfg = eng.validate_config(config)
        root = Path(cfg["state_root"])
        eng.ensure_root(root)
        jobs = [eng.validate_job(j) for j in cfg["jobs"] if identifiers is None or j.get("id") in identifiers]
        if not jobs or identifiers and len(jobs) != len(set(identifiers)):
            raise ValueError("JOB_SELECTION_MISSING")
        by_id = {j["id"]: j for j in jobs}
        if len(by_id) != len(jobs):
            raise ValueError("JOB_ID_COLLISION")
        if any(dep not in by_id for j in jobs for dep in j.get("depends_on", [])):
            raise ValueError("DEPENDENCY_OUT_OF_SCOPE")
        profile = eng.dispatch_profile(cfg, eng.history(root))
        slots = profile["parallel_slots"]
        results, pending, active, peak = {}, set(by_id), {}, 0
        leased, retries, retry_at = set(), {}, {}
        res_of = {i: set(map(str, by_id[i].get("exclusive_resources", []))) for i in by_id}
        if profile["admission"] == "HOLD":
            return {"status": "HELD_RESOURCE", "jobs": {i: {"status": "HELD_RESOURCE"} for i in by_id}, "profile_used": profile,
                    "peak_children": 0, "native_acceptance": False}

        def deps_ok(i):
            return all(d in results and results[d]["status"] == "SUCCESS" for d in by_id[i].get("depends_on", []))

        with eng.file_lock(root / "dispatcher.lock"), concurrent.futures.ThreadPoolExecutor(max_workers=slots) as pool:
            while pending or active:
                now = time.monotonic()
                ready = sorted(i for i in pending if deps_ok(i))
                for identifier in ready:
                    if len(active) >= slots:
                        break
                    if retry_at.get(identifier, 0) > now or res_of[identifier] & leased:
                        continue
                    job = by_id[identifier]
                    future = pool.submit(eng.run_job, cfg, job, profile["batch_size"], job.get("timeout_seconds"), slots, quiet)
                    active[future] = identifier
                    pending.remove(identifier)
                    leased |= res_of[identifier]
                    peak = max(peak, len(active))
                for identifier in list(pending):
                    if any(d in results and results[d]["status"] != "SUCCESS" for d in by_id[identifier].get("depends_on", [])):
                        results[identifier] = {"id": identifier, "status": "SKIPPED_DEPENDENCY"}
                        pending.remove(identifier)
                backoff = [retry_at[i] for i in pending if retry_at.get(i, 0) > now]
                if active:
                    wait_for = max(0.0, min(backoff) - now) if backoff else None
                    done, _ = concurrent.futures.wait(active, timeout=wait_for, return_when=concurrent.futures.FIRST_COMPLETED)
                    for future in done:
                        identifier = active.pop(future)
                        leased -= res_of[identifier]
                        try:
                            results[identifier] = future.result()
                        except LeaseBusy:
                            retries[identifier] = retries.get(identifier, 0) + 1
                            if retries[identifier] > LEASE_RETRY_MAX:
                                results[identifier] = {"id": identifier, "status": "BLOCKED_LEASE", "reason": "LeaseBusy",
                                                       "lease_retries": retries[identifier] - 1}
                            else:
                                pending.add(identifier)
                                retry_at[identifier] = time.monotonic() + min(LEASE_BACKOFF_CAP, 0.25 * 2 ** (retries[identifier] - 1))
                        except Exception as exc:  # noqa: BLE001 — 同原件:單點失敗不阻斷其他流程
                            results[identifier] = {"id": identifier, "status": "BLOCKED", "reason": type(exc).__name__}
                elif pending:
                    if backoff:
                        time.sleep(min(LEASE_BACKOFF_CAP, max(0.0, min(backoff) - now)))
                    else:
                        for identifier in sorted(pending):
                            results[identifier] = {"id": identifier, "status": "BLOCKED_CYCLE"}
                        pending.clear()
        try:
            maintenance = eng.maintain(cfg) if cfg["auto_tune"] else {"status": "DISABLED"}
        except Exception as exc:  # noqa: BLE001
            maintenance = {"status": "DEGRADED", "reason": type(exc).__name__}
        result = {"schema": eng.SCHEMA, "status": "PASS" if all(r["status"] == "SUCCESS" for r in results.values()) else "DEGRADED",
                  "jobs": results, "profile_used": profile, "peak_children": peak,
                  "independent_pids": [r["pid"] for r in results.values() if r.get("pid")], "maintenance": maintenance,
                  "native_acceptance": False, "lease_retries": {k: v for k, v in retries.items() if v}}
        eng.atomic(root / "latest_dispatch.json", eng.encoded(result))
        return result
    dispatch_jobs.__wrapped__ = eng.dispatch_jobs
    return dispatch_jobs


def apply_fixes(eng):
    """在已載入的原件模組上換掉三個名字(只改行程內的屬性,原件檔不動)。重複套用不疊包。"""
    if getattr(eng, "VIA_TELEMETRY_FIXES", None):
        return eng.VIA_TELEMETRY_FIXES
    eng.subprocess = _SubprocessShim()
    eng.file_lock = _wrap_file_lock(eng.file_lock)
    eng.LeaseBusy = LeaseBusy
    eng.dispatch_jobs = _make_dispatch(eng)
    eng.VIA_TELEMETRY_FIXES = {"process_group": "OWNED_GROUP_REAPED_BEFORE_LEASE_RELEASE", "lease": "SCHEDULER_AWARE_REQUEUE",
                               "version": VERSION}
    return eng.VIA_TELEMETRY_FIXES


def load_engine():
    eng = PRIOR.load_engine()
    apply_fixes(eng)
    return eng


def run(argv, engine=None) -> int:
    return PRIOR.run(argv, engine=engine or load_engine())


# ───────────────────────── 自測 ─────────────────────────
_LAUNCHER = r"""
import subprocess, sys, time
w = subprocess.Popen([sys.executable, "-c", "import time,sys\nwhile True:\n open(sys.argv[1],'a').write('x');time.sleep(0.05)", sys.argv[1]])
open(sys.argv[2], "w").write(str(w.pid))
time.sleep(60)
"""


def _pid_alive(pid: int) -> bool:
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
        return stat[stat.rfind(")") + 2:].split()[0] != "Z"
    except OSError:
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False


def runner_selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    chk("① 加速器執行時真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    p = PRIOR.engine_path()
    want = PRIOR.manifest_sha(p.name)
    chk("② 原件 " + p.name + " 一位元都沒動(SHA-256 = 發布清冊)", bool(want) and want == PRIOR.sha_lf(p), want[:12])
    eng = load_engine()
    again = apply_fixes(eng)
    chk("③ 三個名字換好(subprocess.Popen = GroupPopen · file_lock 撞鎖丟 LeaseBusy · dispatch_jobs 新排程)· 重複套用不疊包",
        eng.subprocess.Popen is GroupPopen and eng.subprocess.DEVNULL == subprocess.DEVNULL
        and getattr(eng.file_lock, "via_lease_busy", False) and not getattr(eng.file_lock.__wrapped__, "via_lease_busy", False)
        and again is eng.VIA_TELEMETRY_FIXES and issubclass(LeaseBusy, BlockingIOError))
    with tempfile.TemporaryDirectory(prefix="via_telem101_") as td:
        t = Path(td)
        lock = t / "lease.lock"
        with eng.file_lock(lock):
            try:
                with eng.file_lock(lock):
                    busy = "NOT_RAISED"
            except LeaseBusy:
                busy = "LeaseBusy"
        with eng.file_lock(lock):
            free = "OK"
        chk("④ 撞鎖丟 LeaseBusy(仍是 BlockingIOError)· 放掉後拿得到 · 鎖內的例外照原樣往外丟",
            busy == "LeaseBusy" and free == "OK", busy)
        if os.name != "nt":
            cfg = eng.validate_config({"state_root": str(t / "state"), "sample_seconds": 0.05, "batch_rows": 8, "auto_tune": False})
            out, pidf = t / "worker.out", t / "worker.pid"
            job = {"id": "ORPHAN", "system": "VCGC", "argv": [sys.executable, "-c", _LAUNCHER, str(out), str(pidf)], "cwd": td,
                   "approved": True, "exclusive_resources": ["R"]}
            t0 = time.monotonic()
            res = eng.run_job(cfg, job, timeout=1.0, quiet=True)
            wpid = int(pidf.read_text()) if pidf.exists() else -1
            alive = _pid_alive(wpid) if wpid > 0 else True
            size1 = out.stat().st_size if out.exists() else -1
            time.sleep(0.4)
            size2 = out.stat().st_size if out.exists() else -1
            chk("⑤ 逾時:launcher 自己開的 worker 在 run_job 返回(= 租約放掉)前就被收掉 · 之後不再寫檔 · 狀態 TIMEOUT",
                res["status"] == "TIMEOUT" and wpid > 0 and not alive and size1 == size2 and size1 > 0,
                (res["status"], wpid, alive, size1, size2, round(time.monotonic() - t0, 2)))
            res_ok = eng.run_job(cfg, {"id": "PLAIN", "system": "VCGC", "argv": [sys.executable, "-c", "import sys;sys.exit(3)"],
                                       "cwd": td, "approved": True}, quiet=True)
            chk("⑥ 沒逾時的 job 照原件:結束碼原樣(3)· 不送群組訊號", res_ok["status"] == "FAILED" and res_ok["exit_code"] == 3, res_ok)
            code = ("import sys,time,pathlib;p=pathlib.Path(sys.argv[1]);p.write_text(p.read_text()+sys.argv[2]+'+') if p.exists() else p.write_text(sys.argv[2]+'+');"
                    "time.sleep(.3);p.write_text(p.read_text()+sys.argv[2]+'-')")
            trace = t / "trace.txt"
            jobs = [{"id": n, "system": "VCGC", "argv": [sys.executable, "-c", code, str(trace), n], "cwd": td, "approved": True,
                     "exclusive_resources": ["SHARED"]} for n in ("A", "B")]
            jobs.append({"id": "C", "system": "VCGC", "argv": [sys.executable, "-c", "pass"], "cwd": td, "approved": True, "depends_on": ["B"]})
            cfg2 = eng.validate_config({"state_root": str(t / "state2"), "sample_seconds": 0.05, "batch_rows": 8, "auto_tune": False, "jobs": jobs})
            orig_profile = eng.dispatch_profile
            eng.dispatch_profile = lambda c, rows: {**orig_profile(c, rows), "parallel_slots": 2, "admission": "ADMIT"}
            try:
                d = eng.dispatch_jobs(cfg2, quiet=True)
            finally:
                eng.dispatch_profile = orig_profile
            tr = trace.read_text() if trace.exists() else ""
            chk("⑦ 兩支共用一個資源的 job 都跑完(不再一支 BLOCKED)· 不重疊(A+A-B+B- 或反過來)· 依賴 B 的 C 也跑了",
                d["status"] == "PASS" and {k: v["status"] for k, v in d["jobs"].items()} == {"A": "SUCCESS", "B": "SUCCESS", "C": "SUCCESS"}
                and tr in ("A+A-B+B-", "B+B-A+A-"), (d["status"], {k: v.get("status") for k, v in d["jobs"].items()}, tr))
            held = t / "state3"
            cfg3 = eng.validate_config({"state_root": str(held), "sample_seconds": 0.05, "batch_rows": 8, "auto_tune": False,
                                        "jobs": [{"id": "X", "system": "VCGC", "argv": [sys.executable, "-c", "pass"], "cwd": td,
                                                  "approved": True, "exclusive_resources": ["EXT"]}]})
            eng.ensure_root(held)
            lease = held / "leases" / (eng.sha(b"EXT") + ".lock")
            import threading
            hold = threading.Event()

            def holder():
                with eng.file_lock(lease):
                    hold.set()
                    time.sleep(0.8)
            th = threading.Thread(target=holder)
            th.start()
            hold.wait(5)
            d3 = eng.dispatch_jobs(cfg3, quiet=True)
            th.join()
            chk("⑧ 租約被外面拿著:退避重排、等到放掉就跑(SUCCESS,不記終態 BLOCKED)· 重排次數照實記",
                d3["jobs"]["X"]["status"] == "SUCCESS" and d3.get("lease_retries", {}).get("X", 0) >= 1, (d3["jobs"], d3.get("lease_retries")))
        else:
            for n in ("⑤", "⑥", "⑦", "⑧"):
                print(f"  [SKIP] {n} 子行程群組實測只在 POSIX 自測(Windows 走 Job Object,另在主機驗)", flush=True)
    suite = HERE / "test_telemetry_autotuner_v0100.py"
    if suite.is_file():
        import io
        import unittest
        ts = importlib.util.spec_from_file_location("via_telem_suite_v0101", suite)
        tm = importlib.util.module_from_spec(ts)
        sys.modules[ts.name] = tm
        ts.loader.exec_module(tm)
        tm.e = load_engine()   # 原件的測試全部改打換過名字的引擎
        rr = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(unittest.defaultTestLoader.loadTestsFromModule(tm))
        chk("⑪ 原件自己的測試(%d 項)改打換過名字的引擎全過" % rr.testsRun,
            rr.testsRun > 0 and rr.wasSuccessful(), [str(x[0]) for x in rr.failures + rr.errors][:5])
    else:
        print("  [SKIP] ⑪ 原件測試檔不在", flush=True)
    chk("⑨ 換名字後原件檔仍一位元都沒動", want == PRIOR.sha_lf(p))
    src = Path(__file__).read_text(encoding="utf-8")
    names = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names}
    chk("⑩ 第 3 行標記 · 語法樹真的匯入 VIA_SuperAccel_Module · 本檔不出網",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "socket", "urllib.request", "http.client"} & names))
    good = all(ok)
    print("[計] " + TAG + " 本版 %d/%d · %s" % (sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--runner-selftest"]:
        return runner_selftest()
    return run(a)


if __name__ == "__main__":
    raise SystemExit(main())
