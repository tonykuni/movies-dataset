from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

import numpy as np
import pandas as pd

try:
    from sklearn.covariance import LedoitWolf
except Exception:  # pragma: no cover - optional runtime fallback
    LedoitWolf = None


# =============================================================================
# 0. PARAMETERS · 所有可調參數集中於程式碼頂部；正式值以外部 SSOT 為準
# =============================================================================

ENGINE_NAME = "VIA Taiwan Stock Group Validation Engine"
ENGINE_CODE = "VIA_TW_GROUP_VALIDATION"
ENGINE_VERSION = "0.2.0"
SSOT_FILENAME = "VIA_Taiwan_Group_Validation_SSOT_v0200.json"
DEFAULT_SSOT_PATH = Path(__file__).with_name(SSOT_FILENAME)

DATE_COLUMN = "Date"
TICKER_COLUMN = "Ticker"
GROUP_COLUMN = "PrimaryFineGroup"
CATEGORY_COLUMN = "GroupCategory"
CONTROL_CATEGORY = "UNRELATED_CONTROL"

DEFAULT_PRIMARY_WINDOW = 60
DEFAULT_CCF_WINDOW = 120
DEFAULT_PRICE_FORWARD_FILL_LIMIT = 1
DEFAULT_OUTPUT_ENCODING = "utf-8-sig"
DEFAULT_FLOAT_TOLERANCE = 1e-12

GATE_PASS = "PASS"
GATE_HOLD = "HOLD"
GATE_FAIL = "FAIL"
GATE_BLOCKED = "BLOCKED_UPSTREAM"

RELEASE_PASS = "PASS"
RELEASE_HOLD_EMPTY = "HOLD_EMPTY"
RELEASE_FAIL_PARTIAL = "FAIL_PARTIAL"
RELEASE_FAIL_CLOSED = "FAIL_CLOSED"

CRITICAL_GATES = {
    "G01_IDENTITY",
    "G02_PRIMARY_UNIQUENESS",
    "G04_HISTORY_COVERAGE",
    "G05_GROUP_SIZE",
    "G06_PCA_COHESION",
    "G07_CCF_LAG",
    "G09_INDEX_INTEGRITY",
    "G10_FLOW_SEMANTICS",
    "G12_HOLDOUT",
    "G13_RECONCILIATION",
}


# =============================================================================
# 1. SSOT · 契約與雜湊
# =============================================================================

def load_ssot(path: str | Path = DEFAULT_SSOT_PATH) -> dict[str, Any]:
    ssot_path = Path(path)
    with ssot_path.open("r", encoding="utf-8") as handle:
        ssot = json.load(handle)
    validate_ssot(ssot)
    return ssot


def validate_ssot(ssot: Mapping[str, Any]) -> None:
    required_keys = {
        "schema_version",
        "engine",
        "classification_categories",
        "windows",
        "parameters",
        "raw_input_contract",
        "metric_families",
        "gates",
    }
    missing = sorted(required_keys.difference(ssot.keys()))
    if missing:
        raise ValueError(f"SSOT 缺少必要區段: {missing}")

    metric_ids = [item["id"] for item in ssot["metric_families"]]
    gate_ids = [item["id"] for item in ssot["gates"]]
    category_codes = [item["code"] for item in ssot["classification_categories"]]

    if len(metric_ids) != 28 or len(metric_ids) != len(set(metric_ids)):
        raise ValueError("SSOT 必須恰有 28 個不重複指標族")
    if len(gate_ids) != 13 or len(gate_ids) != len(set(gate_ids)):
        raise ValueError("SSOT 必須恰有 G01-G13 共 13 個不重複閘門")
    if len(category_codes) != 4 or CONTROL_CATEGORY not in category_codes:
        raise ValueError("SSOT 必須包含三個分析類別與一個 UNRELATED_CONTROL")


def canonical_json_hash(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def build_engine_identity(ssot: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "engine_name": ENGINE_NAME,
        "engine_code": ENGINE_CODE,
        "engine_version": ENGINE_VERSION,
        "schema_version": ssot["schema_version"],
        "ssot_sha256": canonical_json_hash(ssot),
    }


# =============================================================================
# 2. I/O · CSV／Parquet 與資料契約
# =============================================================================

def read_table(path: str | Path) -> pd.DataFrame:
    table_path = Path(path)
    suffix = table_path.suffix.lower()
    if suffix in {".parquet", ".pq"}:
        return pd.read_parquet(table_path)
    if suffix in {".csv", ".txt"}:
        return pd.read_csv(table_path, encoding="utf-8-sig")
    raise ValueError(f"不支援的輸入格式: {table_path}")


def write_table_pair(frame: pd.DataFrame, base_path: str | Path) -> dict[str, str]:
    base = Path(base_path)
    base.parent.mkdir(parents=True, exist_ok=True)
    csv_path = base.with_suffix(".csv")
    parquet_path = base.with_suffix(".parquet")
    frame.to_csv(csv_path, index=False, encoding=DEFAULT_OUTPUT_ENCODING)
    frame.to_parquet(parquet_path, index=False)
    return {"csv": str(csv_path), "parquet": str(parquet_path)}


def validate_input_contract(
    stock_frame: pd.DataFrame,
    market_frame: pd.DataFrame,
    ssot: Mapping[str, Any],
) -> dict[str, Any]:
    contract = ssot["raw_input_contract"]
    missing_stock = sorted(set(contract["stock_required_columns"]) - set(stock_frame.columns))
    missing_market = sorted(set(contract["market_required_columns"]) - set(market_frame.columns))
    return {
        "pass": not missing_stock and not missing_market,
        "missing_stock_columns": missing_stock,
        "missing_market_columns": missing_market,
    }


def normalize_dates(frame: pd.DataFrame, date_column: str = DATE_COLUMN) -> pd.DataFrame:
    if date_column not in frame.columns:
        raise KeyError(f"缺少日期欄位: {date_column}")
    normalized = frame.copy()
    normalized[date_column] = pd.to_datetime(normalized[date_column], errors="coerce")
    if normalized[date_column].isna().any():
        count = int(normalized[date_column].isna().sum())
        raise ValueError(f"日期解析失敗: {count} 列")
    return normalized.sort_values(date_column).reset_index(drop=True)


def ensure_numeric_columns(frame: pd.DataFrame, columns: Iterable[str]) -> pd.DataFrame:
    converted = frame.copy()
    for column in columns:
        if column in converted.columns:
            converted[column] = pd.to_numeric(converted[column], errors="coerce")
    return converted


# =============================================================================
# 3. 淨流動性與 28 指標族的底層欄位
# =============================================================================

def safe_divide(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    valid = denominator.notna() & (denominator.abs() > DEFAULT_FLOAT_TOLERANCE)
    result = pd.Series(np.nan, index=numerator.index, dtype=float)
    result.loc[valid] = numerator.loc[valid] / denominator.loc[valid]
    return result


def rolling_last_percentile(series: pd.Series, window: int, min_periods: int) -> pd.Series:
    def percentile_of_last(values: np.ndarray) -> float:
        clean = values[np.isfinite(values)]
        if clean.size == 0:
            return np.nan
        return float(np.mean(clean <= clean[-1]))

    return series.rolling(window=window, min_periods=min_periods).apply(
        percentile_of_last,
        raw=True,
    )


def rolling_z_score(series: pd.Series, window: int, min_periods: int) -> pd.Series:
    rolling_mean = series.rolling(window=window, min_periods=min_periods).mean()
    rolling_std = series.rolling(window=window, min_periods=min_periods).std(ddof=0)
    return safe_divide(series - rolling_mean, rolling_std)


def compute_non_day_trade_columns(stock_frame: pd.DataFrame) -> pd.DataFrame:
    output = stock_frame.copy()
    valid_volume = (
        output["Volume"].ge(0)
        & output["DayTrade_Volume"].ge(0)
        & output["DayTrade_Volume"].le(output["Volume"])
    )
    valid_turnover = (
        output["Turnover"].ge(0)
        & output["DayTrade_Turnover"].ge(0)
        & output["DayTrade_Turnover"].le(output["Turnover"])
    )
    output["DayTrade_Volume_Valid"] = valid_volume
    output["DayTrade_Turnover_Valid"] = valid_turnover
    output["NonDayTrade_Volume"] = (output["Volume"] - output["DayTrade_Volume"]).where(valid_volume)
    output["NonDayTrade_Turnover"] = (
        output["Turnover"] - output["DayTrade_Turnover"]
    ).where(valid_turnover)
    return output


def compute_market_denominator(market_frame: pd.DataFrame) -> pd.DataFrame:
    output = market_frame.copy()
    output["Market_NonDayTrade_Turnover_ExGiant"] = (
        output["TWSE_Turnover"]
        + output["TPEX_Turnover"]
        - output["TWSE_DayTrade_Turnover"]
        - output["TPEX_DayTrade_Turnover"]
        - output["ExcludedGiant_NonDayTrade_Turnover"]
    )
    output["Market_Denominator_Valid"] = output["Market_NonDayTrade_Turnover_ExGiant"].gt(0)
    output.loc[
        ~output["Market_Denominator_Valid"],
        "Market_NonDayTrade_Turnover_ExGiant",
    ] = np.nan
    return output


def compute_attention_features(
    stock_frame: pd.DataFrame,
    market_frame: pd.DataFrame,
    ssot: Mapping[str, Any],
) -> pd.DataFrame:
    parameters = ssot["parameters"]
    lookback = int(parameters["attention_score_lookback"])
    minimum_periods = max(5, min(20, lookback // 3))
    excluded = set(parameters["market_giant_exclusion_tickers"])

    stock = compute_non_day_trade_columns(stock_frame)
    market = compute_market_denominator(market_frame)
    merged = stock.merge(
        market[[DATE_COLUMN, "Market_NonDayTrade_Turnover_ExGiant", "Market_Denominator_Valid"]],
        on=DATE_COLUMN,
        how="left",
        validate="many_to_one",
    )
    eligible = ~merged[TICKER_COLUMN].astype(str).isin(excluded)
    merged["StockMarketShare"] = safe_divide(
        merged["NonDayTrade_Turnover"].where(eligible),
        merged["Market_NonDayTrade_Turnover_ExGiant"],
    )

    group_daily = (
        merged.loc[eligible]
        .groupby([DATE_COLUMN, GROUP_COLUMN], as_index=False, dropna=False)["NonDayTrade_Turnover"]
        .sum(min_count=1)
        .rename(columns={"NonDayTrade_Turnover": "GroupNonDayTradeTurnover"})
    )
    group_daily = group_daily.merge(
        market[[DATE_COLUMN, "Market_NonDayTrade_Turnover_ExGiant"]],
        on=DATE_COLUMN,
        how="left",
        validate="many_to_one",
    )
    group_daily["GroupMarketShare"] = safe_divide(
        group_daily["GroupNonDayTradeTurnover"],
        group_daily["Market_NonDayTrade_Turnover_ExGiant"],
    )
    group_daily = group_daily.sort_values([GROUP_COLUMN, DATE_COLUMN])
    group_daily["AttentionScore"] = group_daily.groupby(
        GROUP_COLUMN,
        group_keys=False,
    )["GroupMarketShare"].transform(
        lambda values: rolling_last_percentile(values, lookback, minimum_periods)
    )
    group_daily["AttentionChange"] = group_daily.groupby(GROUP_COLUMN)["GroupMarketShare"].diff()
    group_daily["AttentionZScore"] = group_daily.groupby(
        GROUP_COLUMN,
        group_keys=False,
    )["GroupMarketShare"].transform(
        lambda values: rolling_z_score(values, lookback, minimum_periods)
    )
    return merged.merge(
        group_daily[
            [
                DATE_COLUMN,
                GROUP_COLUMN,
                "GroupNonDayTradeTurnover",
                "GroupMarketShare",
                "AttentionScore",
                "AttentionChange",
                "AttentionZScore",
            ]
        ],
        on=[DATE_COLUMN, GROUP_COLUMN],
        how="left",
        validate="many_to_one",
    )


def compute_flow_proxies(stock_frame: pd.DataFrame) -> pd.DataFrame:
    output = stock_frame.sort_values([TICKER_COLUMN, DATE_COLUMN]).copy()
    output["ForeignNetValueProxy"] = output["Foreign_Net_Shares"] * output["Adj_Close"]
    output["InvestmentTrustNetValueProxy"] = (
        output["InvestmentTrust_Net_Shares"] * output["Adj_Close"]
    )
    output["DealerNetValueProxy"] = output["Dealer_Net_Shares"] * output["Adj_Close"]
    output["InstitutionalTotalNetValueProxy"] = output[
        ["ForeignNetValueProxy", "InvestmentTrustNetValueProxy", "DealerNetValueProxy"]
    ].sum(axis=1, min_count=3)
    output["MarginBalanceChange"] = output.groupby(TICKER_COLUMN)["Margin_Balance"].diff()
    output["ShortBalanceChange"] = output.groupby(TICKER_COLUMN)["Short_Balance"].diff()
    output["MarginCashFlowProxy"] = output["MarginBalanceChange"] * output["Adj_Close"]
    output["ShortCashFlowProxy"] = output["ShortBalanceChange"] * output["Adj_Close"]
    output["InstitutionalPlusMarginProxy"] = (
        output["InstitutionalTotalNetValueProxy"] + output["MarginCashFlowProxy"]
    )
    return output


def compute_group_metric_base(
    stock_frame: pd.DataFrame,
    market_frame: pd.DataFrame,
    ssot: Mapping[str, Any],
) -> pd.DataFrame:
    numeric_columns = [
        "Adj_Open",
        "Adj_Low",
        "Adj_High",
        "Adj_Close",
        "Volume",
        "Turnover",
        "DayTrade_Volume",
        "DayTrade_Turnover",
        "Foreign_Net_Shares",
        "InvestmentTrust_Net_Shares",
        "Dealer_Net_Shares",
        "Margin_Balance",
        "Short_Balance",
    ]
    stock = normalize_dates(stock_frame)
    market = normalize_dates(market_frame)
    stock = ensure_numeric_columns(stock, numeric_columns)
    attention = compute_attention_features(stock, market, ssot)
    return compute_flow_proxies(attention)


# =============================================================================
# 4. 去 Beta PCA、RMT 與有限樣本邊緣檢定
# =============================================================================

def winsorize_frame(frame: pd.DataFrame, lower: float, upper: float) -> pd.DataFrame:
    low = frame.quantile(lower)
    high = frame.quantile(upper)
    return frame.clip(lower=low, upper=high, axis=1)


def build_price_matrix(stock_frame: pd.DataFrame, group_name: str) -> pd.DataFrame:
    subset = stock_frame.loc[stock_frame[GROUP_COLUMN].eq(group_name)]
    matrix = subset.pivot_table(
        index=DATE_COLUMN,
        columns=TICKER_COLUMN,
        values="Adj_Close",
        aggfunc="last",
    ).sort_index()
    return matrix


def compute_beta_residuals(
    price_matrix: pd.DataFrame,
    market_prices: pd.Series,
    window: int,
    winsor_lower: float,
    winsor_upper: float,
) -> pd.DataFrame:
    stock_returns = np.log(price_matrix).diff()
    market_returns = np.log(market_prices.astype(float)).diff().rename("__MARKET__")
    aligned = stock_returns.join(market_returns, how="inner").dropna(how="any").tail(window)
    if aligned.empty or aligned.shape[0] <= aligned.shape[1]:
        return pd.DataFrame(index=aligned.index, columns=price_matrix.columns, dtype=float)

    market_vector = aligned["__MARKET__"].to_numpy(dtype=float)
    design = np.column_stack([np.ones_like(market_vector), market_vector])
    residuals: dict[str, np.ndarray] = {}
    for ticker in price_matrix.columns:
        response = aligned[ticker].to_numpy(dtype=float)
        coefficients, *_ = np.linalg.lstsq(design, response, rcond=None)
        residuals[str(ticker)] = response - design @ coefficients
    residual_frame = pd.DataFrame(residuals, index=aligned.index)
    return winsorize_frame(residual_frame, winsor_lower, winsor_upper)


def covariance_to_correlation(covariance: np.ndarray) -> np.ndarray:
    diagonal = np.sqrt(np.clip(np.diag(covariance), DEFAULT_FLOAT_TOLERANCE, None))
    scale = np.outer(diagonal, diagonal)
    correlation = covariance / scale
    correlation = np.clip(correlation, -1.0, 1.0)
    np.fill_diagonal(correlation, 1.0)
    return correlation


def robust_correlation_matrix(values: np.ndarray, use_shrinkage: bool = True) -> np.ndarray:
    array = np.asarray(values, dtype=float)
    if array.ndim != 2 or array.shape[0] <= array.shape[1]:
        raise ValueError("相關矩陣需要 T>N 的二維完整樣本")
    standardized = (array - array.mean(axis=0)) / array.std(axis=0, ddof=0)
    if not np.isfinite(standardized).all():
        raise ValueError("標準化後含非有限值；可能有零變異成分股")
    if use_shrinkage and LedoitWolf is not None:
        covariance = LedoitWolf(assume_centered=True).fit(standardized).covariance_
        return covariance_to_correlation(covariance)
    return np.corrcoef(standardized, rowvar=False)


def sorted_eigenvalues(correlation: np.ndarray) -> np.ndarray:
    values = np.linalg.eigvalsh(correlation)
    return np.sort(values)[::-1]


def rmt_bounds(n_features: int, n_observations: int, sigma2: float = 1.0) -> tuple[float, float]:
    if n_features <= 0 or n_observations <= n_features:
        raise ValueError("RMT 需要 N>0 且 T>N")
    q = n_features / n_observations
    root_q = math.sqrt(q)
    return sigma2 * (1.0 - root_q) ** 2, sigma2 * (1.0 + root_q) ** 2


def tracy_widom_statistic(lambda_max_normalized: float, n_features: int, n_observations: int) -> float:
    if n_features <= 0 or n_observations <= 1:
        raise ValueError("Tracy-Widom 尺度需要 N>0 且 T>1")
    root_t = math.sqrt(n_observations - 1)
    root_n = math.sqrt(n_features)
    mu_normalized = (root_t + root_n) ** 2 / n_observations
    sigma_normalized = (
        (root_t + root_n)
        * (1.0 / root_t + 1.0 / root_n) ** (1.0 / 3.0)
        / n_observations
    )
    return (lambda_max_normalized - mu_normalized) / sigma_normalized


def monte_carlo_edge_p_value(
    observed_lambda: float,
    n_features: int,
    n_observations: int,
    simulations: int,
    seed: int,
    use_shrinkage: bool = True,
) -> float:
    if simulations < 1:
        raise ValueError("Monte Carlo simulations 必須 >=1")
    random = np.random.default_rng(seed)
    exceedances = 0
    for _ in range(simulations):
        noise = random.standard_normal((n_observations, n_features))
        correlation = robust_correlation_matrix(noise, use_shrinkage=use_shrinkage)
        lambda_max = float(sorted_eigenvalues(correlation)[0])
        exceedances += int(lambda_max >= observed_lambda)
    return (exceedances + 1.0) / (simulations + 1.0)


def evaluate_pca_cohesion(
    price_matrix: pd.DataFrame,
    market_prices: pd.Series,
    ssot: Mapping[str, Any],
    window: int = DEFAULT_PRIMARY_WINDOW,
    simulations: int | None = None,
    use_shrinkage: bool = True,
) -> dict[str, Any]:
    parameters = ssot["parameters"]
    residuals = compute_beta_residuals(
        price_matrix,
        market_prices,
        window=window,
        winsor_lower=float(parameters["winsor_lower_quantile"]),
        winsor_upper=float(parameters["winsor_upper_quantile"]),
    )
    clean = residuals.dropna(how="any")
    n_observations, n_features = clean.shape
    if n_features < int(parameters["min_group_size"]) or n_observations <= n_features:
        return {
            "pass": False,
            "reason": "INSUFFICIENT_EFFECTIVE_SAMPLE",
            "n_features": n_features,
            "n_observations": n_observations,
            "residuals": clean,
        }

    correlation = robust_correlation_matrix(clean.to_numpy(), use_shrinkage=use_shrinkage)
    eigenvalues = sorted_eigenvalues(correlation)
    lambda1 = float(eigenvalues[0])
    lambda2 = float(eigenvalues[1]) if n_features > 1 else np.nan
    absorption = lambda1 / float(eigenvalues.sum())
    eigen_ratio = lambda1 / lambda2 if lambda2 > DEFAULT_FLOAT_TOLERANCE else np.inf
    lambda_minus, lambda_plus = rmt_bounds(n_features, n_observations)
    tw_statistic = tracy_widom_statistic(lambda1, n_features, n_observations)
    simulation_count = int(
        simulations
        if simulations is not None
        else parameters["edge_monte_carlo_simulations"]
    )
    edge_p_value = monte_carlo_edge_p_value(
        lambda1,
        n_features,
        n_observations,
        simulations=simulation_count,
        seed=int(parameters["random_seed"]),
        use_shrinkage=use_shrinkage,
    )
    absorption_pass = absorption >= float(parameters["pca_absorption_min"])
    rmt_pass = lambda1 > lambda_plus * (1.0 + float(parameters["rmt_edge_buffer"]))
    eigen_pass = eigen_ratio >= float(parameters["eigen_ratio_min"])
    edge_pass = edge_p_value < float(parameters["edge_p_value_max"])
    return {
        "pass": bool(absorption_pass and rmt_pass and eigen_pass and edge_pass),
        "reason": "PASS" if absorption_pass and rmt_pass and eigen_pass and edge_pass else "PCA_COHESION_FAIL",
        "n_features": n_features,
        "n_observations": n_observations,
        "lambda1": lambda1,
        "lambda2": lambda2,
        "pca_absorption": absorption,
        "rmt_lambda_minus": lambda_minus,
        "rmt_lambda_plus": lambda_plus,
        "tracy_widom_statistic": tw_statistic,
        "edge_empirical_p_value": edge_p_value,
        "lambda1_over_lambda2": eigen_ratio,
        "checks": {
            "absorption": bool(absorption_pass),
            "rmt_buffered_edge": bool(rmt_pass),
            "eigen_ratio": bool(eigen_pass),
            "edge_significance": bool(edge_pass),
        },
        "residuals": clean,
    }


# =============================================================================
# 5. CCF、Block Permutation 與 FDR
# =============================================================================

def correlation_at_lag(leader: np.ndarray, peer: np.ndarray, lag: int) -> float:
    x = np.asarray(leader, dtype=float)
    y = np.asarray(peer, dtype=float)
    if x.size != y.size or x.size < abs(lag) + 3:
        return np.nan
    if lag > 0:
        x_aligned, y_aligned = x[:-lag], y[lag:]
    elif lag < 0:
        x_aligned, y_aligned = x[-lag:], y[:lag]
    else:
        x_aligned, y_aligned = x, y
    if np.std(x_aligned) <= DEFAULT_FLOAT_TOLERANCE or np.std(y_aligned) <= DEFAULT_FLOAT_TOLERANCE:
        return np.nan
    return float(np.corrcoef(x_aligned, y_aligned)[0, 1])


def block_permute(values: np.ndarray, block_size: int, random: np.random.Generator) -> np.ndarray:
    array = np.asarray(values, dtype=float)
    if block_size < 1:
        raise ValueError("block_size 必須 >=1")
    blocks = [array[start : start + block_size] for start in range(0, array.size, block_size)]
    order = random.permutation(len(blocks))
    return np.concatenate([blocks[index] for index in order])


def scan_ccf_peak(leader: np.ndarray, peer: np.ndarray, max_lag: int) -> tuple[float, int]:
    candidates = [(correlation_at_lag(leader, peer, lag), lag) for lag in range(1, max_lag + 1)]
    finite = [(correlation, lag) for correlation, lag in candidates if np.isfinite(correlation)]
    if not finite:
        return np.nan, 0
    return max(finite, key=lambda item: item[0])


def scan_ccf_with_block_permutation(
    leader: np.ndarray,
    peer: np.ndarray,
    max_lag: int,
    permutations: int,
    block_size: int,
    seed: int,
) -> dict[str, Any]:
    observed_peak, observed_lag = scan_ccf_peak(leader, peer, max_lag)
    if not np.isfinite(observed_peak):
        return {"ccf_peak": np.nan, "ccf_lag": 0, "permutation_p_value": np.nan}
    random = np.random.default_rng(seed)
    exceedances = 0
    for _ in range(permutations):
        permuted = block_permute(leader, block_size, random)
        null_peak, _ = scan_ccf_peak(permuted, peer, max_lag)
        exceedances += int(np.isfinite(null_peak) and null_peak >= observed_peak)
    p_value = (exceedances + 1.0) / (permutations + 1.0)
    return {
        "ccf_peak": float(observed_peak),
        "ccf_lag": int(observed_lag),
        "permutation_p_value": float(p_value),
    }


def benjamini_hochberg(p_values: Sequence[float]) -> np.ndarray:
    values = np.asarray(p_values, dtype=float)
    adjusted = np.full(values.shape, np.nan, dtype=float)
    finite_indices = np.flatnonzero(np.isfinite(values))
    if finite_indices.size == 0:
        return adjusted
    finite_values = values[finite_indices]
    order = np.argsort(finite_values)
    ranked = finite_values[order]
    count = ranked.size
    scaled = ranked * count / np.arange(1, count + 1)
    monotonic = np.minimum.accumulate(scaled[::-1])[::-1]
    restored = np.empty_like(monotonic)
    restored[order] = np.clip(monotonic, 0.0, 1.0)
    adjusted[finite_indices] = restored
    return adjusted


def evaluate_lead_lag(
    residual_returns: pd.DataFrame,
    ssot: Mapping[str, Any],
    permutations: int | None = None,
) -> pd.DataFrame:
    parameters = ssot["parameters"]
    permutation_count = int(
        permutations if permutations is not None else parameters["block_permutations"]
    )
    results: list[dict[str, Any]] = []
    for offset, ticker in enumerate(residual_returns.columns):
        peers = residual_returns.drop(columns=[ticker]).mean(axis=1)
        test = scan_ccf_with_block_permutation(
            residual_returns[ticker].to_numpy(),
            peers.to_numpy(),
            max_lag=int(parameters["ccf_max_lag"]),
            permutations=permutation_count,
            block_size=int(parameters["block_size"]),
            seed=int(parameters["random_seed"]) + offset,
        )
        test[TICKER_COLUMN] = str(ticker)
        results.append(test)
    frame = pd.DataFrame(results)
    if frame.empty:
        return frame
    frame["fdr_adjusted_p_value"] = benjamini_hochberg(frame["permutation_p_value"])
    frame["leader_pass"] = (
        frame["ccf_peak"].ge(float(parameters["ccf_min_peak"]))
        & frame["permutation_p_value"].lt(float(parameters["permutation_p_value_max"]))
        & frame["fdr_adjusted_p_value"].lt(float(parameters["fdr_alpha"]))
        & frame["ccf_lag"].gt(0)
    )
    return frame.sort_values(
        ["leader_pass", "ccf_peak"],
        ascending=[False, False],
    ).reset_index(drop=True)


# =============================================================================
# 6. 指數、Gate Matrix 與發布裁決
# =============================================================================

def build_equal_weight_group_index(
    price_matrix: pd.DataFrame,
    base_value: float = 100.0,
    forward_fill_limit: int = DEFAULT_PRICE_FORWARD_FILL_LIMIT,
) -> pd.DataFrame:
    if price_matrix.empty:
        return pd.DataFrame(columns=[DATE_COLUMN, "GroupIndex", "AvailableConstituents"])
    prices = price_matrix.sort_index().ffill(limit=forward_fill_limit)
    normalized: dict[str, pd.Series] = {}
    for ticker in prices.columns:
        series = prices[ticker].dropna()
        if series.empty or series.iloc[0] <= 0:
            continue
        normalized[str(ticker)] = prices[ticker] / float(series.iloc[0]) * base_value
    normalized_frame = pd.DataFrame(normalized, index=prices.index)
    index_series = normalized_frame.mean(axis=1, skipna=True)
    available = normalized_frame.notna().sum(axis=1)
    return pd.DataFrame(
        {
            DATE_COLUMN: index_series.index,
            "GroupIndex": index_series.to_numpy(),
            "AvailableConstituents": available.to_numpy(),
        }
    )


def make_gate_record(gate_id: str, status: str, code: str, evidence: Any) -> dict[str, Any]:
    return {
        "gate_id": gate_id,
        "status": status,
        "code": code,
        "evidence": evidence,
    }


def boolean_gate(
    gate_id: str,
    value: bool | None,
    pass_code: str,
    fail_code: str,
    evidence: Any,
) -> dict[str, Any]:
    if value is True:
        return make_gate_record(gate_id, GATE_PASS, pass_code, evidence)
    if value is False:
        return make_gate_record(gate_id, GATE_FAIL, fail_code, evidence)
    return make_gate_record(gate_id, GATE_HOLD, "MISSING_GOVERNANCE_EVIDENCE", evidence)


def compute_required_coverage(frame: pd.DataFrame, required_columns: Sequence[str]) -> float:
    available = [column for column in required_columns if column in frame.columns]
    if len(available) != len(required_columns) or frame.empty:
        return 0.0
    return float(frame[available].notna().mean().mean())


def evaluate_primary_uniqueness(stock_frame: pd.DataFrame) -> bool:
    memberships = stock_frame.groupby(TICKER_COLUMN)[GROUP_COLUMN].nunique(dropna=True)
    return bool((memberships <= 1).all())


def evaluate_index_integrity(index_frame: pd.DataFrame, base_value: float = 100.0) -> bool:
    valid = index_frame["GroupIndex"].dropna()
    if valid.empty:
        return False
    return bool(abs(float(valid.iloc[0]) - base_value) <= 1e-8)


def build_gate_matrix(
    stock_frame: pd.DataFrame,
    ssot: Mapping[str, Any],
    group_name: str,
    group_category: str,
    pca_result: Mapping[str, Any],
    lead_lag_frame: pd.DataFrame,
    index_frame: pd.DataFrame,
    governance_context: Mapping[str, Any] | None = None,
) -> pd.DataFrame:
    context = dict(governance_context or {})
    parameters = ssot["parameters"]
    group_rows = stock_frame.loc[stock_frame[GROUP_COLUMN].eq(group_name)]
    required = ssot["raw_input_contract"]["stock_required_columns"]
    coverage = compute_required_coverage(group_rows, required)
    invalid_day_trade = int(
        (~group_rows.get("DayTrade_Volume_Valid", pd.Series(False, index=group_rows.index))).sum()
        + (~group_rows.get("DayTrade_Turnover_Valid", pd.Series(False, index=group_rows.index))).sum()
    )
    group_size = int(group_rows[TICKER_COLUMN].nunique())
    is_control = group_category == CONTROL_CATEGORY
    pca_pass = bool(pca_result.get("pass", False))
    any_leader = bool(
        not lead_lag_frame.empty
        and lead_lag_frame.get("leader_pass", pd.Series(dtype=bool)).fillna(False).any()
    )
    control_statistics_expected = (not pca_pass) and (not any_leader)

    records = [
        boolean_gate("G01_IDENTITY", context.get("identity_verified"), "IDENTITY_VERIFIED", "BLOCK_IDENTITY", context.get("identity_evidence")),
        boolean_gate("G02_PRIMARY_UNIQUENESS", evaluate_primary_uniqueness(stock_frame), "PRIMARY_UNIQUE", "BLOCK_AGGREGATION", {"group": group_name}),
        boolean_gate("G03_BUSINESS_EXPOSURE", context.get("business_exposure_verified"), "BUSINESS_EXPOSURE_VERIFIED", "SECONDARY_ONLY", context.get("business_evidence")),
        boolean_gate(
            "G04_HISTORY_COVERAGE",
            coverage >= float(parameters["minimum_history_coverage"]) and invalid_day_trade == 0,
            "COVERAGE_VERIFIED",
            "DATA_INSUFFICIENT",
            {"coverage": coverage, "invalid_day_trade_count": invalid_day_trade},
        ),
        boolean_gate(
            "G05_GROUP_SIZE",
            group_size >= int(parameters["min_group_size"]),
            "GROUP_SIZE_VERIFIED",
            "GROUP_TOO_SMALL",
            {"group_size": group_size},
        ),
    ]

    if is_control:
        records.append(
            boolean_gate(
                "G06_PCA_COHESION",
                not pca_pass,
                "EXPECTED_NEGATIVE_CONTROL_PCA_FAIL",
                "CONTROL_FALSE_POSITIVE_PCA",
                {key: value for key, value in pca_result.items() if key != "residuals"},
            )
        )
        records.append(
            boolean_gate(
                "G07_CCF_LAG",
                not any_leader,
                "EXPECTED_NEGATIVE_CONTROL_CCF_FAIL",
                "CONTROL_FALSE_POSITIVE_CCF",
                {"leader_count": int(lead_lag_frame.get("leader_pass", pd.Series(dtype=bool)).sum())},
            )
        )
    else:
        records.append(
            boolean_gate(
                "G06_PCA_COHESION",
                pca_pass,
                "PCA_COHESION_VERIFIED",
                "VALIDATION_FAIL",
                {key: value for key, value in pca_result.items() if key != "residuals"},
            )
        )
        records.append(
            boolean_gate(
                "G07_CCF_LAG",
                any_leader,
                "LEAD_LAG_VERIFIED",
                "NO_LEADERSHIP_EVIDENCE",
                {"leader_count": int(lead_lag_frame.get("leader_pass", pd.Series(dtype=bool)).sum())},
            )
        )

    records.extend(
        [
            boolean_gate("G08_ROLE_OUT_OF_SAMPLE", context.get("roles_generated_out_of_sample"), "OOS_ROLE_VERIFIED", "BLOCK_STATIC_ROLE", context.get("role_asof")),
            boolean_gate("G09_INDEX_INTEGRITY", evaluate_index_integrity(index_frame), "INDEX_BASE_100_VERIFIED", "BLOCK_INDEX", {"rows": len(index_frame)}),
            boolean_gate("G10_FLOW_SEMANTICS", context.get("semantic_contract_verified"), "SEMANTICS_VERIFIED", "BLOCK_SEMANTIC_CLAIM", context.get("semantic_contract_version")),
            boolean_gate("G11_EVENT_STUDY", context.get("event_study_complete"), "EVENT_STUDY_VERIFIED", "BLOCK_BACKTEST", context.get("event_study_evidence")),
            boolean_gate("G12_HOLDOUT", context.get("holdout_frozen"), "HOLDOUT_FROZEN", "BLOCK_LOOKAHEAD", context.get("holdout_hash")),
            boolean_gate(
                "G13_RECONCILIATION",
                context.get("reconciliation_verified") and (not is_control or control_statistics_expected),
                "RECONCILIATION_VERIFIED",
                "BLOCK_RELEASE",
                {
                    "reconciliation": context.get("reconciliation_evidence"),
                    "control_statistics_expected": control_statistics_expected if is_control else None,
                },
            ),
        ]
    )
    gate_frame = pd.DataFrame(records)
    gate_frame.insert(0, "group", group_name)
    gate_frame.insert(1, "group_category", group_category)
    return gate_frame


def determine_release_state(gate_frame: pd.DataFrame) -> str:
    if gate_frame.empty:
        return RELEASE_HOLD_EMPTY
    failures = gate_frame.loc[gate_frame["status"].eq(GATE_FAIL), "gate_id"]
    if any(gate in CRITICAL_GATES for gate in failures):
        return RELEASE_FAIL_CLOSED
    if not failures.empty or gate_frame["status"].isin([GATE_HOLD, GATE_BLOCKED]).any():
        return RELEASE_FAIL_PARTIAL
    return RELEASE_PASS


# =============================================================================
# 7. 單族群全鏈執行與輸出
# =============================================================================

def json_safe(value: Any) -> Any:
    if isinstance(value, pd.DataFrame):
        return value.to_dict(orient="records")
    if isinstance(value, pd.Series):
        return value.to_dict()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating,)):
        return None if not np.isfinite(value) else float(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp,)):
        return value.strftime("%Y/%m/%d")
    if isinstance(value, Mapping):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value


def run_group_validation(
    stock_frame: pd.DataFrame,
    market_frame: pd.DataFrame,
    group_name: str,
    ssot: Mapping[str, Any],
    governance_context: Mapping[str, Any] | None = None,
    edge_simulations: int | None = None,
    ccf_permutations: int | None = None,
) -> dict[str, Any]:
    contract = validate_input_contract(stock_frame, market_frame, ssot)
    if not contract["pass"]:
        return {
            "identity": build_engine_identity(ssot),
            "group": group_name,
            "release_state": RELEASE_FAIL_CLOSED,
            "contract": contract,
            "error": "INPUT_CONTRACT_FAIL",
        }

    metrics = compute_group_metric_base(stock_frame, market_frame, ssot)
    group_rows = metrics.loc[metrics[GROUP_COLUMN].eq(group_name)]
    if group_rows.empty:
        return {
            "identity": build_engine_identity(ssot),
            "group": group_name,
            "release_state": RELEASE_HOLD_EMPTY,
            "contract": contract,
            "error": "GROUP_NOT_FOUND",
        }
    categories = group_rows[CATEGORY_COLUMN].dropna().astype(str).unique()
    if len(categories) != 1:
        category = "INVALID_MULTIPLE_CATEGORIES"
    else:
        category = str(categories[0])

    price_matrix = build_price_matrix(metrics, group_name)
    market_prices = (
        normalize_dates(market_frame)
        .drop_duplicates(DATE_COLUMN, keep="last")
        .set_index(DATE_COLUMN)["Market_Adj_Close"]
        .sort_index()
    )
    pca_result = evaluate_pca_cohesion(
        price_matrix,
        market_prices,
        ssot,
        window=DEFAULT_PRIMARY_WINDOW,
        simulations=edge_simulations,
    )
    residuals = pca_result.get("residuals", pd.DataFrame())
    lead_lag = evaluate_lead_lag(
        residuals.tail(DEFAULT_CCF_WINDOW),
        ssot,
        permutations=ccf_permutations,
    ) if not residuals.empty and residuals.shape[1] >= 2 else pd.DataFrame()
    group_index = build_equal_weight_group_index(price_matrix)
    gate_matrix = build_gate_matrix(
        metrics,
        ssot,
        group_name,
        category,
        pca_result,
        lead_lag,
        group_index,
        governance_context=governance_context,
    )
    pca_summary = {key: value for key, value in pca_result.items() if key != "residuals"}
    return {
        "identity": build_engine_identity(ssot),
        "group": group_name,
        "group_category": category,
        "release_state": determine_release_state(gate_matrix),
        "contract": contract,
        "pca": pca_summary,
        "leader_candidates": lead_lag,
        "gate_matrix": gate_matrix,
        "group_index": group_index,
        "metric_rows": group_rows,
    }


def persist_validation_result(result: Mapping[str, Any], output_dir: str | Path) -> dict[str, Any]:
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    group_slug = str(result.get("group", "unknown")).replace("/", "_").replace("\\", "_")
    paths: dict[str, Any] = {}
    for key, filename in [
        ("metric_rows", f"{group_slug}_metrics"),
        ("group_index", f"{group_slug}_index"),
        ("leader_candidates", f"{group_slug}_leaders"),
        ("gate_matrix", f"{group_slug}_gates"),
    ]:
        frame = result.get(key)
        if isinstance(frame, pd.DataFrame):
            paths[key] = write_table_pair(frame, directory / filename)

    summary = {key: value for key, value in result.items() if not isinstance(value, pd.DataFrame)}
    summary["outputs"] = paths
    summary_path = directory / f"{group_slug}_validation_summary.json"
    with summary_path.open("w", encoding="utf-8") as handle:
        json.dump(json_safe(summary), handle, ensure_ascii=False, indent=2)
    paths["summary"] = str(summary_path)
    return paths


# =============================================================================
# 8. CLI
# =============================================================================

def parse_arguments(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=ENGINE_NAME)
    parser.add_argument("--stock", required=True, help="台股個股長表 CSV 或 Parquet")
    parser.add_argument("--market", required=True, help="TWSE/TPEX 市場分母表 CSV 或 Parquet")
    parser.add_argument("--group", required=True, help="PrimaryFineGroup 名稱")
    parser.add_argument("--ssot", default=str(DEFAULT_SSOT_PATH), help="SSOT JSON")
    parser.add_argument("--context-json", help="VCG Governance Context JSON")
    parser.add_argument("--output-dir", required=True, help="輸出目錄")
    parser.add_argument("--edge-simulations", type=int, help="有限樣本最大特徵值模擬次數")
    parser.add_argument("--ccf-permutations", type=int, help="Block Permutation 次數")
    return parser.parse_args(argv)


def load_governance_context(path: str | Path | None) -> dict[str, Any]:
    if path is None:
        return {}
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def main(argv: Sequence[str] | None = None) -> int:
    arguments = parse_arguments(argv)
    ssot = load_ssot(arguments.ssot)
    stock_frame = read_table(arguments.stock)
    market_frame = read_table(arguments.market)
    context = load_governance_context(arguments.context_json)
    result = run_group_validation(
        stock_frame=stock_frame,
        market_frame=market_frame,
        group_name=arguments.group,
        ssot=ssot,
        governance_context=context,
        edge_simulations=arguments.edge_simulations,
        ccf_permutations=arguments.ccf_permutations,
    )
    paths = persist_validation_result(result, arguments.output_dir)
    print(json.dumps(json_safe({"release_state": result["release_state"], "outputs": paths}), ensure_ascii=False))
    return 0 if result["release_state"] == RELEASE_PASS else 3


if __name__ == "__main__":
    sys.exit(main())
