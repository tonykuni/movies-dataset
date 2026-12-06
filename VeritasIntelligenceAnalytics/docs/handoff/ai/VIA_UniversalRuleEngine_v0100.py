#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_UniversalRuleEngine v0100 — 宣告式萬用規則測試引擎(VCGC 工具;操作員 2026-12-05 貼上三檔,VCGC-REQ356)

規則冊(VIA_UniversalTestRules 尾版,supportive modules/registry/)每條規則依 rule_type 動態變成一個檢查:
  SCHEMA_AND_REGEX  欄位型別 · 正則 · 上下限 · 必填 + 反面案例必須被擋(防空測)
  FORMULA_INVARIANT 公式不變量(零 eval 的 AST 求值器;只准白名單函式)
  PROPERTY_FUZZ     Hypothesis 依 input_schema 產生極端輸入,檢查不變量
  AST_BOUNDARY      目標夾 / 檔的語法樹守門(禁呼叫 · 禁匯入 · 禁方法 · 型別標註 · docstring · ANCHOR · 靜默 except)
燈:規則違反 = 紅;缺依賴(hypothesis / pandera)而沒跑 = 黃(SKIP 不是綠);目標夾不在本倉 = 灰;其餘綠。
與貼上原稿的差別(照 CLAUDE.md):不寫 C:\\ 本機路徑(Hypothesis 庫放系統暫存夾)· 第 3 行加速器橋 · 匯入時不設 logging ·
  target_callable 可寫 self:<函式> 指本引擎 · 不另立 RatchetGuard(棘輪 = 重工守門 R14 + 鎖定帳)。
用法:python VIA_UniversalRuleEngine_v0100.py run [--rules <冊>] [--rule <ID>] [--json] | list | --selftest
rc:0 綠 / 灰 · 2 黃 · 1 紅。零網路 · 不寫倉內檔(只在暫存夾放 Hypothesis 例子庫)。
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

import ast
import importlib
import json
import logging
import math
import operator
import re
import sys
import tempfile
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

try:
    import polars as pl
except ImportError:
    pl = None

try:
    import pandera.polars as pa_pl
except ImportError:
    pa_pl = None

try:
    from hypothesis import HealthCheck, given, settings, strategies as st
    from hypothesis.database import DirectoryBasedExampleDatabase
except ImportError:
    st = given = settings = HealthCheck = DirectoryBasedExampleDatabase = None

VERSION = "v" + Path(__file__).stem.rsplit("_v", 1)[-1]
HERE = Path(__file__).resolve()
TAG = "VIA_UniversalRuleEngine " + VERSION
RULES_STEM = "VIA_UniversalTestRules"
RULES_REL = Path("VeritasIntelligenceAnalytics") / "supportive modules" / "registry"
logger = logging.getLogger("VCGC_UniversalRuleEngine")   # 不在匯入時設 basicConfig(由呼叫端決定)

# [ANCHOR:CONSTANTS_AND_HELPERS]
ANCHOR_LINE_RE = re.compile(r"^([ \t]*)#\s*\[ANCHOR:([A-Z0-9_]+)\]\s*$")
ACCOUNTABILITY_NAME_RE = re.compile(r"(reject|error|fail|quarantine|invalid|corrupt|dlq|exception)", re.IGNORECASE)
LAMP_ORDER = {"GREEN": 0, "GRAY": 0, "YELLOW": 1, "RED": 2}


def no_nan_in_output(obj: Any) -> bool:
    """Recursively verify that no float inside obj is NaN or Inf."""
    if isinstance(obj, float):
        return math.isfinite(obj)
    if isinstance(obj, dict):
        return all(no_nan_in_output(v) for v in obj.values())
    if isinstance(obj, (list, tuple, set)):
        return all(no_nan_in_output(item) for item in obj)
    return True


def all_finite(seq: Any) -> bool:
    """Verify every numeric element in an iterable is finite."""
    if not isinstance(seq, (list, tuple)):
        return isinstance(seq, (int, float)) and math.isfinite(float(seq))
    return all(isinstance(x, (int, float)) and math.isfinite(float(x)) for x in seq)


def all_non_negative(seq: Any) -> bool:
    """Verify every numeric element in an iterable is >= 0."""
    if not isinstance(seq, (list, tuple)):
        return isinstance(seq, (int, float)) and float(seq) >= 0.0
    return all(isinstance(x, (int, float)) and float(x) >= 0.0 for x in seq)


def all_match_regex(seq: Any, pattern: str) -> bool:
    """Verify every string element in an iterable matches regex pattern."""
    compiled = re.compile(pattern)
    if not isinstance(seq, (list, tuple)):
        return isinstance(seq, str) and bool(compiled.match(seq))
    return all(isinstance(x, str) and bool(compiled.match(x)) for x in seq)


def builtin_safe_normalize(values: list[float], scale: float = 100.0) -> list[float]:
    """Reference pure function for self-testing PROPERTY_FUZZ rules."""
    if not math.isfinite(scale) or math.isclose(scale, 0.0, abs_tol=1e-12):
        return [0.0 for _ in values]
    return [float(v) / float(scale) for v in values]


# [ANCHOR:RULE_CONTRACTS]
class ColumnContractSpec(BaseModel):
    """Schema constraints for a single column in SCHEMA_AND_REGEX rules."""

    dtype: Literal["str", "int", "float", "bool"] | None = None
    pattern: str | None = None
    min_value: float | None = None
    max_value: float | None = None
    allowed_values: list[Any] | None = None
    forbid_null: bool = True


class UniversalRuleSpec(BaseModel):
    """Single declarative rule entry parsed from the rules book."""

    rule_id: str = Field(..., min_length=1)
    rule_type: Literal["SCHEMA_AND_REGEX", "FORMULA_INVARIANT", "PROPERTY_FUZZ", "AST_BOUNDARY"]
    enabled: bool = True
    description: str = ""
    target_op: str | None = None
    target_callable: str | None = None
    call_kwargs: dict[str, Any] = Field(default_factory=dict)
    non_vacuous: bool = True
    min_rows: int = Field(default=1, ge=0)
    max_reject_rate: float = Field(default=0.05, ge=0.0, le=1.0)
    columns: dict[str, ColumnContractSpec] = Field(default_factory=dict)
    sample_records: list[dict[str, Any]] = Field(default_factory=list)
    negative_cases: list[dict[str, Any]] = Field(default_factory=list)
    invariants: list[str] = Field(default_factory=list)
    checksum_expr: str | None = None
    checksum_expected: float | None = None
    max_examples: int = Field(default=100, ge=5, le=2000)
    input_schema: dict[str, Any] = Field(default_factory=dict)
    target_dirs: list[str] = Field(default_factory=list)
    target_files: list[str] = Field(default_factory=list)
    forbidden_calls: list[str] = Field(default_factory=list)
    forbidden_imports: list[str] = Field(default_factory=list)
    forbidden_methods: list[str] = Field(default_factory=list)
    require_type_hints: bool = False
    require_docstrings: bool = False
    require_filename_anchor: bool = False
    forbid_silent_except: bool = False


class UniversalRulesConfig(BaseModel):
    """Root configuration model for the rules book."""

    schema_version: str = "1.0.0"
    engine_name: str = "VCGC_UNIVERSAL_RULE_ENGINE"
    defaults: dict[str, Any] = Field(default_factory=dict)
    rules: list[UniversalRuleSpec] = Field(..., min_length=1)


@dataclass(frozen=True)
class RuleExecutionReport:
    """Structured execution result returned by running a single UniversalRuleSpec."""

    rule_id: str
    rule_type: str
    passed: bool
    checked_items: int
    violations: list[str] = field(default_factory=list)
    lamp: str = "GREEN"          # GREEN · YELLOW(缺依賴沒跑)· GRAY(設計上不在本倉)· RED(違反)
    note: str = ""


def _report(rule: UniversalRuleSpec, checked: int, violations: list[str]) -> RuleExecutionReport:
    return RuleExecutionReport(rule.rule_id, rule.rule_type, not violations, checked, violations,
                               "RED" if violations else "GREEN")


def _not_run(rule: UniversalRuleSpec, lamp: str, note: str) -> RuleExecutionReport:
    return RuleExecutionReport(rule.rule_id, rule.rule_type, True, 0, [], lamp, note)


# [ANCHOR:SAFE_AST_EVALUATOR]
class SafeAstExpressionEvaluator:
    """Zero-eval AST interpreter for mathematical and boolean rule invariants."""

    _BIN_OPS: dict[type, Callable[[Any, Any], Any]] = {
        ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
    }
    _UNARY_OPS: dict[type, Callable[[Any], Any]] = {ast.UAdd: operator.pos, ast.USub: operator.neg, ast.Not: operator.not_}
    _CMP_OPS: dict[type, Callable[[Any, Any], bool]] = {
        ast.Eq: operator.eq, ast.NotEq: operator.ne, ast.Lt: operator.lt, ast.LtE: operator.le,
        ast.Gt: operator.gt, ast.GtE: operator.ge, ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b,
        ast.Is: operator.is_, ast.IsNot: operator.is_not,
    }
    _ALLOWED_FUNCS: dict[str, Callable[..., Any]] = {
        "abs": abs, "round": round, "min": min, "max": max, "sum": sum, "len": len, "all": all, "any": any,
        "bool": bool, "int": int, "float": float, "str": str, "isnan": math.isnan, "isinf": math.isinf,
        "isfinite": math.isfinite, "isclose": math.isclose, "sqrt": math.sqrt, "log": math.log, "exp": math.exp,
        "no_nan_in_output": no_nan_in_output, "all_finite": all_finite, "all_non_negative": all_non_negative,
        "all_match_regex": all_match_regex,
    }

    def __init__(self, expression: str) -> None:
        self.expression = expression.strip()
        try:
            self._tree = ast.parse(self.expression, mode="eval")
        except SyntaxError as exc:
            raise ValueError(f"Invalid invariant syntax '{expression}': {exc}") from exc

    def evaluate(self, variables: dict[str, Any]) -> Any:
        """Evaluate the parsed expression against a read-only variable scope."""
        return self._eval_node(self._tree.body, variables)

    def _eval_node(self, node: ast.AST, variables: dict[str, Any]) -> Any:  # noqa: C901 — 一型一支,照 AST 節點列
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in variables:
                return variables[node.id]
            if node.id in self._ALLOWED_FUNCS:
                return self._ALLOWED_FUNCS[node.id]
            raise NameError(f"Unknown identifier '{node.id}' in expression '{self.expression}'")
        if isinstance(node, ast.List):
            return [self._eval_node(e, variables) for e in node.elts]
        if isinstance(node, ast.Tuple):
            return tuple(self._eval_node(e, variables) for e in node.elts)
        if isinstance(node, ast.Set):
            return {self._eval_node(e, variables) for e in node.elts}
        if isinstance(node, ast.Dict):
            return {self._eval_node(k, variables): self._eval_node(v, variables) for k, v in zip(node.keys, node.values) if k is not None}
        if isinstance(node, ast.Subscript):
            return self._eval_node(node.value, variables)[self._eval_node(node.slice, variables)]
        if isinstance(node, ast.Slice):
            def part(n):
                return self._eval_node(n, variables) if n else None
            return slice(part(node.lower), part(node.upper), part(node.step))
        if isinstance(node, ast.UnaryOp):
            fn = self._UNARY_OPS.get(type(node.op))
            if fn is None:
                raise ValueError(f"Unsupported unary operator: {type(node.op).__name__}")
            return fn(self._eval_node(node.operand, variables))
        if isinstance(node, ast.BinOp):
            fn = self._BIN_OPS.get(type(node.op))
            if fn is None:
                raise ValueError(f"Unsupported binary operator: {type(node.op).__name__}")
            return fn(self._eval_node(node.left, variables), self._eval_node(node.right, variables))
        if isinstance(node, ast.BoolOp):
            want_and = isinstance(node.op, ast.And)
            result: Any = want_and
            for val_node in node.values:
                result = self._eval_node(val_node, variables)
                if bool(result) != want_and:
                    return result
            return result
        if isinstance(node, ast.Compare):
            left = self._eval_node(node.left, variables)
            for cmp_op, comp_node in zip(node.ops, node.comparators):
                fn = self._CMP_OPS.get(type(cmp_op))
                if fn is None:
                    raise ValueError(f"Unsupported comparison operator: {type(cmp_op).__name__}")
                right = self._eval_node(comp_node, variables)
                if not fn(left, right):
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            return self._eval_node(node.body if self._eval_node(node.test, variables) else node.orelse, variables)
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in self._ALLOWED_FUNCS:
                raise ValueError(f"Call to unapproved function in expression '{self.expression}'")
            if node.keywords:
                raise ValueError(f"Keyword arguments not supported in safe expression '{self.expression}'")
            return self._ALLOWED_FUNCS[node.func.id](*[self._eval_node(a, variables) for a in node.args])
        raise ValueError(f"Disallowed AST node '{type(node).__name__}' in invariant expression '{self.expression}'")


# [ANCHOR:TARGET_CALLABLE_RESOLVER]
def resolve_target_callable(rule: UniversalRuleSpec, repo_root: Path) -> Callable[..., Any] | None:
    """target_callable 'module:func'(self:<func> = 本引擎)或 target_op(unified_engine.facade.run_op)。"""
    if rule.target_callable:
        if ":" not in rule.target_callable:
            raise ValueError(f"[{rule.rule_id}] target_callable must use 'module.path:func_name' format.")
        mod_path, func_name = (x.strip() for x in rule.target_callable.split(":", 1))
        if mod_path == "self":
            module: Any = sys.modules[__name__]
        else:
            if str(repo_root) not in sys.path:
                sys.path.insert(0, str(repo_root))
            module = importlib.import_module(mod_path)
        target_fn = getattr(module, func_name, None)
        if not callable(target_fn):
            raise AttributeError(f"[{rule.rule_id}] Callable '{func_name}' not found in '{mod_path}'.")
        return target_fn
    if rule.target_op:
        if str(repo_root) not in sys.path:
            sys.path.insert(0, str(repo_root))
        run_op_fn = getattr(importlib.import_module("unified_engine.facade"), "run_op")
        op_name = rule.target_op

        def _bound_op(*args: Any, **kwargs: Any) -> Any:
            return run_op_fn(op_name, *args, **kwargs)
        return _bound_op
    return None


def _obtain_records_for_rule(rule: UniversalRuleSpec, repo_root: Path) -> list[dict[str, Any]]:
    """Produce a list of dict records either from target callable or inline sample_records."""
    target_fn = resolve_target_callable(rule, repo_root)
    if target_fn is None:
        return list(rule.sample_records)
    raw_out = target_fn(**rule.call_kwargs)
    if pl is not None and isinstance(raw_out, pl.DataFrame):
        return raw_out.to_dicts()
    if isinstance(raw_out, list):
        return [row if isinstance(row, dict) else {"value": row} for row in raw_out]
    if isinstance(raw_out, dict):
        return [raw_out]
    return [{"value": raw_out}]


# [ANCHOR:SCHEMA_AND_REGEX_VALIDATOR]
def _validate_single_record_schema(row_idx: int, record: dict[str, Any], columns: dict[str, ColumnContractSpec]) -> list[str]:
    """Validate one dictionary record against ColumnContractSpec definitions."""
    errors: list[str] = []
    for col, spec in columns.items():
        if col not in record:
            if spec.forbid_null:
                errors.append(f"row={row_idx}: missing required column '{col}'")
            continue
        val = record[col]
        if val is None or (isinstance(val, str) and not val.strip()):
            if spec.forbid_null:
                errors.append(f"row={row_idx}: null/empty value forbidden in '{col}'")
            continue
        if spec.dtype == "str" and not isinstance(val, str):
            errors.append(f"row={row_idx}: '{col}' expected str, got {type(val).__name__}")
            continue
        if spec.dtype == "int" and (not isinstance(val, int) or isinstance(val, bool)):
            errors.append(f"row={row_idx}: '{col}' expected int, got {type(val).__name__}")
            continue
        if spec.dtype == "float" and (not isinstance(val, (int, float)) or isinstance(val, bool) or not math.isfinite(float(val))):
            errors.append(f"row={row_idx}: '{col}' expected finite float, got {val!r}")
            continue
        if spec.dtype == "bool" and not isinstance(val, bool):
            errors.append(f"row={row_idx}: '{col}' expected bool, got {type(val).__name__}")
            continue
        if spec.pattern is not None and (not isinstance(val, str) or not re.match(spec.pattern, val)):
            errors.append(f"row={row_idx}: '{col}' value {val!r} failed regex '{spec.pattern}'")
        if spec.min_value is not None and isinstance(val, (int, float)) and float(val) < spec.min_value:
            errors.append(f"row={row_idx}: '{col}' value {val} < min_value {spec.min_value}")
        if spec.max_value is not None and isinstance(val, (int, float)) and float(val) > spec.max_value:
            errors.append(f"row={row_idx}: '{col}' value {val} > max_value {spec.max_value}")
        if spec.allowed_values is not None and val not in spec.allowed_values:
            errors.append(f"row={row_idx}: '{col}' value {val!r} not in allowed_values {spec.allowed_values}")
    return errors


def _validate_with_pandera_polars(records: list[dict[str, Any]], columns: dict[str, ColumnContractSpec]) -> list[str]:
    """Pandera-Polars 向量化複核;pandera 或 polars 不在 → 空(由呼叫端記黃)。"""
    if pl is None or pa_pl is None or not records or not columns:
        return []
    dtype_map: dict[str, Any] = {"str": pl.Utf8, "int": pl.Int64, "float": pl.Float64, "bool": pl.Boolean}
    schema_cols: dict[str, Any] = {}
    for col, spec in columns.items():
        checks: list[Any] = []
        if spec.pattern is not None:
            checks.append(pa_pl.Check.str_matches(spec.pattern))
        if spec.min_value is not None:
            checks.append(pa_pl.Check.ge(spec.min_value))
        if spec.max_value is not None:
            checks.append(pa_pl.Check.le(spec.max_value))
        if spec.allowed_values is not None:
            checks.append(pa_pl.Check.isin(spec.allowed_values))
        schema_cols[col] = pa_pl.Column(dtype=dtype_map.get(spec.dtype or "", None), nullable=not spec.forbid_null, checks=checks or None)
    try:
        pa_pl.DataFrameSchema(columns=schema_cols, strict=False).validate(pl.DataFrame(records), lazy=True)
        return []
    except Exception as exc:  # noqa: BLE001 — 照實記成違反
        return [f"pandera_polars_schema_error: {exc}"]


def execute_schema_and_regex_rule(rule: UniversalRuleSpec, repo_root: Path) -> RuleExecutionReport:
    """Execute SCHEMA_AND_REGEX rule including anti-vacuous row gates and negative cases."""
    records = _obtain_records_for_rule(rule, repo_root)
    violations: list[str] = []
    if rule.non_vacuous and len(records) < rule.min_rows:
        violations.append(f"[VACUOUS_GUARD] Output rows={len(records)} < min_rows={rule.min_rows}.")
    invalid_rows = 0
    row_errs: list[str] = []
    for idx, row in enumerate(records):
        errs = _validate_single_record_schema(idx, row, rule.columns)
        if errs:
            invalid_rows += 1
            row_errs.extend(errs)
    tolerated = ""
    if records and invalid_rows / len(records) > rule.max_reject_rate:
        violations.extend(row_errs)
        violations.append(f"reject_rate={invalid_rows / len(records):.2%} ({invalid_rows}/{len(records)}) > max_reject_rate={rule.max_reject_rate:.2%}")
    elif row_errs:
        # 在容忍率內:列錯不致命,記在 note(反面案例漏過 · 列數不足仍各自致命)
        tolerated = (f"reject_rate={invalid_rows / len(records):.2%} ({invalid_rows}/{len(records)}) ≤ max_reject_rate="
                     f"{rule.max_reject_rate:.2%}:" + " | ".join(row_errs[:3]))
    if records and invalid_rows == 0:
        violations.extend(_validate_with_pandera_polars(records, rule.columns))
    for neg_idx, neg_row in enumerate(rule.negative_cases):
        if not _validate_single_record_schema(neg_idx, neg_row, rule.columns):
            violations.append(f"[NEGATIVE_CASE_LEAK] negative_cases[{neg_idx}] unexpectedly passed schema: {neg_row}")
    rep = _report(rule, len(records) + len(rule.negative_cases), violations)
    if rep.lamp == "GREEN" and pa_pl is None and rule.columns and not tolerated:
        return RuleExecutionReport(rep.rule_id, rep.rule_type, True, rep.checked_items, [], "YELLOW",
                                   "逐列契約與反面案例過;pandera 不在本境 → 向量化複核未跑(黃)")
    if tolerated and rep.lamp == "GREEN":
        return RuleExecutionReport(rep.rule_id, rep.rule_type, True, rep.checked_items, [], "GREEN", tolerated)
    return rep


# [ANCHOR:FORMULA_INVARIANT_EXECUTOR]
def execute_formula_invariant_rule(rule: UniversalRuleSpec, repo_root: Path) -> RuleExecutionReport:
    """Execute FORMULA_INVARIANT rule using SafeAstExpressionEvaluator."""
    records = _obtain_records_for_rule(rule, repo_root)
    violations: list[str] = []
    if rule.non_vacuous and len(records) < rule.min_rows:
        violations.append(f"[VACUOUS_GUARD] Output rows={len(records)} < min_rows={rule.min_rows}.")
    evaluators = [SafeAstExpressionEvaluator(expr) for expr in rule.invariants]
    if rule.non_vacuous and not evaluators:
        violations.append("[VACUOUS_GUARD] no invariants declared.")
    for idx, row in enumerate(records):
        scope = {"row": row, "rows": records, **row}
        for ev in evaluators:
            try:
                outcome = ev.evaluate(scope)
            except Exception as exc:  # noqa: BLE001 — 求值失敗照實記成違反
                violations.append(f"row={idx}: invariant '{ev.expression}' raised {type(exc).__name__}: {exc}")
                continue
            if not bool(outcome):
                violations.append(f"row={idx}: invariant '{ev.expression}' evaluated to False on {row}")
    if rule.checksum_expr is not None and records:
        actual = float(SafeAstExpressionEvaluator(rule.checksum_expr).evaluate({"rows": records}))
        if not math.isfinite(actual):
            violations.append("checksum_expr evaluated to non-finite value.")
        elif rule.checksum_expected is not None and not math.isclose(actual, rule.checksum_expected, rel_tol=1e-9, abs_tol=1e-12):
            violations.append(f"checksum drift: expected={rule.checksum_expected} vs actual={actual}")
    return _report(rule, len(records) * max(1, len(evaluators)), violations)


# [ANCHOR:HYPOTHESIS_FUZZ_FACTORY]
def _build_hypothesis_strategy(spec: Any) -> Any:
    """Recursively compile a JSON input_schema field spec into a Hypothesis SearchStrategy."""
    if st is None:
        raise RuntimeError("Hypothesis is not installed in the active Python environment.")
    spec_obj: dict[str, Any] = {"type": spec} if isinstance(spec, str) else spec if isinstance(spec, dict) else None
    if spec_obj is None:
        raise ValueError(f"Unsupported input_schema spec: {spec!r}")
    dtype = str(spec_obj.get("type", "float")).strip().lower()
    if dtype == "int":
        return st.integers(min_value=int(spec_obj.get("min_value", -100_000)), max_value=int(spec_obj.get("max_value", 100_000)))
    if dtype == "float":
        return st.floats(min_value=float(spec_obj.get("min_value", -1e6)), max_value=float(spec_obj.get("max_value", 1e6)),
                         allow_nan=bool(spec_obj.get("allow_nan", False)), allow_infinity=bool(spec_obj.get("allow_infinity", False)))
    if dtype == "bool":
        return st.booleans()
    if dtype == "str":
        pattern = spec_obj.get("pattern")
        if isinstance(pattern, str) and pattern:
            return st.from_regex(pattern, fullmatch=True)
        return st.text(min_size=int(spec_obj.get("min_size", 0)), max_size=int(spec_obj.get("max_size", 32)))
    if dtype in {"list[float]", "list[int]", "list[str]", "list"}:
        if dtype == "list[float]":
            elem: Any = {"type": "float", "min_value": spec_obj.get("min_value", -1e6), "max_value": spec_obj.get("max_value", 1e6),
                         "allow_nan": spec_obj.get("allow_nan", False), "allow_infinity": spec_obj.get("allow_infinity", False)}
        elif dtype == "list[int]":
            elem = {"type": "int", "min_value": spec_obj.get("min_value", -100_000), "max_value": spec_obj.get("max_value", 100_000)}
        elif dtype == "list[str]":
            elem = {"type": "str", "min_size": 0, "max_size": 24, "pattern": spec_obj.get("pattern")}
        else:
            elem = spec_obj.get("items", {"type": "float", "allow_nan": False, "allow_infinity": False})
        return st.lists(_build_hypothesis_strategy(elem), min_size=int(spec_obj.get("min_size", 1)), max_size=int(spec_obj.get("max_size", 30)))
    raise ValueError(f"Unsupported Hypothesis strategy type '{dtype}'")


def hypothesis_db_path(defaults: dict[str, Any] | None) -> Path:
    """Hypothesis 例子庫:一律放系統暫存夾之下(冊裡只寫相對名稱;寫絕對路徑也只取最後一節)。"""
    name = Path(str((defaults or {}).get("hypothesis_db_dir") or "via_hypothesis").replace("\\", "/")).name or "via_hypothesis"
    return Path(tempfile.gettempdir()) / name


def execute_property_fuzz_rule(rule: UniversalRuleSpec, repo_root: Path, defaults: dict[str, Any] | None = None) -> RuleExecutionReport:
    """Dynamically compile and execute a Hypothesis property-based fuzz test."""
    if st is None or given is None or settings is None:
        return _not_run(rule, "YELLOW", "hypothesis 不在本境 → 模糊測試未跑(SKIP 不是綠;照環境規範經 via-install 裝)")
    target_fn = resolve_target_callable(rule, repo_root)
    if target_fn is None or not rule.input_schema:
        return _report(rule, 0, [f"[{rule.rule_id}] PROPERTY_FUZZ requires target_op/target_callable and a non-empty input_schema."])
    strategy_map = {k: _build_hypothesis_strategy(v) for k, v in rule.input_schema.items()}
    evaluators = [SafeAstExpressionEvaluator(expr) for expr in rule.invariants]
    db = hypothesis_db_path(defaults)
    db.mkdir(parents=True, exist_ok=True)
    count = [0]

    @settings(max_examples=rule.max_examples, database=DirectoryBasedExampleDatabase(str(db)), deadline=None,
              suppress_health_check=[HealthCheck.too_slow])
    @given(**strategy_map)
    def _fuzz_property(**kw: Any) -> None:
        count[0] += 1
        payload = {**rule.call_kwargs, **kw}
        output = target_fn(**payload)
        scope = {"input": payload, "output": output, **payload}
        for ev in evaluators:
            if not bool(ev.evaluate(scope)):
                raise AssertionError(f"[{rule.rule_id}] Invariant '{ev.expression}' failed on input={payload!r} -> output={output!r}")

    violations: list[str] = []
    try:
        _fuzz_property()
    except AssertionError as exc:
        violations.append(str(exc))
    except Exception as exc:  # noqa: BLE001 — 例外照實記成違反
        violations.append(f"Property fuzz raised {type(exc).__name__}: {exc}")
    if not violations and rule.non_vacuous and count[0] == 0:
        violations.append("[VACUOUS_GUARD] fuzz executed 0 examples.")
    return _report(rule, count[0], violations)


# [ANCHOR:AST_BOUNDARY_GUARD]
class _DynamicAstBoundaryVisitor(ast.NodeVisitor):
    """AST visitor enforcing rule-defined call, import, typing, and exception boundaries."""

    def __init__(self, file_path: Path, rule: UniversalRuleSpec) -> None:
        self.file_path, self.rule, self.violations, self._nesting = file_path, rule, [], 0

    def _add(self, lineno: int, code: str, msg: str) -> None:
        self.violations.append(f"{self.file_path.name}:{lineno} [{code}] {msg}")

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            if alias.name.split(".")[0] in self.rule.forbidden_imports:
                self._add(node.lineno, "FORBIDDEN_IMPORT", f"Import '{alias.name}' blocked by {self.rule.rule_id}.")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        if node.module and node.module.split(".")[0] in self.rule.forbidden_imports:
            self._add(node.lineno, "FORBIDDEN_IMPORT", f"Import from '{node.module}' blocked by {self.rule.rule_id}.")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if isinstance(node.func, ast.Name) and node.func.id in self.rule.forbidden_calls:
            self._add(node.lineno, "FORBIDDEN_CALL", f"Call '{node.func.id}()' blocked by {self.rule.rule_id}.")
        elif isinstance(node.func, ast.Attribute) and node.func.attr in self.rule.forbidden_methods:
            self._add(node.lineno, "FORBIDDEN_METHOD", f"Method '.{node.func.attr}()' blocked by {self.rule.rule_id}.")
        self.generic_visit(node)

    def _inspect_fn(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        if self._nesting > 0 or node.name.startswith("_"):
            return
        if self.rule.require_type_hints:
            for arg in [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]:
                if arg.arg not in {"self", "cls"} and arg.annotation is None:
                    self._add(node.lineno, "MISSING_PARAM_TYPE", f"'{node.name}.{arg.arg}' lacks type hint.")
            if node.returns is None:
                self._add(node.lineno, "MISSING_RETURN_TYPE", f"'{node.name}' lacks return type hint.")
        if self.rule.require_docstrings and not (ast.get_docstring(node) or "").strip():
            self._add(node.lineno, "MISSING_DOCSTRING", f"'{node.name}' lacks docstring.")

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._inspect_fn(node)
        self._nesting += 1
        self.generic_visit(node)
        self._nesting -= 1

    visit_AsyncFunctionDef = visit_FunctionDef  # noqa: N815

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        if self.rule.forbid_silent_except:
            if node.type is None:
                self._add(node.lineno, "BARE_EXCEPT", "Bare 'except:' is forbidden.")
            has_action = any(
                isinstance(sub, ast.Raise)
                or (isinstance(sub, ast.Attribute) and sub.attr in {"error", "exception", "warning", "critical"})
                or (isinstance(sub, ast.Name) and ACCOUNTABILITY_NAME_RE.search(sub.id))
                for stmt in node.body for sub in ast.walk(stmt))   # 只看 except 區塊本身:型別名 Exception 不算「有處理」
            if not has_action:
                self._add(node.lineno, "SILENT_EXCEPT", "Exception swallowed without raise, log, or error counter.")
        self.generic_visit(node)


def execute_ast_boundary_rule(rule: UniversalRuleSpec, repo_root: Path) -> RuleExecutionReport:
    """Execute AST_BOUNDARY rule across configured directories and files(目標都不在本倉 = 灰,不算綠)。"""
    files: list[Path] = []
    missing = []
    for rel in rule.target_dirs:
        d = (repo_root / rel).resolve()
        if d.is_dir():
            files += [p for p in sorted(d.rglob("*.py")) if "__pycache__" not in p.parts and p.name != "__init__.py"]
        else:
            missing.append(rel)
    for rel in rule.target_files:
        f = (repo_root / rel).resolve()
        if f.is_file():
            files.append(f)
        else:
            missing.append(rel)
    unique = sorted(dict.fromkeys(files))
    if not unique:
        return _not_run(rule, "GRAY", "目標夾 / 檔不在本倉:%s → 未掃(設計上不在本倉 = 灰)" % ", ".join(missing))
    violations: list[str] = []
    for py in unique:
        source = py.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(source, filename=str(py))
        except SyntaxError as exc:
            violations.append(f"{py.name}:{exc.lineno} [SYNTAX] {exc.msg}")
            continue
        v = _DynamicAstBoundaryVisitor(py, rule)
        v.visit(tree)
        violations.extend(v.violations)
        if rule.require_filename_anchor:
            found = {m.group(2) for line in source.splitlines() if (m := ANCHOR_LINE_RE.match(line.strip()))}
            if py.stem.upper() not in found:
                violations.append(f"{py.name}:1 [MISSING_ANCHOR] Missing '# [ANCHOR:{py.stem.upper()}]'.")
    return _report(rule, len(unique), violations)


# [ANCHOR:RULE_DISPATCHER]
def find_rules_book(repo_root: Path) -> Path | None:
    """規則冊尾版:倉的 supportive modules/registry 優先,再找本檔附近。"""
    for d in (Path(repo_root) / RULES_REL, Path(repo_root) / "supportive modules" / "registry", HERE.parent):
        hits = sorted(d.glob(RULES_STEM + "_v[0-9][0-9][0-9][0-9].json")) if d.is_dir() else []
        if hits:
            return hits[-1]
    return None


def load_universal_rules(config_path: Path) -> UniversalRulesConfig:
    """Load and validate the rules book(不在 = 例外,fail closed)。"""
    if not Path(config_path).exists():
        raise FileNotFoundError(f"Universal test rules config not found: {config_path}")
    return UniversalRulesConfig.model_validate(json.loads(Path(config_path).read_text(encoding="utf-8-sig")))


def run_universal_rule(rule: UniversalRuleSpec, repo_root: Path, defaults: dict[str, Any] | None = None) -> RuleExecutionReport:
    """Dispatch a single UniversalRuleSpec to its specialized verification engine."""
    if not rule.enabled:
        return _not_run(rule, "GRAY", "enabled=false")
    try:
        if rule.rule_type == "SCHEMA_AND_REGEX":
            return execute_schema_and_regex_rule(rule, repo_root)
        if rule.rule_type == "FORMULA_INVARIANT":
            return execute_formula_invariant_rule(rule, repo_root)
        if rule.rule_type == "PROPERTY_FUZZ":
            return execute_property_fuzz_rule(rule, repo_root, defaults)
        return execute_ast_boundary_rule(rule, repo_root)
    except Exception as exc:  # noqa: BLE001 — 規則本身壞(公式語法 · 目標匯入失敗)= 紅,照實寫
        return _report(rule, 0, [f"rule crashed: {type(exc).__name__}: {exc}"])


def repo_root_of(start: Path) -> Path:
    for q in [start, *start.parents]:
        if (q / "VeritasIntelligenceAnalytics").is_dir():
            return q
    return start


def imports_repo_code(rule: UniversalRuleSpec) -> bool:
    """規則會不會匯入倉內程式(target_op · target_callable 不是 self:)。"""
    return bool(rule.target_op) or bool(rule.target_callable and not rule.target_callable.strip().startswith("self:"))


def run_all(repo_root: Path, rules_path: Path | None = None, only: str | None = None, allow_repo_import: bool = True) -> dict:
    """跑規則冊每條啟用的規則 → {lamp, rules, book, counts}。冊不在 = 紅(fail closed)。

    allow_repo_import=False(CI 守門:只讀 PR、不執行 PR 程式):會匯入倉內程式的規則不跑,記黃。"""
    book = Path(rules_path) if rules_path else find_rules_book(repo_root)
    if book is None or not book.exists():
        return {"tool": TAG, "lamp": "RED", "book": str(book or ""), "rules": [], "counts": {},
                "why": "規則冊 %s_v*.json 不在(fail closed)" % RULES_STEM}
    cfg = load_universal_rules(book)
    reps = [_not_run(r, "YELLOW", "會匯入倉內程式(%s)→ 只讀模式不執行,本機 pre-commit 跑" % (r.target_op or r.target_callable))
            if r.enabled and not allow_repo_import and imports_repo_code(r) else run_universal_rule(r, repo_root, cfg.defaults)
            for r in cfg.rules if only in (None, r.rule_id)]
    counts = {k: sum(1 for r in reps if r.lamp == k) for k in ("GREEN", "YELLOW", "GRAY", "RED")}
    lamp = max((r.lamp for r in reps), key=lambda x: LAMP_ORDER[x], default="GREEN")
    lamp = "GREEN" if lamp == "GRAY" else lamp
    if only and not reps:
        lamp = "RED"
    return {"tool": TAG, "lamp": lamp, "book": book.name, "rules": [asdict(r) for r in reps], "counts": counts,
            "accel": VIA_ACCEL is not None}


def _print(res: dict) -> None:
    c = res.get("counts") or {}
    print(f"[{res['lamp']}] {TAG} · 冊 {res.get('book')} · 規則 {len(res['rules'])} · 綠 {c.get('GREEN', 0)} · 黃 {c.get('YELLOW', 0)} "
          f"· 灰 {c.get('GRAY', 0)} · 紅 {c.get('RED', 0)}" + (f" · {res['why']}" if res.get("why") else ""))
    for r in res["rules"]:
        print(f"  [{r['lamp']}] {r['rule_id']} ({r['rule_type']}) · 檢 {r['checked_items']}" + (f" · {r['note']}" if r["note"] else ""))
        for v in r["violations"][:10]:
            print(f"      - {v}")


# [ANCHOR:SELFTEST]
def selftest() -> int:
    ok: list[bool] = []

    def chk(name: str, cond: Any, note: Any = "") -> None:
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)

    print(f"=== {TAG} · 自測(暫存冊 · 零網路)===", flush=True)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    compile(src, str(HERE), "exec")
    bad = [n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("eval", "exec")]
    chk("① 第 3 行加速器橋 · 沒有 eval / exec · ast + compile 過", src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and not bad, bad)
    acc = next((q for q in HERE.parents if (q / "supportive modules" / "VIA_SuperAccel_Module.py").exists()), None)
    if acc is None:
        print("  [GRAY] ② 加速器:這棵樹上沒有 VIA_SuperAccel_Module.py → 載入檢查未跑", flush=True)
    else:
        chk("② 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ev = SafeAstExpressionEvaluator("abs(a - b / c) < 1e-9 and isfinite(a)")
    chk("③ 安全求值:算式對", ev.evaluate({"a": 0.5, "b": 1.0, "c": 2.0}) is True)
    blocked = []
    for expr in ("__import__('os')", "a.__class__", "(lambda: 1)()", "open('x')"):
        try:
            SafeAstExpressionEvaluator(expr).evaluate({"a": 1})
            blocked.append(False)
        except (ValueError, NameError):
            blocked.append(True)
    chk("④ 安全求值:匯入 · 屬性 · lambda · 非白名單呼叫一律擋", all(blocked), blocked)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "ops").mkdir()
        (root / "ops" / "good.py").write_text("# [ANCHOR:GOOD]\ndef f(x: int) -> int:\n    \"\"\"doc\"\"\"\n    return x\n", encoding="utf-8")
        book = {"schema_version": "1.0.0", "defaults": {"hypothesis_db_dir": "via_hypothesis_selftest"}, "rules": [
            {"rule_id": "S-OK", "rule_type": "SCHEMA_AND_REGEX", "min_rows": 1, "max_reject_rate": 0.0,
             "columns": {"ticker": {"dtype": "str", "pattern": "^[1-9][0-9]{3}$"}},
             "sample_records": [{"ticker": "2330"}], "negative_cases": [{"ticker": "0050"}]},
            {"rule_id": "S-LEAK", "rule_type": "SCHEMA_AND_REGEX", "columns": {"ticker": {"dtype": "str", "pattern": "^[0-9]{4}$"}},
             "sample_records": [{"ticker": "2330"}], "negative_cases": [{"ticker": "0050"}]},
            {"rule_id": "F-OK", "rule_type": "FORMULA_INVARIANT", "min_rows": 1, "sample_records": [{"a": 1.0, "b": 2.0, "r": 0.5}],
             "invariants": ["abs(r - a / b) < 1e-9"]},
            {"rule_id": "F-BAD", "rule_type": "FORMULA_INVARIANT", "min_rows": 2, "sample_records": [{"a": 1.0, "b": 2.0, "r": 0.4}],
             "invariants": ["abs(r - a / b) < 1e-9"]},
            {"rule_id": "Z-FUZZ", "rule_type": "PROPERTY_FUZZ", "target_callable": "self:builtin_safe_normalize", "max_examples": 10,
             "input_schema": {"values": {"type": "list[float]", "min_size": 1, "max_size": 5}, "scale": {"type": "float", "min_value": 0.1, "max_value": 10.0}},
             "invariants": ["len(output) == len(values)", "all_finite(output)"]},
            {"rule_id": "A-OK", "rule_type": "AST_BOUNDARY", "target_dirs": ["ops"], "forbidden_calls": ["print"],
             "require_type_hints": True, "require_docstrings": True, "require_filename_anchor": True},
            {"rule_id": "A-NONE", "rule_type": "AST_BOUNDARY", "target_dirs": ["unified_engine/ops"]}]}
        bp = root / (RULES_STEM + "_v0100.json")
        bp.write_text(json.dumps(book), encoding="utf-8")
        res = run_all(root, bp)
        lamps = {r["rule_id"]: r["lamp"] for r in res["rules"]}
        chk("⑤ 契約:正例過 · 反面案例被擋 → 綠(pandera 不在則黃)", lamps.get("S-OK") in ("GREEN", "YELLOW"), lamps)
        chk("⑥ 反面案例漏過(正則太鬆)→ 紅 NEGATIVE_CASE_LEAK", lamps.get("S-LEAK") == "RED"
            and any("NEGATIVE_CASE_LEAK" in v for r in res["rules"] if r["rule_id"] == "S-LEAK" for v in r["violations"]), lamps)
        tol = {"rule_id": "S-TOL", "rule_type": "SCHEMA_AND_REGEX", "min_rows": 1, "max_reject_rate": 0.05,
               "columns": {"ticker": {"dtype": "str", "pattern": "^[1-9][0-9]{3}$"}},
               "sample_records": [{"ticker": "2330"}] * 19 + [{"ticker": "x"}]}
        tb = root / "tol.json"
        tb.write_text(json.dumps({"schema_version": "1.0.0", "rules": [tol]}), encoding="utf-8")
        t1 = run_all(root, tb)["rules"][0]
        tol["sample_records"] = [{"ticker": "2330"}] * 18 + [{"ticker": "x"}] * 2
        tb.write_text(json.dumps({"schema_version": "1.0.0", "rules": [tol]}), encoding="utf-8")
        t2 = run_all(root, tb)["rules"][0]
        chk("⑥b 容忍率:1/20 壞列 ≤ 5% → 不紅(記 note)· 2/20 > 5% → 紅", t1["lamp"] != "RED" and "reject_rate" in t1["note"]
            and t2["lamp"] == "RED", (t1["lamp"], t1["note"][:80], t2["lamp"]))
        chk("⑦ 公式不變量:對的綠 · 錯的與列數不足都紅", lamps.get("F-OK") == "GREEN" and lamps.get("F-BAD") == "RED"
            and sum("VACUOUS_GUARD" in v for r in res["rules"] if r["rule_id"] == "F-BAD" for v in r["violations"]) == 1, lamps)
        chk("⑧ 模糊測試:hypothesis 在 → 綠;不在 → 黃(SKIP 不是綠)", lamps.get("Z-FUZZ") == ("GREEN" if st is not None else "YELLOW"), lamps)
        chk("⑨ AST 守門:合規檔綠 · 目標夾不在本倉 → 灰(不算綠也不算紅)", lamps.get("A-OK") == "GREEN" and lamps.get("A-NONE") == "GRAY", lamps)
        (root / "ops" / "bad.py").write_text("import json\ndef g(x):\n    try:\n        print(x)\n    except Exception:\n        pass\n", encoding="utf-8")
        book["rules"][5]["forbidden_imports"] = ["json"]
        book["rules"][5]["forbid_silent_except"] = True
        bp.write_text(json.dumps(book), encoding="utf-8")
        a_bad = run_all(root, bp, only="A-OK")
        codes = {c for r in a_bad["rules"] for v in r["violations"] for c in re.findall(r"\[([A-Z_]+)\]", v)}
        chk("⑩ AST 守門抓到:禁匯入 · 禁呼叫 · 型別 · docstring · ANCHOR · 靜默 except",
            {"FORBIDDEN_IMPORT", "FORBIDDEN_CALL", "MISSING_PARAM_TYPE", "MISSING_RETURN_TYPE", "MISSING_DOCSTRING",
             "MISSING_ANCHOR", "SILENT_EXCEPT"} <= codes and a_bad["lamp"] == "RED", sorted(codes))
        chk("⑪ 總燈:有紅就紅 · 冊不在 → 紅(fail closed)· --rule 指名不存在 → 紅",
            res["lamp"] == "RED" and run_all(root, root / "missing.json")["lamp"] == "RED" and run_all(root, bp, only="NO-SUCH")["lamp"] == "RED")
        book["rules"].append({"rule_id": "R-IMP", "rule_type": "FORMULA_INVARIANT", "target_callable": "not_a_real_pkg.mod:f",
                              "invariants": ["x == 1"]})
        bp.write_text(json.dumps(book), encoding="utf-8")
        ro = run_all(root, bp, only="R-IMP", allow_repo_import=False)["rules"][0]
        chk("⑪b 只讀模式:會匯入倉內程式的規則不執行 → 黃(不匯入、不算綠)", ro["lamp"] == "YELLOW" and "只讀" in ro["note"]
            and "not_a_real_pkg" not in sys.modules, ro)
        chk("⑫ Hypothesis 例子庫只在系統暫存夾(冊寫 C:/... 也只取最後一節)",
            hypothesis_db_path({"hypothesis_db_dir": "C:/VIA_Temp/hypothesis"}) == Path(tempfile.gettempdir()) / "hypothesis")
    real = find_rules_book(repo_root_of(HERE.parent))
    if real is None:
        print("  [GRAY] ⑬ 本倉規則冊:找不到(暫存夾)→ 實冊未跑", flush=True)
    else:
        r = run_all(repo_root_of(HERE.parent), real)
        chk("⑬ 本倉規則冊 %s 沒有紅" % real.name, r["lamp"] != "RED", [(x["rule_id"], x["lamp"], x["violations"][:2]) for x in r["rules"]])
    print(f"  [計] {TAG} 自測 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv: list[str] | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if a[0] in ("--selftest", "selftest"):
        return selftest()
    root = repo_root_of(Path.cwd().resolve())
    if a[0] == "list":
        book = find_rules_book(root)
        if book is None:
            print(f"[RED] {RULES_STEM}_v*.json 不在")
            return 1
        for r in load_universal_rules(book).rules:
            print(f"  {r.rule_id:<32} {r.rule_type:<18} {'on ' if r.enabled else 'off'} {r.description}")
        return 0
    if a[0] == "run":
        rules = a[a.index("--rules") + 1] if "--rules" in a else None
        only = a[a.index("--rule") + 1] if "--rule" in a else None
        res = run_all(root, Path(rules) if rules else None, only)
        if "--json" in a:
            print(json.dumps(res, ensure_ascii=False, indent=1))
        else:
            _print(res)
        return {"GREEN": 0, "YELLOW": 2, "RED": 1}[res["lamp"]]
    print(f"未知動詞 {a[0]!r};用 run | list | --selftest")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
