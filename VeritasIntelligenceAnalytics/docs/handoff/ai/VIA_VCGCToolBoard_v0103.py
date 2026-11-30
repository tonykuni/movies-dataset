#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_VCGCToolBoard v0103 — 薄尾(v0100 · v0101 · v0102 一字不動):map 逐引擎判 MISSING

PR #812 Codex P2(合併後依政策乙另開 PR 修):v0102 build_map 把一步裡所有引擎的檔合成一包(files),
  只有「整包都空」才判 MISSING → 一步列了兩個家族、其中一個不在,只要另一個在就被判 READY / UNCOVERED,缺口漏報。
本版:一步裡每一個「像倉內檔」的引擎各自找;任何一個找不到 → 這步 MISSING,缺口與 AI 提示點名缺的家族(missing_families)。
  其他(VERB_ONLY / UNCOVERED / READY / MANUAL 判法 · 輸出三檔 · --png · --watch · run · vrnvdf)全照 v0102。
  做法:_install() 把 v0102 模組裡的 build_map 換成本版(run_map / watch / main 都經它),v0102 檔一字不動。
用法:照 v0102(map [--png] [--watch] [--open] [--no-write] [--root 夾] · run · vrnvdf)· --selftest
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
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
STEM = "VIA_VCGCToolBoard"
TAG = "VIA_VCGCToolBoard v0103"
VERBS = ("run", "vrnvdf", "map", "--selftest")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_v0103", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0102
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
VIA = PRIOR.VIA
_PRIOR_BUILD = PRIOR.build_map
ORDER = ["READY", "MANUAL", "UNCOVERED", "VERB_ONLY", "MISSING"]


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _fam(eg: str) -> str:
    return re.sub(r"_v\*?\d*\.\w+$|\.\w+$", "", Path(eg).name).rstrip("_v").rstrip("*").rstrip("_")


def missing_families(via: Path, engines) -> list:
    """一步的引擎欄 → 找不到檔的那幾個家族名(只算像倉內檔的;外部工具不算)。"""
    engines = engines if isinstance(engines, list) else ([engines] if engines else [])
    return [_fam(eg) for eg in engines if PRIOR._file_like(eg) and not PRIOR._family_files(via, eg)]


def build_map(via: Path = VIA, wf_path: Path | None = None, inv_path: Path | None = None, lock_path: Path | None = None) -> dict:
    wf_path = wf_path or PRIOR._tail_book(via, "VIA_Workflow_VCGC_SSOT")
    m = _PRIOR_BUILD(via, wf_path, inv_path, lock_path)
    wf = json.loads(Path(wf_path).read_text(encoding="utf-8")) if wf_path and Path(wf_path).is_file() else {"workflows": []}
    eng = {(w.get("code"), s.get("code")): s.get("engine") for w in wf.get("workflows") or [] for s in w.get("steps") or []}
    for r in m["steps"]:
        miss = missing_families(via, eng.get((r["wf"], r["code"])))
        r["missing_families"] = miss
        if miss and r["status"] != "MANUAL":
            r["status"] = "MISSING"
    worst = {}
    for r in m["steps"]:
        for fn in r["families"]:
            if ORDER.index(r["status"]) > ORDER.index(worst.get(fn, "READY")):
                worst[fn] = r["status"]
    for c in m["families"]:
        c["worst"] = worst.get(c["family"], "READY")
    fix = PRIOR.FIX
    m["gaps"] = [{"wf": r["wf"], "step": r["code"], "status": r["status"], "families": r["families"], "verb": r["verb"],
                  "missing_families": r["missing_families"],
                  "fix": fix[r["status"]] + ((";缺家族:" + " · ".join(r["missing_families"])) if r["missing_families"] else ""),
                  "ai_prompt": "VCGC 缺口 %s %s(%s):%s%s。照 CLAUDE.md 選動作順序與 REQ304 輸出極簡梯補,出新版號、前版不動、走註冊鏈。"
                               % (r["code"], r["status"], " · ".join(r["families"]) or "無引擎", fix[r["status"]],
                                  (";缺家族 " + " · ".join(r["missing_families"])) if r["missing_families"] else "")}
                 for r in m["steps"] if r["status"] in fix]
    m["counts"] = {s: sum(1 for r in m["steps"] if r["status"] == s) for s in PRIOR.STATUS}
    return m


def _install() -> None:
    PRIOR.build_map = build_map                                # v0102 的 run_map / watch / main 都經模組全域 build_map
    PRIOR.TAG = TAG


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    _install()
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    import os
    import subprocess
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 零網路 · 不寫任何冊)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    with tempfile.TemporaryDirectory() as td:
        via = Path(td) / "VeritasIntelligenceAnalytics"
        reg = via / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        (reg / "CGC_MDL900_Good_v0100.py").write_text('VERBS = ("scan",)\ndef scan():\n    return 1\n', encoding="utf-8")
        wf = {"workflows": [{"code": "VCGC-WKF900", "alias": "a", "steps": [
            {"code": "VCGC-WKF900-STP001", "alias": "ok", "engine": "supportive modules/registry/CGC_MDL900_Good_v*.py", "verb": "scan"},
            {"code": "VCGC-WKF900-STP002", "alias": "half", "verb": "scan",
             "engine": ["supportive modules/registry/CGC_MDL900_Good_v*.py", "supportive modules/registry/CGC_MDL998_Gone_v*.py"]},
            {"code": "VCGC-WKF900-STP003", "alias": "ext", "engine": ["playwright(scratch x.js)", "git · GitHub PR"], "verb": "node"}]}]}
        (reg / "VIA_Workflow_VCGC_SSOT_v0100.json").write_text(json.dumps(wf), encoding="utf-8")
        inv = {"coverage": {"workflow": {"VCGC-WKF900-STP001": "C-x", "VCGC-WKF900-STP002": "C-y"}}}
        (reg / "VIA_VCGC_FunctionInventory_SSOT_v0100.json").write_text(json.dumps(inv), encoding="utf-8")
        old = {r["alias"]: r["status"] for r in _PRIOR_BUILD(via)["steps"]}
        m = build_map(via)
        new = {r["alias"]: r for r in m["steps"]}
        chk("② Codex P2 情境:一步兩引擎、一個不在 → v0102 判 READY(漏報);本版判 MISSING 並點名缺的家族",
            old.get("half") == "READY" and new["half"]["status"] == "MISSING" and new["half"]["missing_families"] == ["CGC_MDL998_Gone"], (old, new.get("half")))
        g = [x for x in m["gaps"] if x["step"] == "VCGC-WKF900-STP002"]
        fam = {c["family"]: c["worst"] for c in m["families"]}
        chk("③ 其他照舊(全在 → READY · 外部工具 → MANUAL)· 缺口與 AI 提示點名缺家族 · 計數與家族最差燈跟著重算",
            new["ok"]["status"] == "READY" and new["ext"]["status"] == "MANUAL" and g and "CGC_MDL998_Gone" in g[0]["ai_prompt"]
            and "CGC_MDL998_Gone" in g[0]["fix"] and m["counts"]["MISSING"] == 1 and m["counts"]["READY"] == 1
            and fam.get("CGC_MDL998_Gone") == "MISSING" and fam.get("CGC_MDL900_Good") == "MISSING", (m["counts"], fam))
        _install()
        r = PRIOR.run_map(via, no_write=True)
        chk("④ _install 後 v0102 的 run_map 經本版 build_map(map 動詞 · --watch · FastRun host5 的 toolmap 道都吃到)",
            r["counts"]["MISSING"] == 1 and PRIOR.build_map is build_map, r["counts"])
    env = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1")
    rr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", env=env, timeout=900)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑤ 直接前版 v0102 自測 rc 0 · 第 3 行標記 · 語法樹真匯入加速器 · 不出網",
        rr.returncode == 0 and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names), rr.stdout[-300:])
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
