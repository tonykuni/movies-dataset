#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""萬用規則 pytest 執行器(VCGC-REQ356):收集時讀規則冊尾版,每條啟用的規則一個測試節點。

只轉呼叫 docs/handoff/ai/VIA_UniversalRuleEngine 尾版(判法全在引擎);不寫本機路徑。
紅 = 失敗 · 黃(缺依賴沒跑)/ 灰(目標不在本倉)= skip(SKIP 不是綠)· 綠 = 過。
單條:pytest VeritasIntelligenceAnalytics/tests/test_universal_rules_runner.py -k RULE-FORMULA-AS-LIQUIDITY-02 --tb=line -q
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
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816,F401
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

VIA = Path(__file__).resolve().parents[1]
REPO = VIA.parent
ENGINE_DIR = VIA / "docs" / "handoff" / "ai"


def _load_engine() -> ModuleType:
    """規則引擎尾版(VIA_UniversalRuleEngine_v####.py 最大號)。"""
    tails = sorted(ENGINE_DIR.glob("VIA_UniversalRuleEngine_v[0-9][0-9][0-9][0-9].py"))
    if not tails:
        raise FileNotFoundError(f"VIA_UniversalRuleEngine_v*.py not found in {ENGINE_DIR}")
    spec = importlib.util.spec_from_file_location("_via_universal_rule_engine", tails[-1])
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_ENGINE = _load_engine()


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """每條啟用的規則一個節點;冊不在 → 收集即失敗(fail closed)。"""
    if "rule_bundle" not in metafunc.fixturenames:
        return
    book = _ENGINE.find_rules_book(REPO)
    if book is None:
        raise FileNotFoundError("VIA_UniversalTestRules_v*.json not found (fail closed)")
    cfg = _ENGINE.load_universal_rules(book)
    bundles = [(r, cfg.defaults) for r in cfg.rules if r.enabled]
    metafunc.parametrize("rule_bundle", bundles, ids=[f"{r.rule_id}[{r.rule_type}]" for r, _ in bundles])


def test_universal_rule_entry(rule_bundle: tuple[Any, dict[str, Any]]) -> None:
    """跑一條規則:紅失敗 · 黃 / 灰 skip · 綠過。"""
    rule, defaults = rule_bundle
    rep = _ENGINE.run_universal_rule(rule, REPO, defaults)
    if rep.lamp in ("YELLOW", "GRAY"):
        pytest.skip(f"[{rep.lamp}] {rep.rule_id}: {rep.note}")
    assert rep.passed and rep.lamp == "GREEN", (
        f"\n[UNIVERSAL_RULE_FAILED] {rep.rule_id} ({rep.rule_type}) | checked={rep.checked_items} | violations={len(rep.violations)}:\n  - "
        + "\n  - ".join(rep.violations))
