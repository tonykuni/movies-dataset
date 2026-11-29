#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL056_InstallGate v0108 — 薄尾(v0107 以前一字不動):分流與三鏡像改讀「最新一版」環境基準冊

2026-11-29 容器實錄:VIA_DailyBackup full 的 ② 補裝經本閘裝了 joblib · pyvips · watchdog 進 base;隨後 via-envgov run
  (MDL135,讀 VIA_EnvGovernance_Baseline_v0104)把這三件判成「base 封鎖家族件」紅 —— v0104 的 families 裡
  joblib ∈ ml_boost(via_mix_ds_np2_M)· pyvips ∈ ocr(via_paddle_311)· watchdog ∈ dev_tools(via_tools_312)。
  根因:v0105 把基準冊釘死成 VIA_EnvGovernance_Baseline_v0100.json(BASELINE 常數),v0101–v0104 新加的家族成員
  本閘都看不到 → 「特殊環境及分類一律單獨安裝」(⑥)漏判,同一個 VCGC 的兩支工具對同一件給出相反的落點。
本版:
  ① 載入時把 v0105 的 BASELINE 換成 registry 夾裡版號最大的 VIA_EnvGovernance_Baseline_v*.json(找不到才留原值);
     route()(⑥ 分流)與 mirrors()(三鏡像)都在呼叫當下讀 BASELINE,所以兩者一起改讀新冊。
  ② 其餘(plan-check · from-plan · 綁目標環境 · 同意閘只在子行程)全照前版。
動詞照前版:--plan-check <件…> | --from-plan | --selftest | (其餘照 v0104)
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(graceful;執行時載得到才算) =====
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "CGC_MDL056_InstallGate"
TAG = "CGC_MDL056_InstallGate v0108"
VERBS = ("--plan-check", "--from-plan", "--selftest")          # 動詞照前版;本版沒有新增
BASELINE_FAMILY = "VIA_EnvGovernance_Baseline"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0108", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0107
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _chain() -> list:
    out, m = [], PRIOR
    while m is not None and m not in out:
        out.append(m)
        m = vars(m).get("PRIOR")
    return out


BASE_HOME = next(m for m in _chain() if "BASELINE" in vars(m) and callable(vars(m).get("route")))   # v0105
PINNED_BASELINE = BASE_HOME.BASELINE


def newest_baseline(folder: Path | None = None):
    """registry 夾裡版號最大的環境基準冊;沒有任何一版 → None。"""
    folder = Path(folder) if folder is not None else PINNED_BASELINE.parent
    hits = [p for p in folder.glob(BASELINE_FAMILY + "_v*.json") if _vnum(p) >= 0]
    return max(hits, key=_vnum) if hits else None


def install(folder: Path | None = None) -> Path:
    nb = newest_baseline(folder)
    BASE_HOME.BASELINE = nb if nb is not None else PINNED_BASELINE
    return BASE_HOME.BASELINE


install()


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def plan_check(pkgs: list, run=None, env: dict | None = None, say=print) -> dict:
    """同 v0107(三鏡像 · 計畫記目標環境);分流改讀最新基準冊。尾版照樣提供(VCGC 中樞以尾版有沒有 plan_check 認得三鏡像安裝閘)。"""
    return PRIOR.plan_check(pkgs, run=run, env=env, say=say)


def from_plan(installer=None, say=print) -> int:
    return PRIOR.from_plan(installer=installer, say=say)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    import json
    import os
    import subprocess
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(只讀真冊 · 暫存夾夾具 · 零安裝 · 零網路)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    nb = newest_baseline()
    chk("② v0105 的 BASELINE 換成 registry 裡版號最大的基準冊(不再釘 v0100)",
        nb is not None and BASE_HOME.BASELINE == nb and _vnum(nb) > _vnum(PINNED_BASELINE)
        and Path(BASE_HOME.__file__).stem.endswith("v0105"), (BASE_HOME.BASELINE, nb, PINNED_BASELINE))
    fam = {}
    for fk, f in (json.loads(nb.read_text(encoding="utf-8")).get("families") or {}).items():
        for m in f.get("members") or []:
            fam.setdefault(BASE_HOME.canon(m), f.get("target_env"))
    want = {p: fam.get(p) for p in ("joblib", "pyvips", "watchdog")}
    base, special = BASE_HOME.route(["joblib", "pyvips", "watchdog", "yfinance"])
    got = {s["pkg"]: s["env"] for s in special}
    chk("③ 2026-11-29 實錄三件(joblib · pyvips · watchdog)照最新基準冊分到各自的家族境,不進 base(與 via-envgov 同判)",
        all(want.values()) and all(got.get(p) == e for p, e in want.items()) and not ({"joblib", "pyvips", "watchdog"} & set(base)),
        (want, got, base))
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        (t / (BASELINE_FAMILY + "_v0100.json")).write_text(json.dumps({"families": {}}), encoding="utf-8")
        (t / (BASELINE_FAMILY + "_v0103.json")).write_text(json.dumps({"families": {"x": {"members": ["zzz-pkg"], "target_env": "via_x"}}}),
                                                           encoding="utf-8")
        (t / (BASELINE_FAMILY + "_v0103_note.json")).write_text("{}", encoding="utf-8")
        try:
            picked = install(t)
            b2, s2 = BASE_HOME.route(["zzz-pkg", "plainpkg"])
            empty = Path(td) / "empty"
            empty.mkdir()
            fallback = install(empty)
        finally:
            install()
        chk("④ 夾具:取版號最大的(v0103,不吃 _v0103_note 這種非版號檔)· 分流照它 · 夾裡一版都沒有 → 留原釘值不崩",
            picked.name == BASELINE_FAMILY + "_v0103.json" and s2 == [{"pkg": "zzz-pkg", "family": "x", "env": "via_x"}]
            and b2 == ["plainpkg"] and fallback == PINNED_BASELINE, (picked, s2, b2, fallback))
    chk("⑤ 自測結束後 BASELINE 還原成真冊最新版", BASE_HOME.BASELINE == nb, BASE_HOME.BASELINE)
    env = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1")
    env.pop("VIA_NET_CONSENT", None)
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=900)
    chk("⑥ 直接前版 v0107 自測(乾淨子行程 · 不帶同意閘)rc 0", r.returncode == 0, r.stdout[-300:])
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑦ 第 3 行標記 · 語法樹真匯入加速器 · 本檔不出網(不匯入 urllib / requests / socket)· 不寫同意閘",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names)
        and "environ[\"VIA_NET_CONSENT\"] =" not in src, sorted(names))
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
