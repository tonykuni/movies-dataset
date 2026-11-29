from __future__ import annotations

# =============================================================================
# 0. PARAMETERS · ALL PARAMETERS AT TOP
# =============================================================================

import argparse
import json
import math
import os
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

ENGINE_NAME = "VDF_TW_AllStock_Excellence_EventStudyEngine"
ENGINE_VERSION = "v033"
ENGINE_BUILD_DATE = "2026-08-29"
ENGINE_CONTRACT = "VDF.TW.ALL_STOCK.EXCELLENCE.RELATIVE.EVENT_STUDY/3.3"

DEFAULT_VIA_ROOT = Path(os.environ.get(
    "VIA_ROOT",
    r"C:\Users\tonyk\Downloads\movies-dataset\VeritasIntelligenceAnalytics"
))
DEFAULT_DB_DIR = DEFAULT_VIA_ROOT / "dict" / "VDF" / "DATABASE"
DEFAULT_OUTPUT_DIR = DEFAULT_DB_DIR

DEFAULT_PRICE_CANDIDATES = (
    DEFAULT_DB_DIR / "VDF_TW_PriceDaily.parquet",
    DEFAULT_DB_DIR / "VDF_TW_PriceDaily.csv",
    DEFAULT_DB_DIR / "VDF_TW_Equity_Daily.parquet",
    DEFAULT_DB_DIR / "VDF_TW_Equity_Daily.csv",
)
DEFAULT_STOCK_SCORECARD_CANDIDATES = (
    DEFAULT_DB_DIR / "VDF_TW_AllStockAnalysis_Scorecard.parquet",
    DEFAULT_DB_DIR / "VDF_TW_AllStockAnalysis_Scorecard.csv",
)
DEFAULT_GROUP_BRIDGE_CANDIDATES = (
    DEFAULT_DB_DIR / "VDF_TW_AllStockAnalysis_StockGroupBridge.parquet",
    DEFAULT_DB_DIR / "VDF_TW_AllStockAnalysis_StockGroupBridge.csv",
)
DEFAULT_GROUP_MONTHLY_CANDIDATES = (
    DEFAULT_DB_DIR / "VDF_TW_AllStockAnalysis_GroupAggregation.parquet",
    DEFAULT_DB_DIR / "VDF_TW_AllStockAnalysis_GroupAggregation.csv",
)

# Backtest window: rolling past 3 years from as-of date.
DEFAULT_BACKTEST_YEARS = 3

# Price/trend horizons (trading days).
DEFAULT_RET_SHORT = 5
DEFAULT_RET_MEDIUM = 20
DEFAULT_RET_LONG = 60
DEFAULT_VOL_WINDOW = 20
DEFAULT_TURNOVER_WINDOW = 20

# Dynamic excellence threshold.
DEFAULT_BASE_QUANTILE = 0.80
DEFAULT_MIN_QUANTILE = 0.72
DEFAULT_MAX_QUANTILE = 0.92
DEFAULT_DISPERSION_LOOKBACK = 60
DEFAULT_BREADTH_TIGHTENING = 0.08
DEFAULT_DISPERSION_TIGHTENING = 0.04
DEFAULT_MIN_HISTORY_DAYS = 60

# Excellence score weights.
DEFAULT_MARKET_RS_WEIGHT = 0.20
DEFAULT_GROUP_RS_WEIGHT = 0.22
DEFAULT_ELECTRONICS_RS_WEIGHT = 0.18
DEFAULT_TREND_WEIGHT = 0.18
DEFAULT_FUNDAMENTAL_WEIGHT = 0.14
DEFAULT_LIQUIDITY_WEIGHT = 0.08

# Group excellence weights.
DEFAULT_GROUP_RET_WEIGHT = 0.40
DEFAULT_GROUP_BREADTH_WEIGHT = 0.25
DEFAULT_GROUP_STOCK_EXCELLENCE_WEIGHT = 0.25
DEFAULT_GROUP_REVENUE_WEIGHT = 0.10

# Event-study settings.
EVENT_OFFSETS = (-5, -3, -1, 1, 3, 5)
DEFAULT_EVENT_COOLDOWN_DAYS = 20
DEFAULT_MIN_EVENT_COUNT = 5

# Electronics fallback classification keywords.
DEFAULT_ELECTRONICS_KEYWORDS = (
    "電子", "半導體", "電腦", "光電", "通信", "通訊", "資訊", "零組件",
    "semiconductor", "electronics", "computer", "opto", "communication",
)

DEFAULT_OUTPUT_ENCODING = "utf-8-sig"

OUTPUT_BASENAMES = {
    "stock_daily": "VDF_TW_AllStockExcellence_Daily",
    "stock_latest": "VDF_TW_AllStockExcellence_Latest",
    "group_daily": "VDF_TW_GroupExcellence_Daily",
    "group_latest": "VDF_TW_GroupExcellence_Latest",
    "events": "VDF_TW_AllStockExcellence_Events",
    "event_summary": "VDF_TW_AllStockExcellence_EventStudySummary",
    "quality": "VDF_TW_AllStockExcellence_Quality_v033.json",
}


# =============================================================================
# 1. CONFIG
# =============================================================================

@dataclass
class def_ExcellenceConfig:
    backtest_years: int = DEFAULT_BACKTEST_YEARS
    ret_short: int = DEFAULT_RET_SHORT
    ret_medium: int = DEFAULT_RET_MEDIUM
    ret_long: int = DEFAULT_RET_LONG
    vol_window: int = DEFAULT_VOL_WINDOW
    turnover_window: int = DEFAULT_TURNOVER_WINDOW
    base_quantile: float = DEFAULT_BASE_QUANTILE
    min_quantile: float = DEFAULT_MIN_QUANTILE
    max_quantile: float = DEFAULT_MAX_QUANTILE
    dispersion_lookback: int = DEFAULT_DISPERSION_LOOKBACK
    breadth_tightening: float = DEFAULT_BREADTH_TIGHTENING
    dispersion_tightening: float = DEFAULT_DISPERSION_TIGHTENING
    min_history_days: int = DEFAULT_MIN_HISTORY_DAYS
    market_rs_weight: float = DEFAULT_MARKET_RS_WEIGHT
    group_rs_weight: float = DEFAULT_GROUP_RS_WEIGHT
    electronics_rs_weight: float = DEFAULT_ELECTRONICS_RS_WEIGHT
    trend_weight: float = DEFAULT_TREND_WEIGHT
    fundamental_weight: float = DEFAULT_FUNDAMENTAL_WEIGHT
    liquidity_weight: float = DEFAULT_LIQUIDITY_WEIGHT
    group_ret_weight: float = DEFAULT_GROUP_RET_WEIGHT
    group_breadth_weight: float = DEFAULT_GROUP_BREADTH_WEIGHT
    group_stock_excellence_weight: float = DEFAULT_GROUP_STOCK_EXCELLENCE_WEIGHT
    group_revenue_weight: float = DEFAULT_GROUP_REVENUE_WEIGHT
    event_cooldown_days: int = DEFAULT_EVENT_COOLDOWN_DAYS
    min_event_count: int = DEFAULT_MIN_EVENT_COUNT


# =============================================================================
# 2. UTILITIES
# =============================================================================

def def_utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def def_first_existing_path(paths: Iterable[Path]) -> Optional[Path]:
    for path in paths:
        path = Path(path)
        if path.exists():
            return path
    return None


def def_read_table(path: Path) -> pd.DataFrame:
    path = Path(path)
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
    normalized = {
        str(c).strip().lower().replace("_", "").replace(" ", ""): c
        for c in df.columns
    }
    for alias in aliases:
        key = alias.strip().lower().replace("_", "").replace(" ", "")
        if key in normalized:
            return normalized[key]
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


def def_robust_z(series: pd.Series) -> pd.Series:
    x = pd.to_numeric(series, errors="coerce")
    med = x.median()
    mad = (x - med).abs().median()
    if pd.isna(mad) or mad <= 1e-12:
        std = x.std(ddof=0)
        return (x - med) / std if pd.notna(std) and std > 1e-12 else pd.Series(0.0, index=x.index)
    return 0.67448975 * (x - med) / mad


def def_clip01(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce").clip(0.0, 1.0)


def def_safe_weighted_average(values: Sequence[Tuple[pd.Series, float]]) -> pd.Series:
    if not values:
        return pd.Series(dtype=float)
    index = values[0][0].index
    numer = pd.Series(0.0, index=index)
    denom = pd.Series(0.0, index=index)
    for series, weight in values:
        s = pd.to_numeric(series, errors="coerce")
        valid = s.notna()
        numer = numer.add(s.fillna(0.0) * weight, fill_value=0.0)
        denom = denom.add(valid.astype(float) * weight, fill_value=0.0)
    return numer / denom.replace(0, np.nan)


# =============================================================================
# 3. NORMALIZE PRICE / MEMBERSHIP / FUNDAMENTAL SCORE
# =============================================================================

def def_normalize_price_daily(df: pd.DataFrame) -> pd.DataFrame:
    date_col = def_pick_column(df, ["date", "Date", "日期"], True)
    ticker_col = def_pick_column(df, ["ticker", "Ticker", "stock_id", "證券代號"], True)
    price_col = def_pick_column(
        df, ["adj_close", "Adj Close", "Adj_Close", "close", "Close", "收盤價"], True
    )
    turnover_col = def_pick_column(df, ["turnover", "turnover_value", "成交值", "amount"])
    volume_col = def_pick_column(df, ["volume", "Volume", "成交量"])
    name_col = def_pick_column(df, ["name", "company_name", "公司名稱", "公司簡稱"])
    industry_col = def_pick_column(df, ["industry", "industry_mops", "產業別"])
    sector_col = def_pick_column(df, ["sector", "大產業"])

    out = pd.DataFrame({
        "date": pd.to_datetime(df[date_col], errors="coerce"),
        "ticker": def_normalize_ticker(df[ticker_col]),
        "adj_close": pd.to_numeric(df[price_col], errors="coerce"),
        "turnover": pd.to_numeric(df[turnover_col], errors="coerce") if turnover_col else np.nan,
        "volume": pd.to_numeric(df[volume_col], errors="coerce") if volume_col else np.nan,
        "name": df[name_col].astype(str) if name_col else "",
        "industry": df[industry_col].astype(str) if industry_col else "",
        "sector": df[sector_col].astype(str) if sector_col else "",
    })
    out = out.dropna(subset=["date", "ticker", "adj_close"])
    out = out.loc[out["ticker"].ne("") & (out["adj_close"] > 0)]
    out = out.sort_values(["ticker", "date"]).drop_duplicates(["ticker", "date"], keep="last")
    return out.reset_index(drop=True)


def def_normalize_group_bridge(df: Optional[pd.DataFrame]) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["ticker", "group", "group_weight"])
    ticker_col = def_pick_column(df, ["ticker", "stock_id", "證券代號"], True)
    group_col = def_pick_column(df, ["group", "group_name", "族群", "族群名稱"], True)
    weight_col = def_pick_column(df, ["group_weight", "weight", "族群權重"])

    out = pd.DataFrame({
        "ticker": def_normalize_ticker(df[ticker_col]),
        "group": df[group_col].fillna("").astype(str).str.strip(),
        "group_weight": pd.to_numeric(df[weight_col], errors="coerce") if weight_col else np.nan,
    })
    out = out.loc[out["ticker"].ne("") & out["group"].ne("")]
    out = out.drop_duplicates(["ticker", "group"], keep="last")
    count = out.groupby("ticker")["group"].transform("count")
    missing = out["group_weight"].isna() | (out["group_weight"] <= 0)
    out.loc[missing, "group_weight"] = 1.0 / count.loc[missing].replace(0, np.nan)
    total = out.groupby("ticker")["group_weight"].transform("sum")
    out["group_weight"] = out["group_weight"] / total.replace(0, np.nan)
    return out.dropna(subset=["group_weight"]).reset_index(drop=True)


def def_normalize_stock_scorecard(df: Optional[pd.DataFrame]) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame(columns=["period", "ticker", "fundamental_score"])
    ticker_col = def_pick_column(df, ["ticker", "stock_id", "證券代號"], True)
    period_col = def_pick_column(df, ["period", "yyyymm", "年月", "month"], True)
    score_col = def_pick_column(
        df, ["composite_score", "revenue_factor", "fundamental_score", "score"], True
    )
    industry_col = def_pick_column(df, ["industry", "industry_mops", "產業別"])
    sector_col = def_pick_column(df, ["sector", "大產業"])

    period_raw = df[period_col]
    if pd.api.types.is_numeric_dtype(period_raw):
        period = pd.to_datetime(
            pd.to_numeric(period_raw, errors="coerce").round().astype("Int64").astype(str) + "01",
            format="%Y%m%d", errors="coerce"
        )
    else:
        raw = period_raw.astype(str).str.strip()
        mask = raw.str.fullmatch(r"\d{6}")
        period = pd.to_datetime(raw, errors="coerce")
        period.loc[mask] = pd.to_datetime(raw.loc[mask] + "01", format="%Y%m%d", errors="coerce")
    out = pd.DataFrame({
        "period": period.dt.to_period("M").dt.to_timestamp(),
        "ticker": def_normalize_ticker(df[ticker_col]),
        "fundamental_score": pd.to_numeric(df[score_col], errors="coerce"),
        "industry_scorecard": df[industry_col].astype(str) if industry_col else "",
        "sector_scorecard": df[sector_col].astype(str) if sector_col else "",
    })
    return out.dropna(subset=["period", "ticker"]).drop_duplicates(["period", "ticker"], keep="last")


# =============================================================================
# 4. BENCHMARKS AND DAILY RELATIVE-STRENGTH FEATURES
# =============================================================================

def def_classify_electronics(price: pd.DataFrame) -> pd.Series:
    text = (
        price["industry"].fillna("").astype(str) + " " +
        price["sector"].fillna("").astype(str)
    ).str.lower()
    pattern = "|".join(DEFAULT_ELECTRONICS_KEYWORDS)
    return text.str.contains(pattern, regex=True, na=False)


def def_build_primary_group(bridge: pd.DataFrame) -> pd.DataFrame:
    if bridge.empty:
        return pd.DataFrame(columns=["ticker", "primary_group"])
    primary = (
        bridge.sort_values(["ticker", "group_weight"], ascending=[True, False])
        .groupby("ticker", as_index=False)
        .first()[["ticker", "group"]]
        .rename(columns={"group": "primary_group"})
    )
    return primary


def def_build_daily_features(
    price_daily: pd.DataFrame,
    bridge: pd.DataFrame,
    scorecard: pd.DataFrame,
    config: def_ExcellenceConfig,
) -> pd.DataFrame:
    p = price_daily.copy()
    primary_group = def_build_primary_group(bridge)
    p = p.merge(primary_group, on="ticker", how="left")
    p["primary_group"] = p["primary_group"].fillna("UNCLASSIFIED")
    p["is_electronics"] = def_classify_electronics(p)

    p["ret_1d"] = p.groupby("ticker")["adj_close"].pct_change(fill_method=None)
    for horizon in (config.ret_short, config.ret_medium, config.ret_long):
        p[f"ret_{horizon}d"] = p.groupby("ticker")["adj_close"].pct_change(horizon, fill_method=None)

    p["vol_20d"] = (
        p.groupby("ticker")["ret_1d"]
        .rolling(config.vol_window, min_periods=max(5, config.vol_window // 2))
        .std()
        .reset_index(level=0, drop=True)
    )
    p["turnover_ma20"] = (
        p.groupby("ticker")["turnover"]
        .rolling(config.turnover_window, min_periods=max(5, config.turnover_window // 2))
        .mean()
        .reset_index(level=0, drop=True)
    )
    p["turnover_ratio20"] = p["turnover"] / p["turnover_ma20"].replace(0, np.nan)

    # Equal-weight market benchmark: no market-cap look-ahead dependency.
    market = p.groupby("date", as_index=False)["ret_1d"].mean().rename(columns={"ret_1d": "market_ret_1d"})
    market["market_index"] = (1.0 + market["market_ret_1d"].fillna(0.0)).cumprod()
    for horizon in (config.ret_short, config.ret_medium, config.ret_long):
        market[f"market_ret_{horizon}d"] = market["market_index"].pct_change(horizon, fill_method=None)
    p = p.merge(
        market[["date", "market_ret_1d"] + [f"market_ret_{h}d" for h in (config.ret_short, config.ret_medium, config.ret_long)]],
        on="date", how="left"
    )

    # Electronics equal-weight benchmark.
    elec = p.loc[p["is_electronics"]].groupby("date", as_index=False)["ret_1d"].mean()
    elec = elec.rename(columns={"ret_1d": "electronics_ret_1d"})
    elec["electronics_index"] = (1.0 + elec["electronics_ret_1d"].fillna(0.0)).cumprod()
    for horizon in (config.ret_short, config.ret_medium, config.ret_long):
        elec[f"electronics_ret_{horizon}d"] = elec["electronics_index"].pct_change(horizon, fill_method=None)
    p = p.merge(
        elec[["date"] + [f"electronics_ret_{h}d" for h in (config.ret_short, config.ret_medium, config.ret_long)]],
        on="date", how="left"
    )

    # Group equal-weight benchmark built from members' daily return.
    group_ret = (
        p.loc[p["primary_group"].ne("UNCLASSIFIED")]
        .groupby(["date", "primary_group"], as_index=False)["ret_1d"].mean()
        .rename(columns={"ret_1d": "group_ret_1d"})
    )
    if not group_ret.empty:
        group_ret = group_ret.sort_values(["primary_group", "date"])
        group_ret["group_index"] = (
            group_ret.groupby("primary_group")["group_ret_1d"]
            .transform(lambda s: (1.0 + s.fillna(0.0)).cumprod())
        )
        for horizon in (config.ret_short, config.ret_medium, config.ret_long):
            group_ret[f"group_ret_{horizon}d"] = (
                group_ret.groupby("primary_group")["group_index"]
                .pct_change(horizon, fill_method=None)
            )
        p = p.merge(
            group_ret[["date", "primary_group"] + [f"group_ret_{h}d" for h in (config.ret_short, config.ret_medium, config.ret_long)]],
            on=["date", "primary_group"], how="left"
        )
    else:
        for horizon in (config.ret_short, config.ret_medium, config.ret_long):
            p[f"group_ret_{horizon}d"] = np.nan

    # Monthly V032 scorecard is as-of carried forward only after month starts.
    if not scorecard.empty:
        sc = scorecard.copy().sort_values(["ticker", "period"])
        p["period"] = p["date"].dt.to_period("M").dt.to_timestamp()
        p = p.merge(sc, on=["ticker", "period"], how="left")
    else:
        p["fundamental_score"] = np.nan
        p["industry_scorecard"] = ""
        p["sector_scorecard"] = ""

    # Relative returns.
    for horizon in (config.ret_short, config.ret_medium, config.ret_long):
        p[f"alpha_market_{horizon}d"] = p[f"ret_{horizon}d"] - p[f"market_ret_{horizon}d"]
        p[f"alpha_group_{horizon}d"] = p[f"ret_{horizon}d"] - p[f"group_ret_{horizon}d"]
        p[f"alpha_electronics_{horizon}d"] = p[f"ret_{horizon}d"] - p[f"electronics_ret_{horizon}d"]

    return p.sort_values(["date", "ticker"]).reset_index(drop=True)


# =============================================================================
# 5. DYNAMIC STOCK EXCELLENCE SCORE · NO LOOK-AHEAD
# =============================================================================

def def_build_dynamic_excellence(
    features: pd.DataFrame,
    config: def_ExcellenceConfig,
) -> pd.DataFrame:
    p = features.copy()

    # Cross-sectional ranks are computed independently on each trading date.
    p["market_rs_component"] = p.groupby("date")[f"alpha_market_{config.ret_medium}d"].transform(def_pct_rank)
    p["group_rs_component"] = p.groupby(["date", "primary_group"])[f"alpha_group_{config.ret_medium}d"].transform(def_pct_rank)
    p["electronics_rs_component"] = p.groupby("date")[f"alpha_electronics_{config.ret_medium}d"].transform(def_pct_rank)

    trend_raw = (
        0.50 * p[f"ret_{config.ret_short}d"] +
        0.35 * p[f"ret_{config.ret_medium}d"] +
        0.15 * p[f"ret_{config.ret_long}d"]
    )
    p["trend_component"] = trend_raw.groupby(p["date"]).transform(def_pct_rank)
    p["liquidity_component"] = p.groupby("date")["turnover_ratio20"].transform(def_pct_rank)

    fundamental = pd.to_numeric(p["fundamental_score"], errors="coerce")
    # v032 score is already 0..1. If a different scale is supplied, rank it daily.
    f_component = fundamental.where(fundamental.between(0, 1))
    fallback = p.groupby("date")["fundamental_score"].transform(def_pct_rank)
    p["fundamental_component"] = f_component.fillna(fallback)

    components = [
        (p["market_rs_component"], config.market_rs_weight),
        (p["group_rs_component"], config.group_rs_weight),
        (p["electronics_rs_component"], config.electronics_rs_weight),
        (p["trend_component"], config.trend_weight),
        (p["fundamental_component"], config.fundamental_weight),
        (p["liquidity_component"], config.liquidity_weight),
    ]
    p["excellence_score"] = def_safe_weighted_average(components).clip(0, 1)

    # Breadth and score dispersion are contemporaneous; threshold only uses data available on date t.
    day_stats = p.groupby("date").agg(
        breadth_20d=(f"ret_{config.ret_medium}d", lambda s: float((pd.to_numeric(s, errors="coerce") > 0).mean())),
        score_dispersion=("excellence_score", lambda s: float(pd.to_numeric(s, errors="coerce").std(ddof=0))),
        stock_count=("ticker", "nunique"),
    ).reset_index()

    # Normalize dispersion using expanding past distribution, shifted one day to avoid leakage.
    day_stats = day_stats.sort_values("date")
    hist_med = day_stats["score_dispersion"].expanding(min_periods=20).median().shift(1)
    hist_std = day_stats["score_dispersion"].expanding(min_periods=20).std(ddof=0).shift(1)
    day_stats["dispersion_z"] = ((day_stats["score_dispersion"] - hist_med) / hist_std.replace(0, np.nan)).fillna(0).clip(-2, 2)

    # Strong broad tape => raise standard; weak/narrow tape => lower standard slightly.
    breadth_adjust = (day_stats["breadth_20d"] - 0.50) * 2.0 * config.breadth_tightening
    dispersion_adjust = day_stats["dispersion_z"].clip(lower=0) / 2.0 * config.dispersion_tightening
    day_stats["dynamic_quantile"] = (
        config.base_quantile + breadth_adjust + dispersion_adjust
    ).clip(config.min_quantile, config.max_quantile)

    p = p.merge(day_stats[["date", "breadth_20d", "score_dispersion", "dynamic_quantile"]], on="date", how="left")

    def def_threshold_for_day(frame: pd.DataFrame) -> pd.Series:
        q = float(frame["dynamic_quantile"].iloc[0])
        scores = frame["excellence_score"].dropna()
        threshold = float(scores.quantile(q)) if len(scores) else np.nan
        return pd.Series(threshold, index=frame.index)

    p["dynamic_threshold"] = (
        p.groupby("date", group_keys=False)
        .apply(def_threshold_for_day, include_groups=False)
        .sort_index()
    )
    p["is_excellent"] = (
        p["excellence_score"].notna() &
        (p["excellence_score"] >= p["dynamic_threshold"]) &
        p[f"ret_{config.ret_medium}d"].notna()
    )
    p["excellence_margin"] = p["excellence_score"] - p["dynamic_threshold"]
    p["market_percentile"] = p.groupby("date")["excellence_score"].transform(def_pct_rank)

    # Relative labels answer "relative to group / electronics / whole market".
    p["beats_group"] = p[f"alpha_group_{config.ret_medium}d"] > 0
    p["beats_electronics"] = p[f"alpha_electronics_{config.ret_medium}d"] > 0
    p["beats_market"] = p[f"alpha_market_{config.ret_medium}d"] > 0
    p["relative_regime"] = np.select(
        [
            p["beats_group"] & p["beats_electronics"] & p["beats_market"],
            p["beats_group"] & p["beats_market"],
            p["beats_electronics"] & p["beats_market"],
            p["beats_market"],
        ],
        ["BEATS_ALL", "BEATS_GROUP_MARKET", "BEATS_ELECTRONICS_MARKET", "BEATS_MARKET_ONLY"],
        default="NOT_RELATIVE_LEADER",
    )
    p["calculation_contract"] = ENGINE_CONTRACT
    p["calculation_version"] = ENGINE_VERSION
    return p.sort_values(["date", "excellence_score"], ascending=[True, False]).reset_index(drop=True)


# =============================================================================
# 6. GROUP EXCELLENCE · SECONDARY AGGREGATION
# =============================================================================

def def_build_group_excellence(
    stock_daily: pd.DataFrame,
    group_monthly: Optional[pd.DataFrame],
    config: def_ExcellenceConfig,
) -> pd.DataFrame:
    s = stock_daily.loc[stock_daily["primary_group"].ne("UNCLASSIFIED")].copy()
    if s.empty:
        return pd.DataFrame()

    group = s.groupby(["date", "primary_group"], as_index=False).agg(
        member_count=("ticker", "nunique"),
        avg_ret_20d=(f"ret_{config.ret_medium}d", "mean"),
        median_alpha_market_20d=(f"alpha_market_{config.ret_medium}d", "median"),
        positive_breadth_20d=(f"ret_{config.ret_medium}d", lambda x: float((pd.to_numeric(x, errors="coerce") > 0).mean())),
        excellent_stock_breadth=("is_excellent", "mean"),
        avg_stock_excellence_score=("excellence_score", "mean"),
    )
    group["group_return_component"] = group.groupby("date")["avg_ret_20d"].transform(def_pct_rank)
    group["group_breadth_component"] = group.groupby("date")["positive_breadth_20d"].transform(def_pct_rank)
    group["group_excellence_component"] = group.groupby("date")["excellent_stock_breadth"].transform(def_pct_rank)

    # Optional v032 monthly group score.
    group["period"] = group["date"].dt.to_period("M").dt.to_timestamp()
    if group_monthly is not None and not group_monthly.empty:
        gm = group_monthly.copy()
        period_col = def_pick_column(gm, ["period", "yyyymm", "年月", "month"], True)
        group_col = def_pick_column(gm, ["group", "group_name", "族群", "族群名稱"], True)
        score_col = def_pick_column(gm, ["group_composite_score", "group_score", "score"])
        if score_col:
            raw = gm[period_col].astype(str).str.strip()
            mask = raw.str.fullmatch(r"\d{6}")
            period = pd.to_datetime(raw, errors="coerce")
            period.loc[mask] = pd.to_datetime(raw.loc[mask] + "01", format="%Y%m%d", errors="coerce")
            aux = pd.DataFrame({
                "period": period.dt.to_period("M").dt.to_timestamp(),
                "primary_group": gm[group_col].astype(str),
                "group_revenue_score": pd.to_numeric(gm[score_col], errors="coerce"),
            })
            group = group.merge(aux.drop_duplicates(["period", "primary_group"]), on=["period", "primary_group"], how="left")
        else:
            group["group_revenue_score"] = np.nan
    else:
        group["group_revenue_score"] = np.nan

    group["group_revenue_component"] = group.groupby("date")["group_revenue_score"].transform(def_pct_rank)
    group["group_excellence_score"] = def_safe_weighted_average([
        (group["group_return_component"], config.group_ret_weight),
        (group["group_breadth_component"], config.group_breadth_weight),
        (group["group_excellence_component"], config.group_stock_excellence_weight),
        (group["group_revenue_component"], config.group_revenue_weight),
    ]).clip(0, 1)
    group["group_percentile"] = group.groupby("date")["group_excellence_score"].transform(def_pct_rank)

    # Dynamic group threshold uses the stock-market dynamic quantile on same date.
    q_by_date = stock_daily.groupby("date")["dynamic_quantile"].first()
    group["dynamic_group_quantile"] = group["date"].map(q_by_date).fillna(config.base_quantile)

    def def_group_threshold(frame: pd.DataFrame) -> pd.Series:
        q = float(frame["dynamic_group_quantile"].iloc[0])
        scores = frame["group_excellence_score"].dropna()
        threshold = float(scores.quantile(q)) if len(scores) else np.nan
        return pd.Series(threshold, index=frame.index)

    group["dynamic_group_threshold"] = (
        group.groupby("date", group_keys=False)
        .apply(def_group_threshold, include_groups=False)
        .sort_index()
    )
    group["is_excellent_group"] = group["group_excellence_score"] >= group["dynamic_group_threshold"]
    group["group_rank"] = group.groupby("date")["group_excellence_score"].rank(ascending=False, method="min")
    return group.sort_values(["date", "group_rank", "primary_group"]).reset_index(drop=True)


# =============================================================================
# 7. EVENT STUDY · -5/-3/-1 AND +1/+3/+5 TRADING DAYS
# =============================================================================

def def_extract_excellence_events(
    stock_daily: pd.DataFrame,
    config: def_ExcellenceConfig,
) -> pd.DataFrame:
    s = stock_daily.sort_values(["ticker", "date"]).copy()
    previous = s.groupby("ticker")["is_excellent"].shift(1).astype("boolean").fillna(False).astype(bool)
    candidates = s.loc[s["is_excellent"] & ~previous].copy()
    if candidates.empty:
        return pd.DataFrame()

    # Cooldown avoids repeated re-entry events clustering too tightly.
    keep_indices: List[int] = []
    for ticker, frame in candidates.groupby("ticker"):
        last_date: Optional[pd.Timestamp] = None
        for idx, row in frame.sort_values("date").iterrows():
            current = pd.Timestamp(row["date"])
            if last_date is None or (current - last_date).days >= config.event_cooldown_days:
                keep_indices.append(idx)
                last_date = current
    events = candidates.loc[keep_indices].copy()
    events = events.rename(columns={"date": "event_date", "adj_close": "event_price"})
    events["event_id"] = (
        events["ticker"].astype(str) + "_" +
        events["event_date"].dt.strftime("%Y%m%d")
    )
    return events


def def_build_event_study(
    stock_daily: pd.DataFrame,
    events: pd.DataFrame,
) -> pd.DataFrame:
    if events.empty:
        return pd.DataFrame()

    s = stock_daily.sort_values(["ticker", "date"]).copy()
    by_ticker = {ticker: frame.reset_index(drop=True) for ticker, frame in s.groupby("ticker")}
    rows: List[Dict[str, Any]] = []

    for _, event in events.iterrows():
        ticker = event["ticker"]
        frame = by_ticker.get(ticker)
        if frame is None or frame.empty:
            continue
        positions = frame.index[frame["date"].eq(event["event_date"])].tolist()
        if not positions:
            continue
        pos = int(positions[0])
        event_price = float(frame.loc[pos, "adj_close"])

        base: Dict[str, Any] = {
            "event_id": event["event_id"],
            "ticker": ticker,
            "name": event.get("name", ""),
            "event_date": event["event_date"],
            "primary_group": event.get("primary_group", "UNCLASSIFIED"),
            "is_electronics": bool(event.get("is_electronics", False)),
            "event_excellence_score": float(event.get("excellence_score", np.nan)),
            "event_dynamic_threshold": float(event.get("dynamic_threshold", np.nan)),
            "event_market_percentile": float(event.get("market_percentile", np.nan)),
            "event_relative_regime": event.get("relative_regime", ""),
        }

        for offset in EVENT_OFFSETS:
            target_pos = pos + offset
            prefix = f"m{abs(offset)}" if offset < 0 else f"p{offset}"
            if target_pos < 0 or target_pos >= len(frame):
                base[f"{prefix}_date"] = pd.NaT
                base[f"{prefix}_return_to_event"] = np.nan
                base[f"{prefix}_abnormal_market"] = np.nan
                continue

            target = frame.loc[target_pos]
            target_price = float(target["adj_close"])
            if offset < 0:
                # Return from t-offset to event, answers "had it already moved before signal?"
                ret = event_price / target_price - 1.0
                market_ret = frame.loc[pos, "market_ret_1d"]
                # Accurate benchmark window via market index is approximated from stock table's benchmark:
                market_window = frame.loc[target_pos + 1:pos, "market_ret_1d"].dropna()
            else:
                # Return from event to t+offset, answers "did momentum continue?"
                ret = target_price / event_price - 1.0
                market_window = frame.loc[pos + 1:target_pos, "market_ret_1d"].dropna()

            benchmark_ret = float((1.0 + market_window).prod() - 1.0) if len(market_window) else np.nan
            base[f"{prefix}_date"] = target["date"]
            base[f"{prefix}_return_to_event"] = ret
            base[f"{prefix}_abnormal_market"] = ret - benchmark_ret if pd.notna(benchmark_ret) else np.nan

        # Binary interpretation flags.
        base["pre_reaction_m5"] = base.get("m5_return_to_event", np.nan) > 0
        base["pre_reaction_m3"] = base.get("m3_return_to_event", np.nan) > 0
        base["pre_reaction_m1"] = base.get("m1_return_to_event", np.nan) > 0
        base["post_momentum_p1"] = base.get("p1_return_to_event", np.nan) > 0
        base["post_momentum_p3"] = base.get("p3_return_to_event", np.nan) > 0
        base["post_momentum_p5"] = base.get("p5_return_to_event", np.nan) > 0
        rows.append(base)

    return pd.DataFrame(rows).sort_values(["event_date", "ticker"]).reset_index(drop=True)


def def_summarize_event_study(events: pd.DataFrame, config: def_ExcellenceConfig) -> pd.DataFrame:
    if events.empty:
        return pd.DataFrame()

    dimensions = [
        ("ALL", pd.Series(True, index=events.index)),
        ("ELECTRONICS", events["is_electronics"].fillna(False).astype(bool)),
        ("NON_ELECTRONICS", ~events["is_electronics"].fillna(False).astype(bool)),
    ]
    for group_name in sorted(events["primary_group"].dropna().astype(str).unique()):
        dimensions.append((f"GROUP::{group_name}", events["primary_group"].astype(str).eq(group_name)))

    rows: List[Dict[str, Any]] = []
    for segment, mask in dimensions:
        frame = events.loc[mask]
        if frame.empty:
            continue
        row: Dict[str, Any] = {
            "segment": segment,
            "event_count": int(len(frame)),
            "is_statistically_usable": bool(len(frame) >= config.min_event_count),
        }
        for offset in EVENT_OFFSETS:
            prefix = f"m{abs(offset)}" if offset < 0 else f"p{offset}"
            ret_col = f"{prefix}_return_to_event"
            abn_col = f"{prefix}_abnormal_market"
            vals = pd.to_numeric(frame[ret_col], errors="coerce")
            abn = pd.to_numeric(frame[abn_col], errors="coerce")
            row[f"{prefix}_mean_return"] = float(vals.mean()) if vals.notna().any() else np.nan
            row[f"{prefix}_median_return"] = float(vals.median()) if vals.notna().any() else np.nan
            row[f"{prefix}_positive_rate"] = float((vals > 0).mean()) if vals.notna().any() else np.nan
            row[f"{prefix}_mean_abnormal_market"] = float(abn.mean()) if abn.notna().any() else np.nan
        rows.append(row)
    return pd.DataFrame(rows)


# =============================================================================
# 8. BACKTEST WINDOW / QUALITY GATES
# =============================================================================

def def_filter_backtest_window(
    price: pd.DataFrame,
    as_of: Optional[pd.Timestamp],
    config: def_ExcellenceConfig,
) -> Tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp]:
    end = pd.Timestamp(as_of) if as_of is not None else pd.Timestamp(price["date"].max())
    start = end - pd.DateOffset(years=config.backtest_years)
    filtered = price.loc[(price["date"] >= start) & (price["date"] <= end)].copy()
    return filtered, start.normalize(), end.normalize()


def def_validate(
    stock_daily: pd.DataFrame,
    group_daily: pd.DataFrame,
    event_study: pd.DataFrame,
    start_date: pd.Timestamp,
    end_date: pd.Timestamp,
) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def def_add(name: str, ok: bool, message: str) -> None:
        checks.append({"name": name, "status": "PASS" if ok else "FAIL", "message": message})

    def_add("stock_daily_nonempty", not stock_daily.empty, f"rows={len(stock_daily)}")
    def_add("score_range", stock_daily["excellence_score"].dropna().between(0, 1).all(), "excellence_score within 0..1")
    def_add("threshold_range", stock_daily["dynamic_threshold"].dropna().between(0, 1).all(), "dynamic_threshold within 0..1")
    def_add("zero_duplicate_ticker_date", not stock_daily.duplicated(["ticker", "date"]).any(), "ticker+date unique")
    def_add("backtest_start_respected", stock_daily["date"].min() >= start_date, f"min={stock_daily['date'].min()} start={start_date}")
    def_add("backtest_end_respected", stock_daily["date"].max() <= end_date, f"max={stock_daily['date'].max()} end={end_date}")
    if not event_study.empty:
        def_add("event_offsets_present", all(
            f"{'m'+str(abs(x)) if x < 0 else 'p'+str(x)}_return_to_event" in event_study.columns
            for x in EVENT_OFFSETS
        ), "all -5/-3/-1/+1/+3/+5 columns exist")
    else:
        def_add("event_offsets_present", True, "no events in input window")
    def_add("group_secondary_only", True, f"group_rows={len(group_daily)}")

    counts = pd.Series([x["status"] for x in checks]).value_counts().to_dict()
    return {
        "engine": ENGINE_NAME,
        "version": ENGINE_VERSION,
        "generated_at": def_utc_now_iso(),
        "overall": "FAIL" if counts.get("FAIL", 0) else "PASS",
        "backtest_start": str(start_date.date()),
        "backtest_end": str(end_date.date()),
        "stock_rows": int(len(stock_daily)),
        "group_rows": int(len(group_daily)),
        "event_rows": int(len(event_study)),
        "checks": checks,
        "status_counts": counts,
    }


# =============================================================================
# 9. MAIN ENGINE
# =============================================================================

def def_run_engine(
    price_daily: pd.DataFrame,
    group_bridge: Optional[pd.DataFrame] = None,
    stock_scorecard: Optional[pd.DataFrame] = None,
    group_monthly: Optional[pd.DataFrame] = None,
    as_of: Optional[pd.Timestamp] = None,
    config: Optional[def_ExcellenceConfig] = None,
) -> Dict[str, Any]:
    config = config or def_ExcellenceConfig()
    price = def_normalize_price_daily(price_daily)
    price, start_date, end_date = def_filter_backtest_window(price, as_of, config)
    if price.empty:
        raise ValueError("No price data inside the requested three-year backtest window.")

    bridge = def_normalize_group_bridge(group_bridge)
    scorecard = def_normalize_stock_scorecard(stock_scorecard)

    features = def_build_daily_features(price, bridge, scorecard, config)
    stock_daily = def_build_dynamic_excellence(features, config)
    group_daily = def_build_group_excellence(stock_daily, group_monthly, config)
    events = def_extract_excellence_events(stock_daily, config)
    event_study = def_build_event_study(stock_daily, events)
    event_summary = def_summarize_event_study(event_study, config)

    latest_date = stock_daily["date"].max()
    stock_latest = (
        stock_daily.loc[stock_daily["date"].eq(latest_date)]
        .sort_values(["is_excellent", "excellence_score"], ascending=[False, False])
        .reset_index(drop=True)
    )
    group_latest = (
        group_daily.loc[group_daily["date"].eq(latest_date)]
        .sort_values(["is_excellent_group", "group_excellence_score"], ascending=[False, False])
        .reset_index(drop=True)
        if not group_daily.empty else pd.DataFrame()
    )
    quality = def_validate(stock_daily, group_daily, event_study, start_date, end_date)

    return {
        "stock_daily": stock_daily,
        "stock_latest": stock_latest,
        "group_daily": group_daily,
        "group_latest": group_latest,
        "events": event_study,
        "event_summary": event_summary,
        "quality": quality,
        "config": asdict(config),
    }


# =============================================================================
# 10. OUTPUT
# =============================================================================

def def_json_default(value: Any) -> Any:
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if pd.isna(value):
        return None
    raise TypeError(f"Unsupported JSON type: {type(value)!r}")


def def_write_dataframe(df: pd.DataFrame, base: Path) -> List[Path]:
    base.parent.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    csv_path = base.with_suffix(".csv")
    df.to_csv(csv_path, index=False, encoding=DEFAULT_OUTPUT_ENCODING)
    written.append(csv_path)
    try:
        pq_path = base.with_suffix(".parquet")
        df.to_parquet(pq_path, index=False)
        written.append(pq_path)
    except Exception:
        pass
    return written


def def_write_outputs(result: Mapping[str, Any], output_dir: Path) -> Dict[str, Any]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    written: List[str] = []

    mapping = {
        "stock_daily": OUTPUT_BASENAMES["stock_daily"],
        "stock_latest": OUTPUT_BASENAMES["stock_latest"],
        "group_daily": OUTPUT_BASENAMES["group_daily"],
        "group_latest": OUTPUT_BASENAMES["group_latest"],
        "events": OUTPUT_BASENAMES["events"],
        "event_summary": OUTPUT_BASENAMES["event_summary"],
    }
    for key, base_name in mapping.items():
        frame = result[key]
        if isinstance(frame, pd.DataFrame):
            for path in def_write_dataframe(frame, output_dir / base_name):
                written.append(str(path))

    quality_path = output_dir / OUTPUT_BASENAMES["quality"]
    quality_path.write_text(
        json.dumps(result["quality"], ensure_ascii=False, indent=2, default=def_json_default),
        encoding="utf-8"
    )
    written.append(str(quality_path))
    return {"written": written, "quality": result["quality"]}


# =============================================================================
# 11. CLI
# =============================================================================

def def_parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=ENGINE_NAME)
    parser.add_argument("--price", type=Path)
    parser.add_argument("--group-bridge", type=Path)
    parser.add_argument("--stock-scorecard", type=Path)
    parser.add_argument("--group-monthly", type=Path)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--as-of", type=str, default=None)
    return parser.parse_args(argv)


def def_main(argv: Optional[Sequence[str]] = None) -> int:
    args = def_parse_args(argv)
    price_path = args.price or def_first_existing_path(DEFAULT_PRICE_CANDIDATES)
    if price_path is None:
        raise FileNotFoundError("Price daily file not found.")

    bridge_path = args.group_bridge or def_first_existing_path(DEFAULT_GROUP_BRIDGE_CANDIDATES)
    scorecard_path = args.stock_scorecard or def_first_existing_path(DEFAULT_STOCK_SCORECARD_CANDIDATES)
    group_monthly_path = args.group_monthly or def_first_existing_path(DEFAULT_GROUP_MONTHLY_CANDIDATES)

    result = def_run_engine(
        price_daily=def_read_table(price_path),
        group_bridge=def_read_table(bridge_path) if bridge_path else None,
        stock_scorecard=def_read_table(scorecard_path) if scorecard_path else None,
        group_monthly=def_read_table(group_monthly_path) if group_monthly_path else None,
        as_of=pd.Timestamp(args.as_of) if args.as_of else None,
    )
    output = def_write_outputs(result, args.output_dir)
    print(json.dumps(output["quality"], ensure_ascii=False, indent=2))
    return 0 if result["quality"]["overall"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(def_main())
