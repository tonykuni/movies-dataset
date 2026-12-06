# VRN2 v0181 驗證(容器 · 未在主機實跑)

| 項目 | 結果 |
|---|---|
| VRN2_ConsensusJoin_v0108 --selftest ×3 | `[GREEN] … 自測 全過(11 項)` ×3 |
| VRN2_Workbench_v0112 --selftest ×3 | `[PASS] … 本版 6/6` ×3(含 v0111 子行程) |
| ActivateVRN-2_v0179 --selftest | rc 0 · 27 行 [PASS](含 `[PASS] v0179: ConsensusJoin v0108 … Workbench v0112 … are active`)· 由 install_package 解出的套件夾跑 |
| 套件 install_package | GREEN · zip SHA-256 `83ef4fa3e78b` · 11 檔逐檔相符 |
| VRN2_RoundAll_v0137 --selftest ×3 | `[PASS] VRN2_RoundAll v0137 --selftest · 12 項 · 不過 0` ×3(⑫ = v0136 126 項子行程) |

沒驗到的(要主機):真報告的 Combined 四欄值 · 工作台頁面上四欄的樣子 · 操作員滑鼠走查。驗完前不寫收尾成功。
