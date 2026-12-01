#requires -Version 7.0
<#
Invoke-VIA-One v0114 — 一支 PS 起全部(薄殼,零業務邏輯):只進環境,叫 VCGC_CommandHub 尾版;每支被起的 .py 子行程先載加速器
  v0113 以前是 PS 內寫死十四階段;本版起所有判斷、清單、啟動都在 Python(VCGC_CommandHub v0123 起),PS 只做三件事:
  找倉內中樞尾版 → 設 VIA_FROM_VCGC / PYTHONUTF8(只在本行程,結束還原)→ 把參數原樣交給它。
用法(在倉根 VeritasIntelligenceAnalytics 夾或任何地方都可):
  & "<倉>\VeritasIntelligenceAnalytics\Invoke-VIA-One-v0114.ps1"                  → 選單(via)
  & "<…>\Invoke-VIA-One-v0114.ps1" start                                          → VCGC 啟動引擎 boot(原 Invoke-VCGC-Boot-v0100)
  & "<…>\Invoke-VIA-One-v0114.ps1" via-vdf health | via-vrn help | via-vcgc handoff check
  & "<…>\Invoke-VIA-One-v0114.ps1" py <檔.py | 家族名 | VDF|VRN|VCGC|VQG|VAP|NLP> [參數…]
  & "<…>\Invoke-VIA-One-v0114.ps1" cover [--cached]                               → 加速器覆蓋率(執行時 × 語法樹)
加速器:中樞每個動作先驗本行程載到;py / start / via-vdf … 的子行程由中樞 --accel-boot 先載加速器、驗過才跑目標,
  載不到 = 紅 rc 3 不跑(明知照跑:$env:VIA_ACCEL_REQUIRED='0',標黃)。python 取 $env:VIA_PY,沒設用 PATH 上的 python。
取代:Invoke-VCGC-Boot-v0100.ps1(= start)· Invoke-VIA-One-v0113.ps1(舊十四階段,留檔回退,不刪)。
#>
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest)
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
if (-not $VIAHub) {
    $VIARepo = Split-Path $PSScriptRoot -Parent
    Write-Host "[via-one] 找不到 VCGC_CommandHub_v*.py(倉不是最新)。先跑:git -C `"$VIARepo`" fetch origin main; git -C `"$VIARepo`" switch main; git -C `"$VIARepo`" pull" -ForegroundColor Yellow
    exit 3
}
$VIAPy = if ($env:VIA_PY) { $env:VIA_PY } else { 'python' }
if (-not (Get-Command $VIAPy -ErrorAction Ignore)) {
    Write-Host "[via-one] 找不到 python($VIAPy)。設 `$env:VIA_PY 指到 python.exe 再跑" -ForegroundColor Yellow
    exit 3
}
$VIAKeep = @{ VIA_FROM_VCGC = $env:VIA_FROM_VCGC; PYTHONUTF8 = $env:PYTHONUTF8 }
$VIARc = 1
try {
    $env:VIA_FROM_VCGC = 'YES'; $env:PYTHONUTF8 = '1'
    if ($Rest) { & $VIAPy -X utf8 $VIAHub.FullName @Rest } else { & $VIAPy -X utf8 $VIAHub.FullName }
    $VIARc = $LASTEXITCODE
} finally {
    foreach ($VIAKey in $VIAKeep.Keys) {
        if ($null -eq $VIAKeep[$VIAKey]) { Remove-Item "env:$VIAKey" -ErrorAction Ignore } else { Set-Item "env:$VIAKey" $VIAKeep[$VIAKey] }
    }
}
exit $VIARc
