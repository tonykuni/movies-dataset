# VCGC Token-Saving Toolkit

最新候選 **v0312**：單一 Python 自動開啟本機 HTML，可選檔案、檔案夾或系統；內含 7 模組、19 指令範本、6 Prompt、32 項已知能力與 13 項外部工具目錄。範本只供複製，未接線維持待驗。

- [單檔入口與操作](v0312/README.md)
- [標準指令、Prompt 與能力矩陣](v0312/VIA_VCGC_Standard_Commands_Prompts_v0312.md)
- [完整範本 JSON](v0312/VIA_VCGC_Command_Prompt_Templates_v0312.json)
- [HTML 示範矩陣](v0312/VIA_UI_Demo_Matrix_v0312.html)
- [正式 owner 交付請求](v0312/VCGC_Toolkit_Integration_Request_v0312.json)

驗證：222 項 Python 隔離測試＋14 項真實 HTTP／模擬 DOM 檢查通過。Windows 原生對話框、瀏覽器排版與正式服務仍待主機驗證；沒有原生啟用。既有尾版與來源保持不變。

## 既有凍結交付

| 項目 | 入口 | 狀態 |
|---|---|---|
| v0311 | `1/unify`、`2/sweep`、`both` | 164/164 Linux 隔離測試；原生待驗 |
| 新增防護 | F01–F20；40 項故障注入 | 每項具偵測、內建處理與測試證據 |
| 最新治理 | 整合 v0302–v0310 限制 | 僅 VCGC 候選、環境只稽核、原碼不外送、不寫回原檔 |
| 模組化、簡化、整合 | `1 / unify` | v0300 凍結交付；原生註冊待驗 |
| 全景三輪、AST 修復、全面複驗 | `2 / sweep` | v0300 凍結交付；PC 實機待驗 |
| 共用流程 | `both` | 同一個 Python 入口 |
| 測試 | 107/107 | Linux 隔離測試通過 |
| 原生發號／啟用 | VCGC owner manager | 等待原生收據 |

- [v0311 完整故障／能力矩陣](v0311/VIA_Failure20_Matrix_v0311.md)
- [v0311 可篩選 HTML](v0311/VCGC_Toolkit_Matrix_v0311.html)
- [v0311 程式與操作方式](v0311/README.md)
- [原生註冊交付請求](v0311/VCGC_Toolkit_Integration_Request_v0311.json)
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

## 全景矩陣與加速器入口(2026-11-29 整合 #790 · #800 · #802)

- [VCGC 全景工具 / 指令矩陣](matrix_v0100/VCGC_ToolCommand_Matrix_v0100.md)(csv 同名;`python matrix_v0100/VCGC_ToolMatrix_v0101.py build` 重建)
- 加速器入口(原件 SHA 不動,先載加速器再交原件 main):`v0312/VIA_PanoramaFusionV0312_AccelRunner_v0101.py`(v0101 起頁面用鎖定視覺 token;v0100 照留)· `v0311/VIA_PanoramaFusionV0311_AccelRunner_v0100.py` · `telemetry_v0100/VIA_Telemetry_AccelRunner_v0101.py`(v0101 起逾時收整個程序群組、共用資源的 job 排隊不當失敗;v0100 照留)
- 自測:各入口 `--runner-selftest`;矩陣 `--selftest`。
