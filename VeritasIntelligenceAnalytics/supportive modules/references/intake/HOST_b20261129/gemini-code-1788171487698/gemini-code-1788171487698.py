def _final(self, df: pl.DataFrame) -> pl.DataFrame:
        df = df.with_columns([
            # 先算出當日的嚴格達標狀態 (0 或 1)
            (pl.col("pass_liq") & pl.col("pass_corr") & ~pl.col("div_flag"))
            .cast(pl.Float32)
            .alias("valid_raw")
        ])
        
        return df.with_columns([
            # 將狀態平滑化 (span=3 代表短天期記憶)
            pl.col("valid_raw").ewm_mean(span=3).over("ticker").alias("valid_smooth")
        ]).with_columns([
            # 必須連續或高機率滿足，才算是 valid_member (例如大於 0.6 才入選，低於 0.4 才剔除)
            (pl.col("valid_smooth") > 0.5).alias("valid_member")
        ])