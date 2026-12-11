# CELERITAS-TEMPLATE-JOIN v1
#Requires -Version 7.0
# Invoke-VCGC-EngineIntake-v0100.ps1 — NLP 引擎下載件:清點 · 注入檢視 · AST 類別分類 · 模塊化計畫(一支 PS 跑完)
# 操作員 2026-12-11:「用 vcgc 工具去清點並模塊化這些 NLP 引擎,情景是檢視注入 AST 類別分類 … 一個 PS TO HANDLE ALL 20 個加速器 動態進度條 不卡斷」
# 本檔只啟動與渲染(L117 · REQ266):邏輯全在 docs/handoff/ai/VCGC_EngineIntake 尾版(只讀 · 不執行來源 · 零網路)。
#   ① 降壓:只動自己的行程(GC · TEMP);python 子行程 BelowNormal 優先序 → 電腦不卡
#   ② 非阻塞:python 在背景跑,本殼每 0.2 秒讀它 stderr 的 [PROGRESS:NN%] 畫進度條(20 加速器代碼輪流顯示)
#   ③ 收尾:黃字 = 貼回 AI 的 paste 包;紅字 = 錯誤;摘要 = 工作數 · 過 · 敗 · 耗時 · 執行緒 · 記憶體 · 執行中加速器;自動開 HTML
# 用法(不用填路徑,清單已內建):pwsh -File Invoke-VCGC-EngineIntake-v0100.ps1   · 換清單:-Src 'C:\a','C:\b'   · 不開頁:-NoOpen
[CmdletBinding()]
param([string[]]$Src = @(), [string]$Root = '', [switch]$NoOpen)
# ===== [VIA:PS-ACCEL:v0101] PS 25 加速器橋(B531 全樹導入;graceful 缺席零影響) =====
try { $VIAPSAccelProbe = if ($PSScriptRoot) { $PSScriptRoot } else { 'C:\Users\tonyk\OneDrive\Documents\movies-dataset\VeritasIntelligenceAnalytics' }
  while ($VIAPSAccelProbe -and (Split-Path $VIAPSAccelProbe -Parent)) { $m = Join-Path $VIAPSAccelProbe "supportive modules\VIA_PS_Accel_Module.ps1"; if (Test-Path $m) { . $m; break }; $VIAPSAccelProbe = Split-Path $VIAPSAccelProbe -Parent } } catch { }
# ===== [VIA:PS-ACCEL:END] =====
# [AST-ANCHOR: VCGC_ACCEL_HEADER]
$ErrorActionPreference = 'Continue'
$DefaultSrc = @(
  'C:\新增資料夾\新增資料夾\VRN_ENG078_NLPOneBridge_v0100.py'
  'C:\新增資料夾\新增資料夾\evidence_b529_nlp_vrn_vdf'
  'C:\新增資料夾\新增資料夾\evidence_b532_unified_nlp'
  'C:\新增資料夾\新增資料夾\nlp_pipeline'
  'C:\新增資料夾\新增資料夾\VIA_NLP_Fusion'
  'C:\新增資料夾\新增資料夾\VIA_NLP_System'
  'C:\新增資料夾\新增資料夾\CGC_MDL197_NlpOneEngine_v0100.py'
  'C:\新增資料夾\新增資料夾\NLP_SystemManager_v0100.py'
  'C:\新增資料夾\新增資料夾\NLP_VRN_VDF_latest.json'
  'C:\新增資料夾\新增資料夾\NLP_VRN_VDF_RESULT.md'
  'C:\新增資料夾\新增資料夾\pasted_file_JBQXDR_VIA_Discussion_Reconstruction_Package(1).zip'
  'C:\新增資料夾\新增資料夾\SUP_MDL866_VIAUnifiedNLPOrchestrator_v0108.py'
  'C:\新增資料夾\新增資料夾\SUP_MDL866_VIAUnifiedNLPOrchestrator_v0114.py'
  'C:\新增資料夾\新增資料夾\Veritas_Universal_Semantic_Intelligence_Plugin_Engine_v0100_FINAL.zip'
  'C:\新增資料夾\新增資料夾\VIA_NLP_Application_System_v1.8.0.zip'
  'C:\新增資料夾\新增資料夾\VIA_NLP_OneEngine_v1.5.0.zip'
  'C:\新增資料夾\新增資料夾\VIA_NLP_OneEngine_v1_9_0.py'
  'C:\新增資料夾\新增資料夾\VIA_NLP_OneEngine_v1_9_0_bundle.zip'
  'C:\新增資料夾\新增資料夾\VIA-NLP-v5__VIA-ENG-018-VIA-ENLP__VIA-ENG-019-VIA-CCIS__VIA-ENG-020-VIA-DTES__1539d8fbbba14593.zip'
)
$Accel20 = @('ACC01_AST','ACC02_SEM','ACC03_HYDRA','ACC04_TOPO','ACC05_SANDBOX','ACC06_FIX','ACC07_PANO','ACC08_SSOT','ACC09_MATRIX','ACC10_CLUSTER',
             'ACC11_PERF','ACC12_SYNC','ACC13_ROLLBACK','ACC14_RATCHET','ACC15_ORDER','ACC16_PROG','ACC17_NARR','ACC18_NONBLOCK','ACC19_MULTI','ACC20_DEPLOY')

# ---------- ① 降壓(只動自己的行程)· 找根 · 找尾版 ----------
[System.GC]::Collect(); [System.GC]::WaitForPendingFinalizers()
$saved = @{ PYTHONUTF8 = $env:PYTHONUTF8; VIA_FROM_VCGC = $env:VIA_FROM_VCGC; TMP = $env:TMP }
$env:PYTHONUTF8 = '1'; $env:VIA_FROM_VCGC = 'YES'
$cands = @($Root,
  $(if ($PSScriptRoot) { Split-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) -Parent }),
  'C:\Users\tonyk\OneDrive\Documents\movies-dataset\VeritasIntelligenceAnalytics',
  (Join-Path $HOME 'OneDrive\Documents\VeritasIntelligenceAnalytics\01_VCGC')) | Where-Object { $_ }
$VIA = $cands | Where-Object { Test-Path -LiteralPath (Join-Path $_ 'docs\handoff\ai') } | Select-Object -First 1
if (-not $VIA) { Write-Host '[停] 找不到 VIA 根(movies-dataset\VeritasIntelligenceAnalytics 或 01_VCGC)' -ForegroundColor Red; return }
$tool = Get-ChildItem -LiteralPath (Join-Path $VIA 'docs\handoff\ai') -Filter 'VCGC_EngineIntake_v*.py' -ErrorAction SilentlyContinue |
  Sort-Object { [int]([regex]::Match($_.BaseName, '_v(\d+)$').Groups[1].Value) } | Select-Object -Last 1
if (-not $tool) { Write-Host "[停] $VIA 裡沒有 VCGC_EngineIntake_v*.py(先把倉更新到含 PR #913 的版本)" -ForegroundColor Red; return }
$py = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $py) { Write-Host '[停] 找不到 python' -ForegroundColor Red; return }
$srcs = if ($Src.Count) { $Src } else { $DefaultSrc }
$present = @($srcs | Where-Object { Test-Path -LiteralPath $_ })
$missing = @($srcs | Where-Object { -not (Test-Path -LiteralPath $_) })
$listFile = Join-Path ([System.IO.Path]::GetTempPath()) ("vcgc_intake_{0}.txt" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
[System.IO.File]::WriteAllLines($listFile, [string[]]$srcs, [System.Text.UTF8Encoding]::new($false))
Write-Host "VCGC 引擎清點 · 根 $VIA · 工具 $($tool.Name) · 來源 $($srcs.Count)(在 $($present.Count) · 不在 $($missing.Count))" -ForegroundColor Cyan

# ---------- ② 非阻塞執行 + 動態進度條 ----------
# [AST-ANCHOR: VCGC_PROGRESS_UI]
$psi = [System.Diagnostics.ProcessStartInfo]::new($py)
foreach ($a in @('-X', 'utf8', $tool.FullName, 'run', '--list', $listFile, '--scenario', 'nlp')) { $psi.ArgumentList.Add($a) }
$psi.WorkingDirectory = $VIA; $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true
$psi.StandardOutputEncoding = [System.Text.Encoding]::UTF8; $psi.StandardErrorEncoding = [System.Text.Encoding]::UTF8
$outQ = [System.Collections.Concurrent.ConcurrentQueue[string]]::new()
$errQ = [System.Collections.Concurrent.ConcurrentQueue[string]]::new()
$proc = [System.Diagnostics.Process]::new(); $proc.StartInfo = $psi
$hOut = Register-ObjectEvent -InputObject $proc -EventName OutputDataReceived -MessageData $outQ -Action { if ($null -ne $EventArgs.Data) { $Event.MessageData.Enqueue($EventArgs.Data) } }
$hErr = Register-ObjectEvent -InputObject $proc -EventName ErrorDataReceived -MessageData $errQ -Action { if ($null -ne $EventArgs.Data) { $Event.MessageData.Enqueue($EventArgs.Data) } }
$t0 = Get-Date; $pct = 0; $msg = '啟動'; $errs = [System.Collections.Generic.List[string]]::new(); $tick = 0
try {
  [void]$proc.Start()
  try { $proc.PriorityClass = [System.Diagnostics.ProcessPriorityClass]::BelowNormal } catch { }
  $proc.BeginOutputReadLine(); $proc.BeginErrorReadLine()
  while (-not $proc.HasExited -or -not $errQ.IsEmpty) {
    $line = $null
    while ($errQ.TryDequeue([ref]$line)) {
      $m = [regex]::Match($line, '\[PROGRESS:(\d+)%\]\s*(.*)')
      if ($m.Success) { $pct = [int]$m.Groups[1].Value; $msg = $m.Groups[2].Value } elseif ($line.Trim()) { $errs.Add($line) }
    }
    $tick++; $acc = $Accel20[$tick % 20]
    $el = (Get-Date) - $t0
    $eta = if ($pct -gt 2) { [TimeSpan]::FromSeconds([math]::Max(0, $el.TotalSeconds * (100 - $pct) / $pct)).ToString('mm\:ss') } else { '--:--' }
    $fill = [int]($pct / 5); $bar = ('█' * $fill) + ('░' * (20 - $fill))
    Write-Progress -Activity 'VCGC 引擎清點 · 注入 · AST 分類' -Status "$pct% · $msg" -PercentComplete $pct -CurrentOperation "$acc · ETA $eta"
    $w = [math]::Max(40, [Console]::WindowWidth - 1)
    $txt = "[$bar] {0,3}% | {1,-14} | {2} | ETA {3}" -f $pct, $acc, $msg, $eta
    if ($txt.Length -gt $w) { $txt = $txt.Substring(0, $w) }
    Write-Host ("`r" + $txt.PadRight($w)) -NoNewline -ForegroundColor DarkCyan
    Start-Sleep -Milliseconds 200
  }
  $proc.WaitForExit()
} finally {
  Write-Host ''
  Write-Progress -Activity 'VCGC 引擎清點 · 注入 · AST 分類' -Completed
  Unregister-Event -SourceIdentifier $hOut.Name -ErrorAction SilentlyContinue; Unregister-Event -SourceIdentifier $hErr.Name -ErrorAction SilentlyContinue
}
$rc = $proc.ExitCode; $el = (Get-Date) - $t0
$peak = 0; try { $peak = [math]::Round($proc.PeakWorkingSet64 / 1MB) } catch { }
$outLines = [System.Collections.Generic.List[string]]::new(); $o = $null
while ($outQ.TryDequeue([ref]$o)) { $outLines.Add($o) }

# ---------- ③ 收尾:黃 = 貼回 AI · 紅 = 錯誤 · 摘要 ----------
Write-Host '──── 貼回 AI(paste 包)────' -ForegroundColor Yellow
foreach ($l in $outLines) { if ($l -match '^\s+RED\b|\[讀不到\]|\bRED\b.*·') { Write-Host $l -ForegroundColor Red } else { Write-Host $l -ForegroundColor Yellow } }
foreach ($x in $missing) { Write-Host "  [不在] $x" -ForegroundColor Red }
foreach ($e in ($errs | Select-Object -Last 10)) { Write-Host "  [stderr] $e" -ForegroundColor Red }
$head = $outLines | Select-Object -First 1
Write-Host ('──── 摘要:工作數 {0} · 過 rc {1} · 敗 {2} · 耗時 {3:mm\:ss} · 執行緒 {4} · 記憶體峰值 {5} MB · 執行中加速器 20(ACC01–ACC20)· 子行程 BelowNormal' -f `
  $srcs.Count, $rc, ($missing.Count + $errs.Count), $el, [Environment]::ProcessorCount, $peak) -ForegroundColor Cyan
Write-Host "  $head" -ForegroundColor Cyan
$page = Join-Path $VIA 'VIA_Reports\vcgc\intake\INTAKE_latest.html'
if (-not $NoOpen -and (Test-Path -LiteralPath $page)) { Invoke-Item -LiteralPath $page }
# 環境還原
foreach ($k in $saved.Keys) { if ($null -eq $saved[$k]) { Remove-Item "Env:$k" -ErrorAction SilentlyContinue } else { Set-Item "Env:$k" $saved[$k] } }
Remove-Item -LiteralPath $listFile -ErrorAction SilentlyContinue
