#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0126 — 薄尾(v0125 以前一字不動):一個動詞把主機上「拉齊 → 能跑閘 → 環境治理 → 兩系統各自起跑」串起來(動詞 all)

操作員 2026-12-02:「into one ps to handle all above」——上一輪主機上分開打的那幾行(拉齊醫生 · via-rungate ·
via-envgov plan / apply --approve · run --vdf-only · run --vrn-only)收成一支 PS 一個動詞。判斷全在本檔,PS 只負責找倉、
在舊倉先叫拉齊醫生(舊倉裡沒有本檔,只能由 PS 先拉)、再把參數交給本中樞。
  動詞 all [--plan] [--yes] [--skip-env] [--no-launch] [--base-python <python>]
  ① 拉齊:git fetch 後 HEAD 還落後 origin/main → 紅 rc 2 停(請先 CGC_MDL143_MergeMedic 尾版 sync --apply --branch main;
     Invoke-VIA-One-v0115.ps1 all 已先跑過它)。
  ② 能跑閘:CGC_MDL137_RunGate 尾版 run --fast --family vdf,vrn(環境治理的 apply 要它 24 小時內的報告)。
  ③ 環境治理:CGC_MDL135_EnvGovernance 尾版 plan → apply --approve,都帶 --base-python(預設 = 本行程直譯器的 base,
     也就是 venv 底下那支系統 python,讓前後兩跑同一把尺)。只跑它的 GREEN 非破壞段;重建 / 移除(via-rebuild ·
     --approve-remove)是操作員的手,本檔不跑,照它印的「下一指令」由操作員自己下(裁定 8)。
     ②③ 先印計畫,操作員輸入 YES(或明帶 --yes)才開網路同意閘,且只放進子行程環境(本行程與本檔都不設)。
  ④ 兩系統各自起跑(獨立原則):Windows 上各開一個新視窗 `run --vdf-only` / `run --vrn-only`(同 via-run;每個視窗
     自己問 YES、自己開同意閘),彼此不等、不共用行程;非 Windows(容器)只印兩行指令,不起。
  · ②③ 失敗照實記燈,不擋 ④(兩系統的入口各自判斷能不能跑);① 落後才擋全部。
  · 每一步都經本中樞 --accel-boot 起子行程(子行程先載加速器);收據 VIA_Reports/vcgc/all/ALL_latest.json。
  · --plan:只列每一步的檔與參數,零執行、零寫入。
操作員的打法:Invoke-VIA-One-v0115.ps1 all(任何資料夾都可;它自己找倉)。零 TA-Lib。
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

import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0126"
REG = "supportive modules/registry"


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


CMD_HOME, TAIL_HOME = PRIOR.CMD_HOME, PRIOR.TAIL_HOME
_HUB_ROUTE_PREV = CMD_HOME.main             # v0125 的 hub_route
STEPS = (   # (名, 尾版樣式, 參數, 要不要 base-python, 要不要同意閘)
    ("rungate", "CGC_MDL137_RunGate_v*.py", ("run", "--fast", "--family", "vdf,vrn"), False, True),
    ("envgov-plan", "CGC_MDL135_EnvGovernance_v*.py", ("plan",), True, True),
    ("envgov-apply", "CGC_MDL135_EnvGovernance_v*.py", ("apply", "--approve"), True, True),
)
LAUNCH = (("VDF", ("run", "--vdf-only")), ("VRN", ("run", "--vrn-only")))
NEW_CMDS = {
    "via-all": {"name": "via-all", "group": "主控", "title": "一鍵:拉齊 → 能跑閘 → 環境治理 → VDF / VRN 各自起跑",
                "target": ["all"], "plugin": "本中樞(MDL137 RunGate · MDL135 EnvGovernance · run --vdf-only / --vrn-only)",
                "help": "Invoke-VIA-One-v0115.ps1 all 先拉齊再進來;②③ 輸入 YES 才開同意閘且只放進子行程;重建 / 移除不跑(你的手);"
                        "④ Windows 各開一個視窗,各自問 YES。--plan 只列 · --skip-env · --no-launch · --base-python <python>。",
                "examples": ["via-all --plan", "via-all", "via-all --skip-env"], "ask": [], "replaces": []},
}


def _tail(folder: Path, pattern: str):
    c = [p for p in Path(folder).glob(pattern) if _vnum(p) >= 0]
    return max(c, key=_vnum) if c else None


def base_python(override: str | None = None) -> str | None:
    """--base-python 明給就用;否則本行程直譯器的 base(venv 底下的系統 python);找不到回 None(不帶旗標)。"""
    if override:
        return override
    base = Path(sys.base_prefix)
    for cand in (base / "python.exe", base / "bin" / "python3", base / "bin" / "python"):
        if cand.is_file():
            return str(cand)
    return None


def behind(repo: Path, run=subprocess.run) -> tuple:
    """(落後幾個提交 | None, 說明)。fetch 失敗照實回 None(不冒充已拉齊)。"""
    f = run(["git", "-C", str(repo), "fetch", "-q", "origin", "main"], capture_output=True, text=True)
    if f.returncode != 0:
        return None, "git fetch 失敗:" + ((f.stderr or "").strip()[:160] or "rc %s" % f.returncode)
    c = run(["git", "-C", str(repo), "rev-list", "--count", "HEAD..origin/main"], capture_output=True, text=True)
    try:
        return int((c.stdout or "").strip()), "HEAD 落後 origin/main %s 個提交" % (c.stdout or "").strip()
    except ValueError:
        return None, "rev-list 讀不到:" + (c.stderr or "").strip()[:160]


def plan_steps(via: Path, bp: str | None, skip_env: bool = False) -> list:
    reg = via / REG
    rows = []
    for name, pat, args, wants_bp, consent in STEPS:
        if skip_env:
            break
        p = _tail(reg, pat)
        a = list(args) + (["--base-python", bp] if wants_bp and bp else [])
        rows.append({"name": name, "path": p, "args": a, "consent": consent})
    return rows


def launch_cmds(py: str) -> list:
    me = str(Path(__file__).resolve())
    return [(sysname, [py, me, *args]) for sysname, args in LAUNCH]


def run_all(via: Path | None = None, plan: bool = False, yes: bool = False, skip_env: bool = False, no_launch: bool = False,
            bp_override: str | None = None, run=subprocess.run, popen=subprocess.Popen, is_windows: bool | None = None,
            ask=None, log=print, write_receipt: bool = True) -> int:
    via = TAIL_HOME.tool_root(Path(__file__).resolve()) if via is None else Path(via)
    repo = via.parent
    py = sys.executable
    bp = base_python(bp_override)
    win = (os.name == "nt") if is_windows is None else is_windows
    rows = plan_steps(via, bp, skip_env)
    cmds = launch_cmds(py)
    log("[all] 倉 %s · base python %s · 步驟 %d · 起跑 %s" % (repo, bp or "(取不到,不帶)", len(rows),
                                                          "不起(--no-launch)" if no_launch else ("各開視窗" if win else "只印指令(非 Windows)")))
    if plan:
        log("  ① 拉齊:git fetch → HEAD 落後 origin/main 就停")
        for i, r in enumerate(rows, 2):
            log("  %s %-12s %s %s" % ("①②③④"[min(i, 3) - 1], r["name"], r["path"].name if r["path"] else "找不到(灰)", " ".join(r["args"])))
        for sysname, c in cmds:
            log("  ④ %s 視窗:%s" % (sysname, " ".join(c[1:])))
        return 0
    res = {"tag": TAG, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "repo": str(repo), "steps": []}
    n, why = behind(repo, run)
    res["steps"].append({"name": "pull", "behind": n, "why": why})
    if n is None or n > 0:
        log("[all] 紅 · %s → 先跑 CGC_MDL143_MergeMedic 尾版 sync --apply --branch main(Invoke-VIA-One-v0115.ps1 all 會先跑)" % why)
        _receipt(via, res, 2, write_receipt)
        return 2
    log("[all] ① 已拉齊(%s)" % why)
    rc_all = 0
    if rows:
        if not TAIL_HOME._yes("②③ 要開網路同意閘(只在子行程)跑 能跑閘 · 環境治理 plan / apply(只 GREEN 非破壞段)?輸入 YES 繼續:", yes) \
                if ask is None else not ask():
            log("[取消] 同意閘未開,②③ 未執行。")
            rows = []
            rc_all = 1
    env = TAIL_HOME._child_env(root=via)
    for r in rows:
        if r["path"] is None:
            log("[all] %s 找不到 → 灰" % r["name"])
            res["steps"].append({"name": r["name"], "rc": 3, "lamp": "GRAY"})
            rc_all = max(rc_all, 2)
            continue
        e = dict(env)
        if r["consent"]:
            e.update({"VIA_NET_CONSENT": "YES", "VIA_SCRAPE_CONSENT": "YES"})     # 只進子行程
        log("[all] %s → %s %s" % (r["name"], r["path"].name, " ".join(r["args"])), flush=True)
        try:
            rc = run([py, str(Path(__file__).resolve()), "--accel-boot", str(r["path"]), *r["args"]], cwd=str(via), env=e).returncode
        except OSError as ex:
            log("[all] %s 起不來:%s" % (r["name"], ex))
            rc = 1
        lamp = {0: "GREEN", 2: "YELLOW", 3: "GRAY"}.get(rc, "RED")
        res["steps"].append({"name": r["name"], "rc": rc, "lamp": lamp})
        log("[all] %s rc %s · %s" % (r["name"], rc, lamp), flush=True)
        rc_all = max(rc_all, 0 if rc == 0 else 2)
    if rows:
        log("[all] 重建 / 移除(via-rebuild · --approve-remove)不在本動詞:照環境治理印的「下一指令」由你自己下。")
    if not no_launch:
        for sysname, c in cmds:
            if win:
                popen(c, cwd=str(via), env=TAIL_HOME._child_env(root=via),
                      creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0x10))
                log("[all] ④ %s 已開新視窗:%s(視窗裡輸入 YES 才跑)" % (sysname, " ".join(c[2:])))
            else:
                log("[all] ④ %s(非 Windows 不開視窗;要跑請自己下):%s" % (sysname, " ".join(c)))
            res["steps"].append({"name": "launch-" + sysname, "window": bool(win), "cmd": c[1:]})
    _receipt(via, res, rc_all, write_receipt)
    log("[all] 畢 · rc %s · 收據 %s" % (rc_all, via / "VIA_Reports" / "vcgc" / "all" / "ALL_latest.json"))
    return rc_all


def _receipt(via: Path, res: dict, rc: int, write: bool) -> None:
    res["rc"] = rc
    if not write:
        return
    d = via / "VIA_Reports" / "vcgc" / "all"
    d.mkdir(parents=True, exist_ok=True)
    (d / "ALL_latest.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


def _opt(a: list, name: str):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None


def cmd_all(args: list) -> int:
    return run_all(plan="--plan" in args, yes="--yes" in args, skip_env="--skip-env" in args,
                   no_launch="--no-launch" in args, bp_override=_opt(args, "--base-python"))


def hub_route(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["all"]:
        rc = PRIOR.accel_gate(a) if "--plan" not in a else None
        return rc if rc is not None else cmd_all(a[1:])
    return _HUB_ROUTE_PREV(a)


def install() -> None:
    CMD_HOME.main = hub_route
    for k, v in NEW_CMDS.items():
        if k not in CMD_HOME.CMD:
            CMD_HOME.COMMANDS.append(dict(v))
            CMD_HOME.CMD[k] = CMD_HOME.COMMANDS[-1]


install()


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["all"]:
        ident = PRIOR.accel_identity()
        print(PRIOR._accel_line(ident), file=sys.stderr, flush=True)
        rc = PRIOR.accel_gate(a, ident) if "--plan" not in a else None
        return rc if rc is not None else cmd_all(a[1:])
    return PRIOR.main(a)


def selftest() -> int:
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(假 git / 假子行程;暫存樹;零網路)===" % TAG, flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 本行程不設同意閘",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+talib", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body))

    class CP:
        def __init__(self, rc=0, out=""):
            self.returncode, self.stdout, self.stderr = rc, out, ""

    def fake_run(behind_n="0", rcs=None):
        calls = []

        def run(cmd, **kw):
            calls.append((cmd, kw))
            if cmd[:1] == ["git"]:
                return CP(0, behind_n if "rev-list" in cmd else "")
            tgt = Path(cmd[3]).name if len(cmd) > 3 else ""
            return CP((rcs or {}).get(tgt.split("_v")[0], 0))
        return run, calls

    with tempfile.TemporaryDirectory(prefix="hub126_") as td:
        via = Path(td) / "VeritasIntelligenceAnalytics"
        reg = via / REG
        reg.mkdir(parents=True)
        for f in ("CGC_MDL137_RunGate_v0101.py", "CGC_MDL137_RunGate_v0102.py", "CGC_MDL135_EnvGovernance_v0117.py"):
            (reg / f).write_text("", encoding="utf-8")
        out = []
        run, calls = fake_run()
        rc0 = run_all(via, plan=True, run=run, log=lambda *a, **k: out.append(" ".join(map(str, a))), write_receipt=False)
        chk("② --plan:列 ① 拉齊 · 三步(尾版 RunGate v0102)· ④ 兩個視窗,零執行",
            rc0 == 0 and not calls and any("RunGate_v0102" in l for l in out) and sum("視窗" in l for l in out) >= 2, out)
        run, calls = fake_run(behind_n="3")
        rc1 = run_all(via, yes=True, run=run, log=lambda *a, **k: None, write_receipt=False, is_windows=False)
        chk("③ HEAD 落後 origin/main → 紅 rc 2,後面一步都不跑", rc1 == 2 and all(c[0][0] == "git" for c in calls), calls)
        env_before = os.environ.get("VIA_NET_CONSENT")
        run, calls = fake_run(rcs={"CGC_MDL137_RunGate": 2})
        opened = []
        rc2 = run_all(via, yes=True, run=run, popen=lambda c, **kw: opened.append((c, kw)), is_windows=True,
                      bp_override="/x/base/python", log=lambda *a, **k: None, write_receipt=False)
        steps = [c for c in calls if c[0][0] != "git"]
        chk("④ 三步依序經 --accel-boot · 環境治理帶 --base-python · 同意閘只在子行程環境(本行程環境前後不變)",
            [Path(c[0][3]).name for c in steps] == ["CGC_MDL137_RunGate_v0102.py", "CGC_MDL135_EnvGovernance_v0117.py", "CGC_MDL135_EnvGovernance_v0117.py"]
            and all(c[0][2] == "--accel-boot" for c in steps)
            and steps[1][0][4:] == ["plan", "--base-python", "/x/base/python"]
            and steps[2][0][4:] == ["apply", "--approve", "--base-python", "/x/base/python"]
            and all(c[1]["env"].get("VIA_NET_CONSENT") == "YES" for c in steps)
            and os.environ.get("VIA_NET_CONSENT") == env_before, steps)
        chk("⑤ 能跑閘黃不擋起跑:Windows 開兩個新視窗(run --vdf-only / --vrn-only · 不帶同意閘)",
            rc2 == 2 and [c[0][-1] for c in opened] == ["--vdf-only", "--vrn-only"]
            and all(kw.get("creationflags") for _, kw in opened)
            and all(kw["env"].get("VIA_NET_CONSENT") != "YES" for _, kw in opened), opened)
        run, calls = fake_run()
        opened2, logs = [], []
        rc3 = run_all(via, yes=True, run=run, popen=lambda c, **kw: opened2.append(c), is_windows=False, ask=lambda: False,
                      log=lambda *a, **k: logs.append(" ".join(map(str, a))), write_receipt=False)
        chk("⑥ 沒輸入 YES → ②③ 不跑(rc 1)· 非 Windows 不開視窗只印兩行指令",
            rc3 == 1 and not [c for c in calls if c[0][0] != "git"] and not opened2
            and sum(l.startswith("[all] ④") and "非 Windows" in l for l in logs) == 2, logs)
        run, calls = fake_run()
        rc4 = run_all(via, yes=True, skip_env=True, no_launch=True, run=run, log=lambda *a, **k: None, write_receipt=True)
        rcpt = json.loads((via / "VIA_Reports" / "vcgc" / "all" / "ALL_latest.json").read_text(encoding="utf-8"))
        chk("⑦ --skip-env --no-launch:只拉齊檢 · 收據寫進暫存樹(rc 0)",
            rc4 == 0 and rcpt["rc"] == 0 and [s["name"] for s in rcpt["steps"]] == ["pull"], rcpt)
        (reg / "CGC_MDL137_RunGate_v0101.py").unlink()
        (reg / "CGC_MDL137_RunGate_v0102.py").unlink()
        run, calls = fake_run()
        rc5 = run_all(via, yes=True, no_launch=True, run=run, log=lambda *a, **k: None, write_receipt=False)
        chk("⑧ 找不到工具 → 那一步灰、其餘照跑", rc5 == 2 and len([c for c in calls if c[0][0] != "git"]) == 2)
    chk("⑨ base python:明給就用;沒給取本行程直譯器的 base", base_python("/given") == "/given" and (base_python() is None or Path(base_python()).is_file()))
    chk("⑩ 動詞 all 已登 COMMANDS · CMD 同一列 · main 經 hub_route(含加速器閘)",
        CMD_HOME.CMD.get("via-all") is CMD_HOME.COMMANDS[-1] or CMD_HOME.CMD.get("via-all") in CMD_HOME.COMMANDS
        and CMD_HOME.main is hub_route)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("⑪ 前版 v0125 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=2400, cwd=str(HERE))
    chk("⑫ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    n = sum(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
