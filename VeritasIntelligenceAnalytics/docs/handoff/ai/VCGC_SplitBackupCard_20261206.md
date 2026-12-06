# VCGC 分家複製 · 備份指令卡(2026-12-06 · VCGC-REQ364)

操作員令:「上傳所有最新備份指令到 GitHub,並將 VCGC / VDF / VRN 分開移到指定位置」。
定案:**複製**最新完成的版本(倉一字不動)· 照對照表分類 · 先乾跑看清單,確認後才寫。

## 1. 分家複製(PowerShell 一行;合併到 main 之後跑)

乾跑(零寫入,印三數與各夾檔數):
```powershell
$r="$env:USERPROFILE\OneDrive\Documents\movies-dataset"; git -C $r pull --ff-only; $f=(Get-ChildItem "$r\VeritasIntelligenceAnalytics\docs\handoff\ai\VIA_SystemSplitCopy_v*.py" | Sort-Object Name | Select-Object -Last 1).FullName; if(-not $f){"缺 VIA_SystemSplitCopy:先 git -C $r switch main"}else{python $f plan}
```
逐檔清單存成檔(要看再跑):把上一行最後的 `plan` 換成 `plan --rows > "$env:TEMP\split_plan.tsv"`。
確認後寫入:把 `plan` 換成 `apply`。

| 目標夾(`<家目錄>\OneDrive\Documents\VeritasIntelligenceAnalytics\`) | 放什麼 |
|---|---|
| `00_Shared` | 加速器 · 網路工具 · SUP_MDL* · 共用冊(需求 · 交接 · 編號 · 鎖 …) |
| `01_VCGC` | registry 的 CGC_* 與 VCGC 冊 · VCGC_CommandHub · docs/handoff/ai 的 VCGC 工具 · VCGC 啟動器 |
| `02_VDF` | functional modules/VDF · VDF_FetchEngines · VDF 冊與啟動器 |
| `03_VRN` | functional modules/VRN · VRN 冊與啟動器 |
| `VIA_Reports` | 倉內 VIA_Reports(含本機產出) |
| `_archive` | 上面各家的非尾版 · `_sha` 分身 · `_superseded` 夾 |

- 只複製 git 已提交、工作樹沒改過的檔;改過沒提交的略過並點名。
- 每檔保留它在 `VeritasIntelligenceAnalytics\` 下的相對路徑。
- 同內容略過;目標已有不同內容、又不是本工具上一輪寫的 → CONFLICT,不覆寫。
- `Activate-VIA.ps1` · `sitecustomize.py` 等目標根原有檔不碰。
- VQG · VAP 與其他夾本版不動(列在「略過」)。
- 清單寫在 `VIA_Reports\system_split\SPLIT_MANIFEST_latest.json`。
- 容器乾跑(倉 1079f1d6a):應複製 17,302 · 略過 51,741。各夾:00_Shared 1,424 · 01_VCGC 433 · 02_VDF 722 · 03_VRN 1,601 · VIA_Reports 10,339 · _archive 2,783。**未在主機實跑。**

## 2. 全備份(Mode C;既有 VCGC 工具,不另做)

```powershell
$r="$env:USERPROFILE\OneDrive\Documents\movies-dataset"; $b=(Get-ChildItem "$r\VeritasIntelligenceAnalytics\docs\handoff\ai\VIA_DailyBackup_v*.py" | Sort-Object Name | Select-Object -Last 1).FullName; python $b full --keep 5
```
- G1 Graphify + 三冊 → G2 doctor → G3 工具,任一紅 = 零寫入(Fail-Closed)。
- 2026-12-06 容器實錄:G2 的假紅(envmgr ② 前版內嵌 FAIL)已由 `CGC_MDL240_EnvManager_v0102` 修掉。
- 仍擋:⑥ 覆蓋率(VDF_FetchEngines 12 檔沒有加速器橋,要 VDF 自己補;待操作員核准)· ⑩ pwsh(容器沒有;主機有)。
