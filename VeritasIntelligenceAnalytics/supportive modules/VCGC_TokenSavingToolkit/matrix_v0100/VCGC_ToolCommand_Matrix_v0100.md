# VCGC 全景工具 / 指令矩陣(VCGC_ToolMatrix v0101)

由 `matrix_v0100/VCGC_ToolMatrix_v0100.py build` 重建;來源全是 VCGC 既有冊與唯讀動作,不另立正本、不發號、不啟用。

| 區 | 列數 | GREEN | YELLOW | GRAY | 其他 |
|---|---|---|---|---|---|
| ① 註冊工具 | 10 | 10 | 0 | 0 | 0 |
| ② 省 Token 動詞 | 16 | 16 | 0 | 0 | 0 |
| ③ 系統動詞 | 36 | 32 | 0 | 4 | 0 |
| ④ 工具包候選 | 4 | 0 | 0 | 0 | 4 |
| ⑤ 能力目錄 | 45 | 0 | 0 | 0 | 45 |
| ⑥ 加速器 | 36 | 22 | 1 | 13 | 0 |
| ⑦ 待上傳 | 5 | 0 | 0 | 0 | 5 |

## ① 註冊工具

| id | 名稱 | 系統 | 入口 | 指令 | 狀態 | 加速器 | 證據 | 備註 |
|---|---|---|---|---|---|---|---|---|
| VIA-SYS-0067 | accelerator | VCGC | VeritasCeleritas_v1141.py | 新檔帶 [VIA:ACCEL-BRIDGE] 橋(照現有檔頭抄);能力查詢:VIA_ACCEL.capability_report() | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | 加速器(VeritasCeleritas,經 SUP_MDL737 載入):執行緒預算 · 函式庫能力表 · 延遲載入 |
| VIA-TOOL-0181 | network | VCGC | VeritasAegisNexus_v1652.py | 新擷取檔帶 [VIA:NET-BRIDGE] 橋;出網一律經這支,不自己 requests / urllib | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | 唯一網路工具(VeritasAegisNexus,經 SUP_MDL740 NetUnified 載入):合規閘 · 反封鎖梯 · 代理 |
| VIA-TOOL-0184 | layout | VCGC | SUP_MDL743_GenericLayoutHub_v0110.py | 由引擎呼叫(def_run_praddle / def_run_batch);AI 不自寫版面解析 | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | 版面重組中樞(SUP_MDL743 GenericLayoutHub):PDF / 表格版面 · 導入 PRADDLE |
| VIA-TOOL-0182 | nlp | VCGC | SUP_MDL866_VIAUnifiedNLPOrchestrator_v0112.py | python3 "VeritasIntelligenceAnalytics/supportive modules/70_VRN_Rules/<鎖冊 nlp 那一支>" text --file <檔> --brief | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | 本地 NLP(CPU · 不出網):長文摘要 · L1 清洗 · 審查 |
| VIA-TOOL-0194 | token | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" <動詞> …(全部動詞:python3 "$E" verbs) | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | 省 Token 讀檔與全景:骨架卡 · 切片 · 日誌摘要 · 整夾索引 · 版本鏈 · 全景稽核(TEMP 快取)· 只看差異 · 安全修補 · 三回合正交探針與依賴圖分組修補(hydra) |
| VIA-TOOL-0195 | frame | VCGC | SUP_MDL755_VIAPolarsFrame_v0100.py | from SUP_MDL755 匯入 polars() / budget() / install_duckdb_guard();不自寫記憶體控管 | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | Polars 表格層(SUP_MDL755 VIAPolarsFrame):記憶體預算 · 不足溢寫 TEMP · DuckDB 記憶體守門 |
| VIA-TOOL-0224 | praddle | VCGC | VRN_ENG398_PraddleExtractor_v0100.py | 由 LAYOUT 或 VRN 引擎呼叫 run_pdf;VCGC 不代跑 VRN 的擷取 | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | PDF 擷取編排(VRN_ENG398 PraddleExtractor):pdfplumber / 原生 → RapidOCR → PaddleOCR × LAYOUT |
| VIA-TOOL-0229 | pdfplumber | VCGC | SUP_MDL746_PDFPlumberPlusHub_v0102.py | 由 PRADDLE / LAYOUT 鏈呼叫 | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | PDF 文字與表格抽取(SUP_MDL746 PDFPlumberPlusHub):原生抽取 · 判斷要不要 OCR |
| VIA-TOOL-0230 | ocr | VCGC | via_ocr_super_v0102.py | 由 PRADDLE / LAYOUT 鏈呼叫;各車道在自己的隔離境 | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | 隔離境 OCR 車道(via_ocr_super):逐行文字 + 座標 |
| VIA-TOOL-0265 | syscat | VCGC | CGC_MDL228_VIADBManager_v0107.py | 第一次(或換機)先 VIA_FROM_VCGC=YES python3 "$V" run CGC_MDL228_VIADBManager syscat build;之後 … syscat q @fam <家族名>(或 @code · @req · @wkf · @file · @tool · @lamp · @changed;或一句 SELECT) | GREEN |  | tools --json(鎖冊 × 引擎版本冊 × AI 功能卡) | 系統庫(CGC_MDL228 VIADBManager syscat):VIA 自己的檔 · 家族 · 編號 · 工具 · 需求 · 工作流 · 盤點站 · 鎖定帳建成一個唯讀 DuckDB,一句查詢回小卡 |

## ② 省 Token 動詞

| id | 名稱 | 系統 | 入口 | 指令 | 狀態 | 加速器 | 證據 | 備註 |
|---|---|---|---|---|---|---|---|---|
| TOKEN-read | read | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" read <檔或夾…> [--depth N] [--if-etag <etag>] | GREEN |  | verbs | 骨架卡:匯入 · 定義樹(行號 · 簽章 · 首行說明)· AST 問題;夾 = 一檔一行;.json 看兩層、.jsonl 看欄位次數與首末列 |
| TOKEN-slice | slice | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" slice <檔> <定義名\|Class.method\|JSON 路徑> [--if-etag <etag>] | GREEN |  | verbs | 只取一個定義的原始碼(帶行號);JSON 路徑 a.b[0] · [-1] · [*] · [鍵=值] |
| TOKEN-digest | digest | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" digest <日誌> | GREEN |  | verbs | 只留判決行;紅日誌誠實回 rc 1 |
| TOKEN-pack | pack | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" pack <夾> [--limit N] [--if-etag <etag>] | GREEN |  | verbs | 整夾索引(大到小 · 入口檔優先 · 略過原因計數) |
| TOKEN---if-etag | --if-etag | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" <read\|slice\|pack> … --if-etag <上次的 etag> | GREEN |  | verbs | 位元沒變回 304,沿用上一張卡;新對話不要帶 |
| TOKEN-chain | chain | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" chain <家族名\|任一版的檔> [--all] | GREEN |  | verbs | 版本鏈圖:誰是本體、誰蓋了誰、誰釘死前版名 |
| TOKEN-scan | scan | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" scan [--json] | GREEN |  | verbs | 全景稽核:治理七類 + 通用 AST 類,只報位置不改 |
| TOKEN-report | report | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" report | GREEN |  | verbs | 全景稽核的報告版(同 scan 的資料) |
| TOKEN-delta | delta | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" delta [--max N] | GREEN |  | verbs | 全景走快取跑一輪,只印差異與三數(應掃 · 已掃 · 略過);快照存 TEMP |
| TOKEN-fix | fix | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" fix [--apply] | GREEN |  | verbs | 先備份到 TEMP → 改 → ast.parse + compile + 重新稽核不變差,任一關不過自動還原;原子換檔 |
| TOKEN-tests | tests | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" tests | GREEN |  | verbs | 測試覆蓋清單 |
| TOKEN-cache | cache | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" cache [status\|clear] | GREEN |  | verbs | 看 / 清 TEMP 稽核快取(%TEMP%\VIA_token_cache\MDL158;VIA_TOKEN_CACHE 可改位置) |
| TOKEN-tools | tools | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" tools [--json] | GREEN |  | verbs | 省 Token 與支援工具註冊清單:每家現役檔 · VIA-TOOL 號 · 做什麼 · 何時用 · 指令 |
| TOKEN-verbs | verbs | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" verbs | GREEN |  | verbs | 本表:全部動詞 · 用法 · 何時用 · 做什麼 |
| TOKEN---selftest | --selftest | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" --selftest | GREEN |  | verbs | 本版自測 + 前版鏈自測 |
| TOKEN-hydra | hydra | VCGC | CGC_MDL158_VIAPanoramaAuditRepair_v0125.py | python3 "$E" hydra <夾或檔…> [--apply] [--json] [--out <檔>] [--workers N] [--max N] | GREEN |  | verbs | 三回合正交探針(語法匯入符號 · 介面契約 · 執行期邊界)→ 依賴圖影響半徑分 A 並行 / B 拓撲序 → --apply 只修機械可證的 ENCODING · BOM(備份 · 重掃不變差 · 不過就還原)→ 修前修後戰報(三數 · 新增必須 0);v0123:分區位(正本 / 倉副本 / 副本 / 凍結 / 收 |

## ③ 系統動詞

| id | 名稱 | 系統 | 入口 | 指令 | 狀態 | 加速器 | 證據 | 備註 |
|---|---|---|---|---|---|---|---|---|
| VCGC-verbs | VCGC SystemManager | VCGC | CGC_SystemManager_v0125.py | verbs --json | GRAY |  | verbs --json 沒回動詞表 | 裁定 ⑬:沒有這個動詞 = 灰,VCGC 不代補;交該系統補 |
| VDF-verbs | VDF SystemManager | VDF | VDF_SystemManager_v0212.py | verbs --json | GRAY |  | verbs --json 沒回動詞表 | 裁定 ⑬:沒有這個動詞 = 灰,VCGC 不代補;交該系統補 |
| VRN-verbs | verbs | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py verbs | GREEN |  | verbs --json | 薄尾 main() |
| VRN-resources | resources | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py resources | GREEN |  | verbs --json | 薄尾 main() |
| VRN-monitor | monitor | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py monitor | GREEN |  | verbs --json | 薄尾 main() |
| VRN-synchronizer | synchronizer | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py synchronizer | GREEN |  | verbs --json | 薄尾 main() |
| VRN-engine-matrix | engine-matrix | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py engine-matrix | GREEN |  | verbs --json | 薄尾 main() |
| VRN-provenance | provenance | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py provenance | GREEN |  | verbs --json | 薄尾 main() |
| VRN-extract | extract | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py extract | GREEN |  | verbs --json | 薄尾 main() |
| VRN-version | version | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py version | GREEN |  | verbs --json | 原生處理器 |
| VRN-tools | tools | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py tools | GREEN |  | verbs --json | 原生處理器 |
| VRN-test | test | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py test | GREEN |  | verbs --json | 原生處理器 |
| VRN-sync | sync | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py sync | GREEN |  | verbs --json | 原生處理器 |
| VRN-status | status | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py status | GREEN |  | verbs --json | 原生處理器 |
| VRN-records | records | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py records | GREEN |  | verbs --json | 原生處理器 |
| VRN-read | read | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py read | GREEN |  | verbs --json | 原生處理器 |
| VRN-peers | peers | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py peers | GREEN |  | verbs --json | 原生處理器 |
| VRN-parity | parity | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py parity | GREEN |  | verbs --json | 原生處理器 |
| VRN-page | page | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py page | GREEN |  | verbs --json | 原生處理器 |
| VRN-omniroute | omniroute | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py omniroute | GREEN |  | verbs --json | 原生處理器 |
| VRN-mcp | mcp | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py mcp | GREEN |  | verbs --json | 原生處理器 |
| VRN-links | links | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py links | GREEN |  | verbs --json | 原生處理器 |
| VRN-launch | launch | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py launch | GREEN |  | verbs --json | 原生處理器 |
| VRN-install | install | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py install | GREEN |  | verbs --json | 原生處理器 |
| VRN-help | help | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py help | GREEN |  | verbs --json | 原生處理器 |
| VRN-health | health | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py health | GREEN |  | verbs --json | 原生處理器 |
| VRN-graphify | graphify | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py graphify | GREEN |  | verbs --json | 原生處理器 |
| VRN-engines | engines | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py engines | GREEN |  | verbs --json | 原生處理器 |
| VRN-conform | conform | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py conform | GREEN |  | verbs --json | 原生處理器 |
| VRN-conflict | conflict | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py conflict | GREEN |  | verbs --json | 原生處理器 |
| VRN-closeout | closeout | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py closeout | GREEN |  | verbs --json | 原生處理器 |
| VRN-catalog | catalog | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py catalog | GREEN |  | verbs --json | 原生處理器 |
| VRN-bridges | bridges | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py bridges | GREEN |  | verbs --json | 原生處理器 |
| VRN-backup | backup | VRN | VRN_SystemManager_v0290.py | VRN_SystemManager_v0290.py backup | GREEN |  | verbs --json | 原生處理器 |
| VQG-verbs | VQG SystemManager | VQG |  | verbs --json | GRAY |  | 找不到管理器尾版 | 裁定 ⑬:沒有 = 灰,VCGC 不代補 |
| VAP-verbs | VAP SystemManager | VAP | VAP_SystemManager_v0100.py | verbs --json | GRAY |  | verbs --json 沒回動詞表 | 裁定 ⑬:沒有這個動詞 = 灰,VCGC 不代補;交該系統補 |

## ④ 工具包候選

| id | 名稱 | 系統 | 入口 | 指令 | 狀態 | 加速器 | 證據 | 備註 |
|---|---|---|---|---|---|---|---|---|
| KIT-v0300 | v0300 | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0300.py | python v0300/VIA_PanoramaFusion_SuperEngine_v0300.py … | FROZEN | MARKER_ONLY | v0300 凍結交付 | 只有標記(假加速) |
| KIT-v0311 | v0311 | VCGC | v0311/VIA_PanoramaFusion_SuperEngine_v0311.py | python v0311/VIA_PanoramaFusionV0311_AccelRunner_v0100.py … | SUPERSEDED | RUNNER | #790 · 測試 164 | #790 · VIA_PanoramaFusionV0311_AccelRunner_v0100.py |
| KIT-v0312 | v0312 | VCGC | v0312/VIA_PanoramaFusion_SuperEngine_v0312.py | python v0312/VIA_PanoramaFusionV0312_AccelRunner_v0101.py … | CANDIDATE_NOT_ACTIVATED | RUNNER | 測試 222 · HTTP/DOM 14 · 原生 PENDING | #800 · VIA_PanoramaFusionV0312_AccelRunner_v0101.py |
| KIT-telemetry-v0100 | telemetry v0100 | VCGC | telemetry_v0100/VIA_Telemetry_AutoTuner_Engine_v0100.py | python telemetry_v0100/VIA_Telemetry_AccelRunner_v0101.py … | CANDIDATE | RUNNER | 測試 72 · 原生掛載 PENDING_OWNER_RECEIPTS | #802 · VIA_Telemetry_AccelRunner_v0101.py |

## ⑤ 能力目錄

| id | 名稱 | 系統 | 入口 | 指令 | 狀態 | 加速器 | 證據 | 備註 |
|---|---|---|---|---|---|---|---|---|
| TS01 | 來源清冊與內容指紋 | VCGC | SCOPE |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 路徑、版本、權限 → 來源 ID 與 SHA-256；檔名相同但內容改變必須失效 |
| TS02 | 增量掃描與續跑 | VCGC | SCOPE |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 只解析新增或改變來源；掃描不完整不能把未讀到的來源當成刪除 |
| TS03 | read 與 ETag 重用 | VCGC | READ |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 已知版本重讀回傳未變；變更來源必須提供新內容或明確變更狀態 |
| TS04 | slice 與 AST 定位 | VCGC | READ |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 以符號、行號、頁碼或資料欄位取必要區段，附基準指紋 |
| TS05 | 本機中英文檢索 | VCGC | READ |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | DuckDB 管理詞項與排序；中文分詞或 n-gram 與程式符號分開處理 |
| TS06 | Graphify 受影響範圍 | VCGC | GRAPH_AST |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 由依賴圖選取相關模組與測試；保留圖譜版本和未覆蓋節點 |
| TS07 | 精準 SQL 讀取 | VCGC | READ |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 選必要欄、時間與資料集版本，利用 Parquet 欄位與條件裁剪；保留查詢參數 |
| TS08 | 未命中與缺口摘要 | VCGC | SCOPE |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 回傳已查範圍、缺少來源及下一個精準查詢，限制反覆全景重掃 |
| TS09 | FULL／DELTA 交接 | VCGC | HANDOFF |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 只對確認持有基準的接收端送差異；缺基準改發完整包 |
| TS10 | 證據卡與原文取回 | VCGC | READ |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 先送證據 ID、摘要與定位；需要時按 ID 取完整片段 |
| TS11 | 工具輸出摘要 | VCGC | READ |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 通過項回數量與收據；失敗保留錯誤、預期／實際值與原文入口 |
| TS12 | 故障指紋去重 | VCGC | READ |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 相同故障合併顯示次數，保留各次事件、首次和最近版本 |
| TS13 | Headroom 類內容壓縮 | VCGC | READ |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | JSON、程式、日誌與文字分別處理；小內容或未節省時可透傳 |
| TS14 | 必保欄位驗證 | VCGC | READ |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 數字、負號、日期、股號、Adj 欄位、單位、公式、來源與 RC 不可遺失 |
| TS15 | 表格共用結構 | VCGC | READ |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 表頭與契約只交一次，列值保留主鍵、型別及缺值語意 |
| TS16 | 相同內容重複傳送抑制 | VCGC | READ |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 重用受權限約束的證據參照；接收端沒有內容時不能只給指紋 |
| TS17 | 任務範圍裁剪 | VCGC | SCOPE |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 載入目標、限制、所需系統與可用資料，排除無關歷史 |
| TS18 | Skills 按需載入 | VCGC | ROUTE_MEMORY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 常駐僅保留最小目錄；完整規則在符合任務時載入 |
| TS19 | MCP 工具清單分組 | VCGC | ROUTE_MEMORY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 按治理、資料、文件、計算與顯示選工具組，計入清單本身的 Token 成本 |
| TS20 | 固定規則前綴 | VCGC | HANDOFF |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 穩定規則與變動事件分開排序，保留供應商可利用的快取前綴 |
| TS21 | 分層記憶 | VCGC | ROUTE_MEMORY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 區分本輪任務、專案決策、長期教訓，依相關性與版本查詢 |
| TS22 | 記憶失效與衝突 | VCGC | ROUTE_MEMORY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 原始碼、政策或資料版本改變時重驗；互斥結論保留各自來源 |
| TS23 | 跨 AI 接手摘要 | VCGC | HANDOFF |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 固定交付任務、基準、證據、結果、待辦與續跑點 |
| TS24 | 共用術語與規則版本 | VCGC | GRAPH_AST |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 沿用 VIA 命名與字典，減少重複解釋；同名異義按系統分開 |
| TS25 | 按能力與預算選模型 | VCGC | ROUTE_MEMORY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 分類、擷取、程式修改與裁定分開設定；品質門檻限制低價路由 |
| TS26 | 模型結果快取 | VCGC | ROUTE_MEMORY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 鍵含任務、來源、模型、參數、規則、權限及契約；有副作用的操作不快取重播 |
| TS27 | 重試與循環偵測 | VCGC | VERIFY |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 同樣輸入與失敗反覆出現時停止，回傳診斷及可續跑點 |
| TS28 | 有條件的獨立覆核 | VCGC | VERIFY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 僅在契約變更、安全或互相矛盾時增加覆核；用量計入整個任務 |
| TS29 | 有界任務與併行 | VCGC | VERIFY |  | PENDING |  | LOCAL_STATIC_OR_EXISTING_ROUTE | 避免重複掃描與寫入碰撞；依 RAM、CPU 及資料庫所有權排程 |
| TS30 | Task Observer 改善回路 | VCGC | ROUTE_MEMORY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 將有效糾正轉成精簡規則與回歸案例，量測後續重犯率 |
| TS31 | Token 與費用帳本 | VCGC | ROUTE_MEMORY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 逐次記錄估算、實耗、快取、輸出、重試、觀察與取回成本 |
| TS32 | A/B 與發布決策 | VCGC | VERIFY |  | PENDING |  | OWNER_ADAPTER_OR_NATIVE_EVIDENCE_REQUIRED | 同任務、同資料比較正確率、總用量、費用與時間；只有對應版本證據能啟用 |
| EXT01 | Claude Code Setup | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 盤點專案；推薦 MCP、Skills、Hooks、專用覆核及快捷流程；檢查重複配置；產生設定差異 |
| EXT02 | ECC | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 按專案選取技能；建立開發、測試、研究及安全設定；整合 Hooks；檢查代理能力；記錄有效規則 |
| EXT03 | claude-mem | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 擷取工作事件；形成摘要；按專案搜尋歷史；注入相關記憶；回查原始證據；撤回過期記憶 |
| EXT04 | OmniRoute | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | ADAPTER_IMPLEMENTED_NATIVE_PENDING | 建立模型能力清冊；按任務與預算選路；檢查額度；有界備援；記錄模型、費用與失敗原因 |
| EXT05 | Headroom | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 按內容類型壓縮；保留原文取回；保護關鍵欄位；量測節省；必要時回退原文 |
| EXT06 | Task Observer | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 記錄糾正與重複工作；歸類失敗；提出技能候選；產生規則差異；追蹤改善效果 |
| EXT07 | Hallmark | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 頁面結構檢查；視覺一致性；制式樣式偵測；受限改版建議 |
| EXT08 | Anatomy | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 產生系統運作解說；互動拆解圖；流程教學；圖上來源與說明 |
| EXT09 | Impeccable | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 排版、留白及對比檢查；無障礙；窄螢幕；元件一致性；操作回饋檢查 |
| EXT10 | Ponytail | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 限定最小修改；檢查既有功能可重用性；減少不必要抽象與依賴；精簡重複流程 |
| EXT11 | Matt Pocock Skills | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 需求澄清；共用術語；決策紀錄；任務拆分；工程交接與重構方法 |
| EXT12 | Cloudflare Security Audit | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 架構與信任邊界盤點；覆蓋清冊；漏洞候選；獨立驗證；結構化發現與報告 |
| EXT13 | REA | VCGC | EXTERNAL_SUPPORT |  | PENDING |  | PLANNED_NOT_INSTALLED_BY_ENGINE | 應用行為調查；模組及呼叫關係；執行時證據；必要的二進位分析；結果比對 |

## ⑥ 加速器

| id | 名稱 | 系統 | 入口 | 指令 | 狀態 | 加速器 | 證據 | 備註 |
|---|---|---|---|---|---|---|---|---|
| PY-matrix_v0100/VCGC_ToolMatrix_v0100.py | VCGC_ToolMatrix_v0100.py | VCGC | matrix_v0100/VCGC_ToolMatrix_v0100.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-matrix_v0100/VCGC_ToolMatrix_v0101.py | VCGC_ToolMatrix_v0101.py | VCGC | matrix_v0100/VCGC_ToolMatrix_v0101.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-telemetry_v0100/VIA_Telemetry_AccelRunner_v0100.py | VIA_Telemetry_AccelRunner_v0100.py | VCGC | telemetry_v0100/VIA_Telemetry_AccelRunner_v0100.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-telemetry_v0100/VIA_Telemetry_AccelRunner_v0101.py | VIA_Telemetry_AccelRunner_v0101.py | VCGC | telemetry_v0100/VIA_Telemetry_AccelRunner_v0101.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-telemetry_v0100/VIA_Telemetry_AutoTuner_Engine_v0100.py | VIA_Telemetry_AutoTuner_Engine_v0100.py | VCGC | telemetry_v0100/VIA_Telemetry_AutoTuner_Engine_v0100.py |  | GREEN | RUNNER | ast.parse(不執行) | VIA_Telemetry_AccelRunner_v0101.py |
| PY-telemetry_v0100/test_telemetry_autotuner_v0100.py | test_telemetry_autotuner_v0100.py | VCGC | telemetry_v0100/test_telemetry_autotuner_v0100.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0300.py | VIA_PanoramaFusion_SuperEngine_v0300.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0300.py |  | YELLOW | MARKER_ONLY | ast.parse(不執行) | 只有標記(假加速) |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0301.py | VIA_PanoramaFusion_SuperEngine_v0301.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0301.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0302.py | VIA_PanoramaFusion_SuperEngine_v0302.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0302.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0303.py | VIA_PanoramaFusion_SuperEngine_v0303.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0303.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0304.py | VIA_PanoramaFusion_SuperEngine_v0304.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0304.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0305.py | VIA_PanoramaFusion_SuperEngine_v0305.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0305.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0306.py | VIA_PanoramaFusion_SuperEngine_v0306.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0306.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0307.py | VIA_PanoramaFusion_SuperEngine_v0307.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0307.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0308.py | VIA_PanoramaFusion_SuperEngine_v0308.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0308.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0309.py | VIA_PanoramaFusion_SuperEngine_v0309.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0309.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/VIA_PanoramaFusion_SuperEngine_v0310.py | VIA_PanoramaFusion_SuperEngine_v0310.py | VCGC | v0300/VIA_PanoramaFusion_SuperEngine_v0310.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/test_panorama_fusion_v0300.py | test_panorama_fusion_v0300.py | VCGC | v0300/test_panorama_fusion_v0300.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0300/test_panorama_fusion_v0301.py | test_panorama_fusion_v0301.py | VCGC | v0300/test_panorama_fusion_v0301.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0300/test_v0300_workflow.py | test_v0300_workflow.py | VCGC | v0300/test_v0300_workflow.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0300/test_v0301_workflow.py | test_v0301_workflow.py | VCGC | v0300/test_v0301_workflow.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0311/VIA_PanoramaFusionV0311_AccelRunner_v0100.py | VIA_PanoramaFusionV0311_AccelRunner_v0100.py | VCGC | v0311/VIA_PanoramaFusionV0311_AccelRunner_v0100.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0311/VIA_PanoramaFusion_SuperEngine_v0311.py | VIA_PanoramaFusion_SuperEngine_v0311.py | VCGC | v0311/VIA_PanoramaFusion_SuperEngine_v0311.py |  | GREEN | RUNNER | ast.parse(不執行) | VIA_PanoramaFusionV0311_AccelRunner_v0100.py |
| PY-v0311/test_guarded_v0311.py | test_guarded_v0311.py | VCGC | v0311/test_guarded_v0311.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0311/test_panorama_fusion_v0311.py | test_panorama_fusion_v0311.py | VCGC | v0311/test_panorama_fusion_v0311.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0311/test_resilience_v0311.py | test_resilience_v0311.py | VCGC | v0311/test_resilience_v0311.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0311/test_v0311_workflow.py | test_v0311_workflow.py | VCGC | v0311/test_v0311_workflow.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0312/VIA_PanoramaFusionV0312_AccelRunner_v0100.py | VIA_PanoramaFusionV0312_AccelRunner_v0100.py | VCGC | v0312/VIA_PanoramaFusionV0312_AccelRunner_v0100.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0312/VIA_PanoramaFusionV0312_AccelRunner_v0101.py | VIA_PanoramaFusionV0312_AccelRunner_v0101.py | VCGC | v0312/VIA_PanoramaFusionV0312_AccelRunner_v0101.py |  | GREEN | REAL | ast.parse(不執行) | 語法樹真匯入 |
| PY-v0312/VIA_PanoramaFusion_SuperEngine_v0312.py | VIA_PanoramaFusion_SuperEngine_v0312.py | VCGC | v0312/VIA_PanoramaFusion_SuperEngine_v0312.py |  | GREEN | RUNNER | ast.parse(不執行) | VIA_PanoramaFusionV0312_AccelRunner_v0101.py |
| PY-v0312/test_desktop_v0312.py | test_desktop_v0312.py | VCGC | v0312/test_desktop_v0312.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0312/test_guarded_v0312.py | test_guarded_v0312.py | VCGC | v0312/test_guarded_v0312.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0312/test_panorama_fusion_v0312.py | test_panorama_fusion_v0312.py | VCGC | v0312/test_panorama_fusion_v0312.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0312/test_resilience_v0312.py | test_resilience_v0312.py | VCGC | v0312/test_resilience_v0312.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0312/test_ui_dom_v0312.py | test_ui_dom_v0312.py | VCGC | v0312/test_ui_dom_v0312.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |
| PY-v0312/test_v0312_workflow.py | test_v0312_workflow.py | VCGC | v0312/test_v0312_workflow.py |  | GRAY | TEST | ast.parse(不執行) | 測試檔(橋規只管引擎) |

## ⑦ 待上傳

| id | 名稱 | 系統 | 入口 | 指令 | 狀態 | 加速器 | 證據 | 備註 |
|---|---|---|---|---|---|---|---|---|
| HOST-01 | VIA_HostRun_20261129.py | VCGC | Downloads/VIA_HostRun_20261129.py |  | NOT_IN_REPO | UNKNOWN | AI 讀不到主機 Downloads | 主機一鍵實跑紀錄器(檔名推斷;內容未見) |
| HOST-02 | VIA_HostDedup_20261129.py | VCGC | Downloads/VIA_HostDedup_20261129.py |  | NOT_IN_REPO | UNKNOWN | AI 讀不到主機 Downloads | 主機去重(檔名推斷;內容未見) |
| HOST-03 | VIA_DownloadsPurgeRegistered.py | VCGC | Downloads/VIA_DownloadsPurgeRegistered.py |  | NOT_IN_REPO | UNKNOWN | AI 讀不到主機 Downloads | 清 Downloads 已入倉檔(會刪檔;上傳後要先看刪除條件) |
| HOST-04 | VIA_DownloadsDedup.py | VCGC | Downloads/VIA_DownloadsDedup.py |  | NOT_IN_REPO | UNKNOWN | AI 讀不到主機 Downloads | Downloads 去重(會動檔;上傳後要先看) |
| HOST-05 | VIA_ForgeGuard_SuperEngine_v0100.py | VCGC | Downloads/VIA_ForgeGuard_SuperEngine_v0100.py(+ .zip) |  | NOT_IN_REPO | UNKNOWN | AI 讀不到主機 Downloads | ForgeGuard 超級引擎(內容未見) |
