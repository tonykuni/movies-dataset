# VIA AccelNet v0101

一個 Python 入口整合 Celeritas、舊版可移植運算與受治理的 JSON 網路探針。測試基準為 movies-dataset 提交 `0b9e310249bdf53a77fa9539a33951b316165525`。Python 3.12。本包保留來源與行號，原始碼候選輸出至另指定的新檔。

## VDF PC 分支與一鍵驗收

此包另外接入 via_01_vdf 的 PC 設定檔，從基準 `a9efe3c1` 整合，預設讀取交付提交 `71fe7587` 的 Celeritas v1147 與 AegisNexus v1653。movies-dataset 繼續依自己的 v1141／v1652 鎖冊運作。上傳的加速器修正與 JSON 探針在 [草稿 PR #4](https://github.com/tonykuni/via_01_vdf/pull/4)。

下載 ZIP 到 Downloads 後，以下 PowerShell 7 區塊會從已安裝的 Python 啟動。私有 GitHub 倉庫沿用目前使用者的 Git 授權；本機若已有指定版本，可將 `$env:VIA_VDF_PC_REPO` 設為該倉庫路徑。未設定時會將指定提交取到 LocalAppData 的獨立快取。執行需求為 Git 與 requirements-vdf-pc.txt 所列套件。

```powershell
$dir = Join-Path $env:LOCALAPPDATA 'VIA/AccelNet-v0101'
Expand-Archive -LiteralPath "$HOME/Downloads/VIA_AccelNet_v0101.zip" -DestinationPath $dir -Force
& "$HOME/envs/via_core_312/Scripts/python.exe" -X utf8 "$dir/start_vdf_pc.py"
```

啟動器依序執行 12 個整合測試、28 個上游測試、2 筆合成資料及 872 筆歷史 TPEx 報價回放。每次都讀回持久化的 Parquet、CSV 和以唯讀方式開啟的 SQLite。預設輸出位於 `%LOCALAPPDATA%/VIA/AccelNet/vdf-pc`，包含分階段收據與原始測試日誌。`VDF_PC_Windows.patch` 同步修正 Windows 的 SQLite 檔案控制代碼與 CRLF，並更新快照及鎖冊。讀入原鎖版時，先校驗 285 筆清單與 4 份補充目錄，再於獨立副本套用補丁；已修正版以固定 SHA 辨識。原有工作樹可以照常使用。

| VDF 指令 | 用途 |
|---|---|
| `vdf-pc <VDF repo> <out> --selftest` | 實跑上游的 20 個單元測試，保留詳細日誌。 |
| `vdf-pc <VDF repo> <out> --fixture` | 依照分支原生的五層工作流完成封閉測試。 |
| `vdf-pc <VDF repo> <out> --input <records.json>` | 處理實體 JSON，資料列至少含字串 ticker 與 date，保留代碼前置零，拒絕重複主鍵。 |
| `vdf-pc <VDF repo> <out> --url <url> --governance-repo <movies-dataset>` | 單次自適應 JSON 探針成功後，接入 VDF 的解析、序列化、存檔與讀回；外部連線由既有治理閘決定。 |

歷史樣本的範圍為 Git 內 2026/06/09 的四位數代碼與有效數字收盤價。raw_close 保留來源欄位，這份樣本用來驗證資料往返；結果不作還原價、扣當沖或即時報價認證。DuckDB 2.0.1 另行唯讀回查，逐筆比對 872 筆的 ticker、date、raw_close。收據與實體輸出收在 evidence/vdf-tpex，來源 SHA 在 evidence/vdf-market-source.json。

## Windows 啟動

將 ZIP 解壓縮後，從 PowerShell 7 執行 `& ".\Start_VIA_AccelNet.ps1" -Review`。若目前的規則限制執行下載的 PS1，可直接從同一個 PowerShell 工作階段呼叫已安裝的 Python：

```powershell
$p = "$HOME\envs\via_core_312\Scripts\python.exe"
$r = "$HOME\OneDrive\Documents\movies-dataset"
$a = Join-Path $PWD 'VIA_AccelNet.py'
& $p -X utf8 $a verify
if ($LASTEXITCODE -ne 0) { throw '測試失敗' }
& $p -X utf8 $a native $r
if ($LASTEXITCODE -ne 0) { throw '版本鎖冊失敗' }
& $p -X utf8 $a review
```

`native` 讀取受信任 checkout 的兩筆 SHA-256 鎖冊、驗證實際載入路徑並做分塊運算；輸出含現行對外資料閘狀態。`review` 使用本機 Graphify 查詢、Agent-Mem 的兩筆教訓及 OmniRoute 的實際 RTK 測試。部分工具未就緒時，其餘工具仍各自回報，整體 exit 1。

## 功能與使用範圍

| 指令 | 用途與可核實的結果 |
|---|---|
| `catalog`、`lookup <source> <symbol>` | 源檔 SHA-256、符號版本、定位與路由。程式可用 `via_catalog.resolve_compute(source,symbol,repo)` 取得已移植或與鎖定 Celeritas 語法樹相同的符號。舊版相異實作保留 `inventory` 身分。 |
| `generate <spec.json> <dir>` | 從已登記端點產生 Python 配接器。以內容 SHA-256 命名，最後原子切換 active.json。相同規格重跑產生相同結果。範例在 credentials-free.example.json。 |
| `probe <url> --repo <repo> --required <field>` | 對指定 JSON 網址最多一次 GET。200 驗證非空 JSON 與必要欄位；304 使用原資料；429/503 記住 Retry-After，冷卻期間零請求。403、轉向或錯誤內容回報失敗。受管 HTTPS 要求 aiohttp==3.14.3，外部連線須通過原倉既有網路閘。 |
| `candidate <in.py> <new.py>` | 以 AST 定位，在 docstring 與 future imports 之後插入執行緒預算初始化，編譯、保留編碼且不覆寫既存檔。 |
| `audit <repo> <out.csv>`、`stage <repo> <new.zip>` | 讀取 Git HEAD 的所有追蹤 Python blob，不含尚未提交的本機修改。含歷史、退役與測試檔。輸出檔案層級證據與差異計畫。 |
| `materialize AST_Candidates.zip <repo> <git-path> <new.py>` | 核實工作檔與候選檔兩個 SHA 後產生指定候選。Git 自動 CRLF 或本機已有修改時，請對本機檔使用 candidate 重新生成。 |
| `migrate <in.py> <spec.json> <new.py>` | 將可辨識、已登記 URL 的 `requests.get("…", timeout=…).json()` 轉交統一服務。對同一模組內其餘 requests 用途、別名衝突、不同參數或動態來源，保留原始模組等待核對。 |
| `guard-run <script.py> [args...]` | 在此受管 CPython 行程啟動入口前安裝 audit hook，未經受管服務的 socket.connect 會被攔下。適合 trusted 腳本驗收。計數範圍限本行程中 CPython 發出的該事件，子行程、原生 DLL、外部瀏覽器及其他事件須獨立驗收。應用自身的標準輸出照常輸出。 |
| `review --query adaptive_probe --port 20128` | 只查局部程式圖，離線索引教訓並取 Top-2，向本機 OmniRoute 讀 Caveman／RTK 設定並驗證失敗數保真。Ponytail 決策在 memory/lessons.md。 |

匯入已生成的模組時，部署環境必須能找到本包的 `via_boot` 和 `via_unified`。例如在目前的 PowerShell 中設定 `$env:PYTHONPATH = "$PWD$([IO.Path]::PathSeparator)$env:PYTHONPATH"`。呼叫外部資料的配接器需傳 `repo=Path(...)` 或設定 `$env:VIA_ACCEL_REPO = $r`。使用同步程式入口時採 `adaptive_probe`，已有事件迴圈時採 `await adaptive_probe_async(...)`。

## 本機工具與儲存

基本驗收只需 Python 標準庫。完整聯測採 Graphify（套件 graphifyy 0.9.127）、memsearch 0.4.27、可運作的本機 Milvus Lite、OmniRoute 3.8.54。這些工具可置於隔離環境；Graphify CLI 必須在 PATH 或目前 Python 的執行檔目錄，memsearch 必須可由執行 review 的 Python 匯入。若 Windows 的本機向量後端無法建立索引，review 會列出實際錯誤。OmniRoute 需已啟動，使用既有本機登入時在目前行程環境提供 VIA_OMNI_PASSWORD。密碼僅送往所選的 127.0.0.1 服務。

探針預設保存最近 32 筆、每筆上限 2 MiB 的驗證資料於 %LOCALAPPDATA%\VIA\AccelNet\probe.sqlite3。只保存附 ETag 或 Last-Modified 且允許共用快取的回應；不保存帶 Cookie、Vary、private 或 no-store 的內容。URL 使用 SHA-256 作為快取鍵。宣告檔與生成的工具保留原 URL，因此範例與登記清單應使用不含憑證的網址。若系統有並行呼叫，每個呼叫的請求上限各自計算。

## 驗收與未完成項目

- evidence/pytest.txt、acceptance.json 涵蓋本包測試、真實 HTTP 來回、現行原生後端、已追蹤模組注入前後等值。warm_hook_median_ns 僅量同一行程的快取呼叫。
- evidence/integrated-review.json 是三個工具與 Ponytail 政策經同一入口產生的收據。RTK 數字是針對一份測試輸出的工具估計。Agent-Mem 使用離線詞彙雜湊加 BM25。
- evidence/stage.json、python-coverage.csv、network-backlog.csv 可追到每支檔案與直接出網候選行。AST 呼叫比對屬靜態啟發式；間接匯入、動態派發與舊橋接可能漏記。編譯成功只代表候選可編譯。
- symbol_inventory.csv 有來源、公開符號、行號、AST SHA 和處理狀態。134 個輸入路徑涵蓋名稱符合 Celeritas、AegisNexus、Accel、NetUnified 的 Git Python 檔與可讀舊原檔。A01–A20 原始規格保存在 VIA_Accelerator_SSOT.v001.json。編號與符號清單不等於執行驗收。分享頁本輪未取得。
- 外部資料閘實測關閉。本次已驗收 loopback HTTP、自適應策略與鎖冊讀取。Windows、上游資料供應商與 VDF／VRN 生產流程須由各自環境取得實體收據。

修正後的 VDF 47 入口另以完整參數清單與現有自測在 Linux 重跑，47/47 通過（35 個既有自測、12 個啟動／綁定檢查）。逐入口結果在 evidence/vdf-47-entry-tests.json。GitHub 草稿 PR #4 以 `64318cab` 加入單次探針的跨行程回歸測試及既有 Windows／Ubuntu 驗收流程。工具收據與提交狀態可對照 [CI 47640400450](https://github.com/tonykuni/via_01_vdf/actions/runs/47640400450)。

上一版提交 `64318cab` 的 Git tree 共有 272 支 Python；已核對 272/272 個來源、3,782 筆類別／函式等定義、47/47 個命令的登記，並驗證 292 筆來源鎖。這些計數涵蓋新探針的全部七支程式與測試。

## v0101 網路更新

探針使用 `VIA_AccelNet.py probe <url> --repo <movies-dataset> --required <field> --max-age 60 --timeout 8 --output <file.json>`。來源允許快取時才在有效期內重用。預設每次向來源確認；無效回應保留已有的結果檔。

本版本已登記 273/273 支 Python、3,805 筆定義及 47 個命令，核對 293 筆來源鎖。十二次相同查詢的來源 GET 從 12 次降為 1 次。測量條件與歷史行情回放可查 evidence/network-update.json。

GitHub 雙平台驗收：[本次提交的 Windows 與 Ubuntu 工作紀錄](https://github.com/tonykuni/via_01_vdf/actions/runs/47643130415)。本機測試憑證與 HTTPS 快取收據見 evidence/https-probe.json，自動產生的適配器二次呼叫收據見 evidence/generated-probe.json。
