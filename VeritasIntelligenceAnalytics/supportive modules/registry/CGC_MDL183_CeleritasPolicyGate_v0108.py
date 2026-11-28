#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL183_CeleritasPolicyGate v0108 — 薄尾:既有債帳的新增鍵(files_added · history_py);檢數照帳,不寫死

實錄(2026-11-28,交接閘 VCGC 紅列 · C-celeritas-gate-v0107):
  ① PS 基線外新缺 14 —— #777 三支 Invoke-VDF-HostRun-v0100/v0101/v0102.ps1、#782 凍結 v0300 工具包十一支
     VIA_PanoramaFusion_Start_v0300 … v0310.ps1。都是 main 上已有、別人寫的 .ps1,照裁定甲列既有債(L70 不改既有 .ps1)。
  ② PY 缺 1 —— 凍結工具包的 test_v0300_workflow.py:版號夾在名字中間,v0106 的 _vNNNN 版史規則認不到;下一版
     test_v0301_workflow.py 帶橋。
  ③ v0107 自測 ㉚ / ㉟ 把帳的列數寫死成 18 / 2,帳一加列它就紅。
做法:帳 VIA_CeleritasPolicy_AckDebt_v0101.json 只增新鍵,v0100 的 files / prior_chain_py 一字不動(v0107 讀到的不變);
  本版讀新鍵:files_added 上的 PS 新缺 → ps.ack_added;history_py 上的 PY 缺、而且帳上寫的下一版真的帶橋章(看文字,不執行)
  → py.ack_history;帳外照紅(棘輪不鬆)。本版的檢數一律對帳上的列數,不寫死。其餘全照 v0107。只收 VCGC 呼叫。零網路。只讀。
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

import json
import importlib.util
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL183_CeleritasPolicyGate"
PRIOR_PATH = [p for p in sorted(HERE.glob(STEM + "_v*.py")) if p.name < Path(__file__).name][-1]
_spec = importlib.util.spec_from_file_location("cgc_mdl183_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V0101 = PRIOR.V0101
VERSION = "v" + Path(__file__).stem.rsplit("_v", 1)[-1]
PY_MARK = PRIOR.PY_MARK
_SCAN_V0107 = PRIOR.scan
ack_path = PRIOR.ack_path
ack_book = PRIOR.ack_book
_norm = PRIOR._norm


def __getattr__(name):
    return getattr(PRIOR, name)


def _entry_file(e) -> str:
    return _norm(e.get("file", "") if isinstance(e, dict) else e)


def tail_bridged(tail: Path) -> bool:
    """帳上寫的下一版帶橋章(看文字,不執行);讀不到 / 沒章 = False。"""
    try:
        return PY_MARK in tail.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return False


def scan(root: Path | None = None) -> dict:
    """同 v0107;帳 files_added 上的 PS 新缺 → ps.ack_added;history_py 上的 PY 缺(下一版帶橋)→ py.ack_history;其餘照紅。"""
    s = _SCAN_V0107(root)
    base = Path(root) if root else V0101.VIA
    book = ack_book(ack_path(base / "supportive modules" / "registry"))
    add_ps = {_entry_file(e) for e in book.get("files_added") or []}
    hist = {_entry_file(e): _norm(e.get("tail", "")) for e in book.get("history_py") or [] if isinstance(e, dict)}
    ps, py = s.get("ps"), s.get("py")
    if isinstance(ps, dict):
        keep, acked = [], []
        for rp in ps.get("new_missing") or []:
            (acked if _norm(rp) in add_ps else keep).append(rp)
        ps["new_missing"], ps["ack_added"] = keep, acked
        ps["state"] = "GREEN" if not keep else "RED"
    if isinstance(py, dict):
        keep, acked = [], []
        for rp in py.get("missing") or []:
            f = _norm(rp)
            ok = f in hist and hist[f] and tail_bridged(base / hist[f])
            (acked if ok else keep).append({"file": rp, "tail": hist[f]} if ok else rp)
        py["missing"], py["ack_history"] = keep, acked
        py["state"] = "GREEN" if not keep else "RED"
    s["state"] = "GREEN" if (py or {}).get("state") == "GREEN" and (ps or {}).get("state") == "GREEN" else "RED"
    return s


def _layers() -> list:
    out, m = [], PRIOR
    while m is not None and m not in out:
        out.append(m)
        m = getattr(m, "PRIOR", None) if hasattr(m, "scan") else None
    if V0101 not in out:
        out.append(V0101)
    return out


def _install_v0108() -> None:
    for m in _layers():                    # v0107 … v0101:report / 各檢讀模組層 scan
        m.scan = scan


_install_v0108()


def report() -> int:
    rc = PRIOR.report()
    s = scan()
    for f in (s.get("ps") or {}).get("ack_added") or []:
        print(f"   · 既有債(裁定甲 · 帳 files_added){f}")
    for a in (s.get("py") or {}).get("ack_history") or []:
        print(f"   · 凍結前版(帳 history_py){a['file']} → 下一版 {a['tail']} 帶橋")
    return rc


def selftest() -> int:
    rc = PRIOR.selftest()            # v0107 自測照跑(它的 ㉚ / ㉟ 讀 v0100 原有兩鍵,帳只增新鍵所以照過)
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' (' + note + ')') if note else ''}")

    print(f"=== {STEM} {VERSION} 薄尾加檢(帳新增鍵 · 檢數照帳)===")
    ap = ack_path()
    book = ack_book(ap)
    pp = ap.parent / str(book.get("prior", "")) if ap and book.get("prior") else None
    prior_book = ack_book(pp) if pp and pp.is_file() else {}
    chk("㊲ 帳只增:前版帳的 files / prior_chain_py 原樣在尾版帳裡",
        not prior_book or (book.get("files") == prior_book.get("files")
                           and book.get("prior_chain_py") == prior_book.get("prior_chain_py")),
        f"{ap.name if ap else '-'} ← {pp.name if pp else '(無前版帳)'}")
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        reg = root / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        (root / "W_v0301.py").write_text("# " + PY_MARK + "\n", encoding="utf-8")
        (root / "N_v0301.py").write_text("print(1)\n", encoding="utf-8")
        (reg / "VIA_CeleritasPolicy_AckDebt_v0101.json").write_text(json.dumps({
            "baseline_edited": False, "files_added": [{"file": "a/Old.ps1"}],
            "history_py": [{"file": "W_v0300.py", "tail": "W_v0301.py"}, {"file": "N_v0300.py", "tail": "N_v0301.py"}]}),
            encoding="utf-8")
        fake = {"state": "RED",
                "ps": {"n": 3, "debt": 0, "new_missing": ["a/Old.ps1", "b/New.ps1"], "ack_debt": ["c/Acked.ps1"], "state": "RED"},
                "py": {"missing": ["W_v0300.py", "N_v0300.py", "Free_v0100.py"], "ack_prior": [], "state": "RED"}}
        global _SCAN_V0107
        keep_scan, _SCAN_V0107 = _SCAN_V0107, (lambda r=None: json.loads(json.dumps(fake)))
        try:
            s = scan(root)
            (reg / "VIA_CeleritasPolicy_AckDebt_v0101.json").write_text(json.dumps({
                "baseline_edited": True, "files_added": ["a/Old.ps1"],
                "history_py": [{"file": "W_v0300.py", "tail": "W_v0301.py"}]}), encoding="utf-8")
            s2 = scan(root)
        finally:
            _SCAN_V0107 = keep_scan
        ps, py = s["ps"], s["py"]
        chk("㊳ 帳 files_added 上的 PS → ack_added · 帳外照紅 · v0107 的 ack_debt 不動",
            ps["ack_added"] == ["a/Old.ps1"] and ps["new_missing"] == ["b/New.ps1"] and ps["state"] == "RED"
            and ps["ack_debt"] == ["c/Acked.ps1"])
        chk("㊴ history_py 下一版帶橋 → ack_history;下一版沒橋 / 帳外 → 照紅",
            [a["file"] for a in py["ack_history"]] == ["W_v0300.py"] and py["missing"] == ["N_v0300.py", "Free_v0100.py"]
            and s["state"] == "RED", f"{py}")
        chk("㊵ 帳寫 baseline_edited≠false → 不認新鍵,全部照紅(負控)",
            not s2["ps"]["ack_added"] and len(s2["ps"]["new_missing"]) == 2 and not s2["py"]["ack_history"]
            and len(s2["py"]["missing"]) == 3)
    real = scan()
    rps, rpy = real.get("ps") or {}, real.get("py") or {}
    n_add, n_hist = len(book.get("files_added") or []), len(book.get("history_py") or [])
    n_files, n_chain = len(book.get("files") or []), len(book.get("prior_chain_py") or [])
    chk("㊶ 實樹:PS 新缺 0 · PY 缺 0 · 帳上每一列都照列不消失(數目對帳,不寫死)",
        real.get("state") == "GREEN" and len(rps.get("ack_debt") or []) == n_files and len(rps.get("ack_added") or []) == n_add
        and len(rpy.get("ack_prior") or []) == n_chain and len(rpy.get("ack_history") or []) == n_hist,
        f"PS 新缺 {rps.get('new_missing')} · 帳 {len(rps.get('ack_debt') or [])}/{n_files} + {len(rps.get('ack_added') or [])}/{n_add}"
        f" · PY 缺 {rpy.get('missing')} · 前版鏈 {len(rpy.get('ack_prior') or [])}/{n_chain} · 凍結前版 {len(rpy.get('ack_history') or [])}/{n_hist}")
    chk("㊷ 各層 scan 同一把尺(v0101 … v0107 都讀本版)", all(m.scan is scan for m in _layers()) and len(_layers()) >= 7,
        f"{len(_layers())} 層")
    chk("㊸ 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ok = rc == 0 and all(results)
    print(f"  [計] {STEM} {VERSION} 本版 {sum(results)}/{len(results)} · 前版 {'PASS' if rc == 0 else 'FAIL'} · 合計 {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    print(f"=== Celeritas 產出契約閘 {VERSION}(薄尾 · 帳新增鍵 · 執法 L102)===")
    return report()


if __name__ == "__main__":
    raise SystemExit(main())
