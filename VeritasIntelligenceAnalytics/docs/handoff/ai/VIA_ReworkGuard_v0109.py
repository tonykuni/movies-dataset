#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_ReworkGuard v0109 — 薄尾(v0108 以前一字不動):R11「*KEY* = 長常數」不再把小寫蛇形標籤當金鑰。

VCGC-REQ382 誤判:NLP OneEngine 主幹搬到 VIA_VCGC_NLP 時,`tokenizer_used = "unicode_rules_not_linguistic_ws"`
(變數名含 token、值是四個以上小寫英文字用底線接起來的說明標籤)被當成金鑰 → R11 紅。同 v0103 的前例(VIA 版號檔名本體不算):
  looks_secret 再排除「全小寫英文字 + 底線、至少三段」的標籤;其餘照舊 —— ghp_ / sk- / AKIA / xox 樣式照樣紅,
  *KEY* = 32 位十六進位、混合英數長常數照樣紅;值不印。
另:R2 疊在本 PR 上面的開著 PR(頭含本 HEAD,例 #915 疊在 #914 上)只比它在本 HEAD 之上新增的,
不再拿它從 base 起整段(含本 PR 自己的檔與號)跟本 PR 比 —— 前版只略過「疊在下面」的(祖先),疊在上面的會撞自己。
自測的加速器檢查:樹上沒有 VIA_SuperAccel_Module.py(CI 暫存夾)→ 灰、不算數(同 v0108)。
注意:CI 的 rework-guard 跑 base 分支上的守門檔,本版要進到 base 後 CI 才會用到。
用法同前版:python VIA_ReworkGuard_v0109.py check [--fetch-prs] | report | causes | hook … | --selftest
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
import ast
import json
import os
import importlib.util
import re
import sys
from pathlib import Path

VERSION = "v0109"
HERE = Path(__file__).resolve()
FAMILY = "VIA_ReworkGuard"
TAG = "VIA_ReworkGuard " + VERSION


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0109", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
BASE = PRIOR.BASE
VERSIONED_STEM = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*_v\d{4}")
SNAKE_LABEL = re.compile(r"[a-z]+(?:_[a-z]+){2,}")


def looks_secret(value: str) -> bool:
    """同 v0103(24 字以上、英數 _ -、不是全大寫、不是 VIA 版號檔名本體),再排除小寫蛇形標籤(至少三段純小寫英文字)。"""
    return (bool(re.fullmatch(r"[A-Za-z0-9_\-]{24,}", value)) and not value.isupper()
            and not VERSIONED_STEM.fullmatch(value) and not SNAKE_LABEL.fullmatch(value))


def d_secret(repo, files) -> list:
    out = []
    for p in files:
        src = BASE.read(repo, p)
        if not src:
            continue
        hit = next((rx.pattern[:12] for rx in BASE.SECRET_RX if rx.search(src)), None)
        if not hit and p.endswith(".py"):
            for n in ast.walk(BASE._parse(src) or ast.Module(body=[], type_ignores=[])):
                if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                    names = [t.id if isinstance(t, ast.Name) else getattr(t, "attr", "") for t in n.targets]
                    if any(BASE.SECRET_NAME.search(x or "") for x in names) and looks_secret(n.value.value):
                        hit = "*KEY* = 長常數"
                        break
        if hit:
            out.append(("RED", "R11", f"`{p}` 含疑似金鑰({hit};值不印)→ 遮罩 <REDACTED:…> 並作廢重發"))
    return out


_PREV_OPENPR = BASE.d_openpr                            # v0104 批次版(PRIOR._install 已換上)


def _v0101():
    m = PRIOR
    while m is not None and "v0101" not in getattr(m, "__name__", ""):
        m = getattr(m, "PRIOR", None)
    return m


def pr_tip(repo) -> str:
    """本 PR 真正的頭:CI(actions/checkout 的 pull_request 預設)檢出的是 GitHub 合成的合併提交(父 = base 尖 · PR 頭)
    → 取第二個父;一般檢出(單父)就是 HEAD 本身。
    PR 頭自己就是合併提交(把下層 PR 併上來)時,第二個父是被併進來的分支,不是 PR 頭
    → 有 GitHub 事件檔(GITHUB_EVENT_PATH 的 pull_request.head.sha)且本地有這個提交就用它(2026-12-12 #915 CI 誤紅)。"""
    ev = os.environ.get("GITHUB_EVENT_PATH")
    if ev:
        try:
            sha = (json.loads(Path(ev).read_text(encoding="utf-8")).get("pull_request") or {}).get("head", {}).get("sha")
            if sha:
                BASE.git(repo, "cat-file", "-e", sha + "^{commit}")
                return sha
        except (OSError, ValueError, RuntimeError, AttributeError):
            pass
    try:
        parents = BASE.git(repo, "rev-list", "--parents", "-n", "1", "HEAD").split()
    except RuntimeError:
        return "HEAD"
    return parents[2] if len(parents) == 3 else "HEAD"


def d_openpr(repo, base, ch, fetch: bool, open_prs: set | None = None) -> list:
    """同 v0104;疊在本 PR 上面的開著 PR(頭含本 HEAD)改以本 HEAD 為起點比,只看它自己新增的。"""
    if fetch:
        BASE.git(repo, "fetch", "-q", "origin", "+refs/pull/*/head:refs/remotes/pr/*", check=False)
    op = BASE.open_pr_list() if open_prs is None else {str(x) for x in open_prs}
    if op is None:                                    # 沒有開著清單(本機只亮黃):照前版
        return _PREV_OPENPR(repo, base, ch, False, None)
    tip = pr_tip(repo)
    try:
        desc = {r.split("/")[-1] for r in BASE.git(repo, "for-each-ref", "--format=%(refname)", f"--contains={tip}",
                                                    "refs/remotes/pr/").split() if r}
    except RuntimeError:
        desc = set()
    desc &= op
    out = _PREV_OPENPR(repo, base, ch, False, op - desc)
    if desc:
        above = [x for x in _PREV_OPENPR(repo, tip, ch, False, desc) if x[0] != "GRAY"]
        if above:
            out = [x for x in out if x[0] != "GRAY"] + above
    return out


def run_check(*a, **kw) -> dict:
    r = PRIOR.run_check(*a, **kw)
    r["tool"] = TAG
    return r


def _install():
    PRIOR._install()
    BASE.d_secret = d_secret
    BASE.d_openpr = d_openpr
    v1 = _v0101()
    if v1 is not None:
        v1.d_openpr = d_openpr
    BASE.run_check = run_check
    BASE.TAG = TAG
    for c in BASE.CAUSES:
        c["cmd"] = c["cmd"].replace(PRIOR_PATH.name, HERE.name)


def _uninstall():
    for c in BASE.CAUSES:                              # 指令字串換回前版檔名,前版鏈自測才對得上
        c["cmd"] = c["cmd"].replace(HERE.name, PRIOR_PATH.name)
    PRIOR._install()


_install()


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  ← {note}"))

    print(f"=== {TAG} · 薄尾自測(R11 小寫蛇形標籤不算金鑰)===")
    _uninstall()                                       # 前版自測量前版那套(同 ToolActivate v0115 前例)
    try:
        rc = PRIOR.selftest()
    finally:
        _install()
    chk("前版自測過", rc == 0, f"rc {rc}")
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        files = {
            "label.py": "tokenizer_used = 'unicode_rules_not_linguistic_ws'\n",
            "fred.py": "FRED_API_KEY = 'abcdef0123456789abcdef0123456789'\n",
            "mixed.py": "ACCESS_TOKEN = 'aB3dE5fG7hJ9kL1mN3pQ5rS7tU9'\n",
            "lowerkey.py": "api_key = 'abcdefghijklmnopqrstuvwxyzabcd'\n",
            "two.py": "secret_hint = 'abcdefghijklm_nopqrstuvwxyz'\n",
            "gh.py": "x = 'ghp_" + "A" * 36 + "'\n",
        }
        for k, v in files.items():
            (t / k).write_text(v, encoding="utf-8")
        hits = {k: bool(d_secret(t, [k])) for k in files}
    chk("小寫蛇形標籤(至少三段)不算 → tokenizer_used 不紅", not hits["label.py"], hits)
    chk("32 位十六進位 · 混合英數 · 無底線小寫長串 · 兩段蛇形 · ghp_ → 照樣紅",
        hits["fred.py"] and hits["mixed.py"] and hits["lowerkey.py"] and hits["two.py"] and hits["gh.py"], hits)
    chk("BASE.d_secret 換成本版", BASE.d_secret is d_secret)
    import os
    import shutil
    import subprocess
    td2 = Path(tempfile.mkdtemp(prefix="via_rework109_"))
    env = dict(os.environ, GIT_AUTHOR_NAME="fx", GIT_AUTHOR_EMAIL="fx@fx", GIT_COMMITTER_NAME="fx", GIT_COMMITTER_EMAIL="fx@fx")

    def g(*a):
        return subprocess.run(["git", "-C", str(td2), *a], capture_output=True, text=True, env=env, check=True).stdout.strip()
    try:
        g("init", "-q", "-b", "main")
        (td2 / "a.txt").write_text("a\n", encoding="utf-8")
        g("add", "-A"); g("commit", "-q", "-m", "base")
        g("update-ref", "refs/remotes/origin/main", "HEAD")
        b0 = g("rev-parse", "HEAD")
        g("checkout", "-q", "-b", "mine")
        (td2 / "Tool_v0100.py").write_text("X = 1\n", encoding="utf-8")
        g("add", "-A"); g("commit", "-q", "-m", "mine")
        g("checkout", "-q", "-b", "above")
        (td2 / "Next_v0100.py").write_text("Y = 1\n", encoding="utf-8")
        g("add", "-A"); g("commit", "-q", "-m", "above")
        g("update-ref", "refs/remotes/pr/7", "HEAD")                      # 疊在上面(含 mine 的檔)
        g("checkout", "-q", "-b", "side", b0)
        (td2 / "Tool_v0100.py").write_text("Z = 2\n", encoding="utf-8")
        g("add", "-A"); g("commit", "-q", "-m", "side")
        g("update-ref", "refs/remotes/pr/8", "HEAD")                      # 旁支 · 真撞同檔名
        g("checkout", "-q", "mine")
        ch = {"A": ["Tool_v0100.py"], "U": [], "M": [], "D": []}
        stacked = d_openpr(str(td2), "origin/main", ch, False, {"7"})
        g("checkout", "-q", "--detach", "origin/main")                    # 照 CI:檢出合成合併提交(main 尖 + mine)
        g("merge", "-q", "--no-ff", "--no-edit", "mine")
        merged = d_openpr(str(td2), "origin/main", ch, False, {"7", "8"})
        g("checkout", "-q", "mine")
        both = d_openpr(str(td2), "origin/main", ch, False, {"7", "8"})
        prev = _PREV_OPENPR(str(td2), "origin/main", ch, False, {"7"})
        g("checkout", "-q", "-b", "below", b0)                            # PR 頭自己是合併提交(把下層 PR 併上來)
        (td2 / "below.txt").write_text("b\n", encoding="utf-8")
        g("add", "-A"); g("commit", "-q", "-m", "below")
        below = g("rev-parse", "HEAD")
        g("checkout", "-q", "mine")
        g("merge", "-q", "--no-ff", "--no-edit", "below")
        head_m = g("rev-parse", "HEAD")
        evf = Path(tempfile.mkdtemp(prefix="via_rework109_ev_")) / "event.json"
        evf.write_text(json.dumps({"pull_request": {"head": {"sha": head_m}}}), encoding="utf-8")
        old_ev = os.environ.pop("GITHUB_EVENT_PATH", None)
        try:
            tip_plain = pr_tip(str(td2))
            os.environ["GITHUB_EVENT_PATH"] = str(evf)
            tip_ev = pr_tip(str(td2))
            evf.write_text(json.dumps({"pull_request": {"head": {"sha": "0" * 40}}}), encoding="utf-8")
            tip_bad = pr_tip(str(td2))
        finally:
            os.environ.pop("GITHUB_EVENT_PATH", None)
            if old_ev is not None:
                os.environ["GITHUB_EVENT_PATH"] = old_ev
            shutil.rmtree(evf.parent, ignore_errors=True)
    finally:
        shutil.rmtree(td2, ignore_errors=True)
    chk("R2:疊在上面的開著 PR(含本 PR 的檔)不算撞;旁支真撞照樣紅(前版會誤紅)",
        not any(x[0] == "RED" for x in stacked) and any(x[0] == "RED" and "#8" in x[2] for x in both)
        and not any("#7" in x[2] for x in both) and any(x[0] == "RED" and "#7" in x[2] for x in prev), (stacked, both, prev))
    chk("CI 檢出的是合成合併提交時,照樣認得疊在上面的 PR(取第二個父當本 PR 頭);旁支照樣紅",
        not any(x[0] == "RED" and "#7" in x[2] for x in merged) and any(x[0] == "RED" and "#8" in x[2] for x in merged), merged)
    chk("PR 頭自己是合併提交:有事件檔就用 pull_request.head.sha(不誤取被併進來的分支);事件檔的提交不在本地 → 退回舊判斷",
        tip_ev == head_m and tip_plain == below and tip_bad == below, (tip_ev, tip_plain, tip_bad, head_m, below))
    chk("BASE.d_openpr 換成本版", BASE.d_openpr is d_openpr)
    acc_file = next((q / "supportive modules" / "VIA_SuperAccel_Module.py" for q in Path(__file__).resolve().parents
                     if (q / "supportive modules" / "VIA_SuperAccel_Module.py").exists()), None)
    if acc_file is None:                 # 同 v0108:CI 把守門抽到暫存夾跑,樹上沒有加速器 → 灰,不算數
        print("  [GRAY] 加速器橋:這棵樹上沒有 VIA_SuperAccel_Module.py(CI 暫存夾)→ 載入檢查未跑", flush=True)
    else:
        chk("加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None, str(acc_file))
    n = sum(ok)
    print(f"[{'PASS' if n == len(ok) else 'FAIL'}] {TAG} selftest · {n}/{len(ok)}")
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["hook"]:
        return PRIOR.main(a)
    if "--hook" in a:                                  # 同 v0108:hook 模式旗標
        a.remove("--hook")
        import os
        os.environ[PRIOR.HOOK_ENV] = "1"
    _install()                                         # 不叫 PRIOR.main(它會把 d_secret 換回前版)
    return BASE.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
