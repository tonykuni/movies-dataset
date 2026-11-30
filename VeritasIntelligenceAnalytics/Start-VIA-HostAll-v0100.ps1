#Requires -Version 7.0
# Start-VIA-HostAll-v0100.ps1 — VIA 主機一支 PS(VCGC-REQ306;薄殼):只定位倉根、叫一個 Python 動詞
#   VIA_FastRun 尾版 --set host5:五道並行 ① doctor ② envgov(安裝計畫乾跑)③ delta ④ toolmap ⑤ boots(8 段單獨冷啟動)
#   → ① ② 都綠且防九頭龍綠才逐段備份(倉外 · 每段 5 份)→ 摘要 HOST5_latest.txt(剪貼簿)· --open 開工具地圖。
#   所有判斷 · 並行 · 閘 · 備份都在 Python;本檔不搬檔、不擷取、不設同意閘、不裝套件、不改其他 .ps1、不碰 git。
#   用法(PowerShell 7;先同步倉再叫本檔):
#     pwsh -NoProfile -File "$HOME\OneDrive\Documents\movies-dataset\VeritasIntelligenceAnalytics\Start-VIA-HostAll-v0100.ps1"
#     ... -NoOpen        # 不開工具地圖頁
#     ... -Timeout 1800  # 每道上限秒數
#     ... -Python python # 指定直譯器
param(
    [switch]$NoOpen,
    [int]$Timeout = 1800,
    [string]$Python = "python"
)
# CELERITAS-TEMPLATE-JOIN v1 (no-wrap join, L103-3; batch R16-9; PS 5.1 runs unchanged, only PS7 loads the template)
# ===== [VIA:PS-TEMPLATE:v0101] Celeritas PS7 template: this process only, restore on exit, skip when absent, param() untouched =====
$VIACelTplOwn = $false
if ($PSVersionTable.PSVersion.Major -ge 7) {
    try {
        $VIACelTplFile = $null
        $VIACelTplProbe = $PSScriptRoot
        while ($VIACelTplProbe) {
            $VIACelTplTry = Join-Path $VIACelTplProbe 'supportive modules\ps7\VeritasCeleritas.PS7.ps1'
            if (Test-Path -LiteralPath $VIACelTplTry) { $VIACelTplFile = $VIACelTplTry; break }
            $VIACelTplUp = Split-Path $VIACelTplProbe -Parent
            if ((-not $VIACelTplUp) -or ($VIACelTplUp -eq $VIACelTplProbe)) { break }
            $VIACelTplProbe = $VIACelTplUp
        }
        if ($VIACelTplFile -and (-not (Get-Command Restore-CeleritasPS7 -ErrorAction Ignore))) {
            $VIACelTplKeep = @{}
            foreach ($VIACelTplName in 'RestoreOnly', 'Report', 'Body') {
                $VIACelTplVar = Get-Variable -Name $VIACelTplName -Scope 0 -ErrorAction Ignore
                if ($VIACelTplVar) { $VIACelTplKeep[$VIACelTplName] = $VIACelTplVar.Value }
            }
            try { $null = . $VIACelTplFile -RestoreOnly }
            finally {
                Set-StrictMode -Off
                foreach ($VIACelTplName in 'RestoreOnly', 'Report', 'Body') {
                    Remove-Variable -Name $VIACelTplName -Scope 0 -Force -ErrorAction Ignore
                    if ($VIACelTplKeep.ContainsKey($VIACelTplName)) { Set-Variable -Name $VIACelTplName -Value $VIACelTplKeep[$VIACelTplName] -Scope 0 }
                }
            }
            if (Get-Command Start-CeleritasPS7 -ErrorAction Ignore) {
                if (-not (Get-EventSubscriber -Force -ErrorAction Ignore | Where-Object { $_.SourceIdentifier -eq 'PowerShell.Exiting' })) {
                    $null = Register-EngineEvent -SourceIdentifier PowerShell.Exiting -SupportEvent -Action { try { Restore-CeleritasPS7 } catch { } }
                }
                [void](Start-CeleritasPS7)
                $VIACelTplOwn = $true
            }
        }
    } catch { }
}
# ===== [VIA:PS-TEMPLATE:END] =====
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
$runner = Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot "docs\handoff\ai") -Filter "VIA_FastRun_v*.py" | Sort-Object Name | Select-Object -Last 1
if (-not $runner) { Write-Host "[VIA] 找不到 VIA_FastRun:先 git fetch origin; git merge --ff-only origin/main"; exit 3 }
$pyArgs = @($runner.FullName, "--set", "host5", "--timeout", "$Timeout")
if (-not $NoOpen) { $pyArgs += "--open" }
$env:PYTHONUTF8 = "1"
$rc = 1
Push-Location (Split-Path -Parent $PSScriptRoot)
try { & $Python @pyArgs; $rc = $LASTEXITCODE } finally { Pop-Location }
exit $rc
