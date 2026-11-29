def _build_price_index(self, df: pl.DataFrame) -> pl.DataFrame:
        """
        建構族群累積價格指數，並計算個股相對強度 (RS)
        """
        return (
            df
            # 1. 計算族群的「累積價格指數」 (Base = 1.0)
            .with_columns([
                (pl.col("vwsp_ret") + 1.0)
                  .cum_prod()
                  .over("sector")
                  .alias("sector_price_index")
            ])
            # 2. 計算個股自身的「累積價格指數」
            .with_columns([
                (pl.col("return") + 1.0)
                  .cum_prod()
                  .over("ticker")
                  .alias("stock_price_index")
            ])
            # 3. 價格相對強度 (Relative Strength)
            # 個股表現 / 族群指數表現，若大於 1，代表真正打敗族群
            .with_columns([
                (pl.col("stock_price_index") / pl.col("sector_price_index")).alias("price_rs")
            ])
            # 4. 價格動能的 Z-Score (用於取代或輔助純籌碼動能 mom_z)
            .with_columns([
                ((pl.col("price_rs") - pl.col("price_rs").ewm_mean(span=40).over("ticker"))
                 / (pl.col("price_rs").ewm_std(span=40).over("ticker") + 1e-8)).alias("price_rs_z")
            ])
        )