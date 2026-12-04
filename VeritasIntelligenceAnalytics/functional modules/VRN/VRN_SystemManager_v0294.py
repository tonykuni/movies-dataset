#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_SystemManager v0294 — 薄尾(v0293 以前一字不動):dualtrack 動詞(STOCK / NON-STOCK 雙軌收尾驗收 · VRN-REQ042)

緣由:操作員 2026-12-04「VRN 雙軌報表收尾」稿 + 「VRN CLOSE UP」。判法在 VRN 自己的規則冊
functional modules/VRN/registry/VRN_DualTrack_Rules_v<尾版>.json,做法在 VRN_ENG403_DualTrackCloseout 尾版;
本版只把它掛成 VRN 入口的動詞(REQ265:該系統自己 SystemManager 的動詞),不另寫判法:
  dualtrack [--json] [--matrix <matrix_*.json>]  → 以子行程跑 ENG403 尾版 run,rc 原樣回傳(0 綠 · 1 紅 · 2 黃 · 3 缺件)。
  ENG403 尾版不在 = rc 3,印找不到的家族名,不退回任何寫死的判法。
入口來源照 v0293:VIA_FROM_VCGC == "YES" → VCGC,否則 VRN(獨立啟動照跑);只讀,不設。
version / health / verbs / help 照 v0293 的做法把鏈頭換成本版;其餘動詞一律交給 v0293。
零網路 · 不碰 TA-Lib · 不讀寫同意閘 · 不寫別的系統的冊。自測:python <本檔> --selftest(只在暫存夾 / 行程內驗)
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
import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import types
from pathlib import Path

VERSION = "v0294"
FAMILY = "VRN_SystemManager"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent
ENTRY_ENV = "VIA_FROM_VCGC"
DUAL_FAMILY = "VRN_ENG403_DualTrackCloseout"
VERBS = ("dualtrack",)


def _vnum(p) -> int:
    """Version number of a family file (-1 when the stem has no _vNNNN)."""
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0293
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def chain_modules() -> list:
    """This module followed by the prior chain (head first)."""
    return [sys.modules[__name__]] + PRIOR.chain_modules()


def entry_source() -> str:
    """'VCGC' when started through VCGC (VIA_FROM_VCGC=YES), else 'VRN' (started on its own). Read only."""
    return "VCGC" if os.environ.get("VIA_FROM_VCGC") == "YES" else "VRN"


def dual_tail(folder: Path = HERE):
    """Newest VRN_ENG403_DualTrackCloseout_vNNNN.py in the VRN folder, or None."""
    c = [p for p in Path(folder).glob(DUAL_FAMILY + "_v*.py") if _vnum(p) >= 0]
    return max(c, key=_vnum) if c else None


def cmd_dualtrack(argv, folder: Path = HERE) -> int:
    """Run the ENG403 tail's `run` in a child process; its rc passes through (3 when the tail is missing)."""
    tail = dual_tail(folder)
    if tail is None:
        print(f"[{TAG}] dualtrack:找不到 {DUAL_FAMILY}_v*.py(rc 3 · 缺件;不退回寫死的判法)")
        return 3
    print(f"[{TAG}] dualtrack → {tail.name}", file=sys.stderr, flush=True)
    return subprocess.call([sys.executable, str(tail), "run", *argv], cwd=str(Path(folder).parents[1]))


# ── 鏈頭換成本版(同 v0293:函式本體是 v0287 / v0290,全域表換成本版的)──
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
    """Entry source on stderr, then: dualtrack here · version / health / verbs / help on this head; every other verb goes to v0293."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    src = entry_source()
    print(f"[{TAG}] 入口來源 = {src}{'' if src == 'VCGC' else '(獨立啟動)'}", file=sys.stderr, flush=True)
    if not args or args[:1] == ["help"]:
        return cmd_help()
    if args[:1] == ["dualtrack"]:
        return cmd_dualtrack(args[1:])
    if args[:1] == ["version"] and "--legacy" not in args:
        return cmd_version(args[1:])
    if args[:1] == ["health"] and "--legacy" not in args:
        return cmd_health(args[1:])
    if args[:1] == ["verbs"]:
        return cmd_verbs(args[1:])
    return PRIOR.main(args)


def selftest() -> int:
    """Temp folder / in-process only. dualtrack: missing tail → rc 3 · newest tail picked · rc passes through · head = this version · prior v0293 selftest."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), str(note)))

    chk("① 加速器執行時載到", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0293", TAG.endswith("v0294") and PRIOR_PATH.stem.endswith("v0293"), PRIOR_PATH.name)
    with tempfile.TemporaryDirectory() as td:
        vrn = Path(td) / "functional modules" / "VRN"
        vrn.mkdir(parents=True)
        with contextlib.redirect_stdout(io.StringIO()) as o, contextlib.redirect_stderr(io.StringIO()):
            rc_missing = cmd_dualtrack([], vrn)
        chk("③ ENG403 尾版不在 = rc 3 · 點名家族", rc_missing == 3 and DUAL_FAMILY in o.getvalue(), rc_missing)
        for v, rc in (("v0100", 0), ("v0101", 2)):
            (vrn / f"{DUAL_FAMILY}_{v}.py").write_text(
                "import sys\nprint('RUN', sys.argv[1:])\nraise SystemExit(%d)\n" % rc, encoding="utf-8")
        chk("④ 取最新尾版", dual_tail(vrn).name.endswith("_v0101.py"), dual_tail(vrn).name)
        with contextlib.redirect_stderr(io.StringIO()):
            rc_pass = cmd_dualtrack(["--json"], vrn)
        chk("⑤ 子行程 rc 原樣回傳(黃 = 2)", rc_pass == 2, rc_pass)
    keep = os.environ.get(ENTRY_ENV)
    try:
        os.environ[ENTRY_ENV] = "YES"
        a = entry_source()
        os.environ.pop(ENTRY_ENV, None)
        b = entry_source()
    finally:
        if keep is None:
            os.environ.pop(ENTRY_ENV, None)
        else:
            os.environ[ENTRY_ENV] = keep
    chk("⑥ 入口來源:YES → VCGC · 沒設 → VRN(獨立啟動照跑)", (a, b) == ("VCGC", "VRN"), (a, b))
    src = Path(__file__).read_text(encoding="utf-8")
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(["version"])
    chk("⑦ version 報本版 · 入口行只在 stderr", rc == 0 and "v0294" in out.getvalue() and "入口來源" not in out.getvalue(),
        out.getvalue().splitlines()[0][:80] if out.getvalue() else rc)
    with contextlib.redirect_stdout(io.StringIO()) as vout, contextlib.redirect_stderr(io.StringIO()):
        main(["verbs"])
    chk("⑧ verbs 表列出 dualtrack", "dualtrack" in vout.getvalue())
    chk("⑨ 不碰 TA-Lib · 無網路匯入", not re.search(r"^\s*(import|from)\s+(talib|requests|httpx|aiohttp|urllib)", src, re.M))
    with contextlib.redirect_stdout(io.StringIO()) as pout, contextlib.redirect_stderr(io.StringIO()):
        prc = PRIOR.selftest()
    fails = [ln for ln in pout.getvalue().splitlines() if "[FAIL]" in ln]
    # 前版 ⑤ 的 version 會因為磁碟上有本版而報「鏈有問題」(設計如此:跑的不是最大版);只有這一項失敗時照實標註、不算前版壞
    newer_only = prc != 0 and len(fails) == 1 and "⑤" in fails[0] and "磁碟上最大版是 " + VERSION in PRIOR.chain_report()["bad"][-1]
    chk("⑩ 直接前版 v0293 自測 PASS(裁定甲;唯一失敗是 ⑤「磁碟上有更新版」= 預期)", prc == 0 or newer_only,
        ("PASS" if prc == 0 else "只有 ⑤ 因本版存在而失敗") if (prc == 0 or newer_only) else (fails or prc))
    ok = all(c for _, c, _ in rows)
    for n, c, note in rows:
        print(f"  [{'PASS' if c else 'FAIL'}] {n}{(' · ' + note) if note else ''}")
    print(f"[{TAG}] selftest {'PASS' if ok else 'FAIL'} · {sum(c for _, c, _ in rows)}/{len(rows)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
