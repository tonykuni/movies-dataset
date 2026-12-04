#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""CGC_MDL149_VeritasCentralGovernanceConsole v0206 — 薄尾(v0205 一字不動):元件掃描的「同名兩份登正本」也認 intake 副本

實錄(2026-12-04,工作站乾淨 worktree @ origin/main f2615a84b):registry-sync 乾跑 變更 885,容器同一個提交是 0。
  885 列全是同一欄 source:同名檔一份在正本位置、一份在 `functional modules/VRN/intake/…/pack/…`
  (例 VeritasCeleritas_v1141.py · VRN_ENG396_ReportEntities_v0100.py)。本體 v0142 的 _tail_files 對同名檔是「先掃到的贏」,
  NTFS 與 Linux 的列舉順序不同 → 工作站登到 intake 副本、容器登到正本;工作站一 --apply 就改 885 列,容器下一輪再改回來(重工)。
  v0203 已為 VTK 副本做過同一件事(is_copy 只認 VTK/),intake 副本沒有涵蓋。
本版只做一件事:
  ① v0203 的 is_copy 多認一種:路徑的資料夾段有 `intake`(檔名本身不算)。正本找法、排除、快取機制全照 v0203 / v0204。
  ② 活元件快取換名(舊名是照舊判法算的,不能沿用)。
  ③ synchronizer 的步驟執行檔改成本檔(v0204 用自己的 __file__,子行程不帶本版判法)。
  其餘動詞原樣交 v0205(同一行程)。不寫任何檔(registry-sync --apply 照舊由本體寫);不出網;不碰 TA-Lib;不 import 他系統。
用法照舊:VIA_FROM_VCGC=YES python CGC_MDL149_VeritasCentralGovernanceConsole_v0206.py <動詞…> · --selftest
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

import importlib.util
import os
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL149_VeritasCentralGovernanceConsole"
VERSION = "v0206"
TAG = STEM + " " + VERSION
COPY_DIR = "intake"                                   # 資料夾段叫這個名字 = 收件副本,同名時不當正本
CACHE_NAME = "live_components_home_thin_intake"       # 新判法下的活元件快取名


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)              # v0205
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V0204 = PRIOR.PRIOR
V0203 = V0204.PRIOR
_IS_COPY_V0203 = V0203.is_copy


def is_copy(rel: str) -> bool:
    """v0203 的 VTK 副本,或資料夾段有 intake 的收件副本。"""
    return _IS_COPY_V0203(rel) or COPY_DIR in rel.split("/")[:-1]


V0203.is_copy = is_copy                               # make_home_first / home_of 呼叫時讀 v0203 的全域
V0203.CACHE_NAME = V0204.CACHE_NAME = CACHE_NAME      # v0203 的 ensure 讀它;v0204 自測要求兩者相同


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def synchronizer(args: list) -> int:
    """照 v0204,但步驟執行檔是本檔(步驟裡的舊動詞才會帶本版判法)。找不到同步台就原樣轉交。"""
    try:
        P = V0203._prior_module()
        owner = P.sync_owner()
        cfg = dict(P.sync_config(owner), prior=Path(__file__).resolve()) if owner is not None else None
    except AttributeError:
        owner = cfg = None
    if owner is None or cfg is None:
        return V0203.forward(["synchronizer", *args])
    os.environ.setdefault(V0203.OWN_FLAG, "YES")
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    return owner.sy_command(cfg, args)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--selftest"]:
        return selftest()
    if a[:1] == ["synchronizer"]:
        return synchronizer(a[1:])
    return PRIOR.main(a)


def selftest() -> int:
    bad = []

    def chk(name, cond, note=""):
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + note) if note else ''}")
        if not cond:
            bad.append(name)

    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋在第 3 行且執行時載到", src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None)
    chk("② is_copy:VTK 副本照舊", is_copy("VTK/CGC/CGC_MDL001_X_v0100.py"))
    chk("② is_copy:intake 資料夾段 = 副本", is_copy("functional modules/VRN/intake/pack/engine/VeritasCeleritas_v1141.py"))
    chk("② is_copy:正本不是副本", not is_copy("supportive modules/VeritasCeleritas_v1141.py"))
    chk("② is_copy:只有檔名叫 intake 不算", not is_copy("supportive modules/registry/intake"))
    chk("③ 掛在 v0203 全域 · 快取名一致", V0203.is_copy is is_copy and V0203.CACHE_NAME == V0204.CACHE_NAME == CACHE_NAME)
    with tempfile.TemporaryDirectory() as td:        # 暫存夾造兩份同名檔;不吃本機狀態
        via = Path(td)
        home = via / "supportive modules" / "A_ENG001_X_v0100.py"
        copy = via / "functional modules" / "VRN" / "intake" / "pack" / "A_ENG001_X_v0100.py"
        for q in (home, copy):
            q.parent.mkdir(parents=True, exist_ok=True)
            q.write_text("x = 1\n", encoding="utf-8")
        body = SimpleNamespace(VIA=via, _all_tail_py=lambda: [copy, home], _excuse=lambda rel, ex=None: False)
        pick = V0203.make_home_first(body, lambda exclude=None: {"A_ENG001_X": copy})()
        chk("④ 同名兩份(副本先掃到)→ 登正本", pick.get("A_ENG001_X") == home, str(pick.get("A_ENG001_X", "")).replace(td, "<tmp>"))
        only = V0203.make_home_first(SimpleNamespace(VIA=via, _all_tail_py=lambda: [copy], _excuse=lambda rel, ex=None: False),
                                     lambda exclude=None: {"A_ENG001_X": copy})()
        chk("④ 只有 intake 一份 → 照舊登它", only.get("A_ENG001_X") == copy)
    chk("⑤ TAILAPI:registry_sync / live_components 經本檔取得", callable(__getattr__("registry_sync")) and callable(__getattr__("live_components")))
    print(f"[{TAG}] selftest {'PASS' if not bad else 'FAIL ' + ' · '.join(bad)}")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
