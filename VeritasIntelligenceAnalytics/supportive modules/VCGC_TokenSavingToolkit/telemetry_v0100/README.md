# VIA Telemetry AutoTuner · 獨立引擎 v0100

本機優先、獨立資料根目錄；不依賴 PanoramaFusion 或任何業務引擎才能啟動。以既有命令封套／可選記憶體 Action hooks 掛載，避免改寫全倉來源。

| 能力 | 本版狀態 |
|---|---|
| 時間／CPU／RSS／I/O | 真實 psutil／Python／subprocess 隔離測試通過；峰值為採樣觀測值 |
| 三流程 | 獨立 PID，冷啟動可序列執行；暖機與 owner 允許後可受控並行 |
| 持續調校 | 每輪後 maintain；另可啟動單例 daemon，每 60 秒維護 |
| River／LightGBM | 接線與預測契約已測替身；此環境未安裝，原生待驗 |
| Parquet ZSTD／DuckDB | 微批次與單 writer 接線已測替身；此環境缺套件，先保留 JSONL |
| PC 全量掛載 | 原生清冊、各 SystemManager 註冊與實機收據待驗 |

## 啟動與既有排程接線

首次可執行一行建立本機設定（不啟動業務）：

```powershell
python -X utf8 .\VIA_Telemetry_AutoTuner_Engine_v0100.py init
```

在既有 Python launcher／TaskScheduler action 外層使用 `run --action <ID> --system <OWNER> -- <原命令及原參數>`。既有 cwd、stdout、stderr 與退出碼保留，沒有 shell=True。命令含 .bat/.cmd 時拒絕直接隱式 shell。設定中的 jobs 必須由 owner 填妥並 enabled/approved，否則不執行。

既有程式具標準 main 契約時，可選 `observe-python --script <launcher.py> --sha256 <SHA> -- <原參數>`；只對本次載入副本掛 wrapper，函式回傳、例外、classmethod／staticmethod 保留，特殊 metaclass 不包。這不是對所有 Python launcher 的 ABI 保證，應先驗各 owner 的 main 契約。

現有 v0312 UI 的參照接線（從本引擎資料夾執行；PC 檔案需先下載到位）：

```powershell
python -X utf8 .\VIA_Telemetry_AutoTuner_Engine_v0100.py observe-python --script ..\PanoramaFusion_v0312\VIA_PanoramaFusion_SuperEngine_v0312.py --sha256 bd2bec3621b12bba6b40122498bff5a342bc805297cebe1371955d74623a32fd -- ui
```

共用維護程序：`daemon --interval 60`；同一 state root 只允許一個 daemon。`hooks --root <專案> --out <來源以外的新輸出夾>` 只產 manifest 優先的掛載計畫與 HTML，沒有原地注入、改 PS、刪舊版或直接改正式註冊冊。雲端排程的接線段落另有交付收據，不能當成 PC 掛載成功。

## 可直接放在 owner Action 入口

```python
from VIA_Telemetry_AutoTuner_Engine_v0100 import track_action

@track_action("OWNER_ACTION_ID", system="VCGC", units=1, batch=1)
def run_action() -> int:
    return 0
```

裝飾器宣告與模組匯入不建立資料夾或啟動採樣。實際呼叫時才啟動；同一 wrapper 重複掛載只量一次。使用 `VIA_TELEMETRY_CONFIG` 指定原生共用設定，子程序只取得不含業務 argv 的有效設定快照。

## 治理與調參界線

預設 allow_scale_up=false、冷啟動 1 道、單程序最多 2 threads、最多 6 slots；並行不是強制至少 3 道。需每個 action 有足夠同 epoch 的成功紀錄、實測 CPU/RAM 餘裕、落盤 profile 與 owner 允許，才逐步上調。下調與資源 HOLD 優先；單一失敗不阻斷無相依流程。共享寫入資源需填 exclusive_resources。

批次建議不會自動加到既有 CLI。只有 batch_parameter_enabled=true 且一整個 argv 元素為 `{batch_size}` 才替換。River／LightGBM 以本機 metadata 做參照情境預測，不越過 P95、即時資源及 profile 硬上限，也不改金融演算法。

原始遙測先以預設 32 列的原子微批次 JSONL、UTC 月分組寫入專用 state root；正常退出 flush，小於批次的待寫列在強制終止時仍可能未落盤。緩衝與 raw 儲存量有上限，滿時暫停記錄並回報，不刪來源。可選 exporter 驗證 Parquet event IDs 後才發布，再由單 writer 建 DuckDB 索引；失敗保留 raw，沒有 SQLite 假冒落湖。

不記錄業務參數、傳回值、金鑰、網路內容或例外訊息。CPU 與 RSS 為程序／觀測程序樹的採樣估計；共享程序／async 明列歸因限制。

## 20 項風險與內建處理

| ID | 風險 | 處理 |
|---|---|---|
| 01 | 遙測失敗蓋掉動作結果 | logging／sensor／storage fail-open，原例外與 rc 保留 |
| 02 | 結束 RSS 假稱峰值 | 獨立採樣 observed_peak；明列非 OS 絕對峰值 |
| 03 | 共享 cpu_percent 重設 | 採 cpu_times 累積差；不重設程序 CPU 基準 |
| 04 | 並行／async 資源誤歸因 | PROCESS_SHARED／ASYNC_THREAD_SHARED 與 overlapped 標記 |
| 05 | 執行緒假稱三獨立流程 | Popen 三個獨立 PID；依賴與失敗分開 |
| 06 | 高負載仍強迫至少三道 | 冷啟動 1 道；極端負載 HOLD，最大 6 道 |
| 07 | 調校建議未套入排程 | 即時安全上限與落盤 profile 取交集 |
| 08 | 升道太快／重複訓練 | 上調最多一步、60 秒冷卻、預設不升道 |
| 09 | 未知 batch 參數改壞原 argv | 只有 owner 啟用且完整參數等於 placeholder 才綁定 |
| 10 | 不同函式／版本歷史混用 | system／action／func／code epoch 與命令 SHA 對帳 |
| 11 | fork 後讀到父 PID | 重建 PID 所有權、採樣器與單例鎖 |
| 12 | 全倉 AST 覆寫剝掉註解 | 只出掛載計畫；程序封套或記憶體 wrapper，來源不變 |
| 13 | async／generator 契約損壞 | await／yield from 保留；async generator 不盲包 |
| 14 | DuckDB 多 writer 碰撞 | 單一 exporter OS 鎖；業務只寫 JSONL |
| 15 | 每事件一檔／中斷半筆 | 原子微批次 JSONL、Parquet tmp/fsync/replace、去重與原始片段保留 |
| 16 | 跨月紀錄錯分區 | 依 started_utc 的 UTC 月分組封存 |
| 17 | 模型誤判導致過度併行 | 時序 holdout、預測分母與有限值檢查；模型只提建議 |
| 18 | 業務資料與秘密進遙測 | schema 白名單；不記 args／return／環境／例外原文 |
| 19 | 同一資料庫並行寫入 | exclusive_resources 租約鎖；失敗相依者跳過 |
| 20 | 缺套件／假全量掛載 | 明列 PENDING_LIBRARIES 與原生收據缺口，不宣稱主機全綠 |

## 本輪證據

72 項 Linux 隔離測試通過；psutil、JSONL、獨立 subprocess 為真實執行，River／LightGBM／Parquet／DuckDB 為 adapter 契約替身，未宣稱原生套件通過。真實範例執行三個不同 PID（冷啟動序列），並觀測現有 v0312 UI 啟動器；來源 SHA 未改。

本包 hook_plan 是目前容器工作區的 DISCOVERY_ONLY 範例，不是 PC 全量清冊。Windows、原生 package 版本、正式 owner 發號、全排程覆蓋率、U/I 視覺與 closeout 都待主機證據。

## API 參考（只作實作依據，不自動連線）

- https://psutil.io/api/
- https://docs.pola.rs/api/python/stable/reference/api/polars.DataFrame.write_parquet.html
- https://duckdb.org/docs/2.0/guides/python/multiple_threads
- https://riverml.xyz/latest/api/linear-model/LinearRegression/
- https://lightgbm.readthedocs.io/en/latest/Parameters.html
