#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""SUP_MDL737_SuperAccelModule_v0112 — tail: every engine on the accelerator bridge gets the Rich summary matrix.

Operator 2026-12-10: 「注入上述工具(VIA_RichMatrix)到每個引擎」, by the accelerator entry (chosen over editing
~6,200 published engine files in place). Every engine's [VIA:ACCEL-BRIDGE] already does
`import VIA_SuperAccel_Module as VIA_ACCEL`; that shim loads the newest SUP_MDL737 tail and copies its public names.
This tail adds two names and changes nothing else:
  · matrix     — a lazy handle to the newest `VIA_RichMatrix_v####.py` beside this file. Nothing is imported until an
                 attribute is used, so engines that never call it pay nothing. `bool(matrix)` says whether the module
                 file is there; any use when it is missing raises ImportError (honest, never a silent no-op).
  · summarize  — `VIA_ACCEL.summarize(result, title=..., engine=...)` = `matrix.summarize(...)`, and returns None
                 (printing one stderr line) when the matrix module is missing, so an engine never breaks on it.
Engine usage:  if VIA_ACCEL: VIA_ACCEL.summarize(result, title="…", engine="VDF_ENG066")
v0111 (and through it v0110 … v0108) is loaded unchanged; its self-test must still pass.
Nothing is fetched or installed; no tool file name is written into this tail.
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
    VIA_ACCEL = None  # graceful:本檔就是載入器尾版,自己被載入途中再匯入時拿到的是半初始化模組(照 v0109 前例)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "SUP_MDL737_SuperAccelModule"
MATRIX_GLOB = "VIA_RichMatrix_v[0-9][0-9][0-9][0-9].py"


def _vnum(path: Path) -> int:
    match = re.search(r"_v(\d+)$", path.stem)
    return int(match.group(1)) if match else -1


def _prior() -> Path:
    mine = _vnum(Path(__file__))
    older = [p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < mine]
    if not older:
        raise ImportError(f"{STEM}: no version below v{mine:04d}")
    return max(older, key=_vnum)


PRIOR = _prior()
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_v{_vnum(Path(__file__)):04d}", PRIOR)
_PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _PRIOR
_spec.loader.exec_module(_PRIOR)

for _name, _value in vars(_PRIOR).items():
    if not _name.startswith("__") and _name not in globals():
        globals()[_name] = _value


def __getattr__(name: str):
    """Every public name of the prior version stays reachable here."""
    return getattr(_PRIOR, name)


def matrix_path():
    """Newest VIA_RichMatrix_v####.py beside this file (None = not there)."""
    hits = sorted(HERE.glob(MATRIX_GLOB), key=_vnum)
    return hits[-1] if hits else None


class _LazyMatrix:
    """Loads VIA_RichMatrix on first attribute use; shares one module object via sys.modules."""

    __slots__ = ()

    def _load(self):
        mod = sys.modules.get("VIA_RichMatrix")
        if mod is not None:
            return mod
        path = matrix_path()
        if path is None:
            raise ImportError(f"VIA_RichMatrix_v####.py not found beside {Path(__file__).name}")
        spec = importlib.util.spec_from_file_location("VIA_RichMatrix", str(path))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["VIA_RichMatrix"] = mod
        try:
            spec.loader.exec_module(mod)
        except BaseException:
            sys.modules.pop("VIA_RichMatrix", None)
            raise
        return mod

    def __getattr__(self, name):
        return getattr(self._load(), name)

    def __bool__(self):
        return sys.modules.get("VIA_RichMatrix") is not None or matrix_path() is not None

    def __repr__(self):
        p = matrix_path()
        state = "loaded" if "VIA_RichMatrix" in sys.modules else "lazy"
        return f"<VIA_ACCEL.matrix {state} · {p.name if p else 'ABSENT'}>"


matrix = _LazyMatrix()


def summarize(result, title=None, **kw):
    """Print the Rich summary matrix of any result; returns the SummaryMatrix, or None if the module is missing."""
    if not matrix:
        sys.stderr.write("[VIA_ACCEL.summarize] VIA_RichMatrix 不在,略過摘要矩陣\n")
        return None
    return matrix.summarize(result, title, **kw)


def selftest() -> int:
    rc = _PRIOR.selftest()
    lazy_before = "VIA_RichMatrix" not in sys.modules
    probe = (
        "import sys, io; sys.path.insert(0, {s!r}); import VIA_SuperAccel_Module as A; "
        "print(A.CANONICAL); print('lazy' if 'VIA_RichMatrix' not in sys.modules else 'eager'); "
        "print(bool(A.matrix)); m = A.summarize({{'rc': 0, 'rows': [{{'k': '2330', 'status': 'OK'}}]}}, "
        "title='probe', engine='PROBE', plain=True, file=io.StringIO()); print(m.overall())"
    ).format(s=str(HERE))
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=300,
                         encoding="utf-8", errors="replace")
    lines = out.stdout.strip().splitlines()[-4:]
    own = Path(__file__).read_text(encoding="utf-8")
    checks = [
        ("prior self-test (v0111 chain) passes", rc == 0),
        ("importing this tail does not load VIA_RichMatrix (lazy)", lazy_before),
        ("matrix module file is beside this tail", matrix_path() is not None),
        ("the shim loads this tail and exposes matrix lazily",
         out.returncode == 0 and len(lines) == 4 and lines[0] == Path(__file__).name and lines[1] == "lazy"),
        ("VIA_ACCEL.summarize builds a matrix through the shim (GREEN)",
         out.returncode == 0 and len(lines) == 4 and lines[2] == "True" and lines[3] == "GREEN"),
        ("no tool file name is written into this tail",
         re.search(r"(VeritasAegisNexus|VeritasCeleritas)_v\d{4}\.py", own) is None),
        ("no TA-Lib import", re.search(r"^\s*(import|from)\s+talib", own, re.M) is None),
    ]
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    if out.returncode != 0:
        print("  [註] probe stderr: " + (out.stderr or "").strip()[-300:])
    ok = all(c for _n, c in checks)
    print(f"  [計] {STEM}_v{_vnum(Path(__file__)):04d} {sum(c for _n, c in checks)}/{len(checks)} {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    _a = sys.argv[1:]
    if "--modules" in _a:
        sys.exit(_PRIOR.cmd_modules())
    if "--activate" in _a:
        sys.exit(_PRIOR.cmd_activate())
    if "--libs" in _a:
        sys.exit(_PRIOR.cmd_libs())
    sys.exit(selftest())
