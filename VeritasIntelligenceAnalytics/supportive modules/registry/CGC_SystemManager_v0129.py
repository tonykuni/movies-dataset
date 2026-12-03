#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_SystemManager v0129 — 薄尾(v0128 以前一字不動):launch --legacy = 多步編排短令併入 launch(VCGC-REQ337)

操作員 2026-12-03:「授權改 .ps1,退役重複短令併入 launch」。
路由冊(VIA_ShortCommand_PyRoute_SSOT v0101,CGC_MDL102 v0102 routes 對位)標 merge_candidate = launch 的 8 支,
本版收 7 支成 launch 的一道,短令(Register-VIA-Commands v0280)只剩一行轉呼叫:
  啟動器類(原樣跑該支 *.ps1 尾版,參數照舊;找檔同時看 VIA 根與 launchers 夾)
    via-all → Invoke-VIA-All · via-allgreen → Invoke-VIA-AllGreen · via-allinone → Invoke-VIA-AllInOne
    via-oneshot → Invoke-VIA-OneShot(-Root <倉根>)
  串步類(原本是 PS 依序叫別的短令 → 改成 Python 依序跑那些短令背後的 Python 工具,參數照原本體)
    via-go      六流程 dry-run → 紅站補齊鏈 fixall run
    via-mobile  六流程 dry-run → (--lanes ? lanes run : fixall run)→ projects digest → productgate digest
    via-autorun 加速器點亮 → lanes plan(H3 / H5 FAIL 就停,同原本)→ via-mobile --lanes → lanes digest
    via-reload(重載 PS 工作階段)在子行程沒有意義 → 照實標 SKIP;via-open 只開頁 → 不跑(頁照樣落檔)
  不併:via-pipeline = VDF 族群管線(ENG070 / ENG071 = VDF 業務,REQ265:VCGC 不代做)→ 該交 VDF_SystemManager
每步有自己的燈;總燈取最差(0 綠 · 2 黃 · 1 紅);一份日誌 + 收據 VIA_Reports/vcgc/launch/LEGACY_latest.json(帳只增)。
步失敗照原本 PS 行為往下跑(原本體沒有在失敗時停);只有 via-autorun 的 H3 / H5 會停。
不帶 --legacy:與 v0128 完全相同。零網路(工具自己的閘照舊)· 不設同意閘 · 不寫別的系統的檔。
用法:VIA_FROM_VCGC=YES python CGC_SystemManager_v0129.py launch [--plan] --legacy <名|list> [參數…] · --selftest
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
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_SystemManager"
VERSION = "v0129"
TAG = f"{_STEM} {VERSION}"
ORDER = {"GREEN": 0, "YELLOW": 2, "RED": 1}
RANK = {"GRAY": -1, "GREEN": 0, "YELLOW": 1, "RED": 2}


def _vnum(p) -> int:
    """Version number of a family file (-1 when absent)."""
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


def _home(name: str):
    """The layer below this file that defines `name`."""
    m = PRIOR
    while m is not None:
        if name in vars(m):
            return m
        m = vars(m).get("PRIOR")
    raise LookupError(name)


def install() -> None:
    """Launch logs and receipts carry this version. Repeatable."""
    say_home = _home("say")
    say_home.VERSION = VERSION
    say_home.TAG = TAG


install()


def _say(msg: str) -> None:
    print(f"[{TAG}] {msg}", flush=True)


# ---------- 併入 launch 的編排短令 ----------
REG = "supportive modules/registry"
TOOLS = {   # 串步用到的短令 → 背後的 Python 工具(與 Register-VIA-Commands 尾版同一支)
    "six": (REG, "CGC_MDL127_SixStreams_v*.py"),
    "fixall": (REG, "CGC_MDL125_FixAll_v*.py"),
    "lanes": (REG, "CGC_MDL134_ParallelLanes_v*.py"),
    "projects": (REG, "CGC_MDL131_ProjectCompletion_v*.py"),
    "productgate": (REG, "CGC_MDL133_ProductGate_v*.py"),
    "accel_super": ("supportive modules", "SUP_MDL737_SuperAccelModule_v*.py"),
    "accel_control": (REG, "CGC_MDL156_VIAAcceleratorControl_v*.py"),
}
LEGACY = {
    "via-all": {"kind": "ps", "dirs": [".", "launchers"], "glob": "Invoke-VIA-All-v*.ps1", "what": "唯一總門(25 加速器 · 全流程)"},
    "via-allgreen": {"kind": "ps", "dirs": [REG, ".", "launchers"], "glob": "Invoke-VIA-AllGreen-v*.ps1", "what": "統包全流程"},
    "via-allinone": {"kind": "ps", "dirs": ["launchers", "."], "glob": "Invoke-VIA-AllInOne-v*.ps1", "what": "一支 PS 全流程"},
    "via-oneshot": {"kind": "ps", "dirs": [".", "launchers"], "glob": "Invoke-VIA-OneShot-v*.ps1", "pre": ["-Root", "{repo}"], "what": "一次到底"},
    "via-go": {"kind": "chain", "what": "六流程 dry-run → 紅站補齊鏈"},
    "via-mobile": {"kind": "chain", "what": "六流程 → 補齊(或十道)→ 四專案 → 產品閘(零跳出)"},
    "via-autorun": {"kind": "chain", "what": "加速器 → 哨兵 → via-mobile --lanes → 十道存證"},
}
NOT_MERGED = {"via-pipeline": "VDF 族群管線(ENG070 / ENG071)= VDF 業務 → 交 VDF_SystemManager(REQ265:VCGC 不代做)"}


def _py(tool: str, argv: list, label: str = "", **kw) -> dict:
    d, g = TOOLS[tool]
    return {"label": label or tool, "kind": "py", "dir": d, "glob": g, "argv": list(argv), **kw}


def _skip(label: str, why: str) -> dict:
    return {"label": label, "kind": "skip", "why": why}


def plan_steps(name: str, args: list) -> tuple:
    """(steps, env) for one merged short command — same order and arguments as its last PS body."""
    a = list(args)
    if name not in LEGACY:
        raise KeyError(name)
    spec = LEGACY[name]
    if spec["kind"] == "ps":
        return [{"label": name, "kind": "ps", "dirs": spec["dirs"], "glob": spec["glob"], "argv": list(spec.get("pre", [])) + a}], {}
    reload = _skip("via-reload", "重載 PS 工作階段;子行程不需要")
    if name == "via-go":
        return [reload, _py("six", ["run", "--no-open"], "六流程 dry-run"), _py("fixall", ["run"] + a, "紅站補齊鏈")], {}
    if name == "via-mobile":
        opened = "--open" in a
        a = [x for x in a if x != "--open"]
        if "--lanes" in a:
            fill = _py("lanes", ["run"] + [x for x in a if x != "--lanes"], "十道並行補齊")
        else:
            fill = _py("fixall", ["run"] + a, "紅站補齊鏈")
        return ([reload, _py("six", ["run", "--no-open"], "六流程 dry-run"), fill,
                 _py("projects", ["digest"], "四專案完工矩陣"), _py("productgate", ["digest"], "產品資格閘")],
                {"VIA_NO_OPEN": "0" if opened else "1"})
    if name == "via-autorun":
        mobile, _ = plan_steps("via-mobile", ["--lanes"])
        return ([_py("accel_super", ["--activate"], "加速器點亮"), _py("accel_control", ["selftest"], "加速器中央線控"),
                 _py("lanes", ["plan"], "九頭龍哨兵", stop_if=r"H3 FAIL|H5 FAIL")]
                + mobile + [_py("lanes", ["digest"], "十道存證")],
                {"VIA_NO_OPEN": "1", "VIA_FRED_PROMPT": "0", "GIT_EDITOR": "true", "PYTHONUTF8": "1"})
    raise KeyError(name)


def _newest(via: Path, dirs: list, glob: str):
    """Newest file for a glob across several folders (PS names end -vNNNN, Python names _vNNNN)."""
    hits = [p for d in dirs for p in (via / d).glob(glob) if p.is_file()]
    key = lambda p: int(m.group(1)) if (m := re.search(r"v(\d+)$", p.stem)) else -1  # noqa: E731
    return max(hits, key=key) if hits else None


def _stream(cmd: list, env: dict, timeout: int, log) -> tuple:
    """Run one step: echo each line, keep it in the log, kill at the time cap (rc 124)."""
    t0 = time.time()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True,
                         encoding="utf-8", errors="replace")
    killed = {"v": False}

    def _kill():
        killed["v"] = True
        p.kill()
    timer = threading.Timer(timeout, _kill) if timeout else None
    if timer:
        timer.start()
    out = []
    try:
        for line in p.stdout:
            print(line, end="", flush=True)
            log.write(line)
            out.append(line)
        rc = p.wait()
    finally:
        if timer:
            timer.cancel()
    return (124 if killed["v"] else rc), "".join(out), round(time.time() - t0, 1)


def _lamp(rc) -> str:
    return "GREEN" if rc == 0 else ("YELLOW" if rc == 2 else "RED")


def run_legacy(name: str, args: list, via: Path, runner=_stream, py: str | None = None, pwsh: str | None = None,
               out_dir: Path | None = None) -> dict:
    """Run one merged short command as a launch lane; write the receipt; return it."""
    steps, step_env = plan_steps(name, args)
    py = py or sys.executable
    pwsh = pwsh or shutil.which("pwsh") or shutil.which("powershell") or "pwsh"
    cap = int(os.environ.get("VIA_PY_TIMEOUT_SEC", "14400") or 0)
    cap = cap if cap == 0 or cap >= 14400 else 14400
    env = dict(os.environ, VIA_FROM_VCGC="YES", **step_env)
    out = out_dir or (via / "VIA_Reports" / "vcgc" / "launch")
    (out / "legacy").mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    log_path = out / "legacy" / f"{name}_{stamp}.log"
    rows, stopped = [], None
    with open(log_path, "w", encoding="utf-8", newline="\n") as log:
        for s in steps:
            row = {"label": s["label"], "kind": s["kind"]}
            if stopped:
                rows.append(row | {"lamp": "GRAY", "why": f"前一步 {stopped} 停"})
                continue
            if s["kind"] == "skip":
                rows.append(row | {"lamp": "GRAY", "why": s["why"]})
                _say(f"  [SKIP] {s['label']} · {s['why']}")
                continue
            f = _newest(via, s["dirs"] if s["kind"] == "ps" else [s["dir"]], s["glob"])
            if not f:
                rows.append(row | {"lamp": "YELLOW", "rc": 2, "why": f"ABSENT:{s['glob']} 不在這棵樹"})
                _say(f"  [ABSENT] {s['label']} · {s['glob']} 不在這棵樹")
                continue
            argv = [x.replace("{repo}", str(via.parent)) for x in s["argv"]]
            cmd = ([pwsh, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(f)] if s["kind"] == "ps"
                   else [py, "-X", "utf8", str(f)]) + argv
            _say(f"--- {s['label']} · {f.name} {' '.join(argv)}")
            log.write(f"### {s['label']} · {f.name} {' '.join(argv)}\n")
            rc, text, secs = runner(cmd, env, cap, log)
            rows.append(row | {"file": f.name, "argv": argv, "rc": rc, "secs": secs, "lamp": _lamp(rc)})
            if s.get("stop_if") and re.search(s["stop_if"], text):
                stopped = s["label"]
                rows[-1] |= {"lamp": "RED", "why": f"命中 {s['stop_if']}:照原本停"}
    worst = max((r["lamp"] for r in rows), key=lambda l: RANK[l])
    worst = "GREEN" if worst == "GRAY" else worst
    rec = {"system": "VCGC", "verb": f"launch --legacy {name}", "version": VERSION,
           "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "args": list(args), "env": step_env,
           "steps": rows, "lamp": worst, "rc": ORDER[worst], "log": log_path.name,
           "note": "併入 launch 的編排短令;步失敗照原 PS 行為往下跑,只有標 stop_if 的步會停"}
    tmp = out / "LEGACY_latest.json.sdd_tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False, indent=1))
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, out / "LEGACY_latest.json")
    with open(out / "LEGACY_LEDGER.jsonl", "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps({k: rec[k] for k in ("utc", "verb", "lamp", "rc", "log")}, ensure_ascii=False) + "\n")
    return rec


def _list() -> int:
    _say("併入 launch 的編排短令(短令只剩一行轉呼叫 launch --legacy <名>):")
    for n, s in LEGACY.items():
        print(f"  {n:<13} {s['kind']:<5} {s['what']}")
    for n, why in NOT_MERGED.items():
        print(f"  {n:<13} 不併  {why}")
    return 0


def launch(argv: list, **kw) -> int:
    """Without --legacy: exactly v0128. With --legacy <name>: run that merged short command as one lane."""
    a = list(argv)
    if "--legacy" not in a:
        return PRIOR.launch(a, **kw)
    i = a.index("--legacy")
    own, name, rest = a[:i], (a[i + 1] if i + 1 < len(a) else "list"), a[i + 2:]
    if name == "list":
        return _list()
    if name in NOT_MERGED:
        _say(f"YELLOW · {name} 不併入 launch:{NOT_MERGED[name]}")
        return 2
    if name not in LEGACY:
        _say(f"RED · 不認得 {name}(launch --legacy list 看清單);零執行")
        return 1
    via = Path(kw.get("via") or PRIOR.VIA)
    steps, env = plan_steps(name, rest)
    if "--plan" in own:
        _say(f"[計畫] {name}({LEGACY[name]['what']})· env {env or '—'}")
        for s in steps:
            tgt = s.get("why") or (" | ".join(s["dirs"]) + "/" + s["glob"] if s["kind"] == "ps" else s["dir"] + "/" + s["glob"])
            print(f"  {s['kind']:<5} {s['label']:<14} {tgt} {' '.join(s.get('argv', []))}")
        return 0
    rec = run_legacy(name, rest, via, runner=kw.get("runner", _stream), out_dir=kw.get("out_dir"))
    _say(f"[{rec['lamp']}] launch --legacy {name} · " + " · ".join(f"{r['label']} {r['lamp']}" for r in rec["steps"])
         + f" · 收據 LEGACY_latest.json · 日誌 legacy/{rec['log']}")
    return rec["rc"]


def main() -> int:
    """--selftest | launch [...] | everything else → v0128."""
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        return selftest()
    if a[:1] == ["launch"]:
        return launch(a[1:])
    return PRIOR.main()


def selftest() -> int:
    """Temp-dir only, stub runner: no real tool or PowerShell runs."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), note))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{(' · ' + note) if note else ''}")

    chk("加速器執行時載到", VIA_ACCEL is not None, "VIA_ACCEL is not None")
    chk("前版鏈 = 本家族直接下一層 · 有 launch", 0 <= _vnum(PRIOR_PATH) < _vnum(__file__) and callable(getattr(PRIOR, "launch", None)), PRIOR_PATH.name)
    chk("併入 7 支 · via-pipeline 不併", len(LEGACY) == 7 and "via-pipeline" in NOT_MERGED and "via-pipeline" not in LEGACY)
    s, e = plan_steps("via-go", ["--x"])
    chk("via-go 順序與參數", [(x["label"], x.get("argv")) for x in s] == [("via-reload", None), ("六流程 dry-run", ["run", "--no-open"]), ("紅站補齊鏈", ["run", "--x"])] and e == {})
    s, e = plan_steps("via-mobile", ["--lanes", "--open", "--y"])
    chk("via-mobile --lanes --open", [x["label"] for x in s][2] == "十道並行補齊" and s[2]["argv"] == ["run", "--y"] and e["VIA_NO_OPEN"] == "0")
    s, e = plan_steps("via-mobile", [])
    chk("via-mobile 預設 fixall · 零跳出", s[2]["argv"] == ["run"] and s[2]["glob"].startswith("CGC_MDL125") and e["VIA_NO_OPEN"] == "1")
    s, e = plan_steps("via-autorun", [])
    chk("via-autorun 哨兵 stop_if · 串 mobile --lanes", s[2].get("stop_if") == r"H3 FAIL|H5 FAIL" and any(x["label"] == "十道並行補齊" for x in s) and s[-1]["argv"] == ["digest"] and e["GIT_EDITOR"] == "true")
    s, _ = plan_steps("via-oneshot", ["--z"])
    chk("via-oneshot -Root 倉根在前", s[0]["argv"] == ["-Root", "{repo}", "--z"])

    import contextlib
    import io
    with tempfile.TemporaryDirectory() as td:
        via = Path(td) / "VeritasIntelligenceAnalytics"
        for rel in ("launchers/Invoke-VIA-OneShot-v0100.ps1", "launchers/Invoke-VIA-OneShot-v0102.ps1", "Invoke-VIA-OneShot-v0101.ps1",
                    f"{REG}/CGC_MDL127_SixStreams_v0101.py", f"{REG}/CGC_MDL125_FixAll_v0112.py", f"{REG}/CGC_MDL134_ParallelLanes_v0103.py"):
            (via / rel).parent.mkdir(parents=True, exist_ok=True)
            (via / rel).write_text("# stub\n", encoding="utf-8")
        f = _newest(via, LEGACY["via-oneshot"]["dirs"], LEGACY["via-oneshot"]["glob"])
        chk("啟動器兩處都找 · 取最新版號", f is not None and f.name == "Invoke-VIA-OneShot-v0102.ps1", str(f and f.name))
        calls = []

        def stub(cmd, env, timeout, log, rcs=None):
            calls.append((cmd, env))
            name = Path(cmd[5] if cmd[1] == "-NoProfile" else cmd[3]).name
            return (0 if "SixStreams" in name or "OneShot" in name else 2), ("H3 FAIL" if "ParallelLanes" in name and "plan" in cmd else "ok"), 0.1

        out = Path(td) / "out"
        with contextlib.redirect_stdout(io.StringIO()):
            rec = run_legacy("via-oneshot", ["--z"], via, runner=stub, py="PY", pwsh="PWSH", out_dir=out)
        cmd, env = calls[-1]
        chk("ps 步:pwsh -File 尾版 · -Root = 倉根 · 帶 VIA_FROM_VCGC", cmd[:5] == ["PWSH", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File"]
            and cmd[6:] == ["-Root", str(via.parent), "--z"] and env.get("VIA_FROM_VCGC") == "YES", " ".join(cmd[6:]))
        chk("收據原子寫 · 帳只增 · 不留暫存", (out / "LEGACY_latest.json").exists() and len((out / "LEGACY_LEDGER.jsonl").read_text(encoding="utf-8").splitlines()) == 1
            and not list(out.glob("*.sdd_tmp")) and rec["lamp"] == "GREEN")
        calls.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            rec = run_legacy("via-go", [], via, runner=stub, py="PY", pwsh="PWSH", out_dir=out)
        chk("via-go:reload SKIP · six 綠 · fixall rc2 黃 → 總黃", [r["lamp"] for r in rec["steps"]] == ["GRAY", "GREEN", "YELLOW"] and rec["lamp"] == "YELLOW" and rec["rc"] == 2
            and calls[0][0][:3] == ["PY", "-X", "utf8"], str([r["lamp"] for r in rec["steps"]]))
        calls.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            rec = run_legacy("via-autorun", [], via, runner=stub, py="PY", pwsh="PWSH", out_dir=out)
        labels = {r["label"]: r for r in rec["steps"]}
        chk("via-autorun:缺加速器檔 = ABSENT 黃 · 哨兵 H3 FAIL = 紅並停 · 之後全 GRAY",
            labels["加速器點亮"]["lamp"] == "YELLOW" and labels["九頭龍哨兵"]["lamp"] == "RED" and rec["steps"][-1]["lamp"] == "GRAY"
            and rec["lamp"] == "RED" and len(calls) == 1, str([(r["label"], r["lamp"]) for r in rec["steps"]]))
        chk("autorun env 帶原本四個變數", calls and calls[0][1].get("VIA_FRED_PROMPT") == "0" and calls[0][1].get("PYTHONUTF8") == "1")
        calls.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            rc_u = launch(["--legacy", "via-nope"], via=via, runner=stub, out_dir=out)
            rc_p = launch(["--legacy", "via-pipeline"], via=via, runner=stub, out_dir=out)
            rc_plan = launch(["--plan", "--legacy", "via-mobile", "--lanes"], via=via, runner=stub, out_dir=out)
            rc_l = launch(["--legacy", "list"])
        chk("不認得 = 紅零執行 · pipeline 不併 = 黃 · --plan 零執行 · list 0", (rc_u, rc_p, rc_plan, rc_l) == (1, 2, 0, 0) and not calls)
        seen = []
        orig = PRIOR.launch
        PRIOR.launch = lambda a, **kw: seen.append(a) or 7
        try:
            rc_d = launch(["--no-open"])
        finally:
            PRIOR.launch = orig
        chk("不帶 --legacy = 原樣交 v0128", rc_d == 7 and seen == [["--no-open"]])
        chk("收據版本 = v0129", json.loads((out / "LEGACY_latest.json").read_text(encoding="utf-8"))["version"] == VERSION)
    ok = all(c for _, c, _ in rows)
    print(f"[{TAG}] selftest {'PASS' if ok else 'FAIL'} · {sum(c for _, c, _ in rows)}/{len(rows)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
