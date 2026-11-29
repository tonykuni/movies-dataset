from __future__ import annotations

# =============================================================================
# 0. PARAMETERS · ALL PARAMETERS AT TOP
# =============================================================================

import argparse
import hashlib
import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

ENGINE_NAME = "VDF_TW_AllStock_GroupAggregationEngine"
ENGINE_VERSION = "v032"
ENGINE_BUILD_DATE = "2026-08-29"
ENGINE_CONTRACT = "VDF.TW.ALL_STOCK.PRIMARY.GROUP_AGGREGATION/3.2"

DEFAULT_VIA_ROOT = Path(os.environ.get("VIA_ROOT", r"C:\Users\tonyk\Downloads\movies-dataset\VeritasIntelligenceAnalytics"))
DEFAULT_DB_DIR = DEFAULT_VIA_ROOT / "dict" / "VDF" / "DATABASE"
DEFAULT_SSOT_DIR = DEFAULT_VIA_ROOT / "dict" / "VDF" / "_ssot"
DEFAULT_BACKUP_DIR = DEFAULT_VIA_ROOT / "dict" / "VDF" / "_backup" / ENGINE_NAME
DEFAULT_OUTPUT_DIR = DEFAULT_DB_DIR

DEFAULT_COMPANY_MONTHLY_CANDIDATES = (
    DEFAULT_DB_DIR / "VDF_TW_MonthlyRevenue_Company.parquet",
    DEFAULT_DB_DIR / "VDF_TW_MonthlyRevenue_Company.csv",
)
DEFAULT_COMPANY_GROUP_CANDIDATES = (
    DEFAULT_DB_DIR / "VDF_TW_MonthlyRevenue_CompanyGroupPhase.parquet",
    DEFAULT_DB_DIR / "VDF_TW_MonthlyRevenue_CompanyGroupPhase.csv",
)
DEFAULT_PRICE_CANDIDATES = (
    DEFAULT_DB_DIR / "VDF_TW_PriceDaily.parquet",
    DEFAULT_DB_DIR / "VDF_TW_PriceDaily.csv",
    DEFAULT_DB_DIR / "VDF_TW_Equity_Daily.parquet",
    DEFAULT_DB_DIR / "VDF_TW_Equity_Daily.csv",
)
DEFAULT_CHIP_CANDIDATES = (
    DEFAULT_DB_DIR / "VDF_TW_ChipDaily.parquet",
    DEFAULT_DB_DIR / "VDF_TW_ChipDaily.csv",
)

DEFAULT_LEADER_PERCENTILE = 0.75
DEFAULT_PEER_PERCENTILE = 0.40
DEFAULT_LAGGER_PERCENTILE = 0.25
DEFAULT_REVENUE_WEIGHT = 0.45
DEFAULT_PRICE_WEIGHT = 0.30
DEFAULT_CHIP_WEIGHT = 0.25
DEFAULT_MIN_GROUP_MEMBERS = 2
DEFAULT_MIN_HISTORY_MONTHS = 6
DEFAULT_MAX_GROUPS = 100
DEFAULT_OUTPUT_ENCODING = "utf-8-sig"
DEFAULT_BACKUP_BEFORE_WRITE = True
DEFAULT_WRITE_PARQUET = True
DEFAULT_WRITE_DUCKDB = True
DEFAULT_EXCLUDE_UNCLASSIFIED_FROM_GROUP_AGG = True
DEFAULT_COVERAGE_TOLERANCE = 0

OUTPUT_BASENAMES = {
    "stock_scorecard": "VDF_TW_AllStockAnalysis_Scorecard",
    "stock_latest": "VDF_TW_AllStockAnalysis_Latest",
    "group_monthly": "VDF_TW_AllStockAnalysis_GroupAggregation",
    "group_scorecard": "VDF_TW_AllStockAnalysis_GroupScorecard",
    "stock_group_bridge": "VDF_TW_AllStockAnalysis_StockGroupBridge",
    "quality": "VDF_TW_AllStockAnalysis_QualityReport_v032.json",
    "manifest": "VDF_TW_AllStockAnalysis_RunManifest_v032.json",
    "duckdb": "VDF_TW_AllStockAnalysis_v032.duckdb",
}

PHASE_ORDER = {
    "LEADING_ACCELERATION": 6,
    "EXPANDING": 5,
    "RECOVERING": 4,
    "MIXED": 3,
    "DECELERATING": 2,
    "CONTRACTING": 1,
    "INSUFFICIENT_HISTORY": 0,
}


# =============================================================================
# 1. CONFIG
# =============================================================================

@dataclass
class def_AllStockConfig:
    leader_percentile: float = DEFAULT_LEADER_PERCENTILE
    peer_percentile: float = DEFAULT_PEER_PERCENTILE
    lagger_percentile: float = DEFAULT_LAGGER_PERCENTILE
    revenue_weight: float = DEFAULT_REVENUE_WEIGHT
    price_weight: float = DEFAULT_PRICE_WEIGHT
    chip_weight: float = DEFAULT_CHIP_WEIGHT
    min_group_members: int = DEFAULT_MIN_GROUP_MEMBERS
    min_history_months: int = DEFAULT_MIN_HISTORY_MONTHS
    exclude_unclassified_from_group_agg: bool = DEFAULT_EXCLUDE_UNCLASSIFIED_FROM_GROUP_AGG


# =============================================================================
# 2. UTILITIES
# =============================================================================

def def_utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def def_json_default(value: Any) -> Any:
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, Path):
        return str(value)
    if pd.isna(value):
        return None
    raise TypeError(f"Unsupported JSON type: {type(value)!r}")


def def_sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def def_first_existing_path(paths: Iterable[Path]) -> Optional[Path]:
    for p in paths:
        p = Path(p)
        if p.exists():
            return p
    return None


def def_read_table(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    if path.suffix.lower() == ".csv":
        for enc in ("utf-8-sig", "utf-8", "cp950", "big5"):
            try:
                return pd.read_csv(path, encoding=enc)
            except UnicodeDecodeError:
                continue
        return pd.read_csv(path)
    raise ValueError(f"Unsupported table: {path}")


def def_pick_column(df: pd.DataFrame, aliases: Sequence[str], required: bool = False) -> Optional[str]:
    norm = {str(c).strip().lower().replace("_", "").replace(" ", ""): c for c in df.columns}
    for alias in aliases:
        key = alias.strip().lower().replace("_", "").replace(" ", "")
        if key in norm:
            return norm[key]
    if required:
        raise KeyError(f"Required column not found: {aliases}")
    return None


def def_normalize_ticker(series: pd.Series) -> pd.Series:
    return (
        series.astype(str).str.strip().str.upper()
        .str.replace(r"\.(TW|TWO)$", "", regex=True)
        .str.replace(r"\.0$", "", regex=True)
    )


def def_pct_rank(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").rank(pct=True, method="average")


def def_safe_weighted_score(row: pd.Series, config: def_AllStockConfig) -> float:
    items = [(row.get("revenue_factor"), config.revenue_weight)]
    if pd.notna(row.get("price_factor")):
        items.append((row.get("price_factor"), config.price_weight))
    if pd.notna(row.get("chip_factor")):
        items.append((row.get("chip_factor"), config.chip_weight))
    valid = [(float(v), float(w)) for v, w in items if pd.notna(v) and w > 0]
    if not valid:
        return np.nan
    denom = sum(w for _, w in valid)
    return sum(v * w for v, w in valid) / denom


# =============================================================================
# 3. NORMALIZE ALL-STOCK MONTHLY REVENUE · PRIMARY UNIVERSE
# =============================================================================

def def_normalize_company_monthly(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        raise ValueError("Company monthly input is empty; all-stock analysis cannot run.")
    period = def_pick_column(df, ["period", "yyyymm", "年月", "month"], True)
    ticker = def_pick_column(df, ["ticker", "stock_id", "公司代號", "證券代號"], True)
    name = def_pick_column(df, ["name", "company_name", "公司名稱", "公司簡稱"])
    market = def_pick_column(df, ["market", "exchange", "市場"])
    industry = def_pick_column(df, ["industry", "industry_mops", "產業別"])
    sector = def_pick_column(df, ["sector", "大產業"])
    revenue = def_pick_column(df, ["revenue", "monthly_revenue", "當月營收", "月營收"], True)
    yoy = def_pick_column(df, ["yoy_pct", "yoy_calculated_pct", "yoy_reported_pct", "年增率"])
    mom = def_pick_column(df, ["mom_pct", "mom_calculated_pct", "mom_reported_pct", "月增率"])
    accel = def_pick_column(df, ["yoy_acceleration_1m_pp", "yoy_acceleration_pp", "加速度"])
    high12 = def_pick_column(df, ["new_high_12m", "newHighFlag", "12月新高"])
    z12 = def_pick_column(df, ["revenue_zscore_12m", "revenue_zscore", "營收zscore"])
    phase = def_pick_column(df, ["company_phase", "phase", "公司階段"])
    phase_score = def_pick_column(df, ["company_phase_score", "phase_score", "公司階段分數"])

    out = pd.DataFrame({
        "period": df[period],
        "ticker": df[ticker],
        "name": df[name] if name else "",
        "market": df[market] if market else "UNKNOWN",
        "industry": df[industry] if industry else "UNCLASSIFIED_INDUSTRY",
        "sector": df[sector] if sector else "UNCLASSIFIED_SECTOR",
        "revenue": pd.to_numeric(df[revenue], errors="coerce"),
        "yoy_pct": pd.to_numeric(df[yoy], errors="coerce") if yoy else np.nan,
        "mom_pct": pd.to_numeric(df[mom], errors="coerce") if mom else np.nan,
        "yoy_acceleration_pp": pd.to_numeric(df[accel], errors="coerce") if accel else np.nan,
        "new_high_12m": df[high12].fillna(False).astype(bool) if high12 else False,
        "revenue_zscore_12m": pd.to_numeric(df[z12], errors="coerce") if z12 else np.nan,
        "company_phase": df[phase].astype(str) if phase else "INSUFFICIENT_HISTORY",
        "company_phase_score": pd.to_numeric(df[phase_score], errors="coerce") if phase_score else np.nan,
    })
    if str(df[period].dtype).startswith("int") or str(df[period].dtype).startswith("float"):
        pstr = pd.to_numeric(df[period], errors="coerce").round().astype("Int64").astype(str)
        out["period"] = pd.to_datetime(pstr.str.slice(0, 6) + "01", format="%Y%m%d", errors="coerce")
    else:
        raw = df[period].astype(str).str.strip()
        yyyymm_mask = raw.str.fullmatch(r"\d{6}")
        parsed = pd.to_datetime(raw, errors="coerce")
        parsed.loc[yyyymm_mask] = pd.to_datetime(raw.loc[yyyymm_mask] + "01", format="%Y%m%d", errors="coerce")
        out["period"] = parsed.dt.to_period("M").dt.to_timestamp()
    out["ticker"] = def_normalize_ticker(out["ticker"])
    out["name"] = out["name"].fillna("").astype(str).str.strip()
    out["market"] = out["market"].fillna("UNKNOWN").astype(str).str.strip()
    out["industry"] = out["industry"].fillna("UNCLASSIFIED_INDUSTRY").astype(str).str.strip()
    out["sector"] = out["sector"].fillna("UNCLASSIFIED_SECTOR").astype(str).str.strip()
    out = out.dropna(subset=["period", "revenue"]).loc[out["ticker"].ne("")].copy()
    out = out.sort_values(["ticker", "period"]).drop_duplicates(["ticker", "period"], keep="last")
    return out.reset_index(drop=True)


# =============================================================================
# 4. OPTIONAL PRICE / CHIP STOCK FEATURES
# =============================================================================

def def_normalize_price_daily(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    date = def_pick_column(df, ["date", "Date", "日期"], True)
    ticker = def_pick_column(df, ["ticker", "Ticker", "stock_id", "證券代號"], True)
    price = def_pick_column(df, ["adj_close", "Adj Close", "Adj_Close", "close", "Close", "收盤價"], True)
    volume = def_pick_column(df, ["volume", "Volume", "成交量"])
    turnover = def_pick_column(df, ["turnover", "turnover_value", "成交值", "amount"])
    out = pd.DataFrame({
        "date": pd.to_datetime(df[date], errors="coerce"),
        "ticker": def_normalize_ticker(df[ticker]),
        "adj_close": pd.to_numeric(df[price], errors="coerce"),
        "volume": pd.to_numeric(df[volume], errors="coerce") if volume else np.nan,
        "turnover": pd.to_numeric(df[turnover], errors="coerce") if turnover else np.nan,
    })
    return out.dropna(subset=["date", "ticker", "adj_close"]).sort_values(["ticker", "date"]).reset_index(drop=True)


def def_build_stock_price_monthly(price_daily: pd.DataFrame) -> pd.DataFrame:
    if price_daily.empty:
        return pd.DataFrame()
    p = price_daily.copy()
    p["period"] = p["date"].dt.to_period("M").dt.to_timestamp()
    out = p.groupby(["ticker", "period"], as_index=False).agg(
        month_close=("adj_close", "last"),
        avg_volume=("volume", "mean"),
        turnover=("turnover", "sum"),
    )
    out["price_return_1m"] = out.groupby("ticker")["month_close"].pct_change(fill_method=None)
    out["turnover_change_1m"] = out.groupby("ticker")["turnover"].pct_change(fill_method=None)
    return out


def def_normalize_chip_daily(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    date = def_pick_column(df, ["date", "Date", "日期"], True)
    ticker = def_pick_column(df, ["ticker", "Ticker", "stock_id", "證券代號"], True)
    aliases = {
        "foreign_net": ["foreign_net", "foreign_net_buy", "外資買賣超"],
        "trust_net": ["trust_net", "investment_trust_net", "投信買賣超"],
        "dealer_net": ["dealer_net", "自營商買賣超"],
        "margin_net": ["margin_balance_change", "margin_net", "融資增減"],
        "short_net": ["short_balance_change", "short_net", "融券增減"],
    }
    out = pd.DataFrame({"date": pd.to_datetime(df[date], errors="coerce"), "ticker": def_normalize_ticker(df[ticker])})
    for dst, cand in aliases.items():
        src = def_pick_column(df, cand)
        out[dst] = pd.to_numeric(df[src], errors="coerce") if src else 0.0
    out["institutional_net"] = out[["foreign_net", "trust_net", "dealer_net"]].sum(axis=1, min_count=1)
    return out.dropna(subset=["date", "ticker"]).reset_index(drop=True)


def def_build_stock_chip_monthly(chip_daily: pd.DataFrame) -> pd.DataFrame:
    if chip_daily.empty:
        return pd.DataFrame()
    c = chip_daily.copy()
    c["period"] = c["date"].dt.to_period("M").dt.to_timestamp()
    return c.groupby(["ticker", "period"], as_index=False).agg(
        institutional_net=("institutional_net", "sum"),
        foreign_net=("foreign_net", "sum"),
        trust_net=("trust_net", "sum"),
        dealer_net=("dealer_net", "sum"),
        margin_net=("margin_net", "sum"),
        short_net=("short_net", "sum"),
    )


# =============================================================================
# 5. ALL-STOCK SCORECARD · NEVER DEPENDS ON GROUP MEMBERSHIP
# =============================================================================

def def_build_all_stock_scorecard(
    company_monthly: pd.DataFrame,
    price_monthly: pd.DataFrame,
    chip_monthly: pd.DataFrame,
    config: def_AllStockConfig,
) -> pd.DataFrame:
    s = company_monthly.copy()

    revenue_pieces: List[Tuple[str, float]] = [
        ("yoy_pct", 0.35),
        ("mom_pct", 0.10),
        ("yoy_acceleration_pp", 0.20),
        ("revenue_zscore_12m", 0.15),
        ("company_phase_score", 0.15),
    ]
    numer = pd.Series(0.0, index=s.index)
    denom = pd.Series(0.0, index=s.index)
    for col, w in revenue_pieces:
        valid = s[col].notna()
        ranks = s.groupby("period")[col].transform(def_pct_rank)
        numer += ranks.fillna(0) * w
        denom += valid.astype(float) * w
    high_rank = s["new_high_12m"].astype(float)
    numer += high_rank * 0.05
    denom += 0.05
    s["revenue_factor"] = (numer / denom.replace(0, np.nan)).fillna(0.5).clip(0, 1)

    if not price_monthly.empty:
        s = s.merge(price_monthly, on=["ticker", "period"], how="left")
        ret_rank = s.groupby("period")["price_return_1m"].transform(def_pct_rank)
        turn_rank = s.groupby("period")["turnover_change_1m"].transform(def_pct_rank)
        s["price_factor"] = (0.75 * ret_rank + 0.25 * turn_rank).where(s["price_return_1m"].notna())
    else:
        s["price_factor"] = np.nan

    if not chip_monthly.empty:
        s = s.merge(chip_monthly, on=["ticker", "period"], how="left")
        inst_rank = s.groupby("period")["institutional_net"].transform(def_pct_rank)
        margin_rank = s.groupby("period")["margin_net"].transform(def_pct_rank)
        # Institutional flow positive is preferred; rapidly rising margin is not automatically positive.
        s["chip_factor"] = (0.85 * inst_rank + 0.15 * (1.0 - margin_rank)).where(s["institutional_net"].notna())
    else:
        s["chip_factor"] = np.nan

    has_price = s["price_factor"].notna()
    has_chip = s["chip_factor"].notna()
    s["analysis_mode"] = np.select(
        [has_price & has_chip, has_price, has_chip],
        ["REVENUE_PRICE_CHIP", "REVENUE_PRICE", "REVENUE_CHIP"],
        default="REVENUE_ONLY",
    )
    s["composite_score"] = s.apply(lambda row: def_safe_weighted_score(row, config), axis=1)
    s["market_percentile"] = s.groupby("period")["composite_score"].transform(def_pct_rank)
    s["market_rank"] = s.groupby("period")["composite_score"].rank(ascending=False, method="min")
    s["industry_percentile"] = s.groupby(["period", "industry"])["composite_score"].transform(def_pct_rank)
    s["industry_rank"] = s.groupby(["period", "industry"])["composite_score"].rank(ascending=False, method="min")
    s["stock_role"] = np.select(
        [s["market_percentile"] >= config.leader_percentile,
         s["market_percentile"] <= config.lagger_percentile,
         s["market_percentile"] >= config.peer_percentile],
        ["LEADER", "LAGGER", "PEER"],
        default="WEAK_PEER",
    )
    s["phase_score"] = s["company_phase"].map(PHASE_ORDER).fillna(s["company_phase_score"]).fillna(0)
    s["rank_change_1m"] = s.sort_values(["ticker", "period"]).groupby("ticker")["market_rank"].diff(-1) * -1
    s["is_all_stock_primary"] = True
    s["calculation_contract"] = ENGINE_CONTRACT
    s["calculation_version"] = ENGINE_VERSION
    return s.sort_values(["period", "market_rank", "ticker"]).reset_index(drop=True)


# =============================================================================
# 6. GROUP MEMBERSHIP BRIDGE · SECONDARY AGGREGATION ONLY
# =============================================================================

def def_normalize_company_group(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["ticker", "name", "group", "group_weight"])
    ticker = def_pick_column(df, ["ticker", "stock_id", "公司代號", "證券代號"], True)
    group = def_pick_column(df, ["group", "group_name", "族群", "族群名稱"], True)
    name = def_pick_column(df, ["name", "company_name", "公司名稱", "公司簡稱"])
    weight = def_pick_column(df, ["group_weight", "weight", "族群權重"])
    out = pd.DataFrame({
        "ticker": def_normalize_ticker(df[ticker]),
        "name": df[name].astype(str) if name else "",
        "group": df[group].fillna("").astype(str).str.strip(),
        "group_weight": pd.to_numeric(df[weight], errors="coerce") if weight else np.nan,
    })
    out = out.loc[out["ticker"].ne("") & out["group"].ne("")].drop_duplicates(["ticker", "group"], keep="last")
    counts = out.groupby("ticker")["group"].transform("count").replace(0, np.nan)
    missing = out["group_weight"].isna() | (out["group_weight"] <= 0)
    out.loc[missing, "group_weight"] = 1.0 / counts.loc[missing]
    sums = out.groupby("ticker")["group_weight"].transform("sum").replace(0, np.nan)
    out["group_weight"] = (out["group_weight"] / sums).fillna(0.0)
    return out.reset_index(drop=True)


def def_attach_group_labels(stock_scorecard: pd.DataFrame, membership: pd.DataFrame) -> Tuple[pd.DataFrame, pd.DataFrame]:
    s = stock_scorecard.copy()
    if membership.empty:
        s["group_count"] = 0
        s["primary_group"] = "UNCLASSIFIED"
        s["is_group_classified"] = False
        return s, pd.DataFrame(columns=["ticker", "group", "group_weight"])
    meta = membership.sort_values(["ticker", "group_weight"], ascending=[True, False]).copy()
    primary = meta.groupby("ticker", as_index=False).first()[["ticker", "group"]].rename(columns={"group": "primary_group"})
    counts = meta.groupby("ticker", as_index=False)["group"].nunique().rename(columns={"group": "group_count"})
    s = s.merge(primary, on="ticker", how="left").merge(counts, on="ticker", how="left")
    s["group_count"] = s["group_count"].fillna(0).astype(int)
    s["primary_group"] = s["primary_group"].fillna("UNCLASSIFIED")
    s["is_group_classified"] = s["group_count"] > 0
    return s, meta


def def_build_group_aggregation(stock_scorecard: pd.DataFrame, membership: pd.DataFrame, config: def_AllStockConfig) -> pd.DataFrame:
    if membership.empty:
        return pd.DataFrame()
    bridge = stock_scorecard.merge(membership[["ticker", "group", "group_weight"]], on="ticker", how="inner")
    bridge["weighted_revenue"] = bridge["revenue"].fillna(0) * bridge["group_weight"]
    bridge["weighted_score_num"] = bridge["composite_score"].fillna(0.5) * bridge["weighted_revenue"]
    bridge["positive_yoy"] = bridge["yoy_pct"] > 0
    bridge["new_high"] = bridge["new_high_12m"].fillna(False).astype(bool)

    def def_agg_group(frame: pd.DataFrame) -> pd.Series:
        revenue = float(frame["weighted_revenue"].sum())
        score = float(frame["weighted_score_num"].sum() / revenue) if revenue > 0 else float(frame["composite_score"].mean())
        contrib = frame.groupby("ticker")["weighted_revenue"].sum()
        shares = contrib / contrib.sum() if contrib.sum() > 0 else pd.Series(dtype=float)
        return pd.Series({
            "group_revenue": revenue,
            "member_count": int(frame["ticker"].nunique()),
            "positive_yoy_breadth": float(frame.groupby("ticker")["positive_yoy"].max().mean()),
            "new_high_breadth": float(frame.groupby("ticker")["new_high"].max().mean()),
            "revenue_concentration_hhi": float((shares ** 2).sum()) if len(shares) else np.nan,
            "group_composite_score": score,
            "leader_breadth": float((frame.groupby("ticker")["stock_role"].first() == "LEADER").mean()),
            "lagger_breadth": float((frame.groupby("ticker")["stock_role"].first() == "LAGGER").mean()),
        })

    grouped = bridge.groupby(["period", "group"], as_index=False).apply(def_agg_group, include_groups=False)
    if isinstance(grouped.index, pd.MultiIndex):
        grouped = grouped.reset_index()
    grouped = grouped.reset_index(drop=True)
    grouped = grouped.sort_values(["group", "period"])
    grouped["group_mom_pct"] = grouped.groupby("group")["group_revenue"].pct_change(fill_method=None) * 100
    grouped["group_yoy_pct"] = grouped.groupby("group")["group_revenue"].pct_change(12, fill_method=None) * 100
    grouped["yoy_acceleration_pp"] = grouped.groupby("group")["group_yoy_pct"].diff()
    grouped["group_percentile"] = grouped.groupby("period")["group_composite_score"].transform(def_pct_rank)
    grouped["group_rank"] = grouped.groupby("period")["group_composite_score"].rank(ascending=False, method="min")
    grouped["group_role"] = np.select(
        [grouped["group_percentile"] >= config.leader_percentile,
         grouped["group_percentile"] <= config.lagger_percentile,
         grouped["group_percentile"] >= config.peer_percentile],
        ["LEADER", "LAGGER", "PEER"],
        default="WEAK_PEER",
    )
    grouped["is_actionable"] = grouped["member_count"] >= config.min_group_members
    grouped["aggregation_contract"] = "SECONDARY_GROUP_AGGREGATION_FROM_ALL_STOCK_PRIMARY"
    return grouped.sort_values(["period", "group_rank", "group"]).reset_index(drop=True)


# =============================================================================
# 7. QUALITY GATES · ZERO STOCK LOSS
# =============================================================================

def def_validate_all_stock_coverage(company: pd.DataFrame, stock: pd.DataFrame, group_agg: pd.DataFrame, membership: pd.DataFrame) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    def def_add(name: str, ok: bool, severity: str, message: str) -> None:
        checks.append({"name": name, "status": "PASS" if ok else severity, "message": message})

    input_tickers = set(company["ticker"].dropna().astype(str).unique())
    output_tickers = set(stock["ticker"].dropna().astype(str).unique())
    lost = sorted(input_tickers - output_tickers)
    extra = sorted(output_tickers - input_tickers)
    input_keys = set(zip(company["ticker"].astype(str), company["period"].astype(str)))
    output_keys = set(zip(stock["ticker"].astype(str), stock["period"].astype(str)))
    lost_keys = input_keys - output_keys

    def_add("company_input_nonempty", not company.empty, "FAIL", f"rows={len(company)}")
    def_add("all_stock_scorecard_nonempty", not stock.empty, "FAIL", f"rows={len(stock)}")
    def_add("zero_ticker_loss", len(lost) == 0, "FAIL", f"input={len(input_tickers)} output={len(output_tickers)} lost={lost[:20]}")
    def_add("zero_ticker_period_loss", len(lost_keys) == 0, "FAIL", f"input_keys={len(input_keys)} output_keys={len(output_keys)} lost_keys={len(lost_keys)}")
    def_add("no_extra_ticker", len(extra) == 0, "FAIL", f"extra={extra[:20]}")
    def_add("ticker_period_unique", not stock.duplicated(["ticker", "period"]).any(), "FAIL", "ticker+period unique")
    def_add("score_range", stock["composite_score"].dropna().between(0, 1).all(), "FAIL", "composite_score within 0..1")
    def_add("all_stock_primary_flag", stock["is_all_stock_primary"].fillna(False).all(), "FAIL", "every row must be primary all-stock analysis")
    def_add("analysis_mode_labeled", stock["analysis_mode"].notna().all(), "FAIL", "missing optional data must downgrade mode, not remove stock")
    def_add("group_is_secondary", group_agg.empty or (group_agg["aggregation_contract"] == "SECONDARY_GROUP_AGGREGATION_FROM_ALL_STOCK_PRIMARY").all(), "FAIL", "group aggregation must remain secondary")
    classified = int(stock.groupby("ticker")["is_group_classified"].max().sum()) if "is_group_classified" in stock else 0
    def_add("group_mapping_optional", True, "WARN", f"classified_tickers={classified}/{len(input_tickers)}; unclassified stocks remain in stock scorecard")

    counts = pd.Series([x["status"] for x in checks]).value_counts().to_dict()
    overall = "FAIL" if counts.get("FAIL", 0) else "WARN" if counts.get("WARN", 0) else "PASS"
    return {
        "engine": ENGINE_NAME,
        "version": ENGINE_VERSION,
        "generated_at": def_utc_now_iso(),
        "overall": overall,
        "input_distinct_tickers": len(input_tickers),
        "output_distinct_tickers": len(output_tickers),
        "lost_tickers": lost,
        "checks": checks,
        "status_counts": counts,
    }


# =============================================================================
# 8. ENGINE
# =============================================================================

def def_run_all_stock_engine(
    company_monthly: pd.DataFrame,
    company_group: Optional[pd.DataFrame] = None,
    price_daily: Optional[pd.DataFrame] = None,
    chip_daily: Optional[pd.DataFrame] = None,
    config: Optional[def_AllStockConfig] = None,
) -> Dict[str, Any]:
    config = config or def_AllStockConfig()
    company = def_normalize_company_monthly(company_monthly)
    membership = def_normalize_company_group(company_group) if company_group is not None and not company_group.empty else pd.DataFrame()
    px = def_build_stock_price_monthly(def_normalize_price_daily(price_daily)) if price_daily is not None and not price_daily.empty else pd.DataFrame()
    chip = def_build_stock_chip_monthly(def_normalize_chip_daily(chip_daily)) if chip_daily is not None and not chip_daily.empty else pd.DataFrame()
    stock = def_build_all_stock_scorecard(company, px, chip, config)
    stock, bridge = def_attach_group_labels(stock, membership)
    group_agg = def_build_group_aggregation(stock, bridge, config)
    latest = stock.sort_values("period").groupby("ticker", as_index=False).tail(1).sort_values(["market_rank", "ticker"])
    quality = def_validate_all_stock_coverage(company, stock, group_agg, bridge)
    return {
        "company_normalized": company,
        "stock_scorecard": stock,
        "stock_latest": latest.reset_index(drop=True),
        "stock_group_bridge": bridge,
        "group_monthly": group_agg,
        "group_scorecard": group_agg.copy(),
        "quality": quality,
    }


# =============================================================================
# 9. OUTPUT
# =============================================================================

def def_backup_file(path: Path) -> Optional[Path]:
    if not DEFAULT_BACKUP_BEFORE_WRITE or not path.exists():
        return None
    DEFAULT_BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target = DEFAULT_BACKUP_DIR / f"{path.stem}_{stamp}{path.suffix}"
    shutil.copy2(path, target)
    return target


def def_write_dataframe(df: pd.DataFrame, base: Path) -> List[Path]:
    base.parent.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    csv_path = base.with_suffix(".csv")
    def_backup_file(csv_path)
    df.to_csv(csv_path, index=False, encoding=DEFAULT_OUTPUT_ENCODING)
    written.append(csv_path)
    if DEFAULT_WRITE_PARQUET:
        try:
            pq = base.with_suffix(".parquet")
            def_backup_file(pq)
            df.to_parquet(pq, index=False)
            written.append(pq)
        except Exception:
            pass
    return written


def def_write_json(payload: Mapping[str, Any], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    def_backup_file(path)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=def_json_default), encoding="utf-8")
    return path


def def_write_duckdb(tables: Mapping[str, pd.DataFrame], path: Path) -> Optional[Path]:
    if not DEFAULT_WRITE_DUCKDB:
        return None
    try:
        import duckdb
    except Exception:
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(path))
    try:
        for name, df in tables.items():
            if df is None:
                continue
            con.register("_df", df)
            con.execute(f'CREATE OR REPLACE TABLE "{name}" AS SELECT * FROM _df')
            con.unregister("_df")
    finally:
        con.close()
    return path


def def_run_from_paths(
    company_monthly_path: Path,
    company_group_path: Optional[Path],
    price_path: Optional[Path],
    chip_path: Optional[Path],
    output_dir: Path,
    config: Optional[def_AllStockConfig] = None,
) -> Dict[str, Any]:
    company = def_read_table(company_monthly_path)
    company_group = def_read_table(company_group_path) if company_group_path and company_group_path.exists() else pd.DataFrame()
    price = def_read_table(price_path) if price_path and price_path.exists() else pd.DataFrame()
    chip = def_read_table(chip_path) if chip_path and chip_path.exists() else pd.DataFrame()
    result = def_run_all_stock_engine(company, company_group, price, chip, config)
    written: List[Path] = []
    for key in ("stock_scorecard", "stock_latest", "stock_group_bridge", "group_monthly", "group_scorecard"):
        written.extend(def_write_dataframe(result[key], output_dir / OUTPUT_BASENAMES[key]))
    quality_path = def_write_json(result["quality"], output_dir / OUTPUT_BASENAMES["quality"])
    written.append(quality_path)
    duck = def_write_duckdb({k: result[k] for k in ("stock_scorecard", "stock_latest", "stock_group_bridge", "group_monthly")}, output_dir / OUTPUT_BASENAMES["duckdb"])
    if duck:
        written.append(duck)
    manifest = {
        "engine": ENGINE_NAME,
        "version": ENGINE_VERSION,
        "contract": ENGINE_CONTRACT,
        "generated_at": def_utc_now_iso(),
        "architecture_rule": "ALL_STOCK_PRIMARY__GROUP_SECONDARY_AGGREGATION",
        "inputs": {
            "company_monthly": str(company_monthly_path),
            "company_group": str(company_group_path) if company_group_path else None,
            "price": str(price_path) if price_path else None,
            "chip": str(chip_path) if chip_path else None,
        },
        "rows": {k: len(v) for k, v in result.items() if isinstance(v, pd.DataFrame)},
        "quality": result["quality"]["overall"],
        "output_distinct_tickers": result["quality"]["output_distinct_tickers"],
        "outputs": [{"path": str(p), "sha256": def_sha256_file(p)} for p in written if p.exists()],
    }
    manifest_path = def_write_json(manifest, output_dir / OUTPUT_BASENAMES["manifest"])
    return {**result, "manifest": manifest, "manifest_path": manifest_path}


# =============================================================================
# 10. SELF TEST · INCLUDES UNCLASSIFIED STOCK
# =============================================================================

def def_generate_self_test_data(months: int = 18) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(32)
    periods = pd.date_range("2025-01-01", periods=months, freq="MS")
    tickers = ["1101", "1102", "2301", "2308", "2330", "2317", "2603", "8069", "9999"]
    industries = {"1101": "建材營造", "1102": "建材營造", "2301": "電子零組件", "2308": "電子零組件", "2330": "半導體", "2317": "其他電子", "2603": "航運", "8069": "半導體", "9999": "其他"}
    rows: List[Dict[str, Any]] = []
    price_rows: List[Dict[str, Any]] = []
    chip_rows: List[Dict[str, Any]] = []
    for ti, ticker in enumerate(tickers):
        base = 500 + ti * 100
        rev_hist: List[float] = []
        for mi, period in enumerate(periods):
            rev = base * (1 + 0.02 * mi + 0.08 * np.sin((mi + ti) / 3))
            rev_hist.append(rev)
            yoy = ((rev / rev_hist[mi - 12]) - 1) * 100 if mi >= 12 else np.nan
            mom = ((rev / rev_hist[mi - 1]) - 1) * 100 if mi >= 1 else np.nan
            rows.append({
                "period": period,
                "ticker": ticker,
                "name": f"Stock {ticker}",
                "market": "TWSE" if ti < 7 else "TPEX",
                "industry": industries[ticker],
                "sector": "TEST",
                "revenue": rev,
                "yoy_pct": yoy,
                "mom_pct": mom,
                "yoy_acceleration_1m_pp": rng.normal(0, 2),
                "new_high_12m": mi >= 12 and rev >= max(rev_hist[-12:]),
                "revenue_zscore_12m": rng.normal(),
                "company_phase": "EXPANDING" if (pd.notna(yoy) and yoy > 0) else "INSUFFICIENT_HISTORY",
                "company_phase_score": 5 if (pd.notna(yoy) and yoy > 0) else 0,
            })
            for d in range(3):
                date = period + pd.Timedelta(days=5 + d * 7)
                price_rows.append({"date": date, "ticker": ticker, "adj_close": 50 + ti * 5 + mi * 0.7 + d * 0.2, "volume": 1000 + 10 * ti, "turnover": 100000 + 1000 * ti})
                chip_rows.append({"date": date, "ticker": ticker, "foreign_net": rng.normal(10, 3), "trust_net": rng.normal(2, 1), "dealer_net": rng.normal(1, 1), "margin_net": rng.normal(0, 2), "short_net": rng.normal(0, 1)})
    membership = pd.DataFrame([
        {"ticker": "2301", "group": "AI Server", "group_weight": 0.6},
        {"ticker": "2301", "group": "Electronics", "group_weight": 0.4},
        {"ticker": "2308", "group": "AI Server", "group_weight": 1.0},
        {"ticker": "2330", "group": "Semiconductor", "group_weight": 1.0},
        {"ticker": "8069", "group": "Semiconductor", "group_weight": 1.0},
        {"ticker": "2603", "group": "Shipping", "group_weight": 1.0},
    ])
    return pd.DataFrame(rows), membership, pd.DataFrame(price_rows), pd.DataFrame(chip_rows)


def def_run_self_test(output_dir: Path) -> Dict[str, Any]:
    company, membership, price, chip = def_generate_self_test_data()
    result = def_run_all_stock_engine(company, membership, price, chip)
    stock = result["stock_scorecard"]
    group = result["group_monthly"]
    checks = {
        "zero_ticker_loss": stock["ticker"].nunique() == company["ticker"].nunique(),
        "zero_ticker_period_loss": len(stock) == len(company),
        "unclassified_stock_retained": "9999" in set(stock["ticker"]),
        "unclassified_stock_not_forced_into_group": stock.loc[stock["ticker"] == "9999", "primary_group"].eq("UNCLASSIFIED").all(),
        "all_stock_primary": stock["is_all_stock_primary"].all(),
        "group_secondary": group.empty or group["aggregation_contract"].eq("SECONDARY_GROUP_AGGREGATION_FROM_ALL_STOCK_PRIMARY").all(),
        "multi_group_weights_normalized": abs(result["stock_group_bridge"].groupby("ticker")["group_weight"].sum().max() - 1.0) < 1e-12,
        "score_range": stock["composite_score"].between(0, 1).all(),
        "quality_not_fail": result["quality"]["overall"] != "FAIL",
        "price_chip_mode_present": stock["analysis_mode"].eq("REVENUE_PRICE_CHIP").any(),
    }
    payload = {
        "engine": ENGINE_NAME,
        "version": ENGINE_VERSION,
        "generated_at": def_utc_now_iso(),
        "total": len(checks),
        "passed": sum(bool(v) for v in checks.values()),
        "checks": checks,
        "input_tickers": company["ticker"].nunique(),
        "output_tickers": stock["ticker"].nunique(),
        "group_count": group["group"].nunique() if not group.empty else 0,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    def_write_json(payload, output_dir / "VDF_TW_AllStockAnalysis_SelfTest_v032.json")
    if payload["passed"] != payload["total"]:
        raise AssertionError(payload)
    return payload


# =============================================================================
# 11. CLI
# =============================================================================

def def_build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="VDF Taiwan all-stock primary analysis + secondary group aggregation")
    parser.add_argument("--company-monthly", type=Path)
    parser.add_argument("--company-group", type=Path)
    parser.add_argument("--price", type=Path)
    parser.add_argument("--chip", type=Path)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--self-test", action="store_true")
    return parser


def def_main(argv: Optional[Sequence[str]] = None) -> int:
    args = def_build_argument_parser().parse_args(argv)
    if args.self_test:
        report = def_run_self_test(args.output_dir)
        print(json.dumps(report, ensure_ascii=False, indent=2, default=def_json_default))
        return 0
    company = args.company_monthly or def_first_existing_path(DEFAULT_COMPANY_MONTHLY_CANDIDATES)
    if company is None:
        raise FileNotFoundError("VDF_TW_MonthlyRevenue_Company not found. All-stock primary input is mandatory.")
    company_group = args.company_group or def_first_existing_path(DEFAULT_COMPANY_GROUP_CANDIDATES)
    price = args.price or def_first_existing_path(DEFAULT_PRICE_CANDIDATES)
    chip = args.chip or def_first_existing_path(DEFAULT_CHIP_CANDIDATES)
    result = def_run_from_paths(company, company_group, price, chip, args.output_dir)
    print(json.dumps(result["manifest"], ensure_ascii=False, indent=2, default=def_json_default))
    return 0 if result["quality"]["overall"] != "FAIL" else 2


if __name__ == "__main__":
    raise SystemExit(def_main())
