#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL233_ToolActivate v0115 — 薄尾(v0114 以前一字不動):三支新工具掛進工具鎖冊(第十六 · 十七 · 十八家)

操作員 2026-12-11:「implement all tool to …\\01_VCGC and intregrate with the existing engines」(VCGC-REQ380)。
今天新做、已在 gate 冊上的三支工具登進省 Token 的 `tools` 註冊清單,啟用照同一把尺(同 v0114 前例):
  wftax       = VCGC_WorkflowTaxonomy(docs/handoff/ai;VCGC · VRN · VDF 工作流九大類;必備 API classify · load_rules · load_workflows · to_html · main · selftest)
  cputoolkit  = VCGC_CpuToolkit(docs/handoff/ai;純 CPU 工具鏈五組 × 10 件逐件燈;必備 API check · to_html · write · main · selftest)
  splitcopy   = VIA_SystemSplitCopy(docs/handoff/ai;分家複製,v0102 起前版鏈 · 01_VCGC 自足 · 鎖冊路徑換前綴;
                必備 API build_plan · apply_plan · extend_rows · lock_transform · classify · main · selftest)
檢查照前版原樣;引擎版本冊席位列 VIA-TOOL-0286(wftax)· 0287(cputoolkit)· 0288(splitcopy)與本版同批登錄
(號取在本機 ∪ origin/main ∪ 開著的 PR 最大號 0285 之上)。只有 VCGC 能啟用;零網路;不碰 TA-Lib;不讀寫同意閘。
用法同前版:tools activate <家> <檔> [--apply] · --selftest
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

HERE = Path(__file__).resolve().parent
_STEM = "CGC_MDL233_ToolActivate"
ENGINE = Path(__file__).stem


def _vnum_v0115(path: Path) -> int:
    m = re.search(r"_v(\d+)$", Path(path).stem)
    return int(m.group(1)) if m else -1


PRIOR = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum_v0115(p) < _vnum_v0115(Path(__file__))), key=_vnum_v0115)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR)
_PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _PRIOR
_spec.loader.exec_module(_PRIOR)
BASE = _PRIOR.BASE
AI_DIR = BASE.VIA / "docs" / "handoff" / "ai"
NEW_FAMILIES_V0115 = {
    "wftax": ("VCGC_WorkflowTaxonomy", AI_DIR, ("classify", "load_rules", "load_workflows", "to_html", "main", "selftest"), ()),
    "cputoolkit": ("VCGC_CpuToolkit", AI_DIR, ("check", "to_html", "write", "main", "selftest"), ()),
    "splitcopy": ("VIA_SystemSplitCopy", AI_DIR, ("build_plan", "apply_plan", "extend_rows", "lock_transform", "classify", "main", "selftest"), ()),
}
FLOOR = {"wftax": 100, "cputoolkit": 100, "splitcopy": 102}
BASE.FAMILIES.update(NEW_FAMILIES_V0115)
FAMILIES = BASE.FAMILIES
EIGHTEEN = {"accelerator", "network", "layout", "nlp", "token", "frame", "praddle", "pdfplumber", "ocr", "syscat",
            "graphify", "agenttools", "systemmcp", "deploycheck", "devgate", "wftax", "cputoolkit", "splitcopy"}


def __getattr__(name: str):
    return getattr(_PRIOR, name)


def main(argv=None) -> int:
    return _PRIOR.main(argv)


def selftest() -> int:
    for k in NEW_FAMILIES_V0115:               # 前版自測量前版那十五家
        FAMILIES.pop(k, None)
    try:
        rc = _PRIOR.selftest()
    finally:
        FAMILIES.update(NEW_FAMILIES_V0115)
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    print(f"=== {ENGINE} · 薄尾自測(wftax · cputoolkit · splitcopy 掛進工具鎖冊)===")
    chk("71 直接前版自測過(甲 裁定:只驗自己與直接前版)", rc == 0, f"{PRIOR.name} rc {rc}")
    chk("72 十八家同一把尺:" + " · ".join(sorted(EIGHTEEN)), set(FAMILIES) >= EIGHTEEN, ", ".join(sorted(FAMILIES)))
    for n, fam in zip(("73", "74", "75"), NEW_FAMILIES_V0115):
        stem, folder, _api, _ = NEW_FAMILIES_V0115[fam]
        tails = [p for p in sorted(folder.glob(stem + "_v*.py"), key=_vnum_v0115) if _vnum_v0115(p) >= FLOOR[fam]]
        if not tails:
            chk(f"{n} {fam} 第一支({stem}_v{FLOOR[fam]:04d} 以上)不在 → 照實失敗(不冒充)", False)
            continue
        res = BASE.checks(fam, tails[-1].name)
        bad = [c["check"] + ":" + c["detail"] for c in res if not c["ok"]]
        chk(f"{n} {fam} 尾版過全部啟用檢查({tails[-1].name} · {len(res)} 檢;含冊上已登錄)", not bad, "; ".join(bad)[:240])
    old = AI_DIR / "VIA_SystemSplitCopy_v0101.py"
    if old.is_file():
        chk("76 沒有前版鏈 / 自足的前版(SplitCopy v0101)當 splitcopy 擋下", not all(c["ok"] for c in BASE.checks("splitcopy", old.name)))
    wrong = BASE.checks("wftax", "VCGC_CpuToolkit_v0100.py")
    chk("77 家別不對的檔擋下(CpuToolkit 不能當 wftax 啟用)", not all(c["ok"] for c in wrong))
    chk("78 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ok = all(results)
    print(f"[{'PASS' if ok else 'FAIL'}] {ENGINE} selftest · {sum(results)}/{len(results)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(selftest() if "--selftest" in sys.argv else main())
