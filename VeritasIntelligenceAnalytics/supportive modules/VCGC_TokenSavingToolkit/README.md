# VCGC Token-Saving Toolkit

| 項目 | 入口 | 狀態 |
|---|---|---|
| 模組化、簡化、整合 | `1 / unify` | v0300 凍結交付；原生註冊待驗 |
| 全景三輪、AST 修復、全面複驗 | `2 / sweep` | v0300 凍結交付；PC 實機待驗 |
| 共用流程 | `both` | 同一個 Python 入口 |
| 測試 | 107/107 | Linux 隔離測試通過 |
| 原生發號／啟用 | VCGC owner manager | 等待原生收據 |

- [完整總覽矩陣](v0300/VIA_Risk20_TokenTools_v0300.md)
- [可篩選 HTML 矩陣](v0300/VCGC_Toolkit_Matrix_v0300.html)
- [工具包與操作入口](v0300/README.md)
- [VCGC 註冊交付請求](v0300/VCGC_Toolkit_Integration_Request_v0300.json)

此目錄提供版本化工具候選與驗證證據；正式工具版本、號碼、短指令與啟用由既有 VCGC SSOT 管理。原 v0101 入口保留。OneDrive PC 交付路徑：`Desktop/測試/VCGC/PanoramaFusion_v0300`；雲端上傳與裝置下載／執行分開判讀。


## 獨立遙測與資源調校候選 v0100

- [引擎、掛載方式與 20 項防護](telemetry_v0100/README.md)
- [掛載契約](telemetry_v0100/VIA_Telemetry_Integration_Request_v0100.json)
- [工作區掛載候選矩陣](telemetry_v0100/VIA_Telemetry_Hook_Matrix_v0100.html)

72 項隔離測試通過；真實 psutil、JSONL、獨立 PID 與現有 v0312 UI 觀測範例已跑。原始引擎不變，遙測失敗不蓋過原結果；原生 PC 掛載及可選 Polars/DuckDB/River/LightGBM 待證據。此元件不取代既有 UI 或 SystemManager。
