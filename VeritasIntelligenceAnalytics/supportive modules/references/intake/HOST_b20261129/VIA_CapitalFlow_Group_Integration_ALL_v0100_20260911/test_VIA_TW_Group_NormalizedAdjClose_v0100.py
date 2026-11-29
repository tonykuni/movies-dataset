import unittest

import numpy as np
import pandas as pd

from VIA_TW_Group_NormalizedAdjClose_v0100 import (
    DEFAULT_START_DATE,
    def_NormalizedAdjCloseConfig,
    def_run_normalized_adj_close,
)


class NormalizedAdjCloseTests(unittest.TestCase):
    def def_build_prices(self, periods: int = 100) -> pd.DataFrame:
        dates = pd.bdate_range("2022-11-01", periods=periods)
        returns = np.linspace(-0.005, 0.008, periods)
        rows = []
        for ticker, start_price in (("1111.TW", 10.0), ("2222.TW", 1000.0), ("3333.TWO", 70.0)):
            prices = start_price * np.cumprod(1.0 + returns)
            rows.extend(
                {
                    "date": date,
                    "ticker": ticker,
                    "group": "SYNTHETIC_GROUP",
                    "adj_close": price,
                    "is_eligible": True,
                }
                for date, price in zip(dates, prices)
            )
        return pd.DataFrame(rows)

    def test_default_start_date(self) -> None:
        self.assertEqual(DEFAULT_START_DATE, "2023-01-02")
        result = def_run_normalized_adj_close(self.def_build_prices())
        self.assertGreaterEqual(result["stock_panel"]["date"].min(), pd.Timestamp(DEFAULT_START_DATE))

    def test_nominal_price_level_invariance(self) -> None:
        config = def_NormalizedAdjCloseConfig(
            start_date="2022-11-01",
            position_min_periods=10,
            volatility_min_periods=10,
        )
        panel = def_run_normalized_adj_close(self.def_build_prices(), config)["stock_panel"]
        paths = panel.pivot(index="date", columns="ticker", values="norm_adj_close_base100")
        np.testing.assert_allclose(paths["1111.TW"], paths["2222.TW"], rtol=0, atol=1e-10)

    def test_base100_is_exact_on_each_ticker_base_date(self) -> None:
        config = def_NormalizedAdjCloseConfig(start_date="2023-01-02")
        panel = def_run_normalized_adj_close(self.def_build_prices(), config)["stock_panel"]
        first = panel.sort_values("date").groupby("ticker", as_index=False).first()
        np.testing.assert_allclose(first["norm_adj_close_base100"], 100.0, rtol=0, atol=1e-12)

    def test_group_index_uses_returns_not_nominal_prices(self) -> None:
        config = def_NormalizedAdjCloseConfig(start_date="2022-11-01", minimum_group_members=2)
        base = self.def_build_prices()
        result_a = def_run_normalized_adj_close(base, config)["group_index"]
        changed = base.copy()
        changed.loc[changed["ticker"].eq("2222.TW"), "adj_close"] *= 100.0
        result_b = def_run_normalized_adj_close(changed, config)["group_index"]
        np.testing.assert_allclose(
            result_a["group_chain_index100"],
            result_b["group_chain_index100"],
            rtol=0,
            atol=1e-10,
            equal_nan=True,
        )

    def test_late_member_does_not_create_level_jump(self) -> None:
        frame = self.def_build_prices(periods=40)
        dates = sorted(frame["date"].unique())
        late_start = dates[20]
        frame.loc[frame["ticker"].eq("3333.TWO") & frame["date"].lt(late_start), "is_eligible"] = False
        config = def_NormalizedAdjCloseConfig(start_date="2022-11-01", minimum_group_members=2)
        group_index = def_run_normalized_adj_close(frame, config)["group_index"].set_index("date")
        previous_date = dates[19]
        self.assertAlmostEqual(
            float(group_index.loc[late_start, "group_chain_index100"]),
            float(group_index.loc[previous_date, "group_chain_index100"])
            * (1.0 + float(group_index.loc[late_start, "group_simple_return"])),
            places=12,
        )

    def test_volatility_denominator_is_past_only(self) -> None:
        frame = self.def_build_prices(periods=100)
        config = def_NormalizedAdjCloseConfig(
            start_date="2022-11-01",
            volatility_lookback_days=30,
            volatility_min_periods=10,
        )
        base = def_run_normalized_adj_close(frame, config)["stock_panel"]
        target_date = frame["date"].max()
        changed = frame.copy()
        mask = changed["ticker"].eq("1111.TW") & changed["date"].eq(target_date)
        changed.loc[mask, "adj_close"] *= 1.8
        altered = def_run_normalized_adj_close(changed, config)["stock_panel"]

        def def_value(panel: pd.DataFrame) -> float:
            return float(
                panel.loc[
                    panel["ticker"].eq("1111.TW") & panel["date"].eq(target_date),
                    "return_robust_vol_t_minus_1",
                ].iloc[0]
            )

        self.assertAlmostEqual(def_value(base), def_value(altered), places=12)

    def test_missing_price_is_not_forward_filled_for_analysis(self) -> None:
        frame = self.def_build_prices(periods=40)
        target_date = sorted(frame["date"].unique())[25]
        mask = frame["ticker"].eq("1111.TW") & frame["date"].eq(target_date)
        frame.loc[mask, "adj_close"] = np.nan
        config = def_NormalizedAdjCloseConfig(start_date="2022-11-01")
        panel = def_run_normalized_adj_close(frame, config)["stock_panel"]
        row = panel.loc[panel["ticker"].eq("1111.TW") & panel["date"].eq(target_date)].iloc[0]
        self.assertTrue(pd.isna(row["stock_simple_return"]))
        self.assertTrue(pd.isna(row["norm_adj_close_base100"]))

    def test_leave_one_out_peer_return_excludes_self(self) -> None:
        dates = pd.bdate_range("2023-01-02", periods=4)
        rows = []
        price_paths = {
            "A.TW": [100.0, 110.0, 121.0, 133.1],
            "B.TW": [100.0, 100.0, 100.0, 100.0],
            "C.TW": [100.0, 100.0, 100.0, 100.0],
        }
        for ticker, prices in price_paths.items():
            rows.extend(
                {
                    "date": date,
                    "ticker": ticker,
                    "group": "G",
                    "adj_close": price,
                    "is_eligible": True,
                }
                for date, price in zip(dates, prices)
            )
        config = def_NormalizedAdjCloseConfig(start_date="2023-01-02", minimum_group_members=2)
        panel = def_run_normalized_adj_close(pd.DataFrame(rows), config)["stock_panel"]
        a_rows = panel.loc[panel["ticker"].eq("A.TW")].sort_values("date")
        self.assertAlmostEqual(float(a_rows["group_loo_simple_return"].iloc[-1]), 0.0, places=12)
        self.assertGreater(float(a_rows["relative_nav100_vs_group_loo"].iloc[-1]), 120.0)


if __name__ == "__main__":
    unittest.main()
