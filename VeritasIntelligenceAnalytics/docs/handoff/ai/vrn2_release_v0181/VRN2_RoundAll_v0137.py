#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN2_RoundAll v0137 — v0136 薄尾(v0136 一字不改):換套件 VRN2_Closeout_v0179 · Combined 報告對照四欄的自動修。

操作員 2026-12-03「頁面上的對照價格應該用報告前一個交易日的 close(not adj close)來計算 upside% · 但更新顯現的資料要用 adj
(包含目標價都要調整)· 並備註有效無效」· 補充「整個報告兩個月外無效 · 過了財報公佈日無效」· 頁 = VRN-2 合併表 / 工作台:
  · 套件 v0179(啟動器 v0179 · runtime v0168 = v0167 的 214 個成員一字不改 + VRN2_ConsensusJoin_v0108 + VRN2_Workbench_v0112)。
  · ConsensusJoin v0108 在 Combined 的 ADJ_CLOSE_BEFORE_REPORT 之後加四欄:
      CLOSE_BEFORE_REPORT(報告日前一個交易日的收盤 · 未還原)· UPSIDE_REPORT(TARGET_PRICE ÷ CLOSE_BEFORE_REPORT − 1 · 文件對照)·
      REPORT_VALID_UNTIL(報告日 + 2 個月 與 下一個台股財報法定期限 3/31 · 5/15 · 8/14 · 11/14 取早 · 非台股只看 2 個月)·
      REPORT_VALIDITY(有效 / 無效 / 未知 · 每輪重判 · 原因寫進 STATUS)。
    TARGET_PRICE(ADJ) · ADJ_CLOSE · UPSIDE_ADJ · UPSIDE_PCT(ADJ) 照舊(還原 · 每輪更新)。財報公佈日用法定期限推定(VDF 沒有實際公告日)。
  · Workbench v0112:四欄的雙語表頭(不加 CSS · 不改顏色)。
本檔改的只有 v0136 的模組常數(套件 · 發行夾 · 分支 · 啟動器 · runtime · 收據 · 自測清單 · Workbench 鏈 · Combined 欄序 · 貼回包檔名)
和修正計畫的一段:Combined 第一列沒有 REPORT_VALIDITY,或標「有效」的列已過 REPORT_VALID_UNTIL → 排「combined」(ConsensusJoin v0108 重組)·
同輪接著 ⑬a / ⑬ 增量庫 / Workbench 重渲染。其餘流程、收尾頁、驗算矩陣都是 v0136 原樣。
前版位置:本檔旁 → ../vrn2_release_v0180/ → 本機 git 已抓下的 origin/<分支>、origin/main(git show · 只讀 · 不連外)。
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

import datetime as _dt
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0137"
NAME = "VRN2_RoundAll"
PRIOR_NAME = "VRN2_RoundAll_v0136.py"
PRIOR_REL = "VeritasIntelligenceAnalytics/docs/handoff/ai/vrn2_release_v0180/" + PRIOR_NAME
HERE = Path(__file__).resolve().parent

PACKAGE = "VRN2_Closeout_v0179"
PACKAGE_SHA256 = "83ef4fa3e78b6366024f06dba86a3fb3954d1a36d1557258a29bd6600575469f"   # 建置時填入 VRN2_Closeout_v0179.zip 的 SHA-256
RELEASE_REL = "VeritasIntelligenceAnalytics/docs/handoff/ai/vrn2_release_v0181"
RELEASE_JSON = "VRN2_Release_v0181.json"
BRANCH = "claude/sweet-hamilton-gei01h"
LAUNCHER = "ActivateVRN-2_v0179.py"
RUNTIME_ZIP = "VRN2_Runtime_v0168.zip"
RUNTIME_MANIFEST = "VRN2_Runtime_v0168.json"
RECEIPT = "VRN2_Closeout_v0179.json"
REPORT_COLS = ["CLOSE_BEFORE_REPORT", "UPSIDE_REPORT", "REPORT_VALID_UNTIL", "REPORT_VALIDITY"]   # ConsensusJoin v0108 NEW_COLS(同序)
ANCHOR = "ADJ_CLOSE_BEFORE_REPORT"
SWAP_SELFTESTS = {"VRN2_ConsensusJoin_v0107.py": ("VRN2_ConsensusJoin_v0108.py", 1200), "VRN2_Workbench_v0111.py": ("VRN2_Workbench_v0112.py", 900)}
AFTER_COMBINED = ("source", "store", "integrate", "lock", "workbench")       # v0136 計畫裡排在 combined 之後的步驟


def _git_show(rel: str):
    """本機 git 已抓下的 origin/<分支> → origin/main 的 rel(只讀 · 不 fetch)。回 (bytes, 出處) 或 (None, 原因)。"""
    for cwd in (Path.cwd(), HERE):
        try:
            top = subprocess.run(["git", "-C", str(cwd), "rev-parse", "--show-toplevel"], capture_output=True, text=True, timeout=60).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            continue
        if not top:
            continue
        for ref in ("origin/" + BRANCH, "origin/main"):
            r = subprocess.run(["git", "-C", top, "show", "%s:%s" % (ref, rel)], capture_output=True, timeout=120)
            if r.returncode == 0 and r.stdout:
                return r.stdout, "git %s" % ref
    return None, "本機 git 沒有 origin/%s 或 origin/main 的 %s" % (BRANCH, rel)


def _prior_path() -> Path:
    for cand in (HERE / PRIOR_NAME, HERE.parent / "vrn2_release_v0180" / PRIOR_NAME):
        if cand.is_file():
            return cand
    data, why = _git_show(PRIOR_REL)
    if data is None:
        raise FileNotFoundError("前版 %s 不在本檔旁 / ../vrn2_release_v0180,%s" % (PRIOR_NAME, why))
    out = Path(tempfile.gettempdir()) / ("vrn2_roundall_prior_%s" % VERSION) / PRIOR_NAME
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    return out


def _load_prior():
    path = _prior_path()
    spec = importlib.util.spec_from_file_location("vrn2_roundall_prior_v0136", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


PRIOR = _load_prior()
_prior_plan_fixes = PRIOR.plan_fixes


def _tail(prior_tail: list) -> list:
    t = [c for c in prior_tail if c not in REPORT_COLS]
    i = t.index(ANCHOR) + 1 if ANCHOR in t else len(t)
    return t[:i] + REPORT_COLS + t[i:]


def _paste(prior_files: tuple) -> tuple:
    names = [re.sub(r"VRN2_Closeout_v0178", "VRN2_Closeout_v0179", n) for n in prior_files]
    if "output/VRN2_Combined_columns_latest.json" not in names:
        names.append("output/VRN2_Combined_columns_latest.json")
    return tuple(names)


def _selftests(prior: tuple) -> tuple:
    return tuple(SWAP_SELFTESTS.get(n, (n, s)) for n, s in prior)


def report_columns_due(v2, today=None) -> str:
    """Combined 要不要用 ConsensusJoin v0108 重組:第一列沒有報告對照四欄 → 原因;標「有效」的列已過期限 → 原因;不用 → ""。"""
    comb = PRIOR.jread(Path(v2) / "output" / "VRN2_Combined_latest.json", None)
    if not (isinstance(comb, list) and comb and isinstance(comb[0], dict)):
        return ""
    missing = [c for c in REPORT_COLS if c not in comb[0]]
    if missing:
        return "Combined 還沒有報告對照欄(%s)" % "、".join(missing)
    day = (today or _dt.date.today()).isoformat()
    stale = sum(1 for r in comb if isinstance(r, dict) and str(r.get("REPORT_VALIDITY", "")) == "有效"
                and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(r.get("REPORT_VALID_UNTIL", "")).strip()[:10] or "-")
                and str(r.get("REPORT_VALID_UNTIL"))[:10] < day)
    return ("%d 份報告標「有效」但已過 REPORT_VALID_UNTIL(今天 %s)" % (stale, day)) if stale else ""


def plan_fixes(root, receipt, fetch_py, args, market_tool: str = "") -> list:
    """v0136 的計畫 + 報告對照四欄:要重組就把 combined 排在 source / store / workbench 之前,並補上 ⑬a / ⑬ / Workbench。"""
    plan = list(_prior_plan_fixes(root, receipt, fetch_py, args, market_tool))
    v2 = Path(root) / "VIA_Reports" / "vrn2"
    why = report_columns_due(v2)
    keys = [k for k, _ in plan]
    if not why or "combined" in keys or not (v2 / "output" / "VRN2_BasicInfo_latest.json").is_file():
        return plan
    at = next((i for i, k in enumerate(keys) if k in AFTER_COMBINED), len(plan))
    plan.insert(at, ("combined", "%s → ConsensusJoin v0108 重組(報告日前一交易日收盤 · 文件對照上漲空間 · 有效期限 · 有效 / 無效)" % why))
    keys = [k for k, _ in plan]
    s_why = PRIOR.source_due(v2, set(keys))
    if s_why and "source" not in keys:
        plan.insert(keys.index("combined") + 1, ("source", "⑬a 輸出冊 SOURCE / BROKER_EN 欄 · 四點 / 主題與摘要:%s" % s_why))
        keys = [k for k, _ in plan]
    cfg = PRIOR.jread(v2 / "VRN2_Output_Config.json", {}) or {}
    if cfg.get("output_dir") and "store" not in keys:
        at = next((i for i, k in enumerate(keys) if k in ("integrate", "lock", "workbench")), len(plan))
        plan.insert(at, ("store", "⑬ 增量庫補寫(本輪有修正 · Combined 報告對照四欄)"))
        keys = [k for k, _ in plan]
    if "workbench" not in keys:
        plan.append(("workbench", "Workbench 重渲染(最新收據 · Combined 報告對照四欄 · Workbench v0112 雙語表頭)"))
    return plan


def _apply() -> None:
    """把 v0136 的模組常數換成 v0137 的(只在本行程 · v0136 檔不動)。"""
    PRIOR.VERSION = VERSION
    for k in ("PACKAGE", "PACKAGE_SHA256", "RELEASE_REL", "RELEASE_JSON", "BRANCH", "LAUNCHER", "RUNTIME_ZIP", "RUNTIME_MANIFEST", "RECEIPT"):
        setattr(PRIOR, k, globals()[k])
    PRIOR.SELFTESTS = _selftests(PRIOR.SELFTESTS)
    PRIOR.WORKBENCH_CHAIN = ("VRN2_Workbench_v0112.py",) + tuple(n for n in PRIOR.WORKBENCH_CHAIN if n != "VRN2_Workbench_v0112.py")
    PRIOR.COMBINED_TAIL = _tail(list(PRIOR.COMBINED_TAIL))
    PRIOR.PASTE_FILES = _paste(tuple(PRIOR.PASTE_FILES))
    PRIOR.plan_fixes = plan_fixes


_PRIOR_CONST = {k: getattr(PRIOR, k) for k in ("SELFTESTS", "WORKBENCH_CHAIN", "COMBINED_TAIL", "PASTE_FILES")}
_apply()


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("[%s] %s%s" % ("PASS" if cond else "FAIL", name, (" · " + str(note)) if note and not cond else ""), flush=True)

    print("=== %s %s 薄尾自測(前版 v0136 子行程 · 暫存夾)===" % (NAME, VERSION), flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋執行時載到 · 第 3 行標記 · 不碰 TA-Lib", VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M))
    chk("② 前版 v0136 載入 · 模組常數換成 v0137(套件 v0179 · 發行夾 v0181 · 分支 · 啟動器 v0179 · runtime v0168 · 收據 v0179)",
        PRIOR.VERSION == VERSION and PRIOR.PACKAGE == "VRN2_Closeout_v0179" and PRIOR.RELEASE_REL.endswith("vrn2_release_v0181")
        and PRIOR.RELEASE_JSON == "VRN2_Release_v0181.json" and PRIOR.BRANCH == BRANCH and PRIOR.LAUNCHER == "ActivateVRN-2_v0179.py"
        and PRIOR.RUNTIME_ZIP == "VRN2_Runtime_v0168.zip" and PRIOR.RECEIPT == "VRN2_Closeout_v0179.json" and len(PRIOR.PACKAGE_SHA256) == 64)
    names = [n for n, _ in PRIOR.SELFTESTS]
    chk("③ 自測清單:ConsensusJoin v0108 · Workbench v0112 取代 v0107 · v0111(其餘照舊 · 數量不變)",
        "VRN2_ConsensusJoin_v0108.py" in names and "VRN2_Workbench_v0112.py" in names and "VRN2_ConsensusJoin_v0107.py" not in names
        and "VRN2_Workbench_v0111.py" not in names and len(PRIOR.SELFTESTS) == len(_PRIOR_CONST["SELFTESTS"]))
    chk("④ Workbench 鏈 v0112 在最前 · 前版鏈原樣接在後面", PRIOR.WORKBENCH_CHAIN[0] == "VRN2_Workbench_v0112.py"
        and PRIOR.WORKBENCH_CHAIN[1:] == tuple(_PRIOR_CONST["WORKBENCH_CHAIN"]))
    t = PRIOR.COMBINED_TAIL
    i = t.index(ANCHOR)
    chk("⑤ Combined 欄序:四欄緊接 ADJ_CLOSE_BEFORE_REPORT · 其餘欄不動", t[i + 1:i + 5] == REPORT_COLS and [c for c in t if c not in REPORT_COLS] == list(_PRIOR_CONST["COMBINED_TAIL"]), t)
    chk("⑥ 貼回包:收據檔名換 v0179 · 加欄位標註檔", "VRN2_Closeout_v0179.json" in PRIOR.PASTE_FILES and "VRN2_Closeout_v0179.before_roundall.json" in PRIOR.PASTE_FILES
        and not any("v0178" in n for n in PRIOR.PASTE_FILES) and "output/VRN2_Combined_columns_latest.json" in PRIOR.PASTE_FILES)
    rel_zip = HERE / (PACKAGE + ".zip")
    if rel_zip.is_file():
        import hashlib
        chk("⑦ 發行夾的套件 zip SHA-256 = 釘住的值", hashlib.sha256(rel_zip.read_bytes()).hexdigest() == PACKAGE_SHA256)
    else:
        chk("⑦ 套件 zip 不在本檔旁(只取出本檔)→ 不驗雜湊(照實)", True)

    class A:
        integrate = "no"
    saved = os.environ.get("VIA_VRN2_NO_BOOKSOURCE")
    os.environ["VIA_VRN2_NO_BOOKSOURCE"] = "1"
    try:
        with tempfile.TemporaryDirectory(prefix="vrn2-roundall137-") as td:
            root = Path(td) / "VeritasIntelligenceAnalytics"
            v2 = root / "VIA_Reports" / "vrn2"
            (v2 / "output").mkdir(parents=True)
            (v2 / "output" / "VRN2_BasicInfo_latest.json").write_text("[]", encoding="utf-8")
            (v2 / "VRN2_Workbench_latest.html").write_text("<html>" + PRIOR.WB_MARK + "</html>", encoding="utf-8")
            comb = v2 / "output" / "VRN2_Combined_latest.json"
            base = {"REPORT_DATE": "2026-11-20", "TICKER": "2330", "UPSIDE_ADJ": 0.1}
            comb.write_text(json.dumps([base], ensure_ascii=False), encoding="utf-8")
            for p in (v2 / "market", v2 / "consensus"):
                p.mkdir(parents=True, exist_ok=True)
            (v2 / "market" / "VRN2_Market_latest.json").write_text("{}", encoding="utf-8")
            os.utime(v2 / "market" / "VRN2_Market_latest.json", (1, 1))
            p1 = [k for k, _ in plan_fixes(root, {}, None, A(), "")]
            d1 = report_columns_due(v2)
            ok1 = "combined" in p1 and "workbench" in p1 and p1.index("combined") < p1.index("workbench") and "REPORT_VALIDITY" in d1
            full = dict(base, CLOSE_BEFORE_REPORT=100.0, UPSIDE_REPORT=0.2, REPORT_VALID_UNTIL="2027-01-20", REPORT_VALIDITY="有效")
            comb.write_text(json.dumps([full], ensure_ascii=False), encoding="utf-8")
            d2 = report_columns_due(v2, _dt.date(2026, 12, 3))
            d3 = report_columns_due(v2, _dt.date(2027, 1, 21))
            gone = dict(full, REPORT_VALIDITY="無效")
            comb.write_text(json.dumps([gone], ensure_ascii=False), encoding="utf-8")
            d4 = report_columns_due(v2, _dt.date(2027, 1, 21))
            (v2 / "VRN2_Output_Config.json").write_text(json.dumps({"output_dir": str(Path(td) / "store")}), encoding="utf-8")
            comb.write_text(json.dumps([base], ensure_ascii=False), encoding="utf-8")
            p5 = [k for k, _ in plan_fixes(root, {}, None, A(), "")]
            ok5 = "store" in p5 and p5.index("combined") < p5.index("store") < p5.index("workbench")
            chk("⑧ 修正計畫:缺四欄 → combined 排在 workbench 前(原因點名缺哪欄)", ok1, (p1, d1))
            chk("⑨ 期限判斷:期限內不重組 · 標「有效」已過期 → 重組 · 已標「無效」不重組", d2 == "" and "已過" in d3 and d4 == "", (d2, d3, d4))
            chk("⑩ 有增量庫設定 → combined 之後補 ⑬ store(在 workbench 前)", ok5, p5)
    finally:
        if saved is None:
            os.environ.pop("VIA_VRN2_NO_BOOKSOURCE", None)
        else:
            os.environ["VIA_VRN2_NO_BOOKSOURCE"] = saved
    try:
        compile(src, str(Path(__file__)), "exec")
        chk("⑪ 本檔 ast + compile 過", True)
    except SyntaxError as error:
        chk("⑪ 本檔 ast + compile 過", False, error)
    r = subprocess.run([sys.executable, "-X", "utf8", str(Path(PRIOR.__file__)), "--selftest"], capture_output=True, text=True, timeout=3600,
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    tail = lines[-1] if lines else (r.stderr.strip().splitlines() or [""])[-1]
    chk("⑫ 前版 v0136 自測照過(子行程 · 常數未換)· %s" % tail[:80], r.returncode == 0, tail)
    n = sum(ok)
    print("[%s] %s %s --selftest · %d 項 · 不過 %d" % ("PASS" if n == len(ok) else "FAIL", NAME, VERSION, len(ok), len(ok) - n), flush=True)
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        return selftest()
    PRIOR.__file__ = str(Path(__file__).resolve())                          # 重跑提示 / --confirm 指令指向本檔(v0137)
    return PRIOR.main(argv)


if __name__ == "__main__":
    sys.exit(main())
