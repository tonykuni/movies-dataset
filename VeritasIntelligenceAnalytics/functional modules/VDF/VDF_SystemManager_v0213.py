#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF SystemManager v0213 — 薄尾(v0212 以前一字不動):VDF 每個動作自動掛上遙測(時間 · 資源)+ telemetry 動詞

操作員 2026-11-29:「建立一個引擎 如啟動任何動作 … 修一次 … 動作自動掛上這個引擎 讀取這些動作所需的資源及時間儲存紀錄」
  → 選「接上實際動作」;「全部授權依序完成 … VDF 實測輸出檢視 速度夠快」。
本版載入時呼叫一次 VIA_Telemetry_ActionHook 尾版的 install(本檔, "VDF", family_prefix="VDF_"):
  整條前版鏈(v0212 → … → v0073)以及它們經全域變數連到的 VDF_* 模組,用 subprocess 開的每個子步驟
  (hostrun 每一步 · vv 每支引擎自測 · etfhist · 擷取)自動記一列:動作 ID · 耗時 · 子程序樹 CPU 秒 · RSS 峰值 · I/O · 結束碼。
  子步驟的參數 · cwd · 環境(含 v0212 的閘規則)· 輸出 · 逾時 · 結束碼全照原樣;遙測任何失敗都吞掉。
  不存原始參數(只存指令雜湊與「腳本家族.動詞」);紀錄落在遙測引擎的 state root(本機 LOCALAPPDATA,不入倉、不入湖)。
  掛鉤是 VCGC 工具包的檔(唯讀借用,有退路):不在 / 載不起來 / VIA_TELEMETRY_OFF=1 → 不掛,VDF 照 v0212 跑(系統獨立)。
  已知限制:stream() 逾時砍掉的那一步沒有 wait,不會記到(照實,不補)。
新動詞:telemetry [--system VDF] [--top N] [--json] → 每個動作的次數 · P50 / P95 耗時 · 峰值 RSS(唯讀)。
其餘動詞原樣轉交 v0212。不碰 TA-Lib · 不改別的系統的檔。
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

# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(VDF 全導入令;惰性載入=import 時零網路、零行為變更) =====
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
except Exception:  # noqa: BLE001
    VIA_NET_TOOL_PATH = None
# ===== [VIA:NET-BRIDGE:END] =====

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0213"
STEM = "VDF_SystemManager"
TAG = f"VDF_SystemManager {VERSION}"
HERE = Path(__file__).resolve().parent
HOOK_GLOB = "VIA_Telemetry_ActionHook_v*.py"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0212
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _hook_dir() -> Path | None:
    for q in (HERE, *HERE.parents):
        d = q / "supportive modules" / "VCGC_TokenSavingToolkit" / "telemetry_v0100"
        if d.is_dir():
            return d
    return None


def _load_hook():
    """VCGC 工具包的遙測掛鉤尾版(唯讀借用)。不在 / 載不起來 → None(VDF 照常)。"""
    try:
        d = _hook_dir()
        hits = sorted(d.glob(HOOK_GLOB), key=_vnum) if d else []
        if not hits:
            return None
        spec = importlib.util.spec_from_file_location("vdf_telemetry_hook", hits[-1])
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:  # noqa: BLE001 — 系統獨立:遙測缺席不擋 VDF
        return None


HOOK = _load_hook()
TELEMETRY = HOOK.install(sys.modules[__name__], "VDF", family_prefix="VDF_") if HOOK else {"state": "ABSENT", "patched": 0}


_PLAN_PRIOR = PRIOR.V208.plan_steps          # 目前掛著的(v0212 的 plan_steps)


def plan_steps(args: list) -> list:
    """hostrun 的步驟裡,呼叫「本管理器前版檔」的步(vv · wins · tidy · outputs …)改用本檔跑:子行程裡也掛著遙測,
    vv 每支引擎的自測才各記一列。動詞 · 參數 · 逾時照前版;本檔對這些動詞一律轉交 v0212(行為不變)。"""
    steps = _PLAN_PRIOR(args)
    me = str(Path(__file__).resolve())
    out = []
    for s in steps:
        cmd = s[1]
        if cmd and len(cmd) > 1 and re.fullmatch(STEM + r"_v\d{4}\.py", Path(str(cmd[1])).name) \
                and 0 <= _vnum(cmd[1]) < _vnum(__file__):
            cmd = [cmd[0], me, *cmd[2:]]
        out.append((s[0], cmd, *s[2:]))
    return out


def install():
    PRIOR.V208.plan_steps = plan_steps


def uninstall():
    PRIOR.V208.plan_steps = _PLAN_PRIOR


install()


def telemetry(argv: list) -> int:
    if HOOK is None:
        print(f"[{TAG}] [GRAY] 遙測掛鉤不在(VCGC_TokenSavingToolkit/telemetry_v0100/{HOOK_GLOB})· 沒有紀錄可列", flush=True)
        return 2
    sysn = argv[argv.index("--system") + 1] if "--system" in argv else "VDF"
    top = int(argv[argv.index("--top") + 1]) if "--top" in argv else 15
    rep = HOOK.report(sysn, top)
    if "--json" in argv:
        print(json.dumps({**rep, "hook": TELEMETRY}, ensure_ascii=False, indent=1))
    else:
        print(f"[{TAG}] 遙測掛鉤 {TELEMETRY.get('state')} · 掛上 {TELEMETRY.get('patched')} 層", flush=True)
        HOOK.print_report(rep)
    return 0 if rep.get("state") == "ON" else 2


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["telemetry"]:
        return telemetry(a[1:])
    return PRIOR.main(a)


def selftest() -> int:
    """整個自測期間遙測寫到暫存夾(自測不寫本機真的遙測紀錄)。"""
    if HOOK is None or HOOK.load_engine() is None:
        return _selftest()
    with tempfile.TemporaryDirectory(prefix="vdf213_all_") as td:
        eng = HOOK.load_engine()
        saved = dict(HOOK._STATE)
        HOOK._STATE["tele"] = eng.TelemetryEngine(eng.validate_config({"state_root": str(Path(td) / "state"), "sample_seconds": 0.05}))
        HOOK._STATE["config"] = None
        try:
            return _selftest()
        finally:
            HOOK._STATE.update(saved)


def seen_mods(root) -> list:
    """root 經全域連到的所有 VDF_* 模組(含 root)。"""
    seen, stack, out = set(), [root], []
    while stack:
        m = stack.pop()
        if id(m) in seen:
            continue
        seen.add(id(m))
        out.append(m)
        stack += [v for v in vars(m).values() if type(v).__name__ == "module" and Path(getattr(v, "__file__", "") or "x").name.startswith("VDF_")]
    return out


def _selftest() -> int:
    ok, bad = [], []

    def chk(name, cond, note=""):
        (ok if cond else bad).append(name)
        print(("  [OK] " if cond else "  [NG] ") + name + (f" · {note}" if note and not cond else ""), flush=True)

    chk("① 加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    below = [p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)]
    chk("② 前版經 glob 載入(本檔之下最大的一版)", PRIOR_PATH == max(below, key=_vnum), PRIOR_PATH.name)
    seen, stack, layers = set(), [PRIOR], []
    while stack:
        m = stack.pop()
        if id(m) in seen:
            continue
        seen.add(id(m))
        if Path(getattr(m, "__file__", "") or "x").name.startswith(STEM) and "subprocess" in vars(m):
            layers.append(m)
        stack += [v for v in vars(m).values() if type(v).__name__ == "module" and Path(getattr(v, "__file__", "") or "x").name.startswith("VDF_")]
    shimmed = [m for m in layers if type(vars(m)["subprocess"]).__name__ == "_SubprocessShim"]
    alias = [m for m in seen_mods(PRIOR) if "_sy_subprocess" in vars(m)]
    chk("③b 別名匯入的 subprocess 也掛上(v0186 synchronizer 的 _sy_subprocess · %d 層)" % len(alias),
        alias and all(type(vars(m)["_sy_subprocess"]).__name__ == "_SubprocessShim" for m in alias), len(alias))
    chk("③ 遙測掛上整條前版鏈:每一層的 subprocess 都換成記錄版(%d 層)" % len(layers),
        HOOK is not None and TELEMETRY.get("state") == "ON" and len(layers) >= 3 and shimmed == layers, (TELEMETRY, len(layers), len(shimmed)))
    v208 = PRIOR.V208
    with tempfile.TemporaryDirectory(prefix="vdf213_") as td:
        probe = Path(td) / "VDF_ENG999_Probe_v0100.py"
        probe.write_text("import sys,time;x=bytearray(20*1024*1024);time.sleep(0.3);print('probe-line');sys.exit(0)\n", encoding="utf-8")
        out: list = []
        rc = v208.stream([sys.executable, str(probe), "status"], 60, out)
        rep = HOOK.report("VDF")
        acts = {d["action"]: d for d in rep.get("actions", [])}
        a = acts.get("VDF_ENG999_Probe.status", {})
        has_ps = HOOK.load_engine().optional("psutil") is not None
        chk("④ hostrun 的 stream()(v0212 的閘規則照舊)開的步驟自動記錄:輸出原樣 · rc 0 · 耗時 · "
            + ("RSS 峰值量得到" if has_ps else "RSS 沒量(這台沒裝 psutil → 照實空著)"),
            rc == 0 and out == ["probe-line"] and a.get("ok") == 1 and (a.get("p95_ms") or 0) >= 250
            and ((a.get("peak_rss_mb") or 0) >= 20 if has_ps else a.get("peak_rss_mb") is None), (rc, out, a))
    steps = PRIOR.V208.plan_steps(["--no-update", "--no-etf"])
    mgr = [s for s in steps if s[1] and len(s[1]) > 1 and Path(str(s[1][1])).name.startswith(STEM)]
    chk("⑧ hostrun 呼叫管理器自己的步驟(%d 步)都改用本檔跑(子行程也掛遙測)· 其餘步驟不動" % len(mgr),
        mgr and all(Path(s[1][1]).resolve() == Path(__file__).resolve() for s in mgr)
        and any(s[1][2:3] == ["vv"] for s in mgr), [(s[0], Path(str(s[1][1])).name) for s in mgr])
    env = dict(os.environ, VIA_FROM_VDFSM="YES", VIA_TELEMETRY_OFF="1", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, env=env, timeout=900)
    tail = [ln for ln in r.stdout.strip().splitlines() if "selftest" in ln.lower() or "[計]" in ln][-1:] or [""]
    chk("⑤ 直接前版自測(乾淨子行程)rc 0 · " + tail[0][:70], r.returncode == 0, r.stdout[-300:])
    with tempfile.TemporaryDirectory(prefix="vdf213b_") as td:
        env2 = dict(os.environ, VIA_FROM_VDFSM="YES", PYTHONUTF8="1", LOCALAPPDATA=td, TMPDIR=td)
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
