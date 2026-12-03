# VRN-2 v0180 驗證紀錄(2026-12-03)

套件 **v0178 不動** · **RoundAll v0136**(`8a35189b6201`)· Handle-All v0127 不動 · 視覺規格冊 **VRN2_UI_VisualSpec_SSOT v0100 → v0101**。

| 檢查 | 結果 |
|---|---|
| ast.parse + compile(`-W error::SyntaxWarning`)| 過 |
| RoundAll v0136 自測 × 3(桌機 Windows · Python 3.13)| `[PASS] VRN2_RoundAll v0136 --selftest · 126 項 · 不過 0` × 3 |
| v0135 自測同機對照 | 113 項 · 不過 2(① ② 本檔在倉裡時「預設位置」誤判)→ v0136 已讓 ① ② 不吃本機狀態 |
| 桌機重做收尾頁(`--render-closeout` · 2026-12-03 08:07 那一輪的收據 · 不重跑)| 規格冊 v0101 鎖相符 · 套 18 項 · 矩陣 16 列(綠 3 · 黃 7 · 紅 3 · 灰 3 · 未驗 0 · 舊證據 2)· 收尾狀態 OPEN · VRN-2 2 · 資料源 3(跟重做前一樣)· 收據三份 SHA-256 重做前後相同 · VIA_ACCEL 載到 |
| Playwright(chromium · deviceScaleFactor 1 · 1440 / 1024 / 390 寬)| 頁面不橫向捲動(scrollWidth = clientWidth)· 矩陣 16 列 · 溢出格 0 · 內文 12 px · 格子 11 px · 表頭 10.5 px(前版 12.5 / 12 / 11)· 流程步驟 white-space normal(前版 nowrap + ellipsis)· 底色 / 字色與前版相同 |

沒做 / 做不到(照實):Handle-All v0128(一行指到 v0136)未出;Workbench / VRN-2 U/I 頁由套件 runtime 產生,要新套件版才會讀規格冊;規格冊兩本還沒經 VRN 管理器登 VRN-B 號。
