#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""Select at most two relevant rows from the existing VIA daily lesson ledger."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEDGER = HERE / "VIA_DailyLessons_Ledger_v0100.jsonl"
SUPPORT = HERE.parents[2] / "supportive modules"
FIELDS = ("problem", "cause", "fix", "check")
LIMIT = 2


# [AST-ANCHOR: ACCEL_ENV_HOOKS]
def accel_env() -> None:
    """Use the same accelerator bridge as the active VCGC console."""
    sys.path.insert(0, str(SUPPORT))
    try:
        import VIA_SuperAccel_Module as bridge  # [VIA:ACCEL-BRIDGE]
        bridge.activate(apply_limits=True)
    finally:
        sys.path.pop(0)


def compact(path: Path, terms: list[str]) -> dict:
    keywords = {term.strip().casefold() for term in terms if term.strip()}
    if not keywords:
        raise ValueError("at least one non-empty search term is required")
    best = []
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for number, line in enumerate(source, 1):
            digest.update(line)
            if not line.strip():
                continue
            item = json.loads(line)
            if not isinstance(item, dict) or not any(item.get(k) for k in FIELDS):
                raise ValueError(f"unrecognized lesson schema at line {number}")
            content = " ".join(str(item.get(k, "")) for k in FIELDS).casefold()
            score = sum(word in content for word in keywords)
            if score:
                best.append((score, number, item))
                best.sort(key=lambda hit: hit[:2], reverse=True)
                del best[LIMIT:]
    return {"source": str(path), "sha256": digest.hexdigest(),
            "lessons": [dict(line=n, **{k: row.get(k) for k in ("id", *FIELDS)})
                        for _, n, row in best]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("terms", nargs="+")
    parser.add_argument("--ledger", type=Path, default=LEDGER)
    args = parser.parse_args()
    try:
        accel_env()
        result = compact(args.ledger, args.terms)
    except (ImportError, OSError, ValueError) as exc:
        sys.stderr.write(f"lesson_compactor: {exc}\n")
        return 1
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
