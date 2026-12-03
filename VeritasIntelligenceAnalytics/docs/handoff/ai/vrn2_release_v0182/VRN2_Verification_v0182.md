# VRN2 v0182 驗證(容器 · 未在主機實跑)

| 項目 | 結果 |
|---|---|
| VRN2_MarketFetch_v0114 --selftest ×3 | `[計] VRN2_MarketFetch v0114 自測 15/15 · PASS` ×3(③ = v0113 13/13 子行程 · 暫存夾造 parquet) |
| VRN2_RoundAll_v0138 --selftest ×3 | `[PASS] VRN2_RoundAll v0138 --selftest · 10 項 · 不過 0` ×3(⑩ = v0137 12 項 → v0136 126 項子行程) |
| 主機 210607 貼回包重放 closeout_kpi(容器) | 達標(不符 0)· 年度數據 11905 / 11905 · 待人工 12(基本資料 3 · 四點 5 · 原文核對 4)照列 |
| 省 Token read | 兩檔都沒有 TAILAPI / SWALLOW;執行時 `VIA_ACCEL` 載到 |

沒驗到的(要主機):真的一輪 ⑥e 略過了幾個視窗、總耗時 · 收尾 KPI 在主機上的數字。驗完前不寫收尾成功。
