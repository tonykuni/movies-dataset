#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_ReworkGuard v0106 — 薄尾(v0105 以前一字不動;已鎖成功,修改開新版):鉤模式檢查「要提交的那一份」(index)

PR #784 Codex P2:v0105 的 pre-commit 鉤叫 `check --hook`,但 changed() 列的是工作樹、read() 讀的是磁碟,
所以「暫存了含金鑰的版本、工作樹又改乾淨」時,鉤只看到乾淨的工作樹,含金鑰的版本照樣提交。
本版只在鉤模式(`--hook` / VIA_REWORK_HOOK=1)換三件事,一般 `check` 與 CI 完全照舊:
  ① 改動清單 = 已提交(base...HEAD)+ 已暫存(git diff --cached);未暫存的工作樹改動與未追蹤檔不算(它們不會被提交)
  ② 讀檔內容 = index(git show :<path>),不讀磁碟 → 金鑰 · 橋 · 寫法類偵測器看的就是要提交的位元
  ③ 已鎖成功檔的比對改用 index 的位元(v0100 那條讀磁碟的「工作樹改了位元」在鉤模式拿掉,換成 index 版)
其餘全照 v0105(XOWN · XIMP · 鉤模式不算 git 自己的 index.lock)。
用法同 v0105:python VIA_ReworkGuard_v0106.py check [--fetch-prs] [--hook] | report | causes | hook install|status | --selftest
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
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

VERSION = "v0106"
HERE = Path(__file__).resolve()
FAMILY = "VIA_ReworkGuard"
TAG = "VIA_ReworkGuard " + VERSION


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0106", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
BASE = PRIOR.BASE                                         # v0100:run_check 本體 · changed · read
V1 = PRIOR.PRIOR.V1                                       # v0101:d_localpath 用它自己綁的 read
VIA = BASE.VIA
HOOK_ENV = PRIOR.HOOK_ENV
_PRIOR_RUN_CHECK, _PRIOR_TAG = PRIOR.run_check, PRIOR.TAG
_DISK = {"changed": BASE.changed, "read": BASE.read, "v1_read": V1.read}
_DISK_LOCK_MSG = "工作樹改了位元(未提交)"


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def hook_mode() -> bool:
    return os.environ.get(HOOK_ENV) == "1"


def _git(repo, *a, binary=False):
    cp = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=not binary)
    return cp.stdout if cp.returncode == 0 else (b"" if binary else "")


def show_index(repo, p):
    """index 裡的位元。回 (讀到沒有, 位元):讀不到(不在 index)= (False, b"");空檔 = (True, b"")——兩者要分開(#785 Codex P2)。"""
    cp = subprocess.run(["git", "-C", str(repo), "show", f":{p}"], capture_output=True)
    return (cp.returncode == 0, cp.stdout if cp.returncode == 0 else b"")


def index_changed(repo, base, head) -> dict:
    """要提交的最終樣子 對 merge-base(base, head):一次 `git diff --cached <merge-base>`,
    已提交又暫存的改動照「index 的最終狀態」歸類(先刪後又暫存加回 = A/M,不會被歷史刪除蓋掉;#785 Codex P2)。
    未暫存的工作樹與未追蹤檔不列:它們不會進這次提交。"""
    out = {"A": set(), "M": set(), "D": set(), "U": set()}
    mb = _git(repo, "merge-base", base, head).strip()
    if mb:
        for ln in _git(repo, "diff", "--cached", "--name-status", "--no-renames", mb).splitlines():
            k, _, p = ln.partition("\t")
            if k[:1] in out and p:
                out[k[:1]].add(p)
    res = {k: sorted(v) for k, v in out.items()}
    staged = [ln.partition("\t")[2] for ln in _git(repo, "diff", "--cached", "--name-status", "--no-renames").splitlines()
              if ln[:1] in "AM" and "\t" in ln]
    res["W"] = sorted(set(staged))                        # v0101 的 W(R3 收據被重寫):鉤模式只看要提交的
    return res


def index_read(repo, p) -> str:
    ok, data = show_index(repo, p)
    return data.decode("utf-8-sig", errors="replace") if ok else ""


def _swap(on: bool):
    BASE.changed = index_changed if on else _DISK["changed"]
    BASE.read = index_read if on else _DISK["read"]
    V1.read = index_read if on else _DISK["v1_read"]


def d_locked_index(repo, base, ch) -> list:
    pg = BASE.load_pr_guard()
    if pg is None:
        return []
    locks = pg.locked(str(repo), base)
    out = []
    for p in ch["M"]:
        row = locks.get(p[len(VIA):]) if p.startswith(VIA) else None
        if not (row and row.get("sha256_lf")):
            continue
        found, data = show_index(repo, p)
        if found and pg.lf_sha(data) != row["sha256_lf"]:      # 空檔(b"")也要比:截成 0 位元組 ≠ 鎖
            out.append(("RED", "R1", f"② `{p}` 已鎖成功,這次要提交的位元(index)跟鎖不同 → 出新版號"))
    return out


def run_check(repo, base="origin/main", head="HEAD", fetch=False, open_prs=None) -> dict:
    if not hook_mode():
        r = _PRIOR_RUN_CHECK(repo, base, head, fetch, open_prs)
        r["tool"] = TAG
        return r
    _swap(True)
    try:
        r = _PRIOR_RUN_CHECK(repo, base, head, fetch, open_prs)
        ch = index_changed(Path(repo), base, head)
        r["findings"] = [f for f in r["findings"] if not (f["cause"] == "R1" and _DISK_LOCK_MSG in f["what"])]
        have = {f["what"] for f in r["findings"]}
        r["findings"] += [{"lamp": a, "cause": b, "what": c} for a, b, c in d_locked_index(Path(repo), base, ch)
                          if not any(c.split("`")[1] in h for h in have if "`" in c)]
    finally:
        _swap(False)
    r["lamp"] = max((f["lamp"] for f in r["findings"] if f["lamp"] != "GRAY"), key=lambda x: BASE.ORDER[x], default="GREEN")
    r["scanned_from"] = "index(要提交的那一份)"
    r["tool"] = TAG
    return r


def _install():
    PRIOR._install()
    BASE.run_check = run_check
    BASE.TAG = TAG
    for c in BASE.CAUSES:
        c["cmd"] = c["cmd"].replace(PRIOR_PATH.name, HERE.name)


def _uninstall():
    PRIOR._install()                                      # 回到 v0105 的狀態(它的 run_check 包裝)
    for c in BASE.CAUSES:
        c["cmd"] = c["cmd"].replace(HERE.name, PRIOR_PATH.name)


_install()


def selftest() -> int:
    import contextlib
    import io
    import shutil
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)

    buf = io.StringIO()
    _uninstall()
    try:
        with contextlib.redirect_stdout(buf):
            rc0 = PRIOR.selftest()                        # v0105 自測照 v0105 的判法跑(它再照前版鏈跑)
    finally:
        _install()
    print(f"=== {TAG} · 薄尾自測(鉤模式讀 index;暫存倉 · 零網路)===", flush=True)
    chk("⓪ 前版 %s 自測照過(含整條前版鏈)" % PRIOR_PATH.name, rc0 == 0, buf.getvalue()[-300:])
    acc_file = next((q / "supportive modules" / "VIA_SuperAccel_Module.py" for q in HERE.parents
                     if (q / "supportive modules" / "VIA_SuperAccel_Module.py").exists()), None)
    if acc_file is None:
        print("  [GRAY] ① 加速器橋:這棵樹上沒有 VIA_SuperAccel_Module.py(CI 暫存夾)→ 載入檢查未跑", flush=True)
    else:
        chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None, str(acc_file))
    td = Path(tempfile.mkdtemp(prefix="via_rework106_"))
    env = dict(os.environ, GIT_AUTHOR_NAME="fx", GIT_AUTHOR_EMAIL="fx@fx", GIT_COMMITTER_NAME="fx", GIT_COMMITTER_EMAIL="fx@fx")
    env.pop(HOOK_ENV, None)
    key = "AK" + "IA" + "Q7" * 8                          # 拼出來的假金鑰樣式:本檔原文不含字面值

    def g(*a):
        return subprocess.run(["git", "-C", str(td), *a], capture_output=True, text=True, env=env, check=True).stdout.strip()

    def run(hook: bool):
        old = os.environ.pop(HOOK_ENV, None)
        if hook:
            os.environ[HOOK_ENV] = "1"
        try:
            return run_check(td, "origin/main", "HEAD", False, set())
        finally:
            os.environ.pop(HOOK_ENV, None)
            if old is not None:
                os.environ[HOOK_ENV] = old
    try:
        g("init", "-q", "-b", "main")
        locked_rel = "docs/handoff/ai/Locked_v0100.py"
        lf = td / VIA / locked_rel
        lf.parent.mkdir(parents=True)
        lf.write_text("x = 1\n", encoding="utf-8")
        led = td / VIA / "docs/handoff/daily/VIA_SuccessLock_Ledger_v0100.jsonl"
        led.parent.mkdir(parents=True)
        import hashlib
        import json
        led.write_text(json.dumps({"path": locked_rel, "sha256_lf": hashlib.sha256(b"x = 1\n").hexdigest()}) + "\n", encoding="utf-8")
        g("add", "-A")
        g("commit", "-q", "-m", "base")
        g("update-ref", "refs/remotes/origin/main", "HEAD")
        cfg = td / "cfg.txt"
        cfg.write_text(f"token: {key}\n", encoding="utf-8")
        g("add", "cfg.txt")
        cfg.write_text("token: <REDACTED>\n", encoding="utf-8")   # 工作樹改乾淨,但沒暫存這個移除
        (td / "junk_untracked.txt").write_text("not staged\n", encoding="utf-8")
        r_plain = run(False)
        r_hook = run(True)
        sec = lambda r: any(f["cause"] == "R11" and "cfg.txt" in f["what"] for f in r["findings"])  # noqa: E731
        chk("② Codex 的例子:暫存含金鑰 → 工作樹改乾淨 → 鉤模式報紅 R11", sec(r_hook) and r_hook["lamp"] == "RED", r_hook["findings"])
        chk("③ 一般模式照舊讀工作樹(看不到 → 不報;CI 讀已提交的樹不受影響)", not sec(r_plain), r_plain["findings"])
        ch = index_changed(td, "origin/main", "HEAD")
        chk("④ 鉤模式改動清單只列已暫存的;未追蹤檔不列", ch["A"] == ["cfg.txt"] and ch["U"] == [] and "junk_untracked.txt" not in str(ch), ch)
        g("reset", "-q", "cfg.txt")
        cfg.unlink()
        lf.write_text("x = 2\n", encoding="utf-8")
        g("add", str(lf.relative_to(td)))
        lf.write_text("x = 1\n", encoding="utf-8")        # 工作樹改回鎖住的樣子,index 仍是改過的
        r_hook2 = run(True)
        locked_red = [f for f in r_hook2["findings"] if f["cause"] == "R1" and "Locked_v0100.py" in f["what"]]
        chk("⑤ 已鎖檔:index 改了、工作樹改回 → 鉤模式照 index 報紅 R1", locked_red and "index" in locked_red[0]["what"], r_hook2["findings"])
        g("add", str(lf.relative_to(td)))                 # index 也改回鎖住的位元
        lf.write_text("x = 3\n", encoding="utf-8")        # 只有工作樹改(沒暫存,不會被提交)
        r_hook3 = run(True)
        chk("⑥ 已鎖檔:只有未暫存的工作樹改動 → 鉤模式不擋(不會被提交)",
            not any(f["cause"] == "R1" and "Locked_v0100.py" in f["what"] for f in r_hook3["findings"]), r_hook3["findings"])
        lf.write_text("", encoding="utf-8")                # 截成 0 位元組並暫存
        g("add", str(lf.relative_to(td)))
        r_hook4 = run(True)
        chk("⑥b 已鎖檔截成 0 位元組並暫存 → 鉤模式照 index 報紅 R1(空檔也比)",
            any(f["cause"] == "R1" and "Locked_v0100.py" in f["what"] for f in r_hook4["findings"]), r_hook4["findings"])
        lf.write_text("x = 1\n", encoding="utf-8")
        g("add", str(lf.relative_to(td)))
        (td / "re.txt").write_text("plain\n", encoding="utf-8")
        g("add", "re.txt")
        g("commit", "-q", "-m", "add re")
        g("update-ref", "refs/remotes/origin/main", "HEAD")
        g("rm", "-q", "re.txt")
        g("commit", "-q", "-m", "delete re")
        (td / "re.txt").write_text(f"token: {key}\n", encoding="utf-8")
        g("add", "re.txt")                                # 已提交刪除,又暫存加回(含金鑰)
        ch2 = index_changed(td, "origin/main", "HEAD")
        r_hook5 = run(True)
        chk("⑥c 已提交刪除後又暫存加回 → 照 index 最終狀態歸類(不被歷史刪除蓋掉),含金鑰報紅 R11",
            "re.txt" in ch2["M"] + ch2["A"] and "re.txt" not in ch2["D"]
            and any(f["cause"] == "R11" and "re.txt" in f["what"] for f in r_hook5["findings"]), (ch2, r_hook5["findings"]))
    finally:
        shutil.rmtree(td, ignore_errors=True)
    chk("⑦ 跑完換回磁碟版 changed / read(一般 check 與 CI 不受影響)",
        BASE.changed is _DISK["changed"] and BASE.read is _DISK["read"] and V1.read is _DISK["v1_read"])
    chk("⑧ main 走本版 run_check(v0100 模組全域已換上)", BASE.run_check is run_check and BASE.TAG == TAG)
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    chk("⑨ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in pub), f"{len(pub)} 支")
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    bad = [n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("eval", "exec")]
    chk("⑩ 本版沒有 eval / exec;第 3 行是加速器橋標記", not bad and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]", bad)
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["hook"]:
        return PRIOR.hook(a[1] if len(a) > 1 else "status", a[a.index("--repo") + 1] if "--repo" in a else None)
    if "--hook" in a:
        a.remove("--hook")
        os.environ[HOOK_ENV] = "1"
    _install()
    return BASE.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
