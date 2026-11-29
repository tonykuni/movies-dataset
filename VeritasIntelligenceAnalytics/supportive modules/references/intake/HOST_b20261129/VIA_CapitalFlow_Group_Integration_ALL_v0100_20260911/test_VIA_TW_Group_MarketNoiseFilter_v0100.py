import unittest

import numpy as np
import pandas as pd

from VIA_TW_Group_MarketNoiseFilter_v0100 import (
    DEFAULT_START_DATE,
    def_MarketNoiseConfig,
    def_past_only_quantile,
    def_run_market_noise_filter,
)


class MarketNoiseFilterTests(unittest.TestCase):
    def def_build_synthetic_prices(
        self,
        group_residual_shock: bool = True,
    ) -> tuple[pd.DataFrame, pd.DataFrame, pd.Timestamp]:
        random = np.random.default_rng(20260909)
        dates = pd.bdate_range("2022-08-01", periods=260)
        market_returns = random.normal(0.0002, 0.008, len(dates))
        shock_position = 220
        market_returns[shock_position] = 0.08
        market_price = 100.0 * np.cumprod(1.0 + market_returns)
        market = pd.DataFrame({"date": dates, "adj_close": market_price})
        rows = []
        group_factor = random.normal(0.0, 0.006, len(dates))
        for ticker_index in range(12):
            idiosyncratic = random.normal(0.0, 0.007, len(dates))
            returns = 0.9 * market_returns + 0.5 * group_factor + idiosyncratic
            if group_residual_shock:
                # 大盤同日上漲 8%，族群另有約 8% 的共同殘差上漲；去 Beta 後仍應齊漲。
                returns[shock_position] = 0.16 + ticker_index * 0.0001
            else:
                # 只有大盤共同上漲，去 Beta 後不應被認定為族群特有齊漲。
                returns[shock_position] = 0.075 + ticker_index * 0.0001
            prices = 50.0 * np.cumprod(1.0 + returns)
            rows.extend(
                {
                    "date": date,
                    "ticker": f"{ticker_index:04d}.TW",
                    "group": "SYNTHETIC_GROUP",
                    "adj_close": price,
                    "is_eligible": True,
                }
                for date, price in zip(dates, prices)
            )
        return pd.DataFrame(rows), market, dates[shock_position]

    def test_default_start_date_is_2023_01_02(self) -> None:
        self.assertEqual(DEFAULT_START_DATE, "2023-01-02")
        stock, market, _ = self.def_build_synthetic_prices()
        result = def_run_market_noise_filter(stock, market)
        self.assertGreaterEqual(result["stock_panel"]["date"].min(), pd.Timestamp("2023-01-02"))

    def test_date_range_can_be_overridden(self) -> None:
        stock, market, _ = self.def_build_synthetic_prices()
        config = def_MarketNoiseConfig(start_date="2023-03-01", end_date="2023-05-31")
        result = def_run_market_noise_filter(stock, market, config)
        self.assertGreaterEqual(result["stock_panel"]["date"].min(), pd.Timestamp("2023-03-01"))
        self.assertLessEqual(result["stock_panel"]["date"].max(), pd.Timestamp("2023-05-31"))

    def test_dynamic_threshold_does_not_use_current_day(self) -> None:
        original = pd.Series([0.55] * 70 + [0.60])
        changed = original.copy()
        changed.iloc[-1] = 1.0
        threshold_a = def_past_only_quantile(original, 60, 20, 0.90, 0.80)
        threshold_b = def_past_only_quantile(changed, 60, 20, 0.90, 0.80)
        self.assertEqual(threshold_a.iloc[-1], threshold_b.iloc[-1])

    def test_group_co_movement_day_is_positive_evidence_not_deleted(self) -> None:
        stock, market, shock_date = self.def_build_synthetic_prices()
        config = def_MarketNoiseConfig(
            start_date="2022-08-01",
            consensus_quantile=0.95,
            consensus_fallback=0.90,
            consensus_min_periods=40,
        )
        result = def_run_market_noise_filter(stock, market, config)
        directional = result["group_directional"].set_index("date")
        self.assertTrue(bool(directional.loc[shock_date, "is_group_co_movement_day"]))
        shock_rows = result["stock_panel"].loc[result["stock_panel"]["date"].eq(shock_date)]
        self.assertTrue(shock_rows["stock_return"].notna().all())
        self.assertTrue(shock_rows["dependence_return"].notna().all())
        self.assertTrue(shock_rows["group_co_movement_event_return"].notna().all())

    def test_market_only_direction_day_is_not_group_specific_evidence(self) -> None:
        stock, market, shock_date = self.def_build_synthetic_prices(group_residual_shock=False)
        config = def_MarketNoiseConfig(
            start_date="2022-08-01",
            consensus_quantile=0.95,
            consensus_fallback=0.90,
            consensus_min_periods=40,
        )
        result = def_run_market_noise_filter(stock, market, config)
        directional = result["group_directional"].set_index("date")
        self.assertFalse(bool(directional.loc[shock_date, "is_group_co_movement_day"]))

    def test_beta_coefficients_are_past_only(self) -> None:
        stock, market, shock_date = self.def_build_synthetic_prices()
        config = def_MarketNoiseConfig(start_date="2022-08-01", beta_min_periods=30)
        base = def_run_market_noise_filter(stock, market, config)["stock_panel"]
        changed_stock = stock.copy()
        mask = changed_stock["date"].eq(shock_date) & changed_stock["ticker"].eq("0000.TW")
        changed_stock.loc[mask, "adj_close"] *= 1.5
        changed = def_run_market_noise_filter(changed_stock, market, config)["stock_panel"]
        key = lambda frame: frame.loc[
            frame["date"].eq(shock_date) & frame["ticker"].eq("0000.TW"),
            "market_beta_t_minus_1",
        ].iloc[0]
        self.assertAlmostEqual(float(key(base)), float(key(changed)), places=12)


if __name__ == "__main__":
    unittest.main()
