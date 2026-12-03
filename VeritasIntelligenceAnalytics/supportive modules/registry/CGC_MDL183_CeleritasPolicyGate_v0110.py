#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL183_CeleritasPolicyGate v0110 — 薄尾:債帳 history_py 的列已被名冊豁免時照列不消失(對帳不再少一列)

實錄(2026-12-03 handoff check):交接案 C-celeritas-gate-v0109 EVIDENCE_INVALID(test did not prove target success)。
自測整條鏈只有 v0108 的 ㊶ 紅:「凍結前版 0/1」。根因:債帳 VIA_CeleritasPolicy_AckDebt 尾版的 history_py 有一列
  supportive modules/VCGC_TokenSavingToolkit/v0300/test_v0300_workflow.py(下一版 test_v0301_workflow.py 帶橋),
之後 VCGC-REQ298 又把同一支列進 Celeritas 名冊豁免(發布包一檔一 SHA 釘住)。名冊豁免先把它拿出 missing,
v0108 的 history_py 對帳就看不到它 → ack_history 0 列,帳上 1 列 → ㊶ 紅。兩邊都在、沒有東西丟,只是兩把尺對不上。
本版只補這一件:history_py 的列若已在 roster_exempt、而且帳上寫的下一版真的帶橋章(看文字,不執行),
就照列進 ack_history,並標 also = "roster_exempt"(看得出是兩邊都蓋到)。下一版沒橋 / 不在名冊 → 不補,照舊。
債帳一列不刪、名冊不動、判法其餘全照 v0109(實樹行程內記憶照用)。只收 VCGC 呼叫。零網路。只讀。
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
_SCAN_V0109 = PRIOR.scan  # 前版記憶版(內層仍是 v0108 判法)


def __getattr__(name):
    return getattr(PRIOR, name)


def reconcile(s: dict, base: Path, book: dict) -> dict:
    """history_py 的列已在 roster_exempt 且下一版帶橋 → 補進 ack_history(also = roster_exempt)。原地改並回傳 s。"""
    py = s.get("py") if isinstance(s, dict) else None
    if not isinstance(py, dict):
        return s
    have = {PRIOR._norm(a.get("file", "")) for a in py.get("ack_history") or [] if isinstance(a, dict)}
    roster = {PRIOR._norm(e.get("file", "") if isinstance(e, dict) else e) for e in py.get("roster_exempt") or []}
    for e in book.get("history_py") or []:
        if not isinstance(e, dict):
            continue
        f, tail = PRIOR._norm(PRIOR._entry_file(e)), PRIOR._norm(e.get("tail", ""))
        if f in have or f not in roster or not tail or not PRIOR.tail_bridged(base / tail):
            continue
        py.setdefault("ack_history", []).append({"file": f, "tail": tail, "also": "roster_exempt"})
        have.add(f)
    return s


def scan(root: Path | None = None) -> dict:
    """同 v0109(實樹記憶 · v0108 判法);再對帳 history_py × 名冊豁免。"""
    s = _SCAN_V0109(root)
    base = Path(root) if root else V0101.VIA
    book = PRIOR.ack_book(PRIOR.ack_path(base / "supportive modules" / "registry"))
    return reconcile(s, base, book)


def _layers() -> list:
    out = [PRIOR] + [m for m in PRIOR._layers() if m is not PRIOR]
    return out


def _install_v0110() -> None:
    for m in _layers():                    # v0109 … v0101:各層模組層 scan 都換成本版(v0109 記憶照用)
        m.scan = scan


_install_v0110()


def report() -> int:
    return PRIOR.report()


def selftest() -> int:
    rc = PRIOR.selftest()                  # v0109 自測(再照整條前版鏈)· v0108 ㊶ 這次讀本版對帳
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' (' + note + ')') if note else ''}")

    print(f"=== {STEM} {VERSION} 薄尾加檢(債帳 history_py × 名冊豁免對帳)===")
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        (base / "T_v0301.py").write_text("x = 1\n# " + PRIOR.PY_MARK + "\n", encoding="utf-8")
        (base / "U_v0301.py").write_text("x = 1\n", encoding="utf-8")
        book = {"history_py": [{"file": "T_v0300.py", "tail": "T_v0301.py"}, {"file": "U_v0300.py", "tail": "U_v0301.py"},
                               {"file": "V_v0300.py", "tail": "T_v0301.py"}]}
        s = {"py": {"missing": [], "ack_history": [], "roster_exempt": [{"file": "T_v0300.py"}, {"file": "U_v0300.py"}]}}
        reconcile(s, base, book)
        got = s["py"]["ack_history"]
        chk("㊿ 名冊豁免 + 下一版帶橋 → 照列進 ack_history(標 also)", got == [{"file": "T_v0300.py", "tail": "T_v0301.py", "also": "roster_exempt"}], f"{got}")
        chk("51 下一版沒橋 / 不在名冊 → 不補(照舊)", all(a["file"] not in ("U_v0300.py", "V_v0300.py") for a in got))
        reconcile(s, base, book)
        chk("52 重跑不重複補", len(s["py"]["ack_history"]) == 1)
        chk("53 掃描結果沒有 py(夾具 / 例外)不丟例外", reconcile({"state": "GREEN"}, base, book) == {"state": "GREEN"})
    real = scan()
    rpy = real.get("py") or {}
    book = PRIOR.ack_book(PRIOR.ack_path(V0101.VIA / "supportive modules" / "registry"))
    n_hist = len(book.get("history_py") or [])
    chk("54 實樹:帳上 history_py 每一列都照列(含名冊豁免那幾列)· PY 缺 0",
        real.get("state") == "GREEN" and len(rpy.get("ack_history") or []) == n_hist and not rpy.get("missing"),
        f"history {len(rpy.get('ack_history') or [])}/{n_hist} · 其中名冊豁免 {sum(1 for a in rpy.get('ack_history') or [] if a.get('also'))} · 缺 {rpy.get('missing')}")
    chk("55 各層 scan 同一把尺(v0101 … v0109 都是本版)", all(m.scan is scan for m in _layers()) and len(_layers()) >= 9, f"{len(_layers())} 層")
    chk("56 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ok = rc == 0 and all(results)
    print(f"  [計] {STEM} {VERSION} 本版 {sum(results)}/{len(results)} · 前版 {'PASS' if rc == 0 else 'FAIL'} · 合計 {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    print(f"=== Celeritas 產出契約閘 {VERSION}(薄尾 · 實樹記憶 · 債帳 × 名冊對帳 · 執法 L102)===")
    return report()


if __name__ == "__main__":
    raise SystemExit(main())
