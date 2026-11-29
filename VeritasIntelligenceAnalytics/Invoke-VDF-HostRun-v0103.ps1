# Invoke-VDF-HostRun-v0103.ps1 — VDF 主機一鍵(薄殼):只進環境、叫 VDF_SystemManager 尾版的 hostrun
#   取代 v0102(v0102 不刪、不改):① 預設從 main 更新(v0102 預設 claude/sweet-hamilton-gei01h 工作分支)
#   ② 一鍵也跑主動式 ETF 持股史(VDF_SystemManager v0211 起:⑤ probe --apply · ⑥ backfill · ⑦ status)。
#   更新倉 · 判斷 · 摘要 · 剪貼簿全在 Python;本檔不搬檔、不擷取、不設同意閘、不裝套件、不改其他 .ps1。
#   同意閘:⑤⑥ 要連外。要跑就在同一個視窗先自己打:$env:VIA_NET_CONSENT='YES'; $env:VIA_SCRAPE_CONSENT='YES'
#   沒開 → ⑤⑥ 略過亮黃,其餘照跑。
#   用法(任何目錄都可;PowerShell 7):
#     & "$HOME\OneDrive\Documents\movies-dataset\VeritasIntelligenceAnalytics\Invoke-VDF-HostRun-v0103.ps1"
#     ... -EtfDays 5     # ⑥ 每檔最多補 5 天(先小量試;預設 0 = 全部,自 IPO)
#     ... -NoEtf         # 不跑 ⑤⑥⑦
#     ... -Full          # vv 跑全部引擎(約 30 分鐘)
#     ... -NoUpdate      # 不更新倉
#     ... -Branch <分支> # 從別的分支更新(預設 main)
param(
    [switch]$Full,
    [switch]$NoUpdate,
    [switch]$NoEtf,
    [int]$EtfDays = 0,
    [string]$Branch = "main",
    [string]$Python = "python"
)
# ===== [VIA:PS-ACCEL:v0101] PS 25 加速器橋(B531 全樹導入;graceful 缺席零影響) =====
try {
    $VIAPSAccelProbe = $PSScriptRoot
    while ($VIAPSAccelProbe -and (Split-Path $VIAPSAccelProbe -Parent)) {
        $VIAPSAccelMod = Join-Path $VIAPSAccelProbe "supportive modules\VIA_PS_Accel_Module.ps1"
        if (Test-Path $VIAPSAccelMod) { . $VIAPSAccelMod; break }
        $VIAPSAccelProbe = Split-Path $VIAPSAccelProbe -Parent
    }
} catch { }
# ===== [VIA:PS-ACCEL:END] =====
$mgr = (Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot "functional modules\VDF") -Filter "VDF_SystemManager_v*.py" | Sort-Object Name | Select-Object -Last 1).FullName
$pyArgs = @("hostrun", "--branch", $Branch, "--etf-days", "$EtfDays")
if ($Full) { $pyArgs += "--full" }
if ($NoUpdate) { $pyArgs += "--no-update" }
if ($NoEtf) { $pyArgs += "--no-etf" }
$env:PYTHONUTF8 = "1"; $env:VIA_FROM_VDFSM = "YES"
$rc = 1
Push-Location $env:TEMP
try { & $Python $mgr @pyArgs; $rc = $LASTEXITCODE } finally { Pop-Location; Remove-Item env:VIA_FROM_VDFSM -ErrorAction SilentlyContinue }
exit $rc
