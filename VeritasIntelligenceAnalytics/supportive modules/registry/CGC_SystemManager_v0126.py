#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_SystemManager v0126 — 薄尾(v0125 以前一字不動):VCGC 每個動作自動掛上遙測(時間 · 資源)+ telemetry 動詞

操作員 2026-11-29:「建立一個引擎 如啟動任何動作 … 修一次 … 動作自動掛上這個引擎 讀取這些動作所需的資源及時間儲存紀錄」
  → 選「接上實際動作」;「全部授權依序完成 VCGC 工具整合串聯啟動測試功能無誤」。
本版在載入時呼叫一次 VIA_Telemetry_ActionHook 尾版的 install(本檔, "VCGC"):
  整條前版鏈(v0125 → … )用 subprocess 開的每個子步驟(launch 的 token · 各道 · overview · 測試 …)自動記一列
  動作 ID · 耗時 · 子程序樹 CPU 秒 · RSS 峰值 · I/O · 結束碼(子步驟的參數 · 輸出 · 逾時 · 結束碼全照原樣)。
  遙測檔不在 / VIA_TELEMETRY_OFF=1 → 不掛,其餘照 v0125(系統獨立:VCGC 不因遙測缺席而停)。
新動詞:telemetry [--system VCGC|VDF|…] [--top N] [--json]  → 每個動作的次數 · P50 / P95 耗時 · 峰值 RSS(唯讀)。
其餘動詞原樣轉交 v0125。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
try:
    import os as _sa_os
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_hit = None
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.append(_sa_Path(_sa_os.environ["VIA_REPO"]).resolve())
    for _sa_r in _sa_roots:
        for _sa_q in (_sa_r, *_sa_r.parents):
            for _sa_c in (_sa_q / "supportive modules", _sa_q / "VeritasIntelligenceAnalytics" / "supportive modules"):
                if (_sa_c / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit:
                break
        if _sa_hit:
            break
    if _sa_hit and str(_sa_hit) not in _sa_sys.path:
        _sa_sys.path.insert(0, str(_sa_hit))
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席時照樣載得起來
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_SystemManager"
VERSION = "v0126"
TAG = f"{_STEM} {VERSION}"
HOOK_DIR = HERE.parent / "VCGC_TokenSavingToolkit" / "telemetry_v0100"
HOOK_GLOB = "VIA_Telemetry_ActionHook_v*.py"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


_BELOW = [p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)]
if not _BELOW:   # 放錯倉:照實停,不丟例外(同 v0122)
    print(f"[RED] {HERE} 沒有 {_STEM} 前版;這份不是主工作倉。", flush=True)
    raise SystemExit(3)
PRIOR_PATH = max(_BELOW, key=_vnum)
_spec = importlib.util.spec_from_file_location(f"cgc_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _load_hook():
    """VIA_Telemetry_ActionHook 尾版(VCGC 工具包)。不在 / 載不起來 → None(管理器照常)。"""
    try:
        hits = sorted(HOOK_DIR.glob(HOOK_GLOB), key=_vnum)
        if not hits:
            return None
        spec = importlib.util.spec_from_file_location("cgc_telemetry_hook", hits[-1])
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:  # noqa: BLE001 — 遙測缺席不擋 VCGC
        return None


HOOK = _load_hook()
TELEMETRY = HOOK.install(sys.modules[__name__], "VCGC", family_prefix=_STEM) if HOOK else {"state": "ABSENT", "patched": 0}


def telemetry(argv: list) -> int:
    if HOOK is None:
        print(f"[{TAG}] [GRAY] 遙測掛鉤不在({HOOK_DIR.name}/{HOOK_GLOB})· 沒有紀錄可列", flush=True)
        return 2
    sysn = argv[argv.index("--system") + 1] if "--system" in argv else None
    top = int(argv[argv.index("--top") + 1]) if "--top" in argv else 15
    rep = HOOK.report(sysn, top)
    if "--json" in argv:
        print(json.dumps({**rep, "hook": TELEMETRY}, ensure_ascii=False, indent=1))
    else:
        print(f"[{TAG}] 遙測掛鉤 {TELEMETRY.get('state')} · 掛上 {TELEMETRY.get('patched')} 層", flush=True)
        HOOK.print_report(rep)
    return 0 if rep.get("state") == "ON" else 2


_LAUNCH_HOME = PRIOR._LAUNCH_HOME          # v0124(launch 的收據 version / 標籤讀這一層的全域;v0125 已改寫成 v0125)


def install() -> None:
    _LAUNCH_HOME.VERSION = VERSION
    _LAUNCH_HOME.TAG = TAG


install()


def launch(argv: list, **kw) -> int:
    kw.setdefault("self_file", Path(__file__).resolve())
    return PRIOR.launch(argv, **kw)


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        return selftest()
    if a[:1] == ["telemetry"]:
        return telemetry(a[1:])
    if a[:1] == ["launch"]:
        return launch(a[1:])
    return PRIOR.main()


def selftest() -> int:
    """整個自測期間遙測寫到暫存夾(自測不寫本機真的遙測紀錄)。"""
    if HOOK is None or HOOK.load_engine() is None:
        return _selftest()
    with tempfile.TemporaryDirectory(prefix="cgc126_all_") as td:
        eng = HOOK.load_engine()
        saved = dict(HOOK._STATE)
        HOOK._STATE["tele"] = eng.TelemetryEngine(eng.validate_config({"state_root": str(Path(td) / "state")}))
        HOOK._STATE["config"] = None
        try:
            return _selftest()
        finally:
            HOOK._STATE.update(saved)


def _selftest() -> int:
    ok, bad = [], []

    def chk(name, cond, note=""):
        (ok if cond else bad).append(name)
        print(("  [OK] " if cond else "  [NG] ") + name + (f" · {note}" if note and not cond else ""), flush=True)

    chk("① 加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    below = [p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)]
    chk("② 前版經 glob 載入(本檔之下最大的一版)", PRIOR_PATH == max(below, key=_vnum), PRIOR_PATH.name)
    chain, m = [], PRIOR
    while m is not None:
        chain.append(m)
        m = vars(m).get("PRIOR")
    with_sub = [x for x in chain if "subprocess" in vars(x)]
    shimmed = [x for x in with_sub if type(vars(x)["subprocess"]).__name__ == "_SubprocessShim"]
    chk("③ 遙測掛上整條前版鏈:每一層的 subprocess 都換成記錄版(本層 + %d 層前版)" % len(with_sub),
        HOOK is not None and TELEMETRY.get("state") == "ON" and shimmed == with_sub and len(with_sub) >= 2,
        (TELEMETRY, len(with_sub), len(shimmed)))
    with tempfile.TemporaryDirectory(prefix="cgc126_") as td:
        eng = HOOK.load_engine()
        cfg = eng.validate_config({"state_root": str(Path(td) / "state"), "sample_seconds": 0.05})
        saved = dict(HOOK._STATE)
        HOOK._STATE["tele"], HOOK._STATE["config"] = eng.TelemetryEngine(cfg), None
        try:
            layer = with_sub[-1]
            probe = Path(td) / "VCGC_Probe_v0100.py"
            probe.write_text("import sys;print('probe-out');sys.exit(0 if sys.argv[1:2]==['scan'] else 4)\n", encoding="utf-8")
            r1 = layer.subprocess.run([sys.executable, str(probe), "scan", "--x"], capture_output=True, text=True)
            r2 = layer.subprocess.run([sys.executable, str(probe), "fix"], capture_output=True, text=True)
            rep = HOOK.report("VCGC", config=cfg)
        finally:
            HOOK._STATE.update(saved)
        acts = {d["action"]: d for d in rep.get("actions", [])}
        chk("④ 最舊那層開的子步驟也自動記錄:VCGC_Probe.scan 成功 · VCGC_Probe.fix 失敗(結束碼原樣 0 / 4 · 輸出原樣)",
            r1.returncode == 0 and r2.returncode == 4 and r1.stdout.strip() == "probe-out"
            and acts.get("VCGC_Probe.scan", {}).get("ok") == 1 and acts.get("VCGC_Probe.fix", {}).get("ok") == 0, acts)
    rs = next((x for x in chain if "run_steps" in vars(x)), None)
    dflt = [d for d in (rs.run_steps.__defaults__ or ()) if callable(d)] if rs else []
    chk("⑧ launch 的 run_steps(popen=subprocess.Popen)預設參數也換成記錄版(各道步驟才記得到)",
        bool(dflt) and all(getattr(d, "__name__", "") == "RecordingPopen" for d in dflt if isinstance(d, type)), dflt)
    pl = subprocess.run([sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "launch", "--plan", "--plain"], capture_output=True,
                        text=True, encoding="utf-8", errors="replace", env=dict(os.environ, VIA_FROM_VCGC="YES"), timeout=300)
    chk("⑨ 入口:launch 走本版(--plan · rc 0 · 收據標籤 v0126 · 不寫檔)", pl.returncode == 0 and TAG in pl.stdout, pl.stdout[-200:])
    env = dict(os.environ, VIA_FROM_VCGC="YES", VIA_TELEMETRY_OFF="1", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, env=env, timeout=600)
    tail = (r.stdout.strip().splitlines() or [""])[-1]
    chk("⑤ 直接前版自測(乾淨子行程)rc 0 · " + tail[:60], r.returncode == 0, tail)
    with tempfile.TemporaryDirectory(prefix="cgc126b_") as td:
        env2 = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1", LOCALAPPDATA=td, TMPDIR=td)
        r = subprocess.run([sys.executable, str(Path(__file__).resolve()), "telemetry", "--json"], capture_output=True,
                           text=True, env=env2, timeout=120)
        try:
            j = json.loads(r.stdout)
        except ValueError:
            j = {}
        chk("⑥ telemetry 動詞:唯讀列表(空的 state root 也回 ON · 0 列)", r.returncode == 0 and j.get("state") == "ON"
            and j.get("hook", {}).get("state") == "ON", (r.returncode, r.stdout[-200:], r.stderr[-200:]))
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑦ 第 3 行標記 · 語法樹真匯入", src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "import VIA_SuperAccel_Module" in src)
    print(f"{TAG} selftest {len(ok)}/{len(ok) + len(bad)}", flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
