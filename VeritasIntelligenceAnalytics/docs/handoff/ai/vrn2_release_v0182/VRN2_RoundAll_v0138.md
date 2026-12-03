# VRN-2 一支 Python · VRN2_RoundAll_v0138.py(套件沿用 v0179)

`VRN2_RoundAll_v0138.py` 是 `../vrn2_release_v0181/VRN2_RoundAll_v0137.py` 的薄尾(v0137 · v0136 一字不改),SHA-256 `e73e73e2915a`。
同批另有共用夾的 `functional modules/VRN/VRN2_MarketFetch_v0114.py`(v0113 薄尾 · SHA-256 `63c2c7fb29eb`);v0136 本來就取共用夾最高版號,所以 RoundAll 不另釘名。

| 改了什麼 | 說明 |
|---|---|
| 收尾 KPI(VRN-REQ039) | 獨立驗證 v0114 的 `NILVAL`(原文該期間是 n.a. · 冊裡是空值記號 · 兩邊一致)算「對上」。v0137 把它算成「不符 1」。`FAIL` / `DUPKEY` 等照樣不符;`OCR` / `EST` / `OCR_PENDING` 照樣待人工 |
| ⑥e 市場擷取(VRN-REQ038) | MarketFetch v0114:結束日早於今天 − 7 天的過去報告視窗,已落盤(每檔日期齊 · 結束日前最後平日在)或帳上記過跑完 → 不再送進引擎;最新視窗(全部代號)排第一,引擎照舊對全部既存歷史重算 Yahoo 還原。`--refetch-all` = v0113 行為 |
| 為什麼逾時 | VDF 引擎 v039 只略過「每檔都在而且全部 COMPLETE」的日子;過去日的 PARTIAL / REVIEW 是終態 → 每輪重寫。兩輪重複的過去日 17 個;2026-05-13~05-20(9 檔)那跑日迴圈後又寫約 2700 秒 → 撞 1920 秒被殺;`[Errno 22]` 是被殺時寫已關管線的後果 |
| MISSING 1 | 那份是非台股報告(基本資料冊代號不是 4 碼);MarketFetch 只抓 TWSE / TPEX → 設計上不在範圍(灰),不是擷取失敗 |
| 套件 · 發行夾 | 沿用 `VRN2_Closeout_v0179.zip`(`../vrn2_release_v0181/`) |
| 前版位置 | 本檔旁 → `../vrn2_release_v0181/` → 本機 git 已抓下的 origin/分支、origin/main |
| 自測 | 10 項(含 v0137 12 項 → v0136 126 項,在子行程跑) |

主機一行(PowerShell;自己進倉、只取三支 RoundAll 與兩支 MarketFetch,不切分支;套件由 RoundAll 自己從分支取):

```powershell
cd "$HOME\OneDrive\Documents\movies-dataset"; git fetch -q origin claude/sweet-hamilton-gei01h; $d="VeritasIntelligenceAnalytics/docs/handoff/ai"; $m="VeritasIntelligenceAnalytics/functional modules/VRN"; git restore --source=FETCH_HEAD --worktree -- "$d/vrn2_release_v0180/VRN2_RoundAll_v0136.py" "$d/vrn2_release_v0181/VRN2_RoundAll_v0137.py" "$d/vrn2_release_v0182/VRN2_RoundAll_v0138.py" "$m/VRN2_MarketFetch_v0113.py" "$m/VRN2_MarketFetch_v0114.py"; python "$d/vrn2_release_v0182/VRN2_RoundAll_v0138.py"
```

跑完看三行:⑥e 訊息開頭「v0114 略過已落盤過去視窗 N」且沒有「逾時」· ⑥ 收尾 KPI「達標(不符 0)」(待人工照列)· 貼回包照舊。
第一輪若有停牌 / 連假的過去視窗,會照跑一次並記帳,第二輪起才略過。
