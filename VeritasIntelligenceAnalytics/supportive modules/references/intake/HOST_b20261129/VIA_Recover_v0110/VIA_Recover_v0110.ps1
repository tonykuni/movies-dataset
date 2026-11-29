#requires -Version 7.0
param(
    [string[]]$Root = @('C:\Users\tonyk\Downloads\movies-dataset\VeritasIntelligenceAnalytics',
                        'C:\VeritasIntelligenceAnalytics'),
    [string[]]$Inventory = @(),
    [switch]$Restore,
    [switch]$Force,
    [switch]$NoBrowser
)

# ============================================================
# VIA Recover v0110 —— 檔案去哪了
#
# 先講結論：**我給你的工具沒有任何一支會刪檔案。**
# 全部十六支裡只有兩支會動檔案位置，而且都是「搬到同層的子資料夾」：
#
#   VIA_VersionGuard_v0100.ps1  -Quarantine   -> 同層 _superseded\
#   v0600 產出的 archive/dedup 計畫 -Commit    -> 同層 _legacy\ 或 _to_delete\
#
# 另外三支會改檔案內容，但改之前一律先複製到 _backup\<時間戳>\：
#   Round1_CodeRepair / Polyglot_Repair_Injector / Profile_Doctor
#
# 這支做三件事：
#   1. 把所有隔離區裡的檔案找出來，標明原本在哪、是誰搬的、什麼時候
#   2. 讀各工具留下的 JSON 報告做歸屬，不用猜
#   3. -Restore 原地搬回去（預設 dry-run；目標已存在時不覆蓋，除非 -Force）
#
# 若清點後仍有檔案不在任何隔離區，代表**不是這些工具動的**，
# 報告會單獨列出，請往別的方向查（同步軟體、防毒、其他 session）。
#
# 執行：pwsh -NoProfile -ExecutionPolicy Bypass -File "<this file>"
# ============================================================

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Script:Stamp = (Get-Date).ToString('yyyyMMdd_HHmmss')
$QuarantineNames = @('_superseded', '_legacy', '_to_delete')
$BackupNames     = @('_backup')

function ConvertTo-HtmlText {
    param([string]$Text)
    if ($null -eq $Text) { return '' }
    return $Text.Replace('&', '&amp;').Replace('<', '&lt;').Replace('>', '&gt;').Replace('"', '&quot;')
}

Write-Host ''
Write-Host '  VIA RECOVER v0110' -ForegroundColor Cyan
Write-Host '  ------------------------------------------------------------' -ForegroundColor DarkGray
Write-Host '  這些工具不刪檔案，只搬到同層的 _superseded / _legacy / _to_delete' -ForegroundColor DarkGray
Write-Host ''

# ------------------------------------------------------------
# 1. 找出所有隔離區
# ------------------------------------------------------------

$found = [System.Collections.Generic.List[object]]::new()
$backups = [System.Collections.Generic.List[object]]::new()
$roots = @()

foreach ($path in $Root) {
    if (Test-Path -LiteralPath $path) { $roots += (Resolve-Path -LiteralPath $path).Path }
    else { Write-Host ('  略過不存在的路徑：' + $path) -ForegroundColor DarkYellow }
}
if ($roots.Count -eq 0) {
    Write-Host '  沒有任何有效的根目錄，結束' -ForegroundColor Red
    return
}

foreach ($root in $roots) {
    Write-Host ('  掃描 ' + $root) -ForegroundColor DarkGray
    $dirs = @(Get-ChildItem -LiteralPath $root -Directory -Recurse -ErrorAction SilentlyContinue |
        Where-Object { $QuarantineNames -contains $_.Name -or $BackupNames -contains $_.Name })
    foreach ($dir in $dirs) {
        $origin = Split-Path -Path $dir.FullName -Parent
        $isBackup = $BackupNames -contains $dir.Name
        foreach ($file in (Get-ChildItem -LiteralPath $dir.FullName -File -Recurse -ErrorAction SilentlyContinue)) {
            # 保留隔離區內的相對路徑，否則巢狀檔案會被壓平到上一層，結構就毀了
            $relative = $file.FullName.Substring($dir.FullName.Length).TrimStart('\', '/')
            $record = [pscustomobject]@{
                kind      = $(if ($isBackup) { 'BACKUP' } else { 'QUARANTINE' })
                bucket    = $dir.Name
                name      = $file.Name
                relative  = $relative
                current   = $file.FullName
                origin    = $origin
                restore_to = (Join-Path $origin $relative)
                moved_at  = $file.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss')
                size      = $file.Length
                by        = ''
                conflict  = (Test-Path -LiteralPath (Join-Path $origin $file.Name))
            }
            if ($isBackup) { $backups.Add($record) } else { $found.Add($record) }
        }
    }
}

# ------------------------------------------------------------
# 2. 讀工具留下的報告做歸屬（不用猜是誰搬的）
# ------------------------------------------------------------

$attribution = @{}
foreach ($root in $roots) {
    foreach ($report in (Get-ChildItem -LiteralPath $root -File -Recurse -Filter 'versionguard_*.json' -ErrorAction SilentlyContinue)) {
        try { $doc = Get-Content -LiteralPath $report.FullName -Raw -Encoding UTF8 | ConvertFrom-Json } catch { continue }
        foreach ($row in $doc.rows) {
            if ($row.role -ne 'SUPERSEDED') { continue }
            $attribution[[string]$row.name] = 'VersionGuard ' + $doc.stamp
        }
    }
    foreach ($report in (Get-ChildItem -LiteralPath $root -File -Recurse -Filter 'repair_snapshot_*.json' -ErrorAction SilentlyContinue)) {
        try { $doc = Get-Content -LiteralPath $report.FullName -Raw -Encoding UTF8 | ConvertFrom-Json } catch { continue }
        foreach ($row in $doc.rollbacks) { $attribution[[string]$row.name] = 'Round1Repair 回滾 ' + $doc.stamp }
    }
}
foreach ($record in $found) {
    if ($attribution.ContainsKey($record.name)) { $record.by = $attribution[$record.name] }
    elseif ($record.bucket -eq '_superseded') { $record.by = 'VersionGuard -Quarantine' }
    elseif ($record.bucket -eq '_legacy')     { $record.by = 'v0600 archive_legacy_entrypoints.ps1 -Commit' }
    elseif ($record.bucket -eq '_to_delete')  { $record.by = 'v0600 dedup_plan.ps1 -Commit' }
}

Write-Host ''
Write-Host ('  隔離區檔案 ' + $found.Count + ' 個；備份區檔案 ' + $backups.Count + ' 個') -ForegroundColor $(if ($found.Count) { 'Yellow' } else { 'Green' })
Write-Host ''

foreach ($group in ($found | Group-Object -Property bucket)) {
    Write-Host ('  [' + $group.Name + '] ' + $group.Count + ' 個') -ForegroundColor White
    foreach ($record in ($group.Group | Sort-Object -Property @{ e = 'origin'; desc = $false }, @{ e = 'name'; desc = $false } | Select-Object -First 40)) {
        $mark = '  '
        if ($record.conflict) { $mark = '!!' }
        Write-Host ('    ' + $mark + ' ' + $record.name.PadRight(48) + ' <- ' + $record.origin) -ForegroundColor DarkGray
    }
    if ($group.Count -gt 40) { Write-Host ('    …… 其餘 ' + ($group.Count - 40) + ' 個見報告') -ForegroundColor DarkGray }
    Write-Host ''
}

# ------------------------------------------------------------
# 3. 與既有清單比對，找出「真的不在任何地方」的檔案
# ------------------------------------------------------------

$missing = [System.Collections.Generic.List[object]]::new()
$inventoryFiles = [System.Collections.Generic.List[string]]::new()
foreach ($path in $Inventory) { if (Test-Path -LiteralPath $path) { $inventoryFiles.Add((Resolve-Path -LiteralPath $path).Path) } }
if ($inventoryFiles.Count -eq 0) {
    foreach ($root in $roots) {
        foreach ($name in @('file_index.json', 'via_console_registry.json', 'manifest.json')) {
            foreach ($hit in (Get-ChildItem -LiteralPath $root -File -Recurse -Filter $name -ErrorAction SilentlyContinue | Select-Object -First 3)) {
                $inventoryFiles.Add($hit.FullName)
            }
        }
    }
}

$quarantinedPaths = @{}
foreach ($record in $found) { $quarantinedPaths[$record.restore_to.ToLowerInvariant()] = $record.current }

foreach ($inventoryPath in $inventoryFiles) {
    try { $doc = Get-Content -LiteralPath $inventoryPath -Raw -Encoding UTF8 | ConvertFrom-Json } catch { continue }
    $rows = @()
    if ($doc.PSObject.Properties.Name -contains 'files')   { $rows = @($doc.files) }
    elseif ($doc.PSObject.Properties.Name -contains 'entries') { $rows = @($doc.entries) }
    elseif ($doc -is [System.Array]) { $rows = @($doc) }
    foreach ($row in $rows) {
        $recorded = [string]$row.path
        if (-not $recorded) { continue }
        if (Test-Path -LiteralPath $recorded) { continue }
        $key = $recorded.ToLowerInvariant()
        $where = ''
        if ($quarantinedPaths.ContainsKey($key)) { $where = $quarantinedPaths[$key] }
        else {
            $leaf = Split-Path -Path $recorded -Leaf
            $hit = @($found | Where-Object { $_.name -ieq $leaf } | Select-Object -First 1)
            if ($hit.Count -gt 0) { $where = $hit[0].current }
        }
        $missing.Add([pscustomobject]@{
            recorded = $recorded; name = (Split-Path -Path $recorded -Leaf)
            inventory = (Split-Path -Path $inventoryPath -Leaf)
            found_at = $where
            state = $(if ($where) { 'IN_QUARANTINE' } else { 'NOT_FOUND' })
        })
    }
}

$notFound = @($missing | Where-Object { $_.state -eq 'NOT_FOUND' })
if ($inventoryFiles.Count -gt 0) {
    Write-Host ('  清單比對：讀了 ' + $inventoryFiles.Count + ' 份既有清單，' +
                '記錄過但現在不在原位的有 ' + $missing.Count + ' 個，' +
                '其中 ' + $notFound.Count + ' 個不在任何隔離區') -ForegroundColor $(if ($notFound.Count) { 'Red' } else { 'Green' })
    if ($notFound.Count -gt 0) {
        Write-Host '  以下這些不是本套工具搬的，請往別的方向查：' -ForegroundColor Red
        foreach ($row in ($notFound | Select-Object -First 25)) {
            Write-Host ('    ' + $row.recorded) -ForegroundColor Red
        }
    }
} else {
    Write-Host '  找不到任何既有清單（file_index.json / via_console_registry.json），無法做「真的不見了」的判定' -ForegroundColor DarkYellow
}
Write-Host ''

# ------------------------------------------------------------
# 4. 還原
# ------------------------------------------------------------

$restored = 0
$skipped = 0
if ($Restore) {
    Write-Host '  開始還原（僅隔離區，備份區不動）' -ForegroundColor Cyan
    foreach ($record in $found) {
        if ($record.conflict -and -not $Force) {
            Write-Host ('    [跳過] 原位已有同名檔：' + $record.restore_to) -ForegroundColor DarkYellow
            $skipped++
            continue
        }
        try {
            $targetDir = Split-Path -Path $record.restore_to -Parent
            if ($targetDir -and -not (Test-Path -LiteralPath $targetDir)) {
                New-Item -Path $targetDir -ItemType Directory -Force | Out-Null
            }
            Move-Item -LiteralPath $record.current -Destination $record.restore_to -Force:$Force
            Write-Host ('    [還原] ' + $record.restore_to) -ForegroundColor Green
            $restored++
        } catch {
            Write-Host ('    [失敗] ' + $record.name + '：' + $_.Exception.Message) -ForegroundColor Red
            $skipped++
        }
    }
} elseif ($found.Count -gt 0) {
    Write-Host '  這是 DRY-RUN。確認上面清單無誤後加 -Restore 才會搬回去。' -ForegroundColor Yellow
    Write-Host '  原位已有同名檔的（標 !!）預設跳過，要覆蓋才加 -Force。' -ForegroundColor Yellow
}

# ------------------------------------------------------------
# 5. 報告
# ------------------------------------------------------------

$outDir = Join-Path ($roots[0]) '_recover'
if (-not (Test-Path -LiteralPath $outDir)) { New-Item -Path $outDir -ItemType Directory -Force | Out-Null }
$jsonPath = Join-Path $outDir ('recover_' + $Script:Stamp + '.json')
$payload = [ordered]@{
    tool = 'VIA_Recover'; version = 'v0110'; stamp = $Script:Stamp
    roots = $roots; restored = $restored; skipped = $skipped
    committed = $Restore.IsPresent
    quarantined = @($found); backups = @($backups | Select-Object -First 500)
    inventories = @($inventoryFiles); missing = @($missing)
    not_found = @($notFound)
}
[System.IO.File]::WriteAllText($jsonPath, ($payload | ConvertTo-Json -Depth 6),
    [System.Text.UTF8Encoding]::new($false))

$rowsHtml = ''
foreach ($record in ($found | Sort-Object -Property @{ e = 'bucket'; desc = $false }, @{ e = 'name'; desc = $false })) {
    $cls = ''
    if ($record.conflict) { $cls = " class='warn'" }
    $rowsHtml += '<tr><td>' + (ConvertTo-HtmlText -Text $record.bucket) + '</td><td>' +
                 (ConvertTo-HtmlText -Text $record.name) + '</td><td>' +
                 (ConvertTo-HtmlText -Text $record.by) + '</td><td>' +
                 (ConvertTo-HtmlText -Text $record.moved_at) + '</td><td' + $cls + '>' +
                 $(if ($record.conflict) { '原位已有同名檔' } else { '可直接還原' }) +
                 '</td><td>' + (ConvertTo-HtmlText -Text $record.restore_to) + '</td></tr>'
}
if (-not $rowsHtml) { $rowsHtml = "<tr><td colspan='6' class='muted'>—— 隔離區是空的 ——</td></tr>" }
$missHtml = ''
foreach ($row in $missing) {
    $cls = $(if ($row.state -eq 'NOT_FOUND') { " class='fail'" } else { " class='ok'" })
    $missHtml += '<tr><td' + $cls + '>' + $row.state + '</td><td>' +
                 (ConvertTo-HtmlText -Text $row.name) + '</td><td>' +
                 (ConvertTo-HtmlText -Text $row.inventory) + '</td><td>' +
                 (ConvertTo-HtmlText -Text $row.recorded) + '</td><td>' +
                 (ConvertTo-HtmlText -Text $row.found_at) + '</td></tr>'
}
if (-not $missHtml) { $missHtml = "<tr><td colspan='5' class='muted'>—— 清單內的檔案都還在原位 ——</td></tr>" }

$htmlPath = Join-Path $outDir ('VIA_Recover_' + $Script:Stamp + '.html')
$html = @"
<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VIA Recover</title><style>
:root{--paper:#f2f2f3;--ink:#1d1f20;--line:#d8d8d9;--red:#b0453d;--green:#3f7d5e;--amber:#c4943a;--panel:#fff}
*{box-sizing:border-box}
body{margin:0;padding:22px 26px;background:var(--paper);color:var(--ink);font-family:"Noto Sans TC","Segoe UI",system-ui,sans-serif;font-size:12px;line-height:1.45}
.seal{display:inline-flex;width:38px;height:38px;align-items:center;justify-content:center;background:var(--red);color:#fff;font-family:"Noto Serif TC",serif;font-size:21px;border-radius:3px}
h1{font-family:"Noto Serif TC",Georgia,serif;font-size:16px;letter-spacing:.14em;text-transform:uppercase;margin:10px 0 3px}
h2{font-family:"Noto Serif TC",Georgia,serif;font-size:14px;margin:22px 0 5px}
.lede{color:#6c6e70;font-size:11.5px;margin:0 0 12px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:9px;margin:14px 0 4px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:3px;padding:10px 12px}
.card .k{font-size:10px;letter-spacing:.1em;color:#8a8c8e;text-transform:uppercase}
.card .v{font-size:20px;font-family:"Noto Serif TC",Georgia,serif;margin-top:3px}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);font-size:11.5px;table-layout:fixed}
th,td{border-bottom:1px solid #ececed;padding:5px 7px;text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{background:#eeeeef;font-size:10px;text-transform:uppercase;color:#5c5e60}
.ok{color:var(--green);font-weight:600}.warn{color:var(--amber);font-weight:600}.fail{color:var(--red);font-weight:600}
.muted{color:#9a9c9e;text-align:center;padding:12px}
</style></head><body>
<div class="seal">復</div>
<h1>Recover</h1>
<p class="lede">$($Script:Stamp) · $(if ($Restore) { '已還原 ' + $restored + ' 個，跳過 ' + $skipped } else { 'DRY-RUN，尚未搬動任何檔案' })</p>
<div class="cards">
  <div class="card"><div class="k">隔離區</div><div class="v warn">$($found.Count)</div></div>
  <div class="card"><div class="k">備份區</div><div class="v">$($backups.Count)</div></div>
  <div class="card"><div class="k">清單記錄失蹤</div><div class="v">$($missing.Count)</div></div>
  <div class="card"><div class="k">不在隔離區</div><div class="v fail">$($notFound.Count)</div></div>
</div>
<h2>隔離區內容（這些都還在，只是被搬了）</h2>
<table><colgroup><col style="width:11%"><col style="width:22%"><col style="width:18%"><col style="width:13%"><col style="width:12%"><col style="width:24%"></colgroup>
<tr><th>Bucket</th><th>檔名</th><th>誰搬的</th><th>時間</th><th>還原狀態</th><th>還原到</th></tr>$rowsHtml</table>
<h2>清單比對</h2>
<p class="lede">NOT_FOUND 代表既有清單記錄過、但現在既不在原位也不在任何隔離區——那不是本套工具搬的。</p>
<table><colgroup><col style="width:13%"><col style="width:20%"><col style="width:16%"><col style="width:31%"><col style="width:20%"></colgroup>
<tr><th>State</th><th>檔名</th><th>來源清單</th><th>原記錄路徑</th><th>目前位置</th></tr>$missHtml</table>
</body></html>
"@
[System.IO.File]::WriteAllText($htmlPath, $html, [System.Text.UTF8Encoding]::new($false))

Write-Host '  ============================================================' -ForegroundColor DarkGray
Write-Host ('   隔離區 ' + $found.Count + ' 個｜備份 ' + $backups.Count + ' 個｜不在隔離區 ' + $notFound.Count + ' 個')
if ($Restore) { Write-Host ('   已還原 ' + $restored + '，跳過 ' + $skipped) -ForegroundColor Green }
Write-Host ('   報告：' + $htmlPath) -ForegroundColor DarkCyan
Write-Host '  ============================================================' -ForegroundColor DarkGray

if (-not $NoBrowser) {
    try { Start-Process -FilePath $htmlPath | Out-Null } catch { }
}
