#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL233_ToolActivate v0114 — 薄尾(v0113 以前一字不動):三支新工具掛進工具鎖冊(第十三 · 十四 · 十五家)

操作員 2026-12-11:「全部裝進取工具註冊功能寫齊交互連 節省 token 最大 帶品質還提升」(VCGC-REQ376)。
本日新做的三支工具要登進省 Token 的 `tools` 註冊清單,啟用照同一把尺(同 v0109 syscat · v0112 graphify / agenttools 的前例):
  systemmcp   = VIA_SystemMCP(supportive modules/registry;分家夾三支唯讀 MCP;必備 API serve · install · call_tool · tool_specs · probe · main · selftest)
  deploycheck = VCGC_DeployCheck(docs/handoff/ai;下載件有沒有部署進 01_VCGC;必備 API build_index · check_source · run · parse_list · main · selftest)
  devgate     = VIA_VCGCToolBoard(docs/handoff/ai;開發唯一入口 gate:引導 · 流程圖 · 交互連結 · 可新增工具;v0104 起;
                必備 API gate_check · gate_guide · gate_map · gate_add · main · selftest)
檢查照前版原樣(夾 · 四位版號 · AST · 零 TA-Lib · 加速器橋 · 匯入層不開子行程 · 必備 API · 公開名稱不少於現役 · 參數只增不減 ·
冊上已登錄 · 席位恰一列);引擎版本冊席位列 VIA-TOOL-0283(systemmcp)· 0284(deploycheck)· 0285(devgate)與本版同批登錄
(role=engine;號照 REQ187 / REQ188 前例取在本機 ∪ origin/main ∪ 開著的 PR 最大號 0282 之上)。
只有 VCGC 能啟用;零網路;不碰 TA-Lib;不讀寫同意閘。用法同前版:tools activate <家> <檔> [--apply] · --selftest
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


def _vnum_v0114(path: Path) -> int:
    m = re.search(r"_v(\d+)$", Path(path).stem)
    return int(m.group(1)) if m else -1


PRIOR = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum_v0114(p) < _vnum_v0114(Path(__file__))), key=_vnum_v0114)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR)
_PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _PRIOR
_spec.loader.exec_module(_PRIOR)
BASE = _PRIOR.BASE
AI_DIR = BASE.VIA / "docs" / "handoff" / "ai"
NEW_FAMILIES_V0114 = {
    "systemmcp": ("VIA_SystemMCP", BASE.HERE, ("serve", "install", "call_tool", "tool_specs", "probe", "main", "selftest"), ()),
    "deploycheck": ("VCGC_DeployCheck", AI_DIR, ("build_index", "check_source", "run", "parse_list", "main", "selftest"), ()),
    "devgate": ("VIA_VCGCToolBoard", AI_DIR, ("gate_check", "gate_guide", "gate_map", "gate_add", "main", "selftest"), ()),
}
FLOOR = {"systemmcp": 100, "deploycheck": 100, "devgate": 104}
BASE.FAMILIES.update(NEW_FAMILIES_V0114)
FAMILIES = BASE.FAMILIES
FIFTEEN = {"accelerator", "network", "layout", "nlp", "token", "frame", "praddle", "pdfplumber", "ocr", "syscat",
           "graphify", "agenttools", "systemmcp", "deploycheck", "devgate"}


def __getattr__(name: str):
    return getattr(_PRIOR, name)


def main(argv=None) -> int:
    return _PRIOR.main(argv)


def selftest() -> int:
    for k in NEW_FAMILIES_V0114:               # 前版自測量前版那十二家
        FAMILIES.pop(k, None)
    try:
        rc = _PRIOR.selftest()
    finally:
        FAMILIES.update(NEW_FAMILIES_V0114)
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    print(f"=== {ENGINE} · 薄尾自測(systemmcp · deploycheck · devgate 掛進工具鎖冊)===")
    chk("71 直接前版自測過(甲 裁定:只驗自己與直接前版)", rc == 0, f"{PRIOR.name} rc {rc}")
    chk("72 十五家同一把尺:" + " · ".join(sorted(FIFTEEN)), set(FAMILIES) >= FIFTEEN, ", ".join(sorted(FAMILIES)))
    for n, fam in zip(("73", "74", "75"), NEW_FAMILIES_V0114):
        stem, folder, _api, _ = NEW_FAMILIES_V0114[fam]
        tails = [p for p in sorted(folder.glob(stem + "_v*.py"), key=_vnum_v0114) if _vnum_v0114(p) >= FLOOR[fam]]
        if not tails:
            chk(f"{n} {fam} 第一支({stem}_v{FLOOR[fam]:04d} 以上)不在 → 照實失敗(不冒充)", False)
            continue
        res = BASE.checks(fam, tails[-1].name)
        bad = [c["check"] + ":" + c["detail"] for c in res if not c["ok"]]
        chk(f"{n} {fam} 尾版過全部啟用檢查({tails[-1].name} · {len(res)} 檢;含冊上已登錄)", not bad, "; ".join(bad)[:240])
    old = AI_DIR / "VIA_VCGCToolBoard_v0103.py"
    if old.is_file():
        chk("76 沒有 gate 的前版(ToolBoard v0103)當 devgate 擋下", not all(c["ok"] for c in BASE.checks("devgate", old.name)))
    wrong = BASE.checks("deploycheck", "VIA_ReworkGuard_v0108.py")
    chk("77 家別不對的檔擋下(重工守門不能當 deploycheck 啟用)", not all(c["ok"] for c in wrong))
    chk("78 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ok = all(results)
    print(f"[{'PASS' if ok else 'FAIL'}] {ENGINE} selftest · {sum(results)}/{len(results)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(selftest() if "--selftest" in sys.argv else main())
