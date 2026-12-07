#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
VERITAS INTELLIGENCE ANALYTICS
Veritas Central Governance (理)
財務報表 SSOT 同義字對齊、加減法衍生補全與 FIN_RATIO_CODEBOOK 計算引擎

SSOT Target:
- Engine : SSOT-VCGC-V01-ENG0255 (VIA_FinStatement_Engine_v0100.py)
- Schema : SSOT-VCGC-V01-FIN0100 (VIA_FinStatement_SSOT_v0100.json)
- Compat : VDF_MDL003 v0102 & FIN_RATIO_CODEBOOK (29 Ratios + 3/4-Step DuPont)
"""

from __future__ import annotations

# [ANCHOR:IMPORTS_EXT]
import datetime as dt
import hashlib
import json
import math
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, Mapping, Optional, Sequence

try:
    import polars as pl
except ImportError:
    pl = None  # type: ignore[assignment]

try:
    import pandas as pd
except ImportError:
    pd = None  # type: ignore[assignment]


SourcePlatform = Literal["TWSE", "TPEX", "YFINANCE", "AUTO"]
RatioStatus = Literal["COMPUTED", "WITHHELD_MISSING_INPUT", "WITHHELD_NON_POSITIVE_DENOM", "UNAVAILABLE_IN_MOPS_SUMMARY"]


# =============================================================================
# 1. 結構化日誌路由（嚴禁 print() 污染 stdio）
# =============================================================================
# [ANCHOR:LOGGER_GATE]
def emit_stderr_log(level: str, stage: str, message: str, meta: Optional[dict[str, Any]] = None) -> None:
    """輸出結構化 JSON 日誌至 sys.stderr，確保 MCP stdio 管線純淨。"""
    payload: dict[str, Any] = {
        "ts_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "level": level,
        "stage": stage,
        "msg": message,
    }
    if meta:
        payload["meta"] = meta
    sys.stderr.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
    sys.stderr.flush()


# =============================================================================
# 2. 契約與狀態資料模型
# =============================================================================
# [ANCHOR:CONTRACTS_SCHEMA]
@dataclass(frozen=True)
class RatioOutcome:
    """單一財務比率實算結果（含缺項與非正分母攔截原因）。"""

    code: str
    value: Optional[float]
    status: RatioStatus
    formula_used: str
    note: Optional[str] = None


@dataclass
class NormalizedFinPeriod:
    """單期正規化後之損益表、資產負債表橋接與比率計算結果。"""

    company_id: str
    fiscal_year: int
    fiscal_season: int
    source_platform: str
    is_ytd: bool
    fields: dict[str, Optional[float]] = field(default_factory=dict)
    derived_notes: list[str] = field(default_factory=list)
    reconcile_warnings: list[str] = field(default_factory=list)
    ratios: dict[str, RatioOutcome] = field(default_factory=dict)


# =============================================================================
# 3. 預設 SSOT 映射規則與加減法衍生／對帳拓撲
# =============================================================================
# [ANCHOR:SSOT_RULES]
HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "company_id": ("company_id", "公司代號", "SecuritiesCompanyCode", "ticker", "Ticker"),
    "fiscal_year": ("fiscal_year", "年度", "Year", "year"),
    "fiscal_season": ("fiscal_season", "季別", "Season", "quarter"),
}

FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    # 損益表本體 (TWSE t187ap06_L_ci & TPEx mopsfin_t187ap06_O_ci 同名 + yfinance + VDF_MDL003 備援)
    "revenue": ("revenue", "營業收入", "Total Revenue"),
    "cogs": ("cogs", "營業成本", "銷貨成本", "Cost Of Revenue"),
    "bio_gain_init": ("bio_gain_init", "原始認列生物資產及農產品之利益（損失）"),
    "bio_gain_fv": ("bio_gain_fv", "生物資產當期公允價值減出售成本之變動利益（損失）"),
    "gross_profit_raw": ("gross_profit_raw", "營業毛利（毛損）", "Gross Profit"),
    "unrealized_gp": ("unrealized_gp", "未實現銷貨（損）益"),
    "realized_gp": ("realized_gp", "已實現銷貨（損）益"),
    "gross_profit": ("gross_profit", "營業毛利（毛損）淨額"),
    "opex": ("opex", "營業費用", "Operating Expense"),
    "other_op_net": ("other_op_net", "其他收益及費損淨額"),
    "operating_income": ("operating_income", "營業利益（損失）", "Operating Income"),
    "non_op_net": ("non_op_net", "營業外收入及支出"),
    "pretax_income": ("pretax_income", "稅前淨利（淨損）", "Pretax Income"),
    "tax_expense": ("tax_expense", "所得稅費用（利益）", "Tax Provision"),
    "cont_op_net": ("cont_op_net", "繼續營業單位本期淨利（淨損）", "Net Income Continuous Operations"),
    "disc_op_net": ("disc_op_net", "停業單位損益", "Net Income Discontinuous Operations"),
    "pre_merger_nci": ("pre_merger_nci", "合併前非屬共同控制股權損益"),
    "net_income": ("net_income", "本期淨利（淨損）", "Net Income"),
    "oci_net": ("oci_net", "其他綜合損益（淨額）"),
    "pre_merger_oci": ("pre_merger_oci", "合併前非屬共同控制股權綜合損益淨額"),
    "total_ci": ("total_ci", "本期綜合損益總額"),
    "net_income_parent": ("net_income_parent", "淨利（淨損）歸屬於母公司業主", "Net Income Common Stockholders"),
    "net_income_predecessor": ("net_income_predecessor", "淨利（淨損）歸屬於共同控制下前手權益"),
    "net_income_nci": ("net_income_nci", "淨利（淨損）歸屬於非控制權益", "Minority Interests"),
    "ci_parent": ("ci_parent", "綜合損益總額歸屬於母公司業主"),
    "ci_predecessor": ("ci_predecessor", "綜合損益總額歸屬於共同控制下前手權益"),
    "ci_nci": ("ci_nci", "綜合損益總額歸屬於非控制權益"),
    "eps_basic": ("eps_basic", "基本每股盈餘（元）", "基本每股盈餘", "Basic EPS"),
    "eps_diluted": ("eps_diluted", "稀釋每股盈餘（元）", "稀釋每股盈餘", "Diluted EPS"),
    # 資產負債表簡表橋接欄位
    "current_assets": ("current_assets", "流動資產", "Current Assets"),
    "non_current_assets": ("non_current_assets", "非流動資產", "Total Non Current Assets"),
    "total_assets": ("total_assets", "資產總計", "Total Assets"),
    "current_liabilities": ("current_liabilities", "流動負債", "Current Liabilities"),
    "non_current_liabilities": ("non_current_liabilities", "非流動負債", "Total Non Current Liabilities"),
    "total_liabilities": ("total_liabilities", "負債總計", "Total Liabilities Net Minority Interest"),
    "total_equity": ("total_equity", "權益總計", "股東權益", "Total Equity Gross Minority Interest"),
    "parent_equity": ("parent_equity", "歸屬於母公司業主之權益合計", "Stockholders Equity"),
    "non_controlling_equity": ("non_controlling_equity", "非控制權益"),
    # 外部補齊才具備之細項（MOPS 簡表無此欄）
    "ar": ("ar", "應收帳款", "Accounts Receivable"),
    "inventory": ("inventory", "存貨", "Inventory"),
    "ap": ("ap", "應付帳款", "Accounts Payable"),
    "interest_expense": ("interest_expense", "利息費用", "Interest Expense"),
    "ebit": ("ebit", "息稅前利益", "EBIT"),
    "ebitda": ("ebitda", "EBITDA"),
}

TICKER_CLEAN_RE = re.compile(r"^([1-9]\d{3}|00\d{3}[ABDLRTUV]?)(?:\.(?:TW|TWO)|\s+TT)?$", re.IGNORECASE)


# =============================================================================
# 4. 數值清洗與加減法衍生引擎
# =============================================================================
# [ANCHOR:DERIVATION_ENGINE]
def parse_clean_float(raw: Any) -> Optional[float]:
    """清洗千分位逗號、括號負數、破折號與 NaN，無法轉數值回傳 None（絕不猜 0）。"""
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return None if (math.isnan(raw) or math.isinf(raw)) else float(raw)

    text = str(raw).strip().replace(",", "").replace("，", "")
    if text in {"", "-", "—", "--", "N/A", "NA", "null", "None", "nan", "NaN"}:
        return None
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1].strip()
    try:
        val = float(text)
        return None if (math.isnan(val) or math.isinf(val)) else val
    except ValueError:
        return None


def normalize_company_id(raw_id: Any) -> str:
    """剝離 .TW / .TWO / TT 後綴並驗證台股代碼合法性。"""
    cleaned = str(raw_id or "").strip().upper()
    m = TICKER_CLEAN_RE.match(cleaned)
    if not m:
        raise ValueError(f"FAIL_CLOSED_INVALID_COMPANY_ID: '{raw_id}'")
    return m.group(1)


def normalize_fiscal_year(raw_year: Any) -> int:
    """統一轉為西元年（若為民國年 < 1911 自動加 1911）。"""
    val = parse_clean_float(raw_year)
    if val is None:
        raise ValueError(f"FAIL_CLOSED_INVALID_FISCAL_YEAR: '{raw_year}'")
    yr = int(val)
    return yr + 1911 if yr < 1911 else yr


def normalize_fiscal_season(raw_season: Any) -> int:
    """驗證季別必須落於 1..4。"""
    val = parse_clean_float(raw_season)
    if val is None or int(val) not in (1, 2, 3, 4):
        raise ValueError(f"FAIL_CLOSED_INVALID_FISCAL_SEASON: '{raw_season}'")
    return int(val)


def _safe_div(num: Optional[float], den: Optional[float]) -> tuple[Optional[float], Optional[RatioStatus]]:
    """安全除法：缺項回傳 WITHHELD_MISSING_INPUT，分母<=0 回傳 WITHHELD_NON_POSITIVE_DENOM。"""
    if num is None or den is None:
        return None, "WITHHELD_MISSING_INPUT"
    if den <= 0.0:
        return None, "WITHHELD_NON_POSITIVE_DENOM"
    return num / den, "COMPUTED"


def _avg_two(t0: Optional[float], t1: Optional[float]) -> Optional[float]:
    """計算期初與期末存量平均值（缺任一期即回傳 None，嚴禁拿單期期末硬算）。"""
    if t0 is None or t1 is None:
        return None
    return (t0 + t1) / 2.0


class VIAFinStatementEngine:
    """財務報表 SSOT 同義字對齊、加減法衍生補全與 FIN_RATIO_CODEBOOK 計算主引擎。"""

    def __init__(self, ssot_json_path: Optional[Path] = None, reconcile_tol: float = 2.0) -> None:
        self.reconcile_tol = reconcile_tol
        self.header_aliases: dict[str, tuple[str, ...]] = dict(HEADER_ALIASES)
        self.field_aliases: dict[str, tuple[str, ...]] = dict(FIELD_ALIASES)
        if ssot_json_path and ssot_json_path.is_file():
            self._load_external_ssot(ssot_json_path)

    def _load_external_ssot(self, json_path: Path) -> None:
        """從 VIA_FinStatement_SSOT_v0100.json 動態擴充同義字字典（只增不減）。"""
        doc = json.loads(json_path.read_text(encoding="utf-8"))
        for section in ("income_statement", "balance_sheet_bridge"):
            sec_obj = doc.get(section, {})
            for canon_key, spec in sec_obj.items():
                existing = list(self.field_aliases.get(canon_key, (canon_key,)))
                raw_aliases = spec.get("aliases") or spec.get("priority_aliases") or []
                if isinstance(raw_aliases, dict):
                    for plat_list in raw_aliases.values():
                        for name in plat_list:
                            if name not in existing:
                                existing.append(name)
                elif isinstance(raw_aliases, list):
                    for name in raw_aliases:
                        if name not in existing:
                            existing.append(name)
                self.field_aliases[canon_key] = tuple(existing)

    def _detect_platform(self, raw_row: Mapping[str, Any], hint: SourcePlatform) -> str:
        """自動辨識資料來源屬於 TWSE、TPEX 或 YFINANCE。"""
        if hint != "AUTO":
            return hint
        keys = set(raw_row.keys())
        if "公司代號" in keys or "年度" in keys:
            return "TWSE"
        if "SecuritiesCompanyCode" in keys or "Year" in keys:
            return "TPEX"
        if any(k in keys for k in ("Total Revenue", "Basic EPS", "Diluted EPS")):
            return "YFINANCE"
        return "UNKNOWN"

    def _extract_first_alias(self, raw_row: Mapping[str, Any], aliases: Sequence[str]) -> Any:
        for alias in aliases:
            if alias in raw_row and raw_row[alias] is not None:
                val = raw_row[alias]
                if str(val).strip() not in {"", "-", "—"}:
                    return val
        return None

    def normalize_record(
        self,
        raw_row: Mapping[str, Any],
        platform_hint: SourcePlatform = "AUTO",
        is_ytd: Optional[bool] = None,
    ) -> NormalizedFinPeriod:
        """將單筆原始財報紀錄映射至 SSOT 標準鍵值，並執行加減法補全與會計恆等式檢核。"""
        platform = self._detect_platform(raw_row, platform_hint)
        resolved_ytd = (platform in ("TWSE", "TPEX")) if is_ytd is None else is_ytd

        raw_cid = self._extract_first_alias(raw_row, self.header_aliases["company_id"])
        raw_yr = self._extract_first_alias(raw_row, self.header_aliases["fiscal_year"])
        raw_sn = self._extract_first_alias(raw_row, self.header_aliases["fiscal_season"])

        company_id = normalize_company_id(raw_cid)
        fiscal_year = normalize_fiscal_year(raw_yr)
        fiscal_season = normalize_fiscal_season(raw_sn)

        fields: dict[str, Optional[float]] = {}
        for canon_key, aliases in self.field_aliases.items():
            raw_val = self._extract_first_alias(raw_row, aliases)
            fields[canon_key] = parse_clean_float(raw_val)

        notes: list[str] = []
        warnings: list[str] = []

        # --- 加減法衍生 1：營業毛利（毛損）淨額優先鏈 ---
        if fields["gross_profit"] is None:
            if fields["gross_profit_raw"] is not None:
                unr = fields["unrealized_gp"] or 0.0
                rea = fields["realized_gp"] or 0.0
                fields["gross_profit"] = fields["gross_profit_raw"] - unr + rea
                if fields["unrealized_gp"] is not None or fields["realized_gp"] is not None:
                    notes.append("gross_profit = gross_profit_raw - unrealized_gp + realized_gp")
                else:
                    notes.append("gross_profit fallback to gross_profit_raw")
            elif fields["revenue"] is not None and fields["cogs"] is not None:
                fields["gross_profit"] = fields["revenue"] - fields["cogs"]
                notes.append("gross_profit derived = revenue - cogs")

        # --- 加減法衍生 2：營收 / 成本 / 營業費用 / 營業外 / 稅前 / 稅後 / 淨利歸屬 ---
        if fields["revenue"] is None and fields["gross_profit_raw"] is not None and fields["cogs"] is not None:
            fields["revenue"] = fields["gross_profit_raw"] + fields["cogs"]
            notes.append("revenue derived = gross_profit_raw + cogs")

        if fields["cogs"] is None and fields["revenue"] is not None and fields["gross_profit_raw"] is not None:
            fields["cogs"] = fields["revenue"] - fields["gross_profit_raw"]
            notes.append("cogs derived = revenue - gross_profit_raw")

        if fields["opex"] is None and fields["gross_profit"] is not None and fields["operating_income"] is not None:
            other_op = fields["other_op_net"] or 0.0
            fields["opex"] = fields["gross_profit"] + other_op - fields["operating_income"]
            notes.append("opex derived = gross_profit + other_op_net - operating_income")

        if fields["non_op_net"] is None and fields["pretax_income"] is not None and fields["operating_income"] is not None:
            fields["non_op_net"] = fields["pretax_income"] - fields["operating_income"]
            notes.append("non_op_net derived = pretax_income - operating_income")

        if fields["pretax_income"] is None and fields["operating_income"] is not None and fields["non_op_net"] is not None:
            fields["pretax_income"] = fields["operating_income"] + fields["non_op_net"]
            notes.append("pretax_income derived = operating_income + non_op_net")

        if fields["tax_expense"] is None and fields["pretax_income"] is not None and fields["cont_op_net"] is not None:
            fields["tax_expense"] = fields["pretax_income"] - fields["cont_op_net"]
            notes.append("tax_expense derived = pretax_income - cont_op_net")

        if fields["cont_op_net"] is None and fields["pretax_income"] is not None and fields["tax_expense"] is not None:
            fields["cont_op_net"] = fields["pretax_income"] - fields["tax_expense"]
            notes.append("cont_op_net derived = pretax_income - tax_expense")

        if fields["net_income"] is None and fields["cont_op_net"] is not None:
            disc = fields["disc_op_net"] or 0.0
            pre_m = fields["pre_merger_nci"] or 0.0
            fields["net_income"] = fields["cont_op_net"] + disc + pre_m
            notes.append("net_income derived = cont_op_net + disc_op_net + pre_merger_nci")

        if fields["total_ci"] is None and fields["net_income"] is not None and fields["oci_net"] is not None:
            pre_oci = fields["pre_merger_oci"] or 0.0
            fields["total_ci"] = fields["net_income"] + fields["oci_net"] + pre_oci
            notes.append("total_ci derived = net_income + oci_net + pre_merger_oci")

        if fields["net_income_nci"] is None and fields["net_income"] is not None and fields["net_income_parent"] is not None:
            pre_m = fields["net_income_predecessor"] or 0.0
            fields["net_income_nci"] = fields["net_income"] - fields["net_income_parent"] - pre_m
            notes.append("net_income_nci derived = net_income - net_income_parent - net_income_predecessor")

        # --- 加減法衍生 3：資產負債表簡表橋接（營運資金 = 流動資產 - 流動負債） ---
        if fields["current_assets"] is None and fields["total_assets"] is not None and fields["non_current_assets"] is not None:
            fields["current_assets"] = fields["total_assets"] - fields["non_current_assets"]
            notes.append("current_assets derived = total_assets - non_current_assets")

        if fields["current_liabilities"] is None and fields["total_liabilities"] is not None and fields["non_current_liabilities"] is not None:
            fields["current_liabilities"] = fields["total_liabilities"] - fields["non_current_liabilities"]
            notes.append("current_liabilities derived = total_liabilities - non_current_liabilities")

        if fields["total_liabilities"] is None and fields["total_assets"] is not None and fields["total_equity"] is not None:
            fields["total_liabilities"] = fields["total_assets"] - fields["total_equity"]
            notes.append("total_liabilities derived = total_assets - total_equity")

        if fields["current_assets"] is not None and fields["current_liabilities"] is not None:
            fields["working_capital"] = fields["current_assets"] - fields["current_liabilities"]
            notes.append("working_capital derived = current_assets - current_liabilities")
        else:
            fields["working_capital"] = None

        # --- 會計恆等式交叉檢核（容許千元四捨五入誤差） ---
        if all(fields[k] is not None for k in ("gross_profit", "opex", "operating_income")):
            expected_op = (fields["gross_profit"] or 0.0) - (fields["opex"] or 0.0) + (fields["other_op_net"] or 0.0)
            if abs(expected_op - (fields["operating_income"] or 0.0)) > self.reconcile_tol:
                warnings.append(
                    f"OPERATING_INCOME_MISMATCH: expected={expected_op:.2f}, actual={fields['operating_income']:.2f}"
                )

        if all(fields[k] is not None for k in ("total_assets", "total_liabilities", "total_equity")):
            expected_assets = (fields["total_liabilities"] or 0.0) + (fields["total_equity"] or 0.0)
            if abs(expected_assets - (fields["total_assets"] or 0.0)) > self.reconcile_tol:
                warnings.append(
                    f"BALANCE_SHEET_IMBALANCE: L+E={expected_assets:.2f}, A={fields['total_assets']:.2f}"
                )

        return NormalizedFinPeriod(
            company_id=company_id,
            fiscal_year=fiscal_year,
            fiscal_season=fiscal_season,
            source_platform=platform,
            is_ytd=resolved_ytd,
            fields=fields,
            derived_notes=notes,
            reconcile_warnings=warnings,
        )

    def merge_cross_source_period(
        self,
        primary: NormalizedFinPeriod,
        supplement: NormalizedFinPeriod,
    ) -> NormalizedFinPeriod:
        """
        跨來源補全（例如以 TWSE/TPEx 為主、yfinance 補齊 Diluted EPS）：
        僅填補 primary 為 None 的欄位，絕不覆蓋主來源實算值。
        """
        if (primary.company_id, primary.fiscal_year, primary.fiscal_season) != (
            supplement.company_id,
            supplement.fiscal_year,
            supplement.fiscal_season,
        ):
            raise ValueError("FAIL_CLOSED_CROSS_SOURCE_KEY_MISMATCH")

        merged_fields = dict(primary.fields)
        merged_notes = list(primary.derived_notes)
        for key, sup_val in supplement.fields.items():
            if merged_fields.get(key) is None and sup_val is not None:
                merged_fields[key] = sup_val
                merged_notes.append(f"{key} supplemented from {supplement.source_platform}")

        return NormalizedFinPeriod(
            company_id=primary.company_id,
            fiscal_year=primary.fiscal_year,
            fiscal_season=primary.fiscal_season,
            source_platform=f"{primary.source_platform}+{supplement.source_platform}",
            is_ytd=primary.is_ytd,
            fields=merged_fields,
            derived_notes=merged_notes,
            reconcile_warnings=list(primary.reconcile_warnings),
        )

    def compute_codebook_ratios(
        self,
        curr: NormalizedFinPeriod,
        prev_bs: Optional[NormalizedFinPeriod] = None,
        prior_year_same_season: Optional[NormalizedFinPeriod] = None,
    ) -> NormalizedFinPeriod:
        """
        依據中央冊 FIN_RATIO_CODEBOOK 計算所有可實算比率與杜邦 3/4 段拆解：
        - ROE / ROA / ASSET_TURNOVER 分母強制使用期初(prev_bs)與期末(curr)平均存量。
        - 開放資料簡表缺失之細項（存貨/應收/應付/利息/EBIT/EBITDA）回傳 UNAVAILABLE_IN_MOPS_SUMMARY，絕不推估。
        """
        f = curr.fields
        pf = prev_bs.fields if prev_bs else {}
        ratios: dict[str, RatioOutcome] = {}

        def _record(code: str, num: Optional[float], den: Optional[float], formula: str, note: Optional[str] = None) -> None:
            val, st = _safe_div(num, den)
            ratios[code] = RatioOutcome(code=code, value=val, status=st, formula_used=formula, note=note)

        # 1. 獲利比率 (Profitability)
        _record("GROSS_MARGIN", f.get("gross_profit"), f.get("revenue"), "gross_profit / revenue")
        _record("OPERATING_MARGIN", f.get("operating_income"), f.get("revenue"), "operating_income / revenue")
        _record("NET_MARGIN", f.get("net_income"), f.get("revenue"), "net_income / revenue")

        for missing_code, col_key, formula in (
            ("EBIT_RATIO", "ebit", "ebit / revenue"),
            ("EBITDA_RATIO", "ebitda", "ebitda / revenue"),
        ):
            if f.get(col_key) is None:
                ratios[missing_code] = RatioOutcome(
                    code=missing_code,
                    value=None,
                    status="UNAVAILABLE_IN_MOPS_SUMMARY",
                    formula_used=formula,
                    note="開放資料簡表無此欄，須外接完整財報或 yfinance",
                )
            else:
                _record(missing_code, f.get(col_key), f.get("revenue"), formula)

        # 2. 報酬與杜邦拆解 (Returns & DuPont - 強制期初期末平均分母)
        avg_assets = _avg_two(pf.get("total_assets"), f.get("total_assets"))
        avg_equity = _avg_two(pf.get("total_equity"), f.get("total_equity"))
        avg_parent_equity = _avg_two(pf.get("parent_equity"), f.get("parent_equity"))

        _record(
            "ROE",
            f.get("net_income"),
            avg_equity,
            "net_income / avg(total_equity_t0, total_equity_t1)",
            note="合併總權益口徑（含非控制權益）",
        )
        _record(
            "ROE_PARENT",
            f.get("net_income_parent"),
            avg_parent_equity,
            "net_income_parent / avg(parent_equity_t0, parent_equity_t1)",
            note="純母公司業主口徑（不可與合併權益混用）",
        )
        _record("ROA", f.get("net_income"), avg_assets, "net_income / avg(total_assets_t0, total_assets_t1)")

        # 杜邦三步因子
        _record("EQUITY_MULTIPLIER", avg_assets, avg_equity, "avg_total_assets / avg_total_equity")
        nm = ratios["NET_MARGIN"].value
        at_val, at_st = _safe_div(f.get("revenue"), avg_assets)
        em = ratios["EQUITY_MULTIPLIER"].value
        if nm is not None and at_val is not None and em is not None:
            ratios["DUPONT_3STEP_ROE"] = RatioOutcome(
                code="DUPONT_3STEP_ROE",
                value=nm * at_val * em,
                status="COMPUTED",
                formula_used="NET_MARGIN * ASSET_TURNOVER * EQUITY_MULTIPLIER",
            )
        else:
            ratios["DUPONT_3STEP_ROE"] = RatioOutcome(
                code="DUPONT_3STEP_ROE",
                value=None,
                status="WITHHELD_MISSING_INPUT",
                formula_used="NET_MARGIN * ASSET_TURNOVER * EQUITY_MULTIPLIER",
            )

        # 杜邦四段拆解（拆至稅前淨利；稅前淨利 <= 0 時稅負段標記 WITHHELD）
        pretax = f.get("pretax_income")
        net_inc = f.get("net_income")
        rev = f.get("revenue")
        if pretax is None or net_inc is None or rev is None or at_val is None or em is None:
            ratios["DUPONT_TAX_BURDEN"] = RatioOutcome("DUPONT_TAX_BURDEN", None, "WITHHELD_MISSING_INPUT", "net_income / pretax_income")
            ratios["DUPONT_PRETAX_MARGIN"] = RatioOutcome("DUPONT_PRETAX_MARGIN", None, "WITHHELD_MISSING_INPUT", "pretax_income / revenue")
            ratios["DUPONT_4STEP_ROE"] = RatioOutcome("DUPONT_4STEP_ROE", None, "WITHHELD_MISSING_INPUT", "TAX_BURDEN * PRETAX_MARGIN * ASSET_TURNOVER * EQUITY_MULTIPLIER")
        elif pretax <= 0.0:
            ratios["DUPONT_TAX_BURDEN"] = RatioOutcome(
                "DUPONT_TAX_BURDEN",
                None,
                "WITHHELD_NON_POSITIVE_DENOM",
                "net_income / pretax_income",
                note="稅前淨利為負或為零時稅負段無意義，依規不計算",
            )
            _record("DUPONT_PRETAX_MARGIN", pretax, rev, "pretax_income / revenue")
            ratios["DUPONT_4STEP_ROE"] = RatioOutcome(
                "DUPONT_4STEP_ROE",
                None,
                "WITHHELD_NON_POSITIVE_DENOM",
                "TAX_BURDEN * PRETAX_MARGIN * ASSET_TURNOVER * EQUITY_MULTIPLIER",
            )
        else:
            tax_burden = net_inc / pretax
            pretax_margin, pm_st = _safe_div(pretax, rev)
            ratios["DUPONT_TAX_BURDEN"] = RatioOutcome("DUPONT_TAX_BURDEN", tax_burden, "COMPUTED", "net_income / pretax_income")
            ratios["DUPONT_PRETAX_MARGIN"] = RatioOutcome("DUPONT_PRETAX_MARGIN", pretax_margin, pm_st or "WITHHELD_MISSING_INPUT", "pretax_income / revenue")
            if pretax_margin is not None:
                ratios["DUPONT_4STEP_ROE"] = RatioOutcome(
                    "DUPONT_4STEP_ROE",
                    tax_burden * pretax_margin * at_val * em,
                    "COMPUTED",
                    "TAX_BURDEN * PRETAX_MARGIN * ASSET_TURNOVER * EQUITY_MULTIPLIER",
                )

        # 3. 週轉率 (Turnover - 5 式)
        ratios["ASSET_TURNOVER"] = RatioOutcome(
            code="ASSET_TURNOVER",
            value=at_val,
            status=at_st or "WITHHELD_MISSING_INPUT",
            formula_used="revenue / avg(total_assets_t0, total_assets_t1)",
        )
        _record("WC_TURNOVER", f.get("revenue"), f.get("working_capital"), "revenue / (current_assets - current_liabilities)")

        for code, num_key, stock_key, formula in (
            ("AR_TURNOVER", "revenue", "ar", "revenue / avg(ar_t0, ar_t1)"),
            ("INVENTORY_TURNOVER", "cogs", "inventory", "cogs / avg(inventory_t0, inventory_t1)"),
            ("AP_TURNOVER", "cogs", "ap", "cogs / avg(ap_t0, ap_t1)"),
        ):
            avg_stock = _avg_two(pf.get(stock_key), f.get(stock_key))
            if avg_stock is None:
                ratios[code] = RatioOutcome(code, None, "UNAVAILABLE_IN_MOPS_SUMMARY", formula)
            else:
                _record(code, f.get(num_key), avg_stock, formula)

        # 4. 結構與流動 (Structure & Liquidity - 5 式)
        _record("DEBT_RATIO", f.get("total_liabilities"), f.get("total_assets"), "total_liabilities / total_assets")
        _record("EQUITY_RATIO", f.get("total_equity"), f.get("total_assets"), "total_equity / total_assets")
        _record("CURRENT_RATIO", f.get("current_assets"), f.get("current_liabilities"), "current_assets / current_liabilities")

        if f.get("inventory") is None:
            ratios["QUICK_RATIO"] = RatioOutcome("QUICK_RATIO", None, "UNAVAILABLE_IN_MOPS_SUMMARY", "(current_assets - inventory) / current_liabilities")
        else:
            quick_num = (f["current_assets"] - f["inventory"]) if f.get("current_assets") is not None else None
            _record("QUICK_RATIO", quick_num, f.get("current_liabilities"), "(current_assets - inventory) / current_liabilities")

        if f.get("ebit") is None or f.get("interest_expense") is None:
            ratios["INTEREST_COVERAGE"] = RatioOutcome("INTEREST_COVERAGE", None, "UNAVAILABLE_IN_MOPS_SUMMARY", "ebit / interest_expense")
        else:
            _record("INTEREST_COVERAGE", f.get("ebit"), f.get("interest_expense"), "ebit / interest_expense")

        # 5. 成長率 YoY (同季累計對同季累計：(本期 - 去年同期) / abs(去年同期))
        if prior_year_same_season is not None:
            yf = prior_year_same_season.fields
            for g_code, field_key in (
                ("YOY_REVENUE", "revenue"),
                ("YOY_GROSS_PROFIT", "gross_profit"),
                ("YOY_OPERATING_INCOME", "operating_income"),
                ("YOY_NET_INCOME", "net_income"),
                ("YOY_EPS_BASIC", "eps_basic"),
            ):
                c_val = f.get(field_key)
                p_val = yf.get(field_key)
                if c_val is None or p_val is None:
                    ratios[g_code] = RatioOutcome(g_code, None, "WITHHELD_MISSING_INPUT", f"({field_key}_t - {field_key}_t-4) / abs({field_key}_t-4)")
                elif p_val == 0.0:
                    ratios[g_code] = RatioOutcome(g_code, None, "WITHHELD_NON_POSITIVE_DENOM", f"({field_key}_t - {field_key}_t-4) / abs({field_key}_t-4)")
                else:
                    ratios[g_code] = RatioOutcome(g_code, (c_val - p_val) / abs(p_val), "COMPUTED", f"({field_key}_t - {field_key}_t-4) / abs({field_key}_t-4)")

        curr.ratios = ratios
        return curr


# =============================================================================
# 5. ACID 原子寫入與 5 版 .sdd_bak 滾動備份（收據輸出用）
# =============================================================================
# [ANCHOR:ATOMIC_IO]
def atomic_write_json_with_rolling_backup(
    target_path: Path,
    payload: Any,
    max_backups: int = 5,
) -> str:
    """同目錄 .sdd_bak 5 版輪替 + .sdd_tmp 原子 os.replace() 寫入並回傳 SHA-256。"""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"

    if target_path.is_file():
        ts_tag = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        bak_path = target_path.parent / f"{target_path.name}.{ts_tag}.sdd_bak"
        shutil.copy2(target_path, bak_path)
        existing_baks = sorted(target_path.parent.glob(f"{target_path.name}.*.sdd_bak"))
        for old_bak in existing_baks[:-max_backups]:
            old_bak.unlink(missing_ok=True)

    fd, tmp_name = tempfile.mkstemp(prefix=".sdd_tmp_", dir=str(target_path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(serialized)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, target_path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise

    return hashlib.sha256(target_path.read_bytes()).hexdigest()


if __name__ == "__main__":
    # 內建自檢：驗證 TWSE/TPEx 同名、yfinance Diluted EPS 跨源補齊、加減法衍生與杜邦恆等式
    engine = VIAFinStatementEngine()

    # 模擬 t0 期初資產負債表 (113Q4) 與 t1 期末財報 (114Q1)
    t0_bs = engine.normalize_record(
        {
            "公司代號": "1101",
            "年度": "113",
            "季別": "4",
            "資產總計": "450000",
            "負債總計": "200000",
            "權益總計": "250000",
            "歸屬於母公司業主之權益合計": "230000",
        }
    )
    t1_twse = engine.normalize_record(
        {
            "公司代號": "1101",
            "年度": "114",
            "季別": "1",
            "營業收入": "35000",
            "營業成本": "28000",
            "營業毛利（毛損）": "7000",
            "營業毛利（毛損）淨額": "7000",
            "營業費用": "3500",
            "營業利益（損失）": "3500",
            "營業外收入及支出": "500",
            "稅前淨利（淨損）": "4000",
            "所得稅費用（利益）": "800",
            "本期淨利（淨損）": "3200",
            "淨利（淨損）歸屬於母公司業主": "3000",
            "基本每股盈餘（元）": "0.63",
            "流動資產": "180000",
            "流動負債": "90000",
            "資產總計": "470000",
            "負債總計": "210000",
            "權益總計": "260000",
            "歸屬於母公司業主之權益合計": "240000",
        }
    )
    t1_yf = engine.normalize_record(
        {
            "ticker": "1101.TW",
            "year": 2025,
            "quarter": 1,
            "Basic EPS": 0.63,
            "Diluted EPS": 0.61,
        },
        platform_hint="YFINANCE",
    )

    merged = engine.merge_cross_source_period(t1_twse, t1_yf)
    evaluated = engine.compute_codebook_ratios(curr=merged, prev_bs=t0_bs)

    # 驗證杜邦三步 & 四段乘積必須 100% 等於原始 ROE
    roe = evaluated.ratios["ROE"].value
    dupont_3 = evaluated.ratios["DUPONT_3STEP_ROE"].value
    dupont_4 = evaluated.ratios["DUPONT_4STEP_ROE"].value
    assert roe is not None and dupont_3 is not None and dupont_4 is not None
    assert abs(roe - dupont_3) < 1e-12
    assert abs(roe - dupont_4) < 1e-12
    assert evaluated.fields["eps_diluted"] == 0.61
    assert evaluated.fields["working_capital"] == 90000.0
    assert evaluated.ratios["INVENTORY_TURNOVER"].status == "UNAVAILABLE_IN_MOPS_SUMMARY"
    emit_stderr_log("INFO", "SELF_TEST", "VIA_FinStatement_Engine_v0100 自檢全數通過", {"ROE": round(roe, 6)})
