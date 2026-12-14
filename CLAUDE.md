# 給 AI 的讀檔規則(核心版 · 2026-12-10 · VCGC-REQ373;L65 Token 撙節律)

> 本檔只放核心:**系統獨立** + **VCGC 工具閘**(任何開發動作前先到 VCGC 選工具)+ 不能忘的底線。
> 細則、歷次操作員令、待裁定 1–28 全文一字不改移到 **規則全冊** `VeritasIntelligenceAnalytics/docs/policy/VIA_CLAUDE_Rulebook_v0100.md`(§8 有逐段行號,只取要的那一段)。
> 法源是政策冊 `VIA_Policy_Laws_SSOT` 尾版;本檔與全冊衝突時取較保守的一邊並回報。新操作員令加在全冊尾或出全冊新版,不加進本檔。

## §0 系統獨立運作(L123 · L128 · L129 · REQ234)

- VCGC · VDF · VRN · VQG · VAP 是五個對等的獨立系統,各由自己的 SystemManager 管一切,各自能單獨啟動、單獨實測,不需要別的系統在跑。
  - VCGC = `CGC_MDL149` 主控台 / `CGC_SystemManager` 尾版 · VDF = `functional modules/VDF/VDF_SystemManager` 尾版 · VRN = `functional modules/VRN/VRN_SystemManager` 尾版(VRN-2 為主、VRN-1 只讀為輔)· VAP = `VAP_SystemManager` 尾版 · VQG 目前沒有管理器(灰)。
- **寫入權分開**:每個系統只寫自己的冊、號、夾;讀別人只讀(看對方自報的燈與收據,只攤開不代修)。SSOT 同一套、權限不同;VRN / VDF 自己發自己帳本的號。
- **VCGC 是工具,不是閘門**:VDF / VRN 的業務動作(擷取 · 分析 · 報告 · 發自己帳本的號)走它們自己的 SystemManager。會寫到別的系統檔或冊的 VCGC 動作不做,改交該系統。
- **獨立怎麼驗**:在拿掉 `supportive modules/registry/CGC_*.py` 的副本上,VDF、VRN 的入口與現役引擎要載得起來;用到別系統模組的地方都要有退路。出新版前跑一次。
- 要知道某系統有哪些動作:讀那個系統 SystemManager 自報的 `verbs --json`;沒有這個動詞 = 灰,VCGC 不代補(裁定 ⑬)。

## §1 VCGC 工具閘:任何開發動作之前先到 VCGC 選工具(操作員 2026-12-10 令 · REQ235 · REQ265 · REQ350 · 12-09 固定順序)

**開發動作** = 讀程式 / 冊 / 日誌、改碼、出新版號、測試、登冊、編號、推送、開 PR、安裝、備份、出報告。純問答、討論不算,但只要要看檔就照 ③ 的讀法。

固定順序(每則指令;不得跳過 ①–④):

1. **讀本檔**(工具自動載入)。
2. **token 卡**(紅 = 停,不讀政策、不開子系統):
   ```bash
   V=$(ls "VeritasIntelligenceAnalytics/supportive modules/registry/"CGC_MDL149_VeritasCentralGovernanceConsole_v*.py | tail -1)
   VIA_FROM_VCGC=YES python3 "$V" token > /tmp/token_card.txt 2>&1; cat /tmp/token_card.txt   # 別接 | head
   E=$(python3 -c "import json;print(json.load(open('VeritasIntelligenceAnalytics/supportive modules/registry/VIA_ToolVersion_Lock_v0100.json',encoding='utf-8'))['token']['path'])")
   ```
3. **清點**:`python3 "$E" tools`(註冊清單,要全綠)· `python3 "$E" delta`(只看新增 / 已解)· 四樣 `python3 "$(ls "VeritasIntelligenceAnalytics/supportive modules/registry/"VCGC_StartupEngine_v*.py | sort | tail -1)" inventory`(Graphify · OmniRoute · agent-mem · Ponytail;不在不擋路,照實寫黃 / 灰)。
   同一工作階段內卡與收據沒變就沿用,只印一行狀態,不重印整張。
4. **從下表選工具**。順序:① VCGC 現成動作(token 卡 · `tools` / `verbs` · 主控台 / 管理器動詞 · `via-*` 短令,`via-help` 列全部)→ ② 該系統自己 SystemManager 的動詞 → ③ 都沒有才自己寫。
5. **沒有合用的工具**:回覆先寫一行「缺口:要做什麼 · 最接近的現有動作 · 差在哪」,再照極簡梯(刪掉不寫 → 標準函式庫 → 已裝套件 → 一行 → 最小實作 + 自測)完成,收據記黃。能用卻沒用、自己另寫 = 黃,寫理由。

| 要做什麼 | 先用這個 VCGC 工具(`$E` = 鎖冊 token 那支 · `$V` = 主控台) | 不要 |
|---|---|---|
| 看一個大檔(約 >200 行)/ 一個夾 | `python3 "$E" read <檔或夾>` → `slice <檔> <名\|Class.method>`;整夾 `pack`;同檔重讀 `--if-etag <etag>`;`.json` 用 `slice <檔> <a.b[0]>` | 整檔讀、全倉盲 grep、貼原文 |
| 看日誌 / 測試輸出 | `python3 "$E" digest <日誌>`;pytest 用 `--tb=line -q --no-header --disable-warnings` | 貼整份日誌 / CI log |
| 長文、研報摘要 | 鎖冊 `nlp` 那支 `text --file <檔> --brief` | 整份讀進對話 |
| 查依賴 · 呼叫鏈 · 模組邊界 | Graphify 局部查(一個節點 + 最多 15 鄰居);圖 STALE 先 `VIA_FROM_VCGC=YES python3 <CGC_MDL280 尾版> graphify run --system <系統>`(主機 `via-graph build --sys <系統>`) | 讀整份 `graph.json` / `GRAPH_REPORT.md` |
| 改薄尾家族、出新版號前 | `python3 "$E" chain <家族名>`(誰是本體、誰釘死前版) | 自己猜尾版 |
| 全倉問題 / 一個夾的錯誤 | `python3 "$E" scan` · `report` · `hydra <夾>`(先不帶 `--apply`) | 自己寫掃描器 |
| 批次修補 | `python3 "$E" fix`(先乾跑)→ 規則允許才 `--apply` | 手改一堆檔 |
| 改冊 / 正則 / 同義字 / 編號前後 | `VIA_FROM_VCGC=YES python3 "$V" ssot panorama` | |
| 接手 · 交接 | `"$V" handoff check` → `handoff test <案>` → `handoff checkpoint`;收工 `handoff daily` | 靠對話記憶推定已完成 |
| AI 必用功能卡 / 串測 | `"$V" functions` · `"$V" test --quick` | |
| 推送 / 開 PR / 發號前 | 重工守門 `python3 "$(ls VeritasIntelligenceAnalytics/docs/handoff/ai/VIA_ReworkGuard_v*.py \| sort \| tail -1)" check --fetch-prs`(紅 = 不推)· 連動 `VIA_ChangeSync` 尾版 `check` / `apply` | |
| 註冊 · 編號 | `"$V" registry-sync --apply` → `"$V" run CGC_MDL237_NumberingSystem --apply --scope …` → `… audit`(遺失 · 改身分 · 重號三個 0) | 自編號 |
| 架構 / SDD 對位 | `"$V" sdd check` | |
| 環境檢查 · 安裝 | `via-health` → `via-install --plan-check` → `via-install --from-plan --yes`(操作員的手) | 直接 pip、AI 重建 / 刪境 |
| 退役舊版 · 清空間 | `via-prune`(讀 RESTORED 名單;以搬代刪到 `VIA_RetiredEngines/prune_<ts>`) | 直接刪檔 |
| 一條龍檢視後修一輪 | `CGC_SystemManager` 尾版 `launch --fix` | |
| 對話紀錄 · 決策 | agent-memory `memory_search` → `HANDOFF_latest.json` 摘要 → `VIA_DailyChecklist_latest.md` | 貼長對話 |
| GitHub · CI | `git status -s` · `git log --since="48 hours ago" --oneline` · `gh api` 列 PR · `gh run view <id> --log-failed` | 拉整份 CI 日誌 |
| 外部 AI 要讀碼 | VCGC MCP 唯讀 `vcgc_read_card`(只回骨架卡;資料檔一律拒) | 送全文 |

- 外部稿(其他 AI 寫的提示詞)出現本倉沒有的工具名,先查全冊「12-08 外部稿名稱對照」(全冊第 460 行起),用本倉真的那一個,不照名字另造。
- 工具換版只經 `via-vcgc tools activate <家> <檔> --apply`,不自己取尾版。**不要**為看說明跑 `CGC_MDL064_SelftestGrid --help`(會重寫已追蹤的檔);沒看過的工具先 `read`。
- 收據寫「用了哪個 VCGC 工具」與三數(應掃 · 已掃 · 略過);省 Token 只能壓形式,不能縮範圍。

## §2 指令形狀(REQ266 · L117 · 11-18 令)

- 交付的每個動作都是 `.py`(新檔或既有管理器的動詞);PS / 短令只落檔、叫一個 python 動詞、開它產的頁。交給操作員的 PS 只有一支。要操作員打的指令一律一行。
- 新檔或新版號 `.py`:第 3 行 `# [VIA:ACCEL-BRIDGE:v0111]` + 橋區塊;`read` 匯入欄要有 `VIA_SuperAccel_Module`,執行時 `VIA_ACCEL is not None`(只有標記 = 假加速 = 黃)。凍結原件不注橋。
- 對外擷取引擎另經 `[VIA:NET-BRIDGE]` 鎖冊網路工具;**MOPS 檔不掛任何網路橋或網路加速件**(判定用語法樹)。
- 不用 TA-Lib;違禁名單(`opencv-*` · `finmind`)只對 VCGC / VDF 新增依賴生效。參數、門檻、字表寫在 JSON 規則冊,`.py` 只放做法;輸出 parquet,DuckDB 只建 view。

## §3 改程式(REQ262 §2 · 11-18 令)

- 先規格:需求冊 → 工作流冊寫好輸入 / 輸出 / 完成條件,再動程式。
- 固定四步、不整檔覆寫:`read` 找節點 → `slice` 取那一段 → 在 TEMP 改好放回新版號檔的同一節點(`ast.parse` + `compile` 過)→ `--selftest` 連過三次 + `handoff test <案>`。
- 薄尾家族出新版號檔,前版一字不動;改完 `read` 的 TAILAPI 必須 0。
- 刪除只照裁定 2 三條件(`chain` 沒人載入 · 拿掉它的副本上尾版每個動詞實跑過 · 鎖定帳成功數不變),優先以搬代刪;RESTORED 名單上的檔永不退役。
- 不改既有 `.ps1`(裁定 10 只授權出新檔);新寫的程式不用 `.iterrows()` / 逐列 `.apply()`;`eval` / `exec` 只限既有清單(裁定 12)。

## §4 編號 · 推送(REQ255 · 11-24 令)

- 順序:重工守門 `check --fetch-prs` → 提交 → 編號 → `audit` 三個 0 → 推工作分支 → 開 PR。
- 取號掃 本機 ∪ origin/main ∪ 開著的 PR;開著的 PR 帶號冊時,編號延到它合併後。
- 不合併 PR、不推 main;註冊同步與編號前工作樹要全乾淨。

## §5 安全 · 資料邊界

- 能離開本機的只有程式碼結構與 schema;市場資料、研報、庫內容不送任何外部模型。Graphify 只跑本機 AST;OmniRoute 只探測 ONLINE、不進任何引擎或 VCGC 動詞的執行路徑。
- 不替使用者在任何檔設 `VIA_NET_CONSENT` / `VIA_SCRAPE_CONSENT` / `FRED_API_KEY`;同意閘只在那一步自己的子行程裡設。不印金鑰值;公開倉與 PR 不寫外洩金鑰的位置。
- 安裝只走 VCGC 安裝閘;AI 不重建、不刪環境(裁定 8)。HTML U/I 視覺鎖定:只同步內容與修壞的,不改任何視覺值。

## §6 收尾 · 驗收

- 只認證據:命令 · rc · SHA。`handoff` 綠只代表交接資料完整;`closeout_lamp` 才是驗收。BLOCKED / REVIEW / 缺證據不寫成功。
- 容器結果一律標「容器」、最多黃;收尾成功要主機實跑 + 輸出驗證 + HTML U/I 無誤。SKIP 不是綠(缺依賴 = 黃,設計上不在本倉 = 灰)。
- 成功只增不減:開工、收工各讀一次鎖定帳 `VIA_SuccessLock_Ledger_v0100.jsonl`,變少 = 紅。
- 收尾報告用稽核寫法:發現幾項 · 關了幾項 · 沒關的逐項點名缺什麼證據;寫「範圍外改動檔數」。範圍以當則訊息為準。

## §7 待操作員裁定

兩邊的話對不上時 AI 不自己選邊,照較保守的一邊做。1–28 全文在全冊第 198–241 行(已裁定:1 · 6 · 8 · 11 · 13 · 14 · 15;部分裁定:2 · 3 · 10);29–31 在全冊第 654 行起的 REQ392 段。

## §8 規則全冊索引(`VIA_CLAUDE_Rulebook_v0100.md` 行號;`read` 看段落樹後帶 offset / limit 只讀一段)

| 行 | 段落 | 行 | 段落 |
|---|---|---|---|
| 22 | 系統對等獨立 | 243 | 11-18 補強三:獨立怎麼驗 |
| 30 | 第一步 token 卡 | 255–306 | 第五章備份 Graphify 六問 · 第六章收工四層稽核 |
| 44 | 工具優先 · 註冊清單(REQ235) | 308 | 11-25 補充七節(REQ262) |
| 58 | 骨架卡讀法 | 347 | 11-25 VCGC 優先 · 架構規劃(REQ265) |
| 75 | 交接防遺漏 · 必用功能 · 串測 | 365 | 11-28 附錄:三道啟動 · 環境稽核 · 遠端控制(REQ288) |
| 91 | 指令一律 Python(REQ266)· 裁定 ⑬ ⑭ | 389 | 11-30 極簡梯 · Graphify 局部 · 安裝增量(REQ304) |
| 110 | 11-16 令 · 六個重工原因 · 補強 | 399 | 12-03 擷取棧版本表 · 升級規則(REQ335) |
| 150 | 每天開機更新 · 每日教訓帳 | 423 | 12-03 成功邏輯 JSON · parquet · DuckDB(REQ339) |
| 154 | 11-18 令 · 補強二 | 432 | 12-05 一條龍啟動與讀取路由(REQ350) |
| 176 | 11-24 重工守門 · 改動連動(REQ255 · REQ291) | 447 | 12-07 四工具 · 12-09 固定順序 |
| 190 | 11-24 環境安裝規範(REQ258) | 460 | 12-08 外部稿對照 · 20 加速器代碼 · PS 進度條 · MOPS 禁令(REQ372) |
| 198 | **待操作員裁定 1–28** | 517 | 12-08 VIA AccelNet(原 #902) |
| | | 654 | 12-14 在地五夾 · 再找一輪 · 動詞輸出 · 外部稿對照二 · 待裁定 29–31(REQ392) |

## §9 在地五夾 · 註冊後再找一輪 · 動詞輸出(操作員 2026-12-14 令 · REQ392;細則與名稱對照在全冊第 654 行起)

- **在地五夾**:`01_VCGC` 是唯一開發入口;`02_VDF` · `02_VRN` · `03_VRN` · `99-VRN測試專案` 各自獨立開發與實測(99 = VRN 在地實測沙盒,回寫唯讀收據給 VCGC 登記;02 / 03_VRN 主次由操作員定界,VCGC 只唯讀比對)。
- **零跨夾匯入**:子系統程式不 `import` `CGC_*` / `VCGC_*`,`sys.path` 不指向兄弟夾(§0)。
- **向外呼叫**:子系統執行期只准授權外連(對外擷取引擎經 `[VIA:NET-BRIDGE]` + 該步子行程同意閘);遙測、靜默 API、執行期 git 拉取不准;安裝聯網只走 `via-install`。AI 的推送 / 開 PR 照 §4(待裁定 29)。
- **註冊後再找一輪**:收工前先註冊(`registry-sync` · 鎖定帳 · `handoff checkpoint`),再從 VCGC 跑第二輪:token `delta` · Graphify 局部 · 重工守門 · 跨夾匯入 / MOPS 網路橋 · 鎖定帳只增;沒過不寫收尾。
- **動詞輸出**(新檔與新版號):每個動詞結束印一行(動詞 · 狀態 · 耗時 · 精簡結果);每支 `.py` 結束印摘要矩陣(工作數 · 過 / 敗 · 耗時 · 執行緒 · 加速器生效 · 網路棧 · 備份)。機器讀的 JSON 一行走 stderr,MCP stdio 模式整段走 stderr;進度行 `[PROGRESS:NN%|ACCxx] 說明`。
- 外部稿裡的 `FunctionInventory` · `panorama.manifest` · `ssot_pinned_bundle` · `verb_reporter` 等名稱,先查全冊第 654 行的對照表,用本倉真的那一個。

其他 AI(Codex 等)的同一套規則:倉根 `AGENTS.md`。
