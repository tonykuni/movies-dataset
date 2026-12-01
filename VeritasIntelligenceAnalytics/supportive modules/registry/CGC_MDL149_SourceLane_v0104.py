#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL149_SourceLane v0104 — 薄尾(v0101–v0103 一字不動):前版改用 glob 找,不再把前版檔名寫死

2026-12-01 三日範疇全景(CGC_MDL158 scan):尾版 v0103 第 38 行 PINVER(字串釘死版號當路徑用:把 v0102 的檔名寫死)。
寫死前版名 = 前版改名或照「刪舊版先證明」退場時,尾版開檔就倒;而且 chain 會把它算成「釘名」而不是正常的薄尾鏈。
本版只做一件:前版 = 同夾 CGC_MDL149_SourceLane_v*.py 裡版號比本檔小的最大那支(現在 = v0103),其餘動詞、輸出、
資料邊界(貼回包只留狀態 · 欄名 · sha256)全部照 v0103(轉交)。零網路(活檢照 v0103 經 VDF_ENG102 + 網路工具,不開同意閘)。
用法同 v0103:--selftest | (經 via-vcgc)活檢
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import ast
import contextlib
import importlib.util
import io
import re
import sys
from pathlib import Path

VERSION = "v0104"
STEM = "CGC_MDL149_SourceLane"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                  # v0103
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
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print(f"=== {TAG} 自測(零網路)===", flush=True)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = PRIOR.selftest()
    chk("① 前版 v0103 自測全過(貼回包資料邊界照 v0103)", rc == 0, buf.getvalue()[-240:])
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    consts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    chk("② 前版用 glob 找到、是比本版小的最大版號 · 本檔沒有任何寫死的版號檔名(PINVER 0)",
        PRIOR_PATH.name == f"{STEM}_v{_vnum(__file__) - 1:04d}.py" and PRIOR_PATH.is_file()
        and not any(re.search(r"_v\d{4}\.py", c) for c in consts), PRIOR_PATH.name)
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    chk("③ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in names), f"{len(names)} 支")
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("④ 第 3 行標記 · 加速器真匯入且載到(VIA_ACCEL is not None)· 零網路 · 不用 TA-Lib · 不設同意閘",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", src))
    print(f"  [計] {TAG} 自測 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    return PRIOR.main()


if __name__ == "__main__":
    sys.exit(main())
