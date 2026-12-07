"""VIA accelerator and data-probe command entry point."""

from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
from via_boot import activate

BASE = Path(__file__).resolve().parent


def main() -> int:
    """Activate once per process and dispatch through one governed entry point."""
    budget = activate()
    if sys.argv[1:2] == ["probe"]:
        from probe_json import main as probe_main

        return probe_main(sys.argv[2:])
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("catalog")
    p = sub.add_parser("native")
    p.add_argument("repo", type=Path)
    sub.add_parser("probe", help="fetch or export one validated JSON endpoint")
    p = sub.add_parser("generate")
    p.add_argument("spec", type=Path)
    p.add_argument("output", type=Path)
    p = sub.add_parser("candidate")
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p = sub.add_parser("audit")
    p.add_argument("repo", type=Path)
    p.add_argument("output", type=Path)
    p = sub.add_parser("stage")
    p.add_argument("repo", type=Path)
    p.add_argument("output", type=Path)
    p = sub.add_parser("materialize")
    p.add_argument("plan", type=Path)
    p.add_argument("repo", type=Path)
    p.add_argument("file")
    p.add_argument("output", type=Path)
    p = sub.add_parser("migrate")
    p.add_argument("source", type=Path)
    p.add_argument("spec", type=Path)
    p.add_argument("output", type=Path)
    p = sub.add_parser("guard-run")
    p.add_argument("script", type=Path)
    p.add_argument("args", nargs=argparse.REMAINDER)
    p = sub.add_parser("lookup")
    p.add_argument("source")
    p.add_argument("symbol")
    p = sub.add_parser("review")
    p.add_argument("--query", default="adaptive_probe")
    p.add_argument("--state", type=Path)
    p.add_argument("--port", type=int, default=20128)
    p = sub.add_parser("vdf-pc")
    p.add_argument("repo", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--governance-repo", type=Path)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--fixture", action="store_true")
    group.add_argument("--selftest", action="store_true")
    group.add_argument("--input", type=Path)
    group.add_argument("--url")
    sub.add_parser("verify")
    a = parser.parse_args()
    rc = 0
    if a.action == "catalog":
        rows = json.loads((BASE / "source_manifest.json").read_text(encoding="utf8"))
        result = dict(
            json.loads((BASE / "evidence/catalog.json").read_text()),
            parse_errors=[r["file"] for r in rows if "error" in r],
            budget=budget,
        )
    elif a.action == "guard-run":
        from via_guard import guarded_run

        result = guarded_run(a.script, a.args)
        rc = int(result["blocked_connects"] > 0)
    elif a.action == "lookup":
        from via_catalog import lookup

        result = lookup(a.source, a.symbol)
    elif a.action == "review":
        from via_tool_review import review
        from via_unified import DEFAULT_STATE

        result = review(a.query, a.state or DEFAULT_STATE, a.port)
        rc = int(any(v.get("status") == "UNAVAILABLE" for v in result.values()))
    elif a.action == "vdf-pc":
        from via_vdf_pc import run

        result = run(
            a.repo,
            a.out,
            fixture=a.fixture,
            selftest=a.selftest,
            data=a.input,
            url=a.url,
            governance_repo=a.governance_repo,
        )
    elif a.action == "native":
        from via_unified import native

        backend, net, versions = native(a.repo)
        result = dict(
            versions=versions,
            threads=budget,
            gate_open=net.gate_state()["open"],
            computed=backend.chunk_list([1, 2, 3], 2),
        )
    elif a.action == "generate":
        from via_generator import generate

        result = generate(a.spec, a.output)
    elif a.action == "candidate":
        from via_ast import candidate

        result = candidate(a.source, a.output)
    elif a.action == "migrate":
        from via_migrate import migrate

        result = migrate(a.source, a.spec, a.output)
    elif a.action == "stage":
        from via_stage import stage

        result = stage(a.repo, a.output)
    elif a.action == "materialize":
        from via_stage import materialize

        result = materialize(a.plan, a.repo, a.file, a.output)
    elif a.action == "audit":
        from via_ast import inventory

        result = inventory(a.repo, a.output)
    else:
        import subprocess

        import re

        proc = subprocess.run(
            [sys.executable, str(BASE / "test_engine.py")],
            capture_output=True,
            text=True,
            errors="replace",
        )
        match = re.search(r"Ran (\d+) tests?", proc.stderr)
        rc = proc.returncode or int(match is None or int(match[1]) == 0)
        result = {
            "status": "FAIL" if rc else "PASS",
            "tests": int(match[1]) if match else 0,
            "exit_code": rc,
        }
        if rc:
            result["summary"] = proc.stderr.splitlines()[-12:]
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return rc


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, KeyError) as e:
        sys.stderr.write(
            json.dumps(dict(error=type(e).__name__, reason=str(e)[:200])) + "\n"
        )
        raise SystemExit(2)
