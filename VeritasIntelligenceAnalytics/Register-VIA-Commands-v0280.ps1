# CELERITAS-TEMPLATE-JOIN v1 (library: dot-sourced by its caller, the caller's template covers it; R30)
# ===== [VIA:PS-TEMPLATE:v0101-lib] no code here on purpose: running Start here would change the caller's session =====
# Register-VIA-Commands-v0280.ps1 — 2026-12-03:退役重複短令 · 多步編排短令併入 launch(VCGC-REQ337;v0279 以前一字不動)
#   操作員令(2026-12-03)「授權改 .ps1,退役重複短令併入 launch」。對位來源:VIA_ShortCommand_PyRoute_SSOT v0101(CGC_MDL102 v0102 routes)。
#   ① 退役 8 支重複短令(本體原本只有「另一支短令 [固定字] @args」一句 = 同一件事兩種打法):
#      名字保留成一行轉呼叫 + 一行提示正名(337 個檔還寫著 via-env 等舊名;硬刪會變死路,待裁定 2 只准刪沒人用的)。
#        via-env → via-envgov · via-tw-backfill → via-price · via-unique-check → via-central status
#        via-vapval → via-closeout vap · via-vrnval → via-closeout vrn · via-vdfui → via-famui vdf · via-vrnui → via-famui vrn
#        via-deadends → via-entry deadends
#      via-busui 不在此列:本體會先檢查頁在不在,不是單純轉呼叫。
#   ② 併入 launch 7 支:via-all · via-allgreen · via-allinone · via-oneshot · via-go · via-mobile · via-autorun
#      → 一行轉呼叫 CGC_SystemManager 尾版 launch --legacy <名>(v0129 起;邏輯、日誌、收據都在 Python)。
#      via-pipeline 不併(VDF 族群管線 = VDF 業務,交 VDF_SystemManager)。
#   退回前版:把本檔改名或移走,尾版就回到 v0279(舊的 .ps1 與舊定義都還在,沒刪)。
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
. (Join-Path $PSScriptRoot "Register-VIA-Commands-v0279.ps1")
$global:VIARegisterPath = $MyInvocation.MyCommand.Path

function global:Write-VIARetired([string]$Name, [string]$To) {
    Write-Host ("  [退役] {0} → 請改用 {1}(舊名保留一行轉呼叫;VCGC-REQ337)" -f $Name, $To) -ForegroundColor DarkYellow
}

function global:Invoke-VIALaunchLegacy([string]$Name, $Rest) {
    $eng = Get-VIANewest "$VIA\supportive modules\registry" "CGC_SystemManager_v*.py"
    if (-not $eng) { Write-Host "  [$Name] ABSENT:supportive modules\registry\CGC_SystemManager_v*.py 不在這棵樹" -ForegroundColor Yellow; $global:LASTEXITCODE = 2; return }
    $a = ConvertTo-VIACleanArgs $Rest
    $env:VIA_FROM_VCGC = "YES"
    Invoke-VIAPython -TimeoutSec (Get-VIALongCap) $eng "launch" "--legacy" $Name $a
}

# ① 退役的重複短令(一行轉呼叫)
function global:via-env { Write-VIARetired 'via-env' 'via-envgov'; via-envgov @args }
function global:via-tw-backfill { Write-VIARetired 'via-tw-backfill' 'via-price'; via-price @args }
function global:via-unique-check { Write-VIARetired 'via-unique-check' 'via-central status'; via-central status @args }
function global:via-vapval { Write-VIARetired 'via-vapval' 'via-closeout vap'; via-closeout vap @args }
function global:via-vrnval { Write-VIARetired 'via-vrnval' 'via-closeout vrn'; via-closeout vrn @args }
function global:via-vdfui { Write-VIARetired 'via-vdfui' 'via-famui vdf'; via-famui vdf @args }
function global:via-vrnui { Write-VIARetired 'via-vrnui' 'via-famui vrn'; via-famui vrn @args }
function global:via-deadends { Write-VIARetired 'via-deadends' 'via-entry deadends'; via-entry deadends @args }

# ② 併入 launch 的多步編排短令(launch --legacy list 看清單)
function global:via-all { Invoke-VIALaunchLegacy 'via-all' $args }
function global:via-allgreen { Invoke-VIALaunchLegacy 'via-allgreen' $args }
function global:via-allinone { Invoke-VIALaunchLegacy 'via-allinone' $args }
function global:via-oneshot { Invoke-VIALaunchLegacy 'via-oneshot' $args }
function global:via-go { Invoke-VIALaunchLegacy 'via-go' $args }
function global:via-mobile { Invoke-VIALaunchLegacy 'via-mobile' $args }
function global:via-autorun { Invoke-VIALaunchLegacy 'via-autorun' $args }
