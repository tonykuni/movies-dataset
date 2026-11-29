#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VCGC_ToolMatrix v0101 — v0100 的薄尾:同夾有好幾版加速器入口(AccelRunner)時,一律指最新那版

為什麼有這版(PR #803 · 2026-11-29):v0312 的加速器入口出了 v0101(換成鎖定視覺),v0100 照留。
  v0100 在 ④ 工具包候選 取 `glob("*_AccelRunner_v*.py")` 的第一個、⑥ 加速器 的說明也取第一個符合的;
  glob 的順序由檔案系統決定,兩版並存時可能指到舊版。本版只把這兩處換成「版號最大」那支,其餘全照 v0100。
用法同 v0100:python VCGC_ToolMatrix_v0101.py build [--out <夾>] · check · --selftest
前版 v0100 不改(經 PRIOR 鏈載入,公開名稱經 __getattr__ 轉接);零網路 · 不執行被掃的檔(只 ast.parse)。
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

import ast
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

VERSION = "v0101"
TAG = "VCGC_ToolMatrix " + VERSION
HERE = Path(__file__).resolve().parent
PRIOR_GLOB = "VCGC_ToolMatrix_v*.py"
RUNNER_GLOB = "*_AccelRunner_v*.py"
_ENGINE_GLOB_RX = re.compile(r'ENGINE_GLOB\s*=\s*"([^"]+)"')
_RUNNER_V_RX = re.compile(r"_v(\d{4})\.py$")


def _prior_path() -> Path:
    """前版 = 同夾同家族、版號比自己小的最大那支(不寫死檔名;換版不斷鏈)。"""
    me = int(VERSION[1:])
    best, bv = None, -1
    for q in HERE.glob(PRIOR_GLOB):
        m = re.search(r"_v(\d{4})\.py$", q.name)
        v = int(m.group(1)) if m else -1
        if bv < v < me:
            best, bv = q, v
    if best is None:
        raise FileNotFoundError(PRIOR_GLOB + " < " + VERSION)
    return best


def _load_prior():
    p = _prior_path()
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PRIOR = _load_prior()
_PRIOR_ACCEL_STATE = PRIOR.accel_state
_PRIOR_COLLECT = PRIOR.collect


def __getattr__(name):  # 前版公開名稱轉接(row · render_md · render_csv · parse_verbs …)
    return getattr(PRIOR, name)


def _rv(p: Path) -> int:
    m = _RUNNER_V_RX.search(p.name)
    return int(m.group(1)) if m else -1


def newest_runner(engine: Path) -> str:
    """同夾、ENGINE_GLOB 對得上這支原件的加速器入口裡版號最大的那支檔名;沒有 → ''。"""
    best = None
    for r in engine.parent.glob(RUNNER_GLOB):
        m = _ENGINE_GLOB_RX.search(r.read_text(encoding="utf-8", errors="replace"))
        if m and engine.match(m.group(1)) and (best is None or _rv(r) > _rv(best)):
            best = r
    return best.name if best else ""


def accel_state(path: Path) -> tuple:
    state, note = _PRIOR_ACCEL_STATE(path)
    if state == "RUNNER":
        note = newest_runner(Path(path)) or note
    return state, note


def collect(*a, **k) -> list:
    rows = _PRIOR_COLLECT(*a, **k)
    kit = Path(k.get("kit") or (a[1] if len(a) > 1 else PRIOR.KIT))
    for r in rows:
        if r.get("section") == "④ 工具包候選" and r.get("entry"):
            eng = kit / r["entry"]
            nr = newest_runner(eng) if eng.is_file() else ""
            if nr:
                r["command"] = f"python {Path(r['entry']).parent}/{nr} …"
    return rows


PRIOR.accel_state = accel_state
PRIOR.collect = collect
PRIOR.TAG = TAG


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:200]) if note and not cond else ""), flush=True)

    chk("① 加速器執行時真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    print("  ── 前版 v0100 自測(經本版換過的兩處跑)──", flush=True)
    chk("② 前版 v0100 自測全綠(單一入口時行為不變)", PRIOR.selftest() == 0)
    with tempfile.TemporaryDirectory(prefix="vcgc_matrix101_") as td:
        t = Path(td)
        kit = t / "kit"
        (kit / "v1").mkdir(parents=True)
        (kit / "v1" / "Eng_v0101.py").write_text("# [VIA:ACCEL-BRIDGE]\nx = 1\n", encoding="utf-8")
        for v in ("v0101", "v0100", "v0102"):
            (kit / "v1" / f"Eng_AccelRunner_{v}.py").write_text('import VIA_SuperAccel_Module\nENGINE_GLOB = "Eng_v*.py"\n', encoding="utf-8")
        (kit / "v1" / "Other_AccelRunner_v0109.py").write_text('import VIA_SuperAccel_Module\nENGINE_GLOB = "Other_v*.py"\n', encoding="utf-8")
        (kit / "toolkit.index.json").write_text(json.dumps({"available_candidate": "v1", "entrypoint": "v1/Eng_v0101.py",
                                                            "validation": {"fixture_tests": 3}}), encoding="utf-8")
        inp = t / "inputs.json"
        inp.write_text(json.dumps({"pending_host_uploads": []}), encoding="utf-8")
        rows = PRIOR.collect(via=t, kit=kit, inputs=inp, live=False)
        kitrow = [r for r in rows if r["section"] == "④ 工具包候選" and r["name"] == "v1"]
        accrow = [r for r in rows if r["section"] == "⑥ 加速器" and r["name"] == "Eng_v0101.py"]
        chk("③ 三版入口並存:④ 指令指最新 v0102(不管檔案系統列出的順序)· 別支原件的入口不算",
            kitrow and kitrow[0]["command"] == "python v1/Eng_AccelRunner_v0102.py …", kitrow)
        chk("④ ⑥ 加速器的說明也指最新 v0102 · 分類仍是 RUNNER",
            accrow and accrow[0]["accel"] == "RUNNER" and accrow[0]["note"] == "Eng_AccelRunner_v0102.py", accrow)
        chk("⑤ 沒有入口的原件 → ''(不亂指)", newest_runner(kit / "v1" / "Nope_v0100.py") == "")
    src = Path(__file__).read_text(encoding="utf-8")
    names = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names}
    chk("⑥ 第 3 行標記 · 語法樹真匯入 · 本檔不出網",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "socket", "urllib.request", "http.client"} & names))
    good = all(ok)
    print("[計] " + TAG + " 本版 %d/%d · %s" % (sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    return PRIOR.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
