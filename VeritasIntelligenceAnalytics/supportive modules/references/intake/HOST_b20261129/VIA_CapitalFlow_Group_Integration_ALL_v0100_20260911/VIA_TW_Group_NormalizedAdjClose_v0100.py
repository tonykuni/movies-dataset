"""VIA 台股族群個股 Normalized Adjusted Close 引擎 v0.1.0。

將不同名目價格、不同波動與不同入組日期的股票轉為可比指標；
分析報酬不補值，族群指數以 Point-in-Time 成分的每日報酬鏈結。
"""

# =============================================================================
# def 00_PARAMETERS · 所有可調參數集中於頂部
# =============================================================================

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional, Sequence

import numpy as np
import pandas as pd


ENGINE_ID = "VIA_TW_GROUP_NORMALIZED_ADJ_CLOSE"
ENGINE_VERSION = "0.1.0"

DEFAULT_START_DATE = "2023-01-02"
DEFAULT_END_DATE: Optional[str] = None
DEFAULT_BASE_VALUE = 100.0
DEFAULT_POSITION_LOOKBACK_DAYS = 252
DEFAULT_POSITION_MIN_PERIODS = 60
DEFAULT_VOLATILITY_LOOKBACK_DAYS = 60
DEFAULT_VOLATILITY_MIN_PERIODS = 20
DEFAULT_MIN_GROUP_MEMBERS = 2
DEFAULT_MIN_LEAVE_ONE_OUT_PEERS = 1
DEFAULT_WEIGHT_METHOD = "EQUAL"
DEFAULT_OUTPUT_ENCODING = "utf-8-sig"

DATE_COLUMN = "date"
TICKER_COLUMN = "ticker"
GROUP_COLUMN = "group"
PRICE_COLUMN = "adj_close"
ELIGIBLE_COLUMN = "is_eligible"
WEIGHT_COLUMN = "member_weight"


# =============================================================================
# def 01_CONFIG
# =============================================================================

@dataclass(frozen=True)
class def_NormalizedAdjCloseConfig:
    start_date: str = DEFAULT_START_DATE
    end_date: Optional[str] = DEFAULT_END_DATE
    base_value: float = DEFAULT_BASE_VALUE
    position_lookback_days: int = DEFAULT_POSITION_LOOKBACK_DAYS
    position_min_periods: int = DEFAULT_POSITION_MIN_PERIODS
    volatility_lookback_days: int = DEFAULT_VOLATILITY_LOOKBACK_DAYS
    volatility_min_periods: int = DEFAULT_VOLATILITY_MIN_PERIODS
    minimum_group_members: int = DEFAULT_MIN_GROUP_MEMBERS
    minimum_leave_one_out_peers: int = DEFAULT_MIN_LEAVE_ONE_OUT_PEERS
    weight_method: str = DEFAULT_WEIGHT_METHOD


def def_validate_config(config: def_NormalizedAdjCloseConfig) -> None:
    start = pd.Timestamp(config.start_date)
    if pd.isna(start):
        raise ValueError("start_date 無法解析")
    if config.end_date is not None and pd.Timestamp(config.end_date) < start:
        raise ValueError("end_date 不得早於 start_date")
    if config.base_value <= 0:
        raise ValueError("base_value 必須大於 0")
    if config.position_min_periods > config.position_lookback_days:
        raise ValueError("position_min_periods 不得大於 position_lookback_days")
    if config.volatility_min_periods > config.volatility_lookback_days:
        raise ValueError("volatility_min_periods 不得大於 volatility_lookback_days")
    if config.minimum_group_members < 1:
        raise ValueError("minimum_group_members 必須至少為 1")
    if config.minimum_leave_one_out_peers < 1:
        raise ValueError("minimum_leave_one_out_peers 必須至少為 1")
    if config.weight_method not in {"EQUAL", "LAGGED_INPUT"}:
        raise ValueError("weight_method 僅支援 EQUAL 或 LAGGED_INPUT")


# =============================================================================
# def 02_INPUT_AND_POINT_IN_TIME_RETURN
# =============================================================================

def def_prepare_stock_panel(frame: pd.DataFrame) -> pd.DataFrame:
    required = {DATE_COLUMN, TICKER_COLUMN, GROUP_COLUMN, PRICE_COLUMN}
    missing = required.difference(frame.columns)
    if missing:
        raise KeyError(f"價格資料缺少欄位：{sorted(missing)}")

    output = frame.copy()
    output[DATE_COLUMN] = pd.to_datetime(output[DATE_COLUMN], errors="coerce")
    output[TICKER_COLUMN] = output[TICKER_COLUMN].astype(str).str.strip().str.upper()
    output[GROUP_COLUMN] = output[GROUP_COLUMN].astype(str).str.strip()
    output[PRICE_COLUMN] = pd.to_numeric(output[PRICE_COLUMN], errors="coerce")
    output[PRICE_COLUMN] = output[PRICE_COLUMN].where(output[PRICE_COLUMN].gt(0))

    if ELIGIBLE_COLUMN not in output.columns:
        output[ELIGIBLE_COLUMN] = True
        universe_state = "OBSERVED_UNIVERSE_ONLY"
    else:
        output[ELIGIBLE_COLUMN] = output[ELIGIBLE_COLUMN].astype("boolean").fillna(False).astype(bool)
        universe_state = "POINT_IN_TIME_ELIGIBILITY_PROVIDED"

    if WEIGHT_COLUMN not in output.columns:
        output[WEIGHT_COLUMN] = 1.0
    else:
        output[WEIGHT_COLUMN] = pd.to_numeric(output[WEIGHT_COLUMN], errors="coerce")
        output[WEIGHT_COLUMN] = output[WEIGHT_COLUMN].where(output[WEIGHT_COLUMN].gt(0))

    output = output.dropna(subset=[DATE_COLUMN, TICKER_COLUMN, GROUP_COLUMN])
    if output.duplicated([DATE_COLUMN, TICKER_COLUMN]).any():
        raise ValueError("價格資料存在重複 date+ticker，不可任意保留其中一筆")

    output = output.sort_values([TICKER_COLUMN, DATE_COLUMN]).reset_index(drop=True)
    trading_dates = pd.Index(sorted(output[DATE_COLUMN].dropna().unique()))
    previous_date_map = pd.Series(trading_dates).shift(1)
    previous_date_lookup = dict(zip(trading_dates, previous_date_map))

    grouped = output.groupby(TICKER_COLUMN, sort=False)
    output["previous_stock_date"] = grouped[DATE_COLUMN].shift(1)
    output["expected_previous_trade_date"] = output[DATE_COLUMN].map(previous_date_lookup)
    output["previous_adj_close"] = grouped[PRICE_COLUMN].shift(1)
    output["previous_is_eligible"] = (
        grouped[ELIGIBLE_COLUMN].shift(1).astype("boolean").fillna(False).astype(bool)
    )
    output["previous_group"] = grouped[GROUP_COLUMN].shift(1)
    output["is_consecutive_observation"] = output["previous_stock_date"].eq(
        output["expected_previous_trade_date"]
    )
    output["same_membership_episode"] = (
        output[ELIGIBLE_COLUMN]
        & output["previous_is_eligible"]
        & output[GROUP_COLUMN].eq(output["previous_group"])
        & output["is_consecutive_observation"]
    )
    valid_return = (
        output["same_membership_episode"]
        & output[PRICE_COLUMN].notna()
        & output["previous_adj_close"].notna()
    )
    output["stock_simple_return"] = (
        output[PRICE_COLUMN] / output["previous_adj_close"] - 1.0
    ).where(valid_return)
    output["stock_log_return"] = np.log1p(output["stock_simple_return"])

    new_episode = (
        ~output[ELIGIBLE_COLUMN]
        | ~output["previous_is_eligible"]
        | output[GROUP_COLUMN].ne(output["previous_group"])
        | ~output["is_consecutive_observation"]
    )
    output["membership_episode"] = new_episode.groupby(output[TICKER_COLUMN]).cumsum().astype(int)
    output.attrs["universe_state"] = universe_state
    return output


# =============================================================================
# def 03_BASE_100_AND_OWN_HISTORY_POSITION
# =============================================================================

def def_attach_base100_price(
    panel: pd.DataFrame,
    config: def_NormalizedAdjCloseConfig,
) -> pd.DataFrame:
    output = panel.copy()
    start = pd.Timestamp(config.start_date)
    end = pd.Timestamp(config.end_date) if config.end_date is not None else None
    base_candidates = output.loc[
        output[ELIGIBLE_COLUMN]
        & output[PRICE_COLUMN].notna()
        & output[DATE_COLUMN].ge(start)
        & (output[DATE_COLUMN].le(end) if end is not None else True)
    ]
    bases = (
        base_candidates.sort_values([TICKER_COLUMN, DATE_COLUMN])
        .groupby(TICKER_COLUMN, as_index=False)
        .first()[[TICKER_COLUMN, DATE_COLUMN, PRICE_COLUMN]]
        .rename(columns={DATE_COLUMN: "normalization_base_date", PRICE_COLUMN: "normalization_base_adj_close"})
    )
    output = output.merge(bases, on=TICKER_COLUMN, how="left", validate="many_to_one")
    after_base = output[DATE_COLUMN].ge(output["normalization_base_date"])
    output["norm_adj_close_base100"] = (
        config.base_value * output[PRICE_COLUMN] / output["normalization_base_adj_close"]
    ).where(output[ELIGIBLE_COLUMN] & after_base)
    return output


def def_last_value_percentile(values: np.ndarray) -> float:
    current = values[-1]
    history = values[:-1]
    history = history[np.isfinite(history)]
    if not np.isfinite(current) or history.size == 0:
        return np.nan
    return float(np.mean(history <= current))


def def_rolling_mad(values: pd.Series, window: int, min_periods: int) -> pd.Series:
    return values.rolling(window, min_periods=min_periods).apply(
        lambda array: float(np.median(np.abs(array - np.median(array)))),
        raw=True,
    )


def def_attach_own_history_metrics(
    panel: pd.DataFrame,
    config: def_NormalizedAdjCloseConfig,
) -> pd.DataFrame:
    pieces: list[pd.DataFrame] = []
    for _, ticker_frame in panel.groupby(TICKER_COLUMN, sort=False):
        output = ticker_frame.sort_values(DATE_COLUMN).copy()
        log_price = np.log(output[PRICE_COLUMN])
        past_price_median = log_price.rolling(
            config.position_lookback_days,
            min_periods=config.position_min_periods,
        ).median().shift(1)
        past_price_mad = def_rolling_mad(
            log_price,
            config.position_lookback_days,
            config.position_min_periods,
        ).shift(1)
        output["price_level_robust_z"] = (
            (log_price - past_price_median) / (1.4826 * past_price_mad.replace(0.0, np.nan))
        )
        output["price_position_percentile"] = log_price.rolling(
            config.position_lookback_days + 1,
            min_periods=config.position_min_periods + 1,
        ).apply(def_last_value_percentile, raw=True)
        rolling_high = output[PRICE_COLUMN].rolling(
            config.position_lookback_days,
            min_periods=config.position_min_periods,
        ).max()
        output["drawdown_from_rolling_high"] = output[PRICE_COLUMN] / rolling_high - 1.0

        returns = output["stock_log_return"]
        past_return_median = returns.rolling(
            config.volatility_lookback_days,
            min_periods=config.volatility_min_periods,
        ).median().shift(1)
        past_return_mad = def_rolling_mad(
            returns,
            config.volatility_lookback_days,
            config.volatility_min_periods,
        ).shift(1)
        output["return_center_t_minus_1"] = past_return_median
        output["return_robust_vol_t_minus_1"] = 1.4826 * past_return_mad
        output["return_robust_z"] = (
            (returns - past_return_median)
            / output["return_robust_vol_t_minus_1"].replace(0.0, np.nan)
        )
        pieces.append(output)
    return pd.concat(pieces, ignore_index=True) if pieces else panel.copy()


# =============================================================================
# def 04_GROUP_CHAIN_INDEX_AND_LEAVE_ONE_OUT_RELATIVE_PRICE
# =============================================================================

def def_chain_simple_returns(values: pd.Series, base_value: float) -> pd.Series:
    chained: list[float] = []
    current = float(base_value)
    for position, value in enumerate(values):
        if position == 0:
            chained.append(current)
        elif pd.isna(value) or float(value) <= -1.0:
            chained.append(np.nan)
        else:
            current *= 1.0 + float(value)
            chained.append(current)
    return pd.Series(chained, index=values.index, dtype=float)


def def_chain_log_relative_returns(values: pd.Series, base_value: float) -> pd.Series:
    chained: list[float] = []
    cumulative = 0.0
    for position, value in enumerate(values):
        if position == 0:
            chained.append(float(base_value))
        elif pd.isna(value):
            chained.append(np.nan)
        else:
            cumulative += float(value)
            chained.append(float(base_value) * float(np.exp(cumulative)))
    return pd.Series(chained, index=values.index, dtype=float)


def def_attach_effective_weights(
    panel: pd.DataFrame,
    config: def_NormalizedAdjCloseConfig,
) -> pd.DataFrame:
    output = panel.copy()
    if config.weight_method == "EQUAL":
        output["effective_weight_t_minus_1"] = 1.0
    else:
        output["effective_weight_t_minus_1"] = output.groupby(TICKER_COLUMN)[WEIGHT_COLUMN].shift(1)
    output["effective_weight_t_minus_1"] = output["effective_weight_t_minus_1"].where(
        output["stock_simple_return"].notna() & output[ELIGIBLE_COLUMN]
    )
    output["weighted_stock_return"] = (
        output["effective_weight_t_minus_1"] * output["stock_simple_return"]
    )
    return output


def def_build_group_chain_index(
    panel: pd.DataFrame,
    config: def_NormalizedAdjCloseConfig,
) -> pd.DataFrame:
    keys = panel.loc[panel[ELIGIBLE_COLUMN], [DATE_COLUMN, GROUP_COLUMN]].drop_duplicates()
    valid = panel.loc[
        panel[ELIGIBLE_COLUMN]
        & panel["stock_simple_return"].notna()
        & panel["effective_weight_t_minus_1"].notna()
    ].copy()
    aggregates = valid.groupby([DATE_COLUMN, GROUP_COLUMN], as_index=False).agg(
        group_weight_sum=("effective_weight_t_minus_1", "sum"),
        group_weighted_return_sum=("weighted_stock_return", "sum"),
        group_return_member_count=(TICKER_COLUMN, "nunique"),
        group_up_count=("stock_simple_return", lambda values: int(values.gt(0).sum())),
        group_down_count=("stock_simple_return", lambda values: int(values.lt(0).sum())),
    )
    output = keys.merge(aggregates, on=[DATE_COLUMN, GROUP_COLUMN], how="left", validate="one_to_one")
    output["group_simple_return"] = (
        output["group_weighted_return_sum"] / output["group_weight_sum"]
    ).where(output["group_return_member_count"].ge(config.minimum_group_members))
    denominator = output["group_return_member_count"].replace(0, np.nan)
    output["group_up_share"] = output["group_up_count"] / denominator
    output["group_down_share"] = output["group_down_count"] / denominator
    output = output.sort_values([GROUP_COLUMN, DATE_COLUMN]).reset_index(drop=True)
    output["group_chain_index100"] = output.groupby(GROUP_COLUMN, group_keys=False)[
        "group_simple_return"
    ].apply(lambda values: def_chain_simple_returns(values, config.base_value))
    return output


def def_attach_leave_one_out_relative_path(
    panel: pd.DataFrame,
    group_index: pd.DataFrame,
    config: def_NormalizedAdjCloseConfig,
) -> pd.DataFrame:
    totals = group_index[
        [
            DATE_COLUMN,
            GROUP_COLUMN,
            "group_weight_sum",
            "group_weighted_return_sum",
            "group_return_member_count",
            "group_simple_return",
            "group_chain_index100",
        ]
    ]
    output = panel.merge(totals, on=[DATE_COLUMN, GROUP_COLUMN], how="left", validate="many_to_one")
    peer_weight = output["group_weight_sum"] - output["effective_weight_t_minus_1"]
    peer_weighted_return = output["group_weighted_return_sum"] - output["weighted_stock_return"]
    peer_count = output["group_return_member_count"] - output["stock_simple_return"].notna().astype(int)
    output["group_loo_simple_return"] = (peer_weighted_return / peer_weight).where(
        peer_weight.gt(0) & peer_count.ge(config.minimum_leave_one_out_peers)
    )
    valid_relative = output["stock_simple_return"].notna() & output["group_loo_simple_return"].notna()
    output["relative_log_return_vs_group_loo"] = (
        output["stock_log_return"] - np.log1p(output["group_loo_simple_return"])
    ).where(valid_relative)
    output = output.sort_values([TICKER_COLUMN, DATE_COLUMN]).reset_index(drop=True)
    episode_keys = [TICKER_COLUMN, GROUP_COLUMN, "membership_episode"]
    output["relative_nav100_vs_group_loo"] = output.groupby(episode_keys, group_keys=False)[
        "relative_log_return_vs_group_loo"
    ].apply(lambda values: def_chain_log_relative_returns(values, config.base_value))
    output["risk_normalized_score"] = output.groupby(episode_keys)["return_robust_z"].cumsum()
    output["risk_normalized_score"] = output["risk_normalized_score"].where(
        output["return_robust_z"].notna()
    )
    return output


# =============================================================================
# def 05_RUN_AND_QUALITY
# =============================================================================

def def_filter_output_period(
    frame: pd.DataFrame,
    config: def_NormalizedAdjCloseConfig,
) -> pd.DataFrame:
    mask = frame[DATE_COLUMN].ge(pd.Timestamp(config.start_date))
    if config.end_date is not None:
        mask &= frame[DATE_COLUMN].le(pd.Timestamp(config.end_date))
    return frame.loc[mask].reset_index(drop=True)


def def_build_quality_report(
    panel: pd.DataFrame,
    group_index: pd.DataFrame,
    universe_state: str,
    config: def_NormalizedAdjCloseConfig,
) -> dict[str, object]:
    eligible = panel[ELIGIBLE_COLUMN]
    valid_price = panel[PRICE_COLUMN].notna()
    return {
        "engine_id": ENGINE_ID,
        "engine_version": ENGINE_VERSION,
        "status": "PASS" if not panel.empty and not group_index.empty else "FAIL_CLOSED",
        "universe_state": universe_state,
        "effective_start_date": config.start_date,
        "effective_end_date": config.end_date or "LATEST_AVAILABLE",
        "price_basis": "ADJUSTED_CLOSE_ONLY",
        "base100_semantics": "DISPLAY_COMPARABILITY_NOT_RISK_ADJUSTMENT",
        "group_index_semantics": "PIT_DAILY_RETURN_CHAIN_NOT_AVERAGE_NOMINAL_PRICE",
        "analytical_missing_price_policy": "NA_NEVER_FORWARD_FILL",
        "eligible_price_coverage": (
            float(valid_price.loc[eligible].mean()) if bool(eligible.any()) else None
        ),
        "stock_rows": int(len(panel)),
        "group_date_rows": int(len(group_index)),
        "config": asdict(config),
    }


def def_run_normalized_adj_close(
    stock_prices: pd.DataFrame,
    config: Optional[def_NormalizedAdjCloseConfig] = None,
) -> dict[str, object]:
    active_config = config or def_NormalizedAdjCloseConfig()
    def_validate_config(active_config)
    prepared = def_prepare_stock_panel(stock_prices)
    universe_state = str(prepared.attrs.get("universe_state", "UNKNOWN"))
    normalized = def_attach_base100_price(prepared, active_config)
    normalized = def_attach_own_history_metrics(normalized, active_config)
    normalized = def_attach_effective_weights(normalized, active_config)
    group_all = def_build_group_chain_index(normalized, active_config)
    panel_all = def_attach_leave_one_out_relative_path(normalized, group_all, active_config)
    panel = def_filter_output_period(panel_all, active_config)
    group_index = def_filter_output_period(group_all, active_config)
    quality = def_build_quality_report(panel, group_index, universe_state, active_config)
    return {"stock_panel": panel, "group_index": group_index, "quality": quality}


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
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--start-date", default=DEFAULT_START_DATE)
    parser.add_argument("--end-date", default=DEFAULT_END_DATE)
    parser.add_argument("--weight-method", choices=["EQUAL", "LAGGED_INPUT"], default=DEFAULT_WEIGHT_METHOD)
    return parser.parse_args(argv)


def def_main(argv: Optional[Sequence[str]] = None) -> int:
    arguments = def_parse_arguments(argv)
    config = def_NormalizedAdjCloseConfig(
        start_date=arguments.start_date,
        end_date=arguments.end_date,
        weight_method=arguments.weight_method,
    )
    result = def_run_normalized_adj_close(def_read_table(arguments.stock_prices), config)
    outputs = {
        "stock_panel": def_write_table_pair(
            result["stock_panel"],
            arguments.output_dir / "VIA_TW_GroupNormalizedAdjClose_StockDaily",
        ),
        "group_index": def_write_table_pair(
            result["group_index"],
            arguments.output_dir / "VIA_TW_GroupNormalizedAdjClose_GroupIndex",
        ),
    }
    quality_path = arguments.output_dir / "VIA_TW_GroupNormalizedAdjClose_Quality.json"
    quality_path.write_text(
        json.dumps({"quality": result["quality"], "outputs": outputs}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps({"quality": result["quality"], "outputs": outputs}, ensure_ascii=False, indent=2))
    return 0 if result["quality"]["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(def_main())
