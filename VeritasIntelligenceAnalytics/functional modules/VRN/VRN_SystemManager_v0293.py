#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_SystemManager v0293 — 薄尾(v0292 以前一字不動):讀入口來源(獨立啟動或經 VCGC 都收,標出是哪一個)

實錄(2026-12-03 容器 · via-vcgc run CGC_MDL237_NumberingSystem audit):state GATE · why ["VRN","VRN"]。
  VCGC 座位探針 / 流程閘(CGC_MDL222 v0101 · CGC_MDL223 v0102)認 VRN 的入口契約 = 尾版或沿 PRIOR 鏈某版
  「把 VIA_FROM_VCGC 讀進來做比較」。VRN 鏈上真的讀它的只有 v0105–v0123;v0270–v0291 是因為檔面剛好出現這個字
  (v0291 第 249 行的同儕掃描正則)才被舊判法算綠。v0292 沒有這個字 → VRN 記 unmarked → VCGC 的 run 全擋。
本版照 VDF v0128 的前例(操作員 2026-10-03 令:獨立啟動或經 VCGC 都收,讀此變數標入口來源):
  ① entry_source():os.environ.get("VIA_FROM_VCGC") == "YES" → "VCGC",否則 "VRN"(獨立啟動)。只讀,不設、不改、不還原。
  ② 每個動詞先在 stderr 印一行入口來源(stdout 不動:verbs --json 等輸出照舊可剖析)。
  ③ version / health / verbs / help 照 v0292 的做法把鏈頭換成本版;其餘動詞一律交給 v0292。
不靠 VCGC 才能跑:沒有這個變數 = 獨立啟動,照常執行(系統獨立)。
零網路 · 不碰 TA-Lib · 不讀寫同意閘 · 不替別的系統設入口旗標。自測:python <本檔> --selftest(只在暫存夾 / 行程內驗)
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
import sys
import types
from pathlib import Path

VERSION = "v0293"
FAMILY = "VRN_SystemManager"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent
ENTRY_ENV = "VIA_FROM_VCGC"


def _vnum(p) -> int:
    """Version number of a family file (-1 when the stem has no _vNNNN)."""
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0292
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


# ── 鏈頭換成本版(同 v0292:函式本體是 v0287 / v0290,全域表換成本版的)──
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
    """Print the entry source on stderr, then: version / health / verbs / help on this head; every other verb goes to v0292."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    src = entry_source()
    print(f"[{TAG}] 入口來源 = {src}{'' if src == 'VCGC' else '(獨立啟動)'}", file=sys.stderr, flush=True)
    if not args or args[:1] == ["help"]:
        return cmd_help()
    if args[:1] == ["version"] and "--legacy" not in args:
        return cmd_version(args[1:])
    if args[:1] == ["health"] and "--legacy" not in args:
        return cmd_health(args[1:])
    if args[:1] == ["verbs"]:
        return cmd_verbs(args[1:])
    return PRIOR.main(args)


def selftest() -> int:
    """In-process only (no files written). Entry source both ways · head = this version · prior v0292 selftest (ruling 甲)."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), str(note)))

    chk("① 加速器執行時載到", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0292", TAG.endswith("v0293") and PRIOR_PATH.stem.endswith("v0292"), PRIOR_PATH.name)
    keep = os.environ.get(ENTRY_ENV)
    try:
        os.environ[ENTRY_ENV] = "YES"
        a = entry_source()
        os.environ.pop(ENTRY_ENV, None)
        b = entry_source()
        os.environ[ENTRY_ENV] = "NO"
        c = entry_source()
    finally:
        if keep is None:
            os.environ.pop(ENTRY_ENV, None)
        else:
            os.environ[ENTRY_ENV] = keep
    chk("③ 入口來源:YES → VCGC · 沒設 / 其他值 → VRN(獨立啟動照跑)", (a, b, c) == ("VCGC", "VRN", "VRN"), (a, b, c))
    src = Path(__file__).read_text(encoding="utf-8")
    read = re.compile(r"""os\.environ(?:\.get\(\s*["']VIA_FROM_VCGC["'][^)]*\)|\[\s*["']VIA_FROM_VCGC["']\s*\])\s*(?:==|!=)""")
    sets = re.compile(r"""os\.environ(?:\.setdefault\(\s*["']VIA_FROM_VCGC|\[\s*["']VIA_FROM_VCGC["']\s*\]\s*=(?!=))""")
    body = src.split("def selftest", 1)[0]
    chk("④ 讀進來做比較(入口契約)· 自測以外不設這個旗標", bool(read.search(body)) and not sets.search(body))
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(["version"])
    chk("⑤ version 報本版 · 入口行只在 stderr", rc == 0 and "v0293" in out.getvalue() and "入口來源" in err.getvalue() and "入口來源" not in out.getvalue(),
        out.getvalue().splitlines()[0][:80] if out.getvalue() else rc)
    chk("⑥ 不碰 TA-Lib", not re.search(r"^\s*(import|from)\s+talib", src, re.M))
    with contextlib.redirect_stdout(io.StringIO()) as pout:
        prc = PRIOR.selftest()
    chk("⑦ 直接前版 v0292 自測 PASS(裁定甲)", prc == 0, pout.getvalue().strip().splitlines()[-1] if pout.getvalue().strip() else prc)
    ok = all(c for _, c, _ in rows)
    for n, c, note in rows:
        print(f"  [{'PASS' if c else 'FAIL'}] {n}{(' · ' + note) if note else ''}")
    print(f"[{TAG}] selftest {'PASS' if ok else 'FAIL'} · {sum(c for _, c, _ in rows)}/{len(rows)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
