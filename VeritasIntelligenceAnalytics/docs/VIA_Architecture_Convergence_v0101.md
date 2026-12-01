# VIA 全系統架構收斂總覽 v0101

VERITAS INTELLIGENCE ANALYTICS
理｜Veritas Central Governance — 架構收斂總覽(現況基準 + 外來藍圖對照)

- 基準點:`main @ 3f4b49f`(2026-11-30 容器取證;主機未實跑)
- 取證工具:`delta`(省 Token 卡)· 席位冊 `VIA_VCGC_SubsystemSeat_v0100.json` 的 tails · `handoff check` · `synchronizer` · `VIA_VisualSpecLock audit` · `via-envgov run`
- 用途:把「現在倉裡真的在跑的」和 2026-11-30 操作員貼來的外來藍圖(Baseline v1.0 · 七路 GATE · 九宮格 · 48h 備份)放在同一張表上;
  藍圖裡和 CLAUDE.md 衝突的,不照搬,列在第七節待裁。本檔是規劃稿,不是律。
- v0101(2026-12-01):操作員裁定「第二點刪除」—— 第七節 ②「非 VDF 模組單檔 ≤ 500 行,超過就拆」整條刪除,不立此規則;GATE-01 / GATE-02 跟著改。其餘照 v0100(v0100 一字不動)。

---

## 一、系統與席位(現況)

| 系統 | 入口(席位冊 tails) | 定位 | 邊界 |
|---|---|---|---|
| VCGC | `CGC_SystemManager_v0126.py` · 主控台 `CGC_MDL149_VeritasCentralGovernanceConsole_v0204.py` | 中央治理:省 Token 卡 · 交接閘 · 編號 · 註冊 · 安裝閘 · 環境治理 · 備份 · Graphify | 只發 VIA-VCGC-* 與程式檔的 VIA-* 號;不替 VDF / VRN 的正本發號;工具不是閘門 |
| VDF | `VDF_SystemManager_v0213.py` | 資料擷取與湖倉:台股全擷取 · 主動 ETF 持股史 · 指數量價 · 財報範圍冊 · Parquet 資料平面 | 自己發 VDF-<類>-#### 號;擷取範圍只改範圍冊;起始日 2018-01-01 |
| VRN | `VRN_SystemManager_v0290.py`(VRN-2 為主體;VRN-1 另倉只讀,經 `VRN2_PeerBridge` 借用) | 研報解析 · 版面還原 · 研報資料庫 | 自己發 VRN-E / VRN-B / VRN-P / VRN2-<類> 號;既有 `cv2` 照留(裁定 13) |
| VQG / VAP | 各自尾版 | 量化 / 視覺化 | 席位外的工具不當獨立系統管 |
| 共用工具席 | NLP `SUP_MDL866_…_v0112` · LAYOUT `SUP_MDL743_GenericLayoutHub_v0110` | 鎖冊上的共用工具 | 換版只經 `via-vcgc tools activate` |

VPNS(藍圖的「輔｜Praesidium Nexus」):席位冊沒有它 → 登席位前不當獨立系統(CLAUDE.md 第 1 節補充條文)。

---

## 二、端到端運作閉環(現況指令)

```
[開工]   token 卡 → via-health(環境 ①–⑥,零安裝)→ python <省Token> delta
         VCGC_StartupEngine v0202:先降壓 → 三道獨立子行程(快讀/備份+環境快檢 · 加速器/MCP/Graphify/全景 · 遠端控制狀態)
[產資料] via-vdf → VDF_SystemManager v0213 hostrun(擷取 → 檢查點 → 落庫 → 契約檢查)
         ENG078 v0117:暫時性錯誤重試 · 計時心跳 · 檢查點防佔住(WinError 32)
[研報]   via-vrn → VRN_SystemManager v0290(研報解析;道數 = VRN_ParamControl_SSOT 尾版 run_params)
[同步]   各系統自己的 synchronizer → 自己的 SYNC_latest.json + UI Hub 頁;同儕只讀對方收據
[收工]   handoff check → handoff test <有相依變更的 case> → handoff checkpoint → via-vcgc handoff daily
         VIA_DailyBackup full --sys VCGC,VDF(三閘 → 備份 → 5 份輪替)· 每日教訓帳帳尾加列
[推送]   ReworkGuard check --fetch-prs(pre-commit + CI)→ 推工作分支 → PR → 政策乙合併
```

---

## 三、VCGC 門禁(現況)與藍圖「七路 GATE」對照

現況不是一支「七路總檢」腳本,而是分散在既有工具、各自 Fail-Closed 的閘。對照如下:

| 藍圖閘 | 藍圖內容 | 現況對應 | 狀態 |
|---|---|---|---|
| GATE-01 | 全倉 0 個 `cv2` | 違禁名單只對 VCGC / VDF 新增依賴生效(裁定 13)。藍圖原文另有「非 VDF 模組 ≤ 500 行」:操作員 2026-12-01 刪除,不立 | 衝突(見第七節 ①) |
| GATE-02 | VDF 大引擎免拆檔豁免冊 | 拆檔條已刪(操作員 2026-12-01),所以也沒有豁免冊;薄尾律(新版號檔 · 前版一字不動)照舊 | 不需要 |
| GATE-03 | VRN 九宮格 CMD-01~09 參數冊 | VRN 自己的 `VRN_ParamControl_SSOT` 尾版(run_params · input_groups);**沒有九宮格** | 藍圖構想(VRN 自己裁量) |
| GATE-04 | Layout 只增不減(12 基準欄位) | 「只增不減」由鎖定帳 + 冊新版號 + ReworkGuard「新冊版少了 base 的列 = 紅」執行;版面由 LAYOUT 席 `SUP_MDL743` | 已有(機制不同) |
| GATE-05 | VDF→VRN 唯讀橋接器 | 各系統 synchronizer 收據互讀 · `VRN2_PeerBridge` · 邊界閘擋跨系統寫冊 | 已有(機制不同) |
| GATE-06 | 48h 增量備份 + SHA-256 | `VIA_DailyBackup` v0105:backup / check(SHA-256)/ restore / full(三閘)· 5 份輪替 · 本機隔離區 | 已有(不分 48h) |
| GATE-07 | `.gitignore` / `.graphifyignore` 禁區 | `.graphifyignore` 已擋 `.sdd_bak/` `via_database/` `*.parquet` `*.duckdb` `graphify-out/` | 已有 |

現況另有、藍圖沒有的閘:

- **省 Token 卡**(`token`):鎖冊啟用 + 實測不過 → VCGC 停。
- **重工守門** `VIA_ReworkGuard` v0107:13 類根因(已鎖被改 · 版號插尾版下 · 開著的 PR 同號 · 明文金鑰 · 工作樹不乾淨 …);pre-commit + CI `rework-guard` job(跑 base 上的尾版)。
- **改動連動** `VIA_ChangeSync` v0101(R13):需求 · 盤點站 · 交接案 · 元件冊 · 編號 · 鎖定帳缺一項 = 黃。
- **編號稽核** `CGC_MDL237 audit`:遺失 0 · 改身分 0 · 重號 0。
- **交接閘** `CGC_MDL140 handoff check`:EVIDENCE_INVALID / CHANGED_CODE_WITHOUT_TEST = 紅;`closeout_lamp` 才是驗收。
- **安裝閘** `CGC_MDL056` v0108 + **環境治理** `CGC_MDL135`(八路衝突 · 三鏡像 · 家族境分流 · uv 模擬)。
- **視覺鎖定稽核** `VIA_VisualSpecLock` v0101 `audit`(頁面顏色 / 字體不得在鎖外)。
- **CI**:`version-tails` · `codex-status` · VDF / VRN Windows 契約 · Windows Chromium UAT。

---

## 四、跨系統唯讀橋接(現況)

- 每個系統只寫自己的冊與夾;讀別人的只讀(CLAUDE.md 補強二)。
- 同步:VCGC / VDF / VRN 各有 `synchronizer`,寫自己的 `SYNC_latest.json`;`[同儕]` 段只讀對方收據,對方沒跑 = 灰,不代跑。
- 獨立性演練:拿掉 `CGC_*.py` 的副本上,VDF / VRN 入口與現役引擎要載得起來(補強三)。
- 2026-11-29 實錄:VCGC 的 `VIA_DailyBackup full` 在容器刷三冊時寫出 `VIA_VRN_LogicArchitecture_SSOT` 新版 → 違反「只寫自己的冊」,已在 `dcefce9` 移除(教訓 LL-20261129-21)。

---

## 五、備份(現況)

| 動詞 | 做什麼 | 落點 |
|---|---|---|
| `backup` | 9 個系統 zip(含 VCGC 的 Graphify 圖)+ MANIFEST + SHA256SUMS | `VIA_Reports/backup/<UTC>/`(不進倉) |
| `check` | 讀最新 MANIFEST,逐檔 sha 對倉 · 驗 zip | — |
| `restore` | 乾跑列計畫;`--apply` 先把要蓋掉的檔另存 `_pre_restore/` | — |
| `full` | 三閘並行(G1 Graphify + 三冊 · G2 環境 doctor · G3 工具安裝來源)→ 缺件經安裝閘補裝 → Fail-Closed → 備份 → 5 份輪替 | 本機隔離區(Windows `%LOCALAPPDATA%\VIA\_via_backups`;在倉內或 OneDrive 下 = 拒絕) |

第五章六題定案已寫在 `VIA_DailyBackup` v0104 docstring:Q1 A · Q2 Mode C · Q3 本機隔離區 · Q4 5 份輪替 · Q5 Fail-Closed · Q6 純本地歸檔。
藍圖的 `.sdd_bak/incremental_48h` 與「近 48h」範圍:現況備的是整份範圍(不分時間窗);要改成 48h 增量需登需求、出 `VIA_DailyBackup` 新版號,不另寫一支。

---

## 六、不變量(來自 CLAUDE.md,不是藍圖)

- 台股代碼:四碼、首位非 0;主動式 ETF `00\d{3}A`;Bloomberg 只加 `TT`。
- 跨來源比對:金額統一百萬元(每股值不換);標籤全形轉半形、去空白再查表。
- 資料邊界:能離開本機的只有程式碼結構與 schema;Graphify 只跑本機 AST;OmniRoute 只在 AI 工具層(裁定 11)。
- 環境:AI 出計畫,操作員一行安裝;AI 不建 / 不毀環境(裁定 8)。
- 藍圖的 AS 乾淨資金流動性比率公式:倉內程式碼沒有實作(`git grep` 0 檔);要做就是 VDF 的新需求,由 VDF 自己登。

---

## 七、藍圖中與 CLAUDE.md 衝突、不照搬的項目(待操作員裁定)

| # | 藍圖寫法 | CLAUDE.md / 裁定 | 現在怎麼做 |
|---|---|---|---|
| ① | 全倉 0 個 `cv2` | 裁定 13:違禁名單只對 VCGC / VDF 新增依賴;VRN 既有 `cv2` 照留 | 照裁定 13 |
| ③ | 每次工作經 OmniRoute 分流 | 裁定 11:OmniRoute 只在 AI 工具層,不進任何引擎或 VCGC 動詞 | 照裁定 11 |
| ④ | Ponytail 壓縮上下文 | 倉內沒有 Ponytail(備份卡:未安裝 · 未整合) | 灰;要用先經安裝閘裝進隔離環境 |
| ⑤ | 根目錄新建 `shared/` `vrn/` `vdf_engine/` `Start/Stop-ViaSession.ps1` `via_master_acceptance_check.py` | 「重複功能先併再簡化」· 交給操作員的 PS 只有一支 · 各系統入口就是 SystemManager | 不另立平行結構;缺的功能掛成既有管理器的動詞 |
| ⑥ | 覆寫 CLAUDE.md 為新憲章 | CLAUDE.md 是操作員的正本,新規則先登需求冊 | 不覆寫 |
| ⑦ | PowerShell Profile 寫死本機路徑 | 新檔不含本機路徑;改既有 `.ps1` 不在授權內 | 不寫 |
| ⑧ | 資料源含 MOPS | 本倉擷取不用 MOPS | 照現況 |
| ⑨ | VPNS 當第五個獨立系統 | 席位冊沒有 VPNS | 登席位前不當獨立系統 |

② 已刪除(操作員 2026-12-01「第二點刪除」):不立「單檔 ≤ 500 行、超過就拆」;編號 ① ③–⑨ 不重排,方便對照 v0100。

---

## 八、目前燈號(2026-11-30 容器)

- `delta`:GREEN · 新增 0 · 已解 0 · 應掃 1990 / 已掃 1990 / 略過 0。
- 交接閘(VCGC):紅 3 —— `vdf_fetch_integration`(yfinance 在 `via_vdf_312`,容器沒有該境)· `via_unified` / `C-viaunified-v0100`(容器沒有 pwsh)。
- synchronizer:VCGC 同步黃 / 內容紅 · VDF 同步綠 / 內容黃 · VRN-2 灰(自己的 synchronizer 還沒跑)。
- 視覺鎖定:13 頁中 12 頁有鎖外色(Hub 頁 9 色 · 引擎矩陣頁整套配色在鎖外);修法 = 各系統頁面產生器出新版號、只用鎖定 token。
- 環境:容器 uv 模擬 10 個家族境 GREEN;`CGC_MDL056` v0108 修好 base / 家族分流。
- 待查:telemetry `C-vcgc-telemetry-accelrunner-v0101` ⑧ 在負載下 HELD_RESOURCE 不重試(重跑一次過,未當成修好)。

## 九、主機下一步

1. `git fetch origin; git merge --no-edit origin/main`
2. `via-health` → `via-envgov run` → 貼回
3. 核對後:`via-envgov apply --approve` → `via-install --plan-check` → `via-install --from-plan --yes` → `via-health`
4. `VIA_DailyBackup full --sys VCGC,VDF`(本機隔離區 · 5 份輪替)
5. VDF `hostrun` · `telemetry`;VRN 自己的 `synchronizer`
