#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL225_VersionPanorama v0103 — 薄尾:加速器「現役解析」跟載入器尾版走,不釘 SUP_MDL737 v0108

2026-12-06(VCGC-REQ358):VCGC `tools activate` 把鎖冊加速器換成 VeritasCeleritas_v1148 後,交接案 version_panorama_loader 紅。
根因:v0100 本體的 `_resolved()` 寫死載入 SUP_MDL737 第 0108 版,拿它的 CEL_CANDIDATES[-1](= v1141)當「現役」,
所以引擎冊席位(VIA-SYS-0067 → v1148)永遠對不上。v0109 起 CEL_CANDIDATES 第一個就是鎖冊的那一支,實際載入也照它。
本尾版只換 v0100 的 `_resolved()` 的加速器那一格:取 SUP_MDL737 家族「最大版號」的尾版(glob,不寫死)的 CEL_CANDIDATES[0];
網路那一格照 v0100 原樣。其餘全照 v0102(CRLF 比法)與 v0101 / v0100(L04 · L05)。唯讀;不改鎖冊、不改元件冊。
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
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====
import contextlib
import importlib.util
import io
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_MDL225_VersionPanorama"
LOADER_STEM = "SUP_MDL737_SuperAccelModule"


def _vnum(p: Path) -> int:
    m = re.search(r"_v(\d+)$", p.stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location("cgc_mdl225_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)

ENGINE_TAG = "CGC_MDL225_VersionPanorama_v" + Path(__file__).stem.rsplit("_v", 1)[-1]


def __getattr__(name):
    return getattr(PRIOR, name)


def _base_module():
    """沿 PRIOR 鏈找到定義 `_resolved` 且寫死 v0108 的本體(v0100)。"""
    mod, seen = PRIOR, 0
    while mod is not None and seen < 10:
        if Path(getattr(mod, "__file__", "")).stem.endswith("_v0100"):
            return mod
        mod, seen = getattr(mod, "PRIOR", None), seen + 1
    return None


BASE = _base_module()
_BASE_RESOLVED = BASE._resolved if BASE is not None else None


def loader_tail() -> Path | None:
    root = HERE.parent
    tails = [p for p in root.glob(LOADER_STEM + "_v*.py") if _vnum(p) >= 0]
    return max(tails, key=_vnum) if tails else None


def live_accelerator() -> str:
    """載入器尾版實際的解析序第一個(v0109 起 = 鎖冊那一支)。載不起來回 ''(照實紅,不猜)。"""
    tail = loader_tail()
    if tail is None:
        return ""
    name = "accel_tail_panorama_" + tail.stem
    try:
        spec = importlib.util.spec_from_file_location(name, tail)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(mod)
        cands = tuple(getattr(mod, "CEL_CANDIDATES", ()) or ())
    except Exception:  # noqa: BLE001
        return ""
    return Path(cands[0]).name if cands else ""


def _resolved() -> dict:
    out = dict(_BASE_RESOLVED()) if _BASE_RESOLVED else {}
    out["accelerator"] = live_accelerator()
    return out


if BASE is not None:
    BASE._resolved = _resolved      # v0100 check() 用載入器尾版的解析


def selftest() -> int:
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    rc = PRIOR.selftest()
    print(f"=== {ENGINE_TAG} 薄尾加檢(加速器現役跟載入器尾版)===")
    tail = loader_tail()
    live = live_accelerator()
    lock = json.loads(PRIOR.LOCK.read_text(encoding="utf-8")) if PRIOR.LOCK.is_file() else {}
    want = Path((lock.get("accelerator") or {}).get("path", "")).name
    chk("⑬ 找到 v0100 本體並換掉它的 _resolved", BASE is not None and BASE._resolved is _resolved,
        Path(getattr(BASE, "__file__", "-")).name)
    chk("⑭ 載入器取家族最大版號(不釘 v0108)", tail is not None and _vnum(tail) >= 109, tail.name if tail else "ABSENT")
    chk("⑮ 現役加速器 = 鎖冊那一支", bool(live) and live == want, f"{live or '-'} / 鎖 {want or '-'}")
    with contextlib.redirect_stdout(io.StringIO()):
        card = PRIOR.check()
    eng = [r for r in card["rows"] if r["family"] == "accelerator" and r["role"] == "engine"]
    chk("⑯ 真樹加速器席位列綠", bool(eng) and all(r["lamp"] == "GREEN" for r in eng), " · ".join(r["file"] for r in eng))
    own = Path(__file__).read_text(encoding="utf-8")
    chk("⑰ 本檔不寫死工具檔名", re.search(r"VeritasCeleritas_v\d{4}\.py|SUP_MDL737_SuperAccelModule_v\d{4}\.py", own) is None)
    ok = rc == 0 and all(results)
    print(f"  {ENGINE_TAG} 薄尾 {sum(results)}/{len(results)} · v0102 鏈 {'PASS' if rc == 0 else 'FAIL'} · 合計 {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    return PRIOR.main()


if __name__ == "__main__":
    raise SystemExit(main())
