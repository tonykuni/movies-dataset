"""Opt-in runtime coverage for CPython socket.connect events in the launched process."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
import runpy
import sys

MANAGED = ContextVar("via_managed_get", default=False)
_installed = False
_counts = {"managed_connects": 0, "blocked_connects": 0}


@contextmanager
def managed_request():
    """Mark connections made by the single governed transport in this context."""
    token = MANAGED.set(True)
    try:
        yield
    finally:
        MANAGED.reset(token)


def _observe(event: str, args: tuple) -> None:
    if event == "socket.connect":
        if not MANAGED.get():
            _counts["blocked_connects"] += 1
            raise PermissionError("VIA unmanaged socket.connect")
        _counts["managed_connects"] += 1


def guarded_run(script: Path, args: list[str]) -> dict:
    """Execute a trusted Python script and return the connection counts from this run."""
    global _installed
    from via_boot import activate

    activate()
    path = script.resolve(strict=True)
    if not _installed:
        sys.addaudithook(_observe)
        _installed = True
    before = _counts.copy()
    argv, search = sys.argv[:], sys.path[:]
    try:
        sys.argv = [str(path), *args]
        sys.path.insert(0, str(path.parent))
        try:
            runpy.run_path(str(path), run_name="__main__")
        except SystemExit as exc:
            if exc.code not in (0, None):
                raise
    finally:
        sys.argv[:] = argv
        sys.path[:] = search
    return {key: value - before[key] for key, value in _counts.items()}
