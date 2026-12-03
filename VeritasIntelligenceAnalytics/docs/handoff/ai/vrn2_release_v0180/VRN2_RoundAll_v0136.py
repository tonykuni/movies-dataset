#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN2_RoundAll v0136 — 一支 Python 跑完 VRN-2 一輪:取套件 → 環境診斷 → 全部自測 → 跑啟動器 → 自動修 → 除錯報告 → 收尾頁(HTML U/I)→ 貼回包。

v0136(操作員 2026-12-03「VRN財務數字驗算結果矩陣 填入報告矩陣 字小一點專業 摘要要自動換行 格子要自動換行」· 桌機 2026-12-03 08:07 RoundAll v0135 一輪):
  · 收尾頁新段「財務數字驗算結果矩陣」(導覽「驗算矩陣」· 在 KPI 之後):一列一個驗算 · 欄 = 群組 / 驗算項目 / 燈 / 檢查數 / 對上 / 待人工 / 不符 / 其他 / 對上率 /
    來源(收據 · 欄位 · 時間)/ 說明。每一格都取自一份收據的一個欄位(不重算 · 不推估):獨立驗證摘要三類(⑪ · 跟報告 json 與收尾 KPI 交叉核對)·
    四點原文核對 · 完成判定 ①…⑦(管理器)· 輸出值驗證(基本資料 / 年度數據對欄)· 歷史對齊加減乘除檢驗 · 收尾 KPI 正確性合計 · ⑪ FAIL 證據(舊驗證器 = 舊證據灰)。
    完成判定冊 / 歷史對齊收據不在 → 用 RoundAll 結果那一列;都不在 → 那一列「未驗」灰(不是綠)。另附來源收據表(在 / 不在 / 時間 / 用到幾列)· json 帶 verify_matrix。
  · 字小一點 · 專業:字級改從 VRN-2 自己的視覺規格冊尾版來(functional modules\\VRN\\VRN2_UI_VisualSpec_SSOT_v0101 · 鎖 = tokens + closeout_page 的 SHA-256)·
    本檔只決定套到哪個選擇器;冊不在 / 鎖對不上 / 比 v0101 舊 → 照舊字級 · 頁尾照實寫原因;顏色一個都不動。本機沒有冊(HandleAll 只取出本檔)→ 讀 git 已抓下的 origin/main 那本(只讀)。
  · 自動換行(版面修正):表頭 / 格子 overflow-wrap:anywhere · 流程那排的步驟名稱不再截成「…」· 摘要 / 說明 / 檔案連結換行 · 導覽列換行 · 窄螢幕(≤ 900 px)矩陣變卡片 · 頁面不橫向捲動。
  · --render-closeout(新):用上一輪的 VRN2_RoundAll_latest.json 只重做收尾頁(不跑啟動器 / 擷取 / 修正 · 只寫收尾頁 html + json)。
  · VIA 加速器橋(第 3 行標記 + 匯入橋);本檔在 VIA 樹外時,找到 VIA 根後補載一次(VIA_ACCEL 執行時真的載到才算)。
  · 自測 ① ② 不再吃本機狀態(本檔放在倉裡 / 本機註冊了 vrn2:// 時,「預設位置」那兩項會誤判)· 新增 112 … 112m(矩陣 · 規格冊 · 換行 · 未驗 · 重做頁 · 加速器)。

v0135(桌機 2026-11-04 01:53:套件 v0178 整輪 + repair 收尾 REVIEW(VRN-2 0 · 人工 1 · 資料源 3)· 操作員截圖:檔案總管跳「Windows 找不到
  …\\market\\vdf\\last_error.txt」;操作員從收尾頁複製 --confirm 那行時連後面的提示字一起貼進 PowerShell):
  · ⑥ 除錯:⑥e 那列的提示「網路 → 看 …\\last_error.txt」只在檔案真的在時才出現(附完整路徑);不在 → 寫「這輪沒有擷取錯誤檔(擷取沒失敗 · 不用開)」。
    上一輪的 last_error.txt 本來就會在 ④ / ⑤ 被移成 last_error.before_<時間>.txt(v0117)· 提示卻照舊指向它 → 照著開就跳「找不到」。
  · 收尾頁:人工核對項的 --confirm 指令另放一格(<code class="cmd"> · 點一下選取整行 · 只有指令本身);說明字留在原欄。
  · ⑥ 收尾 KPI(操作員 2026-11-04「結果驗證正確性及運作速度在 CPU/DRAM 架構下是否最快化為所有 VIA 系統收尾驗證 KPI」):兩列灰燈(只是指標 · 不改結案判定)——
    正確性 = 獨立驗證三類 + 四點原文核對的 對上 / 待人工 / 不符(不符 0 才寫「達標」);速度 = 收據耗時 · 管理器最慢階段占比 · 最慢步驟 ·
    ① CPU 核 / 執行緒上限 / 可用 RAM / 平行路數 · ④b 平行段倍數 · 沒計時的秒數照實列。只讀這輪已寫的檔 → 另存 VRN2_KPI_latest.json(進貼回包)。
  · --confirm:不是 H-xxxxxxxx 樣子的字(連提示文字一起貼上的「·」「FAIL」「=」…)→ 一行黃字說忽略了幾個 · 代碼照記;
    樣子對但不在清單的代碼照舊紅字不記。
  · 套件照用 v0178(啟動器 v0178 · runtime v0167)· 自測 111 項(v0134 的 107 項 + 108 · 108b · 108c · 108d)。

v0134(桌機 2026-11-03 23:32 / 23:43:啟動器 v0177 跑 2-3 秒就 rc 1 ——「Existing VRN-2 runtime differs; retained without overwrite:
  functional modules\\VRN2\\VRN2_VerbatimVerifier_v0106.py」:桌機那支 v0106 是啟動器自己 ④ 加速器注入的 v0105 副本(v0149 起每輪都在),
  runtime v0166 卻帶了另一支同名的 v0106 → 啟動器只增不覆寫 → 拒裝 → 主跑沒跑 · 收尾沿用 v0175 收據):
  · 套件 v0178(啟動器 v0178 · runtime v0167 = v0165 的 209 個成員一字不改 + 管理器 v0260 / BookSource v0102 / OutputStore v0105 / Workbench v0110
    (跟 runtime v0166 逐位元組相同 · 桌機已放過的照原樣)+ Workbench v0111;不帶 VerbatimVerifier v0106 · 啟動器 VERBATIM 回 v0105)。
  · ④ 跑啟動器之前先比:套件 runtime 清單裡每個檔 vs VIA 的 functional modules\\VRN2 同名檔 —— 同名不同內容 → 紅「④ 套件與現役夾同名不同內容」
    (列檔名 · 這輪不跑啟動器 · 現役那支不動 · 負責方 VRN-2 換新版號);④ 沒有 NEXT 行 → 帶出啟動器最後一行 [RED](這次的原因就在那行)。
  · ③ 自測清單:Workbench v0111(先跑 v0110 自測)· VerbatimVerifier 回 v0105;補放鏈 Workbench v0111 → v0107;Workbench 頁沒有 wb111 標記 → 重渲染。
  · 自測 107 項(v0133 的 105 項 + 104 · 104b)。

v0133(桌機 2026-11-03 22:28:整輪 ⑦ 跑滿 7200 秒被停 —— 選的來源夾有 200 份 page_NNNN[_雜湊].pdf 分割頁混進個股範圍;操作員:
  「數字小數點兩位要有千分位號 · 左右面板字體大小一致 · 按鍵高度要一致 · 矩陣化 · html u/i 自動最佳化 · 字體偏小較佳」):
  · 套件 v0177(啟動器 v0177 · runtime v0166 = v0165 的 209 個成員一字不改 + 管理器 v0260 + BookSource v0102 + OutputStore v0105 + Workbench v0110;
    VerbatimVerifier v0106 在套件夾)。
  · ⑥ 除錯:新增「頁面分割檔」一列:範圍夾 scope_in 裡還有 page_NNNN[_雜湊].pdf → 黃(上一輪 ⑦ 因此逾時 · 管理器 v0260 起移出範圍 · 跑整輪);沒有 → 綠。
  · ⑤ source:上次寫欄的 BookSource 早於 v0102(主題與摘要數字還不是千分位兩位小數)→ 也排 ⑬a;補放鏈 BookSource v0102 → v0100 · OutputStore v0105 → v0100 ·
    Workbench v0110 → v0107;Workbench 頁沒有 wb110 標記 → 重渲染。
  · ③ 自測清單:管理器 v0260 · BookSource v0102 · OutputStore v0105 · Workbench v0110 · VerbatimVerifier v0106(各自先跑前版自測)。
  · 收尾頁:字級整體小一號(內文 12.5px · 表格 12px · 標籤 11px · 大數字依視窗寬度自動縮)· 按鍵同高 28px。
  · 自測 105 項(實跑計數:v0132 的 103 項 + 103 · 103b)。

v0132(操作員 2026-11-03:「四點摘要前面出現任何標點符號如 ➢ 則刪除 · 第一點通常為評價,採取每日更新後的 ADJ 目標價 · ADJ CLOSE 來計算上漲空間 ·
  標題格式 Name(YFinance Ticker, 評等) - 原文標題」):
  · 套件 v0176(啟動器 v0176 · runtime v0165 = v0164 的 207 個成員一字不改 + BookSource v0101 + OutputStore v0104)。
  · ⑤ source:補放鏈 BookSource v0101 + v0100;上次寫欄的收據沒有 summary_cleanup(v0100 寫的 · 四點還帶符號 · 主題與摘要舊格式)→ 也排 ⑬a。
  · ⑤ store:補放鏈多 OutputStore v0104(Summary 去符號 / Combined 主題與摘要不算進雜湊 → 不重複追加 · 舊列就地整理 · 先備份 · restore-fill);
    增量庫收據沒有 summary_tidy(v0104 還沒跑過)→ 也排 store。
  · ⑥ 除錯:新增「四點 / 主題與摘要」一列:Summary 四點 / 標題開頭還有項目符號幾格 · Combined 主題與摘要不是 Name(…) - 標題 開頭幾列 · 評價點補了調整後上漲空間幾列。
  · ③ 自測清單:BookSource v0100 → v0101 · OutputStore v0103 → v0104(兩支都先跑前版自測)。
  · 自測 103 項(實跑計數:v0131 的 101 項 + 102 · 102b;舊項目照舊在 VIA_VRN2_NO_BOOKSOURCE=1 下跑)。

v0131(操作員 2026-11-03:「BROKER 一律用英文縮寫 · 輸出冊和增量庫也實體加 Source 欄 · 字型字級以細節 / Detail 為準 · 資料驗證狀況放入系統摘要 ·
  所有資訊矩陣化、燈號化 · 表頭統一 · 左面板步驟編號 · 說明放底下 · 全形標點」):
  · 套件 v0175(啟動器 v0175 · runtime v0164 = v0163 的 204 個成員一字不改 + BookSource v0100 + OutputStore v0103 + Workbench v0109)。
  · ⑤ 新增 source:輸出冊還沒有 SOURCE / BROKER_EN、或比上次寫欄的收據新、或本輪重算 ⑬b / Combined → 只增不覆寫補放 BookSource v0100 → 寫最後兩欄
    (BROKER 原文不改 · 其他值逐位元組不變)· 收據沒有 ⑬a 步驟(v0174 以前的啟動器)→ 補一列在 ⑬ 前面。排在 store 之前(增量庫收到兩欄)。
  · ⑤ store:補放鏈多 OutputStore v0103(雜湊不算 SOURCE / BROKER_EN · 已在庫裡的列不重複追加 · 舊列就地補欄 · 先備份 · restore-fill);
    增量庫收據沒有 derived_fill(v0103 還沒跑過)→ 也排 store。
  · ⑤ workbench 觸發換成 v0109 標記(id="wb109-tpl");補放 WORKBENCH_CHAIN = v0109 + v0108 + v0107。⑥ Workbench 標記多「細節字型 · 系統摘要矩陣」。
  · ③ 自測清單:Workbench v0108 → v0109 · OutputStore v0102 → v0103 · 多 BookSource v0100。貼回包多 VRN2_BookSource_latest.json。
  · ⑥ 除錯:Combined 最後兩欄是 ⑬a 實體欄 → 欄序照 ConsensusJoin 清單比(沙盒整輪多出「欄序不同」VRN-2 1 項)。
  · 自測 103 項(v0130 的 100 項 + 101 · 101b · 101c;舊項目在 VIA_VRN2_NO_BOOKSOURCE=1 下跑,行為不變)。VIA_VRN2_NO_BOOKSOURCE=1 → 不排 ⑬a / 補欄。

v0130(操作員 2026-11-03 U/I:「Ticker / YFinance 同步顯示 · 代號下一欄接 Name · Broker 英文縮寫 · 報告日左邊加時效欄(法定財報日之前或超過 30 個交易日 → 過期)·
  ENG049 對帳頁當靜態視覺模板 · 字體大小與顏色一致且鎖定 · 期間 YYYY / YYYY-MM / YYYY-MM-DD · 所有資料最後加 Source」):
  · 套件 v0174(啟動器 v0174 · runtime v0163 = v0162 的 203 個成員一字不改 + VRN2_Workbench_v0108)。
    Workbench v0108 = v0107 薄尾:ENG049 對帳頁(VRN_ENG049_ContentReconcile v0102)抽出的字型 / 字級 / 顏色鎖成一段 CSS(SHA-256 釘在模組)蓋整頁;
    資料頁顯示層(VRN2_DATA 一字不改)加時效欄 · Ticker / YFinance + Name · 券商縮寫 · 期間 / 日期 YYYY 格式 · 最後一欄 Source;匯出原值 + 最後一欄 SOURCE。
  · ⑤ workbench 觸發換成 v0108 標記(id="wb108-tpl");補放 WORKBENCH_CHAIN = v0108 + v0107(只增不覆寫 · 雜湊對 runtime 清單)。
  · ⑥ Workbench 標記多「ENG049 視覺模板鎖定」。③ 自測清單 Workbench v0107 → v0108。
  · 自測 100 項(v0129 的 99 項 + 98)。共用 MarketFetch 與 VDF 引擎照舊只讀不改(v0108 只用 ast 讀 VDF 的休市表)。

v0129(桌機 2026-11-03 05:54 v0128 repair 實錄:三項都修上 —— ⑬b「補放 HistoryAlign v0103 · Parquet 寫成」· Combined v0107 52 列 ·
  Workbench v0107(前版 v0104)· 收尾 REVIEW(VRN-2 0 · VCGC 0 · 人工 1 · 資料源 3);07:59 再跑一次:Combined 不再排 · 增量庫追加 0(冪等)):
  · 剩一個重工:每次 repair 計畫都有「市場資料比歷史對齊新 / 歷史對齊沒跑 → 重跑 ⑬b」,其實兩者都不是 —— 收據的歷史對齊燈是 GRAY
    「無歷史 47」(不用 MOPS 之後本來就沒有歷史財報),舊觸發條件只看燈是不是 GRAY → 永遠成立 → ⑬b + 增量庫 + Workbench 每次重做(約 1 分鐘)。
  · v0129:⑬b 只在輸入真的變了才重跑,計畫照實寫是哪一個:這輪會重抓 / 重填市場資料 · 還沒有歷史對齊收據 · 市場資料比它新 ·
    年度數據(FinancialData)比它新;Parquet 沒寫照 v0128。輸入沒變的 GRAY = 真的沒有歷史 → 不重跑(收尾頁照舊列灰 · 不是待修)。
  · 自測 99 項(v0128 的 98 項 + 97)。套件照舊 v0172(雜湊照釘)· 共用 MarketFetch 與 VDF 引擎照舊只讀不改。

v0128(操作員 2026-11-03:「新增小數欄,舊欄保留並標註,三項一起修 · 授權依建議最佳化完成」· 另一工作階段的 VRN P0 三項 F1 / F2 / F3 用桌機 15:18 真資料核實屬實):
  · 套件 v0172(啟動器 v0172 · runtime v0162 = v0160 的 200 個成員一字不改 + 三個新尾版):
    F1 VRN2_HistoryAlign_v0103:FinancialAligned 的 Parquet「(沒寫:ArrowInvalid)」(v0100 把 None 換成 "" → 同欄數字與字串混型)→
       前版照寫,只有 Parquet 沒寫成時依欄位型別重寫(數字欄空值 = null · 真混型欄整欄轉字串 · 讀回比對列數 / 欄名才換上)。JSON / CSV 不動。
    F2 VRN2_ConsensusJoin_v0107:Combined 新增 UPSIDE_ADJ(純小數 · TARGET_PRICE(ADJ) ÷ ADJ_CLOSE − 1 · 9 位)緊接在舊欄 UPSIDE_PCT(ADJ) 後;
       舊欄(百分數)保留不改語意 · output/VRN2_Combined_columns_latest.json 標註兩欄的單位 / 定義 / 新舊。增量庫照 v0102 的 ALTER TABLE 加欄(舊列 NULL)。
    F3 VRN2_Workbench_v0107:Basic Info · 合併檢視(原文冊 × Combined 逐份對起來 · 原文有值標「原」· 原文空才用 Combined 標「合」· 兩冊不改)·
       上漲空間由小數欄 × 100 顯示 % · 資料驗證燈多三列(Basic 合併 · 新舊上漲欄互核 · 歷史對齊 Parquet)· 表頭滑過看欄位標註 ·
       自包含(跳過 v0105 與桌機 accelfix 的 v0106 複本 · 不重複後處理)· 第 3 行帶加速器標記(accelfix 不再複製)。
  · ⑤ 自動修新觸發(不用整輪 · 幾分鐘修完):
    history ← 歷史對齊收據 written[...].parquet 是「(沒寫…」→ 先只增不覆寫補放 HistoryAlign v0103 鏈 → 重跑 ⑬b;
    combined ← Combined 冊第一列沒有 UPSIDE_ADJ → 補放 ConsensusJoin 鏈(v0107)→ 重組;
    workbench ← 頁面沒有 v0107 標記 → 補放 Workbench v0107 → 重渲染;增量庫(⑬)照舊跟著有修正的輪次補寫。
  · ⑥ 除錯:Combined 欄序以 v0107 為準(UPSIDE_ADJ 緊接 UPSIDE_PCT(ADJ));Workbench 標記多「Basic Info 合併檢視」。
  · 自測 98 項(v0127 的 94 項 + 93 ~ 96)。共用 MarketFetch 與 VDF 引擎照舊只讀不改;版號兩邊(本分支 · main)都查過沒人用。

v0127(操作員 2026-11-02:「很多問題昨天就已經解決但又出現了 · 查 GITHUB 已經整合的 PR 將問題全部解決」· 桌機 15:18 v0170 整輪
  閘開 · ⑥f 真抓 41/41 · Combined 共識欄補滿 · Workbench v0105 over v0104 · 收尾 REVIEW(VRN-2 0 · VCGC 0 · 人工 1 · 資料源 3)):
  · 根因(為什麼「又出現」):VRN-2 有兩條工作線,v0124 之後各自編號 —— main(經 PR #584 / #585 併入)的 VRN2_RoundAll_v0124–v0126 /
    Handle-All v0116–v0118 / runtime v0160 / 套件 v0169 是另一線(Workbench v0103 / v0104 · 印章 logo)的正本,與本線同名不同內容;
    桌機倉又落後 GitHub 甚多(另一線收尾報告:719 個提交 · pull --ff-only 一直不成功),已合併的修正到不了桌機本地樹。
  · 本輪:origin/main 已整併進本分支(衝突一律保留本線正本 · 另一線與 VDF / VCGC 檔原樣帶入);本檔移植另一線 v0126 的
    貼回包逐檔清單去重(先後照舊 · 防沿用前版收據時同名寫兩次 UserWarning: Duplicate name);其他一字不改 · 套件照舊 v0170(雜湊照釘)。
  · 版號規則(交接 v0172 也記):出任何 VRN-2 新版號前先查本分支與 main;本線 RoundAll 下一版 v0128+ · Handle-All v0120+ ·
    Workbench v0107+(桌機加速器已自動生成 v0106 = v0105 + 標記;新版要自帶 [VIA:ACCEL-BRIDGE:v0111] 標記)· runtime 下一版 v0162+。
  · 自測 94 項(v0126 的 93 項 + 92)。共用 MarketFetch 與 VDF 引擎照舊只讀不改。

v0126(操作員 2026-11-02:「開閘共識欄 · 要有共識資料 · Workbench 面板緊湊 / 字體比頁首略小 / 有底色的字白色 / 矩陣欄寬自動 / 紅黃綠資料驗證燈」):
  · 同意閘(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT)仍只由操作員設(VRN-2 不代設 · 不繞道);閘關的輪次 Combined 共識欄以前整批空白。
  · 套件 v0170(啟動器 v0170 · runtime v0160 = v0159 的 198 個成員不動 + VRN2_ConsensusJoin_v0106 + VRN2_Workbench_v0105):
    ConsensusJoin v0106 在「閘未開 DENY 且 per_code 空」時用碟上最新共識快照(consensus/factset_yfinance_consensus_matrix.csv · 引擎上次成功落盤)
    補位 per_code,收據寫 snapshot_reused{asof · source · codes},why 開頭就是「快照補位(ASOF <日> · n 檔)」;合規 DENY(VCGC 判定)不補位。
    Workbench v0105 = 動態前版薄尾(桌機接 v0104 · 本倉接 v0102):CSS 蓋版(面板緊湊 · 面板最大字 17px < 頁首 20px · 有底色徽章白字 ·
    矩陣欄寬自動 + 表頭 sticky)+「資料驗證狀況」紅黃綠燈面板(逐收據)+「共識資料」面板(兩家中位數矩陣 · 快照輪次 ASOF 紅底白字)。
  · ⑤ 自動修新步 consensus_snapshot:收據 net_deny.gate_closed、per_code 空、閘還是關的、碟上有快照 → 跑 ConsensusJoin v0106(引擎照 DENY ·
    之後快照補位 · 不連外)→ 重組 Combined → 增量庫 / Workbench 跟著。閘開著走原本的 consensus_refresh(真重抓),互不重疊。
  · 收尾頁:⑥f detail 帶「快照補位」→ 提醒(Combined 已用 ASOF 快照補位 · 要最新:開閘再 repair);比「同意閘未開 → 人工」優先
    (快照句裡也有「同意閘未開」字樣)。沒快照可補的輪次照 v0125(人工 · 兩種視窗的設法)。
  · 自測 93 項(v0125 的 91 項 + 90 + 91)。共用 MarketFetch 與 VDF 引擎照舊只讀不改。

v0125(桌機 2026-11-02 12:31 · Handle-All v0116 整輪 3117 秒 · 管理器 v0259):資料面全完成 —— 6143 補回 40 值(年度 11905 · 剔除 2508 ·
  缺項 0 · 冪等 GREEN · ⑪ 錯值 0 · TRANSALIGNED 230)。收尾 OPEN「VRN-2 1 項」是標籤錯:
  · 這輪操作員在 PowerShell 視窗貼了 cmd 寫法的 set,VIA_SCRAPE_CONSENT 沒設成 → ⑥f 共識被 VIA 網路工具 DENY(同意閘未開 · 引擎不代設 · 不換道)
    → Combined 共識欄留空。收尾頁的「⑥f VIA 網路工具 DENY」那一列在負責方規則沒有分支 → 落到預設 VRN-2;合併(⑥f 共識同根)時 VRN-2 最重 →
    整個共識項被標成 VRN-2。同意閘是操作員的決定,從來不是 VRN-2 要修的程式。
  · v0125:⑥f 列 detail 帶「同意閘未開」→ 人工(附 PowerShell 與 cmd 兩種設法 · 開了再跑 auto = repair 會重抓共識補回 Combined)·
    帶「合規 DENY」→ VCGC。負責方其他規則不變 · 套件照舊 v0168(雜湊照釘)。
  · 自測 91 項(v0124 的 90 項 + 89)。共用 MarketFetch 與 VDF 引擎照舊只讀不改。

v0124(操作員 2026-11-02 上傳華南投顧-6143 原文 · 桌機 10:30 v0123 repair 收尾 REVIEW · VRN-2 0 · 缺項只剩 6143):
  · 6143 第 1 頁「年度EPS預估」年份在列(2022 ~ 2026(F))· 8 個科目在欄 = 40 值;v0236 轉置表第三讀法(pdfplumber)整張剔除「每個年份一行對不上」——
    2026(F) 那列「3.0」上面疊了一個別的字型的空白字(Word 留下的),pdfplumber 把它切成「3」「.0」(兩個字其實相連)。
  · 套件 v0168(啟動器 v0168 · runtime v0159 = v0158 的 197 個成員不動 + 管理器 VRN_SystemManager_v0259):只對「轉置表第三讀法對不上」那些剔除列,
    把第三讀法同一行裡相連(間距 ≤ 0.5pt)的數字碎片接回(小數點 / 千分位 · 接起來要是數字)再問同一個閘;過了整張表回主冊 · 還是不過照留剔除冊。
    原文實測 40 / 40 值回主冊 · 獨立驗證 TRANSALIGNED 40。
  · ③ 自測改跑管理器 v0259(它再跑 v0258 / v0257 / v0255 的自測)。給 Handle-All v0116 用(auto:上一輪收據不是啟動器 v0168 做的 → 整輪)。
  · 自測 90 項(v0123 的 89 項 + 88)。共用 MarketFetch 與 VDF 引擎照舊只讀不改。

v0123(桌機 2026-11-01 09:19 · Handle-All v0114 整輪 5434 秒 · 管理器 v0258 · 收尾 OPEN「VRN-2 1 項」· 操作員「繼續下一步,依照你的建議進行」):
  · 那一項是 ⑥e 市場擷取「擷取 YELLOW · 跑 10 次 · 失敗 0」(VDF rc 2 PARTIAL · v0120 起算資料源)。啟動器收據那一列 300 字內有「失敗 0」,
    RoundAll 做步驟列時再截到 220 字 → 只剩「…· 失」→ 負責方規則對不到「失敗 0」→ 落到 VRN-2(以前的 repair 收據字比較短 · 沒踩到)。
  · keep_facts:步驟列內容超過 220 字時,被截掉的判斷要點(失敗 N · 擷取 / 填值 RED / YELLOW / GREEN · 逾時 N 秒 · Traceback · 致命錯)
    移到最前面「要點 … |」再接前 220 字 → 負責方照整段判斷(擷取 RED / Traceback 還是 VRN-2 · 只有「失敗 0」才是資料源)。
  · 套件照舊 v0166(雜湊照釘)· 不用整輪:auto 看收據 v0166 → repair(幾分鐘)。自測 89 項(v0122 的 88 項 + 87)。

v0122(操作員 2026-11-01 上傳原文 4 份 · 收尾頁人工項「輸出冊缺項 · 年度數據」對原文):
  · 欣銓(3264) CTBC 第 5 頁(資產負債表 · 現金流量表 · 損益表 · 比率分析 · 2022 ~ 2027F)與 Daiwa-6278 第 2 頁(financial summary 2024 / 2025)
    原文都有年度表 —— 是擷取後輸出冊漏掉(v0121 以前的提示「原文沒有就是真的沒有」不對)。
  · 套件 v0166(啟動器 v0166 · runtime v0158 = v0157 的 196 個成員不動 + 管理器 VRN_SystemManager_v0258「輸出冊前表格修補」):
      ① 科目印在數字下方 3pt(擷取成「只有數字」+「只有科目」兩列)→ 第二讀取器同一印刷列有「科目 + 這串年度數字」才併(唯一)·
        科目被切成幾格接回(中中不空 · 中英一格空白);
      ② 年份橫幅蓋在真正的期間表頭上(一格 3 ~ 5 個值「一格多值」)→ 依真正的表頭列重排:第二讀取器找得到那一行(唯一)· 每一列
        「科目 + 同一串數字」找得到(唯一)· 每個數字歸最近的表頭字(一對一 · 順序 · 0.4 欄距內)· 放不進去的列進剔除冊(帶理由)。
      修過的值照樣過第二讀取器對欄 · 第三讀法閘 · 一列一科目 · ⑪ 獨立驗證。原文實測:3264 → 225 筆 · 6278 → 30 筆 · 獨立驗證 685 / 685 對欄;
      沙盒 14 份真報告回歸:原有 4905 筆一筆不少 · 剔除冊 / 基本資料 / 摘要不變 · 晶心科(6533 · 同一種 CTBC 版面)多 32 筆 · 獨立驗證 4937 / 4937。
  · 收尾頁「輸出冊缺項」的人工提示:先把那幾份原 PDF 上傳給 AI 對(有年度表 = 擷取漏 · 要修);原文真的沒有年度表才算缺。
  · 收尾頁負責方:⑤ 自動修那一列(例:重組 Combined)內容寫「擷取環境缺 requests / yfinance … 交 VCGC」→ VCGC(v0120 起這列落到 VRN-2 · 沙盒整輪實錄)。
  · ③ 自測改跑管理器 v0258(它再跑 v0257 / v0255 的自測)。給 Handle-All v0114 用(auto:上一輪收據不是啟動器 v0166 做的 → 整輪 · 輸出冊要由 v0258 重做)。
  · 自測 88 項(v0121 的 85 項 + 84 · 85 · 86)。共用 MarketFetch 與 VDF 引擎照舊只讀不改。

v0121(桌機 2026-11-01 04:11 · RoundAll v0120 repair · 收尾 REVIEW · VRN-2 0 · 人工 2 · 資料源 3 · 操作員「繼續下一步,依照你的建議進行」):
  · 人工確認紀錄:收尾頁每一項「人工核對」給一個代碼 H-xxxxxxxx(= 項目的根 + 內容指紋)· 操作員看過原 PDF 後親手打
      python "…\\VRN2_RoundAll_v0121.py" --confirm H-xxxxxxxx [--note "說明"]
    才記進 VIA_Reports\\vrn2\\VRN2_HumanConfirm.json(只增 · revoke 也是加一筆 · AI / 自動流程永不寫)→ 收尾頁那一項改「人工已核」不再計入結案狀態;
    內容變了(多一份 / 別頁 / 別的點)指紋就變 → 舊確認不算、重新列出。--confirm list 列出待核項與代碼;確認後用上一輪的結果重做收尾頁。
  · ⑤ 自動修多一項 ssot:套件 runtime 的 SSOT 提案冊比 ⑤b 核號請求用的新(v0164 這輪新規則 8 條 · ssot_id 空白)→ 提案冊 v0101 + SSOTSync 鏈
    只增不覆寫地補放 → 照 ⑤b 跑一次 sync(核號請求「提案 9 → 17」· 等 VCGC 偵測衝突後核發 · VRN-2 不自己編號)· 不必為它跑整輪。
  · 「輸出冊 · 缺項 N 份」寫出是哪幾份(管理器寫在啟動器日誌的「輸出冊缺項 · 檔:缺什麼」)· 人工看原 PDF 才知道看哪份。
  · 套件照舊 v0164(雜湊照釘)· 自測 83 項(v0120 的 78 項 + 79 ~ 83)。

v0120(操作員 2026-11-01:「Yahoo 和共識照用 · 增量庫 MOPS 資料清掉 · Target Price(Adj) 也應該同步還原才有可比較性 · 兩個單位所算的目標價中位數
並存方便比較 · 最後把他跟 TWSE / TPEX 輸出格式一樣再合併」· 桌機 2026-11-01 03:08 收尾 OPEN · VRN-2 1 =「⑥e 擷取 YELLOW · 跑 10 次 · 失敗 0」):
  · 套件 v0164(啟動器 v0164 · runtime v0157 = v0156 的 192 個成員不動 + ConsensusJoin v0105 + OutputStore v0102):
      ⑥f ConsensusJoin v0105:TARGET_PRICE(ADJ) 同步還原(報告日前那天 Yahoo 收盤 ≠ TWSE 收盤時,比值報告日前一致、報告日後回到一致 → 因子 =
      Yahoo 還原收盤 ÷ TWSE 收盤;其他照舊 MISSING 寫實原因)· 兩家中位數照舊並存 · 共識照 TWSE / TPEX(VDF)落盤格式寫 consensus\\dataset
      (tw_consensus · tw_consensus_estimate)再跟 TWSE / TPEX 日線合併(tw_market_consensus · output\\VRN2_MarketConsensus_latest)。
      ⑬ OutputStore v0102:增量庫先把 MOPS 歷史算出來的列清掉(Deleted 全部 · FinancialAligned 帶歷史記號的整組)→ 先整檔備份到
      <輸出夾>\\VRN2\\_mops_purge_<時間>(restore-purge 換回)· 以後不再收 · 多一本 MarketConsensus。
  · ⑤ 自動修:增量庫還沒確認乾淨(VRN2_StorePurge_latest.json 不是「已清 · 綠」)→ store(OutputStore v0102 從套件 runtime 只增不覆寫地補放)·
    還沒同步還原過(market\\VRN2_TPAdjSync_latest.json 不在或比市場資料舊)→ combined(ConsensusJoin v0105 鏈補放)→ store → Workbench。
  · 收尾頁:⑥e「擷取 YELLOW · 失敗 0」= VDF 引擎回 rc 2(PARTIAL · 不是失敗 · 多半是 Yahoo 收盤與 TWSE 收盤對不上的日子 = REVIEW)→ 負責方
    資料源(不再算 VRN-2 未結案)· 寫錨點:VDF status.json · 哪幾檔幾列 MISMATCH · 填值的缺是不是只有非台股代號(AAPL)。
    Combined 的 TARGET_PRICE(ADJ) 缺照原因分(MISSING(…) → 資料源 · 同一類不因日期 / 比值不同拆成多類)。
  · 貼回包多收 VRN2_StorePurge_latest.json · market\\VRN2_TPAdjSync_latest.json · market\\vdf\\status.json · output\\VRN2_MarketConsensus_latest.csv。
  · SSOT 提案(操作員重申:VRN-2 / VDF 因應問題新增的 SSOT / 正則 / 同義字 / 邏輯 / 政策沒有編號 → VCGC 偵測衝突後公布 → VRN-2 自動補入):
    這輪新規則 8 條進提案冊 v0101(VRN2-PROP-0010 ~ 0017 · ssot_id 空白)· ⑤b 送核號請求 · ③ 自測改跑 SSOTSync v0102(v0101 的自測隔離跑)。
  · 自測 78 項(v0119 的 74 項 + 75 ~ 78)。共用 MarketFetch 與 VDF 引擎照舊只讀不改。

v0119(操作員 2026-10-31:「不可用 MOPS · 全部國內使用 TWSE TPEX」):
  · 套件 v0163(啟動器 v0163 · runtime 沿用 v0156):⑥e 借用的 MarketFetch --fetch 一律加 --no-financial → VDF 引擎不再打 MOPS 財報
    (它的財報資料集讀 mopsov.twse.com.tw)· 價格 / 指數 / 代號清單照舊走 TWSE / TPEX 官方。
  · 已落盤的 MOPS 財報(market\\vdf\\parquet\\tw_financial · tw_financial.parquet)移到 market\\vdf\\_mops_quarantine_<時間>(不刪):
    ④ 跑啟動器前 · ⑤ 自動修(有 → 移開 → 重抓價格 + 重新填值 → ⑬b 重算 → Combined → 增量庫 → Workbench)。
  · ⑤ 重抓 ⑥e 也加 --no-financial。⑬b 歷史對齊因此沒有 MOPS 歷史(TWSE / TPEX 開放資料只有最新一季 · 沒有多年財報)→ 灰「無歷史」。
  · 共用 MarketFetch 與 VDF 引擎照舊只讀不改(只改 VRN-2 傳的參數與 VRN-2 自己的輸出夾)。自測 74 項(v0118 的 72 項 + 73 ~ 74)。

v0118(桌機 2026-10-31 16:11 · RoundAll v0117 repair · 2518 秒 · 收尾 OPEN · VRN-2 5 項):
  · v0117 的修法在桌機生效:過期 RUNNING.lock(PID 20940 · 07:09 留下)移開 → ⑥e 開始重抓;這次 MOPS 財報沒有被網路工具擋(VCGC 0 項),
    一檔約 30 秒逐檔抓。但 ⑤ 重抓 ⑥e 的上限寫死 2400 秒 → 抓到第 3 組財報(22 檔的第 17 檔)被停,最後一組 latest(43 檔)沒跑;
    ⑬b 歷史對齊因此也不完整(對上 15 · 沒對上 22 · 無歷史 7)· 收尾頁把同一件事算成 VRN-2 5 項。
  · ⑤ 重抓 ⑥e 的擷取上限 2400 → 5400 秒(VRN2_MARKET_FETCH_SEC 可調)· 填值仍 2400 秒。
  · 上一輪 RoundAll 重抓 ⑥e 逾時(收據 ⑥e「RoundAll 修正後 · 擷取 RED:逾時 N 秒」)→ 這輪接著重抓(VDF 引擎 MOPS 回應有 12 小時快取 · 已抓的不重打)。
  · 收尾頁:⑤ 重抓 ⑥e / ⑥ 步驟 ⑥e / ⑥e 擷取錯誤 = 同一項;⑥e 沒抓完時 ⑬b 歷史對齊三列也併進同一項(歷史對齊跟著 ⑥e 不完整);⑥e 完整了 ⑬b 自己一項。
  · 自測 72 項(v0117 的 69 項 + 70 ~ 72)。

v0117(桌機 2026-10-31 14:33 貼回 · RoundAll v0116 repair · 收尾 OPEN · VRN-2 2 項都是 ⑥e):
  · 上午整輪(啟動器 v0158 · 3802 秒)⑥e 跑 5 次全失敗,原因不是網路工具 DENY,是 VDF 引擎在 VRN-2 自己的輸出夾看到
    market\\vdf\\RUNNING.lock 就停(「Another writer may be active」)。引擎正常結束會刪這個鎖,被強制結束(逾時殺掉 / 關視窗)就留下來,
    之後每一次 ⑥e 都被它擋住(09-18 ~ 10-04 那 2 檔日線回補 · 4 次財報)。
  · ⑥e 擷取鎖:過期 = 鎖裡的 PID 已不在 / 那個號碼現在不是 python(被別的程式重用)/ 那個行程比鎖晚起 → 移到 RUNNING.lock.stale_<時間>(不刪)·
    PID 還在跑 → 不動(收尾頁「人工」:等它跑完或確認它停了)。④ 跑啟動器前先看一次;⑤ 自動修:鎖過期就移開,上一輪 ⑥e 被鎖擋住就重抓
    (價格 + 財報補缺 · 經 MarketFetchRun · 合 VDF 版本界線的 Python)。repair 沒跑 ② 也自己找共用夾的 MarketFetch 最高版號。
  · 「⑥e 擷取錯誤」那列:錯誤訊息排前面 · CMD 放最後(代號清單縮成「N 檔」)· 以前 43 檔代號把 600 字用完,錯誤被截掉。
  · 收尾頁:被擷取鎖擋住 → 鎖還在跑 = 人工 · 過期 / 已移開 = VRN-2(跑 repair 會自己修)。貼回包多帶 market/vdf/RUNNING.lock(PID · 時間)。
  · VDF 引擎的鎖只用「檔案在不在」判斷(不看 PID)· VRN-2 只讀不改 VDF,攤開給 VDF 自己決定。自測 69 項(v0116 的 64 項 + 65 ~ 69)。

v0116(操作員 2026-10-31:「所有 PS / PY 檔案都要導入加速器 · 貼到 PowerShell 上的指令也要加裝相同加速模組及自動更新進度條及百分比 ·
  模板應該在加速器裡面 · 不卡斷 · 加速完成指令自動跳出 HTML U/I · 人機互動介面現代化專業感要足夠」):
  · ①b 本行程點 VIA 加速器:套件裡的 VIA_ExecutionBridge_v0103(核對 VIA 工具鎖冊 · 跟啟動器同一支)→ 鎖版 VeritasCeleritas 把執行緒預算寫進環境 ·
    之後的子行程照繼承。沒有套件 / 鎖冊 / 這支 Python 缺套件 → 灰(照跑 · 啟動器自己會點);鎖冊對不上 → 黃(收尾頁 VCGC)· VRN2_NO_ACCEL=1 不點。
  · [進度] n/N:每一步依權重印一行;④ 跑啟動器把它的進度條(█░ 百分比)換算進來;⑤ 自動修逐項。PowerShell 的 VIA 加速器進度模板
    (supportive modules 的 VIA_PS_PyProgress_Module.ps1 · Invoke-VIAPython)照這一行畫真百分比、經過 / 剩約;子行程自己的 [進度] 行改標 [子步驟]
    才轉播(不搶總進度)。
  · 收尾頁新版面:頂列狀態 + 段落導覽 · 結案卡 · 燈號環圈 · 負責方堆疊條 · 流程(每一步的燈)· 待辦篩選 / 搜尋 / 空結果提示 · 檔案卡 ·
    一鍵複製提示框 · 淺 / 深 / 跟系統主題(記在這台瀏覽器)· 可列印。仍是單檔 · 不連外 · 一個 script。
  · ⑤ 舊資料庫要問整不整合時:問句先整行印出再等輸入(經 PowerShell 進度模板轉播也看得到)。
  · --launcher-args 每段去掉外圍引號(PowerShell 傳進來的 "--no-install" 以前會原樣交給啟動器 · 認不得)。
  · 套件仍是 vrn2_release_v0158/VRN2_Closeout_v0158.zip(不動 · 雜湊照釘)。自測 64 項(v0115 的 59 項 + 60 ~ 64)· v0117 起 69 項 · v0118 起 72 項 · v0119 起 74 項 · v0120 起 78 項 · v0121 起 83 項 · v0122 起 88 項 · v0123 起 89 項 · v0124 起 90 項 · v0125 起 91 項 · v0126 起 93 項 · v0127 起 94 項 · v0128 起 98 項 · v0129 起 99 項 · v0130 起 100 項 · v0131 起 101 項(實跑計數 · 先前寫 103 是把子項算進去)· v0132 起 103 項 · v0133 起 105 項 · v0134 起 107 項 · v0135 起 111 項。

v0115(操作員 2026-10-31:「繼續下一步,依照你的建議進行」· 桌機 05:30 經 VIA 網路工具真抓共識成功之後):
  · ⑥e / ⑥f 用同一個擷取 Python:VIA_FETCH_PY(給啟動器與 ⑤ 重跑 ⑥f)改成合 VDF 版本界線的那支優先(② 用 MarketFetchRun 挑的 · 同 ⑥e);
    沒跑 ②(repair)→ 上一輪啟動器 ⑥e 收據記的 Python(還在 · 匯入檢查齊);都沒有 → 照舊用只看匯入的第一支。
    桌機 05:30:⑥e 用 C:\\Python313(合界線)· ⑥f 卻用 envs\\via_core_312(只看匯入 · 舊 pandas)→ 引擎 Raw Parquet WARN_PARQUET_ENGINE_UNAVAILABLE。
  · 套件仍是 vrn2_release_v0158/VRN2_Closeout_v0158.zip(不動 · 雜湊照釘)。

v0114(操作員 2026-10-31:「依照你的建議進行」):
  · 套件 v0158(啟動器 v0158 · runtime 沿用 v0156)。③b OCR 隔離環境也不 pip:已就緒(envs\\vrn2_ocr 匯入得到 rapidocr + wordninja)或有指定
    (VIA_VRN2_OCR_PY + VIA_VRN2_OCR_BRIDGE)照用;沒就緒 → 不建 venv、不裝,黃燈列出建法交 VCGC(同 via_tw_fetch)· OCR 照舊排佇列。
  · 收尾頁:③b OCR 隔離環境沒就緒 → VCGC(以前沒有規則 · 落到預設 VRN-2)。

v0113(操作員 2026-10-31:「預設關掉 ③ 的 pip 補裝,改經 VCGC 安裝」):
  · 套件 v0157(啟動器 v0157 · runtime 沿用 v0156)。啟動器 ③ 環境檢查只檢查(管理器 envcheck 不再帶 --install,不再用本環境 pip + numpy<2 約束補裝);
    缺的套件一個一個交 VCGC 的安裝閘 supportive modules\\registry\\CGC_MDL056_InstallGate(最高版號 · 裝前 / 裝後衝突快照 · Lib Registry · SuperAccel 安裝道
    要 VIA_NET_CONSENT=YES)→ 再檢查一次;安裝閘裝不起來的 24 小時內不重試(VIA_Reports\\vrn2\\VRN2_VCGCInstall_latest.json)。
  · 除錯報告:「③ 環境檢查 · VCGC 安裝閘沒裝起來」—— 必裝 = 黃(收尾頁 VCGC · via-install 指令)· 選裝 = 灰(只列)。② 的提示改成經 VCGC 安裝閘(不印 pip 指令)。
  · 貼回包多帶 VRN2_VCGCInstall_latest.json 與 VRN2_Env_latest.json。
  · 收尾頁:② 磁碟可用不到 2 GB → 人工(以前預設算 VRN-2)。

v0112(操作員 2026-10-31:「新版有版本號 · 加速器跟網路工具最新版都有版本號 · 直接透過 VCGC 的環境工具管理引擎下載所有不足工具及環境並確認無衝突 ·
  改成經網路工具和加速器出網再抓」):
  · 套件 v0156(啟動器 v0156 · runtime v0156 = v0154 的 190 個成員不動 + 共識引擎 v0122 + ConsensusJoin v0104)。引擎 v0122 = v0121 + 出網一律經
    VIA 統包網路工具 SUP_MDL740_NetUnified(最高版號 · 雙同意閘 · 核心 = 鎖冊 AegisNexus v1652)+ 加速器(VeritasCeleritas 最高版號):鉅亨 → http_bytes ·
    YFinance → yahoo_quote_summary_raw(不再直接用 yfinance 套件);DENY = 停、不換道直連。
  · 收尾頁:⑥f 共識收據有 net_deny → 同意閘未開 = 人工(操作員決定 · VRN-2 不代設)· 合規 DENY = VCGC;Combined 那幾格同樣分。
  · ⑤ 自動修(新):共識收據不是經網路工具的引擎抓的,而且同意閘是開的(VIA_NET_CONSENT=YES · VIA_SCRAPE_CONSENT=YES / I_ACCEPT_RESPONSIBLE_SCRAPING,
    操作員設的)→ 套件 runtime 的 ConsensusJoin 鏈 + 引擎只增不覆寫地補放 → VIA_VRN2_CONSENSUS_REFRESH=1 重跑 ⑥f(今天的 checkpoint 封存 · 全部經網路工具重抓)
    → 重組 Combined;閘關 → 不重抓(現有共識不動)· 除錯報告寫一列「同意閘未開 · 操作員決定」。
  · 除錯報告:⑥f 經 VIA 網路工具(網路工具版號 · 閘開關 · 加速器)/ VIA 網路工具 DENY。

v0111(桌機 2026-10-31 02:06 · Handle-All v0102 repair · 608 秒:⑥f 用 ConsensusJoin v0103 重跑 → 搬 38 / 43 份 · 8358 / 2891 抓到 · 4171 / 6933 / 7728 重試仍 404 →
  不納入閘 → GREEN;收尾卻 OPEN「VRN-2 1」= ⑥ Combined 冊):GFHK Apple(TICKER AAPL,不是台股 4 碼)那一列共識欄空。v0109 以前碰巧被整批摘要裡的
  「鉅亨沒有 FactSet 頁」字樣算成資料源;v0110 拿掉整批摘要的代號清單後掉進「共識缺 → VRN-2」。v0111:共識欄空、代號不是台股 4 碼 →
  「代號不是台股 4 碼 · 共識只查台股」(TICKER 有值 = 資料源 · 空白 = 人工 · 同調整後目標價的規則)。套件仍是 v0154。

v0110(桌機 2026-10-30 20:09 · Handle-All v0101 整輪 2225 秒:DUPKEY 0 · 管理器 v0257 改名 37 · 剔除 8 · 收尾 OPEN「VRN-2 2 項」= ⑥f 共識):
  · 套件 v0154(啟動器 v0154 · runtime v0154 = v0153 的 189 個成員不動 + ConsensusJoin v0103)。⑥f 第一次 43 檔 · 6933 / 7728 / 4171 回 404 →
    v0102 拿掉這三檔再跑 → 引擎 checkpoint 雜湊含代號清單 → 對不上 → 40 檔全部重抓 → 8358 / 2891 這次拿到沒有 __NEXT_DATA__ 的頁 → gate FAIL_CLOSED。
    v0103:跑引擎前把今天抓到的 payload 搬進這次清單的 checkpoint(引擎自己的函式 · 續跑不上網)· 404 / 一時抓不到先等一下重試(只重抓沒抓到的)·
    重試後仍沒有 → 404 進 no_coverage · 一時抓不到進 source_gap(黃 · 資料源)→ 拿掉再跑;Combined 那幾列寫它自己的原因。
  · 收尾頁:共識閘不過列分 404 / 一時抓不到 / 其他(同 v0103)· 一時抓不到 + 收據是 v0103 以前做的 → VRN-2(說明根因 · ⑤ 會用 v0103 重跑)·
    v0103 做的 source_gap → 資料源(鉅亨這次沒給)· 其他 → VRN-2。⑥f 的步驟列 / 共識閘 FAIL 列 / 鉅亨這次沒給 / ⑤ 修 ⑥f = 同一件事只列一次。
  · Combined 空格原因:每列看它自己(代號在 no_coverage / source_gap)· 整批摘要裡「鉅亨沒有 FactSet 頁(404)不納入閘:…」那串代號不再讓別檔也算成 404
    (桌機 6 列算成 404,其實 8358 / 2891 不是)。
  · ⑤ 自動修(新):共識閘 FAIL_CLOSED 只因 404 / 一時抓不到、而且是 ConsensusJoin v0103 以前做的 → 先把套件 runtime 的 ConsensusJoin 鏈與共識引擎
    只增不覆寫地放進 functional modules\\VRN2(核對清單雜湊 · 同名不同內容不覆寫)→ 用 v0103 重跑 ⑥f(沿用今天抓到的)→ 重組 Combined → 增量庫 / Workbench。
    v0103 也不再把上次的矩陣當這次的(引擎整批沒抓到 · 沒有 Gate 行)→ 收尾頁算資料源(網路被擋 → VCGC)。
    給 Handle-All v0102 的「repair」模式用(上一輪輸出冊是啟動器 v0153 做的 → 不整輪 · 只修 ⑥f · 幾分鐘)。

v0109(桌機 2026-10-30 18:34 · Handle-All v0100 → v0108 只重跑 ⑪b:收尾 BLOCKED · VRN-2 0 · VCGC 3 · 人工 5 · 資料源 2 · Daiwa aspeed PBR 26E → NILVAL):
  · 套件 v0153(啟動器 v0153 · runtime v0153 = v0152 的 188 個成員不動 + 管理器 VRN_SystemManager_v0257「一列一科目」):驗證器還數到 DUPKEY 45 ——
    6933 AMAX 第 8 頁兩張表並排(資產負債表 ∥ 損益表),右表的值被掛在左表科目下(流動資產 2020 = 1,331,956 又 = 3,411,492)· 凱基 2891 第 5 頁 8 筆沒有列號。
    v0257:同檔 · 頁 · 表 · 列號 · 科目 · 期間卻有不同值 → 最左邊那格留給本列科目;右邊的值取同一列自己的科目名(改名 · 註明)或移剔除冊;
    沒有列號的 → 都移剔除冊。同一個科目字在不同列(Percent of Revenues · Other adjustments)不動。這要整輪重跑(輸出冊由管理器重做)。
  · 收尾頁負責方:⑪ 獨立驗證的 DUPKEY > 0 → VRN-2(以前算人工:驗證器自己寫「錯值」);年度 FAIL 證據照舊。
  · 收尾頁同一件事只列一次(數負責方也只算一件):⑪b 與收據的 ⑪ 是同一份驗證結果 · 「四點原文核對」與「輸出缺項 · 四點原文核對」是同一批 OCR 摘錄 ·
    ⑥e 的步驟列 / last_error / MOPS 說明是同一個 MOPS DENY → 合成一列(負責方取最重的 · 燈取最差的 · 另見哪幾列寫在「為什麼」)。
  · 自測改跑管理器 v0257(它也重跑 v0255 的冪等閘測試 · 計數檔每份一個:v0255 的假引擎 3 路共用一個計數檔會互蓋 · 偶發紅)。給 Handle-All v0101 用(auto:上一輪輸出冊不是啟動器 v0153 做的 → 整輪)。

v0108(桌機 2026-10-30 17:06 · v0107 只重做報告:收尾 OPEN「VRN-2 1 項」= ⑪ 年度數據 FAIL 證據(驗證器讀法 · 原文相符)· 操作員「GENERATE A PS CODE TO HANDLE ALL」):
  · 套件 v0152(啟動器 v0152 · runtime v0152 = v0151 的 187 個成員不動 + IndependentVerifier v0114:年度 FAIL 用第二種讀法依欄位對齊 ——
    Daiwa aspeed PBR 26E 原文「Year to 31 Dec 26E 27E 28E」/「PBR (x) n.a. 29.2 16.8」→ 26E 是 n.a. = 冊值 → NILVAL;值不同 / 對不齊照樣 FAIL)。
  · ⑪b 只重跑獨立驗證(新步驟 verify · 只在 --verify 或 --only 有 verify 時跑):從套件的 runtime zip 取最新的 IndependentVerifier(核對清單雜湊)
    → 只增不覆寫地放進 functional modules\\VRN2(同名不同內容 → 紅、不覆寫;它 load 的檔缺了也一起補)→ 照啟動器 ⑪ 的方式跑(輸出冊 · scope_in · 寫回 U/I)
    → 收據的 ⑪ 換成這次的結果(先備份)。整輪 66 分鐘 → 只驗約 11 分鐘。
  · ⑥ ⑪ 驗證器版本:v0114 以前 → 黃。
  · 給 PowerShell 7 的「Handle-All」一段碼用(VRN2_HandleAll_v0100.md):full / verify / report 三種模式。

v0107(同日 · 給桌機 v0106 之前先補的兩個洞):
  · 略過取套件(--only report,closeout / --skip-package)時:v0106 只看 Downloads\\VRN2_Closeout_v0151 —— 桌機那個夾讀不到 → ① 黃 → 收尾頁又算「VRN-2 要修」。
    v0107 依序找 --package / VRN2_PACKAGE / Downloads\\<套件> / Downloads\\<套件>_<時間>(新的先)裡第一個讀得到啟動器的;這輪不跑啟動器也不自測 → 不需要套件(灰)。
  · 原套件夾讀不到時:v0106 每輪都再建一個 <套件>_<時間>(每個約 8 MB);v0107 先沿用既有的新夾(逐檔相符就直接用),都不行才建新的。

v0106(桌機 2026-10-30 14:41 跑 v0105:紅 0 · 黃 16 · 3977 秒 · ⑪ 基本資料 FAIL 0 · 年度 BADITEM 0 · 收尾 OPEN「VRN-2 2 項」):
  · 收尾頁的「VRN-2 2 項」都不是 VRN-2 的錯,是分類規則不夠細:「② CPU 忙碌 93%」= 別的程式佔 CPU(啟動器自動降路數 · 只會慢)→ 提醒;
    「⑥ Combined 冊」只因 1 格「基本資料冊代號不是 4 碼」規則認不出來 → 冊裡 TICKER 空白 = 人工核對(原文有沒有印代號)· 有值但不是台股 4 碼 = 資料源。
    Combined 每種空格原因列出是哪幾份檔(_files)。
  · ⑪ 年度數據 FAIL 證據(新):對每筆 FAIL 讀原 PDF 那一頁(PDFium + pdfplumber)找表頭(含該期間)與科目列,依欄位順序對齊 →
    原文該期間的值 = 冊值 → 驗證器讀法問題;≠ 冊值 → 擷取對錯欄(兩種都是 VRN-2 要修);對不齊 → 人工核對 → VRN2_FinFailEvidence_latest.json(進貼回包)。
  · ① 套件安裝不再把 Python 暫存夾整個搬進 Downloads:Python 3.13 在 Windows 建的暫存夾只給擁有者權限,搬過去權限會跟著走 —— 某次用系統管理員
    身分跑過,擁有者就變 Administrators,平常身分讀不到(桌機 icacls 對舊 zip:Access is denied)。改成在目的地正常建資料夾(繼承上一層權限)、逐檔複製。
    證據多一句:icacls 讀不到權限 → 權限不給目前使用者 · 怎麼清(以系統管理員身分 icacls /reset)。

v0105(桌機 2026-10-30 13:15 · PowerShell 7.6.9 原生一行 · RoundAll v0104 在 ① 就 Traceback 當掉):
  · ① 讀本機套件 zip(Downloads\\VRN2_Closeout_v0151\\VRN2_Closeout_v0151.zip)PermissionError [Errno 13] → v0104 整支當掉,收尾頁 / 貼回包都沒有。
    v0105:讀不到先重試(0.5 / 1 / 2 / 4 秒 —— 防毒掃描這類短暫鎖)· 還是讀不到 → 印證據(啟動器鎖 PID 還在不在 · icacls 權限 · attrib)
    → 改從 GitHub 取套件 · 原套件夾換不了(檔被鎖 / 權限)→ 裝到新夾 VRN2_Closeout_v0151_<時間>(原夾不動)· zip 副本寫不進去不算失敗。
  · 每一步都包起來:任何一步出例外 → 那一步記紅(例外類別 + 訊息 + 最後幾行)· 其他步驟照跑 · 收尾頁 / 貼回包照產生(貼回包讀不到的檔略過並記下)。
  · 收尾頁:⑥f 收據裡啟動器當時的「Combined YELLOW」在 ⑤ 重組後已過時 → 算「提醒」不算「資料源」(v0104 已知小瑕疵)· ① 讀不到 zip 的證據列進「這輪的數據」。

v0104(操作員 2026-10-29「解決剩餘系統問題 HTML U/I CLOSE OUT」· 桌機 RoundAll v0102 貼回 紅 0 黃 20):
  · 套件 v0151(啟動器 v0151 · runtime v0151 = v0150 的 186 個成員不動 + IndependentVerifier v0113)。
  · 驗證器 v0113(⑪):年度數據 BADITEM 19(MS-3665 / MS-8358 / MS-8210 / Daiwa aspeed ·「ModelWare net inc (NT $ mn)」「Prior EPS (NT$)**」「DPS」,
    值都在該頁)只有字元框讀法說「科目本頁原文沒有」—— 跟 v0112 修的側欄同一個讀法;現在先用第二種讀法(PDFium 整頁文字 + pdfplumber 文字行)找科目
    (整個科目 · 折行 · 兩個字以上的科目字依序在三列內)才判 BADITEM;造假 / 改名的科目兩種讀法都找不到 → 照樣 BADITEM,註記帶原文最像的那一列。
  · ⑧ 收尾頁(新):VIA_Reports\\vrn2\\VRN2_CloseoutUI_latest.html(+ .json)—— 每一列非綠結果判負責方:VRN-2 要修 / 交 VCGC / 人工核對 /
    資料源沒有 / 提醒(不擋)/ 彙總;結案狀態 OPEN(VRN-2 還有要修)> BLOCKED(等 VCGC)> REVIEW(等人工)> DATA_GAP(外部來源沒有 · 已附證據)> PASS。
    BLOCKED / REVIEW / DATA_GAP 都不是成功;認不出來的一律算 VRN-2(寧可未結案)。頁面:燈號數 · 結案判定 · 待辦表(依負責方篩 · 搜尋)· 這輪數據 ·
    檔案連結(Workbench / U/I / 貼回包 / 收據 / 驗證摘要 / 證據 / 品質矩陣)· 下次指令(一鍵複製)· 不連外 · 淺 / 深色。跑完在 Windows 自動開(--no-open / VRN2_NO_UI=1 不開)。
  · ⑥ Combined 冊空格照原因分:原文沒有目標價(不是缺)· 沒有市場資料 · 報告日前沒有日資料 · 鉅亨沒有這檔 FactSet 頁(404)· 共識有這檔但來源沒有這欄;
    只剩「原文沒有目標價」= 綠(v0103 把報告本來就沒有目標價的 15 列也算成缺)。
  · ⑥ ⑪ 驗證器版本:v0113 以前 → 黃(BADITEM 只用字元框讀法)。

v0103(桌機 2026-10-29 19:00 跑 v0102 的貼回 · 紅 0 黃 20 · 5957 秒 · rc 2):3014TT 第 3 點 / SyntaxWarning / ⑥e 選錯 Python 都好了;這輪修:
  · 套件 v0150(啟動器 v0150 · runtime v0150 = v0149 的 184 個成員不動 + IndependentVerifier v0112 · ConsensusJoin v0102)。
  · ⑤ 不再重抓 ⑥e:啟動器 v0149 已經用合 VDF 界線的 Python(MarketFetchRun)抓過,但它的明細寫「Python 本行程」,v0102 誤判成「用錯 Python」
    又整輪重抓一次(約 35 分鐘、結果一樣)。收據 ⑥e 有 runner(經 MarketFetchRun 跑)就不重抓。
  · ⑥ ⑪ 基本資料 FAIL 證據改成逐值:每個冊值(現價 / 目標價 / 上漲空間)各列原 PDF 前 4 頁「數字相等」的行(不是字串包含 —— v0102 把 38 對到 4388、
    730 對到電話 2730-2869),跳過 Email / 電話行;沒有就寫「前 4 頁沒有這個數」。
  · ⑥ ⑥e 財報被拒的說明:last_error 有「Existing VIA network bridge denied this request」= VDF 引擎打 MOPS 財報時,VIA 鎖版網路工具的合規層回 DENY;
    VDF / VRN-2 照規則不繞 → 沒有歷史財報 → ⑬b「無歷史」。要不要放行是 VCGC(網路工具)的決定。
  · ③ 自測:ConsensusJoin v0101 → v0102(鉅亨沒有 FactSet 頁的 404 代號不納入閘)。
  · 驗證器 v0112(⑪ · 在 VIA 樹裡跑):MS-6669 3510 / MS-3661 3190 的現價 FAIL 是字元框讀法漏讀 / 配錯側欄 —— 冊值就等於原文
    「Shr price, close (…) NT$3,510.00」;字元框說不對時,換第二種讀法只看同一列的標籤(對調照樣 FAIL)。

v0102(桌機 2026-10-29 17:01 跑 v0101 的貼回 · 紅 4 黃 11 ·「我的 PS 是 7.6.9 請用一個指令完成剩餘工作完成系統」):
  · 套件 v0149(啟動器 v0149 · runtime v0149 = v0148 的 181 個成員不動 + VerbatimVerifier v0105 · IndependentVerifier v0111 · MarketFetchRun v0100)。
  · 收尾 rc 1 的唯一原因 = 四點原文核對 3014TT-20231005.pdf 第 3 點 FAIL:摘錄(pdfplumber)「…聯陽Type-」換行「C PD 至少」,PDFium 把行尾連字號寫成
    U+FFFE 並吃掉換行 →「Type\\ufffeC」;v0104 只在下一字小寫時接合、也不認 U+FFFE。VerbatimVerifier v0105 / IndependentVerifier v0111 把兩種寫法當同一段字
    (只改比對形式,冊裡的摘錄不動)· 容器用產生的 PDF 重現:v0104 FAIL · v0105 PASS。
  · ⑥e 擷取黃的根因:啟動器給 MarketFetch 的是 envs\\via_core_312(套件都在),但 MarketFetch 自己的 fetch_python() 只要 envs\\via_tw_fetch 夾在就用它 ——
    那個環境什麼都沒裝(VDF 引擎上一輪在那裡 pip 失敗)。runtime 的 VRN2_MarketFetchRun_v0100 載入共用 MarketFetch(不改不抄)、只換掉它的
    fetch_python(),換成第一個通過 VDF 引擎自己檢查的 Python(同模組 · 同 >= / < 界線,從引擎檔讀 · Python 3.11+)。都不合 → 不啟動引擎(它會自己 pip)·
    印每個候選缺什麼 + 交 VCGC 的指令(帶版本界線 · 加引號,cmd 的 < 不會被當成導向)。② 也用同一支工具診斷。
  · ⑥ 除錯多印:⑪ 基本資料 FAIL 的冊值 + 原 PDF 前 4 頁對到的行(→ VRN2_FailEvidence_latest.json · 進貼回包)· ⑪ 用的驗證器版本 ·
    ⑥f 共識閘 FAIL_CLOSED 的不過檢查列(quality_matrix.csv)· ⑥e 擷取 Python 每個候選缺什麼。
  · ③ 自測多跑 VerbatimVerifier v0105 · MarketFetchRun v0100(IndependentVerifier v0111 要 VIA 樹 → 在 ⑪ 真跑時用,⑥ 印它的版本)。
  · 本檔 docstring 的 Windows 路徑反斜線全部成對(v0101 在桌機印 SyntaxWarning: invalid escape sequence '\\l')。
  · 一行指令兩種:pwsh(PowerShell 7.x · 例 7.6.9)與 Windows PowerShell 5.1,內容相同(見 VRN2_RoundAll_v0102.md)。

v0101(桌機 2026-10-29 14:40 第一次跑 v0100 的貼回 · 紅 4 黃 10):
  · 套件 v0148(啟動器 v0148 · runtime v0148 = v0147 的 178 個成員不動 + UIAction v0110 · ConsensusJoin v0101 · HistoryAlign v0102)。
  · ② 擷取 Python 不再選退役 / 備份的環境:桌機 envs\\via_core.retired-20260914_111946 被當成 ⑥e / ⑥f 的 Python(名字有 retired / backup / bak / old /
    deprecated / archive 的夾一律略過,略過的照列)。
  · ③ 自測清單:UIAction v0109 → v0110(v0109 的自測在殼有 VIA_ROOT 時會失敗 —— 桌機就是)· ConsensusJoin v0101 · HistoryAlign v0102。
  · ⑥ 除錯報告多帶證據,貼主控台文字也看得到:四點原文核對 FAIL 的那一點的摘錄原文(摘要冊)· ⑥e 不綠時 market\\vdf\\last_error.txt 最後幾行 ·
    ⑥f Yahoo 404 的代號與上櫃 .TWO 對應數。
  · 最後印「下次怎麼跑」:用本檔的完整路徑(cmd / PowerShell 都能貼;%USERPROFILE% 只在 cmd 有效,PowerShell 要 $env:USERPROFILE)。

操作員令(2026-10-29):「generate a py code to handle all above and fix all test all debug all」。
「above」= 本輪所有需求:Workbench(雙語表頭 · 靠上 · 百萬台幣千分位 · 自動縮放 · 左欄輸出夾 · 右欄去重矩陣 + 引擎狀態 · logo)·
⑥e TWSE / TPEX / Yahoo 市場擷取 · ⑥f FactSet / YFinance 共識 → Combined 冊 · ⑬b 歷史對齊(至少一期對上才覆蓋 · 刪除區)·
⑬c 舊資料庫整合(問使用者 · 原檔不刪)· ⑬ 長線 Parquet 增量庫 · SSOT 提案。這些都在 VRN-2 套件 v0152 裡;本檔負責把它們跑起來、測過、修能修的、說清楚修不了的。

  ① 套件  :本機 Downloads\\VRN2_Closeout_v0152 的 zip 雜湊對 + 逐檔對 → 直接用;否則從 GitHub 分支(讀不到 → main)git archive 取發行夾 → 核對 SHA-256 → 解壓;
            本機套件夾有檔不對 → 整夾改名備份(不刪)再解壓。--offline 只用本機。
  ② 診斷  :VRN-2 Python(--python / VRN2_PY / 處理器設定檔記的 / 本行程)的必裝套件 · 擷取 Python(VIA_FETCH_PY / %USERPROFILE%\\envs\\via_tw_fetch)的 yfinance 等 ·
            共用夾 MarketFetch / VDF 引擎 · 啟動器鎖 · 磁碟 · 來源夾 · 輸出夾 · git。缺的只列、照印指令(VRN-2 只檢查 · 安裝交 VCGC)。
  ③ 自測  :把套件裡的 runtime zip 解到 TEMP(逐檔核對清單)· 十二支 --selftest + 啟動器 --selftest,各自限時,結果逐支列。
  ④ 跑    :ActivateVRN-2_v0152(預設不上船 VIA_VRN2_NO_PUSH=1 · --ship 才推)· 輸出逐行即時印 · 60 秒沒輸出印心跳。
  ⑤ 自動修:只做安全、可重跑、不刪資料的:擷取 Python 有套件但 ⑥e 用錯 Python → 重抓;找到有 yfinance 的 Python → 重跑 ⑥f;
            市場資料比歷史對齊新 → 重跑 ⑬b;Combined 比市場 / 共識舊 → 重組;有修 → ⑬ 增量庫補寫(v0101 補缺)→ Workbench 重渲染;
            舊資料庫待決定 → 問你(--integrate yes / no / ask / skip);過期鎖(PID 已不在)→ 清掉。收尾收據先備份成 .before_roundall.json 再標註修正。
  ⑥ 除錯  :逐步燈號 + 原因 + 下一步;四點原文核對不過的檔 / 點;輸出缺項;完成判定;冪等閘;階段耗時前三;Combined 欄序與空格數;
            Workbench 標記;市場 / 歷史對齊 / 增量庫 / 整合 / SSOT 狀態 → VIA_Reports\\vrn2\\VRN2_RoundAll_latest.json。
  ⑦ 貼回包:Downloads\\VRN2_PasteBack_<時間>.zip(整段逐字稿 · 最後 300 行 · 各收據 · Combined / 四本冊 csv · Workbench · 獨立驗證摘要)。
  ⑧ 收尾頁:VIA_Reports\\vrn2\\VRN2_CloseoutUI_latest.html(待辦依負責方 · 結案狀態 · 檔案連結 · 下次指令)· 貼回包也帶它(v0104)。
用法:python VRN2_RoundAll_v0136.py [--root <VIA 根>] [--source <報告夾>] [--integrate ask|yes|no|skip] [--no-open] [--ship]
      [--only package,preflight,selftest,run,fix,verify,report,closeout,pasteback] [--verify] [--skip-run] [--skip-selftest] [--offline] [--python <VRN-2 的 python>] · --selftest · --render-closeout(只重做收尾頁)
結束碼:0 綠 · 2 黃 · 1 紅(最後一行 NEXT: [燈] …)。
[VIA:AST-CLASS] 類別 = 操作員一支入口(VRN-2 · 只用標準庫)· 入口 = 本檔 CLI
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0100] SuperAccel 加速器橋(批102 全樹導入令;graceful 零行為變更) =====
try:
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_p = _sa_Path(__file__).resolve()
    while _sa_p.parent != _sa_p:
        if (_sa_p / "supportive modules" / "VIA_SuperAccel_Module.py").exists():
            _sa_sys.path.insert(0, str(_sa_p / "supportive modules"))
            break
        _sa_p = _sa_p.parent
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響(本檔在 VIA 樹外 → 找到根後 accel_late 補載)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import datetime as _dt
import hashlib
import importlib.util
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from pathlib import Path

# ===== 1. 參數 =====
VERSION = "v0136"
_SELF_FILE = None                                                             # v0136 自測用:find_root「本檔所在的倉」改看這個路徑(只有自測設)
NAME = "VRN2_RoundAll"
PACKAGE = "VRN2_Closeout_v0178"
PACKAGE_SHA256 = "f6378dcb2210165ca657d0b95528d83d1672bf214866c037f1708f0d9d5c217a"                                   # 建置時填入 VRN2_Closeout_v0178.zip 的 SHA-256
RELEASE_REL = "VeritasIntelligenceAnalytics/docs/handoff/ai/vrn2_release_v0178"
RELEASE_JSON = "VRN2_Release_v0178.json"
BRANCH = "claude/optimistic-goodall-yhalc5"
LAUNCHER = "ActivateVRN-2_v0178.py"
RUNTIME_ZIP = "VRN2_Runtime_v0167.zip"
RUNTIME_MANIFEST = "VRN2_Runtime_v0167.json"
RECEIPT = "VRN2_Closeout_v0178.json"
SELFTESTS = (("VRN2_Workbench_v0111.py", 600), ("VRN2_BookSource_v0102.py", 300), ("VRN2_HistoryAlign_v0100.py", 300), ("VRN2_HistoryAlign_v0102.py", 300), ("VRN2_HistoryAlign_v0103.py", 300), ("VRN2_DataIntegrate_v0100.py", 300), ("VRN2_DataIntegrate_v0101.py", 300),
             ("VRN2_UIAction_v0110.py", 300), ("VRN2_SSOTSync_v0102.py", 300), ("VRN2_OutputStore_v0105.py", 300), ("VRN2_ConsensusJoin_v0107.py", 900), ("VRN_SystemManager_v0260.py", 1800),
             ("VRN2_VerbatimVerifier_v0105.py", 300), ("VRN2_MarketFetchRun_v0100.py", 600))
MARKET_RUNNER = "VRN2_MarketFetchRun_v0100.py"                       # v0102:⑥e 擷取 Python 照 VDF 引擎自己的版本界線挑(runtime 裡 · 只用標準庫)
VDF_BOUNDS = ("pandas>=2.2,<3", "pyarrow>=17,<27", "duckdb>=1.1,<3", "yfinance>=0.2.54,<2", "lxml>=5,<7", "tzdata>=2024.1")   # VDF_TW_AllInOne_v039 · 實際以引擎檔為準
RETIRED_ENV = re.compile(r"retired|backup|\.bak|_bak|\bbak\b|\.old|_old|-old|deprecated|archive", re.I)   # 退役 / 備份的環境夾不當擷取 Python
SKIPPED_ENVS = []
VRN2_REQUIRED = ("pdfplumber", "pypdfium2", "PIL", "pyarrow", "pandas")
VRN2_OPTIONAL = ("duckdb", "fitz", "rapidocr_onnxruntime")
FETCH_REQUIRED = ("yfinance", "lxml", "pandas", "pyarrow", "duckdb")
COMBINED_HEAD = ["REPORT_DATE", "FILENAME", "TICKER", "YFINANCE_TICKER", "BLOOMBERG_TICKER", "NAME", "BROKER", "ANALYST", "RATING", "TARGET_PRICE", "TARGET_PRICE(ADJ)", "FACTSET_TARGET_PRICE_MEDIAN", "YFINANCE_TARGET_PRICE_MEDIAN"]
COMBINED_TAIL = ["CURRENT_PRICE_REPORT", "UPSIDE_PCT(ADJ)", "UPSIDE_ADJ", "ADJ_CLOSE", "ADJ_CLOSE_BEFORE_REPORT", "TOPIC & SUMMARY", "STATUS"]   # v0128 UPSIDE_ADJ 小數欄(ConsensusJoin v0107 · 舊欄百分數保留)
WORKBENCH_MARKS = (('id="first"', "右欄第一區(去重矩陣 + 引擎狀態)"), ('id="outfolder"', "左欄輸出檔案夾"), ("Report Date / 報告日期", "雙語表頭"), ("function fitStats", "自動縮放"), ("function unitOf", "百萬台幣換算"), ('id="wb107b"', "Basic Info 合併檢視(Workbench v0107)"), ('id="wb108-tpl"', "ENG049 視覺模板鎖定 · 時效 / Ticker / Source(Workbench v0108)"), ('id="wb109-tpl"', "細節字型 · 系統摘要矩陣 · 表頭雙行 · 左欄步驟(Workbench v0109)"), ('id="wb110-tpl"', "左右同字級 · 按鍵同高 · 矩陣化 · 檢視副本 · 千分位(Workbench v0110)"))
PASTE_FILES = ("VRN2_KPI_latest.json", "VRN2_BookSource_latest.json", "VRN2_Closeout_v0178.json", "VRN2_Closeout_v0178.before_roundall.json", "VRN2_RoundAll_latest.json", "VRN2_Phase_Timing_latest.json", "VRN2_OutputStore_latest.json", "VRN2_Output_Config.json",
               "IDEMPOTENCE_latest.json", "VRN2_VerbatimVerify_latest.json", "VRN2_Completion_latest.json", "VRN2_Activate_latest.json", "VRN2_Input_latest.json", "VRN2_HistoryAlign_latest.json",
               "VRN2_Integrate_latest.json", "VRN2_Acceptance_latest.json", "market/VRN2_Market_latest.json", "consensus/VRN2_Consensus_latest.json", "VRN2_Workbench_latest.html",
               "VRN2_VCGCInstall_latest.json", "VRN2_Env_latest.json", "output/VRN2_Combined_latest.csv", "output/VRN2_BasicInfo_latest.csv", "output/VRN2_Summary_latest.csv", "output/VRN2_FinancialData_latest.csv", "output/VRN2_Rejected_latest.csv",
               "output/VRN2_FinancialAligned_latest.csv", "output/VRN2_Deleted_latest.csv", "market/vdf/last_error.txt", "market/vdf/RUNNING.lock", "consensus/VRN2_YFTickerMap_latest.json",
               "VRN2_FailEvidence_latest.json", "consensus/factset_yfinance_consensus_quality_matrix.csv", "VRN2_CloseoutUI_latest.html", "VRN2_CloseoutUI_latest.json",
               "VRN2_FinFailEvidence_latest.json", "VRN2_StorePurge_latest.json", "market/VRN2_TPAdjSync_latest.json", "market/vdf/status.json",
               "output/VRN2_MarketConsensus_latest.csv", "VRN2_HumanConfirm.json")
LAMP_RANK = {"GREEN": 0, "GRAY": 0, "YELLOW": 1, "RED": 2}
VCGC_FETCH_ENV = ('python -m venv "%USERPROFILE%\\envs\\via_tw_fetch"', '"%USERPROFILE%\\envs\\via_tw_fetch\\Scripts\\python.exe" -m pip install ' + " ".join('"%s"' % b for b in VDF_BOUNDS))   # v0102:帶 VDF 界線 · 加引號

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass


# ===== 2. 小工具 =====
class Tee:
    """畫面 + 逐字稿同時寫(貼回包用)。"""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.fh = self.path.open("a", encoding="utf-8")
        self.out = sys.stdout

    def write(self, text):
        try:
            self.out.write(text)
        except UnicodeEncodeError:
            self.out.write(text.encode("utf-8", "replace").decode("ascii", "replace"))
        self.fh.write(text)
        return len(text)

    def flush(self):
        self.out.flush()
        self.fh.flush()


RESULTS = []


def say(lamp: str, step: str, detail: str = "", hint: str = "") -> dict:
    """一列結果:印出 + 收進總表。"""
    row = {"lamp": lamp, "step": step, "detail": str(detail), "hint": str(hint)}
    RESULTS.append(row)
    print("[%s] %s%s%s" % (lamp, step, (" · " + str(detail)) if detail else "", ("\n       → " + str(hint)) if hint else ""), flush=True)
    return row


def info(text: str) -> None:
    print("[計] " + text, flush=True)


def worst(lamps) -> str:
    lamps = [l for l in lamps if l]
    if not lamps:
        return "GRAY"
    return max(lamps, key=lambda l: (LAMP_RANK.get(l, 1), l == "YELLOW"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


SHA_TRIES, SHA_WAIT = 5, 0.5                                          # v0105 讀不到(被鎖)重試:0.5 / 1 / 2 / 4 秒


def read_sha(path: Path) -> tuple:
    """v0105:(SHA-256, "") · 讀不到(PermissionError 等)重試 SHA_TRIES 次 → (None, 錯誤)。"""
    err = ""
    for i in range(SHA_TRIES):
        try:
            return sha256_file(path), ""
        except OSError as error:
            err = "%s: %s" % (type(error).__name__, error)
            if i < SHA_TRIES - 1:
                time.sleep(min(SHA_WAIT * 2 ** i, 4))
    return None, err


def lock_evidence(path: Path, root=None) -> str:
    """v0105 讀不到檔時的證據(只讀):啟動器鎖 PID 還在不在 · Windows 上 icacls / attrib 的輸出。"""
    bits = []
    lock = Path(root) / "VIA_Reports" / "vrn2" / "VRN2_Launcher.lock" if root else None
    if lock and lock.is_file():
        pid = (jread(lock, {}) or {}).get("pid")
        try:
            alive = pid_alive(int(pid or 0))
        except (TypeError, ValueError):
            alive = False
        bits.append("啟動器鎖 PID %s %s" % (pid, "還在跑(另一個 VRN-2 視窗沒關?)" if alive else "已不在"))
    if os.name == "nt":
        for cmd in (["icacls", str(path)], ["attrib", str(path)]):
            try:
                out = subprocess.run(cmd, capture_output=True, text=True, errors="replace", timeout=15).stdout
                bits.append("%s:%s%s" % (cmd[0], " ".join(l.strip() for l in out.splitlines() if l.strip())[:300], acl_hint(out, path) if cmd[0] == "icacls" else ""))
            except (OSError, subprocess.SubprocessError) as error:
                bits.append("%s 失敗 %s" % (cmd[0], type(error).__name__))
    return " · ".join(bits) or "沒有其他線索"


def acl_hint(text: str, path) -> str:
    """v0106:icacls 連權限都讀不到 → 權限不給目前的使用者(多半某次用系統管理員身分跑過 + 暫存夾權限被搬進來)· 怎麼清。"""
    if re.search(r"Access is denied|存取被拒|拒絕存取", str(text or "")):
        return (" →(權限不給目前的使用者:多半某次用系統管理員身分跑過,檔的擁有者變 Administrators。要清:以系統管理員身分開 PowerShell 跑 "
                "icacls \"%s\" /reset /T /C;不清也沒關係,本輪改從 GitHub 取)" % Path(path).parent)
    return ""


def guarded(label: str, fn, *a, default=None, **kw):
    """v0105:一步出例外 → 記紅(類別 + 訊息 + 最後幾行)· 回 default · 後面的步驟(收尾頁 / 貼回包)照跑。"""
    try:
        return fn(*a, **kw)
    except Exception as error:  # noqa: BLE001
        import traceback
        tail = [l.strip() for l in traceback.format_exc().strip().splitlines()][-4:]
        say("RED", label, "例外 %s: %s · %s" % (type(error).__name__, str(error)[:240], " | ".join(tail)[:400]),
            "RoundAll 這一步當掉了 · 其他步驟照跑 · 收尾頁 / 貼回包照產生 → 把貼回包給 AI" + ("(檔案被鎖 / 權限:先關掉佔用它的程式或等防毒掃完再跑)" if isinstance(error, PermissionError) else ""))
        return default


# ===== v0116 [進度] n/N(PowerShell 的 VIA 加速器進度模板 Invoke-VIAPython 認這一行 · 畫真百分比)=====
PROGRESS_WEIGHT = {"package": 3, "preflight": 5, "selftest": 10, "run": 60, "fix": 10, "verify": 8, "report": 3, "closeout": 2, "pasteback": 1}
_BAR_LINE = re.compile(r"\[[█░]{20}\]\s*(\d{1,3})%\s*·\s*(.*)")              # 啟動器(base v0136)的進度條
_PROG_LINE = re.compile(r"^(\s*)\[進度\]")                                   # 子行程自己的 [進度] 行 → 改標 [子步驟](不搶總進度)
_ANSI = re.compile(r"\x1b\[[0-9;]*m")


class Progress:
    """依權重算總進度:begin(步驟) 先把上一步算完 · part(比例) = 目前這一步做到哪 · end() = N/N · 同一行不重印。"""

    def __init__(self, keys):
        self.keys = [k for k in keys if k in PROGRESS_WEIGHT]
        self.total = sum(PROGRESS_WEIGHT[k] for k in self.keys) or 1
        self.done, self.cur, self.last = 0, None, None

    def emit(self, n, label):
        n = max(0, min(int(n), self.total))
        if (n, label) != self.last:
            self.last = (n, label)
            print("[進度] %d/%d %s" % (n, self.total, label), flush=True)

    def begin(self, key, label):
        if key not in self.keys:
            return
        if self.cur:
            self.done += PROGRESS_WEIGHT[self.cur]
        self.cur = key
        self.emit(self.done, label)

    def part(self, frac, label):
        if self.cur:
            self.emit(self.done + PROGRESS_WEIGHT[self.cur] * max(0.0, min(1.0, float(frac))), label)

    def end(self, label):
        if self.cur:
            self.done += PROGRESS_WEIGHT[self.cur]
            self.cur = None
        self.emit(self.total, label)


PROG = Progress(())


def prog_begin(key, label):
    PROG.begin(key, label)


def prog_part(frac, label):
    PROG.part(frac, label)


def launcher_progress(text: str) -> None:
    """v0116 ④ 啟動器的進度條(█░ 百分比 · 可能帶色碼)換算進總進度。"""
    m = _BAR_LINE.search(_ANSI.sub("", str(text)))
    if m:
        prog_part(int(m.group(1)) / 100.0, "④ 啟動器 %s%% · %s" % (m.group(1), m.group(2).strip()[:60]))


def launcher_args(text) -> list:
    """v0116 --launcher-args 每段去掉外圍引號(PowerShell 傳進來的 "--no-install")。"""
    return [a.strip("\"'") for a in str(text or "").split() if a.strip("\"'")]


def jread(path: Path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return default


def stamp() -> str:
    return _dt.datetime.now().strftime("%Y%m%d_%H%M%S")


def home() -> Path:
    return Path(os.environ.get("USERPROFILE") or os.environ.get("HOME") or str(Path.home()))


def downloads() -> Path:
    return Path(os.environ.get("VRN2_DOWNLOADS") or (home() / "Downloads"))


def is_via_root(p: Path) -> bool:
    return (Path(p) / "functional modules").is_dir() and (Path(p) / "supportive modules").is_dir()


def pid_alive(pid: int) -> bool:
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes  # noqa: WPS433
            handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))
            if not handle:
                return False
            code = ctypes.c_ulong()
            ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
            ctypes.windll.kernel32.CloseHandle(handle)
            return bool(ok) and code.value == 259
        except Exception:  # noqa: BLE001
            return True
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def run_stream(cmd: list, cwd=None, env=None, timeout: int = 3600, prefix: str = "    ", quiet: bool = False, heartbeat: int = 60, on_line=None) -> tuple:
    """子行程:逐行即時印(有前綴)· 沒輸出超過 heartbeat 秒印心跳 · 總時間超過 timeout 就停。回 (rc, 全部行)。"""
    env2 = dict(os.environ if env is None else env)
    env2.setdefault("PYTHONUTF8", "1")
    env2.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        proc = subprocess.Popen([str(c) for c in cmd], cwd=str(cwd) if cwd else None, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                text=True, encoding="utf-8", errors="replace", env=env2)
    except OSError as error:
        return 127, ["[RED] 起不來:%s: %s" % (type(error).__name__, error)]
    bucket: queue.Queue = queue.Queue()

    def pump():
        for line in proc.stdout:
            bucket.put(line)
        bucket.put(None)
    threading.Thread(target=pump, daemon=True).start()
    lines, started, last = [], time.time(), time.time()
    while True:
        try:
            line = bucket.get(timeout=5)
        except queue.Empty:
            now = time.time()
            if now - started > timeout:
                proc.kill()
                lines.append("[RED] 逾時 %d 秒 · 已停止" % timeout)
                print(prefix + lines[-1], flush=True)
                break
            if now - last > heartbeat:
                print("%s[心跳] 還在跑 · 已 %d 秒 · 最後一行:%s" % (prefix, now - started, (lines[-1] if lines else "(還沒有輸出)")[:120]), flush=True)
                last = now
            continue
        if line is None:
            break
        last = time.time()
        text = line.rstrip("\n")
        lines.append(text)
        if on_line is not None:                                              # v0116 ④ 啟動器進度條 → 總進度
            try:
                on_line(text)
            except Exception:  # noqa: BLE001
                on_line = None                                               # 進度換算出錯 → 這次不再換算(子行程照跑 · 輸出照轉播)
        if not quiet:
            print(prefix + _PROG_LINE.sub(r"\1[子步驟]", text, count=1)[:400], flush=True)
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        proc.kill()
    return (proc.returncode if proc.returncode is not None else -9), lines


# ===== v0117 ⑥e 擷取鎖(VDF 引擎寫在 VRN-2 自己的輸出夾 · 正常結束會刪 · 被強制結束就留下)=====
VDF_LOCK = Path("market") / "vdf" / "RUNNING.lock"
VDF_BUSY = "Another writer may be active"


def pid_info(pid) -> dict:
    """v0117 這個 PID 現在是哪支程式、什麼時候起的(Windows:QueryFullProcessImageNameW / GetProcessTimes · 其他:/proc)· 讀不到的欄位就沒有。"""
    info = {}
    try:
        if os.name == "nt":
            import ctypes  # noqa: WPS433
            from ctypes import wintypes  # noqa: WPS433
            k32 = ctypes.windll.kernel32
            handle = k32.OpenProcess(0x1000, False, int(pid))
            if not handle:
                return info
            try:
                buf, size = ctypes.create_unicode_buffer(32768), wintypes.DWORD(32768)
                if k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                    info["image"] = buf.value
                times = [wintypes.FILETIME() for _ in range(4)]
                if k32.GetProcessTimes(handle, *[ctypes.byref(t) for t in times]):
                    info["started"] = ((times[0].dwHighDateTime << 32) | times[0].dwLowDateTime) / 1e7 - 11644473600
            finally:
                k32.CloseHandle(handle)
        else:
            proc = Path("/proc/%d" % int(pid))
            info["image"] = os.readlink(str(proc / "exe"))
            info["started"] = proc.stat().st_ctime
    except Exception:  # noqa: BLE001
        info.setdefault("error", "讀不到")
    return info


def _iso_epoch(text) -> float:
    try:
        return _dt.datetime.fromisoformat(str(text).replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return 0.0


def vdf_lock_state(v2) -> dict:
    """v0117 market/vdf/RUNNING.lock 過期嗎?過期 = PID 已不在 / 那個號碼現在不是 python(重用)/ 那個行程比鎖晚起(重用)· 判斷不了 = 當它還在跑(不動)。"""
    path = Path(v2) / VDF_LOCK
    if not path.is_file():
        return {"exists": False, "path": str(path)}
    doc = jread(path, {}) or {}
    at = str(doc.get("at") or "")
    st = {"exists": True, "path": str(path), "pid": doc.get("pid"), "at": at or _dt.datetime.fromtimestamp(_mtime(path)).isoformat(timespec="seconds")}
    try:
        pid = int(doc.get("pid"))
    except (TypeError, ValueError):
        return dict(st, stale=True, why="鎖裡沒有可讀的 PID")
    if not pid_alive(pid):
        return dict(st, stale=True, why="PID %d 已不在(上一個擷取被強制結束 · 鎖沒清)" % pid)
    info = pid_info(pid)
    name = Path(str(info.get("image") or "")).name
    if name and "python" not in name.lower():
        return dict(st, stale=True, why="PID %d 現在是 %s(號碼被別的程式重用)" % (pid, name))
    t_lock = _iso_epoch(at) or _mtime(path)
    if info.get("started") and t_lock and info["started"] > t_lock + 60:
        return dict(st, stale=True, why="PID %d 比鎖晚起(號碼被重用)" % pid)
    return dict(st, stale=False, why="PID %d 還在跑(%s)" % (pid, name or "程式名讀不到"))


def clear_vdf_lock(st: dict) -> str:
    """v0117 過期的擷取鎖移到 RUNNING.lock.stale_<時間>(不刪 · 內容照留 · 貼回包看得到)。回新檔名。"""
    path = Path(st["path"])
    dst = path.with_name("RUNNING.lock.stale_%s" % stamp())
    path.replace(dst)
    return dst.name


MOPS_DATASETS = ("parquet/tw_financial", "tw_financial.parquet")          # v0119 VDF 引擎的財報資料集 = MOPS 財報


def quarantine_mops_financial(v2) -> str:
    """v0119 不用 MOPS:已落盤的 MOPS 財報移到 market/vdf/_mops_quarantine_<時間>(不刪 · 同一秒第二次加序號)· 回夾名或 ''。"""
    vdf = Path(v2) / "market" / "vdf"
    found = [vdf / rel for rel in MOPS_DATASETS if (vdf / rel).exists()]
    if not found:
        return ""
    base_name = "_mops_quarantine_" + stamp()
    target, n = vdf / base_name, 1
    while target.exists():
        n += 1
        target = vdf / ("%s_%d" % (base_name, n))
    for item in found:
        dest = target / item.relative_to(vdf)
        dest.parent.mkdir(parents=True, exist_ok=True)
        item.replace(dest)
    return target.name


STORE_PURGE = "VRN2_StorePurge_latest.json"                                # v0120 OutputStore v0102 清 MOPS 列的收據
TP_SYNC = "VRN2_TPAdjSync_latest.json"                                       # v0120 ConsensusJoin v0105 同步還原的證據(market\\)
STORE_CHAIN = ("VRN2_OutputStore_v0105.py", "VRN2_OutputStore_v0104.py", "VRN2_OutputStore_v0103.py", "VRN2_OutputStore_v0102.py", "VRN2_OutputStore_v0101.py", "VRN2_OutputStore_v0100.py")   # v0131 v0103 補欄
BOOKSOURCE_CHAIN = ("VRN2_BookSource_v0102.py", "VRN2_BookSource_v0101.py", "VRN2_BookSource_v0100.py")    # v0133 v0102 千分位兩位小數 · v0132 v0101 四點去符號 · 主題與摘要新格式 · v0131 ⑬a 輸出冊 SOURCE / BROKER_EN
BOOKSOURCE_RECEIPT = "VRN2_BookSource_latest.json"
SOURCE_BOOKS = ("BasicInfo", "FinancialData", "Summary", "Combined", "Rejected", "FinancialAligned", "Deleted")


CONFIRM_BOOK = "VRN2_HumanConfirm.json"                                     # v0121 操作員親手確認的人工核對(只有 --confirm 會寫 · 只增)
SSOT_CHAIN = ("VRN2_SSOT_Proposals_v0101.json", "VRN2_SSOTSync_v0102.py", "VRN2_SSOTSync_v0101.py", "VRN2_SSOTSync_v0100.py")
_PROPOSALS = re.compile(r"VRN2_SSOT_Proposals_v(\d{4})\.json")


def confirm_code(item: dict, ctx: dict) -> tuple:
    """v0121 人工項 → (代碼 H-xxxxxxxx, 根, 內容指紋)。內容變了(多 / 少一份 · 別頁 · 別的點)指紋就變 → 舊確認不再算。"""
    root_k = closeout_root(item, ctx) or str(item.get("step", ""))
    body = re.sub(r"\s+", " ", str(item.get("detail") or "")).strip()
    fp = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
    return "H-" + hashlib.sha256(("%s|%s" % (root_k, fp)).encode("utf-8")).hexdigest()[:8], root_k, fp


def confirmations(v2) -> dict:
    """v0121 有效的確認 {代碼: 紀錄}:照順序讀 · 同代碼最後一筆是 revoke → 不算。"""
    act = {}
    for e in (jread(Path(v2) / CONFIRM_BOOK, {}) or {}).get("entries") or []:
        if isinstance(e, dict) and e.get("code"):
            if e.get("action") == "revoke":
                act.pop(e["code"], None)
            else:
                act[e["code"]] = e
    return act


_GAP_LINE = re.compile(r"輸出冊缺項 · (.+?)\s*$")


def output_gaps(v2) -> list:
    """v0121 「輸出冊 · 缺項 N 份」是哪幾份:管理器寫在啟動器日誌的「輸出冊缺項 · 檔名:缺什麼」(只讀最新的 ActivateVRN-2_*.log · 最多 8 行)。"""
    logs = sorted(Path(v2).glob("ActivateVRN-2_*.log"), key=_mtime) if Path(v2).is_dir() else []
    for p in reversed(logs[-3:]):
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as error:
            info("輸出冊缺項:%s 讀不到(%s)· 看前一份日誌" % (p.name, type(error).__name__))
            text = ""
        got = [m.group(1).strip() for m in (_GAP_LINE.search(_ANSI.sub("", l)) for l in text.splitlines()) if m]
        if got or "VRN-2 輸出冊 ·" in text:
            return got[:8]
    return []


def confirm_cmd(script, code: str) -> str:
    return 'python "%s" --confirm %s' % (Path(script or __file__).resolve(), code)


def ssot_due(root, pkg) -> str:
    """v0121 套件 runtime 最新的 SSOT 提案冊比 ⑤b 核號請求用的新 → 回那本冊名(不然 '')。"""
    names = [e.get("path", "") for e in (jread(Path(pkg) / RUNTIME_MANIFEST, {}) or {}).get("files") or []] if pkg else []
    books = sorted((n for n in names if _PROPOSALS.fullmatch(n)), key=lambda n: int(_PROPOSALS.fullmatch(n).group(1)))
    if not books:
        return ""
    req = jread(Path(root) / "functional modules" / "VRN2" / "contract" / "VRN2_NUMBER_REQUEST_latest.json", {}) or {}
    have = _PROPOSALS.fullmatch(str(req.get("proposals_book") or ""))
    return books[-1] if (not have or int(have.group(1)) < int(_PROPOSALS.fullmatch(books[-1]).group(1))) else ""


def store_clean(v2) -> bool:
    """v0120 增量庫確認沒有 MOPS 算的列了嗎:OutputStore v0102 清過(apply)且綠(這次清了幾列都算乾淨)。"""
    r = jread(Path(v2) / STORE_PURGE, {}) or {}
    return bool(r.get("apply")) and r.get("lamp") == "GREEN"


def tp_sync_due(v2) -> bool:
    """v0120 還沒用 ConsensusJoin v0105 同步還原 / 合併過(證據不在 · 比市場資料舊 · 合併冊不在)。"""
    v2 = Path(v2)
    m, t = v2 / "market" / "VRN2_Market_latest.json", v2 / "market" / TP_SYNC
    return m.is_file() and (not t.is_file() or _mtime(m) > _mtime(t) or not (v2 / "output" / "VRN2_MarketConsensus_latest.json").is_file())


def e_partial_reason(ctx: dict) -> str:
    """v0120 ⑥e「擷取 YELLOW · 失敗 0」的錨點:VDF 引擎回 rc 2 = PARTIAL(不是失敗)· 哪幾檔 Yahoo 收盤 ≠ TWSE · 填值的缺是不是只有非台股代號。"""
    sync = ctx.get("tp_sync") or {}
    vdf = sync.get("vdf") or {}
    mm = vdf.get("tickers") or {}
    parts = ["VDF 引擎回 rc 2(PARTIAL · 不是失敗 · 價格照收)"]
    if vdf.get("status"):
        parts.append("VDF status.json %s%s" % (vdf.get("status"), (" · 日線品質 %s" % json.dumps(vdf.get("daily_quality"), ensure_ascii=False)) if vdf.get("daily_quality") else ""))
    if mm:
        parts.append("Yahoo 收盤 ≠ TWSE(CLOSE_MISMATCH)%s" % "、".join("%s %d 列(%s)" % (c, int(v.get("mismatch") or 0), v.get("mismatch_dates") or "—") for c, v in sorted(mm.items()) if v.get("mismatch"))[:220])
    miss = ctx.get("market_missing") or {}
    if miss:
        parts.append("填值缺 %s" % "、".join("%s %d" % kv for kv in sorted(miss.items())))
    if sync.get("counts"):
        parts.append("TARGET_PRICE(ADJ) 同步還原 %s(ConsensusJoin v0105)" % json.dumps(sync["counts"], ensure_ascii=False))
    if len(parts) == 1:
        parts.append("沒有同步還原證據(market\\VRN2_TPAdjSync_latest.json)· 套件 v0178 的 ⑥f 會寫")
    return " · ".join(parts)


_KEY_FACT = re.compile(r"失敗 \d+|(?:擷取|填值) (?:RED|YELLOW|GREEN)|逾時 \d+ 秒|Traceback|致命錯")


def keep_facts(detail, n: int = 220) -> str:
    """v0123 步驟列內容截到 n 字 · 截掉的部分若有判斷要點(失敗 N · 擷取 / 填值 燈 · 逾時 · Traceback · 致命錯)→ 移到最前面「要點 … |」(負責方照整段判斷)。"""
    text = str(detail or "")
    if len(text) <= n:
        return text
    cut, lost = text[:n], []
    for m in _KEY_FACT.finditer(text):
        fact = m.group(0)
        if m.start() + len(fact) > n and fact not in cut and fact not in lost:
            lost.append(fact)
    return ("要點 %s | %s" % (" · ".join(lost[:6]), cut)) if lost else cut


def market_fetch_sec() -> int:
    """v0118 ⑤ 重抓 ⑥e 的擷取上限(秒):預設 5400 · VRN2_MARKET_FETCH_SEC 可調(v0119 起不抓 MOPS 財報 · 只剩價格 · 通常十幾分鐘)。"""
    try:
        return max(600, int(os.environ.get("VRN2_MARKET_FETCH_SEC") or 5400))
    except ValueError:
        return 5400


_E_TIMEOUT = re.compile(r"RoundAll 修正後 · 擷取 RED:逾時 (\d+) 秒")


def retire_last_error(v2) -> str:
    """v0117 上一輪的 last_error.txt 移到 last_error.before_<時間>.txt(不刪)· MarketFetch 只在失敗時寫它 → 不移開的話,這輪抓成功了舊錯誤還留著被當成這輪的。"""
    err = Path(v2) / "market" / "vdf" / "last_error.txt"
    if not err.is_file():
        return ""
    dst = err.with_name("last_error.before_%s.txt" % stamp())
    err.replace(dst)
    return dst.name


def last_error_digest(text: str) -> str:
    """v0117 last_error.txt → 錯誤訊息在前 · CMD 在後(代號清單縮成「N 檔」)· 以前 CMD 先佔掉 600 字 · 錯誤被截掉。"""
    rows = [l.strip() for l in str(text).splitlines() if l.strip()]
    cmd = next((l for l in rows if l.startswith("CMD:")), "")
    rest = [l for l in rows if not l.startswith("CMD:")][-6:]
    cmd = re.sub(r"--tickers (\S+)", lambda m: "--tickers (%d 檔)" % (m.group(1).count(",") + 1), cmd)
    return " | ".join(rest + ([cmd[:220]] if cmd else []))[:600]


def probe_modules(py: str, modules) -> dict:
    """在指定 Python 裡看套件在不在(版本或 None)。"""
    code = ("import importlib.util,json,sys\nout={}\nfor m in sys.argv[1:]:\n    v=None\n    try:\n        if importlib.util.find_spec(m):\n            mod=__import__(m); v=str(getattr(mod,'__version__','ok'))\n"
            "    except Exception as e:\n        v=None\n    out[m]=v\nprint(json.dumps(out))")
    try:
        r = subprocess.run([py, "-c", code] + list(modules), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
        return json.loads((r.stdout.strip().splitlines() or ["{}"])[-1])
    except Exception:  # noqa: BLE001
        return {m: None for m in modules}


def python_version(py: str) -> str:
    try:
        r = subprocess.run([py, "-c", "import sys;print(sys.version.split()[0])"], capture_output=True, text=True, timeout=60)
        return r.stdout.strip() or "?"
    except Exception:  # noqa: BLE001
        return "起不來"


# ===== 3. 位置 =====
def registry_root():
    """vrn2:// 註冊的處理器路徑(Windows HKCU)→ VIA 根。"""
    if os.name != "nt":
        return None
    try:
        import winreg  # noqa: WPS433
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\vrn2\shell\open\command") as key:
            value = winreg.QueryValue(key, "")
        paths = re.findall(r'"([^"]+\.py)"', value)
        for p in paths:
            for parent in Path(p).parents:
                if is_via_root(parent):
                    return parent
    except OSError:
        return None
    return None


def find_root(explicit=None) -> tuple:
    tried = []

    def ok(p, how):
        if not p:
            return None
        p = Path(p)
        tried.append("%s · %s · %s" % (how, p, "是 VIA 根" if is_via_root(p) else "不是"))
        return p if is_via_root(p) else None
    for p, how in ((explicit, "--root"), (os.environ.get("VRN2_ROOT"), "VRN2_ROOT"), (os.environ.get("VIA_ROOT"), "VIA_ROOT")):
        got = ok(p, how)
        if got:
            return got, tried
    for parent in Path(_SELF_FILE or __file__).resolve().parents:
        if is_via_root(parent):
            tried.append("本檔所在的倉 · %s" % parent)
            return parent, tried
    dl = downloads()
    if dl.is_dir():
        for ctx in sorted(dl.glob("VRN2_Closeout_v0*/VRN2_Runtime_Context.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            got = ok((jread(ctx, {}) or {}).get("root"), "啟動器記的 " + ctx.parent.name)
            if got:
                return got, tried
    got = ok(registry_root(), "vrn2:// 註冊")
    if got:
        return got, tried
    for base in (home() / "OneDrive" / "Documents", home() / "Documents", home(), home() / "OneDrive"):
        got = ok(base / "movies-dataset" / "VeritasIntelligenceAnalytics", "預設位置")
        if got:
            return got, tried
    return None, tried


def vrn2_python(root: Path, explicit=None) -> tuple:
    if explicit:
        return explicit, "--python"
    if os.environ.get("VRN2_PY"):
        return os.environ["VRN2_PY"], "VRN2_PY"
    cfg = jread(Path(root) / "functional modules" / "VRN2" / "VRN2_UIAction_Config.json", {}) if root else {}
    if cfg and cfg.get("python") and Path(cfg["python"]).is_file():
        return cfg["python"], "處理器設定檔(上一輪啟動器用的)"
    return sys.executable, "本行程"


def fetch_python_candidates() -> list:
    out = []
    if os.environ.get("VIA_FETCH_PY"):
        out.append(os.environ["VIA_FETCH_PY"])
    envs = home() / "envs"
    SKIPPED_ENVS.clear()
    for name in ["via_tw_fetch"] + (sorted(p.name for p in envs.iterdir() if p.is_dir() and p.name != "via_tw_fetch") if envs.is_dir() else []):
        if RETIRED_ENV.search(name):
            SKIPPED_ENVS.append(name)
            continue
        for rel in ("Scripts/python.exe", "bin/python"):
            cand = envs / name / rel
            if cand.is_file():
                out.append(str(cand))
    out.append(sys.executable)
    seen, res = set(), []
    for c in out:
        if c and c not in seen and Path(c).is_file():
            seen.add(c)
            res.append(c)
    return res


def find_fetch_python(need=FETCH_REQUIRED) -> tuple:
    """第一個裝齊 need 的 Python;都沒有 → (None, 各候選缺什麼)。"""
    report = []
    for py in fetch_python_candidates():
        got = probe_modules(py, need)
        missing = [m for m in need if not got.get(m)]
        report.append((py, missing))
        if not missing:
            return py, report
    return None, report


def bounds_fetch_python(state: dict, receipt: dict | None = None) -> tuple:
    """v0115 ⑥e / ⑥f 用同一個擷取 Python:② 挑到合 VDF 版本界線的 > 上一輪啟動器 ⑥e 收據記的(還在 · 匯入檢查齊)> 只看匯入的第一支。回 (python, 來源)。"""
    bp = state.get("bounds_python")
    if bp and Path(bp).is_file():
        return bp, "合 VDF 版本界線(② · 同 ⑥e)"
    fp = ((receipt or {}).get("market") or {}).get("fetch_python")
    fp = fp.get("python") if isinstance(fp, dict) else None
    if fp and Path(fp).is_file():
        got = probe_modules(fp, FETCH_REQUIRED)
        if all(got.get(m) for m in FETCH_REQUIRED):
            return fp, "上一輪 ⑥e 用的(合 VDF 版本界線)"
    if "fetch_python" in state:
        return state.get("fetch_python"), "只看匯入(②)"
    py, _ = find_fetch_python()
    return py, "只看匯入"


def runner_from_package(pkg):
    """v0102:⑥e 挑 Python 的工具(VRN2_MarketFetchRun)從套件的 runtime zip 取出 → TEMP(對清單雜湊 · 不對不用)。"""
    manifest = jread(Path(pkg) / RUNTIME_MANIFEST, {}) or {}
    want = {e.get("path"): e.get("sha256") for e in manifest.get("files") or []}.get(MARKET_RUNNER)
    try:
        with zipfile.ZipFile(Path(pkg) / RUNTIME_ZIP) as z:
            data = z.read(MARKET_RUNNER)
    except (OSError, KeyError, zipfile.BadZipFile):
        return None
    if not want or hashlib.sha256(data).hexdigest() != want:
        return None
    folder = Path(tempfile.mkdtemp(prefix="vrn2_roundall_mr_"))
    (folder / MARKET_RUNNER).write_bytes(data)
    return folder / MARKET_RUNNER


def pick_fetch_python(pkg, vpy: str, tool, preferred=None) -> dict:
    """v0102:哪個 Python 通過 VDF 引擎自己的套件檢查(同模組 · 同界線 · 3.11+)→ {python, fill_python, requirements, candidates, why}。不裝任何東西。"""
    runner = runner_from_package(pkg) if pkg else None
    if not runner:
        return {"python": None, "why": "套件 runtime 裡沒有 %s(或雜湊不對)" % MARKET_RUNNER, "candidates": [], "requirements": []}
    cmd = [vpy, "-X", "utf8", str(runner), "--tool", str(tool)] + (["--python", str(preferred)] if preferred else []) + ["--pick-python"]
    try:
        done = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
        return json.loads((done.stdout.strip().splitlines() or ["{}"])[-1])
    except Exception as error:  # noqa: BLE001
        return {"python": None, "why": "%s: %s" % (type(error).__name__, str(error)[:160]), "candidates": [], "requirements": []}
    finally:
        shutil.rmtree(str(runner.parent), ignore_errors=True)


def vcgc_fetch_commands(bounds=None) -> list:
    """交 VCGC 建 via_tw_fetch 的指令(cmd 與 PowerShell 各一組 · 界線加引號)。"""
    pins = " ".join('"%s"' % b for b in (bounds or VDF_BOUNDS))
    return ['cmd        : python -m venv "%USERPROFILE%\\envs\\via_tw_fetch"',
            'cmd        : "%USERPROFILE%\\envs\\via_tw_fetch\\Scripts\\python.exe" -m pip install ' + pins,
            'PowerShell : python -m venv "$env:USERPROFILE\\envs\\via_tw_fetch"',
            'PowerShell : & "$env:USERPROFILE\\envs\\via_tw_fetch\\Scripts\\python.exe" -m pip install ' + pins]


# ===== 4. ① 套件 =====
def _manifest_check(folder: Path, manifest: dict) -> list:
    bad = []
    for e in manifest.get("files") or []:
        p = Path(folder) / e["path"]
        if not p.is_file() or sha256_file(p) != e["sha256"]:
            bad.append(e["path"])
    return bad


def install_package(zip_path: Path, want: str, pkg: Path, release_json=None) -> dict:
    """核對 zip 雜湊 → 解到暫存 → 逐檔核對 PACKAGE_SHA256.json → 本機套件夾不同就改名備份 → 換上。回 {lamp, detail, pkg}。"""
    got, err = read_sha(zip_path)
    if got is None:
        raise PermissionError("讀不到 %s(%s)" % (zip_path, err))
    if want and got != want:
        return {"lamp": "RED", "detail": "套件 zip SHA-256 %s ≠ 應為 %s · 不使用" % (got[:12], want[:12])}
    stage = Path(tempfile.mkdtemp(prefix="vrn2_roundall_pkg_"))
    with zipfile.ZipFile(zip_path) as z:
        for member in z.namelist():
            if member.endswith("/") or ".." in Path(member).parts or Path(member).is_absolute():
                continue
            rel = Path(*Path(member).parts[1:]) if len(Path(member).parts) > 1 else Path(member)
            target = stage / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(member))
    manifest = jread(stage / "PACKAGE_SHA256.json", {}) or {}
    bad = _manifest_check(stage, manifest)
    if bad or not manifest:
        return {"lamp": "RED", "detail": "套件解壓後逐檔核對不符:%s" % (", ".join(bad[:5]) or "沒有 PACKAGE_SHA256.json")}
    pkg = Path(pkg)
    backup = ""
    if pkg.is_dir():
        same = not _manifest_check(pkg, manifest)
        if same:
            shutil.rmtree(stage, ignore_errors=True)
            note = _copy_extras(pkg, zip_path, release_json)
            return {"lamp": "GREEN", "detail": "本機已是 %s(%d 檔逐檔相符)· %s%s" % (PACKAGE, len(manifest["files"]), pkg, note), "pkg": str(pkg)}
        backup = str(pkg) + ".bak_" + stamp()
        pkg.rename(backup)
    pkg.parent.mkdir(parents=True, exist_ok=True)
    _place(stage, pkg)
    note = _copy_extras(pkg, zip_path, release_json)
    return {"lamp": "GREEN", "detail": "套件就位 %s(SHA-256 %s · %d 檔逐檔相符)%s%s" % (pkg, got[:12], len(manifest["files"]), (" · 舊套件夾改名備份 → " + backup) if backup else "", note), "pkg": str(pkg)}


def _place(stage: Path, pkg: Path) -> None:
    """v0106:不把暫存夾整個搬過去 —— Python 3.13 在 Windows 建的暫存夾(tempfile.mkdtemp)只給擁有者權限,搬過去權限跟著走;某次用系統管理員
    身分跑過,擁有者就是 Administrators,平常身分讀不到(桌機 icacls:Access is denied)。在目的地正常建資料夾(繼承上一層權限)· 逐檔複製內容 · 刪暫存。"""
    Path(pkg).mkdir(parents=True, exist_ok=False)
    for src in sorted(Path(stage).rglob("*")):
        dst = Path(pkg) / src.relative_to(stage)
        if src.is_dir():
            dst.mkdir(parents=True, exist_ok=True)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(str(src), str(dst))                            # 只複製內容(權限照目的地繼承)
    shutil.rmtree(str(stage), ignore_errors=True)


def _copy_extras(pkg: Path, zip_path, release_json) -> str:
    """v0105:zip / 發行清單副本放進套件夾(方便下次本機核對)· 寫不進去(被鎖)只記一句,不算失敗。"""
    skipped = []
    for extra in (zip_path, release_json):
        if extra and Path(extra).is_file() and Path(extra).resolve() != (Path(pkg) / Path(extra).name).resolve():
            try:
                shutil.copyfile(str(extra), str(Path(pkg) / Path(extra).name))      # v0106 只複製內容(權限照套件夾繼承)
            except OSError as error:
                skipped.append("%s(%s)" % (Path(extra).name, type(error).__name__))
    return (" · 副本沒放進套件夾:" + "、".join(skipped)) if skipped else ""


def git_fetch_release(root: Path, branch: str, work: Path) -> tuple:
    """git archive 發行夾的 zip + 發行清單(分支 → main)。回 (zip, json, 來源說明) 或 (None, None, 原因)。"""
    try:
        top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=60).stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, None, "找不到 git(%s)" % type(error).__name__
    if not top:
        return None, None, "%s 不是 git 倉" % root
    for b in (branch, "main"):
        for wait in (0, 2, 4, 8, 16):
            if wait:
                time.sleep(wait)
            r = subprocess.run(["git", "-C", top, "fetch", "-q", "origin", b], capture_output=True, text=True, timeout=600)
            if r.returncode == 0:
                break
        out = work / ("release_%s.zip" % re.sub(r"\W", "_", b))
        r = subprocess.run(["git", "-C", top, "archive", "--format=zip", "-o", str(out), "origin/%s:%s" % (b, RELEASE_REL), PACKAGE + ".zip", RELEASE_JSON], capture_output=True, text=True, timeout=600)
        if r.returncode == 0 and out.is_file():
            folder = work / ("release_" + re.sub(r"\W", "_", b))
            with zipfile.ZipFile(out) as z:
                z.extractall(folder)
            return folder / (PACKAGE + ".zip"), folder / RELEASE_JSON, "GitHub %s" % b
    return None, None, "讀不到 GitHub 分支 %s 或 main 的 %s(網路 / git)" % (branch, RELEASE_REL)


def step_package(root: Path, args) -> Path | None:
    pkg = Path(args.package or os.environ.get("VRN2_PACKAGE") or (downloads() / PACKAGE))
    local_zip = pkg / (PACKAGE + ".zip")
    got, err = read_sha(local_zip) if local_zip.is_file() else (None, "")
    if err:                                                                # v0105:讀不到(被鎖 / 權限)→ 證據 → 改從 GitHub 取
        ev = lock_evidence(local_zip, root)
        say("GRAY", "① 套件 zip 讀不到(改從 GitHub 取)", "%s · %s · 證據:%s" % (local_zip, err, ev),
            "有別的程式佔著這個檔(防毒掃描 / 另一個 VRN-2 視窗 / 檔案總管預覽)或權限不對;不影響這輪(改從 GitHub 取)")
    manifest, bad = {}, ["(沒讀)"]
    if got == PACKAGE_SHA256:
        try:
            with zipfile.ZipFile(local_zip) as z:
                name = next((n for n in z.namelist() if n.endswith("PACKAGE_SHA256.json")), None)
                if name:
                    manifest = json.loads(z.read(name).decode("utf-8"))
            bad = _manifest_check(pkg, manifest) if manifest else ["PACKAGE_SHA256.json"]
        except OSError as error:
            got, bad = None, ["%s: %s" % (type(error).__name__, error)]
            say("GRAY", "① 套件 zip 讀不到(改從 GitHub 取)", "%s · %s · 證據:%s" % (local_zip, bad[0], lock_evidence(local_zip, root)))
    if got == PACKAGE_SHA256:
        if not bad:
            say("GREEN", "① 套件", "本機已是 %s(SHA-256 %s · %d 檔逐檔相符)· %s" % (PACKAGE, PACKAGE_SHA256[:12], len(manifest.get("files") or []), pkg))
            return pkg
        info("本機套件夾有 %d 個檔與已驗證的 zip 不同或不在(%s)→ 從這份 zip 重新解壓" % (len(bad), ", ".join(bad[:3])))
        copy = Path(tempfile.mkdtemp(prefix="vrn2_roundall_zip_")) / local_zip.name
        shutil.copy2(str(local_zip), str(copy))
        return _install_with_fallback(copy, pkg / RELEASE_JSON if (pkg / RELEASE_JSON).is_file() else None, pkg, "")
    if args.offline:
        say("RED", "① 套件", "--offline 但本機沒有雜湊相符的 %s.zip(%s)" % (PACKAGE, local_zip), "拿掉 --offline 讓它從 GitHub 取,或把發行夾的 zip 放到 %s" % pkg)
        return None
    if not root:
        say("RED", "① 套件", "沒有 VIA 根 · 無法用 git 取套件", "加 --root <…\\movies-dataset\\VeritasIntelligenceAnalytics>")
        return None
    work = Path(tempfile.mkdtemp(prefix="vrn2_roundall_rel_"))
    z, rj, how = git_fetch_release(root, args.branch, work)
    if not z:
        say("RED", "① 套件", how, "確認網路 / git;或手動下載 %s/%s.zip 解壓到 %s" % (RELEASE_REL, PACKAGE, pkg))
        return None
    return _install_with_fallback(z, rj, pkg, how)


def _alt_folders(pkg: Path) -> list:
    """v0107:<套件>_<時間> 新夾(新的先 · 不含 .bak_ 備份)。"""
    try:
        return sorted((p for p in Path(pkg).parent.glob(Path(pkg).name + "_*") if p.is_dir() and re.fullmatch(r"\d{8}_\d{6}", p.name[len(Path(pkg).name) + 1:])), key=_mtime, reverse=True)
    except OSError:
        return []


def find_package(args) -> Path | None:
    """v0107 略過取套件時用哪個套件夾:--package / VRN2_PACKAGE / Downloads\\<套件> / Downloads\\<套件>_<時間>(新的先)裡第一個讀得到啟動器的。"""
    first = [Path(x) for x in (args.package, os.environ.get("VRN2_PACKAGE")) if x]
    base = downloads() / PACKAGE
    for cand in first + [base] + _alt_folders(base):
        try:
            with (cand / LAUNCHER).open("rb") as fh:
                fh.read(1)
            return cand
        except OSError:
            continue
    return None


def _install_with_fallback(z: Path, rj, pkg: Path, how: str):
    """v0105:裝進原套件夾;原夾用不了(檔被鎖 / 權限 · 改名失敗)→ 裝到新夾 <套件>_<時間>(原夾不動)。"""
    try:
        r = install_package(z, PACKAGE_SHA256, pkg, rj)
    except OSError as error:
        for old in _alt_folders(pkg):                                         # v0107 先沿用既有的 <套件>_<時間>(逐檔相符就直接用)
            try:
                r = install_package(z, PACKAGE_SHA256, old, rj)
            except OSError:
                continue
            if r["lamp"] == "GREEN":
                r["detail"] += " · 原套件夾 %s 用不了(%s)→ 沿用 %s" % (pkg, type(error).__name__, old.name)
                say(r["lamp"], "① 套件", r["detail"] + ((" · 來源 " + how) if how else ""))
                return Path(r["pkg"])
        alt = Path(pkg).with_name(Path(pkg).name + "_" + stamp())
        info("① 套件夾 %s 用不了(%s: %s)→ 改裝到新夾 %s(原夾不動)" % (pkg, type(error).__name__, str(error)[:160], alt))
        r = install_package(z, PACKAGE_SHA256, alt, rj)
        r["detail"] += " · 原套件夾 %s 用不了(%s)→ 用新夾" % (pkg, type(error).__name__)
    say(r["lamp"], "① 套件", r["detail"] + ((" · 來源 " + how) if how else ""))
    return Path(r["pkg"]) if r["lamp"] == "GREEN" and r.get("pkg") else None


# ===== 5. ② 診斷 =====
def step_preflight(root: Path, pkg, vpy: str, vpy_how: str, args) -> dict:
    state = {}
    v2 = Path(root) / "VIA_Reports" / "vrn2" if root else None
    say("GREEN", "② VRN-2 Python", "%s(%s · %s)" % (vpy, vpy_how, python_version(vpy)))
    got = probe_modules(vpy, VRN2_REQUIRED + VRN2_OPTIONAL)
    miss = [m for m in VRN2_REQUIRED if not got.get(m)]
    opt = [m for m in VRN2_OPTIONAL if not got.get(m)]
    say("YELLOW" if miss else "GREEN", "② VRN-2 套件", "必裝 %s%s · 選裝缺 %s" % ("全在" if not miss else "缺 " + ", ".join(miss), "" if miss else "", ", ".join(opt) or "無"),
        "啟動器 v0178 ③ 只檢查 · 缺的經 VCGC 安裝閘(CGC_MDL056_InstallGate)裝 · 仍缺 → 交 VCGC:via-install %s(VRN-2 不 pip)" % " ".join(miss) if miss else "")
    fpy, report = find_fetch_python()
    state["fetch_python"] = fpy
    if SKIPPED_ENVS:
        info("擷取 Python 不用退役 / 備份的環境:%s" % "、".join(SKIPPED_ENVS))
    if fpy:
        say("GREEN", "② 擷取 Python(⑥e / ⑥f)", "%s · %s 全在" % (fpy, " / ".join(FETCH_REQUIRED)))
    else:
        say("YELLOW", "② 擷取 Python(⑥e / ⑥f)", "沒有裝齊 %s 的 Python(看過 %s)" % (" / ".join(FETCH_REQUIRED), " ; ".join("%s 缺 %s" % (Path(p).parent.parent.name or p, ",".join(m)) for p, m in report)[:300]),
            "TWSE / TPEX / Yahoo 與 FactSet 共識會黃。交 VCGC 建環境:\n         " + "\n         ".join(VCGC_FETCH_ENV))
    if root:
        shared = Path(root) / "functional modules" / "VRN"
        tools = sorted(shared.glob("VRN2_MarketFetch_v[0-9][0-9][0-9][0-9].py"), key=lambda p: int(re.search(r"_v(\d{4})", p.name).group(1))) if shared.is_dir() else []
        eng = sorted((shared / "_vdf_fetch").glob("VDF_TW_*.py"), key=lambda p: int((re.search(r"_v(\d+)", p.name) or re.search(r"(\d+)", "0")).group(1))) if (shared / "_vdf_fetch").is_dir() else []
        state["market_tool"] = str(tools[-1]) if tools else ""
        if tools and pkg:
            picked = pick_fetch_python(pkg, vpy, tools[-1], fpy)
            state["bounds_python"] = picked.get("python")
            bounds = [r[1] for r in picked.get("requirements") or []] or list(VDF_BOUNDS)
            if picked.get("python"):
                say("GREEN", "② 擷取 Python · VDF 版本界線(⑥e)", "%s · 合 %s(%s)" % (picked["python"], " ".join(bounds), picked.get("requirements_from", "")))
            else:
                say("YELLOW", "② 擷取 Python · VDF 版本界線(⑥e)", "沒有合 %s 的 Python:%s" % (" ".join(bounds), str(picked.get("why", ""))[:500]),
                    "⑥e 會黃(不啟動 VDF 引擎 · 免得它自己 pip);填值照用現有 Parquet。交 VCGC 建 via_tw_fetch(VRN-2 不裝):\n         " + "\n         ".join(vcgc_fetch_commands(bounds)))
        say("GREEN" if tools and eng else "YELLOW", "② 共用市場擷取工具", ("%s · VDF 引擎 %s" % (tools[-1].name, " / ".join(p.name for p in eng))) if tools and eng else "共用夾 %s 沒有 %s" % (shared, "VRN2_MarketFetch_v*.py" if not tools else "_vdf_fetch\\VDF_TW_*.py"),
            "" if tools and eng else "⑥e 會灰 → 先在倉裡 git pull(共用夾的桌機線工具),或用桌機線自己的啟動器抓市場資料")
        lock = v2 / "VRN2_Launcher.lock"
        if lock.is_file():
            pid = int((jread(lock, {}) or {}).get("pid") or 0)
            alive = pid_alive(pid)
            state["lock_alive"] = alive
            say("RED" if alive else "YELLOW", "② 啟動器鎖", "%s · PID %s %s" % (lock, pid, "還在跑" if alive else "已不在(過期鎖)"),
                "另一個 VRN-2 啟動器正在跑:等它結束再跑本檔(不要硬跑)" if alive else "⑤ 自動修會清掉(啟動器自己也會)")
        else:
            say("GREEN", "② 啟動器鎖", "沒有其他啟動器在跑")
        cfg = jread(v2 / "VRN2_Output_Config.json", {}) or {}
        out_dir = cfg.get("output_dir") or os.environ.get("VRN2_OUTPUT_DIR") or ""
        if out_dir:
            try:
                Path(out_dir).mkdir(parents=True, exist_ok=True)
                probe = Path(out_dir) / (".vrn2_write_test_%d" % os.getpid())
                probe.write_text("x", encoding="utf-8")
                probe.unlink()
                say("GREEN", "② 輸出檔案夾(長線 Parquet 庫)", "%s · 可寫" % out_dir)
            except OSError as error:
                say("RED", "② 輸出檔案夾(長線 Parquet 庫)", "%s 寫不進去(%s)" % (out_dir, type(error).__name__), "Workbench 左欄「換輸出夾…」選一個可寫的夾")
        else:
            say("GRAY", "② 輸出檔案夾(長線 Parquet 庫)", "還沒選 · 輸出留在 VIA_Reports\\vrn2\\output", "Workbench 左欄「選擇輸出夾…」或 $env:VRN2_OUTPUT_DIR")
        src = args.source or os.environ.get("VRN2_SOURCE") or (jread(v2 / "VRN2_Input_latest.json", {}) or {}).get("source_dir") or ""
        if src and Path(src).is_dir():
            n_pdf = sum(1 for _ in Path(src).rglob("*.pdf"))
            say("GREEN" if n_pdf else "YELLOW", "② 來源夾", "%s · PDF %d 份" % (src, n_pdf))
        elif src:
            say("RED", "② 來源夾", "%s 不存在" % src, "--source <報告夾> 或 Workbench「選擇檔案夾…」")
        else:
            say("GRAY", "② 來源夾", "沒指定 · 啟動器用上一輪 / VRN2_SSOT 的來源夾")
        for label, folder in (("VIA 根", Path(root)), ("TEMP", Path(tempfile.gettempdir()))):
            try:
                free = shutil.disk_usage(str(folder)).free / 1e9
                say("GREEN" if free >= 2 else "YELLOW", "② 磁碟 · " + label, "可用 %.1f GB" % free, "" if free >= 2 else "清出 ≥ 2 GB(OCR / 快取 / 增量庫要空間)")
            except OSError:
                pass
        if "onedrive" in str(root).lower():
            info("VIA 根在 OneDrive 同步夾:檔案 I/O 慢(v0145 輸出冊 969 秒有一部分是它)· 跑的時候可暫停 OneDrive 同步")
    try:
        import psutil  # noqa: WPS433
        busy = psutil.cpu_percent(interval=1.0)
        say("YELLOW" if busy > 60 else "GREEN", "② CPU", "忙碌 %.0f%%" % busy, "別的程式佔 CPU → 啟動器只能降路數(v0145 就是 87.5%% → 1 路)· 先關掉再跑" if busy > 60 else "")
    except Exception:  # noqa: BLE001
        pass
    git = shutil.which("git")
    say("GREEN" if git else "YELLOW", "② git", git or "找不到 git", "" if git else "取套件 / 上船要 git")
    return state


# ===== 6. ③ 自測 =====
def step_selftest(pkg: Path, vpy: str, timeout_scale: float = 1.0) -> list:
    out = []
    manifest = jread(Path(pkg) / RUNTIME_MANIFEST, {}) or {}
    rt = Path(tempfile.mkdtemp(prefix="vrn2_roundall_rt_"))
    try:
        with zipfile.ZipFile(Path(pkg) / RUNTIME_ZIP) as z:
            z.extractall(rt)
    except (OSError, zipfile.BadZipFile) as error:
        say("RED", "③ 自測 · runtime zip", "解不開 %s(%s)" % (RUNTIME_ZIP, type(error).__name__))
        return out
    bad = _manifest_check(rt, manifest)
    say("RED" if bad else "GREEN", "③ 自測 · runtime 解壓", "%d 檔%s" % (len(manifest.get("files") or []), (" · 不符 " + ", ".join(bad[:5])) if bad else " 逐檔相符"))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", VRN2_UIACTION_DRY="1")
    for name, limit in SELFTESTS:
        path = rt / name
        if not path.is_file():
            say("RED", "③ 自測 · " + name, "runtime 裡沒有")
            continue
        t0 = time.time()
        rc, lines = run_stream([vpy, "-X", "utf8", str(path), "--selftest"], cwd=rt, env=env, timeout=int(limit * timeout_scale), quiet=True)
        fails = [l for l in lines if l.lstrip().startswith(("[FAIL]", "  [FAIL]")) or "Traceback" in l]
        tail = next((l for l in reversed(lines) if "--selftest" in l or l.startswith("[PASS]") or l.startswith("[FAIL]")), lines[-1] if lines else "")
        lamp = "GREEN" if rc == 0 and not fails else "RED"
        row = say(lamp, "③ 自測 · " + name, "%s · %.0f 秒%s" % (tail.strip()[:160], time.time() - t0, (" · " + " | ".join(f.strip()[:120] for f in fails[:3])) if fails else ""))
        if lamp == "RED":
            for l in lines[-15:]:
                print("       " + l[:300])
        out.append(row)
    t0 = time.time()
    rc, lines = run_stream([vpy, "-X", "utf8", str(Path(pkg) / LAUNCHER), "--selftest"], cwd=pkg, env=env, timeout=int(900 * timeout_scale), quiet=True)
    passes = [l for l in lines if l.startswith("[PASS] v01")]
    row = say("GREEN" if rc == 0 and len(passes) >= 5 else "RED", "③ 自測 · " + LAUNCHER, "PASS %d 段 · %.0f 秒%s" % (len(passes), time.time() - t0, "" if rc == 0 else " · " + (lines[-1] if lines else "")[:200]))
    if row["lamp"] == "RED":
        for l in lines[-15:]:
            print("       " + l[:300])
    out.append(row)
    shutil.rmtree(rt, ignore_errors=True)
    return out


# ===== 7. ④ 跑 =====
# ===== v0116 ①b 本行程點 VIA 加速器 =====
ACCEL_BRIDGE = "VIA_ExecutionBridge_v0103.py"
TOOL_LOCK_REL = Path("supportive modules") / "registry" / "VIA_ToolVersion_Lock_v0100.json"


def step_accel(root, pkg) -> dict:
    """v0116 RoundAll 本行程也點 VIA 加速器:套件裡的 VIA_ExecutionBridge_v0103(核對 VIA 工具鎖冊 · 跟啟動器同一支)→ 鎖版加速器把執行緒預算寫進環境 ·
    之後的子行程照繼承。只讀鎖冊、不改。沒有套件 / 鎖冊 / 這支 Python 缺套件 → 灰(照跑 · 啟動器自己會點);鎖冊對不上 → 黃(收尾頁 VCGC)。"""
    step = "①b VIA 加速器"
    if os.environ.get("VRN2_NO_ACCEL") == "1":
        return say("GRAY", step, "VRN2_NO_ACCEL=1 · 這輪 RoundAll 本行程不點(啟動器自己照點)")
    bridge = Path(pkg) / ACCEL_BRIDGE if pkg else None
    if not root or bridge is None or not bridge.is_file():
        return say("GRAY", step, "沒有套件裡的 %s(這輪沒取套件)· 不點 · 照跑(啟動器自己會點)" % ACCEL_BRIDGE)
    if not (Path(root) / TOOL_LOCK_REL).is_file():
        return say("GRAY", step, "VIA 工具鎖冊不在(%s)· 不點 · 照跑" % TOOL_LOCK_REL.as_posix())
    try:
        spec = importlib.util.spec_from_file_location("vrn2_roundall_execution_bridge", bridge)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        state = module.activate(Path(root))
    except (ValueError, RuntimeError, KeyError) as error:                   # 鎖冊內容 / 加速器跟鎖冊對不上
        return say("YELLOW", step, "沒點亮 · 鎖冊對不上(%s: %s)· 照跑" % (type(error).__name__, str(error)[:300]),
                   "VIA 工具鎖冊與加速器是 VCGC 管的 → 交 VCGC 對鎖冊(VRN-2 不改鎖冊 · 不換工具)")
    except Exception as error:  # noqa: BLE001
        return say("GRAY", step, "沒點亮(%s: %s)· 照跑(啟動器用 VRN-2 Python 自己會點)" % (type(error).__name__, str(error)[:300]))
    modes = " · ".join("%s=%s" % (k, (v or {}).get("mode")) for k, v in sorted((state.get("verification") or {}).items()))
    applied = state.get("applied") or {}
    return say("GREEN", step, "%s · 鎖冊 %s · 執行緒 %s · 子行程照繼承" % (Path(str(state.get("accelerator") or "?")).name, modes or "—",
                                                               applied.get("VIA_ACCEL_ACTIVE_THREADS") or applied.get("OMP_NUM_THREADS") or "?"))


def runtime_collisions(pkg, root) -> list:
    """v0134 ④ 前:套件 runtime 清單裡的檔 · VIA 的 functional modules\\VRN2 已有同名但內容不同 → 啟動器只增不覆寫會拒裝(桌機 v0177 就是 VerbatimVerifier v0106)。"""
    man = jread(Path(pkg) / RUNTIME_MANIFEST, {}) if pkg else {}
    folder = Path(root) / "functional modules" / "VRN2" if root else None
    out = []
    for e in (man or {}).get("files") or []:
        name = str(e.get("path") or "")
        p = folder / name if folder and name else None
        if p is None or not p.is_file():
            continue
        try:
            if sha256_file(p) != e.get("sha256"):
                out.append(name)
        except OSError:
            continue
    return out


def step_run(pkg: Path, root: Path, vpy: str, state: dict, args) -> int:
    hit = runtime_collisions(pkg, root)                                   # v0134 先比 · 不讓啟動器 2 秒就拒裝
    if hit:
        say("RED", "④ 套件與現役夾同名不同內容", "套件 runtime 有 %d 個檔跟 functional modules\\VRN2 同名但內容不同(%s)· 啟動器只增不覆寫 → 會拒裝 · 這輪不跑啟動器"
            % (len(hit), "、".join(hit[:4]) + (" …" if len(hit) > 4 else "")),
            "現役夾那支不動(常見:啟動器 ④ 加速器注入的副本)· 把貼回包給 AI → 出新版號的套件(不覆寫)")
        return 1
    if state.get("lock_alive"):
        say("RED", "④ 跑啟動器", "另一個 VRN-2 啟動器還在跑 · 本輪不跑", "等它結束(或關掉那個視窗)再執行本檔")
        return 1
    lk = vdf_lock_state(Path(root) / "VIA_Reports" / "vrn2")                  # v0117 ⑥e 擷取鎖過期 → 先移開(不然 ⑥e 每次都被擋)
    if lk.get("exists") and lk.get("stale"):
        try:
            say("GREEN", "④ ⑥e 擷取鎖", "過期 · %s · 鎖時間 %s → 移到 %s(不刪)" % (lk["why"], lk["at"], clear_vdf_lock(lk)))
        except OSError as error:
            say("YELLOW", "④ ⑥e 擷取鎖", "過期但移不開(%s)· %s" % (type(error).__name__, lk["path"]), "關掉佔用它的程式(防毒 / 同步)後再跑")
    elif lk.get("exists"):
        say("YELLOW", "④ ⑥e 擷取鎖", "%s · 鎖時間 %s · 不動 · 這輪 ⑥e 會被它擋" % (lk["why"], lk["at"]), "另一個 VDF 擷取還在跑 → 等它跑完(或確認它停了)再跑")
    if not (lk.get("exists") and not lk.get("stale")):
        try:
            old_err = retire_last_error(Path(root) / "VIA_Reports" / "vrn2")
            if old_err:
                info("④ 上一輪的 ⑥e last_error.txt 移到 %s(這輪 ⑥e 失敗才會再寫)" % old_err)
        except OSError as error:
            info("④ last_error.txt 移不開(%s)· 照跑" % type(error).__name__)
    try:
        moved = quarantine_mops_financial(Path(root) / "VIA_Reports" / "vrn2")   # v0119 不用 MOPS(啟動器 v0178 也會做 · 先做不衝突)
        if moved:
            say("GREEN", "④ 不用 MOPS", "已落盤的 MOPS 財報移到 market\\vdf\\%s(不刪 · ⑬b 不再用它)" % moved)
    except OSError as error:
        say("YELLOW", "④ 不用 MOPS", "MOPS 財報移不開(%s)· 啟動器 v0178 會再移一次" % type(error).__name__)
    cmd = [vpy, "-X", "utf8", str(Path(pkg) / LAUNCHER)]
    src = args.source or os.environ.get("VRN2_SOURCE") or ""
    if src:
        cmd += ["--source", src]
    if args.no_open:
        cmd += ["--no-open"]
    cmd += launcher_args(args.launcher_args)                                # v0116 去外圍引號
    env = dict(os.environ)
    if not args.ship:
        env["VIA_VRN2_NO_PUSH"] = "1"
    run_py, run_how = bounds_fetch_python(state, None)                      # v0115 ⑥e / ⑥f 同一個擷取 Python
    if run_py and not env.get("VIA_FETCH_PY"):
        env["VIA_FETCH_PY"] = run_py
        info("④ 擷取 Python(⑥e / ⑥f)%s · %s" % (run_py, run_how))
    if root:
        env.setdefault("VRN2_ROOT", str(root))
    info("④ " + " ".join('"%s"' % c if " " in str(c) else str(c) for c in cmd) + ("(不上船)" if not args.ship else "(會上船)"))
    t0 = time.time()
    rc, lines = run_stream(cmd, cwd=pkg, env=env, timeout=int(args.run_timeout), prefix="  ", on_line=launcher_progress)
    nxt = next((l for l in reversed(lines) if l.startswith("NEXT:")), "")
    red = next((l.strip() for l in reversed(lines) if "[RED]" in l), "") if not nxt else ""   # v0134 沒有 NEXT 行 → 原因多半在最後一行 [RED]
    say({0: "GREEN", 2: "YELLOW"}.get(rc, "RED"), "④ 跑啟動器 " + LAUNCHER, "rc %s · %.0f 秒 · %s" % (rc, time.time() - t0, nxt[:200] or ("(沒有 NEXT 行)" + (" · 最後一行 " + red[:220] if red else ""))))
    return rc


# ===== 8. ⑤ 自動修 =====
def _mtime(p: Path) -> float:
    try:
        return Path(p).stat().st_mtime
    except OSError:
        return 0.0


def _latest_in(folder: Path, pattern: str):
    hits = sorted(Path(folder).glob(pattern), key=lambda p: int(re.search(r"_v(\d{4})", p.name).group(1))) if Path(folder).is_dir() else []
    return hits[-1] if hits else None


def consensus_snapshot_on_disk(v2) -> str:
    """v0126 碟上最新共識快照的 ASOF(consensus/factset_yfinance_consensus_matrix.csv 列上最大台北日 · 只讀);沒有 / 讀不出列 → ""。"""
    import csv as _csv
    p = Path(v2) / "consensus" / "factset_yfinance_consensus_matrix.csv"
    if not p.is_file():
        return ""
    days = []
    try:
        with p.open("r", encoding="utf-8-sig", newline="") as fh:
            for r in _csv.DictReader(fh):
                if not str(r.get("code") or "").strip():
                    continue
                m = re.match(r"(\d{4})-(\d{2})-(\d{2})[T ](\d{2})", str(r.get("fetched_at_utc") or ""))
                if m:
                    tw = _dt.datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))) + _dt.timedelta(hours=8)
                    days.append(tw.date().isoformat())
                else:
                    days.append("")
    except (OSError, _csv.Error, UnicodeError):
        return ""
    return (max(days) or _dt.date.fromtimestamp(p.stat().st_mtime).isoformat()) if days else ""


HISTORY_CHAIN = ("VRN2_HistoryAlign_v0103.py", "VRN2_HistoryAlign_v0102.py", "VRN2_HistoryAlign_v0101.py", "VRN2_HistoryAlign_v0100.py")   # v0128 F1
WORKBENCH_CHAIN = ("VRN2_Workbench_v0111.py", "VRN2_Workbench_v0110.py", "VRN2_Workbench_v0109.py", "VRN2_Workbench_v0108.py", "VRN2_Workbench_v0107.py")   # v0134 v0111 · v0133 v0110 · v0131 v0109 → v0108 → v0107(只增不覆寫補放)
UPSIDE_NEW = "UPSIDE_ADJ"
WB_MARK = 'id="wb111-tpl"'                                                   # v0131 頁面不是 v0109 後處理過的 → 重渲染


def history_parquet_due(v2) -> str:
    """v0128 F1:歷史對齊收據裡沒寫成的 Parquet 冊名(逗號分隔);都寫了 / 沒收據 → ""。"""
    w = (jread(Path(v2) / "VRN2_HistoryAlign_latest.json", {}) or {}).get("written") or {}
    return ",".join(n for n in ("FinancialAligned", "Deleted") if isinstance(w.get(n), dict) and str(w[n].get("parquet", "")).startswith("(沒寫"))


def history_parquet_why(v2) -> str:
    """v0128 收據寫的沒寫原因(照實 · 例 ArrowInvalid = 同欄混型 · ImportError = 這支 Python 的 pyarrow 載不起來)。"""
    w = (jread(Path(v2) / "VRN2_HistoryAlign_latest.json", {}) or {}).get("written") or {}
    why = sorted({str(x.get("parquet", "")).split(")", 1)[0].strip("(").replace("沒寫:", "") for x in w.values() if isinstance(x, dict) and str(x.get("parquet", "")).startswith("(沒寫")})
    return " / ".join(w2 + ("(同欄混型)" if w2 == "ArrowInvalid" else "(這支 Python 的 pyarrow 載不起來)" if w2 == "ImportError" else "") for w2 in why if w2)


def upside_column_due(v2) -> bool:
    """v0128 F2:Combined 冊有列但第一列沒有 UPSIDE_ADJ(ConsensusJoin v0107 之前組的)。"""
    comb = jread(Path(v2) / "output" / "VRN2_Combined_latest.json", None)
    return isinstance(comb, list) and bool(comb) and isinstance(comb[0], dict) and UPSIDE_NEW not in comb[0]


def workbench_due(v2) -> bool:
    """v0128 F3:Workbench 頁不是 v0107 後處理過的(沒有 wb107-css)。"""
    wb = Path(v2) / "VRN2_Workbench_latest.html"
    try:
        return wb.is_file() and WB_MARK not in wb.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return False


def install_chain(pkg, root, names) -> tuple:
    """v0128 套件 runtime 的一串成員只增不覆寫地放進 functional modules\\VRN2;回 (補放了哪些, 沒放的原因)。沒套件 → ([], [])。"""
    if not pkg or not (Path(pkg) / RUNTIME_ZIP).is_file():
        return [], []
    put, refused = [], []
    for name in names:
        try:
            got, why = install_runtime_member(pkg, root, name)
        except (OSError, KeyError, zipfile.BadZipFile) as error:
            got, why = None, "%s: %s" % (type(error).__name__, str(error)[:80])
        if got is None:
            refused.append(why)
        elif why == "補放":
            put.append(name)
    return put, refused


LEAD_MARK = re.compile("^[\\s\u00b7\u2022\u2023\u2043\u2219\u25a0-\u25ff\u2600-\u27bf\u2190-\u21ff\u30fb\uff0d\\-\\*\\+>~=#\u203b\U0001F300-\U0001FAFF]|^[(\uff08]\\s*\\d{1,2}\\s*[)\uff09]|^\\d{1,2}[\u3001\uff0e](?!\\d)|^[\u2460-\u2473\u2776-\u277f]")


def points_format(v2):
    """v0132 ⑥:Summary 四點 / 標題開頭還有符號幾格 · Combined 主題與摘要不是「Name(…) - 標題」開頭幾列 · 補了調整後上漲空間幾列 → (燈, 說明, 下一步);沒冊 → None。"""
    summ = jread(Path(v2) / "output" / "VRN2_Summary_latest.json", None)
    comb = jread(Path(v2) / "output" / "VRN2_Combined_latest.json", None)
    if not (isinstance(summ, list) and summ):
        return None
    lead = [(str(r.get("FILENAME") or ""), k) for r in summ if isinstance(r, dict) for k in ("TITLE", "POINT_1", "POINT_2", "POINT_3", "POINT_4") if LEAD_MARK.match(str(r.get(k) or ""))]
    bad_topic, upside, n_c = [], 0, 0
    for r in comb if isinstance(comb, list) else []:
        if not isinstance(r, dict) or "TOPIC & SUMMARY" not in r:
            continue
        n_c += 1
        t, name = str(r.get("TOPIC & SUMMARY") or ""), str(r.get("NAME") or r.get("TICKER") or "").strip()
        if name and not re.match(re.escape(name) + r"(\(| - | · |$)", t):
            bad_topic.append(str(r.get("FILENAME") or ""))
        upside += int("\u8abf\u6574\u5f8c\u76ee\u6a19\u50f9" in t and "\u4e0a\u6f32\u7a7a\u9593" in t)
    opted_out = os.environ.get("VIA_VRN2_NO_BOOKSOURCE") == "1"
    lamp = "GREEN" if not (lead or bad_topic) else ("GRAY" if opted_out else "YELLOW")
    text = "Summary %d 份 · 開頭還有符號 %d 格%s · Combined %d 列 · 主題與摘要不是 Name(YFinance Ticker, 評等) - 原文標題 開頭 %d 列%s · 評價點用調整後目標價 ÷ 調整後收盤 %d 列" % (
        len(summ), len(lead), ("(" + "、".join("%s %s" % x for x in lead[:3]) + ")") if lead else "", n_c, len(bad_topic), ("(" + "、".join(bad_topic[:3]) + ")") if bad_topic else "", upside)
    nxt = "" if lamp == "GREEN" else ("VIA_VRN2_NO_BOOKSOURCE=1 關掉了 ⑬a" if opted_out else "再跑 repair:⑤ 排 ⑬a(BookSource v0101)把四點去符號 · 主題與摘要重組")
    return lamp, text, nxt


PAGE_FRAGMENT = re.compile(r"^page_\d{3,5}(?:_[0-9a-f]{6,})?\.pdf$", re.I)


CLOSEOUT_CSS_133 = ("body{font-size:12.5px;line-height:1.55}h1{font-size:16px}h2{font-size:13.5px}.sub,.count,.note,.kpi .k,th,.chip,.flow li,.eyebrow{font-size:11px}"
                    ".pill,.iconbtn,.tabs a,.seg button,.legend,.owner b,td,.big,.state span{font-size:12px}.owner p{font-size:10.5px}"
                    ".state b{font-size:clamp(15px,1.6vw,19px)}.kpi .v,.donut b{font-size:clamp(16px,1.9vw,22px)}.owner .n{font-size:clamp(13px,1.4vw,16px)}"
                    ".iconbtn,.seg button,.tabs a,button{min-height:28px;height:28px;display:inline-flex;align-items:center;white-space:nowrap}"
                    ".kpi .v,.state b,.donut b{overflow-wrap:anywhere}td{overflow-wrap:anywhere}")   # v0133 字級小一號 · 大數字依寬度縮 · 按鍵同高


def page_fragments(v2):
    """v0133 ⑥:範圍夾 scope_in 裡的 page_NNNN[_雜湊].pdf(從別的檔切出來的單頁 · 不是整份報告)→ (燈, 說明, 下一步);沒有範圍夾 → None。"""
    sc = Path(v2) / "scope_in"
    if not sc.is_dir():
        return None
    allp = [p.name for p in sc.glob("*.pdf")]
    pages = [n for n in allp if PAGE_FRAGMENT.match(n)]
    if not pages:
        return "GREEN", "範圍夾 %d 份 · 沒有頁面分割檔(page_NNNN)" % len(allp), ""
    return ("YELLOW", "範圍夾 %d 份裡有 %d 份頁面分割檔(%s …)· 上一輪 ⑦ 把它們當個股報告逐份 OCR → 跑滿時限被停" % (len(allp), len(pages), "、".join(sorted(pages)[:3])),
            "管理器 v0260(套件 v0178)起不進個股範圍(原檔不動)→ 跑整輪:先貼 $env:VRN2_MODE = 'full' 再貼那一行(Handle-All v0125 看到上一輪 ⑦ 沒跑完也會自動改整輪)")


def source_due(v2, planned) -> str:
    """v0131 ⑬a 要不要寫 SOURCE / BROKER_EN:本輪重算 ⑬b / Combined · 沒有收據 · 輸出冊比收據新 → 原因;不用 → ""。"""
    if os.environ.get("VIA_VRN2_NO_BOOKSOURCE") == "1":
        return ""
    out = Path(v2) / "output"
    books = [out / ("VRN2_%s_latest.json" % b) for b in SOURCE_BOOKS if (out / ("VRN2_%s_latest.json" % b)).is_file()]
    if not books:
        return ""
    if planned & {"history", "combined"}:
        return "本輪重算歷史對齊 / Combined"
    rec = Path(v2) / BOOKSOURCE_RECEIPT
    if not rec.is_file():
        return "輸出冊還沒有 SOURCE / BROKER_EN 欄"
    newer = [p.name[5:-12] for p in books if _mtime(p) > _mtime(rec)]
    if newer:
        return "輸出冊比上次寫欄新(%s)" % "、".join(newer)
    rj = jread(rec, {}) or {}
    if "summary_cleanup" not in rj:                                            # v0132 BookSource v0100 寫的 → 四點還帶符號 · 主題與摘要舊格式
        return "四點還帶開頭符號 · 主題與摘要還是舊格式(上次是 BookSource v0100 寫的)"
    mv = re.search(r"v(\d{4})", str(rj.get("module") or ""))
    if mv and int(mv.group(1)) < 102:                                          # v0133 數字還不是千分位兩位小數
        return "主題與摘要的數字還不是千分位兩位小數(上次是 BookSource v%s 寫的)" % mv.group(1)
    return ""


def history_due_why(v2, planned) -> str:
    """v0129 ⑬b 要不要重跑:只看輸入有沒有變(不看收據燈 —— GRAY「無歷史」是真的沒有歷史資料 · 重跑也一樣)。回原因 · 不用重跑 → ""。"""
    v2 = Path(v2)
    mjson, hrec, fin = v2 / "market" / "VRN2_Market_latest.json", v2 / "VRN2_HistoryAlign_latest.json", v2 / "output" / "VRN2_FinancialData_latest.json"
    if not mjson.is_file():
        return ""
    if planned & {"market", "market_fill"}:
        return "市場資料這輪會重抓 / 重填"
    if not hrec.is_file():
        return "還沒有歷史對齊收據"
    if _mtime(mjson) > _mtime(hrec):
        return "市場資料比歷史對齊新"
    if fin.is_file() and _mtime(fin) > _mtime(hrec):
        return "年度數據比歷史對齊新"
    return ""


def plan_fixes(root: Path, receipt: dict, fetch_py, args, market_tool: str = "") -> list:
    """純判斷(可測):回要做的修正清單 [(代號, 說明)]。"""
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    plan = []
    market = receipt.get("market") or {}
    consensus = receipt.get("consensus") or {}
    mops_on_disk = [rel for rel in MOPS_DATASETS if (v2 / "market" / "vdf" / rel).exists()]   # v0119 不用 MOPS
    if mops_on_disk:
        plan.append(("mops_quarantine", "MOPS 財報(操作員 2026-10-31:不可用 MOPS)移到 market\\vdf\\_mops_quarantine(不刪)"))
        if market_tool and fetch_py and os.environ.get("VIA_VRN2_NO_MARKET") != "1":
            plan.append(("market", "MOPS 財報移開後重抓價格 + 重新填值(--no-financial · 只用 TWSE / TPEX)· ⑬b 跟著重算"))
    mk_now = jread(v2 / "market" / "VRN2_Market_latest.json", {}) or {}         # v0120 v0163 以前填的市場資料還帶 MOPS 財報 → ⑬b 會拿去對
    stale_fin = [f for f, r in (mk_now.get("per_file") or {}).items() if isinstance(r, dict) and r.get("financial_annual")]
    if (stale_fin and not mops_on_disk and market_tool and fetch_py and os.environ.get("VIA_VRN2_NO_MARKET") != "1"):
        plan.append(("market_fill", "市場資料還帶 %d 份 MOPS 財報(financial_annual · v0163 以前填的)→ 只重新填值(不重抓 · 不用 MOPS)· ⑬b 跟著重算" % len(stale_fin)))
    lk = vdf_lock_state(v2)                                                    # v0117 ⑥e 擷取鎖
    err_e = v2 / "market" / "vdf" / "last_error.txt"
    lock_hit = VDF_BUSY in str(market.get("detail", "")) or (err_e.is_file() and VDF_BUSY in err_e.read_text(encoding="utf-8", errors="replace"))
    if lk.get("exists") and lk.get("stale"):
        plan.append(("vdf_lock", "⑥e 擷取鎖過期(%s · %s)→ 移開(不刪)" % (lk["why"], lk["at"])))
    if (lock_hit and market_tool and fetch_py and not (lk.get("exists") and not lk.get("stale")) and market.get("lamp") in ("YELLOW", "RED")
            and os.environ.get("VIA_VRN2_NO_MARKET") != "1" and not any(k == "market" for k, _ in plan)):
        plan.append(("market", "⑥e 上一輪被擷取鎖擋住 → 鎖移開後重抓(價格 · 不用 MOPS · 擷取 Python %s)" % fetch_py))
    run = consensus.get("run") or {}
    mjson, hrec = v2 / "market" / "VRN2_Market_latest.json", v2 / "VRN2_HistoryAlign_latest.json"
    cjson, comb = v2 / "consensus" / "VRN2_Consensus_latest.json", v2 / "output" / "VRN2_Combined_latest.json"
    step_e = next((x for x in receipt.get("steps") or [] if str(x.get("step", "")).startswith("⑥e")), {})       # v0118 上一輪 RoundAll 重抓逾時
    e_to = _E_TIMEOUT.search(str(step_e.get("detail", "")))
    if (e_to and market_tool and fetch_py and step_e.get("lamp") in ("YELLOW", "RED") and not (lk.get("exists") and not lk.get("stale"))
            and os.environ.get("VIA_VRN2_NO_MARKET") != "1" and not any(k == "market" for k, _ in plan)):
        plan.append(("market", "⑥e 上一輪 RoundAll 重抓到 %s 秒逾時 → 接著抓(價格 · 不用 MOPS · 這次上限 %d 秒)" % (e_to.group(1), market_fetch_sec())))
    if (market_tool and fetch_py and market.get("lamp") in ("YELLOW", "RED") and "Python 本行程" in str(market.get("detail", "")) and not market.get("runner")
            and os.environ.get("VIA_VRN2_NO_MARKET") != "1" and not any(k == "market" for k, _ in plan)):   # v0103:經 MarketFetchRun 跑過的不重抓
        plan.append(("market", "⑥e 用了 VRN-2 的 Python · 擷取 Python %s 套件齊 → 重抓" % fetch_py))
    if fetch_py and run.get("lamp") == "YELLOW" and "yfinance" in str(run.get("why", "")) and os.environ.get("VIA_VRN2_NO_CONSENSUS") != "1":
        plan.append(("consensus", "⑥f 缺 yfinance · 找到 %s → 重跑共識" % fetch_py))
    cons_now = jread(cjson, {}) or {}
    if (fetch_py and not any(k == "consensus" for k, _ in plan) and cons_now and not cons_now.get("net_tool") and not cons_now.get("net_deny") and not cons_now.get("net_engine") and net_gate_open()
            and os.environ.get("VIA_VRN2_NO_CONSENSUS") != "1" and os.environ.get("VIA_VRN2_NO_CONSENSUS_REFRESH") != "1"):   # v0112 共識還是直連引擎抓的
        plan.append(("consensus_refresh", "⑥f 改經 VIA 網路工具重抓(共識引擎 v0122 · ConsensusJoin v0104 · 同意閘開)"))
    q404, qtr, qother = gate_rows(v2)
    if (fetch_py and not any(k == "consensus" for k, _ in plan) and str(cons_now.get("gate") or run.get("gate") or "").upper() == "FAIL_CLOSED" and (q404 or qtr) and not qother
            and "retries" not in cons_now and os.environ.get("VIA_VRN2_NO_CONSENSUS") != "1"):          # v0110 ConsensusJoin v0103 以前做的
        plan.append(("consensus", "⑥f 共識閘只因 404 / 一時抓不到(%s) → 用 ConsensusJoin v0103 重跑(沿用今天抓到的 · 重試 · 暫缺不納入閘)" % ",".join(sorted(q404 | qtr))[:40]))
    snap_asof = consensus_snapshot_on_disk(v2)                                 # v0126 閘未開 DENY → 快照補位(不連外 · 閘仍由操作員決定)
    if (not any(k in ("consensus", "consensus_refresh") for k, _ in plan) and (cons_now.get("net_deny") or {}).get("gate_closed")
            and not cons_now.get("per_code") and not net_gate_open() and snap_asof
            and os.environ.get("VIA_VRN2_NO_CONSENSUS") != "1" and os.environ.get("VIA_VRN2_NO_SNAPSHOT") != "1"):
        plan.append(("consensus_snapshot", "⑥f 同意閘未開 DENY · 碟上有 ASOF %s 共識快照 → ConsensusJoin v0106 快照補位(不連外 · 閘仍由操作員決定)→ 重組 Combined" % snap_asof))
    planned = {p[0] for p in plan}
    pq_due = history_parquet_due(v2)                                           # v0128 F1
    h_why = history_due_why(v2, planned)                                       # v0129 只看輸入有沒有變(收據 GRAY「無歷史」不再每次重跑)
    if h_why:
        plan.append(("history", "%s → 重跑 ⑬b" % h_why + (" · %s 的 Parquet 沒寫 → HistoryAlign v0103 依欄位型別重寫" % pq_due if pq_due else "")))
    elif pq_due:
        plan.append(("history", "歷史對齊 %s 的 Parquet 沒寫(%s)→ HistoryAlign v0103 依欄位型別重寫(JSON / CSV 照舊)" % (pq_due, history_parquet_why(v2) or "原因沒寫")))
    if (v2 / "output" / "VRN2_BasicInfo_latest.json").is_file() and (planned & {"market", "market_fill", "consensus", "consensus_refresh", "consensus_snapshot"} or not comb.is_file() or max(_mtime(mjson), _mtime(cjson)) > _mtime(comb)):
        plan.append(("combined", "Combined 比市場 / 共識舊(或不在)→ 重組"))
    elif (v2 / "output" / "VRN2_BasicInfo_latest.json").is_file() and tp_sync_due(v2):                # v0120
        plan.append(("combined", "TARGET_PRICE(ADJ) 同步還原 + 共識照 TWSE / TPEX 格式合併(ConsensusJoin v0105)→ 重組 Combined"))
    elif (v2 / "output" / "VRN2_BasicInfo_latest.json").is_file() and upside_column_due(v2):          # v0128 F2
        plan.append(("combined", "Combined 還沒有 UPSIDE_ADJ 小數欄 → ConsensusJoin v0107 重組(舊欄 UPSIDE_PCT(ADJ) 百分數保留 · 欄位標註)"))
    planned = {p[0] for p in plan}
    s_why = source_due(v2, planned)                                            # v0131 ⑬a 排在 store 之前
    if s_why:
        plan.append(("source", "⑬a 輸出冊 SOURCE / BROKER_EN 欄 · 四點 / 主題與摘要:%s → BookSource v0101 寫最後兩欄 · 四點去開頭符號 · 主題與摘要 = Name(YFinance Ticker, 評等) - 原文標題 · 評價點用調整後目標價 ÷ 調整後收盤(BROKER 原文不改 · 其他值不變)" % s_why))
    planned = {p[0] for p in plan}
    store = jread(v2 / "VRN2_OutputStore_latest.json", {}) or {}
    cfg = jread(v2 / "VRN2_Output_Config.json", {}) or {}
    totals = store.get("totals") or {}
    missing_books = [b for b in ("Combined", "FinancialAligned", "Deleted") if (v2 / "output" / ("VRN2_%s_latest.json" % b)).is_file() and b not in totals]
    dirty = cfg.get("output_dir") and not store_clean(v2) and os.environ.get("VIA_VRN2_NO_MOPS_PURGE") != "1"   # v0120 增量庫還沒確認清掉 MOPS 列
    fill_due = cfg.get("output_dir") and store and ("derived_fill" not in store or "summary_tidy" not in store) and os.environ.get("VIA_VRN2_NO_BOOKSOURCE") != "1"   # v0132 v0104 整理 · v0131 OutputStore v0103 還沒跑過
    if cfg.get("output_dir") and (planned or missing_books or dirty or fill_due):
        plan.append(("store", "⑬ 增量庫%s補寫(%s)" % ("清掉 MOPS 算的列(先備份 · 可還原)+ " if dirty else "", "本輪有修正" if planned else ("庫裡還沒有 " + "、".join(missing_books) if missing_books else ("OutputStore v0104 補 SOURCE / BROKER_EN 欄 · 整理四點 / 主題與摘要(不重複追加)" if fill_due else "OutputStore v0102")))))
    integ = jread(v2 / "VRN2_Integrate_latest.json", {}) or {}
    if integ.get("state") == "PENDING_USER" and args.integrate in ("yes", "no", "ask"):
        plan.append(("integrate", "舊資料庫 %d 份待決定 · 模式 %s" % (len([c for c in integ.get("candidates") or [] if c.get("readable")]), args.integrate)))
    lock = v2 / "VRN2_Launcher.lock"
    if lock.is_file() and not pid_alive(int((jread(lock, {}) or {}).get("pid") or 0)):
        plan.append(("lock", "過期鎖(PID 已不在)→ 清掉"))
    wb = v2 / "VRN2_Workbench_latest.html"
    if plan or not wb.is_file() or workbench_due(v2):                           # v0128 F3 頁面不是 v0107 後處理過的也重渲染
        plan.append(("workbench", "Workbench 重渲染(最新收據)" if (plan or not wb.is_file()) else "Workbench 重渲染(換 v0109 · 細節字型 · 系統摘要矩陣 · 表頭雙行 · 左欄步驟 · 輸入分類)"))
    return plan


def _cli_lamp(lines: list) -> tuple:
    for l in reversed(lines):
        m = re.search(r"\[(GREEN|YELLOW|RED|GRAY)\]\s*(.*)", l)
        if m:
            return m.group(1), m.group(2)[:240]
        m = re.search(r"\[計\] (?:市場擷取|市場填值|[^·]+) · (GREEN|YELLOW|RED|GRAY) · (.*)", l)
        if m:
            return m.group(1), m.group(2)[:240]
    return "YELLOW", (lines[-1] if lines else "沒有輸出")[:240]


def step_fix(root: Path, vpy: str, state: dict, args) -> list:
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    rt = Path(root) / "functional modules" / "VRN2"
    rpath = receipt_path(v2)
    receipt = jread(rpath, {}) or {}
    if not receipt:
        say("GRAY", "⑤ 自動修", "沒有收尾收據 %s(啟動器沒跑完)· 不修" % RECEIPT)
        return []
    fetch_py, fetch_how = bounds_fetch_python(state, receipt)               # v0115 ⑥e / ⑥f 同一個擷取 Python
    if not state.get("market_tool"):                                          # v0117 repair 沒跑 ② → 自己找共用夾的 MarketFetch 最高版號(只讀)
        shared = Path(root) / "functional modules" / "VRN"
        tools = sorted(shared.glob("VRN2_MarketFetch_v[0-9][0-9][0-9][0-9].py"), key=lambda p: int(re.search(r"_v(\d{4})", p.name).group(1))) if shared.is_dir() else []
        if tools:
            state["market_tool"] = str(tools[-1])
    plan = plan_fixes(root, receipt, fetch_py, args, state.get("market_tool") or "")
    due = ssot_due(root, state.get("pkg")) if os.environ.get("VIA_VRN2_NO_SSOT") != "1" else ""
    if due:                                                                   # v0121 新提案(編號留白)不必等整輪
        plan.insert(len([p for p in plan if p[0] != "workbench"]), ("ssot", "SSOT 提案冊 %s(這輪新規則 · ssot_id 空白)送 ⑤b 核號請求 · 等 VCGC 核發" % due))
    if not plan:
        say("GREEN", "⑤ 自動修", "沒有要修的(能自動修的都已綠 / 灰)")
        return []
    info("⑤ 自動修計畫:" + " · ".join(d for _, d in plan))
    if fetch_py:
        info("⑤ 擷取 Python(⑥e / ⑥f)%s · %s" % (fetch_py, fetch_how))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    if fetch_py:
        env["VIA_FETCH_PY"] = fetch_py
    done, step_updates = [], {}
    for n_, (key, desc) in enumerate(plan):
        prog_part(n_ / len(plan), "⑤ 自動修 %d/%d · %s" % (n_ + 1, len(plan), desc[:50]))   # v0116
        lamp, detail = "GRAY", ""
        if key in ("market", "market_fill"):                                   # v0120 market_fill = 只重新填值
            tool, basic = Path(state["market_tool"]), v2 / "output" / "VRN2_BasicInfo_latest.json"
            lamps = []
            try:
                old_err = retire_last_error(v2)                                # v0117 舊錯誤不算這輪的(重抓失敗才會再寫)
                if old_err:
                    info("⑤ 上一輪的 ⑥e last_error.txt 移到 %s(重抓失敗才會再寫)" % old_err)
            except OSError as error:
                info("⑤ last_error.txt 移不開(%s)· 照抓" % type(error).__name__)
            runner = rt / MARKET_RUNNER                                  # v0102:runtime 有 MarketFetchRun → 經它跑(fetch_python 換成合 VDF 界線的)
            py = state.get("bounds_python") or fetch_py
            for verb in (("--fetch", "--fill") if key == "market" else ("--fill",)):
                head = [py, "-X", "utf8", str(runner), "--tool", str(tool), "--python", py] if runner.is_file() else [py, "-X", "utf8", str(tool)]
                rc, lines = run_stream(head + [verb, "--basic", str(basic), "--out", str(v2 / "market")] + (["--no-financial"] if verb == "--fetch" else []), cwd=tool.parent, env=env, timeout=market_fetch_sec() if verb == "--fetch" else 2400, prefix="    [⑥e] ")
                lamps.append(_cli_lamp(lines))
            lamp = worst([l for l, _ in lamps])
            lamp = "YELLOW" if lamp == "RED" else lamp
            detail = ("擷取 %s:%s · 填值 %s:%s" % (lamps[0][0], lamps[0][1], lamps[-1][0], lamps[-1][1]) if key == "market"
                      else "只重新填值(不重抓 · 不用 MOPS)· 填值 %s:%s" % (lamps[-1][0], lamps[-1][1]))
            step_updates["⑥e"] = (lamp, detail)
        elif key == "consensus_refresh":                                      # v0112 經 VIA 網路工具重抓(今天的 checkpoint 封存)
            put, refused = place_consensus(state.get("pkg"), root)
            cj = _latest_in(rt, "VRN2_ConsensusJoin_v[0-9][0-9][0-9][0-9].py")
            env_r = dict(env, VIA_VRN2_CONSENSUS_REFRESH="1")
            rc, lines = run_stream([vpy, "-X", "utf8", str(cj), "run", "--v2", str(v2), "--root", str(root)], cwd=rt, env=env_r, timeout=1800, prefix="    [⑥f] ")
            lamp, detail = _cli_lamp(lines)
            net_line = next((l.split(":", 1)[1].strip() for l in lines if "def Net tool" in l), "")
            detail = ("%s%s · %s%s" % (("補放 " + "、".join(put) + " · ") if put else "", (" · 不覆寫 " + "、".join(refused) + " · ") if refused else "", detail,
                                       (" · 網路工具 " + net_line) if net_line else "")).strip(" ·")
            step_updates["⑥f"] = (lamp if lamp != "RED" else "YELLOW", detail)
        elif key == "consensus":
            put, refused = place_consensus(state.get("pkg"), root)               # v0110 套件 runtime 的 ConsensusJoin 鏈 / 共識引擎只增不覆寫地補放
            cj = _latest_in(rt, "VRN2_ConsensusJoin_v[0-9][0-9][0-9][0-9].py")
            rc, lines = run_stream([vpy, "-X", "utf8", str(cj), "run", "--v2", str(v2), "--root", str(root)], cwd=rt, env=env, timeout=1200, prefix="    [⑥f] ")
            lamp, detail = _cli_lamp(lines)
            if put or refused:
                detail = ("%s%s · %s" % (("補放 " + "、".join(put)) if put else "", (" · 不覆寫 " + "、".join(refused)) if refused else "", detail)).strip(" ·")
            step_updates["⑥f"] = (lamp if lamp != "RED" else "YELLOW", detail)
        elif key == "consensus_snapshot":                                     # v0126 閘未開 → 快照補位(不連外 · 不代設閘)
            put, refused = place_consensus(state.get("pkg"), root)
            cj = _latest_in(rt, "VRN2_ConsensusJoin_v[0-9][0-9][0-9][0-9].py")
            rc, lines = run_stream([vpy, "-X", "utf8", str(cj), "run", "--v2", str(v2), "--root", str(root)], cwd=rt, env=dict(env, VIA_VRN2_NO_CONSENSUS_REFRESH="1"), timeout=1200, prefix="    [⑥f] ")
            lamp, detail = _cli_lamp(lines)
            snapline = next((l.split("[YELLOW]", 1)[1].strip() for l in lines if "快照補位" in l and "[YELLOW]" in l), "")
            if snapline:
                lamp, detail = "YELLOW", snapline[:240]
            if put or refused:
                detail = ("%s%s · %s" % (("補放 " + "、".join(put)) if put else "", (" · 不覆寫 " + "、".join(refused)) if refused else "", detail)).strip(" ·")
            step_updates["⑥f"] = (lamp if lamp != "RED" else "YELLOW", detail)
        elif key == "history":
            put_h, refused_h = install_chain(state.get("pkg"), root, HISTORY_CHAIN)    # v0128 F1 HistoryAlign v0103 鏈只增不覆寫
            ha = _latest_in(rt, "VRN2_HistoryAlign_v[0-9][0-9][0-9][0-9].py")
            rc, lines = run_stream([vpy, "-X", "utf8", str(ha), "align", "--root", str(root)], cwd=rt, env=env, timeout=900, prefix="    [⑬b] ")
            lamp, detail = _cli_lamp(lines)
            pq_left = history_parquet_due(v2)
            detail = ("%s%s%s · %s" % (("補放 " + "、".join(put_h) + " · ") if put_h else "", ("不覆寫 " + " / ".join(refused_h)[:120] + " · ") if refused_h else "",
                                       ("Parquet 仍沒寫:" + pq_left) if pq_left else "Parquet 寫成", detail)).strip(" ·")
            step_updates["⑬b"] = (lamp if lamp != "RED" else "YELLOW", detail)
        elif key == "source":                                                  # v0131 ⑬a
            put_s, refused_s = install_chain(state.get("pkg"), root, BOOKSOURCE_CHAIN)
            bs = _latest_in(rt, "VRN2_BookSource_v[0-9][0-9][0-9][0-9].py")
            if bs:
                rc, lines = run_stream([vpy, "-X", "utf8", str(bs), "apply", "--v2", str(v2)], cwd=rt, env=env, timeout=900, prefix="    [⑬a] ")
                lamp, detail = _cli_lamp(lines)
            else:
                lamp, detail = "YELLOW", "私有 runtime 沒有 VRN2_BookSource_v*.py(套件沒放進來)"
            detail = ("%s%s%s" % (("補放 " + "、".join(put_s) + " · ") if put_s else "", ("不覆寫 " + " / ".join(refused_s)[:120] + " · ") if refused_s else "", detail)).strip(" ·")
            steps_r = receipt.setdefault("steps", [])
            if not any(str(x.get("step", "")).startswith("⑬a") for x in steps_r):      # v0174 以前的收據沒有 ⑬a → 補在 ⑬ 前面
                at = next((i for i, x in enumerate(steps_r) if str(x.get("step", "")).startswith("⑬ ")), len(steps_r))
                steps_r.insert(at, {"step": "⑬a 輸出冊 Source / Broker 欄(實體)", "lamp": "GRAY", "detail": ""})
            step_updates["⑬a"] = (lamp if lamp != "RED" else "YELLOW", detail)
        elif key == "combined":
            if state.get("pkg"):
                place_consensus(state.get("pkg"), root)                         # v0120 ConsensusJoin v0105 鏈只增不覆寫地補放
            cj = _latest_in(rt, "VRN2_ConsensusJoin_v[0-9][0-9][0-9][0-9].py")
            rc, lines = run_stream([vpy, "-X", "utf8", str(cj), "join", "--v2", str(v2)], cwd=rt, env=env, timeout=600, prefix="    [Combined] ")
            lamp, detail = _cli_lamp(lines)
            if "⑥f" in step_updates:
                step_updates["⑥f"] = (worst([step_updates["⑥f"][0], lamp]), step_updates["⑥f"][1] + " · " + detail)
        elif key == "ssot":                                                   # v0121 ⑤b 照啟動器的做法(VRN-2 自己的核號請求 · 不改 VCGC 的冊)
            refused = []
            for name in SSOT_CHAIN:
                try:
                    dest, why = install_runtime_member(state.get("pkg"), root, name)
                except (OSError, KeyError, zipfile.BadZipFile) as error:
                    dest, why = None, "%s: %s" % (type(error).__name__, str(error)[:80])
                if dest is None:
                    refused.append(why)
            sp = _latest_in(rt, "VRN2_SSOTSync_v[0-9][0-9][0-9][0-9].py")
            rc, lines = run_stream([vpy, "-X", "utf8", str(sp), "sync", "--vrn", str(rt)], cwd=rt, env=env, timeout=600, prefix="    [⑤b] ") if sp else (1, ["沒有 SSOTSync"])
            req = jread(rt / "contract" / "VRN2_NUMBER_REQUEST_latest.json", {}) or {}
            want_book = ssot_due(root, state.get("pkg"))
            lamp = "GREEN" if req.get("proposals_book") and not want_book else "YELLOW"
            detail = "提案冊 %s · 提案 %s · 待核號 %d(ssot_id 空白 · 等 VCGC 核發)%s" % (req.get("proposals_book") or "—", (req.get("counts") or {}).get("proposals", 0), len(req.get("pending") or []),
                                                                      (" · 不覆寫:" + " / ".join(refused)[:160]) if refused else "")
            step_updates["⑤b"] = (lamp, detail)
        elif key == "store":
            refused = []
            for name in STORE_CHAIN if state.get("pkg") else ():                # v0120 OutputStore v0102 鏈只增不覆寫地補放
                try:
                    dest, why = install_runtime_member(state.get("pkg"), root, name)
                except (OSError, KeyError, zipfile.BadZipFile) as error:
                    dest, why = None, "%s: %s" % (type(error).__name__, str(error)[:80])
                if dest is None:
                    refused.append(why)
            st = _latest_in(rt, "VRN2_OutputStore_v[0-9][0-9][0-9][0-9].py")
            rc, lines = run_stream([vpy, "-X", "utf8", str(st), "sync", "--v2", str(v2), "--run-id", stamp() + "_roundall"], cwd=rt, env=env, timeout=1800, prefix="    [⑬] ")
            lamp, detail = _cli_lamp(lines)
            rec = jread(v2 / "VRN2_OutputStore_latest.json", {}) or {}
            if rec:
                lamp = rec.get("lamp", lamp)
                detail = "%s · 追加 %s · 補缺 %s · 累計 %s" % (rec.get("store_engine", ""), json.dumps(rec.get("appended") or {}, ensure_ascii=False), json.dumps(rec.get("backfilled") or {}, ensure_ascii=False), json.dumps(rec.get("totals") or {}, ensure_ascii=False))
                td = rec.get("summary_tidy") or {}                         # v0132 OutputStore v0104 整理
                if any((td.get("changed") or {}).values()) or td.get("lamp") in ("YELLOW", "RED"):
                    detail = "整理 %s · %s" % (td.get("why", ""), detail)
                fl = rec.get("derived_fill") or {}                         # v0131 OutputStore v0103 補欄
                if fl.get("filled") or fl.get("lamp") in ("YELLOW", "RED"):
                    detail = "補欄 %s · %s" % (fl.get("why", ""), detail)
                pg = rec.get("mops_purge") or {}
                if pg.get("removed_total") or pg.get("lamp") == "RED":
                    detail = "清 MOPS 列 %s(備份 %s)· %s" % (json.dumps(pg.get("removed") or {}, ensure_ascii=False), Path(str(pg.get("folder") or "")).name or "—", detail)
            if refused:
                detail = "%s · 不覆寫:%s" % (detail, " / ".join(refused)[:160])
            step_updates["⑬ "] = (lamp, detail)
        elif key == "integrate":
            integ = jread(v2 / "VRN2_Integrate_latest.json", {}) or {}
            mode = args.integrate
            if mode == "ask":
                cands = [c for c in integ.get("candidates") or [] if c.get("readable")]
                print("\n" + (integ.get("prompt") or "偵測到舊資料庫,要不要整合?"))
                for i, c in enumerate(cands, 1):
                    print("   %d. %s(%s → %s · 對到 %s 欄)" % (i, c.get("path"), c.get("kind"), c.get("target_book"), c.get("mapped")))
                if sys.stdin is not None and sys.stdin.isatty():
                    try:
                        print("要整合嗎?[y = 整合 / n = 不要 / 其他 = 先不決定](打字後按 Enter)", flush=True)   # v0116 問句整行先印(經 PowerShell 進度模板轉播看得到)
                        answer = input().strip().lower()
                    except EOFError:
                        answer = ""
                    mode = "yes" if answer in ("y", "yes", "是", "要") else ("no" if answer in ("n", "no", "否", "不要") else "skip")
                else:
                    mode = "skip"
            if mode in ("yes", "no"):
                di = _latest_in(rt, "VRN2_DataIntegrate_v[0-9][0-9][0-9][0-9].py")
                rc, lines = run_stream([vpy, "-X", "utf8", str(di), "apply" if mode == "yes" else "dismiss", "--v2", str(v2)], cwd=rt, env=env, timeout=1800, prefix="    [⑬c] ")
                lamp, detail = _cli_lamp(lines)
                reminder = next((l for l in lines if "原檔已複製到" in l), "")
                if reminder:
                    detail += " · " + reminder.replace("[計] ", "")[:200]
                step_updates["⑬c"] = (lamp if lamp != "RED" else "YELLOW", detail)
            else:
                lamp, detail = "YELLOW", "先不決定 · 舊資料庫仍待決定(Workbench 按「整合 / 不要」或本檔 --integrate yes|no)"
        elif key == "mops_quarantine":                                         # v0119 不用 MOPS
            try:
                moved = quarantine_mops_financial(v2)
                lamp, detail = "GREEN", ("MOPS 財報移到 market\\vdf\\%s(不刪)" % moved) if moved else "MOPS 財報已經不在"
            except OSError as error:
                lamp, detail = "YELLOW", "MOPS 財報移不開(%s)" % type(error).__name__
        elif key == "vdf_lock":                                                # v0117 再看一次才移(避免剛好有新的擷取起來)
            lk = vdf_lock_state(v2)
            if not lk.get("exists"):
                lamp, detail = "GREEN", "擷取鎖已經不在"
            elif not lk.get("stale"):
                lamp, detail = "YELLOW", "擷取鎖 %s · 不動" % lk["why"]
            else:
                try:
                    lamp, detail = "GREEN", "擷取鎖 %s · 鎖時間 %s → 移到 %s(不刪)" % (lk["why"], lk["at"], clear_vdf_lock(lk))
                except OSError as error:
                    lamp, detail = "YELLOW", "擷取鎖移不開(%s)· %s" % (type(error).__name__, lk["path"])
        elif key == "lock":
            try:
                (v2 / "VRN2_Launcher.lock").unlink()
                lamp, detail = "GREEN", "過期鎖已清"
            except OSError as error:
                lamp, detail = "YELLOW", "清不掉(%s)" % type(error).__name__
        elif key == "workbench":
            install_chain(state.get("pkg"), root, WORKBENCH_CHAIN)                 # v0131 Workbench v0109 + v0108 + v0107 只增不覆寫
            wb = _latest_in(rt, "VRN2_Workbench_v[0-9][0-9][0-9][0-9].py")
            if step_updates:
                _patch_receipt(rpath, receipt, step_updates)
            if wb:
                rc, lines = run_stream([vpy, "-X", "utf8", str(wb), "render", "--root", str(root)], cwd=rt, env=env, timeout=600, prefix="    [U/I] ")
                lamp, detail = _cli_lamp(lines)
            else:
                lamp, detail = "YELLOW", "私有 runtime 沒有 VRN2_Workbench_v*.py"
        done.append(say(lamp, "⑤ 修 · " + desc.split(" → ")[0][:60], detail))
    if step_updates and not any(k == "workbench" for k, _ in plan):
        _patch_receipt(rpath, receipt, step_updates)
    return done


def receipt_path(v2) -> Path:
    """v0108:這版啟動器的收據;還沒有(這輪只重跑 ⑪b / 只重做報告,啟動器 v0178 還沒跑過)→ 最新的前版收據 VRN2_Closeout_v0NNN.json(不含 .before_roundall)。"""
    p = Path(v2) / RECEIPT
    if p.is_file() or not Path(v2).is_dir():
        return p
    olds = sorted(q for q in Path(v2).glob("VRN2_Closeout_v0[0-9][0-9][0-9].json") if q.name < RECEIPT)
    return olds[-1] if olds else p


def _patch_receipt(rpath: Path, receipt: dict, updates: dict) -> None:
    """收尾收據先備份(只備份一次)→ 被修的步驟換燈 + 註明「RoundAll 修正後」。"""
    backup = rpath.with_name(rpath.stem + ".before_roundall.json")
    if not backup.is_file():
        shutil.copy2(str(rpath), str(backup))
    for s in receipt.get("steps") or []:
        for prefix, (lamp, detail) in updates.items():
            if str(s.get("step", "")).startswith(prefix):
                s["lamp"] = lamp
                s["detail"] = ("RoundAll 修正後 · " + detail)[:300]
    fixed = dict((receipt.get("roundall") or {}).get("fixed") or {})       # v0108 合併:⑪b 不蓋掉之前 ⑤ 自動修的紀錄
    fixed.update({k: {"lamp": v[0], "detail": v[1]} for k, v in updates.items()})
    receipt["roundall"] = {"version": "%s %s" % (NAME, VERSION), "at": _dt.datetime.now().isoformat(timespec="seconds"), "fixed": fixed}
    rpath.write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")


def place_consensus(pkg, root) -> tuple:
    """v0110 ⑤ 重跑 ⑥f 前:套件 runtime 的 ConsensusJoin 鏈與共識引擎(核對清單雜湊)只增不覆寫地放進 functional modules\\VRN2
    (修 / 只重做報告的輪次啟動器沒跑 → runtime 沒還原)。回 (補放了哪些, 同名不同內容沒覆寫的)。"""
    if not pkg or not (Path(pkg) / RUNTIME_ZIP).is_file():
        return [], []
    with zipfile.ZipFile(Path(pkg) / RUNTIME_ZIP) as z:
        names = sorted(n for n in z.namelist() if re.fullmatch(r"(VRN2_ConsensusJoin|VIA_CNYES_FactSet_YFinance_Consensus_Fusion_Engine)_v\d{4}\.py", n))
    put, refused = [], []
    for name in names:
        got, why = install_runtime_member(pkg, root, name)
        if got is None:
            refused.append(name)
        elif why == "補放":
            put.append(name)
    return put, refused


# ===== 8b. ⑪b 只重跑獨立驗證(v0108)=====
def install_runtime_member(pkg, root, name: str) -> tuple:
    """套件 runtime zip 的一個成員(核對清單雜湊)→ 只增不覆寫地放進 functional modules\\VRN2。回 (路徑 | None, 說明)。"""
    rz, rm = Path(pkg) / RUNTIME_ZIP, Path(pkg) / RUNTIME_MANIFEST
    want_sha = {e["path"]: e["sha256"] for e in (jread(rm, {}) or {}).get("files") or []}
    with zipfile.ZipFile(rz) as z:
        data = z.read(name)
    got = hashlib.sha256(data).hexdigest()
    if want_sha.get(name) != got:
        return None, "%s 與 runtime 清單雜湊不符 · 不用" % name
    dest = Path(root) / "functional modules" / "VRN2" / name
    if dest.is_file():
        return (dest, "已在") if sha256_file(dest) == got else (None, "%s 已在但內容不同(同名不同內容 · 不覆寫)" % name)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest, "補放"


def step_verify(root, pkg, vpy) -> dict:
    """v0108 ⑪b:只重跑獨立驗證 —— 套件 runtime 最新的 IndependentVerifier(與它 load 的檔)只增不覆寫地放進 functional modules\\VRN2 →
    照啟動器 ⑪ 的方式跑(輸出冊 · scope_in · 寫回 U/I · 新報告)→ 收據 ⑪ 換成這次結果(先備份)。"""
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    if not pkg or not (Path(pkg) / RUNTIME_ZIP).is_file():
        say("YELLOW", "⑪b 重跑獨立驗證", "沒有套件 runtime(%s)· 不驗" % (Path(pkg or ".") / RUNTIME_ZIP), "用 --only package,verify,report,closeout,pasteback(先取套件)")
        return {}
    with zipfile.ZipFile(Path(pkg) / RUNTIME_ZIP) as z:
        ivs = sorted(n for n in z.namelist() if re.fullmatch(r"VRN2_IndependentVerifier_v\d{4}\.py", n))
        newest = ivs[-1] if ivs else ""
        code = z.read(newest).decode("utf-8") if newest else ""
    if not newest:
        say("RED", "⑪b 重跑獨立驗證", "套件 runtime 裡沒有 IndependentVerifier")
        return {}
    notes = []
    for name in [newest] + re.findall(r'load\("[^"]+",\s*"([^"]+\.py)"\)', code):
        got, why = install_runtime_member(pkg, root, name)
        if got is None:
            say("RED", "⑪b 重跑獨立驗證", why, "同名不同內容的檔不覆寫(只增)→ 貼回包給 AI")
            return {}
        if why == "補放":
            notes.append(name)
    od, scope = v2 / "output", v2 / "scope_in"
    if not (od / "VRN2_FinancialData_latest.json").is_file() or not scope.is_dir():
        say("YELLOW", "⑪b 重跑獨立驗證", "沒有上一輪的輸出冊或 scope_in(%s)· 不驗" % od, "先跑一次整輪")
        return {}
    vd = v2 / "verify_independent"
    vd.mkdir(parents=True, exist_ok=True)
    rep_path = vd / ("VRN2_IndependentVerify_%s.json" % stamp())
    fm = Path(root) / "functional modules" / "VRN2"
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    info("⑪b %s 重跑(%s)· 輸出冊 %s · 原檔 %s%s" % (newest, vpy, od, scope, (" · 補放 " + "、".join(notes)) if notes else ""))
    t0 = time.time()
    rc, lines = run_stream([vpy, "-W", "ignore", str(fm / newest), str(od), str(scope), str(rep_path), "--ui", str(v2 / "VRN2_UI_latest.html")], cwd=fm, env=env,
                           timeout=int(os.environ.get("VIA_VRN2_VERIFY_WAIT") or 3600), prefix="    ")
    got = jread(rep_path, {}) or {}
    vl = [l.strip() for l in lines if l.startswith("[驗證]")]
    cnt = " · ".join(l.split("]", 1)[1].strip() for l in vl if any(k in l for k in ("基本資料", "一標題四重點", "年度數據")))[:400]
    if rc not in (0, 1) or not got:
        say("RED", "⑪b 重跑獨立驗證", "%s 沒跑完 rc %s · %s" % (newest, rc, " | ".join(lines[-3:])[:300]), "看上面幾行;貼回包給 AI")
        return {}
    lamp = "GREEN" if rc == 0 else "YELLOW"
    detail = "%s · %s · %s · 報告 %s · %.0f 秒" % (newest.replace(".py", ""), "錯值 0" if rc == 0 else "有待核對(先看原文再判 · 驗證器也要被驗)", cnt, rep_path.name, time.time() - t0)
    say(lamp, "⑪b 重跑獨立驗證", detail)
    rpath = receipt_path(v2)
    receipt = jread(rpath, {}) or {}
    if receipt.get("steps"):
        _patch_receipt(rpath, receipt, {"⑪": (lamp, detail)})
    return {"rc": rc, "report": str(rep_path), "version": got.get("version")}


# ===== 9. ⑥ 除錯報告 =====
ADVICE = (("③", "缺必裝套件 / 加速器:看 ③ 那行列的缺項;啟動器 v0178 只檢查,缺的經 VCGC 安裝閘裝,仍缺 → 交 VCGC:via-install(VRN-2 不 pip)"),
          ("⑥c", "vrn2:// 協定沒註冊:非 Windows 或權限 → 桌機重跑一次;仍灰看 ⑤b 那行"),
          ("⑥e", "市場擷取:共用夾沒有 MarketFetch → git pull;缺套件 → 建 via_tw_fetch 環境(VCGC);網路 → 看 VIA_Reports\\vrn2\\market\\vdf\\last_error.txt"),
          ("⑥f", "共識:缺 yfinance → via_tw_fetch 環境;gate FAIL_CLOSED → 看 VIA_Reports\\vrn2\\consensus 的 quality_matrix.csv"),
          ("⑬b", "歷史對齊:灰 = 沒有市場資料(先讓 ⑥e 綠);黃 = 有報告一期都沒對上(看 VRN2_HistoryAlign_latest.json 的 files)"),
          ("⑬c", "舊資料庫待決定:Workbench 按「整合 / 不要」或本檔 --skip-run --integrate yes|no"),
          ("⑬ ", "輸出夾未選 → Workbench 左欄「選擇輸出夾…」;pyarrow 備援(黃)→ 裝 duckdb 走正式路徑"),
          ("⑨", "上船 GitHub 預設關(只測不推)· 要推加 --ship"), ("⑩", "整併封存 · 灰 = 本輪不需要"), ("⑫a", "VRN-1 倉同步 · 灰 = 關掉 / 沒設 VIA_VRN1_ROOT"),
          ("⑫", "PIVOT 借用 VRN-1 · 灰 = 關掉 / 沒有 VRN-1 倉"), ("⑤b", "SSOT-ID:黃 = VRN-2 內部自撞(看請求冊 self_conflicts)"),
          ("⑧", "完成判定 / 四點原文核對 / 缺項:看下面的清單;FAIL 要原 PDF 與貼回包"), ("⑪", "獨立驗證:看 verify_independent 的 .digest.txt"),
          ("⑦", "VRN-2 主跑:看 ⑦ 那段的 [計] 行(冪等閘 · 階段耗時)"))


KPI_JSON = "VRN2_KPI_latest.json"
KPI_GOOD = {"PASS", "ALIGNED", "TRANSALIGNED", "PRESENT", "SUBALIGNED"}            # 獨立驗證 v0114 / 四點原文核對:對上
KPI_REVIEW = {"OCR", "EST", "OCR_PENDING"}                                           # 影像頁等人看 · 推算已標示 → 待人工(不是錯 · 也不是對)
_KPI_DIGEST = re.compile(r"^(基本資料|一標題四重點|年度數據) (\d+) (?:份|筆) (\{.*\})\s*$")
_KPI_CPU = re.compile(r"CPU (\d+) 核 · 執行緒上限 (\d+) · 可用 RAM ([0-9.]+) GB(?: · CPU 使用 ([0-9.]+)%)?")
_KPI_PAR = re.compile(r"平行 (\d+) 路")
_KPI_SEC = re.compile(r"耗時 ([0-9.]+) 秒")


def closeout_kpi(v2, receipt=None) -> dict:
    """v0135 ⑥ 收尾 KPI:只讀這輪已寫的檔(獨立驗證摘要 · 四點原文核對 · 階段計時 · 啟動器收據 · 平行段)· 不重算 · 不連外。
    正確性 = 對上 / 待人工 / 不符(不符 0 才「達標」· 待人工照列 · REVIEW 不寫成成功);速度 = 實測秒數與 CPU / DRAM 用量(瓶頸照實點名)。"""
    import ast
    v2 = Path(v2)
    receipt = receipt if receipt is not None else (jread(receipt_path(v2), {}) or {})
    sec = {}
    digests = sorted((v2 / "verify_independent").glob("*.digest.txt"), key=_mtime) if (v2 / "verify_independent").is_dir() else []
    if digests:
        for line in digests[-1].read_text(encoding="utf-8", errors="replace").splitlines()[:6]:
            m = _KPI_DIGEST.match(line.strip())
            if m:
                try:
                    cnt = {str(k): int(v) for k, v in ast.literal_eval(m.group(3)).items()}
                except (ValueError, SyntaxError, TypeError, AttributeError):
                    continue
                sec[m.group(1)] = cnt
    vv = jread(v2 / "VRN2_VerbatimVerify_latest.json", {}) or {}
    if isinstance(vv.get("counts"), dict):
        sec["四點原文核對"] = {str(k): int(v or 0) for k, v in vv["counts"].items()}
    correct = {}
    for name, cnt in sec.items():
        ok = sum(v for k, v in cnt.items() if k in KPI_GOOD)
        review = sum(v for k, v in cnt.items() if k in KPI_REVIEW)
        bad = sum(v for k, v in cnt.items() if k not in KPI_GOOD and k not in KPI_REVIEW)
        correct[name] = {"ok": ok, "review": review, "bad": bad, "total": ok + review + bad, "counts": cnt}
    bad_n = sum(c["bad"] for c in correct.values())
    review_n = sum(c["review"] for c in correct.values())
    c_verdict = "沒有驗證資料" if not correct else ("達標(不符 0)" if bad_n == 0 else "未達標(不符 %d)" % bad_n)
    speed = {"elapsed_s": receipt.get("elapsed_s"), "passes": len(receipt.get("passes") or [])}
    steps = []
    for s in receipt.get("steps") or []:
        m = _KPI_SEC.search(str(s.get("detail") or ""))
        if m:
            steps.append((float(m.group(1)), str(s.get("step") or "")))
        if str(s.get("step") or "").startswith("① CPU"):
            mc, mp = _KPI_CPU.search(str(s.get("detail") or "")), _KPI_PAR.search(str(s.get("detail") or ""))
            if mc:
                speed.update(cores=int(mc.group(1)), threads=int(mc.group(2)), ram_free_gb=float(mc.group(3)), cpu_busy_pct=float(mc.group(4)) if mc.group(4) else None)
            if mp:
                speed["parallel"] = int(mp.group(1))
    steps.sort(reverse=True)
    speed["slowest_steps"] = [{"step": n, "s": t} for t, n in steps[:3]]
    speed["timed_steps_s"] = round(sum(t for t, _ in steps), 1)
    if isinstance(speed.get("elapsed_s"), (int, float)):
        speed["untimed_s"] = round(max(0.0, float(speed["elapsed_s"]) - speed["timed_steps_s"]), 1)   # ⑪ 在背景跑 · 步驟會重疊 → 只是下限
    pt = jread(v2 / "VRN2_Phase_Timing_latest.json", {}) or {}
    if pt.get("phases"):
        top = max(pt["phases"], key=lambda p: float(p.get("seconds") or 0))
        tot = float(pt.get("total_s") or 0) or sum(float(p.get("seconds") or 0) for p in pt["phases"])
        speed["manager"] = {"total_s": tot, "slowest": top.get("phase"), "slowest_s": float(top.get("seconds") or 0), "share": round(float(top.get("seconds") or 0) / tot, 3) if tot else None}
    act = jread(v2 / "VRN2_Activate_latest.json", {}) or {}
    if isinstance(act.get("par"), dict) and act.get("par_wall"):
        seq = round(sum(float(v or 0) for v in act["par"].values()), 1)
        speed["par_block"] = {"paths": len(act["par"]), "workers": act.get("par_workers"), "wall_s": float(act["par_wall"]), "sequential_s": seq, "x": round(seq / float(act["par_wall"]), 2) if float(act["par_wall"]) else None}
    uses_cpu = bool(speed.get("cores")) and int(speed.get("threads") or 0) >= int(speed["cores"]) - 1
    speed["verdict"] = ("執行緒上限已開到 核數 − 1(設定值 · 不是實測占用)" if uses_cpu else ("執行緒上限沒開滿(%s / %s 核)" % (speed.get("threads"), speed.get("cores")) if speed.get("cores") else "沒有 ① CPU / DRAM 那列"))
    doc = {"at": _dt.datetime.now().isoformat(timespec="seconds"), "tool": "%s %s" % (NAME, VERSION), "correct": correct, "correct_verdict": c_verdict, "bad": bad_n, "review": review_n, "speed": speed,
           "rule": "正確性不符 0 才達標 · 待人工照列(REVIEW 不是成功)· 速度只報實測(不推估)· 只讀這輪已寫的檔"}

    def frac(name, short):
        c = correct.get(name)
        if not c:
            return ""
        return "%s %d / %d%s%s" % (short, c["ok"], c["total"], (" · 待人工 %d" % c["review"]) if c["review"] else "", (" · 不符 %d" % c["bad"]) if c["bad"] else "")
    doc["correct_text"] = "%s:%s" % (c_verdict, " · ".join(x for x in (frac("基本資料", "基本資料"), frac("一標題四重點", "四點"), frac("年度數據", "年度數據"), frac("四點原文核對", "原文核對")) if x) or "—")
    mg, pb = speed.get("manager") or {}, speed.get("par_block") or {}
    doc["speed_text"] = " · ".join(x for x in (
        ("收據 %.0f 秒(%d 輪)" % (float(speed["elapsed_s"]), speed["passes"])) if isinstance(speed.get("elapsed_s"), (int, float)) else "",
        ("最慢步驟 " + " / ".join("%s %.0f" % (re.split(r"[((]", r["step"])[0].strip()[:14], r["s"]) for r in speed["slowest_steps"])) if speed["slowest_steps"] else "",
        ("沒計時 ≥ %.0f 秒" % speed["untimed_s"]) if speed.get("untimed_s") else "",
        ("管理器 %.1f 秒 · 最慢 %s %.0f 秒(%.0f%%)" % (mg["total_s"], mg["slowest"], mg["slowest_s"], 100 * (mg["share"] or 0))) if mg else "",
        ("CPU %s 核 · 執行緒上限 %s · 可用 RAM %s GB%s · 平行 %s 路" % (speed["cores"], speed["threads"], speed["ram_free_gb"], (" · 忙 %.0f%%" % speed["cpu_busy_pct"]) if speed.get("cpu_busy_pct") is not None else "", speed.get("parallel", "?"))) if speed.get("cores") else "",
        ("④b %d 段 %.0f 秒(依序 %.0f 秒 · %.1f 倍)" % (pb["paths"], pb["wall_s"], pb["sequential_s"], pb["x"] or 0)) if pb else "",
        speed["verdict"]) if x)
    try:
        v2.mkdir(parents=True, exist_ok=True)
        (v2 / KPI_JSON).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as error:
        doc["write_error"] = str(error)[:160]
    return doc


def advice_for(step: str) -> str:
    for prefix, text in ADVICE:
        if str(step).startswith(prefix):
            return text
    return "看主控台該步那一行"


LAST_ERROR_HINT = "網路 → 看 VIA_Reports\\vrn2\\market\\vdf\\last_error.txt"


def advice_here(step: str, v2) -> str:
    """v0135 跟 advice_for 一樣 · 但 ⑥e 那句「看 last_error.txt」只在檔案真的在時才留(附完整路徑);不在 → 照實說這輪沒有(照著開會跳「找不到」)。"""
    text = advice_for(step)
    if LAST_ERROR_HINT in text:
        err = Path(v2) / "market" / "vdf" / "last_error.txt" if v2 else None
        if err is not None and err.is_file():
            text = text.replace(LAST_ERROR_HINT, "網路 → 看 %s" % err)
        else:
            text = text.replace(LAST_ERROR_HINT, "這輪沒有擷取錯誤檔 last_error.txt(擷取沒失敗 · 上一輪的已改名 last_error.before_<時間>.txt · 不用開)")
    return text


EVIDENCE_PY = r"""
import json, re, sys
pdf, values = sys.argv[1], json.loads(sys.argv[2])
labels = re.compile(r"price|target|close|upside|股價|目標|收盤|現價|潛在|漲幅|上漲", re.I)
contact = re.compile(r"@|\+\d{1,3}[\s-]*\d|\b\d{3,4}-\d{4}\b|tel\b|fax\b|電話|傳真", re.I)
def num(t):
    try:
        return float(str(t).replace(",", "").replace(" ", ""))
    except ValueError:
        return None
want = [(f, num(re.sub(r"[^\d.,-]", "", str(v)))) for f, v in values]
out = []
try:
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(pdf)
    for i in range(min(4, len(doc))):
        for line in doc[i].get_textpage().get_text_range().replace("\r", "\n").split("\n"):
            if not line.strip() or contact.search(line):
                continue
            ns = [num(m.group()) for m in re.finditer(r"-?\d[\d,]*(?:\.\d+)?", line)]
            hit = [f for f, w in want if w is not None and any(n is not None and abs(n - w) < 1e-6 for n in ns)]
            if hit or (labels.search(line) and re.search(r"\d", line)):
                out.append({"page": i + 1, "line": line.strip()[:200], "values": hit})
except Exception as error:
    out.append({"error": "%s: %s" % (type(error).__name__, str(error)[:160])})
out.sort(key=lambda r: (not r.get("values"), r.get("page", 0)))
print(json.dumps(out[:60], ensure_ascii=False))
"""
FIN_EVIDENCE_PY = r"""
import json, re, sys
pdf, page, item, period, value = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5]
words = [w for w in re.findall(r"[a-z]+|\d+|[\u3400-\u9fff]+", item.lower()) if len(w) >= 2][:3]
PER = re.compile(r"^(?:fy)?(?:(?:19|20)\d{2}[aefp]?|\d{2}[aefp])$", re.I)
VAL = re.compile(r"^(?:\(?-?[\d,]*\.?\d+\)?%?|n\.?a\.?|n/a|nm|n\.m\.|-+|–|—)$", re.I)
def key(t):
    d = re.sub(r"\D", "", t); l = re.sub(r"[^aefp]", "", t.lower())
    return (d[-2:], l)
want = key(period)
def norm(v):
    return re.sub(r"[\s,]", "", v.lower()).rstrip(".")
out = []
def scan(lines, how):
    heads, items = [], []
    for line in lines:
        toks = line.split()
        pers = [t for t in toks if PER.match(t)]
        if len(pers) >= 2 and any(key(t) == want or (key(t)[0] == want[0] and not want[1]) for t in pers):
            heads.append((line, pers))
        low = line.lower()
        if words and all(w in low for w in words):
            items.append((line, toks))
    for line, pers in heads[-2:]:
        out.append({"how": how, "kind": "header", "line": line.strip()[:220]})
    for line, toks in items[:3]:
        out.append({"how": how, "kind": "item", "line": line.strip()[:220]})
    if heads and items:
        line, pers = heads[-1]
        idx = next((i for i, t in enumerate(pers) if key(t) == want), None)
        if idx is None:
            idx = next((i for i, t in enumerate(pers) if key(t)[0] == want[0]), None)
        for iline, toks in items[:1]:
            vals = [t for t in toks if VAL.match(t)]
            if idx is not None and len(vals) == len(pers):
                at = vals[idx]
                out.append({"how": how, "kind": "aligned", "periods": pers, "values": vals, "at": at, "match": norm(at) == norm(value)})
            else:
                out.append({"how": how, "kind": "unaligned", "periods": pers, "values": vals})
for how, get in (("pdfium", "pdfium"), ("pdfplumber", "pdfplumber")):
    try:
        if get == "pdfium":
            import pypdfium2 as pdfium
            doc = pdfium.PdfDocument(pdf)
            lines = doc[page - 1].get_textpage().get_text_range().replace("\r", "\n").split("\n") if 1 <= page <= len(doc) else []
        else:
            import pdfplumber
            with pdfplumber.open(pdf) as d:
                lines = (d.pages[page - 1].extract_text() or "").split("\n") if 1 <= page <= len(d.pages) else []
        scan(lines, how)
    except Exception as error:
        out.append({"how": how, "error": "%s: %s" % (type(error).__name__, str(error)[:120])})
print(json.dumps(out[:24], ensure_ascii=False))
"""


def fin_fail_evidence(root: Path, vpy=None) -> list:
    """v0106:⑪ 年度數據 FAIL(值不在該頁)的證據 —— 讀原 PDF 那一頁找表頭(含該期間)與科目列,依欄位順序對齊 → 原文該期間的值 vs 冊值 →
    VRN2_FinFailEvidence_latest.json(進貼回包)。只讀。"""
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    reps = sorted((v2 / "verify_independent").glob("VRN2_IndependentVerify_*.json"), key=_mtime) if (v2 / "verify_independent").is_dir() else []
    report = jread(reps[-1], {}) if reps else {}
    src_dir = (jread(v2 / "VRN2_Input_latest.json", {}) or {}).get("source_dir") or ""
    out = []
    for r in [x for x in (report or {}).get("fin_bad") or [] if x.get("_V") == "FAIL"][:8]:
        name = str(r.get("FILENAME"))
        pdf = next((p for p in (v2 / "scope_in" / name, Path(src_dir) / name if src_dir else None) if p and p.is_file()), None)
        lines = []
        if pdf and vpy:
            try:
                done = subprocess.run([vpy, "-X", "utf8", "-c", FIN_EVIDENCE_PY, str(pdf), str(r.get("PAGE") or 1), str(r.get("ITEM") or ""), str(r.get("PERIOD") or ""), str(r.get("VALUE") or "")],
                                      capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
                lines = json.loads((done.stdout.strip().splitlines() or ["[]"])[-1])
            except Exception as error:  # noqa: BLE001
                lines = [{"error": "%s: %s" % (type(error).__name__, str(error)[:160])}]
        out.append({"file": name, "page": r.get("PAGE"), "item": r.get("ITEM"), "period": r.get("PERIOD"), "value": r.get("VALUE"), "note": r.get("_N"), "pdf": str(pdf or ""),
                    "lines": lines if pdf else [{"error": "找不到原檔(scope_in / 來源夾)"}]})
    if out:
        try:
            (v2 / "VRN2_FinFailEvidence_latest.json").write_text(json.dumps({"at": _dt.datetime.now().isoformat(timespec="seconds"), "verifier": (report or {}).get("version"), "rows": out}, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
    return out


EVIDENCE_FIELDS = ("CURRENT_PRICE_REPORT", "TARGET_PRICE", "UPSIDE_PCT", "RATING", "REPORT_DATE", "CURRENCY")


def fail_evidence(root: Path, vpy=None) -> list:
    """v0102:⑪ 基本資料 FAIL 的證據 = 冊值 + 原 PDF 前 4 頁含這些數或價格標籤的行(VRN-2 的 Python 用 pypdfium2 讀 · 只讀)→ VRN2_FailEvidence_latest.json。"""
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    reps = sorted((v2 / "verify_independent").glob("VRN2_IndependentVerify_*.json"), key=_mtime) if (v2 / "verify_independent").is_dir() else []
    report = jread(reps[-1], {}) if reps else {}
    basic = {str(r.get("FILENAME")): r for r in (jread(v2 / "output" / "VRN2_BasicInfo_latest.json", []) or []) if isinstance(r, dict)}
    src_dir = (jread(v2 / "VRN2_Input_latest.json", {}) or {}).get("source_dir") or ""
    out = []
    for row in (report or {}).get("basic") or []:
        fails = {k: v for k, v in (row.get("checks") or {}).items() if str(v).startswith("FAIL")}
        if not fails:
            continue
        name = str(row.get("FILENAME"))
        rec = basic.get(name, {})
        values = {k: rec.get(k) for k in EVIDENCE_FIELDS if rec.get(k) not in (None, "")}
        pdf = next((p for p in (v2 / "scope_in" / name, Path(src_dir) / name if src_dir else None) if p and p.is_file()), None)
        lines = []
        if pdf and vpy:
            try:
                done = subprocess.run([vpy, "-X", "utf8", "-c", EVIDENCE_PY, str(pdf), json.dumps([[k, values.get(k)] for k in ("CURRENT_PRICE_REPORT", "TARGET_PRICE", "UPSIDE_PCT") if values.get(k)])],
                                      capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
                lines = json.loads((done.stdout.strip().splitlines() or ["[]"])[-1])
            except Exception as error:  # noqa: BLE001
                lines = [{"error": "%s: %s" % (type(error).__name__, str(error)[:160])}]
        out.append({"file": name, "fails": fails, "values": values, "pdf": str(pdf or ""), "lines": lines if pdf else [{"error": "找不到原檔(scope_in / 來源夾)"}]})
    if out:
        try:
            (v2 / "VRN2_FailEvidence_latest.json").write_text(json.dumps({"at": _dt.datetime.now().isoformat(timespec="seconds"), "verifier": (report or {}).get("version"), "files": out}, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
    return out


def quality_fails(v2: Path) -> list:
    """v0102:⑥f 共識引擎品質矩陣裡 status = FAIL 的列(gate FAIL_CLOSED 的原因)。"""
    import csv
    path = Path(v2) / "consensus" / "factset_yfinance_consensus_quality_matrix.csv"
    if not path.is_file():
        return []
    try:
        with path.open(encoding="utf-8-sig", newline="") as fh:
            return [r for r in csv.DictReader(fh) if str(r.get("status", "")).upper() == "FAIL"]
    except (OSError, csv.Error):
        return []


def diagnose(root: Path, vpy=None) -> dict:
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    rep = {"at": _dt.datetime.now().isoformat(timespec="seconds"), "findings": []}

    def f(lamp, area, text, nxt=""):
        rep["findings"].append({"lamp": lamp, "area": area, "finding": text, "next": nxt})
        say(lamp, "⑥ " + area, text, nxt)
    rp = receipt_path(v2)
    receipt = jread(rp, {}) or {}
    if not receipt:
        f("RED", "收尾收據", "沒有 %s" % (v2 / RECEIPT), "啟動器沒跑完:看 ④ 的最後幾行")
        return rep
    rep["rc"] = receipt.get("rc")
    f({0: "GREEN", 2: "YELLOW"}.get(receipt.get("rc"), "RED"), "收尾收據", "%s · rc %s · %s 秒 · %d 輪%s" % (receipt.get("version"), receipt.get("rc"), receipt.get("elapsed_s"), len(receipt.get("passes") or []), (" · RoundAll 補修 %d 步(rc 不改 · 原收據 %s.before_roundall.json)" % (len((receipt.get("roundall") or {}).get("fixed") or {}), rp.stem)) if receipt.get("roundall") else "")
      + ("" if rp.name == RECEIPT else " · 沿用前版收據 %s(這輪沒跑啟動器 %s)" % (rp.name, Path(RECEIPT).stem.split("_")[-1])))
    for s in receipt.get("steps") or []:
        if s.get("lamp") not in ("GREEN",):
            f(s.get("lamp", "GRAY"), "步驟 " + str(s.get("step", ""))[:40], keep_facts(s.get("detail", "")), advice_here(s.get("step", ""), v2))   # v0123 截掉的判斷要點移到前面
    vv = jread(v2 / "VRN2_VerbatimVerify_latest.json", {}) or {}
    bad = [r for r in vv.get("rows") or [] if r.get("state") not in ("PASS",)]
    if bad:
        lamp = "RED" if any(r.get("state") == "FAIL" for r in bad) else "YELLOW"
        f(lamp, "四點原文核對", "%s · %s · 不過 %d 點:%s" % (vv.get("verdict"), json.dumps(vv.get("counts") or {}, ensure_ascii=False), len(bad), " | ".join("%s 第 %s 點 %s(%s)" % (r.get("file"), r.get("point"), r.get("state"), r.get("match") or r.get("reason") or "") for r in bad[:8])[:600]),
          "FAIL = 第二讀取器在原文找不到完整摘錄 → 貼回包(含原 PDF 檔名)給 AI;OCR_PENDING = 影像頁等 OCR")
        summ = {str(r.get("FILENAME")): r for r in (jread(v2 / "output" / "VRN2_Summary_latest.json", []) or []) if isinstance(r, dict)}
        for r in [x for x in bad if x.get("state") == "FAIL"][:6]:
            text = str((summ.get(str(r.get("file"))) or {}).get("POINT_%s" % r.get("point")) or "")
            if text:
                f("RED", "四點 FAIL 摘錄", "%s 第 %s 點(第 %s 頁 · %s):%s" % (r.get("file"), r.get("point"), r.get("page") or "?", r.get("reason") or r.get("match") or "", text[:240]),
                  "這段字要在原 PDF 找得到一字不差;找不到的那幾個字就是摘要器拼錯 / 斷行合錯的地方")
    for g in receipt.get("output_gaps") or []:
        f("YELLOW", "輸出缺項", json.dumps(g, ensure_ascii=False)[:240], "缺年度數據 → 把那幾份原 PDF 上傳給 AI 對(有年度表 = 擷取漏 · 要修);原文真的沒有年度表才算缺")
    comp = jread(v2 / "VRN2_Completion_latest.json", {}) or {}
    for i in comp.get("items") or []:
        if i.get("lamp") in ("RED", "YELLOW"):
            f(i.get("lamp"), "完成判定 · " + str(i.get("name"))[:30], str(i.get("detail", ""))[:220])
    idem = jread(v2 / "IDEMPOTENCE_latest.json", {}) or {}
    if idem and idem.get("classification") != "GREEN":
        f("RED" if idem.get("classification") == "NONDETERMINISTIC" else "YELLOW", "冪等閘", "%s · %s" % (idem.get("classification"), json.dumps((idem.get("files") or [])[:2], ensure_ascii=False)[:240]), "看 evidence_directory 第一個差異路徑")
    pt = jread(v2 / "VRN2_Phase_Timing_latest.json", {}) or {}
    if pt.get("phases"):
        top = sorted(pt["phases"], key=lambda p: -float(p.get("seconds") or 0))[:3]
        f("GRAY", "階段耗時", "總 %s 秒 · 最慢 %s" % (pt.get("total_s"), " · ".join("%s %.0f" % (p.get("phase"), float(p.get("seconds") or 0)) for p in top)))
    kpi = closeout_kpi(v2, receipt)                                           # v0135 收尾 KPI(灰燈 · 指標 · 不改結案判定)
    rep["kpi"] = {k: kpi.get(k) for k in ("correct_verdict", "bad", "review", "correct_text", "speed_text")}
    f("GRAY", "收尾 KPI · 正確性", kpi["correct_text"], "不符 > 0 → 看 ⑪ / 四點那幾列的證據;待人工 = 影像頁 OCR / 推算已標示 → 人工核對項")
    f("GRAY", "收尾 KPI · 速度(CPU / DRAM)", kpi["speed_text"] or "沒有計時資料", "最慢那一段就是下一輪要優化的地方;沒計時的秒數 = 等外部(擷取 / 共識)或沒印耗時的步驟")
    comb = jread(v2 / "output" / "VRN2_Combined_latest.json", None)
    cons = jread(v2 / "consensus" / "VRN2_Consensus_latest.json", {}) or {}
    if isinstance(comb, list) and comb:
        n = int(cons.get("year_n") or _dt.date.today().year)
        want = COMBINED_HEAD + ["%d_DILUTED_EPS_FACTSET" % y for y in (n, n + 1, n + 2)] + ["%d_PER_FACTSET" % y for y in (n, n + 1, n + 2)] + COMBINED_TAIL
        cols = list(comb[0].keys())
        tail_bs = cols[-2:] == ["BROKER_EN", "SOURCE"]                       # v0131 ⑬a 實體欄在最後兩欄 → 欄序照 ConsensusJoin 清單比(兩欄另記)
        cols = cols[:-2] if tail_bs else cols
        empty = {c: sum(1 for r in comb if not str(r.get(c) or "").strip()) for c in ("TARGET_PRICE(ADJ)", "FACTSET_TARGET_PRICE_MEDIAN", "YFINANCE_TARGET_PRICE_MEDIAN", "%d_DILUTED_EPS_FACTSET" % n)}
        cctx = closeout_context(root)                                     # v0104 空格照原因分(原文沒有目標價不是缺)
        gaps, gap_owner = cctx["combined_gaps"], cctx["combined_owner"]
        f("GREEN" if cols == want and gap_owner is None else "YELLOW", "Combined 冊", "%d 列 · 欄序%s%s · 空格 %s%s" % (len(comb), "正確" if cols == want else "不同(%s)" % ([c for c in want if c not in cols][:4] or [c for c in cols if c not in want][:4]),
                                                                                                         " · 最後兩欄 BROKER_EN / SOURCE(⑬a)" if tail_bs else "", json.dumps(empty, ensure_ascii=False),
          (" · 原因 " + json.dumps(gaps, ensure_ascii=False)) if gaps else ""),
          "" if gap_owner is None else "原文沒有目標價 = 不是缺;沒有市場資料 = ⑥e;鉅亨 404 / 來源沒有這欄 = 資料源本來沒有;其他看 STATUS 欄")
    else:
        f("YELLOW", "Combined 冊", "沒有 output\\VRN2_Combined_latest.json", "⑥f 沒跑:看 ⑥f 那行")
    pg = page_fragments(v2)                                                   # v0133
    if pg:
        f(pg[0], "頁面分割檔", pg[1], pg[2])
    pf = points_format(v2)                                                    # v0132
    if pf:
        f(pf[0], "四點 / 主題與摘要", pf[1], pf[2])
    wb = v2 / "VRN2_Workbench_latest.html"
    if wb.is_file():
        page = wb.read_text(encoding="utf-8", errors="replace")
        miss = [label for mark, label in WORKBENCH_MARKS if mark not in page]
        f("GREEN" if not miss else "YELLOW", "Workbench U/I", "%s · %s" % (wb, "雙語表頭 / 靠上 / 千分位 / 自動縮放 / 輸出夾格 / 第一區 都在" if not miss else "缺 " + "、".join(miss)))
    else:
        f("YELLOW", "Workbench U/I", "沒有 %s" % wb, "⑤ 自動修會重渲染")
    step_e = next((s for s in receipt.get("steps") or [] if str(s.get("step", "")).startswith("⑥e")), {})
    err = v2 / "market" / "vdf" / "last_error.txt"
    if step_e.get("lamp") not in (None, "GREEN") and err.is_file():
        whole = err.read_text(encoding="utf-8", errors="replace")
        f("YELLOW", "⑥e 擷取錯誤(last_error.txt)", last_error_digest(whole), "VDF 引擎自己的錯誤(VRN-2 只讀不改)· 網路 / 憑證 / 套件 → 照錯誤處理;整段在貼回包 vrn2/market/vdf/last_error.txt")
        if VDF_BUSY in whole:                                                 # v0117
            lk = vdf_lock_state(v2)
            now = ("鎖還在 · " + lk["why"]) if lk.get("exists") else "鎖現在已不在(移開了 / 擷取跑完)"
            f("YELLOW", "⑥e 擷取鎖擋住(RUNNING.lock)", "VDF 引擎看到 market\\vdf\\RUNNING.lock 就停(上一個擷取被強制結束 · 鎖沒清)· 現在:%s" % now,
              "PID 已不在 → RoundAll ⑤ 自動修會移開鎖並重抓(跑 repair);PID 還在 → 等它跑完或確認它停了")
        if "Existing VIA network bridge denied" in whole:                   # v0103
            f("YELLOW", "⑥e MOPS 財報被拒(VIA 網路工具 DENY)", "VDF 引擎打 MOPS(公開資訊觀測站)財報時,VIA 鎖版網路工具的合規層回 DENY → PermissionError;VDF / VRN-2 照規則不繞道 → 沒有歷史財報 → ⑬b 無歷史",
              "要不要放行 mops.twse.com.tw 是 VCGC(鎖版網路工具)的決定;價格 / 還原價(TWSE / TPEX / Yahoo)不受影響")
    run_c = (receipt.get("consensus") or {}).get("run") or {}
    cons_rec = jread(v2 / "consensus" / "VRN2_Consensus_latest.json", {}) or {}
    if cons_rec.get("yf_404") or cons_rec.get("yf_ticker_map"):
        ym = cons_rec.get("yf_ticker_map") or {}
        f("YELLOW" if cons_rec.get("yf_404") else "GREEN", "⑥f Yahoo 代號", "對應表 %s 筆 · 上櫃 .TWO %d(%s)· Yahoo 404:%s" % (ym.get("codes", 0), len(ym.get("tpex") or []), ",".join((ym.get("tpex") or [])[:12]), ",".join(cons_rec.get("yf_404") or []) or "無"),
          "" if not cons_rec.get("yf_404") else "404 的代號 Yahoo 沒有 → 共識只有 FactSet;若是上櫃卻還是 .TW → 市場冊沒有它的 yfinance_ticker(先讓 ⑥e 綠)")
    elif run_c.get("why"):
        rep.setdefault("consensus_why", run_c.get("why"))
    market = jread(v2 / "market" / "VRN2_Market_latest.json", {}) or {}
    if market.get("per_file"):
        st = {}
        for r in market["per_file"].values():
            st[r.get("status", "?")] = st.get(r.get("status", "?"), 0) + 1
        f("GREEN" if set(st) <= {"OK"} else "YELLOW", "市場資料", "%s · %s" % (str(market.get("ts", ""))[:19], json.dumps(st, ensure_ascii=False)))
    tps = jread(v2 / "market" / TP_SYNC, {}) or {}                            # v0120 ConsensusJoin v0105 的證據(資訊列 · 缺的照 Combined 那列分)
    if tps:
        vq = tps.get("vdf") or {}
        f("GRAY", "TARGET_PRICE(ADJ) 同步還原 · ⑥e 錨點", "%s · VDF status %s · CLOSE_MISMATCH %s" % (tps.get("why", ""), vq.get("status") or "—",
          "、".join("%s %s 列" % (c, v.get("mismatch")) for c, v in sorted((vq.get("tickers") or {}).items()) if v.get("mismatch")) or "無"))
    purge = jread(v2 / STORE_PURGE, {}) or {}
    if purge:
        f("GRAY" if purge.get("lamp") != "RED" else "RED", "增量庫 MOPS 列", "%s · %s" % (purge.get("why", ""), purge.get("folder") or ""))
    hist = jread(v2 / "VRN2_HistoryAlign_latest.json", {}) or {}
    if hist:
        f(hist.get("lamp", "GRAY"), "歷史對齊", str(hist.get("why", ""))[:240])
    store = jread(v2 / "VRN2_OutputStore_latest.json", {}) or {}
    if store:
        f(store.get("lamp", "GRAY"), "長線 Parquet 庫", "%s · %s · 累計 %s" % (store.get("output_dir", "未設定"), store.get("store_engine", ""), json.dumps(store.get("totals") or {}, ensure_ascii=False)))
    integ = jread(v2 / "VRN2_Integrate_latest.json", {}) or {}
    if integ:
        f(integ.get("lamp", "GRAY"), "舊資料庫整合", "%s · %s" % (integ.get("state"), str(integ.get("why", ""))[:200]))
    req = jread(Path(root) / "functional modules" / "VRN2" / "contract" / "VRN2_NUMBER_REQUEST_latest.json", {}) or {}
    if req:
        f("GRAY", "SSOT-ID 請求", "待核號 %d · 提案 %s · 自撞 %d(等 VCGC 核發)" % (len(req.get("pending") or []), (req.get("counts") or {}).get("proposals", 0), len(req.get("self_conflicts") or [])))
    fpick = (receipt.get("market") or {}).get("fetch_python") or {}
    if fpick and not fpick.get("python"):
        rows = fpick.get("candidates") or []
        f("YELLOW", "⑥e 擷取 Python(VDF 版本界線)", "沒有合界線的 · " + " | ".join("%s(%s):%s" % (r.get("how"), r.get("py_version"), " ".join((r.get("missing") or []) + ["匯入失敗 " + x for x in r.get("import_failed") or []]) or "?") for r in rows)[:600],
          "交 VCGC 建 via_tw_fetch(帶界線):" + " ; ".join(vcgc_fetch_commands()[2:]))
    elif fpick.get("python"):
        f("GREEN", "⑥e 擷取 Python(VDF 版本界線)", "%s · %s" % (fpick.get("python"), fpick.get("requirements_from", "")))
    qf = quality_fails(v2)
    if qf:
        codes = sorted({str(r.get("code")) for r in qf})
        f("YELLOW", "⑥f 共識閘 FAIL 列", "%d 列 · 代號 %s · %s" % (len(qf), ",".join(codes[:12]), " | ".join("%s %s 實際 %s 應為 %s(%s)" % (r.get("code"), r.get("check_id"), r.get("actual"), r.get("expected"), str(r.get("note", ""))[:60]) for r in qf[:6]))[:700],
          "共識引擎(原樣內附)品質閘不過就 FAIL_CLOSED;FactSet 沒有覆蓋的代號(未評等 / 新上市)= 真的沒有,其餘看 quality_matrix.csv")
    vinst = jread(v2 / "VRN2_VCGCInstall_latest.json", {}) or {}
    if vinst:                                                                 # v0113 啟動器 v0178 ③:VCGC 安裝閘沒裝起來的套件(24 小時內不重試)
        must = sorted(k for k, v in vinst.items() if (v or {}).get("kind") == "必裝")
        rest = sorted(k for k in vinst if k not in must)
        def _why(k):
            v = vinst.get(k) or {}
            return "%s(%s · %s)" % (k, v.get("day", ""), str(v.get("why", ""))[:80])
        if must:
            f("YELLOW", "③ 環境檢查 · VCGC 安裝閘沒裝起來(必裝)", " · ".join(_why(k) for k in must)[:300],
              "交 VCGC:via-install %s(VRN-2 不 pip · 24 小時內不重試 · 要重試先設 VIA_VRN2_INSTALL_RETRY=1)" % " ".join(must))
        if rest:
            f("GRAY", "③ 環境檢查 · VCGC 安裝閘沒裝起來(選裝)", " · ".join(_why(k) for k in rest)[:300], "選裝 · 不擋 · 要裝:via-install %s" % " ".join(rest))
    nd = cons_rec.get("net_deny") or {}
    if nd:                                                                    # v0112
        f("YELLOW", "⑥f VIA 網路工具 DENY", "%s · %s" % (str(nd.get("note") or "")[:200], "同意閘未開(操作員決定)" if nd.get("gate_closed") else "合規 DENY(VCGC 決定)"),
          "不重試、不換道直連;同意閘是操作員的環境變數(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT)· VRN-2 不代設")
    elif cons_rec.get("net_tool"):
        f("GREEN", "⑥f 經 VIA 網路工具", str(cons_rec.get("net_tool"))[:200])
    elif cons_rec and not cons_rec.get("net_engine") and not net_gate_open():
        f("YELLOW", "⑥f 共識還沒經 VIA 網路工具", "這份共識是直連引擎抓的(%s)· 同意閘未開 → 這輪沒重抓(現有共識不動)" % Path(str(cons_rec.get("engine") or "?")).name,
          "要經網路工具重抓:操作員在同一個 PowerShell 先設 $env:VIA_NET_CONSENT='YES' 與 $env:VIA_SCRAPE_CONSENT='YES' 再跑 · VRN-2 不代設")
    gap = cons_rec.get("source_gap") or {}
    if gap:                                                                   # v0110 ConsensusJoin v0103 重試後仍抓不到
        tries = cons_rec.get("retries") or []
        f("YELLOW", "⑥f 鉅亨這次沒給資料", "%d 檔 · %s · 重試 %d 次(等 %s 秒)· 這幾檔不納入閘、其他代號照評 · Combined 那幾列寫「鉅亨這次沒給資料」" % (
            len(gap), " | ".join("%s 抓了 %s 次:%s" % (c, (v or {}).get("tries"), str((v or {}).get("why") or "")[:80]) for c, v in sorted(gap.items())[:6]),
            len(tries), " / ".join(str(t.get("wait_s")) for t in tries) or "—"),
          "鉅亨對這幾檔回的頁沒有資料(例:ASSIGNED_JSON_NOT_FOUND = 頁面沒有 __NEXT_DATA__)· 不是 VRN-2 的程式 · 下輪再抓")
    reps = sorted((v2 / "verify_independent").glob("VRN2_IndependentVerify_*.json"), key=_mtime) if (v2 / "verify_independent").is_dir() else []
    if reps:
        ver = str((jread(reps[-1], {}) or {}).get("version") or "?")
        num = re.search(r"_v(\d{4})$", ver)
        new_enough = bool(num) and int(num.group(1)) >= 114                # v0108:v0114 起年度 FAIL 依欄位對齊(v0113 起 BADITEM 先用第二種讀法)
        f("GREEN" if new_enough else "YELLOW", "⑪ 驗證器版本", "%s · %s" % (ver, reps[-1].name),
          "" if new_enough else "還是舊驗證器(v0114 以前:年度 FAIL / BADITEM 只用字元框讀法)→ 套件 v0178 的 runtime 沒還原進 functional modules\\VRN2?看 ④ 的 runtime 那行")
    for ev in fail_evidence(root, vpy):
        err = next((r["error"] for r in ev["lines"] if r.get("error")), "")
        per = []                                                          # v0103 逐值:每個冊值各列數字相等的行(跳過 Email / 電話)
        for k in ("CURRENT_PRICE_REPORT", "TARGET_PRICE", "UPSIDE_PCT"):
            if ev["values"].get(k):
                rows = [r for r in ev["lines"] if k in (r.get("values") or [])][:2]
                per.append("%s %s → %s" % (k, ev["values"][k], " / ".join("第 %s 頁「%s」" % (r.get("page"), r.get("line")) for r in rows) if rows else "前 4 頁沒有這個數"))
        f("YELLOW", "⑪ 基本資料 FAIL 證據", "%s · %s · %s" % (ev["file"], " / ".join("%s %s" % (k, str(v)[:70]) for k, v in ev["fails"].items()), " | ".join(per)[:700] or err or "前 4 頁沒有對到的行"),
          "冊值與原文那行對不上 = 擷取取錯數;原文那行就是對的值 = 驗證器誤判。整份在 VRN2_FailEvidence_latest.json(貼回包裡)")
    for ev in fin_fail_evidence(root, vpy):                               # v0106 ⑪ 年度數據 FAIL:原文表頭 + 科目列對齊
        al = next((x for x in ev["lines"] if x.get("kind") == "aligned"), None)
        heads = [x["line"] for x in ev["lines"] if x.get("kind") == "header"][:1]
        items = [x["line"] for x in ev["lines"] if x.get("kind") == "item"][:1]
        err = next((x["error"] for x in ev["lines"] if x.get("error")), "")
        tag = "" if not al else ("(驗證器讀法 · 原文相符)" if al["match"] else "(擷取對錯欄)")
        verdict = ("原文 %s 這一欄是 %r(冊值 %r)→ %s" % (ev["period"], al["at"], ev["value"], "冊值 = 原文,是驗證器讀法沒找到" if al["match"] else "冊值 ≠ 原文,擷取對錯欄")) if al else "原文表頭與科目列對不齊(欄數不同或找不到)· 要人看"
        f("YELLOW", "⑪ 年度數據 FAIL 證據" + tag, "%s 第 %s 頁 · %s %s = %r · %s · 表頭「%s」· 科目列「%s」%s" % (ev["file"], ev["page"], ev["item"], ev["period"], ev["value"], verdict,
          heads[0] if heads else "沒找到", items[0] if items else "沒找到", (" · " + err) if err and not al else ""),
          "整份在 VRN2_FinFailEvidence_latest.json(貼回包裡)· 擷取對錯欄 → 改擷取;冊值 = 原文 → 改驗證器;對不齊 → 看原 PDF 那一頁")
    digests = sorted((v2 / "verify_independent").glob("*.digest.txt"), key=_mtime) if (v2 / "verify_independent").is_dir() else []
    if digests:
        head = digests[-1].read_text(encoding="utf-8", errors="replace").splitlines()[:3]
        f("GRAY", "獨立驗證摘要", "%s · %s" % (digests[-1].name, " / ".join(h.strip() for h in head)[:240]))
    return rep


# ===== 9b. ⑧ 收尾頁(v0104 · HTML U/I · CLOSE OUT)=====
CLOSEOUT_HTML = "VRN2_CloseoutUI_latest.html"
CLOSEOUT_JSON = "VRN2_CloseoutUI_latest.json"
OWNERS = (("VRN-2", "VRN-2 要修", "VRN-2 自己的程式 / 輸出還有問題 → 貼回包給 AI 修(出新版號 · 舊版不動)"),
          ("VCGC", "交 VCGC", "環境安裝 / 鎖版網路工具放行 / 核號是 VCGC 的決定 · VRN-2 只檢查、照規則不繞道"),
          ("人工", "人工核對", "影像頁 OCR 摘錄 · 驗證器標的待核對值 · 缺年度數據 → 先看原 PDF 再判(擷取錯 / 驗證器誤判 / 原文真的沒有)"),
          ("資料源", "資料源沒有", "外部來源本來就沒有(鉅亨沒有這檔的 FactSet 頁 404 · Yahoo / TWSE 沒有這天)· 已附證據 · 不是 VRN-2 的錯"),
          ("提醒", "提醒(不擋)", "管理器自己標「提醒 · 不擋完成」/ 剔除列帶理由在 Rejected 冊"),
          ("人工已核", "人工已核", "操作員看過原文、親手打 --confirm 記下(VRN2_HumanConfirm.json)· 內容變了會再列出 · 不計入結案狀態"),
          ("彙總", "彙總", "啟動器的 rc 由各步驟燈號而來 → 看分項"))
OWNER_RANK = {"VRN-2": 3, "VCGC": 2, "人工": 1.5, "資料源": 1}
STATES = {"OPEN": ("未結案", "VRN-2 還有 %d 項要修"), "BLOCKED": ("等 VCGC", "VRN-2 側沒有待修 · %d 項等 VCGC 決定 / 安裝"),
          "REVIEW": ("等人工核對", "VRN-2 側沒有待修 · %d 項要人看原文"), "DATA_GAP": ("資料源缺口", "VRN-2 側結案 · %d 項是外部來源沒有(已附證據)"),
          "PASS": ("結案", "全綠(或只剩提醒)")}
_NO_PAGE = re.compile(r"statusCode=404|頁面或商品不存在|鉅亨沒有 FactSet 頁")
_TRANSIENT = re.compile(r"ASSIGNED_JSON_NOT_FOUND|NEXT_DATA_NOT_OBJECT|PAGE_PROPS_NOT_OBJECT|JSON_DECODE_FAILED|HTTP_GET_FAILED|HTTP_STATUS_(?:408|425|429|5\d\d)"
                        r"|HTTP Error (?:408|425|429|5\d\d)|timed out|[Tt]imeout|Connection ?(?:[Rr]eset|aborted|refused)|RemoteDisconnected|IncompleteRead|Temporary failure")   # v0110 同 ConsensusJoin v0103
_PERMANENT = re.compile(r"HTTP Error (?:400|401|403|404|410)\b")
SCRAPE_OPEN = {"YES", "I_ACCEPT_RESPONSIBLE_SCRAPING"}                   # v0112 同 CGC_MDL224_ScrapeGate(只讀 · 不設)


def net_gate_open(env=None) -> bool:
    """v0112 VIA 網路工具的雙同意閘開不開(操作員設的環境變數;本檔永不代設)。"""
    env = os.environ if env is None else env
    return env.get("VIA_NET_CONSENT") == "YES" and (env.get("VIA_SCRAPE_CONSENT") or "") in SCRAPE_OPEN
_LISTS = re.compile(r"(?:鉅亨沒有 FactSet 頁\(404\)|鉅亨這次沒給資料\(抓了 \d+ 次\)暫)不納入閘:[\d,]+")   # v0110 整批摘要裡的代號清單(不是這一列自己的原因)


def gate_rows(v2) -> tuple:
    """v0110 共識品質閘不過的列 → (404 代號, 一時抓不到的代號, 其他代號)· 分法同 ConsensusJoin v0103。"""
    nopage, transient, other = set(), set(), set()
    for r in quality_fails(v2) if Path(v2).is_dir() else []:
        code, text = str(r.get("code") or "").strip(), "%s %s" % (r.get("actual") or "", r.get("note") or "")
        if _NO_PAGE.search(text):
            nopage.add(code)
        elif str(r.get("check_id") or "") == "FETCH_PIPELINE" and _TRANSIENT.search(text) and not _PERMANENT.search(text):
            transient.add(code)
        else:
            other.add(code)
    return nopage, transient, other


def combined_consensus_only(gaps: dict) -> bool:
    """v0110 Combined 算到 VRN-2 的空格全是「共識缺」(⑥f 沒抓到的後果)→ 收尾頁跟 ⑥f 算同一件事。"""
    adj = [w for w in (gaps.get("TARGET_PRICE(ADJ)") or {}) if not re.search(r"原文沒有目標價|沒有市場資料|代號不是台股 4 碼|報告日前沒有日資料|MISSING|沒有目標價或還原因子", w)]
    cons = [w for col, d in gaps.items() if col not in ("TARGET_PRICE(ADJ)", "_files") and isinstance(d, dict) for w in d if w.startswith("共識缺:") and not re.search(r"yfinance|via_tw_fetch|擷取環境", w)]
    return not adj and bool(cons)


def combined_gaps(comb, no_cov=(), fetch_env_ok=None, gap=()) -> tuple:
    """v0104 Combined 空格照原因分 → ({欄: {原因: 筆數}}, 負責方 | None):原文沒有目標價 = 不是缺(None)· 沒有市場資料 → 擷取環境不合就 VCGC、否則資料源 ·
    報告日前沒有日資料 / 沒有還原因子 → 資料源 · 共識沒有這檔(鉅亨 404)→ 資料源 · 共識缺 yfinance / via_tw_fetch → VCGC · 共識有這檔但來源沒有這欄 → 資料源 · 其他 → VRN-2。"""
    gaps, owner, files = {}, None, {}
    eps = sorted(c for c in ((comb or [{}])[0] or {}) if re.fullmatch(r"\d{4}_DILUTED_EPS_FACTSET", str(c)))[:1]

    def add(col, why, who, fname=""):
        nonlocal owner
        gaps.setdefault(col, {})
        gaps[col][why] = gaps[col].get(why, 0) + 1
        if who and fname and len(files.setdefault(why, [])) < 6 and fname not in files[why]:   # v0106 哪幾份檔(原文沒有目標價不列)
            files[why].append(fname)
        if who and (owner is None or OWNER_RANK[who] > OWNER_RANK[owner]):
            owner = who
    for r in comb or []:
        if not isinstance(r, dict):
            continue
        st = str(r.get("STATUS") or "")
        m0 = re.match(r"\s*(\d{4,6})", str(r.get("TICKER") or ""))
        code = m0.group(1) if m0 else ""
        if not str(r.get("TARGET_PRICE(ADJ)") or "").strip():
            if not str(r.get("TARGET_PRICE") or "").strip():
                add("TARGET_PRICE(ADJ)", "原文沒有目標價", None)
            else:
                m = re.search(r"TARGET_PRICE\(ADJ\): 缺:([^|]*)", st)
                why = m.group(1).strip() if m else "沒有說明"
                fname = str(r.get("FILENAME") or "")
                if "沒有市場資料" in why:
                    add("TARGET_PRICE(ADJ)", "沒有市場資料(⑥e)", "VCGC" if fetch_env_ok is False else "資料源", fname)
                elif "代號不是 4 碼" in why:                                  # v0106:冊裡 TICKER 空白 → 人工(原文有沒有印代號)· 有值但不是台股 4 碼 → 資料源
                    tk = str(r.get("TICKER") or "").strip()
                    add("TARGET_PRICE(ADJ)", "基本資料冊代號不是台股 4 碼(TICKER %s)" % (repr(tk) if tk else "空白"), "資料源" if tk else "人工", fname)
                elif re.search(r"報告日前沒有日資料|MISSING|沒有目標價或還原因子", why):
                    add("TARGET_PRICE(ADJ)", re.sub(r"\d{4}-\d{2}-\d{2}|\d+(?:\.\d+)?%?", "#", why)[:40], "資料源", fname)   # v0120 日期 / 比值不拆類
                else:
                    add("TARGET_PRICE(ADJ)", why[:40], "VRN-2", fname)
        for col in ["FACTSET_TARGET_PRICE_MEDIAN", "YFINANCE_TARGET_PRICE_MEDIAN"] + eps:
            if col in r and not str(r.get(col) or "").strip():
                st_row = _LISTS.sub("", st)                                    # v0110 整批摘要的代號清單不算這一列的原因
                m = re.search(r"CONSENSUS: 缺:([^|]*)", st_row)
                fname = str(r.get("FILENAME") or "")
                if (code and code in no_cov) or _NO_PAGE.search(st_row):
                    add(col, "鉅亨沒有這檔的 FactSet 頁(404)", "資料源", fname)
                elif (code and code in gap) or "鉅亨這次沒給資料" in st_row:
                    add(col, "鉅亨這次沒給資料(暫缺 · 下輪再抓)", "資料源", fname)
                elif "VIA 網路工具 DENY" in st_row:                              # v0112
                    closed = "操作員的決定" in st_row or "同意閘" in st_row
                    add(col, "VIA 網路工具 DENY(%s)" % ("同意閘未開 · 操作員決定" if closed else "合規 · VCGC"), "人工" if closed else "VCGC", fname)
                elif "共識引擎這次沒有產出" in st_row:
                    add(col, "共識引擎這次沒有產出(整批沒抓到)", "資料源", fname)
                elif not code:                                                 # v0111 代號不是台股 4 碼 → 共識不查(同調整後目標價的規則)
                    tk = str(r.get("TICKER") or "").strip()
                    add(col, "代號不是台股 4 碼(TICKER %s)· 共識只查台股" % (repr(tk) if tk else "空白"), "資料源" if tk else "人工", fname)
                elif m:
                    why = m.group(1).strip()
                    add(col, "共識缺:" + why[:40], "VCGC" if re.search(r"yfinance|via_tw_fetch|擷取環境", why) else "VRN-2", fname)
                else:
                    add(col, "共識有這檔 · 來源沒有這欄", "資料源", fname)
    if files:
        gaps["_files"] = files
    return gaps, owner


def closeout_context(root) -> dict:
    """收尾頁判負責方要的事實(只讀):MOPS 被 VIA 網路工具 DENY · 擷取環境合不合 VDF 界線 · 鉅亨沒有 FactSet 頁的代號 · 共識閘別的不過 · Combined 空格原因。"""
    v2 = Path(root) / "VIA_Reports" / "vrn2" if root else Path(".")
    err = v2 / "market" / "vdf" / "last_error.txt"
    text = err.read_text(encoding="utf-8", errors="replace") if err.is_file() else ""
    receipt = jread(receipt_path(v2), {}) or {}
    fpick = (receipt.get("market") or {}).get("fetch_python")
    cons = jread(v2 / "consensus" / "VRN2_Consensus_latest.json", {}) or {}
    no_cov = {str(c) for c in (cons.get("no_coverage") or {})}
    q404, qtr, other = gate_rows(v2)                                          # v0110 一時抓不到另算(不再當成「別的不過」)
    no_cov |= q404
    ctx = {"receipt": bool(receipt), "mops_deny": "Existing VIA network bridge denied" in text, "vdf_lock": vdf_lock_state(v2), "vdf_busy": VDF_BUSY in text,
           "e_incomplete": any(str(x.get("step", "")).startswith("⑥e") and x.get("lamp") in ("YELLOW", "RED") for x in receipt.get("steps") or []), "fetch_env_ok": (bool(fpick.get("python")) if isinstance(fpick, dict) else None),
           "no_cov": no_cov - other - qtr, "gate_other": other, "gate_transient": qtr, "source_gap": {str(c): v for c, v in (cons.get("source_gap") or {}).items()},
           "cj_v0103": "retries" in cons, "engine_no_output": cons.get("engine_no_output"), "net_deny": cons.get("net_deny"), "net_tool": cons.get("net_tool")}
    comb = jread(v2 / "output" / "VRN2_Combined_latest.json", None)
    ctx["combined_gaps"], ctx["combined_owner"] = combined_gaps(comb if isinstance(comb, list) else [], ctx["no_cov"], ctx["fetch_env_ok"], set(ctx["source_gap"]))
    ctx["combined_now"] = isinstance(comb, list) and bool(comb)
    ctx["tp_sync"] = jread(v2 / "market" / TP_SYNC, {}) or {}                  # v0120 ⑥e 錨點 + 同步還原
    miss = {}
    for r in ((jread(v2 / "market" / "VRN2_Market_latest.json", {}) or {}).get("per_file") or {}).values():
        if isinstance(r, dict) and r.get("status") == "MISSING":
            why = "非台股代號(範圍外)" if "代號不是 4 碼" in str(r.get("reason") or "") else str(r.get("reason") or "?")[:30]
            miss[why] = miss.get(why, 0) + 1
    ctx["market_missing"] = miss
    return ctx


def owner_of(row: dict, ctx: dict):
    """一列結果的負責方(綠 / 灰 → None)· 認不出來的一律 VRN-2(寧可把 VRN-2 留在未結案,也不把別人的事說成結案)。回 (負責方, 理由)。"""
    lamp, step, detail = row.get("lamp"), str(row.get("step", "")), str(row.get("detail", ""))
    if lamp in ("GREEN", "GRAY", None):
        return None
    text = step + " " + detail
    if step.startswith("② CPU"):                                             # v0106
        return "提醒", "CPU 被別的程式佔用 · 啟動器自動降平行路數(只會慢 · 不影響結果)"
    if re.match(r"(⑤ 修 · ⑥e|⑥ 步驟 ⑥e 市場擷取)", step) and re.search(r"逾時 \d+ 秒", detail):      # v0118 RoundAll 自己的重抓上限(先於擷取鎖)
        return "VRN-2", "RoundAll 重抓 ⑥e 到上限被停 → 上限 %d 秒 · v0119 起不抓 MOPS 財報(只剩價格)· 再跑 repair 會重抓" % market_fetch_sec()
    if re.match(r"(⑤ 修 · 市場資料比歷史對齊新|⑥ 步驟 ⑬b|⑥ 歷史對齊)", step) and ctx.get("e_incomplete") and not ctx.get("mops_deny"):   # v0118
        return "VRN-2", "⑥e 財報還沒抓完(上一輪重抓逾時)→ 歷史對齊跟著不完整 · ⑥e 抓完再看這項"
    if "擷取鎖" in step or ((ctx.get("vdf_busy") or VDF_BUSY in detail) and re.match(r"⑥ (步驟 ⑥e 市場擷取|⑥e 擷取錯誤)", step)):   # v0117 VDF 引擎被擷取鎖擋住
        lk = ctx.get("vdf_lock") or {}
        if lk.get("exists") and not lk.get("stale"):
            return "人工", "另一個 VDF 擷取還在跑(%s)→ 等它跑完或確認它停了;VRN-2 不動還在用的鎖" % lk.get("why", "")
        if lk.get("exists"):
            return "VRN-2", "上一個擷取被強制結束、鎖沒清 → 跑 repair:⑤ 自動修會移開過期鎖並重抓 ⑥e"
        return "VRN-2", "擷取鎖已不在(移開了)· ⑥e 這輪還沒重抓成 → 再跑 repair(⑤ 重抓 ⑥e)· 還是失敗看 last_error.txt"
    if step.startswith("①b VIA 加速器"):                                     # v0116 鎖冊 / 加速器是 VCGC 管的
        return "VCGC", "VIA 工具鎖冊與加速器對不上 → VCGC 對鎖冊(VRN-2 不改鎖冊 · 照跑)"
    if "③b OCR" in step:                                                      # v0114 啟動器 v0158 不建 OCR venv · 不 pip
        return "VCGC", "OCR 隔離環境沒就緒 → VCGC 建(環境工具 · 隔離境 · 建法在這列)· VRN-2 不建不 pip · OCR 照舊排佇列"
    if step.startswith("② 磁碟"):                                            # v0113 磁碟空間是這台機器的事(VRN-2 不刪檔)
        return "人工", "磁碟可用不到 2 GB → 操作員清出空間(OCR / 快取 / 增量庫要用)· VRN-2 不刪使用者的檔"
    if ctx.get("receipt") and (step == "⑥ 收尾收據" and " rc " in detail or step.startswith("④ 跑啟動器") and re.search(r"rc [12] ", detail)):
        return "彙總", "啟動器 rc 由各步驟燈號合成 · 分項在下面各列"
    if "不擋完成" in detail or step.startswith("⑥ 完成判定 · 輸出值驗證"):
        return "提醒", "管理器標「提醒 · 不擋完成」/ 剔除列帶理由(output\\VRN2_Rejected_latest)"
    if re.search(r"③ 環境檢查|② VRN-2 套件|② 擷取 Python|⑥e 擷取 Python", step):
        return "VCGC", "缺套件 / 擷取環境不合 VDF 界線 → VCGC 安裝(VRN-2 只檢查 · 不 pip)"
    if re.search(r"輸出", step) and re.search(r"未選|未設定|沒有選", detail):
        return "人工", "在 Workbench 左欄「選擇輸出夾…」選一個(操作員決定)"
    if re.search(r"增量庫|Parquet 庫", step) and "pyarrow" in detail:
        return "VCGC", "沒有 duckdb → pyarrow 備援(資料照寫)· 裝 duckdb 交 VCGC"
    text_m = re.sub(r"不用 MOPS[^·|]*|MOPS 財報移[^·|]*|_mops_quarantine\S*|MOPS 財報已經不在", "", text)          # v0120 「不用 MOPS」的說明字不是 DENY
    if re.search(r"MOPS|network bridge denied", text_m) or "網路工具 DENY" in text_m and not re.search(r"⑥f|⑥ Combined 冊", step):   # v0112 ⑥f 共識的 DENY 下面分
        return "VCGC", "VIA 鎖版網路工具 DENY MOPS(公開資訊觀測站)→ 放不放行是 VCGC 的決定 · VDF / VRN-2 不繞道"
    if "⑥e" in step or step.startswith("⑥ 市場資料"):
        if ctx.get("fetch_env_ok") is False or re.search(r"沒有合 VDF|匯入失敗|缺 yfinance", detail):
            return "VCGC", "擷取環境不合 VDF 界線 → VCGC 建 via_tw_fetch(帶界線)"
        if step.startswith("⑥ 市場資料"):                          # 價格 / 還原價不經 MOPS:缺的檔是來源沒有
            return "資料源", "TWSE / TPEX / Yahoo 沒有這檔 / 這天的價格(MISSING 的檔看 market\\VRN2_Market_latest.json)"
        if ctx.get("mops_deny"):
            return "VCGC", "VDF 引擎打 MOPS 財報被 VIA 網路工具 DENY(價格照抓)→ VCGC 決定"
        if re.search(r"失敗 0\b", detail) and not re.search(r"擷取 RED|逾時|Traceback|致命錯", detail):    # v0120 VDF rc 2 PARTIAL(跑 N 次 · 失敗 0)
            return "資料源", e_partial_reason(ctx)
        return "VRN-2", ""
    if ("⑬b" in step or step.startswith("⑥ 歷史對齊")) and ctx.get("mops_deny"):
        return "VCGC", "沒有歷史財報 = MOPS 被 DENY 的結果"
    if step.startswith("⑥ Combined 冊"):
        if re.search(r"欄序不同|沒有 output", detail):
            return "VRN-2", "Combined 冊欄序不對 / 沒組出來"
        own = ctx.get("combined_owner")
        return (own or "資料源"), "空格原因:%s" % json.dumps(ctx.get("combined_gaps") or {}, ensure_ascii=False)[:200]
    if step.startswith("⑤ 修") and re.search(r"擷取環境缺|缺 yfinance|缺 requests", detail):   # v0122 ⑤ 自動修的列寫「擷取環境缺 … 交 VCGC」(重組 Combined 時共識欄留空)
        return "VCGC", "⑤ 自動修照跑 · 共識欄留空是擷取環境缺套件(requests / yfinance)→ VCGC 建 via_tw_fetch(VRN-2 不 pip)"
    if "⑥f" in step and "快照補位" in detail:                               # v0126 Combined 已用碟上快照補位(快照句裡也有「同意閘未開」→ 先比對這條)
        return "提醒", ("Combined 共識欄已用碟上快照補位(ASOF 見列內 · 非本輪抓)· 要最新共識:操作員開閘"
                        "($env:VIA_NET_CONSENT = 'YES'; $env:VIA_SCRAPE_CONSENT = 'YES')再跑一次(auto = repair)會重抓並蓋掉快照 · VRN-2 不代設")
    if "⑥f" in step and "同意閘未開" in detail:                             # v0125 ⑥f 的 DENY 說明列沒有對到共識字樣 → 以前落到預設 VRN-2(桌機 12:31 整輪 · 合併後整項被標 VRN-2)
        return "人工", ("同意閘是操作員的環境變數 · PowerShell 視窗貼 $env:VIA_NET_CONSENT = 'YES'; $env:VIA_SCRAPE_CONSENT = 'YES'"
                        "(cmd 視窗:set VIA_NET_CONSENT=YES 與 set VIA_SCRAPE_CONSENT=YES)· 開了再跑一次(auto = repair)會重抓共識補回 Combined 共識欄 · VRN-2 不代設 · 不換道直連")
    if "⑥f" in step and "合規 DENY" in detail:
        return "VCGC", "VIA 網路工具合規 DENY → 放不放行是 VCGC 的決定 · 不繞道"
    if "⑥f" in step:
        if "Yahoo 代號" in step:
            return "資料源", "Yahoo 沒有這些代號"
        if "共識還沒經 VIA 網路工具" in step:                                 # v0112
            return "人工", "同意閘是操作員的決定(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT)· 開了 repair 會經網路工具重抓 · VRN-2 不代設"
        if "共識閘 FAIL 列" in step or "鉅亨這次沒給" in step or re.search(r"共識 (YELLOW|RED)|共識合併 v\d{4} · run", detail):
            if re.search(r"缺 yfinance|擷取環境缺", detail) or ctx.get("fetch_env_ok") is False and "共識 GREEN" not in detail:
                return "VCGC", "共識要 yfinance(擷取環境)→ VCGC 建 via_tw_fetch"
            nd = ctx.get("net_deny")                                         # v0112 經 VIA 網路工具的引擎被 DENY:不重試 · 不換道
            if nd:
                if nd.get("gate_closed"):
                    return "人工", ("VIA 網路工具同意閘未開(%s)· 操作員決定:要抓就在同一個 PowerShell 先設 $env:VIA_NET_CONSENT='YES' 與 "
                                   "$env:VIA_SCRAPE_CONSENT='YES' 再跑(VRN-2 不代設 · 不換道直連)" % str(nd.get("note") or "")[:60])
                return "VCGC", "VIA 網路工具合規 DENY(%s)→ 放不放行是 VCGC 的決定 · 不繞道" % str(nd.get("note") or "")[:80]
            if ctx.get("engine_no_output"):                                   # v0110 引擎這次沒有產出(品質矩陣 / 矩陣都是上次的 · 不看)
                return "資料源", ("共識引擎這次整批沒抓到(%s)· 上次的矩陣不沿用 · 網路被擋(VIA 網路工具 / 代理)→ 交 VCGC · 鉅亨沒回 → 下輪再抓"
                                  % str((ctx["engine_no_output"] or {}).get("last") or "")[:80])
            if ctx.get("gate_other"):                                         # v0110 404 / 一時抓不到以外的不過
                return "VRN-2", "共識閘有 404 / 一時抓不到以外的不過(%s)→ 看 consensus\\factset_yfinance_consensus_quality_matrix.csv" % ",".join(sorted(ctx["gate_other"]))
            if ctx.get("gate_transient") and not ctx.get("cj_v0103"):
                return "VRN-2", ("%s 一時抓不到(第一次有):ConsensusJoin v0103 以前拿掉 404 代號再跑時代號清單變了 → 引擎 checkpoint 對不上 → 整批重抓"
                                 " → v0103 起沿用今天抓到的 · ⑤ 自動修用 v0103 重跑 ⑥f" % ",".join(sorted(ctx["gate_transient"])))
            if ctx.get("gate_transient"):
                return "資料源", "鉅亨整批沒給資料(%s · ConsensusJoin v0103 重試後仍抓不到)· 下輪再抓" % ",".join(sorted(ctx["gate_transient"]))
            if ctx.get("source_gap"):
                tries = max(int((v or {}).get("tries") or 1) for v in ctx["source_gap"].values())
                return "資料源", "鉅亨這次沒給 %s 的資料(抓了 %d 次仍沒有 · 下輪再抓)%s · 其他代號閘照評" % (
                    ",".join(sorted(ctx["source_gap"])), tries, (" · 沒有 FactSet 頁(404):%s" % ",".join(sorted(ctx["no_cov"]))) if ctx.get("no_cov") else "")
            if ctx.get("no_cov"):
                return "資料源", "鉅亨沒有 %s 的 FactSet 頁(404)· 其他代號閘照評" % ",".join(sorted(ctx["no_cov"]))
            return "VRN-2", ""
        if re.search(r"Combined (YELLOW|RED)", detail):
            if ctx.get("combined_owner") is None and ctx.get("combined_now"):     # v0105:啟動器當時的 Combined 黃 · ⑤ 重組後只剩原文沒有目標價
                return "提醒", "⑥f 那時的 Combined 黃已被 ⑤ 重組蓋過 · 現在的 Combined 只剩原文沒有目標價的空格(不是缺)"
            return (ctx.get("combined_owner") or "資料源"), "Combined 空格原因:%s" % json.dumps(ctx.get("combined_gaps") or {}, ensure_ascii=False)[:200]
        return "VRN-2", ""
    if "四點" in step:
        if lamp == "RED" or "FAIL 摘錄" in step:
            return "VRN-2", "摘要器的摘錄跟原文不一樣(一字不差才算)"
        return "人工", "影像頁(OCR)摘錄要對原圖"
    if step.startswith("⑥ 輸出缺項") or step.startswith("⑥ 完成判定 · 輸出冊"):
        return "人工", "先把那幾份原 PDF 上傳給 AI 對:原文有年度表 = 擷取漏(要修 · 欣銓 3264 / Daiwa-6278 就是 · 管理器 v0258 已補 · 華南 6143 管理器 v0259 已補);原文真的沒有年度表才算缺"
    if "⑪" in step:
        dk = re.search(r"'DUPKEY': (\d+)", detail)
        if dk and int(dk.group(1)) > 0 and "FAIL 證據" not in step:                # v0109:驗證器自己寫「錯值 / 分不出」→ 輸出冊的事
            return "VRN-2", ("年度數據同鍵兩值 DUPKEY %s(同一列同科目同期間兩個不同的值 · 並排的另一張表 / 沒有列號)→ 管理器 v0257 起處理(改名 / 剔除)"
                             "· 舊輸出冊要整輪重跑" % dk.group(1))
        if "年度數據 FAIL 證據" in step and re.search(r"擷取對錯欄|驗證器讀法", step):   # v0106:原文對齊得出結論 → VRN-2 要修(擷取或驗證器)
            return "VRN-2", "原文表頭 + 科目列依欄位對齊得出結論(見內容)· 擷取對錯欄 → 改擷取;冊值 = 原文 → 改驗證器"
        if lamp == "RED" or re.search(r"逾時|Traceback", detail):
            return "VRN-2", "驗證器沒跑完(逾時 / 例外)"
        if "驗證器版本" in step:
            return "VRN-2", "還在用舊驗證器 → runtime 沒還原"
        return "人工", "驗證器標的待核對值:冊值 vs 原文那行(貼回包 VRN2_FailEvidence_latest.json · 獨立驗證摘要)"
    if "SSOT-ID" in step:
        return "VCGC", "等 VCGC 核號"
    return "VRN-2", ""


def closeout_root(item: dict, ctx: dict) -> str:
    """v0109 同一件事的幾列 → 同一個根(收尾頁只列一次 · 數負責方算一件):⑪b 與收據的 ⑪ = 同一份驗證結果 · 四點原文核對與「輸出缺項 · 四點原文核對」=
    同一批 OCR 摘錄 · ⑥e 步驟列 / last_error / MOPS 說明 = 同一個 MOPS DENY。認不出來的不合併(空字串)。"""
    step, detail, owner = str(item.get("step", "")), str(item.get("detail", "")), item.get("owner")
    if re.match(r"(⑪b 重跑獨立驗證|⑥ 步驟 ⑪ 獨立驗證)", step):
        return "⑪ 獨立驗證"
    if owner == "人工" and ("四點原文核對" in step or (step.startswith("⑥ 輸出缺項") and "四點原文核對" in detail)):
        return "人工|四點原文 OCR"
    if owner == "VCGC" and ctx.get("mops_deny") and re.match(r"⑥ (步驟 ⑥e 市場擷取|⑥e 擷取錯誤|⑥e MOPS)", step):
        return "VCGC|⑥e MOPS DENY"
    if "擷取鎖" in step or (ctx.get("vdf_busy") and re.match(r"⑥ (步驟 ⑥e 市場擷取|⑥e 擷取錯誤)", step)):   # v0117 ⑥e 步驟列 / last_error / 擷取鎖說明 = 同一個擷取鎖
        return "%s|⑥e 擷取" % owner                                         # v0118 跟 ⑥e 其他列同一個根
    if re.match(r"(⑤ 修 · ⑥e|⑥ 步驟 ⑥e 市場擷取|⑥ ⑥e 擷取錯誤)", step):             # v0118 ⑤ 重抓 / 步驟列 / last_error = 同一次擷取
        return "%s|⑥e 擷取" % owner
    if re.match(r"(⑤ 修 · 市場資料比歷史對齊新|⑥ 步驟 ⑬b|⑥ 歷史對齊)", step):      # v0118 ⑬b 三列 = 同一次對齊;⑥e 沒抓完 → 併進 ⑥e
        return ("%s|⑥e 擷取" if ctx.get("e_incomplete") else "%s|⑬b 歷史對齊") % owner
    if "⑥f" in step and "Yahoo 代號" not in step:                          # v0110 ⑥f 步驟列 · 共識閘 FAIL 列 · 鉅亨這次沒給 · ⑤ 修 ⑥f = 同一次共識
        return "⑥f 共識"
    if step.startswith("⑥ Combined 冊") and owner == "VRN-2" and combined_consensus_only(ctx.get("combined_gaps") or {}):   # v0110 VRN-2 的空格全是 ⑥f 的後果
        return "⑥f 共識"
    return ""


def merge_same(items: list, ctx: dict) -> list:
    """v0109 同一個根的列合成一列:負責方取最重的(VRN-2 > VCGC > 人工 > 資料源)· 燈取最差的 · 內容取負責方最重那列 · 另見哪幾列寫進「為什麼」。順序照第一次出現。"""
    groups, order = {}, []
    for it in items:
        k = closeout_root(it, ctx)
        key = k or ("#%d" % len(order))
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(it)
    out = []
    for key in order:
        members = groups[key]
        if len(members) == 1:
            out.append(members[0])
            continue
        lead = max(members, key=lambda m: (OWNER_RANK.get(m.get("owner"), 0), -members.index(m)))
        worst = min((m.get("lamp") for m in members), key=lambda l: {"RED": 0, "YELLOW": 1}.get(l, 2))
        also = [m["step"] for m in members if m is not lead]
        out.append(dict(lead, lamp=worst, also=also, why=(str(lead.get("why") or "") + " · 同一件事另見:" + "、".join(also))[:500]))
    return out


def closeout_state(items: list) -> tuple:
    """v0104 結案狀態:VRN-2 有項目 → OPEN · 否則有 VCGC → BLOCKED · 有人工 → REVIEW · 有資料源 → DATA_GAP · 都沒有 → PASS(提醒 / 彙總不算)。
    BLOCKED / REVIEW / DATA_GAP 都不是成功;VRN-2 側結案 = 不是 OPEN。"""
    n = {}
    for it in items:
        n[it["owner"]] = n.get(it["owner"], 0) + 1
    for state, owner in (("OPEN", "VRN-2"), ("BLOCKED", "VCGC"), ("REVIEW", "人工"), ("DATA_GAP", "資料源")):
        if n.get(owner):
            return state, STATES[state][1] % n[owner], n
    return "PASS", STATES["PASS"][1], n


def _h(t) -> str:
    import html as _html
    return _html.escape(str(t if t is not None else ""), quote=True)


def _uri(p) -> str:
    try:
        return Path(p).resolve().as_uri()
    except (ValueError, OSError):
        return ""


CLOSEOUT_CSS = r'''
:root{--bg:#f3f5f9;--surface:#ffffff;--surface-2:#f8fafc;--ink:#0f172a;--ink-2:#334155;--mute:#64748b;--line:#e2e8f0;--line-2:#cbd5e1;
--accent:#2563eb;--accent-ink:#ffffff;--accent-soft:#e7eefe;--green:#15803d;--yellow:#b45309;--red:#b91c1c;--gray:#64748b;--violet:#6d28d9;--cyan:#0e7490;
--chip-vrn2:var(--red);--chip-vcgc:var(--violet);--chip-human:var(--yellow);--chip-src:var(--cyan);--chip-note:var(--gray);--chip-sum:var(--gray);
--code:#f1f5f9;--shadow:0 1px 2px rgba(15,23,42,.05),0 6px 20px rgba(15,23,42,.06);--radius:14px;color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0a0f1c;--surface:#111a2c;--surface-2:#0d1526;--ink:#e2e8f0;--ink-2:#cbd5e1;--mute:#94a3b8;--line:#1f2b44;--line-2:#2c3b5a;
--accent:#7ba3ff;--accent-ink:#0a0f1c;--accent-soft:#16233f;--green:#4ade80;--yellow:#fbbf24;--red:#f87171;--gray:#94a3b8;--violet:#a78bfa;--cyan:#22d3ee;
--code:#0b1222;--shadow:0 1px 2px rgba(0,0,0,.45),0 10px 28px rgba(0,0,0,.35);color-scheme:dark}}
:root[data-theme=dark]{--bg:#0a0f1c;--surface:#111a2c;--surface-2:#0d1526;--ink:#e2e8f0;--ink-2:#cbd5e1;--mute:#94a3b8;--line:#1f2b44;--line-2:#2c3b5a;
--accent:#7ba3ff;--accent-ink:#0a0f1c;--accent-soft:#16233f;--green:#4ade80;--yellow:#fbbf24;--red:#f87171;--gray:#94a3b8;--violet:#a78bfa;--cyan:#22d3ee;
--code:#0b1222;--shadow:0 1px 2px rgba(0,0,0,.45),0 10px 28px rgba(0,0,0,.35);color-scheme:dark}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:14px/1.6 "Segoe UI Variable","Segoe UI","Microsoft JhengHei UI","Microsoft JhengHei","PingFang TC","Noto Sans TC",system-ui,-apple-system,sans-serif;-webkit-font-smoothing:antialiased}
a{color:var(--accent)}h1{font-size:18px;margin:0;letter-spacing:.2px}h2{font-size:15px;margin:0;letter-spacing:.2px}
.sticky{position:sticky;top:0;z-index:20}
.topbar{display:flex;flex-wrap:wrap;gap:12px 20px;align-items:center;justify-content:space-between;padding:12px 24px;background:var(--surface);background:color-mix(in srgb,var(--surface) 90%,transparent);backdrop-filter:saturate(1.4) blur(10px);border-bottom:1px solid var(--line)}
.brand{display:flex;gap:12px;align-items:center;min-width:0}.mark{flex:none;display:grid;place-items:center;width:38px;height:38px;border-radius:11px;color:#fff;font-weight:800;font-size:13px;letter-spacing:.3px;background:linear-gradient(135deg,#2563eb,#7c3aed)}
.sub{color:var(--mute);font-size:12px;overflow-wrap:anywhere}.tools{display:flex;gap:10px;align-items:center;flex-wrap:wrap}
.pill{display:inline-flex;align-items:center;gap:8px;border-radius:999px;padding:5px 12px;font-weight:700;font-size:13px;border:1px solid currentColor;background:color-mix(in srgb,currentColor 9%,transparent)}
.pill::before{content:"";width:8px;height:8px;border-radius:50%;background:currentColor}
.iconbtn{border:1px solid var(--line-2);background:var(--surface);color:var(--ink);border-radius:10px;padding:6px 12px;cursor:pointer;font:inherit;font-size:13px}
.iconbtn:hover{border-color:var(--accent);color:var(--accent)}
.tabs{display:flex;gap:4px;overflow-x:auto;padding:6px 24px;background:var(--surface);background:color-mix(in srgb,var(--bg) 92%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
section[id]{scroll-margin-top:118px}
.tabs a{flex:none;text-decoration:none;color:var(--ink-2);padding:5px 12px;border-radius:8px;font-size:13px}.tabs a:hover{background:var(--surface);color:var(--accent)}
.s-OPEN{color:var(--red)}.s-BLOCKED{color:var(--violet)}.s-REVIEW{color:var(--yellow)}.s-DATA_GAP{color:var(--cyan)}.s-PASS{color:var(--green)}
main{max-width:1320px;margin:0 auto;padding:20px 24px 48px;display:grid;grid-template-columns:minmax(0,1fr);gap:18px}
.card,.panel,.kpi{background:var(--surface);border:1px solid var(--line);border-radius:var(--radius);box-shadow:var(--shadow);min-width:0}
.panel{padding:18px 20px}.panel>header{display:flex;flex-wrap:wrap;gap:8px 16px;align-items:baseline;justify-content:space-between;margin-bottom:12px}
.count{color:var(--mute);font-size:12px}
.hero{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr) minmax(0,1.15fr);gap:18px}
.card{padding:18px 20px}.eyebrow{text-transform:uppercase;letter-spacing:1.2px;font-size:11px;color:var(--mute);font-weight:700;margin-bottom:8px}
.state{border-radius:12px;padding:12px 16px;border:1.5px solid currentColor;background:color-mix(in srgb,currentColor 8%,transparent)}
.state b{font-size:22px;display:block;letter-spacing:.3px}.state span{font-size:13px;color:var(--ink-2)}
.big{font-size:15px;margin:14px 0 0;color:var(--ink)}.note{color:var(--mute);font-size:12px;margin:12px 0 0}
.actions{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}
.primary{display:inline-flex;align-items:center;gap:6px;background:var(--accent);color:var(--accent-ink);border-radius:10px;padding:8px 14px;text-decoration:none;font-weight:600}
.ghost{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line-2);color:var(--ink);border-radius:10px;padding:7px 13px;text-decoration:none}
.primary:hover{filter:brightness(1.08)}.ghost:hover{border-color:var(--accent);color:var(--accent)}
.ringwrap{display:flex;gap:18px;align-items:center;flex-wrap:wrap}
.donut{flex:none;width:136px;height:136px;border-radius:50%;display:grid;place-items:center}
.donut>div{width:96px;height:96px;border-radius:50%;background:var(--surface);display:grid;place-items:center;text-align:center;line-height:1.15}
.donut b{font-size:26px;font-variant-numeric:tabular-nums}.donut small{display:block;color:var(--mute);font-size:11px}
.legend{list-style:none;margin:0;padding:0;display:grid;gap:6px;font-size:13px}.legend li{display:flex;align-items:center;gap:8px}.legend b{margin-left:auto;font-variant-numeric:tabular-nums;padding-left:16px}
.stack{display:flex;height:10px;border-radius:999px;overflow:hidden;background:var(--line);margin:4px 0 14px}.stack span{display:block;height:100%;background:var(--c)}
.owners{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px}
.owner{border:1px solid var(--line);border-left:4px solid var(--c);border-radius:10px;padding:8px 10px;background:var(--surface-2)}
.owner b{font-size:13px}.owner .n{float:right;font-weight:800;font-size:18px;color:var(--c);font-variant-numeric:tabular-nums}.owner p{margin:4px 0 0;color:var(--mute);font-size:11.5px;line-height:1.45}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px}.kpi{padding:12px 16px}
.kpi .k{color:var(--mute);font-size:12px}.kpi .v{font-size:26px;font-weight:750;font-variant-numeric:tabular-nums;line-height:1.25}
.v.green{color:var(--green)}.v.yellow{color:var(--yellow)}.v.red{color:var(--red)}.v.gray{color:var(--gray)}
.chip{display:inline-block;border-radius:999px;padding:1px 9px;font-size:12px;font-weight:650;color:#fff;background:var(--c);white-space:nowrap}
.c-VRN-2{--c:var(--chip-vrn2)}.c-VCGC{--c:var(--chip-vcgc)}.c-人工{--c:var(--chip-human)}.c-資料源{--c:var(--chip-src)}.c-提醒{--c:var(--chip-note)}.c-彙總{--c:var(--chip-sum)}
.lamp{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px;vertical-align:middle;flex:none}.l-GREEN{background:var(--green)}.l-YELLOW{background:var(--yellow)}.l-RED{background:var(--red)}.l-GRAY{background:var(--gray)}
.flow{list-style:none;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:6px}
.flow li{display:inline-flex;align-items:center;max-width:100%;border:1px solid var(--line);border-radius:999px;padding:3px 11px 3px 9px;font-size:12.5px;background:var(--surface-2);color:var(--ink-2)}
.flow li span.t{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.flow li.f-RED{border-color:var(--red)}.flow li.f-YELLOW{border-color:color-mix(in srgb,var(--yellow) 55%,var(--line))}
.filters{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px;align-items:center}
.seg{display:inline-flex;flex-wrap:wrap;gap:4px;padding:3px;border:1px solid var(--line);border-radius:12px;background:var(--surface-2)}
.seg button{border:0;background:transparent;color:var(--ink-2);border-radius:9px;padding:5px 12px;cursor:pointer;font:inherit;font-size:13px}
.seg button.on{background:var(--surface);color:var(--accent);font-weight:650;box-shadow:var(--shadow)}
.filters input{flex:1;min-width:200px;border:1px solid var(--line-2);background:var(--surface);color:var(--ink);border-radius:10px;padding:7px 12px;font:inherit}
.filters input:focus,.iconbtn:focus-visible,.seg button:focus-visible{outline:2px solid var(--accent);outline-offset:1px}
.tablewrap{overflow:auto;max-height:70vh;border:1px solid var(--line);border-radius:12px}
table{border-collapse:separate;border-spacing:0;width:100%}th,td{text-align:left;vertical-align:top;padding:9px 12px;border-bottom:1px solid var(--line)}
th{position:sticky;top:0;z-index:1;background:var(--surface-2);font-size:12px;color:var(--mute);font-weight:650;white-space:nowrap}
tbody tr:hover td{background:color-mix(in srgb,var(--accent) 5%,transparent)}tbody tr:last-child td{border-bottom:0}
td.next code.cmd{display:block;margin-top:6px;padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:var(--panel-2,transparent);color:var(--ink);font:12px/1.4 Consolas,monospace;user-select:all;-webkit-user-select:all;overflow-wrap:anywhere;cursor:text}td.lampcell{white-space:nowrap}td.stepcell{min-width:160px;font-weight:600;color:var(--ink-2)}td.detail{max-width:560px;overflow-wrap:anywhere}td.next{max-width:380px;color:var(--mute);overflow-wrap:anywhere}
tr.empty td{color:var(--mute);text-align:center;padding:22px}
dl.facts{display:grid;grid-template-columns:minmax(140px,240px) 1fr;gap:0;margin:0;border:1px solid var(--line);border-radius:12px;overflow:hidden}
dl.facts dt,dl.facts dd{margin:0;padding:8px 12px;border-bottom:1px solid var(--line)}dl.facts dt{color:var(--mute);background:var(--surface-2);font-size:13px}dl.facts dd{overflow-wrap:anywhere}
.links{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:10px}
.links a,.links span{display:block;border:1px solid var(--line);border-radius:12px;padding:10px 12px;text-decoration:none;color:var(--ink);background:var(--surface-2)}
.links a{border-left:3px solid var(--accent)}.links a:hover{border-color:var(--accent);background:var(--accent-soft)}
.links .miss{color:var(--mute);border-style:dashed}.links small{display:block;color:var(--mute);font-size:11px;overflow-wrap:anywhere;margin-top:2px}
.cmd{display:flex;gap:8px;align-items:flex-start;margin:8px 0}.cmd code{flex:1;background:var(--code);border:1px solid var(--line);border-radius:10px;padding:9px 12px;font:12px/1.55 "Cascadia Mono",Consolas,ui-monospace,monospace;overflow-wrap:anywhere}
.cmd button{flex:none;border:1px solid var(--line-2);background:var(--surface);color:var(--ink);border-radius:10px;padding:7px 12px;cursor:pointer;font:inherit;font-size:13px}.cmd button:hover{border-color:var(--accent);color:var(--accent)}
footer{color:var(--mute);font-size:12px;text-align:center;padding:0 16px 28px}
.toast{position:fixed;left:50%;bottom:24px;transform:translateX(-50%) translateY(20px);opacity:0;pointer-events:none;background:var(--ink);color:var(--bg);border-radius:10px;padding:8px 16px;font-size:13px;transition:opacity .2s,transform .2s;z-index:30}
.toast.show{opacity:1;transform:translateX(-50%) translateY(0)}
@media (max-width:1080px){.hero{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.hero .statecard{grid-column:1/-1}}
@media (max-width:640px){.sticky{position:static}.topbar{padding:10px 16px}.tabs{padding:6px 16px}main{padding:14px 16px 32px}.hero{grid-template-columns:minmax(0,1fr)}
dl.facts{grid-template-columns:1fr}.kpis{grid-template-columns:repeat(3,minmax(0,1fr))}.kpi .v{font-size:20px}.tablewrap{max-height:none;border:0}
#items thead{display:none}#items,#items tbody,#items tr,#items td{display:block;width:100%}#items tr{border:1px solid var(--line);border-radius:12px;padding:8px 10px;margin-bottom:8px}
#items td{border:none;padding:2px 0;max-width:none}#items td.lampcell{display:inline-block;width:auto;margin-left:8px}#items td:first-child{display:inline-block;width:auto}}
@media print{.sticky{position:static}.tabs,.iconbtn,.filters,.cmd button,.toast{display:none}body{background:#fff}.card,.panel,.kpi{box-shadow:none}.tablewrap{max-height:none;overflow:visible}}
'''

CLOSEOUT_JS = r'''
(function(){var d=document,root=d.documentElement,KEY='vrn2-closeout-theme';
function store(v){try{if(v){localStorage.setItem(KEY,v);}else{localStorage.removeItem(KEY);}}catch(e){}}
function saved(){try{return localStorage.getItem(KEY)||'';}catch(e){return '';}}
var tb=d.getElementById('theme'),names={'':'主題:跟系統','light':'主題:淺色','dark':'主題:深色'},order=['','light','dark'];
function setTheme(v){if(v){root.setAttribute('data-theme',v);}else{root.removeAttribute('data-theme');}if(tb){tb.textContent=names[v]||names[''];}}
setTheme(saved());if(tb){tb.addEventListener('click',function(){var cur=root.getAttribute('data-theme')||'',nx=order[(order.indexOf(cur)+1)%order.length];setTheme(nx);store(nx);});}
var toast=d.getElementById('toast'),tt=null;function say(t){if(!toast){return;}toast.textContent=t;toast.classList.add('show');clearTimeout(tt);tt=setTimeout(function(){toast.classList.remove('show');},1600);}
var own='全部',q='',rows=[].slice.call(d.querySelectorAll('#items tbody tr[data-owner]')),empty=d.getElementById('empty'),cnt=d.getElementById('shown');
function apply(){var n=0;rows.forEach(function(tr){var ok=(own==='全部'||tr.dataset.owner===own)&&(!q||tr.textContent.toLowerCase().indexOf(q)>=0);tr.style.display=ok?'':'none';if(ok){n++;}});
if(empty){empty.hidden=!(rows.length&&n===0);}if(cnt){cnt.textContent='顯示 '+n+' / '+rows.length+' 項';}}
d.querySelectorAll('.seg button').forEach(function(b){b.addEventListener('click',function(){own=b.dataset.owner;d.querySelectorAll('.seg button').forEach(function(x){x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',x===b?'true':'false');});apply();});});
var s=d.getElementById('q');if(s){s.addEventListener('input',function(){q=s.value.toLowerCase();apply();});}
d.addEventListener('keydown',function(e){if(e.key==='/'&&s&&d.activeElement!==s&&!/input|textarea/i.test((d.activeElement||{}).tagName||'')){e.preventDefault();s.focus();}});
function copied(b){b.textContent='已複製';say('已複製到剪貼簿');setTimeout(function(){b.textContent='複製';},1500);}
d.querySelectorAll('.cmd button').forEach(function(b){b.addEventListener('click',function(){var t=b.parentNode.querySelector('code').textContent;
if(navigator.clipboard&&window.isSecureContext!==false){navigator.clipboard.writeText(t).then(function(){copied(b);},function(){fallback(t,b);});}else{fallback(t,b);}});});
function fallback(t,b){var a=d.createElement('textarea');a.value=t;a.setAttribute('readonly','');a.style.position='fixed';a.style.opacity='0';d.body.appendChild(a);a.select();try{d.execCommand('copy');copied(b);}catch(e){say('複製失敗:請手動選取');}d.body.removeChild(a);}
apply();})();
'''


# ===== 9b. v0136 財務數字驗算結果矩陣 · VRN-2 視覺規格冊 =====
VISUAL_SPEC_FAMILY = "VRN2_UI_VisualSpec_SSOT"                                 # v0136 VRN-2 自己的視覺規格冊(字級從冊來 · 本檔只決定套到哪個選擇器)
VISUAL_SPEC_REL = ("functional modules", "VRN")
VISUAL_SPEC_GIT = "VeritasIntelligenceAnalytics/functional modules/VRN"
VISUAL_SPEC_MIN = "v0101"                                                     # 「字小一點」從 v0101 起;更舊的冊照舊字級並照實寫
_SPEC_LEN = re.compile(r"^(?:\d{1,2}(?:\.\d{1,2})?px|clamp\(\d{1,2}(?:\.\d)?px,\d(?:\.\d{1,2})?vw,\d{1,2}(?:\.\d)?px\))$")
_SPEC_FONT = re.compile(r'^[A-Za-z0-9 ,"\-]{3,200}$')
SPEC_TYPE_MAP = (("small_px", ".sub,.count,.note,.kpi .k,.chip,.flow li,.eyebrow,.links small,.vm-sum"),
                 ("control_px", ".pill,.iconbtn,.tabs a,.seg button,.legend,.owner b,.big,.state span,.filters input,.cmd button"),
                 ("h1_px", "h1"), ("h2_px", "h2"), ("th_px", "th"), ("td_px", "td"), ("owner_text_px", ".owner p"), ("state_title_px", ".state b"),
                 ("kpi_value_px", ".kpi .v,.donut b"), ("owner_num_px", ".owner .n"), ("code_px", "td.next code.cmd,.cmd code"), ("facts_px", "dl.facts dt,dl.facts dd"),
                 ("link_px", ".links a,.links span"), ("footer_px", "footer"), ("toast_px", ".toast"), ("mark_px", ".mark"), ("matrix_num_px", "#vmatrix td.num"))
CLOSEOUT_WRAP_CSS = (                                                          # v0136 版面修正(不是字級 · 不是顏色):摘要與格子自動換行 · 頁面不橫向捲動
    "th{white-space:normal}th,td{overflow-wrap:anywhere}"
    ".flow li{border-radius:12px;min-width:0}.flow li span.t{white-space:normal;overflow:visible;text-overflow:clip;overflow-wrap:anywhere}"
    ".sub,.state span,.big,.note,.legend li,.owner p,.kpi .k,.kpi .v,dl.facts dt,dl.facts dd,.links a,.links span,.links small{overflow-wrap:anywhere;min-width:0}"
    ".tabs{flex-wrap:wrap;overflow-x:visible}.kpis,.hero,.owners,.links{min-width:0}table{table-layout:auto;max-width:100%}"
    ".vmwrap{max-height:none}#vmatrix td,#vmatrix th{vertical-align:top}#vmatrix td.num{text-align:right;font-variant-numeric:tabular-nums;overflow-wrap:normal}"
    "#vmatrix th,#vmatrix td.grp{word-break:keep-all}#vmatrix td.item{font-weight:600;color:var(--ink-2);min-width:8em}#vmatrix td.grp{color:var(--mute)}#vmatrix td.src small,#vsources small{display:block;color:var(--mute)}"
    "#vmatrix tr.st-UNVERIFIED td,#vmatrix tr.st-STALE td,#vmatrix tr.st-NA td{color:var(--mute)}.vm-sum{display:flex;flex-wrap:wrap;gap:4px 14px;margin:0 0 10px;color:var(--ink-2)}"
    ".vm-sum b{font-variant-numeric:tabular-nums}.vm-badge{display:inline-block;border:1px solid currentColor;border-radius:999px;padding:0 7px;margin-left:4px}"
    "@media (max-width:900px){#vmatrix thead{display:none}#vmatrix,#vmatrix tbody,#vmatrix tr,#vmatrix td{display:block;width:100%}"
    "#vmatrix tr{border:1px solid var(--line);border-radius:12px;padding:8px 10px;margin-bottom:8px}#vmatrix td{border:none;padding:2px 0;text-align:left}#vmatrix td.num{display:inline-block;width:auto;margin-right:14px;text-align:left}"
    "#vmatrix td[data-k]::before{content:attr(data-k) '：';color:var(--mute)}}"
    "@media print{#vmatrix tr{break-inside:avoid}}")


def _spec_lock(doc: dict) -> str:
    body = {"tokens": doc.get("tokens") or {}, "closeout_page": doc.get("closeout_page") or {}}
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _spec_ver(name: str) -> str:
    m = re.search(r"_(v\d{4})\.json$", str(name))
    return m.group(1) if m else ""


def _spec_len(value):
    """規格冊的長度值 → CSS 長度(數字 = px · 字串只收 Npx / clamp(Npx,Nvw,Npx))· 不合 → None(不套 · 防注入)。"""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and 6 <= float(value) <= 40:
        return ("%gpx" % float(value))
    if isinstance(value, str) and _SPEC_LEN.match(value.strip()):
        return value.strip()
    return None


def spec_files(root=None, script=None) -> list:
    """v0136 視覺規格冊候選(只讀):本檔旁 → 本檔所在 VIA 樹的 functional modules\\VRN → --root 的 functional modules\\VRN。回 [(版號, 路徑)],新版在前。"""
    here = Path(script or __file__).resolve().parent
    dirs = [here]
    for p in [here] + list(here.parents):
        if is_via_root(p):
            dirs.append(p.joinpath(*VISUAL_SPEC_REL))
            break
    if root:
        dirs.append(Path(root).joinpath(*VISUAL_SPEC_REL))
    seen, out = set(), []
    for d in dirs:
        try:
            found = list(d.glob(VISUAL_SPEC_FAMILY + "_v*.json")) if d.is_dir() else []
        except OSError:
            found = []
        for f in found:
            v = _spec_ver(f.name)
            if v and v not in seen:
                seen.add(v)
                out.append((v, f))
    return sorted(out, key=lambda t: t[0], reverse=True)


def _git_spec(root):
    """v0136 本機沒有規格冊(HandleAll 只取出本檔)→ 讀本機 git 已抓下的 origin/main 那一版(git show · 只讀 · 不連外)。回 (文字, 出處) 或 (None, 原因)。"""
    if not root:
        return None, "沒有 VIA 根"
    name = "%s_%s.json" % (VISUAL_SPEC_FAMILY, VISUAL_SPEC_MIN)
    try:
        top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=20)
        if top.returncode != 0:
            return None, "VIA 根不是 git 倉"
        for ref in ("origin/main", "main"):
            got = subprocess.run(["git", "-C", top.stdout.strip(), "show", "%s:%s/%s" % (ref, VISUAL_SPEC_GIT, name)], capture_output=True, timeout=20)
            if got.returncode == 0 and got.stdout:
                return got.stdout.decode("utf-8", "replace"), "git %s:%s" % (ref, name)
    except (OSError, subprocess.SubprocessError) as error:
        return None, "git 讀不到(%s)" % type(error).__name__
    return None, "git 的 origin/main / main 都沒有 %s" % name


def visual_spec(root=None, script=None) -> dict:
    """v0136 讀 VRN-2 視覺規格冊尾版 → 核鎖(tokens + closeout_page 的 SHA-256 要等於冊上寫的)→ 收尾頁字級。
    沒冊 / 鎖對不上 / 版本比 v0101 舊 → 不套(照舊字級)· 燈黃 · 頁面照實寫原因(不寫成已套用)。"""
    out = {"applied": False, "lamp": "YELLOW", "version": "", "path": "", "style_id": "", "closeout": {}, "font": "", "line_height": None, "skipped": [], "why": ""}
    text, where = None, ""
    for v, f in spec_files(root, script):
        try:
            text, where = f.read_text(encoding="utf-8"), str(f)
            break
        except OSError as error:
            out["skipped"].append("%s 讀不到(%s)" % (f.name, type(error).__name__))
    if text is None:
        text, where = _git_spec(root)
        if text is None:
            out["why"] = "找不到視覺規格冊 %s_v*.json(本檔旁 / functional modules\\VRN / %s)· 收尾頁照舊字級" % (VISUAL_SPEC_FAMILY, where)
            return out
    try:
        doc = json.loads(text)
    except ValueError as error:
        out.update(path=where, why="視覺規格冊不是 JSON(%s)· 照舊字級" % str(error)[:80])
        return out
    ver = str(doc.get("version") or _spec_ver(where))
    out.update(path=where, version=ver, style_id=str(doc.get("style_id") or ""))
    want = str((doc.get("lock") or {}).get("sha256") or "")
    if not want or _spec_lock(doc) != want:
        out["why"] = "視覺規格冊 %s 的鎖對不上(冊被改過 · 沒套用 · 照舊字級)" % ver
        return out
    if ver < VISUAL_SPEC_MIN:
        out["why"] = "視覺規格冊 %s 比 %s 舊(還是舊字級 · 沒套用)" % (ver, VISUAL_SPEC_MIN)
        return out
    co = doc.get("closeout_page") or {}
    for key, _sel in SPEC_TYPE_MAP + (("body_px", "body"),):
        if key in co:
            val = _spec_len(co[key])
            if val:
                out["closeout"][key] = val
            else:
                out["skipped"].append("%s=%r(不是合法長度)" % (key, co[key]))
    lh = co.get("line_height")
    if isinstance(lh, (int, float)) and not isinstance(lh, bool) and 1.0 <= float(lh) <= 2.0:
        out["line_height"] = float(lh)
    font = str(co.get("font") or "")
    if font and _SPEC_FONT.match(font):
        out["font"] = font
    elif font:
        out["skipped"].append("font(有不允許的字元)")
    out.update(applied=True, lamp="GREEN" if not out["skipped"] else "YELLOW",
               why="字級照 VRN-2 視覺規格冊 %s(%s · 鎖相符 · %d 項%s)· 顏色不動" % (ver, out["style_id"] or "—", len(out["closeout"]), (" · 略過 " + "、".join(out["skipped"])) if out["skipped"] else ""))
    return out


def spec_css(spec: dict) -> str:
    """v0136 規格冊 → 收尾頁字級 CSS(只有 font-size / line-height / font-family · 沒套用就回空字串)。"""
    if not spec or not spec.get("applied"):
        return ""
    co = spec.get("closeout") or {}
    body = []
    if co.get("body_px"):
        body.append("font-size:%s" % co["body_px"])
    if spec.get("line_height"):
        body.append("line-height:%g" % spec["line_height"])
    if spec.get("font"):
        body.append("font-family:%s" % spec["font"])
    rules = (["body{%s}" % ";".join(body)] if body else []) + ["%s{font-size:%s}" % (sel, co[key]) for key, sel in SPEC_TYPE_MAP if co.get(key)]
    return "".join(rules)


VM_GOOD, VM_REVIEW = KPI_GOOD, KPI_REVIEW                                       # 對上 / 待人工的分法跟收尾 KPI 同一套
_VM_COLOR = re.compile(r"(綠|黃|紅) (\d+)")
_VM_HIST = re.compile(r"檢驗 (\d+)\s*[((]不過 (\d+) · 口徑不明 (\d+)")
VM_REQUIRED_COMPLETION = ("① 結果計算驗證", "⑦ 基本資料雙讀")
VM_OUTPUT_ITEM = "輸出值驗證"


def _vm_num(seg: str, label: str):
    m = re.search(re.escape(label) + r" (\d+)", seg or "")
    return int(m.group(1)) if m else None


def _vm_at(path) -> str:
    try:
        return _dt.datetime.fromtimestamp(Path(path).stat().st_mtime).isoformat(timespec="seconds")
    except (OSError, ValueError, TypeError):
        return ""


def _vm_row(group, item, source, field, path="", at="", total=None, ok=None, review=None, bad=None, other=None, lamp_src=None, note="", state="VERIFIED", required=True) -> dict:
    """一列驗算結果:數字只取自收據欄位(沒有就 None · 頁面寫 —)· 來源缺 / 讀不出 → UNVERIFIED 灰(不是綠)。"""
    other = {str(k): int(v) for k, v in (other or {}).items() if isinstance(v, int) and not isinstance(v, bool)}
    if state != "VERIFIED":
        lamp = "GRAY"
    else:
        lamp = "RED" if (bad or 0) > 0 else ("YELLOW" if (review or 0) > 0 else "GREEN")
        if lamp_src in LAMP_RANK and LAMP_RANK[lamp_src] > LAMP_RANK[lamp]:
            lamp = lamp_src                                                     # 收據自己的燈比數字算的差 → 照收據(不把黃說成綠)
    rate = None
    if state == "VERIFIED" and isinstance(ok, int) and isinstance(total, int) and total > 0:
        rate = int(ok * 10000 // total) / 100.0                                  # 無條件捨去(11904 / 11905 = 99.99 · 不寫成 100)
    return {"group": group, "item": item, "lamp": lamp, "state": state, "total": total, "ok": ok, "review": review, "bad": bad, "other": other, "rate": rate,
            "source": source, "field": field, "path": str(path or ""), "at": at, "lamp_src": lamp_src, "note": note, "required": required}


def _vm_missing(group, item, source, field, path="", why="") -> dict:
    return _vm_row(group, item, source, field, path=path, state="UNVERIFIED", note=why or "來源收據不在 / 讀不出 → 未驗(不是過)")


def _vm_counts(cnt: dict) -> tuple:
    ok = sum(int(v) for k, v in cnt.items() if k in VM_GOOD)
    review = sum(int(v) for k, v in cnt.items() if k in VM_REVIEW)
    bad = sum(int(v) for k, v in cnt.items() if k not in VM_GOOD and k not in VM_REVIEW)
    return ok + review + bad, ok, review, bad


def verify_matrix(root, results=None) -> dict:
    """v0136 財務數字驗算結果矩陣(只讀 · 不重算 · 不連外):每一列綁一份收據的一個欄位。
    來源:獨立驗證報告 + 摘要(⑪)· 四點原文核對 · 完成判定(管理器)· 輸出值驗證 · 歷史對齊檢驗 · 收尾 KPI · ⑪ FAIL 證據 · RoundAll 結果(備援)· 啟動器收尾收據(⑪ 燈)。
    收據不在 / 讀不出 → 那一列 UNVERIFIED 灰;證據是舊驗證器的 → STALE 灰;交叉核對對不上 → 至少黃。"""
    import ast
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    results = list(results or [])
    vi = v2 / "verify_independent"
    reps = sorted(vi.glob("VRN2_IndependentVerify_*.json"), key=_mtime) if vi.is_dir() else []
    digs = sorted(vi.glob("*.digest.txt"), key=_mtime) if vi.is_dir() else []
    rpath = receipt_path(v2)
    paths = {"roundall": v2 / "VRN2_RoundAll_latest.json", "receipt": rpath, "completion": v2 / "VRN2_Completion_latest.json", "kpi": v2 / KPI_JSON,
             "history": v2 / "VRN2_HistoryAlign_latest.json", "verbatim": v2 / "VRN2_VerbatimVerify_latest.json", "independent": reps[-1] if reps else vi / "VRN2_IndependentVerify_*.json",
             "digest": digs[-1] if digs else vi / "*.digest.txt", "failev": v2 / "VRN2_FailEvidence_latest.json", "finfailev": v2 / "VRN2_FinFailEvidence_latest.json"}
    labels = {"roundall": "RoundAll 結果", "receipt": "啟動器收尾收據", "completion": "完成判定(管理器)", "kpi": "收尾 KPI", "history": "歷史對齊收據", "verbatim": "四點原文核對",
              "independent": "獨立驗證報告", "digest": "獨立驗證摘要", "failev": "⑪ 基本資料 FAIL 證據", "finfailev": "⑪ 年度數據 FAIL 證據"}
    docs = {}
    for k, p in paths.items():
        if k == "digest":
            try:
                docs[k] = Path(p).read_text(encoding="utf-8", errors="replace") if Path(p).is_file() else None
            except OSError:
                docs[k] = None
        else:
            docs[k] = jread(Path(p), None) if Path(p).is_file() else None
    if not results and isinstance(docs.get("roundall"), dict):
        results = list(docs["roundall"].get("results") or [])
    by_step = {str(r.get("step") or ""): r for r in results if isinstance(r, dict)}
    rows = []
    # ── 1. 獨立驗證(⑪ 第二讀取器逐值回查):摘要每類一行 {狀態: 筆數};報告 json 交叉核對;收據 ⑪ 那一步的燈
    dig = {}
    for line in (docs.get("digest") or "").splitlines()[:8]:
        m = _KPI_DIGEST.match(line.strip())
        if m:
            try:
                dig[m.group(1)] = (int(m.group(2)), {str(k): int(v) for k, v in ast.literal_eval(m.group(3)).items()})
            except (ValueError, SyntaxError, TypeError, AttributeError):
                continue
    rep = docs.get("independent") if isinstance(docs.get("independent"), dict) else {}
    rec = docs.get("receipt") if isinstance(docs.get("receipt"), dict) else {}
    s11 = next((s for s in rec.get("steps") or [] if str(s.get("step") or "").startswith("⑪")), {})
    kpi = docs.get("kpi") if isinstance(docs.get("kpi"), dict) else {}
    kc = kpi.get("correct") or {}
    rep_ver = str(rep.get("version") or "")
    dig_head = (docs.get("digest") or "").splitlines()[:1]
    dig_ver = (re.search(r"(VRN2_IndependentVerifier_v\d{4})", dig_head[0]).group(1) if dig_head and re.search(r"(VRN2_IndependentVerifier_v\d{4})", dig_head[0]) else "")
    for name, short, rep_key in (("基本資料", "基本資料(每份報告的欄位)", None), ("一標題四重點", "一標題四重點", "summary_counts"), ("年度數據", "年度數據(逐筆數值)", "fin_counts")):
        field = "%s 行 {狀態: 筆數}" % name
        if name not in dig:
            rows.append(_vm_missing("獨立驗證 ⑪", short, labels["digest"], field, paths["digest"], "沒有獨立驗證摘要(或摘要沒有「%s」那行)→ 未驗" % name))
            continue
        units, cnt = dig[name]
        total, ok, review, bad = _vm_counts(cnt)
        notes = ["份數 / 筆數 %d" % units, "狀態 " + " · ".join("%s %d" % (k, v) for k, v in cnt.items())]
        lamp_src = None
        if rep_key and isinstance(rep.get(rep_key), dict):
            same = {str(k): int(v) for k, v in rep[rep_key].items()} == cnt
            notes.append("= 報告 %s" % rep_key if same else "≠ 報告 %s(%s)" % (rep_key, json.dumps(rep[rep_key], ensure_ascii=False)[:80]))
            lamp_src = None if same else "YELLOW"
        kk = kc.get(name)
        if isinstance(kk, dict):
            same_k = (kk.get("ok"), kk.get("review"), kk.get("bad"), kk.get("total")) == (ok, review, bad, total)
            notes.append("= 收尾 KPI" if same_k else "≠ 收尾 KPI(%s / %s)" % (kk.get("ok"), kk.get("total")))
            lamp_src = lamp_src if same_k else "YELLOW"
        if s11:
            notes.append("收據 ⑪ %s" % s11.get("lamp"))
            if s11.get("lamp") in ("RED", "YELLOW") and LAMP_RANK.get(s11.get("lamp"), 0) > LAMP_RANK.get(lamp_src or "GREEN", 0):
                lamp_src = s11.get("lamp")
        rows.append(_vm_row("獨立驗證 ⑪", short, labels["digest"] + ((" · " + dig_ver) if dig_ver else ""), field, paths["digest"], _vm_at(paths["digest"]),
                            total, ok, review, bad, lamp_src=lamp_src, note=" · ".join(notes)))
    # ── 2. 四點原文核對(第二讀取器在原 PDF 找完整摘錄)
    vv = docs.get("verbatim") if isinstance(docs.get("verbatim"), dict) else {}
    if isinstance(vv.get("counts"), dict):
        cnt = {str(k): int(v or 0) for k, v in vv["counts"].items()}
        total, ok, review, bad = _vm_counts(cnt)
        kk = kc.get("四點原文核對")
        same_k = not isinstance(kk, dict) or (kk.get("ok"), kk.get("total")) == (ok, total)
        rows.append(_vm_row("四點原文核對", "一標題四重點 · 原文一字不差", labels["verbatim"], "counts", paths["verbatim"], _vm_at(paths["verbatim"]), total, ok, review, bad,
                            lamp_src=None if same_k else "YELLOW", note="判定 %s · 狀態 %s%s" % (vv.get("verdict") or "—", " · ".join("%s %d" % kv for kv in cnt.items()),
                                                                                           "" if same_k else " · ≠ 收尾 KPI")))
    else:
        rows.append(_vm_missing("四點原文核對", "一標題四重點 · 原文一字不差", labels["verbatim"], "counts", paths["verbatim"]))
    # ── 3. 完成判定(管理器 VRN2_Completion_latest.json · 沒有就用 RoundAll 結果的「⑥ 完成判定 · …」列)
    comp = docs.get("completion") if isinstance(docs.get("completion"), dict) else {}
    citems = [i for i in comp.get("items") or [] if isinstance(i, dict)]
    seen_c = set()
    for i in citems:
        name = str(i.get("name") or "")
        if not (name[:1] in "①②③④⑤⑥⑦⑧⑨⑩" or name.startswith(VM_OUTPUT_ITEM)):
            continue
        seen_c.add(name)
        detail = str(i.get("detail") or "")
        if name.startswith(VM_OUTPUT_ITEM):
            continue                                                            # 輸出值驗證另拆兩列(基本資料 / 年度數據)
        cnt = {c: int(n) for c, n in _VM_COLOR.findall(detail)}
        if not cnt:
            rows.append(_vm_row("完成判定", name, labels["completion"], "items[%s].detail" % name, paths["completion"], str(comp.get("ts") or ""), lamp_src=i.get("lamp"),
                                note=detail[:200] or "沒有數字", state="NA", required=name in VM_REQUIRED_COMPLETION))
            continue
        g, y, r = cnt.get("綠", 0), cnt.get("黃", 0), cnt.get("紅", 0)
        rows.append(_vm_row("完成判定", name, labels["completion"], "items[%s].detail" % name, paths["completion"], str(comp.get("ts") or ""), g + y + r, g, y, r,
                            lamp_src=i.get("lamp"), note="綠 = 對上 · 黃 = 提醒(不擋完成)· 紅 = 不符 · " + detail[:160], required=name in VM_REQUIRED_COMPLETION))
    for need in VM_REQUIRED_COMPLETION:
        if need in seen_c:
            continue
        r_ = by_step.get("⑥ 完成判定 · " + need)
        cnt = {c: int(n) for c, n in _VM_COLOR.findall(str((r_ or {}).get("detail") or ""))}
        if r_ and cnt:
            g, y, rr = cnt.get("綠", 0), cnt.get("黃", 0), cnt.get("紅", 0)
            rows.append(_vm_row("完成判定", need, labels["roundall"], "results[⑥ 完成判定 · %s].detail" % need, paths["roundall"], "", g + y + rr, g, y, rr, lamp_src=r_.get("lamp"),
                                note="完成判定冊不在 · 用 RoundAll 結果那一列(只有非綠的才列)· " + str(r_.get("detail"))[:160]))
        else:
            rows.append(_vm_missing("完成判定", need, labels["completion"], "items[%s]" % need, paths["completion"]))
    # ── 4. 輸出值驗證(第二讀取器逐值回查 · 年度數據對欄):管理器寫在完成判定那一項的說明裡
    out_item = next((i for i in citems if str(i.get("name") or "").startswith(VM_OUTPUT_ITEM)), None)
    out_src, out_path, out_field = labels["completion"], paths["completion"], "items[%s…].detail" % VM_OUTPUT_ITEM
    if out_item is None:
        r_ = next((r for s, r in by_step.items() if s.startswith("⑥ 完成判定 · " + VM_OUTPUT_ITEM)), None)
        if r_:
            out_item, out_src, out_path, out_field = r_, labels["roundall"], paths["roundall"], "results[⑥ 完成判定 · %s…].detail" % VM_OUTPUT_ITEM
    od = str((out_item or {}).get("detail") or "")
    segs = od.split("|")
    sb = next((s for s in segs if "基本資料" in s), "")
    sf = next((s for s in segs if "年度數據" in s), "")
    cols, rej = _vm_num(sb, "欄"), _vm_num(sb, "剔除")
    if out_item is not None and cols is not None:
        rows.append(_vm_row("輸出值驗證", "基本資料 · 逐欄回查", out_src, out_field, out_path, "", cols, None, None, None, other={"剔除": rej}, lamp_src=(out_item or {}).get("lamp"),
                            note="欄 %d · 剔除 %s(帶理由 → output/VRN2_Rejected_latest)· 收據只寫查了幾欄 · 對上數沒寫 → 寫 —" % (cols, rej if rej is not None else "—")))
    else:
        rows.append(_vm_missing("輸出值驗證", "基本資料 · 逐欄回查", out_src, out_field, out_path))
    fo, fa, fu, fn, fr = (_vm_num(sf, "輸出"), _vm_num(sf, "對欄"), _vm_num(sf, "未定位"), _vm_num(sf, "空值記號"), _vm_num(sf, "剔除"))
    if out_item is not None and fo is not None:
        rows.append(_vm_row("輸出值驗證", "年度數據 · 對欄", out_src, out_field, out_path, "", fo, fa, None, None, other={"未定位": fu, "空值記號": fn, "剔除": fr},
                            lamp_src=(out_item or {}).get("lamp"), note="輸出 %d · 對欄 %s · 未定位 %s · 空值記號 %s · 剔除 %s(帶理由)" % (fo, fa, fu, fn, fr)))
    else:
        rows.append(_vm_missing("輸出值驗證", "年度數據 · 對欄", out_src, out_field, out_path))
    # ── 5. 歷史對齊 · 加減 / 乘除檢驗(只報不改):收據 totals;沒有就用 RoundAll 結果「⑥ 歷史對齊」那一列
    hist = docs.get("history") if isinstance(docs.get("history"), dict) else {}
    tt = hist.get("totals") if isinstance(hist.get("totals"), dict) else {}
    if isinstance(tt.get("checks"), int):
        n, nf, nu = int(tt["checks"]), int(tt.get("checks_fail") or 0), int(tt.get("checks_unclear") or 0)
        rows.append(_vm_row("歷史對齊", "加減 / 乘除檢驗", labels["history"], "totals.checks / checks_fail / checks_unclear", paths["history"], str(hist.get("at") or ""),
                            n, max(0, n - nf - nu), nu, nf, lamp_src=None, note="檢驗 %d · 不過 %d · 口徑不明 %d(待人工)· 對上 = 檢驗 − 不過 − 口徑不明 · 只報不改 · 收據燈 %s" % (n, nf, nu, hist.get("lamp") or "—")))
    else:
        r_ = by_step.get("⑥ 歷史對齊") or next((r for s, r in by_step.items() if "歷史對齊" in s and _VM_HIST.search(str(r.get("detail") or ""))), None)
        m = _VM_HIST.search(str((r_ or {}).get("detail") or ""))
        if m:
            n, nf, nu = int(m.group(1)), int(m.group(2)), int(m.group(3))
            rows.append(_vm_row("歷史對齊", "加減 / 乘除檢驗", labels["roundall"], "results[%s].detail" % r_.get("step"), paths["roundall"], "", n, max(0, n - nf - nu), nu, nf,
                                note="歷史對齊收據不在 · 用 RoundAll 結果那一列的字(檢驗 %d · 不過 %d · 口徑不明 %d)" % (n, nf, nu)))
        else:
            rows.append(_vm_missing("歷史對齊", "加減 / 乘除檢驗", labels["history"], "totals.checks", paths["history"]))
    # ── 6. 收尾 KPI · 正確性(四類合計 · 跟上面各列同源 · 這列是結論)
    if kc:
        tot = {k: sum(int((c or {}).get(k) or 0) for c in kc.values() if isinstance(c, dict)) for k in ("total", "ok", "review", "bad")}
        rows.append(_vm_row("收尾 KPI", "正確性(四類合計)", labels["kpi"], "correct.*.{ok, review, bad, total}", paths["kpi"], str(kpi.get("at") or ""), tot["total"], tot["ok"], tot["review"], tot["bad"],
                            note="%s · %s" % (kpi.get("correct_verdict") or "—", str(kpi.get("correct_text") or "")[:220])))
    else:
        rows.append(_vm_missing("收尾 KPI", "正確性(四類合計)", labels["kpi"], "correct", paths["kpi"]))
    # ── 7. ⑪ FAIL 證據(冊值 + 原 PDF 行):證據的驗證器版本 ≠ 本輪 → 舊證據(STALE 灰 · 不算本輪)
    cur_ver = rep_ver or dig_ver
    for key, item, rows_key, bad_n in (("failev", "基本資料 FAIL 證據", "files", (dig.get("基本資料") or (0, {}))[1]), ("finfailev", "年度數據 FAIL 證據", "rows", (dig.get("年度數據") or (0, {}))[1])):
        d = docs.get(key) if isinstance(docs.get(key), dict) else None
        cur_bad = _vm_counts(bad_n)[3] if bad_n else None
        if d is None:
            rows.append(_vm_missing("⑪ FAIL 證據", item, labels[key], rows_key, paths[key],
                                    "證據檔不在 → 未驗%s" % ((" · 本輪該類不符 %d" % cur_bad) if cur_bad is not None else "")))
            continue
        lst = [x for x in d.get(rows_key) or [] if isinstance(x, dict)]
        n_fail = sum(len(x.get("fails") or []) for x in lst) if rows_key == "files" else len(lst)
        ver = str(d.get("verifier") or "")
        stale = bool(cur_ver) and ver != cur_ver
        note = "證據 %s · 驗證器 %s · %d %s · FAIL %d" % (str(d.get("at") or "")[:16], ver or "—", len(lst), "份" if rows_key == "files" else "筆", n_fail)
        if stale:
            note += " · 本輪驗證器 %s → 這是舊證據(不算本輪)%s" % (cur_ver, (" · 本輪該類不符 %d" % cur_bad) if cur_bad is not None else "")
        rows.append(_vm_row("⑪ FAIL 證據", item, labels[key], "%s[*]%s" % (rows_key, ".fails" if rows_key == "files" else ""), paths[key], str(d.get("at") or ""),
                            len(lst), None, None, n_fail, note=note, state="STALE" if stale else "VERIFIED"))
    srcs = [{"key": k, "label": labels[k], "path": str(paths[k]), "exists": Path(paths[k]).is_file(), "readable": docs.get(k) is not None, "at": _vm_at(paths[k]),
             "rows": sum(1 for r in rows if r["path"] == str(paths[k]))} for k in paths]
    counts = {k: sum(1 for r in rows if r["lamp"] == k) for k in ("GREEN", "YELLOW", "RED", "GRAY")}
    return {"tool": "%s %s" % (NAME, VERSION), "at": _dt.datetime.now().isoformat(timespec="seconds"), "rows": rows, "sources": srcs, "counts": counts,
            "unverified": sum(1 for r in rows if r["state"] == "UNVERIFIED"), "stale": sum(1 for r in rows if r["state"] == "STALE"),
            "kpi_verdict": kpi.get("correct_verdict") or "", "verifier": cur_ver,
            "rule": "數字只取收據欄位(不重算 · 不推估);收據不在 = 未驗(灰 · 不是綠);舊驗證器的證據 = 舊(灰);矩陣燈:不符 > 0 紅 · 待人工 > 0 黃 · 收據燈更差照收據;只是顯示 · 不改結案判定"}


def render_matrix(vm: dict) -> str:
    """v0136 驗算矩陣 HTML(一張表 + 來源表)· 字級由規格冊 CSS 決定 · 這裡只有結構。"""
    if not vm or vm.get("error"):
        return ('<section class="panel" id="verify"><header><h2>財務數字驗算結果矩陣</h2></header><p class="note">矩陣沒做成(%s)· 其他段照常</p></section>'
                % _h((vm or {}).get("error") or "沒有資料"))
    lamp_zh = {"RED": "紅", "YELLOW": "黃", "GREEN": "綠", "GRAY": "灰"}
    state_zh = {"VERIFIED": "", "UNVERIFIED": "未驗", "STALE": "舊證據", "NA": "無適用"}

    def num(v):
        return "—" if v is None else "{:,}".format(v)
    body = []
    for r in vm.get("rows") or []:
        other = " · ".join("%s %s" % (k, "{:,}".format(v)) for k, v in (r.get("other") or {}).items()) or "—"
        rate = ("%.2f%%" % r["rate"]) if isinstance(r.get("rate"), (int, float)) else "—"
        badge = ('<span class="vm-badge">%s</span>' % _h(state_zh[r["state"]])) if state_zh.get(r.get("state")) else ""
        body.append('<tr class="st-%s"><td class="grp" data-k="群組">%s</td><td class="item" data-k="驗算項目">%s</td><td class="lampcell" data-k="燈"><span class="lamp l-%s"></span>%s%s</td>'
                    '<td class="num" data-k="檢查數">%s</td><td class="num" data-k="對上">%s</td><td class="num" data-k="待人工">%s</td><td class="num" data-k="不符">%s</td>'
                    '<td data-k="其他">%s</td><td class="num" data-k="對上率">%s</td><td class="src" data-k="來源" title="%s">%s<small>%s</small><small>%s</small></td><td data-k="說明">%s</td></tr>' % (
                        _h(r["state"]), _h(r["group"]), _h(r["item"]), _h(r["lamp"]), _h(lamp_zh.get(r["lamp"], r["lamp"])), badge,
                        num(r.get("total")), num(r.get("ok")), num(r.get("review")), num(r.get("bad")), _h(other), rate,
                        _h(r.get("path")), _h(r["source"]), _h(r["field"]), _h(Path(r["path"]).name + ((" · " + str(r["at"])[:16].replace("T", " ")) if r.get("at") else "")) if r.get("path") else "", _h(r.get("note") or "")))
    c = vm.get("counts") or {}
    summ = ('<div class="vm-sum"><span>列 <b>%d</b></span><span><span class="lamp l-GREEN"></span>綠 <b>%d</b></span><span><span class="lamp l-YELLOW"></span>黃 <b>%d</b></span>'
            '<span><span class="lamp l-RED"></span>紅 <b>%d</b></span><span><span class="lamp l-GRAY"></span>灰 <b>%d</b>(未驗 %d · 舊證據 %d)</span><span>驗證器 %s</span><span>收尾 KPI:%s</span></div>' % (
                len(vm.get("rows") or []), c.get("GREEN", 0), c.get("YELLOW", 0), c.get("RED", 0), c.get("GRAY", 0), vm.get("unverified", 0), vm.get("stale", 0),
                _h(vm.get("verifier") or "—"), _h(vm.get("kpi_verdict") or "—")))
    src = "".join('<tr><td>%s</td><td>%s<small>%s</small></td><td>%s</td><td>%s</td><td class="num">%d</td></tr>' % (
        _h(s["label"]), _h(Path(s["path"]).name), _h(s["path"]), _h(s["at"].replace("T", " ")[:16] or "—"),
        "在 · 讀得到" if s["readable"] else ("在 · 讀不出" if s["exists"] else "不在"), int(s.get("rows") or 0)) for s in vm.get("sources") or [])
    return ('<section class="panel" id="verify"><header><h2>財務數字驗算結果矩陣</h2><span class="count">每一格都來自一份收據的一個欄位 · 灰 = 未驗 / 舊證據(不是過)</span></header>%s'
            '<div class="tablewrap vmwrap"><table id="vmatrix"><thead><tr><th>群組</th><th>驗算項目</th><th>燈</th><th>檢查數</th><th>對上</th><th>待人工</th><th>不符</th><th>其他</th><th>對上率</th><th>來源(收據 · 欄位 · 時間)</th><th>說明</th></tr></thead>'
            '<tbody>%s</tbody></table></div><p class="note">%s</p>'
            '<details><summary>來源收據(%d 份)</summary><div class="tablewrap vmwrap"><table id="vsources"><thead><tr><th>來源</th><th>檔</th><th>時間</th><th>狀態</th><th>用到的列</th></tr></thead><tbody>%s</tbody></table></div></details></section>'
            % (summ, "".join(body), _h(vm.get("rule") or ""), len(vm.get("sources") or []), src))


def build_closeout(root, results: list, summary: dict, zpath=None, script=None) -> dict:
    """v0104 收尾頁:RESULTS 每一列(非綠灰)判負責方 → 結案狀態 → VIA_Reports\\vrn2\\VRN2_CloseoutUI_latest.html + .json(只讀別系統的檔 · 只寫這兩個)。"""
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    ctx = closeout_context(root)
    items = []
    for r in results:
        got = owner_of(r, ctx)
        if got:
            items.append(dict(r, owner=got[0], why=got[1]))
    items = merge_same(items, ctx)                                            # v0109 同一件事只列一次
    conf = confirmations(v2)                                                  # v0121 人工確認紀錄(只有操作員的 --confirm 會寫)
    gaps = output_gaps(v2)
    for it in items:
        if it.get("owner") == "人工" and str(it.get("step", "")).startswith("⑥ 完成判定 · 輸出冊") and gaps:
            it["detail"] = str(it.get("detail") or "") + " · 缺項:" + " | ".join(gaps)   # 哪幾份(代碼跟著變:份數 / 檔變了要重核)
    for it in items:
        if it.get("owner") != "人工":
            continue
        code = confirm_code(it, ctx)[0]
        it["code"] = code
        c = conf.get(code)
        if c:
            it["owner"] = "人工已核"
            it["why"] = ("操作員 %s 已核對原文(%s)%s · 內容變了會再列出" % (str(c.get("at") or "")[:16].replace("T", " "), code, (" · " + str(c["note"])[:120]) if c.get("note") else ""))
        else:
            it["why"] = (str(it.get("why") or "") + " · 你核對過原文 / 做了決定 → 記下(只有你打才算 · 指令在下面那一格 · --confirm %s · 要寫結論就在後面加 --note \"…\")" % code)[:700]
            it["cmd"] = confirm_cmd(script, code)                              # v0135 指令單獨一格 · 只有指令本身
    real = [i for i in items if i["owner"] not in ("提醒", "彙總", "人工已核")]
    state, state_text, per_owner = closeout_state(real)
    counts = {k: sum(1 for r in results if r.get("lamp") == k) for k in ("GREEN", "YELLOW", "RED", "GRAY")}
    reps = sorted((v2 / "verify_independent").glob("VRN2_IndependentVerify_*.json"), key=_mtime) if (v2 / "verify_independent").is_dir() else []
    digests = sorted((v2 / "verify_independent").glob("*.digest.txt"), key=_mtime) if (v2 / "verify_independent").is_dir() else []
    links = [("Workbench(四本冊 · 去重矩陣 · 引擎狀態)", v2 / "VRN2_Workbench_latest.html"), ("VRN-2 U/I", v2 / "VRN2_UI_latest.html"),
             ("貼回包(上傳給 AI)", zpath), ("RoundAll 結果 json", v2 / "VRN2_RoundAll_latest.json"), ("啟動器收尾收據", receipt_path(v2)),
             ("獨立驗證摘要", digests[-1] if digests else None), ("獨立驗證報告", reps[-1] if reps else None), ("⑪ FAIL 證據", v2 / "VRN2_FailEvidence_latest.json"),
             ("Combined 冊 csv", v2 / "output" / "VRN2_Combined_latest.csv"), ("剔除冊(帶理由)", v2 / "output" / "VRN2_Rejected_latest.csv"),
             ("共識品質矩陣", v2 / "consensus" / "factset_yfinance_consensus_quality_matrix.csv"), ("⑥e 擷取錯誤", v2 / "market" / "vdf" / "last_error.txt"),
             ("本輪逐字稿", summary.get("transcript"))]
    link_rows = [{"label": label, "path": str(p or ""), "exists": bool(p) and (Path(str(p)).is_file() or (zpath is not None and p is zpath))} for label, p in links]   # 貼回包在收尾頁之後才打包(路徑先定好)
    fact_steps = ("① 套件", "⑥ 完成判定 · 輸出冊", "⑥ ⑪ 驗證器版本", "⑥ 步驟 ⑪", "⑥ 四點原文核對", "⑥ 市場資料", "⑥ 步驟 ⑥f", "⑥ Combined 冊", "⑥ 歷史對齊", "⑥ 長線 Parquet 庫", "⑥ 階段耗時", "④ 跑啟動器")
    facts = [(r["step"], r["detail"]) for r in results if str(r.get("step", "")).startswith("⑥ 收尾 KPI")][:2]        # v0135 KPI 放最前面
    facts += [(r["step"], r["detail"]) for r in results if any(str(r.get("step", "")).startswith(s) for s in fact_steps)][:14]
    if ctx.get("combined_gaps"):
        facts.append(("Combined 空格原因", json.dumps(ctx["combined_gaps"], ensure_ascii=False)))
    cmds = rerun_hint(Path(script or __file__).resolve())[1:]
    doc = {"tool": "%s %s" % (NAME, VERSION), "at": summary.get("at") or _dt.datetime.now().isoformat(timespec="seconds"), "state": state, "state_label": STATES[state][0], "state_text": state_text,
           "vrn2_closed": state != "OPEN", "per_owner": per_owner, "counts": counts, "elapsed_s": summary.get("elapsed_s"), "package": summary.get("package"), "launcher": LAUNCHER,
           "items": [{k: i.get(k) for k in ("owner", "lamp", "step", "detail", "hint", "why", "also", "code", "cmd")} for i in items], "links": link_rows,
           "steps": [{"step": r.get("step"), "lamp": r.get("lamp"), "detail": str(r.get("detail") or "")[:240]} for r in results], "facts": facts, "next": cmds, "context": {k: (sorted(v) if isinstance(v, set) else v) for k, v in ctx.items()},
           "rule": "BLOCKED / REVIEW / DATA_GAP 都不是成功;VRN-2 側結案 = 不是 OPEN。VCGC 的 closeout_lamp 才是 VCGC 驗收(四系統對等 · 只讀互看)。"}
    try:
        doc["verify_matrix"] = verify_matrix(root, results)                    # v0136 財務數字驗算結果矩陣(只讀收據)
    except Exception as error:  # noqa: BLE001
        doc["verify_matrix"] = {"error": "%s: %s" % (type(error).__name__, str(error)[:160])}
    doc["visual_spec"] = visual_spec(root, script)                             # v0136 字級從 VRN-2 視覺規格冊尾版來(對鎖才套)
    out_json, out_html = v2 / CLOSEOUT_JSON, v2 / CLOSEOUT_HTML
    v2.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    out_html.write_text(render_closeout(doc), encoding="utf-8")
    doc["html"], doc["json"] = str(out_html), str(out_json)
    return doc


def render_closeout(doc: dict) -> str:
    """收尾頁 HTML(v0116 新版面 · 單檔 · 不連外 · 一個 script · 淺 / 深 / 跟系統主題 · 手機寬度可讀 · 可列印)。"""
    c = doc["counts"]
    order = [o for o, _, _ in OWNERS]
    items = sorted(doc["items"], key=lambda i: (order.index(i["owner"]) if i["owner"] in order else 9, {"RED": 0, "YELLOW": 1}.get(i["lamp"], 2)))
    open_n = sum(1 for i in items if i["owner"] not in ("提醒", "彙總", "人工已核"))
    lamp_zh = {"RED": "紅", "YELLOW": "黃", "GREEN": "綠", "GRAY": "灰"}
    label_of = {o: label for o, label, _ in OWNERS}
    kpi = "".join('<div class="kpi"><div class="k">%s</div><div class="v %s">%s</div></div>' % (_h(k), cls, _h(v)) for k, v, cls in (
        ("綠燈", c.get("GREEN", 0), "green"), ("黃燈", c.get("YELLOW", 0), "yellow"), ("紅燈", c.get("RED", 0), "red"), ("灰燈", c.get("GRAY", 0), "gray"),
        ("待辦(不含提醒)", open_n, "red" if doc["state"] == "OPEN" else ("yellow" if open_n else "green")), ("耗時(秒)", "%.0f" % float(doc.get("elapsed_s") or 0), "")))
    total = sum(int(c.get(k, 0) or 0) for k in ("GREEN", "YELLOW", "RED", "GRAY"))
    stops, at = [], 0.0
    for k, var in (("GREEN", "--green"), ("YELLOW", "--yellow"), ("RED", "--red"), ("GRAY", "--gray")):
        share = 100.0 * int(c.get(k, 0) or 0) / total if total else 0.0
        if share:
            stops.append("var(%s) %.2f%% %.2f%%" % (var, at, at + share))
        at += share
    ring = ("conic-gradient(%s)" % ",".join(stops)) if stops else "conic-gradient(var(--line) 0 100%)"
    legend = "".join('<li><span class="lamp l-%s"></span>%s<b>%d</b></li>' % (k, z, int(c.get(k, 0) or 0)) for k, z in (("GREEN", "綠 · 過"), ("YELLOW", "黃 · 要看"), ("RED", "紅 · 要修"), ("GRAY", "灰 · 略過 / 資訊")))
    per = {o: (doc["per_owner"].get(o, 0) if o not in ("提醒", "彙總", "人工已核") else sum(1 for i in items if i["owner"] == o)) for o, _, _ in OWNERS}
    real_n = sum(per[o] for o in ("VRN-2", "VCGC", "人工", "資料源"))
    stack = "".join('<span class="c-%s" style="width:%.2f%%" title="%s %d"></span>' % (_h(o), 100.0 * per[o] / real_n, _h(label_of[o]), per[o]) for o in ("VRN-2", "VCGC", "人工", "資料源") if per[o]) if real_n else ""
    owner_cards = "".join('<div class="owner c-%s"><span class="n">%d</span><b>%s</b><p>%s</p></div>' % (_h(o), per[o], _h(label), _h(what)) for o, label, what in OWNERS if o != "彙總")
    buttons = '<button type="button" class="on" aria-pressed="true" data-owner="全部">全部 %d</button>' % len(items) + "".join(
        '<button type="button" aria-pressed="false" data-owner="%s">%s %d</button>' % (_h(o), _h(label), sum(1 for i in items if i["owner"] == o)) for o, label, _ in OWNERS if any(i["owner"] == o for i in items))
    rows = "".join('<tr data-owner="%s"><td><span class="chip c-%s">%s</span></td><td class="lampcell"><span class="lamp l-%s"></span>%s</td><td class="stepcell">%s</td><td class="detail">%s</td><td class="next">%s</td></tr>' % (
        _h(i["owner"]), _h(i["owner"]), _h(label_of.get(i["owner"], i["owner"])), _h(i["lamp"]), _h(lamp_zh.get(i["lamp"], i["lamp"])), _h(i["step"]), _h(i["detail"][:700]), _h(" · ".join(x for x in (i.get("why"), i.get("hint")) if x)[:500]) + ('<code class="cmd" title="點一下選取整行 · Ctrl+C 複製">%s</code>' % _h(i["cmd"]) if i.get("cmd") else ""))
        for i in items)
    rows += '<tr class="empty" id="empty" hidden><td colspan="5">沒有符合篩選 / 搜尋的項目</td></tr>' if items else '<tr class="empty"><td colspan="5">沒有待辦 · VRN-2 側這輪沒有要做的事</td></tr>'
    steps = doc.get("steps") or []
    flow = "".join('<li class="f-%s" title="%s"><span class="lamp l-%s"></span><span class="t">%s</span></li>' % (_h(s.get("lamp")), _h(str(s.get("detail") or "")[:240]), _h(s.get("lamp")), _h(s.get("step"))) for s in steps)
    facts = "".join("<dt>%s</dt><dd>%s</dd>" % (_h(k), _h(str(v)[:600])) for k, v in doc["facts"])
    links = "".join(('<a href="%s"><b>%s</b><small>%s</small></a>' % (_h(_uri(l["path"])), _h(l["label"]), _h(l["path"]))) if l["exists"] else
                    '<span class="miss"><b>%s</b><small>%s</small></span>' % (_h(l["label"]), _h(l["path"] or "(這輪沒有)")) for l in doc["links"])
    wb = next((l for l in doc["links"] if l["label"].startswith("Workbench") and l["exists"]), None)
    pb = next((l for l in doc["links"] if l["label"].startswith("貼回包") and l["exists"]), None)
    actions = (('<a class="primary" href="%s">開 Workbench</a>' % _h(_uri(wb["path"]))) if wb else "") + (('<a class="ghost" href="%s">貼回包(上傳給 AI)</a>' % _h(_uri(pb["path"]))) if pb else "")
    cmds = "".join('<div class="cmd"><code>%s</code><button type="button">複製</button></div>' % _h(x) for x in doc["next"])
    head = ("<!doctype html><html lang=\"zh-Hant\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<meta name=\"color-scheme\" content=\"light dark\"><title>VRN-2 收尾</title><style>%s</style><style id=\"ra133\">%s</style><style id=\"ra136-wrap\">%s</style><style id=\"vrn2-spec\" data-spec=\"%s\">%s</style></head><body>" % (CLOSEOUT_CSS, CLOSEOUT_CSS_133, CLOSEOUT_WRAP_CSS, _h((doc.get("visual_spec") or {}).get("version") or "none"), spec_css(doc.get("visual_spec") or {})))
    top = ('<div class="sticky"><header class="topbar"><div class="brand"><span class="mark">V2</span><div><h1>VRN-2 收尾 · Close-out</h1><div class="sub">%s · %s · 套件 %s · 啟動器 %s</div></div></div>'
           '<div class="tools"><span class="pill s-%s">%s · %s</span><button type="button" class="iconbtn" id="theme">主題:跟系統</button></div></header>' % (
               _h(doc["at"]), _h(doc["tool"]), _h(Path(str(doc.get("package") or "")).name or "—"), _h(doc["launcher"]), _h(doc["state"]), _h(doc["state"]), _h(doc["state_label"])))
    nav = ('<nav class="tabs" aria-label="段落"><a href="#overview">總覽</a><a href="#verify">驗算矩陣</a><a href="#flow">流程</a><a href="#todo">待辦</a><a href="#data">數據</a><a href="#files">檔案</a><a href="#next">下次怎麼跑</a></nav></div>')
    hero = ('<section class="hero" id="overview"><div class="card statecard"><div class="eyebrow">結案判定</div><div class="state s-%s"><b>%s · %s</b><span>%s</span></div>'
            '<p class="big">%s</p><div class="actions">%s</div><p class="note">%s</p></div>' % (
                _h(doc["state"]), _h(doc["state"]), _h(doc["state_label"]), _h(doc["state_text"]),
                _h(("VRN-2 側可結案(不是 OPEN)· " if doc["vrn2_closed"] else "VRN-2 側未結案 · ") + doc["state_text"]), actions, _h(doc["rule"]))
            + '<div class="card"><div class="eyebrow">這輪的燈號</div><div class="ringwrap"><div class="donut" style="background:%s"><div><span><b>%d</b><small>列結果</small></span></div></div><ul class="legend">%s</ul></div></div>' % (ring, total, legend)
            + '<div class="card"><div class="eyebrow">待辦依負責方 · %d 項</div><div class="stack" role="img" aria-label="負責方分布">%s</div><div class="owners">%s</div></div></section>' % (real_n, stack, owner_cards))
    body = ('<section class="kpis" aria-label="摘要">%s</section>' % kpi + render_matrix(doc.get("verify_matrix"))
            + '<section class="panel" id="flow"><header><h2>流程 · 每一步的燈</h2><span class="count">%d 列 · 游標移上去看內容</span></header><ol class="flow">%s</ol></section>' % (len(steps), flow or "<li>沒有步驟紀錄</li>")
            + '<section class="panel" id="todo"><header><h2>待辦(依負責方)</h2><span class="count" id="shown">%d 項</span></header><div class="filters"><div class="seg" role="group" aria-label="負責方">%s</div>'
              '<input id="q" type="search" placeholder="搜尋步驟 / 檔名 / 代號(按 / 直接搜尋)" aria-label="搜尋"></div>' % (len(items), buttons)
            + '<div class="tablewrap"><table id="items"><thead><tr><th>負責</th><th>燈</th><th>步驟</th><th>內容</th><th>為什麼是它 · 下一步</th></tr></thead><tbody>%s</tbody></table></div></section>' % rows
            + '<section class="panel" id="data"><header><h2>這輪的數據</h2></header><dl class="facts">%s</dl></section>' % (facts or "<dt>—</dt><dd>沒有(只跑了部分步驟)</dd>")
            + '<section class="panel" id="files"><header><h2>檔案</h2><span class="count">點了在本機開 · 虛線 = 這輪沒有</span></header><div class="links">%s</div></section>' % links
            + '<section class="panel" id="next"><header><h2>下次怎麼跑</h2></header>%s<p class="note">第 1 行整輪 · 第 2 行不重跑只修 + 除錯 + 打包 · 第 3 行只診斷 + 自測 · 跑完把貼回包 zip 上傳給 AI</p></section>' % cmds)
    return (head + top + nav + "<main>" + hero + body + "</main><footer>VRN-2 自己的收尾頁 · 只讀其他系統的檔 · 不連外 · %s · %s</footer>" % (_h(doc["tool"]), _h((doc.get("visual_spec") or {}).get("why") or ""))
            + '<div class="toast" id="toast" role="status" aria-live="polite"></div><script>%s</script></body></html>' % CLOSEOUT_JS)


def step_closeout(root, summary: dict, zpath=None, script=None):
    try:
        doc = build_closeout(root, list(RESULTS), summary, zpath, script)
    except Exception as error:  # noqa: BLE001
        say("YELLOW", "⑧ 收尾頁", "沒寫成(%s: %s)" % (type(error).__name__, str(error)[:200]), "其他結果不受影響 · 看 VRN2_RoundAll_latest.json")
        return None
    po = doc["per_owner"]
    say("GREEN" if doc["state"] in ("PASS", "DATA_GAP") else ("RED" if doc["state"] == "OPEN" and any(i["lamp"] == "RED" and i["owner"] == "VRN-2" for i in doc["items"]) else "YELLOW"),
        "⑧ 收尾頁(HTML U/I)", "%s · %s · %s · VRN-2 %d · VCGC %d · 人工 %d · 資料源 %d → %s" % (doc["state"], doc["state_label"], doc["state_text"], po.get("VRN-2", 0), po.get("VCGC", 0), po.get("人工", 0), po.get("資料源", 0), doc["html"]),
        "BLOCKED / REVIEW / DATA_GAP 都不是成功 · 待辦依負責方分好 · VCGC 的 closeout_lamp 才是 VCGC 驗收")
    return doc


# ===== 10. ⑦ 貼回包 =====
def pasteback_path() -> Path:
    """v0104 貼回包路徑先定好(收尾頁要連到它):Downloads 建不了 → TEMP。"""
    dest = downloads()
    try:
        dest.mkdir(parents=True, exist_ok=True)
    except OSError:
        dest = Path(tempfile.gettempdir())
    return dest / ("VRN2_PasteBack_%s.zip" % stamp())


def step_pasteback(root, transcript: Path, zpath=None) -> Path | None:
    zpath = Path(zpath) if zpath else pasteback_path()
    lines = transcript.read_text(encoding="utf-8", errors="replace").splitlines() if transcript.is_file() else []
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("transcript.txt", "\n".join(lines) + "\n")
        z.writestr("digest_last300.txt", "\n".join(lines[-300:]) + "\n")
        if root:
            v2 = Path(root) / "VIA_Reports" / "vrn2"
            skipped = []
            rp = receipt_path(v2)
            extra = () if rp.name == RECEIPT else (rp.name, rp.stem + ".before_roundall.json")   # v0108 沿用的前版收據也包
            for rel in dict.fromkeys(PASTE_FILES + extra):                 # v0127 逐檔清單去重(先後照舊 · 移植已合併 PR #585 另一線 v0126 的修法)
                p = v2 / rel
                if p.is_file() and p.stat().st_size <= 20 * 1024 * 1024:
                    try:
                        z.write(str(p), "vrn2/" + rel)
                    except OSError as error:                               # v0105 被鎖的檔略過(其他照包)
                        skipped.append("%s(%s)" % (rel, type(error).__name__))
            if skipped:
                z.writestr("skipped_files.txt", "\n".join(skipped) + "\n")
            dig = sorted((v2 / "verify_independent").glob("*.digest.txt"), key=_mtime) if (v2 / "verify_independent").is_dir() else []
            if dig:
                z.write(str(dig[-1]), "vrn2/verify_independent/" + dig[-1].name)
            req = Path(root) / "functional modules" / "VRN2" / "contract" / "VRN2_NUMBER_REQUEST_latest.json"
            if req.is_file():
                z.write(str(req), "vrn2/contract/" + req.name)
    say("GREEN", "⑦ 貼回包", "%s(%.1f MB)" % (zpath, zpath.stat().st_size / 1e6), "把這個 zip 上傳給 AI(比貼主控台文字完整)")
    return zpath


# ===== 11. 主流程 =====
STEPS = ("package", "preflight", "selftest", "run", "fix", "verify", "report", "closeout", "pasteback")


def parse_args(argv):
    import argparse
    ap = argparse.ArgumentParser(prog=NAME + "_" + VERSION, description="VRN-2 一支 Python 跑完一輪(取套件 → 診斷 → 自測 → 跑 → 自動修 → 除錯 → 貼回包)")
    ap.add_argument("--root", default=None, help="VIA 根(…\\movies-dataset\\VeritasIntelligenceAnalytics)")
    ap.add_argument("--source", default=None, help="報告來源夾(不給 = 上一輪 / U/I 選的)")
    ap.add_argument("--package", default=None, help="套件夾(預設 Downloads\\%s)" % PACKAGE)
    ap.add_argument("--python", default=None, help="跑 VRN-2 的 python(預設 VRN2_PY / 上一輪記的 / 本行程)")
    ap.add_argument("--branch", default=BRANCH)
    ap.add_argument("--offline", action="store_true", help="不連 GitHub,只用本機套件")
    ap.add_argument("--ship", action="store_true", help="允許 ⑨ 上船 GitHub(預設只測不推)")
    ap.add_argument("--integrate", choices=("ask", "yes", "no", "skip"), default="ask", help="舊資料庫待決定時:問 / 整合 / 不要 / 先不決定")
    ap.add_argument("--no-open", action="store_true", help="不開瀏覽器")
    ap.add_argument("--verify", action="store_true", help="v0108 也跑 ⑪b 只重跑獨立驗證(預設不跑:整輪時啟動器 ⑪ 已經驗過)")
    ap.add_argument("--launcher-args", default="", help="多帶給啟動器的參數(空白分隔)")
    ap.add_argument("--run-timeout", type=int, default=4 * 3600)
    ap.add_argument("--only", default="", help="只跑這些步驟(逗號分隔:%s)" % ",".join(STEPS))
    for s in ("package", "preflight", "selftest", "run", "fix", "closeout", "pasteback"):
        ap.add_argument("--skip-" + s, action="store_true")
    ap.add_argument("--confirm", nargs="*", default=None, metavar="H-代碼",
                    help="v0121 人工核對:看過原文後親手確認(list = 列出待核與代碼 · H-xxxxxxxx [--note 說明] · revoke H-xxxxxxxx)· 只記你打的 · 確認後重做收尾頁")
    ap.add_argument("--note", default="", help="v0121 --confirm 的說明(例:原圖四點與摘錄一致)")
    ap.add_argument("--selftest", action="store_true", help="本檔自測(不碰真環境)")
    ap.add_argument("--render-closeout", action="store_true", help="v0136 只重做收尾頁(用上一輪 VRN2_RoundAll_latest.json · 不跑任何步驟 · 只寫收尾頁 html + json)")
    fixed, i = [], 0
    while i < len(argv):                                                 # --launcher-args "--no-install":值以 - 開頭時 argparse 會當成選項 → 併成 --launcher-args=…
        if argv[i] == "--launcher-args" and i + 1 < len(argv):
            fixed.append("--launcher-args=" + argv[i + 1])
            i += 2
            continue
        fixed.append(argv[i])
        i += 1
    return ap.parse_args(fixed)


def main(argv=None) -> int:
    args = parse_args(list(sys.argv[1:] if argv is None else argv))
    if args.selftest:
        return selftest()
    if args.confirm is not None:                                             # v0121 人工確認紀錄(只做這件事 · 不跑流程)
        return step_confirm(args)
    if args.render_closeout:                                                 # v0136 只重做收尾頁(含驗算矩陣)
        return step_render(args)
    only = {s.strip() for s in args.only.split(",") if s.strip()}
    want = {s: ((not only or s in only) and not getattr(args, "skip_" + s, False)) for s in STEPS}
    want["verify"] = ("verify" in only) or bool(args.verify)                 # v0108 ⑪b 只在要求時跑
    transcript = Path(tempfile.gettempdir()) / ("VRN2_RoundAll_%s.log" % stamp())
    sys.stdout = Tee(transcript)
    t0 = time.time()
    print("══════ %s %s · %s · Python %s · %s ══════" % (NAME, VERSION, _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), sys.version.split()[0], " → ".join(s for s in STEPS if want[s])), flush=True)
    global PROG
    PROG = Progress([s for s in STEPS if want[s]])                          # v0116 [進度] n/N(PowerShell 的 VIA 加速器進度模板照它畫真百分比)
    root, tried = find_root(args.root)
    accel_late(root)                                                         # v0136 本檔在 VIA 樹外 → 從根補載加速器
    if root:
        say("GREEN", "⓪ VIA 根", str(root))
    else:
        say("RED", "⓪ VIA 根", "找不到(查過:%s)" % " | ".join(tried)[:600], "加 --root <…\\movies-dataset\\VeritasIntelligenceAnalytics>")
    pkg = None
    prog_begin("package", "① 取套件")
    if want["package"]:
        pkg = guarded("① 套件", step_package, root, args)
    else:
        pkg = find_package(args)                                                # v0107 找讀得到的套件夾 · 不跑啟動器 / 自測就不需要
        if pkg:
            say("GRAY", "① 套件", "略過取套件 · 用 %s" % pkg)
        elif want["run"] or want["selftest"]:
            say("YELLOW", "① 套件", "略過取套件 · 找不到讀得到啟動器的套件夾(--package / VRN2_PACKAGE / Downloads\\%s / %s_<時間>)" % (PACKAGE, PACKAGE), "拿掉 --skip-package / --only 讓它取套件")
        else:
            say("GRAY", "① 套件", "略過取套件 · 這輪不跑啟動器也不自測(只做 %s)· 不需要套件" % ",".join(s_ for s_ in STEPS if want[s_]))
    guarded("①b VIA 加速器", step_accel, root, pkg)                          # v0116 本行程點 VIA 加速器(子行程照繼承)
    prog_begin("preflight", "② 診斷")
    vpy, vpy_how = guarded("② VRN-2 Python", vrn2_python, root, args.python, default=(sys.executable, "本行程(找 Python 時出例外)"))
    state = {}
    if want["preflight"]:
        state = guarded("② 診斷", step_preflight, root, pkg, vpy, vpy_how, args, default={}) or {}
    prog_begin("selftest", "③ 全部自測")
    if want["selftest"] and pkg:
        guarded("③ 自測", step_selftest, pkg, vpy)
    prog_begin("run", "④ 跑啟動器")
    if want["run"] and pkg and root:
        guarded("④ 跑啟動器", step_run, pkg, root, vpy, state, args)
    elif want["run"]:
        say("RED", "④ 跑啟動器", "沒有套件或 VIA 根 · 不跑", "看 ① 套件那一行(讀不到 / 雜湊不對 / GitHub 取不到)")
    prog_begin("fix", "⑤ 自動修")
    if want["fix"] and root:
        guarded("⑤ 自動修", step_fix, root, vpy, dict(state, pkg=pkg), args)      # v0110 ⑥f 重跑要套件 runtime
    prog_begin("verify", "⑪b 重跑獨立驗證")
    if want["verify"] and root:
        guarded("⑪b 重跑獨立驗證", step_verify, root, pkg, vpy)
    prog_begin("report", "⑥ 除錯報告")
    report = {}
    if want["report"] and root:
        report = guarded("⑥ 除錯報告", diagnose, root, vpy, default={}) or {}
    overall = worst([r["lamp"] for r in RESULTS])
    summary = {"tool": "%s %s" % (NAME, VERSION), "at": _dt.datetime.now().isoformat(timespec="seconds"), "elapsed_s": round(time.time() - t0, 1), "root": str(root or ""), "package": str(pkg or ""),
               "python": vpy, "overall": overall, "results": RESULTS, "report": report, "transcript": str(transcript)}
    if root:
        try:
            out = Path(root) / "VIA_Reports" / "vrn2" / "VRN2_RoundAll_latest.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
    zplan = pasteback_path() if want["pasteback"] else None
    prog_begin("closeout", "⑧ 收尾頁")
    page = step_closeout(root, summary, zplan) if (want["closeout"] and root) else None     # v0104 ⑧ 收尾頁(貼回包也帶它)
    prog_begin("pasteback", "⑦ 貼回包")
    zpath = guarded("⑦ 貼回包", step_pasteback, root, transcript, zplan) if want["pasteback"] else None
    PROG.end("完成" + ((" · 收尾 %s" % page["state"]) if page else ""))
    counts = {k: sum(1 for r in RESULTS if r["lamp"] == k) for k in ("GREEN", "YELLOW", "RED", "GRAY")}
    reds = [r for r in RESULTS if r["lamp"] == "RED"]
    print("─" * 88)
    print("總表 · 綠 %(GREEN)d · 黃 %(YELLOW)d · 紅 %(RED)d · 灰 %(GRAY)d" % counts + " · %.0f 秒" % (time.time() - t0))
    for r in reds[:12]:
        print("  [RED] %s · %s" % (r["step"], r["detail"][:180]))
    if page:
        print("收尾頁 · %s · %s · %s → %s" % (page["state"], page["state_label"], page["state_text"], page["html"]))
    if root and not args.no_open and os.environ.get("VRN2_NO_UI") != "1" and os.name == "nt":    # v0104 開收尾頁(它連 Workbench);沒有收尾頁 → 照 v0103 開 Workbench
        target = Path(page["html"]) if page else Path(root) / "VIA_Reports" / "vrn2" / "VRN2_Workbench_latest.html"
        if target.is_file() and (page or (want["fix"] and any(r["step"].startswith("⑤ 修") for r in RESULTS))):
            try:
                os.startfile(str(target))  # type: ignore[attr-defined]
            except OSError:
                pass
    for line in rerun_hint(Path(__file__).resolve()):
        print(line)
    print("NEXT: [%s] %s · 紅 %d · 黃 %d · %s%s" % (overall, NAME, counts["RED"], counts["YELLOW"], ("貼回包 " + str(zpath)) if zpath else "(沒打包)", (" · 收尾 %s" % page["state"]) if page else ""), flush=True)
    return {"GREEN": 0, "GRAY": 0, "YELLOW": 2}.get(overall, 1)


def step_confirm(args, script=None) -> int:
    """v0121 --confirm:list → 列上一輪收尾頁的人工核對項(代碼 · 檔 · 指令);H-xxxxxxxx → 記一筆確認;revoke H-xxxxxxxx → 記一筆撤銷 · 然後用上一輪結果重做收尾頁。
    只有操作員親手打這個指令才會寫 VRN2_HumanConfirm.json;RoundAll 的流程(含 ⑤ 自動修)永遠不呼叫它。"""
    root, tried = find_root(args.root)
    if not root:
        print("[RED] 找不到 VIA 根(查過:%s)· 加 --root" % " | ".join(tried)[:400], flush=True)
        return 1
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    doc = jread(v2 / CLOSEOUT_JSON, {}) or {}
    pend = {i.get("code"): i for i in doc.get("items") or [] if isinstance(i, dict) and i.get("code")}
    words = [w for w in (args.confirm or []) if w]
    if not words or words[0] == "list":
        if not pend:
            print("[GRAY] 上一輪收尾頁沒有人工核對項(或收尾頁是 v0121 以前做的 · 先跑一輪:--only closeout)", flush=True)
            return 0
        for code, it in pend.items():
            print("[%s] %s · %s · %s" % ("已核" if it.get("owner") == "人工已核" else "待核", code, it.get("step"), str(it.get("detail") or "")[:240]), flush=True)
            if it.get("owner") != "人工已核":
                print("       你核對過原文 / 做了決定 → %s" % confirm_cmd(script, code), flush=True)
        return 0
    action = "revoke" if words[0] == "revoke" else "confirm"
    codes = words[1:] if action == "revoke" else words
    junk = [w for w in codes if not re.fullmatch(r"H-[0-9a-f]{8}", w)]                # v0135 連提示文字一起貼上(「·」「FAIL」「=」…)
    codes = [w for w in codes if re.fullmatch(r"H-[0-9a-f]{8}", w)]
    if junk:
        print("[YELLOW] 忽略 %d 個不是代碼的字(%s%s)· 多半是連收尾頁的提示文字一起複製了 · 代碼照記" % (len(junk), " ".join(junk[:5])[:80], " …" if len(junk) > 5 else ""), flush=True)
    if not codes:
        print("[RED] 沒有 H-xxxxxxxx 樣子的代碼 · 沒記(先 --confirm list 看代碼)", flush=True)
        return 1
    book = jread(v2 / CONFIRM_BOOK, {}) or {}
    book.setdefault("schema", "VIA.VRN2.HumanConfirm.v1")
    book.setdefault("rule", "只有操作員親手打 --confirm 才寫 · AI / 自動流程永不寫 · 只增(revoke 也是加一筆)· 代碼 = 項目的根 + 內容指紋 · 內容變了舊確認就不算")
    entries = book.setdefault("entries", [])
    bad = []
    for code in codes:
        it = pend.get(code)
        if not it:
            bad.append(code)
            print("[RED] %s 不在上一輪收尾頁的人工核對項(打錯 · 或內容已變 → 先 --confirm list 看現在的代碼)· 沒記" % code, flush=True)
            continue
        entries.append({"code": code, "action": action, "step": it.get("step"), "detail": str(it.get("detail") or "")[:400], "at": _dt.datetime.now().isoformat(timespec="seconds"),
                        "note": str(args.note or "")[:300], "by": "operator(--confirm 指令)", "tool": "%s %s" % (NAME, VERSION)})
        print("[GREEN] %s %s · %s" % ("撤銷" if action == "revoke" else "已記確認", code, it.get("step")), flush=True)
    if len(bad) == len(codes):
        return 1
    v2.mkdir(parents=True, exist_ok=True)
    (v2 / CONFIRM_BOOK).write_text(json.dumps(book, ensure_ascii=False, indent=1), encoding="utf-8")
    summ = jread(v2 / "VRN2_RoundAll_latest.json", {}) or {}
    if summ.get("results"):
        page = build_closeout(root, summ["results"], summ, None, script or __file__)
        print("收尾頁(用上一輪的結果重做)· %s · %s · %s → %s" % (page["state"], page["state_label"], page["state_text"], page["html"]), flush=True)
    return 0 if not bad else 2


def accel_late(root) -> bool:
    """v0136 本檔在 VIA 樹外(Downloads / TEMP)時,匯入時找不到加速器 → 找到 VIA 根後再從 <根>\\supportive modules 載一次(只讀匯入 · 載不到照實 None)。"""
    global VIA_ACCEL
    if VIA_ACCEL is not None:
        return True
    sm = Path(root) / "supportive modules" if root else None
    if sm is not None and (sm / "VIA_SuperAccel_Module.py").is_file():
        try:
            if str(sm) not in sys.path:
                sys.path.insert(0, str(sm))
            import VIA_SuperAccel_Module as _accel  # noqa: N813
            VIA_ACCEL = _accel
        except Exception:  # noqa: BLE001
            VIA_ACCEL = None
    return VIA_ACCEL is not None


def step_render(args, script=None) -> int:
    """v0136 --render-closeout:用上一輪的 VRN2_RoundAll_latest.json 重做收尾頁(含財務數字驗算結果矩陣)· 不跑啟動器 / 擷取 / 修正 · 只寫收尾頁 html + json。"""
    root, tried = find_root(args.root)
    if not root:
        print("[RED] 找不到 VIA 根(查過:%s)· 加 --root" % " | ".join(tried)[:400], flush=True)
        return 1
    accel_late(root)
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    summ = jread(v2 / "VRN2_RoundAll_latest.json", {}) or {}
    if not summ.get("results"):
        print("[RED] 沒有上一輪的結果(%s 不在 / 沒有 results)· 先跑一輪 · 收尾頁沒動" % (v2 / "VRN2_RoundAll_latest.json"), flush=True)
        return 1
    page = build_closeout(root, summ["results"], summ, None, script or __file__)
    vm, sp = page.get("verify_matrix") or {}, page.get("visual_spec") or {}
    c = vm.get("counts") or {}
    print("[%s] 視覺規格冊 · %s" % (sp.get("lamp", "YELLOW"), sp.get("why") or "—"), flush=True)
    print("[%s] 財務數字驗算結果矩陣 · %d 列 · 綠 %d · 黃 %d · 紅 %d · 灰 %d(未驗 %d · 舊證據 %d)· 收尾 KPI:%s" % (
        "GRAY" if vm.get("error") else ("RED" if c.get("RED") else ("YELLOW" if c.get("YELLOW") or c.get("GRAY") else "GREEN")), len(vm.get("rows") or []),
        c.get("GREEN", 0), c.get("YELLOW", 0), c.get("RED", 0), c.get("GRAY", 0), vm.get("unverified", 0), vm.get("stale", 0), vm.get("kpi_verdict") or "—"), flush=True)
    print("收尾頁(用上一輪 %s 的結果重做 · 沒重跑)· %s · %s · %s → %s" % (str(summ.get("at") or "")[:19], page["state"], page["state_label"], page["state_text"], page["html"]), flush=True)
    print("[VIA_ACCEL] %s" % ("載到" if VIA_ACCEL is not None else "沒載到(VIA 根沒有 supportive modules\\VIA_SuperAccel_Module.py)"), flush=True)
    if not getattr(args, "no_open", False) and os.environ.get("VRN2_NO_UI") != "1" and os.name == "nt":
        try:
            os.startfile(page["html"])  # type: ignore[attr-defined]
        except OSError as error:
            print("[GRAY] 收尾頁沒自動開(%s)· 自己開上面那個檔" % type(error).__name__, flush=True)
    return 0


def rerun_hint(script: Path) -> list:
    """下次怎麼跑:完整路徑加引號(cmd 與 PowerShell 都能直接貼;%USERPROFILE% 只有 cmd 認得)。"""
    exe = "python"
    return ["下次(cmd / PowerShell 都能貼 · 一行一個指令 · 整行複製;第 1 行整輪 · 第 2 行不重跑只修 + 除錯 + 打包 · 第 3 行只診斷 + 自測):",
            '%s "%s"' % (exe, script),
            '%s "%s" --skip-run --integrate yes' % (exe, script),
            '%s "%s" --only preflight,selftest' % (exe, script)]


# ===== 12. 自測 =====
def selftest() -> int:
    bad = []
    accel_late(find_root(None)[0])                                           # v0136 先找真的 VIA 根補載加速器(之後才換成暫存環境)

    ran = []

    def chk(label, cond):
        ran.append(label)
        print(("[PASS] " if cond else "[FAIL] ") + label, flush=True)
        if not cond:
            bad.append(label)

    class A:
        integrate = "no"
    saved_env = {k: os.environ.get(k) for k in ("USERPROFILE", "HOME", "VRN2_DOWNLOADS", "VRN2_ROOT", "VIA_ROOT", "VIA_FETCH_PY", "VRN2_PACKAGE", "VIA_VRN2_NO_BOOKSOURCE")}
    os.environ["VIA_VRN2_NO_BOOKSOURCE"] = "1"                                  # v0131 舊項目照舊(⑬a / 補欄只在 101 驗)
    with tempfile.TemporaryDirectory(prefix="vrn2-roundall-") as td:
        td = Path(td)
        for k in ("VRN2_ROOT", "VIA_ROOT", "VIA_FETCH_PY", "VRN2_PACKAGE"):
            os.environ.pop(k, None)
        os.environ["USERPROFILE"] = os.environ["HOME"] = str(td / "home")
        os.environ["VRN2_DOWNLOADS"] = str(td / "home" / "Downloads")
        root = td / "home" / "OneDrive" / "Documents" / "movies-dataset" / "VeritasIntelligenceAnalytics"
        (root / "functional modules" / "VRN2").mkdir(parents=True)
        reg0 = globals()["registry_root"]                                    # v0136 ① ② 不吃本機狀態:本檔在倉裡 / 本機註冊了 vrn2:// 都不算
        globals()["_SELF_FILE"], globals()["registry_root"] = str(td / "dl" / "VRN2_RoundAll.py"), (lambda: None)
        (root / "supportive modules").mkdir(parents=True)
        got, tried = find_root(None)
        chk("① 找 VIA 根:沒有參數 / 環境變數 → 預設位置 OneDrive\\Documents\\movies-dataset 找到 · 查過的地方都記", got == root and any("預設位置" in t for t in tried))
        other = td / "elsewhere" / "VIA"
        (other / "functional modules").mkdir(parents=True)
        (other / "supportive modules").mkdir(parents=True)
        ctx = Path(os.environ["VRN2_DOWNLOADS"]) / "VRN2_Closeout_v0146"
        ctx.mkdir(parents=True)
        (ctx / "VRN2_Runtime_Context.json").write_text(json.dumps({"root": str(other)}), encoding="utf-8")
        chk("② 找 VIA 根:啟動器記的 Runtime_Context 優先於預設位置 · --root 最優先", find_root(None)[0] == other and find_root(str(root))[0] == root)
        globals()["_SELF_FILE"], globals()["registry_root"] = None, reg0
        # ③ 套件安裝 / 竄改 / 錯雜湊
        src = td / "build" / PACKAGE
        src.mkdir(parents=True)
        files = {LAUNCHER: b"print('launcher')\n", RUNTIME_ZIP: b"zipbytes", "README.txt": b"readme"}
        for n, b in files.items():
            (src / n).write_bytes(b)
        man = {"files": [{"path": n, "sha256": hashlib.sha256(b).hexdigest()} for n, b in files.items()]}
        (src / "PACKAGE_SHA256.json").write_text(json.dumps(man), encoding="utf-8")
        zp = td / "build" / (PACKAGE + ".zip")
        with zipfile.ZipFile(zp, "w") as z:
            for p in sorted(src.iterdir()):
                z.write(str(p), PACKAGE + "/" + p.name)
        want = sha256_file(zp)
        pkg = Path(os.environ["VRN2_DOWNLOADS"]) / PACKAGE
        r1 = install_package(zp, want, pkg)
        r2 = install_package(zp, want, pkg)
        (pkg / LAUNCHER).write_bytes(b"tampered")
        r3 = install_package(zp, want, pkg)
        backups = list(pkg.parent.glob(PACKAGE + ".bak_*"))
        r4 = install_package(zp, "0" * 64, pkg)
        chk("③ 套件:裝好(逐檔相符 · zip 也放進套件夾)→ 再裝 = 本機已是 → 竄改 → 整夾改名備份再裝(不刪)→ 雜湊不對拒用",
            r1["lamp"] == "GREEN" and (pkg / (PACKAGE + ".zip")).is_file() and "本機已是" in r2["detail"] and r3["lamp"] == "GREEN" and (pkg / LAUNCHER).read_bytes() == files[LAUNCHER] and len(backups) == 1 and (backups[0] / LAUNCHER).read_bytes() == b"tampered" and r4["lamp"] == "RED")
        # ④ git 取發行夾
        if shutil.which("git"):
            remote, work = td / "remote.git", td / "clone"
            subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True)
            rel = td / "relsrc"
            (rel / RELEASE_REL).mkdir(parents=True)
            shutil.copy2(str(zp), str(rel / RELEASE_REL / zp.name))
            (rel / RELEASE_REL / RELEASE_JSON).write_text("{}", encoding="utf-8")
            g = ["git", "-c", "user.email=t@t", "-c", "user.name=t"]
            subprocess.run(["git", "-C", str(rel), "init", "-q", "-b", "x"], check=True)
            subprocess.run(["git", "-C", str(rel), "add", "-A"], check=True)
            subprocess.run(g + ["-C", str(rel), "commit", "-qm", "rel"], check=True)
            subprocess.run(["git", "-C", str(rel), "push", "-q", str(remote), "x:refs/heads/" + BRANCH], check=True, capture_output=True)
            subprocess.run(["git", "clone", "-q", str(remote), str(work)], check=True, capture_output=True)
            z2, j2, how = git_fetch_release(work, BRANCH, td)
            chk("④ git:從分支 archive 發行夾 → zip 雜湊與建置的一樣 · 來源記分支", z2 is not None and sha256_file(z2) == want and how == "GitHub " + BRANCH and j2.is_file())
        else:
            print("[SKIP] ④ 沒有 git")
        # ⑤ 修正計畫(純判斷)
        v2 = root / "VIA_Reports" / "vrn2"
        (v2 / "output").mkdir(parents=True)
        (v2 / "market").mkdir()
        (v2 / "output" / "VRN2_BasicInfo_latest.json").write_text("[]", encoding="utf-8")
        (v2 / "VRN2_HistoryAlign_latest.json").write_text("{}", encoding="utf-8")
        time.sleep(0.05)
        (v2 / "market" / "VRN2_Market_latest.json").write_text('{"per_file": {}}', encoding="utf-8")
        (v2 / "VRN2_Output_Config.json").write_text(json.dumps({"output_dir": str(td / "out")}), encoding="utf-8")
        (v2 / "VRN2_Integrate_latest.json").write_text(json.dumps({"state": "PENDING_USER", "candidates": [{"readable": True}]}), encoding="utf-8")
        (v2 / "VRN2_Launcher.lock").write_text(json.dumps({"pid": 2 ** 22 + 12345}), encoding="utf-8")
        receipt = {"market": {"lamp": "YELLOW", "detail": "VRN2_MarketFetch_v0112.py · Python 本行程 · 擷取 YELLOW:缺套件"}, "consensus": {"run": {"lamp": "YELLOW", "why": "擷取環境缺 yfinance(x)"}}, "history_align": {"lamp": "GRAY"}}
        plan = [k for k, _ in plan_fixes(root, receipt, "/x/py", A(), "/x/MarketFetch.py")]
        chk("⑤ 修正計畫:⑥e 用錯 Python → market · 缺 yfinance → consensus · 市場比歷史新 → history · Combined 不在 → combined · 有修 → store · 待決定 → integrate · 過期鎖 → lock · 最後 workbench",
            plan == ["market", "consensus", "history", "combined", "store", "integrate", "lock", "workbench"])
        plan2 = [k for k, _ in plan_fixes(root, {"market": {"lamp": "GREEN"}, "consensus": {"run": {"lamp": "GREEN"}}, "history_align": {"lamp": "GREEN"}}, None, type("B", (), {"integrate": "skip"})(), "")]
        chk("⑤b 修正計畫:沒有擷取 Python · 整合模式 skip → 只剩 history / combined / store / lock / workbench(不亂修)", plan2 == ["history", "combined", "store", "lock", "workbench"])
        # ⑥ 除錯報告
        RESULTS.clear()
        sys_stdout = sys.stdout
        (v2 / RECEIPT).write_text(json.dumps({"version": "ActivateVRN-2 v0147", "rc": 1, "elapsed_s": 10, "passes": [{}], "steps": [{"step": "③ 環境檢查與補裝", "lamp": "RED", "detail": "缺 7"}, {"step": "⑥e 市場擷取", "lamp": "GRAY", "detail": "沒有 MarketFetch"}, {"step": "⑦ 啟動", "lamp": "GREEN"}],
                                              "output_gaps": [{"book": "FinancialData", "file": "a.pdf"}]}, ensure_ascii=False), encoding="utf-8")
        (v2 / "VRN2_VerbatimVerify_latest.json").write_text(json.dumps({"verdict": "FAIL", "counts": {"PASS": 3, "FAIL": 1}, "rows": [{"file": "3014TT.pdf", "point": 3, "state": "FAIL", "match": "not found"}, {"file": "b.pdf", "point": 1, "state": "PASS"}]}), encoding="utf-8")
        comb = [{c: "x" for c in COMBINED_HEAD + ["%d_DILUTED_EPS_FACTSET" % y for y in (2026, 2027, 2028)] + ["%d_PER_FACTSET" % y for y in (2026, 2027, 2028)] + COMBINED_TAIL}]
        comb[0]["TARGET_PRICE(ADJ)"] = ""
        (v2 / "output" / "VRN2_Combined_latest.json").write_text(json.dumps(comb), encoding="utf-8")
        (v2 / "consensus").mkdir()
        (v2 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps({"year_n": 2026}), encoding="utf-8")
        (v2 / "VRN2_Workbench_latest.html").write_text('<div id="first"></div><div id="outfolder"></div>Report Date / 報告日期 function fitStats', encoding="utf-8")
        import io
        sys.stdout = io.StringIO()
        try:
            rep = diagnose(root)
        finally:
            sys.stdout = sys_stdout
        areas = {x["area"]: x for x in rep["findings"]}
        chk("⑥ 除錯:收尾 rc 1 紅 · 非綠步驟帶下一步(③ / ⑥e)· 四點核對列出 3014TT 第 3 點 · 缺項 · Combined 欄序正確但調整後目標價空 1 · Workbench 缺「百萬台幣換算」標記",
            areas["收尾收據"]["lamp"] == "RED" and "VCGC" in areas["步驟 ③ 環境檢查與補裝"]["next"] and "MarketFetch" in areas["步驟 ⑥e 市場擷取"]["next"] and "3014TT.pdf 第 3 點 FAIL" in areas["四點原文核對"]["finding"]
            and areas["輸出缺項"]["lamp"] == "YELLOW" and "欄序正確" in areas["Combined 冊"]["finding"] and '"TARGET_PRICE(ADJ)": 1' in areas["Combined 冊"]["finding"] and "百萬台幣換算" in areas["Workbench U/I"]["finding"])
        # ⑦ 修正後的收據備份 + 標註
        rpath = v2 / RECEIPT
        rec = jread(rpath, {})
        _patch_receipt(rpath, rec, {"⑥e": ("YELLOW", "擷取 YELLOW")})
        _patch_receipt(rpath, jread(rpath, {}), {"⑥e": ("GREEN", "擷取 GREEN")})
        backup = jread(rpath.with_name(rpath.stem + ".before_roundall.json"), {})
        now = jread(rpath, {})
        chk("⑦ 收據:先備份一次(原燈 GRAY 留在備份)· 被修的步驟換燈 + 註明 RoundAll 修正後 · roundall 欄", backup["steps"][1]["lamp"] == "GRAY" and now["steps"][1]["lamp"] == "GREEN" and now["steps"][1]["detail"].startswith("RoundAll 修正後") and now["roundall"]["fixed"]["⑥e"]["lamp"] == "GREEN")
        # ⑧ 貼回包
        tr = td / "t.log"
        tr.write_text("\n".join("line %d" % i for i in range(400)), encoding="utf-8")
        sys.stdout = io.StringIO()
        try:
            zpath = step_pasteback(root, tr)
        finally:
            sys.stdout = sys_stdout
        with zipfile.ZipFile(zpath) as z:
            names = set(z.namelist())
            last = z.read("digest_last300.txt").decode("utf-8").splitlines()
        chk("⑧ 貼回包:Downloads 下 · 逐字稿 + 最後 300 行 + 收尾收據 + 備份 + Combined / Workbench", zpath.parent == Path(os.environ["VRN2_DOWNLOADS"]) and "transcript.txt" in names and len(last) == 300 and last[0] == "line 100"
            and "vrn2/" + RECEIPT in names and "vrn2/VRN2_Closeout_v0178.before_roundall.json" in names and "vrn2/VRN2_Workbench_latest.html" in names)
        # ⑨ 子行程串流 + 逾時 + 心跳
        rc, lines = run_stream([sys.executable, "-c", "import time;print('a');print('b')"], quiet=True)
        rc2, lines2 = run_stream([sys.executable, "-c", "import time;time.sleep(30)"], timeout=6, quiet=True, heartbeat=1)
        chk("⑨ 子行程:逐行收 · 逾時會停並記紅", rc == 0 and lines == ["a", "b"] and rc2 != 0 and "逾時" in lines2[-1])
        chk("⑩ 燈號合併 / PID / 結束碼:紅 > 黃 > 綠灰 · 不存在的 PID 不算活", worst(["GREEN", "GRAY"]) in ("GREEN", "GRAY") and worst(["GREEN", "YELLOW"]) == "YELLOW" and worst(["YELLOW", "RED"]) == "RED" and pid_alive(os.getpid()) and not pid_alive(2 ** 22 + 12345))
        chk("⑪ 參數:--only / --skip / --integrate 解析 · --launcher-args 的值以 - 開頭也收得到", parse_args(["--only", "fix,report", "--integrate", "yes", "--skip-selftest"]).integrate == "yes" and parse_args(["--skip-run"]).skip_run
            and parse_args(["--launcher-args", "--no-install --x", "--no-open"]).launcher_args == "--no-install --x" and parse_args(["--launcher-args", "--no-install"]).no_open is False)
        # ⑫ 擷取 Python 不用退役 / 備份環境
        envs = Path(os.environ["USERPROFILE"]) / "envs"
        for name in ("via_core.retired-20260914_111946", "via_tw_fetch.bak_1", "old_backup", "work"):
            exe = envs / name / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
            exe.parent.mkdir(parents=True, exist_ok=True)
            exe.write_text("", encoding="utf-8")
        cands = fetch_python_candidates()
        chk("⑫ 擷取 Python 候選:via_core.retired-… / via_tw_fetch.bak_1 / old_backup 略過並記下 · work 照收 · 本行程最後",
            any("work" in c for c in cands) and not any(("retired" in c or ".bak_" in c or "old_backup" in c) for c in cands) and set(SKIPPED_ENVS) == {"via_core.retired-20260914_111946", "via_tw_fetch.bak_1", "old_backup"} and cands[-1] == sys.executable)
        # ⑬ ⑭ 除錯報告的證據
        (v2 / "output" / "VRN2_Summary_latest.json").write_text(json.dumps([{"FILENAME": "3014TT.pdf", "POINT_3": "營收年增 25% 優於預期"}], ensure_ascii=False), encoding="utf-8")
        (v2 / "market" / "vdf").mkdir(parents=True, exist_ok=True)
        (v2 / "market" / "vdf" / "last_error.txt").write_text("Traceback\nConnectionError: www.twse.com.tw timed out\n", encoding="utf-8")
        (v2 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps({"year_n": 2026, "yf_404": ["6933.TW"], "yf_ticker_map": {"codes": 3, "tpex": ["5274"]}}), encoding="utf-8")
        rr = jread(v2 / RECEIPT, {})
        for st in rr.get("steps") or []:
            if str(st.get("step", "")).startswith("⑥e"):
                st["lamp"] = "YELLOW"                                    # ⑦ 把它標成綠了;⑭ 要「⑥e 不綠」
        (v2 / RECEIPT).write_text(json.dumps(rr, ensure_ascii=False), encoding="utf-8")
        sys.stdout = io.StringIO()
        try:
            rep2 = diagnose(root)
        finally:
            sys.stdout = sys_stdout
        a2 = {x["area"]: x for x in rep2["findings"]}
        chk("⑬ 除錯:四點 FAIL 帶摘錄原文(3014TT 第 3 點「營收年增 25% 優於預期」)", "營收年增 25% 優於預期" in a2.get("四點 FAIL 摘錄", {}).get("finding", ""))
        chk("⑭ 除錯:⑥e 不綠 → last_error.txt 最後幾行(timed out)· ⑥f Yahoo 404 代號與上櫃 .TWO 數", "timed out" in a2.get("⑥e 擷取錯誤(last_error.txt)", {}).get("finding", "") and "6933.TW" in a2.get("⑥f Yahoo 代號", {}).get("finding", "") and "上櫃 .TWO 1" in a2.get("⑥f Yahoo 代號", {}).get("finding", ""))
        hint = rerun_hint(Path("C:/Users/x/Downloads/VRN2_RoundAll_v0135.py"))
        chk("⑮ 下次怎麼跑:完整路徑加引號(兩種殼都能貼 · 不用 %USERPROFILE% · 指令行沒有 :: / # 註解尾巴 · 行首就是 python)· 整輪 / --skip-run / --only preflight,selftest",
            len(hint) == 4 and all(h.startswith('python "') for h in hint[1:]) and not any("%USERPROFILE%" in h or "::" in h or "#" in h for h in hint[1:]) and hint[2].endswith("--skip-run --integrate yes") and hint[1].endswith('.py"'))
        # ⑯ ~ ⑲ v0102
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            try:
                compile(Path(__file__).read_text(encoding="utf-8"), str(Path(__file__)), "exec")
                clean = True
            except SyntaxError:
                clean = False
        chk("⑯ 本檔編譯不出 SyntaxWarning(docstring 的 Windows 路徑反斜線成對 · v0101 在桌機印 invalid escape sequence)", clean)
        (v2 / "consensus" / "factset_yfinance_consensus_quality_matrix.csv").write_text("\ufeffcode,check_id,actual,expected,status,severity,note\n6933,FACTSET_TARGET,0,>0,FAIL,FAIL,no coverage\n2330,HTTP_PAGE_200,200,200,PASS,FAIL,ok\n", encoding="utf-8")
        vi = v2 / "verify_independent"
        vi.mkdir(exist_ok=True)
        (vi / "VRN2_IndependentVerify_20261029_000000.json").write_text(json.dumps({"version": "VRN2_IndependentVerifier_v0114", "basic": [{"FILENAME": "MS-3661 20251203.pdf", "checks": {"CURRENT_PRICE_REPORT": "FAIL · 前 4 頁沒有這個數", "TARGET_PRICE": "PASS · 第 1 頁"}}]}), encoding="utf-8")
        (v2 / "output" / "VRN2_BasicInfo_latest.json").write_text(json.dumps([{"FILENAME": "MS-3661 20251203.pdf", "CURRENT_PRICE_REPORT": "3190.00", "TARGET_PRICE": "4388.00", "UPSIDE_PCT": "38"}]), encoding="utf-8")
        pdf_ok = False
        try:
            try:
                import pymupdf as fitz  # noqa: WPS433
            except ImportError:
                import fitz  # noqa: WPS433
            (v2 / "scope_in").mkdir(exist_ok=True)
            doc = fitz.open()
            page = doc.new_page()
            for i, line in enumerate(("Morgan Stanley Taiwan", "Price target NT$4,388.00", "Shr price, close (Dec 3, 2025) NT$3,190.00", "Up/downside to price target (%) 38")):
                page.insert_text((72, 72 + 16 * i), line, fontsize=11)
            doc.save(str(v2 / "scope_in" / "MS-3661 20251203.pdf"))
            import pypdfium2  # noqa: F401,WPS433
            pdf_ok = True
        except Exception:  # noqa: BLE001
            pass
        sys.stdout = io.StringIO()
        try:
            rep3 = diagnose(root, sys.executable)
        finally:
            sys.stdout = sys_stdout
        a3 = {x["area"]: x for x in rep3["findings"]}
        chk("⑰ 除錯:⑥f 共識閘 FAIL 列(只列 status FAIL:6933 FACTSET_TARGET)· ⑪ 驗證器版本 v0114 = 綠(v0108 起 v0114 以前算舊)", "6933 FACTSET_TARGET" in a3.get("⑥f 共識閘 FAIL 列", {}).get("finding", "") and "2330" not in a3.get("⑥f 共識閘 FAIL 列", {}).get("finding", "")
            and a3.get("⑪ 驗證器版本", {}).get("lamp") == "GREEN")
        ev = a3.get("⑪ 基本資料 FAIL 證據", {}).get("finding", "")
        if pdf_ok:
            chk("⑱ 除錯:⑪ 基本資料 FAIL 證據 = 冊值 + 原 PDF 那一行(「Shr price, close (Dec 3, 2025) NT$3,190.00」)· 寫 VRN2_FailEvidence_latest.json", "MS-3661" in ev and "3,190.00" in ev and (v2 / "VRN2_FailEvidence_latest.json").is_file())
        else:
            chk("⑱ 除錯:⑪ 基本資料 FAIL 證據(本 Python 沒有 PyMuPDF / pypdfium2 → 只驗冊值與「找不到 / 讀不到」說明)", "MS-3661" in ev and "3190.00" in ev)
        cmds = vcgc_fetch_commands()
        chk("⑲ 交 VCGC 的擷取環境指令:cmd / PowerShell 各一組 · 帶 VDF 界線且加引號(cmd 的 < 不會變導向)", len(cmds) == 4 and '"pandas>=2.2,<3"' in cmds[1] and "$env:USERPROFILE" in cmds[3] and '"pandas>=2.2,<3"' in VCGC_FETCH_ENV[1])
        # ⑳ ~ ㉒ v0103
        rr = {"market": {"lamp": "YELLOW", "detail": "VRN2_MarketFetch_v0112.py · Python 本行程 · 擷取 RED:…", "runner": "VRN2_MarketFetchRun_v0100.py", "fetch_python": {"python": "/x/py"}}, "consensus": {"run": {"lamp": "GREEN"}}, "history_align": {"lamp": "GRAY"}}
        chk("⑳ 修正計畫:⑥e 已經經 MarketFetchRun(合 VDF 界線)跑過 → 不重抓(v0102 因為「Python 本行程」又抓了一輪)", "market" not in [k for k, _ in plan_fixes(root, rr, "/x/py", A(), "/x/MarketFetch.py")])
        ev_ok = False
        try:
            try:
                import pymupdf as fitz  # noqa: WPS433
            except ImportError:
                import fitz  # noqa: WPS433
            import pypdfium2  # noqa: F401,WPS433
            doc = fitz.open()
            page = doc.new_page()
            for i, line in enumerate(("Morgan Stanley Taiwan", "We reiterate our OW rating with a NT$730 price target.", "Irene.Yen@morganstanley.com +886 2 2730-2869",
                                      "Shr price, close (Sep 15, 2026) NT$510.00", "Price target NT$4,388.00 · upside 38%")):
                page.insert_text((72, 72 + 16 * i), line, fontsize=10)
            pdf = Path(td) / "ev.pdf"
            doc.save(str(pdf))
            done = subprocess.run([sys.executable, "-X", "utf8", "-c", EVIDENCE_PY, str(pdf), json.dumps([["CURRENT_PRICE_REPORT", "510.00"], ["TARGET_PRICE", "730.00"], ["UPSIDE_PCT", "38"]])], capture_output=True, text=True, encoding="utf-8", timeout=120)
            got = json.loads(done.stdout.strip().splitlines()[-1])
            lines_of = {k: [r["line"] for r in got if k in r.get("values", [])] for k in ("CURRENT_PRICE_REPORT", "TARGET_PRICE", "UPSIDE_PCT")}
            ev_ok = (lines_of["CURRENT_PRICE_REPORT"] == ["Shr price, close (Sep 15, 2026) NT$510.00"] and lines_of["TARGET_PRICE"] == ["We reiterate our OW rating with a NT$730 price target."]
                     and lines_of["UPSIDE_PCT"] == ["Price target NT$4,388.00 · upside 38%"] and not any("@" in r.get("line", "") for r in got))
            chk("㉑ 證據逐值:數字相等才算(38 不對到 4388 · 730 不對到電話 2730-2869)· Email / 電話行跳過", ev_ok)
        except Exception as error:  # noqa: BLE001
            print("[SKIP] ㉑ 沒有 PyMuPDF / pypdfium2(%s)· 不產生 PDF" % type(error).__name__)
        (v2 / "market" / "vdf" / "last_error.txt").write_text("CMD: python VDF_TW_AllInOne_v039.py --datasets financial\n[FIN] 1303 1/43\n[ERROR] PermissionError: Existing VIA network bridge denied this request\n", encoding="utf-8")
        sys.stdout = io.StringIO()
        try:
            rep4 = diagnose(root, None)
        finally:
            sys.stdout = sys_stdout
        a4 = {x["area"]: x for x in rep4["findings"]}
        chk("㉒ 除錯:⑥e last_error 是 VIA 網路工具 DENY(MOPS)→ 說明「不繞道 · 交 VCGC 決定」· ⑬b 無歷史的原因", "VCGC" in a4.get("⑥e MOPS 財報被拒(VIA 網路工具 DENY)", {}).get("next", "") and "MOPS" in a4.get("⑥e MOPS 財報被拒(VIA 網路工具 DENY)", {}).get("finding", ""))
        # ㉓ ~ ㉗ v0104 收尾頁
        ctx0 = {"receipt": True, "mops_deny": True, "fetch_env_ok": True, "no_cov": {"6933", "4171"}, "gate_other": set(), "combined_gaps": {"TARGET_PRICE(ADJ)": {"原文沒有目標價": 15}}, "combined_owner": None}
        rows = [("YELLOW", "⑥ 收尾收據", "ActivateVRN-2 v0178 · rc 2 · 3654 秒", "彙總"), ("YELLOW", "⑥ ⑥e MOPS 財報被拒(VIA 網路工具 DENY)", "VDF 引擎打 MOPS", "VCGC"),
                ("YELLOW", "⑥ 步驟 ⑥e 市場擷取(TWSE / TPEX / Yahoo · 借共用 Market", "擷取 RED:失敗 4 · rc2", "VCGC"), ("YELLOW", "⑥ 四點原文核對", "REVIEW_OCR · {\"PASS\": 204, \"OCR_PENDING\": 4}", "人工"),
                ("RED", "⑥ 四點原文核對", "FAIL · 3014TT 第 3 點", "VRN-2"), ("YELLOW", "⑥ ⑥f 共識閘 FAIL 列", "2 列 · 代號 4171,6933 · 404", "資料源"), ("YELLOW", "⑥ 完成判定 · ① 結果計算驗證", "黃 1(提醒 · 不擋完成)", "提醒"),
                ("YELLOW", "⑥ ⑪ 基本資料 FAIL 證據", "MS-8358 20260916.pdf · CURRENT_PRICE_REPORT FAIL", "人工"), ("RED", "⑥ 步驟 ⑪ 獨立驗證(背景 · 只讀)", "逾時 3600 秒", "VRN-2"),
                ("YELLOW", "⑥ Combined 冊", "52 列 · 欄序正確", "資料源"), ("RED", "③ 自測 · VRN2_Workbench_v0102.py", "rc 1", "VRN-2"), ("YELLOW", "⑥ 冪等閘", "NONDETERMINISTIC", "VRN-2"),
                ("YELLOW", "② 擷取 Python · VDF 版本界線(⑥e)", "沒有合 pandas>=2.2 的 Python", "VCGC"), ("GREEN", "⑥ Workbench U/I", "都在", None)]
        got = [(owner_of({"lamp": l, "step": st, "detail": d}, ctx0) or (None,))[0] for l, st, d, _ in rows]
        chk("㉓ 收尾頁負責方:收據 rc = 彙總 · MOPS DENY / 擷取環境 = VCGC · OCR / ⑪ 證據 = 人工 · 四點 FAIL / 驗證器逾時 / 自測紅 / 冪等 = VRN-2 · 404 = 資料源 · 不擋 = 提醒 · 綠 = 不列",
            got == [o for *_, o in rows])
        chk("㉓b 認不出來的一律 VRN-2(不把別人的事說成結案)· 沒有收據時「收尾收據」不算彙總", owner_of({"lamp": "YELLOW", "step": "⑥ 新的檢查", "detail": "?"}, ctx0)[0] == "VRN-2"
            and owner_of({"lamp": "RED", "step": "⑥ 收尾收據", "detail": "沒有 x"}, dict(ctx0, receipt=False))[0] == "VRN-2")
        st = [closeout_state([{"owner": o} for o in owners])[0] for owners in (["VRN-2", "VCGC"], ["VCGC", "人工", "資料源"], ["人工", "資料源"], ["資料源"], [])]
        chk("㉔ 結案狀態:VRN-2 有 → OPEN > VCGC → BLOCKED > 人工 → REVIEW > 資料源 → DATA_GAP > PASS(BLOCKED / REVIEW / DATA_GAP 不是成功)", st == ["OPEN", "BLOCKED", "REVIEW", "DATA_GAP", "PASS"])
        gaps, gown = combined_gaps([{"TICKER": "2330", "TARGET_PRICE": "", "TARGET_PRICE(ADJ)": "", "FACTSET_TARGET_PRICE_MEDIAN": "1450", "YFINANCE_TARGET_PRICE_MEDIAN": "1500", "2026_DILUTED_EPS_FACTSET": "60", "STATUS": ""},
                                    {"TICKER": "6933", "TARGET_PRICE": "100", "TARGET_PRICE(ADJ)": "", "FACTSET_TARGET_PRICE_MEDIAN": "", "YFINANCE_TARGET_PRICE_MEDIAN": "90", "2026_DILUTED_EPS_FACTSET": "",
                                     "STATUS": "TARGET_PRICE(ADJ): 缺:MISSING(報告日前沒有日資料) | CONSENSUS: 缺:沒有共識資料(⑥f) · 鉅亨沒有 FactSet 頁(404)"}], {"6933"}, True)
        only_src, own_src = combined_gaps([{"TICKER": "2330", "TARGET_PRICE": "", "TARGET_PRICE(ADJ)": "", "STATUS": ""}], set(), True)
        odd, own_odd = combined_gaps([{"TICKER": "2330", "TARGET_PRICE": "100", "TARGET_PRICE(ADJ)": "", "STATUS": "TARGET_PRICE(ADJ): 缺:除以零"}], set(), True)
        chk("㉕ Combined 空格照原因分:原文沒有目標價不是缺(只剩它 → 綠)· 報告日前沒有日資料 / 鉅亨 404 = 資料源 · 說不出原因 = VRN-2",
            gaps["TARGET_PRICE(ADJ)"] == {"原文沒有目標價": 1, "MISSING(報告日前沒有日資料)": 1} and gaps["FACTSET_TARGET_PRICE_MEDIAN"] == {"鉅亨沒有這檔的 FactSet 頁(404)": 1} and gown == "資料源"
            and own_src is None and only_src == {"TARGET_PRICE(ADJ)": {"原文沒有目標價": 1}} and own_odd == "VRN-2")
        RESULTS.clear()
        for l, st_, d, _ in rows:
            RESULTS.append({"lamp": l, "step": st_, "detail": d, "hint": ""})
        RESULTS.append({"lamp": "YELLOW", "step": "⑥ 輸出缺項", "detail": "<script>alert(1)</script> & \"q\"", "hint": ""})
        (v2 / "market" / "vdf").mkdir(parents=True, exist_ok=True)
        sys.stdout = io.StringIO()
        try:
            page = step_closeout(root, {"at": "2026-10-29T21:00:00", "elapsed_s": 12.5, "package": str(td / "pkg"), "transcript": str(td / "t.log")}, td / "home" / "Downloads" / "VRN2_PasteBack_x.zip", "C:/Users/x/Downloads/VRN2_RoundAll_v0135.py")
        finally:
            sys.stdout = sys_stdout
        html_ = (v2 / CLOSEOUT_HTML).read_text(encoding="utf-8")
        cj = jread(v2 / CLOSEOUT_JSON, {})
        chk("㉖ 收尾頁寫出 html + json:狀態 OPEN(有 VRN-2 項)· 負責方各類都在 · 待辦表 / 檔案 / 下次指令 / 複製鈕 · 不連外(沒有 http)· 內容跳脫(<script> 不會原樣出現)· 貼回包連結用先定好的路徑(之後才打包)",
            page is not None and page["state"] == "OPEN" and cj.get("state") == "OPEN" and not cj.get("vrn2_closed") and 'class="state s-OPEN"' in html_ and "VRN-2 要修" in html_ and "交 VCGC" in html_ and "人工核對" in html_
            and "資料源沒有" in html_ and 'id="items"' in html_ and "下次怎麼跑" in html_ and "VRN2_RoundAll_v0135.py" in html_ and "複製" in html_ and "http://" not in html_ and "https://" not in html_
            and "<script>alert(1)" not in html_ and "&lt;script&gt;alert(1)&lt;/script&gt;" in html_ and html_.count("<script>") == 1 and RESULTS[-1]["step"] == "⑧ 收尾頁(HTML U/I)" and RESULTS[-1]["lamp"] == "RED"
            and next(l for l in cj["links"] if l["label"].startswith("貼回包"))["exists"] and 'class="miss"><b>貼回包' not in html_)
        RESULTS.clear()
        RESULTS.append({"lamp": "YELLOW", "step": "⑥ ⑥e MOPS 財報被拒(VIA 網路工具 DENY)", "detail": "VDF 引擎打 MOPS", "hint": ""})
        RESULTS.append({"lamp": "YELLOW", "step": "⑥ 四點原文核對", "detail": "REVIEW_OCR", "hint": ""})
        sys.stdout = io.StringIO()
        try:
            page2 = step_closeout(root, {"at": "x"}, None)
            zp2 = step_pasteback(root, tr, td / "home" / "Downloads" / "VRN2_PasteBack_plan.zip")
        finally:
            sys.stdout = sys_stdout
        with zipfile.ZipFile(zp2) as z:
            names2 = set(z.namelist())
        chk("㉗ 只剩 VCGC + 人工 → BLOCKED(VRN-2 側可結案 · 不是成功)· 貼回包用先定好的路徑 · 帶收尾頁 html / json · --only 認 closeout",
            page2["state"] == "BLOCKED" and page2["vrn2_closed"] and zp2.name == "VRN2_PasteBack_plan.zip" and "vrn2/" + CLOSEOUT_HTML in names2 and "vrn2/" + CLOSEOUT_JSON in names2
            and "closeout" in STEPS and parse_args(["--only", "report,closeout"]).only == "report,closeout" and parse_args(["--skip-closeout"]).skip_closeout)
        # ㉘ ~ ㉜ v0105:檔被鎖 / 例外不當掉
        g = globals()
        real_sha, real_install, real_fetch, real_pkgsha, real_tries = g["sha256_file"], g["install_package"], g["git_fetch_release"], g["PACKAGE_SHA256"], (g["SHA_TRIES"], g["SHA_WAIT"])
        lockpkg = td / "lockdl" / PACKAGE
        lockpkg.mkdir(parents=True)
        (lockpkg / (PACKAGE + ".zip")).write_bytes(zp.read_bytes())
        calls = {"n": 0}

        def flaky(path):
            if Path(path).name == PACKAGE + ".zip" and Path(path).parent == lockpkg:
                calls["n"] += 1
                if calls["n"] <= 2:
                    raise PermissionError(13, "Permission denied", str(path))
            return real_sha(path)
        sys.stdout = io.StringIO()
        try:
            g["sha256_file"], g["SHA_TRIES"], g["SHA_WAIT"] = flaky, 5, 0.01
            got_r = read_sha(lockpkg / (PACKAGE + ".zip"))
            calls["n"] = -100
            got_x = read_sha(lockpkg / (PACKAGE + ".zip"))
        finally:
            sys.stdout = sys_stdout
            g["sha256_file"], (g["SHA_TRIES"], g["SHA_WAIT"]) = real_sha, real_tries
        chk("㉘ 讀雜湊:被鎖兩次(PermissionError)→ 重試後讀到 · 一直被鎖 → (None, PermissionError …) 不丟例外", got_r[0] == want and got_x[0] is None and "PermissionError" in got_x[1])

        def locked(path):
            if Path(path).parent == lockpkg:
                raise PermissionError(13, "Permission denied", str(path))
            return real_sha(path)

        def install_locked(z_, want_, pkg_, rj_=None):
            if Path(pkg_) == lockpkg:
                raise PermissionError(13, "Permission denied", str(pkg_))
            return real_install(z_, want_, pkg_, rj_)
        RESULTS.clear()
        sys.stdout = io.StringIO()
        try:
            g["sha256_file"], g["SHA_TRIES"], g["SHA_WAIT"], g["PACKAGE_SHA256"] = locked, 2, 0.01, want
            g["install_package"], g["git_fetch_release"] = install_locked, (lambda root_, branch_, work_: (zp, None, "GitHub " + BRANCH))
            got_pkg = step_package(root, type("P", (), {"package": str(lockpkg), "offline": False, "branch": BRANCH})())
        finally:
            sys.stdout = sys_stdout
            g["sha256_file"], (g["SHA_TRIES"], g["SHA_WAIT"]), g["PACKAGE_SHA256"] = real_sha, real_tries, real_pkgsha
            g["install_package"], g["git_fetch_release"] = real_install, real_fetch
        rows = {r["step"]: r for r in RESULTS}
        chk("㉙ ① 本機 zip 被鎖:記證據(GRAY · 不擋)→ 改從 GitHub 取 → 原套件夾用不了 → 裝到新夾 <套件>_<時間>(原夾不動 · 逐檔相符)",
            got_pkg is not None and got_pkg != lockpkg and got_pkg.name.startswith(PACKAGE + "_") and (got_pkg / LAUNCHER).read_bytes() == files[LAUNCHER]
            and rows.get("① 套件 zip 讀不到(改從 GitHub 取)", {}).get("lamp") == "GRAY" and "PermissionError" in rows["① 套件 zip 讀不到(改從 GitHub 取)"]["detail"]
            and rows.get("① 套件", {}).get("lamp") == "GREEN" and "用新夾" in rows["① 套件"]["detail"] and (lockpkg / (PACKAGE + ".zip")).is_file())
        RESULTS.clear()
        sys.stdout = io.StringIO()
        try:
            out_g = guarded("⑥ 除錯報告", lambda: (_ for _ in ()).throw(PermissionError(13, "Permission denied", "x.zip")), default={"d": 1})
        finally:
            sys.stdout = sys_stdout
        src = Path(__file__).read_text(encoding="utf-8")
        chk("㉚ 一步出例外 → 那一步記紅(例外類別 + 訊息)· 回預設值 · main 每一步都包起來(① ② ③ ④ ⑤ ⑥ ⑦)",
            out_g == {"d": 1} and RESULTS[-1]["lamp"] == "RED" and "例外 PermissionError" in RESULTS[-1]["detail"] and "防毒" in RESULTS[-1]["hint"]
            and all(('guarded("%s"' % k) in src for k in ("① 套件", "② VRN-2 Python", "② 診斷", "③ 自測", "④ 跑啟動器", "⑤ 自動修", "⑥ 除錯報告", "⑦ 貼回包")))
        ctx1 = dict(ctx0, combined_owner=None, combined_now=True)
        stale = owner_of({"lamp": "YELLOW", "step": "⑥ 步驟 ⑥f 共識合併(FactSet / YFinance → Combined 冊)", "detail": "共識 GREEN:… · Combined YELLOW:Combined 14 列 · 調整後目標價 0"}, ctx1)
        real_gap = owner_of({"lamp": "YELLOW", "step": "⑥ 步驟 ⑥f 共識合併(FactSet / YFinance → Combined 冊)", "detail": "共識 GREEN:… · Combined YELLOW:…"}, dict(ctx0, combined_owner="資料源", combined_now=True))
        chk("㉛ 收尾頁:⑥f 當時的 Combined 黃在 ⑤ 重組後過時 → 提醒(不再算資料源)· 現在還有缺 → 照缺的負責方", stale[0] == "提醒" and real_gap[0] == "資料源")
        real_write = zipfile.ZipFile.write

        def write_locked(self, filename, arcname=None, *a, **k):
            if str(arcname or "").endswith("VRN2_Workbench_latest.html"):
                raise PermissionError(13, "Permission denied", str(filename))
            return real_write(self, filename, arcname, *a, **k)
        sys.stdout = io.StringIO()
        try:
            zipfile.ZipFile.write = write_locked
            zp3 = step_pasteback(root, tr, td / "home" / "Downloads" / "VRN2_PasteBack_locked.zip")
        finally:
            zipfile.ZipFile.write = real_write
            sys.stdout = sys_stdout
        with zipfile.ZipFile(zp3) as z:
            names3 = set(z.namelist())
            skipped3 = z.read("skipped_files.txt").decode("utf-8") if "skipped_files.txt" in names3 else ""
        chk("㉜ 貼回包:被鎖的檔略過並記在 skipped_files.txt · 其他照包", "vrn2/" + RECEIPT in names3 and "vrn2/VRN2_Workbench_latest.html" not in names3 and "VRN2_Workbench_latest.html(PermissionError)" in skipped3)
        # ㉝ ~ ㊲ v0106
        stage = Path(tempfile.mkdtemp(prefix="vrn2_place_check_"))
        (stage / "sub").mkdir()
        (stage / "a.txt").write_text("a", encoding="utf-8")
        (stage / "sub" / "b.txt").write_text("b", encoding="utf-8")
        dest = td / "placed" / PACKAGE
        dest.parent.mkdir()
        _place(stage, dest)
        src_code = Path(__file__).read_text(encoding="utf-8")
        mode_ok = os.name == "nt" or (dest.stat().st_mode & 0o777) != 0o700
        chk("㉝ 套件安裝不搬暫存夾(Python 3.13 暫存夾只給擁有者權限):目的地正常建夾 · 逐檔複製 · 暫存刪掉 · 權限不是 0o700",
            (dest / "a.txt").read_text(encoding="utf-8") == "a" and (dest / "sub" / "b.txt").read_text(encoding="utf-8") == "b" and not stage.exists() and mode_ok
            and ("shutil.move(str(" + "stage), str(pkg))") not in src_code and ("_place(" + "stage, pkg)") in src_code)
        cpu = owner_of({"lamp": "YELLOW", "step": "② CPU", "detail": "忙碌 93%"}, ctx0)
        chk("㉞ 收尾頁:② CPU 忙碌 → 提醒(不是 VRN-2 要修)", cpu[0] == "提醒")
        g1, o1 = combined_gaps([{"FILENAME": "x.pdf", "TICKER": "", "TARGET_PRICE": "100", "TARGET_PRICE(ADJ)": "", "STATUS": "TARGET_PRICE(ADJ): 缺:基本資料冊代號不是 4 碼"}], set(), True)
        g2, o2 = combined_gaps([{"FILENAME": "y.pdf", "TICKER": "AAPL US", "TARGET_PRICE": "300", "TARGET_PRICE(ADJ)": "", "STATUS": "TARGET_PRICE(ADJ): 缺:基本資料冊代號不是 4 碼"},
                                {"FILENAME": "z.pdf", "TICKER": "2330", "TARGET_PRICE": "1500", "TARGET_PRICE(ADJ)": "", "STATUS": "TARGET_PRICE(ADJ): 缺:MISSING(報告日前沒有日資料 · 需 --start 回補)"}], set(), True)
        chk("㉟ Combined「代號不是 4 碼」:冊裡 TICKER 空白 → 人工(原文有沒有印代號)· 有值但不是台股 4 碼 → 資料源 · 每種原因列檔名(_files)",
            o1 == "人工" and "x.pdf" in g1["_files"]["基本資料冊代號不是台股 4 碼(TICKER 空白)"] and o2 == "資料源" and g2["_files"]["MISSING(報告日前沒有日資料 · 需 --start 回補)"] == ["z.pdf"])
        al_ok = False
        try:
            try:
                import pymupdf as fitz  # noqa: WPS433
            except ImportError:
                import fitz  # noqa: WPS433
            import pypdfium2  # noqa: F401,WPS433
            doc = fitz.open()
            page = doc.new_page()
            for i, line in enumerate(("Daiwa Capital Markets", "Year to 31 Dec 2024A 2025E 2026E 2027E", "EPS (TWD) 85.1 102.3 120.4 141.0", "PBR (x) n.a. 29.2 25.1 20.3", "Tel +886 2 2345 6789")):
                page.insert_text((60, 80 + 18 * i), line, fontsize=10)
            pdf = td / "fin_ev.pdf"
            doc.save(str(pdf))
            res = {}
            for per, val in (("26E", "n.a."), ("24A", "n.a."), ("25E", "29.2")):
                done = subprocess.run([sys.executable, "-X", "utf8", "-c", FIN_EVIDENCE_PY, str(pdf), "1", "PBR (x)", per, val], capture_output=True, text=True, encoding="utf-8", timeout=120)
                got = json.loads(done.stdout.strip().splitlines()[-1])
                res[per] = next((x for x in got if x.get("kind") == "aligned"), {})
            al_ok = (res["26E"].get("at") == "25.1" and res["26E"].get("match") is False and res["24A"].get("at") == "n.a." and res["24A"].get("match") is True
                     and res["25E"].get("match") is True and res["26E"].get("periods") == ["2024A", "2025E", "2026E", "2027E"])
            chk("㊱ ⑪ 年度數據 FAIL 證據:原文表頭(2024A 2025E 2026E 2027E)+ 科目列(PBR (x) n.a. 29.2 25.1 20.3)依欄位對齊 → 26E 是 25.1 ≠ 冊值 n.a.(擷取對錯欄)· 24A 是 n.a. = 冊值(驗證器讀法)", al_ok)
        except Exception as error:  # noqa: BLE001
            print("[SKIP] ㊱ 沒有 PyMuPDF / pypdfium2(%s)· 不產生 PDF" % type(error).__name__)
        hint = acl_hint("C:\\Users\\x\\Downloads\\VRN2_Closeout_v0178\\VRN2_Closeout_v0178.zip: Access is denied.", Path("C:/Users/x/Downloads/VRN2_Closeout_v0178/VRN2_Closeout_v0178.zip"))
        chk("㊲ 證據:icacls「Access is denied」→ 說明權限不給目前使用者 + 以系統管理員身分 icacls /reset 的指令 · 讀得到權限時不多話", "系統管理員" in hint and "/reset /T /C" in hint and acl_hint("ok (F)", Path("x")) == "")
        # ㊳ ㊴ v0107
        dl = Path(os.environ["VRN2_DOWNLOADS"])
        base = dl / PACKAGE
        base.mkdir(parents=True, exist_ok=True)
        (base / LAUNCHER).unlink(missing_ok=True)                            # 原夾讀不到啟動器(桌機:權限)
        older, newer = dl / (PACKAGE + "_20261030_100000"), dl / (PACKAGE + "_20261030_120000")
        for d_, ts_ in ((older, 1000), (newer, 2000)):
            d_.mkdir(exist_ok=True)
            (d_ / LAUNCHER).write_text("x", encoding="utf-8")
            os.utime(d_, (ts_, ts_))
        (dl / (PACKAGE + ".bak_20261030_130000")).mkdir(exist_ok=True)
        os.environ.pop("VRN2_PACKAGE", None)
        fp = find_package(type("Q", (), {"package": None})())
        alts = _alt_folders(base)
        chk("㊳ 略過取套件:原夾讀不到 → 用最新的 <套件>_<時間>(不碰 .bak_ 備份)· --package 優先", fp == newer and alts == [newer, older] and find_package(type("Q", (), {"package": str(older)})()) == older)
        shutil.rmtree(str(older)); shutil.rmtree(str(newer))
        real_install = g["install_package"]
        good = dl / (PACKAGE + "_20261030_140000")

        def install_alt(z_, want_, pkg_, rj_=None):
            if Path(pkg_) == base:
                raise PermissionError(13, "Permission denied", str(pkg_))
            return {"lamp": "GREEN", "detail": "本機已是 %s" % PACKAGE, "pkg": str(pkg_)}
        good.mkdir(exist_ok=True)
        before = sorted(p.name for p in dl.iterdir())
        RESULTS.clear()
        sys.stdout = io.StringIO()
        try:
            g["install_package"] = install_alt
            got_alt = _install_with_fallback(zp, None, base, "GitHub x")
        finally:
            g["install_package"] = real_install
            sys.stdout = sys_stdout
        chk("㊴ 原套件夾用不了 → 先沿用既有的 <套件>_<時間>(不再每輪多建一個 8 MB 的新夾)", got_alt == good and sorted(p.name for p in dl.iterdir()) == before and "沿用" in RESULTS[-1]["detail"])
        # ㊵ ㊶ v0108 ⑪b
        vroot = td / "vroot"
        (vroot / "functional modules" / "VRN2").mkdir(parents=True)
        (vroot / "supportive modules").mkdir(parents=True)
        vv2 = vroot / "VIA_Reports" / "vrn2"
        (vv2 / "output").mkdir(parents=True)
        (vv2 / "scope_in").mkdir(parents=True)
        (vv2 / "output" / "VRN2_FinancialData_latest.json").write_text("[]", encoding="utf-8")
        (vv2 / RECEIPT).write_text(json.dumps({"version": "x", "rc": 2, "steps": [{"step": "⑪ 獨立驗证", "lamp": "YELLOW", "detail": "有待核對 · FAIL 1"}, {"step": "⑪ 獨立驗證(背景 · 只讀)", "lamp": "YELLOW", "detail": "有待核對 · FAIL 1"}]}, ensure_ascii=False), encoding="utf-8")
        fake = ('import json, sys\nfrom pathlib import Path\nB = load("x", "VRN2_Dep_v0100.py") if False else None\n'
                'od, sc, rp = sys.argv[1:4]\nprint("[驗證] 基本資料 1 份 · 欄位檢查 {\'PASS\': 3}")\nprint("[驗證] 年度數據 2 筆 · {\'ALIGNED\': 1, \'NILVAL\': 1}")\n'
                'Path(rp).write_text(json.dumps({"version": "VRN2_IndependentVerifier_v0999", "fin_counts": {"ALIGNED": 1, "NILVAL": 1}}), encoding="utf-8")\nsys.exit(0)\n')
        fake = fake.replace('load("x", "VRN2_Dep_v0100.py") if False else None', 'None  # load("x", "VRN2_Dep_v0100.py")')
        members = {"VRN2_IndependentVerifier_v0998.py": "print('old')\n", "VRN2_IndependentVerifier_v0999.py": fake, "VRN2_Dep_v0100.py": "X = 1\n"}
        vpkg = td / "vpkg"
        vpkg.mkdir()
        with zipfile.ZipFile(vpkg / RUNTIME_ZIP, "w") as z:
            for n_, t_ in members.items():
                z.writestr(n_, t_)
        (vpkg / RUNTIME_MANIFEST).write_text(json.dumps({"files": [{"path": n_, "sha256": hashlib.sha256(t_.encode("utf-8")).hexdigest()} for n_, t_ in members.items()]}), encoding="utf-8")
        RESULTS.clear()
        sys.stdout = io.StringIO()
        try:
            out_v = step_verify(vroot, vpkg, sys.executable)
        finally:
            sys.stdout = sys_stdout
        rec_v = jread(vv2 / RECEIPT, {})
        fmv = vroot / "functional modules" / "VRN2"
        chk("㊵ ⑪b 只重跑獨立驗證:套件 runtime 最新的驗證器(v0999)+ 它 load 的檔補放進 functional modules\\VRN2(核對清單雜湊)→ 照 ⑪ 的方式跑 → 綠 · 收據 ⑪ 換成這次結果(先備份)",
            out_v.get("rc") == 0 and (fmv / "VRN2_IndependentVerifier_v0999.py").is_file() and (fmv / "VRN2_Dep_v0100.py").is_file() and not (fmv / "VRN2_IndependentVerifier_v0998.py").exists()
            and RESULTS[-1]["lamp"] == "GREEN" and "NILVAL" in RESULTS[-1]["detail"] and rec_v["steps"][1]["detail"].startswith("RoundAll 修正後") and (vv2 / (Path(RECEIPT).stem + ".before_roundall.json")).is_file())
        (fmv / "VRN2_IndependentVerifier_v0999.py").write_text("tampered\n", encoding="utf-8")
        RESULTS.clear()
        sys.stdout = io.StringIO()
        try:
            out_x = step_verify(vroot, vpkg, sys.executable)
        finally:
            sys.stdout = sys_stdout
        a1 = parse_args(["--only", "package,verify,report"])
        chk("㊶ ⑪b:同名不同內容不覆寫(紅 · 原檔留著)· --only 有 verify / --verify 才跑(整輪預設不跑,啟動器 ⑪ 已經驗過)",
            out_x == {} and RESULTS[-1]["lamp"] == "RED" and "不覆寫" in RESULTS[-1]["detail"] and (fmv / "VRN2_IndependentVerifier_v0999.py").read_text(encoding="utf-8") == "tampered\n"
            and "verify" in STEPS and a1.only == "package,verify,report" and parse_args(["--verify"]).verify and not parse_args([]).verify)
        # ㊷ v0108 沿用前版收據
        wroot = td / "wroot"
        (wroot / "functional modules" / "VRN2").mkdir(parents=True)
        wv2 = wroot / "VIA_Reports" / "vrn2"
        (wv2 / "output").mkdir(parents=True)
        (wv2 / "scope_in").mkdir(parents=True)
        (wv2 / "output" / "VRN2_FinancialData_latest.json").write_text("[]", encoding="utf-8")
        old_name = "VRN2_Closeout_v01" + "51.json"
        (wv2 / "VRN2_Closeout_v0150.json").write_text(json.dumps({"version": "ActivateVRN-2 v0150", "rc": 2, "steps": []}), encoding="utf-8")
        (wv2 / old_name).write_text(json.dumps({"version": "ActivateVRN-2 v01" + "51", "rc": 2, "elapsed_s": 3900, "passes": [{}], "steps": [{"step": "⑪ 獨立驗證", "lamp": "YELLOW", "detail": "有待核對 · FAIL 1"}],
                                                "roundall": {"version": "VRN2_RoundAll v0107", "fixed": {"⑬": {"lamp": "YELLOW", "detail": "pyarrow"}}}}, ensure_ascii=False), encoding="utf-8")
        (wv2 / (Path(old_name).stem + ".before_roundall.json")).write_text("{}", encoding="utf-8")
        pick1 = receipt_path(wv2)
        RESULTS.clear()
        sys.stdout = io.StringIO()
        try:
            out_w = step_verify(wroot, vpkg, sys.executable)
            diagnose(wroot, sys.executable)
        finally:
            sys.stdout = sys_stdout
        rec_w = jread(wv2 / old_name, {})
        rline = [r for r in RESULTS if r["step"] == "⑥ 收尾收據"]
        zw = td / "w_paste.zip"
        sys.stdout = io.StringIO()
        try:
            step_pasteback(wroot, td / "no_transcript.txt", zw)
        finally:
            sys.stdout = sys_stdout
        names_w = zipfile.ZipFile(zw).namelist() if zw.is_file() else []
        (wv2 / RECEIPT).write_text(json.dumps({"version": "now", "rc": 0, "steps": []}), encoding="utf-8")
        chk("㊷ 這版收據還沒有(桌機只跑過啟動器 v0151)→ 沿用最新的前版收據(不挑 .before_roundall · 不挑更舊的)· ⑪b 改它的 ⑪(之前 ⑤ 修過的紀錄留著)· 除錯報告「收尾收據」不算紅 · 貼回包有它;有這版收據就用這版",
            pick1.name == old_name and out_w.get("rc") == 0 and rec_w["steps"][0]["detail"].startswith("RoundAll 修正後") and sorted(rec_w["roundall"]["fixed"]) == ["⑪", "⑬"]
            and (not rline or (rline[-1]["lamp"] != "RED" and "沿用前版收據 " + old_name in rline[-1]["detail"]))
            and "vrn2/" + old_name in names_w and "vrn2/" + Path(old_name).stem + ".before_roundall.json" in names_w and receipt_path(wv2).name == RECEIPT and bool(rline))
        # ㊸ ㊹ v0109 收尾頁
        cx9 = {"receipt": True, "mops_deny": True, "fetch_env_ok": True, "no_cov": {"6933", "4171"}, "gate_other": set(), "combined_gaps": {"TARGET_PRICE(ADJ)": {"原文沒有目標價": 9}}, "combined_owner": "資料源", "combined_now": True}
        dk_on = {"lamp": "YELLOW", "step": "⑪b 重跑獨立驗證", "detail": "VRN2_IndependentVerifier_v0114 · 有待核對 · 年度數據 11513 筆 · {'ALIGNED': 10424, 'DUPKEY': 45, 'NILVAL': 1}"}
        dk_off = dict(dk_on, detail=dk_on["detail"].replace("'DUPKEY': 45, ", ""))
        dk_fin = {"lamp": "YELLOW", "step": "⑥ ⑪ 年度數據 FAIL 證據(對不齊)", "detail": "{'DUPKEY': 3} · 對不齊"}
        chk("㊸ 收尾頁:⑪ 驗證器數到 DUPKEY > 0(同一列同科目同期間兩個值 · 驗證器寫「錯值 / 分不出」)→ VRN-2 · 沒有 DUPKEY → 人工 · 年度 FAIL 證據照舊規則",
            owner_of(dk_on, cx9)[0] == "VRN-2" and "v0257" in owner_of(dk_on, cx9)[1] and owner_of(dk_off, cx9)[0] == "人工" and owner_of(dk_fin, cx9)[0] == "人工")
        d1834 = [("YELLOW", "⑪b 重跑獨立驗證", dk_off["detail"]), ("YELLOW", "⑥ 步驟 ⑪ 獨立驗證(背景 · 只讀)", "RoundAll 修正後 · VRN2_IndependentVerifier_v0114 · 有待核對"),
                 ("YELLOW", "⑥ 步驟 ⑥e 市場擷取(TWSE / TPEX / Yahoo · 借共用 Market", "擷取 RED:失敗 4"), ("YELLOW", "⑥ 四點原文核對", "REVIEW_OCR · {\"PASS\": 204, \"OCR_PENDING\": 4}"),
                 ("YELLOW", "⑥ 輸出缺項", "{\"book\": \"四點原文核對\", \"reason\": \"REVIEW_OCR\"}"), ("YELLOW", "⑥ 完成判定 · 輸出冊(基本資料 / 年度數據 / 一標題四重點)", "個股 52 份 · 缺項 3 份"),
                 ("YELLOW", "⑥ Combined 冊", "52 列 · 欄序正確 · 空格"), ("YELLOW", "⑥ ⑥e 擷取錯誤(last_error.txt)", "[ERROR] PermissionError: Existing VIA network bridge denied this request"),
                 ("YELLOW", "⑥ ⑥e MOPS 財報被拒(VIA 網路工具 DENY)", "VDF 引擎打 MOPS"), ("YELLOW", "⑥ 市場資料", "{\"OK\": 51, \"MISSING\": 1}"),
                 ("YELLOW", "② 擷取 Python · VDF 版本界線(⑥e)", "沒有合 pandas>=2.2 的 Python"), ("YELLOW", "⑥ 收尾收據", "ActivateVRN-2 v0151 · rc 2 · 3367 秒")]
        its = [dict({"lamp": l, "step": st, "detail": d}, owner=owner_of({"lamp": l, "step": st, "detail": d}, cx9)[0], why=owner_of({"lamp": l, "step": st, "detail": d}, cx9)[1]) for l, st, d in d1834]
        merged = merge_same(its, cx9)
        real9 = [i for i in merged if i["owner"] not in ("提醒", "彙總")]
        st9, _t9, po9 = closeout_state(real9)
        its2 = [dict(i) for i in its]
        its2[0] = dict(its2[0], detail=dk_on["detail"], owner="VRN-2", why=owner_of(dk_on, cx9)[1])
        m2 = merge_same(its2, cx9)
        st2, _t2, po2 = closeout_state([i for i in m2 if i["owner"] not in ("提醒", "彙總")])
        lead = next(i for i in m2 if i.get("also") and "⑪" in i["step"])
        chk("㊹ 收尾頁同一件事只列一次:桌機 18:34 那 12 列 → ⑪b + 收據 ⑪ 合一 · 四點 + 輸出缺項(四點)合一 · ⑥e 步驟 / last_error / MOPS 合一 · 擷取 Python 環境不併 → %s %s · 有 DUPKEY → %s %s(負責方取最重 · 另見寫在為什麼)"
            % (st9, po9, st2, po2),
            st9 == "BLOCKED" and po9 == {"人工": 3, "VCGC": 2, "資料源": 2} and len(merged) == len(its) - 4 and st2 == "OPEN" and po2.get("VRN-2") == 1 and po2.get("人工") == 2
            and lead["owner"] == "VRN-2" and "同一件事另見" in lead["why"] and lead["also"] == ["⑥ 步驟 ⑪ 獨立驗證(背景 · 只讀)"])
        # ㊺ ~ ㊾ v0110 ⑥f 共識(桌機 20:09)
        r10 = td / "r110" / "VIA"
        v10 = r10 / "VIA_Reports" / "vrn2"
        (v10 / "consensus").mkdir(parents=True)
        (v10 / "output").mkdir(parents=True)
        (v10 / "output" / "VRN2_BasicInfo_latest.json").write_text("[]", encoding="utf-8")
        qm = v10 / "consensus" / "factset_yfinance_consensus_quality_matrix.csv"
        qm.write_text("\ufeffcode,check_id,actual,expected,status,severity,note\n8358,FETCH_PIPELINE,ASSIGNED_JSON_NOT_FOUND: __NEXT_DATA__,successful fetch,FAIL,FAIL,Ticker fetch failed.\n"
                      "2891,FETCH_PIPELINE,ASSIGNED_JSON_NOT_FOUND: __NEXT_DATA__,successful fetch,FAIL,FAIL,Ticker fetch failed.\n2330,HTTP_PAGE_200,200,200,PASS,FAIL,ok\n", encoding="utf-8")
        why102 = "共識 38 / 40 代號(缺 8358,2891)· gate FAIL_CLOSED · rc 1 · 鉅亨沒有 FactSet 頁(404)不納入閘:4171,6933,7728"
        (v10 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps({"gate": "FAIL_CLOSED", "why": why102, "no_coverage": {"4171": "404", "6933": "404", "7728": "404"}}, ensure_ascii=False), encoding="utf-8")
        comb10 = [{"TICKER": "8358", "FILENAME": "a.pdf", "TARGET_PRICE": "", "FACTSET_TARGET_PRICE_MEDIAN": "", "STATUS": "CONSENSUS: 缺:" + why102 + " | BASIC: B"},
                  {"TICKER": "6933", "FILENAME": "b.pdf", "TARGET_PRICE": "", "FACTSET_TARGET_PRICE_MEDIAN": "", "STATUS": "CONSENSUS: 缺:" + why102 + " | BASIC: B"}]
        g1, o1 = combined_gaps(comb10, {"6933", "4171", "7728"}, True)
        g2, o2 = combined_gaps(comb10, {"6933"}, True, {"8358"})
        chk("㊺ Combined 空格每列看它自己:整批摘要裡「鉅亨沒有 FactSet 頁(404)不納入閘:4171,6933,7728」不再讓 8358 也算 404(桌機 6 列裡 2 列算錯)· 8358 在 source_gap → 鉅亨這次沒給(資料源)",
            g1["FACTSET_TARGET_PRICE_MEDIAN"].get("鉅亨沒有這檔的 FactSet 頁(404)") == 1 and o1 == "VRN-2" and g2["FACTSET_TARGET_PRICE_MEDIAN"] == {"鉅亨沒有這檔的 FactSet 頁(404)": 1, "鉅亨這次沒給資料(暫缺 · 下輪再抓)": 1} and o2 == "資料源")
        q404, qtr, qot = gate_rows(v10)
        cx10 = closeout_context(r10)
        row10 = {"lamp": "YELLOW", "step": "⑥ 步驟 ⑥f 共識合併(FactSet / YFinance → Combined 冊)", "detail": "共識 YELLOW:" + why102 + " · Combined GREEN:Combined 52 列"}
        own102 = owner_of(row10, cx10)
        cx10b = dict(cx10, gate_transient=set(), cj_v0103=True, source_gap={"2891": {"why": "ASSIGNED_JSON_NOT_FOUND: __NEXT_DATA__", "tries": 3}})
        own103 = owner_of(dict(row10, detail="共識 YELLOW:共識 39 / 39 代號 · gate PASS · 鉅亨這次沒給資料(抓了 3 次)暫不納入閘:2891"), cx10b)
        own_other = owner_of(row10, dict(cx10, gate_other={"2330"}))
        chk("㊻ 收尾頁 ⑥f:8358 / 2891 沒有 __NEXT_DATA__ = 一時抓不到(不是「別的不過」)· v0103 以前做的 → VRN-2(說明整批重抓的根因)· v0103 的 source_gap → 資料源 · 別的不過 → VRN-2",
            q404 == set() and qtr == {"8358", "2891"} and qot == set() and cx10["gate_transient"] == {"8358", "2891"} and not cx10["cj_v0103"]
            and own102[0] == "VRN-2" and "checkpoint" in own102[1] and own103[0] == "資料源" and "2891" in own103[1] and "抓了 3 次" in own103[1] and own_other[0] == "VRN-2" and "2330" in own_other[1])
        rcp10 = {"consensus": {"run": {"lamp": "YELLOW", "gate": "FAIL_CLOSED", "why": why102}}}
        p10 = [k for k, _ in plan_fixes(r10, rcp10, "/x/py", A(), "")]
        cj10 = json.loads((v10 / "consensus" / "VRN2_Consensus_latest.json").read_text(encoding="utf-8"))
        (v10 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps(dict(cj10, retries=[]), ensure_ascii=False), encoding="utf-8")
        p10b = [k for k, _ in plan_fixes(r10, rcp10, "/x/py", A(), "")]
        (v10 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps(cj10, ensure_ascii=False), encoding="utf-8")
        qm.write_text(qm.read_text(encoding="utf-8") + "1234,FETCH_PIPELINE,HTTP_GET_FAILED: HTTP Error 404: Not Found,successful fetch,FAIL,FAIL,x\n", encoding="utf-8")
        p10c = [k for k, _ in plan_fixes(r10, rcp10, "/x/py", A(), "")]
        p10d = [k for k, _ in plan_fixes(r10, rcp10, None, A(), "")]
        chk("㊼ ⑤ 自動修:共識閘只因 404 / 一時抓不到、是 v0103 以前做的 → 用 v0103 重跑 ⑥f + 重組 Combined · 已是 v0103(收據有 retries)→ 不重跑 · 有別的不過 / 沒有擷取 Python → 不重跑",
            p10[:2] == ["consensus", "combined"] and "consensus" not in p10b and "consensus" not in p10c and "consensus" not in p10d)
        rows10 = [("YELLOW", "⑥ 步驟 ⑥f 共識合併(FactSet / YFinance → Combined 冊)", row10["detail"]), ("YELLOW", "⑥ ⑥f 共識閘 FAIL 列", "2 列 · 代號 2891,8358 · 8358 FETCH_PIPELINE 實際 ASSIGNED_JSON_NOT_FOUND"),
                  ("GREEN", "⑥ ⑥f Yahoo 代號", "對應表 40 筆"), ("YELLOW", "⑥ ⑥f Yahoo 代號", "Yahoo 404:6933.TW"), ("YELLOW", "⑥ Combined 冊", "52 列 · 欄序正確 · 空格")]
        cx10m = dict(cx10, combined_gaps=g1, combined_owner=o1)
        its10 = [dict({"lamp": l, "step": st_, "detail": d}, owner=(owner_of({"lamp": l, "step": st_, "detail": d}, cx10m) or (None, ""))[0], why=(owner_of({"lamp": l, "step": st_, "detail": d}, cx10m) or (None, ""))[1]) for l, st_, d in rows10]
        its10 = [i for i in its10 if i["owner"]]
        m10 = merge_same(its10, cx10m)
        st10, _t10, po10 = closeout_state([i for i in m10 if i["owner"] not in ("提醒", "彙總")])
        m10b = merge_same(its10, dict(cx10m, combined_gaps={"TARGET_PRICE(ADJ)": {"別的原因": 1}, "FACTSET_TARGET_PRICE_MEDIAN": g1["FACTSET_TARGET_PRICE_MEDIAN"]}))
        chk("㊽ 收尾頁同一件事只列一次:⑥f 步驟列 + 共識閘 FAIL 列 + Combined 冊(VRN-2 的空格全是「共識缺」)= 同一次共識 → 1 項(桌機算成 VRN-2 2 項)· Yahoo 代號另列 · Combined 還有別的 VRN-2 空格 → 不併 → %s %s" % (st10, po10),
            po10 == {"VRN-2": 1, "資料源": 1} and len(m10) == 2 and any(i.get("also") == ["⑥ ⑥f 共識閘 FAIL 列", "⑥ Combined 冊"] for i in m10) and len(m10b) == 3
            and combined_consensus_only(g1) and not combined_consensus_only(g2))
        pk10 = td / "pk110"
        pk10.mkdir()
        body10 = b"VERSION = 'v0103'\n"
        with zipfile.ZipFile(pk10 / RUNTIME_ZIP, "w") as z:
            z.writestr("VRN2_ConsensusJoin_v0103.py", body10)
            z.writestr("VRN2_ConsensusJoin_v0102.py", b"old\n")
            z.writestr("VRN2_Workbench_v0102.py", b"wb\n")
        (pk10 / RUNTIME_MANIFEST).write_text(json.dumps({"files": [{"path": "VRN2_ConsensusJoin_v0103.py", "sha256": hashlib.sha256(body10).hexdigest()},
                                                                   {"path": "VRN2_ConsensusJoin_v0102.py", "sha256": hashlib.sha256(b"old\n").hexdigest()}]}), encoding="utf-8")
        fm10 = r10 / "functional modules" / "VRN2"
        fm10.mkdir(parents=True)
        (fm10 / "VRN2_ConsensusJoin_v0102.py").write_bytes(b"different\n")
        put10, ref10 = place_consensus(pk10, r10)
        put10b, ref10b = place_consensus(pk10, r10)
        chk("㊾ ⑤ 重跑 ⑥f 前補放套件 runtime 的 ConsensusJoin:v0103 補放(雜湊對清單)· 已在的同名不同內容 v0102 不覆寫 · 別的模組不動 · 再跑一次 = 已在(不重放)",
            put10 == ["VRN2_ConsensusJoin_v0103.py"] and ref10 == ["VRN2_ConsensusJoin_v0102.py"] and (fm10 / "VRN2_ConsensusJoin_v0103.py").read_bytes() == body10
            and (fm10 / "VRN2_ConsensusJoin_v0102.py").read_bytes() == b"different\n" and not (fm10 / "VRN2_Workbench_v0102.py").exists() and put10b == [] and ref10b == ["VRN2_ConsensusJoin_v0102.py"])
        cx_no = dict(cx10, engine_no_output={"rc": 1, "last": "RuntimeError: NO_PAYLOAD_FETCHED: [...]"}, gate_other={"2330"})
        own_no = owner_of({"lamp": "YELLOW", "step": "⑥ 步驟 ⑥f 共識合併(FactSet / YFinance → Combined 冊)", "detail": "共識 YELLOW:共識引擎這次沒有產出(rc 1 · NO_PAYLOAD_FETCHED)· 上次的矩陣不算這次的"}, cx_no)
        g_no, o_no = combined_gaps([{"TICKER": "2330", "TARGET_PRICE": "", "FACTSET_TARGET_PRICE_MEDIAN": "", "STATUS": "CONSENSUS: 缺:共識引擎這次沒有產出(rc 1 · NO_PAYLOAD_FETCHED)"}], set(), True)
        chk("㊿ ⑥f 共識引擎這次沒有產出(ConsensusJoin v0103 不沿用上次的矩陣)→ 資料源(網路被擋則交 VCGC)· 上次的品質矩陣不看 · Combined 那幾格同樣算資料源",
            own_no[0] == "資料源" and "NO_PAYLOAD_FETCHED" in own_no[1] and o_no == "資料源" and g_no["FACTSET_TARGET_PRICE_MEDIAN"] == {"共識引擎這次沒有產出(整批沒抓到)": 1})
        # 51 v0111 桌機 02:06:Combined 的 AAPL 列
        why40 = "共識 40 / 40 代號 · FactSet 中位數 40 · YFinance 中位數 39 · 上櫃 .TWO 7 · gate PASS_WITH_WARNINGS · rc 0 · 鉅亨沒有 FactSet 頁(404)不納入閘:4171,6933,7728"
        rows51 = [{"TICKER": "AAPL", "FILENAME": "GFHK - Apple update 20260915.pdf", "TARGET_PRICE": "", "FACTSET_TARGET_PRICE_MEDIAN": "", "YFINANCE_TARGET_PRICE_MEDIAN": "", "2026_DILUTED_EPS_FACTSET": "",
                   "STATUS": "CONSENSUS: 缺:" + why40 + " | BASIC: B"},
                  {"TICKER": "6933", "FILENAME": "6933_AMAX-KY_個股介紹報告.pdf", "TARGET_PRICE": "", "FACTSET_TARGET_PRICE_MEDIAN": "", "STATUS": "CONSENSUS: 缺:鉅亨沒有 FactSet 頁(404) | BASIC: B"},
                  {"TICKER": "2330", "FILENAME": "a.pdf", "TARGET_PRICE": "", "FACTSET_TARGET_PRICE_MEDIAN": "1450.00", "STATUS": "CONSENSUS: FactSet(鉅亨)20 位"}]
        g51, o51 = combined_gaps(rows51, {"4171", "6933", "7728"}, True)
        g51b, o51b = combined_gaps([dict(rows51[0], TICKER="")], set(), True)
        g51c, o51c = combined_gaps([dict(rows51[0], TICKER="1590")], set(), True)
        chk("51 Combined:代號不是台股 4 碼(GFHK Apple · AAPL)那列共識欄空 → 資料源(桌機 02:06 被 v0110 算成 VRN-2)· TICKER 空白 → 人工 · 台股代號的「共識缺」照舊 VRN-2",
            o51 == "資料源" and g51["FACTSET_TARGET_PRICE_MEDIAN"] == {"代號不是台股 4 碼(TICKER 'AAPL')· 共識只查台股": 1, "鉅亨沒有這檔的 FactSet 頁(404)": 1}
            and o51b == "人工" and o51c == "VRN-2" and not combined_consensus_only(g51))
        # 52 ~ 55 v0112 經 VIA 網路工具
        nd_closed = {"note": "VIA_NET_DENY: VIA 網路工具同意閘未開(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT · 操作員決定)", "gate_closed": True}
        row52 = {"lamp": "YELLOW", "step": "⑥ 步驟 ⑥f 共識合併(FactSet / YFinance → Combined 冊)", "detail": "共識 YELLOW:VIA 網路工具 DENY(…)· 同意閘 … 是操作員的決定"}
        o52 = owner_of(row52, dict(cx10, net_deny=nd_closed, gate_transient=set(), gate_other=set()))
        o52b = owner_of(row52, dict(cx10, net_deny={"note": "VIA_NET_DENY: robots", "gate_closed": False}, gate_transient=set(), gate_other=set()))
        g52, ow52 = combined_gaps([{"TICKER": "2330", "TARGET_PRICE": "", "FACTSET_TARGET_PRICE_MEDIAN": "", "STATUS": "CONSENSUS: 缺:VIA 網路工具 DENY(x)· 同意閘 VIA_NET_CONSENT 是操作員的決定"}], set(), True)
        chk("52 收尾頁:共識經 VIA 網路工具被 DENY · 同意閘未開 → 人工(操作員決定 · 不代設)· 合規 DENY → VCGC · Combined 那幾格同樣分",
            o52[0] == "人工" and "VIA_NET_CONSENT" in o52[1] and o52b[0] == "VCGC" and ow52 == "人工" and "VIA 網路工具 DENY(同意閘未開 · 操作員決定)" in g52["FACTSET_TARGET_PRICE_MEDIAN"])
        env53 = {k: os.environ.get(k) for k in ("VIA_NET_CONSENT", "VIA_SCRAPE_CONSENT")}
        for k in env53:
            os.environ.pop(k, None)
        try:
            closed53 = net_gate_open()
            open53 = net_gate_open({"VIA_NET_CONSENT": "YES", "VIA_SCRAPE_CONSENT": "I_ACCEPT_RESPONSIBLE_SCRAPING"})
            half53 = net_gate_open({"VIA_NET_CONSENT": "YES", "VIA_SCRAPE_CONSENT": "OFF"})
            (v10 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps({"gate": "PASS", "engine": "x/VIA_CNYES_FactSet_YFinance_Consensus_Fusion_Engine_v0121.py"}), encoding="utf-8")
            qm.write_text("\ufeffcode,check_id,actual,expected,status,severity,note\n2330,HTTP_PAGE_200,200,200,PASS,FAIL,ok\n", encoding="utf-8")
            if not (v10 / RECEIPT).is_file():
                (v10 / RECEIPT).write_text(json.dumps({"version": "ActivateVRN-2 v0178", "rc": 2, "elapsed_s": 1, "steps": []}), encoding="utf-8")
            p53 = [k for k, _ in plan_fixes(r10, {"consensus": {"run": {"lamp": "GREEN", "gate": "PASS"}}}, "/x/py", A(), "")]
            rep53 = diagnose(r10, None)
            row53 = next((x for x in rep53.get("findings") or [] if x["area"].startswith("⑥f 共識還沒經 VIA 網路工具")), None)
        finally:
            for k, v in env53.items():
                if v is not None:
                    os.environ[k] = v
        chk("53 同意閘判斷同 VCGC 的 ScrapeGate(YES + YES / 合規 token 才算開 · OFF 不算)· 閘關 → 不排重抓 · 除錯報告寫「共識還沒經 VIA 網路工具 · 操作員決定」",
            not closed53 and open53 and not half53 and "consensus_refresh" not in p53 and row53 is not None and owner_of({"lamp": "YELLOW", "step": "⑥ " + row53["area"], "detail": row53["finding"]}, cx10)[0] == "人工")
        p54 = [k for k, _ in plan_fixes(r10, {"consensus": {"run": {"lamp": "GREEN", "gate": "PASS"}}}, "/x/py", A(), "")] if False else None
        os.environ["VIA_NET_CONSENT"], os.environ["VIA_SCRAPE_CONSENT"] = "SELFTEST-NOT-OPEN", "SELFTEST-NOT-OPEN"    # 不是開(值不對)· 只驗不誤開
        try:
            p54 = [k for k, _ in plan_fixes(r10, {"consensus": {"run": {"lamp": "GREEN", "gate": "PASS"}}}, "/x/py", A(), "")]
        finally:
            for k, v in env53.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        orig_gate = globals()["net_gate_open"]
        globals()["net_gate_open"] = lambda env=None: True                     # 函式替身擬開(不設環境變數)
        try:
            p54b = [k for k, _ in plan_fixes(r10, {"consensus": {"run": {"lamp": "GREEN", "gate": "PASS"}}}, "/x/py", A(), "")]
            (v10 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps({"gate": "PASS", "net_tool": "SUP_MDL740_NetUnified_v0119 · 閘 開"}), encoding="utf-8")
            p54c = [k for k, _ in plan_fixes(r10, {"consensus": {"run": {"lamp": "GREEN", "gate": "PASS"}}}, "/x/py", A(), "")]
            (v10 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps({"gate": "", "net_engine": "VIA_CNYES_FactSet_YFinance_Consensus_Fusion_Engine_v0122.py",
                                                                                     "why": "擷取環境缺 requests"}), encoding="utf-8")
            p54d = [k for k, _ in plan_fixes(r10, {"consensus": {"run": {"lamp": "YELLOW", "gate": ""}}}, "/x/py", A(), "")]
            rep54d = diagnose(r10, None)
        finally:
            globals()["net_gate_open"] = orig_gate
        areas54d = [x["area"] for x in rep54d.get("findings") or []]
        chk("54 ⑤ 自動修:共識是直連引擎抓的 + 同意閘開(替身)→ 經網路工具重抓 ⑥f + 重組 Combined · 閘值不對 → 不排 · 已經經網路工具 → 不排 · 經網路工具的引擎沒跑到出網(缺 requests)→ 不排 · 不列綠",
            "consensus_refresh" not in p54 and p54b[:2] == ["consensus_refresh", "combined"] and "consensus_refresh" not in p54c and "consensus_refresh" not in p54d
            and "⑥f 經 VIA 網路工具" not in areas54d and not any(a.startswith("⑥f 共識還沒經 VIA 網路工具") for a in areas54d))
        (v10 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps({"gate": "PASS", "net_tool": "SUP_MDL740_NetUnified_v0119 · 閘 開"}), encoding="utf-8")
        rep55 = diagnose(r10, None)
        row55 = next((x for x in rep55.get("findings") or [] if x["area"] == "⑥f 經 VIA 網路工具"), None)
        chk("55 除錯報告:共識是經 VIA 網路工具抓的 → 綠列(網路工具版號 · 閘 · 加速器)", row55 is not None and row55["lamp"] == "GREEN" and "NetUnified_v0119" in row55["finding"])
        # 56 v0113 ③ 經 VCGC 安裝閘
        (v10 / "VRN2_VCGCInstall_latest.json").write_text(json.dumps({"duckdb": {"day": "2026-10-31", "kind": "必裝", "why": "[FAIL] pip 安裝失敗", "gate": "CGC_MDL056_InstallGate_v0104.py"},
                                                                     "lz4": {"day": "2026-10-31", "kind": "選裝", "why": "同意閘未開"}}), encoding="utf-8")
        rep56 = diagnose(r10, None)
        m56 = next((x for x in rep56.get("findings") or [] if x["area"] == "③ 環境檢查 · VCGC 安裝閘沒裝起來(必裝)"), None)
        o56 = next((x for x in rep56.get("findings") or [] if x["area"] == "③ 環境檢查 · VCGC 安裝閘沒裝起來(選裝)"), None)
        own56 = owner_of({"lamp": "YELLOW", "step": "⑥ " + (m56 or {}).get("area", ""), "detail": (m56 or {}).get("finding", "")}, cx10)
        src56 = Path(__file__).read_text(encoding="utf-8")
        chk("56 ③ 經 VCGC 安裝閘:除錯報告列 VCGC 安裝閘沒裝起來的必裝(黃 · via-install · 收尾頁 VCGC)· 選裝灰 · ② 不再印 pip 指令 · 貼回包帶安裝帳",
            m56 is not None and m56["lamp"] == "YELLOW" and "via-install duckdb" in m56["next"] and o56 is not None and o56["lamp"] == "GRAY" and own56[0] == "VCGC"
            and "-m pip install %s\" % (vpy" not in src56 and "VRN2_VCGCInstall_latest.json" in PASTE_FILES)
        (v10 / "VRN2_VCGCInstall_latest.json").unlink()
        o57 = owner_of({"lamp": "YELLOW", "step": "② 磁碟 · VIA 根", "detail": "可用 1.4 GB"}, cx10)
        chk("57 收尾頁:② 磁碟可用不到 2 GB → 人工(清空間 · 不是 VRN-2 要改碼;沙盒整輪 v0157 實錄被算成 VRN-2 2 項)", o57[0] == "人工")
        o58 = owner_of({"lamp": "YELLOW", "step": "⑥ 步驟 ③b OCR 隔離環境", "detail": "OCR 隔離環境沒就緒(C:/envs/vrn2_ocr)· VRN-2 不建、不 pip → 交 VCGC 建"}, cx10)
        chk("58 收尾頁:③b OCR 隔離環境沒就緒(啟動器 v0158 不建不 pip)→ VCGC(以前落到預設 VRN-2)", o58[0] == "VCGC")
        saved_probe = globals()["probe_modules"]
        fake_ok = str(Path(sys.executable).resolve())
        globals()["probe_modules"] = lambda py, need: {m: True for m in need}
        try:
            p59a = bounds_fetch_python({"bounds_python": fake_ok, "fetch_python": "/no/via_core_312/python"}, None)
            p59b = bounds_fetch_python({}, {"market": {"fetch_python": {"python": fake_ok, "ok": True}}})
            globals()["probe_modules"] = lambda py, need: {m: m != "pyarrow" for m in need}
            p59c = bounds_fetch_python({"fetch_python": "/import/only/python"}, {"market": {"fetch_python": {"python": fake_ok}}})
            p59d = bounds_fetch_python({"bounds_python": "/gone/python", "fetch_python": "/import/only/python"}, None)
        finally:
            globals()["probe_modules"] = saved_probe
        chk("59 ⑥e / ⑥f 同一個擷取 Python:合 VDF 版本界線的優先(桌機 ⑥f 用 via_core_312 · Raw Parquet WARN)· repair 沒跑 ② → 上一輪 ⑥e 收據的(匯入齊)· 不齊 / 不在 → 只看匯入的",
            p59a == (fake_ok, "合 VDF 版本界線(② · 同 ⑥e)") and p59b == (fake_ok, "上一輪 ⑥e 用的(合 VDF 版本界線)") and p59c == ("/import/only/python", "只看匯入(②)")
            and p59d == ("/import/only/python", "只看匯入(②)"))
        buf60, keep60, saved_prog = io.StringIO(), sys.stdout, globals()["PROG"]
        sys.stdout = buf60
        try:
            globals()["PROG"] = Progress(["package", "fix", "report", "closeout", "pasteback"])
            prog_begin("package", "① 取套件")
            prog_begin("run", "④ 不在這輪計畫")
            prog_begin("fix", "⑤ 自動修")
            prog_part(0.5, "⑤ 一半")
            prog_part(0.5, "⑤ 一半")
            prog_begin("report", "⑥")
            prog_begin("closeout", "⑧")
            prog_begin("pasteback", "⑦")
            PROG.end("完成")
            globals()["PROG"] = Progress(["package", "run", "report"])
            prog_begin("package", "①")
            prog_begin("run", "④")
            launcher_progress("  [█████░░░░░░░░░░░░░░░]  25% · ③ 環境檢查")
            launcher_progress("\x1b[33m[██████████░░░░░░░░░░]  50% · ⑤ 元件登記\x1b[0m")
            launcher_progress("[計] 這不是進度條 12/40 30%")
        finally:
            sys.stdout = keep60
            globals()["PROG"] = saved_prog
        p60 = [l for l in buf60.getvalue().splitlines() if l.startswith("[進度]")]
        n60 = [tuple(int(x) for x in re.match(r"\[進度\] (\d+)/(\d+)", l).groups()) for l in p60]
        chk("60 [進度] n/N:依權重 · 這輪計畫外的步驟不算 · 同一行不重印 · 結束 = N/N · ④ 啟動器進度條(含色碼)換算進總進度 · 別的 n/N 不當進度",
            n60 == [(0, 19), (3, 19), (8, 19), (13, 19), (16, 19), (18, 19), (19, 19), (0, 66), (3, 66), (18, 66), (33, 66)] and p60[9].endswith("④ 啟動器 25% · ③ 環境檢查"))
        seen61, buf61, keep61 = [], io.StringIO(), sys.stdout
        sys.stdout = buf61
        try:
            rc61, lines61 = run_stream([sys.executable, "-c", "print('[進度] 3/11 ③ 環境檢查'); print('  [進度] 4/11 x'); print('ok')"], timeout=120, prefix="  ", on_line=seen61.append)
        finally:
            sys.stdout = keep61
        out61 = buf61.getvalue().splitlines()
        chk("61 子行程的 [進度] 行改標 [子步驟] 才轉播(PowerShell 進度模板只認 RoundAll 的總進度)· 原行照收(NEXT / 燈號照判)· on_line 每行都收到",
            rc61 == 0 and lines61 == ["[進度] 3/11 ③ 環境檢查", "  [進度] 4/11 x", "ok"] and seen61 == lines61 and "  [子步驟] 3/11 ③ 環境檢查" in out61
            and "    [子步驟] 4/11 x" in out61 and not any(re.match(r"^\s*\[進度\]", l) for l in out61))
        acc = td / "acc62"
        (acc / "pkg").mkdir(parents=True)
        (acc / "root" / TOOL_LOCK_REL).parent.mkdir(parents=True)
        (acc / "root" / TOOL_LOCK_REL).write_text("{}", encoding="utf-8")
        buf62, keep62 = io.StringIO(), sys.stdout
        sys.stdout = buf62
        try:
            r62a = step_accel(acc / "root", acc / "pkg")
            (acc / "pkg" / ACCEL_BRIDGE).write_text("def activate(root):\n    return {'accelerator': '/x/VeritasCeleritas_v1141.py', 'verification': {'accelerator': {'mode': 'EXACT'}, "
                                                     "'network': {'mode': 'EXACT'}}, 'applied': {'VIA_ACCEL_ACTIVE_THREADS': '6'}}\n", encoding="utf-8")
            r62b = step_accel(acc / "root", acc / "pkg")
            (acc / "pkg" / ACCEL_BRIDGE).write_text("def activate(root):\n    raise ValueError('accelerator tool content mismatch; not only CRLF/BOM')\n", encoding="utf-8")
            r62c = step_accel(acc / "root", acc / "pkg")
            (acc / "pkg" / ACCEL_BRIDGE).write_text("import no_such_module_t62\n", encoding="utf-8")
            r62d = step_accel(acc / "root", acc / "pkg")
            os.environ["VRN2_NO_ACCEL"] = "1"
            r62e = step_accel(acc / "root", acc / "pkg")
            os.environ.pop("VRN2_NO_ACCEL", None)
            r62f = step_accel(acc / "nolock", acc / "pkg")
        finally:
            sys.stdout = keep62
            os.environ.pop("VRN2_NO_ACCEL", None)
        o62 = owner_of(r62c, {})
        chk("62 ①b 本行程點 VIA 加速器:套件的 ExecutionBridge 點亮 → 綠(加速器 · 鎖冊 · 執行緒)· 沒有橋 / 鎖冊 / 缺套件 / VRN2_NO_ACCEL=1 → 灰照跑 · 鎖冊對不上 → 黃 · 收尾頁 VCGC",
            r62a["lamp"] == "GRAY" and r62b["lamp"] == "GREEN" and "VeritasCeleritas_v1141.py" in r62b["detail"] and "accelerator=EXACT" in r62b["detail"] and "執行緒 6" in r62b["detail"]
            and r62c["lamp"] == "YELLOW" and o62 is not None and o62[0] == "VCGC" and r62d["lamp"] == "GRAY" and r62e["lamp"] == "GRAY" and r62f["lamp"] == "GRAY")
        doc63 = {"tool": "VRN2_RoundAll v0116", "at": "2026-10-31T09:00:00", "state": "BLOCKED", "state_label": "等 VCGC", "state_text": "VRN-2 側沒有待修 · 1 項等 VCGC 決定 / 安裝", "vrn2_closed": True,
                 "per_owner": {"VCGC": 1, "人工": 2}, "counts": {"GREEN": 20, "YELLOW": 8, "RED": 0, "GRAY": 12}, "elapsed_s": 321.4, "package": "C:/x/VRN2_Closeout_v0178", "launcher": LAUNCHER,
                 "items": [{"owner": "VCGC", "lamp": "YELLOW", "step": "⑥ ⑥e MOPS", "detail": "DENY", "hint": "", "why": "VCGC 決定"},
                           {"owner": "人工", "lamp": "YELLOW", "step": "⑥ 四點原文核對", "detail": "OCR_PENDING 4", "hint": "", "why": ""},
                           {"owner": "人工", "lamp": "YELLOW", "step": "⑥ 輸出缺項", "detail": "<b>x</b>", "hint": "", "why": ""}],
                 "links": [{"label": "Workbench(四本冊)", "path": str(td / "wb.html"), "exists": True}, {"label": "貼回包(上傳給 AI)", "path": str(td / "pb.zip"), "exists": True},
                           {"label": "⑥e 擷取錯誤", "path": "", "exists": False}],
                 "steps": [{"step": "⓪ VIA 根", "lamp": "GREEN", "detail": "C:/x"}, {"step": "①b VIA 加速器", "lamp": "GREEN", "detail": "VeritasCeleritas_v1141.py"},
                           {"step": "⑥ ⑥e MOPS", "lamp": "YELLOW", "detail": "<i>DENY</i>"}],
                 "facts": [("① 套件", "ok")], "next": ["python a.py"], "rule": "BLOCKED 不是成功"}
        h63 = render_closeout(doc63)
        ring63 = re.search(r'class="donut" style="background:conic-gradient\(([^"]+)\)"', h63)
        chk("63 收尾頁新版面:頂列狀態 + 主題切換(淺 / 深 / 跟系統)· 結案卡 · 燈號環圈(依綠黃紅灰比例)· 負責方堆疊條 · 流程每一步的燈 · 待辦空結果提示 · 檔案卡 · 複製提示框 · 可列印 · 單檔不連外 · 一個 script · 內容跳脫",
            h63.count("<script>") == 1 and "http://" not in h63 and "https://" not in h63 and 'id="theme"' in h63 and "prefers-color-scheme:dark" in h63 and ":root[data-theme=dark]" in h63
            and 'class="pill s-BLOCKED"' in h63 and 'class="state s-BLOCKED"' in h63 and ring63 is not None and "var(--green) 0.00% 50.00%" in ring63.group(1)
            and "var(--yellow) 50.00% 70.00%" in ring63.group(1) and "var(--gray) 70.00% 100.00%" in ring63.group(1) and "var(--red)" not in ring63.group(1)
            and "<b>40</b><small>列結果</small>" in h63 and 'class="c-VCGC" style="width:33.33%"' in h63 and 'class="c-人工" style="width:66.67%"' in h63 and h63.count('<li class="f-') == 3
            and "&lt;i&gt;DENY&lt;/i&gt;" in h63 and "<i>DENY</i>" not in h63 and "&lt;b&gt;x&lt;/b&gt;" in h63 and 'id="empty" hidden' in h63 and 'id="toast"' in h63 and "@media print" in h63
            and '<a class="primary" href="' in h63 and ">貼回包(上傳給 AI)</a>" in h63 and '<span class="miss"><b>⑥e 擷取錯誤' in h63 and "localStorage" in h63 and "aria-pressed" in h63)
        v65 = td / "v65"
        (v65 / "market" / "vdf").mkdir(parents=True)
        lock65 = v65 / VDF_LOCK
        saved_alive, saved_info = globals()["pid_alive"], globals()["pid_info"]
        now65 = _dt.datetime.now(_dt.timezone.utc)
        try:
            s65a = vdf_lock_state(v65)
            lock65.write_text(json.dumps({"pid": 4242, "at": now65.isoformat(timespec="seconds")}), encoding="utf-8")
            globals()["pid_alive"] = lambda pid: False
            s65b = vdf_lock_state(v65)
            globals()["pid_alive"] = lambda pid: True
            globals()["pid_info"] = lambda pid: {"image": "C:/Python313/python.exe", "started": now65.timestamp() - 120}
            s65c = vdf_lock_state(v65)
            globals()["pid_info"] = lambda pid: {"image": "C:/Windows/explorer.exe", "started": now65.timestamp() - 120}
            s65d = vdf_lock_state(v65)
            globals()["pid_info"] = lambda pid: {"image": "C:/Python313/python.exe", "started": now65.timestamp() + 3600}
            s65e = vdf_lock_state(v65)
            globals()["pid_info"] = lambda pid: {}
            s65f = vdf_lock_state(v65)
            lock65.write_text("not json", encoding="utf-8")
            s65g = vdf_lock_state(v65)
        finally:
            globals()["pid_alive"], globals()["pid_info"] = saved_alive, saved_info
        chk("65 ⑥e 擷取鎖過期判斷:沒有鎖 · PID 已不在 = 過期 · 還在跑的 python 比鎖早起 = 不動 · 號碼現在是別的程式 / 比鎖晚起 = 過期(重用)· 讀不到程式名 = 不動 · 鎖讀不到 PID = 過期",
            s65a["exists"] is False and s65b["stale"] and "已不在" in s65b["why"] and s65c["stale"] is False and s65d["stale"] and "explorer.exe" in s65d["why"]
            and s65e["stale"] and "晚起" in s65e["why"] and s65f["stale"] is False and s65g["stale"] and "PID" in s65g["why"])
        lock65.write_text(json.dumps({"pid": 4242, "at": "2026-10-31T01:02:03+00:00"}), encoding="utf-8")
        moved66 = clear_vdf_lock({"path": str(lock65)})
        kept66 = v65 / "market" / "vdf" / moved66
        chk("66 過期擷取鎖移到 RUNNING.lock.stale_<時間>(不刪 · 內容照留)· 原位置空出來 · 貼回包帶 market/vdf/RUNNING.lock",
            not lock65.exists() and moved66.startswith("RUNNING.lock.stale_") and kept66.is_file() and '"pid": 4242' in kept66.read_text(encoding="utf-8")
            and "market/vdf/RUNNING.lock" in PASTE_FILES)
        v67 = td / "v67"
        (v67 / "VIA_Reports" / "vrn2" / "market" / "vdf").mkdir(parents=True)
        l67 = v67 / "VIA_Reports" / "vrn2" / VDF_LOCK
        l67.write_text(json.dumps({"pid": 4242, "at": now65.isoformat(timespec="seconds")}), encoding="utf-8")
        (v67 / "VIA_Reports" / "vrn2" / "market" / "vdf" / "last_error.txt").write_text("CMD: py e.py --tickers 1303,1319\n\n[ERROR] RuntimeError: Another writer may be active. Inspect x", encoding="utf-8")
        rc67 = {"market": {"lamp": "YELLOW", "detail": "擷取 RED:VDF AllInOne_v039 · 失敗 5", "runner": "VRN2_MarketFetchRun_v0100.py"}}
        try:
            globals()["pid_alive"] = lambda pid: False
            p67a = plan_fixes(v67, rc67, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")
            globals()["pid_alive"] = lambda pid: True
            globals()["pid_info"] = lambda pid: {"image": "/py/python", "started": now65.timestamp() - 60}
            p67b = plan_fixes(v67, rc67, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")
            l67.unlink()
            p67c = plan_fixes(v67, rc67, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")
            os.environ["VIA_VRN2_NO_MARKET"] = "1"
            p67d = plan_fixes(v67, rc67, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")
        finally:
            os.environ.pop("VIA_VRN2_NO_MARKET", None)
            globals()["pid_alive"], globals()["pid_info"] = saved_alive, saved_info
        k67a, k67b, k67c, k67d = [[k for k, _ in p] for p in (p67a, p67b, p67c, p67d)]
        chk("67 ⑤ 自動修:上一輪 ⑥e 被擷取鎖擋住 + 鎖過期 → 先移鎖再重抓 ⑥e(順序)· 鎖還在跑 → 都不做 · 鎖已不在 → 只重抓 · VIA_VRN2_NO_MARKET=1 → 不重抓",
            k67a[:2] == ["vdf_lock", "market"] and "vdf_lock" not in k67b and "market" not in k67b and "vdf_lock" not in k67c and "market" in k67c and "market" not in k67d)
        dig68 = last_error_digest("CMD: C:/Python313/python.exe -u e.py --tickers " + ",".join(str(1000 + i) for i in range(43)) + " --output C:/x --datasets financial\n\n"
                                  "[ERROR] RuntimeError: Another writer may be active. Inspect C:/x/RUNNING.lock")
        o68a = owner_of({"lamp": "YELLOW", "step": "④ ⑥e 擷取鎖", "detail": "PID 9 還在跑(python.exe)"}, {"vdf_lock": {"exists": True, "stale": False, "why": "PID 9 還在跑"}})
        o68b = owner_of({"lamp": "YELLOW", "step": "⑥ 步驟 ⑥e 市場擷取", "detail": "失敗 5 · RuntimeError: Another writer may be active"}, {"vdf_lock": {"exists": False}})
        o68c = owner_of({"lamp": "YELLOW", "step": "⑥ ⑥e 擷取鎖擋住(RUNNING.lock)", "detail": "鎖現在已不在"}, {"vdf_lock": {"exists": False}})
        chk("68 「⑥e 擷取錯誤」錯誤訊息在前 · CMD 在後(43 檔代號縮成「43 檔」)· 收尾頁:擷取鎖還在跑 = 人工 · 鎖過期 / 已不在 = VRN-2(跑 repair 自己修)· 同一件事三列合一列",
            dig68.startswith("[ERROR] RuntimeError: Another writer may be active") and "--tickers (43 檔)" in dig68 and "1042" not in dig68
            and o68a[0] == "人工" and o68b[0] == "VRN-2" and "repair" in o68b[1] and o68c[0] == "VRN-2"
            and len(merge_same([{"lamp": "YELLOW", "step": st68, "detail": "x", "owner": "VRN-2", "why": "w"} for st68 in ("⑥ 步驟 ⑥e 市場擷取", "⑥ ⑥e 擷取錯誤(last_error.txt)", "⑥ ⑥e 擷取鎖擋住(RUNNING.lock)")],
                               {"vdf_busy": True})) == 1)
        e69 = v65 / "market" / "vdf" / "last_error.txt"
        e69.write_text("CMD: x\n\n[ERROR] RuntimeError: Another writer may be active", encoding="utf-8")
        r69a = retire_last_error(v65)
        r69b = retire_last_error(v65)
        kept69 = v65 / "market" / "vdf" / r69a
        src69 = Path(__file__).read_text(encoding="utf-8")
        chk("69 上一輪的 last_error.txt 在 ④ 跑啟動器前 / ⑤ 重抓 ⑥e 前移到 last_error.before_<時間>.txt(不刪)· MarketFetch 只在失敗時寫 → 這輪抓成功就不會留著舊錯誤 · 沒有檔 = 不動",
            r69a.startswith("last_error.before_") and kept69.is_file() and VDF_BUSY in kept69.read_text(encoding="utf-8") and not e69.exists() and r69b == ""
            and src69.count("old_err = " + "retire_last_error(") == 2)
        v70 = td / "v70"
        (v70 / "VIA_Reports" / "vrn2" / "market" / "vdf").mkdir(parents=True)
        rc70 = {"market": {"lamp": "YELLOW", "detail": "擷取 RED:VDF AllInOne_v039 · 失敗 5", "runner": "VRN2_MarketFetchRun_v0100.py"},
                "steps": [{"step": "⑥e 市場擷取(TWSE / TPEX / Yahoo · 借共用 MarketFetch)", "lamp": "YELLOW", "detail": "RoundAll 修正後 · 擷取 RED:逾時 2400 秒 · 已停止 · 填值 YELLOW"}]}
        rc70g = {"market": rc70["market"], "steps": [dict(rc70["steps"][0], lamp="GREEN")]}
        saved70 = os.environ.get("VRN2_MARKET_FETCH_SEC")
        try:
            p70a = [k for k, _ in plan_fixes(v70, rc70, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")]
            d70a = next(d for k, d in plan_fixes(v70, rc70, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py") if k == "market")
            p70b = [k for k, _ in plan_fixes(v70, rc70g, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")]
            os.environ["VIA_VRN2_NO_MARKET"] = "1"
            p70c = [k for k, _ in plan_fixes(v70, rc70, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")]
            os.environ.pop("VIA_VRN2_NO_MARKET", None)
            os.environ.pop("VRN2_MARKET_FETCH_SEC", None)
            s70a = market_fetch_sec()
            os.environ["VRN2_MARKET_FETCH_SEC"] = "7200"
            s70b = market_fetch_sec()
            os.environ["VRN2_MARKET_FETCH_SEC"] = "abc"
            s70c = market_fetch_sec()
        finally:
            os.environ.pop("VIA_VRN2_NO_MARKET", None)
            if saved70 is None:
                os.environ.pop("VRN2_MARKET_FETCH_SEC", None)
            else:
                os.environ["VRN2_MARKET_FETCH_SEC"] = saved70
        chk("70 ⑤ 上一輪 RoundAll 重抓 ⑥e 逾時(收據「RoundAll 修正後 · 擷取 RED:逾時 2400 秒」)→ 接著抓 · ⑥e 綠了 / VIA_VRN2_NO_MARKET=1 → 不抓 · 擷取上限預設 5400 秒(VRN2_MARKET_FETCH_SEC 可調 · 亂填照預設)",
            "market" in p70a and "2400 秒逾時" in d70a and "5400" in d70a and "market" not in p70b and "market" not in p70c and s70a == 5400 and s70b == 7200 and s70c == 5400)
        rows71 = [("⑤ 修 · ⑥e 上一輪被擷取鎖擋住", "擷取 RED:逾時 2400 秒 · 已停止"), ("⑤ 修 · 市場資料比歷史對齊新 / 歷史對齊沒跑", "對上 15 · 沒對上 22"),
                  ("⑥ 步驟 ⑥e 市場擷取(TWSE / TPEX / Yahoo · 借共用 Market", "RoundAll 修正後 · 擷取 RED:逾時 2400 秒 · 已停止"), ("⑥ 步驟 ⑬b 歷史對齊(歷史覆蓋預估 · 加減乘除檢驗 · 刪除區)", "RoundAll 修正後 · 對上 15"),
                  ("⑥ 歷史對齊", "對上 15 · 沒對上 22 · 無歷史 7")]
        ctx71 = {"e_incomplete": True}
        own71 = [owner_of({"lamp": "YELLOW", "step": st71, "detail": d71}, ctx71) for st71, d71 in rows71]
        items71 = [{"lamp": "YELLOW", "step": st71, "detail": d71, "owner": o71[0], "why": o71[1]} for (st71, d71), o71 in zip(rows71, own71)]
        m71a = merge_same([dict(i) for i in items71], ctx71)
        m71b = merge_same([dict(i) for i in items71], {"e_incomplete": False})
        chk("71 收尾頁:⑤ 重抓 ⑥e / ⑥ 步驟 ⑥e / ⑬b 三列 = 桌機 16:11 的 VRN-2 5 項 → ⑥e 沒抓完時合成 1 項(說明重抓上限 · 歷史對齊跟著不完整)· ⑥e 完整時 ⑥e / ⑬b 各 1 項",
            all(o[0] == "VRN-2" for o in own71) and "5400" in own71[0][1] and "歷史對齊跟著不完整" in own71[1][1] and len(m71a) == 1 and len(m71b) == 2
            and len(m71a[0].get("also") or []) == 4)
        src72 = Path(__file__).read_text(encoding="utf-8")
        chk("72 ⑤ 重抓 ⑥e 的擷取(--fetch)用 market_fetch_sec() 當上限 · 填值(--fill)照舊 2400 秒",
            src72.count("timeout=market_fetch_sec() if verb == " + '"--fetch" else 2400') == 1)
        v73 = td / "v73"
        vdf73 = v73 / "VIA_Reports" / "vrn2" / "market" / "vdf"
        (vdf73 / "parquet" / "tw_financial" / "ticker=2330" / "year=2025").mkdir(parents=True)
        (vdf73 / "parquet" / "tw_financial" / "ticker=2330" / "year=2025" / "data.parquet").write_bytes(b"mops")
        (vdf73 / "tw_financial.parquet").write_bytes(b"mops")
        (vdf73 / "parquet" / "tw_equity_daily").mkdir(parents=True)
        (vdf73.parent / "VRN2_Market_latest.json").write_text("{}", encoding="utf-8")
        rc73 = {"market": {"lamp": "GREEN", "detail": "擷取 GREEN", "runner": "VRN2_MarketFetchRun_v0100.py"}, "steps": []}
        p73a = [k for k, _ in plan_fixes(v73, rc73, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")]
        p73b = [k for k, _ in plan_fixes(v73, rc73, None, A(), "")]
        m73a = quarantine_mops_financial(v73 / "VIA_Reports" / "vrn2")
        (vdf73 / "tw_financial.parquet").write_bytes(b"mops2")
        m73b = quarantine_mops_financial(v73 / "VIA_Reports" / "vrn2")
        p73c = [k for k, _ in plan_fixes(v73, rc73, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")]
        chk("73 不用 MOPS:已落盤的 MOPS 財報(tw_financial)→ ⑤ 先移到 _mops_quarantine(不刪 · 同一秒第二次加序號)再重抓價格 + 重新填值 · 沒有擷取 Python 也照移 · 移完就不再排 · 價格資料不動",
            p73a[:2] == ["mops_quarantine", "market"] and "history" in p73a and p73b[:1] == ["mops_quarantine"] and "market" not in p73b
            and m73a.startswith("_mops_quarantine_") and (vdf73 / m73a / "parquet" / "tw_financial" / "ticker=2330" / "year=2025" / "data.parquet").read_bytes() == b"mops"
            and m73b.startswith("_mops_quarantine_") and m73b != m73a and (vdf73 / "parquet" / "tw_equity_daily").is_dir() and "mops_quarantine" not in p73c)
        src74 = Path(__file__).read_text(encoding="utf-8")
        chk("74 ⑤ 重抓 ⑥e 的 --fetch 帶 --no-financial(--fill 不帶)· ④ 跑啟動器前先移 MOPS 財報 · 套件 / 啟動器 v0178(--no-financial 也在啟動器裡)",
            src74.count('+ (["--no-' + 'financial"] if verb == "--fetch" else [])') == 1 and src74.count("moved = quarantine_" + "mops_financial(Path(root)") == 1
            and LAUNCHER == "ActivateVRN-2_v0178.py" and PACKAGE == "VRN2_Closeout_v0178")
        ctx75 = {"tp_sync": {"vdf": {"status": "PARTIAL", "daily_quality": {"REVIEW": 9}, "tickers": {"3706": {"mismatch": 7, "mismatch_dates": "2025-08-15 ~ 2025-11-27"}}},
                             "counts": {"SYNC_YAHOO_RATIO": 3, "MISSING": 2}}, "market_missing": {"非台股代號(範圍外)": 1}}
        row75 = {"lamp": "YELLOW", "step": "⑥ 步驟 ⑥e 市場擷取", "detail": "RoundAll 修正後 · 擷取 YELLOW:VDF AllInOne_v039 增量 · 跑 10 次 · 失敗 0 · 09-18~10-04(2檔) rc0 · 填值 YELLOW:缺 1"}
        o75 = owner_of(row75, ctx75)
        o75b = owner_of(dict(row75, detail=row75["detail"].replace("失敗 0", "失敗 2")), ctx75)
        o75c = owner_of(dict(row75, detail="擷取 RED:逾時 5400 秒 · 失敗 0"), ctx75)
        o75d = owner_of({"lamp": "YELLOW", "step": "⑥ 步驟 ⑥e 市場擷取(TWSE / TPEX / Yahoo · 借共用 Market", "detail": "VRN2_MarketFetch_v0112.py · Python C:/py · 不用 MOPS(--no-financial)"
                         " · MOPS 財報移到 _mops_quarantine_20261101_0300 · 擷取 YELLOW:VDF 增量 · 跑 10 次 · 失敗 0 · 填值 YELLOW:缺 1"}, ctx75)
        o75e = owner_of({"lamp": "YELLOW", "step": "⑥ ⑥e MOPS 財報被拒(VIA 網路工具 DENY)", "detail": "Existing VIA network bridge denied mopsov"}, ctx75)
        chk("75 ⑥e「擷取 YELLOW · 失敗 0」= VDF rc 2 PARTIAL → 資料源(錨點:status PARTIAL · 3706 MISMATCH 7 列 · 填值缺 = 非台股 · 同步還原 3)· 失敗 2 → VRN-2 · 逾時照舊 VRN-2 · 「不用 MOPS」說明字不算 DENY(真的 DENY 照舊 VCGC)",
            o75 and o75[0] == "資料源" and "rc 2" in o75[1] and "3706 7 列" in o75[1] and "非台股代號" in o75[1] and "SYNC_YAHOO_RATIO" in o75[1]
            and o75b[0] == "VRN-2" and o75c[0] == "VRN-2" and o75d[0] == "資料源" and o75e[0] == "VCGC")
        v76 = td / "v76"
        o76 = v76 / "VIA_Reports" / "vrn2"
        (o76 / "output").mkdir(parents=True)
        (o76 / "market").mkdir()
        (o76 / "output" / "VRN2_BasicInfo_latest.json").write_text("[]", encoding="utf-8")
        (o76 / "output" / "VRN2_Combined_latest.json").write_text("[]", encoding="utf-8")
        (o76 / "market" / "VRN2_Market_latest.json").write_text("{}", encoding="utf-8")
        (o76 / "VRN2_HistoryAlign_latest.json").write_text("{}", encoding="utf-8")
        (o76 / "VRN2_Output_Config.json").write_text(json.dumps({"output_dir": str(td / "out76")}), encoding="utf-8")
        (o76 / "VRN2_OutputStore_latest.json").write_text(json.dumps({"totals": {"Combined": 1, "FinancialAligned": 16588, "Deleted": 38}}), encoding="utf-8")
        os.utime(o76 / "output" / "VRN2_Combined_latest.json", (time.time() + 5, time.time() + 5))
        os.utime(o76 / "VRN2_HistoryAlign_latest.json", (time.time() + 5, time.time() + 5))
        p76a = dict(plan_fixes(v76, {"steps": []}, None, A(), ""))
        (o76 / "VRN2_StorePurge_latest.json").write_text(json.dumps({"apply": True, "lamp": "GREEN", "removed_total": 4622}), encoding="utf-8")
        (o76 / "market" / "VRN2_TPAdjSync_latest.json").write_text("{}", encoding="utf-8")
        (o76 / "output" / "VRN2_MarketConsensus_latest.json").write_text("[]", encoding="utf-8")
        os.utime(o76 / "market" / "VRN2_TPAdjSync_latest.json", (time.time() + 9, time.time() + 9))
        p76b = dict(plan_fixes(v76, {"steps": []}, None, A(), ""))
        (o76 / "market" / "VRN2_Market_latest.json").write_text(json.dumps({"per_file": {"a.pdf": {"financial_annual": [{"year": 2024, "std": "revenue", "value": 1.0}]}}}), encoding="utf-8")
        p76c = [k for k, _ in plan_fixes(v76, {"steps": []}, "/py/python", A(), "/tools/VRN2_MarketFetch_v0112.py")]
        p76d = [k for k, _ in plan_fixes(v76, {"steps": []}, None, A(), "")]
        chk("76 ⑤ 計畫:增量庫沒確認乾淨 → store「清掉 MOPS 算的列(先備份 · 可還原)」· 沒同步還原過 → combined(ConsensusJoin v0105)· 清過且綠 + 同步還原比市場新 → 都不排 · 市場資料還帶 MOPS 財報 → market_fill(只重新填值)→ ⑬b → Combined",
            "store" in p76a and "清掉 MOPS" in p76a["store"] and "combined" in p76a and "ConsensusJoin v0105" in p76a["combined"] and "store" not in p76b and "combined" not in p76b
            and p76c[:1] == ["market_fill"] and "history" in p76c and "combined" in p76c and "market" not in p76c and "market_fill" not in p76d)
        comb77 = [{"FILENAME": "a.pdf", "TICKER": "3706", "TARGET_PRICE": "128", "TARGET_PRICE(ADJ)": "", "STATUS": "TARGET_PRICE(ADJ): 缺:MISSING(VDF 日線最早 2026-03-02 · 報告日 2025-11-28 前沒有資料 · ⑥e 視窗沒抓到 · 需回補)"},
                  {"FILENAME": "b.pdf", "TICKER": "6669", "TARGET_PRICE": "4000", "TARGET_PRICE(ADJ)": "", "STATUS": "TARGET_PRICE(ADJ): 缺:MISSING(VDF 日線最早 2026-04-01 · 報告日 2025-10-01 前沒有資料 · ⑥e 視窗沒抓到 · 需回補)"},
                  {"FILENAME": "c.pdf", "TICKER": "6669", "TARGET_PRICE": "4000", "TARGET_PRICE(ADJ)": "", "STATUS": "TARGET_PRICE(ADJ): 缺:MISSING(Yahoo 收盤 ÷ TWSE 收盤 報告日前 5 天不一致 · 0.5012 差 1.20% · 不像除權 / 分割的追溯調整 · 不猜)"}]
        g77, own77 = combined_gaps(comb77)
        chk("77 Combined TARGET_PRICE(ADJ) 缺:同步還原寫的 MISSING(…) 原因 → 資料源 · 日期 / 比值不同不拆類(2 類 · 3 份)",
            own77 == "資料源" and len([k for k in g77["TARGET_PRICE(ADJ)"]]) == 2 and sum(g77["TARGET_PRICE(ADJ)"].values()) == 3)
        chk("78 套件 v0178(啟動器 v0178 · runtime v0158)· ③ 自測跑 OutputStore v0102 / ConsensusJoin v0105 · 貼回包收清 MOPS 列收據 / 同步還原證據 / VDF status / 合併冊 · ⑤ 補放 v0102 鏈",
            PACKAGE == "VRN2_Closeout_v0178" and LAUNCHER == "ActivateVRN-2_v0178.py" and RUNTIME_ZIP == "VRN2_Runtime_v0167.zip"
            and ("VRN2_OutputStore_v0105.py", 300) in SELFTESTS and ("VRN2_ConsensusJoin_v0107.py", 900) in SELFTESTS and ("VRN2_ConsensusJoin_v0106.py", 900) not in SELFTESTS and ("VRN2_Workbench_v0111.py", 600) in SELFTESTS
            and ("VRN2_SSOTSync_v0102.py", 300) in SELFTESTS and ("VRN2_SSOTSync_v0101.py", 300) not in SELFTESTS
            and all(p in PASTE_FILES for p in ("VRN2_StorePurge_latest.json", "market/VRN2_TPAdjSync_latest.json", "market/vdf/status.json", "output/VRN2_MarketConsensus_latest.csv"))
            and STORE_CHAIN[0] == "VRN2_OutputStore_v0105.py")
        ctx79 = {}
        it79 = {"owner": "人工", "lamp": "YELLOW", "step": "⑥ 完成判定 · 輸出冊(基本資料 / 年度數據 / 一標題四重點)", "detail": "個股 52 份 · 缺項 3 份"}
        c79a, c79b = confirm_code(it79, ctx79)[0], confirm_code(dict(it79, detail="個股 52 份 ·  缺項 3 份 "), ctx79)[0]
        c79c = confirm_code(dict(it79, detail="個股 53 份 · 缺項 4 份"), ctx79)[0]
        v79 = td / "v79" / "VIA_Reports" / "vrn2"
        v79.mkdir(parents=True)
        (v79 / CONFIRM_BOOK).write_text(json.dumps({"entries": [{"code": c79a, "action": "confirm"}, {"code": "H-00000000", "action": "confirm"}, {"code": "H-00000000", "action": "revoke"}]}), encoding="utf-8")
        chk("79 人工確認代碼:同內容(空白不同)同代碼 · 內容變了代碼就變 · revoke 之後不算",
            re.fullmatch(r"H-[0-9a-f]{8}", c79a) is not None and c79a == c79b and c79a != c79c and set(confirmations(v79)) == {c79a})
        r80 = td / "r80"
        for d_ in ("functional modules", "supportive modules", "VIA_Reports/vrn2"):
            (r80 / d_).mkdir(parents=True, exist_ok=True)
        res80 = [{"lamp": "YELLOW", "step": "⑥ 四點原文核對", "detail": "REVIEW_OCR · {\"PASS\": 204, \"OCR_PENDING\": 4} · MQ-1560 第 1 點 OCR_PENDING"},
                 {"lamp": "YELLOW", "step": "⑥ 市場資料", "detail": "{\"OK\": 51, \"MISSING\": 1}"}]
        (r80 / "VIA_Reports" / "vrn2" / "VRN2_RoundAll_latest.json").write_text(json.dumps({"results": res80, "at": "2026-11-01T05:00:00"}), encoding="utf-8")
        p80a = build_closeout(r80, res80, {"at": "2026-11-01T05:00:00"}, None, "C:/Users/x/Downloads/VRN2_RoundAll_v0135.py")
        code80 = next(i["code"] for i in p80a["items"] if i["owner"] == "人工")
        class A80:
            root = str(r80)
            note = "原圖四點與摘錄一致"
            confirm = ["H-ffffffff"]
        rc80bad = step_confirm(A80(), "C:/Users/x/Downloads/VRN2_RoundAll_v0135.py")
        A80.confirm = [code80]
        rc80 = step_confirm(A80(), "C:/Users/x/Downloads/VRN2_RoundAll_v0135.py")
        p80b = json.loads((r80 / "VIA_Reports" / "vrn2" / CLOSEOUT_JSON).read_text(encoding="utf-8"))
        A80.confirm = ["revoke", code80]
        rc80r = step_confirm(A80(), "C:/Users/x/Downloads/VRN2_RoundAll_v0135.py")
        p80c = json.loads((r80 / "VIA_Reports" / "vrn2" / CLOSEOUT_JSON).read_text(encoding="utf-8"))
        book80 = json.loads((r80 / "VIA_Reports" / "vrn2" / CONFIRM_BOOK).read_text(encoding="utf-8"))
        chk("80 收尾頁:人工項帶代碼 + 複製用的 --confirm 指令 · 打錯代碼不記(rc 1)· 確認後重做收尾頁 → 人工已核 · REVIEW → DATA_GAP · revoke → 回 REVIEW · 紀錄只增(2 筆)",
            p80a["state"] == "REVIEW" and ("--confirm " + code80) in next(i["why"] for i in p80a["items"] if i["owner"] == "人工") and rc80bad == 1
            and rc80 == 0 and p80b["state"] == "DATA_GAP" and any(i["owner"] == "人工已核" and "原圖四點與摘錄一致" in i["why"] for i in p80b["items"])
            and rc80r == 0 and p80c["state"] == "REVIEW" and [e["action"] for e in book80["entries"]] == ["confirm", "revoke"] and all(e["by"].startswith("operator") for e in book80["entries"]))
        pk81 = td / "pk81"
        pk81.mkdir()
        (pk81 / RUNTIME_MANIFEST).write_text(json.dumps({"files": [{"path": "VRN2_SSOT_Proposals_v0100.json"}, {"path": "VRN2_SSOT_Proposals_v0101.json"}, {"path": "VRN2_SSOTSync_v0102.py"}]}), encoding="utf-8")
        cr81 = r80 / "functional modules" / "VRN2" / "contract"
        cr81.mkdir(parents=True)
        (cr81 / "VRN2_NUMBER_REQUEST_latest.json").write_text(json.dumps({"proposals_book": "VRN2_SSOT_Proposals_v0100.json"}), encoding="utf-8")
        d81a = ssot_due(r80, pk81)
        (cr81 / "VRN2_NUMBER_REQUEST_latest.json").write_text(json.dumps({"proposals_book": "VRN2_SSOT_Proposals_v0101.json"}), encoding="utf-8")
        d81b = ssot_due(r80, pk81)
        chk("81 ⑤ ssot:套件 runtime 的提案冊 v0101 比核號請求用的 v0100 新 → 排 ssot · 一樣新 → 不排 · 沒有套件 → 不排",
            d81a == "VRN2_SSOT_Proposals_v0101.json" and d81b == "" and ssot_due(r80, None) == "")
        (r80 / "VIA_Reports" / "vrn2" / "ActivateVRN-2_20261031_101010.log").write_text(
            "[計] VRN-2 輸出冊 · BasicInfo(52 列)\n  → \x1b[33m[計] 輸出冊缺項 · Daiwa-6278 20260521.pdf:年度數據\x1b[0m\n[計] 輸出冊缺項 · 凱基投顧_Takeaway_3605:年度數據\n", encoding="utf-8")
        res83 = [{"lamp": "YELLOW", "step": "⑥ 完成判定 · 輸出冊(基本資料 / 年度數據 / 一標題四重點)", "detail": "個股 52 份 · 缺項 2 份"}]
        p83 = build_closeout(r80, res83, {"at": "2026-11-01T05:10:00"}, None, "C:/Users/x/Downloads/VRN2_RoundAll_v0135.py")
        i83 = next(i for i in p83["items"] if i["owner"] == "人工")
        chk("83 「輸出冊 · 缺項 N 份」寫出哪幾份(讀最新啟動器日誌的「輸出冊缺項 · 檔:缺什麼」· 去色碼)· 代碼含檔名(檔變了要重核)",
            "缺項:Daiwa-6278 20260521.pdf:年度數據 | 凱基投顧_Takeaway_3605:年度數據" in i83["detail"] and i83["code"] != confirm_code(dict(i83, detail="個股 52 份 · 缺項 2 份"), {})[0]
            and output_gaps(td / "nowhere") == [])
        chk("84 v0122 起:套件照釘(v0124 起 v0178 · 啟動器 v0178 · runtime v0159 · 收據 VRN2_Closeout_v0178.json)· ③ 自測跑最新管理器(v0124 起 v0259 · 它再跑前版的自測)· 不單跑 v0257",
            PACKAGE == "VRN2_Closeout_v0178" and LAUNCHER == "ActivateVRN-2_v0178.py" and RUNTIME_ZIP == "VRN2_Runtime_v0167.zip" and RECEIPT == "VRN2_Closeout_v0178.json"
            and RELEASE_REL.endswith("/vrn2_release_v0178") and ("VRN_SystemManager_v0260.py", 1800) in SELFTESTS and ("VRN_SystemManager_v0257.py", 1800) not in SELFTESTS and VERSION >= "v0122")
        o85 = owner_of({"lamp": "YELLOW", "step": "⑥ 完成判定 · 輸出冊(基本資料 / 年度數據 / 一標題四重點)", "detail": "個股 52 份 · 缺項 1 份"}, {})
        h85 = next((x[2] for x in [("YELLOW", "輸出缺項", "缺年度數據 → 把那幾份原 PDF 上傳給 AI 對(有年度表 = 擷取漏 · 要修);原文真的沒有年度表才算缺")]), "")
        src85 = Path(__file__).read_text(encoding="utf-8")
        chk("85 v0122:輸出冊缺項 → 人工 · 提示先把原 PDF 上傳給 AI 對(有年度表 = 擷取漏 · 要修)· 不再寫「原文沒有就是真的沒有」",
            o85[0] == "人工" and "上傳給 AI" in o85[1] and "擷取漏" in o85[1] and "v0258" in o85[1] and h85 in src85
            and ("欄位 → 貼回包;原文沒有就是" + "真的沒有") not in src85 and ("欄位就是沒有;有 → " + "貼回包給 AI") not in src85)
        o86 = owner_of({"lamp": "YELLOW", "step": "⑤ 修 · TARGET_PRICE(ADJ) 同步還原 + 共識照 TWSE / TPEX 格式合併(ConsensusJoin v0105)",
                        "detail": "共識合併 v0105 · join · Combined 14 列(共識欄全空:擷取環境缺 requests(新引擎經 VIA 網路工具 · Yahoo 車道要它 · 交 VCGC 環境工具補)"}, {})
        o86b = owner_of({"lamp": "YELLOW", "step": "⑤ 修 · TARGET_PRICE(ADJ) 同步還原 + 共識照 TWSE / TPEX 格式合併(ConsensusJoin v0105)", "detail": "共識合併 v0105 · join · Combined 14 列"}, {})
        d87 = ("VRN2_MarketFetch_v0112.py · Python C:/py(合 VDF 界線 · VDF_TW_AllInOne_v039.py) · 不用 MOPS(--no-financial) · 擷取 YELLOW:VDF AllInOne_v039 增量:"
               + "價格每輪重抓 · 財報只補缺 · " * 8 + "失敗 0 · 09-18~10-04(2檔) rc0 / 08-12~08-21(2檔) rc2")
        st87 = "⑥ 步驟 ⑥e 市場擷取(TWSE / TPEX / Yahoo · 借共用 Market"
        k87 = keep_facts(d87)
        o87 = owner_of({"lamp": "YELLOW", "step": st87, "detail": k87}, {})
        o87old = owner_of({"lamp": "YELLOW", "step": st87, "detail": d87[:220]}, {})
        o87tb = owner_of({"lamp": "YELLOW", "step": st87, "detail": keep_facts(d87 + " · Traceback (most recent call last)")}, {})
        chk("87 v0123:收據步驟列超過 220 字 → 截掉的「失敗 0」移到最前面 → ⑥e「擷取 YELLOW · 失敗 0」= 資料源(桌機 09:19 被算成 VRN-2 1 項)· 後面有 Traceback → 還是 VRN-2 · 短的不動",
            "失敗 0" not in d87[:220] and k87.startswith("要點 失敗 0 | ") and k87.endswith(d87[:220]) and o87[0] == "資料源" and o87old[0] == "VRN-2" and o87tb[0] == "VRN-2"
            and keep_facts("短的 · 失敗 0") == "短的 · 失敗 0" and keep_facts("x" * 300) == "x" * 220)
        r90 = {"lamp": "YELLOW", "step": "⑥ 步驟 ⑥f 共識合併(FactSet / YFinance → Combined 冊)",
               "detail": "共識 YELLOW:快照補位:同意閘未開(操作員決定 · VRN-2 不代設)· 引擎這輪 DENY 沒有新抓 → 先用碟上 ASOF 2026-11-01 快照補位 Combined 共識欄(43 檔)· Combined GREEN:52 列"}
        o90 = owner_of(r90, {})
        chk("90 v0126:⑥f「快照補位」列 → 提醒(Combined 已補 · ASOF 寫實 · 開閘 repair 重抓)· 比「同意閘未開 → 人工」優先 · 根同 ⑥f 共識",
            o90[0] == "提醒" and "快照補位" in o90[1] and "repair" in o90[1] and closeout_root(dict(r90, owner="提醒"), {}) == "⑥f 共識")
        envsave91 = {k: os.environ.pop(k) for k in ("VIA_NET_CONSENT", "VIA_SCRAPE_CONSENT") if k in os.environ}   # 快照計畫只在閘關時排;自測不代設、只暫存還原
        with tempfile.TemporaryDirectory() as td91:
            v91 = Path(td91) / "VIA_Reports" / "vrn2"
            (v91 / "consensus").mkdir(parents=True)
            (v91 / "output").mkdir(parents=True)
            (v91 / "output" / "VRN2_BasicInfo_latest.json").write_text("{}", encoding="utf-8")
            (v91 / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps(
                {"lamp": "YELLOW", "net_deny": {"gate_closed": True}, "per_code": {}, "codes": ["1101"]}, ensure_ascii=False), encoding="utf-8")
            A91 = type("A91", (), {"integrate": "skip"})
            p91a = [k for k, _ in plan_fixes(Path(td91), {"market": {}, "consensus": {}}, "", A91(), "")]
            (v91 / "consensus" / "factset_yfinance_consensus_matrix.csv").write_text(
                "code,fetched_at_utc,target_median\n1101,2026-11-01T01:19:00+00:00,120.0\n", encoding="utf-8")
            asof91 = consensus_snapshot_on_disk(v91)
            plan91 = plan_fixes(Path(td91), {"market": {}, "consensus": {}}, "", A91(), "")
            p91 = [k for k, _ in plan91]
            d91 = next((d for k, d in plan91 if k == "consensus_snapshot"), "")
            os.environ["VIA_VRN2_NO_SNAPSHOT"] = "1"
            try:
                p91c = [k for k, _ in plan_fixes(Path(td91), {"market": {}, "consensus": {}}, "", A91(), "")]
            finally:
                os.environ.pop("VIA_VRN2_NO_SNAPSHOT", None)
        os.environ.update(envsave91)
        chk("91 v0126:⑤ 計畫 · 閘未開 DENY + 碟上快照(ASOF 2026-11-01 · UTC+8)→ consensus_snapshot(說明帶 ASOF)→ 重組 Combined 跟著 · 沒快照 / 關掉 → 不排",
            asof91 == "2026-11-01" and "consensus_snapshot" in p91 and "ASOF 2026-11-01" in d91 and p91.index("consensus_snapshot") < p91.index("combined")
            and "consensus_snapshot" not in p91a and "consensus_snapshot" not in p91c)
        import warnings as _w92
        with tempfile.TemporaryDirectory() as td92:
            v92 = Path(td92) / "VIA_Reports" / "vrn2"
            v92.mkdir(parents=True)
            (v92 / RECEIPT).write_text("{}", encoding="utf-8")
            (v92 / "VRN2_RoundAll_latest.json").write_text("{}", encoding="utf-8")
            t92 = Path(td92) / "t.txt"
            t92.write_text("x", encoding="utf-8")
            pf92 = globals()["PASTE_FILES"]
            globals()["PASTE_FILES"] = ("VRN2_RoundAll_latest.json", "VRN2_RoundAll_latest.json", RECEIPT)   # 人為重複(重現另一線 04:24 的 Duplicate name 形狀)
            try:
                with _w92.catch_warnings(record=True) as warns92:
                    _w92.simplefilter("always")
                    zp92 = step_pasteback(Path(td92), t92, Path(td92) / "pb.zip")
            finally:
                globals()["PASTE_FILES"] = pf92
            with zipfile.ZipFile(zp92) as z92:
                names92 = z92.namelist()
        chk("92 v0127:貼回包逐檔清單去重(先後照舊)· 人為重複也只寫一次 · 無 Duplicate name 警告(移植已合併 PR #585 另一線 v0126 的修法)",
            names92.count("vrn2/VRN2_RoundAll_latest.json") == 1 and names92.count("vrn2/" + RECEIPT) == 1
            and not [w for w in warns92 if "Duplicate name" in str(w.message)])
        n93 = 2026
        want93 = COMBINED_HEAD + ["%d_DILUTED_EPS_FACTSET" % y for y in (n93, n93 + 1, n93 + 2)] + ["%d_PER_FACTSET" % y for y in (n93, n93 + 1, n93 + 2)] + COMBINED_TAIL
        chk("93 v0128:Combined 欄序 = ConsensusJoin v0107(UPSIDE_ADJ 緊接 UPSIDE_PCT(ADJ) · 舊欄保留)· Workbench 標記含 Basic Info 合併檢視",
            want93[want93.index("UPSIDE_PCT(ADJ)") + 1] == "UPSIDE_ADJ" and want93.count("UPSIDE_ADJ") == 1 and want93[-1] == "STATUS"
            and any(m == 'id="wb107b"' for m, _ in WORKBENCH_MARKS))
        A93 = type("A93", (), {"integrate": "skip"})
        with tempfile.TemporaryDirectory() as td94:
            v94 = Path(td94) / "VIA_Reports" / "vrn2"
            (v94 / "output").mkdir(parents=True)
            (v94 / "market").mkdir(parents=True)
            (v94 / "consensus").mkdir(parents=True)
            (v94 / "output" / "VRN2_BasicInfo_latest.json").write_text("[]", encoding="utf-8")
            (v94 / "VRN2_Workbench_latest.html").write_text("<html>" + WB_MARK + "</html>", encoding="utf-8")
            old94 = [{c: "" for c in want93 if c != "UPSIDE_ADJ"}]
            (v94 / "output" / "VRN2_Combined_latest.json").write_text(json.dumps(old94), encoding="utf-8")
            plan94 = plan_fixes(Path(td94), {"market": {}, "consensus": {}}, "", A93(), "")
            d94 = next((d for k, d in plan94 if k == "combined"), "")
            (v94 / "output" / "VRN2_Combined_latest.json").write_text(json.dumps([{c: "" for c in want93}]), encoding="utf-8")
            p94b = [k for k, _ in plan_fixes(Path(td94), {"market": {}, "consensus": {}}, "", A93(), "")]
            (v94 / "VRN2_Workbench_latest.html").write_text("<html>v0105 page</html>", encoding="utf-8")
            p94c = [k for k, _ in plan_fixes(Path(td94), {"market": {}, "consensus": {}}, "", A93(), "")]
        chk("94 v0128:⑤ 計畫 · Combined 沒有 UPSIDE_ADJ → combined(ConsensusJoin v0107 重組)+ Workbench 跟著 · 有新欄且頁是 v0107 → 不排 · 頁不是 v0107 → 只排 workbench",
            "UPSIDE_ADJ" in d94 and [k for k, _ in plan94][-1] == "workbench" and p94b == [] and p94c == ["workbench"])
        with tempfile.TemporaryDirectory() as td95:
            v95 = Path(td95) / "VIA_Reports" / "vrn2"
            (v95 / "market").mkdir(parents=True)
            (v95 / "market" / "VRN2_Market_latest.json").write_text("{}", encoding="utf-8")
            hr95 = {"lamp": "GREEN", "written": {"FinancialAligned": {"json": "a", "csv": "b", "rows": 3, "parquet": "(沒寫:ArrowInvalid)"}, "Deleted": {"parquet": "d.parquet"}}}
            (v95 / "VRN2_HistoryAlign_latest.json").write_text(json.dumps(hr95, ensure_ascii=False), encoding="utf-8")
            os.utime(v95 / "market" / "VRN2_Market_latest.json", (1, 1))
            plan95 = plan_fixes(Path(td95), {"market": {}, "consensus": {}, "history_align": {"lamp": "GREEN"}}, "", A93(), "")
            due95 = history_parquet_due(v95)
            hr95["written"]["FinancialAligned"]["parquet"] = "x.parquet"
            (v95 / "VRN2_HistoryAlign_latest.json").write_text(json.dumps(hr95, ensure_ascii=False), encoding="utf-8")
            p95b = [k for k, _ in plan_fixes(Path(td95), {"market": {}, "consensus": {}, "history_align": {"lamp": "GREEN"}}, "", A93(), "")]
        chk("95 v0128:⑤ 計畫 · 歷史對齊 FinancialAligned Parquet「(沒寫:ArrowInvalid)」→ history(HistoryAlign v0103 依欄位型別重寫 · 說明照收據寫原因)· 寫成了 → 不排",
            due95 == "FinancialAligned" and any(k == "history" and "v0103" in d and "FinancialAligned" in d and "ArrowInvalid(同欄混型)" in d for k, d in plan95) and "history" not in p95b)
        with tempfile.TemporaryDirectory() as td96:
            pk96, rt96 = Path(td96) / "pkg", Path(td96) / "VIA"
            pk96.mkdir()
            body96 = b"VERSION = 'v0103'\n"
            with zipfile.ZipFile(pk96 / RUNTIME_ZIP, "w") as z96:
                z96.writestr("VRN2_HistoryAlign_v0103.py", body96)
                z96.writestr("VRN2_Workbench_v0107.py", b"x")
            (pk96 / RUNTIME_MANIFEST).write_text(json.dumps({"files": [{"path": "VRN2_HistoryAlign_v0103.py", "sha256": hashlib.sha256(body96).hexdigest()},
                                                                       {"path": "VRN2_Workbench_v0107.py", "sha256": "0" * 64}]}), encoding="utf-8")
            put96, ref96 = install_chain(pk96, rt96, ("VRN2_HistoryAlign_v0103.py", "VRN2_Workbench_v0107.py", "VRN2_Nope_v0100.py"))
            again96 = install_chain(pk96, rt96, ("VRN2_HistoryAlign_v0103.py",))
            (rt96 / "functional modules" / "VRN2" / "VRN2_HistoryAlign_v0103.py").write_bytes(b"other line")
            diff96 = install_chain(pk96, rt96, ("VRN2_HistoryAlign_v0103.py",))
            none96 = install_chain(None, rt96, HISTORY_CHAIN)
        chk("96 v0128:新尾版只增不覆寫補放(雜湊對清單才放 · 已在同內容不重放 · 同名不同內容不覆寫 · 沒套件不動)· 自測清單換 HistoryAlign v0103 / ConsensusJoin v0107 / Workbench v0107",
            put96 == ["VRN2_HistoryAlign_v0103.py"] and len(ref96) == 2 and "雜湊不符" in ref96[0] and again96 == ([], []) and diff96[0] == [] and "不覆寫" in diff96[1][0]
            and none96 == ([], []) and ("VRN2_HistoryAlign_v0103.py", 300) in SELFTESTS and ("VRN2_ConsensusJoin_v0107.py", 900) in SELFTESTS and ("VRN2_Workbench_v0111.py", 600) in SELFTESTS
            and HISTORY_CHAIN[0] == "VRN2_HistoryAlign_v0103.py" and WORKBENCH_CHAIN[0] == "VRN2_Workbench_v0111.py")
        import time as _t97
        with tempfile.TemporaryDirectory() as td97:
            v97 = Path(td97) / "VIA_Reports" / "vrn2"
            (v97 / "market").mkdir(parents=True)
            (v97 / "output").mkdir(parents=True)
            m97, f97, h97 = v97 / "market" / "VRN2_Market_latest.json", v97 / "output" / "VRN2_FinancialData_latest.json", v97 / "VRN2_HistoryAlign_latest.json"
            for p97 in (m97, f97, h97):
                p97.write_text("{}", encoding="utf-8")
            now97 = _t97.time()
            os.utime(m97, (now97 - 300, now97 - 300)); os.utime(f97, (now97 - 200, now97 - 200)); os.utime(h97, (now97 - 100, now97 - 100))
            (v97 / "VRN2_Workbench_latest.html").write_text("<html>" + WB_MARK + "</html>", encoding="utf-8")
            rc97 = {"market": {}, "consensus": {}, "history_align": {"lamp": "GRAY", "why": "無歷史 47"}}
            p97a = plan_fixes(Path(td97), rc97, "", A93(), "")
            os.utime(f97, (now97, now97))
            p97b = plan_fixes(Path(td97), rc97, "", A93(), "")
            os.utime(f97, (now97 - 200, now97 - 200)); os.utime(m97, (now97, now97))
            p97c = plan_fixes(Path(td97), rc97, "", A93(), "")
            os.utime(m97, (now97 - 300, now97 - 300)); h97.unlink()
            p97d = plan_fixes(Path(td97), rc97, "", A93(), "")
        chk("97 v0129:⑬b 只在輸入變了才重跑 · 收據 GRAY「無歷史」且輸入沒變 → 計畫空(桌機每次 repair 白做 ⑬b + 增量庫 + Workbench)· 年度數據 / 市場資料比它新 · 沒有收據 → 照實寫原因重跑",
            p97a == [] and [k for k, _ in p97b] == ["history", "workbench"] and p97b[0][1].startswith("年度數據比歷史對齊新")
            and p97c[0] == ("history", "市場資料比歷史對齊新 → 重跑 ⑬b") and p97d[0][1].startswith("還沒有歷史對齊收據"))
        with tempfile.TemporaryDirectory() as td98:
            v98 = Path(td98) / "VIA_Reports" / "vrn2"
            v98.mkdir(parents=True)
            (v98 / "VRN2_Workbench_latest.html").write_text('<html><style id="wb107-css"></style><style id="wb108-tpl"></style></html>', encoding="utf-8")
            p98a = plan_fixes(Path(td98), {"market": {}, "consensus": {}}, "", A93(), "")
            (v98 / "VRN2_Workbench_latest.html").write_text('<html><style id="wb108-tpl"></style><style id="wb109-tpl"></style><style id="wb110-tpl"></style><style id="wb111-tpl"></style></html>', encoding="utf-8")
            p98b = plan_fixes(Path(td98), {"market": {}, "consensus": {}}, "", A93(), "")
        chk("98 v0131:頁是 v0108(沒有 wb109-tpl)→ 只排 workbench(換 v0109 · 細節字型 · 系統摘要矩陣)· 已是 v0109 → 不排 · 補放鏈 v0109 + v0108 + v0107 · 標記含 v0109 · 套件 v0178",
            [k for k, _ in p98a] == ["workbench"] and "v0109" in p98a[0][1] and p98b == [] and WORKBENCH_CHAIN[2:] == ("VRN2_Workbench_v0109.py", "VRN2_Workbench_v0108.py", "VRN2_Workbench_v0107.py")
            and any(m == 'id="wb109-tpl"' for m, _ in WORKBENCH_MARKS) and PACKAGE == "VRN2_Closeout_v0178" and RUNTIME_ZIP == "VRN2_Runtime_v0167.zip")
        with tempfile.TemporaryDirectory() as td101:
            os.environ.pop("VIA_VRN2_NO_BOOKSOURCE", None)
            try:
                v101 = Path(td101) / "VIA_Reports" / "vrn2"
                (v101 / "output").mkdir(parents=True)
                fin101 = v101 / "output" / "VRN2_FinancialData_latest.json"
                fin101.write_text(json.dumps([{"FILENAME": "a.pdf", "PERIOD": "2026E"}]), encoding="utf-8")
                (v101 / "VRN2_Output_Config.json").write_text(json.dumps({"output_dir": str(Path(td101) / "out")}), encoding="utf-8")
                (v101 / STORE_PURGE).write_text(json.dumps({"apply": True, "lamp": "GREEN"}), encoding="utf-8")
                (v101 / "VRN2_OutputStore_latest.json").write_text(json.dumps({"lamp": "GREEN", "totals": {}}), encoding="utf-8")
                (v101 / "VRN2_Workbench_latest.html").write_text('<html><style id="wb108-tpl"></style></html>', encoding="utf-8")
                p101a = plan_fixes(Path(td101), {"market": {}, "consensus": {}}, "", A93(), "")
                (v101 / "VRN2_OutputStore_latest.json").write_text(json.dumps({"lamp": "GREEN", "totals": {}, "derived_fill": {"lamp": "GREEN"}, "summary_tidy": {"lamp": "GREEN"}}), encoding="utf-8")
                p101b = plan_fixes(Path(td101), {"market": {}, "consensus": {}}, "", A93(), "")
                (v101 / BOOKSOURCE_RECEIPT).write_text(json.dumps({"lamp": "GREEN", "summary_cleanup": {"stripped_cells": 0}}), encoding="utf-8")
                t101 = time.time()
                os.utime(fin101, (t101 - 100, t101 - 100))
                (v101 / "VRN2_Workbench_latest.html").write_text('<html><style id="wb109-tpl"></style><style id="wb110-tpl"></style><style id="wb111-tpl"></style></html>', encoding="utf-8")
                p101c = plan_fixes(Path(td101), {"market": {}, "consensus": {}}, "", A93(), "")
                os.utime(fin101, (t101 + 100, t101 + 100))
                p101d = plan_fixes(Path(td101), {"market": {}, "consensus": {}}, "", A93(), "")
            finally:
                os.environ["VIA_VRN2_NO_BOOKSOURCE"] = "1"
            p101e = plan_fixes(Path(td101), {"market": {}, "consensus": {}}, "", A93(), "")
        chk("101 v0131:輸出冊沒有 SOURCE / BROKER_EN → 排 ⑬a 在 ⑬ 之前 · 增量庫收據沒有 derived_fill → 也排 ⑬ · 頁不是 v0109 → 重渲染 · 都齊了 → 計畫空 · 冊比收據新 → 再寫 · VIA_VRN2_NO_BOOKSOURCE=1 → 不排 · 套件 v0178",
            [k for k, _ in p101a] == ["source", "store", "workbench"] and "還沒有 SOURCE" in p101a[0][1] and [k for k, _ in p101b] == ["source", "store", "workbench"]
            and p101c == [] and [k for k, _ in p101d] == ["source", "store", "workbench"] and "FinancialData" in p101d[0][1] and p101e == [])
        with tempfile.TemporaryDirectory() as td102:
            os.environ.pop("VIA_VRN2_NO_BOOKSOURCE", None)
            try:
                v102 = Path(td102) / "VIA_Reports" / "vrn2"
                (v102 / "output").mkdir(parents=True)
                (v102 / "output" / "VRN2_Summary_latest.json").write_text(json.dumps([{"FILENAME": "a.pdf", "TITLE": "- 標題甲", "POINT_1": "\u27a2 營收成長", "POINT_2": "目標價 120"}], ensure_ascii=False), encoding="utf-8")
                (v102 / "output" / "VRN2_Combined_latest.json").write_text(json.dumps([{"FILENAME": "a.pdf", "NAME": "示例公司", "TOPIC & SUMMARY": "- 標題甲 · \u27a2 營收成長"}], ensure_ascii=False), encoding="utf-8")
                (v102 / "VRN2_Output_Config.json").write_text(json.dumps({"output_dir": str(Path(td102) / "out")}), encoding="utf-8")
                (v102 / STORE_PURGE).write_text(json.dumps({"apply": True, "lamp": "GREEN"}), encoding="utf-8")
                (v102 / "VRN2_OutputStore_latest.json").write_text(json.dumps({"lamp": "GREEN", "totals": {"Summary": 1, "Combined": 1}, "derived_fill": {"lamp": "GREEN"}}), encoding="utf-8")
                (v102 / "VRN2_Workbench_latest.html").write_text('<html><style id="wb109-tpl"></style><style id="wb110-tpl"></style><style id="wb111-tpl"></style></html>', encoding="utf-8")
                t102 = time.time()
                for b102 in ("Summary", "Combined"):
                    os.utime(v102 / "output" / ("VRN2_%s_latest.json" % b102), (t102 - 100, t102 - 100))
                (v102 / BOOKSOURCE_RECEIPT).write_text(json.dumps({"lamp": "GREEN", "module": "VRN2_BookSource v0100"}), encoding="utf-8")
                os.utime(v102 / "VRN2_Workbench_latest.html", (t102 + 200, t102 + 200))
                p102a = plan_fixes(Path(td102), {"market": {}, "consensus": {}}, "", A93(), "")
                pf102a = points_format(v102)
                (v102 / "output" / "VRN2_Summary_latest.json").write_text(json.dumps([{"FILENAME": "a.pdf", "TITLE": "標題甲", "POINT_1": "營收成長", "POINT_2": "目標價 120"}], ensure_ascii=False), encoding="utf-8")
                (v102 / "output" / "VRN2_Combined_latest.json").write_text(json.dumps([{"FILENAME": "a.pdf", "NAME": "示例公司", "TOPIC & SUMMARY": "示例公司(9999.TW, 買進) - 標題甲 · 目標價 120\uff1b調整後目標價 118 ÷ 調整後收盤 100 = 上漲空間 18.0% · 營收成長"}], ensure_ascii=False), encoding="utf-8")
                for b102 in ("Summary", "Combined"):
                    os.utime(v102 / "output" / ("VRN2_%s_latest.json" % b102), (t102 - 100, t102 - 100))
                (v102 / BOOKSOURCE_RECEIPT).write_text(json.dumps({"lamp": "GREEN", "module": "VRN2_BookSource v0102", "summary_cleanup": {"stripped_cells": 3}}), encoding="utf-8")
                os.utime(v102 / "VRN2_Workbench_latest.html", (t102 + 200, t102 + 200))
                p102b = plan_fixes(Path(td102), {"market": {}, "consensus": {}}, "", A93(), "")
                (v102 / "VRN2_OutputStore_latest.json").write_text(json.dumps({"lamp": "GREEN", "totals": {"Summary": 1, "Combined": 1}, "derived_fill": {"lamp": "GREEN"}, "summary_tidy": {"lamp": "GREEN"}}), encoding="utf-8")
                os.utime(v102 / "VRN2_Workbench_latest.html", (t102 + 200, t102 + 200))
                p102c = plan_fixes(Path(td102), {"market": {}, "consensus": {}}, "", A93(), "")
                pf102c = points_format(v102)
            finally:
                os.environ["VIA_VRN2_NO_BOOKSOURCE"] = "1"
        chk("102 v0132:上次寫欄是 BookSource v0100(收據沒有 summary_cleanup)→ 排 ⑬a 再 ⑬ 再重渲染 · ⑥ 四點 / 主題與摘要 YELLOW(開頭符號 2 格 · 舊格式 1 列)· v0101 寫過 + 增量庫沒有 summary_tidy → 只排 ⑬(+ 重渲染)· 都齊了 → 計畫空 · ⑥ GREEN(評價點 1 列)",
            [k for k, _ in p102a] == ["source", "store", "workbench"] and "BookSource v0100" in p102a[0][1] and pf102a[0] == "YELLOW" and "開頭還有符號 2 格" in pf102a[1] and "開頭 1 列" in pf102a[1]
            and [k for k, _ in p102b] == ["store", "workbench"] and "整理四點" in p102b[0][1] and p102c == [] and pf102c[0] == "GREEN" and "調整後收盤 1 列" in pf102c[1])
        chk("102b v0132:補放鏈 BookSource v0101 + v0100 · OutputStore v0104 → v0100 · 自測清單 BookSource v0101 / OutputStore v0104 · 套件 v0178 · 開頭符號規則認得 ➢ • ⚫ - (1) ① 1、 · 不誤判 1.5 / 2026 / 「",
            BOOKSOURCE_CHAIN[1:] == ("VRN2_BookSource_v0101.py", "VRN2_BookSource_v0100.py") and STORE_CHAIN[:3] == ("VRN2_OutputStore_v0105.py", "VRN2_OutputStore_v0104.py", "VRN2_OutputStore_v0103.py")
            and ("VRN2_BookSource_v0102.py", 300) in SELFTESTS and ("VRN2_OutputStore_v0105.py", 300) in SELFTESTS and PACKAGE == "VRN2_Closeout_v0178" and RUNTIME_ZIP == "VRN2_Runtime_v0167.zip"
            and all(LEAD_MARK.match(x) for x in ("\u27a2 a", "\u2022 a", "\u26ab a", "- a", "(1) a", "\u2460 a", "1\u3001a"))
            and not any(LEAD_MARK.match(x) for x in ("1.5 倍", "2026 年", "\u300c 引言", "營收")))
        with tempfile.TemporaryDirectory() as td103:
            v103 = Path(td103) / "vrn2"
            (v103 / "scope_in").mkdir(parents=True)
            pg0 = page_fragments(v103)
            for n103 in ("MQ-1560 20260520.pdf", "page_0001.pdf", "page_0001_03dd97f40f.pdf", "page_1.pdf"):
                (v103 / "scope_in" / n103).write_bytes(b"%PDF")
            pg1 = page_fragments(v103)
            (v103 / "output").mkdir()
            (v103 / "output" / "VRN2_Summary_latest.json").write_text("[]", encoding="utf-8")
            t103 = time.time()
            os.utime(v103 / "output" / "VRN2_Summary_latest.json", (t103 - 100, t103 - 100))
            (v103 / BOOKSOURCE_RECEIPT).write_text(json.dumps({"lamp": "GREEN", "module": "VRN2_BookSource v0101", "summary_cleanup": {}}), encoding="utf-8")
            os.environ.pop("VIA_VRN2_NO_BOOKSOURCE", None)
            try:
                sd101 = source_due(v103, set())
                (v103 / BOOKSOURCE_RECEIPT).write_text(json.dumps({"lamp": "GREEN", "module": "VRN2_BookSource v0102", "summary_cleanup": {}}), encoding="utf-8")
                sd102 = source_due(v103, set())
            finally:
                os.environ["VIA_VRN2_NO_BOOKSOURCE"] = "1"
        chk("103 v0133:範圍夾沒有分割頁 → 綠 · 有 page_0001 / page_0001_03dd97f40f → 黃(2 份 · page_1 不算)· 下一步寫整輪 · BookSource 收據 v0101 → 排 ⑬a(千分位兩位小數)· v0102 → 不排",
            pg0[0] == "GREEN" and pg1[0] == "YELLOW" and "有 2 份頁面分割檔" in pg1[1] and "VRN2_MODE" in pg1[2] and "千分位兩位小數" in sd101 and "v0101" in sd101 and sd102 == "")
        chk("103b v0133:套件 v0178 · 補放鏈 BookSource v0102 → v0100 · OutputStore v0105 → · Workbench v0110 → v0107 · 自測清單 管理器 v0260 / BookSource v0102 / OutputStore v0105 / Workbench v0110 / VerbatimVerifier v0106 · 收尾頁字級小一號",
            PACKAGE == "VRN2_Closeout_v0178" and RUNTIME_ZIP == "VRN2_Runtime_v0167.zip" and BOOKSOURCE_CHAIN[0] == "VRN2_BookSource_v0102.py" and STORE_CHAIN[0] == "VRN2_OutputStore_v0105.py"
            and WORKBENCH_CHAIN[0] == "VRN2_Workbench_v0111.py" and WB_MARK == 'id="wb111-tpl"' and all(x in SELFTESTS for x in (("VRN_SystemManager_v0260.py", 1800), ("VRN2_BookSource_v0102.py", 300),
            ("VRN2_OutputStore_v0105.py", 300), ("VRN2_Workbench_v0111.py", 600), ("VRN2_VerbatimVerifier_v0105.py", 300))) and "font-size:12.5px" in CLOSEOUT_CSS_133 and "height:28px" in CLOSEOUT_CSS_133)
        with tempfile.TemporaryDirectory() as td104:
            p104, r104 = Path(td104) / "pkg", Path(td104) / "VIA"
            (r104 / "functional modules" / "VRN2").mkdir(parents=True)
            p104.mkdir()
            files104 = {"VRN2_VerbatimVerifier_v0106.py": b"ours", "VRN2_Workbench_v0111.py": b"wb", "VRN2_New_v0100.py": b"new"}
            (p104 / RUNTIME_MANIFEST).write_text(json.dumps({"files": [{"path": k, "sha256": hashlib.sha256(v).hexdigest()} for k, v in files104.items()]}), encoding="utf-8")
            (r104 / "functional modules" / "VRN2" / "VRN2_VerbatimVerifier_v0106.py").write_bytes(b"desktop accelerator injection")
            (r104 / "functional modules" / "VRN2" / "VRN2_Workbench_v0111.py").write_bytes(b"wb")
            hit104 = runtime_collisions(p104, r104)
            mark104 = len(RESULTS)
            st104 = {"lock_alive": False}
            a104 = parse_args([])
            rc104 = step_run(p104, r104, sys.executable, st104, a104)
            rows104 = RESULTS[mark104:]
            del RESULTS[mark104:]
            own104 = owner_of(rows104[0], {"receipt": {"x": 1}}) if rows104 else None
        chk("104 v0134:④ 前比套件 runtime 與現役夾 —— 同名不同內容(桌機注入的 v0106)→ 列出 · 同內容 / 現役夾沒有 → 不算 · 紅一列 · 不跑啟動器 · 負責方 VRN-2",
            hit104 == ["VRN2_VerbatimVerifier_v0106.py"] and rc104 == 1 and len(rows104) == 1 and rows104[0]["lamp"] == "RED"
            and rows104[0]["step"] == "④ 套件與現役夾同名不同內容" and "VRN2_VerbatimVerifier_v0106.py" in rows104[0]["detail"] and own104 and own104[0] == "VRN-2")
        body104 = Path(__file__).read_text(encoding="utf-8")
        chk("104b v0134:套件 v0178(runtime v0167 不帶 VerbatimVerifier v0106)· 自測清單 Workbench v0111 / VerbatimVerifier v0105 · 補放鏈 Workbench v0111 → v0107 · ④ 沒有 NEXT 行帶出最後一行 [RED]",
            PACKAGE == "VRN2_Closeout_v0178" and RUNTIME_ZIP == "VRN2_Runtime_v0167.zip" and ("VRN2_Workbench_v0111.py", 600) in SELFTESTS
            and ("VRN2_VerbatimVerifier_v0105.py", 300) in SELFTESTS and not any("VerbatimVerifier_v0106" in n for n, _ in SELFTESTS)
            and WORKBENCH_CHAIN[:2] == ("VRN2_Workbench_v0111.py", "VRN2_Workbench_v0110.py") and WB_MARK == 'id="wb111-tpl"'
            and '"(沒有 NEXT 行)" + (" · 最後一行 " + red[:220] if red else "")' in body104)
        with tempfile.TemporaryDirectory() as td108:
            v108 = Path(td108) / "vrn2"
            (v108 / "market" / "vdf").mkdir(parents=True)
            a108none = advice_here("⑥e 市場擷取(TWSE / TPEX / Yahoo", v108)
            (v108 / "market" / "vdf" / "last_error.txt").write_text("x", encoding="utf-8")
            a108has = advice_here("⑥e 市場擷取(TWSE / TPEX / Yahoo", v108)
        chk("108 v0135:⑥e 提示 —— last_error.txt 不在 → 不指它(寫「這輪沒有」)· 在 → 附完整路徑 · 其他步驟提示不變",
            "last_error.txt(擷取沒失敗" in a108none and "看 VIA_Reports" not in a108none and str(v108 / "market" / "vdf" / "last_error.txt") in a108has
            and advice_here("⑨ 上船", None) == advice_for("⑨ 上船"))
        with tempfile.TemporaryDirectory() as td108b:
            r108 = Path(td108b) / "VIA"
            v108b = r108 / "VIA_Reports" / "vrn2"
            v108b.mkdir(parents=True)
            (r108 / "functional modules").mkdir()
            (r108 / "supportive modules").mkdir()
            it108 = {"owner": "人工", "lamp": "YELLOW", "step": "⑥ 四點原文核對", "detail": "REVIEW_OCR · 4 點"}
            code108 = confirm_code(it108, {})[0]
            (v108b / CLOSEOUT_JSON).write_text(json.dumps({"items": [dict(it108, code=code108)]}), encoding="utf-8")
            import contextlib as _ctx108
            import io as _io108
            buf108 = _io108.StringIO()
            with _ctx108.redirect_stdout(buf108):
                rc108 = step_confirm(parse_args(["--root", str(r108), "--confirm", code108, "·", "FAIL", "=", "第二讀取器在原文找不到完整摘錄", "→", "貼回包"]), script="X.py")
                rc108j = step_confirm(parse_args(["--root", str(r108), "--confirm", "·", "FAIL"]), script="X.py")
            book108 = jread(v108b / CONFIRM_BOOK, {}) or {}
            out108 = buf108.getvalue()
        chk("108b v0135:--confirm 連提示字一起貼上 → 代碼照記(1 筆 · rc 0)· 其他字一行黃字忽略 · 只有提示字沒代碼 → 紅 · 不記",
            rc108 == 0 and [e["code"] for e in book108.get("entries", [])] == [code108] and "[YELLOW] 忽略 6 個不是代碼的字" in out108 and rc108j == 1 and "沒有 H-xxxxxxxx 樣子的代碼" in out108)
        items108 = [{"owner": "人工", "lamp": "YELLOW", "step": "⑥ 四點原文核對", "detail": "REVIEW_OCR · 4 點", "why": "x · --confirm H-0000abcd", "code": "H-0000abcd", "cmd": 'python "X.py" --confirm H-0000abcd'}]
        doc108 = {"state": "REVIEW", "state_label": "等人工核對", "state_text": "1 項", "counts": {"GREEN": 1, "YELLOW": 1, "RED": 0, "GRAY": 0}, "per_owner": {"人工": 1}, "items": items108,
                  "links": [], "steps": [], "facts": [], "next": [], "at": "2026-11-04T02:00:00", "tool": "t", "package": "p", "launcher": "l", "elapsed_s": 1, "rule": "r", "context": {}, "vrn2_closed": True}
        try:
            html108 = render_closeout(doc108)
        except Exception as error108:  # noqa: BLE001
            html108 = "ERR %s" % error108
        chk("108c v0135:收尾頁人工項 → 指令單獨一格 <code class=\"cmd\">(點一下選整行 · 只有指令)· 說明欄不再把指令接在提示字後面",
            '<code class="cmd" title="點一下選取整行 · Ctrl+C 複製">python &quot;X.py&quot; --confirm H-0000abcd</code>' in html108 and "user-select:all" in html108)
        with tempfile.TemporaryDirectory() as td108d:
            v108d = Path(td108d) / "vrn2"
            (v108d / "verify_independent").mkdir(parents=True)
            (v108d / "verify_independent" / "VRN2_IndependentVerify_x.json.digest.txt").write_text("[驗證摘要] VRN2_IndependentVerifier_v0114 · 平行 6 路\n基本資料 52 份 {'PASS': 708, 'EST': 1, 'OCR': 2}\n一標題四重點 52 份 {'PASS': 255, 'OCR': 5}\n年度數據 11971 筆 {'ALIGNED': 10916, 'TRANSALIGNED': 230, 'PRESENT': 73, 'SUBALIGNED': 752}\n", encoding="utf-8")
            (v108d / "VRN2_VerbatimVerify_latest.json").write_text(json.dumps({"verdict": "REVIEW_OCR", "counts": {"PASS": 204, "OCR_PENDING": 4}}), encoding="utf-8")
            (v108d / "VRN2_Phase_Timing_latest.json").write_text(json.dumps({"total_s": 326.5, "phases": [{"phase": "輸出冊", "seconds": 243.2}, {"phase": "冪等閘", "seconds": 35.8}]}), encoding="utf-8")
            (v108d / "VRN2_Activate_latest.json").write_text(json.dumps({"par": {"a": 12.5, "b": 17.5, "c": 23.7, "d": 0.6}, "par_workers": 6, "par_wall": 23.7}), encoding="utf-8")
            rc108d = {"elapsed_s": 2286.87, "passes": [{}, {}], "steps": [{"step": "① CPU / DRAM 優化", "detail": "CPU 8 核 · 執行緒上限 7 · 可用 RAM 6.8 GB · CPU 使用 22.2%(psutil)· 平行 3 路(擷取 / 驗收)· 耗時 2 秒"},
                                                                         {"step": "⑦ 啟動 VRN-2", "detail": "x · 耗時 344 秒"}, {"step": "⑪ 獨立驗證(背景 · 只讀)", "detail": "y · 耗時 289 秒"}]}
            k108 = closeout_kpi(v108d, rc108d)
            (v108d / "VRN2_VerbatimVerify_latest.json").write_text(json.dumps({"counts": {"PASS": 3, "FAIL": 1}}), encoding="utf-8")
            k108bad = closeout_kpi(v108d, rc108d)
            saved108 = jread(v108d / KPI_JSON, {}) or {}
        chk("108d v0135:⑥ 收尾 KPI —— 正確性 基本 708 / 711 · 四點 255 / 260 · 年度 11971 / 11971 · 原文核對 204 / 208 · 不符 0 → 達標(待人工 12 照列)· 有 FAIL → 未達標 · 速度 CPU 8 核 / 執行緒 7 / RAM 6.8 GB · 輸出冊 74% · ④b 2.3 倍 · 寫 KPI json",
            k108["bad"] == 0 and k108["review"] == 12 and k108["correct_verdict"] == "達標(不符 0)" and "基本資料 708 / 711 · 待人工 3" in k108["correct_text"] and "年度數據 11971 / 11971" in k108["correct_text"]
            and "原文核對 204 / 208 · 待人工 4" in k108["correct_text"] and k108["speed"]["cores"] == 8 and k108["speed"]["threads"] == 7 and k108["speed"]["ram_free_gb"] == 6.8 and k108["speed"]["parallel"] == 3
            and "輸出冊 243 秒(74%)" in k108["speed_text"] and "2.3 倍" in k108["speed_text"] and "執行緒上限已開到 核數 − 1" in k108["speed_text"] and "最慢步驟 ⑦ 啟動 VRN-2 344 / ⑪ 獨立驗證 289" in k108["speed_text"] and k108["speed"]["untimed_s"] == round(2286.87 - 635, 1)
            and "沒計時 ≥ 1652 秒" in k108["speed_text"] and closeout_kpi(v108d, {"elapsed_s": 100, "steps": [{"step": "⑦", "detail": "耗時 150 秒"}]})["speed"]["untimed_s"] == 0 and k108bad["correct_verdict"] == "未達標(不符 1)" and saved108.get("bad") == 1 and "VRN2_KPI_latest.json" in PASTE_FILES)
        with tempfile.TemporaryDirectory() as td101c:
            r101c = Path(td101c) / "VIA"
            (r101c / "VIA_Reports" / "vrn2" / "output").mkdir(parents=True)
            w101c = COMBINED_HEAD + ["%d_DILUTED_EPS_FACTSET" % y for y in (2026, 2027, 2028)] + ["%d_PER_FACTSET" % y for y in (2026, 2027, 2028)] + COMBINED_TAIL
            (r101c / "VIA_Reports" / "vrn2" / "output" / "VRN2_Combined_latest.json").write_text(json.dumps([dict({c: "1" for c in w101c}, BROKER_EN="KGI", SOURCE="報告 + TWSE/TPEX/Yahoo + 共識")]), encoding="utf-8")
            (r101c / "VIA_Reports" / "vrn2" / RECEIPT).write_text(json.dumps({"version": "ActivateVRN-2 v0178", "rc": 0, "elapsed_s": 1, "passes": [1], "steps": []}), encoding="utf-8")
            (r101c / "VIA_Reports" / "vrn2" / "consensus").mkdir()
            (r101c / "VIA_Reports" / "vrn2" / "consensus" / "VRN2_Consensus_latest.json").write_text(json.dumps({"year_n": 2026}), encoding="utf-8")
            import io as _io101
            sys.stdout = _io101.StringIO()
            try:
                rep101c = diagnose(r101c)
            finally:
                sys.stdout = sys_stdout
            f101c = {x["area"]: x for x in rep101c["findings"]}.get("Combined 冊", {})
        chk("101c v0131:Combined 最後兩欄 BROKER_EN / SOURCE(⑬a 實體欄)→ 欄序仍算正確(另記一句)· 不再被判「欄序不同」算 VRN-2",
            "欄序正確" in f101c.get("finding", "") and "最後兩欄 BROKER_EN / SOURCE" in f101c.get("finding", "") and "欄序不同" not in f101c.get("finding", ""))
        chk("101b v0131:補放鏈與清單 · BookSource / OutputStore v0103 / Workbench v0109 在自測清單 · 貼回包收 BookSource 收據",
            BOOKSOURCE_CHAIN[-1:] == ("VRN2_BookSource_v0100.py",) and STORE_CHAIN[0] == "VRN2_OutputStore_v0105.py" and ("VRN2_BookSource_v0102.py", 300) in SELFTESTS
            and ("VRN2_OutputStore_v0105.py", 300) in SELFTESTS and ("VRN2_Workbench_v0111.py", 600) in SELFTESTS and "VRN2_BookSource_latest.json" in PASTE_FILES
            and WB_MARK == 'id="wb111-tpl"' and PACKAGE == "VRN2_Closeout_v0178" and RUNTIME_ZIP == "VRN2_Runtime_v0167.zip")
        r89 = {"lamp": "YELLOW", "step": "⑥f VIA 網路工具 DENY", "detail": "VIA_NET_DENY: VIA 網路工具同意閘未開(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT · 操作員決定 · 引擎不代設 · 不換道直連) · 同意閘未開(操作員決定)"}
        o89 = owner_of(r89, {})
        o89b = owner_of({"lamp": "YELLOW", "step": "⑥f VIA 網路工具 DENY", "detail": "VIA_NET_DENY: robots 不允許 · 合規 DENY(VCGC 決定)"}, {})
        chk("89 v0125:⑥f「VIA 網路工具 DENY · 同意閘未開」列 → 人工(操作員決定 · 兩種視窗的設法 · repair 會補回共識 · 桌機 12:31 被算成 VRN-2 1 項)· 根同 ⑥f 共識(合併後整項人工)· 合規 DENY → VCGC",
            o89[0] == "人工" and "$env:VIA_NET_CONSENT" in o89[1] and "set VIA_NET_CONSENT=YES" in o89[1] and "repair" in o89[1]
            and closeout_root(dict(r89, owner="人工"), {}) == "⑥f 共識" and o89b[0] == "VCGC")
        chk("88 v0124:套件 v0178(啟動器 v0178 · runtime v0159)· ③ 自測跑管理器 v0259 · 缺項提示寫 6143 已由 v0259 補",
            PACKAGE == "VRN2_Closeout_v0178" and LAUNCHER == "ActivateVRN-2_v0178.py" and RUNTIME_ZIP == "VRN2_Runtime_v0167.zip" and RECEIPT == "VRN2_Closeout_v0178.json"
            and ("VRN_SystemManager_v0260.py", 1800) in SELFTESTS and ("VRN_SystemManager_v0259.py", 1800) not in SELFTESTS and VERSION >= "v0124"
            and "v0259" in owner_of({"lamp": "YELLOW", "step": "⑥ 完成判定 · 輸出冊(基本資料 / 年度數據 / 一標題四重點)", "detail": "缺項 1 份"}, {})[1])
        chk("86 v0122:⑤ 自動修那一列寫「擷取環境缺 requests … 交 VCGC」→ VCGC(沙盒整輪實錄被算成 VRN-2 1 項)· 沒寫擷取環境 → 照舊",
            o86[0] == "VCGC" and "via_tw_fetch" in o86[1] and o86b[0] != "VCGC")
        src82 = Path(__file__).read_text(encoding="utf-8")
        chk("82 v0121:套件照釘(v0122 起 v0178)· 貼回包收人工確認紀錄 · 只有 step_confirm 寫確認冊(流程裡不呼叫)· ⑤ ssot 補放提案冊鏈",
            PACKAGE == "VRN2_Closeout_v0178" and "VRN2_HumanConfirm.json" in PASTE_FILES and src82.count("(v2 / CONFIRM_BOOK)" + ".write_text(") == 1
            and src82.count("return step_" + "confirm(args)") == 1 and SSOT_CHAIN[0] == "VRN2_SSOT_Proposals_v0101.json" and VERSION >= "v0121")
        src64 = Path(__file__).read_text(encoding="utf-8")
        chk("64 --launcher-args 去外圍引號(PowerShell 傳進來的 \"--no-install\")· 舊資料庫問句整行先印再等輸入 · 收尾頁 json 帶每一步的燈(流程)",
            launcher_args('"--no-install"') == ["--no-install"] and launcher_args("--no-install --x") == ["--no-install", "--x"] and launcher_args("'--plan' ''") == ["--plan"] and launcher_args(None) == []
            and ("input(" + '"要整合嗎') not in src64 and "answer = input().strip().lower()" in src64 and any(x.get("step") == "⑥ 輸出缺項" for x in cj.get("steps") or []) and 'id="flow"' in html_)
    # ── v0136 財務數字驗算結果矩陣 · VRN-2 視覺規格冊 · 自動換行 · 加速器(全在暫存夾造假收據 · 不讀本機狀態)
    import io as _io136
    sys_stdout136 = sys.stdout

    def spec136(folder, ver, td_px=10.75, tamper=False, extra=None):
        co = {"font": 'Inter,"Segoe UI",sans-serif', "body_px": 12, "line_height": 1.5, "td_px": td_px, "th_px": 10.5, "small_px": 10.5}
        co.update(extra or {})
        d = {"family": VISUAL_SPEC_FAMILY, "version": ver, "style_id": "vrn2-professional-" + ver, "tokens": {"table_px": 11}, "closeout_page": co}
        d["lock"] = {"sha256": _spec_lock(d)}
        if tamper:
            d["closeout_page"]["td_px"] = 30
        (folder / ("%s_%s.json" % (VISUAL_SPEC_FAMILY, ver))).write_text(json.dumps(d), encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="vrn2-ra136-") as t136:
        t136 = Path(t136)
        r136 = t136 / "VIA"
        fake_script = t136 / "dl" / "VRN2_RoundAll_v0136.py"                   # 本檔假裝在 Downloads(VIA 樹外)→ 規格冊只從 --root 找
        (r136 / "functional modules" / "VRN").mkdir(parents=True)
        (r136 / "supportive modules").mkdir(parents=True)
        v136 = r136 / "VIA_Reports" / "vrn2"
        (v136 / "verify_independent").mkdir(parents=True)

        def wj(name, data):
            (v136 / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        (v136 / "verify_independent" / "VRN2_IndependentVerify_20990101_000000.json").write_text(json.dumps({"version": "VRN2_IndependentVerifier_v0114", "n": 11905, "summary_counts": {"PASS": 255, "OCR": 5},
                                                                                                       "fin_counts": {"ALIGNED": 10821, "PRESENT": 101, "TRANSALIGNED": 230, "SUBALIGNED": 752, "NILVAL": 1}}), encoding="utf-8")
        (v136 / "verify_independent" / "VRN2_IndependentVerify_20990101_000000.json.digest.txt").write_text(
            "[驗證摘要] VRN2_IndependentVerifier_v0114 · 平行 6 路\n基本資料 52 份 {'PASS': 708, 'OCR': 2, 'EST': 1}\n一標題四重點 52 份 {'PASS': 255, 'OCR': 5}\n"
            "年度數據 11905 筆 {'ALIGNED': 10821, 'PRESENT': 101, 'TRANSALIGNED': 230, 'SUBALIGNED': 752, 'NILVAL': 1}\n", encoding="utf-8")
        wj("VRN2_VerbatimVerify_latest.json", {"verdict": "REVIEW_OCR", "counts": {"PASS": 204, "OCR_PENDING": 4}, "rows": []})
        wj("VRN2_Completion_latest.json", {"ts": "2099-01-01T00:00:00", "items": [
            {"name": "① 結果計算驗證", "lamp": "YELLOW", "detail": "黃 1(提醒 · 不擋完成)· 綠 35"}, {"name": "③ 數字回原文搜尋", "lamp": "GREEN", "detail": "綠 48"},
            {"name": "⑥ AUDIT 新輸入", "lamp": "GRAY", "detail": "本輪無適用項目(沒有新輸入)"}, {"name": "⑦ 基本資料雙讀", "lamp": "YELLOW", "detail": "黃 6(提醒 · 不擋完成)· 綠 41"},
            {"name": "② <script>alert(1)</script>", "lamp": "GREEN", "detail": "綠 1"}, {"name": "個股四項", "lamp": "GREEN", "detail": "52 份無紅燈"},
            {"name": "輸出值驗證(第二讀取器逐值回查 · 年度數據對欄)", "lamp": "YELLOW",
             "detail": "基本資料 欄 469 · 剔除 18 | 年度數據 輸出 11268(對欄 10463 · 未定位 219 · 空值記號 586)· 剔除 593(一格多值 427 · 非數據列 78)"}]})
        wj("VRN2_HistoryAlign_latest.json", {"at": "2099-01-01T00:00:00", "lamp": "GRAY", "totals": {"checks": 512, "checks_fail": 6, "checks_unclear": 9}})
        wj(KPI_JSON, {"at": "2099-01-01T00:00:00", "correct_verdict": "未達標(不符 1)", "correct_text": "未達標(不符 1):…",
                      "correct": {"基本資料": {"ok": 708, "review": 3, "bad": 0, "total": 711}, "一標題四重點": {"ok": 255, "review": 5, "bad": 0, "total": 260},
                                  "年度數據": {"ok": 11904, "review": 0, "bad": 1, "total": 11905}, "四點原文核對": {"ok": 204, "review": 4, "bad": 0, "total": 208}}})
        wj("VRN2_FailEvidence_latest.json", {"at": "2098-10-29T20:35:43", "verifier": "VRN2_IndependentVerifier_v0111", "files": [{"file": "a.pdf", "fails": ["TITLE"]}]})
        wj(RECEIPT, {"version": "ActivateVRN-2 v0178", "rc": 2, "elapsed_s": 1, "passes": [1], "steps": [{"step": "⑪ 獨立驗證(背景 · 只讀)", "lamp": "GREEN", "detail": "ok"}]})
        res136 = [{"lamp": "GRAY", "step": "⑥ 歷史對齊", "detail": "檢驗 512(不過 6 · 口徑不明 9)", "hint": ""},
                  {"lamp": "YELLOW", "step": "⑥ 完成判定 · ① 結果計算驗證", "detail": "黃 1(提醒 · 不擋完成)· 綠 35", "hint": ""}]
        wj("VRN2_RoundAll_latest.json", {"tool": "VRN2_RoundAll v0135", "at": "2099-01-01T08:07:00", "elapsed_s": 1, "results": res136})
        vm = verify_matrix(r136, res136)
        rw = {(r["group"], r["item"]): r for r in vm["rows"]}
        g = lambda grp, item: rw.get((grp, item)) or {}  # noqa: E731
        b1, s1, f1 = g("獨立驗證 ⑪", "基本資料(每份報告的欄位)"), g("獨立驗證 ⑪", "一標題四重點"), g("獨立驗證 ⑪", "年度數據(逐筆數值)")
        chk("112 v0136 矩陣 · 獨立驗證三類綁摘要那行(基本資料 708 / 711 · 待人工 3 · 四點 255 / 260 · 年度數據 11904 / 11905 · 不符 1 → 紅)· 跟報告 json / 收尾 KPI 交叉核對相符",
            (b1.get("ok"), b1.get("total"), b1.get("review"), b1.get("bad"), b1.get("lamp")) == (708, 711, 3, 0, "YELLOW") and (s1.get("ok"), s1.get("total")) == (255, 260)
            and (f1.get("ok"), f1.get("total"), f1.get("bad"), f1.get("lamp")) == (11904, 11905, 1, "RED") and "= 報告 fin_counts" in f1.get("note", "") and "= 收尾 KPI" in f1.get("note", "")
            and "收據 ⑪ GREEN" in f1.get("note", "") and f1.get("rate") == 99.99 and f1.get("path", "").endswith(".digest.txt"))
        c1, c7, c3, c6 = g("完成判定", "① 結果計算驗證"), g("完成判定", "⑦ 基本資料雙讀"), g("完成判定", "③ 數字回原文搜尋"), g("完成判定", "⑥ AUDIT 新輸入")
        chk("112b v0136 矩陣 · 完成判定 ① 綠 35 黃 1 → 對上 35 / 36 待人工 1 黃 · ⑦ 41 / 47 · ③ 48 綠 · ⑥ 無數字 → 無適用(灰 · 不是綠)· 個股四項(不是驗算)不列",
            (c1.get("ok"), c1.get("total"), c1.get("review"), c1.get("lamp")) == (35, 36, 1, "YELLOW") and (c7.get("ok"), c7.get("total"), c7.get("review")) == (41, 47, 6)
            and (c3.get("ok"), c3.get("lamp")) == (48, "GREEN") and (c6.get("state"), c6.get("lamp")) == ("NA", "GRAY") and not any(k[1] == "個股四項" for k in rw)
            and c1.get("field") == "items[① 結果計算驗證].detail")
        ob, of = g("輸出值驗證", "基本資料 · 逐欄回查"), g("輸出值驗證", "年度數據 · 對欄")
        ha, kp = g("歷史對齊", "加減 / 乘除檢驗"), g("收尾 KPI", "正確性(四類合計)")
        vb = g("四點原文核對", "一標題四重點 · 原文一字不差")
        chk("112c v0136 矩陣 · 輸出值驗證(欄 469 · 剔除 18 | 輸出 11268 · 對欄 10463 · 未定位 219 · 空值記號 586 · 剔除 593 · 對上率 92.85%)· 歷史對齊檢驗 512(不過 6 紅 · 口徑不明 9)· 收尾 KPI 合計 · 四點原文核對 204 / 208",
            (ob.get("total"), ob.get("ok"), ob.get("other")) == (469, None, {"剔除": 18}) and (of.get("total"), of.get("ok"), of.get("other"), of.get("rate")) == (11268, 10463, {"未定位": 219, "空值記號": 586, "剔除": 593}, 92.85)
            and (ha.get("total"), ha.get("ok"), ha.get("review"), ha.get("bad"), ha.get("lamp"), ha.get("field")) == (512, 497, 9, 6, "RED", "totals.checks / checks_fail / checks_unclear")
            and (kp.get("total"), kp.get("ok"), kp.get("bad"), kp.get("lamp")) == (13084, 13071, 1, "RED") and "未達標(不符 1)" in kp.get("note", "")
            and (vb.get("ok"), vb.get("total"), vb.get("review"), vb.get("lamp")) == (204, 208, 4, "YELLOW"))
        fe, ff = g("⑪ FAIL 證據", "基本資料 FAIL 證據"), g("⑪ FAIL 證據", "年度數據 FAIL 證據")
        srcs = {s["key"]: s for s in vm["sources"]}
        chk("112d v0136 矩陣 · FAIL 證據是舊驗證器(v0111 ≠ 本輪 v0114)→ 舊證據灰(不算本輪)· 年度數據證據檔不在 → 未驗灰 · 十份來源都列(在 / 不在)· 灰的列沒有一列是綠",
            (fe.get("state"), fe.get("lamp")) == ("STALE", "GRAY") and "舊證據" in fe.get("note", "") and (ff.get("state"), ff.get("lamp")) == ("UNVERIFIED", "GRAY")
            and set(srcs) == {"roundall", "receipt", "completion", "kpi", "history", "verbatim", "independent", "digest", "failev", "finfailev"}
            and all(srcs[k]["readable"] for k in srcs if k != "finfailev") and not srcs["finfailev"]["exists"] and vm["stale"] == 1 and vm["unverified"] == 1
            and all(r["lamp"] == "GRAY" for r in vm["rows"] if r["state"] != "VERIFIED"))
        (r136 / "functional modules" / "VRN" / "keep").write_text("", encoding="utf-8")
        spec136(r136 / "functional modules" / "VRN", "v0101", td_px=11)
        spec136(r136 / "functional modules" / "VRN", "v0102", td_px=10.75)
        sp = visual_spec(r136, fake_script)
        doc136 = build_closeout(r136, res136, {"at": "2099-01-01T08:07:00", "elapsed_s": 1}, None, str(fake_script))
        page136 = Path(doc136["html"]).read_text(encoding="utf-8")
        cj136 = json.loads(Path(doc136["json"]).read_text(encoding="utf-8"))
        chk("112e v0136 收尾頁 · 驗算矩陣段(id=verify / vmatrix)在 KPI 之後 · 導覽有「驗算矩陣」· 每一列都在 · 數字是收據的(10,463 · 92.85% · 11,904)· 來源檔名 · 未驗 / 舊證據字樣 · json 帶 verify_matrix",
            'id="verify"' in page136 and 'id="vmatrix"' in page136 and '<a href="#verify">驗算矩陣</a>' in page136 and page136.index('class="kpis"') < page136.index('id="vmatrix"') < page136.index('id="flow"')
            and all(_h(r["item"]) in page136 for r in vm["rows"]) and "10,463" in page136 and "92.85%" in page136 and "11,904" in page136
            and "VRN2_HistoryAlign_latest.json" in page136 and "VRN2_Completion_latest.json" in page136 and ".digest.txt" in page136 and "未驗" in page136 and "舊證據" in page136
            and len(cj136.get("verify_matrix", {}).get("rows") or []) == len(vm["rows"]) and "<script>alert(1)" not in page136 and "&lt;script&gt;alert(1)" in page136)
        chk("112f v0136 字級從 VRN-2 視覺規格冊來:取尾版 v0102(不是 v0101)· 鎖相符才套 · <style id=vrn2-spec> 在 ra133 之後 · td 10.75px / 內文 12px / 字型照冊 · 顏色不動(規格 CSS 沒有 color)",
            sp["applied"] and sp["version"] == "v0102" and doc136["visual_spec"]["version"] == "v0102" and 'id="vrn2-spec"' in page136 and "td{font-size:10.75px}" in page136
            and "body{font-size:12px;line-height:1.5;font-family:Inter" in page136 and page136.index('id="ra133"') < page136.index('id="vrn2-spec"')
            and "color" not in spec_css(sp) and "background" not in spec_css(sp))
        chk("112g v0136 自動換行(版面修正 · 不是字級):表頭 / 格子 overflow-wrap:anywhere · 流程摘要不再截成 … · 導覽可換行 · 窄螢幕矩陣變卡片 · 字級不寫在換行 CSS 裡",
            CLOSEOUT_WRAP_CSS in page136 and "th{white-space:normal}th,td{overflow-wrap:anywhere}" in CLOSEOUT_WRAP_CSS and ".flow li span.t{white-space:normal;overflow:visible;text-overflow:clip" in CLOSEOUT_WRAP_CSS
            and ".tabs{flex-wrap:wrap" in CLOSEOUT_WRAP_CSS and "@media (max-width:900px){#vmatrix thead{display:none}" in CLOSEOUT_WRAP_CSS and "font-size" not in CLOSEOUT_WRAP_CSS)
        spec136(r136 / "functional modules" / "VRN", "v0103", tamper=True)
        sp_t = visual_spec(r136, fake_script)
        for f in (r136 / "functional modules" / "VRN").glob(VISUAL_SPEC_FAMILY + "_v*.json"):
            f.unlink()
        sp_none = visual_spec(r136, fake_script)
        spec136(r136 / "functional modules" / "VRN", "v0100")
        sp_old = visual_spec(r136, fake_script)
        spec136(r136 / "functional modules" / "VRN", "v0104", extra={"td_px": "12px;color:red", "font": "x;}body{color:red"})
        sp_inj = visual_spec(r136, fake_script)
        doc136b = build_closeout(r136, res136, {"at": "2099-01-01T08:07:00"}, None, str(fake_script))
        chk("112h v0136 規格冊被改(鎖對不上)/ 不在 / 比 v0101 舊 → 不套(照舊字級 · 黃 · 照實寫原因)· 長度 / 字型有怪字 → 那項略過(防注入)",
            not sp_t["applied"] and "鎖對不上" in sp_t["why"] and spec_css(sp_t) == "" and not sp_none["applied"] and "找不到" in sp_none["why"]
            and not sp_old["applied"] and "比 v0101 舊" in sp_old["why"] and sp_inj["applied"] and sp_inj["lamp"] == "YELLOW" and "td_px" not in sp_inj["closeout"]
            and not sp_inj["font"] and "color:red" not in spec_css(sp_inj) and "color:red" not in Path(doc136b["html"]).read_text(encoding="utf-8").split('id="vrn2-spec"', 1)[1].split("</style>", 1)[0])
        e136 = t136 / "empty"                                                  # 也是 VIA 根(find_root 才不會跑去找本機的倉)
        (e136 / "VIA_Reports" / "vrn2").mkdir(parents=True)
        (e136 / "functional modules").mkdir()
        (e136 / "supportive modules").mkdir()
        vm0 = verify_matrix(e136, [])
        html0 = render_matrix(vm0)
        need0 = {("獨立驗證 ⑪", "基本資料(每份報告的欄位)"), ("獨立驗證 ⑪", "一標題四重點"), ("獨立驗證 ⑪", "年度數據(逐筆數值)"), ("四點原文核對", "一標題四重點 · 原文一字不差"),
                 ("完成判定", "① 結果計算驗證"), ("完成判定", "⑦ 基本資料雙讀"), ("輸出值驗證", "基本資料 · 逐欄回查"), ("輸出值驗證", "年度數據 · 對欄"), ("歷史對齊", "加減 / 乘除檢驗"),
                 ("收尾 KPI", "正確性(四類合計)"), ("⑪ FAIL 證據", "基本資料 FAIL 證據"), ("⑪ FAIL 證據", "年度數據 FAIL 證據")}
        chk("112i v0136 收據全都不在 → 12 列必備列都在 · 全部 UNVERIFIED 灰(沒有一列是綠)· 數字格寫 — · 頁面寫「未驗」12 次",
            {(r["group"], r["item"]) for r in vm0["rows"]} == need0 and all(r["state"] == "UNVERIFIED" and r["lamp"] == "GRAY" for r in vm0["rows"]) and vm0["counts"]["GREEN"] == 0
            and html0.count('<span class="vm-badge">未驗</span>') == 12 and 'class="lamp l-GREEN"></span>綠</td>' not in html0)
        res_only = [{"lamp": "YELLOW", "step": "⑥ 完成判定 · ⑦ 基本資料雙讀", "detail": "黃 6(提醒 · 不擋完成)· 綠 41"},
                    {"lamp": "YELLOW", "step": "⑥ 完成判定 · 輸出值驗證(第二讀取器逐值回查 · 年度數據對欄)", "detail": "基本資料 欄 469 · 剔除 18 | 年度數據 輸出 11268(對欄 10463 · 未定位 219 · 空值記號 586)· 剔除 593"},
                    {"lamp": "GRAY", "step": "⑥ 歷史對齊", "detail": "對上 0 · 檢驗 512(不過 6 · 口徑不明 9)"}]
        vm_r = verify_matrix(e136, res_only)
        rr = {(r["group"], r["item"]): r for r in vm_r["rows"]}
        chk("112j v0136 完成判定冊 / 歷史對齊收據不在 → 用 RoundAll 結果那幾列的字(⑦ 41 / 47 · 輸出 11268 / 10463 · 檢驗 512)· 來源寫 RoundAll 結果",
            (rr[("完成判定", "⑦ 基本資料雙讀")]["ok"], rr[("完成判定", "⑦ 基本資料雙讀")]["source"]) == (41, "RoundAll 結果") and rr[("輸出值驗證", "年度數據 · 對欄")]["ok"] == 10463
            and (rr[("歷史對齊", "加減 / 乘除檢驗")]["total"], rr[("歷史對齊", "加減 / 乘除檢驗")]["bad"], rr[("歷史對齊", "加減 / 乘除檢驗")]["source"]) == (512, 6, "RoundAll 結果")
            and rr[("完成判定", "① 結果計算驗證")]["state"] == "UNVERIFIED")

        class A136:
            root = str(r136)
            no_open = True
        sys.stdout = _io136.StringIO()
        try:
            (v136 / CLOSEOUT_HTML).unlink()
            rc_ok = step_render(A136)
            out_ok = sys.stdout.getvalue()
            A136.root = str(e136)
            rc_no = step_render(A136)
        finally:
            sys.stdout = sys_stdout136
        chk("112k v0136 --render-closeout:用上一輪 VRN2_RoundAll_latest.json 重做收尾頁(含矩陣 · rc 0)· 沒有上一輪結果 → rc 1 · 收尾頁不寫 · main 認這個旗標",
            rc_ok == 0 and (v136 / CLOSEOUT_HTML).is_file() and 'id="vmatrix"' in (v136 / CLOSEOUT_HTML).read_text(encoding="utf-8") and "財務數字驗算結果矩陣" in out_ok
            and rc_no == 1 and not (e136 / "VIA_Reports" / "vrn2" / CLOSEOUT_HTML).exists() and parse_args(["--render-closeout"]).render_closeout
            and "return step_render(args)" in Path(__file__).read_text(encoding="utf-8"))
    chk("112l v0136 VIA 加速器執行時真的載到(VIA_ACCEL is not None · 匯入橋或找到 VIA 根後補載)· 第 3 行是橋標記", VIA_ACCEL is not None
        and Path(__file__).read_text(encoding="utf-8").splitlines()[2].strip() == "# [VIA:ACCEL-BRIDGE:v0111]")
    real = {v: f for v, f in spec_files(None, __file__)}
    if "v0100" in real and "v0101" in real:
        r0, r1 = (json.loads(real[v].read_text(encoding="utf-8")) for v in ("v0100", "v0101"))
        sz = lambda x: float(str(x).rstrip("px")) if isinstance(x, (int, float)) or str(x).endswith("px") else None  # noqa: E731
        chk("112m v0136 倉內 VRN-2 視覺規格冊 v0100 → v0101:兩本鎖都相符 · 收尾頁每個字級 ≤ 前版(內文 / 表格 / 表頭都小一階)· 色票逐值相同",
            _spec_lock(r0) == r0["lock"]["sha256"] and _spec_lock(r1) == r1["lock"]["sha256"]
            and all(sz(r1["closeout_page"][k]) <= sz(r0["closeout_page"][k]) for k in r1["closeout_page"] if sz(r1["closeout_page"].get(k)) is not None and sz(r0["closeout_page"].get(k)) is not None)
            and sz(r1["closeout_page"]["td_px"]) < sz(r0["closeout_page"]["td_px"]) and sz(r1["closeout_page"]["body_px"]) < sz(r0["closeout_page"]["body_px"])
            and all(r1["tokens"][k] == r0["tokens"][k] for k in r0["colour_keys"]))
    else:
        print("[INFO] 112m 倉內規格冊比對:本檔不在 VIA 樹內(找不到 v0100 / v0101)· 這項沒驗(不是過)", flush=True)
    for k, v in saved_env.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    RESULTS.clear()
    print("[%s] %s %s --selftest · %d 項 · 不過 %d" % ("PASS" if not bad else "FAIL", NAME, VERSION, len(ran), len(bad)), flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
