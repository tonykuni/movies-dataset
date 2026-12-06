# VRN-2 一支 Python · VRN2_RoundAll_v0137.py(套件 v0179)

`VRN2_RoundAll_v0137.py` 是 `../vrn2_release_v0180/VRN2_RoundAll_v0136.py` 的薄尾(v0136 一字不改),SHA-256 `c853f364cf16`。

| 改了什麼 | 說明 |
|---|---|
| 套件 | `VRN2_Closeout_v0179.zip`(SHA-256 `83ef4fa3e78b`)· 啟動器 v0179 · runtime v0168 = v0167 的 214 個成員 + ConsensusJoin v0108 + Workbench v0112 |
| Combined 新四欄(緊接 `ADJ_CLOSE_BEFORE_REPORT`) | `CLOSE_BEFORE_REPORT` 報告日前一交易日的收盤(未還原)· `UPSIDE_REPORT` 目標價 ÷ 那個收盤 − 1(文件對照)· `REPORT_VALID_UNTIL` 有效期限 · `REPORT_VALIDITY` 有效 / 無效 / 未知 |
| 更新值照舊還原 | `TARGET_PRICE(ADJ)` · `ADJ_CLOSE` · `UPSIDE_ADJ` · `UPSIDE_PCT(ADJ)` 不動 |
| 有效期限 | 報告日 + 2 個月 與 下一個台股財報法定期限(3/31 年報 · 5/15 Q1 · 8/14 Q2 · 11/14 Q3)取早;非台股只看 2 個月;每輪重判,原因寫進 `STATUS`。公佈日是法定期限推定(VDF 沒有實際公告日)|
| 工作台 | 四欄雙語表頭(Workbench v0112);不加 CSS、不改顏色 |
| 自動修 | Combined 第一列沒有四欄,或標「有效」的列已過期限 → 排 `combined`(ConsensusJoin v0108 重組)→ ⑬a / ⑬ 增量庫 / Workbench 重渲染 |
| 前版位置 | 本檔旁 → `../vrn2_release_v0180/` → 本機 git 已抓下的 origin/分支、origin/main |
| 自測 | 12 項(含 v0136 的 126 項,在子行程跑) |

主機一行(PowerShell;自己進倉、只取兩支 RoundAll,不切分支;套件由 RoundAll 自己從分支取):

```powershell
cd "$HOME\OneDrive\Documents\movies-dataset"; git fetch -q origin claude/sweet-hamilton-gei01h; $d="VeritasIntelligenceAnalytics/docs/handoff/ai"; git restore --source=FETCH_HEAD --worktree -- "$d/vrn2_release_v0180/VRN2_RoundAll_v0136.py" "$d/vrn2_release_v0181/VRN2_RoundAll_v0137.py"; python "$d/vrn2_release_v0181/VRN2_RoundAll_v0137.py"
```
