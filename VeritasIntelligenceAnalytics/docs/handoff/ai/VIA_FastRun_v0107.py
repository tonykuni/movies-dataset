#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_FastRun v0107 — 薄尾(v0100–v0106 一字不動):precheck 的 envgov 道用基準冊指定的 BASE 直譯器量

主機 2026-11-30 實錄:precheck(v0106)兩輪防九頭龍都綠,但隨後操作員下 `via-envgov apply --approve`
  被 L94 擋下:「BASE 換了一支直譯器:上一跑 3.12.12 @ envs\\via_core_312\\Scripts\\python.exe(件 283)
  → 本跑 3.13.7 @ C:\\Python313\\python.exe(件 736)」。根因:CGC_MDL135 的 BASE = 「誰在跑我」
  (`bp = base_python or sys.executable`);主機的 `python` 是 via_core_312,precheck 的 envgov 道就拿它當 BASE 量,
  還把這一跑寫成 RUN_latest —— 檢查本身零安裝,卻留下一筆「BASE 不對」的上一跑,下一步的 apply 因此被擋。
  基準冊 VIA_EnvGovernance_Baseline 尾版寫明 base = 系統直譯器、python_expected = 3.13。
本版:
  ① envgov 道一律帶 `--base-python <BASE>`;BASE 依序取:環境變數 VIA_BASE_PYTHON(檔在才算)→ 基準冊 python_expected
     的系統直譯器(Windows `py -<版>`;其他平台 PATH 上的 python<版>)→ 都找不到才用本直譯器並在摘要標黃。
  ② 開頭印一行「BASE · 版本 · 路徑 · 來源」,收據 PRECHECK.txt 也記;操作員一眼看得出量的是哪一支。
  其餘(步驟 0 · 三道並行 · 防九頭龍 · 降壓 · 心跳 · 遙測 · --timeout)照 v0106。
用法:python VIA_FastRun_v0107.py --set precheck [--timeout 秒] | 其餘照前版 | --selftest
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
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "VIA_FastRun"
TAG = "VIA_FastRun v0107"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0107", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0106
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
P2, BASE = PRIOR.P2, PRIOR.BASE
VIA, MARK = BASE.VIA, BASE.MARK
_JOBS0 = PRIOR.precheck_jobs
_PRECHECK0 = PRIOR.precheck
_BASE_INFO: dict = {}


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def expected_python(via: Path = VIA) -> str:
    """基準冊尾版的 base.python_expected(例 '3.13');讀不到回空字串。"""
    hits = [p for p in (via / "supportive modules" / "registry").glob("VIA_EnvGovernance_Baseline_v*.json") if _vnum(p) >= 0]
    if not hits:
        return ""
    try:
        return str((json.loads(max(hits, key=_vnum).read_text(encoding="utf-8")).get("base") or {}).get("python_expected") or "")
    except (OSError, ValueError):
        return ""


def _ask(exe_argv: list):
    """回 (sys.executable, 版本, 是不是 venv);跑不起來 → None。"""
    try:
        r = subprocess.run([*exe_argv, "-c", "import sys,platform;print(sys.executable);print(platform.python_version());"
                            "print(int(sys.prefix != getattr(sys, 'base_prefix', sys.prefix)))"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [ln.strip() for ln in r.stdout.splitlines() if ln.strip()]
    if r.returncode != 0 or len(lines) < 3 or not Path(lines[0]).is_file():
        return None
    return lines[0], lines[1], lines[2] == "1"


def resolve_base(via: Path = VIA, env: dict | None = None, which=shutil.which, ask=_ask, me: tuple | None = None) -> dict:
    """envgov 道要用的 BASE:VIA_BASE_PYTHON → 基準冊 python_expected 的系統直譯器(不收 venv;PR #810 Codex P2)
    → 本直譯器(是 venv 就換成它背後的 base 直譯器)→ 都不合基準冊版本 → 照用並標黃。"""
    env = os.environ if env is None else env
    want = expected_python(via)
    ov = env.get("VIA_BASE_PYTHON", "")
    if ov and Path(ov).is_file():
        got = ask([ov])
        return {"exe": ov, "python": got[1] if got else "?", "source": "VIA_BASE_PYTHON", "expected": want, "lamp": "GREEN"}
    if want:
        cands = [["py", "-" + want]] if os.name == "nt" and which("py") else []
        w = which("python" + want)
        if w:
            cands.append([w])
        for c in cands:
            got = ask(c)
            if got and got[1].startswith(want) and not got[2]:
                return {"exe": got[0], "python": got[1], "source": "基準冊 python_expected %s(%s)" % (want, " ".join(c)),
                        "expected": want, "lamp": "GREEN"}
    import platform
    if me is None:
        is_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
        me = (sys.executable, platform.python_version(), is_venv, getattr(sys, "_base_executable", "") or "")
    exe, ver, is_venv, base_exe = me
    if is_venv and base_exe and Path(base_exe).is_file():
        got = ask([base_exe])
        if got and not got[2]:
            exe, ver, is_venv = got[0], got[1], False
    ok = bool(want) and ver.startswith(want) and not is_venv
    why = "" if ok else ("(本直譯器是 venv · " if is_venv else "(") + "找不到基準冊要的 %s 系統直譯器 · 量的 BASE 可能不對)" % (want or "?")
    return {"exe": exe, "python": ver, "source": "本直譯器" + why, "expected": want, "lamp": "GREEN" if ok else "YELLOW"}


def precheck_jobs(via: Path = VIA, py: str = sys.executable, cap: int = PRIOR.LANE_CAP, base: dict | None = None) -> tuple:
    """同 v0106;envgov 道加 --base-python <BASE>(BASE 照 resolve_base)。"""
    jobs, skipped = _JOBS0(via, py, cap)
    base = base or resolve_base(via)
    _BASE_INFO.clear()
    _BASE_INFO.update(base)
    for j in jobs:
        if j["name"] == "precheck:envgov" and "--base-python" not in j["argv"]:
            j["argv"] = [*j["argv"], "--base-python", base["exe"]]
    if base["lamp"] != "GREEN":
        skipped.append("precheck:envgov:base(%s)" % base["source"])
    return jobs, skipped


def precheck(cap: int = PRIOR.LANE_CAP, repo: Path = PRIOR.REPO, jobs: list | None = None, out: Path | None = None, say=None,
             beat: float = PRIOR.BEAT) -> int:
    say = say or BASE.say
    if jobs is None:
        jobs, skipped0 = precheck_jobs(cap=cap)
        b = _BASE_INFO
        say("BASE · %s · %s · 來源 %s(基準冊要 %s)" % (b.get("python"), b.get("exe"), b.get("source"), b.get("expected") or "?"))
        orig = PRIOR.precheck_jobs
        PRIOR.precheck_jobs = lambda **kw: (jobs, skipped0)       # v0106 precheck 用這份工作清單(含 --base-python)
        try:
            return _PRECHECK0(cap=cap, repo=repo, jobs=None, out=out, say=say, beat=beat)
        finally:
            PRIOR.precheck_jobs = orig
    return _PRECHECK0(cap=cap, repo=repo, jobs=jobs, out=out, say=say, beat=beat)


def _install():
    PRIOR.TAG = TAG
    BASE.HERE, BASE.TAG = HERE, TAG
    P2.HERE = HERE                                     # 經 VCGC 重新進來時跑本檔


_install()


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if PRIOR._is_precheck(a):
        if os.environ.get("VIA_FROM_VCGC") != "YES":
            lamp, why = PRIOR.git_sync()
            print("%s 步驟 0 · 同步 · %s · %s" % (MARK, lamp, why), flush=True)
            if lamp == "RED":
                return 1
            return P2.via_vcgc(a)
        PRIOR._lower_priority()
        return precheck(PRIOR._cap(a))
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    import io
    import contextlib
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(假直譯器 · 暫存夾 · 零安裝 · 零網路)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 掛在比自己小的最大版上(glob 取)· 經 VCGC 重新進來跑本檔", 0 <= _vnum(PRIOR_PATH) < _vnum(HERE)
        and callable(getattr(PRIOR, "precheck_jobs", None)) and P2.HERE == HERE and BASE.HERE == HERE)
    want = expected_python()
    chk("③ 讀到基準冊尾版的 python_expected(真冊)", bool(re.match(r"^3\.\d+$", want)), want)
    with tempfile.TemporaryDirectory() as td:
        fake = Path(td) / "python_fake"
        fake.write_text("x", encoding="utf-8")
        sysb = Path(td) / "python_sys"
        sysb.write_text("x", encoding="utf-8")
        b1 = resolve_base(env={"VIA_BASE_PYTHON": str(fake)}, ask=lambda c: (str(fake), want + ".9", False))
        b2 = resolve_base(env={}, which=lambda n: "/x/python" + want if n == "python" + want else None,
                          ask=lambda c: (str(fake), want + ".7", False))
        mine = (sys.executable, want + ".1", False, "")
        b3 = resolve_base(env={}, which=lambda n: None, ask=lambda c: None, me=mine)
        b4 = resolve_base(env={"VIA_BASE_PYTHON": str(Path(td) / "missing")}, which=lambda n: None, ask=lambda c: None, me=mine)
        b5 = resolve_base(env={}, which=lambda n: "/venv/python" + want if n == "python" + want else None,
                          ask=lambda c: ("/venv/python", want + ".7", True) if c[0].startswith("/venv") else (str(sysb), want + ".7", False),
                          me=("/venv/python", want + ".7", True, str(sysb)))
        b6 = resolve_base(env={}, which=lambda n: None, ask=lambda c: None, me=("/venv/python", want + ".7", True, ""))
    chk("④ BASE 取法:VIA_BASE_PYTHON 優先 · 再取基準冊版本的系統直譯器 · 都沒有才用本直譯器 · 指定的檔不在就不採用 ·"
        " 自動找到的是 venv 就不收、本直譯器是 venv 就換成它背後的 base(Codex P2)· 換不了 → 黃",
        b1["source"] == "VIA_BASE_PYTHON" and b1["lamp"] == "GREEN" and b2["source"].startswith("基準冊") and b2["python"].startswith(want)
        and b3["source"].startswith("本直譯器") and b3["exe"] == sys.executable and b3["lamp"] == "GREEN"
        and b4["source"].startswith("本直譯器") and b5["exe"] == str(sysb) and b5["lamp"] == "GREEN"
        and b6["lamp"] == "YELLOW" and "venv" in b6["source"], (b1, b2, b3, b4, b5, b6))
    jobs, skipped = precheck_jobs(base={"exe": "/sys/python3.13", "python": "3.13.7", "source": "測", "expected": want, "lamp": "GREEN"})
    eg = next((j for j in jobs if j["name"] == "precheck:envgov"), None)
    others = [j for j in jobs if j["name"] != "precheck:envgov"]
    chk("⑤ envgov 道帶 --base-python <BASE>(主機實錄:不帶就用「誰在跑我」= via_core_312 → apply 被 L94 擋)· 另兩道不動",
        eg is not None and eg["argv"][-2:] == ["--base-python", "/sys/python3.13"] and eg["argv"][2] == "run"
        and all("--base-python" not in j["argv"] for j in others) and len(jobs) == 3, eg)
    jy, sy = precheck_jobs(base={"exe": sys.executable, "python": "3.0", "source": "本直譯器(找不到)", "expected": want, "lamp": "YELLOW"})
    chk("⑥ 找不到基準冊要的直譯器 → 照樣跑但列一筆略過(摘要變黃,不假裝綠)", any(s.startswith("precheck:envgov:base") for s in sy), sy)
    seen = {}

    def fake_pre(cap, repo, jobs, out, say, beat):
        seen["jobs"] = PRIOR.precheck_jobs()[0] if jobs is None else jobs
        return 0
    keep = (_PRECHECK0,)
    globals()["_PRECHECK0"] = fake_pre
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            precheck(cap=5)
    finally:
        globals()["_PRECHECK0"] = keep[0]
    eg2 = next((j for j in seen.get("jobs", []) if j["name"] == "precheck:envgov"), None)
    chk("⑦ 走 v0106 的 precheck 時用的是帶 --base-python 的清單 · 開頭印出 BASE 那一行 · 跑完 v0106 的 precheck_jobs 還原",
        eg2 is not None and "--base-python" in eg2["argv"] and "BASE · " in buf.getvalue() and PRIOR.precheck_jobs is _JOBS0
        and all(j["timeout"] == 5 for j in seen["jobs"]), (buf.getvalue()[-200:], eg2))
    env = dict(os.environ, PYTHONUTF8="1")
    for k in ("VIA_NET_CONSENT", "VIA_SCRAPE_CONSENT"):
        env.pop(k, None)
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=1800)
    chk("⑧ 直接前版 v0106 自測(乾淨子行程 · 不帶同意閘)rc 0", r.returncode == 0, r.stdout[-300:])
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    writes_env = any(isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Attribute)
                     and n.value.attr == "environ" for n in ast.walk(tree))
    chk("⑨ 第 3 行標記 · 語法樹真匯入加速器 · 本檔不出網 · 不改本行程的 os.environ",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names) and not writes_env, sorted(names))
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
