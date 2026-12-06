#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL233_ToolActivate v0112 — 薄尾(v0111 以前一字不動):Graphify 與協作工具清點掛進工具鎖冊(第十一 · 十二家)

操作員 2026-12-05(VCGC-REQ355):「用 VCGC TOKEN-SAVING TOOLS GRAPHIFY ONIROUTE PONYTAIL AGENT-MEM 啟動全部功能」——
四樣工具要登進省 Token 的 `tools` 註冊清單,啟用照同一把尺(同 v0109 系統庫 syscat 的前例):
  graphify   = CGC_MDL280_VCGCAgentOSHub(VCGC 的程式碼圖工具;必備 API graphify_status · graphify_run · inventory · main · selftest)
  agenttools = VCGC_StartupEngine(協作工具自動清點:Graphify · OmniRoute 只探測 · agent-mem · Ponytail;
               必備 API inventory · ponytail_probe · agent_mem_probe · claude_plugins · main · selftest,v0204 起才有 Ponytail)
OmniRoute / Ponytail / agent-mem 不是倉內引擎:能登的是 VCGC 探測它們的那一支(StartupEngine inventory),不是它們本身;
OmniRoute 照裁定 11 只探測。檢查照前版原樣(夾 · 四位版號 · AST · 零 TA-Lib · 加速器橋 · 匯入層不開子行程 · 必備 API ·
公開名稱不少於現役 · 參數只增不減 · 冊上已登錄 · 席位恰一列);引擎版本冊席位列 VIA-TOOL-0270(graphify)· VIA-TOOL-0271(agenttools)
與本版同批登錄(role=engine;號照 REQ187 / REQ188 前例取在本機 ∪ origin/main ∪ 開著的 PR 最大號 0269 之上)。
只有 VCGC 能啟用;零網路;不碰 TA-Lib;不讀寫同意閘。用法同前版:tools activate <家> <檔> [--apply] · --selftest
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
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_MDL233_ToolActivate"
ENGINE = Path(__file__).stem


def _vnum_v0112(path: Path) -> int:
    m = re.search(r"_v(\d+)$", Path(path).stem)
    return int(m.group(1)) if m else -1


PRIOR = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum_v0112(p) < _vnum_v0112(Path(__file__))), key=_vnum_v0112)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR)
_PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _PRIOR
_spec.loader.exec_module(_PRIOR)
BASE = _PRIOR.BASE
NEW_FAMILIES_V0112 = {
    "graphify": ("CGC_MDL280_VCGCAgentOSHub", BASE.HERE, ("graphify_status", "graphify_run", "inventory", "main", "selftest"), ()),
    "agenttools": ("VCGC_StartupEngine", BASE.HERE,
                   ("inventory", "ponytail_probe", "agent_mem_probe", "claude_plugins", "main", "selftest"), ()),
}
BASE.FAMILIES.update(NEW_FAMILIES_V0112)
FAMILIES = BASE.FAMILIES
TWELVE = {"accelerator", "network", "layout", "nlp", "token", "frame", "praddle", "pdfplumber", "ocr", "syscat", "graphify", "agenttools"}


def __getattr__(name: str):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(_PRIOR, name)


def main(argv=None) -> int:
    return _PRIOR.main(argv)


def selftest() -> int:
    for k in NEW_FAMILIES_V0112:               # 前版自測量前版那十家
        FAMILIES.pop(k, None)
    try:
        rc = _PRIOR.selftest()
    finally:
        FAMILIES.update(NEW_FAMILIES_V0112)
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    print(f"=== {ENGINE} · 薄尾自測(Graphify 與協作工具清點掛進工具鎖冊)===")
    chk("55 直接前版自測過(甲 裁定:只驗自己與直接前版)", rc == 0, f"{PRIOR.name} rc {rc}")
    chk("56 十二家同一把尺:" + " · ".join(sorted(TWELVE)), set(FAMILIES) >= TWELVE, ", ".join(sorted(FAMILIES)))
    for fam, floor, n in (("graphify", 103, "57"), ("agenttools", 204, "58")):
        stem, folder, _api, _ = NEW_FAMILIES_V0112[fam]
        tails = [p for p in sorted(folder.glob(stem + "_v*.py"), key=_vnum_v0112) if _vnum_v0112(p) >= floor]
        if not tails:
            chk(f"{n} {fam} 第一支({stem}_v{floor:04d} 以上)不在 → 照實失敗(不冒充)", False)
            continue
        res = BASE.checks(fam, tails[-1].name)
        bad = [c["check"] + ":" + c["detail"] for c in res if not c["ok"]]
        chk(f"{n} {fam} 尾版過全部啟用檢查({tails[-1].name} · {len(res)} 檢;含冊上已登錄 · 席位恰一列)", not bad, "; ".join(bad)[:240])
    old = HERE / "VCGC_StartupEngine_v0203.py"
    if old.is_file():
        chk("59 沒有 Ponytail 清點的前版(StartupEngine v0203)擋下", not all(c["ok"] for c in BASE.checks("agenttools", old.name)))
    wrong = BASE.checks("graphify", "CGC_MDL228_VIADBManager_v0107.py")
    chk("60 家別不對的檔擋下(syscat 工具不能當 graphify 啟用)", not all(c["ok"] for c in wrong))
    chk("61 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ok = all(results)
    print(f"[{'PASS' if ok else 'FAIL'}] {ENGINE} selftest · {sum(results)}/{len(results)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(selftest() if "--selftest" in sys.argv else main())
