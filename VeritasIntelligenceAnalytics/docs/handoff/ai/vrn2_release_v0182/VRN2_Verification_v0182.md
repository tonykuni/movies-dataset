# VRN2 v0182 驗證(容器 · 未在主機實跑)

| 項目 | 結果 |
|---|---|
| VRN2_MarketFetch_v0114 --selftest ×3 | `[計] VRN2_MarketFetch v0114 自測 15/15 · PASS` ×3(③ = v0113 13/13 子行程 · 暫存夾造 parquet) |
| VRN2_RoundAll_v0138 --selftest ×3 | `[PASS] VRN2_RoundAll v0138 --selftest · 10 項 · 不過 0` ×3(⑩ = v0137 12 項 → v0136 126 項子行程) |
| 主機 210607 貼回包重放 closeout_kpi(容器) | 達標(不符 0)· 年度數據 11905 / 11905 · 待人工 12(基本資料 3 · 四點 5 · 原文核對 4)照列 |
| VRN_ENG402_FinAlignCheck_v0103 --selftest ×3 | `[PASS] VRN_ENG402_FinAlignCheck v0103 --selftest · 10 項 · 不過 0` ×3(⑩ = v0102 7/7 → v0101 10/10 子行程)|
| 冊 v0112 回歸(貼回 210607 · 11905 列) | v0111 已對上的列改鍵 0 · 多鍵 0 · 冊內衝突 0 · v0111 249 列一字不動 |
| ENG402 重放(貼回 210607) | v0112+v0102:對上 9456(+1739)· 驗算不過 14(新增 0)· 重疊 181;v0112+v0103:重疊 102(新增 0) |
| 前版取法(ReworkGuard R5) | v0114 · v0138 改用 glob 取比自己小的最大版;自測 ×3 照過 |
| 省 Token read | 兩檔都沒有 TAILAPI / SWALLOW;執行時 `VIA_ACCEL` 載到 |

沒驗到的(要主機):真的一輪 ⑥e 略過了幾個視窗、總耗時 · 收尾 KPI 在主機上的數字 · ENG402 v0103 在主機資料上的對上 / 重疊 / 驗算數。驗完前不寫收尾成功。
