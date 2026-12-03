#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""Parameter hub v0113 — thin tail (v0112 and earlier untouched): the TW group-classification book is read at its newest version.

VCGC-REQ329 (2026-12-03, with VDF-REQ077): v0109 BOOKS pins TW_GROUP_CLASS =
  supportive modules/VIA_FlowSystem/FlowSystem_v2/config/TW_Group_Classification_v0110.json, and v0112 only re-points VDF books,
  so the corrected TW_Group_Classification_v0111 (Yahoo suffixes from the official list) would never be scanned.
This version re-points the versioned books named in TAIL_IDS to their newest version (glob, v0112 tail_rel rule), in three places:
  ① module BOOKS (callers that pass m.BOOKS, e.g. conflict_guard) = v0112 list with those entries re-pointed;
  ② v0112 books_v0112 (vdf-master) rebound in its defining module → also re-points TAIL_IDS (reported as repointed_books);
  ③ the v0109 body list (default scan · central_get) — its TW_GROUP_CLASS item is replaced by a re-pointed copy
     (rebinding in the defining module; the dict objects held by v0110 / v0111 are not mutated).
It does not hand any code to Yahoo, so no symbol resolution is needed here. VCGC only reads; nothing is written outside the self-test temp folder.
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測會把它記成黃)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

VERSION = "v0113"
TAG = f"via_params_central {VERSION}"
HERE = Path(__file__).resolve().parent
_PRIOR_PATH = [p for p in sorted(HERE.glob("via_params_central_v*.py")) if p.name < Path(__file__).name][-1]
_spec = importlib.util.spec_from_file_location("via_params_central_prior_of_v0113", _PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
IMPL = PRIOR.IMPL                                   # v0109 body (BOOKS · run_scan · central_get · scan_book …)
VIA = HERE.parent.parent
TAIL_IDS = ("TW_GROUP_CLASS",)                      # non-VDF versioned books that must follow their newest version
_BOOKS_V0112 = PRIOR.books_v0112


def __getattr__(name: str):  # TAILAPI: names this tail does not override come from the prior version
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def repoint(books: list, root: Path = VIA) -> list:
    """Copy of books with the TAIL_IDS entries re-pointed to their newest version (other entries are the same objects)."""
    out = []
    for b in books:
        if b.get("id") in TAIL_IDS:
            nb = dict(b)
            nb["path"] = PRIOR.tail_rel(root, b["path"])
            out.append(nb)
        else:
            out.append(b)
    return out


def books_v0113(root: Path) -> list:
    return repoint(_BOOKS_V0112(root), root)


PINNED = {b["id"]: b["path"] for b in PRIOR.BOOKS if b.get("id") in TAIL_IDS}
BOOKS = repoint(list(PRIOR.BOOKS))                                          # ①
PRIOR.books_v0112 = books_v0113                                             # ② v0112 vdf_master calls books_v0112 by global name
for _i, _b in enumerate(IMPL.BOOKS):                                        # ③ v0109 run_scan / central_get read their global BOOKS
    if _b.get("id") in TAIL_IDS:
        IMPL.BOOKS[_i] = repoint([_b])[0]


def main() -> int:
    a = sys.argv[1:]
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main()


def selftest() -> int:
    ok, bad = [], []

    def chk(name, cond, note=""):
        (ok if cond else bad).append(name)
        print(("  [OK] " if cond else "  [NG] ") + name + (f" · {note}" if note else ""), flush=True)

    print(f"=== {TAG} · self-test (temp folder only · zero network) ===", flush=True)
    chk("① prior loaded by glob (%s) · v0109 body callable" % _PRIOR_PATH.name,
        _PRIOR_PATH.name < Path(__file__).name and callable(getattr(IMPL, "scan_book", None)))
    rel = "supportive modules/VIA_FlowSystem/FlowSystem_v2/config/TW_Group_Classification_v0110.json"
    with tempfile.TemporaryDirectory(prefix="vpc_v0113_") as td:
        root = Path(td)
        cfg = root / Path(rel).parent
        cfg.mkdir(parents=True)
        for v in ("v0100", "v0110", "v0111"):
            (cfg / f"TW_Group_Classification_{v}.json").write_text(json.dumps({"v": v}), encoding="utf-8")
        (cfg / "TW_Group_Classification_v0112_sha9.json").write_text("{}", encoding="utf-8")
        books = [{"id": "TW_GROUP_CLASS", "domain": "KNOWLEDGE", "conflict_scope": False, "path": rel, "note": "n"},
                 {"id": "OTHER", "domain": "CONFIG", "conflict_scope": False, "path": "x/Other_v0100.json", "note": "n"}]
        got = repoint(books, root)
        chk("② newest-version glob: TW_GROUP_CLASS v0110 pin → v0111 (_sha decoy ignored) · other books untouched (same object)",
            got[0]["path"].endswith("TW_Group_Classification_v0111.json") and got[1] is books[1] and books[0]["path"] == rel, got[0]["path"])
        empty = root / "empty"
        chk("③ no file of the family on disk → the pinned path stays (scan_book reports it missing honestly, no crash)",
            repoint(books, empty)[0]["path"] == rel)
    live = {b["id"]: b["path"] for b in BOOKS if b["id"] in TAIL_IDS}
    body = {b["id"]: b["path"] for b in IMPL.BOOKS if b["id"] in TAIL_IDS}
    want = {k: PRIOR.tail_rel(VIA, v) for k, v in PINNED.items()}
    chk("④ live: module BOOKS and the v0109 body list point at the newest TW_Group_Classification in this tree",
        live == want and body == want and all((VIA / p).is_file() for p in want.values()), want)
    chk("⑤ v0112 vdf-master path rebound: books_v0112 is this tail's (re-points TAIL_IDS)", PRIOR.books_v0112 is books_v0113)
    chk("⑥ the v0110 / v0111 dict objects were not mutated (pin kept there for the repointed report)",
        {b["id"]: b["path"] for b in PRIOR.BOOKS if b["id"] in TAIL_IDS} == PINNED)
    me = sys.modules[__name__]
    miss = [n for n in dir(PRIOR) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑦ TAILAPI: every public name of v0112 reachable from this tail", not miss, miss[:5])
    chk("⑧ accelerator loaded at run time (VIA_ACCEL is not None)", VIA_ACCEL is not None)
    good = not bad
    print(f"[{'PASS' if good else 'FAIL'}] {TAG} selftest · {len(ok)}/{len(ok) + len(bad)}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
