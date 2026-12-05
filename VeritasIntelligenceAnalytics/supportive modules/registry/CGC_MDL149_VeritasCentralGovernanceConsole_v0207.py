#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""CGC_MDL149_VeritasCentralGovernanceConsole v0207 — 薄尾(v0206 一字不動):主控台起跑就撤 PYTHONHOME,家族子行程不再載錯版標準庫

實錄(2026-12-05,工作站):handoff test 的 vdf_fetch_integration · V-vrn-eng112-v0100 在主機 rc 1「AssertionError: SRE module mismatch」,容器綠。
  探針(run --family vdf)顯示:母行程是 uv 建的境(via_core / base / via_vdf / via_nlp …)時,子行程帶
  PYTHONHOME=<uv>\python\cpython-3.12-windows-x86_64-none;家族境 via_vdf_312 / via_vrn_312 實際是 3.13.7 → 載 3.12 的 re → 爆。
  來源不是殼層:uv 0.11 建的 venv python.exe(47 KB 轉跳器)在自己的行程環境放 PYTHONHOME=home(-S 也有;uv 本體 python 沒有),
  孫行程照繼承。bootstrap/sitecustomize 的 _scrub_pythonhome(批514 · L32)早有同一判法,但只在 PYTHONPATH 帶 bootstrap 的行程生效,
  主控台 run 沒帶。
本版只做一件事:
  ① 匯入時照 sitecustomize 的判法撤掉本行程的 PYTHONHOME(VIA_KEEP_PYTHONHOME=1 保留),撤了什麼寫 VIA_PYTHONHOME_SCRUBBED(存證);
     本行程早已用完它,之後主控台生的每一個子行程(任何動詞、任何家族)都不繼承。
  其餘動詞原樣交 v0206(同一行程)。零網路 · 不碰 TA-Lib · 不寫檔 · 不 import 他系統。
  根治(操作員的手,不在本版):名字寫 _312 / _311 卻是 3.13.7 的家族境,照環境規範重建(via-envgov plan → apply --approve)。
用法照舊:VIA_FROM_VCGC=YES python CGC_MDL149_VeritasCentralGovernanceConsole_v0207.py <動詞…> · --selftest
"""
from __future__ import annotations

import os

KEEP_FLAG = "VIA_KEEP_PYTHONHOME"
SCRUB_NOTE = "VIA_PYTHONHOME_SCRUBBED"


def scrub_pythonhome(env) -> str:
    """env 有 PYTHONHOME 而且沒要求保留 → 撤掉、記下原值並回傳;否則回空字串。env 可以是 os.environ 或一般 dict。"""
    ph = env.get("PYTHONHOME")
    if ph and env.get(KEEP_FLAG) != "1":
        env.pop("PYTHONHOME", None)
        env[SCRUB_NOTE] = ph
        return ph
    return ""


SCRUBBED = scrub_pythonhome(os.environ)              # 越早越好:下面載前版鏈時就不帶了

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
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL149_VeritasCentralGovernanceConsole"
VERSION = "v0207"
TAG = STEM + " " + VERSION


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)              # v0206
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--selftest"]:
        return selftest()
    return PRIOR.main(a)


_PROBE = (
    "import importlib.util as u, subprocess, sys\n"
    "s = u.spec_from_file_location('probe_v0207', sys.argv[1]); m = u.module_from_spec(s); s.loader.exec_module(m)\n"
    # 孫行程用本體直譯器:uv 的 venv 轉跳器自己會再放 PYTHONHOME,用它就分不出「繼承」與「自己放」
    "r = subprocess.run([getattr(sys, '_base_executable', sys.executable), '-c', 'import os; print(os.environ.get(\"PYTHONHOME\"))'], capture_output=True, text=True)\n"
    "print('GRANDCHILD=' + r.stdout.strip())\n"
)


def selftest() -> int:
    bad = []

    def chk(name, cond, note=""):
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + note) if note else ''}")
        if not cond:
            bad.append(name)

    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋在第 3 行且執行時載到", src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None)
    e = {"PYTHONHOME": "X:/py312"}
    chk("② 有 PYTHONHOME → 撤掉並存證", scrub_pythonhome(e) == "X:/py312" and "PYTHONHOME" not in e and e[SCRUB_NOTE] == "X:/py312")
    e = {"PYTHONHOME": "X:/py312", KEEP_FLAG: "1"}
    chk("② VIA_KEEP_PYTHONHOME=1 → 保留", scrub_pythonhome(e) == "" and e["PYTHONHOME"] == "X:/py312")
    chk("② 沒有 PYTHONHOME → 不動", scrub_pythonhome({}) == "")
    chk("③ 本行程匯入後 os.environ 已無 PYTHONHOME", "PYTHONHOME" not in os.environ or os.environ.get(KEEP_FLAG) == "1")
    env = {k: v for k, v in os.environ.items() if k != KEEP_FLAG}
    env["PYTHONHOME"] = sys.base_prefix              # 合法的 home:子行程起得來,驗的是「孫行程不繼承」
    probe = subprocess.run([sys.executable, "-c", _PROBE, __file__], env=env, capture_output=True, text=True, timeout=600)
    got = [ln for ln in probe.stdout.splitlines() if ln.startswith("GRANDCHILD=")]
    chk("④ 主控台載入後生的子行程看不到 PYTHONHOME", probe.returncode == 0 and got == ["GRANDCHILD=None"],
        (got or [probe.stderr.strip()[-80:] or "(無輸出)"])[-1])
    chk("⑤ TAILAPI:registry_sync 經本檔取得", callable(__getattr__("registry_sync")))
    print(f"[{TAG}] selftest {'PASS' if not bad else 'FAIL ' + ' · '.join(bad)}")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
