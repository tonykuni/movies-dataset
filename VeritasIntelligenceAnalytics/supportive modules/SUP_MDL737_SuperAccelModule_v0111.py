#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""SUP_MDL737_SuperAccelModule_v0111 — tail: the self-test measures the lock book, not a version literal.

Operator 2026-12-06 (VCGC-REQ358): 「兩個加速器整合為一 · 舊名稱新版本整合為一個大引擎 · 加速器功能只增不減」.
VCGC `tools activate` moved the lock to accelerator = VeritasCeleritas_v1148 (one engine: v1147 → v1145 = v1144 +
AegisNexus v1653) and network = VeritasAegisNexus_v1653. Loading is unchanged: v0110's finder already answers
`import VeritasCeleritas` / `import VeritasAegisNexus` from the lock book, and v0109 puts the lock book's body first in
CEL_CANDIDATES. Only v0110's self-test had the old pin written in ("1.65.2 on the 1.65.1 body"), so after the
switch that one line can never pass. This tail runs v0110's self-test unchanged and accepts exactly that one stale
line, replaced by the same check against the lock book (the locked network file's own top-level ENGINE_VERSION,
read by AST). Every other prior line must still pass. Added: the locked accelerator really loads through
celeritas(), the probe's stdout carries only the probe's own lines, and activate() keeps available + missing = total.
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(本檔就是載入器尾版:自己被載入途中再匯入時拿到的是半初始化模組,照 v0109 前例)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import ast
import contextlib
import importlib.util
import io
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "SUP_MDL737_SuperAccelModule"
STALE_PRIOR_LINE = "network tool version is the locked one (1.65.2 on the 1.65.1 body)"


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


def locked_engine_version(family: str) -> str:
    """Top-level ENGINE_VERSION literal of the lock book's file for this family ('' = none / unreadable)."""
    path = _PRIOR.locked_path(family)
    if path is None:
        return ""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError):
        return ""
    found = ""
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "ENGINE_VERSION" for t in node.targets) \
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            found = node.value.value
    return found


def selftest() -> int:
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = _PRIOR.selftest()
    text = buf.getvalue()
    print(text, end="")
    prior_fails = [ln.split("[FAIL]", 1)[1].strip() for ln in text.splitlines() if "[FAIL]" in ln]
    stale_only = rc != 0 and prior_fails == [STALE_PRIOR_LINE]
    probe = ("import sys; sys.path.insert(0, {s!r}); import VIA_SuperAccel_Module as A; import VeritasAegisNexus as N; "
             "import VeritasCeleritas as C; print(N.__file__); print(getattr(N, 'ENGINE_VERSION', '')); print(C.__file__)"
             ).format(s=str(HERE))
    out = subprocess.run([sys.executable, "-c", probe], capture_output=True, text=True, timeout=300)
    lines = out.stdout.strip().splitlines()
    want = locked_engine_version("network")
    acc = _PRIOR.locked_path("accelerator")
    cel = _PRIOR.celeritas()
    act = _PRIOR.activate(apply_limits=False)
    own = Path(__file__).read_text(encoding="utf-8")
    checks = [
        ("direct prior self-test passes, or its only FAIL is the stale pin literal it carries",
         rc == 0 or stale_only),
        ("network tool version is the lock book's (locked file's own ENGINE_VERSION, read by AST)",
         bool(want) and len(lines) >= 2 and lines[1] == want),
        ("probe stdout carries only its own three lines (bootstrap notes go to stderr)",
         out.returncode == 0 and len(lines) == 3),
        ("celeritas() loads the lock book's accelerator", cel is not None and acc is not None
         and Path(cel.__file__).name == acc.name),
        ("activate(): available + missing = total (>= 80 libs)",
         act["libs_total"] >= 80 and act["libs_available"] + len(act["missing"]) == act["libs_total"]),
        ("no tool file name is written into this tail", re.search(r"(VeritasAegisNexus|VeritasCeleritas)_v\d{4}\.py", own) is None),
        ("no TA-Lib import", re.search(r"^\s*(import|from)\s+talib", own, re.M) is None),
    ]
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    print(f"  [註] v{_vnum(Path(__file__)):04d} network → {lines[0].rsplit('/', 1)[-1] if lines else '-'} {want or '-'} · "
          f"accelerator → {acc.name if acc else 'ABSENT'} · prior rc {rc} fails {len(prior_fails)}")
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
