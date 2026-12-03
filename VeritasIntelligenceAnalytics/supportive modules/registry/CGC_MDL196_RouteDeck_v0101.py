#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL196_RouteDeck v0101 — thin tail (v0100 untouched): read the newest VIA_VDF_FetchMatrix book, not the pinned v0100.

VCGC-REQ329 (2026-12-03, with VDF-REQ077): v0100 pins BOOK = VIA_VDF_FetchMatrix_v0100.json, so a corrected book version
never reaches the route deck. This tail rebinds the v0100 module global BOOK to the newest VIA_VDF_FetchMatrix_v####.json
(glob, exactly four digits; same rule as CGC_MDL195 v0101 newest_book). The deck shows classes only;
it does not hand any code to Yahoo, so no symbol resolution is needed here. Everything else (page · gaps · main) is v0100.
VCGC only reads the VDF book; the self-test writes only inside a temp folder.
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
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_MDL196_RouteDeck"
BOOK_STEM = "VIA_VDF_FetchMatrix"
TAG = f"{_STEM} v{Path(__file__).stem.rsplit('_v', 1)[-1]}"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
PINNED_V0100 = PRIOR.BOOK.name


def __getattr__(name: str):  # TAILAPI: names this tail does not override come from the prior version
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def newest_book(folder: Path, stem: str = BOOK_STEM) -> Path | None:
    """Newest <stem>_v####.json (exactly four digits; _sha / candidate names never match)."""
    rx = re.compile(r"^" + re.escape(stem) + r"_v(\d{4})\.json$")
    hits = [p for p in Path(folder).glob(stem + "_v*.json") if rx.match(p.name)]
    return max(hits, key=lambda p: int(rx.match(p.name).group(1))) if hits else None


PRIOR.BOOK = newest_book(HERE) or PRIOR.BOOK        # rebinding in the defining module: v0100 check() reads its global BOOK


def check() -> dict:
    card = PRIOR.check()
    card.update(door=Path(__file__).stem, book=PRIOR.BOOK.name, pinned_before=PINNED_V0100)
    return card


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        return selftest()
    if os.environ.get("VIA_FROM_VCGC") != "YES":
        print(json.dumps({"via": "vcgc", "state": "DENY"}, ensure_ascii=False))
        return 2
    print(json.dumps(check(), ensure_ascii=False, indent=1))
    return 0


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:240]) if note else ''}", flush=True)

    print(f"=== {TAG} · self-test (temp folder only · zero network) ===")
    keep = {k: getattr(PRIOR, k) for k in ("BOOK", "PAGE", "CONSOLE", "SYNC")}
    with tempfile.TemporaryDirectory(prefix="cgc196_v0101_") as td:
        reg = Path(td)
        cls = [{"id": "VDF-TW-EQ", "name": "台灣個股", "since": None}, {"id": "VDF-US-MACRO", "name": "美國總體", "since": "2020-01-01", "locked": True}]
        (reg / f"{BOOK_STEM}_v0100.json").write_text(json.dumps({"default_since": "2023-01-01", "classes": cls[:1]}, ensure_ascii=False), encoding="utf-8")
        (reg / f"{BOOK_STEM}_v0101.json").write_text(json.dumps({"default_since": "2023-01-01", "classes": cls}, ensure_ascii=False), encoding="utf-8")
        (reg / f"{BOOK_STEM}_v0102_sha99.json").write_text("{}", encoding="utf-8")
        nb = newest_book(reg)
        chk("① newest-version glob: v0101 picked, v0100 and the _sha decoy not", nb is not None and nb.name == f"{BOOK_STEM}_v0101.json", nb)
        try:
            PRIOR.BOOK, PRIOR.PAGE, PRIOR.CONSOLE, PRIOR.SYNC = nb, reg / "deck.html", [], reg / "absent.ps1"
            card = check()
            html = PRIOR.PAGE.read_text(encoding="utf-8")
            chk("② deck built from the newest book: 2 classes (v0100 had 1) · page written in the temp folder only · door = this tail",
                card["classes"] == 2 and "VDF-US-MACRO" in html and card["book"] == nb.name and card["door"] == Path(__file__).stem
                and card["pushed"] is False, {k: card[k] for k in ("classes", "book")})
        finally:
            for k, v in keep.items():
                setattr(PRIOR, k, v)
        chk("③ bindings restored after the probe", all(getattr(PRIOR, k) is v for k, v in keep.items()))
    live = newest_book(HERE)
    chk("④ live binding: v0100 global BOOK = newest VIA_VDF_FetchMatrix_v#### in this tree (was pinned %s)" % PINNED_V0100,
        live is not None and PRIOR.BOOK == live, PRIOR.BOOK.name)
    me = sys.modules[__name__]
    miss = [n for n in dir(PRIOR) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑤ TAILAPI: every public name of v0100 reachable from this tail", not miss, miss[:5])
    chk("⑥ accelerator loaded at run time (VIA_ACCEL is not None)", VIA_ACCEL is not None)
    good = all(ok)
    print(f"[{'PASS' if good else 'FAIL'}] {TAG} selftest · {sum(ok)}/{len(ok)}")
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
