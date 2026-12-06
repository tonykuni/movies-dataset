#Requires -Version 7.4
# ==============================================================================
# VIA_ProfileLoader_v0107.ps1 — PS 設定檔那一支(只負責啟動 Python)· v0106 留檔回退,不刪
# 操作員 2026-12-01:「All functions should be embedded in PY codes … The only function for PS code you just to activate PY codes」
# v0106 在 PS 裡做的事(指令清單快取 · 舊短令要不要蓋 · VIA_ROOT / VIA_CODE_ROOT / FRED 搬動 · via-gov 選擇題 · 要不要自動開主控台)
# 全搬進 VCGC_CommandHub v0124(動詞 profile --emit · gov)。本檔只做:
#   ① 找中樞(本檔同夾的 VCGC_CommandHub 尾版;找不到就印 git pull 那一行)
#   ② 執行中樞印出來的函式定義(每個 via-* 都轉回 Python;互動式主控台才在最後叫 via)
# 直接跑某個動詞(v0106 的 -File … gov plan)改用唯一的啟動 PS:Invoke-VIA-One-v0114.ps1 gov plan(同一件事只一種打法)。
# 中樞出錯 → 印一行改用 v0106 的指令,不讓 PS 開不起來。同意閘(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT)本檔一律不設。
# ==============================================================================
param()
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

# ===== [VIA:PS-ACCEL:v0100] PS 20 加速器橋(批255 全樹導入;graceful 缺席零影響) =====
try {
    $VIAPSAccelProbe = $PSScriptRoot
    while ($VIAPSAccelProbe -and (Split-Path $VIAPSAccelProbe -Parent)) {
        $VIAPSAccelMod = Join-Path $VIAPSAccelProbe "supportive modules\VIA_PS_Accel_Module.ps1"
        if (Test-Path $VIAPSAccelMod) { . $VIAPSAccelMod; break }
        $VIAPSAccelProbe = Split-Path $VIAPSAccelProbe -Parent
    }
} catch { }
# ===== [VIA:PS-ACCEL:END] =====

$VIAHub = Get-ChildItem -LiteralPath $PSScriptRoot -Filter 'VCGC_CommandHub_v*.py' -File -ErrorAction Ignore | Sort-Object Name | Select-Object -Last 1
if (-not $VIAHub) { Write-Host "[VIA] 找不到 VCGC_CommandHub_v*.py:先跑 git -C `"$(Split-Path $PSScriptRoot -Parent)`" pull --ff-only origin main" -ForegroundColor Yellow; return }
$VIAPy = if ($env:VIA_PY) { $env:VIA_PY } else { 'python' }
try { Invoke-Expression ((& $VIAPy -X utf8 $VIAHub.FullName profile --emit --py $VIAPy --host $Host.Name --interactive ([Environment]::UserInteractive) --cmdline ([Environment]::GetCommandLineArgs() -join ' ')) -join "`n") }
catch { Write-Host "[VIA] 中樞 profile 失敗:$_ · 改用舊版:. `"$(Join-Path $PSScriptRoot 'VIA_ProfileLoader_v0106.ps1')`"" -ForegroundColor Yellow }
