#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0124 — 薄尾(v0123 以前一字不動):PS 設定檔的邏輯全進 Python(動詞 profile · gov)

操作員 2026-12-01:「All functions should be embedded in PY codes … The only function for PS code you just to activate PY codes」
+ 「繼續」(第一批:每天會碰到的 PS)。VIA_ProfileLoader_v0106.ps1 還有自己的邏輯:指令清單快取、舊短令要不要蓋的判斷、
  VIA_ROOT / VIA_CODE_ROOT / FRED_API_KEY 的搬動、via-gov 選擇題、互動式終端才自動開主控台的判斷。本版全搬進來:
  ① 動詞 profile --emit [--py <python>] [--host <名>] [--interactive True|False] [--cmdline "<pwsh 命令列>"]:
     印出 PS 設定檔要建的函式(Invoke-ViaHub · via · via-gov · 指令冊每一個 via-*;舊短令只在「沒有 / 是殘樁」時才建,
     判法照 v0106);互動式主控台(ConsoleHost · 非 -c/-command/-f/-file/-e/-noni · 沒有 CLAUDECODE / VIA_NO_MENU)才在最後加 `via`。
     PS 那一支(VIA_ProfileLoader_v0107)只做:找中樞 → 把這段印出來的文字執行。不經加速器閘(修環境要用得到),也不印 [accel] 行。
  ② 動詞 gov [plan|apply|verify|selftest]:治理一支 Python(docs/handoff/ai/VIA_GovernanceApply 尾版)經加速器預載起跑;
     不帶參數 = Python 選擇題(v0106 在 PS 裡畫的那一份)。
  ③ 中樞一進來(載前版之前)就把環境補齊:VIA_ROOT 沒設 → 使用者環境變數 VIA_ROOT(夾在才用)→ 否則中樞所在 VIA 根;
     VIA_CODE_ROOT 沒設 → 中樞所在夾;FRED_API_KEY:使用者環境變數有值就以它為準(輪替後立刻生效;只在記憶體)。原本是 v0106 每次呼叫前後在 PS 裡搬。
不改任何系統的檔 · 零網路 · 零 TA-Lib · 不設同意閘。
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
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0124"
GOV_FAMILY = "VIA_GovernanceApply"
STUB_RX = "DEPRECATED|Invoke-VIASub|VIA_Launcher"          # v0106:舊短令是這些殘樁才蓋
NO_MENU_FLAGS = re.compile(r"(?i)\s-(c|command|f|file|e|ec|encodedcommand|noni|noninteractive)\b")
GOV_MENU = (("1", "plan", "唯讀:五條車道各列 應做 / 可做 / 略過 與理由(不寫任何檔)"),
            ("2", "apply", "依序 退役合併 → 網路橋 → 加速器 → 參數解耦 → 驗證(每檔先過 TEMP 檢查,不過就還原)"),
            ("3", "verify", "只重跑驗證:新版自測 · 覆蓋矩陣 · ReworkGuard · 編號稽核"),
            ("4", "selftest", "工具自測(暫存夾造資料)"))


def user_env(name: str) -> str | None:
    """Windows 使用者環境變數(HKCU\\Environment);別的平台回 None。前版 v0101 也有一份,但要在載前版之前用,所以這裡先讀。"""
    if os.name != "nt":
        return None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            return winreg.QueryValueEx(k, name)[0] or None
    except OSError:
        return None


def ensure_env(env=None, read=user_env, here: Path = HERE) -> dict:
    """v0106 在 PS 裡做的環境搬動,改在 Python 做;只補沒設的,回補了哪些。"""
    env = os.environ if env is None else env
    done = {}
    if not env.get("VIA_ROOT"):
        u = read("VIA_ROOT")
        env["VIA_ROOT"] = done["VIA_ROOT"] = u if (u and Path(u).is_dir()) else str(here)
    if not env.get("VIA_CODE_ROOT"):
        env["VIA_CODE_ROOT"] = done["VIA_CODE_ROOT"] = str(here)
    u = read("FRED_API_KEY")                  # 使用者層有值就以它為準(via-auth --fred 輪替後立刻生效;v0106 每次呼叫後都刷新;Codex P2)
    if u and env.get("FRED_API_KEY") != u:
        env["FRED_API_KEY"] = u
        done["FRED_API_KEY"] = "(使用者環境變數)"
    return done


ENV_FILLED = ensure_env()                  # 一定要在載前版之前:v0100 匯入時就讀 VIA_ROOT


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
_HUB_ROUTE_PREV = CMD_HOME.main             # v0123 的 hub_route
NEW_CMDS = {
    "via-gov": {"name": "via-gov", "group": "維護", "title": "治理一支 Python(退役合併 · 網路橋 · 加速器 · 參數解耦 · 驗證)",
                "target": ["gov"], "plugin": "docs/handoff/ai/VIA_GovernanceApply 尾版(經加速器預載)",
                "help": "via-gov [plan|apply|verify|selftest];不帶參數 = 選擇題。plan 唯讀;apply 每檔先過 TEMP 檢查,不過就還原。",
                "examples": ["via-gov", "via-gov plan", "via-gov verify"], "ask": [], "replaces": []},
}


def _psq(s: str) -> str:
    """PowerShell 單引號字串(' 變 '')。"""
    return "'" + str(s).replace("'", "''") + "'"


def want_menu(host: str, interactive: str, cmdline: str, env=None) -> bool:
    env = os.environ if env is None else env
    return (str(interactive).lower() == "true" and host == "ConsoleHost" and not NO_MENU_FLAGS.search(" " + (cmdline or ""))
            and not env.get("CLAUDECODE") and not env.get("VIA_NO_MENU"))


def name_pairs() -> list:
    """指令冊的 (短令, 去處):新短令 去處 = 自己;舊短令 去處 = 併入的新短令(同 names --ps)。"""
    out = [(c["name"], c["name"]) for c in CMD_HOME.COMMANDS]
    out += sorted(CMD_HOME.LEGACY.items())
    return out


def emit_profile(py: str, hub: Path, host: str = "", interactive: str = "False", cmdline: str = "", env=None) -> str:
    """PS 設定檔要執行的文字:只有函式定義(每個都轉回 Python)+ 互動式才叫 via。沒有任何判斷留在 .ps1 檔裡。"""
    call = "& %s -X utf8 %s" % (_psq(py), _psq(hub))
    lines = ["$OutputEncoding = [Console]::InputEncoding = [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new()",
             "function global:Invoke-ViaHub { %s @args }" % call,
             "function global:via { Invoke-ViaHub menu }",
             "function global:via-gov { Invoke-ViaHub gov @args }"]
    for name, target in name_pairs():
        if name in ("via", "via-gov"):
            continue
        body = "function global:%s { Invoke-ViaHub x %s @args }" % (name, _psq(name))
        if name == target:
            lines.append(body)
        else:                                  # 舊短令:沒有,或是殘樁(DEPRECATED / Invoke-VIASub / VIA_Launcher)才蓋(v0106 判法)
            lines.append("if (-not (Get-Command %s -CommandType Function,Alias -ErrorAction Ignore) -or "
                         "\"$((Get-Command %s -CommandType Function -ErrorAction Ignore).Definition)\" -match %s) { %s }"
                         % (_psq(name), _psq(name), _psq(STUB_RX), body))
    if want_menu(host, interactive, cmdline, env):
        lines.append("via")
    return "\n".join(lines) + "\n"


def _opt(args: list, key: str, default: str = "") -> str:
    return args[args.index(key) + 1] if key in args and args.index(key) + 1 < len(args) else default


def cmd_profile(args: list) -> int:
    if "--emit" not in args:
        print("[profile] 用法:profile --emit [--py <python>] [--host <名>] [--interactive True|False] [--cmdline <命令列>]", file=sys.stderr)
        return 2
    sys.stdout.write(emit_profile(_opt(args, "--py", "python"), Path(__file__).resolve(), _opt(args, "--host"),
                                  _opt(args, "--interactive", "False"), _opt(args, "--cmdline")))
    return 0


def cmd_gov(args: list, ask=input, run=None) -> int:
    t = TAIL_HOME.find_tail(GOV_FAMILY)
    if not t:
        print("[gov] 找不到 docs/handoff/ai/%s_v*.py(先 git pull)" % GOV_FAMILY, file=sys.stderr)
        return 3
    a = list(args)
    if not a:
        print("\n  VIA 治理(VCGC 工具組裝 · 加速器橋 · 零網路)")
        for k, verb, what in GOV_MENU:
            print("   %s  %-9s %s" % (k, verb, what))
        print("   0  離開")
        try:
            c = ask("  選 0-4 ").strip()
        except EOFError:
            c = "0"
        a = [verb for k, verb, _ in GOV_MENU if k == c][:1]
        if not a:
            return 0
    env = TAIL_HOME._child_env(root=TAIL_HOME.tool_root(t))
    env.pop("VIA_NO_MENU", None)
    return PRIOR.launch(t, a, cwd=TAIL_HOME.tool_root(t), env=env, run=run)


def hub_route(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["profile"]:
        return cmd_profile(a[1:])
    if a[:1] == ["gov"]:
        rc = PRIOR.accel_gate(a)
        return rc if rc is not None else cmd_gov(a[1:])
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
    if a[:1] == ["profile"]:                  # 設定檔每開一個 PS 都叫:不經閘(修環境要用得到)、不印 [accel] 行(stdout 是 PS 程式碼)
        return cmd_profile(a[1:])
    if a[:1] == ["gov"]:
        ident = PRIOR.accel_identity()
        print(PRIOR._accel_line(ident), file=sys.stderr, flush=True)
        rc = PRIOR.accel_gate(a, ident)
        return rc if rc is not None else cmd_gov(a[1:])
    return PRIOR.main(a)


def selftest() -> int:
    import contextlib
    import io
    import subprocess
    import tempfile
    ok = fail = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok, fail = (ok + 1, fail) if cond else (ok, fail + 1)
        print("  [%s] %s%s" % ("PASS" if cond else "FAIL", name, "" if cond else "  ← %s" % (note,)))

    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不設同意閘 · 不 import 他系統 · 不含本機路徑",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+talib", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body)
        and not re.search(r"^\s*(import|from)\s+(VDF_|VRN_|VQG_|VAP_|CGC_)", body, re.M)
        and not re.search(r"[A-Za-z]:\\\\Users|/home/[a-z]", body))
    with tempfile.TemporaryDirectory(prefix="hub124_") as td:
        td = Path(td)
        fake = {"VIA_ROOT": str(td), "FRED_API_KEY": "k"}
        e1, e2, e3, e4 = {}, {"VIA_ROOT": "/keep", "FRED_API_KEY": "old"}, {}, {"FRED_API_KEY": "session"}
        d1 = ensure_env(e1, read=lambda n: fake.get(n), here=Path("/hub"))
        ensure_env(e2, read=lambda n: fake.get(n), here=Path("/hub"))
        ensure_env(e3, read=lambda n: {"VIA_ROOT": str(td / "gone")}.get(n), here=Path("/hub"))
        ensure_env(e4, read=lambda n: None, here=Path("/hub"))
        chk("② 環境補齊:VIA_ROOT 用使用者值(夾在)· 已設不動 · 使用者值夾不在 → 中樞根;VIA_CODE_ROOT = 中樞夾;"
            "FRED 使用者層有值就蓋掉舊值(輪替立刻生效,Codex P2)· 使用者層沒有就留本視窗的",
            e1["VIA_ROOT"] == str(td) and e1["VIA_CODE_ROOT"] == "/hub" and e1["FRED_API_KEY"] == "k" and "FRED_API_KEY" in d1
            and e2["VIA_ROOT"] == "/keep" and e2["FRED_API_KEY"] == "k" and e3["VIA_ROOT"] == "/hub" and e4["FRED_API_KEY"] == "session",
            (e1, e2, e3, e4))
    chk("②b 本行程載前版之前已補 VIA_ROOT / VIA_CODE_ROOT", bool(os.environ.get("VIA_ROOT")) and bool(os.environ.get("VIA_CODE_ROOT")))
    hub = Path("C:/VIA/it's/VCGC_CommandHub_v0124.py")
    txt = emit_profile("python", hub, "ConsoleHost", "True", "pwsh.exe -NoLogo", env={})
    lines = txt.splitlines()
    news = [c["name"] for c in CMD_HOME.COMMANDS if c["name"] not in ("via", "via-gov")]
    legacy = sorted(CMD_HOME.LEGACY)
    chk("③ profile --emit:Invoke-ViaHub 叫中樞(路徑單引號轉義)· via / via-gov · 指令冊每個新短令一個函式 · 每個舊短令一行守門 · 互動式最後一行 via",
        lines[1] == "function global:Invoke-ViaHub { & 'python' -X utf8 'C:/VIA/it''s/VCGC_CommandHub_v0124.py' @args }"
        and "function global:via { Invoke-ViaHub menu }" in lines and "function global:via-gov { Invoke-ViaHub gov @args }" in lines
        and all(("function global:%s { Invoke-ViaHub x '%s' @args }" % (n, n)) in lines for n in news)
        and sum(1 for ln in lines if ln.startswith("if (-not (Get-Command ")) == len(legacy) and lines[-1] == "via",
        (lines[:2], lines[-1], len(news), len(legacy)))
    no_menu = [emit_profile("python", hub, h, i, c, env=e).splitlines()[-1]
               for h, i, c, e in (("ConsoleHost", "True", "pwsh -File x.ps1", {}), ("ConsoleHost", "False", "pwsh", {}),
                                  ("Visual Studio Code Host", "True", "pwsh", {}), ("ConsoleHost", "True", "pwsh", {"CLAUDECODE": "1"}),
                                  ("ConsoleHost", "True", "pwsh", {"VIA_NO_MENU": "1"}), ("ConsoleHost", "True", "pwsh -NonInteractive", {}))]
    chk("④ 不自動開主控台:-File · 非互動 · 非 ConsoleHost · CLAUDECODE · VIA_NO_MENU · -NonInteractive(v0106 判法)",
        all(x != "via" for x in no_menu), no_menu)
    chk("⑤ emit 只有函式定義、編碼設定、舊短令守門與最後的 via(沒有別的 PS 邏輯)",
        all(ln.startswith(("$OutputEncoding", "function global:", "if (-not (Get-Command ")) or ln == "via" for ln in lines))
    cp = subprocess.run([sys.executable, str(Path(__file__).resolve()), "profile", "--emit", "--py", "python", "--host", "ConsoleHost",
                         "--interactive", "False", "--cmdline", "pwsh"], capture_output=True, text=True, timeout=120,
                        env={**os.environ, "VIA_ACCEL_REQUIRED": "1"})
    chk("⑥ 真子行程 profile --emit:rc 0 · stdout 第一行是編碼設定 · stderr 沒有 [accel] 行 · 有 via-py / via-gov",
        cp.returncode == 0 and cp.stdout.startswith("$OutputEncoding") and "[accel]" not in cp.stderr
        and "function global:via-py " in cp.stdout and "function global:via-gov " in cp.stdout, (cp.returncode, cp.stderr[-200:]))
    calls = []

    class _CP:
        returncode = 0

    def fake_run(cmd, **kw):
        calls.append(cmd)
        return _CP()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        rc0 = cmd_gov([], ask=lambda _p: "0", run=fake_run)
        rc2 = cmd_gov([], ask=lambda _p: "2", run=fake_run)
        rcp = cmd_gov(["plan"], run=fake_run)
    chk("⑦ gov:選 0 不跑 · 選 2 = apply · 直給 plan;都經 --accel-boot 起 VIA_GovernanceApply 尾版",
        rc0 == 0 and rc2 == 0 and rcp == 0 and len(calls) == 2 and calls[0][2] == "--accel-boot"
        and Path(calls[0][3]).name.startswith(GOV_FAMILY) and calls[0][4:] == ["apply"] and calls[1][4:] == ["plan"], calls)
    G = vars(PRIOR)
    saved = G["VIA_ACCEL"]
    G["VIA_ACCEL"] = None
    old_req = os.environ.pop("VIA_ACCEL_REQUIRED", None)
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc_gov = CMD_HOME.dispatch("via-gov", ["plan"])
            rc_prof = hub_route(["profile", "--emit"])
    finally:
        G["VIA_ACCEL"] = saved
        if old_req is not None:
            os.environ["VIA_ACCEL_REQUIRED"] = old_req
    chk("⑧ 加速器載不到時:via-gov 經選單 / x 路也回 3;profile 照放行(開 PS 不能被卡住)", rc_gov == 3 and rc_prof == 0, (rc_gov, rc_prof))
    with contextlib.redirect_stdout(io.StringIO()) as nps:
        CMD_HOME.cmd_names(True)
    chk("⑨ via-gov 進指令冊 COMMANDS(names --ps · help · 選單)", "via-gov" in nps.getvalue() and any(c is CMD_HOME.CMD["via-gov"] for c in CMD_HOME.COMMANDS))
    loader = HERE / "VIA_ProfileLoader_v0107.ps1"
    prof = PRIOR.ps_profile(loader.read_text(encoding="utf-8")) if loader.is_file() else {"kind": "MISSING"}
    chk("⑩ VIA_ProfileLoader_v0107.ps1 是薄殼(PS 普查同一把尺)", prof["kind"] == "THIN", prof)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑪ 前版 v0123 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    pr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, timeout=900,
                        env=TAIL_HOME._child_env())
    chk("⑫ 直接前版 %s 自測單獨跑過" % PRIOR_PATH.name, pr.returncode == 0, pr.stdout[-300:])
    print("[計] %s 自測 %d/%d %s" % (TAG, ok, ok + fail, "PASS" if not fail else "FAIL"))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
