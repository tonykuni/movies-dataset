#requires -Version 7.0
param(
    [string]$ProfilePath = '',
    [string]$WorkRoot    = 'C:\VeritasIntelligenceAnalytics\CGE\Console',
    [switch]$DryRun,
    [switch]$NoBrowser
)

# ============================================================
# VIA Profile Doctor v0100
# 修 $PROFILE 三件事：
#   ① 不存在的指令 Set-PsFzfSetHistoryProvider  ->  Set-PsFzfOption（PSFzf 真正匯出的）
#   ② Get-Module -ListAvailable 只檢查不匯入，且會掃全部模組路徑（慢）-> Import-Module
#   ③ 整段重複貼上的區塊（同一段出現在 line 20 與 line 54）-> 後者註解掉
# 治理：只增不減。重複區塊是「註解」不是刪除，原檔先備份，附 rollback。
# 另外量測每個 Import-Module / init 的耗時，找出 6.5 秒花在哪。
# 執行：pwsh -NoProfile -ExecutionPolicy Bypass -File "<this file>"
# ============================================================

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Script:Stamp = (Get-Date).ToString('yyyyMMdd_HHmmss')
$Script:Log   = [System.Collections.Generic.List[string]]::new()

function Write-Utf8NoBom {
    param([string]$Path, [string]$Text)
    $dir = Split-Path -Path $Path -Parent
    if ($dir -and -not (Test-Path -LiteralPath $dir)) { New-Item -Path $dir -ItemType Directory -Force | Out-Null }
    [System.IO.File]::WriteAllText($Path, $Text, [System.Text.UTF8Encoding]::new($false))
}

function Write-Stage {
    param([string]$Message, [int]$Percent = 0, [string]$Level = 'INFO')
    $line = '[' + (Get-Date).ToString('HH:mm:ss') + '][' + $Level + '] ' + $Message
    $Script:Log.Add($line)
    $color = 'Gray'
    if ($Level -eq 'OK')   { $color = 'Green' }
    if ($Level -eq 'WARN') { $color = 'Yellow' }
    if ($Level -eq 'FAIL') { $color = 'Red' }
    Write-Host $line -ForegroundColor $color
    Write-Progress -Activity 'VIA Profile Doctor v0100' -Status $Message -PercentComplete ([math]::Min(100, [math]::Max(0, $Percent)))
}

function ConvertTo-HtmlText {
    param([string]$Text)
    if ($null -eq $Text) { return '' }
    return $Text.Replace('&', '&amp;').Replace('<', '&lt;').Replace('>', '&gt;').Replace('"', '&quot;')
}

foreach ($sub in @('out', 'plans', '_backup')) {
    $target = Join-Path $WorkRoot $sub
    if (-not (Test-Path -LiteralPath $target)) { New-Item -Path $target -ItemType Directory -Force | Out-Null }
}

if (-not $ProfilePath) { $ProfilePath = $PROFILE.CurrentUserCurrentHost }
Write-Stage -Message ('Profile: ' + $ProfilePath) -Percent 3 -Level 'OK'
if (-not (Test-Path -LiteralPath $ProfilePath)) {
    Write-Stage -Message 'Profile 不存在，結束' -Percent 100 -Level 'FAIL'
    return
}

$BackupPath = Join-Path $WorkRoot ('_backup\profile_' + $Script:Stamp + '.ps1')
$HtmlPath   = Join-Path $WorkRoot ('out\VIA_Profile_Doctor_' + $Script:Stamp + '.html')
$RollbackPs = Join-Path $WorkRoot ('plans\rollback_profile_' + $Script:Stamp + '.ps1')

$originalText = Get-Content -LiteralPath $ProfilePath -Raw -Encoding UTF8
Copy-Item -LiteralPath $ProfilePath -Destination $BackupPath -Force
Write-Stage -Message ('Backup: ' + $BackupPath) -Percent 6 -Level 'OK'

$lines   = @($originalText -split "`r?`n")
$fixes   = [System.Collections.Generic.List[object]]::new()

# ---- pass A : find duplicated blocks in the ORIGINAL text ----------------
# 已經被 Doctor 處理過的 profile 不再重複掃重複區塊（避免每跑一次就多註解一段）
$alreadyDoctored = ($originalText -match '\[VIA-(FIX|DUP) ')
if ($alreadyDoctored) { Write-Stage -Message '偵測到先前的 VIA 標記，本輪只修指令不再標重複區塊' -Percent 10 -Level 'WARN' }
$codeIdx = [System.Collections.Generic.List[int]]::new()
for ($i = 0; $i -lt $lines.Count; $i++) {
    $trimmed = $lines[$i].Trim()
    if (-not $trimmed) { continue }
    if ($trimmed.StartsWith('#')) { continue }
    $codeIdx.Add($i)
}
$window = 3
$seenBlocks = @{}
$dupSet = @{}
$scanLimit = $codeIdx.Count - $window
if ($alreadyDoctored) { $scanLimit = -1 }
for ($j = 0; $j -le $scanLimit; $j++) {
    $chunkLines = @()
    for ($k = 0; $k -lt $window; $k++) { $chunkLines += $lines[$codeIdx[$j + $k]].Trim() }
    $chunk = ($chunkLines -join '|')
    if ($seenBlocks.ContainsKey($chunk)) {
        $already = $false
        for ($k = 0; $k -lt $window; $k++) { if ($dupSet.ContainsKey($codeIdx[$j + $k])) { $already = $true } }
        if ($already) { continue }
        for ($k = 0; $k -lt $window; $k++) { $dupSet[$codeIdx[$j + $k]] = $true }
        $fixes.Add([pscustomobject]@{
            kind = 'DUPLICATE_BLOCK'; line = ($codeIdx[$j] + 1); before = $chunkLines[0]
            after = ($window.ToString() + ' 行註解'); note = ('與第 ' + $seenBlocks[$chunk] + ' 行起的區塊完全相同')
        })
        $j = $j + $window - 1
        continue
    }
    $seenBlocks[$chunk] = ($codeIdx[$j] + 1)
}

# ---- pass B : rewrite (dup -> comment, bogus cmdlet -> real PSFzf call) ---
$fzfBlock = @(
    "if (Get-Module -ListAvailable -Name PSFzf) {"
    "    Import-Module PSFzf -ErrorAction SilentlyContinue"
    "    if (Get-Command Set-PsFzfOption -ErrorAction SilentlyContinue) {"
    "        Set-PsFzfOption -PSReadlineChordProvider 'Ctrl+t' -PSReadlineChordReverseHistory 'Ctrl+r'"
    "    }"
    "}"
)
$fzfPatched = $false
$final = [System.Collections.Generic.List[string]]::new()
for ($i = 0; $i -lt $lines.Count; $i++) {
    $line = $lines[$i]
    if ($dupSet.ContainsKey($i)) {
        $final.Add('# [VIA-DUP ' + $Script:Stamp + '] ' + $line)
        continue
    }
    if ($line.Trim().StartsWith('#')) { $final.Add($line); continue }
    if ($line -match 'Set-PsFzfSetHistoryProvider') {
        if (-not $fzfPatched) {
            $fixes.Add([pscustomobject]@{
                kind = 'BROKEN_CMDLET'; line = ($i + 1); before = $line.Trim()
                after = 'Import-Module PSFzf + Set-PsFzfOption -PSReadlineChordProvider/-PSReadlineChordReverseHistory'
                note = 'PSFzf 沒有匯出 Set-PsFzfSetHistoryProvider；且原本只檢查不 Import，即使名字對也找不到指令'
            })
            $final.Add('# [VIA-FIX ' + $Script:Stamp + '] 原行：' + $line.Trim())
            foreach ($fb in $fzfBlock) { $final.Add($fb) }
            $fzfPatched = $true
        } else {
            $fixes.Add([pscustomobject]@{
                kind = 'DUPLICATE'; line = ($i + 1); before = $line.Trim()
                after = '整行註解'; note = 'PSFzf 設定重複出現，保留第一次'
            })
            $final.Add('# [VIA-DUP ' + $Script:Stamp + '] ' + $line)
        }
        continue
    }
    $final.Add($line)
}

$newText = ($final -join "`r`n")
$changed = ($newText -ne $originalText)
Write-Stage -Message ($fixes.Count.ToString() + ' fixes staged') -Percent 20 -Level $(if ($fixes.Count -gt 0) { 'OK' } else { 'WARN' })

# ---- syntax check the repaired profile before writing --------------------
$tokens = $null
$errs   = $null
$null = [System.Management.Automation.Language.Parser]::ParseInput($newText, [ref]$tokens, [ref]$errs)
$parseOk = ($null -eq $errs -or $errs.Count -eq 0)
if (-not $parseOk) {
    Write-Stage -Message ('修好的 profile 語法有問題，放棄寫入：' + $errs[0].Message) -Percent 100 -Level 'FAIL'
    return
}
Write-Stage -Message 'Repaired profile parses clean' -Percent 25 -Level 'OK'

if ($changed -and -not $DryRun) {
    Write-Utf8NoBom -Path $ProfilePath -Text $newText
    Write-Stage -Message 'Profile written' -Percent 30 -Level 'OK'
} elseif ($DryRun) {
    Write-Stage -Message 'DRY-RUN：未寫入 profile' -Percent 30 -Level 'WARN'
} else {
    Write-Stage -Message '沒有需要修改的地方' -Percent 30 -Level 'OK'
}

$rb = @(
    '#requires -Version 7.0'
    'param([switch]$Commit)'
    ('# Rollback profile to the state before VIA Profile Doctor run ' + $Script:Stamp)
    '$ErrorActionPreference = ''Stop'''
    ('$From = ''' + $BackupPath.Replace("'", "''") + '''')
    ('$To = ''' + $ProfilePath.Replace("'", "''") + '''')
    'if (-not $Commit) { Write-Host ("[DRY] restore " + $To) -ForegroundColor Yellow; return }'
    'Copy-Item -LiteralPath $From -Destination $To -Force'
    'Write-Host ("[RESTORED] " + $To) -ForegroundColor Green'
)
Write-Utf8NoBom -Path $RollbackPs -Text (($rb -join "`n") + "`n")

# ---- timing : where do the milliseconds go? ------------------------------
Write-Stage -Message 'Measuring startup cost' -Percent 40

$modules = [System.Collections.Generic.List[string]]::new()
foreach ($token in $tokens) {
    if ($token.Kind -ne 'Identifier' -and $token.Kind -ne 'Generic') { continue }
}
foreach ($m in [regex]::Matches($newText, '(?im)Import-Module\s+(?:-Name\s+)?[''"]?([A-Za-z0-9_.-]+)[''"]?')) {
    $name = $m.Groups[1].Value
    if ($name -and -not $modules.Contains($name)) { $modules.Add($name) }
}
foreach ($known in @('PSReadLine', 'Terminal-Icons', 'PSFzf', 'posh-git', 'z')) {
    if ($newText -match [regex]::Escape($known) -and -not $modules.Contains($known)) { $modules.Add($known) }
}

$timings = [System.Collections.Generic.List[object]]::new()
$pwshExe = (Get-Process -Id $PID).Path
if (-not $pwshExe) { $pwshExe = 'pwsh' }

foreach ($name in $modules) {
    $probe = '$sw=[System.Diagnostics.Stopwatch]::StartNew(); try { Import-Module ' + $name + ' -ErrorAction Stop; $st="OK" } catch { $st="FAIL" }; $sw.Stop(); Write-Host ("' + $name + '|" + $st + "|" + $sw.ElapsedMilliseconds)'
    try {
        $raw = & $pwshExe -NoProfile -NonInteractive -Command $probe 2>$null
        $parts = ([string]$raw).Trim() -split '\|'
        if ($parts.Count -ge 3) {
            $timings.Add([pscustomobject]@{ item = $parts[0]; status = $parts[1]; ms = [int]$parts[2] })
        }
    } catch {
        $timings.Add([pscustomobject]@{ item = $name; status = 'PROBE_FAIL'; ms = 0 })
    }
}

# oh-my-posh / zoxide init cost
foreach ($tool in @('oh-my-posh', 'zoxide')) {
    if ($newText -notmatch [regex]::Escape($tool)) { continue }
    $cmd = Get-Command $tool -ErrorAction SilentlyContinue
    if ($null -eq $cmd) {
        $timings.Add([pscustomobject]@{ item = $tool; status = 'NOT_INSTALLED'; ms = 0 })
        continue
    }
    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    try { $null = & $cmd.Source 'init' 'pwsh' 2>$null } catch { }
    $sw.Stop()
    $timings.Add([pscustomobject]@{ item = ($tool + ' init'); status = 'OK'; ms = [int]$sw.ElapsedMilliseconds })
}

# total profile load, measured in a child process
$sw = [System.Diagnostics.Stopwatch]::StartNew()
try { $null = & $pwshExe -NoLogo -NonInteractive -Command 'exit' 2>$null } catch { }
$sw.Stop()
$withProfileMs = [int]$sw.ElapsedMilliseconds
$sw = [System.Diagnostics.Stopwatch]::StartNew()
try { $null = & $pwshExe -NoProfile -NoLogo -NonInteractive -Command 'exit' 2>$null } catch { }
$sw.Stop()
$baselineMs = [int]$sw.ElapsedMilliseconds
$profileCost = $withProfileMs - $baselineMs
Write-Stage -Message ('Startup: with profile ' + $withProfileMs + 'ms, baseline ' + $baselineMs + 'ms, profile cost ~' + $profileCost + 'ms') -Percent 80 -Level 'OK'

$slow = @($timings | Sort-Object -Property @{ e = 'ms'; desc = $true } | Select-Object -First 1)
$slowNote = ''
if ($slow.Count -gt 0) { $slowNote = $slow[0].item + ' 是最慢的一項 (' + $slow[0].ms + 'ms)' }

# ---- HTML ----------------------------------------------------------------
function New-Rows {
    param([object[]]$Items, [string[]]$Fields, [string]$StatusField = '')
    $sb = [System.Text.StringBuilder]::new()
    $count = 0
    foreach ($item in $Items) {
        $count++
        $null = $sb.Append('<tr>')
        foreach ($field in $Fields) {
            $value = ''
            if ($item.PSObject.Properties.Name -contains $field) { $value = [string]$item.$field }
            $cls = ''
            if ($StatusField -and $field -eq $StatusField) {
                if ($value -match 'OK') { $cls = " class='ok'" }
                elseif ($value -match 'FAIL|BROKEN') { $cls = " class='fail'" }
                elseif ($value -match 'DUP|NOT_INSTALLED') { $cls = " class='warn'" }
            }
            $null = $sb.Append('<td' + $cls + '>' + (ConvertTo-HtmlText -Text $value) + '</td>')
        }
        $null = $sb.Append('</tr>')
    }
    if ($count -eq 0) { $null = $sb.Append("<tr><td colspan='" + $Fields.Count + "' class='muted'>—— 無 ——</td></tr>") }
    return $sb.ToString()
}

$fixRowsHtml  = New-Rows -Items @($fixes) -Fields @('kind','line','before','after','note') -StatusField 'kind'
$timeRowsHtml = New-Rows -Items @($timings | Sort-Object -Property @{ e = 'ms'; desc = $true }) -Fields @('item','status','ms') -StatusField 'status'
$logText      = ConvertTo-HtmlText -Text ($Script:Log -join "`n")
$modeText     = 'APPLIED'
if ($DryRun) { $modeText = 'DRY-RUN' }

$html = @"
<!doctype html>
<html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VIA Profile Doctor v0100</title>
<style>
:root{--paper:#f2f2f3;--ink:#1d1f20;--line:#d8d8d9;--red:#b0453d;--green:#3f7d5e;--amber:#c4943a;--panel:#fff}
*{box-sizing:border-box}
body{margin:0;padding:34px 40px;background:var(--paper);color:var(--ink);font-family:"Noto Sans TC","Segoe UI",system-ui,sans-serif;font-size:14px}
.seal{display:inline-flex;width:42px;height:42px;align-items:center;justify-content:center;background:var(--red);color:#fff;font-family:"Noto Serif TC",serif;font-size:23px;border-radius:3px}
h1{font-family:"Noto Serif TC",Georgia,serif;font-size:18px;letter-spacing:.16em;text-transform:uppercase;margin:12px 0 4px}
h2{font-family:"Noto Serif TC",Georgia,serif;font-size:16px;margin:28px 0 6px}
.lede{color:#6c6e70;font-size:12.5px;margin:0 0 14px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin:18px 0 6px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:3px;padding:13px 15px}
.card .k{font-size:11px;letter-spacing:.12em;color:#8a8c8e;text-transform:uppercase}
.card .v{font-size:23px;font-family:"Noto Serif TC",Georgia,serif;margin-top:4px}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);font-size:12.5px}
th,td{border-bottom:1px solid #ececed;padding:7px 9px;text-align:left;vertical-align:top;word-break:break-all}
th{background:#eeeeef;font-size:11px;letter-spacing:.09em;text-transform:uppercase;color:#5c5e60}
.ok{color:var(--green);font-weight:600}.warn{color:var(--amber);font-weight:600}.fail{color:var(--red);font-weight:600}
.muted{color:#9a9c9e;text-align:center;padding:16px}
pre{background:var(--panel);border:1px solid var(--line);padding:13px;font-size:12px;white-space:pre-wrap;max-height:40vh;overflow:auto}
</style></head><body>
<div class="seal">診</div>
<h1>Profile Doctor</h1>
<p class="lede">$(ConvertTo-HtmlText -Text $ProfilePath) · $($Script:Stamp) · $modeText · 備份 $(ConvertTo-HtmlText -Text $BackupPath)</p>
<div class="cards">
  <div class="card"><div class="k">Fixes</div><div class="v ok">$($fixes.Count)</div></div>
  <div class="card"><div class="k">With Profile</div><div class="v">${withProfileMs}ms</div></div>
  <div class="card"><div class="k">-NoProfile</div><div class="v">${baselineMs}ms</div></div>
  <div class="card"><div class="k">Profile Cost</div><div class="v warn">${profileCost}ms</div></div>
</div>
<h2>已修正的項目</h2>
<table><tr><th>種類</th><th>行號</th><th>原本</th><th>改成</th><th>說明</th></tr>$fixRowsHtml</table>
<h2>啟動耗時分解</h2>
<p class="lede">$(ConvertTo-HtmlText -Text $slowNote)</p>
<table><tr><th>項目</th><th>狀態</th><th>毫秒</th></tr>$timeRowsHtml</table>
<h2>執行日誌</h2>
<pre>$logText</pre>
</body></html>
"@

Write-Utf8NoBom -Path $HtmlPath -Text $html
Write-Stage -Message 'Report rendered' -Percent 100 -Level 'OK'
Write-Progress -Activity 'VIA Profile Doctor v0100' -Completed

Write-Host ''
Write-Host (' report   : ' + $HtmlPath)   -ForegroundColor DarkCyan
Write-Host (' backup   : ' + $BackupPath) -ForegroundColor DarkCyan
Write-Host (' rollback : ' + $RollbackPs) -ForegroundColor DarkCyan
Write-Host ''
Write-Host '============================================================'
Write-Host (' PROFILE DOCTOR  ->  ' + $fixes.Count + ' fixes, profile cost ~' + $profileCost + 'ms')
Write-Host ' 套用後執行  . $PROFILE  即可生效，不用重開終端機。'
Write-Host '============================================================'

if (-not $NoBrowser) {
    try { Start-Process -FilePath $HtmlPath | Out-Null } catch { Write-Host ' (browser launch skipped)' -ForegroundColor DarkGray }
}
