# VIA 給 AI 的工作規則(2026-12-09 重訂 · VCGC-REQ374)

**這份怎麼讀**

- 操作員 2026-12-09 令「重新定一個 CLAUDE.md」:把 11-13 ~ 12-07 逐日累加的條文依主題重排成這一份。規則沒有增減,只合併重複、換成現行版號。
- 舊文逐字存檔:`VeritasIntelligenceAnalytics/docs/handoff/ai/CLAUDE_md_Archive_20261209.md`。條文的原話、日期、實錄、12-03 套件版本表都在那裡;本檔寫不清楚時查它,兩邊對不上就回報。
- 效力:有律號的是律(L65 · L117 · L120 ~ L129 等,正本在政策冊)。其餘是「待登需求」,不是律;跟政策冊或律衝突時以政策冊為準並回報。
- 版號不寫死:工具現役版一律讀鎖冊 `VIA_ToolVersion_Lock_v0100.json`,檔一律取尾版。本檔出現的版號只是「從這版起有」。
- 兩邊的話對不上時 AI 不自己選邊,照 §13 裁定表;沒裁的照較保守的一邊做並回報。

---

## 1. 系統與邊界

- VCGC · VDF · VRN · VQG · VAP 各是獨立系統,各有自己的入口與 SystemManager,各自註冊(VIA-VCGC-* · VIA-VDF-* · VIA-VRN-* · VIA-VQG-* · VIA-VAP-*;尾版帶編號 · 版本 · 註冊時間)。
  - VCGC:`CGC_MDL149` 主控台 · `CGC_SystemManager` 尾版。VDF:`VDF_SystemManager` 尾版。VRN:`VRN_SystemManager` 尾版 / `ActivateVRN-2.py`。
  - VRN = VRN-2 為主體,VRN-1(另一團隊的倉,不在本倉、只讀)為輔,經 `VRN2_PeerBridge` 借用。系統名稱寫 VRN;只有談來源、借用、倉位時才分開寫 VRN-1 / VRN-2。
  - VPNS 還沒有席位,登席位前不當獨立系統管。
- 互不干涉:每個系統只寫自己的冊與夾;別人的只讀;只看對方自報的燈與收據,只攤開不代修。
- SSOT 只有一套,權限不同。跨系統共享的只有 SSOT 冊與標準正則(台股四碼首位非 0 · Bloomberg 四碼 + 一個空格 + `TT` 等);其餘程式、資料、參數各系統自有。
- 發號:VCGC 中央編號替程式檔發 VIA-* 號;VRN 自己的號(VRN-E / VRN-B / VRN-P / VRN2-<類>)與 VDF 帳本的 VDF-<類>-#### 由各自的管理器自發自定案。邊界閘擋下就照擋。
- VCGC 的指令是工具,不是 VDF / VRN 的閘門。VDF / VRN 的業務動作(擷取 · 分析 · 報告 · 發自己的號)走它們自己的 SystemManager;會寫到別的系統的 VCGC 動作不做,改交該系統。
- 系統獨立怎麼驗:在拿掉 `supportive modules/registry/CGC_*.py` 的副本上,VDF、VRN 的入口與現役引擎要載得起來;用到別的系統模組的地方要有退路。出新版前演練一次。
- 引用以功能檔名為準(家族名 + `_vNNNN`);改名就是新家族,要登需求。
- 一個主工作倉:本機多份副本只認一份。工作倉在 OneDrive 而 token 紅在 I/O error = 環境紅,停下回報,不繞過。

## 2. 每一輪的固定順序

**開工**(只驗環境與工具,不做業務)

```bash
R="VeritasIntelligenceAnalytics/supportive modules/registry"
V=$(ls "$R"/CGC_MDL149_VeritasCentralGovernanceConsole_v*.py | tail -1)
E=$(python3 -c "import json;print(json.load(open('$R/VIA_ToolVersion_Lock_v0100.json',encoding='utf-8'))['token']['path'])")
S=$(ls "$R"/VCGC_StartupEngine_v*.py | sort | tail -1)
VIA_FROM_VCGC=YES python3 "$V" token > /tmp/token_card.txt 2>&1; cat /tmp/token_card.txt   # 不接 | head
python3 "$E" tools; python3 "$E" delta          # 註冊清單;只看跟上一輪的差異
python3 "$S" onestop --check-only               # 省 Token 工具 + Graphify · OmniRoute · Ponytail · agent-mem + 套件
VIA_FROM_VCGC=YES python3 "$V" handoff check
VIA_FROM_VCGC=YES python3 "$V" functions
VIA_FROM_VCGC=YES python3 "$V" test --quick
```

- token 這一步紅,VCGC 就停:不讀政策、不開子系統。
- 讀 `docs/handoff/HANDOFF_latest.json` 的摘要 / pending / 相依變更,與 `docs/handoff/daily/VIA_DailyChecklist_latest.md`;不從對話記憶推定已完成。
- 第一則回覆先列前一日教訓的條目(只列與本次系統有關的前 2 條,不貼全文);前一日有重工就逐項寫「原因 · 防呆對策」。
- 環境稽核:只有 RED 擋;YELLOW 照做,回覆第一行點名缺什麼。
- 讀鎖定帳與交接冊的已鎖成功數;收工再讀一次,變少 = 紅並點名。

**動手前**

- 範圍只有操作員當則訊息與它點名的清單;途中看到範圍外的問題只記下回報。
- 先定 輸入 / 輸出 / 完成條件(可用 `/via-grill`);新增走 需求冊 → 工作流冊 → 薄尾新版 → 該系統 manager 實測 → 註冊 / 編號 / SDD → `handoff checkpoint`。
- `git fetch origin main`,比對 本分支 ∪ origin/main ∪ 開著的 PR 的版號與編號;同名不同內容以 main 為準,分支內容改發新版號。
- 改薄尾家族前 `python3 "$E" chain <家族名>`;動到 SSOT / 正則 / 同義字 / 編號 / 命名 / 註冊,前後各跑一次 `ssot panorama`。
- 出新版號、發號、推送、開 PR 之前跑重工守門:
  `python3 "$(ls VeritasIntelligenceAnalytics/docs/handoff/ai/VIA_ReworkGuard_v*.py | sort | tail -1)" check --fetch-prs`。紅不推;黃照它印的解法修,不修就在收據寫理由。

**完成一項收一項**:註冊編號 → 鎖定帳(檔 · 版本 · UTC · 內容雜湊)→ 每日備份 → 提交推送 → 回報,不累積到批尾。

**收工**:`handoff checkpoint` → `via-vcgc handoff daily`;當天新問題照「問題 → 根因 → 處理 → 下次怎麼檢查」加到 `VIA_DailyLessons_Ledger_v0100.jsonl` 帳尾(只增),再重生清單。收工自查見 §12。

## 3. 省 Token(全程開著)

- 約 >200 行的檔、任何資料夾、任何日誌,一律走卡:

  ```bash
  python3 "$E" read <檔或夾>            # 骨架卡;.json 兩層(--depth N)、.jsonl 欄位次數與首末列
  python3 "$E" slice <檔> <名|Class.method|JSON 路徑>
  python3 "$E" digest <日誌>            # 只留判決行;紅日誌回 rc 1
  python3 "$E" pack <夾>               # 整夾索引
  python3 "$E" verbs                   # 全部動詞(chain · delta · fix · hydra · cache · --if-etag …)
  ```

- 原檔比卡片小(約 40 行內)直接看;不把原文貼回對話。沒走卡就整檔讀 = 黃,收據寫理由。每批回報列出用了哪些省 Token 工具。
- 摘要三數:任何全景、摘要、貼回包都帶「應掃 / 已掃 / 略過清單」,對不上 = 紅。只能壓形式,不能縮範圍。
- 已鎖且位元沒變的不重驗;`reusable_successes` 直接沿用。只重跑相依有變的案(`handoff test <case>`)。
- 治理七類(ACCEL / NET / VERB / HARDIMP / PINVER / SYSEXE / TALIB)與 AST 類(SYNTAX / DUPDEF / UNREACH / BAREEXC / SWALLOW / MUTDEF / COMPILE / TAILAPI;PS:PSDUPFN / PSDOCSTR)只報位置,不自動改。
- 不為了看說明下 `--help`(`CGC_MDL064_SelftestGrid` 不吃 `--help`,會整張跑起來並重寫已追蹤的檔);沒看過的工具先 `read` 骨架。單站用 `--only <站名子字串>`。
- 有 pytest 的地方用 `pytest --tb=line -q --no-header --disable-warnings`;`--selftest` 的輸出用 `digest`。
- 工具換版只經 `via-vcgc tools activate <家> <檔> --apply`,不自己取尾版當現役。`CGC_MDL158` 每一版都在檔內明寫動詞表 `VERBS`。
- 註冊清單由三本冊合成(鎖冊 × 引擎版本冊 × AI 功能卡 `tool_registry`);工具換版或新增一家,三本一起更新。
- VCGC MCP 的 `vcgc_read_card` 只回骨架卡;只收 VIA 根之下的 `.py .ps1 .psm1 .json .jsonl .md`;資料夾與資料檔一律拒絕。
- 大範圍盤點一次一個家族(最多 5 個檔),結論當輪寫進交接冊或教訓帳,下一批先讀這兩本。

## 4. 選動作的順序

1. VCGC 現成的動作:token 卡 · `tools` / `verbs` · 主控台與管理器的動詞 · `via-*` 短令(`via-help`)· `onestop` / `actions`。
2. 該系統自己 SystemManager 的動詞(`verbs --json`;沒有這個動詞的系統 = 灰,VCGC 不代補,不另設 AI 路由冊)。
3. 都沒有才自己寫:回覆先寫一行「缺口:要做什麼 · 最接近的動作 · 差在哪」,收據記黃。

- 極簡梯(真的要自己寫時):刪掉不寫 → 標準函式庫 → 該境已裝的套件 → 一行表達 → 最小實作 + 自測。不加沒被要求的重構。
- 能用清單上的工具卻自己另寫(讀表 · 記憶體控管 · 出網 · PDF / OCR · 摘要 · 日誌摘要)= 黃,寫理由。
- 同一功能已有就掛動詞,不另做;差異補進本體家族的新版號。

## 5. 寫程式

- **全部邏輯寫 `.py`**(L117):新檔,或既有管理器的動詞。PS / 短令只做三件事:落檔、叫一個 python 動詞、開它產的頁。
- **加速器橋**:每支新檔或新版號 `.py` 第 3 行 `# [VIA:ACCEL-BRIDGE:v0111]`,下接橋區塊(放在 `from __future__` 之後)。語法樹裡要真的匯入 `VIA_SuperAccel_Module`,執行時 `VIA_ACCEL is not None`,自測要有這一檢;只有標記 = 假加速 = 黃。有對外擷取的引擎另掛 `[VIA:NET-BRIDGE]`;沒有對外擷取的不加。
  - 鎖定的是工具不是套件(加速器 `VeritasCeleritas` · 網路 `VeritasAegisNexus`,版號讀鎖冊);不另立 `vcgc.*` 套件。
  - 例外:交接冊 `frozen_sources` 的凍結原件不注橋。
  - 覆蓋率以「語法樹匯入 + 執行時載到 + 鎖冊工具檔在」計,各系統引擎矩陣的 accel / net 兩欄為準。
- **交付前三檢**:`ast.parse` + `compile` 過 · 自測連過三次 · 加速器載入檢查過。
- **薄尾**:改程式出新版號檔,前版一字不動;已發布(origin/main 有)的檔不原地改。四步:`read` 找節點 → `slice` 取一個定義 → 在 TEMP 改好放回 → 該檔 `--selftest` + `handoff test <case>`。改完 TAILAPI 類必須 0。
- 批次修補用 `python3 "$E" fix`(先乾跑,再 `--apply`)或 `hydra`;收容夾、凍結來源、範圍外的系統不動。
- **參數在 JSON、做法在 `.py`**:門檻、字表、欄位對照、來源順序、輸出名稱寫在該系統的規則冊,`.py` 執行時讀尾版;規則冊不在 = fail closed。冊內 `methods` 逐條寫「做法 · 證據」。實跑成功的方法只增寫進 JSONL 成功帳。
- **資料輸出用 parquet**;其他格式另由轉換步驟處理。JSON 只留收據。各系統的 DuckDB 只對 parquet 建 view(`_latest` = 最新一輪);寫入失敗照實回報。
- 掃描用語法樹判「有沒有 import / 出網 / 橋」,不用字串搜尋。
- 新寫的程式不用 `.iterrows()` / 逐列 `.apply()`;新檔新函式不用 `eval` / `exec`(既有 `exec(compile(<已驗過的 AST>))` 照留)。
- stdio 型 MCP 伺服器的 stdout 只給協定用;診斷走 stderr。
- 共用冊寫入:作業系統檔案鎖 + 唯一暫存檔名 + 原子換檔;不刪別人的鎖。算雜湊前統一成 LF,自測放一份 CRLF 檔。Windows 寫出的冊先對 HEAD 換行。
- 跨來源比對前讀單位欄,金額統一百萬元(每股值不換);標籤全形轉半形、去空白再查表。
- 自測一律在暫存夾造資料,不吃本機狀態。對外擷取的引擎每晚至少一次開閘的限量真擷取;自測綠不算擷取過。
- `--help` 不得有副作用;新檔不含本機路徑;閘收到錯形路徑當場拒絕、零寫入。
- 長跑每 30 秒內至少一行心跳;並行有監工(過熱減道並暫停最新子行程,冷卻恢復,至少留一支在跑)。
- 四層命名:`MDL` → `ENG` → `CLS` → `FNC-LIB`(照 FunctionInventory 與引擎矩陣)。
- 不碰 TA-Lib(L50);不改既有 `.ps1`(L70;例外見 §13 裁定 10)。

## 6. 登記與編號

- 每輪改動讓該跟著改的冊一起跟上:`python3 "$(ls VeritasIntelligenceAnalytics/docs/handoff/ai/VIA_ChangeSync_v*.py | sort | tail -1)" check`;能自動的交 `… apply`(registry-sync → 編號 → 改動紀錄);要寫內容的(需求 · 交接案 · 盤點站 · 新動詞說明)照點名補。規則在 `VIA_ChangeLinkage_SSOT` 尾版。`… link <家族名>` 看連動對象。
- 註冊同步與編號前工作樹全乾淨;先提交再編號。寫入後 `VIA_FROM_VCGC=YES python3 "$V" run CGC_MDL237_NumberingSystem audit` 必須 遺失 0 · 改身分 0 · 重號 0,XCODE / DUPREG 0。
- 取號前掃 本機 ∪ origin/main ∪ 開著的 PR;開著的 PR 已用的版號與號先避開。
- 新需求登中央需求冊 / 工作流冊;待辦只能帶理由轉態,不能消失;不同來源不得因值相同合併編號。冊只增,舊列不改不刪。
- 新增 / 換版任何 VCGC 指令或模組後跑 `test`;新指令沒登盤點冊(`VIA_VCGC_FunctionInventory_SSOT` 尾版)= 黃;`VIA_VCGC_FunctionLedger_v0100.jsonl` 一起提交。
- 工具新版登 `role=candidate` 可照 REQ187 / REQ188 前例取 VIA-TOOL 號(在 本機 ∪ origin/main ∪ 開著的 PR 最大號之上);只限工具候選列。
- 新增或改 SystemManager 動詞,先對 `docs/VIA_SystemArchitecture_SDD_v0100.md` §3 的標準契約(規劃稿,核准前只做唯讀基線與對位)。
- 凍結來源不改;仍被薄尾引用的舊模組不搬走。刪除照 §13 裁定 2 三條件,單獨一個 PR。
- 倉內不放沒納管的測試腳本或備份殘檔;暫存放 TEMP(`.sdd_bak` · `.sdd_tmp` · `graphify-out` 已在 `.gitignore`)。

## 7. 驗收與回報

- 只認生效率、主機實測、`closeout_lamp` 與 SDD;標記、單元測試、對話裡的「完成了」不算。`handoff` 綠只代表交接資料完整;BLOCKED / REVIEW / 缺證據不寫成成功。
- 驗收 = 入口主機實跑綠 + 輸出對表頭冊驗過 +(VDF)選定範圍內無待補 / 未量 + 操作員用滑鼠走完該系統 U/I。
- 容器跑出來的一律標「容器」;連不到桌機只能交一行指令並標「未在主機實跑」,不寫收尾成功。
- SKIP 不是綠:缺依賴而跳過 = 黃;設計上不在本倉 = 灰。輸入名單有一個沒結果,總燈不得綠,逐項點名。
- 收尾報告用稽核寫法:發現幾項、關了幾項、沒關的逐項點名並寫缺什麼證據;寫「範圍外改動檔數」。收據帶命令、rc、SHA、用了哪個 VCGC 動作。
- 同一系統跨日還沒綠:先交「哪條驗收條件沒過 · 缺什麼證據 · 誰能補」。
- 回報耗時分開寫「空庫從頭抓」與「平常增量」,點名最慢的那一支。
- 修復迴圈:全景基線 → 靜態檢 → 修 → 重跑;紅燈數多於基線就回滾那一批。棘輪帳 = `VIA_SuccessLock_Ledger_v0100.jsonl` 與交接冊已鎖成功數。
- PR:沒有 P1、CI 全綠就合併;之後的 P2 另開新 PR(裁定 15)。

## 8. 環境與安裝

- AI 不直接 pip、不自己重建或刪除環境。AI 出清單、稽核與計畫;操作員在主機一行跑:
  `via-health` → `via-install --plan-check` → `via-install --from-plan --yes`;重建是操作員的 `via-envgov apply --approve`(保留舊境與 LKGC)。
- 順序固定,前一步不過後一步不做:① 全面檢視(八路衝突 · pip check · 多層 site 互撞 · 工具冊缺件 · 加速器 · 境名與實際 Python 版本一致)→ ② 有風險就移開並重建,回 ① → ③ 沒裝的列入新增 → ④ 特殊環境與分類單獨裝,不進 base / `via_core` → ⑤ 清華 · 阿里 · 官方三鏡像零安裝解析 → ⑥ 全部釘版的計畫 → ⑦ 執行,不邊裝邊測。全文:`docs/VIA_Environment_EightHub_Policy_v0101.md`。
- 從乾淨基線(LKGC)增量;每次安裝成功當輪寫 鎖定帳一列 + LKGC 快照 + 每日備份,缺一 = 沒完成。失敗留教訓,退回上一個 LKGC。
- 多版本共存允許(不同境各用各的 numpy / pyarrow);同一境多版遮蔽或 ABI 錯配才是風險。
- 違禁名單(`opencv-*` · `finmind`)只對 VCGC / VDF 新增依賴生效;VRN 既有 `cv2` 照留。
- 新對外擷取依賴優先 `curl_cffi` · `aiohttp` · `niquests` · `tenacity`,請求仍經網路橋;既有 `requests` / `httpx` 不禁。大版升級(polars 2 · duckdb 2)先在隔離境過自測與輸出驗證;`playwright` 只進隔離境。
- 同意閘只在執行那一步的行程裡設,不寫進任何檔。
- 每天開機更新(`via_boot_update.ps1` / `.sh`)會自己開閘補套件,由操作員的手啟動,AI 不代跑。

## 9. 資料邊界與協作工具

- 能離開本機的只有程式碼結構與 schema。市場資料、研報、庫內容不送任何外部模型或代理。
- 一個指令看四樣並展開動作(VCGC-REQ373;`VCGC_StartupEngine` v0205 起,參數在 `VIA_VCGC_OneStop_Rules` 尾版):
  - `python3 "$S" onestop` = 省 Token 工具 → 四樣清點 → 套件清單 → 安裝計畫(只寫不裝)→ 過期的圖重建 + `core build` → 列出全部動作。`--check-only` 只查。
  - `python3 "$S" actions` 列全部動作;`python3 "$S" inventory` 只清點四樣。
  - `python3 "$S" core build | tables | ask <字>`:備份紀錄 · 鎖定帳 · 教訓 · 冊尾版 · 正則 · 同義字 · 指令站 · 工具版本 → parquet + DuckDB view。DuckDB 只是索引,正本仍是各冊。
- **Graphify**:只跑本機 AST。動到的系統圖 STALE 就先重建(`via-graph build --sys <系統>`)。查依賴只讀局部:一個節點 + 最多 15 個鄰居;不讀整份 `graph.json` / `GRAPH_REPORT.md`,不拿過期圖下結論。
- **OmniRoute**:只在 AI 工具層;啟動引擎只探測 ONLINE 並記收據,不進任何引擎或 VCGC 動詞的執行路徑。Claudeflare 不接。
- **agent-mem**:接手先 `memory_search`;MCP 連不上就唯讀查外掛的 `memory.db`。只存治理狀態與程式結構。
- **Ponytail**:主機 Claude Code 外掛;沒有它時手動照 §4 極簡梯。
- 四樣的 OFFLINE · ABSENT · STALE · MCP 連不上都照實寫成黃或灰。Serena · Claude-Mem · Mem0 · Beads · memsearch 採用前不接。
- 外部稿(網頁對話、黃金配置)只收不違反現行裁定的部分;稿裡本倉沒有的工具名換成本倉真的有的那一個;對不上的列待裁定。歷次不收的清單在存檔。

## 10. 主機、PS 與 U/I

- 要操作員打的指令一律一行,走各系統入口尾版的動詞;同一件事不給兩種打法。交出前先在容器用「Windows 路徑 + 家目錄當工作目錄 + 落後分支」模擬一次;指令開頭自己定位倉根。
- 交給操作員的 PS 只有一支,只負責進環境與呼叫 Python 啟動器;出新版時同一則回覆點名作廢的舊版。不新增 PS 啟動器、不改 `$PROFILE`。
- 啟動順序:先降壓(執行緒上限環境變數 · 本行程降優先權 · Windows 防休眠且結束還原)→ 依機器能力 3~6 支互不相干的流程 → 監工。啟動器:`VCGC_StartupEngine`(三道:快讀備份 + 環境快檢 / 加速器 · 省 Token · Graphify / 遠端控制狀態)· `VDF_MDL022_SafeParallelLaunch` · `VRN_MDL260_SafeParallelLaunch` 尾版。清程序只清自己記過 PID 的;遠端控制只檢查並寫 `remote_control_status.json`,不代按同意。
- 各系統的 Python 啟動器就是該系統的入口;子行程帶自己的入口標記。VDF 每支擷取引擎都能單獨啟動、單獨實測。
- 各系統的 `monitor` 動詞只彙總既有引擎;沒有對應引擎的格子亮灰。
- HTML U/I 已視覺鎖定:顏色、字體、版面只取 `VIA_UI_FormatLock` / `VIA_UI_Template_SSOT` / 各系統 VisualSpec 的鎖定尾版;只同步內容與修壞掉的。對比不足照實列出,不改顏色(裁定 6)。

## 11. VDF 擷取範圍

- 全部台股全選全擷取;主動式台股 ETF 名冊全選 + 每日持股;加權、櫃買指數每日量價。
- 財報只抓 `3017`、`3324`、`NVDA` 加上 VRN 研報出現過的個股(三大報表完整版);國際個股可增減(`NVDA` 為範例)。
- 族群起始時間可改,改一族整族一起改。只改範圍冊,不改擷取引擎邏輯;輸入參數依類別集中在參數冊。
- 監控快照、執行紀錄、名單表不當資料入湖;擷取後跑 VDF `datamatrix`,多餘列 > 0 = 黃並點名。

## 12. 備份與收工自查

**備份 / 快照**:不得未經確認覆蓋既有檔或掃 `via_database` 實體大檔。操作員沒給參數時,先問這 6 題(一次問完,等快捷口令再執行):

| 題 | 問什麼 | 選項(預設在前) |
|---|---|---|
| Q1 範圍 | 納管範圍 | A 僅引擎倉(程式碼 + 三本尾版冊)· B 加隔離區 `sapphire-prism-baker-amber` 差異 · C 含 `VIA_Database_Topology_Index.md`(排除實體大檔) |
| Q2 Graphify | 圖譜備份層級 | Mode A 只複製 `graph.json` 與 `GRAPH_REPORT.md` · Mode B 先 `graphify update .` 與 `--wiki` 再打包 · Mode C(最推薦)先 `Sync-ViaWikiAndBooks.ps1` 刷齊再打包 |
| Q3 位置 | 放哪 | 本機非 OneDrive 的 `_via_backups/` · 倉內 `.sdd_bak/` |
| Q4 輪替 | 舊快照 | 保留 5 份 · 只留 1 份 |
| Q5 門禁 | 備份前健康檢查 | Fail-Closed(`Invoke-VcgcMasterGate.ps1` + AST 簽章,紅燈中止)· 強制快照 |
| Q6 Git | 完成後 | 純本地歸檔 · 另建一筆本地 `chore(backup)` 提交 |

- 備份檔先寫 `.sdd_tmp` 驗非空再移入;同一目標最多 5 份。`graphify-out/` 與 `.sdd_bak` 不得註冊成新的 SSOT 冊。
- 每日備份用 `VIA_DailyBackup` 尾版;環境指紋沒變就沿用上一輪結果。

**收工自查 / 蟲攻擊盤點**:證據優先、紅燈阻斷;每項結論綁 Commit SHA · 檔案路徑 · AST 節點或 Exit Code。四組:

1. 今日成果與對齊:實際改的檔、SHA、解決的問題;三本尾版冊與衍生產物逐一標 `SYNCED` / `OUT_OF_SYNC`;有無違規全倉掃描或誤觸 `via_database`。
2. 今日錯誤:報錯、根因、修法、之後由哪個守門擋。
3. 回歸偵測:尾版沒遺失公開方法;橋掛在 `from __future__` 下方;沒有模組繞過 `via-vcgc` / SystemManager 直連 `via_database`;沒有缺值補 0 或回 `NODATA` 掩蓋異常。
4. 未解與交接:依 P0 / P1 / P2 排序;最後出 250 字以內的交接狀態卡:`[整體健康度]` · `[最新基準點]` 分支 @ SHA · `[今日已閉環]` ≤ 3 點附證據 · `[明日第一動]` 單一指令或檔案座標。

## 13. 裁定表

| # | 題目 | 現行做法 |
|---|---|---|
| 1 | AI 開同意閘 · 安裝 · 推送 | **已裁**:可開兩道同意閘、經安裝閘(`CGC_MDL056_InstallGate` 尾版)安裝、推到工作分支,不逐次問。安裝只走安裝閘;閘只在執行行程裡設;重建 / 刪除環境、合併 PR、改既有 `.ps1` 不在內。每批回報寫明用到哪一項。 |
| 2 | 相同功能只留一個 | **部分裁定**:可實體刪除沒人用的,三條都過才刪:① `chain` 顯示沒有任何尾版經 PRIOR 鏈、glob 或釘死名字載入它 ② 在拿掉它的副本上把尾版每個動詞實跑過 ③ 鎖定帳已鎖成功數刪前刪後一樣。薄尾鏈上的前版不刪;刪除單獨一個 PR。 |
| 3 | SSOT 同一 vs 互不干涉 | **部分裁定**:各系統由自己的 SystemManager 控制;寫入權不變(只寫自己的);VRN、VDF 自己發自己的號;VCGC 工具只在該系統自己的範圍內套用。「VCG」疑為 VQG,待確認。 |
| 4 | 新增算不算外擴 | 待裁:訊息裡點名的才做。 |
| 5 | 連不到桌機時做到哪 | 待裁:容器驗證 + 交一行指令,標未實跑。 |
| 6 | 對比 ≥ 4.5 vs 視覺鎖定 | **已裁**:用鎖定色、不改;對比不足只列出。 |
| 7 | 加速器 100% 的意思 | 待裁:指每個檔掛橋;Polars 等五個運算庫只在用得到的引擎裡用。 |
| 8 | 衝突即銷毀重建 | **已裁**:AI 不自己銷毀或重建;見 §8。 |
| 9 | 只留 N-2 | 待裁:不刪,只標退役候選。 |
| 10 | `via-vdf` / `via-vrn` 直指啟動器 | **部分裁定**:出新檔 `Register-VIA-Commands-v0280.ps1`(既有 .ps1 不動);8 支重複短令退役成轉呼叫,7 支編排短令併入 `CGC_SystemManager launch --legacy <名>`。其餘只出規格。 |
| 11 | OmniRoute 分派 | **已裁**:只在 AI 工具層;只探測。 |
| 12 | 禁 `eval` / `exec` | 待裁:只套用新檔新函式。 |
| 13 | 缺漏自動補裝 · OpenCV 違禁 | **已裁**:AI 出計畫、操作員安裝;違禁名單不溯及 VRN 既有 `cv2`。 |
| 14 | 啟動流程清孤兒 · 遠端控制 | **已裁**:保守版三道,見 §10。 |
| 15 | PR 收尾 | **已裁**:無 P1 + CI 全綠就併;P2 另開 PR。 |
| 16 | `vcgc.accel_runtime` / `vcgc.net_support` | 待裁:照鎖冊橋,不另立套件。 |
| 17 | 禁 `httpx` / `requests` | 待裁:不禁既有;要禁先出 Baseline 新版。 |
| 18 | CLAUDE.md 瘦身 | **已裁(2026-12-09)**:依主題重訂成本檔,舊文存檔;教訓照 `VIA_DailyLessons_Ledger`。 |
| 19 | 新 `launch_vcgc.ps1` + Orchestrator | 待裁:不另立;功能掛到既有 launch / 矩陣。 |
| 20 | Stage 1 未全綠不動 | 待裁:只有 RED 擋。 |
| 21 | OmniRoute RTK 壓縮分流 | 待裁:照裁定 11。 |
| 22 | `vrn_venv` 零 `cv2` · 境名 | 待裁:照裁定 13;境名以 Baseline 冊為準。 |

- 開著的 PR #903 另提待裁定 23–27(加速器 SSOT 放哪 · `.ps1` 注入 · BOM · MOPS 檔掛不掛橋 · 執行緒 ≤ 4)與 MOPS 網路禁令;它併入後在這張表續編。

## 14. 重工的原因(每次都對一遍)

1. 規則當天改、當天全面回補 → 先登需求冊,只重跑相依有變的案。
2. 多線並行撞批號 / 版號 / MDL 號 → 取號前掃三邊;先提交再編號;`audit` 三個 0。
3. 沒有驗收條件就開工 → 先定 輸入 / 輸出 / 完成條件。
4. 整檔讀、貼原文、重驗已鎖成功 → 走卡;已鎖沒變的不重驗。
5. 把標記、單元測試、「完成了」當成完成 → 只認生效率、主機實測、`closeout_lamp`、SDD。
6. 同一功能多份 → 先 `chain` 看誰是本體,掛動詞不另做。

重工守門的 13 類根因:`VIA_ReworkGuard … causes`;一週數字:`… report`。十二個常見問題的出處:`docs/handoff/ai/VIA_RecurringIssues_PolicyReview_20261116.md`。
