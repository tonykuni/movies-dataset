# CELERITAS-TEMPLATE-JOIN v1
#Requires -Version 7.0
# VCGC 三個工具：Markdown CGC_MDL286、NLP CGC_MDL287、Layout CGC_MDL288。
# 功能在 SUP_MDL866 尾版。不代裝、不連網。
# ===== [VIA:PS-ACCEL:v0101] PS 25 加速器橋 =====
try {
    $VIAPSAccelProbe = $PSScriptRoot
    while ($VIAPSAccelProbe -and (Split-Path $VIAPSAccelProbe -Parent)) {
        $VIAPSAccelMod = Join-Path $VIAPSAccelProbe "supportive modules\VIA_PS_Accel_Module.ps1"
        if (Test-Path $VIAPSAccelMod) { . $VIAPSAccelMod; break }
        $VIAPSAccelProbe = Split-Path $VIAPSAccelProbe -Parent
    }
} catch { }
# ===== [VIA:PS-ACCEL:END] =====
$ErrorActionPreference = "Stop"
$via = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:VIA_FROM_VCGC = "YES"
$reg = Join-Path $via "supportive modules\registry"
$face = if ($args.Count -gt 0) { $args[0] } else { "three" }
$map = @{
    "markdown" = "CGC_MDL286_MarkdownEngine_v0100.py"
    "nlp"      = "CGC_MDL287_NlpEngine_v0100.py"
    "layout"   = "CGC_MDL288_LayoutEngine_v0100.py"
    "three"    = "CGC_MDL286_MarkdownEngine_v0100.py"
}
if ($face -eq "three") {
    foreach ($name in @("CGC_MDL286_MarkdownEngine_v0100.py", "CGC_MDL287_NlpEngine_v0100.py", "CGC_MDL288_LayoutEngine_v0100.py")) {
        Write-Host "======== 只貼黃色 ========" -ForegroundColor Yellow
        & python (Join-Path $reg $name) @args[1..($args.Length)]
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Write-Host "======== 黃色到此 ========" -ForegroundColor Yellow
    }
    exit 0
}
if (-not $map.ContainsKey($face)) {
    Write-Host "用法: markdown | nlp | layout | three"
    exit 2
}
Write-Host "======== 只貼黃色 ========" -ForegroundColor Yellow
& python (Join-Path $reg $map[$face]) @args[1..($args.Length)]
$code = $LASTEXITCODE
Write-Host "======== 黃色到此 ========" -ForegroundColor Yellow
exit $code
