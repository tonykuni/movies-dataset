&{
# ============================================================================
# Secure-VIA-Repo_v0102.ps1  -  tonykuni/movies-dataset risk remediation, one click
#   1. SECRET TRIAGE  : rescan tracked text files, classify high/low confidence, masked list (report only; keys must be ROTATED by you)
#   2. GO PRIVATE     : gh CLI if authenticated; otherwise opens the GitHub settings page
#   3. DATA OUT       : big / binary data files -> C:\Users\tonyk\Github\movies-dataset\moved\<same relative path> (manifest csv), untracked, ignored
#   4. JUNK OUT       : tracked .venv / site-packages / __pycache__ / *.pyc -> untracked only (regenerable; disk untouched)
#   5. commit -> pull --rebase -> push ; before/after repo size ; history-cleanup command shown but NOT run
# Disk: nothing deleted (moved with structure preserved). Git history: not rewritten.
# ============================================================================
$ErrorActionPreference = "Continue"
$env:GIT_TERMINAL_PROMPT = "0"
$script:Sw = [System.Diagnostics.Stopwatch]::StartNew()
$script:Ts = Get-Date -Format "yyyyMMdd_HHmmss"
$script:Utf8 = [System.Text.UTF8Encoding]::new($false)
$script:Log = [System.Collections.Generic.List[string]]::new()
$script:DataHomeRoot = if ($IsWindows) { "C:\Users\tonyk\Github" } else { Join-Path $HOME "Github" }
function Write-Log { param([string]$Msg, [string]$Lvl = "INFO")
    $color = "Gray"; if ($Lvl -eq "OK") { $color = "Green" }; if ($Lvl -eq "WARN") { $color = "Yellow" }; if ($Lvl -eq "ERR") { $color = "Red" }; if ($Lvl -eq "STEP") { $color = "Cyan" }
    $line = ("[{0}] [{1,-4}] {2}" -f $script:Sw.Elapsed.ToString("mm\:ss\.f"), $Lvl, $Msg); Write-Host $line -ForegroundColor $color; $script:Log.Add($line) }
function Get-HtmlSafe { param([string]$S) return [System.Net.WebUtility]::HtmlEncode($S) }
function Invoke-Git { param([string[]]$GitArgs)
    $lines = [System.Collections.Generic.List[string]]::new()
    & git -C $script:Repo @GitArgs 2>&1 | ForEach-Object { $t = if ($_ -is [System.Management.Automation.ErrorRecord]) { $_.Exception.Message } else { "$_" }; $lines.Add($t) }
    return [pscustomobject]@{ Code = $LASTEXITCODE; Lines = $lines; Text = ($lines -join "`n") } }
function Get-Mask { param([string]$S) if ($S.Length -le 10) { return "****" }; return $S.Substring(0, 4) + ("*" * [math]::Min(12, $S.Length - 8)) + $S.Substring($S.Length - 4) }

# ---------------------------------------------------------------- repo
Write-Log "STEP 0  repo" "STEP"
$script:Repo = $null
foreach ($c in @("C:\Users\tonyk\movies-dataset", "C:\Users\tonyk\Downloads\movies-dataset", (Join-Path $HOME "movies-dataset"))) {
    if ((Test-Path -LiteralPath (Join-Path $c ".git") -ErrorAction SilentlyContinue) -and (Test-Path -LiteralPath (Join-Path $c "VeritasIntelligenceAnalytics") -ErrorAction SilentlyContinue)) { $script:Repo = $c; break } }
if (-not $script:Repo -or -not (Get-Command git -ErrorAction SilentlyContinue)) { Write-Log "repo / git not found - nothing done" "ERR"; return }
$repoName = Split-Path $script:Repo -Leaf
$script:MovedRoot = Join-Path (Join-Path $script:DataHomeRoot $repoName) "moved"
$remote = (Invoke-Git @("remote", "get-url", "origin")).Text.Trim()
$own = ""; $nm = ""
if ($remote -match "github\.com[:/]([^/]+)/([^/.]+)") { $own = $Matches[1]; $nm = $Matches[2] }
$sizeBefore = ((Invoke-Git @("count-objects", "-vH")).Lines | Where-Object { $_ -like "size-pack*" }) -join ""
Write-Log ("repo = {0}  |  {1}  |  pack {2}" -f $script:Repo, $remote, $sizeBefore) "OK"
$all = @((Invoke-Git @("ls-files")).Lines | Where-Object { $_ -ne "" })
Write-Log ("tracked files: {0}" -f $all.Count) "INFO"

# ---------------------------------------------------------------- 1 secret triage
Write-Log "STEP 1  secret triage (report only, values masked)" "STEP"
$hiRx = [regex]'(ghp_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,}|sk-[A-Za-z0-9\-_]{30,}|sk-ant-[A-Za-z0-9\-_]{40,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9\-]{20,}|AIza[0-9A-Za-z\-_]{35}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|eyJ[A-Za-z0-9_\-]{20,}\.eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-]{10,})'
$loRx = [regex]'(?i)(api[_-]?key|secret|token|passw(?:or)?d|client_secret|access_key)\s*[:=]\s*["'']?([A-Za-z0-9_\-\/\+=]{20,})'
$placeholderRx = [regex]'(?i)(your|xxx|placeholder|example|dummy|changeme|<|>|\$\{|\$env|os\.environ|getenv|\{\{)'
$textExt = "ps1|py|json|md|txt|yaml|yml|toml|cfg|ini|env|cmd|bat|sh|js|ts|html|htm|xml|csv|ipynb|conf|properties"
$script:Secrets = [System.Collections.Generic.List[object]]::new()
foreach ($rel in $all) {
    if ($rel -notmatch ("\.(" + $textExt + ")$")) { continue }
    $fp = Join-Path $script:Repo $rel
    if (-not (Test-Path -LiteralPath $fp)) { continue }
    if ([System.IO.FileInfo]::new($fp).Length -gt 3MB) { continue }
    $lines = [System.IO.File]::ReadAllLines($fp)
    for ($i = 0; $i -lt $lines.Length; $i++) {
        $ln = $lines[$i]
        $m = $hiRx.Match($ln)
        if ($m.Success) { $script:Secrets.Add([pscustomobject]@{ Conf = "HIGH"; File = $rel; Line = $i + 1; Kind = $(if ($m.Value -like "-----BEGIN*") { "private key" } else { $m.Value.Substring(0, [math]::Min(6, $m.Value.Length)) + "…" }); Masked = (Get-Mask $m.Value) }); continue }
        $m = $loRx.Match($ln)
        if ($m.Success -and -not $placeholderRx.IsMatch($ln)) { $script:Secrets.Add([pscustomobject]@{ Conf = "LOW"; File = $rel; Line = $i + 1; Kind = $m.Groups[1].Value; Masked = (Get-Mask $m.Groups[2].Value) }) }
    }
}
$hi = @($script:Secrets | Where-Object { $_.Conf -eq "HIGH" }).Count
$lo = @($script:Secrets | Where-Object { $_.Conf -eq "LOW" }).Count
Write-Log ("secret-like: HIGH={0} (real key formats)  LOW={1} (key=value with placeholders filtered)" -f $hi, $lo) $(if ($hi -gt 0) { "ERR" } else { "WARN" })
foreach ($s in ($script:Secrets | Where-Object { $_.Conf -eq "HIGH" } | Select-Object -First 20)) { Write-Log ("  HIGH {0}:{1}  {2}  {3}" -f $s.File, $s.Line, $s.Kind, $s.Masked) "ERR" }
$reportDir = Join-Path $script:Repo "_via_reports"
if (-not (Test-Path -LiteralPath $reportDir)) { [System.IO.Directory]::CreateDirectory($reportDir) | Out-Null }
$secCsv = Join-Path $reportDir ("SECRET_TRIAGE_" + $script:Ts + ".csv")
$script:Secrets | Export-Csv -LiteralPath $secCsv -NoTypeInformation -Encoding UTF8
# make sure _via_reports never enters git (it now holds a secrets map)
$gi = Join-Path $script:Repo ".gitignore"
$giLines = @(); if (Test-Path -LiteralPath $gi) { $giLines = @([System.IO.File]::ReadAllLines($gi) | ForEach-Object { $_.Trim() }) }
$want = @("/_via_reports/", ".venv/", "venv/", "__pycache__/", "*.pyc", "*.npy", "*.npz", "*.zip", "*.7z", "*.rar", "*.tar", "*.gz", "/moved/")
$add = @($want | Where-Object { $giLines -notcontains $_ })
if ($add.Count -gt 0) { [System.IO.File]::AppendAllText($gi, ("`n# VIA risk remediation " + $script:Ts + "`n" + ($add -join "`n") + "`n"), $script:Utf8); Write-Log (".gitignore += " + ($add -join " | ")) "OK" }

# ---------------------------------------------------------------- 2 go private
Write-Log "STEP 2  visibility -> private" "STEP"
$script:VisResult = "skipped (no origin owner/name)"
if ($own -and $nm) {
    $gh = Get-Command gh -ErrorAction SilentlyContinue
    $authed = $false
    if ($gh) { $null = & gh auth status 2>&1; $authed = ($LASTEXITCODE -eq 0) }
    if ($authed) {
        $out = & gh repo edit ("$own/$nm") --visibility private --accept-visibility-change-consequences 2>&1 | Out-String
        if ($LASTEXITCODE -eq 0) { $script:VisResult = "PRIVATE (via gh)" } else { $out2 = & gh repo edit ("$own/$nm") --visibility private 2>&1 | Out-String; $script:VisResult = if ($LASTEXITCODE -eq 0) { "PRIVATE (via gh)" } else { "gh failed: " + ($out + $out2).Trim() } }
    } else {
        $script:VisResult = "gh CLI not authenticated -> settings page opened; click 'Change visibility' -> Private (30 seconds)"
        Start-Process ("https://github.com/$own/$nm/settings#danger-zone")
    }
    try { $ri = Invoke-RestMethod -Uri "https://api.github.com/repos/$own/$nm" -Headers @{ "User-Agent" = "VIA" } -TimeoutSec 15; $script:VisResult += "  | API now says: " + $(if ($ri.private) { "PRIVATE" } else { "PUBLIC" }) } catch { }
}
Write-Log $script:VisResult $(if ($script:VisResult -like "PRIVATE*") { "OK" } else { "WARN" })

# ---------------------------------------------------------------- 3 data out (move + untrack)  4 junk out (untrack only)
Write-Log "STEP 3/4  data files out, junk untracked" "STEP"
$binData = "parquet|duckdb|db|sqlite|sqlite3|feather|h5|hdf5|pkl|pickle|npy|npz|zip|7z|rar|gz|tar|bak"
$script:MoveList = [System.Collections.Generic.List[object]]::new()
$script:JunkList = [System.Collections.Generic.List[string]]::new()
$script:KeptSmall = [System.Collections.Generic.List[object]]::new()
foreach ($rel in $all) {
    $fp = Join-Path $script:Repo $rel
    if (-not (Test-Path -LiteralPath $fp)) { continue }
    if ($rel -match "(^|/)(\.venv|venv|__pycache__|site-packages|node_modules)(/|$)" -or $rel -match "\.pyc$") { $script:JunkList.Add($rel); continue }
    if ($rel -like "*/VLL/mock/*") { continue }
    $len = [System.IO.FileInfo]::new($fp).Length
    $ext = [System.IO.Path]::GetExtension($rel).TrimStart(".").ToLower()
    $move = $false; $why = ""
    if ($ext -match ("^(" + $binData + ")$")) { $move = $true; $why = "binary data" }
    elseif ($ext -match "^(csv|tsv|xlsx|xls|xlsm)$") { if ($len -ge 1MB) { $move = $true; $why = "tabular >=1MB" } else { $script:KeptSmall.Add([pscustomobject]@{ File = $rel; KB = [math]::Round($len / 1KB, 1) }) } }
    elseif ($ext -eq "json" -and $len -ge 2MB) { $move = $true; $why = "json >=2MB" }
    elseif ($ext -match "^(txt|log|jsonl)$" -and $len -ge 5MB) { $move = $true; $why = "text >=5MB" }
    elseif ($ext -eq "pdf" -and $len -ge 5MB) { $move = $true; $why = "pdf >=5MB" }
    elseif ($ext -match "^(html|htm)$" -and $len -ge 10MB) { $move = $true; $why = "html >=10MB" }
    elseif ($len -ge 25MB) { $move = $true; $why = "any >=25MB" }
    if ($move) { $script:MoveList.Add([pscustomobject]@{ Rel = $rel; Src = $fp; MB = [math]::Round($len / 1MB, 2); Why = $why }) }
}
$moveMB = [math]::Round((($script:MoveList | Measure-Object -Property MB -Sum).Sum), 1)
Write-Log ("to move: {0} files, {1} MB  |  junk to untrack: {2}  |  small tabular kept: {3}" -f $script:MoveList.Count, $moveMB, $script:JunkList.Count, $script:KeptSmall.Count) "INFO"
$manifest = [System.Collections.Generic.List[string]]::new(); $manifest.Add("old_rel,new_path,mb,why")
$moved = 0
if ($script:MoveList.Count -gt 0) {
    $spec = Join-Path $reportDir ("move_pathspec_" + $script:Ts + ".txt")
    [System.IO.File]::WriteAllLines($spec, @($script:MoveList | ForEach-Object { $_.Rel }), $script:Utf8)
    $r = Invoke-Git @("rm", "-r", "--cached", "--quiet", "--pathspec-from-file=$spec")
    if ($r.Code -ne 0) { Write-Log ("git rm --cached: " + $r.Text) "WARN" }
    foreach ($m in $script:MoveList) {
        $dst = Join-Path $script:MovedRoot ($m.Rel -replace "/", "\")
        $dd = Split-Path $dst -Parent
        if (-not (Test-Path -LiteralPath $dd)) { [System.IO.Directory]::CreateDirectory($dd) | Out-Null }
        if (Test-Path -LiteralPath $dst) { $dst = $dst + ".dup_" + $script:Ts }
        try { [System.IO.File]::Move($m.Src, $dst); $moved++; $manifest.Add(('"{0}","{1}",{2},{3}' -f $m.Rel, $dst, $m.MB, $m.Why)) } catch { Write-Log ("move failed (kept in place, still untracked): " + $m.Rel + " :: " + $_.Exception.Message) "WARN" }
    }
    $manPath = Join-Path (Split-Path $script:MovedRoot -Parent) ("MOVED_MANIFEST_" + $script:Ts + ".csv")
    [System.IO.File]::WriteAllLines($manPath, $manifest, $script:Utf8)
    Write-Log ("moved {0}/{1} files -> {2}  (manifest {3})" -f $moved, $script:MoveList.Count, $script:MovedRoot, $manPath) "OK"
}
if ($script:JunkList.Count -gt 0) {
    $spec2 = Join-Path $reportDir ("junk_pathspec_" + $script:Ts + ".txt")
    [System.IO.File]::WriteAllLines($spec2, $script:JunkList, $script:Utf8)
    $r = Invoke-Git @("rm", "-r", "--cached", "--quiet", "--pathspec-from-file=$spec2")
    Write-Log ("untracked {0} venv/cache/pyc paths (disk untouched)" -f $script:JunkList.Count) $(if ($r.Code -eq 0) { "OK" } else { "WARN" })
}

# ---------------------------------------------------------------- 5 commit, rebase, push, size after
Write-Log "STEP 5  commit -> pull --rebase -> push" "STEP"
$null = Invoke-Git @("add", "-A", "--", ".gitignore")
$null = Invoke-Git @("add", "-u")
$staged = @((Invoke-Git @("diff", "--cached", "--name-only")).Lines | Where-Object { $_ -ne "" })
$script:GitResult = "nothing to commit"
if ($staged.Count -gt 0) {
    $null = Invoke-Git @("commit", "-q", "-m", ("security(risk-remediation): untrack data/junk, move big files to local data home, ignore reports [" + $script:Ts + "]"))
    $rb = Invoke-Git @("pull", "--rebase", "origin", "main")
    if ($rb.Code -ne 0) { $null = Invoke-Git @("rebase", "--abort"); $script:GitResult = "committed locally; rebase conflict -> aborted: " + $rb.Text.Trim() }
    else { $p = Invoke-Git @("push", "origin", "main"); $script:GitResult = if ($p.Code -eq 0) { ("pushed ({0} index changes)" -f $staged.Count) } else { "committed+rebased; push failed: " + $p.Text.Trim() } }
}
Write-Log $script:GitResult $(if ($script:GitResult -like "pushed*") { "OK" } else { "WARN" })
$allAfter = @((Invoke-Git @("ls-files")).Lines | Where-Object { $_ -ne "" })
$wtMB = 0; foreach ($rel in $allAfter) { $fp = Join-Path $script:Repo $rel; if (Test-Path -LiteralPath $fp) { $wtMB += [System.IO.FileInfo]::new($fp).Length / 1MB } }
$wtMB = [math]::Round($wtMB, 1)
Write-Log ("tracked now: {0} files, {1} MB in working tree (history unchanged: {2})" -f $allAfter.Count, $wtMB, $sizeBefore) "OK"

# ---------------------------------------------------------------- report
$H = [System.Collections.Generic.List[string]]::new()
$H.Add('<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><title>VIA Risk Remediation</title><style>body{font-family:"Segoe UI","Microsoft JhengHei",Consolas,sans-serif;background:#0b0e14;color:#dde3ea;margin:0;padding:28px 36px}h1{color:#f0c674;margin:0 0 4px}h2{color:#8be9fd;border-bottom:1px solid #223;padding-bottom:4px;margin-top:26px}table{border-collapse:collapse;margin:10px 0;font-size:12.5px;width:100%}td,th{border:1px solid #243049;padding:5px 9px;text-align:left;vertical-align:top}th{background:#121826;color:#8be9fd}.mono{font-family:Consolas,monospace;font-size:12px;color:#9ab}pre{background:#121826;border:1px solid #243049;border-radius:8px;padding:10px;font-size:11.5px;color:#9ab;overflow:auto;max-height:300px;white-space:pre-wrap}.tag{display:inline-block;padding:2px 8px;border-radius:6px;font-size:12px;font-weight:600}.ok{background:#1d4d2b;color:#9fe3b0}.warn{background:#5a4a12;color:#ffe08a}.err{background:#5a1d1d;color:#ffb3b3}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.box{background:#121826;border:1px solid #243049;border-radius:10px;padding:12px 14px}.box h3{margin:0 0 6px;color:#f0c674;font-size:13px}.v{font-size:20px;font-weight:700}.cmd{background:#0f1420;border-left:3px solid #f0c674;padding:8px 12px;margin:6px 0;font-family:Consolas,monospace;color:#ffe08a;white-space:pre-wrap}</style></head><body>')
$H.Add('<h1>VIA Repo 風險處置 · ' + (Get-HtmlSafe $repoName) + '</h1><div class="mono">' + $script:Ts + ' · ' + (Get-HtmlSafe $remote) + '</div>')
$H.Add('<div class="grid"><div class="box"><h3>Secrets</h3><div class="v"><span class="tag ' + $(if ($hi -gt 0) { "err" } else { "ok" }) + '">HIGH ' + $hi + '</span> <span class="tag warn">LOW ' + $lo + '</span></div></div>')
$H.Add('<div class="box"><h3>Visibility</h3><div class="mono">' + (Get-HtmlSafe $script:VisResult) + '</div></div>')
$H.Add('<div class="box"><h3>搬出 git</h3><div class="v">' + $moved + ' 檔 · ' + $moveMB + ' MB</div><div class="mono">junk untracked ' + $script:JunkList.Count + '</div></div>')
$H.Add('<div class="box"><h3>追蹤檔 before → after</h3><div class="v">' + $all.Count + ' → ' + $allAfter.Count + '</div><div class="mono">' + $wtMB + ' MB · ' + (Get-HtmlSafe $script:GitResult) + '</div></div></div>')
$H.Add('<h2>① Secrets — 你必須做的事</h2><p><span class="tag err">規則</span> 只要曾在 public repo 出現過的 key 就當作已外洩：<b>到發卡方撤銷/重發</b>（GitHub PAT / OpenAI / Anthropic / AWS / Google…），再從檔案移除。從 git 拿掉不會讓已下載的人忘記。</p>')
if ($script:Secrets.Count -gt 0) {
    $H.Add('<table><tr><th>conf</th><th>file:line</th><th>kind</th><th>masked</th></tr>')
    foreach ($s in ($script:Secrets | Sort-Object -Property @{e = "Conf"; desc = $false }, @{e = "File"; desc = $false } | Select-Object -First 120)) { $H.Add('<tr><td><span class="tag ' + $(if ($s.Conf -eq "HIGH") { "err" } else { "warn" }) + '">' + $s.Conf + '</span></td><td class="mono">' + (Get-HtmlSafe $s.File) + ':' + $s.Line + '</td><td class="mono">' + (Get-HtmlSafe $s.Kind) + '</td><td class="mono">' + (Get-HtmlSafe $s.Masked) + '</td></tr>') }
    $H.Add('</table><p class="mono">完整清單（含 masked 值）: ' + (Get-HtmlSafe $secCsv) + ' — _via_reports/ 已加入 .gitignore。</p>')
} else { $H.Add('<p><span class="tag ok">乾淨</span> 沒有符合真實 key 格式或未過濾 placeholder 的 key=value。</p>') }
$H.Add('<h2>② 搬出的資料檔（結構保留）</h2><p>目的地 <span class="mono">' + (Get-HtmlSafe $script:MovedRoot) + '\&lt;原相對路徑&gt;</span>；manifest 記錄 old→new。程式若用相對路徑讀這些檔，改讀 data home 即可（VLL config/local_paths.json 已指向那裡）。</p>')
if ($script:MoveList.Count -gt 0) { $H.Add('<table><tr><th>file</th><th>MB</th><th>why</th></tr>'); foreach ($m in ($script:MoveList | Sort-Object -Property @{e = "MB"; desc = $true } | Select-Object -First 100)) { $H.Add('<tr><td class="mono">' + (Get-HtmlSafe $m.Rel) + '</td><td>' + $m.MB + '</td><td>' + $m.Why + '</td></tr>') }; $H.Add('</table>') }
if ($script:KeptSmall.Count -gt 0) { $H.Add('<p class="mono">保留在 git 的小型 csv/xlsx（&lt;1MB，多半是 SSOT/設定，' + $script:KeptSmall.Count + ' 個）— 未動。</p>') }
$H.Add('<h2>③ 歷史（尚未處理，需你點頭）</h2><p>git 歷史仍含全部 4.3 GB 與所有曾出現的 key。做完 ①② 且 repo 改 Private 後，風險已從「公開外洩」降為「歷史肥大」。要徹底清洗歷史（重寫所有 commit hash、需 force push、所有 clone 與 claude/* 分支要重拉）：</p>')
$H.Add('<div class="cmd">pip install git-filter-repo
git -C "' + (Get-HtmlSafe $script:Repo) + '" filter-repo --strip-blobs-bigger-than 5M --invert-paths --path data/ --path-glob "*.parquet" --path-glob "*.duckdb" --force
git -C "' + (Get-HtmlSafe $script:Repo) + '" push --force --all ; git -C "' + (Get-HtmlSafe $script:Repo) + '" push --force --tags</div>')
$H.Add('<p class="mono">建議先把要收留的 claude/* 分支併完，再做這步；我可以做成一鍵版（含備份 bundle）。</p>')
$H.Add('<h2>Log</h2><pre>' + (Get-HtmlSafe ($script:Log -join "`n")) + '</pre></body></html>')
$reportPath = Join-Path $reportDir ("VIA_RISK_REMEDIATION_" + $script:Ts + ".html")
[System.IO.File]::WriteAllText($reportPath, ($H -join "`n"), $script:Utf8)
Write-Log ("DONE {0} | secrets HIGH={1} LOW={2} | visibility: {3} | moved {4} files {5} MB | {6}" -f $script:Sw.Elapsed.ToString("mm\:ss"), $hi, $lo, $script:VisResult, $moved, $moveMB, $script:GitResult) "OK"
Start-Process $reportPath
}
