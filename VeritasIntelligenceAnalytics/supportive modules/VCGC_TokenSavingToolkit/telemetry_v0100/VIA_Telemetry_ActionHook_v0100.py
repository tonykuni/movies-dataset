#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VIA_Telemetry_ActionHook v0100 — 「修一次、所有動作自動掛上」:系統管理器的每個子步驟自動記錄時間與資源

操作員 2026-11-29:「建立一個引擎 如啟動任何動作 短引擎 修一次 啟動 等等動作自動掛上這個引擎 讀取這些動作所需的資源及時間儲存紀錄
  未來這些動作三個獨立流程同步進行 技術可以最佳化自動調校」→ 選「接上實際動作」。
引擎本體已在倉(VIA_Telemetry_AutoTuner_Engine_v0100 · PR #802,經 VIA_Telemetry_AccelRunner 尾版載入 = 含 #803 的兩個修正)。
本檔只做「接上」:一個系統的管理器尾版呼叫一次 install(本模組, 系統名),該管理器(含它整條前版鏈)之後用 subprocess
  開的每個子步驟(啟動 · 測試 · 擷取 · 引擎自測 …)都自動記一列:動作 ID · 耗時 · 子程序樹 CPU 秒 · RSS 峰值 · I/O · 結束碼。
  不改子步驟的任何行為:參數 · cwd · 環境 · stdout/stderr · 逾時 · 結束碼全照原樣(只在外面量);遙測任何失敗都吞掉(fail-open)。
  不存原始參數(只存指令雜湊與「腳本家族.動詞」形式的動作 ID);不存輸出、環境、金鑰。
  紀錄落在遙測引擎自己的 state root(預設 %LOCALAPPDATA%\VIA\TelemetryAutoTuner,不在倉內)。
  VIA_TELEMETRY_OFF=1 → 不掛(回 OFF)。引擎檔不在 → 不掛(回 ABSENT),管理器照常跑(系統獨立)。
這些紀錄就是遙測引擎 recommend / tune / dispatch_jobs(三流程)的歷史來源;本檔不改調參規則。
  python VIA_Telemetry_ActionHook_v0100.py report [--system VDF] [--top 15] [--json]   # 每個動作的次數 · P50/P95 耗時 · 峰值 RSS
  python VIA_Telemetry_ActionHook_v0100.py --selftest                                 # 零網路 · 只寫暫存夾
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
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import types
import uuid
from pathlib import Path

FAMILY = "VIA_Telemetry_ActionHook"
VERSION = "v0100"
TAG = FAMILY + " " + VERSION
HERE = Path(__file__).resolve().parent
RUNNER_GLOB = "VIA_Telemetry_AccelRunner_v*.py"
_VER_RX = re.compile(r"_v\d{3,4}$")
_SAFE_RX = re.compile(r"[^A-Za-z0-9_.:-]+")
_LOCK = threading.Lock()
_STATE = {"engine": None, "tele": None, "error": None, "config": None}


def _vnum(p: Path) -> int:
    m = re.search(r"_v(\d{4})\.py$", p.name)
    return int(m.group(1)) if m else -1


def load_engine():
    """遙測引擎(經 AccelRunner 尾版載入 → 含 #803 的程序群組 / 租約修正)。載不到 → None(並記原因)。"""
    with _LOCK:
        if _STATE["engine"] is not None or _STATE["error"]:
            return _STATE["engine"]
        try:
            runners = sorted(HERE.glob(RUNNER_GLOB), key=_vnum)
            if not runners:
                raise FileNotFoundError(RUNNER_GLOB)
            spec = importlib.util.spec_from_file_location("via_telemetry_hook_runner", runners[-1])
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _STATE["engine"] = mod.load_engine()
        except Exception as exc:  # noqa: BLE001 — 系統獨立:遙測缺席不擋管理器
            _STATE["error"] = f"{type(exc).__name__}: {exc}"[:200]
        return _STATE["engine"]


def _telemetry(config=None):
    eng = load_engine()
    if eng is None:
        return None
    with _LOCK:
        if _STATE["tele"] is None or (config is not None and config != _STATE["config"]):
            _STATE["tele"] = eng.TelemetryEngine(config)
            _STATE["config"] = config
        return _STATE["tele"]


def action_id(args) -> str:
    """argv → 「腳本家族.動詞」(去掉 _vNNNN;不含任何參數值)。字串命令 → 只取第一個字。"""
    if isinstance(args, (str, bytes)):
        args = [os.fsdecode(args).split(" ", 1)[0]]
    try:
        argv = [os.fsdecode(a) for a in args]
    except TypeError:
        return "unknown"
    if not argv:
        return "unknown"
    stem, rest = None, []
    for i, a in enumerate(argv):
        if a == "-m" and i + 1 < len(argv):
            stem, rest = argv[i + 1].split(".")[-1], argv[i + 2:]
            break
        if a.lower().endswith(".py"):
            stem, rest = Path(a).stem, argv[i + 1:]
            break
    if stem is None:
        stem, rest = Path(argv[0]).stem, argv[1:]
    stem = _VER_RX.sub("", stem)
    first = next((r for r in rest if r and not r.startswith("-")), "")
    verb = first if re.fullmatch(r"[a-z][a-z-]{0,23}", first) else ""   # 只收第一個位置參數、且是小寫動詞字形(代號 / 路徑 / 金鑰不收)
    out = _SAFE_RX.sub("_", stem + ("." + verb if verb else ""))[:120]
    return out or "unknown"


def _cmd_sha(args, cwd) -> str:
    try:
        raw = json.dumps([os.fsdecode(a) for a in args] if not isinstance(args, (str, bytes)) else os.fsdecode(args),
                         ensure_ascii=False) + "|" + str(cwd or "")
    except TypeError:
        raw = repr(args)
    return hashlib.sha256(raw.encode("utf-8", "replace")).hexdigest()


def _make_popen(system: str, config=None):
    class RecordingPopen(subprocess.Popen):
        """原樣的 subprocess.Popen,只在外面量:啟動時開採樣,結束(wait / poll / communicate)時記一列。"""

        def __init__(self, args, *a, **k):
            self._via_t0 = time.perf_counter()
            self._via_started = _dt.datetime.now(_dt.timezone.utc).isoformat()
            self._via_action = action_id(args)
            self._via_sha = _cmd_sha(args, k.get("cwd"))
            self._via_done = False
            self._via_sampler = None
            super().__init__(args, *a, **k)
            with contextlib.suppress(Exception):
                eng = load_engine()
                if eng is not None:
                    self._via_sampler = eng.ProcessSampler(self.pid, eng.DEFAULT_SAMPLE_SECONDS, include_children=True)
                    self._via_sampler.begin(self._via_action)

        def _via_finish(self):
            if self._via_done or self.returncode is None:
                return
            self._via_done = True
            metrics = {}
            with contextlib.suppress(Exception):
                if self._via_sampler is not None:
                    metrics = self._via_sampler.end(self._via_action)
                    self._via_sampler.close()
            with contextlib.suppress(Exception):
                tele = _telemetry(config)
                eng = load_engine()
                if tele is None or eng is None:
                    return
                rc = self.returncode
                event = {"schema": eng.SCHEMA, "event_id": uuid.uuid4().hex, "action": self._via_action, "system": system,
                         "started_utc": self._via_started, "duration_ms": max(0.0, (time.perf_counter() - self._via_t0) * 1000),
                         "status": "SUCCESS" if rc == 0 else "FAILED", "error_type": None if rc == 0 else "NONZERO_EXIT",
                         "work_units": 1, "batch_size": 1, "pid": self.pid, "concurrency": 1, "mode": "subprocess",
                         "command_sha256": self._via_sha, "exit_code": rc, "sensor": "UNAVAILABLE", **metrics}
                event["metric_scope"] = metrics.get("metric_scope", "OBSERVED_PROCESS_TREE")
                tele.record(event, True)
                _STATS[system] = _STATS.get(system, 0) + 1

        def wait(self, timeout=None):
            rc = super().wait(timeout)
            self._via_finish()
            return rc

        def poll(self):
            rc = super().poll()
            if rc is not None:
                self._via_finish()
            return rc

    RecordingPopen.via_system = system
    return RecordingPopen


_STATS: dict = {}


class _SubprocessShim(types.ModuleType):
    """管理器模組裡的 `subprocess` 改指這裡:Popen / run / call / check_call / check_output 改走 RecordingPopen,其餘照真的。"""

    def __init__(self, system: str, config=None):
        super().__init__("subprocess")
        self.via_system = system
        self.Popen = _make_popen(system, config)

    def __getattr__(self, name):
        return getattr(subprocess, name)

    def run(self, *popenargs, input=None, capture_output=False, timeout=None, check=False, **kwargs):  # noqa: A002 — 同 stdlib
        if input is not None:
            if kwargs.get("stdin") is not None:
                raise ValueError("stdin and input arguments may not both be used.")
            kwargs["stdin"] = subprocess.PIPE
        if capture_output:
            if kwargs.get("stdout") is not None or kwargs.get("stderr") is not None:
                raise ValueError("stdout and stderr arguments may not be used with capture_output.")
            kwargs["stdout"] = subprocess.PIPE
            kwargs["stderr"] = subprocess.PIPE
        with self.Popen(*popenargs, **kwargs) as process:
            try:
                stdout, stderr = process.communicate(input, timeout=timeout)
            except subprocess.TimeoutExpired as exc:
                process.kill()
                if os.name == "nt":
                    exc.stdout, exc.stderr = process.communicate()
                else:
                    process.wait()
                raise
            except BaseException:
                process.kill()
                raise
            retcode = process.poll()
            if check and retcode:
                raise subprocess.CalledProcessError(retcode, process.args, output=stdout, stderr=stderr)
        return subprocess.CompletedProcess(process.args, retcode, stdout, stderr)

    def call(self, *popenargs, timeout=None, **kwargs):
        with self.Popen(*popenargs, **kwargs) as p:
            try:
                return p.wait(timeout=timeout)
            except BaseException:
                p.kill()
                raise

    def check_call(self, *popenargs, **kwargs):
        rc = self.call(*popenargs, **kwargs)
        if rc:
            cmd = kwargs.get("args") or (popenargs[0] if popenargs else None)
            raise subprocess.CalledProcessError(rc, cmd)
        return 0

    def check_output(self, *popenargs, timeout=None, **kwargs):
        for kw in ("stdout", "check"):
            if kw in kwargs:
                raise ValueError(kw + " argument not allowed, it will be overridden.")
        return self.run(*popenargs, stdout=subprocess.PIPE, timeout=timeout, check=True, **kwargs).stdout


def _patch_defaults(g: dict, shim) -> int:
    """函式的預設參數若綁著真的 subprocess.Popen / run …(例:def run_steps(..., popen=subprocess.Popen))→ 換成記錄版。"""
    real = {id(getattr(subprocess, n)): n for n in ("Popen", "run", "call", "check_call", "check_output")}
    n = 0
    for v in list(g.values()):
        if not isinstance(v, types.FunctionType):
            continue
        if v.__defaults__ and any(id(d) in real for d in v.__defaults__):
            v.__defaults__ = tuple(getattr(shim, real[id(d)]) if id(d) in real else d for d in v.__defaults__)
            n += 1
        if v.__kwdefaults__ and any(id(d) in real for d in v.__kwdefaults__.values()):
            v.__kwdefaults__ = {k: (getattr(shim, real[id(d)]) if id(d) in real else d) for k, d in v.__kwdefaults__.items()}
            n += 1
    return n


def install(module, system: str, family_prefix: str | None = None, config=None) -> dict:
    """把 module 以及它經全域變數連到的同家族前版模組的 `subprocess` 換成 shim(只改行程內的屬性,檔案不動)。重複呼叫不疊包。"""
    receipt = {"system": system, "version": VERSION, "patched": 0, "state": "ON"}
    if os.environ.get("VIA_TELEMETRY_OFF") == "1":
        receipt["state"] = "OFF"
        return receipt
    if load_engine() is None:
        receipt.update(state="ABSENT", reason=_STATE["error"])
        return receipt
    prefix = family_prefix or re.sub(r"_v\d+$", "", Path(getattr(module, "__file__", "") or "x").stem)
    shim = _SubprocessShim(system, config)
    real = {id(getattr(subprocess, n)): n for n in ("Popen", "run", "call", "check_call", "check_output")}
    seen, stack = set(), [module]
    while stack:
        m = stack.pop()
        if id(m) in seen:
            continue
        seen.add(id(m))
        g = getattr(m, "__dict__", {})
        hit = False
        for name, val in list(g.items()):              # 以模組本身(身分)找,不靠名字:import subprocess as _sy_subprocess 也換
            if val is subprocess:
                setattr(m, name, shim)
                hit = True
            elif id(val) in real:                       # from subprocess import Popen / run … 綁成全域的名字也換
                setattr(m, name, getattr(shim, real[id(val)]))
                hit = True
        if hit:
            receipt["patched"] += 1
        receipt["defaults"] = receipt.get("defaults", 0) + _patch_defaults(g, shim)
        for v in list(g.values()):
            if isinstance(v, types.ModuleType) and not isinstance(v, _SubprocessShim) \
                    and Path(getattr(v, "__file__", "") or "x").name.startswith(prefix):
                stack.append(v)
    return receipt


def report(system: str | None = None, top: int = 15, config=None) -> dict:
    """遙測歷史 → 每個動作:次數 · 成功 · P50 / P95 耗時(ms)· 峰值 RSS(MB)· CPU 秒中位數。"""
    eng = load_engine()
    if eng is None:
        return {"state": "ABSENT", "reason": _STATE["error"], "actions": []}
    if config is None and _STATE["tele"] is not None:   # 同一行程裡正在寫的那個 state root(自測暫存夾也對得上)
        config = {"state_root": _STATE["tele"].cfg["state_root"]}
    cfg = eng.validate_config(config)
    rows = [r for r in eng.history(Path(cfg["state_root"])) if system is None or r.get("system") == system]
    by: dict = {}
    for r in rows:
        by.setdefault((r.get("system"), r.get("action")), []).append(r)

    def q(vals, p):
        vals = sorted(v for v in vals if isinstance(v, (int, float)))
        return round(vals[min(len(vals) - 1, int(p * (len(vals) - 1) + 0.5))], 1) if vals else None
    out = []
    for (sysn, act), rs in by.items():
        out.append({"system": sysn, "action": act, "runs": len(rs), "ok": sum(r.get("status") == "SUCCESS" for r in rs),
                    "p50_ms": q([r.get("duration_ms") for r in rs], 0.5), "p95_ms": q([r.get("duration_ms") for r in rs], 0.95),
                    "peak_rss_mb": q([r.get("observed_peak_rss_mb") for r in rs], 1.0),
                    "cpu_s_p50": q([r.get("process_cpu_s") for r in rs], 0.5)})
    out.sort(key=lambda d: -(d["p95_ms"] or 0))
    return {"state": "ON", "state_root": cfg["state_root"], "events": len(rows), "actions": out[:max(1, top)]}


def print_report(rep: dict) -> None:
    if rep["state"] != "ON":
        print(f"[{TAG}] 遙測引擎不在({rep.get('reason')})· 沒有紀錄可列")
        return
    print(f"[{TAG}] 遙測紀錄 {rep['events']} 列 · 依 P95 耗時排序(state root:{rep['state_root']})")
    print(f"  {'系統':<5} {'動作':<44} {'次':>4} {'成':>4} {'P50 ms':>9} {'P95 ms':>9} {'峰值MB':>8} {'CPU s':>7}")
    for d in rep["actions"]:
        print(f"  {str(d['system']):<5} {str(d['action'])[:44]:<44} {d['runs']:>4} {d['ok']:>4} {str(d['p50_ms']):>9} "
              f"{str(d['p95_ms']):>9} {str(d['peak_rss_mb']):>8} {str(d['cpu_s_p50']):>7}")


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    chk("① 加速器執行時真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    eng = load_engine()
    chk("② 遙測引擎經 AccelRunner 尾版載入(含程序群組 / 租約修正)", eng is not None and getattr(eng, "VIA_TELEMETRY_FIXES", None), _STATE["error"])
    cases = {("python", "X/VDF_SystemManager_v0212.py", "vv", "--json"): "VDF_SystemManager.vv",
             ("py", "-m", "pkg.tool", "scan", "--x", "1"): "tool.scan",
             ("C:/bin/git.exe", "status", "--short"): "git.status",
             ("python", "a_v0101.py", "--selftest"): "a",
             ("python", "e.py", "2330", "secret-token-xyz"): "e"}
    got = {k: action_id(list(k)) for k in cases}
    chk("③ 動作 ID = 腳本家族.動詞(去版號 · 不收參數值:代號 / 金鑰都不進 ID)", got == {k: v for k, v in cases.items()}, got)
    with tempfile.TemporaryDirectory(prefix="via_tele_hook_") as td:
        cfg = eng.validate_config({"state_root": str(Path(td) / "state"), "sample_seconds": 0.05}) if eng else None
        fake = types.ModuleType("Fake_v0102")
        fake.__file__ = str(Path(td) / "Fake_v0102.py")
        fake.subprocess = subprocess
        prior = types.ModuleType("Fake_v0101")
        prior.__file__ = str(Path(td) / "Fake_v0101.py")
        prior.subprocess = subprocess
        fake.PRIOR = prior
        other = types.ModuleType("Other_v0100")
        other.__file__ = str(Path(td) / "Other_v0100.py")
        other.subprocess = subprocess
        fake.OTHER = other
        exec("import subprocess\ndef steps(cmd, popen=subprocess.Popen):\n    p = popen(cmd)\n    while p.poll() is None:\n        pass\n    return p.returncode\n", prior.__dict__)
        prior._sy_subprocess = subprocess
        prior.P = subprocess.Popen
        rec = install(fake, "VCGC", config=cfg)
        again = install(fake, "VCGC", config=cfg)
        srec = prior.steps([sys.executable, "-c", "pass"])
        chk("④ 掛上整條前版鏈(本版 + PRIOR)· 別名(_sy_subprocess)· from-import 的 Popen · 預設參數綁著的 Popen 都換 · 別家族不動 · 重複呼叫不疊包",
            rec["patched"] == 2 and rec.get("defaults") == 1 and srec == 0 and again["patched"] == 0
            and isinstance(prior._sy_subprocess, _SubprocessShim) and getattr(prior.P, "__name__", "") == "RecordingPopen" and isinstance(prior.subprocess, _SubprocessShim)
            and other.subprocess is subprocess, (rec, again))
        code = "import sys;print('out-ok');sys.stderr.write('err-ok');sys.exit(3)"
        real = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        hooked = fake.subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
        chk("⑤ run:結束碼 · stdout · stderr 跟原生 subprocess 一字不差",
            (hooked.returncode, hooked.stdout, hooked.stderr) == (real.returncode, real.stdout, real.stderr), (hooked, real))
        out = prior.subprocess.check_output([sys.executable, "-c", "print(41+1)"], text=True)
        p = fake.subprocess.Popen([sys.executable, "-c", "import time;x=bytearray(30*1024*1024);time.sleep(0.4)"])
        prc = p.wait()
        try:
            fake.subprocess.run([sys.executable, "-c", "import time;time.sleep(5)"], timeout=0.3)
            to = "NO_TIMEOUT"
        except subprocess.TimeoutExpired:
            to = "TimeoutExpired"
        chk("⑥ check_output / Popen.wait / 逾時例外 照原生行為", out.strip() == "42" and prc == 0 and to == "TimeoutExpired", (out, prc, to))
        rep = report("VCGC", config=cfg)
        acts = {d["action"]: d for d in rep["actions"]}
        has_ps = eng.optional("psutil") is not None
        mem = next((d for d in rep["actions"] if d["runs"] >= 1 and (d["peak_rss_mb"] or 0) >= 30), None)
        chk("⑦ 每個子步驟都記一列:耗時 · 結束碼 · " + ("子程序 RSS 峰值(30MB 那支量得到)" if has_ps else "RSS 沒量(這台沒裝 psutil → 照實空著,不補 0)"),
            rep["events"] >= 4 and all(d["p95_ms"] is not None for d in rep["actions"])
            and (mem is not None if has_ps else all(d["peak_rss_mb"] is None for d in rep["actions"])), (rep["events"], acts))
        spool = " ".join(p.read_text(encoding="utf-8", errors="replace") for p in (Path(td) / "state").rglob("*.jsonl"))
        chk("⑧ 紀錄裡沒有原始參數 · 沒有輸出(只有動作 ID 與指令雜湊)",
            spool and "out-ok" not in spool and "err-ok" not in spool and "41+1" not in spool and "command_sha256" in spool)
        broken = types.ModuleType("Brk_v0100")
        broken.__file__ = str(Path(td) / "Brk_v0100.py")
        broken.subprocess = subprocess
        install(broken, "VDF", config=cfg)
        tele = _telemetry(cfg)
        orig = tele.record
        tele.record = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("disk full"))
        try:
            r2 = broken.subprocess.run([sys.executable, "-c", "print('still')"], capture_output=True, text=True)
        finally:
            tele.record = orig
        chk("⑨ 遙測寫入失敗 → 子步驟結果照舊(fail-open)", r2.returncode == 0 and r2.stdout.strip() == "still", r2)
        os.environ["VIA_TELEMETRY_OFF"] = "1"
        try:
            off = types.ModuleType("Off_v0100")
            off.__file__ = str(Path(td) / "Off_v0100.py")
            off.subprocess = subprocess
            r3 = install(off, "VDF", config=cfg)
        finally:
            os.environ.pop("VIA_TELEMETRY_OFF", None)
        chk("⑩ VIA_TELEMETRY_OFF=1 → 不掛(OFF)", r3["state"] == "OFF" and off.subprocess is subprocess, r3)
    src = Path(__file__).read_text(encoding="utf-8")
    names = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names}
    chk("⑪ 第 3 行標記 · 語法樹真的匯入 VIA_SuperAccel_Module · 本檔不出網",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "socket", "urllib.request", "http.client"} & names))
    good = all(ok)
    print("[計] " + TAG + " 本版 %d/%d · %s" % (sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    if a[:1] == ["report"]:
        sysn = a[a.index("--system") + 1] if "--system" in a else None
        top = int(a[a.index("--top") + 1]) if "--top" in a else 15
        rep = report(sysn, top)
        if "--json" in a:
            print(json.dumps(rep, ensure_ascii=False, indent=1))
        else:
            print_report(rep)
        return 0 if rep["state"] == "ON" else 2
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
