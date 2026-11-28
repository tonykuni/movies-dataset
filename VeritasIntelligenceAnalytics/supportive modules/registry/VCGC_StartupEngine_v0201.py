#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_StartupEngine v0201 — 薄尾(v0200 一字不動):第 3 道遠端控制檢查指令在 Windows 不再被拆壞

PR #784 Codex P2:Windows 上 `shlex.split(cmd, posix=False)` 會留住引號,`subprocess.run` 拿到 list 再跳脫一次,
`"C:\\Program Files\\...\\x.exe" --status` 這種帶引號的執行檔就起不來,遠端控制明明正常也被報 OFFLINE。
本版只換 lane3 取參數那一步:Windows 把原字串直接交給 CreateProcess(它自己照 Windows 規則拆),POSIX 照舊 shlex.split。
其餘全照 v0200(換上 v0200 模組的 lane3 / LANES[3];子行程改跑本檔,三道才會用到本版的 lane3)。
用法同 v0200:python VCGC_StartupEngine_v0201.py boot | audit | backup | remote | scan | lanes | --selftest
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
import shlex
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VERSION = "v0201"
FAMILY = "VCGC_StartupEngine"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve()


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
if PRIOR_PATH.stem in sys.modules:
    PRIOR = sys.modules[PRIOR_PATH.stem]
else:
    _spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem, PRIOR_PATH)
    PRIOR = importlib.util.module_from_spec(_spec)
    sys.modules[PRIOR_PATH.stem] = PRIOR
    _spec.loader.exec_module(PRIOR)
_ORIG = {"lane3": PRIOR.lane3, "HERE": PRIOR.HERE, "TAG": PRIOR.TAG}


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def remote_argv(cmd: str, nt: bool | None = None):
    """遠端檢查指令 → subprocess 參數。Windows 交原字串(CreateProcess 自己拆,引號照 Windows 規則);POSIX 用 shlex.split。"""
    nt = os.name == "nt" if nt is None else nt
    return cmd if nt else shlex.split(cmd)


def lane3(fake: bool = False) -> dict:
    cmd = os.environ.get("VCGC_REMOTE_STATUS_CMD", "").strip()
    if not cmd:
        r = {"status": "UNVERIFIED", "why": "沒有設定 VCGC_REMOTE_STATUS_CMD;遠端控制要在主機檢查", "where": PRIOR.where()}
    else:
        try:
            cp = subprocess.run(remote_argv(cmd), capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
            text = (cp.stdout + cp.stderr).upper()
            r = {"status": "ONLINE" if cp.returncode == 0 and "ONLINE" in text and "OFFLINE" not in text else "OFFLINE",
                 "rc": cp.returncode, "where": PRIOR.where()}
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            r = {"status": "OFFLINE", "why": type(e).__name__, "where": PRIOR.where()}
    r["checked_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    r["note"] = "只檢查並記錄,不代按同意、不自己拉起(裁定 14)"
    PRIOR.save(PRIOR.work_dir() / "remote_control_status.json", r)
    return r


def install():
    PRIOR.lane3 = lane3
    PRIOR.LANES[3] = lane3
    PRIOR.HERE = HERE                                     # 三道子行程跑本檔;清孤兒認本檔名
    PRIOR.TAG = TAG


def uninstall():
    PRIOR.lane3 = _ORIG["lane3"]
    PRIOR.LANES[3] = _ORIG["lane3"]
    PRIOR.HERE = _ORIG["HERE"]
    PRIOR.TAG = _ORIG["TAG"]


install()


def selftest() -> list:
    rows = list(PRIOR.selftest())                         # v0200 的 81 檢,三道已改跑本檔(T3 / T4 也就驗到本版 lane3)
    mine = []

    def chk(name, ok, detail=""):
        mine.append({"name": "v0201 " + name, "ok": bool(ok), "detail": str(detail)[:300]})

    chk("T1 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    win = '"C:\\Program Files\\Remote\\rc.exe" --status "a b"'
    chk("T2 Windows:原字串整串交出,不拆、不留引號 token", remote_argv(win, nt=True) == win)
    chk("T3 POSIX:shlex.split 去掉語法引號", remote_argv('"/opt/a b/rc" --status "x y"', nt=False) == ["/opt/a b/rc", "--status", "x y"])
    td = Path(tempfile.mkdtemp(prefix="vcgc_v0201_"))
    old = {k: os.environ.get(k) for k in ("VCGC_REMOTE_STATUS_CMD", "VCGC_STARTUP_WORK")}
    try:
        sp = td / "dir with space"
        sp.mkdir()
        exe = sp / "py"
        try:
            exe.symlink_to(sys.executable)
        except OSError:
            exe = Path(sys.executable)
        os.environ["VCGC_STARTUP_WORK"] = str(td / "work")
        os.environ["VCGC_REMOTE_STATUS_CMD"] = f'"{exe}" -c "print(\'ONLINE\')"'
        r = lane3()
        chk("T4 帶引號、路徑有空白的執行檔 → 第 3 道 ONLINE", r["status"] == "ONLINE", r)
        os.environ["VCGC_REMOTE_STATUS_CMD"] = f'"{exe}" -c "print(\'OFFLINE\')"'
        chk("T5 檢查指令印 OFFLINE → OFFLINE", lane3()["status"] == "OFFLINE")
    finally:
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        import shutil
        shutil.rmtree(td, ignore_errors=True)
    chk("T6 v0200 模組已換上本版 lane3,子行程跑本檔", PRIOR.LANES[3] is lane3 and PRIOR.lane3 is lane3 and PRIOR.HERE == HERE)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    chk("T7 本版沒有 eval / exec、沒有匯入別的系統;第 3 行是加速器橋標記",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"eval", "exec"} for n in ast.walk(tree))
        and not any(isinstance(n, (ast.Import, ast.ImportFrom)) and any(x in ast.unparse(n) for x in ("VDF_", "VRN", "VQG_", "VAP_", "talib")) for n in ast.walk(tree)))
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    chk("T8 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in pub), f"{len(pub)} 支")
    return rows + mine


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["selftest"], ["test"], ["--selftest"]):
        rows = selftest()
        failed = [r for r in rows if not r["ok"]]
        mine = [r for r in rows if r["name"].startswith("v0201 ")]
        for row in rows:
            if row in mine or not row["ok"]:
                print(f"[{'PASS' if row['ok'] else 'FAIL'}] {row['name']} — {row['detail']}", flush=True)
        print(f"[計] {TAG} 本版 {sum(r['ok'] for r in mine)}/{len(mine)} · 前版 {PRIOR_PATH.stem} {sum(r['ok'] for r in rows if r not in mine)}/{len(rows) - len(mine)}", flush=True)
        print(f"{len(rows) - len(failed)}/{len(rows)}", flush=True)
        return 1 if failed else 0
    return PRIOR.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
