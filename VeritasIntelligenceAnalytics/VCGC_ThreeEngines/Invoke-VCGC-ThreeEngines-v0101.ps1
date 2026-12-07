#Requires -Version 7.0
# 單一區域 v0101。各 8 個本地免費套件。v0100 仍留著。
$ErrorActionPreference = "Stop"
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:VIA_FROM_VCGC = "YES"
$face = if ($args.Count -gt 0) { $args[0] } else { "three" }
Write-Host "======== 只貼黃色 ========" -ForegroundColor Yellow
& python (Join-Path $dir "VCGC_ThreeEngines_v0101.py") $face @args[1..($args.Length)]
$code = $LASTEXITCODE
Write-Host "======== 黃色到此 ========" -ForegroundColor Yellow
exit $code
