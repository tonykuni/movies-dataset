#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VIA_NearCompleteLock v0102 — 薄尾(v0101 一字不動):補上真的加速器橋

2026-11-29 全樹加速器稽核(語法樹 + 執行時載入):v0101 第 3 行有 [VIA:ACCEL-BRIDGE] 標記,但語法樹裡沒有匯入
VIA_SuperAccel_Module —— 只有標記、執行時載不到 = 假加速(CLAUDE.md REQ266:黃)。
本版只做一件事:先載入共用加速器,再把參數原樣交給 v0101(同一個行程)。動詞 · 參數 · 輸出 · 結束碼全照 v0101。
自測 = v0101 自測照過 + 加速器執行時真的載到 + 第 3 行標記 + 語法樹真的匯入。
用法同 v0101:python VIA_NearCompleteLock_v0102.py …(--selftest 自測)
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
import re
import sys
from pathlib import Path

VERSION = "v0102"
FAMILY = "VIA_NearCompleteLock"
TAG = FAMILY + " " + VERSION
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})\.py$", str(p))
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(FAMILY + "_prior_for_" + VERSION, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:200]) if note and not cond else ""), flush=True)

    rc = PRIOR.selftest()
    chk("① 前版 " + PRIOR_PATH.name + " 自測照過", rc == 0, rc)
    chk("② 加速器執行時真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    chk("③ 第 3 行標記 · 語法樹真的匯入 VIA_SuperAccel_Module", src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and "VIA_SuperAccel_Module" in names)
    good = all(ok)
    print("[計] " + TAG + " 本版 %d/%d · %s" % (sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a or a[:1] == ["selftest"]:
        return selftest()
    return PRIOR.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
