#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0136 — 薄尾(v0135 以前一字不動):舊短令用到才載 · profile-check 抓 Register 鏈與慢設定檔

操作員 2026-12-05 主機實測(v0135 profile-check --measure --segments):整份設定檔 16–29 秒,第 2 行一段就 20–25 秒——
那行點源 Register-VIA-Commands 尾版,而每一版又先點源前一版,一開 PS 就載整條鏈(60 檔以上)。中樞 emit 只定義 57 個
指令,Register 鏈定義 226 個;直接拿掉那行會少約 200 個舊短令。操作員選「Build v0109(Recommended)」:
  舊短令用到才載    本中樞 emit(stdout 與 emit 快取兩條路一樣)在函式定義後面加一段:Register 鏈裡定義、本中樞沒定義的
                    via / vdf / vrn / vcgc / vqg / vap / activate 開頭的指令,各給一個小殼 function global:<名> {
                    Invoke-VIALegacy '<名>' @args }。只有本窗還沒有這個名字時才定義(設定檔自己的 vrn 等函式照留)。
                    Invoke-VIALegacy 開一個子 pwsh(同一支 pwsh · -NoProfile),點源 Register 尾版再跑那個指令(約 20 秒,
                    只有用到的那一次)。要整窗都用舊短令:在提示字元打 . $VIARegister(全域點源,跟舊設定檔一樣)。
  快取鍵            多一節:Register 尾版的 名稱:長度:Ticks(PS 端同式)。git pull 帶進新 Register 尾版 → 下次開 PS 重生。
  ProfileLoader     不用新版:v0108 已經是「讀快取 → 沒命中叫中樞」,小殼跟著快取走。(原本講的 loader v0109 不需要。)
  設定檔怎麼改      用既有的 via-setup(v0102 起):先備份 $PROFILE、Register 那行改註解(不刪)、檔尾加 loader 區塊、
                    前後各量一次「新開 pwsh 錯誤數 · 載入毫秒」,錯誤變多就自動還原;要復原 via-setup --unslim。本中樞不寫 $PROFILE。
  ui profile-check  多抓兩件事轉黃:(1) 設定檔還在點源 Register-VIA-Commands(每開 PS 載整條鏈)→ 指向 via-setup;
                    (2) --measure 量到整份設定檔超過 3000 毫秒。v0135 在 29 秒時還報綠(只看得到中樞那條),這版照實轉黃。
                    收據多 legacy_stubs(小殼個數)。
不改任何系統的檔與冊 · 不寫 $PROFILE · 不開同意閘 · 不安裝 · 快取只寫在使用者本機 LocalApplicationData\\VIA\\profile_cache\\。
"""
from __future__ import annotations

# ===== [VIA:ACCEL-BRIDGE:v0100] SuperAccel 加速器橋(批102 全樹導入令;graceful 零行為變更) =====
try:
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_p = _sa_Path(__file__).resolve()
    while _sa_p.parent != _sa_p:
        if (_sa_p / "supportive modules" / "VIA_SuperAccel_Module.py").exists():
            _sa_sys.path.insert(0, str(_sa_p / "supportive modules"))
            break
        _sa_p = _sa_p.parent
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
HUB_GIVEN = Path(os.path.abspath(__file__))  # 跟 ProfileLoader 的 $VIAHub.FullName 同一個寫法(不解 symlink / junction)
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0136"
REG_FAMILY = "Register-VIA-Commands"
REG_REF = re.compile(r"Register-VIA-Commands-v(\d{4})\.ps1", re.I)
LEGACY_NAME = re.compile(r"(?i)(?:via|vdf|vrn|vcgc|vqg|vap|activate)(?:[-_][A-Za-z0-9_-]+)?")
DEF_RX = re.compile(r"(?im)^\s*function\s+(?:global:|script:)?([A-Za-z][\w-]*)")
ALIAS_RX = re.compile(r"(?im)\b(?:Set|New)-Alias\s+(?:-Name\s+)?['\"]?([A-Za-z][\w-]*)")
EMIT_DEF = re.compile(r"function\s+global:([A-Za-z][\w-]*)")
SLOW_PROFILE_MS = 3000
LEGACY_FN = "Invoke-VIALegacy"
HERE_FN = "Invoke-VIALegacyHere"   # 會改本窗(資料夾 · PATH · 環境變數 · $global:)的舊短令:在本窗載 Register 鏈再跑(Codex P2)
MUTATE_RX = re.compile(r"(?im)\b(?:Set-Location|Push-Location|Pop-Location|cd|chdir|sl)\b|\$env:\w+\s*\+?=|Set-Item\s+(?:-Path\s+)?['\"]?env:"
                       r"|SetEnvironmentVariable|\$global:\w+\s*\+?=|Set-Variable\b[^\n]*-Scope\s+Global|Import-Module|Activate\.ps1|conda\s+activate")
# 本窗擁有的非同步工作:背景 runspace / 事件訂閱 / 工作 / 非模態視窗 —— 子 pwsh 一結束就跟著消失,也要在本窗跑(Codex P2:via-matrix 的 WPF BeginInvoke)
ASYNC_RX = re.compile(r"(?i)\.BeginInvoke\s*\(|Register-(?:Object|Engine|Wmi)Event\b|Start-(?:Thread)?Job\b|RunspaceFactory|\.Show\s*\(\s*\)")
# 載入器撞名改名:("function global:" + $m + " {") → ("function global:" + $m + "-grok {")(Register v0243 Import-VIAGrokMatrix;Codex P2)
RENAME_RX = re.compile(r"""\(\s*["']function global:["']\s*\+\s*\$(\w+)\s*\+\s*["']\s*\{["']\s*\)\s*,\s*"""
                       r"""\(\s*["']function global:["']\s*\+\s*\$\1\s*\+\s*["']([\w-]+)\s*\{["']\s*\)""")
GLOBAL_DEF = re.compile(r"(?im)^\s*function\s+global:([A-Za-z][\w-]*)")
ALIAS_TO = re.compile(r"(?im)\b(?:Set|New)-Alias\s+(?:-Name\s+)?['\"]?([A-Za-z][\w-]*)['\"]?\s+(?:-Value\s+)?['\"]?([A-Za-z][\w-]*)")


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
if PRIOR_PATH.stem in sys.modules:
    PRIOR = sys.modules[PRIOR_PATH.stem]
else:
    _spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem, PRIOR_PATH)
    PRIOR = importlib.util.module_from_spec(_spec)
    sys.modules[PRIOR_PATH.stem] = PRIOR
    _spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


CMD_HOME, TAIL_HOME = PRIOR.CMD_HOME, PRIOR.TAIL_HOME
UI_DIR, ZH = PRIOR.UI_DIR, PRIOR.ZH
atomic_write, load_prefs, prefs_path, _arg = PRIOR.atomic_write, PRIOR.load_prefs, PRIOR.prefs_path, PRIOR._arg
_psq, ps_ticks, via_root, menu_cond = PRIOR._psq, PRIOR.ps_ticks, PRIOR.via_root, PRIOR.menu_cond
KEY_RX, default_cache_path, loader_tail = PRIOR.KEY_RX, PRIOR.default_cache_path, PRIOR.loader_tail
LOADER_CACHE_MIN, NOT_CACHED_FIX, profile_uses_cache = PRIOR.LOADER_CACHE_MIN, PRIOR.NOT_CACHED_FIX, PRIOR.profile_uses_cache
_HUB_ROUTE_PREV = CMD_HOME.main


# ---------------------------------------------------------------- Register 鏈:尾版 · 整條鏈 · 舊短令名單
def register_tail(folder: Path = HERE) -> Path | None:
    """跟 PS 的 Get-ChildItem -Filter 'Register-VIA-Commands-v*.ps1' | Sort-Object Name | Select-Object -Last 1 同一支。"""
    got = sorted(Path(folder).glob(REG_FAMILY + "-v*.ps1"), key=lambda p: p.name)
    return got[-1] if got else None


def register_chain(tail: Path | None) -> list:
    """從尾版起,檔裡點名的 Register-VIA-Commands-vNNNN.ps1(同夾)一路收:= 開 PS 點源尾版時實際會載的那些檔。"""
    if tail is None:
        return []
    seen, todo = {}, [Path(tail)]
    while todo:
        p = todo.pop()
        if p.name in seen or not p.is_file():
            continue
        seen[p.name] = p
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        todo.extend(p.parent / ("%s-v%s.ps1" % (REG_FAMILY, n)) for n in REG_REF.findall(text))
    return sorted(seen.values(), key=lambda p: p.name)


_PS1_PATH = r"""["']([^"'\n]*?[\w.-]+\.ps1)["']"""
_ASSIGN = re.compile(r"\$(\w+)\s*=\s*(?:Join-Path\s+\S+\s+)?" + _PS1_PATH, re.I)
_LOADVAR = re.compile(r"(?:(?:^|[\s;{(])\.\s+\(?|Import-Module\s+(?:-Name\s+)?|Get-Content\s+(?:-LiteralPath\s+|-Path\s+)?)\$(\w+)\b", re.I | re.M)
_LOADLIT = re.compile(r"(?:(?:^|[\s;{(])\.\s+\(?|Import-Module\s+(?:-Name\s+)?)" + _PS1_PATH, re.I | re.M)
_ROOTVAR = re.compile(r"^(?:\$\{?[\w:]+\}?|\(.*?\))[\\/]", re.I)


def _resolve_ps1(text: str, base: Path, root: Path) -> Path | None:
    """PS 路徑字串 → 檔:開頭的 $VIA / $PSScriptRoot / $env:… 換成倉的 VIA 根(或本檔夾);找不到 = None(不猜)。"""
    rel = text.replace("\\", "/")
    rest = _ROOTVAR.sub("", rel) if _ROOTVAR.match(rel) else rel
    for b in (root, base):
        p = (b / rest) if not Path(rest).is_absolute() else None
        if p is not None and p.is_file():
            return p
    return None


def loaded_scripts(p: Path, root: Path = HERE) -> list:
    """Register 檔在 session 裡載入的其他 .ps1(點源 · Import-Module · 讀內容做 scriptblock;直接或經變數)。只用 & 執行的不算(它的函式不留在窗裡)。"""
    text = p.read_text(encoding="utf-8-sig", errors="replace")
    loaded = {v.lower() for v in _LOADVAR.findall(text)}
    paths = [s for v, s in _ASSIGN.findall(text) if v.lower() in loaded] + _LOADLIT.findall(text)
    out = []
    for s in paths:
        if REG_REF.search(s):
            continue
        f = _resolve_ps1(s, p.parent, root)
        if f is not None and f not in out:
            out.append(f)
    return out


def register_sources(folder: Path = HERE) -> list:
    """Register 鏈 + 鏈上各檔(遞迴)載入的 .ps1:開 PS 點源 Register 尾版後,定義留在窗裡的指令都來自這些檔。"""
    seen, todo = {}, list(register_chain(register_tail(folder)))
    while todo:
        p = todo.pop(0)
        if p in seen:
            continue
        seen[p] = 1
        todo.extend(f for f in loaded_scripts(p, Path(folder)) if f not in seen)
    return list(seen)


def renamed_names(folder: Path = HERE) -> dict:
    """載入器撞名改名後才出現的指令:{新名(小寫): (來源檔, 原名)}。原文找不到新名,要照載入器的改名規則算(Codex P2:via-env-grok · via-entry-grok)。
    規則:Register 鏈任一檔有 ("function global:" + $m + " {") → ("function global:" + $m + "<尾綴> {") 的取代;
    被改的是鏈上載入的腳本(不是 Register 各版本身)裡 function global: 的名字,而 Register 鏈也定義了它(撞名)。"""
    srcs = register_sources(folder)
    texts = {p: p.read_text(encoding="utf-8-sig", errors="replace") for p in srcs}
    suffixes = sorted({m.group(2) for t in texts.values() for m in RENAME_RX.finditer(t)})
    if not suffixes:
        return {}
    chain = set(register_chain(register_tail(folder)))
    mine = {n.lower() for p in chain for n in DEF_RX.findall(texts.get(p, ""))}
    out = {}
    for p, t in texts.items():
        if p in chain:   # 改名只發生在載入器讀進來的腳本(撞到 Register 鏈自己的名字);鏈上各版互相重定義不算
            continue
        for n in GLOBAL_DEF.findall(t):
            if n.lower() not in mine:
                continue
            for suf in suffixes:
                out.setdefault((n + suf).lower(), (p, n))
    return out


def legacy_names(folder: Path = HERE, emitted=()) -> list:
    """Register 鏈(含它載入的 .ps1)定義的舊短令(函式 + 別名),去掉本中樞已經定義的;只收 via / vdf / vrn / vcgc / vqg / vap / activate 開頭。"""
    have = {n.lower() for n in emitted}
    out = {}
    for p in register_sources(folder):
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        for n in DEF_RX.findall(text) + ALIAS_RX.findall(text):
            if LEGACY_NAME.fullmatch(n) and n.lower() not in have:
                out.setdefault(n.lower(), n)
    for low, (_p, n) in renamed_names(folder).items():
        new = low if not n else n + low[len(n):]
        if LEGACY_NAME.fullmatch(new) and low not in have:
            out.setdefault(low, new)
    return sorted(out.values(), key=str.lower)


def session_names(folder: Path = HERE) -> set:
    """會改呼叫端視窗的舊短令(小寫):函式本體(到下一個 function 為止)有換資料夾 / 設環境變數 / PATH / $global: / 匯入模組 / 啟動虛擬環境,
    或開本窗擁有的非同步工作(BeginInvoke · 事件訂閱 · Start-Job · 非模態 .Show();子 pwsh 一結束就消失);
    本體呼叫了上述函式的也算(遞移到不再增加;Codex P2:via-env-grok 呼叫 via-path);別名指到這種函式的也算。
    寧可多判(多判只是改在本窗跑,結果一樣),不漏判。"""
    bodies, alias = {}, {}
    for p in register_sources(folder):
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        hits = list(DEF_RX.finditer(text))
        for i, m in enumerate(hits):
            body = text[m.end(): hits[i + 1].start() if i + 1 < len(hits) else len(text)]
            bodies.setdefault(m.group(1).lower(), []).append(body)
        for a, t in ALIAS_TO.findall(text):
            alias[a.lower()] = t.lower()
    for low, (p, n) in renamed_names(folder).items():   # 改名的指令照它在那支檔裡的本體判
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        hits = list(DEF_RX.finditer(text))
        for i, m in enumerate(hits):
            if m.group(1).lower() == n.lower():
                bodies.setdefault(low, []).append(text[m.end(): hits[i + 1].start() if i + 1 < len(hits) else len(text)])
    out = {n for n, bs in bodies.items() if any(MUTATE_RX.search(b) or ASYNC_RX.search(b) for b in bs)}
    while True:   # 呼叫會改本窗的函式(或指到它的別名)= 自己也要在本窗跑
        hot = out | {a for a, t in alias.items() if t in out}
        call = re.compile(r"(?i)(?<![\w$:.-])(?:" + "|".join(sorted(map(re.escape, hot), key=len, reverse=True)) + r")(?![\w-])") if hot else None
        add = {n for n, bs in bodies.items() if n not in out and call and any(call.search(b) for b in bs)}
        if not add:
            break
        out |= add
    return out | {a for a, t in alias.items() if t in out}


def legacy_block(folder: Path = HERE, emitted=()) -> list:
    """PS 程式碼(只有 ASCII):$VIARegister · Invoke-VIALegacy(子 pwsh 點源 Register 尾版再跑)· 每個舊短令一個小殼(本窗沒有才定義)。"""
    names = legacy_names(folder, emitted)
    if not names:
        return []
    d = _psq(Path(folder))
    tail = ("(Get-ChildItem -LiteralPath %s -Filter %s -File -ErrorAction Ignore | Sort-Object Name | Select-Object -Last 1).FullName"
            % (d, _psq(REG_FAMILY + "-v*.ps1")))
    lines = [
        "$global:VIARegister = %s" % tail,
        "function global:%s {" % LEGACY_FN,
        "  $n = [string]$args[0]; $rest = @($args | Select-Object -Skip 1); $r = %s" % tail,
        "  if (-not $r) { Write-Host '[VIA] Register-VIA-Commands-v*.ps1 not found (git pull?)' -ForegroundColor Yellow; return }",
        "  Write-Host \"[VIA] $n -> child pwsh loads the Register chain first (~20 s). Whole window: . `$VIARegister\" -ForegroundColor DarkGray",
        # 子 pwsh 把舊短令記下的 $LASTEXITCODE(或失敗的 $?)帶回呼叫端(Codex P2;-Command 預設只回 0/1)
        "  & (Get-Process -Id $PID).Path -NoLogo -NoProfile -Command { param($r, $n, $a) . $r; $global:LASTEXITCODE = 0; & $n @a; $ok = $?",
        "    if ($global:LASTEXITCODE) { exit $global:LASTEXITCODE }; if (-not $ok) { exit 1 } } -args $r, $n, $rest",
        "}",
        # 會改本窗的舊短令:在本函式這一層點源 Register 尾版(連帶它載入的 .ps1)再跑 → Set-Location / $env: / PATH / $global: 留在呼叫端視窗
        "function global:%s {" % HERE_FN,
        "  $__viaN = [string]$args[0]; $__viaRest = @($args | Select-Object -Skip 1); $__viaR = %s" % tail,
        "  if (-not $__viaR) { Write-Host '[VIA] Register-VIA-Commands-v*.ps1 not found (git pull?)' -ForegroundColor Yellow; return }",
        "  Write-Host \"[VIA] $__viaN changes this window -> loads the Register chain here first (~20 s).\" -ForegroundColor DarkGray",
        # 點源前記下本窗已有、不是小殼的函式與全部別名;點源後被 function global: / Set-Alias 蓋掉的還原(中樞 via-ui · 使用者自訂;Codex P2)
        "  $__viaKeepF = @{}; foreach ($__viaF in @(Get-ChildItem -Path function:)) {",
        "    if ($__viaF.Name -like 'Invoke-VIALegacy*' -or $__viaF.Definition -notmatch 'Invoke-VIALegacy') {",
        "      $__viaKeepF[$__viaF.Name] = $__viaF.ScriptBlock } }",
        "  $__viaKeepA = @{}; foreach ($__viaA in @(Get-ChildItem -Path alias:)) { $__viaKeepA[$__viaA.Name] = $__viaA.Definition }",
        "  $__viaVars = @{}; foreach ($__viaV in @(Get-Variable -Scope Local)) { $__viaVars[$__viaV.Name] = 1 }",
        "  . $__viaR",
        # 點源落在本函式這一層:鏈裡沒寫 global: 的函式(Invoke-VIAPython 等)· 變數 · 別名升到全域,函式返回後照樣在(Codex P1)
        "  foreach ($__viaF in @(Get-ChildItem -Path function:)) {",
        "    if (-not $__viaKeepF.ContainsKey($__viaF.Name)) {",
        "      $__viaNow = Get-Item -LiteralPath \"function:global:$($__viaF.Name)\" -ErrorAction Ignore",
        "      if (-not $__viaNow -or -not [object]::ReferenceEquals($__viaNow.ScriptBlock, $__viaF.ScriptBlock)) {",
        "        Set-Item -LiteralPath \"function:global:$($__viaF.Name)\" -Value $__viaF.ScriptBlock -ErrorAction Ignore } } }",
        "  foreach ($__viaV in @(Get-Variable -Scope Local)) {",
        "    if (-not $__viaVars.ContainsKey($__viaV.Name) -and $__viaV.Name -notlike '__via*'",
        "        -and $__viaV.Name -notin @('_', 'PSItem', 'foreach', 'switch', 'input', 'args', 'this', 'matches', 'LASTEXITCODE', '?')) {",
        "      Set-Variable -Name $__viaV.Name -Value $__viaV.Value -Scope Global -Force -ErrorAction Ignore } }",
        "  foreach ($__viaA in @(Get-Alias -Scope Local -ErrorAction Ignore)) {",
        "    if (-not $__viaKeepA.ContainsKey($__viaA.Name)) {",
        "      Set-Alias -Name $__viaA.Name -Value $__viaA.Definition -Scope Global -Force -ErrorAction Ignore } }",
        "  foreach ($__viaK in @($__viaKeepF.Keys)) {",
        "    $__viaNow = Get-Item -LiteralPath \"function:global:$__viaK\" -ErrorAction Ignore",
        "    if (-not $__viaNow -or -not [object]::ReferenceEquals($__viaNow.ScriptBlock, $__viaKeepF[$__viaK])) {",
        "      Set-Item -LiteralPath \"function:global:$__viaK\" -Value $__viaKeepF[$__viaK] -ErrorAction Ignore } }",
        "  foreach ($__viaK in @($__viaKeepA.Keys)) {",
        "    if ((Get-Alias -Name $__viaK -Scope Global -ErrorAction Ignore).Definition -ne $__viaKeepA[$__viaK]) {",
        "      Set-Alias -Name $__viaK -Value $__viaKeepA[$__viaK] -Scope Global -Force -ErrorAction Ignore } }",
        # 載完還是小殼(鏈沒定義它:選配模組關著,例 VIA_GROK_MATRIX=0)→ 報原因、rc 1,不再呼叫自己(否則無限重載;Codex P2)
        "  $__viaC = Get-Command -Name $__viaN -ErrorAction Ignore",
        "  if ($__viaC -and $__viaC.CommandType -eq 'Alias') { $__viaC = $__viaC.ResolvedCommand }",
        "  if (-not $__viaC -or ($__viaC.CommandType -eq 'Function' -and $__viaC.Definition -match '^\\s*Invoke-VIALegacy(Here)?\\s')) {",
        "    Write-Host \"[VIA] $__viaN is not defined by the Register chain (optional module off? e.g. VIA_GROK_MATRIX=0)\" -ForegroundColor Yellow",
        "    $global:LASTEXITCODE = 1; return }",
        "  & $__viaN @__viaRest",
        "}",
        "$__viaHave = @{}; foreach ($__viaI in @(Get-ChildItem -Path function:, alias:)) { $__viaHave[$__viaI.Name] = 1 }",
    ]
    here = session_names(folder)
    lines += ["if (-not $__viaHave[%s]) { function global:%s { %s %s @args } }"
              % (_psq(n), n, HERE_FN if n.lower() in here else LEGACY_FN, _psq(n)) for n in names]
    lines.append("Remove-Variable __viaHave, __viaI -ErrorAction Ignore")
    return lines


def _stub_guard_ok(btxt: str) -> bool:
    """自測用:Invoke-VIALegacyHere 在 `& $__viaN` 之前查「載完還是小殼 / 找不到」就報原因 rc 1 返回(Codex P2:via-matrix 在
    VIA_GROK_MATRIX=0 時無限重載);判小殼的式子要真的認得小殼本體、不誤認一般函式。"""
    body = btxt.split("function global:Invoke-VIALegacyHere {")[1].split("\n}")[0]
    i_chk, i_run = body.find("$__viaC = Get-Command -Name $__viaN"), body.find("  & $__viaN @__viaRest")
    m = re.search(r"-match '([^']+)'", body[i_chk:i_run]) if 0 <= i_chk < i_run else None
    if not m:
        return False
    rx = re.compile(m.group(1))   # PowerShell -match 的 .NET 式;這裡只用 ^ \s * ( )? ,與 Python re 同義
    return (bool(rx.search(" Invoke-VIALegacyHere 'via-m' @args ")) and bool(rx.search(" Invoke-VIALegacy 'via-a' @args "))
            and not rx.search(" Set-Location $args[0] ") and "$global:LASTEXITCODE = 1; return }" in body[i_chk:i_run])


def _with_legacy(text: str, folder: Path) -> str:
    """emit 的函式定義 + 舊短令小殼;最後一行若是開選單的 via / via-ui,小殼插在它前面。"""
    lines = text.rstrip("\n").split("\n")
    tailcmd = [lines.pop()] if lines and lines[-1] in ("via", "via-ui") else []
    emitted = set(EMIT_DEF.findall(text))
    return "\n".join(lines + legacy_block(folder, emitted) + tailcmd) + "\n"


# ---------------------------------------------------------------- emit 快取:鍵多一節 Register 尾版
def reg_sig(folder: Path) -> str:
    t = register_tail(folder)
    return "%s:%d:%d" % (t.name, t.stat().st_size, ps_ticks(t)) if t else ""


def cache_key(hub_dir: Path, prefs_file: Path, py: str, hub_id=None) -> str:
    """v0135 的鍵 + '|' + Register 尾版 名稱:長度:Ticks(沒有 = 空字串)。"""
    return PRIOR.cache_key(hub_dir, prefs_file, py, hub_id or HUB_GIVEN) + "|" + reg_sig(hub_dir)


def ps_key_expr(hub_dir: Path, prefs_file: Path) -> str:
    return (PRIOR.ps_key_expr(hub_dir, prefs_file)
            + " + '|' + (Get-ChildItem -LiteralPath %s -Filter %s -File -ErrorAction Ignore | Sort-Object Name | Select-Object -Last 1 | "
              "ForEach-Object { '{0}:{1}:{2}' -f $_.Name, $_.Length, $_.LastWriteTimeUtc.Ticks })"
            % (_psq(hub_dir), _psq(REG_FAMILY + "-v*.ps1")))


def emit_cache(py: str, hub: Path, via: Path | None = None, hub_dir: Path | None = None) -> str:
    """v0135 同一份:過期判斷 → 函式 → 舊短令小殼 → VIAEmitStale = false → 選單條件。只有 ASCII。"""
    via = Path(via or via_root())
    hub_dir = Path(hub_dir or Path(hub).parent)
    pf = prefs_path(via)
    funcs_text = PRIOR.PRIOR.emit_profile(py, hub, "cache", "False", "", env={}, via=via)
    funcs = _with_legacy(funcs_text, hub_dir).rstrip("\n").split("\n")
    if funcs and funcs[-1] in ("via", "via-ui"):
        funcs.pop()
    mode = load_prefs(via).get("default_mode", "menu")
    lines = ["# VIA emit cache - %s - %s - delete this file to force a rebuild"
             % (TAG, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
             "if ((%s) -ne %s) { return }" % (ps_key_expr(hub_dir, pf), _psq(cache_key(hub_dir, pf, py, hub))),
             *funcs,
             "$global:VIAEmitStale = $false"]
    if mode in ("menu", "ui"):
        lines.append("if (%s) { %s }" % (menu_cond(), "via" if mode == "menu" else "via-ui"))
    return "\n".join(lines) + "\n"


def cache_status(path: Path, py: str, via: Path | None = None, hub_dir: Path | None = None, hub=None) -> str:
    """HIT · STALE · ABSENT · UNREADABLE(鍵用本版的,含 Register 尾版)。只讀。"""
    path = Path(path)
    if not path.is_file():
        return "ABSENT"
    try:
        head = path.read_text(encoding="utf-8").split("\n", 2)[1]
    except (OSError, ValueError, IndexError):
        return "UNREADABLE"
    m = KEY_RX.search(head)
    if not m:
        return "UNREADABLE"
    want = cache_key(Path(hub_dir or HERE), prefs_path(Path(via or via_root())), py, hub)
    return "HIT" if m.group(1).replace("''", "'") == want else "STALE"


def cmd_profile(args: list) -> int:
    if "--emit" not in args:
        return PRIOR.cmd_profile(args)
    py, hub = _arg(args, "--py", "python"), HUB_GIVEN
    if "--cache-out" in args:
        out = _arg(args, "--cache-out")
        if not out.lower().endswith(".ps1"):           # 錯形路徑當場拒絕、零寫入
            print("[profile] --cache-out 要給 .ps1 檔路徑(收到 %r)→ 不寫快取" % out, file=sys.stderr)
        else:
            try:
                atomic_write(Path(out), emit_cache(py, hub), keep=0)
            except OSError as ex:                      # 寫不了:這次照舊直接執行,下次再試(照實說)
                print("[profile] 快取寫不了(%s)→ 這次照舊直接執行" % type(ex).__name__, file=sys.stderr)
    text = PRIOR.PRIOR.emit_profile(py, hub, _arg(args, "--host"), _arg(args, "--interactive", "False"), _arg(args, "--cmdline"))
    sys.stdout.write(_with_legacy(text, HUB_GIVEN.parent))
    return 0


# ---------------------------------------------------------------- profile-check:Register 鏈 · 慢設定檔
REG_SLOW = (re.compile(r"Register-VIA-Commands", re.I),
            "Register 短令鏈:每開一個 PS 就點源 Register 尾版,而每一版先載前一版(整條鏈)",
            "跑 via-setup:先備份 $PROFILE、這行改註解(不刪)、改載 VIA_ProfileLoader 尾版;舊短令用到才在子 pwsh 載"
            "(v0136 起);要復原 via-setup --unslim")
SLOW = [REG_SLOW] + list(PRIOR.SLOW)


def cmd_profile_check(args: list, via: Path | None = None, log=print, run=subprocess.run, which=shutil.which,
                      cache: Path | None = None, env=None) -> int:
    via = Path(via or via_root())
    env = dict(os.environ if env is None else env)
    path = Path(_arg(args, "--path")) if "--path" in args else next(iter(PRIOR.default_profile_paths()), None)
    lt = loader_tail()
    cached = False
    res = {"tag": TAG, "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "where": platform.node(),
           "path": str(path) if path else None, "findings": [], "writes": 0, "loader_tail": lt.name if lt else None}
    if path is None or not path.is_file():
        log("  [灰] 找不到 PS 設定檔(用 --path 指定)")
        res["lamp"] = "GRAY"
    else:
        before = path.stat().st_mtime_ns
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        cached = res["profile_uses_cache"] = profile_uses_cache(text, lt)
        rows = text.split("\n")                       # 跟行號同一把尺(只認 \n)
        for rx, what, fix in SLOW:
            for m in rx.finditer(text):
                lno = text.count("\n", 0, m.start()) + 1
                if rows[lno - 1].lstrip().startswith("#"):
                    continue                           # 註解掉的行(含 via-setup 停用的)不算
                via_f = what.startswith("VIA")
                res["findings"].append({"line": lno, "what": what, "info": cached and via_f,
                                        "fix": NOT_CACHED_FIX if via_f and not cached and lt is not None
                                        and _vnum(lt) >= LOADER_CACHE_MIN else fix})
        t0 = time.perf_counter()
        cp = run([sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "profile", "--emit", "--host", "check"],
                 capture_output=True, text=True, timeout=300)
        res["emit_ms"], res["emit_rc"] = round((time.perf_counter() - t0) * 1000), cp.returncode
        res["parse_errors"] = PRIOR.ps_parse_errors(path, run=run, which=which)
        if cp.returncode == 0:
            tmp = atomic_write(via / UI_DIR / "_emit_check.ps1", cp.stdout, keep=0)
            res["emit_parse_errors"] = PRIOR.ps_parse_errors(tmp, run=run, which=which)
            res["emit_has_via_ui"] = "function global:via-ui " in cp.stdout
            res["legacy_stubs"] = cp.stdout.count("{ %s '" % LEGACY_FN)
        py = env.get("VIA_PY") or "python"
        cpath = Path(cache or default_cache_path("ConsoleHost", env))
        res["cache"] = {"path": str(cpath), "status": cache_status(cpath, py, via=via)}
        if cp.returncode == 0:
            ck = atomic_write(via / UI_DIR / "_emit_cache_check.ps1", emit_cache(py, HUB_GIVEN, via=via), keep=0)
            res["cache_parse_errors"] = PRIOR.ps_parse_errors(ck, run=run, which=which)
        quiet = dict(env, VIA_NO_MENU="1")
        if "--measure" in args and which("pwsh"):
            mc = PRIOR._pwsh(which, "(Measure-Command { . %s }).TotalMilliseconds" % _psq(path), run, env=quiet)
            got = re.findall(r"[\d.]+", mc.stdout or "")
            res["profile_ms"] = round(float(got[-1])) if got else None
            if res["cache"]["status"] != "ABSENT":
                cc = PRIOR._pwsh(which, "$VIAPy = %s; $VIAHub = Get-Item -LiteralPath %s; $global:VIAEmitStale = $true; "
                                        "(Measure-Command { . %s }).TotalMilliseconds; Write-Output \"stale=$global:VIAEmitStale\""
                                 % (_psq(py), _psq(HUB_GIVEN), _psq(cpath)), run, env=quiet)
                got = re.findall(r"^\s*([\d.]+)\s*$", cc.stdout or "", re.M)
                res["cache"]["load_ms"] = round(float(got[-1])) if got else None
                res["cache"]["ps_stale"] = "stale=True" in (cc.stdout or "")
                res["cache"]["key_mismatch"] = res["cache"]["status"] == "HIT" and res["cache"]["ps_stale"]
        res["slow_profile"] = (res.get("profile_ms") or 0) > SLOW_PROFILE_MS
        if "--segments" in args:
            if which("pwsh"):
                try:
                    sc = PRIOR._pwsh(which, PRIOR.seg_script(path), run, env=quiet, timeout=600)
                    segs = PRIOR.parse_segments(sc.stdout)
                    res["segments_fail"] = PRIOR.seg_complete(sc.stdout, sc.returncode, segs)
                except subprocess.TimeoutExpired:
                    segs, res["segments_fail"] = [], "逾時 600 秒"
                res["segments"], res["segments_ms_total"] = segs, round(sum(s["ms"] for s in segs), 1)
            else:
                res["segments"] = None
        res["writes"] = int(path.stat().st_mtime_ns != before)
        pe, ee, ce = res.get("parse_errors"), res.get("emit_parse_errors"), res.get("cache_parse_errors")
        warn = [f for f in res["findings"] if not f["info"]]
        res["lamp"] = ("RED" if res["writes"] or any(x not in (None, 0) for x in (pe, ee, ce)) or cp.returncode
                       else "YELLOW" if (None in (pe, ee) or warn or res["cache"].get("key_mismatch") or res["slow_profile"]
                                         or res.get("segments", 0) is None or res.get("segments_fail"))
                       else "GREEN")
        log("  設定檔 %s · 唯讀(寫入 %d 次)" % (path, res["writes"]))
        log("  本中樞 profile --emit:%s 毫秒 · rc %s · via-ui 函式 %s · 舊短令小殼 %s 個"
            % (res["emit_ms"], cp.returncode, "在" if res.get("emit_has_via_ui") else "不在", res.get("legacy_stubs", "?")))
        log("  語法(Parser):設定檔 %s · emit 產生的 %s · 快取 %s" % tuple(
            "SKIP(沒有 pwsh)" if x is None else "%d 錯" % x for x in (pe, ee, ce)))
        c = res["cache"]
        log("  emit 快取:%s · %s%s%s" % ({"HIT": "命中", "STALE": "過期(下次開 PS 重生)", "ABSENT": "還沒有(下次開 PS 產生)",
                                       "UNREADABLE": "讀不了(下次開 PS 重生)"}[c["status"]], c["path"],
                                      " · 載入 %s 毫秒" % c["load_ms"] if c.get("load_ms") is not None else "",
                                      " · [黃] PS 算的鍵跟 Python 不同 → 每次開機都重生" if c.get("key_mismatch") else ""))
        log("  ProfileLoader 尾版:%s%s" % (res["loader_tail"], "(設定檔走它 · 讀快取)" if cached
                                           else "(設定檔沒走讀快取的 loader:跑 via-setup 或改載 VIA_ProfileLoader_v*.ps1)"
                                           if lt is not None and _vnum(lt) >= LOADER_CACHE_MIN else "(不讀快取:git pull 拿 v0108)"))
        if res.get("profile_ms") is not None:
            log("  實測載入整份設定檔 %s 毫秒%s" % (res["profile_ms"], " · [黃] 超過 %d 毫秒" % SLOW_PROFILE_MS if res["slow_profile"] else ""))
        for f in res["findings"]:
            log("  第 %4d 行 · %s%s → %s" % (f["line"], "[資訊] " if f["info"] else "", f["what"], f["fix"]))
        if not res["findings"]:
            log("  靜態掃描沒找到常見的慢段落")
        if "--segments" in args:
            if res["segments"] is None:
                log("  [黃] 逐段計時 SKIP(沒有 pwsh)")
            else:
                if res.get("segments_fail"):
                    log("  [黃] 逐段計時沒跑完:%s → 下面只是已量到的部分,不當完整結果" % res["segments_fail"])
                log("  逐段計時:%d 段 · 合計 %s 毫秒 · 最慢 %d 段:" % (len(res["segments"]), res["segments_ms_total"],
                                                             min(PRIOR.SEG_TOP, len(res["segments"]))))
                for s in res["segments"][:PRIOR.SEG_TOP]:
                    log("    第 %d–%d 行 · %8.1f 毫秒 · %s%s%s" % (s["l1"], s["l2"], s["ms"], s["kind"] or "?",
                                                          " · %s" % s["cmd"] if s["cmd"] else "", " · 例外 %s" % s["err"] if s["err"] else ""))
    out = via / UI_DIR / "PROFILE_CHECK_latest.json"
    atomic_write(out, json.dumps(res, ensure_ascii=False, indent=1) + "\n", keep=0)
    log("  [%s] 收據 %s" % (ZH[res["lamp"]], out))
    return PRIOR._rc_of(res["lamp"]) if res["lamp"] != "GRAY" else 2


def cmd_ui(args: list, **kw) -> int:
    if args[:1] == ["profile-check"]:
        return cmd_profile_check(args[1:], via=kw.get("via"), log=kw.get("log", print), run=kw.get("run", subprocess.run))
    return PRIOR.cmd_ui(args, **kw)


# ---------------------------------------------------------------- 接線
def hub_route(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["profile"]:
        return cmd_profile(a[1:])
    if a[:2] == ["ui", "profile-check"]:
        rc = PRIOR.accel_gate(a)
        return rc if rc is not None else cmd_ui(a[1:])
    return _HUB_ROUTE_PREV(a)


def install() -> None:
    CMD_HOME.main = hub_route


install()


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["profile"]:                  # 開 PS 叫的:不經閘、不印 [accel] 行(stdout 是 PS 程式碼)
        return cmd_profile(a[1:])
    if a[:2] == ["ui", "profile-check"]:
        ident = PRIOR.accel_identity()
        print(PRIOR._accel_line(ident), file=sys.stderr, flush=True)
        rc = PRIOR.accel_gate(a, ident)
        return rc if rc is not None else cmd_ui(a[1:])
    return PRIOR.main(a)


def selftest() -> int:
    import contextlib
    import tempfile
    ok = fail = skip = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok, fail = (ok + 1, fail) if cond else (ok, fail + 1)
        print("  [%s] %s%s" % ("PASS" if cond else "FAIL", name, "" if cond else "  ← %s" % (note,)))

    def skipped(name):
        nonlocal skip
        skip += 1
        print("  [SKIP] %s · 沒有 pwsh → 黃,主機上跑本自測會實跑" % name)

    chk("① 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0135 · 經 dispatch 走得到本版 hub_route", TAG.endswith("v0136") and PRIOR_PATH.stem.endswith("v0135")
        and CMD_HOME.main is hub_route, PRIOR_PATH.name)
    me = sys.modules.get(__name__)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    chk("③ 前版 v0135 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    pw = shutil.which("pwsh")
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        reg = td / "reg"
        reg.mkdir()
        (reg / "Register-VIA-Commands-v0001.ps1").write_text(
            "function via-a { Write-Output ('A:' + ($args -join '|'))\n"
            "  if ($args -contains 'boom') { & (Get-Process -Id $PID).Path -NoProfile -Command 'exit 3' } }\n"
            "function Helper-X { 1 }\nSet-Alias -Name via-b -Value via-a\n"
            "function global:via-ui { 'old' }\n", encoding="utf-8")
        (reg / "Register-VIA-Commands-v0002.ps1").write_text(
            ". (Join-Path $PSScriptRoot \"Register-VIA-Commands-v0001.ps1\")\nfunction global:vdf-c { Write-Output 'C' }\n"
            "  function activate_vdf { 'D' }\n"
            "function via-enter { Set-Location -LiteralPath $args[0]; $env:VIA_SELFTEST_ENTER = 'in-window' }\nSet-Alias -Name via-e -Value via-enter\n"
            "$cm = \"$VIA\\sub\\M.ps1\"; if (Test-Path -LiteralPath $cm) { $t = Get-Content -LiteralPath $cm -Raw }\n"
            "if ($false) { $t = $t.Replace((\"function global:\" + $m + \" {\"), (\"function global:\" + $m + \"-grok {\")) }\n"
            "$pp = Join-Path $VIA \"sub\\P.ps1\"; if (Test-Path -LiteralPath $pp) { . $pp }\n"
            "$xx = \"$VIA\\sub\\X.ps1\"; if (Test-Path -LiteralPath $xx) { & $xx }\n", encoding="utf-8")
        (reg / "sub").mkdir()
        (reg / "sub" / "M.ps1").write_text(  # 讀內容做 scriptblock 載入;撞 Register 的 via-enter 由載入器改名 via-enter-grok
            # 改名的本體只呼叫別名 via-e(→ 會換資料夾的 via-enter);via-m 再呼叫 via-enter-grok(遞移兩層;Codex P2:via-env-grok → via-path)
            "function via-m { via-enter-grok; 'M' }\nfunction global:via-enter { via-e $HOME; 'grok' }\n", encoding="utf-8")
        (reg / "sub" / "P.ps1").write_text(  # 經變數點源;本體開非同步 runspace(子 pwsh 一結束就消失 → 本窗跑)
            "function global:vrn-p { $ps = [powershell]::Create(); $null = $ps.AddScript({ 1 }).BeginInvoke(); 'P' }\n", encoding="utf-8")
        (reg / "sub" / "X.ps1").write_text("function via-x { 'X' }\n", encoding="utf-8")       # 只用 & 執行:函式不留在窗裡
        (reg / "Register-VIA-Commands-v0000.ps1").write_text("function via-z { 'Z' }\n", encoding="utf-8")
        chain = [p.name for p in register_chain(register_tail(reg))]
        names = legacy_names(reg, emitted={"via-ui"})
        chk("④ Register 鏈 = 尾版點名一路收(沒點名的 v0000 不算)· 舊短令 = 函式 + 別名 + 鏈載入的 .ps1(讀內容 / 經變數點源;只用 & 執行的不算)"
            "· 載入器撞名改名(-grok;Codex P2:via-env-grok / via-entry-grok)也算"
            "· 只收 via/vdf/… 開頭 · 去掉中樞已定義的(Codex P2)",
            chain == ["Register-VIA-Commands-v0001.ps1", "Register-VIA-Commands-v0002.ps1"]
            and names == ["activate_vdf", "vdf-c", "via-a", "via-b", "via-e", "via-enter", "via-enter-grok", "via-m", "vrn-p"]
            and {k: (v[0].name, v[1]) for k, v in renamed_names(reg).items()} == {"via-enter-grok": ("M.ps1", "via-enter")}, (chain, names))
        blk = legacy_block(reg, emitted={"via-ui"})
        btxt = "\n".join(blk)
        chk("⑤ 小殼:本窗沒有才定義 · Invoke-VIALegacy 開同一支 pwsh -NoProfile 點源 Register 尾版 · $VIARegister · 只有 ASCII",
            "if (-not $__viaHave['via-a']) { function global:via-a { Invoke-VIALegacy 'via-a' @args } }" in blk
            and "(Get-Process -Id $PID).Path -NoLogo -NoProfile -Command" in btxt and "$global:VIARegister = " in btxt
            and "Register-VIA-Commands-v*.ps1" in btxt and "via-ui" not in btxt and "via-z" not in btxt and btxt.isascii()
            and legacy_block(td / "none") == [], btxt[:200])
        sess = session_names(reg)
        chk("⑭ 會改本窗的舊短令(換資料夾 · 設環境變數;含指到它的別名)改走 Invoke-VIALegacyHere:在本窗點源 Register 尾版再跑,"
            "不丟進子 pwsh(Codex P2:via-enter / via-path / via-entry)· 開非同步 runspace 的(vrn-p;Codex P2:via-matrix)也在本窗"
            " · 本體呼叫這種函式的也在本窗(遞移:via-enter-grok → via-e → via-enter · via-m → via-enter-grok;"
            "Codex P2:via-env-grok → via-path)· 其餘照舊走子 pwsh",
            sess == {"via-enter", "via-e", "vrn-p", "via-enter-grok", "via-m"}
            and "if (-not $__viaHave['via-enter-grok']) { function global:via-enter-grok { Invoke-VIALegacyHere 'via-enter-grok' @args } }" in blk
            and "if (-not $__viaHave['via-m']) { function global:via-m { Invoke-VIALegacyHere 'via-m' @args } }" in blk
            and "if (-not $__viaHave['vrn-p']) { function global:vrn-p { Invoke-VIALegacyHere 'vrn-p' @args } }" in blk
            and "if (-not $__viaHave['via-enter']) { function global:via-enter { Invoke-VIALegacyHere 'via-enter' @args } }" in blk
            and "if (-not $__viaHave['via-e']) { function global:via-e { Invoke-VIALegacyHere 'via-e' @args } }" in blk
            and "if (-not $__viaHave['via-a']) { function global:via-a { Invoke-VIALegacy 'via-a' @args } }" in blk
            and _stub_guard_ok(btxt)
            and "function global:Invoke-VIALegacyHere {" in btxt and "  . $__viaR" in btxt and "-Command { param" not in
            btxt.split("function global:Invoke-VIALegacyHere {")[1].split("\n}")[0], (sorted(sess),))
        here_body = btxt.split("function global:Invoke-VIALegacyHere {")[1].split("\n}")[0]
        i_keep, i_dot = here_body.find("$__viaKeepF = @{}"), here_body.find("  . $__viaR")
        i_rest, i_run = here_body.find("Set-Item -LiteralPath \"function:global:$__viaK\""), here_body.find("  & $__viaN @__viaRest")
        chk("⑮ 本窗點源 Register 鏈前記下已有的非小殼函式與別名,點源後被蓋的還原(中樞 via-ui · 使用者自訂不被舊鏈蓋;Codex P2)· 小殼照樣換成真的",
            0 <= i_keep < i_dot < i_rest < i_run and "-notmatch 'Invoke-VIALegacy'" in here_body
            and "Set-Alias -Name $__viaK -Value $__viaKeepA[$__viaK] -Scope Global" in here_body
            and here_body.find("$__viaKeepA = @{}") < i_dot, (i_keep, i_dot, i_rest, i_run))
        i_vars = here_body.find("$__viaVars = @{}")
        i_pf = here_body.find("Set-Item -LiteralPath \"function:global:$($__viaF.Name)\"")
        i_pv = here_body.find("Set-Variable -Name $__viaV.Name -Value $__viaV.Value -Scope Global")
        i_pa = here_body.find("Set-Alias -Name $__viaA.Name -Value $__viaA.Definition -Scope Global")
        leg_body = btxt.split("function global:%s {" % LEGACY_FN)[1].split("\n}")[0]
        chk("⑯ 本窗點源後把鏈裡沒寫 global: 的函式 · 變數 · 別名升到全域(Invoke-VIAPython 等函式返回後還在;Codex P1),"
            "再還原中樞與使用者自訂 · 子 pwsh 把舊短令的 $LASTEXITCODE / 失敗帶回(Codex P2)",
            0 <= i_vars < i_dot < i_pf < i_pv < i_pa < i_rest < i_run and "exit $global:LASTEXITCODE" in leg_body
            and "if (-not $ok) { exit 1 }" in leg_body, (i_vars, i_dot, i_pf, i_pv, i_pa, i_rest))
        via, hubs = td / "VIA", td / "hubs"
        (via / "supportive modules").mkdir(parents=True)
        hubs.mkdir()
        (hubs / ("%s_v0001.py" % _STEM)).write_text("# v0001", encoding="utf-8")
        (hubs / "Register-VIA-Commands-v0001.ps1").write_text("function via-q { 'Q' }\n", encoding="utf-8")
        PRIOR.PRIOR.save_prefs(dict(PRIOR.PRIOR.PREFS_DEFAULT, default_mode="menu"), via)
        ctext = emit_cache("python", HUB_GIVEN, via=via, hub_dir=hubs)
        cl = ctext.rstrip("\n").split("\n")
        i_stub = next((i for i, x in enumerate(cl) if "function global:via-q " in x), -1)
        i_stale = cl.index("$global:VIAEmitStale = $false") if "$global:VIAEmitStale = $false" in cl else -1
        chk("⑥ 快取:過期判斷多一節 Register 尾版(PS 同式)· 小殼在函式後、VIAEmitStale=false 前 · 選單條件照舊在最後",
            "Register-VIA-Commands-v*.ps1" in cl[1] and cl[1].endswith("{ return }") and 1 < i_stub < i_stale
            and cl[-1].startswith("if (") and ctext.isascii(), (i_stub, i_stale, cl[-1][:40]))
        cf = td / "c" / "emit_ConsoleHost.ps1"
        atomic_write(cf, ctext, keep=0)
        st_hit = cache_status(cf, "python", via=via, hub_dir=hubs, hub=HUB_GIVEN)
        (hubs / "Register-VIA-Commands-v0002.ps1").write_text("function via-q2 { 'Q2' }\n", encoding="utf-8")
        st_new = cache_status(cf, "python", via=via, hub_dir=hubs, hub=HUB_GIVEN)
        chk("⑦ 快取狀態:同一份 = HIT · git pull 帶進新 Register 尾版 = STALE(下次開 PS 重生小殼)",
            st_hit == "HIT" and st_new == "STALE", (st_hit, st_new))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cmd_profile(["--emit", "--py", "python", "--host", "check"])
        so = buf.getvalue()
        real = legacy_names(HERE, set(EMIT_DEF.findall(PRIOR.PRIOR.emit_profile("python", HUB_GIVEN, "check", "False", ""))))
        chk("⑧ profile --emit 的 stdout(快取沒命中那條路)也帶小殼 · 數目 = 本倉 Register 鏈的舊短令數 · 中樞自己的 via-ui 不變殼",
            rc == 0 and so.count("{ %s '" % LEGACY_FN) + so.count("{ %s '" % HERE_FN) == len(real) and "function global:via-ui " in so
            and "Invoke-VIALegacy 'via-ui'" not in so and (register_tail() is None or len(real) > 0), (rc, len(real)))
        prof = td / "prof.ps1"
        prof.write_text(". (Get-ChildItem \"$HOME\\x\\Register-VIA-Commands-v*.ps1\" | Sort-Object Name | Select-Object -Last 1).FullName\n"
                        "# . 'x\\Register-VIA-Commands-v0001.ps1'\n$env:OPENAI_API_KEY = 'SELFTEST_FAKE_TOKEN'\n", encoding="utf-8")

        def fake(cmd, **k):
            code = cmd[-1] if cmd else ""
            if "profile" in cmd and "--emit" in cmd:
                return subprocess.CompletedProcess(cmd, 0, "function global:via-ui { x }\nfunction global:via-k { Invoke-VIALegacy 'via-k' @args }\n", "")
            if "VIAEmitStale" in str(code):
                return subprocess.CompletedProcess(cmd, 0, "4.0\nstale=False\n", "")
            if "Measure-Command" in str(code):
                return subprocess.CompletedProcess(cmd, 0, "5200\n", "")
            return subprocess.CompletedProcess(cmd, 0, "0\n", "")         # ParseFile 錯誤數
        logs = []
        rc1 = cmd_profile_check(["--path", str(prof), "--measure"], via=via, log=logs.append, run=fake,
                                which=lambda _n: "/fake/pwsh", cache=cf, env={})
        rec_txt = (via / UI_DIR / "PROFILE_CHECK_latest.json").read_text(encoding="utf-8")
        rec = json.loads(rec_txt)
        regf = [f for f in rec["findings"] if f["what"].startswith("Register")]
        chk("⑨ profile-check:設定檔點源 Register 鏈 = 黃並指向 via-setup(註解掉的那行不算)· 5200 毫秒 > 3000 = 黃 · 小殼數進收據 · 不帶原文",
            rc1 == 2 and rec["lamp"] == "YELLOW" and len(regf) == 1 and regf[0]["line"] == 1 and not regf[0]["info"]
            and "via-setup" in regf[0]["fix"] and rec["slow_profile"] is True and rec["legacy_stubs"] == 1
            and "SELFTEST_FAKE_TOKEN" not in rec_txt + "\n".join(logs) and any("超過 3000" in x for x in logs), (rec.get("lamp"), regf))
        fast = lambda cmd, **k: (subprocess.CompletedProcess(cmd, 0, "900\n", "")  # noqa: E731
                                 if "Measure-Command" in str(cmd[-1]) and "VIAEmitStale" not in str(cmd[-1]) else fake(cmd, **k))
        prof.write_text("# . 'x\\Register-VIA-Commands-v0001.ps1'\n$x = 1\n", encoding="utf-8")
        atomic_write(cf, emit_cache("python", HUB_GIVEN, via=via, hub_dir=HERE), keep=0)
        rc2 = cmd_profile_check(["--path", str(prof), "--measure"], via=via, log=lambda *_: None, run=fast,
                                which=lambda _n: "/fake/pwsh", cache=cf, env={})
        rec2 = json.loads((via / UI_DIR / "PROFILE_CHECK_latest.json").read_text(encoding="utf-8"))
        chk("⑩ 設定檔不點源 Register(那行已被 via-setup 註解)+ 900 毫秒 + 快取命中 = 綠",
            rc2 == 0 and rec2["lamp"] == "GREEN" and not rec2["findings"] and rec2["slow_profile"] is False, (rc2, rec2.get("lamp")))
        if pw:
            stub = td / "stub.ps1"
            stub.write_text("\n".join(legacy_block(reg, emitted={"via-ui"})) + "\n", encoding="utf-8")
            cp = subprocess.run([pw, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command",
                                 "function via-b { 'MINE' }; function global:via-ui { 'HUB' }; . %s; via-a 'x y' z; vdf-c; via-b; $VIARegister; "
                                 "via-a boom *> $null; 'RC=' + $LASTEXITCODE; "
                                 "via-enter $env:TEMP *> $null; 'LOC=' + ((Get-Location).Path -eq (Get-Item $env:TEMP).FullName) + "
                                 "' ENV=' + $env:VIA_SELFTEST_ENTER + ' UI=' + (via-ui) + ' H=' + (Helper-X) + ' A=' + (via-a q)" % _psq(stub)],
                                capture_output=True, text=True, timeout=180)
            out = cp.stdout.replace("\r", "")
            chk("⑪ (pwsh 實跑)小殼開子 pwsh 載 Register 鏈 → 帶參數跑舊短令 · 本窗已有的同名函式不蓋 · $VIARegister 指尾版"
                "· via-enter 換的資料夾與環境變數留在呼叫端視窗",
                cp.returncode == 0 and "A:x y|z" in out and "\nC\n" in "\n" + out and "MINE" in out
                and "Register-VIA-Commands-v0002.ps1" in out and "LOC=True ENV=in-window UI=HUB H=1 A=A:q" in out and "RC=3" in out,
                (cp.returncode, out[-300:], cp.stderr[-300:]))
            pe = PRIOR.ps_parse_errors(cf)
            chk("⑫ (pwsh 實跑)本倉真快取 PS 語法 0 錯", pe == 0, pe)
        else:
            skipped("⑪ 小殼實跑(子 pwsh 載 Register 鏈 · 帶參數 · 不蓋本窗同名)")
            skipped("⑫ 本倉真快取 PS 語法")
    CMD_HOME.main = PRIOR.hub_route            # 前版自測驗「dispatch 走到前版 hub_route」:跑它時把接線還給前版,跑完接回本版
    try:
        with contextlib.redirect_stdout(io.StringIO()) as pout:
            prc = PRIOR.selftest()
    finally:
        CMD_HOME.main = hub_route
    chk("⑬ 直接前版 v0135 自測單獨跑過(裁定甲)", prc == 0, pout.getvalue().strip().splitlines()[-1:] if pout.getvalue() else prc)
    # 判決字放在數字前:交接標記「[計] <TAG> 自測 PASS」不隨選配檢查(pwsh)多寡改變
    print("[計] %s 自測 %s · %d/%d%s" % (TAG, "PASS" if not fail else "FAIL", ok, ok + fail, " · SKIP %d(黃)" % skip if skip else ""))
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(main())
