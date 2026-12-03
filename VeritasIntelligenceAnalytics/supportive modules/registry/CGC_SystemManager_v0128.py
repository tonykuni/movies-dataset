#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_SystemManager v0128 — 薄尾(v0127 以前一字不動):launch --fix = 一條龍「檢視後修一輪」(VCGC-REQ334)

操作員 2026-12-03:「是,加入 launch 一條龍:檢視後修一輪」。
本版只加一條路(不帶 --fix 時與 v0127 完全相同):
  ① 檢視   照 v0127 launch 全部道(token · test · sdd · number · toolbox · delta · rework · accel · changesync · overview)
  ② 修一輪 鎖冊 token 那支(CGC_MDL158 尾版)hydra <範圍> --apply --json --out <TEMP>,只跑一次、不迴圈
           範圍預設 = VCGC 自己的夾(supportive modules/registry);--fix-scope <夾> 可改,但只收 VIA 根之下
           hydra 自己只修「機械可證」兩類(ENCODING · BOM)、先備份、重掃不變差、不過就還原;已發布的檔不原地改(v0125)
  ③ 棘輪   修前 = hydra confirmed;修後 = after.left + after.new
           new > 0 或 修後 > 修前 → RED(CLAUDE.md §2:紅燈數不得多於基線);修後 0 → GREEN;其餘 → YELLOW
  ④ 收據   VIA_Reports/vcgc/launch/FIX_ROUND_latest.json(+ 帳 FIX_ROUND_LEDGER.jsonl 只增)
總 rc = 檢視與修一輪較差者(0 綠 · 2 黃 · 1 紅)。零網路 · 零 TA-Lib · 不設同意閘 · 不寫別的系統的檔。
用法:VIA_FROM_VCGC=YES python CGC_SystemManager_v0128.py launch --fix [--fix-scope <夾>] [--no-open] [--plan] · --selftest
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
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_SystemManager"
VERSION = "v0128"
TAG = f"{_STEM} {VERSION}"
LOCK_BOOK = "VIA_ToolVersion_Lock_v0100.json"
ORDER = {"GREEN": 0, "YELLOW": 2, "RED": 1}


def _vnum(p) -> int:
    """Version number of a family file (-1 when absent)."""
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
    """The layer below this file that defines `name` (v0127 → v0126 → …)."""
    m = PRIOR
    while m is not None:
        if name in vars(m):
            return m
        m = vars(m).get("PRIOR")
    raise LookupError(name)


def install() -> None:
    """Launch logs and receipts carry this version (same as v0124 / v0127 install). Repeatable."""
    say_home = _home("say")
    say_home.VERSION = VERSION
    say_home.TAG = TAG


install()


def _say(msg: str) -> None:
    """One line to stdout with this version's tag."""
    print(f"[{TAG}] {msg}", flush=True)


def token_tool(reg: Path = HERE) -> Path | None:
    """The locked token tool (CGC_MDL158 tail named by the lock book); None when the book or file is missing."""
    try:
        rel = json.loads((reg / LOCK_BOOK).read_text(encoding="utf-8-sig"))["token"]["path"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    for base in (reg.parent.parent.parent, reg.parent.parent):   # repo root, then VIA root
        p = (base / rel).resolve()
        if p.is_file():
            return p
    return None


def fix_scope(argv: list, via: Path) -> Path | None:
    """--fix-scope <dir> inside the VIA root, default = VCGC's own folder; anything outside → None (refused)."""
    s = argv[argv.index("--fix-scope") + 1] if "--fix-scope" in argv and argv.index("--fix-scope") + 1 < len(argv) else None
    p = (Path(s) if s and Path(s).is_absolute() else via / s).resolve() if s else (via / "supportive modules" / "registry").resolve()
    try:
        p.relative_to(via.resolve())
    except ValueError:
        return None
    return p if p.exists() else None


def ratchet(rep: dict | None) -> dict:
    """Lamp from a hydra report: before = confirmed; after = left + new; new > 0 or after > before → RED."""
    if not isinstance(rep, dict):
        return {"lamp": "GRAY", "why": "hydra 沒有戰報(沒跑或讀不到)"}
    r = rep.get("report") or {}
    after = r.get("after") or {}
    before = int(r.get("confirmed") or 0)
    new, left, fixed = int(after.get("new") or 0), int(after.get("left") or 0), int(after.get("fixed") or 0)
    worse = new > 0 or (left + new) > before
    lamp = "RED" if worse else ("GREEN" if left + new == 0 else "YELLOW")
    return {"lamp": lamp, "before": before, "fixed": fixed, "left": left, "new": new,
            "why": "修後比修前多(棘輪不准)" if worse else ("全清" if lamp == "GREEN" else "有減無增,剩下的照列(多半是已發布檔:要開新版號)")}


def fix_round(via: Path, scope: Path, run=subprocess.run, reg: Path = HERE, py: str | None = None) -> dict:
    """Exactly one hydra --apply round on scope; returns {lamp, rc, ...} without retrying."""
    tool = token_tool(reg)
    if tool is None:
        return {"lamp": "GRAY", "why": "鎖冊 token 工具不在(不冒充)", "rc": None}
    out = Path(tempfile.gettempdir()) / f"VIA_fix_round_{os.getpid()}_{int(time.time())}.json"
    argv = [py or sys.executable, "-X", "utf8", str(tool), "hydra", str(scope), "--apply", "--json", "--out", str(out)]
    t0 = time.time()
    try:
        cp = run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1800, cwd=str(via.parent))
        rc = cp.returncode
    except subprocess.TimeoutExpired:
        return {"lamp": "RED", "why": "hydra 逾時 1800s(只停自己)", "rc": 124, "tool": tool.name}
    try:
        rep = json.loads(out.read_text(encoding="utf-8-sig")) if out.is_file() else None
    except (OSError, ValueError):
        rep = None
    res = ratchet(rep)
    res.update(rc=rc, secs=round(time.time() - t0, 1), tool=tool.name, scope=str(scope), report=str(out) if out.is_file() else None)
    if rc not in (0, 2) and res["lamp"] == "GREEN":
        res.update(lamp="YELLOW", why=f"hydra rc {rc}(戰報綠,照 rc 降黃)")
    return res


def launch(argv: list, **kw) -> int:
    """Without --fix: exactly v0127. With --fix: review → one fix round → ratchet → receipt."""
    kw.setdefault("self_file", Path(__file__).resolve())
    a = list(argv)
    if "--fix" not in a:
        return PRIOR.launch(a, **kw)
    via = Path(kw.get("via") or PRIOR.VIA)
    scope = fix_scope(a, via)
    review_args = [x for i, x in enumerate(a) if x not in ("--fix", "--fix-scope") and not (i > 0 and a[i - 1] == "--fix-scope")]
    if "--plan" in a:
        rc = PRIOR.launch(review_args, **kw)
        _say(f"  [計畫] fix      {(token_tool() or Path('找不到')).name} hydra {scope or '(範圍被拒:要在 VIA 根之下)'} --apply --json · 只一輪 · 棘輪不准變多")
        return rc
    if scope is None:
        _say("RED · --fix-scope 不在 VIA 根之下(或不存在):不修(零寫入)")
        return 1
    rc_review = PRIOR.launch(review_args + ([] if "--no-open" in review_args else ["--no-open"]), **kw)
    _say(f"① 檢視 rc {rc_review} → ② 修一輪 hydra · 範圍 {scope}")
    res = fix_round(via, scope, run=kw.get("run", subprocess.run))
    lamp_review = {0: "GREEN", 1: "RED"}.get(rc_review, "YELLOW")
    worst = max((lamp_review, res["lamp"] if res["lamp"] != "GRAY" else "YELLOW"), key=lambda l: {"GREEN": 0, "YELLOW": 1, "RED": 2}[l])
    rec = {"system": "VCGC", "verb": "launch --fix", "version": VERSION, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "review_rc": rc_review, "fix": res, "lamp": worst, "rc": ORDER[worst],
           "note": "修一輪只跑一次;hydra 只修 ENCODING · BOM,已發布檔不原地改;收尾燈仍看 handoff closeout_lamp"}
    out = via / "VIA_Reports" / "vcgc" / "launch"
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "FIX_ROUND_latest.json.sdd_tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False, indent=1)); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, out / "FIX_ROUND_latest.json")
    with open(out / "FIX_ROUND_LEDGER.jsonl", "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({k: rec[k] for k in ("utc", "review_rc", "lamp", "rc")} | {k: res.get(k) for k in ("before", "fixed", "left", "new")}, ensure_ascii=False) + "\n")
    _say(f"③ 棘輪 {res['lamp']} · 修前 {res.get('before', '—')} · 已修 {res.get('fixed', '—')} · 剩 {res.get('left', '—')} · 新增 {res.get('new', '—')} · {res.get('why', '')}")
    _say(f"[{worst}] launch --fix · 收據 {out / 'FIX_ROUND_latest.json'}")
    return rec["rc"]


def main() -> int:
    """--selftest | launch [...] | everything else → v0127."""
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        return selftest()
    if a[:1] == ["launch"]:
        return launch(a[1:])
    return PRIOR.main()


def selftest() -> int:
    """Temp-dir only: delegation without --fix, ratchet rules, scope guard, one fix round with a stub runner, receipt."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), note))

    chk("① 加速器執行時載到", VIA_ACCEL is not None)
    chk("② 前版 = v0127 · 日誌 / 收據標本版", PRIOR_PATH.stem.endswith("v0127") and _home("say").TAG == TAG, PRIOR_PATH.name)
    g = ratchet({"report": {"confirmed": 5, "after": {"fixed": 5, "left": 0, "new": 0}}})
    y = ratchet({"report": {"confirmed": 5, "after": {"fixed": 2, "left": 3, "new": 0}}})
    r1 = ratchet({"report": {"confirmed": 5, "after": {"fixed": 5, "left": 0, "new": 1}}})
    r2 = ratchet({"report": {"confirmed": 2, "after": {"fixed": 0, "left": 2, "new": 1}}})
    chk("③ 棘輪:全清綠 · 有減黃 · 新增紅 · 變多紅 · 沒戰報灰",
        g["lamp"] == "GREEN" and y["lamp"] == "YELLOW" and r1["lamp"] == "RED" and r2["lamp"] == "RED" and ratchet(None)["lamp"] == "GRAY")
    with tempfile.TemporaryDirectory() as td:
        via = Path(td) / "VeritasIntelligenceAnalytics"
        reg = via / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        tool = reg / "CGC_MDL158_VIAPanoramaAuditRepair_v9999.py"
        tool.write_text("# stub\n", encoding="utf-8")
        (reg / LOCK_BOOK).write_text(json.dumps({"token": {"path": "VeritasIntelligenceAnalytics/supportive modules/registry/" + tool.name}}), encoding="utf-8")
        chk("④ 範圍預設 = VCGC 夾 · 根外拒絕", fix_scope([], via) == reg.resolve() and fix_scope(["--fix-scope", str(Path(td).parent)], via) is None)
        calls = []

        def fake_run(argv, **kw):
            calls.append(argv)
            out = Path(argv[argv.index("--out") + 1])
            out.write_text(json.dumps({"report": {"confirmed": 3, "after": {"fixed": 3, "left": 0, "new": 0}}}), encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0, "", "")
        res = fix_round(via, reg, run=fake_run, reg=reg)
        chk("⑤ 修一輪只叫一次 hydra --apply · 範圍正確 · 讀戰報綠",
            len(calls) == 1 and "hydra" in calls[0] and "--apply" in calls[0] and str(reg) in calls[0] and res["lamp"] == "GREEN", str(res.get("lamp")))
        saved = PRIOR.launch
        seen = []
        PRIOR.launch = lambda a, **kw: (seen.append(list(a)), 0)[1]
        try:
            rc_plain = launch(["--no-open"], via=via)
            rc_fix = launch(["--fix", "--no-open"], via=via, run=fake_run)
        finally:
            PRIOR.launch = saved
        chk("⑥ 不帶 --fix 原樣轉交 v0127", rc_plain == 0 and seen and seen[0] == ["--no-open"])
        rcpt = via / "VIA_Reports" / "vcgc" / "launch" / "FIX_ROUND_latest.json"
        ok = rcpt.is_file() and json.loads(rcpt.read_text(encoding="utf-8"))["fix"]["lamp"] == "GREEN"
        chk("⑦ 帶 --fix:先檢視(不含 --fix)→ 修一輪 → 收據 + 帳", rc_fix == 0 and "--fix" not in seen[-1] and ok
            and (rcpt.parent / "FIX_ROUND_LEDGER.jsonl").is_file())
        chk("⑧ --fix-scope 在根外 → RED 零寫入", launch(["--fix", "--fix-scope", str(Path(td).parent)], via=via) == 1)
    ok = all(c for _, c, _ in rows)
    for n, c, note in rows:
        print(f"  [{'PASS' if c else 'FAIL'}] {n}{(' · ' + note) if note else ''}")
    print(f"[{TAG}] selftest {'PASS' if ok else 'FAIL'} · {sum(c for _, c, _ in rows)}/{len(rows)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
