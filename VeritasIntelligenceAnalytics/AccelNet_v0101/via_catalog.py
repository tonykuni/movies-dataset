"""Resolve versioned compute symbols by their recorded syntax fingerprint."""

from __future__ import annotations
import csv
import hashlib
from functools import lru_cache
from pathlib import Path

BASE = Path(__file__).resolve().parent
CATALOG_COMPUTE_SHA = "ddcb5460bf64b0d8d773a8878cca1b4e642eac977f2d7aa2b0e267745d1ecea5"


@lru_cache(maxsize=1)
def registry() -> dict:
    """Load the local provenance catalog only on the first explicit lookup."""
    with (BASE / "symbol_inventory.csv").open(encoding="utf-8-sig", newline="") as f:
        return {(r["source"], r["symbol"]): r for r in csv.DictReader(f)}


def lookup(source: str, symbol: str) -> dict:
    """Find one exact version-qualified symbol, preserving divergent implementations."""
    return registry()[source, symbol].copy()


def resolve_compute(source: str, symbol: str, repo: Path | None = None):
    """Resolve source-identical CPU functions and classes through a single facade."""
    row = lookup(source, symbol)
    if row["delivery"] == "ported":
        import via_ported as backend
    elif row["delivery"] == "native_identical" and repo is not None:
        from via_unified import native

        backend = native(repo)[0]
        data = Path(backend.__file__).read_bytes()
        if CATALOG_COMPUTE_SHA not in {
            hashlib.sha256(x).hexdigest() for x in (data, data.replace(b"\r\n", b"\n"))
        }:
            raise ValueError("native backend version differs from symbol catalog")
    else:
        raise ValueError("inventory-only symbol or required native checkout missing")
    value = backend
    for part in symbol.split("."):
        value = getattr(value, part)
    return value
