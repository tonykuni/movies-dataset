#!/usr/bin/env python3
"""PC accelerator operations; optional libraries load only when requested.

Importable, configured, statically referenced and actually called are distinct.
No installation, network request, GPU initialization or source mutation on import.
"""
from __future__ import annotations

VERSION = "1.0.0"
CATALOG_NAME = "VIA_PC_Libraries_v0100.json"
THREAD_KEYS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
               "NUMEXPR_NUM_THREADS", "NUMEXPR_MAX_THREADS", "POLARS_MAX_THREADS", "NUMBA_NUM_THREADS")
DEFAULT_THREADS = 2
NUMEXPR_THRESHOLD = 100_000
NUMERIC_TUNING_REPEATS = 3
MAX_HTTP_BYTES = 32 * 1024 * 1024
FORBIDDEN_MODULES = {"talib"}

import ast
import contextlib
import hashlib
import importlib
import importlib.metadata
import importlib.util
import json
import math
import os
import sys
import tempfile
import threading
import time
import types
from collections import Counter
from pathlib import Path

_MODULES = {}
_CALLS = Counter()
_ERRORS = {}
_LOCK = threading.RLock()
_NUMERIC_BACKENDS = {}


def catalog() -> list[dict]:
    return json.loads(Path(__file__).with_name(CATALOG_NAME).read_text(encoding="utf-8"))["libraries"]


def configure(threads: int | None = None) -> dict:
    """Respect the smallest parent budget and actual process CPU affinity."""
    cpu = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 1)
    limits = [cpu, int(threads or os.environ.get("VDF_ACCEL_THREADS", DEFAULT_THREADS))]
    for key in THREAD_KEYS:
        with contextlib.suppress(ValueError):
            if int(os.environ.get(key, "0")) > 0:
                limits.append(int(os.environ[key]))
    budget = max(1, min(limits))
    for key in THREAD_KEYS:
        os.environ[key] = str(budget)
    return {"initialized": True, "threads": budget, "cpu_available": cpu,
            "mode": "pc-bounded", "version": VERSION}


def module(name: str):
    if name.split(".")[0] in FORBIDDEN_MODULES:
        raise ImportError("TA-Lib is forbidden")
    with _LOCK:
        if name not in _MODULES:
            try:
                _MODULES[name] = importlib.import_module(name)
            except Exception as exc:
                _ERRORS[name] = type(exc).__name__ + ": " + str(exc)[:240]
                raise
        return _MODULES[name]


def library_call(name: str, attribute: str, *args, **kwargs):
    """Invoke a catalogued library API and record a successful real call.

    This is an explicit caller-selected API, not an automatic workload/router.
    """
    if name not in {row["module"] for row in catalog()}:
        raise ValueError("module is not in the audited catalog: " + name)
    obj = module(name)
    for part in attribute.split("."):
        if not part or part.startswith("_"):
            raise ValueError("only public attributes may be called")
        obj = getattr(obj, part)
    result = obj(*args, **kwargs)
    with _LOCK:
        _CALLS[name + ":" + attribute] += 1
    return result


def evidence() -> dict:
    with _LOCK:
        return {"calls": dict(_CALLS), "loaded": sorted(_MODULES), "errors": dict(_ERRORS)}


def library_status(probe: bool = False) -> dict:
    """One canonical denominator; a found spec is UNPROBED, never IMPORT_OK."""
    rows = []
    for entry in catalog():
        name = entry["module"]
        applicable = not ((entry["platform"] == "Windows" and os.name != "nt") or (entry["platform"] == "non-Windows" and os.name == "nt"))
        try:
            discovered = importlib.util.find_spec(name) is not None if applicable else False
        except (ImportError, ValueError, AttributeError):
            discovered = False
        state = "PLATFORM_NA" if not applicable else "MISSING" if not discovered else "UNPROBED"
        if applicable:
            if probe and discovered:
                with contextlib.suppress(Exception):
                    module(name)
            loaded = _MODULES.get(name) or sys.modules.get(name)
            if isinstance(loaded, types.ModuleType):
                state = "IMPORT_OK"
            elif name in _ERRORS:
                state = "IMPORT_ERROR"
        rows.append({"module": name, "state": state, "probe_calls": sum(v for k, v in _CALLS.items() if k.startswith(name + ":"))})
    return {"total": len(rows), "counts": dict(Counter(r["state"] for r in rows)), "rows": rows,
            "meaning": "UNPROBED means discoverable, not verified importable; probes are not live business use."}


def json_loads(data):
    try:
        return library_call("orjson", "loads", data)
    except ImportError:
        _CALLS["stdlib:json.loads"] += 1
        return json.loads(data)


def json_dumps(data) -> bytes:
    try:
        return library_call("orjson", "dumps", data)
    except ImportError:
        _CALLS["stdlib:json.dumps"] += 1
        return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def compress(data: bytes, codec: str = "zstandard") -> bytes:
    if codec == "zstandard":
        c = library_call(codec, "ZstdCompressor", level=3)
        out = c.compress(data)
    elif codec == "lz4.frame":
        module("lz4.frame")
        out = library_call("lz4", "frame.compress", data)
    elif codec == "brotli":
        out = library_call(codec, "compress", data)
    else:
        raise ValueError("unsupported codec")
    _CALLS[codec + ":compress"] += 1
    return out


def decompress(data: bytes, codec: str = "zstandard") -> bytes:
    if codec == "zstandard":
        d = library_call(codec, "ZstdDecompressor")
        out = d.decompress(data)
    elif codec == "lz4.frame":
        module("lz4.frame")
        out = library_call("lz4", "frame.decompress", data)
    elif codec == "brotli":
        out = library_call(codec, "decompress", data)
    else:
        raise ValueError("unsupported codec")
    _CALLS[codec + ":decompress"] += 1
    return out


def digest(data: bytes, algorithm: str = "xxhash") -> str:
    if algorithm == "xxhash":
        return library_call("xxhash", "xxh3_128_hexdigest", data)
    if algorithm == "blake3":
        return library_call("blake3", "blake3", data).hexdigest()
    raise ValueError("integrity locks must use hashlib.sha256, not this fast digest")


def numeric(values, expression: str = "a * a + 2 * a"):
    """Bounded vector work; never evaluates arbitrary user expressions."""
    if expression != "a * a + 2 * a":
        raise ValueError("unsupported numeric expression")
    if isinstance(values, range):
        a = library_call("numpy", "arange", values.start, values.stop, values.step, dtype="float64")
    else:
        a = library_call("numpy", "asarray", values, dtype="float64")
    if a.size >= NUMEXPR_THRESHOLD:
        try:
            bucket = a.size.bit_length()
            if bucket not in _NUMERIC_BACKENDS:
                numpy_result = a * a + 2 * a
                fast = library_call("numexpr", "evaluate", expression, local_dict={"a": a})
                if not module("numpy").array_equal(numpy_result, fast, equal_nan=True):
                    raise ValueError("numeric backend disagrees with NumPy")
                timings = {"numpy": [], "numexpr": []}
                for _ in range(NUMERIC_TUNING_REPEATS):
                    start = time.perf_counter(); a * a + 2 * a
                    timings["numpy"].append(time.perf_counter() - start)
                    start = time.perf_counter(); module("numexpr").evaluate(expression, local_dict={"a": a})
                    timings["numexpr"].append(time.perf_counter() - start)
                _NUMERIC_BACKENDS[bucket] = min(timings, key=lambda k: min(timings[k]))
            if _NUMERIC_BACKENDS[bucket] == "numexpr":
                return library_call("numexpr", "evaluate", expression, local_dict={"a": a})
        except ImportError:
            pass
    _CALLS["numpy:vector_arithmetic"] += 1
    return a * a + 2 * a


def parallel_map(func, items, *, workers: int | None = None, **kwargs):
    """Preserve order and duplicates; reject unknown legacy options explicitly."""
    from concurrent.futures import ThreadPoolExecutor
    allowed = {"dedupe", "mode", "max_workers", "backend", "chunk_size", "chunksize"}
    if set(kwargs) - allowed:
        raise TypeError("unsupported map options: " + str(sorted(set(kwargs) - allowed)))
    if kwargs.get("dedupe"):
        raise ValueError("VDF map preserves duplicates; deduplicate by business keys explicitly")
    budget = configure()["threads"]
    workers = max(1, min(int(workers or kwargs.get("max_workers") or budget), budget))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        result = list(pool.map(func, items))
    _CALLS["stdlib:ThreadPoolExecutor.map"] += 1
    return result


def http_json(url: str, params=None, headers=None, timeout: int = 30, retries: int = 2) -> dict:
    """VDF envelope, strict JSON bytes, TLS verification; no consent auto-setting."""
    if any(os.environ.get(k) != "YES" for k in ("VIA_NET_CONSENT", "VIA_SCRAPE_CONSENT")):
        return {"state": "DENY", "data": [], "via": "gate"}
    if not url.lower().startswith("https://"):
        return {"state": "FAIL", "data": [], "via": "https-required"}
    error = ""
    for attempt in range(max(1, min(int(retries), 5))):
        try:
            with module("httpx").Client(verify=True, timeout=timeout, follow_redirects=True,
                                         headers=headers or {"User-Agent": "VIA-VDF-PC/1.0"}) as client:
                with client.stream("GET", url, params=params) as response:
                    response.raise_for_status()
                    chunks, size = [], 0
                    for part in response.iter_bytes():
                        size += len(part)
                        if size > MAX_HTTP_BYTES:
                            raise ValueError("response exceeds configured byte limit")
                        chunks.append(part)
            raw = b"".join(chunks)
            # stdlib JSON bytes recognizes BOM / UTF-8 / UTF-16 / UTF-32 strictly.
            data = json.loads(raw)
            _CALLS["httpx:Client.stream"] += 1
            return {"state": "EMPTY" if data in ([], {}) else "OK", "data": data,
                    "via": "httpx+strict-json-bytes", "attempts": attempt + 1}
        except Exception as exc:
            error = type(exc).__name__ + ": " + str(exc)[:160]
            if attempt + 1 < retries:
                time.sleep(min(0.2 * 2 ** attempt, 2))
    return {"state": "FAIL", "data": [], "via": "httpx", "note": error}


def columnar_roundtrip(rows: list[dict], destination: str | Path) -> dict:
    """One frame, Parquet + UTF-8 BOM CSV, verify both before atomic publish."""
    dest = Path(destination)
    dest.mkdir(parents=True, exist_ok=True)
    frame = library_call("polars", "DataFrame", rows)
    with tempfile.TemporaryDirectory(prefix=".vdf-", dir=dest) as folder:
        pq, csv = Path(folder) / "data.parquet", Path(folder) / "data.csv"
        frame.write_parquet(pq, compression="zstd", statistics=True)
        frame.write_csv(csv, include_bom=True)
        back = library_call("polars", "read_parquet", pq)
        if not back.equals(frame):
            raise ValueError("Parquet roundtrip mismatch")
        other = library_call("polars", "read_csv", csv, schema_overrides=frame.schema)
        if not other.equals(frame):
            raise ValueError("CSV roundtrip mismatch")
        os.replace(pq, dest / "data.parquet")
        os.replace(csv, dest / "data.csv")
    _CALLS["polars:write_parquet+write_csv"] += 1
    return {"rows": frame.height, "parquet": str(dest / "data.parquet"), "csv": str(dest / "data.csv")}


def static_usage(root: Path) -> dict:
    """AST references and call sites; these are potential use, never runtime proof."""
    libraries = {r["module"].split(".")[0] for r in catalog()}
    found = {k: [] for k in libraries}
    functions = []
    for path in sorted([*root.joinpath("engine").rglob("*.py"), *root.joinpath("tools").glob("*.py")]):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8-sig"))
        except (SyntaxError, UnicodeError):
            continue
        aliases = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    aliases[a.asname or a.name.split(".")[0]] = a.name.split(".")[0]
            elif isinstance(node, ast.ImportFrom) and node.module:
                for a in node.names:
                    aliases[a.asname or a.name] = node.module.split(".")[0]
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                value = node.value
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id in ("_si", "module") and value.args and isinstance(value.args[0], ast.Constant):
                    for target in targets:
                        if isinstance(target, ast.Name):
                            aliases[target.id] = str(value.args[0].value).split(".")[0]
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append({"file": str(path.relative_to(root)), "name": node.name, "line": node.lineno})
            if isinstance(node, ast.Call):
                target = node.func
                while isinstance(target, ast.Attribute):
                    target = target.value
                key = aliases.get(target.id) if isinstance(target, ast.Name) else None
                if isinstance(node.func, ast.Name) and node.func.id == "library_call" and node.args and isinstance(node.args[0], ast.Constant):
                    key = str(node.args[0].value).split(".")[0]
                if key in found:
                    found[key].append({"file": str(path.relative_to(root)), "line": node.lineno,
                                       "call": ast.unparse(node.func)})
    return {"libraries": found, "functions": functions}
