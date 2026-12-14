"""Probe one explicit JSON endpoint and optionally publish the validated JSON file."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from cache_policy import MAX_FRESH_SECONDS
from via_unified import DEFAULT_STATE, adaptive_probe

SUCCESS = frozenset(("OK", "NOT_MODIFIED", "CACHED"))


def write_json(path: Path, value: object) -> str:
    """Atomically publish UTF-8 JSON only after serialization and fsync succeed."""
    raw = json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    if path.is_file():
        with path.open("rb") as current:
            if (
                os.fstat(current.fileno()).st_size == len(raw)
                and current.read(len(raw) + 1) == raw
            ):
                return "UNCHANGED"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        return "WRITTEN"
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument(
        "--repo", type=Path, help="trusted movies-dataset checkout for external HTTPS"
    )
    parser.add_argument("--state", type=Path, default=DEFAULT_STATE)
    parser.add_argument("--required", help="nonempty required top-level field")
    parser.add_argument(
        "--max-age",
        type=int,
        default=0,
        help=f"local reuse cap in seconds (0..{MAX_FRESH_SECONDS}); requires origin freshness",
    )
    parser.add_argument(
        "--output", type=Path, help="publish validated JSON to this file"
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=8,
        help="transport timeout in seconds (0..60, exclusive of 0)",
    )
    args = parser.parse_args(argv)
    try:
        if (
            args.output
            and args.output.resolve().parent == args.state.resolve()
            and args.output.resolve().name.casefold()
            in {
                "probe.sqlite3",
                "probe.sqlite3-wal",
                "probe.sqlite3-shm",
                "probe.sqlite3-journal",
            }
        ):
            raise ValueError("output overlaps probe database")
        value, receipt = adaptive_probe(
            args.url,
            repo=args.repo,
            state=args.state,
            required=args.required,
            max_age=args.max_age,
            timeout=args.timeout,
        )
        if receipt["status"] in SUCCESS and args.output is not None:
            receipt["file_status"] = write_json(args.output, value)
            receipt["output"] = str(args.output)
    except Exception as error:
        print(json.dumps({"status": "ERROR", "type": type(error).__name__}))
        return 2
    receipt["type"] = receipt["json_type"] = type(value).__name__
    print(json.dumps(receipt))
    return int(receipt["status"] not in SUCCESS)


if __name__ == "__main__":
    sys.exit(main())
