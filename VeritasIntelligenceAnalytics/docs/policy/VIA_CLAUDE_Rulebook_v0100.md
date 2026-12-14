<!-- VIA_CLAUDE_Rulebook_v0100 · 2026-12-10 · VCGC-REQ373 -->
# VIA AI 規則全冊(CLAUDE.md 全文移存,v0100)

> **這是什麼**:2026-12-10 以前 `CLAUDE.md` 的全文(main b2343916a + #903 + #904 合併後 499 行,SHA-256 `3f4ea376c7d04399fc9efccac6cc6bfe63f0419d86f36c3b700e1a4766e3c200`),一字不改移到這裡;
> 另把 #902 對 `CLAUDE.md` 的兩段(VIA AccelNet)收進來,原 #902 的待裁定「23」與 #903 撞號,改列 **28**。
> **怎麼用**:倉根 `CLAUDE.md` 只留核心與「VCGC 工具閘」;要查細則時用省 Token 工具只取一段,不整檔讀:
> `python3 "$E" read VeritasIntelligenceAnalytics/docs/policy/VIA_CLAUDE_Rulebook_v0100.md`(看段落樹)→ 帶 offset / limit 讀那一段。
> **改動規則**:新的操作員令加在本冊尾(或出 v0101,前版一字不動),不加進 `CLAUDE.md`;`CLAUDE.md` 只改索引那一行。
> 與 `CLAUDE.md` 核心衝突時,以政策冊 `VIA_Policy_Laws_SSOT` 尾版 → 已裁定項 → 本冊較保守的一邊為準,並回報。

---

# 給 AI 的讀檔規則(批707;L65 Token 撙節律)

> **本檔索引(2026-12-08 加;本檔是讀檔規則與操作員令的索引,法源是政策冊 `VIA_Policy_Laws_SSOT` 尾版)**
> ① 系統對等 · 第一步 token 卡 · 工具優先 · 骨架卡 → ② 交接 · 必用功能 · 串測 → ③ 指令一律 Python(REQ266)· 裁定 ⑬ ⑭
> → ④ 11-16 令 · 六個重工原因 · 補強 → ⑤ 11-18 令 · 11-24 重工守門 / 改動連動 / 環境安裝 → ⑥ **待操作員裁定 1–27**
> → ⑦ 第五章備份 · 第六章收工稽核 → ⑧ 11-25 補充七節 · VCGC 優先 → ⑨ 11-28 附錄 · 11-30 · 12-03 ×2 · 12-05 一條龍 · 12-07 四工具
> → ⑩ **12-08 外部稿名稱對照 · 20 加速器顯示代碼 · PS 進度條 · 下載即展開 · MOPS 網路禁令**(本檔最後一段)。
> 外部稿(其他 AI 寫的提示詞)裡出現本倉沒有的工具名,先查 ⑩ 的對照表,用本倉真的那一個,不照名字另造。

**系統對等獨立(政策 L123 修訂 L120 · L128 VRN 統稱 · L129 各自註冊;操作員 2026-11-13 令「VRN-2 為主 VRN-1 為輔 整合後通稱 VRN」「VRN VDF VCGC 獨立系統 各自註冊」)**:
VRN · VDF · VCGC(另有 VQG · VAP)各是獨立系統,各是自己系統的入口(VCGC = `CGC_MDL149` 主控台 · VDF = `VDF_SystemManager` 尾版 ·
VRN = `VRN_SystemManager` 尾版 / `ActivateVRN-2.py`:VRN-2 為主體,VRN-1(另一團隊的倉,不在本倉、只讀)為輔,經 `VRN2_PeerBridge` 借用補強),
互不干涉(不改他系統的正本 / 冊 / 號 / 檔)、互相只讀監控(看對方自報的燈與收據,只攤開不代修)、各自獨立運作。
系統名稱寫 VRN / VDF / VCGC / VQG / VAP;只有談來源、借用或倉位細節時才分開寫 VRN-1 / VRN-2(L123 ② 對系統名稱一項由 L128 取代)。
各系統各自以自己的代碼註冊(VIA-VRN-* · VIA-VDF-* · VIA-VCGC-* · VIA-VQG-* · VIA-VAP-*),尾版帶編號 · 版本 · 註冊時間(L129)。
下文的 VCGC 指令是 **VCGC 自己的** 工具與檢查(省 Token 卡、交接、串測),不是 VRN / VDF 的唯一入口或閘門。

**第一步(操作員 2026-09-29 令 · 政策 TOKEN-1):先過 VCGC 的省 Token 步,照它給的卡讀檔。**

```bash
V=$(ls "VeritasIntelligenceAnalytics/supportive modules/registry/"CGC_MDL149_VeritasCentralGovernanceConsole_v*.py | tail -1)
VIA_FROM_VCGC=YES python3 "$V" token > /tmp/token_card.txt 2>&1; cat /tmp/token_card.txt   # 別接 | head:截斷的 BrokenPipe 會被記成 VCGC 失敗
```

- 卡上是**經 VCGC 啟用**(鎖冊 `VIA_ToolVersion_Lock_v0100.json` 的 `token` / `nlp`)、**實測過**的工具,指令可原樣貼上:
  `read`(骨架卡)→ `slice`(一個定義)→ `digest`(日誌只留判決行)· `--if-etag`(沒變回 304)· `pack`(整夾索引)· NLP `--brief`(長文摘要)。
- v0117 起另有 `chain <家族名>`(薄尾版本鏈圖:誰是本體、誰蓋了誰)· `.json` 用 `read`(兩層卡,`--depth N`)、`slice <檔> <JSON 路徑>`(`a.b[0]` · `[-1]` · `[*]` · `[鍵=值]`)· `.jsonl` 用 `read`(欄位次數 · 首末列)。
- VCGC 每個動作的第一行都是這一步的短版;這一步紅(沒啟用 / 鎖檔被改 / 實測不過)VCGC 就停,不讀政策、不開子系統。
- 工具換版只經 `via-vcgc tools activate token <CGC_MDL158_…_vNNNN.py> --apply`;不要自己取尾版。
- 原檔比卡片小(約 40 行內)直接看;不把原文貼回對話。

**工具優先(操作員 2026-11-19 18:17 令 · VCGC-REQ235;律號待登)**:AI 執行任何指令之前,先讀本檔(CLAUDE.md),再看一次省 Token 與支援工具的註冊清單,有現成功能就優先用它,不自己另寫、不整檔讀。

```bash
E=$(python3 -c "import json;print(json.load(open('VeritasIntelligenceAnalytics/supportive modules/registry/VIA_ToolVersion_Lock_v0100.json',encoding='utf-8'))['token']['path'])")
python3 "$E" tools    # 註冊清單:鎖冊每一家的現役檔 · VIA-TOOL 號 · 做什麼 · 何時用 · 指令(三數 應列 · 已列 · 略過)
python3 "$E" verbs    # 省 Token 工具全部動詞一行一個(read · slice · digest · pack · --if-etag · chain · delta · fix · cache …)
```

- 清單只讀三本冊合成,不另立正本:鎖冊 `VIA_ToolVersion_Lock_v0100.json`(誰現役)× 引擎版本冊 `VIA_EngineVersion_Register_v0100.json`(VIA-TOOL 號)× AI 功能卡 `VIA_AI_FunctionCard_SSOT` 尾版的 `tool_registry`(每家做什麼 · 何時用 · 指令)。工具換版或新增一家,三本一起更新;清單不是全綠就先回報。
- 每次接手先 `python3 "$E" delta`(只看跟上一輪比新增 / 已解的問題),不讀整張全景。
- 清單上的工具功能夠用卻自己另寫(讀表、記憶體控管、出網、PDF / OCR、摘要、日誌摘要)= 黃,收據寫理由。
- CGC_MDL158 每一版都要在本檔明寫動詞表 `VERBS`(主控台舊本體的省 Token 門用字串找 `"read"` 等字;轉接薄尾漏寫 → status 等動詞 rc 2,2026-11-19 實錄)。
- **工具新版登候選的號(操作員 2026-11-19 授權「授權 0253,之後同類照前例」)**:VCGC 還沒有發 VIA-TOOL 號的動詞前,工具新版登 `role=candidate` 照 REQ187 / REQ188 前例取號——共用 VIA-TOOL 空間(元件冊 + 引擎版本冊)在 本機 ∪ origin/main ∪ 開著的 PR 最大號之上,寫入後 `run CGC_MDL237_NumberingSystem audit` 的 XCODE / DUPREG 必須 0。只限工具候選列;其他號仍只由 VCGC 編號引擎發。

**先讀骨架卡,不讀原始碼。** 本倉的單檔動輒上千行,整檔讀進來很耗 token。大檔(約 >200 行)或整個資料夾一律先走全景代讀:

```bash
E=$(python3 -c "import json;print(json.load(open('VeritasIntelligenceAnalytics/supportive modules/registry/VIA_ToolVersion_Lock_v0100.json',encoding='utf-8'))['token']['path'])")   # 鎖版那一支(= token 卡上的路徑)
python3 "$E" read <檔或夾…>            # 骨架卡:匯入 · 定義樹(行號/簽章/首行說明)· AST 錯誤;給夾=一檔一行全景
python3 "$E" slice <檔> <名|Class.method>   # 只取一個定義的原始碼(帶行號)
python3 "$E" digest <日誌>             # 跑測日誌只留判決行(紅日誌誠實回 rc1)
```

- 唯讀:不寫檔、不執行被讀的檔(只做 `ast.parse`;`.ps1` 只做文字剖析)。
- 錯誤分兩層:治理七類(ACCEL/NET/VERB/HARDIMP/PINVER/SYSEXE/TALIB,只在 VIA 樹內算)+ 通用 AST 類
  (SYNTAX/DUPDEF/UNREACH/BAREEXC/SWALLOW/MUTDEF;v0114 起 +COMPILE(ast 過、compile 不過,例:橋注在 `from __future__` 前)+TAILAPI(尾版比前版少公開名稱又沒轉接);PowerShell:PSDUPFN/PSDOCSTR)。全都只報位置,不自動改。
- 先 `read` 看定義樹 → 用 `slice` 或帶 offset/limit 的讀檔只取要改的那一段。
- 操作員端同一個功能:`via-panorama read <路徑>` / `via-panorama slice <檔> <名>`;整張卡 `via-vcgc token`。

**不要**為了看說明而跑 `CGC_MDL064_SelftestGrid_v*.py --help`:它不吃 `--help`,會把整張格子跑起來並重寫已追蹤的檔(批707 實錄 21 檔)。單站用 `--only <站名子字串>`。

**交接防遺漏（VCGC-REQ075；2026-09-29）**：每次接手在 token 後，經 VCGC 主控台(VCGC 自己的入口;四系統對等,L123)執行 `handoff check`。
讀 `VeritasIntelligenceAnalytics/docs/handoff/HANDOFF_latest.json` 的摘要、pending 與相依變更，不從對話記憶推定已完成。
每次更新把新需求登錄中央需求冊／工作流冊，待辦只能帶理由轉態，不能消失；不同資料來源不得因值相同合併編號。
只重跑有相依變更的已宣告測試（`handoff test <case>`），接續 registry-sync、中央編號與 SDD 驗證，再 `handoff checkpoint`。
`handoff` 綠燈僅代表交接資料完整；`closeout_lamp` 才代表驗收，BLOCKED／REVIEW／缺證據絕不能寫成成功。
凍結來源不改；仍被薄尾引用的舊模組不搬走。測試證據與下一步詳見 `VeritasIntelligenceAnalytics/docs/handoff/README.md`。

**AI 必用功能(VCGC-REQ082;側線 2026-09-29 i)**:token 之後、動手之前跑 `VIA_FROM_VCGC=YES python3 "$V" functions`,照卡上的順序用。
卡的正本是 `VIA_AI_FunctionCard_SSOT_v*.json` 尾版(這裡不另抄;token 卡尾端也會印三行摘要)。必做三件:
改任何薄尾家族(出新版號檔)前先 `python3 "$E" chain <家族名>`;動到 SSOT / 正則 / 同義字 / 編號 / 命名 / 註冊前後各跑一次
`VIA_FROM_VCGC=YES python3 "$V" ssot panorama`;編號寫入後 `run CGC_MDL237_NumberingSystem audit` 必須遺失 0 · 改身分 0 · 重號 0。

**VCGC 全功能串測(VCGC-REQ085;側線 2026-09-30 b)**:`handoff check` 之後跑 `VIA_FROM_VCGC=YES python3 "$V" test --quick`(`enter` 與 PS 操作台也跑同一流程)。
站表正本 `VIA_VCGC_FunctionInventory_SSOT_v*.json`;新增 / 換版任何 VCGC 指令或模組後跑 `test`(整輪,沒變的站沿用),
新指令沒登盤點冊 = 黃;改過的尾版會自動跑它的 `--selftest`,版本與 UTC 時間只增寫進 `VIA_VCGC_FunctionLedger_v0100.jsonl`(要一起提交)。

**指令一律 Python · 加速器經 AST 導入而且真的生效(操作員 2026-11-25 20:32 令 · VCGC-REQ266;待登律號,不是律;細化 L117)**
原文:「所有指令都用 py 撰寫,注入 AST 導入加速器,強力執行」。
- AI 交付的每個動作(檢查、登記、編號、報告、啟動)都寫成 `.py`:新檔,或既有管理器的動詞。PS / 短令只做三件事:落檔、叫一個 python 動詞、開它產的頁。對話裡的多步 shell 只是 AI 自己的操作,不算交付。
- 每支新檔或新版號 `.py`:第 3 行 `# [VIA:ACCEL-BRIDGE:v0111]`,下接加速器橋區塊。
- 「導入」以語法樹為準:`python3 "$E" read <檔>` 的匯入欄要有 `VIA_SuperAccel_Module`。
- 「強力執行」= 執行時真的載到:載入後 `VIA_ACCEL is not None`。自測要有這一項;只有標記、載不到 = 假加速 = 黃。
- 有對外擷取的引擎,另經語法樹導入鎖冊上的網路工具;沒有對外擷取的不加。
- 交付前三檢:`ast.parse` + `compile` 過 · 自測連過三次 · 上面的載入檢查過。
- 例外(不注橋):交接冊 `frozen_sources` 的凍結原件。#728 在兩支 VRN 凍結原件上注橋,破了凍結,LAYOUT / NLP 因此轉紅;已依裁定 ⑮ A 在 #742 還原。

**同一則裁定的另兩項(架構規劃 v0101 待裁 ⑬ ⑭)**
- ⑬ 路由:不新設 AI 路由冊。AI 要知道某系統有哪些動作,讀那個系統 SystemManager 自報的 `verbs --json`;沒有這個動詞的系統 = 灰,VCGC 不代補。
- ⑭ VCGC MCP 加唯讀工具 `vcgc_read_card`(`CGC_MDL279_MCPServer` v0107 起,`.mcp.json` 已指到它)。
  - 它只回省 Token `read` 的骨架卡,不回全文、不給 slice。
  - 只收 VIA 根之下的 `.py .ps1 .psm1 .json .jsonl .md`。
  - VIA_Reports、資料 / 研報 / 收件類夾,以及 `.parquet .duckdb .csv .pdf` 等資料檔一律拒絕:能離開本機的只有程式碼結構與 schema。

---

**2026-11-16 操作員令(逐題定案;REQ 號與律號待 VCGC 登錄後補。登錄前是「待登需求」,不是律;與上文衝突時以上文與政策冊為準並回報)**

- **解凍**:RC-1 凍結與「新增延後」自本日解除。新增仍走原流程:需求冊 → 工作流冊 → 薄尾新版 → 該系統 manager 實測 → 註冊 / 編號 / SDD → `handoff checkpoint`。
- **省 Token 全程開著**:token 卡不只是第一步。讀任何約 >200 行的檔、任何資料夾、任何日誌,一律 `read` / `slice` / `digest` / `pack` / `--if-etag` / NLP `--brief`。沒走卡就整檔讀 = 黃,收據要寫理由。每批回報列出用了哪些省 Token 工具。
- **摘要三數**:任何全景、摘要、貼回包都帶「應掃 / 已掃 / 略過清單」,對不上 = 紅。省 Token 只能壓形式,不能縮範圍。
- **覆蓋率以生效計**:加速器 / 網路橋要「標記在 + 執行時載得到」才算覆蓋;只有標記 = 黃。
- **SKIP 不是綠**:缺依賴而跳過 = 黃;設計上不在本倉 = 灰。
- **自動監控**:VCGC / VDF / VRN-2 各自在自己的入口加 `monitor` 動詞,只彙總既有引擎(UNIT / INTEGRATION / SYSTEM / USER-TEST / 輸出驗證 / HTML U/I 同步;輸入 · 輸出 · 參數 · 時間範圍;MDL · ENG · CLS · FNC · LIB;ENV-LIB;資料庫)。不新增引擎、不跨系統改檔;沒有對應引擎的格子亮灰。
- **資料邊界**:能離開本機的只有程式碼結構與 schema。市場資料、研報、庫內容不送任何外部模型或代理;Graphify 只跑本機 AST 模式;OmniRoute 不進任何引擎的執行路徑;Claudeflare 不接。
- **驗收**:入口 MAIN 主機實跑綠 + 輸出對表頭冊驗過 +(VDF)選定範圍內無待補 / 未量 + 操作員用滑鼠走完該系統 U/I。
- **HTML U/I 已視覺鎖定**:顏色、字體、版面只取 `VIA_UI_FormatLock` / `VIA_UI_Template_SSOT` / 各系統 VisualSpec 的鎖定尾版;只同步內容與修壞掉的,不改任何視覺值。
- **VDF 擷取範圍**:全部台股全選全擷取;主動式台股 ETF 名冊全選 + 每日持股;加權、櫃買指數每日量價;財報只抓 `3017`、`3324`、`NVDA` 加上 VRN-2 研報出現過的個股(三大報表完整版);國際個股可增減(以 `NVDA` 為範例);其餘全擷取;族群起始時間可改,改一族整族一起改。只改範圍冊,不改擷取引擎邏輯。
- **一個主工作倉**:本機多份副本只認一份,其餘只標記、不同步改。工作倉在 OneDrive 而 token 紅在 I/O error 屬環境紅:停下回報,不繞過。

**過去一個月反覆重工的六個原因與解法**

1. 規則當天改、當天全面回補 → 新規則先登需求冊,只重跑相依有變的 case(`handoff test <case>`),不全量重跑。
2. 多線並行撞批號 / 版號 / MDL 號 → 取號前掃 本機 ∪ origin/main;先提交再編號;`audit` 三個 0。
3. 沒有驗收條件就開工 → 開工前先定 輸入 / 輸出 / 完成條件(可用 `/via-grill` 逐題問到定案);收據帶命令、rc、SHA。
4. 整檔讀、貼原文、重驗已鎖成功 → 走 token 卡;已鎖且位元沒變的不重驗;`reusable_successes` 直接沿用。
5. 把標記、單元測試、對話裡的「完成了」當成完成 → 只認生效率、主機實測、`closeout_lamp` 與 SDD。
6. 同一功能多份(副本倉、`_sha` 分身、相似引擎)→ 先 `chain` 看誰是本體;已有同功能就掛動詞,不另做。

本日交接、給 Cowork 的提示詞與跨 AI 工具矩陣:`VeritasIntelligenceAnalytics/docs/handoff/ai/VIA_Handover_20261116_Night_Closeout.md`。

**2026-11-16 補強(來源:`VeritasIntelligenceAnalytics/docs/handoff/ai/VIA_RecurringIssues_PolicyReview_20261116.md` 的十二個常見問題;同樣是「待登需求」,不是律)**

- **交出前先模擬桌機**:要操作員打的指令,先在容器用「Windows 路徑 + 家目錄當工作目錄 + 落後分支」跑一次;指令開頭自己定位倉根、檢查要跑的檔在不在,不在就印 fetch / switch 那一行。
- **併線先比兩邊**:動工前 `git fetch origin main` 並比對 本分支 ∪ origin/main 的版號與編號;同名不同內容以 main(已發布)為準,分支內容改發新版號。2026-11-16 實錄:兩線自 11-10 分開,53 檔撞名、`VDF_SystemManager_v0176` 與 `VDF_MDL017` 撞號(清單 `VIA_MergeMain_20261116_Conflicts.json`)。
- **刪舊版先證明**:在拿掉該檔的副本上把尾版每個動詞實跑一遍才准刪;懶載入、名字釘死前版的都算「用到」。
- **要求的目標缺一不綠**:輸入名單(代號 / 族群 / 序列)有一個沒結果,總燈不得綠,逐項點名。
- **掃描用語法樹**:判「有沒有 import / 出網 / 橋」用 AST,不用字串搜尋(VRN `MDL002` 被字串誤判為出網)。
- **單位與字形先統一**:跨來源比對前讀單位欄,金額統一百萬元(每股值不換);標籤全形轉半形、去空白再查表。
- **共用冊寫入要鎖**:作業系統檔案鎖 + 唯一暫存檔名 + 原子換檔;不刪別人的鎖。
- **跨平台位元組**:算雜湊前先統一成 LF;自測放一份 CRLF 檔。
- **長跑要有心跳、並行要有監工**:子行程每 30 秒內至少一行;過熱減道並暫停最新子行程,冷卻恢復,至少留一支在跑。
- **入湖範圍**:監控快照、執行紀錄、名單表不當資料入湖;擷取後跑 VDF `datamatrix`,多餘列 > 0 = 黃並點名。
- **`--help` 不得有副作用**:沒看過的工具先 `read` 骨架,不直接下 `--help`。
- **新檔不含本機路徑**;**閘收到錯形路徑當場拒絕、零寫入**;**頁面文字與底色對比 ≥ 4.5**。

**每天開機更新**:工作站 `pwsh -NoProfile -ExecutionPolicy Bypass -File "VeritasIntelligenceAnalytics\supportive modules\registry\via_boot_update.ps1"`(每日首跑才實跑;log 在 `VIA_Reports/boot_update_logs/`);容器是同鏈的 `via_boot_update.sh`(SessionStart 喚起)。它照常令自己開同意閘並自補套件,所以 AI 不代跑,由操作員的手啟動。收工跑 `via-vcgc handoff daily`。

**每日教訓帳(操作員 2026-11-16 令;待登需求)**:接手先讀 `VeritasIntelligenceAnalytics/docs/handoff/daily/VIA_DailyChecklist_latest.md`(問題 → 根因 → 處理 → 下次怎麼檢查);收工把當天新遇到的問題照同樣欄位加到 `VIA_DailyLessons_Ledger_v0100.jsonl` 帳尾(只增、不改舊列),再重生清單。

**2026-11-18 操作員令(待登需求,不是律;與上文衝突時以上文與政策冊為準並回報)**

- **指令模塊化、簡化**:要操作員打的指令一律一行,走各系統入口尾版的動詞;同一件事不給兩種打法。
- **重複功能先併再簡化**:先 `chain` 看誰是本體;差異補進本體家族的新版號、掛成動詞,不另做一支。刪舊版仍照「刪舊版先證明」。
- **動語法樹很小心**:注入或改寫一律先複製到 TEMP 做,`ast.parse` 與 `compile` 都過、自測過才落檔;批次修補用 VCGC 的 `CGC_MDL158 fix`(先乾跑看清單,再 `--apply`),收容夾、凍結來源、不在這次範圍的系統不動。
- **加速器覆蓋全部引擎、網路工具覆蓋對外擷取的引擎(如 VDF)**:以各系統引擎矩陣的 accel / net 兩欄為準(語法樹裡真的匯入 + 執行時載得到 + 鎖冊上的工具檔在);只有標記不算。
- **啟動順序**:第一步先降 CPU / DRAM 壓力並等系統靜下來 → 依這台機器的能力同時跑 **3~6** 支互不相干的流程 → 監工過熱就減道、暫停最新子行程,冷卻再恢復。這段用 Python 啟動器(`VDF_MDL022_SafeParallelLaunch` / `VRN_MDL260_SafeParallelLaunch` 尾版;VRN 的道數在 `VRN_ParamControl_SSOT` 尾版的 `slots_min` / `slots_max`),PS 只負責進環境與呼叫它。

**2026-11-18 補強二(來源:2026-11-16 ~ 11-18 操作員 19 則訊息的逐則整理;更早的原文已不可查,只剩摘要。同樣是「待登需求」,不是律)**

- **三系統各自能單獨啟動,SSOT 只有一套**:VCGC / VRN / VDF 各走自己的入口就能啟動與實測,不需要另外兩個在跑。SSOT 是同一套、權限不同:每個系統只寫自己的冊與自己的夾;讀別人的只讀;VCGC 只發號,不替 VRN / VDF 自己的正本發號(邊界閘擋下就照擋)。
- **範圍以當則訊息為準**:每批只做操作員那一則訊息與它點名的清單;途中看到範圍外的問題只記下回報,不動手。收尾報告要寫「範圍外改動檔數」,不是 0 就點名並說明。
- **完成一項收一項**:每完成一項就依序 註冊編號 → 寫鎖定帳(檔 · 版本 · UTC 時間 · 內容雜湊)→ 每日備份 → 提交推送 → 回報,不累積到批尾。
- **成功只增不減**:開工先讀鎖定帳與交接冊的已鎖成功數;收工再讀一次,變少 = 紅並點名少了哪一項。
- **交給操作員的 PS 只有一支**:它只負責進環境與呼叫各系統的 Python 啟動器;出新版時同一則回覆點名作廢的舊版。
- **VDF 每支擷取引擎都要能單獨啟動、單獨實測**;輸入參數依類別集中在參數冊,不寫死在引擎檔裡。
- **收尾成功的條件不能打折**:輸出驗證無誤 + HTML U/I 無誤 + 主機實跑。容器跑出來的結果一律標「容器」;連不到桌機時只能交一行指令並標「未在主機實跑」,不得寫收尾成功。
- **收尾報告用稽核寫法**:發現幾項、關了幾項、沒關的逐項點名並寫缺什麼證據;還有沒關的就不寫「收尾成功」。
- **同一系統跨日還沒綠**:先交「哪條驗收條件沒過 · 缺什麼證據 · 誰能補」再往下做。

- **舊短指令改走 Python**(操作員 2026-11-18):短指令背後的動作改成呼叫 Python 入口,帶加速器橋,並行時照「先降壓 → 3~6 道 → 監工」的安全機制;PS 只留進環境與轉呼叫。逐批改,每批先列清單再動。

**2026-11-24 操作員令「重工因素寫成指令的預設偵測 · 解決方案內建」(待登需求 VCGC-REQ255;不是律)**

- **重工守門預設跑**:出新版號、發號、推送、開 PR 之前一律先跑
  `python3 "$(ls VeritasIntelligenceAnalytics/docs/handoff/ai/VIA_ReworkGuard_v*.py | sort | tail -1)" check --fetch-prs`(尾版;看已提交 + 工作樹)。
  紅 = 不推(已鎖被改 · 版號插到尾版底下 · 開著的 PR 同號同檔名 · 新冊版少了 base 的列 · 明文金鑰);黃照它印的「解法 / 指令」修,不修就在收據寫理由。
  13 類根因與解法:`… causes`;一週數字:`… report`。PR 守門 workflow 的 rework-guard job 跑 base 上的尾版(PR 改不掉)。
- **發號接在開著的 PR 之上**:編號引擎從本機冊尾 +1;開著的 PR 已用的號(MDL · SSOT · ENV · 分類碼)要先避開,發完再跑一次 check(2026-11-24 實錄:#722 / #730)。
- **改動連動守門(操作員 2026-11-28 · VCGC-REQ291;待登需求,不是律)**:每一輪改動都要讓該跟著改的冊 / 清單一起跟上。
  - 規則在 `VIA_ChangeLinkage_SSOT` 尾版:哪一種改動要哪幾項跟著改(kinds → needs),每個系統的主要連動對象(管理器 · 工作流冊 · 圖 · 啟動指令家族)。加規則就出冊新版號,不改工具。
  - 一行查:`python3 "$(ls VeritasIntelligenceAnalytics/docs/handoff/ai/VIA_ChangeSync_v*.py | sort | tail -1)" check`。重工守門 v0107 起在 check / pre-commit / CI 自動跑它,缺項列成 R13 黃。
  - 能自動的交 `… apply`:registry-sync(乾跑撞號 0、元件冊沒有重複 key 才套用)→ 已提交檔與新冊版的編號 → 寫改動紀錄。要寫內容的(需求 · 交接案 · 盤點站 · 新動詞的說明)只點名,AI 照點名補。
  - 「最少額度的圖」= `… record`:每輪一列 AST 定義 / 匯入增減,寫進 `docs/handoff/daily/VIA_ChangeRecord_Ledger_v0100.jsonl`;整張圖只在動到的系統過期時,照它印的 `via-graph build --sys <系統>` 重建(`apply --graph` 自動建)。
  - 某個功能跟誰連動:`… link <家族名>`(系統 · 管理器尾版 · 工作流步 · 交接案 · 需求 · 盤點站 · 編號 · 鎖 · 圖)。

**2026-11-24 操作員令「環境安裝規範」(待登需求 VCGC-REQ258;不是律。全文 `VeritasIntelligenceAnalytics/docs/VIA_Environment_EightHub_Policy_v0101.md`)**

- **順序固定,前一步不過後一步不做**:① 全面檢視 base · `via_core` · 所有 `via_*` 境(八路衝突檢查 + pip check + 多層 site 互撞 + 工具冊缺件 + 加速器)→ ② 有衝突風險:不新增,把風險移開、該境立刻重建(`via-envgov plan` → `via-envgov apply --approve` 的 REBUILD 段),重建後回 ① → ③ 檢查無誤後,沒裝的工具列入新增 → ④ 特殊環境及分類一律單獨安裝(Baseline `package_env_overrides` / `families` 成員不進 base)→ ⑤ 清華 · 阿里 · 官方三鏡像同時解析新增(零安裝)、推算裝後新增衝突 → ⑥ 寫新增計畫(全部釘版)→ ⑦ 直接執行計畫,不再測。
- **一行入口**:`via-health`(⑦ 之前全做);只查 `via-install --plan-check`;照計畫裝 `via-install --from-plan --yes`。不直接 pip;同意閘只在安裝閘子行程裡設。
- **多版本共存**:numpy、pyarrow 這類常用件允許不同 Python 版本 / 不同境各用各的版本;同一境多版遮蔽或 ABI 錯配才是要重建的風險。
- **不邊裝邊測**:不在安裝途中拆批重試、不在裝後整套重驗;要驗就是下一輪 `via-health` 的 ①。
- 跟「待操作員裁定」第 1 項的關係:本令把「有風險就重建」寫成規範步驟;重建仍走 `via-envgov apply --approve`(保留舊境與 LKGC),AI 不自己刪境。

**待操作員裁定(兩邊的話對不上,AI 不自己選邊;裁定前照較保守的一邊做)**

1. **已裁定(操作員 2026-11-18)**:授權 AI 開兩道同意閘、經 VCGC 安裝閘(`CGC_MDL056_InstallGate` 尾版)安裝套件、推送到 GitHub 的工作分支,不用逐次再問。界線:安裝只走安裝閘(不直接 pip);開閘只在執行那一步的行程裡設、不寫進任何檔;重建或刪除環境、合併 PR、改 .ps1 既有檔不在這次授權內。每批回報寫明用到哪一項。
2. 「相同功能只留一個」對上「成功只增不減」「仍被引用的舊模組不搬走」:只留一個是實體刪除,還是留檔標停用?(裁定前:不刪。)
   **部分裁定(操作員 2026-11-25 · VCGC-REQ262 第 5 節)**:「一旦確認最強／最穩定版本運作無誤,立即清理並刪除舊版與冗餘工具以釋放空間」→ 可以實體刪除,只刪沒人用的,三條都過才刪:
   ① `python3 "$E" chain <家族名>` 顯示沒有任何尾版經 PRIOR 鏈、glob 或釘死的名字載入它;② 照「刪舊版先證明」在拿掉它的副本上把尾版每個動詞實跑過;③ 鎖定帳的已鎖成功數刪前刪後一樣。
   薄尾鏈上的前版(尾版靠它跑)不在此列;刪除單獨一個 PR,逐檔列出三條的證據。
3. 「SSOT 同一」「透過 VCGC 整合套用」對上「互不干涉」:哪幾本是共用正本、誰能寫?VCGC 的工具能不能直接改 VDF / VRN 的檔?(裁定前:VCGC 工具只在該系統自己的範圍內套用,改到別的系統就還原。)
   **部分裁定(操作員 2026-11-19 18:10 · VCGC-REQ234)**:「VCGC/VRN/VDF/VAP/VCG 是獨立系統都由各自的 SYSTEM MANAGER 控制一切 · 獨立系統該有的功能分給各自系統 · VCGC 現在也是由一個獨立 VCGC SYSTEM MANAGER 管理(`CGC_SystemManager` 尾版;席位冊 tails.VCGC)· 政策管理大家一樣存取 · SSOT 同一冊 · VCGC 進行收尾」。寫入權沒有改:每個系統只寫自己的冊與夾、讀別人的只讀;「VCG」照錄,疑為 VQG,待確認。
   **部分裁定(操作員 2026-11-21 · VRN-REQ023)**:「他們全都是獨立的系統,他們當然可以擁有自己的一套資料」「同意 VRN 自己發號不用等 VCGC 核號」→ VRN 自己的號(引擎 VRN-E · 冊 VRN-B · 參數 VRN-P · 元件 VRN2-<類>)由 VRN 管理器自己發、自己定案(`VRN_SystemManager` v0279 起狀態 = 已確認(VRN 自發)、請號清單空)。VCGC 中央編號照舊只替 VRN 的程式檔發 VIA-VRN-* 號,邊界閘照舊擋 VCGC 替 VRN 正本發號。
   **部分裁定(操作員 2026-11-21 · VDF-REQ038)**:「同意 VDF 也自己發號 你決定」→ VDF 帳本(`VDF_SSOTSync` v0103 起)的 VDF-<類>-#### 就是 VDF 自己的定案號:待核條目一律轉已確認(VDF 自發)、請號清單空、不再讀 VCGC 核發冊;先前已由 VCGC 核發的 ssot_id 與「已確認(VCGC)」照留(歷史不改寫)。
4. 「不擴大範圍」對上同一則裡的「新增功能」「注入全部」:新增算不算外擴?(裁定前:訊息裡點名的才做。)
5. 連不到桌機時,「自動完成」做到哪裡算完?(裁定前:容器驗證 + 交一行指令,標未實跑。)
6. **已裁定(操作員 2026-11-20)**:「頁面文字與底色對比 ≥ 4.5」對上「HTML U/I 已視覺鎖定」→ **用鎖定色、不改**。U/I 驗收時對比不足照實列出(資訊),不改顏色、不當成要修的紅。
7. (2026-11-25 · VCGC-REQ262 第 3 節)「所有 `.py` 強制導入 Polars · DuckDB · Numba · NumExpr · orjson」對上「加速器 = 鎖冊上的 `[VIA:ACCEL-BRIDGE]` 橋」與「系統獨立:引擎在沒裝某些件的境也要載得起來」:加速器覆蓋 100% 是指每個檔都掛橋,還是每個檔都匯入這五個運算庫?(裁定前:指掛橋;五個運算庫只在用得到的引擎裡用,照環境規範裝在該境。)
8. (2026-11-25 · VCGC-REQ262 第 4 節)「偵測到依賴衝突立即銷毀整個受損環境重建」對上第 1 項「重建或刪除環境不在授權內」與 REQ258「重建保留舊境與 LKGC」:AI 能不能自己銷毀環境?(裁定前:不能;AI 只出 `via-envgov plan`,`via-envgov apply --approve` 由操作員下。)
   **已裁定(操作員 2026-11-28,與第 13 項同一則)**:AI 不自己銷毀或重建環境;AI 出環境清單、稽核與安裝計畫,操作員在主機一行跑 `via-health` → `via-install --plan-check` → `via-install --from-plan --yes`;重建仍是操作員的 `via-envgov apply --approve`。
9. (2026-11-25 · VCGC-REQ265)附件提案「同一引擎最多留現行版 + 兩個備份(N-2),其餘刪除」對上「只增不減」「仍被引用的舊模組不搬走」:要不要把 N-2 定成規則?(裁定前:不刪,只標退役候選;刪除仍照第 2 項三條件。)
10. (2026-11-25 · VCGC-REQ265)架構規劃要求 `via-vdf` / `via-vrn` 直指自己的啟動器、不經 VCGC 中樞,但要改既有 `.ps1` / `.cmd`,不在第 1 項授權內:授不授權?(裁定前:只出規格與演練,不改既有檔。)
    **部分裁定(操作員 2026-12-03 · VCGC-REQ337)**:「授權改 .ps1,退役重複短令併入 launch」→ 出新檔 `Register-VIA-Commands-v0280.ps1`(既有 .ps1 一字不動;移走它就回 v0279):本體只是轉呼叫的 8 支重複短令退役成「一行轉呼叫 + 提示正名」(舊名還有檔在引用,不硬刪,照待裁定 2);7 支多步編排短令併入 `CGC_SystemManager launch --legacy <名>`(v0129;`launch --legacy list` 看清單);`via-pipeline` 是 VDF 業務,不併。`via-vdf` / `via-vrn` 直指自己的啟動器仍照原規格。
11. (2026-11-28 · GOVERNANCE-ADDENDUM §1)「例行分類、狀態彙整、靜態檢核與文件生成一律經 OmniRoute 分派到低成本路由」對上 2026-11-16「OmniRoute 不進任何引擎的執行路徑」與資料邊界:OmniRoute 只能在對話外的 AI 工具層分派,還是可以進 VCGC 的動作?(裁定前:只在 AI 工具層;不進任何引擎或 VCGC 動詞的執行路徑;送出去的只有程式碼結構與 schema。)
   **已裁定(操作員 2026-11-28)**:維持保守。OmniRoute 只在 AI 工具層使用;StartupEngine 只探測它是否 ONLINE 並寫收據,任何引擎或 VCGC 動詞都不經它分流資料。
12. (2026-11-28 · GOVERNANCE-ADDENDUM §2)「禁止 `eval` / `exec`」對上既有設計:VDF_MDL008 擷取子行程以 `exec` 跑 AST 改寫後的引擎本體(擷取家改寫靠它)。(裁定前:只套用在新檔與新函式;既有 `exec(compile(<已驗過的 AST>))` 照留,並列清單。)
13. (2026-11-28 · GOVERNANCE-ADDENDUM §5)「缺漏即自動原子補裝並重驗,直到覆蓋 100%」對上第 1 項(安裝只走安裝閘、同意閘只在執行行程裡設)、REQ258「不邊裝邊測」與第 8 項(AI 不自己銷毀環境);另「OpenCV 違禁」對上 VRN 現役引擎(`VRN_ENG394_LayoutRestore` 尾版)與鎖定加速器 `VeritasCeleritas_v1141` 都匯入 `cv2`。(裁定前:補裝走 `via-health` → `via-install --plan-check` → `via-install --from-plan --yes`,一輪一裝、不在安裝中重試;違禁名單只對 VCGC / VDF 新增依賴生效,VRN 既有的 `cv2` 照留並列清單、交 VRN 自己裁量。)
   **已裁定(操作員 2026-11-28)**:補裝照「裁定前」那一邊:AI 出計畫,操作員一行安裝(見第 8 項);違禁名單(`opencv-*` · `finmind`)只對 VCGC / VDF 新增依賴生效,VRN 既有 `cv2` 照留並列清單。
14. (2026-11-28 · GOVERNANCE-ADDENDUM §4 · §6)「啟動流程自動清孤兒程序、降優先權、自動拉起遠端控制並驗 `ONLINE`」:這些只能在操作員的 Windows 主機上做,容器起不了;遠端控制每次連線都要操作員在本機同意。(裁定前:Python 啟動器在主機上由操作員的手啟動;清程序只清本啟動器自己記錄過 PID 的孤兒,不殺別的行程;遠端控制只檢查並回報狀態,不代按同意。)
   **已裁定(操作員 2026-11-28)**:StartupEngine 照附件做保守版:先降壓(執行緒上限 · 本行程降優先權 · Windows 防休眠且結束時還原)→ 三道獨立子行程各有 PID / 日誌 / 健康收據;第 2 道只探測 Graphify / MCP / OmniRoute / VDF,第 3 道只檢查並記錄遠端控制狀態、不代按同意;清程序只清本引擎自己記過 PID 的;ONLINE 要在主機實測,容器結果一律標「容器」。
15. **已裁定(操作員 2026-11-28)**:PR 收尾政策乙:沒有 P1、CI 全綠就合併;之後 Codex 的 P2 另開新 PR 處理(PR #782 起適用)。
16. (2026-12-03 · VCGC-REQ335)令中檔頭範本 `from vcgc.accel_runtime import accel_env` / `from vcgc.net_support import NetClientPool`:本倉沒有這兩個模組,對上鎖冊加速器 `VeritasCeleritas_v1141`(經 `SUP_MDL737`)與網路工具 `VeritasAegisNexus_v1652`(經 `SUP_MDL740`)的 `[VIA:ACCEL-BRIDGE]` / `[VIA:NET-BRIDGE]` 橋。(裁定前:新檔照鎖冊橋;`accel_env()` 對應執行時 `VIA_ACCEL is not None` 檢查;不另立 `vcgc.*` 套件。)
17. (2026-12-03 · VCGC-REQ335)「`httpx` 停滯、`requests` 凍結 → 新模組嚴禁引入」:PyPI 2026-12-03 實查 `httpx` 已出 0.29.0(不是停滯);兩者都在 base `engine_core` 白名單、現役引擎在用。(裁定前:新對外擷取優先用下方擷取棧,不禁既有;要禁先出 Baseline 新版。)
18. (2026-12-03 · VCGC-REQ335)「CLAUDE.md ≤ 300 Token · 坑點移 `logs/lessons.jsonl`」對上 REQ304 已不收的「縮到 450 Token」與現行教訓帳。(裁定前:不瘦身;教訓照 `VIA_DailyLessons_Ledger_v0100.jsonl`。)
19. (2026-12-03 · VCGC-REQ335)令中新 `launch_vcgc.ps1` + `VCGC_Orchestrator_v0300.py`(寫倉根 `vcgc_registry_ai.json` · `VCGC_REGISTRY_INDEX.md` · `logs/schedule_timing_ledger.jsonl`)對上「交給操作員的 PS 只有一支」、REQ304 不收新 PS 啟動器,以及既有 `CGC_SystemManager launch`(道數 · 計時 · 收據)· `VCGC_StartupEngine_v0202`(三道)· `CGC_MDL253 matrix` 與各系統引擎矩陣(註冊清單)。(裁定前:不另立;要的功能掛到既有 launch / 矩陣當新版號。)
20. (2026-12-05 · VCGC-REQ350)ONE-STOP「Stage 1 未全綠前不做其他動作」對上現況:環境稽核長期 YELLOW(安裝由操作員的手,裁定 8),照字面每個工作階段都會停在第一步。(裁定前:只有 RED 擋;YELLOW 照做並在回覆第一行點名缺什麼;RED 時 AI 只出 `via-envgov plan`,不裝、不做業務。)
21. (2026-12-05 · VCGC-REQ350)ONE-STOP Stage 2「OmniRoute RTK 壓縮、粗讀分流到低成本 / 本地模型」對上裁定 11 與資料邊界。(裁定前:照裁定 11,只探測 ONLINE 並記收據。)
22. (2026-12-05 · VCGC-REQ350)ONE-STOP Stage 1 列 `vrn_venv` 零 `cv2`、`vdf_venv` / `vrn_venv` 等境名,對上裁定 13(VRN 既有 `cv2` 照留)與實際境名(`via_vdf_312` · `via_vrn_312` …)。(裁定前:違禁名單照裁定 13;境名以 Baseline 冊為準。)
23. (2026-12-08)「20 個加速器編碼寫進 CLAUDE.md,作為全倉唯一 SSOT」對上本檔開頭(本檔是索引,法源是政策冊;號只存在冊裡)與批 655 方法存檔(`docs/methods/VIA_METHOD_MegaPrompt_20Accel_6Streams_v0100.md`:「母系統既有 25 加速器;本件不當第二本冊」)。(裁定前:本檔只放顯示用代碼對照;正本是方法存檔;實際載入的只認鎖冊 `accelerator`。)
24. (2026-12-08)「盤點倉內所有 `.ps1`,用 AST 注入錨點、加速器預熱與進度條範本」對上裁定 1(改既有 `.ps1` 不在授權內)與裁定 10 的部分裁定(只授權出新檔 `Register-VIA-Commands`)。(裁定前:只用在新檔與新版號;既有 `.ps1` 列清單、不改。)
25. (2026-12-08)「`.ps1` 一律 UTF-8 無 BOM,且相容 PowerShell 5.1」:5.1 讀無 BOM 的檔時用系統字碼頁解碼,中文字串與註解會變亂碼,甚至解析失敗。(裁定前:含非 ASCII 字元的 `.ps1` 存 UTF-8 帶 BOM,5.1 / 7 都讀得對;純 ASCII 的可以無 BOM。)
26. (2026-12-08)MOPS 禁令「不准導入任何網路加速器」對上鎖冊加速器 `VeritasCeleritas_v1149` 內含網路件(`AccelNetParts`,見 2026-12-07 提交 dd69b26d7)與「加速器覆蓋全部引擎」:MOPS 檔的一般 `[VIA:ACCEL-BRIDGE]` 還掛不掛?(裁定前:一般加速器橋照掛,它本身不出網;網路橋、鎖冊網路工具、AccelNet 網路件都不掛。)
27. (2026-12-08)「CPU 執行緒上限 ≤ 4」對上 11-18「依這台機器的能力同時跑 3~6 道」與 11-28 §4 的執行緒上限環境變數:≤ 4 是每道的運算執行緒,還是總道數?(裁定前:每個子行程的運算執行緒環境變數上限 4;道數照 3~6 與監工。)
28. (2026-12-08 · 待登需求;原 #902 的第 23 項,與 #903 的 23 撞號,改列 28)「VIA AccelNet 很強,全面導入」對上「加速器 = 鎖冊上的工具,換版只經 `via-vcgc tools activate`」「薄尾前版一字不動」「凍結原件不注橋」與「系統獨立:引擎在缺件的境也要載得起來」:全面導入走哪一條?
    - 甲(單點):`SUP_MDL737` 出新版號,載入時找得到 AccelNet 就呼叫它的 `via_boot.activate()`,找不到照舊;引擎檔一支都不動,已掛橋的引擎全部跟著生效。
    - 乙(逐檔):用 AccelNet 的 `candidate` 給每支 `.py` 插兩行(`import via_boot as _via_runtime` · `_via_runtime.activate()`)。每個薄尾家族都要出新版號;`via_boot` 不在路徑上引擎就載不起來(硬相依);凍結原件不能動。
    - (裁定前:不逐檔注入、不改鎖冊、不動 `SUP_MDL737`;只記名稱與實測,用它的功能就走 `VIA_AccelNet.py <動詞>`。)

**2026-11-18 補強三(操作員當晚訊息:「系統獨立主要是避免任一系統尤其是 VCGC 升級更動造成全面癱瘓」「加速器覆蓋每個動作 100%」「45 分鐘太慢」;待登需求,不是律)**

- **系統獨立怎麼驗**:在一份拿掉 `supportive modules/registry/CGC_*.py` 的副本上,VDF、VRN 各自的入口與現役引擎要載得起來;載不起來 = 紅並點名。用到別的系統模組的地方一律要有退路(同判法、沒同意照樣關),不准開檔就丟例外。出新版前跑一次這個演練。
- **各系統的 Python 啟動器就是該系統的入口**:子行程帶自己的入口標記;引擎的閘不得只認別的系統(含中央 PS)的入口。
- **自測綠不算擷取過**:對外擷取的引擎,每晚至少一次開閘的限量真擷取(空庫或副本庫);自測要有一檢走「庫已存在 + 來源有回來」那條路。
- **自測不吃本機狀態**:自測一律在暫存夾造資料;「這台剛好沒資料才會過」不算。
- **加速器覆蓋以語法樹為準、全系統算**:VCGC、VDF、VRN、VQG、VAP 的現役尾版都要真的匯入;只有標記那一行 = 黃。
- **註冊同步與編號前工作樹要全乾淨**(未追蹤的容器產物先清);背景有 git 動作時,提交後看 `git log -1` 與 `git status`。
- **慢要先量再說**:回報耗時要分開寫「空庫從頭抓」與「平常增量」,並點名最慢的那一支與原因。

<!-- VIA:CLAUDE-CH5-6:BEGIN -->

**2026-11-24 操作員令(第五 · 六章原文照錄;待登需求,不是律;與上文衝突時以上文與政策冊為準並回報)**

---

## 5. 備份與 Graphify 快照協議（Backup & Snapshot Gate）

當使用者要求「進行備份」、「建立快照」或「執行 Graphify 備份」時，**嚴禁未經確認直接覆蓋既有檔案或掃描 `via_database` 實體大檔**。若使用者未在指令中指定參數，AI 必須先拋出以下 **6 題高密度選擇題組合**（單次互動鎖定邊界，等待使用者以快捷口令回覆後再執行）：

### 5.1 進場必問 6 大問題組合（Compact Clarification Matrix）
| 編號 | 確認維度 | AI 進場必問具體問題 | 選項與預設安全護欄（Guardrails） |
| :--- | :--- | :--- | :--- |
| **Q1** | **備份範圍（Scope）** | 本次備份的納管範圍為何？ | • **A（預設）**：僅引擎倉 `movies-dataset`（程式碼 + 三本尾版冊）<br>• **B**：引擎倉 + 隔離區 `sapphire-prism-baker-amber` 差異快照<br>• **C**：含 `VIA_Database_Topology_Index.md`（※嚴格排除 `via_database` 實體大檔） |
| **Q2** | **Graphify 備份層級** | Graphify 圖譜要採用哪一種備份模式？ | • **Mode A**：僅複製 `graphify-out/graph.json` 與 `GRAPH_REPORT.md` 快照<br>• **Mode B**：先執行 `graphify update .` 與 `--wiki`，再打包整個 `graphify-out/`<br>• **Mode C（最推薦）**：先跑 `Sync-ViaWikiAndBooks.ps1` 刷齊三冊與圖譜，綠燈後再打包 |
| **Q3** | **備份存放位置** | 備份壓縮檔要放在哪個路徑？ | • **本地隔離區（預設）**：本機非 OneDrive 磁碟或專案外的 `_via_backups/`（避免 OneDrive 同步鎖死）<br>• **倉內暫存**：專案根目錄 `.sdd_bak/`（已列入 `.gitignore` 與 `.graphifyignore`） |
| **Q4** | **版本輪替上限** | 舊有備份快照如何清理？ | • **5 份輪替（預設）**：同一類型最多保留最新 5 份，超出自動刪除最舊快照<br>• **單次覆蓋**：僅保留最新 1 份基準快照 |
| **Q5** | **前置門禁檢查** | 備份前是否強制執行唯讀健康檢查？ | • **Fail-Closed（預設）**：先跑 `Invoke-VcgcMasterGate.ps1` 與 AST 簽章檢查，紅燈即中止備份<br>• **強制快照**：忽略警告，直接對現狀進行原樣封存 |
| **Q6** | **Git 狀態連動** | 本地備份完成後，是否需要操作 Git？ | • **純本地歸檔（預設）**：不執行 `git commit`，避免備份動作干擾版本紀錄<br>• **建立安全檢查點**：同步建立一筆本地 `git commit -m "chore(backup): ..."` |

- **快捷回覆口令範例**：使用者回覆「`Q1選C、Q2選Mode C、Q3放本機隔離區、Q4保留5份輪替、Q5走Fail-Closed、Q6純本地歸檔，直接執行`」即可直接啟動。

### 5.2 備份執行與安全鐵律
- **原子備份與輪替上限**：所有本地備份檔必須先寫入暫存檔（`.sdd_tmp`）驗證非空後再移動至備份區，同一目標最多保留 **5 份**歷史快照。
- **禁區隔離**：嚴禁將 `graphify-out/` 或 `.sdd_bak` 備份檔當作新的 SSOT 冊註冊進 `VIA_VRN_LogicArchitecture_SSOT_v0100.json`。

---

## 6. 每日收工自我檢查與蟲攻擊盤點協議（4-Gate Audit Protocol）

當使用者要求「自我檢查今日成果」、「盤點錯誤與蟲攻擊」或進入每日收工覆盤時，AI 必須遵循 **Evidence-First（證據優先）、Zero-Token（指紋與狀態卡導向）、Fail-Closed（紅燈阻斷）** 三大原則，禁止空泛回答「已完成」，每項結論必須綁定 `Commit SHA`、`檔案路徑`、`AST 節點` 或 `Exit Code`：

### 6.1 四層防禦稽核問題組（跨 AI 通用標準）
1. **第一組：今日實質成果與架構對齊盤點（Deliverables & SSOT Alignment）**
   - 列出今日在引擎倉（`movies-dataset`）與隔離區（`sapphire-prism-baker-amber`）實際寫入/修改的檔案、對應 `Commit SHA` 與解決的問題。
   - 逐一標註三本尾版冊（`LogicArchitecture`、`Policy_Laws`、`ToolRoster`）與衍生產物（`graphify-out/graph.json`、`graphify-out/wiki/index.md`、`VIA_Database_Topology_Index.md`）為 `SYNCED` 或 `OUT_OF_SYNC`。
   - 確認今日是否遵守 `CLAUDE.md` 省 Token 規範，有無違規全倉掃描或誤觸 `via_database` 實體路徑。
2. **第二組：今日已發生錯誤與修補軌跡（Errors & Incident Log）**
   - 列出今日遭遇的所有報錯（`SyntaxError`、BOM 編碼異常、DB 檔案鎖定 Lock、權限拒絕或路徑錯誤），說明根因（RCA）、修復手段，以及**如何透過自動化守衛/門禁防止再次發生**。
3. **第三組：蟲攻擊與九頭龍回歸偵測（Bug Attacks & Hydra Regressions）**
   - **公開介面保全（`VF_FUNCTIONS_KEPT`）**：確認修改或升級尾版的 `.py` 模組未遺失或破壞既有的公開方法（如 `VDF_SystemManager.collect()`）。
   - **雙橋接與路由繞道**：確認最新尾版 `.py` 完整掛載 `CGC_MDL158` 加速器橋（且位於 `from __future__` 下方），且無任何模組繞過 `via-vcgc` / `SystemManager` 直連 `via_database`。
   - **靜默失敗與快取毒化**：確認無遇到缺值自動補 0 或回傳 `NODATA` 掩蓋異常的情況（嚴守 `FAIL_CLOSED`）。
4. **第四組：未解決技術債與跨 AI 交接狀態卡（Unresolved Issues & Handoff Card）**
   - 依風險排序（`P0 阻斷` / `P1 高風險` / `P2 優化`）列出遺留紅燈、警告與待合併隔離區差異。
   - 最後必須輸出 **250 字以內的標準跨 AI 交接狀態卡**：
     - `[整體健康度]`：`GREEN` / `YELLOW` / `RED`
     - `[最新基準點]`：分支名稱 @ Commit SHA
     - `[今日已閉環]`：（限 3 點以內，附證據）
     - `[明日第一動]`：（明確指出下一個要執行的單一指令或檔案座標）

<!-- VIA:CLAUDE-CH5-6:END -->

<!-- VIA:CLAUDE-ADDENDA-20261125:BEGIN -->

**2026-11-25 操作員補充條文「系統架構與工程規範」七節(待登需求 VCGC-REQ262;不是律。原文照錄於需求冊 v0311;這裡只寫本檔原本沒有的部分,已有的只指出在哪一段,不重抄;與上文衝突時以上文與政策冊為準,並列入「待操作員裁定」)**

- **1 系統邊界與 SSOT**(已有:開頭「系統對等獨立」· 補強二「SSOT 只有一套」· 補強三「系統獨立怎麼驗」)
  - 跨系統共享的只有 SSOT 冊與標準正則(例:台股四碼、首位非 0 · Bloomberg `TT` 後綴 · 動態滾動參數規範);其餘程式、資料、參數一律各系統自有。
  - 同步、比對、引用以**功能檔名**為準:家族名 + `_vNNNN`(例 `VDF_ENG066_GlobalUniverse_v0103.py`)。不靠路徑或號碼猜;改名就是新家族,要登需求。
  - 原文列的 VPNS 照錄;VPNS 還沒有席位(席位冊 tails 沒有它),登席位前不當獨立系統管。
- **2 SDD 與 AST 節點手術**(已有:「解凍」的新增流程 · 「動語法樹很小心」)
  - 先規格:需求冊 → 工作流冊寫好輸入 / 輸出 / 完成條件,再動程式。
  - 改程式固定四步,不整檔覆寫:`read` 找到節點 → `slice` 只取那一個函式或類別 → 在 TEMP 改好、放回原位(`ast.parse` 與 `compile` 都過)→ 單元測試(該檔 `--selftest`)+ 整合測試(`handoff test <case>`)。
  - 薄尾家族照舊出新版號檔、前版一字不動;「放回原位」指新版檔裡的同一個節點。
  - 改完用 `read` 看 TAILAPI 類必須 0(尾版沒少公開名稱)。原本的 `clones` / `baseline` / `sigdiff` 在已關閉、未合併的 #689,不在現役 v0121。
- **3 PS / PY 分工與 100% 覆蓋**(已有:L117 · 「舊短指令改走 Python」· 補強三「加速器覆蓋以語法樹為準」)
  - PS 只留系統啟動、備份、讀取備份這類短指令;任何判斷、迴圈、清單處理都寫在 Python。
  - 加速器覆蓋 = 每個 `.py` 的 `[VIA:ACCEL-BRIDGE]` 橋語法樹裡真的匯入,而且執行時載得到(`VIA_SuperAccel_Module` → `SUP_MDL737` 尾版)。
  - 網路工具 100% 只算有對外擷取的檔。
  - Polars 等五個運算庫怎麼算,見待裁定 7。
- **4 VCGC 全景巡檢與環境衝突**(已有:環境安裝規範 REQ258,八路表與三鏡像全文在 `VeritasIntelligenceAnalytics/docs/VIA_Environment_EightHub_Policy_v0101.md` · 每天開機更新 · 收工 `handoff daily`)
  - **每日第一個動作**:token 卡 → `via-health`(環境 ①)→ `python3 "$E" delta`。
  - **每日最後一個動作**:`via-vcgc handoff daily`。
  - 兩次都要點名「標記在、執行時載不到」的加速器(假加速 = 黃)。
  - 原文「8 個衝突偵測套件」就是八路表那 8 路(identity · ABI 標籤 · 需求不滿足 · 同境重複 / 遮蔽 · `pip check` · 工具冊缺件 · BASE 禁放家族 · 特殊執行檔),不另立一份清單。三鏡像 = 清華 · 阿里 · 官方 PyPI(⑤)。
  - 中高衝突風險或很難編譯的件(原文「ripple」照錄,實際套件名待確認)走 ④ 分流,裝進專屬境(Baseline `package_env_overrides` / `families`),不進 base 或 `via_core`。
  - 多版本白名單:numpy 這類基礎科學計算件與 Python 3.10–3.13 可以多版並存;同一境裡多版遮蔽仍是風險。
  - 「銷毀重建」見待裁定 8。
- **5 工具去重與清理**(已有:「重複功能先併再簡化」· 「刪舊版先證明」· 待裁定 2)
  - NLP · Layout · 加速器 · 網路工具的汰弱留強:先用 `tools` 清單看每家現役檔,再 `chain` 找本體;刪除照待裁定 2 的部分裁定。
  - 倉內不放沒納管的測試腳本或備份殘檔:暫存一律放 TEMP;`.sdd_bak` · `.sdd_tmp` · `graphify-out` 已列入 `.gitignore`。
- **6 省 Token 與 Graphify**(已有:「第一步」· 「工具優先」· 第五章)
  - **工具缺口先說**:token 卡與 `tools` 清單沒有合用的動詞時,回覆裡先寫一行「缺口:要做什麼 · 最接近的現有動詞 · 差在哪」,再用通用方法(標準 AST、小腳本)完成,收據記黃。
  - Graphify 摘要只讀本機產物,資料邊界照舊。
- **7 每日復盤與重工歸因**(已有:「每日教訓帳」· 重工守門 REQ255)
  - 開工的第一則回覆先列前一日教訓:讀 `VIA_DailyChecklist_latest.md`,只列條目,不貼全文。
  - 前一日有重工(重改 · 環境報錯 · 退回重做)就逐項寫「原因 · 防呆對策」,加到 `VIA_DailyLessons_Ledger_v0100.jsonl` 帳尾。
  - 對得上 `VIA_ReworkGuard … causes` 13 類的,寫出類別。

<!-- VIA:CLAUDE-ADDENDA-20261125:END -->

<!-- VIA:CLAUDE-VCGC-FIRST-20261125:BEGIN -->

**2026-11-25 操作員令「接下來所有動作 AI 都要優先選擇 VCGC 的動作去完成」與架構規劃(待登需求 VCGC-REQ265;不是律)**

- **選動作的順序**(每一步都照這個):
  1. VCGC 現成的動作:token 卡上的工具 · `tools` / `verbs` 清單 · VCGC 主控台與管理器的動詞 · `via-*` 短指令(`via-help` 列全部)。
  2. 該系統自己 SystemManager 的動詞。
  3. 都沒有才自己寫:先在回覆寫一行「缺口:要做什麼 · 最接近的動作 · 差在哪」,收據記黃。
- **界線不變**:
  - VCGC 的動作是工具,不是閘門。
  - VDF / VRN 的業務動作(擷取 · 分析 · 報告 · 發自己帳本的號)走它們自己的 SystemManager,VCGC 不代做。
  - 會寫到別的系統的檔或冊的 VCGC 動作不做,改交該系統。
- 收據寫「用了哪個 VCGC 動作」;能用卻沒用、自己另寫 = 黃,寫理由。
- **架構規劃**:`VeritasIntelligenceAnalytics/docs/VIA_SystemArchitecture_SDD_v0100.md`,是規劃稿,等操作員核准。
  - 核准前只做唯讀的 P0 基線與 P2 對位,不動程式。
  - 核准後依它的 §9 階段做,VCGC 先。
  - 新增或改任何 SystemManager 動詞,先對它 §3 的標準契約(五系統同一份動詞表與 rc)。

<!-- VIA:CLAUDE-VCGC-FIRST-20261125:END -->

**2026-11-28 操作員附錄「GOVERNANCE-ADDENDUM:省 Token · 三道啟動 · 環境稽核 · 遠端控制」(待登需求 VCGC-REQ288 · 工作流 VCGC-WKF057;不是律。這裡只寫本檔原本沒有的部分,已有的只指出在哪一段;對不上的已列入「待操作員裁定」11–14)**

- **§1 省 Token 與路由**(已有:「第一步」· 「工具優先」· 「省 Token 全程開著」· REQ265 選動作順序)
  - 查依賴、模組邊界、呼叫鏈與註冊項,先用 Graphify(只跑本機 AST 模式,只讀本機產物),再用全文搜尋。
  - 有 pytest 的地方,除錯輸出一律 `pytest --tb=line -q --no-header --disable-warnings`;本倉的 `--selftest` 照舊用 `digest` 只留判決行。
  - OmniRoute 分派見待裁定 11。
- **§2 全景掃描與修復迴圈**(已有:SDD 與 AST 節點手術 · 「動語法樹很小心」· 「成功只增不減」· 補強三「自測不吃本機狀態」)
  - 迴圈:全景基線(`panorama.manifest.json` · git SHA)→ 靜態規範檢 → 修 → 重跑 → 紅燈數不得多於基線,多了就回滾那一批。
  - 棘輪帳就是鎖定帳 `VIA_SuccessLock_Ledger_v0100.jsonl` 與交接冊的已鎖成功數,不另立 `universal_ledger.jsonl`。
  - stdio 型 MCP 伺服器(`CGC_MDL279_MCPServer` 尾版)的 stdout 只給協定用;診斷輸出走 stderr。
  - 新寫的程式不用 `.iterrows()` / 逐列 `.apply()`。`eval` / `exec` 見待裁定 12。
- **§3 Python 為主 · 加速器 · 薄 PS**(已有:L117 · REQ266 · 「舊短指令改走 Python」· 「交給操作員的 PS 只有一支」)
  - 統一入口的每個短指令(`boot` · `scan` · `fix` · `audit` · `backup` · `restore` · `remote` · `test` · `status`)第一步先確認加速器執行時載到(`VIA_ACCEL is not None`)。
  - 長任務在 Windows 主機上可以要求不休眠(`SetThreadExecutionState`),結束時一定還原。
- **§4 先降壓 → 三個獨立流程**(已有:2026-11-18「啟動順序」3~6 道 · `VDF_MDL022` / `VRN_MDL260` SafeParallelLaunch 尾版)
  - 三道固定:① 快讀 / 備份 + 環境快檢;② 加速器 · 省 Token MCP · Graphify · 全景核心;③ 遠端控制狀態。
  - 各道是獨立子行程,各有自己的 PID、日誌與健康收據;一道壞了不拖垮另兩道。
  - 降壓只限本啟動器自己的子行程:執行緒上限環境變數(`OMP_NUM_THREADS` · `MKL_NUM_THREADS` · `OPENBLAS_NUM_THREADS` · `POLARS_MAX_THREADS`)、背景行程降成 below-normal。清孤兒與遠端控制見待裁定 14。
- **§5 快讀快備份 · 環境 100% 由 VCGC 安裝**(已有:REQ258 環境安裝規範 · `via-health` · 每日備份 `VIA_DailyBackup` 尾版 · 第五章備份協議)
  - 快讀:環境指紋(各境 `.dist-info` 清單的 SHA-256)沒變就直接用上一輪的結果,不重掃。
  - 覆蓋率要寫出 `vcgc_env_coverage`(%)與 `missing_count`,兩個數都對得上才綠;缺漏與違禁名單的處理見待裁定 13。
- **§6 遠端控制**(新增;只能在主機上驗)
  - 啟動流程最後只檢查遠端控制的狀態,寫 `remote_control_status.json`,並印一行就緒摘要;容器裡跑出的結果一律標「容器」。

**2026-11-30 操作員令「1–4 全加」(待登需求 VCGC-REQ304;不是律。來源:外部「Cline + OmniRoute + Graphify + memsearch + Ponytail」黃金配置稿,只收不違反現行裁定的 4 條;OmniRoute 拉起與送外部模型 · CLAUDE.md 縮到 450 Token · `universal_ledger` · 自編 SSOT 號 · 新 PS 啟動器 / 改 `$PROFILE` · AI 自己重建環境都不收,子系統自鎖 SSOT 快照與 memsearch 採用待裁定)**

- **輸出極簡梯**(補 REQ265「選動作的順序」第 3 步):真的要自己寫時,依序先試 刪掉不寫 → 標準函式庫 → 該境已裝的套件 → 一行表達 → 最小實作 + 自測;不為省一行另造輪子、不加沒被要求的重構,回覆只寫結論與證據。
- **Graphify 只查局部**(補 §1 省 Token):不把整份 `GRAPH_REPORT.md` 或 `graph.json` 讀進對話;只查單一節點、它的鄰居或一個社群,一次最多 15 個鄰居。圖過期先 `via-graph build --sys <系統>`(只跑本機 AST),不拿過期圖下結論。
- **安裝:從乾淨基線增量 · 成功一次備份一次**(補 REQ258 環境安裝規範):
  - 新工具只從「上一次成功組合(envgov 的 LKGC)」或「衝突修好、驗過之後的基線」往上加;基線不綠就先修,不在髒環境上疊裝。
  - 每次安裝成功(含修環境成功)當輪就寫:成功鎖帳 `VIA_SuccessLock_Ledger_v0100.jsonl` 一列(境名 · 計畫檔 · 裝前裝後 `.dist-info` 指紋 · 時間)+ envgov 的 LKGC 快照 + 每日備份;三樣缺一 = 沒完成,不推進基線。
  - 安裝失敗也要留紀錄(每日教訓帳),但不推進基線;回到上一個 LKGC。安裝仍只走 `via-health` → `via-install --plan-check` → `via-install --from-plan --yes`,由操作員的手(裁定 8)。
- **全景分批**(補 §2 修復迴圈):大範圍盤點一次只做一個社群 / 一個家族(最多 5 個檔的切片),結論當輪寫進交接冊 `handoff` 或每日教訓帳,下一批先讀這兩本再動手,不靠對話記憶;記憶工具(memsearch / agent-mem)採用前不接。

**2026-12-03 操作員令「SSOT-TOOLCHAIN-2026.12:網路工具與加速器版本 · 全 Python 模組化 · 薄殼 PS」(待登需求 VCGC-REQ335;不是律。來源:外部網頁對話稿。只收不違反現行裁定的部分;對不上的列入「待操作員裁定」16–19)**

- **鎖定的仍是工具,不是套件**:加速器 = `VeritasCeleritas_v1141`、網路工具 = `VeritasAegisNexus_v1652`(鎖冊 `VIA_ToolVersion_Lock_v0100.json`,2026-12-03 查過沒有更新版);換版只經 `via-vcgc tools activate … --apply`。
  **2026-12-08 更正**:鎖冊現為加速器 `VeritasCeleritas_v1149` · 網路工具 `VeritasAegisNexus_v1653` · 省 Token `CGC_MDL158` v0125 · `VCGC_StartupEngine` v0204。以後一律以鎖冊為準,本檔不再寫死版號。
- **擷取 / 運算套件參考版本**(PyPI 2026-12-03 實查;本表是升級目標,不是現況):

  | 套件 | 令列版本 | PyPI 最新 | base(3.13) | via_core_312 | via_vdf_312 |
  |---|---|---|---|---|---|
  | curl_cffi | 0.17.0 | 0.17.0 | 0.15.0 | 0.15.0 | 0.15.0 |
  | aiohttp | 3.14.3 | **3.14.5** | 3.13.2 | 3.13.5 | 3.14.0 |
  | niquests | 3.21.0 | **3.21.3** | — | — | — |
  | tenacity | 9.2.1 | 9.2.1 | 9.1.4 | 9.1.4 | — |
  | playwright | 1.65.3 | 1.65.3 | 1.55.0 | 1.60.0 | 1.62.0 |
  | uv | 0.13.12 | 0.13.12 | 0.11.3 | 0.13.9 | — |
  | polars | 2.2.0 | 2.2.0 | 1.40.1 | 1.40.0 | 1.41.2 |
  | duckdb | 2.0.1 | 2.0.1 | 1.5.2 | 1.5.2 | 1.5.3 |
  | orjson | 3.13.0 | 3.13.0 | 3.11.5 | 3.11.8 | 3.11.9 |

- **升級規則**:一律經 `via-health` → InstallGate `--plan-check`(三鏡像)→ envgov,逐境、從乾淨基線增量(REQ304);`polars` 1.x → 2.x、`duckdb` 1.5 → 2.0 是大版,先在隔離境過該系統自測與輸出驗證,再升現役境;`playwright` 只進隔離境。
- **新對外擷取依賴**優先選 `curl_cffi` · `aiohttp` · `niquests` · `tenacity`,但請求仍經 `[VIA:NET-BRIDGE]` 鎖冊網路工具;不另做 `VIA_NetSupport`。
- **照錄且本檔已有**:全部邏輯寫 `.py`、PS 只啟動(L117 / REQ266)· stdio MCP 不 `print()`(§2)· 四層 `MDL` → `ENG` → `CLS` → `FNC-LIB`(命名照 FunctionInventory 與引擎矩陣)。
- **不收**(同 REQ304):OmniRoute 進引擎路徑或送外部模型 · CLAUDE.md 瘦身到 300 Token · `logs/lessons.jsonl` · 新 PS 啟動器 · 倉根新冊(`vcgc_registry_ai.json` / `VCGC_REGISTRY_INDEX.md`)· Claude-Mem / Mem0 / Beads / Serena 採用前不接。
- **已有的對應工具**(要用就用這些,不另寫):註冊清單 = `CGC_MDL253 matrix` + 各系統 `engine-matrix`;一條龍檢視後修一輪 = `CGC_SystemManager v0128 launch --fix`(VCGC-REQ334);全景後修 = `CGC_MDL158 hydra` / `fix`。

**2026-12-03 操作員令「成功邏輯 JSON 保存 · 參數邏輯 JSON 化 · 引擎 py 化 · PS 只啟動 · 輸出 parquet · DuckDB 管理」(待登需求 VCGC-REQ339;不是律。已有的只指出在哪一段)**

- **成功的邏輯與識別方法用 JSON 保存,避免意外丟失**:引擎實測成功的判法(切分規則、角色判定、名稱比對、來源順序、門檻、字表)寫進該系統自己夾裡的 JSON 規則冊,冊內 `methods` 逐條寫「做法 · 證據(自測 / 實跑 · 容器或主機)」;換規則就出冊的新版號,舊版一字不動。每次實跑成功的方法與計數只增寫進 JSONL 成功帳(一輪一列)。
- **參數邏輯 JSON 化、引擎 py 化**:`.py` 只放做法,執行時讀規則冊尾版;門檻、字表、欄位對照、來源順序、輸出名稱不寫死在 `.py`。規則冊不在 = fail closed(不猜、不退回寫死的值)。
- **PS 單純用於啟動、越簡單越好**(已有:L117 · REQ266 · 「交給操作員的 PS 只有一支」)。
- **輸出的資料用 parquet 儲存**:要 csv / xlsx / html / json 等其他格式,另由轉換步驟處理,不在擷取或識別引擎裡多寫一份資料正本;JSON 只留收據(計數 · 狀態 · 路徑),不放資料列。
- **用 DuckDB 管理**:各系統的 DuckDB 檔只對 parquet 建 view(歷史 = 帶時間戳的 parquet,`_latest` = 最新一輪),查詢經 DuckDB;寫入失敗(檔鎖等)照實回報,parquet 仍是資料本體。
- 範例(VRN-REQ041):`VRN_ENG104_FilenameCut_v0101` 讀 `functional modules/VRN/registry/VRN_FilenameIdentity_Rules_v0100.json`;輸出 `VIA_Reports/vrn2/filename_check/` 的 parquet + `VRN_FilenameCheck.duckdb`(四個 view)+ `VRN_FilenameIdentity_Success_v0100.jsonl`。

**2026-12-05 操作員令「ONE-STOP-AI-BOOT-AND-ROUTING:一條龍啟動與全源讀取路由」(待登需求 VCGC-REQ350;不是律。原稿四段照收,工具名換成本倉真的有的那一個;對不上的列待裁定 20–22)**

- **Stage 0 讀憲章與教訓**:CLAUDE.md 由工具自動載入(原稿 `vcgc_claude_verb_router.py` 本倉沒有);教訓只列 `VIA_DailyChecklist_latest.md` 裡與本次子系統有關的前 2 條(原稿 `lesson_compactor.py` · `logs/lessons.jsonl` 本倉沒有)。
- **Stage 1 開機第一步只驗環境與工具**(不做業務、不擷取、不改檔):token 卡 → `via-health`(① 八路衝突 · 三鏡像 · 零安裝;原稿 `VIA_EnvManager.py audit` / `via audit` 本倉沒有)→ 讀各系統 `engine-matrix` 的 accel / net 兩欄(加速器 = `[VIA:ACCEL-BRIDGE]` 橋執行時載到;網路 = `[VIA:NET-BRIDGE]`;原稿 `accel_env()` / `VIA_NetSupport` 見待裁定 16)。
  - 另驗「境名與實際 Python 版本一致」:2026-12-05 實錄 `via_vdf_312` · `via_vrn_312` · `via_paddle_311` 等名寫 3.12 / 3.11 實為 3.13.7;uv 建的境 python.exe 會在自己行程放 `PYTHONHOME`,孫行程載錯版標準庫(SRE module mismatch)。主控台 `CGC_MDL149` v0207 起撤掉;重建境仍是操作員的 `via-envgov apply --approve`。
  - 放行:見待裁定 20。
- **Stage 2 啟動省 Token 與協作工具**:`VCGC_StartupEngine` 尾版(三道,裁定 14)· Graphify:`via-graph build --sys <系統>`(只本機 AST)· OmniRoute:只探測(裁定 11 · 待裁定 21)· Agent-Mem:agent-memory MCP(project `movies-dataset`;只存治理狀態與程式結構,不存研報 / 市場資料;原稿 `docs/vcgc_memory_vault/` 本倉沒有)· Ponytail:SessionStart 鉤子(操作員 2026-12-05 點名使用 → REQ342 的採用裁定視為已答)· Serena:未裝、未採用。
- **Stage 3 讀取路由**:
  | 來源 | 用這個 | 不做 |
  |---|---|---|
  | AI 對話紀錄 · 決策 | agent-memory `memory_search` → `HANDOFF_latest.json` 摘要 / pending → 每日教訓清單 | 不貼長對話、不讀整份 `GRAPH_REPORT.md` |
  | GitHub · PR · CI | `git status -s` · `git log --since="48 hours ago" --oneline` · `gh pr list` · `gh run list --limit 10` · `gh run view <id> --log-failed` · 重工守門 `check --fetch-prs` | 不拉整份 CI 日誌;不跨系統改檔 |
  | 本機檔案 · 程式碼 | `graphify query/path/explain` → token `read` → `slice` → `digest`;MCP `via_card` / `via_find` / `via_slice` | 不整檔讀大檔、不全倉盲 grep、不印大表 |
- **Stage 4 改碼 · 測 · 備份**:Ponytail 梯 → 薄尾出新版號(前版一字不動;`ast.parse` + `compile` + `--selftest` ×3)或 `CGC_MDL158 fix`(先乾跑)→ `handoff test <案>` → registry-sync + 編號(`VIA_ChangeSync … apply`;Windows 寫出的冊先對 HEAD 換行,不留整冊 CRLF 改動)→ `handoff checkpoint` → `VIA_DailyBackup` 尾版 + 鎖定帳 `VIA_SuccessLock_Ledger_v0100.jsonl`(原稿 `universal_ledger` · `.sdd_bak` 5 版 · `vcgc_sdd_surgical_patch` 本倉沒有)。測試輸出照 §1 用 `digest` 只留判決行。

**2026-12-07 操作員令「用 VCGC 全部工具啟用 Graphify · OmniRoute · Ponytail · agent-mem,之後每輪照用」(待登需求;REQ 號待 VCGC 登錄,不是律;與上文衝突時以上文與裁定為準)**

- **固定順序(操作員 2026-12-09 重申「先讀 CLAUDE.md · 用 VCGC 省 Token 工具 · 啟用 Graphify · OmniRoute · agent-mem · Ponytail 才往下做」)**:每則指令都照 ① 讀本檔 → ② token 卡(上文「第一步」)→ ③ 下一行 `inventory` 清點四樣 → ④ 照下列四項各自啟用或寫明缺什麼 → ⑤ 才做該則指令的事。四樣不在不擋路(照實寫黃 / 灰並往下做),但不得跳過 ①–④。
- **每輪動工前先清點四樣**(一行,收據 `VIA_Reports/vcgc/startup_v0200/tool_inventory_status.json`):
  `python3 "$(ls "VeritasIntelligenceAnalytics/supportive modules/registry/"VCGC_StartupEngine_v*.py | sort | tail -1)" inventory`
- **Graphify**:動到哪個系統、它的圖 STALE 就先重建:`VIA_FROM_VCGC=YES python3 "$(ls "VeritasIntelligenceAnalytics/supportive modules/registry/"CGC_MDL280_VCGCAgentOSHub_v*.py | sort | tail -1)" graphify run --system <系統>`(只跑本機 AST;主機短令 `via-graph build --sys <系統>` 同一件事)。查依賴只讀局部:一個節點 + 最多 15 個鄰居,不讀整份 `graph.json` / `GRAPH_REPORT.md`。
- **agent-mem**:接手先 `memory_search`(agent-memory MCP);MCP 連不上時,唯讀(`mode=ro`)查外掛資料檔 `memory.db` 的全文索引。只存、只查治理狀態與程式結構,不存、不送研報與市場資料。
- **OmniRoute**:照裁定 11,只探測 ONLINE 並記收據,不進任何引擎或 VCGC 動詞的執行路徑;容器裡 OFFLINE 照實寫。
- **Ponytail**:主機 Claude Code 外掛 `ponytail@ponytail`;容器或雲端工作階段沒有它時,手動照 REQ304 極簡梯做(刪掉不寫 → 標準函式庫 → 已裝套件 → 一行 → 最小實作 + 自測)。
- **收據寫四樣各自的狀態**:OFFLINE · ABSENT · STALE · MCP 連不上都照實寫成黃或灰,不算綠;容器結果標「容器」。

<!-- VIA:CLAUDE-20261208:BEGIN -->

**2026-12-08 操作員令「擷取 CLAUDE.md 與外部稿結合優化:VCGC 20 加速器 · PS AST 進度條範本 · 全引擎下載即展開啟動 · 網路工具與 MOPS 禁令」(待登需求 VCGC-REQ372 · 工作流 VCGC-WKF059;不是律。來源:外部對話稿兩段(任務 Prompt + 憲章內文)。只收不違反現行裁定的部分,工具名換成本倉真的有的那一個;對不上的列待裁定 23–27)**

- **外部稿名稱對照**(以後同類稿先查這張;本倉沒有的不照名字另造):

  | 外部稿寫的 | 本倉真的那一個 | 狀態 |
  |---|---|---|
  | `vcgc_claude_verb_router.py` | 工具自動載入本檔 + token 卡 `tools` / `verbs` | 不另做 |
  | `via_vcgc_mcp_server.py` | `CGC_MDL279_MCPServer` 尾版(`.mcp.json`;唯讀 `vcgc_read_card`) | 已有 |
  | `lesson_compactor.py` · `logs/lessons.jsonl` | `VIA_DailyChecklist_latest.md` · `VIA_DailyLessons_Ledger_v0100.jsonl` | 已有 |
  | `VCGC_AgentContextOrchestrator_v0100.py` | 同名,在 `supportive modules/registry/` | 已有 |
  | `VCGC_StartupEngine_v0200.py` | `VCGC_StartupEngine` 尾版(鎖冊 `agenttools`;`inventory` 動詞) | 已有 |
  | `VCGC_GateRunner_v0100.py` · `.githooks/vcgc_precommit_guard.py` · `Invoke-VcgcMasterGate.ps1` | 重工守門 `VIA_ReworkGuard` 尾版 `check --fetch-prs`(含 pre-commit / CI)+ `VIA_ChangeSync … check` | 不另做;新規則加進重工守門 |
  | `vcgc_sdd_surgical_patch` · `.sdd_tmp` / `.sdd_bak` 五版 | 薄尾新版號(前版一字不動)+ `CGC_MDL158 fix`(先乾跑)+ 共用冊原子換檔 + 鎖定帳 | 不另做 |
  | `vcgc.accel_runtime` · `accel_env()` | `[VIA:ACCEL-BRIDGE]` 橋 → `VIA_SuperAccel_Module` → 鎖冊 `accelerator`;生效 = `VIA_ACCEL is not None` | 見待裁定 16 |
  | `fast_etag_304()` · `get_compact_accel_manifest()` | token `--if-etag` · token `tools` | 已有 |
  | `vcgc.net_support` · `NetClientPool` · `@net_retry` | `[VIA:NET-BRIDGE]` 橋 → 鎖冊 `network`。`supportive modules/VIA_NetSupport.py` 是 2026-08 的舊輔助層(底層 requests),不是鎖冊網路工具,不升級成新擷取棧 | 見待裁定 16 · 17 |
  | `universal_ledger.jsonl` | `VIA_SuccessLock_Ledger_v0100.jsonl` + 交接冊已鎖成功數 | 已有 |
  | `docs/vcgc_memory_vault` | agent-memory MCP(只存治理狀態與程式結構) | 已有 |
  | `vrn_venv` · `vdf_venv` | Baseline 冊的境名(`via_vrn_312` · `via_vdf_312` …) | 見待裁定 22 |
  | `Sync-ViaWikiAndBooks.ps1`(第五章 Q2 引用) | 本倉沒有;Graphify 用 `via-graph build --sys <系統>` | 第五章照錄不改 |
  | `ACC01_AST` … `ACC20_DEPLOY` | 顯示用代碼,見下一點 | 見待裁定 23 |

- **20 加速器顯示用代碼**(不是編號、不進編號冊、不是正本)。正本 = 批 655 方法存檔 `docs/methods/VIA_METHOD_MegaPrompt_20Accel_6Streams_v0100.md`;實際載入的加速器只有鎖冊 `accelerator` 那一支。代碼只用在進度列與收據的「執行中加速器」欄:
  `ACC01_AST` AST 精準解析 · `ACC02_SEM` 多語言語意模型 · `ACC03_HYDRA` 九頭龍風險預測 · `ACC04_TOPO` 依賴拓撲排序 · `ACC05_SANDBOX` 沙盒隔離執行 ·
  `ACC06_FIX` 自動修正建議生成 · `ACC07_PANO` 三輪全景式分析 · `ACC08_SSOT` SSOT 對齊 · `ACC09_MATRIX` 視覺化矩陣生成 · `ACC10_CLUSTER` 錯誤分類與分群 ·
  `ACC11_PERF` 性能與複雜度分析 · `ACC12_SYNC` 多子系統同步檢視 · `ACC13_ROLLBACK` 版本差異與回滾 · `ACC14_RATCHET` 覆蓋率與回歸檢查 · `ACC15_ORDER` 修正順序最佳化 ·
  `ACC16_PROG` 動態進度條 · `ACC17_NARR` 動態說明 · `ACC18_NONBLOCK` 非阻塞 PowerShell 執行 · `ACC19_MULTI` 多引擎整合 · `ACC20_DEPLOY` 自動部署與環境初始化。
- **執行期 / 網路套件版本**:外部稿的 `[SSOT-TOOLCHAIN-2026.12]` 清單就是 12-03 段那張表(升級目標,不是現況),不另抄;工具版本以鎖冊為準。
- **PS 進度條範本**(新增;新 `.ps1` 與新版號適用,既有檔見待裁定 24):
  - 進度由 Python 報:長任務每一步在 **stderr** 印一行 `[PROGRESS:NN%] <說明>`;stdout 只給資料與 MCP stdio,不混。
  - PS 只渲染:解析 `\[PROGRESS:(\d+)%\]\s*(.*)` → `Write-Progress` + 一行主控台進度,例 `[████████░░░░░░░░░░░░] 40% | ACC16_PROG + 網路橋 | ETA 00:12`。
  - 收尾印一張執行摘要:工作數 · 過 · 敗 · 耗時 · 執行緒 · 記憶體 · 執行中加速器 · 備份 / LKGC。
  - 錨點 `# [AST-ANCHOR: VCGC_ACCEL_HEADER]` · `# [AST-ANCHOR: VCGC_PROGRESS_UI]` 只加在新檔與新版號;PS 加速器標記照舊(`CELERITAS-TEMPLATE-JOIN` + `[VIA:PS-ACCEL`)。
  - 交付前 `[System.Management.Automation.Language.Parser]::ParseFile`(或 `ParseInput`)0 錯誤;容器沒有 pwsh 時寫「PS 解析沒量」,不寫綠。編碼見待裁定 25。
- **下載即展開 · 啟動**(對到既有鏈,不另立):
  - 偵測:`VCGC_StartupEngine` 尾版 `inventory` + `via-health` ①。
  - 下載與安裝:`via-install --plan-check` → `via-install --from-plan --yes`(三鏡像 · 全部釘版 · 由操作員的手,裁定 8 / 13)。
  - 展開 / 註冊:registry-sync + 編號。啟動 / 健康探針:StartupEngine 三道(裁定 14)+ 各系統 `engine-matrix` 的 accel / net 兩欄。
  - 不假綠:OFFLINE · ABSENT · STALE · MCP 連不上照實寫黃 / 灰。
  - 六類對到鎖冊的家:加速器 `accelerator` · 網路工具 `network` · Layout `layout` / `pdfplumber` / `ocr` / `praddle` · NLP `nlp` · Agent 工具 `graphify` / `agenttools`;Markdown 引擎與 memory vault 鎖冊沒有專屬家,要的話先登需求。
- **對外擷取引擎與 MOPS 網路禁令**(新增):
  - 非 MOPS 的對外擷取引擎:照 REQ266 與 11-18「網路工具覆蓋對外擷取的引擎」,經 `[VIA:NET-BRIDGE]` 鎖冊網路工具;新依賴優先用 12-03 段的擷取棧;既有 `requests` / `httpx` 不禁(裁定 17)。
  - **MOPS(公開資訊觀測站)一律不掛網路工具**。下列任一成立就算 MOPS 檔:檔名 · 路徑 · 類別 · 函式名含 `mops`(不分大小寫);程式裡有 `mops.twse.com.tw` / `mopsov.twse.com.tw` 字串常值;是 MOPS SSOT 條目。這些檔不得加 `[VIA:NET-BRIDGE]`,不得匯入鎖冊網路工具或任何網路加速件(含 AccelNet 網路件)。一般加速器橋見待裁定 26。
  - 判定用語法樹(匯入 · 呼叫 · 字串常值),不用全文字串搜尋。這條規則加進重工守門當新的一類(pre-commit / CI 紅 = 不推),不另做 `.githooks/vcgc_precommit_guard.py`。守門新版做好前,出新版號或推送前手動跑一次。
  - **2026-12-08 現況**(檔名掃描,容器):檔名含 mops 的 `.py` 共 2 支。
    - `supportive modules/network/SUP_MDL629_MopsMonthlyRevenueSeed_v022.py`:**已掛網路橋(違反)**。待操作員確認後出新版號拿掉網路橋,前版不動。
    - `supportive modules/network/SUP_MDL628_MopsMonthlyRevenueFinalValidator_v0221.py`:只有加速器橋。
    - 內容打 MOPS 網域、但檔名不含 mops 的檔還沒全倉掃(整樹內容搜尋逾時),跟重工守門新類一起做。
- **不收**:
  - 任務 Prompt 的一鍵派送(在操作員的殼設 `VIA_NET_CONSENT=YES`,再叫 AI 讀剪貼簿存成的檔):同意閘只在安裝 / 擷取閘那一步的子行程裡設(裁定 1)。
  - AI 自動補裝、自動拉起 OmniRoute(裁定 8 · 11 · 13)。
  - 移除既有 `requests` / `httpx`(裁定 17)。
  - 整倉 `.ps1` 一次注入(待裁定 24)。
- 已有、不重抄:pytest 精簡輸出(11-28 §1)· Graphify 只查局部(11-30 · 12-07)· 業務邏輯全在 `.py`、PS 只啟動(L117 · REQ266)· 原子寫入與回滾(11-16「共用冊寫入要鎖」· 11-28 §2)。

<!-- VIA:CLAUDE-20261208:END -->

**2026-12-08 操作員令「這個加速器很強,全面導入;將它的名稱寫在 CLAUDE.md 上」(待登需求;REQ 號待 VCGC 登錄,不是律;與上文衝突時以上文與裁定為準)**

- **名稱:VIA AccelNet**。入口 `VIA_AccelNet.py`;倉內 `VeritasIntelligenceAnalytics/AccelNet_v0101/`(15 檔)。操作員主機另有 `Downloads\VIA_AccelNet_v0100.zip`(63 項 · 1,728,695 bytes · SHA-256 `C638FC0405A6EBE963697DAC639FDD86CB752EA7F36F9B7DF449F96D765DA7A4`);壓縮檔內容 AI 讀不到,只看過檔名清單。
- **它是什麼**(2026-12-08 容器實查):不是取代鎖冊加速器的另一顆運算核心,是包在外面的一個入口:
  - `via_boot.activate()`:行程開頭設 CPU 執行緒預算(`OMP_NUM_THREADS` · `MKL_NUM_THREADS` · `OPENBLAS_NUM_THREADS` · `POLARS_MAX_THREADS` = min(4, 核心數 ÷ 2),已設得更小的不放大)。
  - `native <倉>`:驗鎖冊兩筆 SHA 後載入現役 Celeritas 與 AegisNexus。
  - `probe`:受治理的單次 JSON 探針(快取 · 冷卻 · 對外閘)。
  - `candidate` · `audit` · `stage` · `materialize` · `migrate` · `guard-run` · `catalog` · `lookup` · `review` · `vdf-pc` · `verify`。
- **實測(容器;主機未實跑)**:
  - `native <倉>` rc 0:鎖冊 accelerator v1149 · network v1653 · 對外閘關 · 分塊運算有回來。
  - `verify` FAIL:倉內夾沒有 `test_engine.py`(壓縮檔裡有)。
  - `candidate` 對一支引擎實跑:在 `from __future__` 之後插兩行 `import via_boot as _via_runtime` / `_via_runtime.activate()`。
  - 省 Token `read` 骨架:15 檔 19 問題(14 支 `.py` 沒掛 `[VIA:ACCEL-BRIDGE]` · 裸 except 1 · 吞例外 2 · 以 `sys.executable` 派別支 1 · 釘死版號 1)。它不在工具鎖冊上。
- **全面導入怎麼做**:見「待操作員裁定」第 28 項;裁定前照保守的一邊。執行緒預算上限 4 對大運算引擎(Polars · DuckDB)可能變慢,導入前要在主機量過。

**2026-12-11 操作員令「03_VRN mcp to above vrn vcgc vdf」(待登需求 VCGC-REQ374;不是律)**

- 分家根(`<家目錄>\OneDrive\Documents\VeritasIntelligenceAnalytics\`)上層一份 `.mcp.json`,登三支唯讀 MCP:`via-vcgc` → `01_VCGC` · `via-vdf` → `02_VDF` · `via-vrn` → `03_VRN`;每支只讀自己的夾,互不跨讀;給本機 Claude Code 用。
- 本體 `supportive modules/registry/VIA_SystemMCP` 尾版(分家後在 `00_Shared`):只用標準函式庫、不匯入 `CGC_` / `VDF_` / `VRN_` 模組(VCGC 壞了 VDF / VRN 的 MCP 照常)。工具 `sys_info` · `find` · `card` · `slice` · `tails`,全唯讀零網路;資料檔、`.txt`、`VIA_Reports` 與研報 / 收件 / 擷取與 OCR 產物(`staging` · `ocr_out` · `docx_struct` …)/ 輸出 / 日誌夾一律拒絕;`.jsonl` 只給欄位結構;`.json` 原文只給 `registry` · `SSOT` · `config` · `schema` 等核准夾裡的冊與設定,其餘 `.json` 只給鍵結構。
- 安裝一行:`python <倉>\VeritasIntelligenceAnalytics\supportive modules\registry\VIA_SystemMCP_v0100.py install`(乾跑)→ 加 `--apply` 才寫(本體複製到 `00_Shared`、合併既有 `.mcp.json` 並留備份、寫設定前照那一行真的起三支 stdio 行程驗,起不來就不寫)。之後在分家根開 Claude Code,核准三支,`/mcp` 看 connected。
- 倉根 `.mcp.json` 的 `vcgc`(`CGC_MDL279`)照舊,是倉內用的;分家根這三支是分家後各系統自己的。

**2026-12-11 操作員令「檢查下載件是否全部部署進 01_VCGC」(待登需求 VCGC-REQ375;不是律)**

- 工具 `docs/handoff/ai/VCGC_DeployCheck` 尾版(分家後在 `01_VCGC`):`run --src <檔|夾|zip> … [--list <清單>] [--target <01_VCGC>] --open`。只讀、零網路;內容鍵比對(文字檔去 BOM、CRLF → LF),目標內 zip 成員也算。
- 燈:綠 = 已部署(內容相同 / zip 或夾全在)· 黃 = 部分在、同名不同內容、或目標有較新版 · 紅 = 沒部署 · 灰 = 來源不在或是網址(GitHub 倉先 clone 再給夾)。
- 缺口紀錄:最接近的 `VIA_DownloadsSync` 只比倉的 git 索引;本工具補「比任意資料夾」。

**2026-12-11 操作員令「開發唯一入口流程引導 · 流程圖 · 工具可新增 · plotly / seaborn」「全部裝進工具註冊、寫齊交互連結」(待登需求 VCGC-REQ376;不是律)**

- 開發唯一入口的機器版 = 冊 `supportive modules/registry/VCGC_DevEntryGate_SSOT` 尾版(CLAUDE.md §1 的 ①–⑤ + 「要做什麼 → 工具」列,每列帶 kw · cmd · not · links)。
- 動詞在 `docs/handoff/ai/VIA_VCGCToolBoard` 尾版:`gate guide "<要做什麼>"`(引導)· `gate check`(逐列燈)· `gate map --png --open`(Plotly 流程圖 · 交互連結圖 · seaborn 快照 · Mermaid)· `gate add … --apply`(新增工具 = 冊出新版號)。
- 工具註冊清單(`python3 "$E" tools`)十五家:新增 `systemmcp` · `deploycheck` · `devgate`(VIA-TOOL-0283–0285);AI 功能卡 v0109 起每家帶 `links`(交互連結)。
- 新做好一支工具:① `gate add` 進冊 → ② 要進鎖冊的照 ToolActivate 新版號 + 引擎版本冊席位列 + 功能卡 + `tools activate --apply`。

**2026-12-11 操作員令「register all libs by application category and env all document in vrn vdf」(待登需求 VCGC-REQ377;不是律)**

- 函式庫的「用途類別」= 環境治理冊 `VIA_EnvGovernance_Baseline` 尾版的 `families`(ocr · docs · nlp · data_fetch · table_extraction · plot_ui …);「環境」= 該家族的 `target_env`。新件登記 = 冊出新版號、把件加進它所屬家族的 `members`(import 名和 pip 名不同時補 `import_name_map`),不新增家族、不動 base。
- 對帳工具:`docs/handoff/ai/VIA_LibsInventory` 尾版 `audit`(只讀;`--apply` 才寫盤冊 `VIA_LibsInventory_SSOT`,盤冊記量測當下的安裝層,只在主機寫,容器只乾跑)。覆蓋率要 100%、L5 / L6 / L7 = 0。裝件仍走 `via-envgov` / `via-install`(操作員的手)。

**2026-12-11 操作員令「所有流程也要大歸類 workflow for vcgc vrn vdf」(待登需求 VCGC-REQ378;不是律)**

- 規則冊 `supportive modules/registry/VCGC_WorkflowTaxonomy_SSOT` 尾版:九大類(C1 入口與編排 … C9 守門 · 備份 · 修復)· 每類關鍵字 · `overrides`(每條寫 why)。
- 工具 `docs/handoff/ai/VCGC_WorkflowTaxonomy` 尾版 `classify --open`:只讀 VCGC / VRN / VDF 三本工作流冊尾版,出 `VIA_Reports/vcgc/WFTAX_latest.{json,html}`;不寫回任何工作流冊。新工作流進冊後重跑,紅(零分)/ 黃(信心 < 0.6)補關鍵字或 overrides。

**2026-12-11 操作員貼外部清單「純 CPU 輕量工具鏈」五組 × 10 件 +「new py」(選登記 + 檢查;待登需求 VCGC-REQ379;不是律)**

- 清單正本 = 冊 `supportive modules/registry/VCGC_CpuToolkit_SSOT` 尾版;pip 件的用途家族與目標環境仍以環境治理冊尾版為準(v0107 補登 20 件)。前端 JS 件(Markmap · Mermaid · Cytoscape · D3-Hierarchy · jsMind)不進 python 環境。
- 檢查:`docs/handoff/ai/VCGC_CpuToolkit` 尾版 `check --open`(綠已登且裝 · 黃已登未裝 · 紅沒家族 · 灰 JS)。外部清單附的 `pip install …` 一行不採用;裝件只走 via-install。

**2026-12-11 操作員令「implement all tool to …\01_VCGC and integrate with the existing engines」(選「01_VCGC 自足」;待登需求 VCGC-REQ380;不是律)**

- 部署到分家夾只經 `docs/handoff/ai/VIA_SystemSplitCopy` 尾版(v0102 起):先 `plan --only 01_VCGC`(乾跑)再 `apply`。v0102 起前版鏈跟尾版同夾、01_VCGC 帶 00_Shared 與 VDF / VRN registry 冊的副本、01_VCGC 的工具鎖冊副本換前綴;不刪任何檔、衝突不覆寫。
- 不在 01_VCGC 裡手改檔:改倉 → 提交 → 再部署;部署後在 01_VCGC 裡跑 token 卡 · `tools` · `gate check` 驗。工具註冊十八家(v0115 起 +wftax · cputoolkit · splitcopy)。

**2026-12-11 操作員令「用 vcgc 工具清點並模塊化這些 NLP 引擎,情景是檢視注入 AST 類別分類 · 一個 PS 跑 20 加速器 · 動態進度條 · 不卡斷」(待登需求 VCGC-REQ381;不是律)**

- 下載的引擎件(檔 · 夾 · zip)先跑 `docs/handoff/ai/VCGC_EngineIntake` 尾版 `run --src … --scenario nlp`(只讀、不執行來源、zip 在記憶體讀),操作員端一支 `docs/handoff/ps/Invoke-VCGC-EngineIntake-v0100.ps1`。
- 看三件事:對倉(SAME 不用收 · NEW / NEWER 走 `CGC_MDL057_Intake` 收件出薄尾新版號)· 注入(只有標記沒有真匯入 = 假加速 = 黃)· 模塊化(跨家族同一函式先抽共用,分岔先裁定哪一版)。

**2026-12-11 17:24 操作員令「先把所有功能展開模塊化 CLS FNC-LIB … 01_VCGC 裡的從新命名按功能重組統一,有一個 VIA_VCGC_ENG01_SystemManager 來統合註冊,註冊 json 掛在他身上,這區重新編號」+「用 vcgc 工具進行」(裁示:NLP 10 套先做 · 直接改名搬動 · 擬定號 · 分岔全部保留;待登需求 VCGC-REQ382;不是律)**

- 本區管理器 = `supportive modules/registry/VIA_VCGC_NLP/VIA_VCGC_ENG01_SystemManager` 尾版;規則冊 `VIA_VCGC_ENG01_BuildRules` 尾版(功能分類正則 · 庫清單 · 路徑錨 · 資源 · 測試組);註冊冊 `VIA_VCGC_ENG01_Registry_v0100.json` 掛在同夾(build --apply 產出,不手改)。新名 `VIA_VCGC_{CLS|FNC}##_{功能}_{原名}_v0100`,CLS = 以類別為主的檔、FNC = FNC-LIB 函式檔;號碼(ENG01 · CLS## · FNC##)一律 PROPOSED,#902 合併後才走 registry-sync / NumberingSystem 轉正。
- 「搬動」在 VCGC 這一側 = 產生改名後的副本:只改匯入(語法樹改指新名)· 規則冊列的路徑錨 · 檔頭加速器橋,其餘位元組不動,每一處改動記在註冊冊 `edits`;VRN / VDF 的原檔不動(§0),要退役由 VRN 自己的管理器決定。L05(SUP_MDL866 薄尾鏈,工具鎖 nlp 家族)· L06 · L07 · L08(VRN)· L10(VDF)只登記不搬。
- 驗收:`check`(雜湊 · 語法 · 每支匯入 · 原檔符號一個不少)綠;`verify`(原件自己的測試組改跑新位置,經相容別名 via_nlp_engine / VUSIPE / v5…)不低於原件基線。同名不同內容的函式不自動合併,記在註冊冊 `variants` 待操作員裁決。工具鎖 `tools` 家族登錄要 VIA-TOOL 號,同樣延到 #902 合併後。
- 重工守門 `VIA_ReworkGuard_v0109`(薄尾):R11「*KEY* = 長常數」不再把小寫蛇形標籤(至少三段純小寫英文字,如 `tokenizer_used = "unicode_rules_not_linguistic_ws"`)當金鑰;真金鑰樣式照樣紅。CI 跑 main 上的守門檔,本版合併前 CI 的 rework-guard 對 FNC13 那支仍會誤報紅一條。

**2026-12-11 18:18 操作員令「視覺鎖定 風格鎖定 顏色鎖定 HEADER 上鎖凍住」+ 五個繪圖工具(Mermaid.js · Graphviz · Diagrams · D2 · React Flow);裁示:出一本圖表視覺鎖冊 · 做繪圖引擎,搭配 PLOTLY SEABORN(VCGC-REQ383 · VCGC-WKF070 · 入口閘 T30)**

- 圖的視覺只有一個來源:`supportive modules/registry/VCGC_ChartVisualLock_SSOT` 尾版(色票 · 燈色 · 字型 · 尺寸 · 系列色 · 連續色 · HEADER 三行模板)。它帶 `lock_sha256`(tokens + header 正規化雜湊);要改視覺只能出鎖冊新版號並重算雜湊,前版一字不動。雜湊不符 = 紅,引擎不出圖。
- 畫系統圖 / 架構圖 / 流程圖一律走 `docs/handoff/ai/VCGC_DiagramEngine` 尾版(`check` · `build --open` · `lock --html <頁>`);後端清單在 `VCGC_DiagramEngine_SSOT` 尾版。不手寫配色、不改 HEADER;後端自帶的主題色由引擎的鎖色器換成最近的鎖冊色。
- 後端沒裝 = 黃(該圖退成 .mmd / .dot / .d2 原文),要補照環境規範經 via-install(diagrams 在基線 v0108 plot_ui 家族);D2 是外部 CLI、React Flow 是前端元件(灰,只產 nodes/edges JSON),都不進 pip 冊。

**2026-12-11 23:08 操作員令:把 Downloads 裡的交付 zip 整合進 01_VCGC,用 VCGC 省 Token 工具做全景檢視和剩下的(VCGC-REQ384 · VCGC-WKF071 · 入口閘 T31)**

- 交付 zip 進分家夾一律走 `docs/handoff/ai/VCGC_ZipIntegrate` 尾版(`plan` 乾跑 → `run --open`),不用 `Expand-Archive -Force` 直接蓋 01_VCGC。規則在 `VCGC_ZipIntegrate_SSOT` 尾版。
- 每包取最新下載;整合包(最新交付)先落且優先,舊包同一路徑內容不同 = STALE 不寫;交付件換新前舊檔搬 `_retired/intake_<時間>/`;倉內複本型的包只補缺,已有不同內容 = CONFLICT 收件待裁;VRN / VDF / VAP 的檔 = FOREIGN 不代寫;zip-slip = 紅。
- 落完接著跑全景檢視(token 工具 tools · scan · delta · 只掃整合進來 .py 的 hydra · EngineIntake · 各引擎驗收),paste 包 ≤ 60 行末行 NEXT。
- EngineIntake v0101:橋標記只認真的註解(字串裡的不算),修 v0100 自判「MOPS 掛網路橋」的誤報。

**2026-12-12 00:39 操作員令「解決全部清單 · 備份 · 交接報告 · 啟動 Graphify 紀錄 · ONE PS TO HANDLE ALL」(VCGC-REQ384 續)**

- 同一行 PS 改叫 `VCGC_ZipIntegrate run --finish`:整合 → 全景檢視 → Graphify 紀錄(`CGC_MDL280 graphify run --system VCGC`;沒有隔離 graphify 環境 = 灰,不在這裡裝)→ 01_VCGC 本地備份 → 交接卡,同一頁 · 同一包 paste。
- 備份照第五章六問預設:只備 01_VCGC 程式與冊(不帶 VIA_Reports · _retired)· 本機非 OneDrive `~/_via_backups/VCGC` · 先寫 `.sdd_tmp` 驗過再換名 · 留 5 份,舊的搬 `_rotated`(以搬代刪)· Fail-Closed(編譯紅 / 整合被拒就零寫入)· 不碰 git。`VIA_DailyBackup` full 要整倉三冊與 VDF / VRN 管理器才過閘,分家副本不用它(缺口記黃)。
- 交接卡照第六章 6.1 第四組:`VIA_Reports/vcgc/integrate/HANDOFF_VCGC_latest.md`(+ 時戳一份,只增)。

**2026-12-12 18:11 操作員令「將所有 ssot regex 同義字 date year/quarter yyyy-mm 全部整合 email broker dict rating list sync vrn vdf 只增不減除非衝突」(VCGC-REQ385)**

- 工具 `VCGC_SsotUnion`(冊 `VCGC_SsotUnion_SSOT` 尾版):中央冊 `VIA_Central_Synonym_Regex` 尾版是正本,一字不改;VRN / VDF 的正則 · 日期 · email · 數字格式 · 券商冊 · 評等表 · 財報同義字 · 欄名只補沒有的。同名不同內容、一個別名指到兩家 = 衝突,不收,逐條列待裁;聯集冊拒絕名單照擋。
- 日期存法:年 `YYYY` · 季 `YYYYQn` · 半年 `YYYYHn` · 月 `YYYY-MM` · 日 `YYYY-MM-DD`(顯示另轉);兩位數年 / 民國年換算照 VRN 2026-09-25 規則。要改哪一格,出冊新版。
- 倉內 `run` 出中央冊新版號;主機 `run --fixed-only` 不出新版號,只補 01_VCGC 固定檔名共用冊(舊檔副本留 `_retired/ssot_union_<時間>`)。VRN / VDF 的冊只讀,它們自己重讀共用冊;VDF 副本跟新版不同時,只報告,由 VDF 自己重抄。
- 一行 `run --finish` 已含這一步(在 Graphify 之前)。

**2026-12-12 19:24 操作員裁定券商正典鍵(VCGC-REQ385 續)**

- 麥格理 = `MCQ`(照 2026-10-05「麥格理MCQ」;19:24 打的 MQC 是筆誤,收成別名)· 華南永昌 = `HUANAN` · BofA / 美林與野村照聯集冊已有裁定(BAML / ML → BOFA;NMR / NOM vs NOMURA 聯集冊沒裁,仍待裁)。
- 裁定寫在 `VCGC_SsotUnion_SSOT` 的 `broker_rulings`;已裁的舊紀錄併進正典鍵那條、舊條留 `superseded_by`,別名索引改指正典鍵並逐條列 RULED —— 只增檢查只放行這些路徑。

**2026-12-12 19:31 操作員令「VCGC建立系統統一控管」:VIA_TEMPORAL_REGEX_SCHEMA + TW_SECURITY_SCHEMA(VCGC-REQ386)**

- 冊 `VCGC_TemporalSecurity_SSOT` 尾版:兩份 schema 照原文收、一字不改;AI 的判斷只寫在 `rulings` / `notes`。工具 `VCGC_TemporalSecurity`:`check`(冊自檢 + 中央冊收齊)· `classify <字串>`(代號 → 平台 / 交易所 / 個股或 ETF 尾碼類別;時間 → 照優先序正規化成 canonical_format)。
- 存法照 schema:季 `YYYY-Q#` · 半年 `YYYY-H#` · 會計年 `FY-YYYY` · 時間 `HH:MM:SS`;A / E / F / P 另存一欄。這取代 18:11 那條的 `YYYYQn` / `YYYYHn`(中央冊 RULED,舊值留 `prior_store`)。
- 年份 vs 股號照中央冊 `YEAR_BY_ROSTER`(批 472 裁示 A):YEAR 字形會中 2002 / 2015 / 2023 / 2027 / 2030 這些股號 → 要拿代號冊對帳(`--roster`);冊不可得就不判年份,標「未經庫對帳」。
- 筆記三平台表的通用正則(`00\d{3}[ABDLRTUV]?`)抓不到 0050 / 0056 / 006208 / 009800 / K C M S 尾碼 → 以 JSON schema 為準。中央冊較窄的舊寫法(`TWETF_Passive*` 等)照只增不減留著,記在 `regex_supersede`;VRN / VDF 何時改用 `SEC_*` / `TEMPORAL_*` 由它們自己決定。
- 一行 `run --finish` 在 SSOT 整合之後多跑 `VCGC_TemporalSecurity check`(只讀)。

**2026-12-12 19:46 操作員令「one ps +20個加速器+動態進度條 +不卡斷」(VCGC-REQ387)**

- 一支 PS = `docs/handoff/ps/Invoke-VCGC-ZipIntegrate-Finish-v0100.ps1`(隨整合包走):取 Downloads 最新 `VIA_VCGC_Integrate_*.zip` → 展到暫存 → 背景跑包裡的 `VCGC_ZipIntegrate run --finish`(BelowNormal)→ 進度列照 `[PROGRESS:NN%]` 畫(20 加速器代碼 · 本步秒數 · ETA,只往前)→ 黃 paste 包 · 紅錯誤 · 摘要 → 開頁 → 還原環境、收暫存夾。只啟動與渲染,邏輯在 Python(L117)。
- 操作員那一行只負責找包、展開、叫這支 PS;不填路徑。

**2026-12-12 20:16 操作員令「檢視 vcgc / vrn vdf 有無有效串連所有單元 … 進入 vcgc 便啟動 graphify omniroute ponytail agent-mem … 準備好串聯 html u/i … 凡更新都要留紀錄」(VCGC-REQ388)**

- 串連檢視照 §0:各系統自報的動詞為準(VDF / VRN 管理器 status · links · records · sync · tools · launch · monitor · page / ui),VCGC 只讀、只攤開;對方的缺口交對方管理器,VCGC 不代修(裁定 ⑬)。
- 三系統入口頁 = `VCGC_StartupEngine links`(→ `CGC_MDL274` 尾版 portal)。主機分家時 v0119 起讀旁邊 `02_VDF` / `03_VRN` 的自報 `<SUB>_UI_MANIFEST.json`:鏡像只寫 VCGC 自己的 `VIA_Reports/<sub>/`,iframe 改指對方自己的頁;沒有自報清單 = 灰。
- 「進 VCGC 就啟動四工具」= 清點 + 修法一行:Graphify(隔離環境)· OmniRoute(裁定 11 只探測)· Ponytail(本機外掛)都由操作員的手經安裝閘;agent-mem 跟帳號同步。`run --finish` 一行已含清點 · VDF ui · VCGC ui · 入口頁,收尾自動開入口頁。
- 「凡更新都要留紀錄」:需求冊 · 工作流冊 · 規則全冊 · git 提交之外,交付件照實補登成功鎖帳 `docs/handoff/daily/VIA_SuccessLock_Ledger_v0100.jsonl`(只增;容器證據寫「容器」,主機實跑後另加新列,不改舊列)。

**2026-12-12 20:47 操作員令「報告文件分類法導入 … 整合導入 vcgc」(VCGC-REQ389)**

- 交付件分類法冊 `VCGC_DeliveryClass_SSOT` 尾版:Downloads 裡冊上 packages 沒認領的檔,只看 VIA 家族檔名(VIA_ / VCGC_ / CGC_ / VDF_ / VRN_ / VAP_ / VQG_)· 近 14 天 · 200 MB 內;私人檔不讀不列。
- 依序分類:別系統 → 只列交對方 · 資料 / 快取 → 只列交 VDF(§5)· 引擎 zip → `VIA_Reports/vcgc/received/engines/<包名>/`(包內資料檔不收)· 單支 .py → `received/tools/` · 報告文件 → `received/docs/` · 證據 .json → `received/evidence/` · 其他只列。
- 收件區不是程式夾:清點引擎只讀檢視後,要成為 VCGC 工具再走 `CGC_MDL057_Intake` 出薄尾新版號;不直接把外來 .py 放進 `supportive modules` 或 `docs/handoff/ai`。

**2026-12-12 21:04 操作員令「從 vcgc 啟動所有工具啟動 vrn 收尾 · 02_VRN · 03_VRN 有一個快成功 快被搞混了 兩者成功互補取交集補剩餘」(VCGC-REQ390)**

- 同系統兩份副本先用 `VCGC_TwinReconcile plan --pair vrn` 只讀對照:交集 · 只在一邊 · 同名不同內容 · 各邊成功證據(鎖定帳雜湊 + 自報綠燈)· 家族尾版。底取成功分數高的一邊(打平取 03_VRN);補件 = 只在另一邊的檔;同名不同內容停下待裁(10-27 規則)。
- 補件與 VRN 收尾由 VRN 自己的管理器或操作員照清單 `01_VCGC/VIA_Reports/vcgc/twin/TWIN_vrn_latest.md` 做;VCGC 不寫 VRN 的夾,不新立第二個 VRN 管理器 / 啟動器。
- 外部稿(VRN 唯一啟動引擎 Part 1 藍圖)不照跑:從 VCGC 寫 03_VRN / 00_Shared、`2015–2035` 年份排除與批 472 裁示(YEAR_BY_ROSTER)衝突、券商別名寫死 `MQ`(裁定 MCQ)、`\s*TT` 比 schema 鬆、`VRN_SystemManager_v0100.py` 撞既有管理器名。可取的部分(單一啟動器 · Part 1 分流欄位)交 VRN 自己的管理器以新版號吸收。

**2026-12-13 00:47 操作員令「只增不減不衝突」:研報字典(券商 · 評等 · 目標價 · 電話 · email · 日期正則)併入中央冊(VCGC-REQ391)**

- 原文轉 JSON 存 `VCGC_ResearchLexicon_SSOT` 尾版(tuple 轉 list,其他一字不改);衍生的扁平 tuple 與預編譯物件可由原文重算,不另存。同一份 schema 再附來(位元組相同)不重收。
- 併法照 `VCGC_SsotUnion`:中央冊只補不蓋;同位置不同值 = CONFLICT 列出、中央照舊、待操作員裁定(例:Outperform 中央 STRONG_BUY · 清單 Buy)。正則另取前綴(`RX_LIB_*` · `TEMPORAL_LIB_*`)收,不蓋既有同名樣式。
- 本次 / 前次目標價分辨用中央冊 `synonyms.TARGET_PRICE_CURRENT` / `TARGET_PRICE_PREVIOUS`;評等代碼(1 強買 … 5 強賣 · 0 未評等)在 `rating_codes`。年份樣式不管哪一套,仍先照批 472 `YEAR_BY_ROSTER` 查股票名冊。
- 聯集冊拒絕名單:只略過被拒的那個名字;券商代碼或正名本身被拒才整條不收。

**2026-12-14 11:33 操作員令「加入 CLAUDE.md · AGENTS.md」:兩份外部稿 ——(甲)VCGC 唯一入口 · 工具組合 · 在地五夾獨立 · 向外呼叫斷開 · 註冊後再找一輪;(乙)Python 模組化 · 每動詞印結果 · 每支 .py 印摘要矩陣 · 加速器 / 網路注入 · PS 薄殼(VCGC-REQ392;不是律。照 12-08 段做法:只收不違反現行裁定的部分,名稱換成本倉真的那一個,對不上的列待裁定 29–31)**

- **外部稿名稱對照**(補 12-08 那張表;本倉沒有的不照名字另造):

  | 外部稿寫的 | 本倉真的那一個 | 狀態 |
  |---|---|---|
  | `VIA_VCGC_FunctionInventory_SSOT.json` | 工具註冊清單(token `tools`)+ `registry-sync --apply`;引擎版本冊 `VIA_EngineVersion_Register` | 已有 |
  | `panorama.manifest.json` · `sha256_16` | 全景監控頁 `VIA_Reports/panorama/dashboard_latest.html` + 鎖定帳 `sha256_lf` | 已有 |
  | `ssot_pinned_bundle.json` | 各系統自己釘的中央冊版本(VDF 漂移檢查現在比對中央冊 v0108 / RegexDict v0100,見 REQ388 交 VDF 項) | 各系統自己做;VCGC 只出共用冊 |
  | `vcgc_env_manifest.json` · `via_core` · `vdf_venv` · `vrn_venv` | Baseline 冊的境名 | 見待裁定 22 |
  | `vcgc_sdd_surgical_patch` · `.sdd_tmp` / `.sdd_bak` · `LKGC` | 12-08 表已對照(薄尾新版號 + 原子換檔 + 鎖定帳) | 已有 |
  | `VCGC_RegisterBackupActivate_v0100.py` | 本倉沒有;註冊 = `registry-sync --apply` + 編號,備份 = `VCGC_ZipIntegrate run --finish` 的備份步 | 不另做 |
  | `memsearch`(Agent-Mem) | agent-memory `memory_search` | 已有 |
  | OmniRoute `127.0.0.1:20128/v1` | 照 12-07:只探測 ONLINE,不進任何引擎或 VCGC 動詞的執行路徑 | 已有 |
  | Ponytail 七階 YAGNI 梯 | CLAUDE.md §1 ⑤ 極簡梯 | 已有 |
  | `vcgc/verb_reporter.py` · `CommandRunTracker` · `emit_verb_result` · `emit_summary_matrix` | 本倉沒有共用庫;各管理器寫收據 JSON,ZipIntegrate PS 印摘要 | 缺口,見待裁定 31 |
  | `vcgc/accel_runtime.py` · `accel_env()` · `vcgc.net_support` | 12-08 表(加速器橋 · 網路橋) | 已有 |
  | 八動詞 BOOT / LOCATE / SCAN / PATCH / VERIFY / AUDIT / SYNC / SHIP | 各 SystemManager 自報的 `verbs --json`(裁定 ⑬) | 不改名 |
  | 網路套件釘版(`curl_cffi==0.17.0` 等) | 12-03 擷取棧版本表(REQ335)為準 | 不另抄 |

- **收進來的**:
  1. **在地五夾**(新):`01_VCGC` 是唯一開發入口;`02_VDF` · `02_VRN` · `03_VRN` · `99-VRN測試專案` 各自獨立開發與實測。`99-VRN測試專案` = VRN 在地實測沙盒,只收樣本輸入與輸出,回寫唯讀收據交 `01_VCGC` 登記。`02_VRN` / `03_VRN` 主次照 REQ390 `VCGC_TwinReconcile`(唯讀比對;定界由操作員)。
  2. **零跨夾匯入**(§0 已有,補說法):子系統程式不 `import` VCGC 的 `CGC_*` / `VCGC_*`,`sys.path` 不指向兄弟夾;用到別系統的地方要有退路。
  3. **向外呼叫**:子系統執行期只准走授權的外連 —— 對外擷取引擎經 `[VIA:NET-BRIDGE]` + 該步子行程的同意閘;遙測、靜默 API、執行期 git 拉取不准。安裝要聯網只走 `via-install`(操作員的手)。MOPS 照 12-08 段。
  4. **做完註冊 → 再找一輪**(新):收工前先註冊(`registry-sync` · 鎖定帳 · `handoff checkpoint`),再從 VCGC 跑第二輪:token `delta` · Graphify 局部(STALE 先重建)· 重工守門 · 跨夾匯入 / MOPS 網路橋 · 鎖定帳只增;第二輪沒過不寫收尾,漏的當輪補註冊或列成待辦。
  5. **每動詞印結果 · 每支 .py 印摘要矩陣**(新;只用在新檔與新版號,舊檔不追改):每個動詞結束印一行(動詞 · 狀態 · 耗時 · 精簡結果);每支 `.py` 結束印摘要矩陣(工作數 · 過 / 敗 · 耗時 · 執行緒 · 加速器有沒有生效 · 網路棧 · 備份)。給機器讀的 JSON 一行走 stderr;MCP stdio 模式整段走 stderr。
  6. **PS 進度行**(12-08 範本的補充):進度行可帶加速器顯示代碼 `[PROGRESS:NN%|ACCxx] 說明`;PS 解析兩種寫法都收(有沒有 `|ACCxx`)。
- **不收**:
  - 子系統全面禁 GitHub / 外網 —— VDF 對外擷取就是它的業務;AI 的推送 / 開 PR 照 CLAUDE.md §4(待裁定 29)。
  - 嚴禁裸 `requests` / `httpx`(裁定 17:既有不禁)。
  - 每支既有 `.ps1` 補錨點與進度條(裁定 10 · 待裁定 24:只新檔)。
  - 先把剪貼簿存檔、再叫 AI 讀(繞過 token 卡與工具閘;12-08 段同理不收)。
  - MOPS 檔連一般加速器也不掛 —— 併入待裁定 26,裁定前照 26 的保守邊。
- **待操作員裁定(29 起列在這裡;198–241 行的 1–28 不動)**:
  29. 「向外呼叫全面斷開 · 禁 GitHub」只管子系統執行期,還是也管 AI 的開發動作(fetch PR · 推送 · 開 PR)?(裁定前:只管子系統執行期;AI 開發動作照 §4。)
  30. `99-VRN測試專案` 由誰管:VRN 自己的 SystemManager,還是 VCGC?(裁定前:當 VRN 的夾,VCGC 只讀它的收據。)
  31. 每動詞結果 / 摘要矩陣:做一支共用庫(各系統怎麼用而不違反「不 import VCGC」?),還是只定格式、各系統各自實作?(裁定前:只定格式;VCGC 新檔先照做,VDF / VRN 交它們自己的管理器。)
