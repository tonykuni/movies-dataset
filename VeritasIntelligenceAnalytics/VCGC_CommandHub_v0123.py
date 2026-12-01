#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0123 — 薄尾(前版一字不動):一支 PS 起全部 · 每支被起的 .py 子行程先載加速器(fail-closed)

操作員 2026-12-01:「INTEGRATE ALL INTO ONE PS TO LAUNCH PY CODES WITH ACCELERATOR MODULE WITH 100% COVERAGE」。
現況:PS 入口兩支(Invoke-VCGC-Boot-v0100 → StartupEngine · VIA_ProfileLoader → 本中樞),系統入口 via-vdf / via-vrn / via-vcgc
  以 `python <尾版>` 直接起子行程:目標檔自己帶橋才有加速器;凍結 / 正典唯讀 / 收件夾的檔帶不了橋,執行時就沒有。
本版(新指令 3 個,其餘照舊):
  ① 動詞 py(短令 via-py)<檔.py | 家族名 | VDF|VRN|VCGC|VQG|VAP|NLP> [參數…]:子行程先由本檔 `--accel-boot` 載加速器並驗 VIA_ACCEL
     不是 None,才以 runpy 照 __main__ 跑目標(sys.argv / __file__ / rc 照原樣)。載不到 = 紅 rc 3、目標不跑;
     操作員明設 VIA_ACCEL_REQUIRED=0 才照跑並標黃(假加速 = 黃)。
  ② 系統入口(via-vdf / via-vrn / via-vcgc / via-vqg / via-vap / via-nlp,即 v0102 的 cmd_sys)改走同一條預載路;入口 · 預設動詞
     · 環境變數 · 工作夾都照 v0102。
  ③ 動詞 start(短令 via-start)[動詞…]:VCGC_StartupEngine 尾版(預設 boot)經同一條預載路起 —— Invoke-VCGC-Boot-v0100.ps1 的事併進來。
  ④ 動詞 cover(短令 via-cover)[--cached] [--report <json>] [--out-dir <夾>]:覆蓋率三面:本行程載到 · 子行程預載真的載到 · 語法樹帶橋(CGC_MDL183 尾版 scan;
     --cached 讀 CGC_MDL230 上一輪的 TOOLPROBE_latest.json)。PY 缺 0 而且兩個執行時都載到 才綠;PS 模板章既有債另列一行;
     另列「PS 只啟動 PY」普查(PS 尾版逐支分薄殼 / 帶邏輯,清單落 PS_LOGIC_latest.json;此燈另計,不改加速器判決)。
  ⑤ 每個動詞第一步先確認本行程加速器載到(stderr 一行;stdout 留給工具)。載不到時只放行修環境 / 看狀態的動詞。
限制照實:runpy 預載只蓋被起的那一個行程;目標自己再用 multiprocessing spawn 出去的孫行程,靠它自己的橋。
不改任何系統的檔 · 只叫各系統自己的入口 · 零 TA-Lib · 不設同意閘 · 零網路(cover 只讀本機)。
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

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
THIS = Path(__file__).resolve()
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0123"


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
if PRIOR_PATH.stem in sys.modules:
    PRIOR = sys.modules[PRIOR_PATH.stem]
else:
    _spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem, PRIOR_PATH)
    PRIOR = importlib.util.module_from_spec(_spec)
    sys.modules[PRIOR_PATH.stem] = PRIOR
    _spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


CMD_HOME = PRIOR.CMD_HOME            # v0102:CMD · dispatch · cmd_sys · SYS_ENTRY
TAIL_HOME = PRIOR.TAIL_HOME          # v0101:find_tail · tool_root · _child_env
_MAIN_PREV = CMD_HOME.main           # v0122 掛上的 graph_route
_SYS_PREV = CMD_HOME.cmd_sys
STARTUP_FAMILY = "VCGC_StartupEngine"
GUARD_FAMILY = "CGC_MDL183_CeleritasPolicyGate"
NEW_VERBS = ("py", "start", "cover")
# 加速器載不到時仍放行的動詞:修環境 · 看狀態 · 看說明(其餘一律先停)
GATE_FREE = {"cover", "doctor", "plug", "health", "install", "setup", "help", "names", "menu", "tok", "x"}
NEW_CMDS = {
    "via-py": {"name": "via-py", "group": "執行", "title": "任一支 .py 經加速器預載起跑",
               "target": ["py"], "plugin": "本中樞 --accel-boot(SUP_MDL737 → 鎖定加速器)",
               "help": "via-py <檔.py | 家族名 | VDF|VRN|VCGC|VQG|VAP|NLP> [參數…]。子行程先載加速器、驗 VIA_ACCEL 不是 None 才跑目標;"
                       "載不到 = 紅 rc 3 不跑(VIA_ACCEL_REQUIRED=0 才照跑並標黃)。家族名取尾版。",
               "examples": ["via-py VDF_SystemManager health", "via-py VRN status", "via-py <檔.py> --selftest"],
               "ask": [["檔或家族", "VDF_SystemManager", "{}"], ["參數(可空)", "health", "{}"]], "replaces": []},
    "via-start": {"name": "via-start", "group": "主控", "title": "VCGC 啟動引擎(先降壓 → 三道 → 就緒摘要)",
                  "target": ["start"], "plugin": "VCGC_StartupEngine 尾版(經加速器預載)",
                  "help": "VCGC_StartupEngine 尾版 <動詞>;不給 = boot。audit · backup · remote · scan · lanes · status 照傳。"
                          "原 Invoke-VCGC-Boot-v0100.ps1 的事。",
                  "examples": ["via-start", "via-start status", "via-start audit"],
                  "ask": [["動詞(Enter = boot)", "boot", "{}"]], "replaces": []},
    "via-cover": {"name": "via-cover", "group": "主控", "title": "加速器覆蓋率(執行時 × 語法樹)",
                  "target": ["cover"], "plugin": "本中樞 + CGC_MDL183 尾版 scan",
                  "help": "本行程載到 · 子行程預載載到 · 語法樹 PY 帶橋缺 0 才綠;--cached 讀 CGC_MDL230 上一輪報告(快)。",
                  "examples": ["via-cover", "via-cover --cached"], "ask": [], "replaces": []},
}


# ------------------------------------------------------------------------------
# 加速器身分 · 預載起跑
# ------------------------------------------------------------------------------
def accel_identity(mod=None) -> dict:
    """本行程的加速器:轉接件 → 正典模組 → 鎖定加速器檔名。mod=None 讀本檔的 VIA_ACCEL。"""
    m = VIA_ACCEL if mod is None else mod
    if m is None:
        return {"loaded": False}
    canon = vars(m).get("_canon")
    pin = getattr(canon, "_pinned_accelerator", None)
    try:
        pinned = list(pin()) if callable(pin) else []
    except Exception as e:                       # 釘檔讀不到也照實寫
        pinned = ["(讀不到:%s)" % type(e).__name__]
    return {"loaded": True, "module": Path(getattr(canon, "__file__", "") or getattr(m, "__file__", "")).name,
            "accelerator": pinned[0] if pinned else None}


def _accel_line(ident: dict) -> str:
    if not ident.get("loaded"):
        return "[accel] 紅 · 加速器載不到(VIA_SuperAccel_Module)"
    return "[accel] 綠 · %s → %s" % (ident.get("module"), ident.get("accelerator") or "(未釘)")


def accel_boot(argv: list, ident: dict | None = None) -> int:
    """子行程入口:驗加速器 → runpy 照 __main__ 跑目標。回目標的 rc。"""
    if not argv:
        print("[accel-boot] 要給目標 .py", file=sys.stderr)
        return 2
    ident = accel_identity() if ident is None else ident
    target = Path(argv[0]).resolve()
    if not ident.get("loaded"):
        if os.environ.get("VIA_ACCEL_REQUIRED", "1") == "0":
            print("[accel] 黃 · 加速器載不到,VIA_ACCEL_REQUIRED=0 照跑 %s(假加速 = 黃)" % target.name, file=sys.stderr)
        else:
            print("[accel] 紅 · 加速器載不到 → 不跑 %s(修:via-health;明知照跑:VIA_ACCEL_REQUIRED=0)" % target.name,
                  file=sys.stderr)
            return 3
    if target.suffix.lower() != ".py" or not target.is_file():
        print("[accel-boot] 目標不是存在的 .py:%s" % target, file=sys.stderr)
        return 2
    os.environ["VIA_ACCEL_PRELOADED"] = ident.get("accelerator") or ("1" if ident.get("loaded") else "0")
    import runpy
    old_argv, old_path = sys.argv[:], sys.path[:]
    sys.argv = [str(target), *argv[1:]]
    sys.path.insert(0, str(target.parent))
    try:
        runpy.run_path(str(target), run_name="__main__")
    except SystemExit as e:
        code = e.code
        if code is None:
            return 0
        if isinstance(code, int):
            return code
        print(code, file=sys.stderr)
        return 1
    finally:
        sys.argv, sys.path[:] = old_argv, old_path
    return 0


def launch(target: Path, args: list, cwd: Path | None = None, env: dict | None = None, run=None) -> int:
    """以本檔 --accel-boot 起目標(同一支 python)。run 可注入(自測)。"""
    run = run or subprocess.run
    cmd = [sys.executable, str(THIS), "--accel-boot", str(target), *args]
    return run(cmd, cwd=str(cwd) if cwd else None, env=env).returncode


def resolve_target(name: str, roots: list | None = None) -> Path | None:
    """檔.py(絕對 · 相對目前夾 · 相對 VIA 根)→ 系統短名(SYS_ENTRY)→ 家族名尾版。"""
    p = Path(name)
    if p.suffix.lower() == ".py":
        for c in (p, Path.cwd() / p, HERE / p):
            if c.is_file():
                return c.resolve()
        return None
    if p.suffix:
        return None
    fam = CMD_HOME.SYS_ENTRY.get(name.upper(), (name,))[0]
    return TAIL_HOME.find_tail(fam, roots)


def cmd_py(args: list, roots: list | None = None, run=None) -> int:
    if not args:
        print("[py] 用法:via-py <檔.py | 家族名 | VDF|VRN|VCGC|VQG|VAP|NLP> [參數…]", file=sys.stderr)
        return 2
    t = resolve_target(args[0], roots)
    if not t:
        print("[py] 找不到 %s(檔要是 .py;家族名找 <名>_v*.py 尾版)" % args[0], file=sys.stderr)
        return 3
    root = TAIL_HOME.tool_root(t)
    extra = CMD_HOME.SYS_ENTRY.get(args[0].upper(), (None, None, {}))[2]
    env = TAIL_HOME._child_env(extra, root=root)
    env.pop("VIA_NO_MENU", None)
    print("[py] %s %s · 加速器預載" % (t.name, " ".join(args[1:])), file=sys.stderr, flush=True)
    return launch(t, args[1:], cwd=root, env=env, run=run)


def cmd_sys_accel(sysn: str, args: list, run=None) -> int:
    """v0102 cmd_sys 同入口 · 同預設動詞 · 同環境,只換成預載起跑。"""
    sysn = sysn.upper()
    if sysn not in CMD_HOME.SYS_ENTRY:
        print(f"[sys] 不認識 {sysn}(VDF · VRN · VCGC · VQG · VAP)")
        return 2
    fam, default, extra = CMD_HOME.SYS_ENTRY[sysn]
    t = TAIL_HOME.find_tail(fam)
    if not t:
        print(f"[sys] 找不到 {fam}_v*.py(搜尋根:{' | '.join(str(r) for r in TAIL_HOME.search_roots())})")
        return 3
    argv = list(args) or ([default] if default else [])
    env = TAIL_HOME._child_env(extra, root=TAIL_HOME.tool_root(t))
    env.pop("VIA_NO_MENU", None)
    print(f"[{sysn}] {t.name} {' '.join(argv)} · 加速器預載", file=sys.stderr, flush=True)
    return launch(t, argv, cwd=TAIL_HOME.tool_root(t), env=env, run=run)


def cmd_start(args: list, run=None) -> int:
    t = TAIL_HOME.find_tail(STARTUP_FAMILY)
    if not t:
        print("[start] 找不到 %s_v*.py(git pull 後再跑)" % STARTUP_FAMILY, file=sys.stderr)
        return 3
    env = TAIL_HOME._child_env({"VIA_FROM_VCGC": "YES"}, root=TAIL_HOME.tool_root(t))
    env.pop("VIA_NO_MENU", None)
    argv = list(args) or ["boot"]
    print("[start] %s %s · 加速器預載" % (t.name, " ".join(argv)), file=sys.stderr, flush=True)
    return launch(t, argv, cwd=TAIL_HOME.tool_root(t), env=env, run=run)


# ------------------------------------------------------------------------------
# 覆蓋率
# ------------------------------------------------------------------------------
def _num(s) -> int:
    try:
        return int(str(s).replace(",", "").strip())
    except ValueError:
        return -1


def static_from_report(path: Path) -> dict | None:
    """CGC_MDL230 TOOLPROBE_latest.json 的 Ⓒ 表 → {py: {...}, ps_new: {...}, ps_debt: n, ts}。"""
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    out = {"ts": d.get("ts_utc") or d.get("ts"), "source": path.name}
    for sec in d.get("sections", []):
        if not (isinstance(sec, list) and sec and str(sec[0]).startswith("Ⓒ")):
            continue
        for r in sec[2]:
            face = str(r[1])
            if face.startswith("PY 加速器橋"):
                out["py"] = {"n": _num(r[3]), "bridged": _num(r[4]), "exempt": str(r[5]), "missing": _num(r[6])}
            elif face.startswith("PS 模板章 · 基線外"):
                out["ps_new"] = {"n": _num(r[3]), "joined": _num(r[4]), "missing": _num(r[6])}
            elif face.startswith("PS 模板章 · 既有債"):
                out["ps_debt"] = _num(r[6])
    return out if "py" in out else None


def static_from_scan(roots: list | None = None) -> dict | None:
    """CGC_MDL183 尾版 scan()(VCGC 自己的閘;只讀 · 零網路)。"""
    t = TAIL_HOME.find_tail(GUARD_FAMILY, roots)
    if not t:
        return None
    sys.path.insert(0, str(t.parent))
    spec = importlib.util.spec_from_file_location(t.stem, t)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[t.stem] = mod
    spec.loader.exec_module(mod)
    r = mod.scan()
    py, ps = r.get("py", {}), r.get("ps", {})
    exempt = "凍結豁免 %s · 正典唯讀 %s · 自指 %s" % (py.get("exempt", 0), py.get("readonly", 0), py.get("self", 0))
    return {"ts": None, "source": t.name,
            "py": {"n": py.get("n", -1), "bridged": py.get("bridged", -1), "exempt": exempt, "missing": len(py.get("missing", []))},
            "ps_new": {"n": ps.get("n", -1), "joined": ps.get("joined", -1), "missing": len(ps.get("new_missing", []))},
            "ps_debt": ps.get("debt", 0)}


def child_probe(run=None) -> dict:
    run = run or subprocess.run
    try:
        cp = run([sys.executable, str(THIS), "--accel-probe"], capture_output=True, text=True, timeout=120,
                 env=TAIL_HOME._child_env())
        return json.loads((cp.stdout or "").strip().splitlines()[-1])
    except (subprocess.TimeoutExpired, ValueError, IndexError) as e:
        return {"loaded": False, "error": type(e).__name__}


FULLCHECK_FAMILY = "CGC_MDL248_FullCheck"
PS_STD_BLOCK = re.compile(r"# ===== \[VIA:PS-(?:TEMPLATE|ACCEL)[^\]]*\].*?# ===== \[VIA:PS-(?:TEMPLATE|ACCEL):END\] =====", re.S)
PS_LOGIC = re.compile(r"^\s*(?:if|elseif|else|foreach|for|while|do|switch|function|try|catch|filter)\b"
                      r"|\|\s*(?:Where-Object|ForEach-Object|Sort-Object|Select-Object|Group-Object)"
                      r"|Invoke-WebRequest|Invoke-RestMethod|Remove-Item|Copy-Item|Move-Item|Set-Content|Out-File|ConvertFrom-Json|ConvertTo-Json",
                      re.I | re.M)
PS_CALLS_PY = re.compile(r"\bpython(?:3|\.exe)?\b|\$env:VIA_PY|\.py\b", re.I)
PS_THIN_MAX_LINES, PS_THIN_MAX_LOGIC = 12, 5


def ps_profile(text: str) -> dict:
    """一支 PS 去掉模板章 / PS-ACCEL 兩塊標準區與註解後:程式行數 · 邏輯構件數 · 有沒有叫 Python · 分類(粗分,只計數不判死)。"""
    body = re.sub(r"<#.*?#>", "", PS_STD_BLOCK.sub("", text), flags=re.S)
    code = [ln for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    logic = len(PS_LOGIC.findall("\n".join(code)))
    py = bool(PS_CALLS_PY.search("\n".join(code)))
    kind = "THIN" if py and len(code) <= PS_THIN_MAX_LINES and logic <= PS_THIN_MAX_LOGIC else ("PY+LOGIC" if py else "PS-ONLY")
    return {"lines": len(code), "logic": logic, "calls_py": py, "kind": kind}


def ps_census(paths: list | None = None, via: Path | None = None) -> dict:
    """「PS 只啟動 PY」普查:PS 尾版(CGC_MDL248 FullCheck 尾版的 _ps_tails,與 pslint 同一份)逐支分類。"""
    via = TAIL_HOME.tool_root(THIS) if via is None else Path(via)
    if paths is None:
        t = TAIL_HOME.find_tail(FULLCHECK_FAMILY)
        if not t:
            return {"lamp": "GRAY", "why": "%s 不在" % FULLCHECK_FAMILY, "rows": []}
        spec = importlib.util.spec_from_file_location(t.stem, t)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[t.stem] = mod
        spec.loader.exec_module(mod)
        paths = mod._ps_tails(via)
    rows = []
    for p in paths:
        try:
            prof = ps_profile(Path(p).read_text(encoding="utf-8", errors="replace"))
        except OSError as e:
            prof = {"lines": -1, "logic": -1, "calls_py": False, "kind": "UNREADABLE:" + type(e).__name__}
        try:
            rel = Path(p).resolve().relative_to(via.resolve()).as_posix()
        except ValueError:
            rel = str(p)
        rows.append({"file": rel, **prof})
    n = {k: sum(r["kind"] == k for r in rows) for k in ("THIN", "PY+LOGIC", "PS-ONLY")}
    heavy = len(rows) - n["THIN"]
    return {"lamp": "GREEN" if rows and not heavy else ("YELLOW" if rows else "GRAY"), "tails": len(rows), "kinds": n,
            "with_logic": heavy, "rows": sorted(rows, key=lambda r: (-r["logic"], r["file"]))}


def cover_verdict(hub: dict, child: dict, st: dict | None) -> tuple:
    """回 (燈, rc, 理由清單)。PY 缺 > 0 或任一執行時沒載到 = 紅;PS 基線外新缺 > 0 = 黃;語法樹結果拿不到 = 黃。"""
    why = []
    if not hub.get("loaded"):
        why.append("本行程加速器沒載到")
    if not child.get("loaded"):
        why.append("子行程預載沒載到")
    if st is None:
        return ("RED" if why else "YELLOW"), (1 if why else 2), why + ["語法樹覆蓋率拿不到"]
    if st["py"]["missing"] != 0:
        why.append("PY 缺橋 %s" % st["py"]["missing"])
    if why:
        return "RED", 1, why
    if st.get("ps_new", {}).get("missing", 0):
        return "YELLOW", 2, ["PS 基線外缺模板章 %s" % st["ps_new"]["missing"]]
    return "GREEN", 0, []


def cmd_cover(args: list, run=None, roots: list | None = None) -> int:
    hub = accel_identity()
    child = child_probe(run)
    if "--report" in args:
        st = static_from_report(Path(args[args.index("--report") + 1]))
    elif "--cached" in args:
        rep = TAIL_HOME.tool_root(THIS) / "VIA_Reports" / "toolprobe" / "TOOLPROBE_latest.json"
        st = static_from_report(rep)
    else:
        print("[cover] 語法樹掃描中(CGC_MDL183 尾版,約 1 分鐘;--cached 讀上一輪)…", file=sys.stderr, flush=True)
        st = static_from_scan(roots)
    lamp, rc, why = cover_verdict(hub, child, st)
    ps = ps_census() if "--no-ps" not in args else {"lamp": "GRAY", "why": "--no-ps", "rows": []}
    print("=== %s · 加速器覆蓋率 ===" % TAG)
    print("  執行時 · 本行程   %s" % _accel_line(hub))
    print("  執行時 · 子行程   %s(via-py / via-start / via-vdf… 都走這條預載路)" % _accel_line(child))
    if st:
        py = st["py"]
        pct = 100.0 * py["bridged"] / py["n"] if py["n"] > 0 else 0.0
        print("  語法樹 · PY 帶橋  應掃 %s · 已掃 %s · 略過 0 · 帶橋 %s(%.1f%%)· 不計 %s · 缺 %s · 來源 %s%s"
              % (py["n"], py["n"], py["bridged"], pct, py["exempt"], py["missing"], st["source"],
                 " @ %s" % st["ts"] if st.get("ts") else ""))
        print("    缺 0 = 該帶橋的全帶了;不計的凍結 / 唯讀檔不改,經 via-py 起跑時一樣先載加速器")
        if st.get("ps_new"):
            print("  語法樹 · PS 模板章(新產出)缺 %s" % st["ps_new"]["missing"])
        if st.get("ps_debt"):
            print("  資訊 · PS 模板章既有債 %s 支(L70 操作員的手;不算進 PY 覆蓋)" % st["ps_debt"])
    if ps.get("rows"):
        print("  PS 只啟動 PY     %s · PS 尾版 %s · 薄殼 %s · 帶邏輯 %s(PS 邏輯 + 叫 PY %s · 純 PS %s)· 清單 VIA_Reports/vcgc_hub/cover/PS_LOGIC_latest.json"
              % ({"GREEN": "綠", "YELLOW": "黃"}.get(ps["lamp"], "灰"), ps["tails"], ps["kinds"]["THIN"], ps["with_logic"],
                 ps["kinds"]["PY+LOGIC"], ps["kinds"]["PS-ONLY"]))
        print("    此燈另計,不改上面加速器的判決;帶邏輯的舊 PS 逐批把功能移進 Python 動詞,舊檔照 L70 不改、退役照三條證明")
    else:
        print("  PS 只啟動 PY     灰 · %s" % ps.get("why", "沒有 PS 尾版"))
    out = {"tag": TAG, "lamp": lamp, "rc": rc, "why": why, "hub": hub, "child": child, "static": st,
           "ps": {k: v for k, v in ps.items() if k != "rows"}}
    try:
        d = (Path(args[args.index("--out-dir") + 1]) if "--out-dir" in args
             else TAIL_HOME.tool_root(THIS) / "VIA_Reports" / "vcgc_hub" / "cover")
        d.mkdir(parents=True, exist_ok=True)
        (d / "COVER_latest.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        if ps.get("rows"):
            (d / "PS_LOGIC_latest.json").write_text(json.dumps(ps, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e:
        print("[cover] 報告寫不進(%s),結果照印" % type(e).__name__, file=sys.stderr)
    print("[計] %s cover %s · rc %s%s" % (TAG, lamp, rc, (" · " + " · ".join(why)) if why else ""))
    return rc


# ------------------------------------------------------------------------------
# 路由 · 閘
# ------------------------------------------------------------------------------
def verb_of(a: list) -> str:
    if not a:
        return "menu"
    if a[0] == "x" and len(a) > 1:
        c = CMD_HOME.CMD.get(CMD_HOME.LEGACY.get(a[1], a[1]))
        return c["target"][0] if c else "x"
    return a[0]


def accel_gate(a: list, ident: dict | None = None) -> int | None:
    """共用閘(直打 main 與選單 / x 短令經 dispatch 進來的 hub_route 都過這裡):本行程加速器沒載到 → 只放行修環境 / 看狀態的動詞,其餘回 3。"""
    ident = accel_identity() if ident is None else ident
    v = verb_of(a)
    if not ident.get("loaded") and v not in GATE_FREE and os.environ.get("VIA_ACCEL_REQUIRED", "1") != "0":
        print("[accel] 先停:%s 要加速器(修:via-health / via-doctor;明知照跑:VIA_ACCEL_REQUIRED=0)" % v, file=sys.stderr)
        return 3
    return None


def hub_route(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    rc = accel_gate(a)                      # 選單 / x 短令走 dispatch → 這裡,不經 main(Codex P2)
    if rc is not None:
        return rc
    if a[:1] == ["py"]:
        return cmd_py(a[1:])
    if a[:1] == ["start"]:
        return cmd_start(a[1:])
    if a[:1] == ["cover"]:
        return cmd_cover(a[1:])
    return _MAIN_PREV(a)


def install() -> None:
    CMD_HOME.main = hub_route
    CMD_HOME.cmd_sys = cmd_sys_accel
    for k, v in NEW_CMDS.items():           # 指令冊 COMMANDS(names --ps · help · 選單都列它)與 CMD 指同一列(照 v0104 via-migrate 前例;Codex P2)
        if k not in CMD_HOME.CMD:
            CMD_HOME.COMMANDS.append(dict(v))
            CMD_HOME.CMD[k] = CMD_HOME.COMMANDS[-1]


def _restore() -> None:
    CMD_HOME.main = _MAIN_PREV
    CMD_HOME.cmd_sys = _SYS_PREV
    for k in NEW_CMDS:
        CMD_HOME.CMD.pop(k, None)
    CMD_HOME.COMMANDS[:] = [c for c in CMD_HOME.COMMANDS if c.get("name") not in NEW_CMDS]


install()


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["--accel-boot"]:
        return accel_boot(a[1:])
    if a[:1] == ["--accel-probe"]:
        print(json.dumps(accel_identity(), ensure_ascii=False))
        return 0
    if a and a[0].startswith("via-") and (a[0] in CMD_HOME.CMD or a[0] in CMD_HOME.LEGACY):
        a = ["x", *a]                    # 一支 PS 直接打短名:Invoke-VIA-One via-vdf health
    ident = accel_identity()
    print(_accel_line(ident), file=sys.stderr, flush=True)
    rc = accel_gate(a, ident)
    if rc is not None:
        return rc
    if a[:1] and a[0] in NEW_VERBS:
        return hub_route(a)              # 直打(Invoke-VIA-One py …):前版鏈有一層 argparse 抓著舊 main,不經 CMD_HOME.main
    return PRIOR.main(a)


# ------------------------------------------------------------------------------
# 自測(暫存夾造資料;零網路)
# ------------------------------------------------------------------------------
def selftest() -> int:
    import contextlib
    import io
    import tempfile
    ok = fail = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok, fail = (ok + 1, fail) if cond else (ok, fail + 1)
        print("  [%s] %s%s" % ("PASS" if cond else "FAIL", name, "" if cond else "  ← %s" % (note,)))

    src = THIS.read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不設同意閘 · 不 import 他系統 · 不含本機路徑",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+talib", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body)
        and not re.search(r"^\s*(import|from)\s+(VDF_|VRN_|VQG_|VAP_|CGC_)", body, re.M)
        and not re.search(r"[A-Za-z]:\\\\Users|/home/[a-z]", body))
    ident = accel_identity()
    chk("② 加速器身分:載到 · 正典模組 · 鎖定加速器檔名", ident.get("loaded") and ident.get("module") and ident.get("accelerator"), ident)
    with tempfile.TemporaryDirectory(prefix="hub123_") as td:
        td = Path(td)
        probe = td / "probe_target.py"
        probe.write_text("import sys, json, os\n"
                         "json.dump({'accel': 'VIA_SuperAccel_Module' in sys.modules, 'argv': sys.argv[1:], 'name': __name__,"
                         " 'file': __file__, 'pre': os.environ.get('VIA_ACCEL_PRELOADED')},"
                         " open(sys.argv[1], 'w'))\n"
                         "raise SystemExit(int(sys.argv[2]))\n", encoding="utf-8")
        outj = td / "o.json"
        cp = subprocess.run([sys.executable, str(THIS), "--accel-boot", str(probe), str(outj), "7"], capture_output=True, text=True,
                            timeout=120, env=TAIL_HOME._child_env())
        got = json.loads(outj.read_text(encoding="utf-8")) if outj.is_file() else {}
        chk("③ --accel-boot:子行程先有加速器 · __main__ · argv / __file__ 照原樣 · rc 照目標(7)",
            cp.returncode == 7 and got.get("accel") is True and got.get("name") == "__main__"
            and got.get("argv") == [str(outj), "7"] and Path(got.get("file", "")).name == "probe_target.py"
            and got.get("pre") == ident.get("accelerator"), (cp.returncode, got, cp.stderr[-300:]))
        ran = td / "ran.flag"
        flag = td / "flag_target.py"
        flag.write_text("open(%r, 'w').write('x')\n" % str(ran), encoding="utf-8")
        old_req = os.environ.pop("VIA_ACCEL_REQUIRED", None)
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc_red = accel_boot([str(flag)], ident={"loaded": False})
            red_ran = ran.exists()
            os.environ["VIA_ACCEL_REQUIRED"] = "0"
            with contextlib.redirect_stderr(io.StringIO()) as er:
                rc_yel = accel_boot([str(flag)], ident={"loaded": False})
        finally:
            os.environ.pop("VIA_ACCEL_REQUIRED", None)
            if old_req is not None:
                os.environ["VIA_ACCEL_REQUIRED"] = old_req
        chk("④ fail-closed:載不到 → rc 3 · 目標沒跑;VIA_ACCEL_REQUIRED=0 才照跑並標黃",
            rc_red == 3 and not red_ran and rc_yel == 0 and ran.exists() and "黃" in er.getvalue(), (rc_red, red_ran, rc_yel))
        fam = td / "VIA" / "supportive modules"
        fam.mkdir(parents=True)
        for v in ("0100", "0102"):
            (fam / ("ZZ_Fixture_v%s.py" % v)).write_text("print('v%s')\n" % v, encoding="utf-8")
        (td / "notes.txt").write_text("x", encoding="utf-8")
        r_fam = resolve_target("ZZ_Fixture", roots=[td / "VIA"])
        chk("⑤ 目標解析:家族名 → 尾版 · .py 路徑 · 非 .py 拒收 · 找不到回 None",
            r_fam is not None and r_fam.name == "ZZ_Fixture_v0102.py" and resolve_target(str(probe)) == probe.resolve()
            and resolve_target(str(td / "notes.txt")) is None and resolve_target(str(td / "none.py")) is None, r_fam)
        calls = []

        class _CP:
            returncode = 0

        def fake(cmd, **kw):
            calls.append((cmd, kw))
            return _CP()
        with contextlib.redirect_stderr(io.StringIO()):
            rc_py = cmd_py(["ZZ_Fixture", "--a"], roots=[td / "VIA"], run=fake)
        c0 = calls[-1][0] if calls else []
        chk("⑥ via-py:同一支 python 經本檔 --accel-boot 起尾版 · 參數照傳 · 工作夾 = 該檔 VIA 根 · 帶 VIA_FROM_VCGC",
            rc_py == 0 and c0[:3] == [sys.executable, str(THIS), "--accel-boot"] and c0[3].endswith("ZZ_Fixture_v0102.py")
            and c0[4:] == ["--a"] and calls[-1][1]["env"].get("VIA_FROM_VCGC") == "YES"
            and calls[-1][1]["cwd"] == str(td / "VIA"), calls[-1:] if calls else None)
        old_ft = TAIL_HOME.find_tail
        TAIL_HOME.find_tail = lambda f, roots=None: (fam / "ZZ_Fixture_v0102.py") if f in ("VDF_SystemManager", STARTUP_FAMILY) else None
        try:
            with contextlib.redirect_stderr(io.StringIO()):
                rc_sys = CMD_HOME.cmd_sys("vdf", [], run=fake)
                c_sys = calls[-1][0]
                rc_st = cmd_start([], run=fake)
                c_st = calls[-1][0]
        finally:
            TAIL_HOME.find_tail = old_ft
        chk("⑦ 系統入口 cmd_sys 換成預載路(預設動詞照 v0102:VDF = ui)· via-start 預設 boot",
            CMD_HOME.cmd_sys is cmd_sys_accel and rc_sys == 0 and c_sys[2] == "--accel-boot" and c_sys[4:] == ["ui"]
            and rc_st == 0 and c_st[2] == "--accel-boot" and c_st[4:] == ["boot"], (c_sys, c_st))
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            rc_x = CMD_HOME.dispatch("via-py", [str(probe), str(outj), "5"])
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
            rc_d = main(["py", str(probe), str(outj), "4"])
            rc_v = main(["via-py", str(probe), str(outj), "6"])
        with contextlib.redirect_stdout(io.StringIO()) as nps:
            CMD_HOME.cmd_names(True)
        with contextlib.redirect_stdout(io.StringIO()) as hp:
            CMD_HOME.cmd_help()
        chk("⑧b 新短令也在指令冊 COMMANDS:names --ps(PS 設定檔照它生函式)· help 都列得到;CMD 與 COMMANDS 是同一列(Codex P2)",
            all(k in nps.getvalue() and k in hp.getvalue() for k in NEW_CMDS)
            and all(any(c is CMD_HOME.CMD[k] for c in CMD_HOME.COMMANDS) for k in NEW_CMDS), nps.getvalue()[-200:])
        chk("⑧ 短令 via-py / via-start / via-cover 登進 CMD · x via-py · 直打 py · 直打 via-py 都走到本版(真起子行程 rc 5 / 4 / 6)",
            all(k in CMD_HOME.CMD for k in NEW_CMDS) and (rc_x, rc_d, rc_v) == (5, 4, 6) and verb_of(["x", "via-start"]) == "start",
            (rc_x, rc_d, rc_v))
        G = globals()
        saved = G["VIA_ACCEL"]
        G["VIA_ACCEL"] = None                                             # 模擬加速器載不到(accel_identity 讀模組全域)
        old_req = os.environ.pop("VIA_ACCEL_REQUIRED", None)
        try:
            with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
                rc_menu_run = CMD_HOME.dispatch("via-run", ["--plan"])        # 選單 / x 短令的路
                rc_menu_py = CMD_HOME.dispatch("via-py", [str(probe), str(outj), "9"])
                rc_menu_help = CMD_HOME.dispatch("via-help", [])
        finally:
            G["VIA_ACCEL"] = saved
            if old_req is not None:
                os.environ["VIA_ACCEL_REQUIRED"] = old_req
        chk("⑨b 閘在共用路上:加速器載不到時,選單 / x 短令經 dispatch 進來的 via-run / via-py 也回 3;via-help 照放行(Codex P2)",
            rc_menu_run == 3 and rc_menu_py == 3 and rc_menu_help == 0 and G["VIA_ACCEL"] is not None, (rc_menu_run, rc_menu_py, rc_menu_help))
        bad_hub = {"loaded": False}
        chk("⑨ 閘:載不到時 py / start / sys 先停,cover / doctor / health / install 放行",
            all(v not in GATE_FREE for v in ("py", "start", "sys", "run")) and {"cover", "doctor", "health", "install"} <= GATE_FREE
            and cover_verdict(bad_hub, ident, {"py": {"missing": 0}})[0] == "RED")
        rep = td / "TOOLPROBE_latest.json"

        def mk(miss_py, miss_ps):
            rep.write_text(json.dumps({"ts_utc": "2026-12-01 00:00:00", "sections": [["Ⓒ 功能覆蓋率", ["燈"], [
                ["GREEN", "PY 加速器橋(L103①)", "g", "3,094", "3,022", "凍結豁免 4 · 正典唯讀 18", str(miss_py), "98.4%"],
                ["GREEN", "PS 模板章 · 基線外(新產出)", "g", "921", "880", "自指豁免 1", str(miss_ps), "95.5%"],
                ["AMBER", "PS 模板章 · 既有債(L70 操作員的手)", "g", "28", "0", "x", "28", "0.0%"]], 0]]}, ensure_ascii=False),
                encoding="utf-8")
        mk(0, 0)
        st = static_from_report(rep)
        real_dir = TAIL_HOME.tool_root(THIS) / "VIA_Reports" / "vcgc_hub" / "cover"
        snap = {n: (real_dir / n).stat().st_mtime_ns if (real_dir / n).exists() else None for n in ("COVER_latest.json", "PS_LOGIC_latest.json")}
        with contextlib.redirect_stdout(io.StringIO()) as so, contextlib.redirect_stderr(io.StringIO()):
            rc_cov = cmd_cover(["--report", str(rep), "--out-dir", str(td / "cover_out")])
        after = {n: (real_dir / n).stat().st_mtime_ns if (real_dir / n).exists() else None for n in snap}
        chk("⑩b 自測的覆蓋報告只寫進暫存夾(--out-dir),真的 COVER_latest / PS_LOGIC_latest 不被夾具改寫(Codex P2)",
            after == snap and (td / "cover_out" / "COVER_latest.json").is_file(), (snap, after))
        mk(2, 0)
        v_red = cover_verdict(ident, ident, static_from_report(rep))
        mk(0, 1)
        v_yel = cover_verdict(ident, ident, static_from_report(rep))
        chk("⑩ via-cover:報告解析(3,094 → 3094)· 兩個執行時都載到 + PY 缺 0 = 綠 rc 0 · PY 缺 = 紅 · PS 新缺 = 黃 · 三數照印",
            st and st["py"] == {"n": 3094, "bridged": 3022, "exempt": "凍結豁免 4 · 正典唯讀 18", "missing": 0} and st["ps_debt"] == 28
            and rc_cov == 0 and "應掃 3094 · 已掃 3094 · 略過 0" in so.getvalue() and v_red[:2] == ("RED", 1) and v_yel[:2] == ("YELLOW", 2),
            (st, rc_cov, v_red, v_yel, so.getvalue()[-300:]))
    with tempfile.TemporaryDirectory(prefix="hub123ps_") as td2:
        td2 = Path(td2)
        thin = td2 / "Thin-v0100.ps1"
        thin.write_text("#requires -Version 7.0\nparam([string[]]$Rest = @())\n# ===== [VIA:PS-ACCEL:v0100] x =====\nif ($a) { foreach ($b in $c) { } }\n"
                        "# ===== [VIA:PS-ACCEL:END] =====\n$h = Get-ChildItem . | Sort-Object Name | Select-Object -Last 1\n"
                        "& python -X utf8 $h.FullName @Rest\nexit $LASTEXITCODE\n", encoding="utf-8")
        fat = td2 / "Fat-v0100.ps1"
        fat.write_text("\n".join(["function F%d { if ($x) { Remove-Item $y } }" % i for i in range(8)]) + "\n& python run.py\n", encoding="utf-8")
        pure = td2 / "Pure-v0100.ps1"
        pure.write_text("foreach ($f in Get-ChildItem) { Copy-Item $f d }\n", encoding="utf-8")
        cen = ps_census([thin, fat, pure], via=td2)
        me_ps = ps_profile((HERE / "Invoke-VIA-One-v0114.ps1").read_text(encoding="utf-8")) if (HERE / "Invoke-VIA-One-v0114.ps1").is_file() else {"kind": "THIN"}
        chk("⑭ PS 普查:標準兩塊不算 · 薄殼 / PS 邏輯 + 叫 PY / 純 PS 三類 · 有帶邏輯的 = 黃 · 本家族 Invoke-VIA-One v0114 是薄殼",
            cen["kinds"] == {"THIN": 1, "PY+LOGIC": 1, "PS-ONLY": 1} and cen["lamp"] == "YELLOW" and cen["with_logic"] == 2
            and me_ps["kind"] == "THIN" and ps_census([thin], via=td2)["lamp"] == "GREEN", (cen["kinds"], me_ps))
    chk("⑪ 真入口在倉:StartupEngine · CGC_MDL183 尾版找得到", TAIL_HOME.find_tail(STARTUP_FAMILY) is not None
        and TAIL_HOME.find_tail(GUARD_FAMILY) is not None)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑫ 前版 v0122 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    pr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, timeout=600,
                        env=TAIL_HOME._child_env())
    chk("⑬ 直接前版 %s 自測單獨跑過" % PRIOR_PATH.name, pr.returncode == 0, pr.stdout[-300:])
    print("[計] %s 自測 %d/%d %s" % (TAG, ok, ok + fail, "PASS" if not fail else "FAIL"))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
