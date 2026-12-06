#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VDF_FetchSuite v0100 — 每支擷取引擎都要有自測，而且都要過。

來源位址檔由 MDL009 覆蓋，不另造空測試。
新出現的引擎沒有 selftest，這支就是失敗。

  python3 VDF_FetchSuite_v0100.py --selftest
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
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====


import subprocess
import sys
from pathlib import Path

HOME = Path(__file__).resolve().parent
SRC = HOME / "VDF_SRC"
SRC_FILES = {
    "VDF_SRC_aaii_v0100.py",
    "VDF_SRC_akshare_v0100.py",
    "VDF_SRC_cbc_v0100.py",
    "VDF_SRC_cnn_v0100.py",
    "VDF_SRC_fred_v0100.py",
    "VDF_SRC_mopsfin_v0100.py",
    "VDF_SRC_tpex_v0100.py",
    "VDF_SRC_twse_openapi_v0100.py",
    "VDF_SRC_twse_web_v0100.py",
    "VDF_SRC_yahoo_v0100.py",
}


def engines():
    found = []
    for path in sorted(HOME.rglob("VDF_*.py")):
        if path.name == Path(__file__).name:
            continue
        if path.parent == SRC and path.name in SRC_FILES:
            continue
        found.append(path)
    return found


def selftest():
    ok = []

    def chk(name, cond):
        ok.append(bool(cond))
        print(("OK " if cond else "FAIL ") + name)

    files = engines()
    missing = [path.name for path in files if "def selftest" not in path.read_text(encoding="utf-8")]
    extra_src = sorted(path.name for path in SRC.glob("VDF_SRC_*.py") if path.name not in SRC_FILES)
    chk("no fetch engine lacks a selftest", missing == [])
    chk("no source file is outside the ten", extra_src == [])
    failed = []
    for path in files:
        proc = subprocess.run([sys.executable, str(path), "--selftest"], capture_output=True, text=True)
        if proc.returncode != 0:
            failed.append(path.name)
        print(f"  {'OK' if proc.returncode == 0 else 'FAIL'} {path.relative_to(HOME)}")
    chk("every engine selftest passed", failed == [])
    print(f"{sum(ok)}/{len(ok)} engines={len(files)} failed={failed}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
