#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0135 — 薄尾(v0134 以前一字不動):PS 設定檔 emit 快取 · profile-check 逐段計時

操作員 2026-12-05 主機實測(via-ui profile-check --measure):整份設定檔 1940 毫秒,其中本中樞 profile --emit 1147 毫秒
(每開一個 PS 都叫一次 Python、載整條薄尾鏈),其餘約 790 毫秒靜態掃描找不到。操作員令「兩個都做」:
  profile --emit ... --cache-out <檔.ps1>
                        照舊把函式定義印到 stdout(PS 照舊 Invoke-Expression),另外原子寫一份快取檔(同夾 .sdd_tmp → fsync →
                        os.replace)。快取檔第一行是「過期判斷」:中樞家族每個檔的 名稱:長度:修改時間 · 長期設定檔修改時間 ·
                        $VIAPy 三樣湊成鍵,對不上就 return(什麼都不定義);對得上才定義函式、設 $global:VIAEmitStale = $false、
                        照長期設定 default_mode 判斷要不要開選單(判斷式由本中樞產生,PS 端不寫邏輯)。
                        VIA_ProfileLoader_v0108.ps1 先 dot-source 快取;沒有 / 過期 / 壞掉才叫本中樞(= v0107 的做法)並重生快取。
                        git pull 帶進新版中樞、改長期設定、換 VIA_PY → 下一次開 PS 自動重生;要強制重生就刪快取檔。
  ui profile-check [--path <ps1>] [--measure] [--segments]
                        --segments:用 pwsh 的 AST 把設定檔切成最上層的一段一段,逐段 dot-source 計時(同一個 scope,
                        前段定義的變數後段看得到)。收據與畫面只留 行號範圍 · 毫秒 · 語法種類 · 指令名(只取檔名那一節)· 例外型別,
                        不留原文(設定檔那一行可能帶金鑰)。逐段時 $PSScriptRoot 是空的,用到它的段會在「例外」欄照實寫出。
                        --measure 另外量快取檔載入毫秒,並回報 PS 端算的鍵跟 Python 算的是否一致(不一致 = 每次開機都重生 = 黃)。
                        快取狀態(命中 / 過期 / 沒有)每次都報;ProfileLoader 尾版已是 v0108 以上時,「VIA 每開 PS 叫 Python」
                        那一條改成資訊(不再拉黃)。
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

import hashlib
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
TAG = "VCGC_CommandHub v0135"
LOADER_FAMILY = "VIA_ProfileLoader"
LOADER_CACHE_MIN = 108                     # 從 VIA_ProfileLoader_v0108 起讀快取
NET_EPOCH_TICKS = 621355968000000000       # .NET DateTime.Ticks 的 1970-01-01T00:00:00Z
SEG_MARK = "@@VIASEG "
SEG_END = "@@VIASEG-END "          # 跑完全部段落才印(帶段數);沒印 / 段數不符 = 量測中斷(Codex P2)
SEG_TOP = 5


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
_HUB_ROUTE_PREV = CMD_HOME.main


def via_root() -> Path:
    return TAIL_HOME.tool_root(Path(__file__).resolve())


def _psq(s) -> str:
    """PowerShell 單引號字串(' 變 '')。"""
    return "'" + str(s).replace("'", "''") + "'"


# ---------------------------------------------------------------- emit 快取:鍵 · 產生 · 狀態
def ps_ticks(p: Path) -> int:
    """跟 PowerShell (Get-Item).LastWriteTimeUtc.Ticks 同一個數(100 奈秒 · 從西元 1 年起算)。"""
    return Path(p).stat().st_mtime_ns // 100 + NET_EPOCH_TICKS


def cache_key(hub_dir: Path, prefs_file: Path, py: str, hub_id=None) -> str:
    """中樞家族每個檔 名稱:長度:Ticks(照名稱排序,; 相接)| 長期設定 Ticks(沒有 = 0)| $VIAPy | 中樞路徑($VIAHub.FullName)。
    PS 端照同一式子算;最後一節讓別份 checkout 的快取對不上(Codex P2:兩份倉不共用快取)。"""
    files = sorted(Path(hub_dir).glob(_STEM + "_v*.py"), key=lambda p: p.name)
    hub = ";".join("%s:%d:%d" % (p.name, p.stat().st_size, ps_ticks(p)) for p in files)
    pref = ps_ticks(prefs_file) if Path(prefs_file).is_file() else 0
    return "%s|%d|%s|%s" % (hub, pref, py, hub_id or HUB_GIVEN)


def ps_key_expr(hub_dir: Path, prefs_file: Path) -> str:
    """PS 端的同一個鍵($VIAPy 由 ProfileLoader 先設好)。"""
    d, pf = _psq(hub_dir), _psq(prefs_file)
    return ("((Get-ChildItem -LiteralPath %s -Filter %s -File -ErrorAction Ignore | Sort-Object Name | "
            "ForEach-Object { '{0}:{1}:{2}' -f $_.Name, $_.Length, $_.LastWriteTimeUtc.Ticks }) -join ';') + '|' + "
            "$(if (Test-Path -LiteralPath %s) { (Get-Item -LiteralPath %s).LastWriteTimeUtc.Ticks } else { 0 }) + '|' + $VIAPy + '|' + $VIAHub.FullName"
            % (d, _psq(_STEM + "_v*.py"), pf, pf))


def menu_cond() -> str:
    """互動式主控台才開選單:跟 v0124 want_menu 同一組條件,改成 PS 在開機當下判斷(快取不綁死當次的命令列)。"""
    return ("$Host.Name -eq 'ConsoleHost' -and [Environment]::UserInteractive -and "
            "(' ' + ([Environment]::GetCommandLineArgs() -join ' ')) -notmatch %s -and -not $env:CLAUDECODE -and -not $env:VIA_NO_MENU"
            % _psq(PRIOR.NO_MENU_FLAGS.pattern))


def emit_cache(py: str, hub: Path, via: Path | None = None, hub_dir: Path | None = None) -> str:
    """快取檔全文:過期判斷 → 函式定義(跟 profile --emit 同一份)→ VIAEmitStale = false → 照長期設定開選單。只有 ASCII。"""
    via = Path(via or via_root())
    hub_dir = Path(hub_dir or Path(hub).parent)
    pf = prefs_path(via)
    funcs = PRIOR.emit_profile(py, hub, "cache", "False", "", env={}, via=via).rstrip("\n").split("\n")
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


KEY_RX = re.compile(r"-ne '((?:[^']|'')*)'\) \{ return \}")


def repo_tag(root=None) -> str:
    """ProfileLoader 所在夾的身分:SHA-256(小寫路徑)前 12 碼大寫 = PS 的 [Convert]::ToHexString(SHA256 HashData).Substring(0, 12)。"""
    return hashlib.sha256(str(root or HUB_GIVEN.parent).lower().encode("utf-8")).hexdigest()[:12].upper()


def default_cache_path(host: str = "ConsoleHost", env=None, root=None) -> Path:
    """跟 ProfileLoader v0108 同一個位置:LocalApplicationData\\VIA\\profile_cache\\emit_<host>_<夾身分>.ps1(每份倉各一份)。"""
    env = os.environ if env is None else env
    base = env.get("LOCALAPPDATA") or env.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "VIA" / "profile_cache" / ("emit_%s_%s.ps1" % (re.sub(r"\W", "_", host), repo_tag(root)))


def cache_status(path: Path, py: str, via: Path | None = None, hub_dir: Path | None = None, hub=None) -> str:
    """HIT(鍵對得上)· STALE(下次開 PS 會重生)· ABSENT · UNREADABLE。只讀。"""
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


def loader_tail(folder: Path = HERE) -> Path | None:
    got = sorted(Path(folder).glob(LOADER_FAMILY + "_v*.ps1"), key=_vnum)
    return got[-1] if got else None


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
    sys.stdout.write(PRIOR.emit_profile(py, hub, _arg(args, "--host"), _arg(args, "--interactive", "False"), _arg(args, "--cmdline")))
    return 0


# ---------------------------------------------------------------- profile-check:逐段計時 · 快取狀態
def seg_script(path: Path) -> str:
    """pwsh 端:AST 切最上層段落 → 逐段 dot-source 計時 → 每段印一行 @@VIASEG {json}。不印原文。"""
    return "\n".join([
        "$__viaT = $null; $__viaE = $null",
        "$__viaA = [System.Management.Automation.Language.Parser]::ParseFile(%s, [ref]$__viaT, [ref]$__viaE)" % _psq(path),
        "$__viaS = @(foreach ($__viaB in @($__viaA.BeginBlock, $__viaA.ProcessBlock, $__viaA.EndBlock)) { if ($__viaB) { $__viaB.Statements } })",
        "$__viaW = [System.Diagnostics.Stopwatch]::new()",
        "foreach ($__viaX in $__viaS) {",
        "  $__viaC = $__viaX.Find({ param($n) $n -is [System.Management.Automation.Language.CommandAst] }, $true)",
        "  $__viaN = if ($__viaC) { $__viaC.GetCommandName() } else { $null }",
        "  $__viaR = $null",
        "  $__viaW.Restart()",
        "  try { $null = . ([scriptblock]::Create($__viaX.Extent.Text)) } catch { $__viaR = $_.Exception.GetType().Name }",
        "  $__viaW.Stop()",
        "  Write-Output (%s + (@{ l1 = $__viaX.Extent.StartLineNumber; l2 = $__viaX.Extent.EndLineNumber; "
        "ms = [math]::Round($__viaW.Elapsed.TotalMilliseconds, 1); kind = $__viaX.GetType().Name; cmd = $__viaN; err = $__viaR } "
        "| ConvertTo-Json -Compress))" % _psq(SEG_MARK),
        "}",
        "Write-Output (%s + $__viaS.Count)" % _psq(SEG_END)])


def _safe_name(s):
    """指令名只留檔名那一節、只收 字母數字 . - : _;其他一律寫「(其他)」(不讓原文或路徑進收據)。"""
    if s in (None, ""):
        return None
    leaf = re.split(r"[\\/]", str(s))[-1][:64]
    return leaf if re.fullmatch(r"[\w.\-:]+", leaf) else "(其他)"


def parse_segments(stdout: str) -> list:
    segs = []
    for ln in (stdout or "").splitlines():
        if not ln.startswith(SEG_MARK):
            continue
        try:
            d = json.loads(ln[len(SEG_MARK):])
            segs.append({"l1": int(d.get("l1") or 0), "l2": int(d.get("l2") or 0), "ms": float(d.get("ms") or 0.0),
                         "kind": _safe_name(d.get("kind")), "cmd": _safe_name(d.get("cmd")), "err": _safe_name(d.get("err"))})
        except (ValueError, TypeError, AttributeError):
            continue
    return sorted(segs, key=lambda s: -s["ms"])


SLOW = [((rx, "VIA:emit 快取命中時不叫 Python(ProfileLoader v0108 起);沒命中才叫中樞並重生快取",
          "看下面的快取狀態;git pull 後第一次開 PS 會重生一次") if "VIA" in what else (rx, what, fix)) for rx, what, fix in PRIOR.SLOW]


def seg_complete(stdout: str, rc, segs: list) -> str | None:
    """逐段量測有沒有跑完:rc 非 0、沒有結尾行、結尾段數跟收到的段數不同 → 回原因(收據照列,燈轉黃);跑完回 None。"""
    ends = [ln[len(SEG_END):].strip() for ln in (stdout or "").splitlines() if ln.startswith(SEG_END)]
    if rc not in (0, None):
        return "pwsh rc %s" % rc
    if not ends:
        return "沒有結尾行(設定檔中途結束了量測行程,例如 exit)"
    if not ends[-1].isdigit() or int(ends[-1]) != len(segs):
        return "段數不符(應 %s · 收到 %d)" % (ends[-1][:12], len(segs))
    return None


LOADER_REF = re.compile(r"VIA_ProfileLoader_v(\d{4}|[*?]+)", re.I)
DIRECT_HUB = re.compile(r"profile\s+--emit|Invoke-ViaHub", re.I)
NOT_CACHED_FIX = "設定檔指定了舊版 ProfileLoader 或直接叫中樞 → 改成載 VIA_ProfileLoader_v*.ps1(取尾版,v0108 起讀快取)"


def profile_uses_cache(text: str, lt) -> bool:
    """設定檔真的會走讀快取的 loader 嗎(Codex P2:倉裡有 v0108 不代表設定檔載的是它)。
    要:倉裡尾版 >= v0108 · 設定檔有指到 ProfileLoader · 每個指法都是萬用字元(取尾版)或明寫 >= v0108 · 沒有直接叫中樞。"""
    if lt is None or _vnum(lt) < LOADER_CACHE_MIN or DIRECT_HUB.search(text or ""):
        return False
    refs = LOADER_REF.findall(text or "")
    return bool(refs) and all(not r.isdigit() or int(r) >= LOADER_CACHE_MIN for r in refs)


def _pwsh(which, code: str, run, env=None, timeout=300):
    return run([which("pwsh"), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", code],
               capture_output=True, text=True, timeout=timeout, env=env)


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
        for rx, what, fix in SLOW:
            for m in rx.finditer(text):
                via_f = what.startswith("VIA")
                res["findings"].append({"line": text.count("\n", 0, m.start()) + 1, "what": what, "info": cached and via_f,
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
        py = env.get("VIA_PY") or "python"
        cpath = Path(cache or default_cache_path("ConsoleHost", env))
        res["cache"] = {"path": str(cpath), "status": cache_status(cpath, py, via=via)}
        if cp.returncode == 0:
            ck = atomic_write(via / UI_DIR / "_emit_cache_check.ps1", emit_cache(py, HUB_GIVEN, via=via), keep=0)
            res["cache_parse_errors"] = PRIOR.ps_parse_errors(ck, run=run, which=which)
        quiet = dict(env, VIA_NO_MENU="1")
        if "--measure" in args and which("pwsh"):
            mc = _pwsh(which, "(Measure-Command { . %s }).TotalMilliseconds" % _psq(path), run, env=quiet)
            got = re.findall(r"[\d.]+", mc.stdout or "")
            res["profile_ms"] = round(float(got[-1])) if got else None
            if res["cache"]["status"] != "ABSENT":
                # 跟 ProfileLoader 一樣先設 $VIAPy 與 $VIAHub(快取鍵含 $VIAHub.FullName;Codex P2:沒設就永遠判過期)
                cc = _pwsh(which, "$VIAPy = %s; $VIAHub = Get-Item -LiteralPath %s; $global:VIAEmitStale = $true; "
                                  "(Measure-Command { . %s }).TotalMilliseconds; Write-Output \"stale=$global:VIAEmitStale\""
                           % (_psq(py), _psq(HUB_GIVEN), _psq(cpath)), run, env=quiet)
                got = re.findall(r"^\s*([\d.]+)\s*$", cc.stdout or "", re.M)
                res["cache"]["load_ms"] = round(float(got[-1])) if got else None
                res["cache"]["ps_stale"] = "stale=True" in (cc.stdout or "")
                res["cache"]["key_mismatch"] = res["cache"]["status"] == "HIT" and res["cache"]["ps_stale"]
        if "--segments" in args:
            if which("pwsh"):
                try:
                    sc = _pwsh(which, seg_script(path), run, env=quiet, timeout=600)
                    segs = parse_segments(sc.stdout)
                    res["segments_fail"] = seg_complete(sc.stdout, sc.returncode, segs)
                except subprocess.TimeoutExpired:
                    segs, res["segments_fail"] = [], "逾時 600 秒"
                res["segments"], res["segments_ms_total"] = segs, round(sum(s["ms"] for s in segs), 1)
            else:
                res["segments"] = None
        res["writes"] = int(path.stat().st_mtime_ns != before)
        pe, ee, ce = res.get("parse_errors"), res.get("emit_parse_errors"), res.get("cache_parse_errors")
        warn = [f for f in res["findings"] if not f["info"]]
        res["lamp"] = ("RED" if res["writes"] or any(x not in (None, 0) for x in (pe, ee, ce)) or cp.returncode
                       else "YELLOW" if (None in (pe, ee) or warn or res["cache"].get("key_mismatch")
                                         or res.get("segments", 0) is None or res.get("segments_fail"))
                       else "GREEN")
        log("  設定檔 %s · 唯讀(寫入 %d 次)" % (path, res["writes"]))
        log("  本中樞 profile --emit:%s 毫秒 · rc %s · via-ui 函式 %s" % (res["emit_ms"], cp.returncode, "在" if res.get("emit_has_via_ui") else "不在"))
        log("  語法(Parser):設定檔 %s · emit 產生的 %s · 快取 %s" % tuple(
            "SKIP(沒有 pwsh)" if x is None else "%d 錯" % x for x in (pe, ee, ce)))
        c = res["cache"]
        log("  emit 快取:%s · %s%s%s" % ({"HIT": "命中", "STALE": "過期(下次開 PS 重生)", "ABSENT": "還沒有(下次開 PS 產生)",
                                       "UNREADABLE": "讀不了(下次開 PS 重生)"}[c["status"]], c["path"],
                                      " · 載入 %s 毫秒" % c["load_ms"] if c.get("load_ms") is not None else "",
                                      " · [黃] PS 算的鍵跟 Python 不同 → 每次開機都重生" if c.get("key_mismatch") else ""))
        log("  ProfileLoader 尾版:%s%s" % (res["loader_tail"], "(設定檔走它 · 讀快取)" if cached
                                           else "(設定檔沒走讀快取的 loader:改載 VIA_ProfileLoader_v*.ps1)"
                                           if lt is not None and _vnum(lt) >= LOADER_CACHE_MIN else "(不讀快取:git pull 拿 v0108)"))
        if res.get("profile_ms") is not None:
            log("  實測載入整份設定檔 %s 毫秒" % res["profile_ms"])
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
                log("  逐段計時:%d 段 · 合計 %s 毫秒 · 最慢 %d 段:" % (len(res["segments"]), res["segments_ms_total"], min(SEG_TOP, len(res["segments"]))))
                for s in res["segments"][:SEG_TOP]:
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
    c = CMD_HOME.CMD.get("via-ui")
    if c is not None:
        c["help"] = c["help"].replace("via-ui profile-check 唯讀診斷 PS 設定檔;",
                                      "via-ui profile-check [--measure] [--segments] 唯讀診斷 PS 設定檔(逐段計時 · emit 快取狀態);")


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
        print("  [SKIP] %s · 沒有 pwsh → 黃,主機上 via-ui profile-check --measure --segments 會驗" % name)

    chk("① 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0134 · 經 dispatch 走得到本版 hub_route", TAG.endswith("v0135") and PRIOR_PATH.stem.endswith("v0134")
        and CMD_HOME.main is hub_route, PRIOR_PATH.name)
    me = sys.modules.get(__name__)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    chk("③ 前版 v0134 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        f = td / "t.txt"
        f.write_text("x", encoding="utf-8")
        os.utime(f, ns=(1700000000123456700, 1700000000123456700))
        dt = datetime.fromtimestamp(1700000000, timezone.utc) - datetime(1, 1, 1, tzinfo=timezone.utc)
        chk("④ Ticks 跟 .NET 同一個數(100 奈秒 · 西元 1 年起)", ps_ticks(f) == (dt.days * 86400 + dt.seconds) * 10 ** 7 + 1234567, ps_ticks(f))
        via, hubs = td / "VIA", td / "hubs"
        (via / "supportive modules").mkdir(parents=True)
        hubs.mkdir()
        for v in ("v0001", "v0002"):
            (hubs / ("%s_%s.py" % (_STEM, v))).write_text("# " + v, encoding="utf-8")
        hub = HUB_GIVEN
        texts = {}
        for mode in ("menu", "ui", "shell"):
            PRIOR.save_prefs(dict(PRIOR.PREFS_DEFAULT, default_mode=mode), via)
            texts[mode] = emit_cache("C:\\Py's\\python.exe", hub, via=via, hub_dir=hubs)
        t = texts["menu"].rstrip("\n").split("\n")
        chk("⑤ 快取:第二行過期判斷 → 函式(Invoke-ViaHub 指本版 · via-ui 在)→ VIAEmitStale=false → 選單條件;只有 ASCII",
            t[1].startswith("if ((") and t[1].endswith("{ return }") and "VCGC_CommandHub_v*.py" in t[1] and "$VIAHub.FullName" in t[1]
            and any(x.startswith("function global:Invoke-ViaHub") and hub.name in x for x in t)
            and "function global:via-ui { Invoke-ViaHub x 'via-ui' @args }" in t and t[-2] == "$global:VIAEmitStale = $false"
            and t[-1].startswith("if ($Host.Name -eq 'ConsoleHost'") and t[-1].endswith("{ via }")
            and all(ord(ch) < 128 for ch in texts["menu"]), t[-2:])
        chk("⑥ 長期設定:menu = via · ui = via-ui · shell = 不開(快取裡沒有選單條件,也沒有單獨一行 via)",
            texts["ui"].rstrip().endswith("{ via-ui }") and texts["shell"].rstrip().endswith("$global:VIAEmitStale = $false")
            and "\nvia\n" not in texts["menu"] + texts["shell"])
        cp = td / "cache" / "emit_ConsoleHost.ps1"
        py = "C:\\Py's\\python.exe"
        atomic_write(cp, texts["shell"], keep=0)
        s1 = cache_status(cp, py, via=via, hub_dir=hubs)
        s_py = cache_status(cp, "python", via=via, hub_dir=hubs)
        pf = prefs_path(via)
        os.utime(pf, ns=(pf.stat().st_mtime_ns + 10 ** 9,) * 2)
        s2 = cache_status(cp, py, via=via, hub_dir=hubs)
        atomic_write(cp, emit_cache(py, hub, via=via, hub_dir=hubs), keep=0)
        s3 = cache_status(cp, py, via=via, hub_dir=hubs)
        s_other = cache_status(cp, py, via=via, hub_dir=hubs, hub=Path("/other/checkout") / hub.name)
        (hubs / ("%s_v0003.py" % _STEM)).write_text("# v0003", encoding="utf-8")
        s4 = cache_status(cp, py, via=via, hub_dir=hubs)
        cp.write_text("garbage\n", encoding="utf-8")
        s5 = cache_status(cp, py, via=via, hub_dir=hubs)
        s6 = cache_status(td / "none.ps1", py, via=via, hub_dir=hubs)
        chk("⑦ 快取狀態:剛寫 = 命中 · 換 VIA_PY / 改長期設定 / 別份 checkout 的中樞 / 多一個中樞版 = 過期 · 壞檔 = 讀不了 · 沒有 = ABSENT",
            (s1, s_py, s2, s3, s_other, s4, s5, s6) == ("HIT", "STALE", "STALE", "HIT", "STALE", "STALE", "UNREADABLE", "ABSENT"),
            (s1, s_py, s2, s3, s_other, s4, s5, s6))
        a1 = default_cache_path("ConsoleHost", {"LOCALAPPDATA": str(td)}, root="C:\\Repo\\A\\VeritasIntelligenceAnalytics")
        a2 = default_cache_path("ConsoleHost", {"LOCALAPPDATA": str(td)}, root="c:\\repo\\a\\veritasintelligenceanalytics")
        b1 = default_cache_path("ConsoleHost", {"LOCALAPPDATA": str(td)}, root="C:\\Repo\\B\\VeritasIntelligenceAnalytics")
        chk("⑦b 每份倉各一份快取:夾身分 = SHA-256(小寫路徑)前 12 碼 · 大小寫不同同一份 · 別份倉不同檔(Codex P2)",
            a1 == a2 != b1 and re.fullmatch(r"emit_ConsoleHost_[0-9A-F]{12}\.ps1", a1.name) is not None
            and repo_tag("abc") == hashlib.sha256(b"abc").hexdigest()[:12].upper(), (a1.name, b1.name))
        PRIOR.save_prefs(dict(PRIOR.PREFS_DEFAULT), via)
        if PRIOR.ps_parse_errors(cp) is None:
            skipped("⑧ 快取檔 PS 語法(Parser::ParseFile)")
        else:
            atomic_write(cp, emit_cache(py, hub, via=via, hub_dir=hubs), keep=0)
            chk("⑧ 快取檔 PS 語法 0 錯", PRIOR.ps_parse_errors(cp) == 0)
        out_cache = td / "c2" / "emit_x.ps1"
        with contextlib.redirect_stdout(io.StringIO()) as so, contextlib.redirect_stderr(io.StringIO()) as se:
            r1 = cmd_profile(["--emit", "--py", "python", "--host", "x", "--cache-out", str(out_cache)])
            r2 = cmd_profile(["--emit", "--py", "python", "--host", "x", "--cache-out", str(td / "bad.txt")])
        printed = so.getvalue()
        chk("⑨ --cache-out:stdout 照舊是函式(v0107 一樣能用)· 快取原子落檔沒有 .sdd_tmp · 不是 .ps1 = 拒絕零寫入",
            r1 == r2 == 0 and "function global:Invoke-ViaHub" in printed and hub.name in printed and out_cache.is_file()
            and not list(out_cache.parent.glob("*.sdd_tmp")) and not (td / "bad.txt").exists() and "拒絕" not in printed
            and "不寫快取" in se.getvalue(), (r1, r2))
        segs = parse_segments("hello\n" + SEG_MARK + json.dumps({"l1": 3, "l2": 3, "ms": 12.5, "kind": "PipelineAst",
                                                                  "cmd": "X:\\tools\\bin\\conda.exe", "err": None}) + "\n"
                              + SEG_MARK + json.dumps({"l1": 9, "l2": 12, "ms": 640.0, "kind": "IfStatementAst",
                                                       "cmd": "Set-Item env:K 'SELFTEST_FAKE_TOKEN'", "err": "RuntimeException"}) + "\n"
                              + SEG_MARK + "{broken\n")
        chk("⑩ 逐段解析:照毫秒排 · 指令只留檔名 · 帶空白 / 引號的一律(其他)· 壞列略過 · 不帶原文",
            [s["l1"] for s in segs] == [9, 3] and segs[1]["cmd"] == "conda.exe" and segs[0]["cmd"] == "(其他)"
            and segs[0]["err"] == "RuntimeException" and "SELFTEST_FAKE_TOKEN" not in json.dumps(segs) and "tools" not in json.dumps(segs), segs)
        prof = td / "prof.ps1"
        prof.write_text("Import-Module posh-git\n. (Get-ChildItem $env:VIA_ROOT -Filter 'VIA_ProfileLoader_v*.ps1' | Select-Object -Last 1).FullName\n"
                        "$env:OPENAI_API_KEY = 'SELFTEST_FAKE_TOKEN'\n", encoding="utf-8")
        h0 = prof.read_bytes()
        seen = []

        def fake(cmd, **k):
            code = cmd[-1] if cmd else ""
            seen.append(code if isinstance(code, str) else "")
            if "profile" in cmd and "--emit" in cmd:
                return subprocess.CompletedProcess(cmd, 0, "function global:via-ui { x }\n", "")
            if SEG_MARK.strip() in code:
                return subprocess.CompletedProcess(cmd, 0, SEG_MARK + json.dumps({"l1": 2, "l2": 2, "ms": 33.3, "kind": "PipelineAst",
                                                                                  "cmd": ".", "err": None}) + "\n" + SEG_END + "1\n", "")
            if "VIAEmitStale" in code:
                return subprocess.CompletedProcess(cmd, 0, "4.2\nstale=True\n", "")
            if "Measure-Command" in code:
                return subprocess.CompletedProcess(cmd, 0, "812.5\n", "")
            return subprocess.CompletedProcess(cmd, 0, "0\n", "")         # ParseFile 錯誤數
        cache_file = td / "c3" / "emit_ConsoleHost.ps1"
        atomic_write(cache_file, emit_cache("python", hub, via=via), keep=0)
        logs = []
        rc = cmd_profile_check(["--path", str(prof), "--measure", "--segments"], via=via, log=logs.append, run=fake,
                               which=lambda _n: "/fake/pwsh", cache=cache_file, env={"VIA_PY": ""})
        rec_txt = (via / UI_DIR / "PROFILE_CHECK_latest.json").read_text(encoding="utf-8")
        rec = json.loads(rec_txt)
        via_f = [x for x in rec["findings"] if x["what"].startswith("VIA")]
        chk("⑪ profile-check --measure --segments:逐段進收據 · 量快取前設 $VIAHub · 鍵不一致 = 黃 · VIA 那條是資訊 · 不帶原文 · 設定檔沒動",
            prof.read_bytes() == h0 and rec["writes"] == 0 and rec["segments"][0]["ms"] == 33.3 and rec["segments_ms_total"] == 33.3
            and rec["profile_ms"] == 812 and rec["cache"]["status"] == "HIT" and rec["cache"]["load_ms"] == 4
            and rec["cache"]["key_mismatch"] is True and rec["lamp"] == "YELLOW" and rc == 2
            and any("VIAEmitStale" in c and "$VIAHub = Get-Item -LiteralPath %s;" % _psq(HUB_GIVEN) in c for c in seen)
            and (not via_f or all(x["info"] for x in via_f)) == profile_uses_cache(prof.read_text(encoding="utf-8"), loader_tail())
            and "SELFTEST_FAKE_TOKEN" not in rec_txt + "\n".join(logs) and any("逐段計時:1 段" in x for x in logs),
            (rec.get("lamp"), rec.get("cache"), via_f))
        lt8, lt7 = Path("VIA_ProfileLoader_v0108.ps1"), Path("VIA_ProfileLoader_v0107.ps1")
        cases = {"glob": (". (gci -Filter 'VIA_ProfileLoader_v*.ps1' | select -Last 1).FullName", lt8, True),
                 "v0108": (". $r\\VIA_ProfileLoader_v0108.ps1", lt8, True),
                 "pin-v0107": (". $r\\VIA_ProfileLoader_v0107.ps1", lt8, False),
                 "glob+v0107": ("# VIA_ProfileLoader_v*.ps1\n. $r\\VIA_ProfileLoader_v0107.ps1", lt8, False),
                 "direct": ("iex ((python hub.py profile --emit) -join \"`n\")", lt8, False),
                 "no-ref": ("Import-Module x", lt8, False), "old-tail": ("VIA_ProfileLoader_v*.ps1", lt7, False),
                 "no-tail": ("VIA_ProfileLoader_v*.ps1", None, False)}
        got_c = {k: profile_uses_cache(t, lt) for k, (t, lt, _w) in cases.items()}
        prof7 = td / "prof7.ps1"
        prof7.write_text(". $r\\VIA_ProfileLoader_v0107.ps1\n", encoding="utf-8")
        cmd_profile_check(["--path", str(prof7)], via=via, log=lambda *_: None, run=fake, which=lambda _n: "/fake/pwsh",
                          cache=cache_file, env={})
        rec7 = json.loads((via / UI_DIR / "PROFILE_CHECK_latest.json").read_text(encoding="utf-8"))
        v7 = [x for x in rec7["findings"] if x["what"].startswith("VIA")]
        chk("⑪b 設定檔真的走讀快取的 loader 才降成資訊:釘 v0107 / 直接叫中樞 / 沒指 loader = 照常警告(黃)",
            got_c == {k: w for k, (_t, _l, w) in cases.items()} and v7 and not any(x["info"] for x in v7)
            and rec7["profile_uses_cache"] is False and rec7["lamp"] == "YELLOW", (got_c, rec7.get("lamp")))
        fake_ok = lambda cmd, **k: (subprocess.CompletedProcess(cmd, 0, "4.0\nstale=False\n", "") if "VIAEmitStale" in str(cmd[-1])  # noqa: E731
                                    else fake(cmd, **k))
        prof.write_text("$x = 1\n", encoding="utf-8")
        rc_g = cmd_profile_check(["--path", str(prof), "--measure", "--segments"], via=via, log=lambda *_: None, run=fake_ok,
                                 which=lambda _n: "/fake/pwsh", cache=cache_file, env={})
        rc_s = cmd_profile_check(["--path", str(prof), "--segments"], via=via, log=lambda *_: None, run=fake_ok,
                                 which=lambda _n: None, cache=cache_file, env={})
        rec2 = json.loads((via / UI_DIR / "PROFILE_CHECK_latest.json").read_text(encoding="utf-8"))
        fails = []
        for out_s, rc_p in (("", 1), (SEG_MARK + json.dumps({"l1": 1, "l2": 1, "ms": 5.0}) + "\n", 0),
                            (SEG_MARK + json.dumps({"l1": 1, "l2": 1, "ms": 5.0}) + "\n" + SEG_END + "3\n", 0), (None, 0)):
            def fake_cut(cmd, out_s=out_s, rc_p=rc_p, **k):
                if SEG_MARK.strip() in str(cmd[-1]):
                    if out_s is None:
                        raise subprocess.TimeoutExpired(cmd, 600)
                    return subprocess.CompletedProcess(cmd, rc_p, out_s, "")
                return fake_ok(cmd, **k)
            rc_c = cmd_profile_check(["--path", str(prof), "--segments"], via=via, log=lambda *_: None, run=fake_cut,
                                     which=lambda _n: "/fake/pwsh", cache=cache_file, env={})
            rc3 = json.loads((via / UI_DIR / "PROFILE_CHECK_latest.json").read_text(encoding="utf-8"))
            fails.append((rc_c, rc3["lamp"], bool(rc3.get("segments_fail"))))
        chk("⑫ 乾淨設定檔 + 鍵一致 + pwsh 在 = 綠 · 沒有 pwsh 的 --segments = 黃(SKIP 不冒充綠)"
            " · 量測 rc 非 0 / 沒結尾行 / 段數不符 / 逾時 = 黃",
            rc_g == 0 and rc_s == 2 and rec2["segments"] is None and rec2["lamp"] == "YELLOW"
            and fails == [(2, "YELLOW", True)] * 4, (rc_g, rc_s, fails))
    lt = loader_tail()
    lt_text = lt.read_text(encoding="utf-8") if lt else ""
    prof_l = PRIOR.ps_profile(lt_text) if lt else {"kind": "MISSING"}
    chk("⑬ ProfileLoader 尾版 v0108:薄殼(PS 普查同一把尺)· 先讀快取 · 沒命中照 v0107 叫中樞 + --cache-out · 不設同意閘",
        lt is not None and _vnum(lt) >= LOADER_CACHE_MIN and prof_l["kind"] == "THIN" and "--cache-out" in lt_text
        and "VIAEmitStale" in lt_text and "Invoke-Expression" in lt_text and "GetFolderPath('LocalApplicationData')" in lt_text
        and "SHA256]::HashData" in lt_text and "$PSScriptRoot.ToLowerInvariant()" in lt_text
        and not re.search(r"\$env:VIA_(NET|SCRAPE)_CONSENT\s*=", lt_text), (lt and lt.name, prof_l))
    rec = PRIOR.ps_parse_errors(lt) if lt else None
    if rec is None:
        skipped("⑭ ProfileLoader v0108 PS 語法")
    else:
        chk("⑭ ProfileLoader v0108 PS 語法 0 錯", rec == 0, rec)
    CMD_HOME.main = PRIOR.hub_route            # 前版自測驗「dispatch 走到前版 hub_route」:跑它時把接線還給前版,跑完接回本版
    try:
        with contextlib.redirect_stdout(io.StringIO()) as pout:
            prc = PRIOR.selftest()
    finally:
        CMD_HOME.main = hub_route
    chk("⑮ 直接前版 v0134 自測單獨跑過(裁定甲)", prc == 0, pout.getvalue().strip().splitlines()[-1:] if pout.getvalue() else prc)
    # 判決字放在數字前:交接標記「[計] <TAG> 自測 PASS」不隨選配檢查(pwsh)多寡改變
    print("[計] %s 自測 %s · %d/%d%s" % (TAG, "PASS" if not fail else "FAIL", ok, ok + fail, " · SKIP %d(黃)" % skip if skip else ""))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
