#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_SystemManager v0127 — 薄尾(v0126 以前一字不動):launch 多兩道 —— 加速器生效覆蓋 · 改動連動

實錄(2026-12-02 審查頁 A4):launch 8/8 道都綠或黃,但「加速器真的載到」與「改動連動缺項」不在 launch 裡,
要另外下 BridgeSweeper / ChangeSync 才看得到;CLAUDE.md 要求兩者每輪都量(覆蓋以生效計 · REQ291 改動連動守門)。
本版只換 v0122 那一層的 plan():原本 6 道照舊在前,後面加兩道(同一個並行池,道數規則不變):
  accel       CGC_MDL124_BridgeSweeper 尾版 --effective --scope vcgc   只量不補;燈照它自己的 rc(紅就是紅,不改判)
  changesync  VIA_ChangeSync 尾版 check                                 缺項 → 它的 rc
找不到工具 → 那一道 file=None(跑時記灰,不冒充)。其餘動詞(telemetry · toolbox · 預設)原樣轉交 v0126。
零網路 · 零 TA-Lib · 不設同意閘 · 不寫別的系統的檔。
用法:VIA_FROM_VCGC=YES python CGC_SystemManager_v0127.py launch [--plan] [--no-open] [--plain] · --selftest
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
try:
    import os as _sa_os
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_hit = None
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.append(_sa_Path(_sa_os.environ["VIA_REPO"]).resolve())
    for _sa_r in _sa_roots:
        for _sa_q in (_sa_r, *_sa_r.parents):
            for _sa_c in (_sa_q / "supportive modules", _sa_q / "VeritasIntelligenceAnalytics" / "supportive modules"):
                if (_sa_c / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit:
                break
        if _sa_hit:
            break
    if _sa_hit and str(_sa_hit) not in _sa_sys.path:
        _sa_sys.path.insert(0, str(_sa_hit))
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席時照樣載得起來
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_SystemManager"
VERSION = "v0127"
TAG = f"{_STEM} {VERSION}"
ACCEL_GLOB = "CGC_MDL124_BridgeSweeper_v*.py"
SYNC_GLOB = "VIA_ChangeSync_v*.py"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


_BELOW = [p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)]
if not _BELOW:   # 放錯倉:照實停,不丟例外(同 v0122)
    print(f"[RED] {HERE} 沒有 {_STEM} 前版;這份不是主工作倉。", flush=True)
    raise SystemExit(3)
PRIOR_PATH = max(_BELOW, key=_vnum)
_spec = importlib.util.spec_from_file_location(f"cgc_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _home(name: str):
    """定義 name 的那一層(本檔之下的鏈:v0126 → v0125 → … → v0122)。"""
    m = PRIOR
    while m is not None:
        if name in vars(m):
            return m
        m = vars(m).get("PRIOR")
    raise LookupError(name)


_PLAN_HOME = _home("plan")
_PREV_PLAN = _PLAN_HOME.plan


def _tail(folder: Path, pattern: str):
    c = [p for p in Path(folder).glob(pattern) if _vnum(p) >= 0]
    return max(c, key=_vnum) if c else None


def extra_lanes(via: Path, reg: Path, timeout: int = 3600) -> list:
    def step(name, f, argv, why, cap):
        return {"name": name, "file": str(f) if f else None, "argv": list(argv), "why": why, "timeout": int(min(cap, timeout))}
    return [
        step("accel", _tail(reg, ACCEL_GLOB), ["--effective", "--scope", "vcgc"],
             "加速器生效覆蓋(語法樹匯入 + 執行時載到;只量不補)", 1200),
        step("changesync", _tail(Path(via) / "docs" / "handoff" / "ai", SYNC_GLOB), ["check"],
             "改動連動守門(該跟著改的冊 / 清單缺幾項)", 600),
    ]


def plan(via=None, reg=None, full: bool = False, self_file=None, timeout: int = 3600) -> dict:
    via = Path(via) if via is not None else _PLAN_HOME.VIA
    reg = Path(reg) if reg is not None else _PLAN_HOME.HERE
    p = _PREV_PLAN(via, reg, full, self_file, timeout)
    have = {s["name"] for s in p["lanes"]}
    p["lanes"] = list(p["lanes"]) + [s for s in extra_lanes(via, reg, timeout) if s["name"] not in have]
    return p


def install() -> None:
    """掛到定義 plan 的那一層(v0123 的 launch 經 PRIOR.plan 叫它)。可重複呼叫。"""
    _PLAN_HOME.plan = plan
    say_home = _home("say")                          # launch 的日誌與收據取這一層的 VERSION / TAG(同 v0124)
    say_home.VERSION = VERSION
    say_home.TAG = TAG


install()


def launch(argv: list, **kw) -> int:
    kw.setdefault("self_file", Path(__file__).resolve())
    return PRIOR.launch(argv, **kw)


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        return selftest()
    if a[:1] == ["launch"]:
        return launch(a[1:])
    return PRIOR.main()


def selftest() -> int:
    ok, bad = [], []

    def chk(name, cond, note=""):
        (ok if cond else bad).append(name)
        print(("  [OK] " if cond else "  [NG] ") + name + (f" · {note}" if note else ""), flush=True)

    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不設同意閘",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+talib", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body))
    chk("② 前版經 glob 載入(本檔之下最大的一版)", PRIOR_PATH == max(_BELOW, key=_vnum), PRIOR_PATH.name)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("③ TAILAPI:前版公開名稱從本版都拿得到", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    real = plan()
    names = [s["name"] for s in real["lanes"]]
    old = [s["name"] for s in _PREV_PLAN()["lanes"]]
    chk("④ 真倉計畫:原本的道照舊在前 · 後面加 accel · changesync · gate / post 不變",
        names == old + ["accel", "changesync"] and real["gate"]["name"] == "token" and real["post"]["name"] == "overview", names)
    by = {s["name"]: s for s in real["lanes"]}
    chk("⑤ 兩道解析到尾版、參數對",
        by["accel"]["file"] and Path(by["accel"]["file"]).name.startswith("CGC_MDL124_BridgeSweeper_v")
        and by["accel"]["argv"] == ["--effective", "--scope", "vcgc"]
        and by["changesync"]["file"] and Path(by["changesync"]["file"]).name.startswith("VIA_ChangeSync_v")
        and by["changesync"]["argv"] == ["check"], (by["accel"]["file"], by["changesync"]["file"]))
    with tempfile.TemporaryDirectory(prefix="cgc127_") as td:
        empty = extra_lanes(Path(td), Path(td))
        (Path(td) / "CGC_MDL124_BridgeSweeper_v0001.py").write_text("", encoding="utf-8")
        (Path(td) / "CGC_MDL124_BridgeSweeper_v0002.py").write_text("", encoding="utf-8")
        two = extra_lanes(Path(td), Path(td), timeout=300)
    chk("⑥ 找不到工具 → file=None(跑時記灰)· 有兩版取尾版 · 逾時不超過 launch 的 --timeout",
        all(s["file"] is None for s in empty) and Path(two[0]["file"]).name.endswith("_v0002.py")
        and two[0]["timeout"] == 300 and two[1]["timeout"] == 300, two)
    chk("⑦ 掛在定義 plan 的那一層(v0123 的 launch 經 PRIOR.plan 叫到本版)", _PLAN_HOME.plan is plan, _PLAN_HOME.__name__)
    cp = subprocess.run([sys.executable, str(Path(__file__).resolve()), "launch", "--plan", "--plain", "--no-open"],
                        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600, cwd=str(HERE))
    out = cp.stdout or ""
    chk("⑧ launch --plan 乾跑:計畫列出 accel 與 changesync(不真跑)",
        cp.returncode == 0 and re.search(r"\[計畫\] accel ", out) and re.search(r"\[計畫\] changesync ", out), out[-400:])
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=1800, cwd=str(HERE))
    chk(f"⑨ 直接前版 {PRIOR_PATH.name} 自測單獨跑過(裁定甲)", cp.returncode == 0, (cp.stdout or "")[-300:])
    n = len(ok) + len(bad)
    print(f"{TAG} selftest {len(ok)}/{n}", flush=True)
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
