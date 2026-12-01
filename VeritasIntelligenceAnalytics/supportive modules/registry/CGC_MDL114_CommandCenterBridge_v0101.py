#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL114_CommandCenterBridge v0101 — 薄尾(v0100 一字不動):via-health 不再掃資料區與執行產物

主機 2026-11-30 實錄:via-health(= 本家族尾版 run)掃了 7795 支,其中大量是 via_database 底下的暫存副本 ——
  v0100 的 EXTRA_IGNORE 沒有資料區與執行產物夾,AIO 原件的 def_discover 從 VIA 根 rglob,任何一層夾名在忽略集合才跳過。
本版:載入時把 v0100 的 EXTRA_IGNORE(同一個 set,_mount 執行時才讀)加上
  via_database(資料區)· VIA_Reports(執行產物 / 證據)· graphify-out(衍生圖)· .sdd_bak(備份殘檔)·
  VIA_RetiredEngines(退役收容;與 v0100 的 _retired_b280 同理)。
  其餘(掛載 AIO 原件 · 14 閘 · 六矩陣 · 摘要頁 · 整併冊)全照 v0100。
用法:照 v0100:run | probe | --selftest(本版自測只用暫存夾夾具,不跑 run、不寫任何已追蹤檔)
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

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "CGC_MDL114_CommandCenterBridge"
TAG = "CGC_MDL114_CommandCenterBridge v0101"
VERBS = ("run", "probe", "--selftest")                          # 動詞照前版
DATA_IGNORE = frozenset({"via_database", "VIA_Reports", "graphify-out", ".sdd_bak", "VIA_RetiredEngines"})


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0101", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0100
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _install() -> None:
    PRIOR.EXTRA_IGNORE |= DATA_IGNORE                           # 同一個 set:v0100 的 _mount / probe 執行時讀它


_install()


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    sys.argv = [sys.argv[0], *a]
    return PRIOR.main()


def selftest() -> int:
    import ast
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 不跑 run · 零寫入已追蹤檔 · 零網路)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② v0100 的 EXTRA_IGNORE 加了資料區與執行產物五夾 · 原有的一個不少",
        DATA_IGNORE <= PRIOR.EXTRA_IGNORE and {"references", "intake", "ASSETS", "fixtures"} <= PRIOR.EXTRA_IGNORE
        and set(PRIOR.probe().get("ignore_extra") or []) >= DATA_IGNORE if PRIOR.AIO.exists() else DATA_IGNORE <= PRIOR.EXTRA_IGNORE,
        sorted(PRIOR.EXTRA_IGNORE))
    m = PRIOR._mount()
    if m is None:
        chk("③ AIO 原件掛得上(收容件在位)", False, str(PRIOR.AIO))
    else:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "VIA"
            keep = root / "functional modules" / "VDF" / "engine" / "VDF_ENG999_Demo_v0100.py"
            drop = [root / "via_database" / "temp" / "copy_of_engine.py", root / "VIA_Reports" / "fastrun" / "x.py",
                    root / "graphify-out" / "g.py", root / ".sdd_bak" / "b.py",
                    root / "functional modules" / "VIA_RetiredEngines" / "old" / "r.py"]
            for p in [keep, *drop]:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("def main():\n    return 0\n", encoding="utf-8")
            found = {Path(e.path).name if hasattr(e, "path") else str(e) for e in m.def_discover(root)}
            names = " ".join(found)
            chk("③ 夾具:資料區 / 執行產物 / 衍生圖 / 備份殘檔 / 退役夾裡的 .py 都不掃 · 一般引擎照掃",
                "VDF_ENG999_Demo_v0100" in names and not any(p.stem in names for p in drop), sorted(found))
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("④ 第 3 行標記 · 語法樹真匯入加速器 · 本檔不出網 · 前版取法是 glob(不釘名)",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps
        and not ({"requests", "urllib.request", "http.client", "socket"} & imps) and 0 <= _vnum(PRIOR_PATH) < _vnum(HERE))
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
