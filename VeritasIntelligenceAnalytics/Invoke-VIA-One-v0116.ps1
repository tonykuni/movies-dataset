#requires -Version 7.0
<#
Invoke-VIA-One v0116 — 一支 PS 起全部(薄殼,零業務邏輯):只叫同夾最新的 VIA_OneBoot_v*.py 一次
  v0114 只在自己所在的夾找中樞;放在 Downloads 跑、或倉還停在沒有中樞新版的舊提交(git pull 被本地帳本擋下)時就起不來
  (操作員 2026-12-02 實錄)。本版把「找倉 →(all 時)拉齊醫生 → 交給 VCGC_CommandHub 尾版」都放進 VIA_OneBoot_v0100.py,
  PS 只叫它。v0116:改叫同夾最新一版 VIA_OneBoot(v0101 起拉齊有進度條;中樞 v0128 起 all 三道同步各有進度條)。
用法:
  & "<夾>\Invoke-VIA-One-v0116.ps1" all            → 拉齊(進度條)→ 一次 YES → 環境 · VDF · VRN 三道同步(各一條進度條與百分比)
  & "<夾>\Invoke-VIA-One-v0116.ps1" all --plan     → 拉齊照跑,其餘只列、零執行
  & "<夾>\Invoke-VIA-One-v0116.ps1" <其餘動詞…>    → 同 v0114(via-vdf … · py … · start · cover · boot-update)
找倉:$env:VIA_REPO → 本夾往上 → 工作目錄往上 → 家目錄下 OneDrive\Documents\movies-dataset → Documents\movies-dataset。
python 取 $env:VIA_PY,沒設用 PATH 上的 python。取代 Invoke-VIA-One-v0115.ps1(留檔回退,不刪)。
#>
param([Parameter(ValueFromRemainingArguments = $true)][string[]]$Rest = @())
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

$VIABoot = Get-ChildItem -LiteralPath $PSScriptRoot -Filter 'VIA_OneBoot_v*.py' -File -ErrorAction Ignore | Sort-Object Name | Select-Object -Last 1
if (-not $VIABoot) { Write-Host "[via-one] 同一個資料夾要有 VIA_OneBoot_v*.py(兩個檔放一起)" -ForegroundColor Yellow; exit 3 }
& $(if ($env:VIA_PY) { $env:VIA_PY } else { 'python' }) -X utf8 $VIABoot.FullName @Rest
exit $LASTEXITCODE
