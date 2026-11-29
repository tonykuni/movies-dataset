from __future__ import annotations

import importlib.util
import math
import unittest
from pathlib import Path

import numpy as np
import pandas as pd


MODULE_PATH = Path(__file__).with_name("VIA_Taiwan_Group_Validation_Engine_v0200.py")
SSOT_PATH = Path(__file__).with_name("VIA_Taiwan_Group_Validation_SSOT_v0200.json")
SPEC = importlib.util.spec_from_file_location("via_tw_group_validation_engine", MODULE_PATH)
ENGINE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(ENGINE)

TEST_SEED = 20260830
TEST_DATES = pd.bdate_range("2025-01-02", periods=280)
TEST_TICKERS = [f"10{index:02d}.TW" for index in range(6)]


def build_price_matrix(coherent: bool, lagged: bool = False) -> tuple[pd.DataFrame, pd.Series]:
    random = np.random.default_rng(TEST_SEED + int(coherent) + 10 * int(lagged))
    observations = len(TEST_DATES)
    market_returns = random.normal(0.0002, 0.008, observations)
    market_prices = pd.Series(100 * np.exp(np.cumsum(market_returns)), index=TEST_DATES)

    if coherent:
        common = random.normal(0.0003, 0.012, observations)
        columns = {}
        for offset, ticker in enumerate(TEST_TICKERS):
            if lagged and offset > 0:
                common_component = np.roll(common, 2)
                common_component[:2] = 0.0
            else:
                common_component = common
            noise = random.normal(0.0, 0.0025, observations)
            returns = 0.25 * market_returns + common_component + noise
            columns[ticker] = 50 * np.exp(np.cumsum(returns))
    else:
        columns = {}
        for ticker in TEST_TICKERS:
            returns = 0.25 * market_returns + random.normal(0.0, 0.013, observations)
            columns[ticker] = 50 * np.exp(np.cumsum(returns))
    return pd.DataFrame(columns, index=TEST_DATES), market_prices


def build_contract_frames(group_category: str = "CORE_INDUSTRY") -> tuple[pd.DataFrame, pd.DataFrame]:
    price_matrix, market_prices = build_price_matrix(coherent=True, lagged=True)
    rows = []
    for ticker in price_matrix.columns:
        for date, close in price_matrix[ticker].items():
            rows.append(
                {
                    "Date": date,
                    "Ticker": ticker,
                    "PrimaryFineGroup": "SyntheticGroup",
                    "GroupCategory": group_category,
                    "Adj_Open": close * 0.995,
                    "Adj_Low": close * 0.98,
                    "Adj_High": close * 1.02,
                    "Adj_Close": close,
                    "Volume": 1_000_000.0,
                    "Turnover": 100_000_000.0,
                    "DayTrade_Volume": 200_000.0,
                    "DayTrade_Turnover": 20_000_000.0,
                    "Foreign_Net_Shares": 1_000.0,
                    "InvestmentTrust_Net_Shares": 200.0,
                    "Dealer_Net_Shares": -100.0,
                    "Margin_Balance": 100_000.0,
                    "Short_Balance": 10_000.0,
                }
            )
    stock = pd.DataFrame(rows)
    market = pd.DataFrame(
        {
            "Date": TEST_DATES,
            "Market_Adj_Close": market_prices.to_numpy(),
            "TWSE_Turnover": 500_000_000_000.0,
            "TPEX_Turnover": 100_000_000_000.0,
            "TWSE_DayTrade_Turnover": 120_000_000_000.0,
            "TPEX_DayTrade_Turnover": 20_000_000_000.0,
            "ExcludedGiant_NonDayTrade_Turnover": 50_000_000_000.0,
        }
    )
    return stock, market


class SSOTTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ssot = ENGINE.load_ssot(SSOT_PATH)

    def test_exact_registry_counts(self) -> None:
        self.assertEqual(len(self.ssot["metric_families"]), 28)
        self.assertEqual(len(self.ssot["gates"]), 13)
        self.assertEqual(len(self.ssot["classification_categories"]), 4)
        self.assertEqual(len(self.ssot["windows"]), 6)

    def test_attention_semantics_are_separated(self) -> None:
        semantics = self.ssot["attention_semantics"]
        self.assertIsNone(semantics["market_share"]["hard_threshold"])
        self.assertEqual(semantics["attention_score"]["hard_threshold"], 0.8)

    def test_ssot_hash_is_deterministic(self) -> None:
        first = ENGINE.canonical_json_hash(self.ssot)
        second = ENGINE.canonical_json_hash(self.ssot)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 64)


class StatisticalFormulaTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ssot = ENGINE.load_ssot(SSOT_PATH)

    def test_rmt_values_correct_attachment_rounding_errors(self) -> None:
        _, upper_5_60 = ENGINE.rmt_bounds(5, 60)
        _, upper_12_60 = ENGINE.rmt_bounds(12, 60)
        self.assertAlmostEqual(upper_5_60, (1 + math.sqrt(5 / 60)) ** 2, places=12)
        self.assertAlmostEqual(upper_12_60, (1 + math.sqrt(12 / 60)) ** 2, places=12)
        self.assertAlmostEqual(upper_5_60, 1.6606836, places=6)
        self.assertAlmostEqual(upper_12_60, 2.0944272, places=6)

    def test_tracy_widom_uses_normalized_covariance_scale(self) -> None:
        n_features = 8
        n_observations = 60
        mu_normalized = (
            math.sqrt(n_observations - 1) + math.sqrt(n_features)
        ) ** 2 / n_observations
        statistic = ENGINE.tracy_widom_statistic(
            mu_normalized,
            n_features,
            n_observations,
        )
        self.assertAlmostEqual(statistic, 0.0, places=12)

    def test_coherent_group_passes_and_control_fails_pca(self) -> None:
        coherent_prices, market = build_price_matrix(coherent=True)
        control_prices, _ = build_price_matrix(coherent=False)
        coherent = ENGINE.evaluate_pca_cohesion(
            coherent_prices,
            market,
            self.ssot,
            window=120,
            simulations=149,
        )
        control = ENGINE.evaluate_pca_cohesion(
            control_prices,
            market,
            self.ssot,
            window=120,
            simulations=149,
        )
        self.assertTrue(coherent["pass"], coherent)
        self.assertFalse(control["pass"], control)
        self.assertGreater(coherent["pca_absorption"], control["pca_absorption"])

    def test_block_permutation_detects_two_day_lead(self) -> None:
        random = np.random.default_rng(TEST_SEED)
        leader = random.normal(0.0, 1.0, 360)
        peer = np.empty_like(leader)
        peer[:2] = random.normal(0.0, 0.3, 2)
        peer[2:] = 0.9 * leader[:-2] + random.normal(0.0, 0.15, leader.size - 2)
        result = ENGINE.scan_ccf_with_block_permutation(
            leader,
            peer,
            max_lag=5,
            permutations=199,
            block_size=5,
            seed=TEST_SEED,
        )
        self.assertEqual(result["ccf_lag"], 2)
        self.assertGreater(result["ccf_peak"], 0.9)
        self.assertLess(result["permutation_p_value"], 0.05)

    def test_benjamini_hochberg_is_monotone_in_rank(self) -> None:
        raw = np.array([0.001, 0.02, 0.03, 0.2])
        adjusted = ENGINE.benjamini_hochberg(raw)
        self.assertTrue(np.all(adjusted >= raw))
        self.assertTrue(np.all(np.diff(adjusted) >= -1e-12))
        self.assertLess(adjusted[0], 0.05)


class DataAndGovernanceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ssot = ENGINE.load_ssot(SSOT_PATH)

    def test_invalid_day_trade_is_na_not_zero(self) -> None:
        frame = pd.DataFrame(
            {
                "Volume": [100.0, 100.0],
                "DayTrade_Volume": [20.0, 120.0],
                "Turnover": [1_000.0, 1_000.0],
                "DayTrade_Turnover": [200.0, 1_200.0],
            }
        )
        result = ENGINE.compute_non_day_trade_columns(frame)
        self.assertEqual(result.loc[0, "NonDayTrade_Volume"], 80.0)
        self.assertTrue(pd.isna(result.loc[1, "NonDayTrade_Volume"]))
        self.assertTrue(pd.isna(result.loc[1, "NonDayTrade_Turnover"]))
        self.assertFalse(bool(result.loc[1, "DayTrade_Volume_Valid"]))

    def test_equal_weight_index_starts_at_100(self) -> None:
        prices, _ = build_price_matrix(coherent=True)
        index_frame = ENGINE.build_equal_weight_group_index(prices)
        first = index_frame["GroupIndex"].dropna().iloc[0]
        self.assertAlmostEqual(first, 100.0, places=12)
        self.assertTrue(ENGINE.evaluate_index_integrity(index_frame))

    def test_attention_score_can_be_high_while_market_share_is_small(self) -> None:
        dates = pd.bdate_range("2026-01-02", periods=70)
        stock = pd.DataFrame(
            {
                "Date": dates,
                "Ticker": "1234.TW",
                "PrimaryFineGroup": "AttentionGroup",
                "Volume": np.linspace(1_000, 2_000, len(dates)),
                "DayTrade_Volume": 100.0,
                "Turnover": np.linspace(1_000_000, 5_000_000, len(dates)),
                "DayTrade_Turnover": 100_000.0,
            }
        )
        market = pd.DataFrame(
            {
                "Date": dates,
                "TWSE_Turnover": 500_000_000.0,
                "TPEX_Turnover": 100_000_000.0,
                "TWSE_DayTrade_Turnover": 100_000_000.0,
                "TPEX_DayTrade_Turnover": 20_000_000.0,
                "ExcludedGiant_NonDayTrade_Turnover": 50_000_000.0,
            }
        )
        result = ENGINE.compute_attention_features(stock, market, self.ssot)
        last = result.iloc[-1]
        self.assertLess(last["GroupMarketShare"], 0.1)
        self.assertGreaterEqual(last["AttentionScore"], 0.8)

    def test_missing_governance_evidence_cannot_activate(self) -> None:
        stock, market = build_contract_frames()
        metrics = ENGINE.compute_group_metric_base(stock, market, self.ssot)
        prices = ENGINE.build_price_matrix(metrics, "SyntheticGroup")
        index_frame = ENGINE.build_equal_weight_group_index(prices)
        pca_result = {"pass": True, "pca_absorption": 0.8}
        leaders = pd.DataFrame(
            {
                "Ticker": [TEST_TICKERS[0]],
                "leader_pass": [True],
                "ccf_peak": [0.9],
            }
        )
        gates = ENGINE.build_gate_matrix(
            metrics,
            self.ssot,
            "SyntheticGroup",
            "CORE_INDUSTRY",
            pca_result,
            leaders,
            index_frame,
            governance_context={},
        )
        self.assertEqual(len(gates), 13)
        self.assertNotEqual(ENGINE.determine_release_state(gates), ENGINE.RELEASE_PASS)
        self.assertTrue(gates["status"].eq(ENGINE.GATE_HOLD).any())

    def test_control_false_positive_blocks_release(self) -> None:
        stock, market = build_contract_frames(group_category="UNRELATED_CONTROL")
        metrics = ENGINE.compute_group_metric_base(stock, market, self.ssot)
        prices = ENGINE.build_price_matrix(metrics, "SyntheticGroup")
        index_frame = ENGINE.build_equal_weight_group_index(prices)
        leaders = pd.DataFrame({"Ticker": [TEST_TICKERS[0]], "leader_pass": [False]})
        full_context = {
            "identity_verified": True,
            "business_exposure_verified": True,
            "roles_generated_out_of_sample": True,
            "semantic_contract_verified": True,
            "event_study_complete": True,
            "holdout_frozen": True,
            "reconciliation_verified": True,
        }
        gates = ENGINE.build_gate_matrix(
            metrics,
            self.ssot,
            "SyntheticGroup",
            "UNRELATED_CONTROL",
            {"pass": True, "pca_absorption": 0.8},
            leaders,
            index_frame,
            governance_context=full_context,
        )
        g06 = gates.loc[gates["gate_id"].eq("G06_PCA_COHESION")].iloc[0]
        self.assertEqual(g06["status"], ENGINE.GATE_FAIL)
        self.assertEqual(g06["code"], "CONTROL_FALSE_POSITIVE_PCA")
        self.assertEqual(ENGINE.determine_release_state(gates), ENGINE.RELEASE_FAIL_CLOSED)


if __name__ == "__main__":
    unittest.main(verbosity=2)
