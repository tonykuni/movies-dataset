#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL124_BridgeSweeper v0114 — 薄尾(v0113 一字不動):PS 加速器橋掃描承認 VCGC 既有債帳上的 .ps1

實錄(2026-12-01,容器):交接案 ps_ownpage(CGC_MDL277 pslint)RED「缺加速器 2」——
  supportive modules/VCGC_TokenSavingToolkit/v0300/VIA_PanoramaFusion_Start_v0310.ps1 與 v0311/…_v0311.ps1。
  兩支都是已發布工具包的 2 行啟動器,早就在 VIA_CeleritasPolicy_AckDebt 帳上(操作員 2026-11-28 裁定「甲」:
  main 上原本就有的 .ps1 列既有債,L70 不改既有 .ps1);CGC_MDL183 的模板章閘照帳承認,但 pslint 走的是本家族的
  scan_ps,只認 PS_UNTOUCHABLE / _sha / 排除夾,帳上的檔照算 MISSING,同一支檔兩把尺。
本版:scan_ps 的 PS 排除再加一條「既有債帳上的檔」(帳 = VIA_CeleritasPolicy_AckDebt 尾版的 files + files_added),
  理由照寫,不注橋、不改檔;帳外照原判(棘輪不鬆)。前版各層手上的 _ps_excluded 都換成本版(v0113 會把前版全域抄進自己,
  只換一層會漏)。帳讀不到 = 不承認任何檔(照前版判)。零網路 · 零 TA-Lib · 不 import 他系統。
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
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL124_BridgeSweeper"
VERSION = "v0114"
ACK_GLOB = "VIA_CeleritasPolicy_AckDebt_v*.json"
ACK_WHY = "既有債帳(VIA_CeleritasPolicy_AckDebt · 裁定甲 · L70 不改既有 .ps1)"


def _vnum_v0114(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum_v0114(p) < _vnum_v0114(__file__)), key=_vnum_v0114)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
for _n, _v in vars(PRIOR).items():
    if not _n.startswith("__") and _n not in globals():
        globals()[_n] = _v


def _chain() -> list:
    out, m, seen = [], PRIOR, set()
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        out.append(m)
        m = vars(m).get("PRIOR")
    return out


SCAN_HOME = next(m for m in _chain() if "scan_ps" in vars(m) and "_ps_excluded" in vars(m))
_PS_EXCLUDED_PREV = SCAN_HOME._ps_excluded
_ACK_CACHE: dict = {}


def ack_ledger(reg: Path | None = None) -> Path | None:
    reg = HERE if reg is None else Path(reg)
    fs = [p for p in reg.glob(ACK_GLOB) if _vnum_v0114(p) >= 0]
    return max(fs, key=_vnum_v0114) if fs else None


def ack_debt_files(reg: Path | None = None) -> frozenset:
    """帳尾版的 files(字串)+ files_added(每列 file);路徑一律 / 分隔、相對 VIA 根。帳不在 / 壞 = 空集合。"""
    p = ack_ledger(reg)
    if p is None:
        return frozenset()
    key = (str(p), p.stat().st_mtime_ns)
    if key not in _ACK_CACHE:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print("[%s %s] 既有債帳讀不到(%s):不承認任何檔,照前版判" % (STEM, VERSION, type(e).__name__), file=sys.stderr)
            d = {}
        out = {str(x).replace("\\", "/") for x in d.get("files") or [] if isinstance(x, str)}
        out |= {str(x.get("file", "")).replace("\\", "/") for x in d.get("files_added") or [] if isinstance(x, dict) and x.get("file")}
        _ACK_CACHE.clear()
        _ACK_CACHE[key] = frozenset(out)
    return _ACK_CACHE[key]


def _ps_excluded(p: Path) -> str:
    why = _PS_EXCLUDED_PREV(p)
    if why:
        return why
    try:
        rel = Path(p).resolve().relative_to(Path(SCAN_HOME.VIA).resolve()).as_posix()
    except ValueError:
        return ""
    return ACK_WHY if rel in ack_debt_files() else ""


def install() -> list:
    """前版各層手上的 _ps_excluded 都換成本版(含 v0113 抄進自己全域的那一份)。回換過的層名。"""
    done = []
    for m in [sys.modules.get(__name__), *_chain()]:
        if m is not None and vars(m).get("_ps_excluded") is _PS_EXCLUDED_PREV:
            m._ps_excluded = _ps_excluded
            done.append(getattr(m, "__name__", "?"))
    return done


def _restore() -> None:
    for m in [sys.modules.get(__name__), *_chain()]:
        if m is not None and vars(m).get("_ps_excluded") is _ps_excluded:
            m._ps_excluded = _PS_EXCLUDED_PREV


INSTALLED = install()


def selftest() -> int:
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s %s 自測(暫存冊;不讀本機狀態)===" % (STEM, VERSION), flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不設同意閘 · 不 import 他系統",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+talib", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body)
        and not re.search(r"^\s*(import|from)\s+(VDF|VRN|VQG|VAP)", body, re.M))
    chk("② 前版各層的 _ps_excluded 都換成本版(含 scan_ps 那一層)",
        SCAN_HOME._ps_excluded is _ps_excluded and all(vars(m).get("_ps_excluded") in (None, _ps_excluded) for m in _chain())
        and len(INSTALLED) >= 2, INSTALLED)
    with tempfile.TemporaryDirectory(prefix="mdl124_114_") as td:
        reg = Path(td)
        (reg / "VIA_CeleritasPolicy_AckDebt_v0100.json").write_text(json.dumps({"files": ["Old_v0100.ps1"]}), encoding="utf-8")
        (reg / "VIA_CeleritasPolicy_AckDebt_v0102.json").write_text(json.dumps(
            {"files": ["Old_v0100.ps1", "sub\\Win_v0100.ps1"], "files_added": [{"file": "kit/Start_v0311.ps1"}, {"why": "沒有 file"}]}),
            encoding="utf-8")
        got = ack_debt_files(reg)
        chk("③ 帳取尾版 · files + files_added · 反斜線轉 / · 沒有 file 的列不算",
            got == frozenset({"Old_v0100.ps1", "sub/Win_v0100.ps1", "kit/Start_v0311.ps1"}), sorted(got))
        (reg / "VIA_CeleritasPolicy_AckDebt_v0103.json").write_text("{壞", encoding="utf-8")
        import contextlib
        import io
        with contextlib.redirect_stderr(io.StringIO()) as er:
            bad = ack_debt_files(reg)
        chk("④ 帳壞 = 空集合(不承認任何檔)· 照實印一行", bad == frozenset() and "讀不到" in er.getvalue(), er.getvalue())
        chk("⑤ 帳不在 = 空集合", ack_debt_files(reg / "none") == frozenset())
    via = Path(SCAN_HOME.VIA)
    real = ack_debt_files()
    kit = "supportive modules/VCGC_TokenSavingToolkit/v0311/VIA_PanoramaFusion_Start_v0311.ps1"
    chk("⑥ 實帳:v0311 工具包啟動器在帳上 → 排除理由 = 既有債帳;帳外的檔(本版自己的 .py 同夾假名)不排除",
        kit in real and (not (via / kit).exists() or _ps_excluded(via / kit) == ACK_WHY)
        and _ps_excluded(via / "supportive modules" / "registry" / "Not_On_Ledger_v0100.ps1") == "", sorted(real)[:3])
    rows = SCAN_HOME.scan_ps("supportive modules/VCGC_TokenSavingToolkit")
    miss = [r["file"] for r in rows if r["state"] == "MISSING" and r["file"] in real]
    acked = [r["file"] for r in rows if r["why"] == ACK_WHY]
    chk("⑦ 實樹 scan_ps:帳上的工具包啟動器不再是 MISSING,理由照寫(不注橋、不改檔)", not miss and acked, (miss, acked[:3]))
    cp = subprocess.run([sys.executable, "-B", str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=1800, cwd=str(HERE))
    chk("⑧ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑨ 前版公開名稱本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    n = sum(ok)
    print("[計] %s %s 自測 %d/%d · %s" % (STEM, VERSION, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


def main() -> int:
    a = sys.argv[1:]
    if a == ["--selftest"]:
        return selftest()
    return PRIOR.main()


if __name__ == "__main__":
    raise SystemExit(main())
