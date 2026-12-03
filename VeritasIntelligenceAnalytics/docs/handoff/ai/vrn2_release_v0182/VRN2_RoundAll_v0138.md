# VRN-2 一支 Python · VRN2_RoundAll_v0138.py(套件沿用 v0179)

`VRN2_RoundAll_v0138.py` 是 `../vrn2_release_v0181/VRN2_RoundAll_v0137.py` 的薄尾(v0137 · v0136 一字不改),SHA-256 `834c74a8a301`。
同批另有共用夾的 `functional modules/VRN/VRN2_MarketFetch_v0114.py`(v0113 薄尾 · SHA-256 `157cfc134b80`);v0136 本來就取共用夾最高版號,所以 RoundAll 不另釘名。

| 改了什麼 | 說明 |
|---|---|
| 收尾 KPI(VRN-REQ039) | 獨立驗證 v0114 的 `NILVAL`(原文該期間是 n.a. · 冊裡是空值記號 · 兩邊一致)算「對上」。v0137 把它算成「不符 1」。`FAIL` / `DUPKEY` 等照樣不符;`OCR` / `EST` / `OCR_PENDING` 照樣待人工 |
| ⑥e 市場擷取(VRN-REQ038) | MarketFetch v0114:結束日早於今天 − 7 天的過去報告視窗,已落盤(每檔日期齊 · 結束日前最後平日在)或帳上記過跑完 → 不再送進引擎;最新視窗(全部代號)排第一,引擎照舊對全部既存歷史重算 Yahoo 還原。`--refetch-all` = v0113 行為 |
| 為什麼逾時 | VDF 引擎 v039 只略過「每檔都在而且全部 COMPLETE」的日子;過去日的 PARTIAL / REVIEW 是終態 → 每輪重寫。兩輪重複的過去日 17 個;2026-05-13~05-20(9 檔)那跑日迴圈後又寫約 2700 秒 → 撞 1920 秒被殺;`[Errno 22]` 是被殺時寫已關管線的後果 |
| MISSING 1 | 那份是非台股報告(基本資料冊代號不是 4 碼);MarketFetch 只抓 TWSE / TPEX → 設計上不在範圍(灰),不是擷取失敗 |
| 套件 · 發行夾 | 沿用 `VRN2_Closeout_v0179.zip`(`../vrn2_release_v0181/`) |
| 前版位置 | 取比自己小的最大版:本檔旁 → 兄弟發行夾 `../vrn2_release_v*/` → 本機 git 已抓下的 origin/分支、origin/main(MarketFetch 同理,取本檔旁) |
| 自測 | 10 項(含 v0137 12 項 → v0136 126 項,在子行程跑) |

主機一行(PowerShell;自己進倉、只取三支 RoundAll 與兩支 MarketFetch,不切分支;套件由 RoundAll 自己從分支取):

```powershell
cd "$HOME\OneDrive\Documents\movies-dataset"; git fetch -q origin claude/sweet-hamilton-gei01h; $d="VeritasIntelligenceAnalytics/docs/handoff/ai"; $m="VeritasIntelligenceAnalytics/functional modules/VRN"; git restore --source=FETCH_HEAD --worktree -- "$d/vrn2_release_v0180/VRN2_RoundAll_v0136.py" "$d/vrn2_release_v0181/VRN2_RoundAll_v0137.py" "$d/vrn2_release_v0182/VRN2_RoundAll_v0138.py" "$m/VRN2_MarketFetch_v0113.py" "$m/VRN2_MarketFetch_v0114.py"; python "$d/vrn2_release_v0182/VRN2_RoundAll_v0138.py"
```

跑完看三行:⑥e 訊息開頭「v0114 略過已落盤過去視窗 N」且沒有「逾時」· ⑥ 收尾 KPI「達標(不符 0)」(待人工照列)· 貼回包照舊。
第一輪若有停牌 / 連假的過去視窗,會照跑一次並記帳,第二輪起才略過。

## 同批:財報列標對齊(VRN-REQ040 · ENG402 v0103 · 冊 VRN_FinLexicon_SSOT v0112)

主機 v0137 收據(ENG402 v0101):驗算不過 14 · 重疊不一致 237 · 沒對上 4188 列(438 種列標)· 對上 7717 / 11905。容器拿 210607 貼回的 FinancialData(11905 列)重跑 ENG402 v0102,數字一模一樣;以下都是容器重放(只看列標、子欄標頭與計數,沒看值)。

| 改了什麼 | 說明 |
|---|---|
| 冊 v0112(只增) | v0111 的 249 列一字不動;接 75 列 · 156 個別名到既有標準鍵。單位尾加 NT$百萬 · 百萬元 · NT$ mn · 元 · 次 · ($),列標前黏進的數字剝掉 |
| 子欄中文標頭 | `修正前` → previous、`共識` → consensus(以前落到 house,跟本家值同組 → 不一致)。另加 yoy · revision 兩鍵排在 change 前 |
| ENG402 v0103(v0102 薄尾) | 子欄種類照冊上的鍵順序判全部鍵 → `YoY (%)` · `調幅(%)` · `差異(%)` 分開。冊只寫原三鍵時結果跟 v0100 一樣 |
| 撤回的別名 | 加了會多出不一致或驗算不過、又沒解掉任何一組:稅後純益率 · 稅前息前折舊攤銷前淨利 · 營業淨利(損) · 股東權益總額 · FCF yld ratio · Operating expense · 尾端 ** / §(冊裡 `unmapped_v0112` 寫了理由) |

| 數字(容器重放 210607) | v0111 + v0102 | v0112 + v0102 | v0112 + v0103 |
|---|---|---|---|
| 對上 / 11905 | 7717 | 9456 | 9456 |
| 沒對上(種列標) | 4188(438) | 2449(255) | 2449(255) |
| 驗算 PASS / 不過 | 252 / 14 | 275 / 14 | 275 / 14 |
| 重疊不一致 | 237 | 181 | 102 |
| v0111 已對上的列改鍵 · 多鍵 · 冊內衝突 | — | 0 · 0 · 0 | 0 · 0 · 0 |

驗算不過 14 逐項判(倍數帶,沒印值):7 組差 ≤15%(ROE 用平均權益 · 報告內四捨五入 → 定義差)· 1 組 ×0.25(季 / 年混在同一年)· 6 組不成倍數(同鍵不同科目)。都是擷取端 / 表結構的事,冊不能安全修 → 交 VRN 擷取(VRN-REQ036 · #48)。
重疊不一致剩 102:同報告不同表 43 · 同一張表 38 · 不同報告同代號同年 21。

主機一行(ENG402;只取四支 ENG402 與三本冊,讀主機現有的 VRN2_FinancialData,開頁):

```powershell
cd "$HOME\OneDrive\Documents\movies-dataset"; git fetch -q origin claude/sweet-hamilton-gei01h; $m="VeritasIntelligenceAnalytics/functional modules/VRN"; git restore --source=FETCH_HEAD --worktree -- "$m/VRN_ENG402_FinAlignCheck_v0100.py" "$m/VRN_ENG402_FinAlignCheck_v0101.py" "$m/VRN_ENG402_FinAlignCheck_v0102.py" "$m/VRN_ENG402_FinAlignCheck_v0103.py" "$m/SSOT/VRN_FinLexicon_SSOT_v0110.json" "$m/SSOT/VRN_FinLexicon_SSOT_v0111.json" "$m/SSOT/VRN_FinLexicon_SSOT_v0112.json"; python "$m/VRN_ENG402_FinAlignCheck_v0103.py" run --open
```

跑完看一行:`[VRN_ENG402_FinAlignCheck v0103] … 冊 v0112` 的對上數 · 重疊不一致 · 驗算不過,和上表最右欄比;貼回 `VRN2_FinAlign_SchemaPack_latest.txt`(只有列標 · 鍵 · 次數)。
