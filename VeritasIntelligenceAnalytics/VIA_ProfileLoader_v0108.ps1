#Requires -Version 7.4
# ==============================================================================
# VIA_ProfileLoader_v0108.ps1 — PS 設定檔那一支(只負責啟動 Python)+ emit 快取 · v0107 留檔回退,不刪
# 操作員 2026-12-05 主機實測:整份設定檔 1940 毫秒,其中中樞 profile --emit 1147 毫秒(每開一個 PS 都叫一次 Python)。
# 本檔只多一步:先 dot-source 中樞產生的快取檔(LocalApplicationData\VIA\profile_cache\emit_<host>_<本夾身分>.ps1;每份倉各一份);
# 快取第一行由 VCGC_CommandHub v0135 產生的過期判斷(中樞家族檔 · 長期設定 · VIA_PY)對得上才定義函式,
# 沒有 / 過期 / 壞掉 → 照 v0107 叫中樞(--cache-out 順便重生快取)。判斷全在 Python 產生的那一份,這裡不寫邏輯。
# 要強制重生:刪快取檔。要回退:設定檔改點 VIA_ProfileLoader_v0107.ps1。同意閘(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT)本檔一律不設。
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
$VIACache = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) ('VIA\profile_cache\emit_{0}_{1}.ps1' -f ($Host.Name -replace '\W', '_'), [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($PSScriptRoot.ToLowerInvariant()))).Substring(0, 12))
$global:VIAEmitStale = $true
try { . $VIACache } catch { Write-Host "[VIA] emit 快取不在或壞了($($_.Exception.GetType().Name))→ 叫中樞重生" -ForegroundColor DarkGray }
if ($global:VIAEmitStale) { Invoke-Expression ((& $VIAPy -X utf8 $VIAHub.FullName profile --emit --py $VIAPy --host $Host.Name --interactive ([Environment]::UserInteractive) --cmdline ([Environment]::GetCommandLineArgs() -join ' ') --cache-out $VIACache) -join "`n") }
