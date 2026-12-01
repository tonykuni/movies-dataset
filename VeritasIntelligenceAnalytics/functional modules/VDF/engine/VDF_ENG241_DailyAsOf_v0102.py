#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG241_DailyAsOf v0102 — 薄尾(v0100 / v0101 一字不動):補回統包網路工具橋

2026-11-30 容器 VCGC 加速器控制(CGC_MDL156 status)· 每日備份 G2:「批115 VDF 全導入令:每一支 VDF 活件尾版都掛了統包網路工具橋」
VDF 活件 148 · 掛橋 147 · 缺 1 = 本家族 v0101。v0100 有 [VIA:NET-BRIDGE] 區塊,v0101(#786)出新版時沒抄過來;v0101 已鎖,不動它。
本版只做一件:掛回 v0100 同一段網路工具橋(本支零網路,只掛橋;graceful 零行為變更)。功能、參數、輸出全部照 v0101(轉交)。
用法同 v0101:run [--home DIR] [--start 2018-01-01] [--end YYYY-MM-DD] [--sources a,b] [--dry] | --list | --selftest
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
# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(批115 VDF 全導入令;graceful 零行為變更;本支零網路,只掛橋) =====
VIA_NET_TOOL_PATH = None
try:
    from pathlib import Path as _nb_Path
    _nb_p = _nb_Path(__file__).resolve()
    while _nb_p.parent != _nb_p:
        _nb_dir = _nb_p / "supportive modules" / "network"
        if _nb_dir.exists():
            _nb_hits = sorted(_nb_dir.glob("via_net_unified_v*.py"))
            if _nb_hits:
                VIA_NET_TOOL_PATH = str(_nb_hits[-1])
            break
        _nb_p = _nb_p.parent
except Exception:
    VIA_NET_TOOL_PATH = None
# ===== [VIA:NET-BRIDGE:END] =====
import ast
import contextlib
import importlib.util
import io
import re
import sys
from pathlib import Path

VERSION = "v0102"
FAMILY = "VDF_ENG241_DailyAsOf"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve()


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0102", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0101(載入時已把自己裝進 v0100)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
PRIOR.PRIOR.TAG = TAG


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print(f"=== {TAG} 自測 ===", flush=True)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = PRIOR.selftest()
    chk("① 前版 v0101 自測全過(功能照 v0101)", rc == 0, buf.getvalue()[-240:])
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("② 統包網路工具橋在且執行時找得到網路工具檔(VIA_NET_TOOL_PATH 指到存在的 via_net_unified_v*.py)",
        "[VIA:NET-BRIDGE:v0100]" in src and VIA_NET_TOOL_PATH is not None and Path(VIA_NET_TOOL_PATH).is_file(), VIA_NET_TOOL_PATH)
    chk("③ 第 3 行標記 · 加速器真匯入且載到(VIA_ACCEL is not None)",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None)
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    chk("④ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in names), f"{len(names)} 支")
    chk("⑤ 本支零網路 · 不用 TA-Lib · 不寫同意閘",
        not ({"requests", "urllib.request", "http.client", "socket", "talib"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", src))
    print(f"[計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    return PRIOR.main(a)


if __name__ == "__main__":
    sys.exit(main())
