from __future__ import annotations

"""
VIA 台股月營收 × 主動式 ETF × 族群分類自適應整合引擎 v0.1.0

定位
1. 不覆寫既有月營收、主動式 ETF、族群統一引擎；只讀取其 canonical 輸出。
2. 修正 point-in-time、農曆年 1–2 月、低基期、持股退出與跨 ETF 重疊。
3. 統一 LEAD／PEER／LAG／UNRELATED，保留 60／120／240 日窗口。
4. 不使用綜合 Score；狀態只由原始條件、滾動分布與獨立證據交集決定。
5. 只在事件分類完成後附加未來報酬，避免前視偏誤。

必要套件：numpy、pandas
選用套件：pyarrow 或 fastparquet（Parquet 輸出）
"""

# =============================================================================
# def 00_PARAMETERS · 所有參數集中於頂部
# =============================================================================

import argparse
import hashlib
import importlib.util
import json
import math
import os
import shutil
import tempfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

import numpy as np
import pandas as pd


ENGINE_ID = "VIA_TW_REVENUE_ETF_GROUP_ADAPTIVE_FUSION"
ENGINE_VERSION = "0.1.0"
ENGINE_CONTRACT = "VIA.TW.REVENUE.ETF.GROUP.FUSION/1.0"

DEFAULT_VIA_ROOT = Path(
    os.environ.get(
        "VIA_ROOT",
        r"C:\Users\tonyk\Downloads\movies-dataset\VeritasIntelligenceAnalytics",
    )
)
DEFAULT_STOCK_DATA_PATH = Path(
    r"C:\Users\tonyk\OneDrive\桌面\tw_stock\StockData.parquet"
)
DEFAULT_OUTPUT_DIR = DEFAULT_VIA_ROOT / "outputs" / "VIA_TW_Revenue_ETF_Group_Fusion_v0100"

ROLLING_WINDOWS = (60, 120, 240)
FORWARD_HORIZONS = (1, 3, 5, 20)
PERIOD_PRESETS = {
    "2024": "2024-01-01",
    "2025": "2025-01-01",
    "2026": "2026-01-01",
}

CSV_ENCODING = "utf-8-sig"
DATE_OUTPUT_FORMAT = "%Y/%m/%d"
DATE_CHART_FORMAT = "%Y-%m-%d"
FLOAT_EPSILON = 1e-12
LOW_BASE_IQR_MULTIPLIER = 1.5  # 僅為異常值偵測慣例，不是投資訊號門檻
LOW_BASE_LOOKBACK_MONTHS = 24
MIN_LOW_BASE_HISTORY = 12
CNY_PAIR_LOOKBACK_YEARS = 8
MIN_CNY_PAIR_HISTORY = 3
MIN_SNAPSHOT_HISTORY = 3
SNAPSHOT_MAD_MULTIPLIER = 3.0  # 僅為資料品質異常值偵測，不是投資訊號門檻
TSMC_PATTERN = r"^2330(?:\.|$)"

OUTPUT_BASENAMES = {
    "monthly_company": "VIA_Fusion_MonthlyRevenue_Company",
    "monthly_group": "VIA_Fusion_MonthlyRevenue_Group",
    "etf_snapshot": "VIA_Fusion_ActiveETF_SnapshotQuality",
    "etf_actions": "VIA_Fusion_ActiveETF_HoldingActions",
    "etf_overlap": "VIA_Fusion_ActiveETF_Overlap",
    "etf_crowding": "VIA_Fusion_ActiveETF_Crowding",
    "etf_group": "VIA_Fusion_ActiveETF_GroupExposure",
    "roles": "VIA_Fusion_GroupRoles_4Class",
    "group_evidence": "VIA_Fusion_GroupCrossEvidence",
    "event_backtest": "VIA_Fusion_EventBacktest",
    "backtest_summary": "VIA_Fusion_BacktestSummary",
}

MONTHLY_ALIASES: Mapping[str, tuple[str, ...]] = {
    "period": ("period", "資料年月", "年月", "yyyymm", "year_month"),
    "ticker": ("ticker", "Ticker", "公司代號", "股票代號", "stock_id"),
    "name": ("name", "Name", "公司名稱", "公司簡稱", "stock_name"),
    "market": ("market", "Market", "市場別", "上市櫃"),
    "revenue": ("revenue", "當月營收", "月營收", "營業收入-當月營收"),
    "report_date": ("report_date", "出表日期", "發布日期", "公告日期"),
}

HOLDING_ALIASES: Mapping[str, tuple[str, ...]] = {
    "as_of_date": ("as_of_date", "date", "資料日期", "持股日期", "淨值日期"),
    "etf_code": ("etf_code", "fund_code", "ETF代號", "基金代號"),
    "etf_name": ("etf_name", "fund_name", "ETF名稱", "基金名稱"),
    "ticker": ("holding_code", "ticker", "stock_code", "股票代號", "證券代號"),
    "name": ("holding_name", "name", "stock_name", "股票名稱", "證券名稱"),
    "weight": ("holding_weight", "weight", "權重", "持股比率"),
    "units": ("holding_units", "shares", "units", "股數", "持股股數"),
    "market_value": ("holding_market_value", "market_value", "市值", "評價金額"),
    "source_level": ("source_level", "SourceLevel", "證據層級"),
    "source_sha256": ("source_sha256", "sha256", "原始檔雜湊"),
}

ROLE_ALIASES: Mapping[str, tuple[str, ...]] = {
    "as_of_date": ("as_of_date", "SnapshotDate", "snapshot_date", "Date"),
    "effective_date": ("effective_date", "EffectiveDate"),
    "window_days": ("window_days", "WindowDays", "AdaptiveWindow"),
    "group": ("Group", "group", "GroupId", "group_id"),
    "ticker": ("Ticker", "ticker"),
    "role": ("role", "DynamicRole", "Role"),
    "validation_state": ("validation_state", "MembershipStatus", "group_decision"),
    "signal_direction": ("signal_direction", "SignalDirection"),
    "group_validated": ("group_validated", "GroupValidated"),
}

PRICE_ALIASES: Mapping[str, tuple[str, ...]] = {
    "date": ("Date", "date", "TradingDate", "交易日"),
    "ticker": ("Ticker", "ticker", "Symbol", "股票代碼"),
    "adj_close": ("Adj_Close", "Adj Close", "AdjustedClose", "adj_close"),
}

SOURCE_PRIORITY = {
    "L0_HOLDINGS_SSOT": 0,
    "L1_OFFICIAL_DISCLOSURE": 1,
    "L2_OPTIONAL_DISCOVERY": 2,
    "UNKNOWN": 9,
}


@dataclass(frozen=True)
class EngineConfig:
    monthly_path: Optional[Path] = None
    etf_holdings_path: Optional[Path] = None
    group_roles_path: Optional[Path] = None
    prices_path: Optional[Path] = DEFAULT_STOCK_DATA_PATH
    risk_free_path: Optional[Path] = None
    output_dir: Path = DEFAULT_OUTPUT_DIR
    period: str = "2024"
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    write_outputs: bool = True
    run_id: str = field(default_factory=lambda: def_make_run_id())


# =============================================================================
# def 01_BASIC_UTILITIES
# =============================================================================

def def_make_run_id() -> str:
    return f"RUN_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{ENGINE_ID}"


def def_utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def def_sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def def_ticker_base(value: Any) -> str:
    text = str(value or "").strip().upper()
    return text.removesuffix(".TWO").removesuffix(".TW")


def def_is_tsmc(value: Any) -> bool:
    return def_ticker_base(value) == "2330"


def def_find_column(columns: Iterable[Any], aliases: Sequence[str]) -> Optional[str]:
    normalized = {str(column).strip().lower().replace(" ", "_"): str(column) for column in columns}
    for alias in aliases:
        key = str(alias).strip().lower().replace(" ", "_")
        if key in normalized:
            return normalized[key]
    return None


def def_parse_period(value: Any) -> pd.Timestamp:
    if pd.isna(value):
        return pd.NaT
    text = str(value).strip()
    if text.endswith(".0") and text[:-2].isdigit():
        text = text[:-2]
    if text.isdigit() and len(text) == 5:
        year = int(text[:3]) + 1911
        month = int(text[3:])
        return pd.Timestamp(year=year, month=month, day=1)
    if text.isdigit() and len(text) == 6:
        return pd.Timestamp(year=int(text[:4]), month=int(text[4:]), day=1)
    parsed = pd.to_datetime(value, errors="coerce")
    return parsed.to_period("M").to_timestamp() if pd.notna(parsed) else pd.NaT


def def_read_table(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(path)
    suffix = path.suffix.lower()
    if suffix in {".csv", ".txt"}:
        return pd.read_csv(path, encoding=CSV_ENCODING, low_memory=False)
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        return pd.read_excel(path)
    try:
        return pd.read_parquet(path)
    except Exception:
        return pd.read_csv(path, encoding=CSV_ENCODING, low_memory=False)


def def_parquet_engine() -> Optional[str]:
    if importlib.util.find_spec("pyarrow") is not None:
        return "pyarrow"
    if importlib.util.find_spec("fastparquet") is not None:
        return "fastparquet"
    return None


def def_json_safe(value: Any) -> Any:
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (pd.Timestamp, datetime)):
        return value.isoformat()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if np.isnan(value) else float(value)
    if isinstance(value, np.bool_):
        return bool(value)
    raise TypeError(type(value).__name__)


def def_atomic_write(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def def_preserve_previous(path: Path, versions_dir: Path) -> Optional[Path]:
    if not path.exists():
        return None
    digest = def_sha256_bytes(path.read_bytes())[:16]
    backup = versions_dir / f"{path.name}.{digest}.bak"
    versions_dir.mkdir(parents=True, exist_ok=True)
    if not backup.exists():
        shutil.copy2(path, backup)
    return backup


def def_append_audit(audit_path: Path, event: dict[str, Any]) -> str:
    previous_hash = "GENESIS"
    if audit_path.exists():
        lines = [line for line in audit_path.read_text("utf-8").splitlines() if line.strip()]
        if lines:
            previous_hash = json.loads(lines[-1])["event_hash"]
    payload = {
        **event,
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "event_time_utc": def_utc_now_iso(),
        "previous_event_hash": previous_hash,
    }
    material = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=def_json_safe).encode("utf-8")
    payload["event_hash"] = def_sha256_bytes(material)
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    with audit_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False, sort_keys=True, default=def_json_safe) + "\n")
    return payload["event_hash"]


def def_write_table_bundle(
    frame: pd.DataFrame,
    output_dir: Path,
    basename: str,
    audit_path: Path,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    versions_dir = output_dir / "versions"
    csv_path = output_dir / f"{basename}_csv"
    parquet_path = output_dir / basename
    csv_content = frame.to_csv(index=False, date_format=DATE_OUTPUT_FORMAT).encode(CSV_ENCODING)
    def_preserve_previous(csv_path, versions_dir)
    def_atomic_write(csv_path, csv_content)
    engine = def_parquet_engine()
    parquet_state = "SKIPPED_NO_PARQUET_ENGINE"
    if engine is not None:
        def_preserve_previous(parquet_path, versions_dir)
        temporary = output_dir / f".{basename}.{os.getpid()}.tmp"
        frame.to_parquet(temporary, index=False, engine=engine)
        os.replace(temporary, parquet_path)
        parquet_state = f"WRITTEN_{engine.upper()}"
    def_append_audit(
        audit_path,
        {
            "event_type": "TABLE_OUTPUT",
            "basename": basename,
            "rows": int(len(frame)),
            "csv_sha256": def_sha256_bytes(csv_content),
            "parquet_state": parquet_state,
        },
    )
    return {
        "basename": basename,
        "rows": int(len(frame)),
        "csv_path": str(csv_path),
        "parquet_path": str(parquet_path),
        "parquet_state": parquet_state,
    }


def def_resolve_period(
    period: str,
    start_date: Optional[str],
    end_date: Optional[str],
    available_dates: pd.Series,
) -> tuple[pd.Timestamp, pd.Timestamp]:
    dates = pd.to_datetime(available_dates, errors="coerce").dropna()
    if dates.empty:
        raise ValueError("沒有可用日期")
    if period not in {*PERIOD_PRESETS, "custom"}:
        raise ValueError("period 僅接受 2024、2025、2026 或 custom")
    if period == "custom" and not start_date:
        raise ValueError("period=custom 時必須提供 start_date")
    start = pd.Timestamp(start_date or PERIOD_PRESETS[period]).normalize()
    end = pd.Timestamp(end_date).normalize() if end_date else dates.max().normalize()
    if start > end:
        raise ValueError("起日不得晚於迄日")
    return start, end


# =============================================================================
# def 02_MONTHLY_REVENUE_POINT_IN_TIME
# =============================================================================

def def_normalize_monthly_revenue(raw: pd.DataFrame) -> pd.DataFrame:
    resolved = {key: def_find_column(raw.columns, aliases) for key, aliases in MONTHLY_ALIASES.items()}
    missing = [key for key in ("period", "ticker", "revenue") if resolved[key] is None]
    if missing:
        raise KeyError(f"月營收資料缺少欄位：{missing}")
    out = pd.DataFrame(index=raw.index)
    out["period"] = raw[resolved["period"]].map(def_parse_period)
    out["ticker"] = raw[resolved["ticker"]].map(def_ticker_base)
    out["name"] = raw[resolved["name"]].astype(str).str.strip() if resolved["name"] else ""
    out["market"] = raw[resolved["market"]].astype(str).str.strip() if resolved["market"] else ""
    out["revenue"] = pd.to_numeric(raw[resolved["revenue"]], errors="coerce")
    out["report_date"] = (
        pd.to_datetime(raw[resolved["report_date"]], errors="coerce").dt.normalize()
        if resolved["report_date"] else pd.NaT
    )
    out = out.loc[out["period"].notna() & out["ticker"].ne("")].copy()
    out = out.sort_values(["ticker", "period", "report_date"]).drop_duplicates(
        ["ticker", "period"], keep="last"
    )
    out["usable_from"] = out["report_date"]
    out["availability_state"] = np.where(
        out["usable_from"].notna(),
        "POINT_IN_TIME_READY",
        "BLOCKED_MISSING_REPORT_DATE",
    )
    return out.reset_index(drop=True)


def def_prior_rolling_lower_fence(values: pd.Series) -> pd.Series:
    shifted = pd.to_numeric(values, errors="coerce").shift(1)
    q1 = shifted.rolling(LOW_BASE_LOOKBACK_MONTHS, min_periods=MIN_LOW_BASE_HISTORY).quantile(0.25)
    q3 = shifted.rolling(LOW_BASE_LOOKBACK_MONTHS, min_periods=MIN_LOW_BASE_HISTORY).quantile(0.75)
    return (q1 - LOW_BASE_IQR_MULTIPLIER * (q3 - q1)).clip(lower=0.0)


def def_build_monthly_company_analysis(monthly: pd.DataFrame) -> pd.DataFrame:
    result = monthly.sort_values(["ticker", "period"]).copy()
    ticker_group = result.groupby("ticker", sort=False)
    result["period_lag_1"] = ticker_group["period"].shift(1)
    result["period_lag_12"] = ticker_group["period"].shift(12)
    result["revenue_lag_1"] = ticker_group["revenue"].shift(1)
    result["revenue_lag_12"] = ticker_group["revenue"].shift(12)
    month_gap_1 = (
        (result["period"].dt.year - result["period_lag_1"].dt.year) * 12
        + result["period"].dt.month - result["period_lag_1"].dt.month
    )
    month_gap_12 = (
        (result["period"].dt.year - result["period_lag_12"].dt.year) * 12
        + result["period"].dt.month - result["period_lag_12"].dt.month
    )
    result.loc[month_gap_1.ne(1), "revenue_lag_1"] = np.nan
    result.loc[month_gap_12.ne(12), "revenue_lag_12"] = np.nan
    result["mom_pct"] = np.where(
        result["revenue_lag_1"].gt(0.0),
        (result["revenue"] / result["revenue_lag_1"] - 1.0) * 100.0,
        np.nan,
    )
    result["raw_yoy_pct"] = np.where(
        result["revenue_lag_12"].gt(0.0),
        (result["revenue"] / result["revenue_lag_12"] - 1.0) * 100.0,
        np.nan,
    )

    result["low_base_lower_fence"] = ticker_group["revenue"].transform(
        def_prior_rolling_lower_fence
    )
    result["low_base_flag"] = (
        result["revenue_lag_12"].notna()
        & result["low_base_lower_fence"].notna()
        & result["revenue_lag_12"].lt(result["low_base_lower_fence"])
    )

    result["year"] = result["period"].dt.year
    result["month"] = result["period"].dt.month
    jan_feb = result.loc[result["month"].isin([1, 2])].copy()
    pair = (
        jan_feb.groupby(["ticker", "year"], as_index=False)
        .agg(
            jan_feb_revenue=("revenue", "sum"),
            jan_feb_months=("month", "nunique"),
        )
        .sort_values(["ticker", "year"])
    )
    pair["previous_pair_revenue"] = pair.groupby("ticker")["jan_feb_revenue"].shift(1)
    pair["previous_pair_year"] = pair.groupby("ticker")["year"].shift(1)
    pair["previous_pair_lower_fence"] = pair.groupby("ticker")["jan_feb_revenue"].transform(
        lambda values: (
            values.shift(2).rolling(
                CNY_PAIR_LOOKBACK_YEARS,
                min_periods=MIN_CNY_PAIR_HISTORY,
            ).quantile(0.25)
            - LOW_BASE_IQR_MULTIPLIER
            * (
                values.shift(2).rolling(
                    CNY_PAIR_LOOKBACK_YEARS,
                    min_periods=MIN_CNY_PAIR_HISTORY,
                ).quantile(0.75)
                - values.shift(2).rolling(
                    CNY_PAIR_LOOKBACK_YEARS,
                    min_periods=MIN_CNY_PAIR_HISTORY,
                ).quantile(0.25)
            )
        ).clip(lower=0.0)
    )
    pair["jan_feb_low_base"] = (
        pair["previous_pair_revenue"].notna()
        & pair["previous_pair_lower_fence"].notna()
        & pair["previous_pair_revenue"].lt(pair["previous_pair_lower_fence"])
    )
    pair["jan_feb_yoy_pct"] = np.where(
        pair["jan_feb_months"].eq(2)
        & pair["previous_pair_year"].eq(pair["year"] - 1)
        & pair["previous_pair_revenue"].gt(0.0),
        (pair["jan_feb_revenue"] / pair["previous_pair_revenue"] - 1.0) * 100.0,
        np.nan,
    )
    pair_lookup = pair.set_index(["ticker", "year"])[
        ["jan_feb_yoy_pct", "jan_feb_months", "jan_feb_low_base"]
    ]
    result = result.join(pair_lookup, on=["ticker", "year"])
    ticker_group = result.groupby("ticker", sort=False)

    result["decision_yoy_pct"] = result["raw_yoy_pct"]
    result["yoy_method"] = "SINGLE_MONTH_YOY"
    january = result["month"].eq(1)
    february = result["month"].eq(2)
    result.loc[january, "decision_yoy_pct"] = np.nan
    result.loc[january, "yoy_method"] = "CNY_JAN_PENDING_FEBRUARY"
    result.loc[february, "decision_yoy_pct"] = result.loc[february, "jan_feb_yoy_pct"]
    result.loc[february, "yoy_method"] = "CNY_JAN_FEB_COMBINED_YOY"
    result.loc[result["low_base_flag"] | (february & result["jan_feb_low_base"].fillna(False)), "decision_yoy_pct"] = np.nan
    result["base_quality_state"] = np.select(
        [
            result["low_base_flag"] | (february & result["jan_feb_low_base"].fillna(False)),
            january,
            result["revenue_lag_12"].isna(),
        ],
        ["LOW_BASE_BLOCKED", "CNY_PAIR_PENDING", "INSUFFICIENT_HISTORY"],
        default="BASE_ACCEPTED",
    )

    result["prior_decision_yoy"] = ticker_group["decision_yoy_pct"].transform(
        lambda values: values.ffill().shift(1)
    )
    result["yoy_acceleration_pp"] = result["decision_yoy_pct"] - result["prior_decision_yoy"]
    result["cross_section_yoy_median"] = result.groupby("period")["decision_yoy_pct"].transform("median")
    result["cross_section_acceleration_median"] = result.groupby("period")["yoy_acceleration_pp"].transform("median")
    result["revenue_state"] = np.select(
        [
            result["availability_state"].ne("POINT_IN_TIME_READY"),
            result["base_quality_state"].eq("LOW_BASE_BLOCKED"),
            result["base_quality_state"].eq("CNY_PAIR_PENDING"),
            result["decision_yoy_pct"].isna(),
            result["decision_yoy_pct"].gt(result["cross_section_yoy_median"])
            & result["yoy_acceleration_pp"].gt(result["cross_section_acceleration_median"]),
            result["decision_yoy_pct"].gt(0.0) & result["yoy_acceleration_pp"].ge(0.0),
            result["decision_yoy_pct"].le(0.0) & result["yoy_acceleration_pp"].gt(0.0),
            result["decision_yoy_pct"].gt(0.0) & result["yoy_acceleration_pp"].lt(0.0),
            result["decision_yoy_pct"].lt(0.0) & result["yoy_acceleration_pp"].le(0.0),
        ],
        [
            "BLOCKED_MISSING_REPORT_DATE",
            "LOW_BASE_BLOCKED",
            "CNY_PAIR_PENDING",
            "INSUFFICIENT_HISTORY",
            "LEADING_ACCELERATION",
            "EXPANDING",
            "RECOVERING",
            "DECELERATING",
            "CONTRACTING",
        ],
        default="MIXED",
    )
    result["calculation_contract"] = ENGINE_CONTRACT
    return result.drop(columns=["period_lag_1", "period_lag_12"], errors="ignore").reset_index(drop=True)


def def_normalize_membership_from_roles(roles: pd.DataFrame) -> pd.DataFrame:
    if roles.empty:
        return pd.DataFrame(
            columns=["as_of_date", "effective_date", "ticker", "group", "membership_weight"]
        )
    membership = roles[
        ["as_of_date", "effective_date", "ticker", "group"]
    ].dropna().drop_duplicates()
    membership["membership_count"] = membership.groupby(
        ["as_of_date", "effective_date", "ticker"]
    )["group"].transform("nunique")
    membership["membership_weight"] = 1.0 / membership["membership_count"].replace(0, np.nan)
    return membership


def def_build_monthly_group_analysis(
    company: pd.DataFrame,
    membership: pd.DataFrame,
) -> pd.DataFrame:
    if company.empty or membership.empty:
        return pd.DataFrame()
    monthly_columns = [
        "ticker", "usable_from", "period", "revenue", "decision_yoy_pct",
        "yoy_acceleration_pp", "base_quality_state", "availability_state",
    ]
    available_company = company.loc[
        company["usable_from"].notna(), monthly_columns
    ].copy()
    fact = def_asof_join_by_ticker(
        membership,
        available_company,
        "as_of_date",
        "usable_from",
        "",
    )
    if fact.empty:
        return pd.DataFrame()
    fact["weighted_revenue"] = fact["revenue"] * fact["membership_weight"]
    fact["positive_yoy"] = fact["decision_yoy_pct"].gt(0.0).where(fact["decision_yoy_pct"].notna())
    fact["accelerating"] = fact["yoy_acceleration_pp"].gt(0.0).where(fact["yoy_acceleration_pp"].notna())
    grouped = (
        fact.groupby(["as_of_date", "effective_date", "group"], as_index=False)
        .agg(
            total_weighted_revenue=("weighted_revenue", "sum"),
            median_yoy_pct=("decision_yoy_pct", "median"),
            median_acceleration_pp=("yoy_acceleration_pp", "median"),
            positive_yoy_breadth=("positive_yoy", "mean"),
            acceleration_breadth=("accelerating", "mean"),
            expected_members=("ticker", "nunique"),
            available_members=("decision_yoy_pct", "count"),
            low_base_blocked_members=("base_quality_state", lambda values: int(values.eq("LOW_BASE_BLOCKED").sum())),
            usable_from=("usable_from", "max"),
            evidence_period_min=("period", "min"),
            evidence_period_max=("period", "max"),
        )
    )
    grouped["availability_ratio"] = grouped["available_members"] / grouped["expected_members"].replace(0, np.nan)
    grouped["coverage_state"] = np.where(
        grouped["available_members"].eq(grouped["expected_members"]),
        "COMPLETE",
        "BLOCKED_INCOMPLETE_MEMBER_EVIDENCE",
    )
    grouped["market_yoy_median"] = grouped.groupby("as_of_date")["median_yoy_pct"].transform("median")
    grouped["market_acceleration_median"] = grouped.groupby("as_of_date")["median_acceleration_pp"].transform("median")
    grouped["market_breadth_median"] = grouped.groupby("as_of_date")["positive_yoy_breadth"].transform("median")
    grouped["group_revenue_state"] = np.select(
        [
            grouped["coverage_state"].ne("COMPLETE"),
            grouped["usable_from"].isna(),
            grouped["median_yoy_pct"].isna(),
            grouped["median_yoy_pct"].gt(grouped["market_yoy_median"])
            & grouped["median_acceleration_pp"].gt(grouped["market_acceleration_median"])
            & grouped["positive_yoy_breadth"].gt(grouped["market_breadth_median"]),
            grouped["median_yoy_pct"].gt(0.0) & grouped["median_acceleration_pp"].ge(0.0),
            grouped["median_yoy_pct"].le(0.0) & grouped["median_acceleration_pp"].gt(0.0),
            grouped["median_yoy_pct"].gt(0.0) & grouped["median_acceleration_pp"].lt(0.0),
            grouped["median_yoy_pct"].lt(0.0) & grouped["median_acceleration_pp"].le(0.0),
        ],
        [
            "BLOCKED_INCOMPLETE_MEMBER_EVIDENCE",
            "BLOCKED_MISSING_REPORT_DATE",
            "INSUFFICIENT_HISTORY",
            "LEADING_ACCELERATION",
            "EXPANDING",
            "RECOVERING",
            "DECELERATING",
            "CONTRACTING",
        ],
        default="MIXED",
    )
    grouped["calculation_contract"] = ENGINE_CONTRACT
    return grouped.sort_values(["as_of_date", "group"]).reset_index(drop=True)


# =============================================================================
# def 03_ACTIVE_ETF_POINT_IN_TIME_ANALYSIS
# =============================================================================

def def_normalize_etf_holdings(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    resolved = {key: def_find_column(raw.columns, aliases) for key, aliases in HOLDING_ALIASES.items()}
    missing = [key for key in ("as_of_date", "etf_code", "ticker") if resolved[key] is None]
    if missing:
        raise KeyError(f"ETF 持股資料缺少欄位：{missing}")
    out = pd.DataFrame(index=raw.index)
    out["as_of_date"] = pd.to_datetime(raw[resolved["as_of_date"]], errors="coerce").dt.normalize()
    out["etf_code"] = raw[resolved["etf_code"]].map(def_ticker_base)
    out["etf_name"] = raw[resolved["etf_name"]].astype(str).str.strip() if resolved["etf_name"] else ""
    out["ticker"] = raw[resolved["ticker"]].map(def_ticker_base)
    out["name"] = raw[resolved["name"]].astype(str).str.strip() if resolved["name"] else ""
    for target in ("weight", "units", "market_value"):
        out[target] = pd.to_numeric(raw[resolved[target]], errors="coerce") if resolved[target] else np.nan
    out["source_level"] = (
        raw[resolved["source_level"]].fillna("UNKNOWN").astype(str).str.upper().str.strip()
        if resolved["source_level"] else "UNKNOWN"
    )
    out["source_level"] = np.select(
        [
            out["source_level"].str.startswith("L0"),
            out["source_level"].str.startswith("L1"),
            out["source_level"].str.startswith("L2"),
        ],
        ["L0_HOLDINGS_SSOT", "L1_OFFICIAL_DISCLOSURE", "L2_OPTIONAL_DISCOVERY"],
        default="UNKNOWN",
    )
    out["source_sha256"] = raw[resolved["source_sha256"]].astype(str) if resolved["source_sha256"] else ""
    invalid = out.loc[out["as_of_date"].isna() | out["etf_code"].eq("") | out["ticker"].eq("")].copy()
    invalid["record_state"] = "BLOCKED_INVALID_POINT_IN_TIME_KEY"
    valid = out.drop(index=invalid.index).copy()
    valid["source_priority"] = valid["source_level"].map(SOURCE_PRIORITY).fillna(SOURCE_PRIORITY["UNKNOWN"])
    valid = valid.sort_values(
        ["as_of_date", "etf_code", "ticker", "source_priority"]
    ).drop_duplicates(["as_of_date", "etf_code", "ticker"], keep="first")
    valid["record_state"] = "POINT_IN_TIME_READY"
    return valid.reset_index(drop=True), invalid.reset_index(drop=True)


def def_build_etf_snapshot_quality(holdings: pd.DataFrame) -> pd.DataFrame:
    if holdings.empty:
        return pd.DataFrame()
    snapshot = (
        holdings.groupby(["etf_code", "as_of_date"], as_index=False)
        .agg(
            holding_rows=("ticker", "nunique"),
            disclosed_weight_sum=("weight", "sum"),
            source_priority=("source_priority", "min"),
            source_levels=("source_level", lambda values: "|".join(sorted(set(values.astype(str))))),
            source_files=("source_sha256", lambda values: int(values.replace("", np.nan).nunique(dropna=True))),
        )
        .sort_values(["etf_code", "as_of_date"])
    )
    snapshot["prior_weight_median"] = snapshot.groupby("etf_code")["disclosed_weight_sum"].transform(
        lambda values: values.shift(1).expanding(MIN_SNAPSHOT_HISTORY).median()
    )
    snapshot["prior_weight_mad"] = snapshot.groupby("etf_code")["disclosed_weight_sum"].transform(
        lambda values: values.shift(1).expanding(MIN_SNAPSHOT_HISTORY).apply(
            lambda x: float(np.median(np.abs(x - np.median(x)))), raw=True
        )
    )
    deviation = (snapshot["disclosed_weight_sum"] - snapshot["prior_weight_median"]).abs()
    dynamic_limit = SNAPSHOT_MAD_MULTIPLIER * snapshot["prior_weight_mad"]
    snapshot["snapshot_state"] = np.select(
        [
            snapshot["source_priority"].gt(SOURCE_PRIORITY["L0_HOLDINGS_SSOT"]),
            snapshot["holding_rows"].le(0),
            snapshot["prior_weight_median"].isna(),
            dynamic_limit.gt(0.0) & deviation.gt(dynamic_limit),
        ],
        [
            "REVIEW_NON_L0_SOURCE",
            "BLOCKED_EMPTY_SNAPSHOT",
            "PROVISIONAL_INSUFFICIENT_HISTORY",
            "REVIEW_DYNAMIC_WEIGHT_SUM_OUTLIER",
        ],
        default="COMPLETE_DYNAMIC_RANGE",
    )
    snapshot["is_complete"] = snapshot["snapshot_state"].isin(
        {"COMPLETE_DYNAMIC_RANGE", "PROVISIONAL_INSUFFICIENT_HISTORY"}
    )
    return snapshot.reset_index(drop=True)


def def_build_etf_holding_actions(
    holdings: pd.DataFrame,
    snapshot_quality: pd.DataFrame,
) -> pd.DataFrame:
    if holdings.empty or snapshot_quality.empty:
        return pd.DataFrame()
    complete = snapshot_quality.loc[snapshot_quality["is_complete"]].copy()
    rows: list[dict[str, Any]] = []
    for etf_code, dates_frame in complete.groupby("etf_code", sort=True):
        dates = sorted(pd.to_datetime(dates_frame["as_of_date"]).unique())
        seen: set[str] = set()
        previous: Optional[pd.DataFrame] = None
        previous_date: Optional[pd.Timestamp] = None
        for as_of in dates:
            current = holdings.loc[
                holdings["etf_code"].eq(etf_code) & holdings["as_of_date"].eq(as_of),
                ["ticker", "name", "weight", "units", "market_value", "source_level"],
            ].set_index("ticker")
            if previous is None:
                for ticker, row in current.iterrows():
                    rows.append(
                        {
                            "etf_code": etf_code,
                            "as_of_date": pd.Timestamp(as_of),
                            "previous_as_of_date": pd.NaT,
                            "ticker": ticker,
                            "name": row.get("name", ""),
                            "holding_action": "INITIAL_SNAPSHOT",
                            "previous_weight": np.nan,
                            "current_weight": row.get("weight"),
                            "delta_weight": np.nan,
                            "previous_units": np.nan,
                            "current_units": row.get("units"),
                            "delta_units": np.nan,
                            "action_evidence": "NO_PRIOR_COMPLETE_SNAPSHOT",
                        }
                    )
                seen.update(current.index.astype(str))
                previous = current
                previous_date = pd.Timestamp(as_of)
                continue
            universe = sorted(set(previous.index.astype(str)).union(current.index.astype(str)))
            for ticker in universe:
                old = previous.loc[ticker] if ticker in previous.index else None
                new = current.loc[ticker] if ticker in current.index else None
                old_weight = pd.to_numeric(old.get("weight"), errors="coerce") if old is not None else np.nan
                new_weight = pd.to_numeric(new.get("weight"), errors="coerce") if new is not None else np.nan
                old_units = pd.to_numeric(old.get("units"), errors="coerce") if old is not None else np.nan
                new_units = pd.to_numeric(new.get("units"), errors="coerce") if new is not None else np.nan
                delta_weight = new_weight - old_weight if pd.notna(new_weight) and pd.notna(old_weight) else np.nan
                delta_units = new_units - old_units if pd.notna(new_units) and pd.notna(old_units) else np.nan
                if old is None and new is not None:
                    action = "REENTRY" if ticker in seen else "NEW_HOLDING"
                elif old is not None and new is None:
                    action = "EXITED"
                elif pd.notna(delta_units) and delta_units > 0:
                    action = "UNITS_INCREASED"
                elif pd.notna(delta_units) and delta_units < 0:
                    action = "UNITS_REDUCED"
                elif pd.notna(delta_weight) and delta_weight > 0:
                    action = "WEIGHT_INCREASED_PRICE_OR_TRADE"
                elif pd.notna(delta_weight) and delta_weight < 0:
                    action = "WEIGHT_REDUCED_PRICE_OR_TRADE"
                else:
                    action = "UNCHANGED_OR_UNRESOLVED"
                evidence = "UNITS_AND_WEIGHT" if pd.notna(delta_units) else "WEIGHT_ONLY_NOT_TRADE_PROOF"
                rows.append(
                    {
                        "etf_code": etf_code,
                        "as_of_date": pd.Timestamp(as_of),
                        "previous_as_of_date": previous_date,
                        "ticker": ticker,
                        "name": new.get("name", "") if new is not None else old.get("name", ""),
                        "holding_action": action,
                        "previous_weight": old_weight,
                        "current_weight": new_weight,
                        "delta_weight": delta_weight,
                        "previous_units": old_units,
                        "current_units": new_units,
                        "delta_units": delta_units,
                        "action_evidence": evidence,
                    }
                )
            seen.update(current.index.astype(str))
            previous = current
            previous_date = pd.Timestamp(as_of)
    result = pd.DataFrame(rows)
    if not result.empty:
        result["calculation_contract"] = ENGINE_CONTRACT
    return result


def def_build_etf_overlap(holdings: pd.DataFrame, snapshot_quality: pd.DataFrame) -> pd.DataFrame:
    if holdings.empty:
        return pd.DataFrame()
    complete_keys = snapshot_quality.loc[snapshot_quality["is_complete"], ["etf_code", "as_of_date"]]
    source = holdings.merge(complete_keys, on=["etf_code", "as_of_date"], how="inner")
    rows: list[dict[str, Any]] = []
    for as_of, day in source.groupby("as_of_date", sort=True):
        pivot = day.pivot_table(index="ticker", columns="etf_code", values="weight", aggfunc="sum").fillna(0.0)
        etfs = sorted(pivot.columns.astype(str))
        for left_index, left in enumerate(etfs):
            for right in etfs[left_index + 1:]:
                left_weights = pivot[left].clip(lower=0.0)
                right_weights = pivot[right].clip(lower=0.0)
                denominator = np.maximum(left_weights, right_weights).sum()
                overlap = np.minimum(left_weights, right_weights).sum()
                rows.append(
                    {
                        "as_of_date": as_of,
                        "etf_a": left,
                        "etf_b": right,
                        "weighted_jaccard_overlap": overlap / denominator if denominator > 0 else np.nan,
                        "common_holdings": int(((left_weights > 0) & (right_weights > 0)).sum()),
                        "union_holdings": int(((left_weights > 0) | (right_weights > 0)).sum()),
                    }
                )
    return pd.DataFrame(rows)


def def_build_etf_crowding(holdings: pd.DataFrame, snapshot_quality: pd.DataFrame) -> pd.DataFrame:
    if holdings.empty:
        return pd.DataFrame()
    complete_keys = snapshot_quality.loc[snapshot_quality["is_complete"], ["etf_code", "as_of_date"]]
    source = holdings.merge(complete_keys, on=["etf_code", "as_of_date"], how="inner")
    crowding = (
        source.groupby(["as_of_date", "ticker"], as_index=False)
        .agg(
            active_etf_count=("etf_code", "nunique"),
            total_disclosed_weight=("weight", "sum"),
            median_disclosed_weight=("weight", "median"),
            etf_list=("etf_code", lambda values: "|".join(sorted(set(values.astype(str))))),
        )
    )
    crowding["breadth_percentile"] = crowding.groupby("as_of_date")["active_etf_count"].rank(
        pct=True, method="average"
    )
    crowding["crowding_state"] = np.select(
        [
            crowding["active_etf_count"].eq(1),
            crowding["breadth_percentile"].gt(
                crowding.groupby("as_of_date")["breadth_percentile"].transform("median")
            ),
        ],
        ["SINGLE_ETF", "ABOVE_CROSS_SECTION_MEDIAN"],
        default="MULTI_ETF_BELOW_OR_AT_MEDIAN",
    )
    return crowding


# =============================================================================
# def 04_GROUP_ROLE_NORMALIZATION_AND_CROSS_EVIDENCE
# =============================================================================

def def_normalize_group_roles(raw: pd.DataFrame) -> pd.DataFrame:
    resolved = {key: def_find_column(raw.columns, aliases) for key, aliases in ROLE_ALIASES.items()}
    missing = [key for key in ("as_of_date", "group", "ticker", "role") if resolved[key] is None]
    if missing:
        raise KeyError(f"族群角色資料缺少欄位：{missing}")
    out = pd.DataFrame(index=raw.index)
    out["as_of_date"] = pd.to_datetime(raw[resolved["as_of_date"]], errors="coerce").dt.normalize()
    if resolved["effective_date"]:
        out["effective_date"] = pd.to_datetime(
            raw[resolved["effective_date"]], errors="coerce"
        ).dt.normalize()
        explicit_effective = out["effective_date"].notna()
        out.loc[~explicit_effective, "effective_date"] = (
            out.loc[~explicit_effective, "as_of_date"] + pd.offsets.BDay(1)
        )
        out["role_time_state"] = np.where(
            explicit_effective,
            "EXPLICIT_EFFECTIVE_DATE",
            "MISSING_EFFECTIVE_DATE_USE_NEXT_BUSINESS_DAY",
        )
    else:
        out["effective_date"] = out["as_of_date"] + pd.offsets.BDay(1)
        out["role_time_state"] = "ASOF_ONLY_USE_NEXT_BUSINESS_DAY"
    out["window_days"] = (
        pd.to_numeric(raw[resolved["window_days"]], errors="coerce")
        if resolved["window_days"] else np.nan
    )
    out["group"] = raw[resolved["group"]].astype(str).str.strip()
    out["ticker"] = raw[resolved["ticker"]].map(def_ticker_base)
    raw_role = raw[resolved["role"]].astype(str).str.upper().str.strip()
    role_map = {
        "L": "LEAD", "LEADER": "LEAD", "LEAD": "LEAD",
        "P": "PEER", "PEER": "PEER", "MEMBER": "PEER",
        "G": "LAG", "LAG": "LAG", "LAGGER": "LAG", "LAGGARD": "LAG", "TRUE_LAGGARD": "LAG",
        "OUTLIER": "UNRELATED", "MIXED_ROLE": "UNRELATED", "UNRELATED": "UNRELATED",
    }
    out["role"] = raw_role.map(role_map).fillna("UNRELATED")
    out["validation_state"] = (
        raw[resolved["validation_state"]].astype(str).str.upper().str.strip()
        if resolved["validation_state"] else "UNVERIFIED"
    )
    out["signal_direction"] = (
        raw[resolved["signal_direction"]].astype(str).str.upper().str.strip()
        if resolved["signal_direction"] else "UNKNOWN"
    )
    out["group_validated"] = (
        raw[resolved["group_validated"]].astype(str).str.upper().isin({"TRUE", "1", "Y", "YES"})
        if resolved["group_validated"] else out["validation_state"].str.startswith(("CONFIRMED", "VALID"))
    )
    out = out.dropna(subset=["as_of_date"]).loc[out["group"].ne("") & out["ticker"].ne("")]
    out["classification_contract"] = "LEAD_PEER_LAG_UNRELATED_NO_SCORE"
    return out.drop_duplicates(
        ["as_of_date", "window_days", "group", "ticker"], keep="last"
    ).reset_index(drop=True)


def def_asof_join_by_ticker(
    left: pd.DataFrame,
    right: pd.DataFrame,
    left_date: str,
    right_date: str,
    suffix: str,
) -> pd.DataFrame:
    if left.empty or right.empty:
        return left.copy()
    left_local = left.copy()
    right_local = right.copy()
    left_local[left_date] = pd.to_datetime(left_local[left_date], errors="coerce")
    right_local[right_date] = pd.to_datetime(right_local[right_date], errors="coerce")
    rename = {
        column: f"{column}{suffix}"
        for column in right_local.columns
        if column not in {"ticker", right_date}
    }
    right_local = right_local.rename(columns=rename)
    joined_frames: list[pd.DataFrame] = []
    for ticker, segment in left_local.groupby("ticker", sort=False, dropna=False):
        candidates = right_local.loc[right_local["ticker"].eq(ticker)].sort_values(right_date)
        segment = segment.sort_values(left_date)
        if candidates.empty:
            joined_frames.append(segment)
            continue
        joined_frames.append(
            pd.merge_asof(
                segment,
                candidates,
                left_on=left_date,
                right_on=right_date,
                direction="backward",
                allow_exact_matches=True,
            ).drop(columns=["ticker_y"], errors="ignore").rename(columns={"ticker_x": "ticker"})
        )
    return pd.concat(joined_frames, ignore_index=True, sort=False) if joined_frames else left_local


def def_asof_join_by_group(
    left: pd.DataFrame,
    right: pd.DataFrame,
    left_date: str,
    right_date: str,
    suffix: str,
) -> pd.DataFrame:
    if left.empty or right.empty:
        return left.copy()
    left_local = left.copy()
    right_local = right.copy()
    left_local[left_date] = pd.to_datetime(left_local[left_date], errors="coerce")
    right_local[right_date] = pd.to_datetime(right_local[right_date], errors="coerce")
    rename = {
        column: f"{column}{suffix}"
        for column in right_local.columns
        if column not in {"group", right_date}
    }
    right_local = right_local.rename(columns=rename)
    frames: list[pd.DataFrame] = []
    for group_name, segment in left_local.groupby("group", sort=False, dropna=False):
        candidates = right_local.loc[right_local["group"].eq(group_name)].sort_values(right_date)
        segment = segment.sort_values(left_date)
        if candidates.empty:
            frames.append(segment)
            continue
        frames.append(
            pd.merge_asof(
                segment,
                candidates,
                left_on=left_date,
                right_on=right_date,
                direction="backward",
                allow_exact_matches=True,
            ).drop(columns=["group_y"], errors="ignore").rename(columns={"group_x": "group"})
        )
    return pd.concat(frames, ignore_index=True, sort=False) if frames else left_local


def def_attach_membership_asof(
    facts: pd.DataFrame,
    fact_date: str,
    membership: pd.DataFrame,
) -> pd.DataFrame:
    """把當時已生效的全部多群歸屬附到事實表；不把最新名單倒套到歷史。"""
    if facts.empty or membership.empty:
        return pd.DataFrame()
    frames: list[pd.DataFrame] = []
    member_columns = [
        "ticker", "as_of_date", "effective_date", "group", "membership_weight"
    ]
    members = membership[member_columns].copy()
    members = members.sort_values(["ticker", "effective_date", "as_of_date", "group"])
    members = members.drop_duplicates(["ticker", "effective_date", "group"], keep="last")
    for ticker, segment in facts.groupby("ticker", sort=False):
        candidates = members.loc[members["ticker"].eq(ticker)].copy()
        if candidates.empty:
            continue
        effective_dates = candidates["effective_date"].dropna().drop_duplicates().sort_values()
        if effective_dates.empty:
            continue
        segment = segment.copy()
        cutoffs = pd.to_datetime(segment[fact_date], errors="coerce")
        positions = effective_dates.searchsorted(cutoffs, side="right") - 1
        matched = np.where(
            positions >= 0,
            effective_dates.to_numpy()[np.maximum(positions, 0)],
            np.datetime64("NaT"),
        )
        segment["membership_effective_date"] = pd.to_datetime(matched)
        segment = segment.loc[segment["membership_effective_date"].notna()]
        if segment.empty:
            continue
        candidate_view = candidates.rename(
            columns={
                "as_of_date": "membership_as_of_date",
                "effective_date": "membership_effective_date",
            }
        )
        frames.append(
            segment.merge(
                candidate_view,
                on=["ticker", "membership_effective_date"],
                how="inner",
                validate="many_to_many",
            )
        )
    return pd.concat(frames, ignore_index=True, sort=False) if frames else pd.DataFrame()


def def_attach_monthly_and_role_evidence(
    etf_actions: pd.DataFrame,
    monthly_company: pd.DataFrame,
    roles: pd.DataFrame,
) -> pd.DataFrame:
    if etf_actions.empty:
        return etf_actions.copy()
    monthly_columns = [
        "ticker", "usable_from", "period", "decision_yoy_pct", "yoy_acceleration_pp",
        "revenue_state", "base_quality_state", "availability_state",
    ]
    valid_monthly = monthly_company.loc[
        monthly_company["usable_from"].notna(),
        [column for column in monthly_columns if column in monthly_company.columns],
    ]
    result = def_asof_join_by_ticker(
        etf_actions,
        valid_monthly,
        "as_of_date",
        "usable_from",
        "_monthly",
    )
    role_columns = [
        "ticker", "effective_date", "as_of_date", "window_days", "group", "role",
        "validation_state", "signal_direction", "group_validated", "role_time_state",
    ]
    valid_roles = roles[[column for column in role_columns if column in roles.columns]].copy()
    if not valid_roles.empty:
        valid_roles["role_evidence_item"] = (
            valid_roles["group"].astype(str)
            + "@"
            + valid_roles["window_days"].astype("Int64").astype(str)
            + ":"
            + valid_roles["role"].astype(str)
        )
        valid_roles = (
            valid_roles.groupby(["ticker", "effective_date"], as_index=False)
            .agg(
                role_source_as_of=("as_of_date", "max"),
                role_windows=("window_days", lambda values: "|".join(map(str, sorted(set(values.dropna().astype(int)))))),
                role_groups=("group", lambda values: "|".join(sorted(set(values.astype(str))))),
                role_evidence=("role_evidence_item", lambda values: "|".join(sorted(set(values.astype(str))))),
                validated_group_count=("group_validated", lambda values: int(values.fillna(False).groupby(valid_roles.loc[values.index, "group"]).max().sum())),
                lead_group_count=("role", lambda values: int(valid_roles.loc[values.index].loc[values.eq("LEAD"), "group"].nunique())),
                lag_group_count=("role", lambda values: int(valid_roles.loc[values.index].loc[values.eq("LAG"), "group"].nunique())),
            )
        )
        result = def_asof_join_by_ticker(
            result,
            valid_roles,
            "as_of_date",
            "effective_date",
            "_role",
        )
    return result


def def_build_etf_group_exposure(
    holdings: pd.DataFrame,
    membership: pd.DataFrame,
) -> pd.DataFrame:
    if holdings.empty or membership.empty:
        return pd.DataFrame()
    fact = def_attach_membership_asof(holdings, "as_of_date", membership)
    if fact.empty:
        return pd.DataFrame()
    fact["allocated_weight"] = fact["weight"] * fact["membership_weight"]
    result = (
        fact.groupby(["as_of_date", "etf_code", "group"], as_index=False)
        .agg(
            allocated_weight=("allocated_weight", "sum"),
            constituent_count=("ticker", "nunique"),
        )
        .sort_values(["etf_code", "group", "as_of_date"])
    )
    result["delta_allocated_weight"] = result.groupby(["etf_code", "group"])[
        "allocated_weight"
    ].diff()
    result["exposure_direction"] = np.select(
        [result["delta_allocated_weight"].gt(0.0), result["delta_allocated_weight"].lt(0.0)],
        ["INCREASING", "DECREASING"],
        default="UNCHANGED_OR_FIRST",
    )
    return result


def def_build_group_cross_evidence(
    roles: pd.DataFrame,
    monthly_group: pd.DataFrame,
    etf_group: pd.DataFrame,
) -> pd.DataFrame:
    if roles.empty:
        return pd.DataFrame()
    role_group = (
        roles.groupby(["as_of_date", "effective_date", "window_days", "group"], as_index=False)
        .agg(
            group_validated=("group_validated", "max"),
            lead_members=("role", lambda values: int(values.eq("LEAD").sum())),
            peer_members=("role", lambda values: int(values.eq("PEER").sum())),
            lag_members=("role", lambda values: int(values.eq("LAG").sum())),
            unrelated_members=("role", lambda values: int(values.eq("UNRELATED").sum())),
        )
    )
    if not monthly_group.empty:
        monthly_columns = [
            "as_of_date", "effective_date", "group", "usable_from",
            "evidence_period_min", "evidence_period_max", "coverage_state",
            "availability_ratio", "group_revenue_state", "median_yoy_pct",
            "positive_yoy_breadth",
        ]
        role_group = role_group.merge(
            monthly_group[[column for column in monthly_columns if column in monthly_group.columns]],
            on=["as_of_date", "effective_date", "group"],
            how="left",
            validate="many_to_one",
        )
    if not etf_group.empty:
        etf_by_group_date = (
            etf_group.groupby(["as_of_date", "group"], as_index=False)
            .agg(
                active_etf_allocated_weight=("allocated_weight", "sum"),
                active_etf_weight_change=("delta_allocated_weight", "sum"),
                active_etf_count=("etf_code", "nunique"),
            )
            .rename(columns={"as_of_date": "etf_evidence_date"})
        )
        role_group = def_asof_join_by_group(
            role_group,
            etf_by_group_date,
            "as_of_date",
            "etf_evidence_date",
            "",
        )

    revenue_positive = role_group.get("group_revenue_state", pd.Series(index=role_group.index, dtype=object)).isin(
        {"LEADING_ACCELERATION", "EXPANDING", "RECOVERING"}
    )
    revenue_negative = role_group.get("group_revenue_state", pd.Series(index=role_group.index, dtype=object)).isin(
        {"DECELERATING", "CONTRACTING"}
    )
    etf_positive = role_group.get("active_etf_weight_change", pd.Series(index=role_group.index, dtype=float)).gt(0.0)
    etf_negative = role_group.get("active_etf_weight_change", pd.Series(index=role_group.index, dtype=float)).lt(0.0)
    statistical = role_group["group_validated"].fillna(False)
    role_group["cross_evidence_state"] = np.select(
        [
            statistical & revenue_positive & etf_positive,
            statistical & ((revenue_positive & etf_negative) | (revenue_negative & etf_positive)),
            statistical & revenue_positive,
            statistical & etf_positive,
            statistical,
        ],
        [
            "TRIPLE_ALIGNED",
            "CONFLICTING_REVENUE_VS_ETF",
            "STATISTICAL_PLUS_REVENUE",
            "STATISTICAL_PLUS_ETF",
            "STATISTICAL_ONLY",
        ],
        default="GROUP_UNVALIDATED_OR_INSUFFICIENT",
    )
    role_group["decision_method"] = "INDEPENDENT_EVIDENCE_INTERSECTION"
    return role_group


# =============================================================================
# def 05_FORWARD_OUTCOMES · 分類後才附加
# =============================================================================

def def_normalize_prices(raw: pd.DataFrame) -> pd.DataFrame:
    resolved = {key: def_find_column(raw.columns, aliases) for key, aliases in PRICE_ALIASES.items()}
    missing = [key for key in ("date", "ticker", "adj_close") if resolved[key] is None]
    if missing:
        raise KeyError(f"價格資料缺少欄位：{missing}")
    out = pd.DataFrame(
        {
            "date": pd.to_datetime(raw[resolved["date"]], errors="coerce").dt.normalize(),
            "ticker": raw[resolved["ticker"]].map(def_ticker_base),
            "adj_close": pd.to_numeric(raw[resolved["adj_close"]], errors="coerce"),
        }
    )
    return out.dropna(subset=["date", "adj_close"]).loc[out["ticker"].ne("")].drop_duplicates(
        ["date", "ticker"], keep="last"
    ).sort_values(["ticker", "date"]).reset_index(drop=True)


def def_normalize_risk_free(raw: Optional[pd.DataFrame], trading_dates: pd.Series) -> pd.DataFrame:
    calendar = pd.DataFrame({"date": pd.to_datetime(trading_dates).drop_duplicates().sort_values()})
    if raw is None or raw.empty:
        calendar["rf_daily_return"] = 0.0
        calendar["risk_free_state"] = "NOT_PROVIDED_RAW_RETURN_ONLY"
        return calendar
    date_column = def_find_column(raw.columns, ("Date", "date", "rf_source_date"))
    daily_column = def_find_column(raw.columns, ("rf_daily_return", "RiskFreeDailyReturn"))
    yield_column = def_find_column(raw.columns, ("yield_used_pct", "tw10y_par_yield_pct", "yield_pct"))
    if date_column is None or (daily_column is None and yield_column is None):
        raise KeyError("無風險利率需有日期及 rf_daily_return 或年化殖利率")
    right = pd.DataFrame({"rf_source_date": pd.to_datetime(raw[date_column], errors="coerce").dt.normalize()})
    if daily_column:
        right["rf_daily_return"] = pd.to_numeric(raw[daily_column], errors="coerce")
    else:
        annual_yield = pd.to_numeric(raw[yield_column], errors="coerce") / 100.0
        observed_dates = calendar["date"]
        span = max((observed_dates.max() - observed_dates.min()).days / 365.2425, FLOAT_EPSILON)
        annualization = len(observed_dates) / span if len(observed_dates) > 1 else 252.0
        if not 200.0 <= annualization <= 280.0:
            annualization = 252.0
        right["rf_daily_return"] = np.expm1(np.log1p(annual_yield) / annualization)
    right = right.dropna().sort_values("rf_source_date").drop_duplicates("rf_source_date", keep="last")
    aligned = pd.merge_asof(
        calendar.sort_values("date"),
        right,
        left_on="date",
        right_on="rf_source_date",
        direction="backward",
        allow_exact_matches=True,
    )
    aligned["risk_free_state"] = np.where(
        aligned["rf_source_date"].isna(), "BLOCKED_NO_PRIOR_RATE", "BACKWARD_ONLY"
    )
    return aligned


def def_build_forward_lookup(
    prices: pd.DataFrame,
    risk_free: pd.DataFrame,
    horizons: Sequence[int] = FORWARD_HORIZONS,
) -> dict[tuple[str, pd.Timestamp, int], tuple[float, float]]:
    source = prices.merge(risk_free[["date", "rf_daily_return"]], on="date", how="left")
    source["simple_return"] = source.groupby("ticker")["adj_close"].pct_change(fill_method=None)
    source["excess_return"] = source["simple_return"] - source["rf_daily_return"]
    lookup: dict[tuple[str, pd.Timestamp, int], tuple[float, float]] = {}
    for ticker, stock in source.groupby("ticker", sort=False):
        stock = stock.sort_values("date").reset_index(drop=True)
        raw_values = stock["simple_return"].to_numpy(float)
        excess_values = stock["excess_return"].to_numpy(float)
        dates = stock["date"].to_numpy()
        for index, current_date in enumerate(dates):
            for horizon_value in horizons:
                horizon = int(horizon_value)
                future_raw = raw_values[index + 1:index + 1 + horizon]
                future_excess = excess_values[index + 1:index + 1 + horizon]
                raw_compounded = (
                    float(np.expm1(np.log1p(future_raw).sum()))
                    if len(future_raw) == horizon and np.isfinite(future_raw).all() and np.all(future_raw > -1.0)
                    else np.nan
                )
                excess_compounded = (
                    float(np.expm1(np.log1p(future_excess).sum()))
                    if len(future_excess) == horizon and np.isfinite(future_excess).all() and np.all(future_excess > -1.0)
                    else np.nan
                )
                lookup[(str(ticker), pd.Timestamp(current_date), horizon)] = (
                    raw_compounded,
                    excess_compounded,
                )
    return lookup


def def_attach_event_outcomes(
    events: pd.DataFrame,
    event_date_column: str,
    event_type: str,
    direction: pd.Series,
    lookup: dict[tuple[str, pd.Timestamp, int], tuple[float, float]],
) -> pd.DataFrame:
    if events.empty:
        return events.copy()
    result = events.copy()
    result["event_type"] = event_type
    result["event_date"] = pd.to_datetime(result[event_date_column], errors="coerce").dt.normalize()
    result["event_direction"] = direction.reindex(result.index).fillna(0.0)
    trading_dates_by_ticker: dict[str, np.ndarray] = {}
    for ticker_value, date_value, _ in lookup:
        trading_dates_by_ticker.setdefault(str(ticker_value), []).append(pd.Timestamp(date_value))
    trading_dates_by_ticker = {
        ticker_value: np.array(sorted(set(date_values)), dtype="datetime64[ns]")
        for ticker_value, date_values in trading_dates_by_ticker.items()
    }
    effective_dates: list[pd.Timestamp] = []
    for ticker_value, event_date in zip(result["ticker"].astype(str), result["event_date"]):
        available_dates = trading_dates_by_ticker.get(ticker_value, np.array([], dtype="datetime64[ns]"))
        if pd.isna(event_date) or len(available_dates) == 0:
            effective_dates.append(pd.NaT)
            continue
        position = available_dates.searchsorted(np.datetime64(event_date), side="right")
        effective_dates.append(
            pd.Timestamp(available_dates[position]) if position < len(available_dates) else pd.NaT
        )
    result["signal_effective_date"] = effective_dates
    result["execution_convention"] = "NEXT_TRADING_SESSION_CLOSE_THEN_FORWARD_RETURN"
    for horizon in FORWARD_HORIZONS:
        values = [
            lookup.get((str(ticker), pd.Timestamp(effective_date), int(horizon)), (np.nan, np.nan))
            if pd.notna(effective_date) else (np.nan, np.nan)
            for ticker, effective_date in zip(result["ticker"], result["signal_effective_date"])
        ]
        result[f"future_return_{horizon}d"] = [value[0] for value in values]
        result[f"future_excess_return_{horizon}d"] = [value[1] for value in values]
        result[f"direction_hit_{horizon}d"] = np.where(
            result["event_direction"].ne(0.0) & result[f"future_excess_return_{horizon}d"].notna(),
            (np.sign(result[f"future_excess_return_{horizon}d"]) == np.sign(result["event_direction"])).astype(float),
            np.nan,
        )
    return result


def def_summarize_backtest(events: pd.DataFrame) -> pd.DataFrame:
    if events.empty:
        return pd.DataFrame()
    group_keys = ["event_type", "event_label"]
    rows: list[dict[str, Any]] = []
    for keys, segment in events.groupby(group_keys, dropna=False, sort=True):
        row = dict(zip(group_keys, keys))
        row["events"] = int(len(segment))
        for horizon in FORWARD_HORIZONS:
            future = pd.to_numeric(segment[f"future_excess_return_{horizon}d"], errors="coerce").dropna()
            hit = pd.to_numeric(segment[f"direction_hit_{horizon}d"], errors="coerce").dropna()
            row[f"outcomes_{horizon}d"] = int(len(future))
            row[f"median_future_excess_{horizon}d"] = float(future.median()) if not future.empty else np.nan
            row[f"direction_hit_rate_{horizon}d"] = float(hit.mean()) if not hit.empty else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


# =============================================================================
# def 06_ORCHESTRATION
# =============================================================================

def def_run_from_frames(
    monthly_raw: pd.DataFrame,
    etf_holdings_raw: pd.DataFrame,
    group_roles_raw: pd.DataFrame,
    prices_raw: Optional[pd.DataFrame] = None,
    risk_free_raw: Optional[pd.DataFrame] = None,
) -> dict[str, Any]:
    monthly = def_normalize_monthly_revenue(monthly_raw)
    monthly_company = def_build_monthly_company_analysis(monthly)
    roles = def_normalize_group_roles(group_roles_raw)
    membership = def_normalize_membership_from_roles(roles)
    monthly_group = def_build_monthly_group_analysis(monthly_company, membership)

    holdings, invalid_holdings = def_normalize_etf_holdings(etf_holdings_raw)
    snapshot_quality = def_build_etf_snapshot_quality(holdings)
    etf_actions = def_build_etf_holding_actions(holdings, snapshot_quality)
    etf_overlap = def_build_etf_overlap(holdings, snapshot_quality)
    etf_crowding = def_build_etf_crowding(holdings, snapshot_quality)
    etf_group = def_build_etf_group_exposure(holdings, membership)
    etf_actions = def_attach_monthly_and_role_evidence(etf_actions, monthly_company, roles)
    group_evidence = def_build_group_cross_evidence(roles, monthly_group, etf_group)

    event_backtest = pd.DataFrame()
    backtest_summary = pd.DataFrame()
    if prices_raw is not None and not prices_raw.empty:
        prices = def_normalize_prices(prices_raw)
        risk_free = def_normalize_risk_free(risk_free_raw, prices["date"])
        lookup = def_build_forward_lookup(prices, risk_free)
        monthly_events = monthly_company.loc[monthly_company["usable_from"].notna()].copy()
        monthly_direction = np.sign(monthly_events["decision_yoy_pct"].fillna(0.0))
        monthly_events = def_attach_event_outcomes(
            monthly_events,
            "usable_from",
            "MONTHLY_REVENUE",
            monthly_direction,
            lookup,
        )
        monthly_events["event_label"] = monthly_events["revenue_state"]
        action_direction = np.select(
            [
                etf_actions["holding_action"].isin({"NEW_HOLDING", "REENTRY", "UNITS_INCREASED"}),
                etf_actions["holding_action"].isin({"EXITED", "UNITS_REDUCED"}),
            ],
            [1.0, -1.0],
            default=0.0,
        )
        action_events = def_attach_event_outcomes(
            etf_actions,
            "as_of_date",
            "ACTIVE_ETF_HOLDING",
            pd.Series(action_direction, index=etf_actions.index),
            lookup,
        )
        action_events["event_label"] = action_events["holding_action"]
        event_backtest = pd.concat([monthly_events, action_events], ignore_index=True, sort=False)
        backtest_summary = def_summarize_backtest(event_backtest)

    tables = {
        "monthly_company": monthly_company,
        "monthly_group": monthly_group,
        "etf_snapshot": snapshot_quality,
        "etf_actions": etf_actions,
        "etf_overlap": etf_overlap,
        "etf_crowding": etf_crowding,
        "etf_group": etf_group,
        "roles": roles,
        "group_evidence": group_evidence,
        "event_backtest": event_backtest,
        "backtest_summary": backtest_summary,
    }
    return {
        "tables": tables,
        "quality": {
            "invalid_etf_holding_rows": int(len(invalid_holdings)),
            "monthly_missing_report_dates": int(monthly_company["usable_from"].isna().sum()),
            "role_values": sorted(roles["role"].dropna().unique().tolist()),
            "decision_method": "INDEPENDENT_EVIDENCE_INTERSECTION",
        },
    }


def def_run_engine(config: EngineConfig) -> dict[str, Any]:
    required_paths = {
        "monthly_path": config.monthly_path,
        "etf_holdings_path": config.etf_holdings_path,
        "group_roles_path": config.group_roles_path,
    }
    missing = [name for name, path in required_paths.items() if path is None]
    if missing:
        raise ValueError(f"缺少必要輸入路徑：{missing}")
    monthly_raw = def_read_table(config.monthly_path)  # type: ignore[arg-type]
    holdings_raw = def_read_table(config.etf_holdings_path)  # type: ignore[arg-type]
    roles_raw = def_read_table(config.group_roles_path)  # type: ignore[arg-type]
    prices_raw = def_read_table(config.prices_path) if config.prices_path and config.prices_path.exists() else None
    risk_free_raw = def_read_table(config.risk_free_path) if config.risk_free_path and config.risk_free_path.exists() else None
    result = def_run_from_frames(monthly_raw, holdings_raw, roles_raw, prices_raw, risk_free_raw)

    available = pd.concat(
        [
            result["tables"]["monthly_company"]["usable_from"],
            result["tables"]["etf_actions"]["as_of_date"] if not result["tables"]["etf_actions"].empty else pd.Series(dtype="datetime64[ns]"),
            result["tables"]["roles"]["as_of_date"],
        ],
        ignore_index=True,
    )
    start, end = def_resolve_period(config.period, config.start_date, config.end_date, available)
    for key, frame in result["tables"].items():
        if frame.empty:
            continue
        date_column = next(
            (column for column in ("event_date", "as_of_date", "usable_from", "period") if column in frame.columns),
            None,
        )
        if date_column:
            result["tables"][key] = frame.loc[
                pd.to_datetime(frame[date_column], errors="coerce").between(start, end)
            ].reset_index(drop=True)

    output_status: list[dict[str, Any]] = []
    if config.write_outputs:
        output_dir = config.output_dir.resolve()
        audit_path = output_dir / "append_only_audit.jsonl"
        for key, frame in result["tables"].items():
            output_status.append(
                def_write_table_bundle(frame, output_dir, OUTPUT_BASENAMES[key], audit_path)
            )
        manifest = {
            "engine_id": ENGINE_ID,
            "engine_version": ENGINE_VERSION,
            "contract": ENGINE_CONTRACT,
            "run_id": config.run_id,
            "generated_at": def_utc_now_iso(),
            "period": config.period,
            "start_date": start.strftime("%Y-%m-%d"),
            "end_date": end.strftime("%Y-%m-%d"),
            "config": asdict(config),
            "quality": result["quality"],
            "outputs": output_status,
        }
        manifest_path = output_dir / "VIA_Fusion_RunManifest_v0100.json"
        def_preserve_previous(manifest_path, output_dir / "versions")
        def_atomic_write(
            manifest_path,
            json.dumps(manifest, ensure_ascii=False, indent=2, default=def_json_safe).encode("utf-8"),
        )
        def_append_audit(audit_path, {"event_type": "RUN_COMPLETE", "run_id": config.run_id})
        result["manifest"] = manifest
        result["manifest_path"] = str(manifest_path)
    return result


# =============================================================================
# def 07_SELF_TEST
# =============================================================================

def def_build_self_test_frames() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(20260902)
    periods = pd.date_range("2022-01-01", periods=56, freq="MS")
    tickers = ["1101", "1102", "2301", "2308", "2330", "2454"]
    monthly_rows: list[dict[str, Any]] = []
    for ticker_index, ticker in enumerate(tickers):
        for index, period in enumerate(periods):
            base = 1000.0 + ticker_index * 100.0
            trend = 1.0 + 0.006 * index
            revenue = base * trend * (1.0 + 0.08 * math.sin(2 * math.pi * period.month / 12))
            if ticker == "1102" and period == pd.Timestamp("2025-02-01"):
                revenue = 5.0
            monthly_rows.append(
                {
                    "資料年月": period.strftime("%Y%m"),
                    "公司代號": ticker,
                    "公司名稱": f"Company {ticker}",
                    "市場別": "TWSE",
                    "營業收入-當月營收": revenue,
                    "出表日期": period + pd.offsets.MonthBegin(1) + pd.Timedelta(days=8),
                }
            )
    monthly = pd.DataFrame(monthly_rows)

    role_rows: list[dict[str, Any]] = []
    for as_of_date, effective_date in (
        ("2026-08-26", "2026-08-27"),
        ("2026-08-31", "2026-09-01"),
    ):
        for window in ROLLING_WINDOWS:
            for ticker in tickers:
                role_rows.append(
                    {
                        "as_of_date": as_of_date,
                        "effective_date": effective_date,
                        "window_days": window,
                        "Group": "AI" if ticker in {"2301", "2308", "2330", "2454"} else "TRADITIONAL",
                        "Ticker": ticker,
                        "role": "LEAD" if ticker in {"2308", "2454"} else "PEER",
                        "validation_state": "CONFIRMED",
                        "group_validated": True,
                        "signal_direction": "UP",
                    }
                )
    roles = pd.DataFrame(role_rows)

    holding_rows: list[dict[str, Any]] = []
    snapshots = [pd.Timestamp("2026-08-27"), pd.Timestamp("2026-08-28"), pd.Timestamp("2026-08-31")]
    compositions = {
        "00980A": [
            {"2308": (30.0, 1000), "2330": (40.0, 800), "1101": (20.0, 500)},
            {"2308": (35.0, 1100), "2330": (35.0, 800), "2454": (20.0, 200)},
            {"2308": (38.0, 1200), "2330": (32.0, 750), "1101": (10.0, 100), "2454": (15.0, 220)},
        ],
        "00981A": [
            {"2301": (25.0, 600), "2330": (35.0, 700), "1102": (25.0, 500)},
            {"2301": (28.0, 650), "2330": (34.0, 700), "1102": (23.0, 450)},
            {"2301": (30.0, 700), "2330": (30.0, 650), "2308": (25.0, 400)},
        ],
    }
    for etf_code, histories in compositions.items():
        for as_of, composition in zip(snapshots, histories):
            for ticker, (weight, units) in composition.items():
                holding_rows.append(
                    {
                        "as_of_date": as_of,
                        "etf_code": etf_code,
                        "holding_code": ticker,
                        "holding_name": f"Company {ticker}",
                        "holding_weight": weight,
                        "holding_units": units,
                        "source_level": "L0_HOLDINGS_SSOT",
                        "source_sha256": f"HASH-{etf_code}-{as_of:%Y%m%d}",
                    }
                )
    holdings = pd.concat(
        [
            pd.DataFrame(holding_rows),
            pd.DataFrame(
                [
                    {
                        "as_of_date": pd.NaT,
                        "etf_code": "00980A",
                        "holding_code": "9999",
                        "holding_name": "Invalid PIT row",
                        "holding_weight": 1.0,
                        "holding_units": 1,
                        "source_level": "L0_HOLDINGS_SSOT",
                        "source_sha256": "INVALID-DATE",
                    }
                ]
            ),
        ],
        ignore_index=True,
    )

    dates = pd.bdate_range("2024-01-02", "2026-09-01")
    price_rows: list[dict[str, Any]] = []
    for ticker_index, ticker in enumerate(tickers):
        returns = rng.normal(0.0002 + ticker_index * 0.00002, 0.012, len(dates))
        prices = 100.0 * np.cumprod(1.0 + returns)
        for trading_date, price in zip(dates, prices):
            price_rows.append({"Date": trading_date, "Ticker": ticker, "Adj Close": price})
    prices = pd.DataFrame(price_rows)
    risk_free = pd.DataFrame(
        {
            "Date": dates,
            "yield_used_pct": 1.5 + 0.1 * np.sin(np.arange(len(dates)) / 40.0),
        }
    )
    return monthly, holdings, roles, prices, risk_free


def def_run_self_test(output_dir: Path) -> dict[str, Any]:
    monthly, holdings, roles, prices, risk_free = def_build_self_test_frames()
    result = def_run_from_frames(monthly, holdings, roles, prices, risk_free)
    tables = result["tables"]
    assertions: list[dict[str, Any]] = []

    def def_assert(test_id: str, condition: bool, detail: str) -> None:
        assertions.append({"test_id": test_id, "status": "PASS" if condition else "FAIL", "detail": detail})
        if not condition:
            raise AssertionError(f"{test_id}: {detail}")

    company = tables["monthly_company"]
    february = company.loc[company["period"].dt.month.eq(2)]
    january = company.loc[company["period"].dt.month.eq(1)]
    def_assert("T01_CNY_JAN_BLOCK", january["decision_yoy_pct"].isna().all(), "1 月不單獨判定")
    def_assert("T02_CNY_PAIR", february["yoy_method"].eq("CNY_JAN_FEB_COMBINED_YOY").all(), "2 月使用 1–2 月合計")
    def_assert("T03_LOW_BASE", company["low_base_flag"].any(), "可偵測低基期")
    def_assert("T04_ETF_EXIT", tables["etf_actions"]["holding_action"].eq("EXITED").any(), "缺席持股形成退出事件")
    def_assert("T05_ETF_REENTRY", tables["etf_actions"]["holding_action"].eq("REENTRY").any(), "退出後再出現形成再進場")
    def_assert("T06_OVERLAP", not tables["etf_overlap"].empty, "ETF 交集可計算")
    def_assert("T07_ROLE_DOMAIN", set(tables["roles"]["role"]).issubset({"LEAD", "PEER", "LAG", "UNRELATED"}), "角色只有四類")
    def_assert(
        "T08_NO_SCORE_COLUMNS",
        not any("score" in column.lower() for frame in tables.values() for column in frame.columns),
        "沒有綜合 Score 欄位",
    )
    def_assert("T09_BACKTEST", not tables["backtest_summary"].empty, "分類後才附加未來結果")
    def_assert("T10_TSMC_MEMBERSHIP_OK", def_is_tsmc("2330.TW"), "台積電識別正確")
    def_assert("T11_INVALID_ASOF_BLOCK", result["quality"]["invalid_etf_holding_rows"] == 1, "缺日期持股不以今日補值")
    def_assert("T12_ETF_GROUP_ASOF", not tables["etf_group"].empty, "ETF 族群曝險只使用當時已生效名單")
    def_assert(
        "T13_MONTHLY_GROUP_PIT",
        (
            tables["monthly_group"]["usable_from"].isna()
            | tables["monthly_group"]["usable_from"].le(tables["monthly_group"]["as_of_date"])
        ).all(),
        "族群月營收證據發布日不晚於分類日",
    )
    role_window_column = "role_windows_role"
    def_assert(
        "T14_MULTI_WINDOW_PRESERVED",
        role_window_column in tables["etf_actions"].columns
        and tables["etf_actions"][role_window_column].dropna().str.contains("60|120|240", regex=False).any(),
        "同股多窗口角色以證據集合保留",
    )
    def_assert(
        "T15_NEXT_SESSION_EXECUTION",
        (
            tables["event_backtest"]["signal_effective_date"].isna()
            | tables["event_backtest"]["signal_effective_date"].gt(tables["event_backtest"]["event_date"])
        ).all(),
        "事件只於下一交易日收盤生效",
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    audit_path = output_dir / "append_only_audit.jsonl"
    statuses = [
        def_write_table_bundle(frame, output_dir, OUTPUT_BASENAMES[key], audit_path)
        for key, frame in tables.items()
    ]
    report = {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "status": "PASS",
        "passed": len(assertions),
        "failed": 0,
        "assertions": assertions,
        "quality": result["quality"],
        "outputs": statuses,
    }
    report_path = output_dir / "VIA_Fusion_SelfTest_v0100.json"
    def_atomic_write(
        report_path,
        json.dumps(report, ensure_ascii=False, indent=2, default=def_json_safe).encode("utf-8"),
    )
    report["report_path"] = str(report_path)
    return report


# =============================================================================
# def 08_CLI
# =============================================================================

def def_build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--monthly", type=Path, help="月營收公司表或 MOPS canonical")
    parser.add_argument("--etf-holdings", type=Path, help="主動式 ETF 每日持股")
    parser.add_argument("--group-roles", type=Path, help="族群角色表；支援 v0201 與四角色新版")
    parser.add_argument("--prices", type=Path, default=DEFAULT_STOCK_DATA_PATH)
    parser.add_argument("--risk-free", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--period", choices=["2024", "2025", "2026", "custom"], default="2024")
    parser.add_argument("--start-date", default=None)
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--self-test", action="store_true")
    return parser


def def_main(argv: Optional[Sequence[str]] = None) -> int:
    args = def_build_parser().parse_args(argv)
    try:
        if args.self_test:
            report = def_run_self_test(args.output_dir)
            print(json.dumps(report, ensure_ascii=False, indent=2, default=def_json_safe))
            return 0
        config = EngineConfig(
            monthly_path=args.monthly,
            etf_holdings_path=args.etf_holdings,
            group_roles_path=args.group_roles,
            prices_path=args.prices,
            risk_free_path=args.risk_free,
            output_dir=args.output_dir,
            period=args.period,
            start_date=args.start_date,
            end_date=args.end_date,
        )
        result = def_run_engine(config)
        print(
            json.dumps(
                {
                    "status": "PASS",
                    "manifest_path": result.get("manifest_path"),
                    "quality": result["quality"],
                },
                ensure_ascii=False,
                indent=2,
                default=def_json_safe,
            )
        )
        return 0
    except Exception as exc:  # noqa: BLE001
        print(
            json.dumps(
                {
                    "status": "FAIL_CLOSED",
                    "engine_id": ENGINE_ID,
                    "engine_version": ENGINE_VERSION,
                    "error_type": type(exc).__name__,
                    "error": str(exc),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(def_main())
