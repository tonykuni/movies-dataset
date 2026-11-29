#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG244_AsOfISORepair v0102 — 薄尾(v0101 以前一字不動):補 VDF 標準網路橋標記,行為全照 v0101

為什麼出這版:VCGC SDD 驗證 X-ACCEL 規則要求 VDF 工作流上的每支 .py 尾版都帶 [VIA:NET-BRIDGE](VDF 全導入令,批115);
v0101 只帶加速器橋,SDD 總燈因此 RED(唯一一條)。ENG244 本身不出網,網路橋只解析鎖冊網路工具的路徑(graceful,零行為變更)。
用法同 v0101:py VDF_ENG244_AsOfISORepair_v0102.py scan|fix [--home 夾] [--db 檔] [--unit 檔] [--apply] [--backup-dir 夾] | --selftest
不碰 TA-Lib · 不出網 · 不載 VCGC 程式 · 不設同意閘。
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
# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(批115 VDF 全導入令;graceful 零行為變更) =====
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
except Exception:  # noqa: BLE001
    VIA_NET_TOOL_PATH = None
# ===== [VIA:NET-BRIDGE:END] =====

import importlib.util
import re
import sys
from pathlib import Path

STEM = "VDF_ENG244_AsOfISORepair"
HERE = Path(__file__).resolve()
VERSION = "v" + HERE.stem.rsplit("_v", 1)[-1]
TAG = f"{STEM} {VERSION}"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + HERE.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
DB_NAME, UNIT = PRIOR.DB_NAME, PRIOR.UNIT


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def locate(home, name):
    return PRIOR.locate(home, name)


def run(verb, home_arg=None, apply=False, backup_dir=None, db_arg=None, unit_arg=None):
    return PRIOR.run(verb, home_arg, apply=apply, backup_dir=backup_dir, db_arg=db_arg, unit_arg=unit_arg)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    return PRIOR.main(a)


def selftest() -> int:
    ok = bad = 0

    def chk(name, cond, note=""):
        nonlocal ok, bad
        ok += bool(cond)
        bad += not cond
        print(f"  [{'OK' if cond else 'FAIL'}] {name} {note}", flush=True)

    src = HERE.read_text(encoding="utf-8")
    chk("① 加速器橋執行時生效(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 檔面帶 [VIA:NET-BRIDGE](SDD X-ACCEL:VDF .py 尾版要帶網路橋)", "[VIA:NET-BRIDGE" in src and "[VIA:NET-BRIDGE:END]" in src)
    chk("③ 網路橋只解析路徑、不出網(VIA_NET_TOOL_PATH 是字串或 None;本檔不匯入任何網路套件)",
        VIA_NET_TOOL_PATH is None or str(VIA_NET_TOOL_PATH).endswith(".py")
        and not re.search(r"^\s*(import|from)\s+(requests|urllib|httpx|aiohttp|socket)\b", src, re.M), str(VIA_NET_TOOL_PATH)[-40:])
    chk("④ 前版是 v0101 以前的尾版(glob 取前版)", _vnum(PRIOR_PATH) < _vnum(HERE) and PRIOR_PATH.name.startswith(STEM), PRIOR_PATH.name)
    chk("⑤ 公開名稱只增不減(locate · run · main · selftest 都在;其餘經 __getattr__ 轉接)",
        all(callable(getattr(sys.modules[__name__], n, None)) for n in ("locate", "run", "main", "selftest", "sync_unit")))
    chk("⑥ 檔面:第 3 行加速器標記 · 零 TA-Lib · 不設同意閘",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M))
    rc = PRIOR.selftest()
    chk("⑦ 前版 v0101 自測照過(行為全照前版)", rc == 0, f"rc={rc}")
    print(f"[{TAG}] 自測 OK {ok} · FAIL {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
