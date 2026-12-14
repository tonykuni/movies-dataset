#requires -Version 7
param(
    [string]$Repo = "$HOME\OneDrive\Documents\movies-dataset",
    [string]$Python = "$HOME\envs\via_core_312\Scripts\python.exe",
    [switch]$Review
)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "找不到指定的 Python：$Python" }
$entry = Join-Path $PSScriptRoot 'VIA_AccelNet.py'
& $Python -X utf8 $entry verify
if ($LASTEXITCODE -ne 0) { throw '引擎測試失敗，請查看上一行原因' }
& $Python -X utf8 $entry native $Repo
if ($LASTEXITCODE -ne 0) { throw '本機版本鎖冊或原生運算驗收失敗' }
if ($Review) {
    & $Python -X utf8 $entry review
    if ($LASTEXITCODE -ne 0) { throw '局部圖、記憶或路由有未就緒項，請查看 JSON' }
}
