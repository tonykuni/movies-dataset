#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_SystemManager v0296 — 薄尾(v0295 以前一字不動):「版本號衝突(GitHub main 同名不同內容)」改成先統一換行再比

實錄(2026-12-04 主機 extract,v0295):[RED] 版本號衝突 305 支(VIA_SSOT_Unify_v0100.py · VIA_VRN_FirstPageEngine_v0120.py …)。
  主機 git config core.autocrlf = false;git ls-files --eol 顯示 i/lf w/crlf:工作樹是 CRLF、main 上是 LF,內容相同。
  v0229 / v0231 / v0240 的 _git_conflicts 用 `git hash-object <檔>` 比 main 的 blob;autocrlf=false 時 hash-object 不轉換行,
  CRLF 一律算成「同名不同內容」。CLAUDE.md 跨平台位元組:算雜湊前先統一成 LF。
本版(只在動詞執行期間換掉鏈上那幾份 _git_conflicts,跑完還原;前版檔一個字都不改):
  ① 比對改在行程內算 git blob 雜湊:原位元組 · 換成 LF 的位元組,兩個都對不上 main 才算衝突(真的改了內容照樣抓到)。
     不再每支檔開一個 git hash-object 子行程。排除規則(沒版號 · 帳本 / 紀錄 / 輸出 · 隔離 / 沙盒夾)照 v0229 原樣。
  ② 換的是 sys.modules 裡「自己定義」_git_conflicts 的每一份(extract 走的 v0262 副本鏈先載入),不是只換本鏈。
  ③ v0295 的 _chain 用 sys.modules[__name__] 取自己:被別人用 spec 載入卻沒登記時會 KeyError;本版的鏈頭不靠它。
零網路 · 不碰 TA-Lib · 不讀寫同意閘。自測:python <本檔> --selftest(只在暫存夾 / 行程內驗)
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

import contextlib
import hashlib
import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

VERSION = "v0296"
FAMILY = "VRN_SystemManager"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent
CONFLICT_FN = "_git_conflicts"
# 排除規則照 v0229 _git_conflicts 原樣(只算有版號的冊 / 引擎;帳本 / 紀錄 / 輸出 · 基準 / 隔離 / 沙盒副本不算)
_VERSIONED = re.compile(r"_v\d{3,4}")
_SKIP_NAME = re.compile(r"(?i)ledger|manifest|evidence|audit|report|_latest|lock|registr|progress|cache|result")
_SKIP_DIR = re.compile(r"(?i)[\\/](?:references|baseline|_sandbox|vrn_sandbox|_quarantine|_superseded)[\\/]")


def _vnum(p) -> int:
    """Version number of a family file (-1 when the stem has no _vNNNN)."""
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0295
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _self():
    """This module, whether run as a script, imported by name, or loaded by spec without registering."""
    return sys.modules.get(__name__) or types.SimpleNamespace(**globals())


def chain_modules() -> list:
    """This module followed by the prior chain (head first)."""
    return [_self()] + PRIOR.chain_modules()


def blob_sha(data: bytes) -> str:
    """git blob id of bytes (same as `git hash-object --no-filters`)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def same_as_main(data: bytes, main_sha: str) -> bool:
    """True when the bytes match main as stored, or after CRLF → LF (checkout line endings are not a conflict)."""
    return main_sha in (blob_sha(data), blob_sha(data.replace(b"\r\n", b"\n")))


def git_conflicts_lf(home: Path) -> list:
    """Versioned VRN files whose content differs from the same path on origin/main, ignoring CRLF/LF.
    Same scope and exclusions as v0229 _git_conflicts; no git → [] (grey)."""
    try:
        top = subprocess.run(["git", "-C", str(home), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=20).stdout.strip()
        if not top:
            return []
        rel = str(Path(home).resolve().relative_to(Path(top).resolve())).replace("\\", "/")
        out = subprocess.run(["git", "-C", top, "ls-tree", "-r", "origin/main", "--", rel], capture_output=True, text=True, timeout=60).stdout
        bad = []
        for line in out.splitlines():
            parts = line.split("\t")
            if len(parts) != 2 or not parts[1].endswith((".py", ".json", ".ps1")):
                continue
            nm = Path(parts[1]).name
            if not _VERSIONED.search(nm) or _SKIP_NAME.search(nm) or _SKIP_DIR.search(parts[1] + "/"):
                continue
            lp = Path(top) / parts[1]
            if lp.is_file() and not same_as_main(lp.read_bytes(), parts[0].split()[2]):
                try:
                    bad.append(str(lp.resolve().relative_to(Path(home).resolve())).replace("\\", "/"))
                except ValueError:
                    bad.append(nm)
        return sorted(set(bad))
    except Exception:  # noqa: BLE001 - 同 v0229:偵測本身壞了 = 灰(空清單),不擋動詞
        return []


def conflict_owners(load_extract_host: bool = False) -> list:
    """Every loaded module that defines _git_conflicts itself (v0229 / v0231 / v0240 copies, extract chain included)."""
    if load_extract_host:
        PRIOR.owners(load_extract_host=True)                 # v0295:先載 extract 走的 v0262 副本鏈
    seen, out = set(), []
    for m in list(sys.modules.values()):
        d = getattr(m, "__dict__", None)
        f = d.get(CONFLICT_FN) if isinstance(d, dict) else None
        if callable(f) and f is not git_conflicts_lf and getattr(f, "__module__", None) == d.get("__name__") and id(m) not in seen:
            seen.add(id(m))
            out.append(m)
    return out


@contextlib.contextmanager
def conflict_patch(load_extract_host: bool = False):
    """Swap _git_conflicts on every defining module for one verb; always restore."""
    swapped = []
    for own in conflict_owners(load_extract_host):
        swapped.append((own, vars(own)[CONFLICT_FN]))
        setattr(own, CONFLICT_FN, git_conflicts_lf)
    try:
        yield [o for o, _ in swapped]
    finally:
        for own, orig in swapped:
            setattr(own, CONFLICT_FN, orig)


# ── 鏈頭換成本版(同 v0295:函式本體是 v0287 / v0290,全域表換成本版的)──
P287 = PRIOR.P287
_G = dict(vars(P287))
_G.update(TAG=TAG, __file__=__file__, __name__=__name__, PRIOR_PATH=PRIOR_PATH, chain_modules=chain_modules)
for _n in ("chain_report", "verb_table", "cmd_version", "health_extra", "cmd_health", "cmd_help", "cmd_verbs"):
    _f = vars(P287)[_n]
    _G[_n] = types.FunctionType(_f.__code__, _G, _n, _f.__defaults__, _f.__closure__)
    globals()[_n] = _G[_n]
_P290 = PRIOR._P290
_GH = dict(vars(_P290))
_GH.update(_HELP0=_G["cmd_help"])
cmd_help = types.FunctionType(_P290.cmd_help.__code__, _GH, "cmd_help")
_G["cmd_help"] = cmd_help


def main(argv=None) -> int:
    """version / health / verbs / help on this head; every other verb goes to v0295 (page fix) with the LF-aware conflict check in place."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if not args or args[:1] == ["help"]:
        return cmd_help()
    if args[:1] == ["version"] and "--legacy" not in args:
        return cmd_version(args[1:])
    if args[:1] == ["health"] and "--legacy" not in args:
        return cmd_health(args[1:])
    if args[:1] == ["verbs"]:
        return cmd_verbs(args[1:])
    with conflict_patch(load_extract_host=args[:1] == ["extract"]):
        return PRIOR.main(args)


def _git(cwd, *a) -> str:
    return subprocess.run(["git", "-C", str(cwd), *a], capture_output=True, text=True, timeout=60, check=True).stdout.strip()


def selftest() -> int:
    """Temp git repo / in-process only. CRLF checkout of LF main = no conflict · real change = conflict · patch swaps and restores · prior selftest."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), str(note)))

    chk("① 加速器執行時載到", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0295", TAG.endswith("v0296") and PRIOR_PATH.stem.endswith("v0295"), PRIOR_PATH.name)
    with tempfile.TemporaryDirectory() as td:
        top = Path(td)
        home = top / "functional modules" / "VRN"
        (home / "_quarantine").mkdir(parents=True)
        files = {"A_v0100.py": b"x = 1\ny = 2\n", "B_v0100.json": b'{"a": 1}\n', "C_v0100.py": b"z = 3\n",
                 "D_Ledger_v0100.json": b"{}\n", "noversion.py": b"q = 1\n", "_quarantine/E_v0100.py": b"e = 1\n",
                 "F_v0100.py": b"f = 1\r\ng = 2\r\n"}
        for k, v in files.items():
            (home / k).write_bytes(v)
        (top / ".gitattributes").write_bytes(b"functional*modules/VRN/F_v0100.py -text\n")
        _git(top, "init", "-q")
        _git(top, "-c", "core.autocrlf=false", "add", "-A")
        _git(top, "-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "fixture")
        _git(top, "update-ref", "refs/remotes/origin/main", "HEAD")
        chk("③ 跟 main 一樣 → 0 支", git_conflicts_lf(home) == [], git_conflicts_lf(home))
        (home / "A_v0100.py").write_bytes(files["A_v0100.py"].replace(b"\n", b"\r\n"))       # 主機實錄:w/crlf · i/lf
        (home / "B_v0100.json").write_bytes(files["B_v0100.json"].replace(b"\n", b"\r\n"))
        old_sha = _git(top, "-c", "core.autocrlf=false", "hash-object", str(home / "A_v0100.py"))
        main_sha = _git(top, "rev-parse", "origin/main:functional modules/VRN/A_v0100.py")
        chk("④ 重現:autocrlf=false 時 git hash-object(前版的算法)把 CRLF 算成不同", old_sha != main_sha)
        chk("⑤ 本版:只差換行(CRLF 工作樹 · LF main)→ 不算衝突", git_conflicts_lf(home) == [], git_conflicts_lf(home))
        chk("⑥ main 上就是 CRLF(-text)的檔照原位元組比 → 不算衝突", "F_v0100.py" not in git_conflicts_lf(home))
        (home / "C_v0100.py").write_bytes(b"z = 4\r\n")
        (home / "D_Ledger_v0100.json").write_bytes(b'{"x": 1}\n')
        (home / "noversion.py").write_bytes(b"q = 2\n")
        (home / "_quarantine" / "E_v0100.py").write_bytes(b"e = 2\n")
        got = git_conflicts_lf(home)
        chk("⑦ 真的改了內容照樣抓到 · 帳本 / 沒版號 / 隔離夾照 v0229 不算", got == ["C_v0100.py"], got)
        chk("⑧ 不在 git 裡 → 空清單(灰)", git_conflicts_lf(Path(td) / "nope") == [])
    fake = types.ModuleType("vrn_fake_conflict_owner_v0296")
    exec("def _git_conflicts(home):\n    return ['x']\n", fake.__dict__)
    sys.modules[fake.__name__] = fake
    try:
        orig = fake._git_conflicts
        with conflict_patch() as swapped:
            during = fake in swapped and fake._git_conflicts is git_conflicts_lf
        chk("⑨ 執行期間換上自己定義 _git_conflicts 的模組 · 結束後還原", during and fake._git_conflicts is orig)
    finally:
        sys.modules.pop(fake.__name__, None)
    owns = conflict_owners(load_extract_host=True)
    names = sorted({Path(getattr(m, "__file__", "") or "").name for m in owns})
    chk("⑩ extract 走的鏈上真的有前版的 _git_conflicts 可換(v0229 / v0231 / v0240 其一以上)",
        any(n in names for n in (FAMILY + "_v0229.py", FAMILY + "_v0231.py", FAMILY + "_v0240.py")), names)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(["version"])
    chk("⑪ version 報本版", rc == 0 and VERSION in out.getvalue(), out.getvalue().splitlines()[0][:80] if out.getvalue() else rc)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑫ 不碰 TA-Lib · 無網路匯入", not re.search(r"^\s*(import|from)\s+(talib|requests|httpx|aiohttp|urllib)", src, re.M))
    with contextlib.redirect_stdout(io.StringIO()) as pout, contextlib.redirect_stderr(io.StringIO()):
        prc = PRIOR.selftest()
    fails = [ln for ln in pout.getvalue().splitlines() if "[FAIL]" in ln]
    newer = [ln for ln in fails if "磁碟上" in ln or "自測" in ln or "報本版" in ln or "實跑尾版" in ln]
    chk("⑬ 直接前版 v0295 自測(裁定甲;只容許「磁碟上有更新版」類失敗)", prc == 0 or (fails and len(newer) == len(fails)),
        "PASS" if prc == 0 else fails)
    ok = all(c for _, c, _ in rows)
    for n, c, note in rows:
        print(f"  [{'PASS' if c else 'FAIL'}] {n}{(' · ' + note) if note else ''}")
    print(f"[{TAG}] selftest {'PASS' if ok else 'FAIL'} · {sum(c for _, c, _ in rows)}/{len(rows)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
