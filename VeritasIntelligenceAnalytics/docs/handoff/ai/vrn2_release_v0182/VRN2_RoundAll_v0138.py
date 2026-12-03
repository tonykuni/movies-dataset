#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN2_RoundAll v0138 — v0137 薄尾(v0137 · v0136 一字不改):收尾 KPI 把 NILVAL 算「對上」· 共用市場擷取 MarketFetch v0114。

主機 v0137 兩輪貼回(2026-12-03 080702 / 210607)的兩件:
  ① 收尾 KPI「未達標(不符 1)」:那 1 筆是獨立驗證 v0114 的 NILVAL ——原文該期間是「n.a.」、冊裡是空值記號,兩邊一致
     (VRN2_IndependentVerifier_v0114 第 10 / 241 / 253 行:原文值 = 冊值 → 空值記號 NILVAL · 數字 PRESENT;值不同 / 對不齊才 FAIL)。
     v0136 的 KPI_GOOD 有 PRESENT 卻漏了 NILVAL → 對上的那筆被算成不符。v0138 把 NILVAL 加進 KPI_GOOD(驗算矩陣 VM_GOOD 同一套),
     其餘分類不動:FAIL / DUPKEY / 其他沒列的照樣算不符,OCR / EST / OCR_PENDING 照樣待人工。
  ② ⑥e 逾時 1920 秒(MISSING 1):v0136 本來就取共用夾 functional modules/VRN 的 MarketFetch 最高版號 → 放上 VRN2_MarketFetch_v0114
     (薄尾:已落盤的過去視窗不再每輪重跑 · 最新視窗排第一)就會被用到,本檔不另釘名。MISSING 1 那份是非台股代號(基本資料冊代號不是 4 碼)
     → MarketFetch 本來就只抓 TWSE / TPEX,設計上不在範圍(灰),不是擷取失敗。
套件、發行夾、runtime、收據、自測清單、Workbench 鏈、Combined 欄序、貼回包都沿用 v0137(套件 VRN2_Closeout_v0179 · 發行夾 v0181)。
前版位置:本檔旁 → ../vrn2_release_v0181/ → 本機 git 已抓下的 origin/<分支>、origin/main(git show · 只讀 · 不連外)。
動詞同 v0136(--selftest · --render-closeout · --confirm · --only …)。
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
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0138"
NAME = "VRN2_RoundAll"
HERE = Path(__file__).resolve().parent
AI_REL = "VeritasIntelligenceAnalytics/docs/handoff/ai"
_VER_RX = re.compile(r"(?:^|/)%s_v(\d{4})\.py$" % NAME)


def _below_self(paths):
    """一串路徑(字串或 Path)裡「比自己小的最大版」→ (版號, 路徑) 或 (-1, None)。glob 取 · 不釘死前版檔名。"""
    best = (-1, None)
    for p in paths:
        m = _VER_RX.search(str(p).replace("\\", "/"))
        if m and best[0] < int(m.group(1)) < int(VERSION[1:]):
            best = (int(m.group(1)), p)
    return best
BRANCH = "claude/sweet-hamilton-gei01h"
KPI_ADD = ("NILVAL",)                                     # 獨立驗證 v0114:原文值 = 冊值(n.a. ↔ 空值記號)→ 對上
MARKET_TOOL_MIN = 114                                     # 共用夾要有 VRN2_MarketFetch_v0114 以上


def _git_show_prior():
    """本機 git 已抓下的 origin/<分支> → origin/main 裡比自己小的最大版(只讀 · 不 fetch)。回 (bytes, 檔名, 出處) 或 (None, None, 原因)。"""
    why = "本機 git 的 origin/%s 與 origin/main 都沒有比 %s 小的 %s" % (BRANCH, VERSION, NAME)
    for cwd in (Path.cwd(), HERE):
        try:
            top = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=60).stdout.strip()
        except (OSError, subprocess.TimeoutExpired) as error:
            why = "git 叫不起來(%s)" % type(error).__name__
            continue
        if not top:
            continue
        for ref in ("origin/" + BRANCH, "origin/main"):
            ls = subprocess.run(["git", "-C", top, "ls-tree", "-r", "--name-only", ref, "--", AI_REL], capture_output=True, text=True, timeout=120)
            _, rel = _below_self(ls.stdout.splitlines() if ls.returncode == 0 else [])
            if rel is None:
                continue
            r = subprocess.run(["git", "-C", top, "show", "%s:%s" % (ref, rel)], capture_output=True, timeout=120)
            if r.returncode == 0 and r.stdout:
                return r.stdout, rel.rsplit("/", 1)[-1], "git %s" % ref
    return None, None, why


def _prior_path() -> Path:
    """前版:本檔旁 → 兄弟發行夾 ../vrn2_release_v*/(都取比自己小的最大版)→ 本機 git 已抓下的 ref。"""
    _, cand = _below_self(list(HERE.glob(NAME + "_v*.py")) + list(HERE.parent.glob("vrn2_release_v*/%s_v*.py" % NAME)))
    if cand is not None:
        return Path(cand)
    data, fname, why = _git_show_prior()
    if data is None:
        raise FileNotFoundError("前版(比 %s 小的 %s)不在本檔旁 / 兄弟發行夾,%s" % (VERSION, NAME, why))
    out = Path(tempfile.gettempdir()) / ("vrn2_roundall_prior_%s" % VERSION) / fname
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return out


def _load_prior():
    path = _prior_path()
    spec = importlib.util.spec_from_file_location("vrn2_roundall_prior_v0137", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


P137 = _load_prior()                      # v0137(薄尾)
PRIOR = P137.PRIOR                        # v0136(本體 · 流程都在這裡)
_PRIOR_GOOD = frozenset(PRIOR.KPI_GOOD)


def _apply() -> None:
    """KPI_GOOD / VM_GOOD 加 NILVAL(只在本行程 · v0136 / v0137 檔不動)。"""
    PRIOR.VERSION = VERSION
    good = set(PRIOR.KPI_GOOD) | set(KPI_ADD)
    PRIOR.KPI_GOOD = good
    PRIOR.VM_GOOD = good


_apply()


def market_tools(root: Path) -> list:
    """跟 v0136 同一個取法:共用夾 functional modules/VRN 的 VRN2_MarketFetch_vNNNN.py,依版號排序。"""
    shared = Path(root) / "functional modules" / "VRN"
    if not shared.is_dir():
        return []
    return sorted(shared.glob("VRN2_MarketFetch_v[0-9][0-9][0-9][0-9].py"), key=lambda p: int(re.search(r"_v(\d{4})", p.name).group(1)))


def _via_root() -> Path:
    p = HERE
    while p.parent != p:
        if (p / "functional modules").is_dir() and (p / "supportive modules").is_dir():
            return p
        p = p.parent
    return HERE


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("[%s] %s%s" % ("PASS" if cond else "FAIL", name, (" · " + str(note)) if note and not cond else ""), flush=True)

    print("=== %s %s 薄尾自測(前版 v0137 子行程 · 暫存夾)===" % (NAME, VERSION), flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋執行時載到 · 第 3 行標記 · 不碰 TA-Lib", VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M))
    chk("② 前版鏈 v0137 → v0136 載入 · 套件 / 發行夾沿用 v0137(v0179 · v0181)",
        P137.VERSION == "v0137" and PRIOR.VERSION == VERSION and PRIOR.PACKAGE == "VRN2_Closeout_v0179" and PRIOR.RELEASE_REL.endswith("vrn2_release_v0181")
        and PRIOR.plan_fixes is P137.plan_fixes)
    chk("③ KPI_GOOD = 前版 + NILVAL · VM_GOOD 同一套 · 待人工不變",
        PRIOR.KPI_GOOD == set(_PRIOR_GOOD) | {"NILVAL"} and PRIOR.VM_GOOD is PRIOR.KPI_GOOD and PRIOR.KPI_REVIEW == {"OCR", "EST", "OCR_PENDING"})
    with tempfile.TemporaryDirectory(prefix="vrn2_ra138_") as td:
        v2 = Path(td) / "vrn2"
        (v2 / "verify_independent").mkdir(parents=True)
        dg = v2 / "verify_independent" / "VRN2_IndependentVerify_20990101_000000.json.digest.txt"
        dg.write_text("[驗證摘要] VRN2_IndependentVerifier_v0114 · 平行 6 路\n基本資料 2 份 {'PASS': 9, 'OCR': 1}\n"
                      "一標題四重點 2 份 {'PASS': 8}\n年度數據 6 筆 {'ALIGNED': 3, 'PRESENT': 1, 'SUBALIGNED': 1, 'NILVAL': 1}\n", encoding="utf-8")
        (v2 / "VRN2_VerbatimVerify_latest.json").write_text(json.dumps({"counts": {"PASS": 7, "OCR_PENDING": 1}}), encoding="utf-8")
        k = PRIOR.closeout_kpi(v2, receipt={})
        fin = k["correct"].get("年度數據", {})
        chk("④ 年度數據 NILVAL 1 → 對上 · 不符 0 · 待人工照列(OCR 1 · OCR_PENDING 1)",
            fin.get("ok") == 6 and fin.get("bad") == 0 and k.get("bad") == 0 and k.get("review") == 2 and str(k.get("correct_verdict", "")).startswith("達標"), k.get("correct_verdict"))
        dg.write_text("年度數據 3 筆 {'ALIGNED': 1, 'NILVAL': 1, 'FAIL': 1}\n", encoding="utf-8")
        k2 = PRIOR.closeout_kpi(v2, receipt={})
        chk("⑤ FAIL 照樣不符(只放寬 NILVAL)", k2["correct"]["年度數據"]["bad"] == 1 and k2["correct"]["年度數據"]["ok"] == 2 and "未達標" in str(k2.get("correct_verdict")))
        dg.write_text("年度數據 2 筆 {'ALIGNED': 1, 'DUPKEY': 1}\n", encoding="utf-8")
        chk("⑥ 沒列的類別(DUPKEY)照樣不符", PRIOR.closeout_kpi(v2, receipt={})["correct"]["年度數據"]["bad"] == 1)
        shared = Path(td) / "via" / "functional modules" / "VRN"
        shared.mkdir(parents=True)
        for n in ("VRN2_MarketFetch_v0113.py", "VRN2_MarketFetch_v0114.py", "VRN2_MarketFetch_v0099.py"):
            (shared / n).write_text("# x\n", encoding="utf-8")
        chk("⑦ 共用夾取最高版號(同 v0136 取法)→ v0114", [p.name for p in market_tools(Path(td) / "via")][-1] == "VRN2_MarketFetch_v0114.py")
    root = _via_root()
    tools = market_tools(root)
    hi = int(re.search(r"_v(\d{4})", tools[-1].name).group(1)) if tools else 0
    chk("⑧ 本倉共用夾的 MarketFetch 最高版號 ≥ v0114(%s)" % (tools[-1].name if tools else "沒有"), hi >= MARKET_TOOL_MIN)
    import ast
    try:
        ast.parse(src)
        compile(src, str(Path(__file__)), "exec")
        chk("⑨ 本檔 ast + compile 過", True)
    except SyntaxError as error:
        chk("⑨ 本檔 ast + compile 過", False, error)
    r = subprocess.run([sys.executable, "-X", "utf8", str(Path(P137.__file__)), "--selftest"], capture_output=True, text=True, timeout=3600,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    tail = lines[-1] if lines else (r.stderr.strip().splitlines() or [""])[-1]
    chk("⑩ 前版 v0137 自測照過(子行程 · 常數未換)· %s" % tail[:80], r.returncode == 0, tail)
    n = sum(ok)
    print("[%s] %s %s --selftest · %d 項 · 不過 %d" % ("PASS" if n == len(ok) else "FAIL", NAME, VERSION, len(ok), len(ok) - n), flush=True)
    return 0 if n == len(ok) else 1


def __getattr__(name: str):
    """PEP 562:本檔沒定義的公開名稱一律轉給前版(v0137 → v0136)。"""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(P137, name)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        return selftest()
    PRIOR.__file__ = str(Path(__file__).resolve())                          # 重跑提示 / --confirm 指令指向本檔(v0138)
    return PRIOR.main(argv)


if __name__ == "__main__":
    sys.exit(main())
