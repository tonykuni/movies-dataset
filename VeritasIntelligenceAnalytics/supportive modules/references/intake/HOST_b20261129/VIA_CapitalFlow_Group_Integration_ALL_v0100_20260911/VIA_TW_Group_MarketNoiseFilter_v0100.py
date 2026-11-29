"""VIA 台股族群共同市場噪音過濾器 v0.1.0。

只為族群 correlation/PCA/CCF 產生乾淨報酬樣本；不刪除原始交易日、流量或 PnL。
"""

# =============================================================================
# def 00_PARAMETERS · 所有可調參數集中於頂部
# =============================================================================

from __future__ import annotations

import argparse
import json
import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
import pandas as pd


ENGINE_ID = "VIA_TW_GROUP_MARKET_NOISE_FILTER"
ENGINE_VERSION = "0.1.0"

DEFAULT_START_DATE = "2023-01-02"
DEFAULT_END_DATE: Optional[str] = None
DEFAULT_BETA_LOOKBACK_DAYS = 60
DEFAULT_BETA_MIN_PERIODS = 40
DEFAULT_CONSENSUS_LOOKBACK_DAYS = 252
DEFAULT_CONSENSUS_MIN_PERIODS = 60
DEFAULT_CONSENSUS_QUANTILE = 0.90
DEFAULT_CONSENSUS_FALLBACK = 0.80
DEFAULT_MIN_DIRECTIONAL_COVERAGE = 0.80
DEFAULT_MIN_GROUP_MEMBERS = 3
DEFAULT_OUTPUT_ENCODING = "utf-8-sig"

DATE_COLUMN = "date"
TICKER_COLUMN = "ticker"
PRICE_COLUMN = "adj_close"
ELIGIBLE_COLUMN = "is_eligible"
GROUP_COLUMN = "group"


# =============================================================================
# def 01_CONFIG
# =============================================================================

@dataclass(frozen=True)
class def_MarketNoiseConfig:
    start_date: str = DEFAULT_START_DATE
    end_date: Optional[str] = DEFAULT_END_DATE
    beta_lookback_days: int = DEFAULT_BETA_LOOKBACK_DAYS
    beta_min_periods: int = DEFAULT_BETA_MIN_PERIODS
    consensus_lookback_days: int = DEFAULT_CONSENSUS_LOOKBACK_DAYS
    consensus_min_periods: int = DEFAULT_CONSENSUS_MIN_PERIODS
    consensus_quantile: float = DEFAULT_CONSENSUS_QUANTILE
    consensus_fallback: float = DEFAULT_CONSENSUS_FALLBACK
    minimum_directional_coverage: float = DEFAULT_MIN_DIRECTIONAL_COVERAGE
    minimum_group_members: int = DEFAULT_MIN_GROUP_MEMBERS


# =============================================================================
# def 02_INPUT_NORMALIZATION
# =============================================================================

def def_validate_config(config: def_MarketNoiseConfig) -> None:
    if pd.Timestamp(config.start_date) is pd.NaT:
        raise ValueError("start_date 無法解析")
    if config.end_date is not None and pd.Timestamp(config.end_date) < pd.Timestamp(config.start_date):
        raise ValueError("end_date 不得早於 start_date")
    if not 0.50 <= config.consensus_quantile < 1.0:
        raise ValueError("consensus_quantile 必須介於 0.50 與 1.00 之間")
    if not 0.50 <= config.consensus_fallback <= 1.0:
        raise ValueError("consensus_fallback 必須介於 0.50 與 1.00 之間")
    if not 0.0 < config.minimum_directional_coverage <= 1.0:
        raise ValueError("minimum_directional_coverage 必須介於 0 與 1 之間")
    if config.beta_min_periods > config.beta_lookback_days:
        raise ValueError("beta_min_periods 不得大於 beta_lookback_days")


def def_prepare_stock_prices(frame: pd.DataFrame) -> pd.DataFrame:
    required = {DATE_COLUMN, TICKER_COLUMN, PRICE_COLUMN, GROUP_COLUMN}
    missing = required.difference(frame.columns)
    if missing:
        raise KeyError(f"個股價格缺少欄位：{sorted(missing)}")
    output = frame.copy()
    output[DATE_COLUMN] = pd.to_datetime(output[DATE_COLUMN], errors="coerce")
    output[TICKER_COLUMN] = output[TICKER_COLUMN].astype(str).str.strip()
    output[GROUP_COLUMN] = output[GROUP_COLUMN].astype(str).str.strip()
    output[PRICE_COLUMN] = pd.to_numeric(output[PRICE_COLUMN], errors="coerce")
    if ELIGIBLE_COLUMN not in output.columns:
        output[ELIGIBLE_COLUMN] = True
        universe_state = "OBSERVED_UNIVERSE_ONLY"
    else:
        output[ELIGIBLE_COLUMN] = output[ELIGIBLE_COLUMN].astype("boolean").fillna(False).astype(bool)
        universe_state = "POINT_IN_TIME_ELIGIBILITY_PROVIDED"
    output = output.dropna(subset=[DATE_COLUMN, TICKER_COLUMN, GROUP_COLUMN])
    if output.duplicated([DATE_COLUMN, TICKER_COLUMN]).any():
        raise ValueError("個股價格存在重複 date+ticker，不可任意保留其中一筆")
    output = output.sort_values([TICKER_COLUMN, DATE_COLUMN]).reset_index(drop=True)
    output["stock_return"] = output.groupby(TICKER_COLUMN)[PRICE_COLUMN].pct_change(fill_method=None)
    output.attrs["universe_state"] = universe_state
    return output


def def_prepare_market_prices(frame: pd.DataFrame) -> pd.DataFrame:
    required = {DATE_COLUMN, PRICE_COLUMN}
    missing = required.difference(frame.columns)
    if missing:
        raise KeyError(f"市場價格缺少欄位：{sorted(missing)}")
    output = frame[[DATE_COLUMN, PRICE_COLUMN]].copy()
    output[DATE_COLUMN] = pd.to_datetime(output[DATE_COLUMN], errors="coerce")
    output[PRICE_COLUMN] = pd.to_numeric(output[PRICE_COLUMN], errors="coerce")
    output = output.dropna(subset=[DATE_COLUMN]).sort_values(DATE_COLUMN)
    if output.duplicated(DATE_COLUMN).any():
        raise ValueError("市場價格存在重複日期")
    output = output.rename(columns={PRICE_COLUMN: "market_adj_close"})
    output["market_return"] = output["market_adj_close"].pct_change(fill_method=None)
    return output.reset_index(drop=True)


# =============================================================================
# def 03_GROUP_DIRECTIONAL_CONSENSUS
# =============================================================================

def def_past_only_quantile(
    values: pd.Series,
    lookback: int,
    min_periods: int,
    quantile: float,
    fallback: float,
) -> pd.Series:
    history_only = pd.to_numeric(values, errors="coerce").shift(1)
    dynamic = history_only.rolling(lookback, min_periods=min_periods).quantile(quantile)
    return dynamic.fillna(float(fallback))


def def_random_sign_expected_consensus(member_count: pd.Series) -> pd.Series:
    """以 Binomial(n, 0.5) 精確計算隨機正負號的期望多數比例。"""
    cache: dict[int, float] = {}

    def def_expected(n_value: object) -> float:
        n = int(n_value) if pd.notna(n_value) else 0
        if n <= 0:
            return np.nan
        if n not in cache:
            probabilities = np.array(
                [float(math.comb(n, k)) * (0.5 ** n) for k in range(n + 1)],
                dtype=float,
            )
            majorities = np.array([max(k, n - k) / n for k in range(n + 1)], dtype=float)
            cache[n] = float(np.sum(probabilities * majorities))
        return cache[n]

    return member_count.map(def_expected)


def def_compute_group_directional_consensus(
    beta_panel: pd.DataFrame,
    config: def_MarketNoiseConfig,
) -> pd.DataFrame:
    eligible = beta_panel.loc[beta_panel[ELIGIBLE_COLUMN]].copy()
    eligible["valid_return"] = eligible["beta_neutral_return"].notna()
    eligible["up"] = eligible["beta_neutral_return"].gt(0) & eligible["valid_return"]
    eligible["down"] = eligible["beta_neutral_return"].lt(0) & eligible["valid_return"]
    daily = eligible.groupby([DATE_COLUMN, GROUP_COLUMN], as_index=False).agg(
        eligible_count=(TICKER_COLUMN, "size"),
        valid_return_count=("valid_return", "sum"),
        up_count=("up", "sum"),
        down_count=("down", "sum"),
    )
    denominator = daily["valid_return_count"].replace(0, np.nan)
    daily["directional_coverage"] = daily["valid_return_count"] / daily["eligible_count"].replace(0, np.nan)
    daily["up_share"] = daily["up_count"] / denominator
    daily["down_share"] = daily["down_count"] / denominator
    daily["group_directional_consensus"] = daily[["up_share", "down_share"]].max(axis=1)
    daily["random_sign_expected_consensus"] = def_random_sign_expected_consensus(daily["valid_return_count"])
    daily["excess_directional_consensus"] = (
        daily["group_directional_consensus"] - daily["random_sign_expected_consensus"]
    )
    daily = daily.sort_values([GROUP_COLUMN, DATE_COLUMN]).reset_index(drop=True)
    daily["group_consensus_threshold"] = daily.groupby(GROUP_COLUMN, group_keys=False)[
        "group_directional_consensus"
    ].transform(
        lambda values: def_past_only_quantile(
            values,
            config.consensus_lookback_days,
            config.consensus_min_periods,
            config.consensus_quantile,
            config.consensus_fallback,
        )
    )
    daily["is_group_co_movement_day"] = (
        daily["eligible_count"].ge(config.minimum_group_members)
        &
        daily["directional_coverage"].ge(config.minimum_directional_coverage)
        & daily["group_directional_consensus"].ge(daily["group_consensus_threshold"])
    )
    return daily


# =============================================================================
# def 04_BETA_NEUTRAL_RESIDUALS
# =============================================================================

def def_residualize_one_ticker(frame: pd.DataFrame, config: def_MarketNoiseConfig) -> pd.DataFrame:
    output = frame.sort_values(DATE_COLUMN).copy()
    stock = output["stock_return"]
    market = output["market_return"]
    stock_mean = stock.rolling(config.beta_lookback_days, min_periods=config.beta_min_periods).mean().shift(1)
    market_mean = market.rolling(config.beta_lookback_days, min_periods=config.beta_min_periods).mean().shift(1)
    covariance = stock.rolling(config.beta_lookback_days, min_periods=config.beta_min_periods).cov(market).shift(1)
    variance = market.rolling(config.beta_lookback_days, min_periods=config.beta_min_periods).var().shift(1)
    output["market_beta_t_minus_1"] = covariance / variance.replace(0.0, np.nan)
    output["market_alpha_t_minus_1"] = stock_mean - output["market_beta_t_minus_1"] * market_mean
    output["beta_neutral_return"] = (
        stock - output["market_alpha_t_minus_1"] - output["market_beta_t_minus_1"] * market
    )
    return output


def def_compute_beta_neutral_panel(
    stock_returns: pd.DataFrame,
    market_returns: pd.DataFrame,
    config: def_MarketNoiseConfig,
) -> pd.DataFrame:
    merged = stock_returns.merge(
        market_returns[[DATE_COLUMN, "market_return"]],
        on=DATE_COLUMN,
        how="left",
        validate="many_to_one",
    )
    pieces = [def_residualize_one_ticker(group, config) for _, group in merged.groupby(TICKER_COLUMN, sort=False)]
    output = pd.concat(pieces, ignore_index=True) if pieces else merged.copy()
    return output.sort_values([DATE_COLUMN, TICKER_COLUMN]).reset_index(drop=True)


def def_attach_group_directional_evidence(
    beta_panel: pd.DataFrame,
    group_directional: pd.DataFrame,
) -> pd.DataFrame:
    output = beta_panel.merge(
        group_directional[
            [
                DATE_COLUMN,
                GROUP_COLUMN,
                "directional_coverage",
                "group_directional_consensus",
                "random_sign_expected_consensus",
                "excess_directional_consensus",
                "group_consensus_threshold",
                "is_group_co_movement_day",
            ]
        ],
        on=[DATE_COLUMN, GROUP_COLUMN],
        how="left",
        validate="many_to_one",
    )
    output["eligible_for_group_dependence"] = output[ELIGIBLE_COLUMN] & output["beta_neutral_return"].notna()
    output["dependence_return"] = output["beta_neutral_return"].where(output["eligible_for_group_dependence"])
    output["group_co_movement_event_return"] = output["beta_neutral_return"].where(
        output["is_group_co_movement_day"].fillna(False)
    )
    return output.sort_values([DATE_COLUMN, GROUP_COLUMN, TICKER_COLUMN]).reset_index(drop=True)


# =============================================================================
# def 05_RUN_AND_QUALITY
# =============================================================================

def def_filter_output_period(frame: pd.DataFrame, config: def_MarketNoiseConfig) -> pd.DataFrame:
    start = pd.Timestamp(config.start_date)
    mask = frame[DATE_COLUMN].ge(start)
    if config.end_date is not None:
        mask &= frame[DATE_COLUMN].le(pd.Timestamp(config.end_date))
    return frame.loc[mask].reset_index(drop=True)


def def_build_quality_report(
    panel: pd.DataFrame,
    group_directional: pd.DataFrame,
    universe_state: str,
    config: def_MarketNoiseConfig,
) -> dict:
    group_counts = group_directional.groupby(GROUP_COLUMN)["valid_return_count"].max()
    insufficient = group_counts.lt(config.minimum_group_members)
    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "status": "PASS" if not panel.empty and not group_directional.empty else "FAIL_CLOSED",
        "universe_state": universe_state,
        "default_start_date": DEFAULT_START_DATE,
        "effective_start_date": config.start_date,
        "effective_end_date": config.end_date or "LATEST_AVAILABLE",
        "group_co_movement_days": int(group_directional["is_group_co_movement_day"].sum()),
        "group_date_observations": int(len(group_directional)),
        "group_co_movement_ratio": float(group_directional["is_group_co_movement_day"].mean()) if len(group_directional) else None,
        "groups_below_minimum_members": int(insufficient.sum()),
        "insufficient_sample_code": (
            "GROUP_TOO_SMALL" if insufficient.any() else None
        ),
        "config": asdict(config),
    }


def def_run_market_noise_filter(
    stock_prices: pd.DataFrame,
    market_prices: pd.DataFrame,
    config: Optional[def_MarketNoiseConfig] = None,
) -> dict[str, object]:
    active_config = config or def_MarketNoiseConfig()
    def_validate_config(active_config)
    stocks = def_prepare_stock_prices(stock_prices)
    universe_state = str(stocks.attrs.get("universe_state", "UNKNOWN"))
    market = def_prepare_market_prices(market_prices)
    beta_panel_all = def_compute_beta_neutral_panel(stocks, market, active_config)
    directional_all = def_compute_group_directional_consensus(beta_panel_all, active_config)
    panel_all = def_attach_group_directional_evidence(beta_panel_all, directional_all)
    panel = def_filter_output_period(panel_all, active_config)
    group_directional = def_filter_output_period(directional_all, active_config)
    quality = def_build_quality_report(panel, group_directional, universe_state, active_config)
    return {"stock_panel": panel, "group_directional": group_directional, "quality": quality}


# =============================================================================
# def 06_IO_AND_CLI
# =============================================================================

def def_read_table(path: Path) -> pd.DataFrame:
    try:
        return pd.read_parquet(path)
    except Exception as parquet_error:
        try:
            return pd.read_csv(path, encoding=DEFAULT_OUTPUT_ENCODING, low_memory=False)
        except Exception as csv_error:
            raise RuntimeError(f"無法讀取 {path}: parquet={parquet_error}; csv={csv_error}") from csv_error


def def_write_table_pair(frame: pd.DataFrame, base_path: Path) -> dict[str, str]:
    base_path.parent.mkdir(parents=True, exist_ok=True)
    parquet_path = base_path
    csv_path = base_path.with_name(base_path.name + "_csv")
    frame.to_parquet(parquet_path, index=False)
    frame.to_csv(csv_path, index=False, encoding=DEFAULT_OUTPUT_ENCODING, date_format="%Y/%m/%d")
    return {"parquet": str(parquet_path), "csv": str(csv_path)}


def def_parse_arguments(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock-prices", type=Path, required=True)
    parser.add_argument("--market-prices", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start-date", default=DEFAULT_START_DATE)
    parser.add_argument("--end-date", default=DEFAULT_END_DATE)
    return parser.parse_args(argv)


def def_main(argv: Optional[Sequence[str]] = None) -> int:
    arguments = def_parse_arguments(argv)
    config = def_MarketNoiseConfig(start_date=arguments.start_date, end_date=arguments.end_date)
    result = def_run_market_noise_filter(
        def_read_table(arguments.stock_prices),
        def_read_table(arguments.market_prices),
        config,
    )
    outputs = {
        "stock_panel": def_write_table_pair(result["stock_panel"], arguments.output_dir / "VIA_TW_GroupNoiseFiltered_StockDaily"),
        "group_directional": def_write_table_pair(result["group_directional"], arguments.output_dir / "VIA_TW_GroupNoiseFiltered_GroupDirectional"),
    }
    quality_path = arguments.output_dir / "VIA_TW_GroupNoiseFiltered_Quality.json"
    quality_path.write_text(json.dumps({"quality": result["quality"], "outputs": outputs}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"quality": result["quality"], "outputs": outputs}, ensure_ascii=False, indent=2))
    return 0 if result["quality"]["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(def_main())
