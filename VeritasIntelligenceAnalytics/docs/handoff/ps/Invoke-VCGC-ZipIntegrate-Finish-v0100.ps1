# CELERITAS-TEMPLATE-JOIN v1
#Requires -Version 7.0
# Invoke-VCGC-ZipIntegrate-Finish-v0100.ps1 — 一支 PS 跑完:下載夾最新整合包 → 01_VCGC → 全景檢視 → SSOT 整合 → 時間/代號冊自檢 → 四工具清點 → 三系統 U/I 入口頁 → Graphify → 備份 → 交接卡
# 操作員 2026-12-12 19:46:「one ps +20個加速器+動態進度條 +不卡斷」(VCGC-REQ387)
# 本檔只啟動與渲染(L117 · REQ266):邏輯全在整合包裡的 docs/handoff/ai/VCGC_ZipIntegrate 尾版 `run --finish`。
#   ① 降壓:只動自己的行程(GC · TEMP);python 子行程 BelowNormal 優先序 → 電腦不卡
#   ② 非阻塞:python 在背景跑,本殼每 0.2 秒讀它 stderr 的 [PROGRESS:NN%] 畫進度條;20 加速器代碼輪流顯示,步驟久也看得到在走(秒數)
#   ③ 收尾:黃字 = 貼回 AI 的 paste 包;紅字 = 錯誤;摘要 = 工作數 · 過 · 敗 · 耗時 · 執行緒 · 記憶體 · 執行中加速器;自動開 HTML
# 不用填路徑:整合包取 Downloads(含 OneDrive\Downloads)裡最新的 VIA_VCGC_Integrate_*.zip;01_VCGC 照工具冊 via_candidates 自己找。
# 可覆寫:-Zip <整合包> · -Stage <已展開的夾> · -Via <01_VCGC> · -NoOpen
# 不寫 VRN / VDF 的夾 · 不設任何同意閘 / 金鑰環境變數 · 不裝任何東西。
[CmdletBinding()]
param([string]$Zip = '', [string]$Stage = '', [string]$Via = '', [switch]$NoOpen)
# ===== [VIA:PS-ACCEL:v0101] PS 25 加速器橋(B531 全樹導入;graceful 缺席零影響) =====
try { $VIAPSAccelProbe = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
  while ($VIAPSAccelProbe -and (Split-Path $VIAPSAccelProbe -Parent)) { $m = Join-Path $VIAPSAccelProbe "supportive modules" "VIA_PS_Accel_Module.ps1"; if (Test-Path $m) { . $m; break }; $VIAPSAccelProbe = Split-Path $VIAPSAccelProbe -Parent } } catch { }
# ===== [VIA:PS-ACCEL:END] =====
# [AST-ANCHOR: VCGC_ACCEL_HEADER]
$ErrorActionPreference = 'Continue'
$Accel20 = @('ACC01_AST','ACC02_SEM','ACC03_HYDRA','ACC04_TOPO','ACC05_SANDBOX','ACC06_FIX','ACC07_PANO','ACC08_SSOT','ACC09_MATRIX','ACC10_CLUSTER',
             'ACC11_PERF','ACC12_SYNC','ACC13_ROLLBACK','ACC14_RATCHET','ACC15_ORDER','ACC16_PROG','ACC17_NARR','ACC18_NONBLOCK','ACC19_MULTI','ACC20_DEPLOY')
$Title = 'VCGC 整合 · 全景檢視 · SSOT · 收尾'

# ---------- ① 降壓(只動自己的行程)· 找整合包 · 展開到暫存 · 找 01_VCGC ----------
[System.GC]::Collect(); [System.GC]::WaitForPendingFinalizers()
$saved = @{ PYTHONUTF8 = $env:PYTHONUTF8; VIA_FROM_VCGC = $env:VIA_FROM_VCGC }
$env:PYTHONUTF8 = '1'; $env:VIA_FROM_VCGC = 'YES'
$ownStage = $false
if (-not $Stage) {
  if (-not $Zip) {
    $dl = @((Join-Path $HOME 'Downloads'), (Join-Path $HOME 'OneDrive' 'Downloads')) | Where-Object { Test-Path -LiteralPath $_ }
    $z = $dl | ForEach-Object { Get-ChildItem -LiteralPath $_ -Filter 'VIA_VCGC_Integrate_*.zip' -File -ErrorAction SilentlyContinue } |
      Sort-Object LastWriteTime | Select-Object -Last 1
    if (-not $z) { Write-Host '[停] 下載夾裡沒有 VIA_VCGC_Integrate_*.zip' -ForegroundColor Red; return }
    $Zip = $z.FullName
  }
  $Stage = Join-Path ([System.IO.Path]::GetTempPath()) ("vcgc_stage_{0}" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
  try { Expand-Archive -LiteralPath $Zip -DestinationPath $Stage -Force -ErrorAction Stop; $ownStage = $true }
  catch { Write-Host "[停] 整合包展不開:$($_.Exception.Message)" -ForegroundColor Red; return }
}
$tool = Get-ChildItem -LiteralPath (Join-Path $Stage 'docs' 'handoff' 'ai') -Filter 'VCGC_ZipIntegrate_v*.py' -ErrorAction SilentlyContinue |
  Sort-Object { [int]([regex]::Match($_.BaseName, '_v(\d+)$').Groups[1].Value) } | Select-Object -Last 1
if (-not $tool) { Write-Host "[停] 整合包裡沒有 docs\handoff\ai\VCGC_ZipIntegrate_v*.py($Stage)" -ForegroundColor Red; return }
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { Write-Host '[停] 找不到 python' -ForegroundColor Red; return }
$args2 = @('-X', 'utf8', $tool.FullName, 'run', '--finish')
if ($Via) { $args2 += @('--via', $Via) }
$srcDir = if ($Zip) { [System.IO.Path]::GetDirectoryName($Zip) } else { '' }
if ($srcDir) { $args2 += @('--src', $srcDir) }
Write-Host "$Title · 包 $(if ($Zip) { Split-Path -Leaf $Zip } else { '(-Stage)' }) · 工具 $($tool.Name) · 加速器 20" -ForegroundColor Cyan

# ---------- ② 非阻塞執行 + 動態進度條 ----------
# [AST-ANCHOR: VCGC_PROGRESS_UI]
$psi = [System.Diagnostics.ProcessStartInfo]::new($py)
foreach ($a in $args2) { $psi.ArgumentList.Add($a) }
$psi.WorkingDirectory = $Stage; $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true
$psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8; $psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
$outQ = [System.Collections.Concurrent.ConcurrentQueue[string]]::new()
$errQ = [System.Collections.Concurrent.ConcurrentQueue[string]]::new()
$proc = [System.Diagnostics.Process]::new(); $proc.StartInfo = $psi
$hOut = Register-ObjectEvent -InputObject $proc -EventName OutputDataReceived -MessageData $outQ -Action { if ($null -ne $EventArgs.Data) { $Event.MessageData.Enqueue($EventArgs.Data) } }
$hErr = Register-ObjectEvent -InputObject $proc -EventName ErrorDataReceived -MessageData $errQ -Action { if ($null -ne $EventArgs.Data) { $Event.MessageData.Enqueue($EventArgs.Data) } }
$t0 = Get-Date; $pct = 0; $msg = '啟動'; $tStep = Get-Date; $steps = 0
$errs = [System.Collections.Generic.List[string]]::new(); $tick = 0; $peak = 0
try {
  [void]$proc.Start()
  try { $proc.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal } catch { }
  $proc.BeginOutputReadLine(); $proc.BeginErrorReadLine()
  while (-not $proc.HasExited -or -not $errQ.IsEmpty) {
    $line = $null
    while ($errQ.TryDequeue([ref]$line)) {
      $m = [regex]::Match($line, '\[PROGRESS:(\d+)%\]\s*(.*)')
      if ($m.Success) {
        if ($m.Groups[2].Value -ne $msg) { $tStep = Get-Date; $steps++ }
        $pct = [math]::Max($pct, [int]$m.Groups[1].Value); $msg = $m.Groups[2].Value      # 只往前不倒退
      } elseif ($line.Trim()) { $errs.Add($line) }
    }
    $tick++
    if ($tick % 5 -eq 0) { try { $proc.Refresh(); $peak = [math]::Max($peak, [math]::Round($proc.PeakWorkingSet64 / 1MB)) } catch { } }
    $acc = if ($msg -match '\b(ACC\d{2}_[A-Z]+)') { $Matches[1] + ' + ' + $Accel20[$tick % 20] } else { $Accel20[$tick % 20] }
    $el = (Get-Date) - $t0; $st = [int]((Get-Date) - $tStep).TotalSeconds
    $eta = if ($pct -gt 2 -and $pct -lt 100) { [TimeSpan]::FromSeconds([math]::Max(0, $el.TotalSeconds * (100 - $pct) / $pct)).ToString('mm\:ss') } else { '--:--' }
    $fill = [int]($pct / 5); $bar = ('█' * $fill) + ('░' * (20 - $fill))
    Write-Progress -Activity $Title -Status "$pct% · $msg" -PercentComplete ([math]::Min(100, $pct)) -CurrentOperation "$acc · 本步 ${st}s · ETA $eta"
    $w = [math]::Max(40, [Console]::WindowWidth - 1)
    $txt = "[$bar] {0,3}% | {1,-26} | {2} · {3}s | 總 {4:mm\:ss} | ETA {5}" -f $pct, $acc, $msg, $st, $el, $eta
    if ($txt.Length -gt $w) { $txt = $txt.Substring(0, $w) }
    Write-Host ("`r" + $txt.PadRight($w)) -NoNewline -ForegroundColor DarkCyan
    Start-Sleep -Milliseconds 200
  }
  $proc.WaitForExit()
} finally {
  Write-Host ''
  Write-Progress -Activity $Title -Completed
  Unregister-Event -SourceIdentifier $hOut.Name -ErrorAction SilentlyContinue; Unregister-Event -SourceIdentifier $hErr.Name -ErrorAction SilentlyContinue
  if (-not $proc.HasExited) { try { $proc.Kill($true) } catch { } }       # 只收自己開的子行程(Ctrl+C 時)
}
$rc = $proc.ExitCode; $el = (Get-Date) - $t0
$outLines = [System.Collections.Generic.List[string]]::new(); $o = $null
while ($outQ.TryDequeue([ref]$o)) { $outLines.Add($o) }

# ---------- ③ 收尾:黃 = 貼回 AI · 紅 = 錯誤 · 摘要 ----------
Write-Host '──── 貼回 AI(paste 包)────' -ForegroundColor Yellow
foreach ($l in $outLines) { if ($l -match '^\s+RED\b|\bRED\b.*·|Traceback') { Write-Host $l -ForegroundColor Red } else { Write-Host $l -ForegroundColor Yellow } }
foreach ($e in ($errs | Where-Object { $_ -notmatch '^\s*$' } | Select-Object -Last 10)) { Write-Host "  [stderr] $e" -ForegroundColor Red }
$red = @($outLines | Where-Object { $_ -match '^\s+RED\b' }).Count
$head = $outLines | Where-Object { $_ -match '^\[VCGC_ZipIntegrate' } | Select-Object -First 1
Write-Host ('──── 摘要:工作數 {0} · 結束碼 {1} · 紅 {2} · 耗時 {3:mm\:ss} · 執行緒 {4} · 記憶體峰值 {5} MB · 執行中加速器 20(ACC01–ACC20)· 子行程 BelowNormal' -f `
  $steps, $rc, $red, $el, [Environment]::ProcessorCount, $peak) -ForegroundColor Cyan
if ($head) { Write-Host "  $head" -ForegroundColor Cyan }
$viaDir = if ($Via) { $Via } elseif ($head -match '01_VCGC = (.+)$') { $Matches[1].Trim() } else { '' }
$page = if ($viaDir) { Join-Path $viaDir 'VIA_Reports' 'vcgc' 'integrate' 'INTEGRATE_latest.html' } else { '' }
if (-not $NoOpen -and $page -and (Test-Path -LiteralPath $page)) { Invoke-Item -LiteralPath $page }
$portal = if ($viaDir) { Join-Path $viaDir 'VIA_Reports' 'VIA_UI_latest.html' } else { '' }     # 三系統入口頁(VCGC · VDF · VRN 各自報的 U/I)
if (-not $NoOpen -and $portal -and (Test-Path -LiteralPath $portal)) { Invoke-Item -LiteralPath $portal }
# 環境還原 · 收自己的暫存夾
foreach ($k in $saved.Keys) { if ($null -eq $saved[$k]) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue } else { Set-Item "Env:$k" $saved[$k] } }
if ($ownStage) { Remove-Item -LiteralPath $Stage -Recurse -Force -ErrorAction SilentlyContinue }
