#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""Measure the native VCGC token gate and test conditional reads in bounded subprocesses."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import statistics
import subprocess
import sys
import tempfile
import time
import uuid

REGISTRY = Path("VeritasIntelligenceAnalytics/supportive modules/registry")
LOCK_NAME = "VIA_ToolVersion_Lock_v0100.json"
CONSOLE_FAMILY = "CGC_MDL149_VeritasCentralGovernanceConsole"
DEFAULT_SAMPLES = 25
DEFAULT_CALLS = 24
DEFAULT_WORKERS = 3
MAX_SAMPLES = 100
MAX_CALLS = 300
TIMEOUT = 60
ETAG_PATTERN = re.compile(r"etag=([a-f0-9]+)")
CACHE_MARKER = "[304_NOT_MODIFIED]"
FIXTURE = "def measured():\n    return 1\n"
ENV_FLAGS = {"VIA_FROM_VCGC": "YES", "VIA_PANORAMA_AUTO": "0", "PYTHONUTF8": "1",
             "PYTHONDONTWRITEBYTECODE": "1"}
RECEIPT_SCHEMA = "VIA.TokenStress.v1"
KEEP_COMPLETED = {"PASS": 5, "FAILED": 3}
DEFAULT_OUT = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "VIA" / "TokenStress"


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def atomic_json(path, obj):
    raw = (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()
    temp = path.with_name(path.name + "." + uuid.uuid4().hex + ".sdd_tmp")
    try:
        with temp.open("xb") as target:
            target.write(raw)
            target.flush()
            os.fsync(target.fileno())
        if temp.read_bytes() != raw:
            raise ValueError("receipt verification")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def version(path):
    match = re.search(r"_v(\d+)\.py$", path.name)
    return int(match[1]) if match else -1


def repository(path):
    root = path.resolve(strict=True)
    folder = root / REGISTRY
    lock_file = folder / LOCK_NAME
    lock = json.loads(lock_file.read_text(encoding="utf-8-sig"))
    selected = root / lock["token"]["path"]
    if not selected.resolve(strict=True).is_relative_to(root):
        raise ValueError("token source outside repository")
    if digest(selected) != lock["token"]["sha256"]:
        raise ValueError("token source differs from lock")
    consoles = list(folder.glob(CONSOLE_FAMILY + "_v*.py"))
    if not consoles:
        raise ValueError("console family is absent")
    console = max(consoles, key=version)
    activators = list(folder.glob("CGC_MDL233_ToolActivate_v*.py"))
    activator = max(activators, key=version)
    return {"root": root, "console": console, "console_sha256": digest(console),
            "activator": activator, "activator_sha256": digest(activator), "tool": selected,
            "lock": lock_file, "source_sha256": digest(selected), "lock_sha256": digest(lock_file)}


# [AST-ANCHOR: ACCEL_ENV_HOOKS]
def accelerator(repo):
    folder = repo["root"] / "VeritasIntelligenceAnalytics/supportive modules"
    sys.path.insert(0, str(folder))
    try:
        import VIA_SuperAccel_Module as bridge

        result = bridge.activate(apply_limits=True)
        if not result.get("celeritas"):
            raise RuntimeError("locked accelerator did not load")
        return {"bridge": bridge.CANONICAL, "thread_budget": result["thread_budget"],
                "flags": {k: os.environ.get(k) for k in
                          ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "POLARS_MAX_THREADS")}}
    finally:
        sys.path.pop(0)


def execute(repo, python, command):
    env = dict(os.environ, **ENV_FLAGS)
    env.pop("PYTHONHOME", None)
    # Each child gets a fresh interpreter. The selected native command owns its cache.
    start = time.perf_counter()
    result = subprocess.run([str(python), "-X", "utf8", *map(str, command)], cwd=repo["root"],
                            env=env, capture_output=True, timeout=TIMEOUT)
    elapsed = round((time.perf_counter() - start) * 1000, 3)
    return {"rc": result.returncode, "ms": elapsed,
            "stdout": result.stdout.decode("utf-8", errors="replace"),
            "stderr_bytes": len(result.stderr), "stdout_bytes": len(result.stdout),
            "stderr_tail": result.stderr.decode("utf-8", errors="replace")[-1600:] if result.returncode else ""}


def gate(repo, python):
    measured = execute(repo, python, [repo["console"], "token", "--json"])
    payload = json.loads(measured.pop("stdout"))
    semantic = {key: payload.get(key) for key in ("activated", "tools", "missing", "pinned")}
    if measured["rc"] or payload.get("missing") != []:
        raise ValueError("token gate failed")
    if not all(payload.get("activated", {}).get(k) is True for k in ("token", "nlp")):
        raise ValueError("token families did not activate")
    if not all(payload.get("tools", {}).get(k) is True for k in ("read", "slice", "digest", "pack", "etag", "brief")):
        raise ValueError("token gate did not pass all six checks")
    # Pinned paths are repository-relative. Timing/cached state are measured separately.
    measured["semantic"] = semantic
    measured["smoke_cached"] = payload.get("smoke", {}).get("cached")
    return measured


def distribution(samples):
    ordered = sorted(samples)
    return {"n": len(samples), "p50_ms": round(statistics.median(samples), 3),
            "p95_ms": ordered[max(0, math.ceil(len(samples) * .95) - 1)],
            "max_ms": max(samples)}


def benchmark(repos, python, samples):
    expected = None
    cold = {}
    rows = {key: [] for key in repos}
    for label, repo in repos.items():
        cold[label] = gate(repo, python)
        expected = cold[label]["semantic"] if expected is None else expected
        if cold[label]["semantic"] != expected:
            raise ValueError("baseline/candidate token semantics differ")
    for pair in range(samples):
        for label in (list(repos) if pair % 2 == 0 else list(reversed(repos))):
            measured = gate(repos[label], python)
            if measured["semantic"] != expected:
                raise ValueError("token semantics changed during benchmark")
            measured.pop("semantic")
            rows[label].append(measured)
        if (pair + 1) % 5 == 0:
            sys.stderr.write(f"[token-stress] {pair + 1}/{samples} pairs\n")
    return {"warmup": cold, "samples": rows,
            "distribution": {key: distribution([r["ms"] for r in values]) for key, values in rows.items()}}


def conditional_reads(repo, python, work, calls, workers):
    with tempfile.TemporaryDirectory(prefix="native-read-", dir=work) as directory:
        fixture = Path(directory) / "token_fixture.py"
        fixture.write_text(FIXTURE, encoding="utf-8")
        initial = execute(repo, python, [repo["tool"], "read", fixture])
        matches = ETAG_PATTERN.findall(initial["stdout"])
        if initial["rc"] or not matches:
            raise ValueError("native read did not return a request ETag")
        etag = matches[-1]
        def conditional(_):
            result = execute(repo, python, [repo["tool"], "read", fixture, "--if-etag", etag])
            return {key: result[key] for key in ("rc", "ms", "stdout_bytes")} | {
                "hit": CACHE_MARKER in result["stdout"]}
        with ThreadPoolExecutor(max_workers=workers) as pool:
            reads = list(pool.map(conditional, range(calls)))
        stamp = fixture.stat()
        fixture.write_text(FIXTURE.replace("return 1", "return 2"), encoding="utf-8")
        os.utime(fixture, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        changed = execute(repo, python, [repo["tool"], "read", fixture, "--if-etag", etag])
        parameters_fixture = Path(directory) / "parameters.json"
        parameters_fixture.write_text('{"tree":{"child":{"leaf":1}}}', encoding="utf-8")
        parameters_initial = execute(repo, python, [repo["tool"], "read", parameters_fixture])
        parameters_matches = ETAG_PATTERN.findall(parameters_initial["stdout"])
        if parameters_initial["rc"] or not parameters_matches:
            raise ValueError("native JSON card did not return an ETag")
        parameters_etag = parameters_matches[-1]
        range_change = execute(repo, python, [repo["tool"], "read", parameters_fixture,
                                             "--depth", "3", "--if-etag", parameters_etag])
        fixture.unlink()
        missing = execute(repo, python, [repo["tool"], "read", fixture, "--if-etag", etag])
        checks = {
            "concurrent_all_rc0": all(r["rc"] == 0 for r in reads),
            "concurrent_all_304": all(r["hit"] for r in reads),
            "same_size_mtime_edit_invalidates": changed["rc"] == 0 and CACHE_MARKER not in changed["stdout"]
                and ETAG_PATTERN.findall(changed["stdout"]) != matches,
            "request_change_invalidates": range_change["rc"] == 0 and CACHE_MARKER not in range_change["stdout"]
                and ETAG_PATTERN.findall(range_change["stdout"]) != parameters_matches,
            "deleted_source_has_no_304": CACHE_MARKER not in missing["stdout"],
        }
        full_bytes = calls * initial["stdout_bytes"]
        actual_bytes = sum(r["stdout_bytes"] for r in reads)
        return {"checks": checks, "calls": calls, "workers": workers,
                "hits": sum(r["hit"] for r in reads), "samples": reads,
                "response_bytes": actual_bytes, "full_card_bytes_for_same_calls": full_bytes,
                "byte_reduction_pct": round(100 * (1 - actual_bytes / full_bytes), 2),
                "initial": initial, "changed": changed, "request_changed": range_change, "missing": missing}


def concurrent_gates(repo, python, calls, workers):
    expected = gate(repo, python)["semantic"]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        rows = list(pool.map(lambda _: gate(repo, python), range(calls)))
    ok = all(row.pop("semantic") == expected for row in rows)
    return {"calls": calls, "workers": workers, "same_semantics": ok,
            "distribution": distribution([r["ms"] for r in rows]), "samples": rows}


def retain_completed(root, current):
    groups = {state: [] for state in KEEP_COMPLETED}
    for folder in root.glob("run-*"):
        if folder.is_symlink() or not folder.is_dir() or folder == current:
            continue
        if [p.name for p in folder.iterdir()] != ["receipt.json"]:
            continue
        path = folder / "receipt.json"
        if path.is_symlink():
            continue
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if value.get("schema") == RECEIPT_SCHEMA and value.get("state") in groups:
            groups[value["state"]].append(path)
    current_value = json.loads((current / "receipt.json").read_text(encoding="utf-8"))
    groups[current_value["state"]].append(current / "receipt.json")
    for state, receipts in groups.items():
        for path in sorted(receipts, key=lambda p: p.stat().st_mtime_ns, reverse=True)[KEEP_COMPLETED[state]:]:
            if path.parent != current:
                try:
                    path.unlink()
                    path.parent.rmdir()
                except OSError as error:
                    sys.stderr.write(f"[token-stress] retention {path.name}: {type(error).__name__}\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--python", type=Path, default=Path(sys.executable))
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    parser.add_argument("--calls", type=int, default=DEFAULT_CALLS)
    parser.add_argument("--workers", type=int, default=DEFAULT_WORKERS)
    args = parser.parse_args()
    if not (1 <= args.samples <= MAX_SAMPLES and 1 <= args.calls <= MAX_CALLS and 1 <= args.workers <= 3):
        parser.error("samples 1..100, calls 1..300, workers 1..3")
    work = args.out / ("run-" + uuid.uuid4().hex)
    work.mkdir(parents=True)
    report = {"schema": RECEIPT_SCHEMA, "state": "FAILED", "scope": "native VCGC token tools; no business pipeline acceptance",
              "platform": platform.platform(), "controller_python": sys.version,
              "python": str(args.python), "parameters": vars(args) | {"out": str(work)}}
    try:
        repos = {"baseline": repository(args.repo)}
        if args.candidate:
            repos["candidate"] = repository(args.candidate)
            if repos["baseline"]["source_sha256"] != repos["candidate"]["source_sha256"]:
                raise ValueError("baseline/candidate changed the pinned token source")
            if repos["baseline"]["lock_sha256"] != repos["candidate"]["lock_sha256"]:
                raise ValueError("baseline/candidate changed the tool lock")
        report["sources"] = {k: {n: str(v) for n, v in r.items()} for k, r in repos.items()}
        identity = execute(repos["baseline"], args.python, ["-I", "-c",
            "import json,sys,platform;print(json.dumps(dict(executable=sys.executable,version=sys.version,platform=platform.platform())))"])
        if identity["rc"]:
            raise ValueError("benchmark interpreter probe failed")
        report["measured_interpreter"] = json.loads(identity["stdout"])
        report["accelerator"] = accelerator(repos["baseline"])
        report["benchmark"] = benchmark(repos, args.python, args.samples)
        selected = repos.get("candidate", repos["baseline"])
        report["conditional"] = conditional_reads(selected, args.python, work, args.calls, args.workers)
        report["parallel_gate"] = concurrent_gates(selected, args.python, args.workers * 3, args.workers)
        for repo in repos.values():
            for source, expected in (("console", "console_sha256"), ("activator", "activator_sha256"),
                                     ("tool", "source_sha256"), ("lock", "lock_sha256")):
                if digest(repo[source]) != repo[expected]:
                    raise ValueError("source changed during benchmark: " + source)
        report["state"] = "PASS" if (all(report["conditional"]["checks"].values()) and
                                   report["parallel_gate"]["same_semantics"]) else "FAILED"
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.TimeoutExpired) as error:
        report["error"] = f"{type(error).__name__}: {error}"
    finally:
        # Detailed evidence stays in the run folder. Console output remains one JSON line.
        serializable = json.loads(json.dumps(report, default=str))
        atomic_json(work / "receipt.json", serializable)
        retain_completed(args.out, work)
    summary = {"state": report["state"], "receipt": str(work / "receipt.json"),
               "timing": report.get("benchmark", {}).get("distribution"),
               "304": report.get("conditional", {}).get("hits")}
    sys.stdout.write(json.dumps(summary, ensure_ascii=False, separators=(",", ":")) + "\n")
    return 0 if report["state"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
