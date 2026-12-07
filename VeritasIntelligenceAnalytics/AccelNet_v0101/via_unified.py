"""One local runtime for resource bounds, a verified native backend and single-request JSON probes."""

from __future__ import annotations
from contextlib import closing
from functools import lru_cache
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import time
from urllib.parse import urlsplit
from via_ported import (
    chunk_list,
    dedupe_preserve_order,
    safe_get_dict,
    ensure_positive,
    safe_hasattr,
    unmojibake_deep,
    unmojibake_str,
    safe_getattr,
    ensure_type,
    ensure_nonempty,
    LRUCache,
    KPITracker,
)

__all__ = [
    "activate",
    "native",
    "adaptive_probe",
    "adaptive_probe_async",
    "fetch_json",
    "chunk_list",
    "dedupe_preserve_order",
    "safe_get_dict",
    "ensure_positive",
    "safe_hasattr",
    "unmojibake_deep",
    "unmojibake_str",
    "safe_getattr",
    "ensure_type",
    "ensure_nonempty",
    "LRUCache",
    "KPITracker",
]

from via_boot import activate

MAX_BYTES = 2 * 1024 * 1024
MAX_ENTRIES = 32
DEFAULT_STATE = (
    Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local" / "share"))
    / "VIA"
    / "AccelNet"
)
SUPPORT = Path("VeritasIntelligenceAnalytics/supportive modules")
LOCK = "VIA_ToolVersion_Lock_v0100.json"


def load_file(name: str, path: Path):
    """Load a trusted repository entry by its resolved path."""
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


@lru_cache(maxsize=1)
def native(repo: Path) -> tuple:
    """Verify both native lock records and which files the compatibility bridges actually selected."""
    repo = repo.resolve(strict=True)
    folder = repo / SUPPORT
    lock = json.loads((folder / "registry" / LOCK).read_bytes())
    paths = {}
    for name in ("accelerator", "network"):
        p = (repo / lock[name]["path"]).resolve(strict=True)
        p.relative_to(repo)
        raw = p.read_bytes()
        hashes = {
            hashlib.sha256(v).hexdigest() for v in (raw, raw.replace(b"\r\n", b"\n"))
        }
        if lock[name]["sha256"] not in hashes:
            raise ValueError("native SHA mismatch " + name)
        paths[name] = p
    bridge = load_file("VIA_SuperAccel_Module", folder / "VIA_SuperAccel_Module.py")
    status = bridge.activate(apply_limits=False)
    backend = bridge.celeritas()
    if (
        not status.get("celeritas")
        or Path(backend.__file__).resolve() != paths["accelerator"]
    ):
        raise RuntimeError("compute lock inactive")
    budget = min(activate().values())
    backend.apply_thread_limits(budget)
    net = load_file("via_verified_net", folder / "network" / "via_net_unified_v0101.py")
    if Path(net.VIA_AEGIS_PATH or "").resolve() != paths["network"]:
        raise RuntimeError("network lock inactive")
    return backend, net, {k: lock[k]["version"] for k in paths}


def validate_url(url: str):
    """Accept one explicit HTTPS URL or a literal loopback HTTP service."""
    u = urlsplit(url)
    if (
        not u.hostname
        or u.username
        or u.password
        or u.fragment
        or any(ord(c) < 33 for c in url)
    ):
        raise ValueError("invalid endpoint")
    if u.scheme != "https" and not (
        u.scheme == "http" and u.hostname in ("127.0.0.1", "::1", "localhost")
    ):
        raise ValueError("HTTPS required")
    return u


def policy(u, repo: Path | None) -> None:
    """Check the existing VIA gates before any external network or cached read."""
    if u.hostname in ("127.0.0.1", "::1", "localhost"):
        return
    if repo is None:
        raise ValueError("trusted VIA checkout required for external endpoints")
    if not native(repo)[1].gate_state().get("open"):
        raise PermissionError("VCGC network gate closed")


def decode(raw: bytes, required: str | None) -> object:
    """Verify JSON syntax, nonempty contract and required field before accepting it."""

    def pairs(items):
        mapped = {}
        for k, v in items:
            if k in mapped:
                raise ValueError("duplicate JSON key")
            mapped[k] = v
        return mapped

    def bad_constant(value):
        raise ValueError("nonfinite JSON number")

    def finite_number(token):
        import math

        number = float(token)
        if not math.isfinite(number):
            raise ValueError("nonfinite JSON number")
        return number

    value = json.loads(
        raw,
        object_pairs_hook=pairs,
        parse_constant=bad_constant,
        parse_float=finite_number,
    )
    if value in (None, "", [], {}):
        raise ValueError("empty JSON")
    if required is not None and (not isinstance(value, dict) or required not in value):
        raise ValueError("missing field " + required)
    if required is not None and value[required] in (None, "", [], {}):
        raise ValueError("empty field " + required)
    return value


def adaptive_probe(
    url: str,
    *,
    state: Path = DEFAULT_STATE,
    repo: Path | None = None,
    required: str | None = None,
    timeout: float = 8,
    transport: str = "auto",
    max_age: int = 0,
) -> tuple:
    """Fetch once or reuse an explicitly fresh response within the caller's local age cap."""
    import math
    from cache_policy import (
        MAX_FRESH_SECONDS,
        directives,
        may_store,
        fresh_until,
        retry_seconds,
        sensitive_url,
    )

    activate()
    if not 0 < timeout <= 60:
        raise ValueError("timeout outside 0..60")
    if type(max_age) is not int or not 0 <= max_age <= MAX_FRESH_SECONDS:
        raise ValueError(f"max_age outside 0..{MAX_FRESH_SECONDS}")
    if repo is None and os.environ.get("VIA_ACCEL_REPO"):
        repo = Path(os.environ["VIA_ACCEL_REPO"])
    policy(validate_url(url), repo)
    key = hashlib.sha256(url.encode()).hexdigest()
    personal = sensitive_url(url)
    state.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(state / "probe.sqlite3", timeout=10)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute(
            "CREATE TABLE IF NOT EXISTS cache(k TEXT PRIMARY KEY,etag TEXT,modified TEXT,body BLOB,next REAL,stamp REAL)"
        )
        # Keep the original six columns compatible with older readers and writers.
        db.execute(
            "CREATE TABLE IF NOT EXISTS freshness(k TEXT PRIMARY KEY REFERENCES cache(k) ON DELETE CASCADE,stamp REAL,until REAL)"
        )
        row = db.execute(
            "SELECT c.etag,c.modified,c.next,c.stamp,COALESCE(f.until,0) FROM cache c LEFT JOIN freshness f ON f.k=c.k AND f.stamp=c.stamp WHERE c.k=?",
            (key,),
        ).fetchone()
        now = time.time()
        if row and row[2] > now:
            return None, dict(
                status="COOLDOWN", requests=0, retry_after_s=math.ceil(row[2] - now)
            )
        headers = {"Accept": "application/json", "Accept-Encoding": "identity"}
        if row and not personal:
            etag, modified, _, stamp, until = row
            if max_age and stamp <= now < min(until, stamp + max_age):
                cached = db.execute(
                    "SELECT body FROM cache WHERE k=? AND stamp=?", (key, stamp)
                ).fetchone()
                if cached and cached[0] is not None:
                    return decode(cached[0], required), dict(
                        status="CACHED", requests=0, age_s=round(now - stamp, 3)
                    )
            if etag:
                headers["If-None-Match"] = etag
            if modified:
                headers["If-Modified-Since"] = modified
        from via_http import response
        from via_guard import managed_request

        started = time.time()
        with (
            managed_request(),
            response(url, headers, timeout, MAX_BYTES, transport) as res,
        ):
            received = time.time()
            code = res.status
            rules = directives(res.headers)
            retain = not personal and may_store(res.headers, rules)
            if code in (429, 503):
                delay = retry_seconds(res.headers, received)
                with db:
                    if not retain:
                        db.execute("DELETE FROM cache WHERE k=?", (key,))
                    db.execute(
                        "INSERT INTO cache VALUES(?,NULL,NULL,NULL,?,?) ON CONFLICT(k) DO UPDATE SET next=MAX(cache.next,excluded.next),stamp=excluded.stamp",
                        (key, received + delay, received),
                    )
                    trim(db)
                return None, dict(
                    status="THROTTLED",
                    http=code,
                    requests=1,
                    retry_after_s=math.ceil(delay),
                )
            until = fresh_until(res.headers, rules, started, received) if retain else 0
            if code == 304:
                cached = None
                returned_tags = res.headers.get_all("ETag", [])
                if (
                    row
                    and row[0]
                    and returned_tags
                    and (
                        len(returned_tags) != 1
                        or returned_tags[0].removeprefix("W/")
                        != row[0].removeprefix("W/")
                    )
                ):
                    with db:
                        db.execute(
                            "DELETE FROM cache WHERE k=? AND stamp=?", (key, row[3])
                        )
                    return None, dict(status="HTTP_ERROR", http=304, requests=1)
                if row and not personal and (row[0] or row[1]):
                    cached = db.execute(
                        "SELECT body FROM cache WHERE k=? AND stamp=?", (key, row[3])
                    ).fetchone()
                if not cached or cached[0] is None:
                    return None, dict(status="HTTP_ERROR", http=304, requests=1)
                # Only establish new freshness from a complete 200 response. A 304 can
                # omit Cache-Control, including a previous no-cache constraint.
                with db:
                    if not retain:
                        db.execute(
                            "DELETE FROM cache WHERE k=? AND stamp=?", (key, row[3])
                        )
                    else:
                        db.execute(
                            "DELETE FROM freshness WHERE k=? AND stamp=?", (key, row[3])
                        )
                return decode(cached[0], required), dict(
                    status="NOT_MODIFIED", http=304, requests=1
                )
            if code != 200:
                with db:
                    db.execute("DELETE FROM cache WHERE k=?", (key,))
                return None, dict(status="HTTP_ERROR", http=code, requests=1)
            # Invalidate the prior representation when the replacement is unusable.
            try:
                raw = res.read(MAX_BYTES + 1)
                if len(raw) > MAX_BYTES:
                    raise ValueError("body exceeds budget")
                value = decode(raw, required)
            except (ValueError, UnicodeError):
                with db:
                    db.execute("DELETE FROM cache WHERE k=?", (key,))
                raise
            etag = res.getheader("ETag")
            modified = res.getheader("Last-Modified")
            with db:
                if retain and (etag or modified or (max_age and until > received)):
                    db.execute(
                        "INSERT OR REPLACE INTO cache VALUES(?,?,?,?,0,?)",
                        (key, etag, modified, raw, received),
                    )
                    if until > received:
                        db.execute(
                            "INSERT OR REPLACE INTO freshness VALUES(?,?,?)",
                            (key, received, until),
                        )
                    trim(db)
                else:
                    db.execute("DELETE FROM cache WHERE k=?", (key,))
            return value, dict(status="OK", http=code, bytes=len(raw), requests=1)


def trim(db: sqlite3.Connection) -> None:
    """Bound retained rows while retaining the most recently used source responses."""
    db.execute(
        "DELETE FROM cache WHERE k IN (SELECT k FROM cache ORDER BY stamp DESC LIMIT -1 OFFSET ?)",
        (MAX_ENTRIES,),
    )


def fetch_json(url: str, **kwargs) -> object:
    """Return validated data or raise a compact, explicit fetch error."""
    value, receipt = adaptive_probe(url, **kwargs)
    if receipt["status"] not in ("OK", "NOT_MODIFIED", "CACHED"):
        raise RuntimeError(json.dumps(receipt))
    return value


async def adaptive_probe_async(url: str, **options) -> tuple:
    """Run a bounded single-endpoint probe without blocking the caller's event loop."""
    import asyncio

    return await asyncio.to_thread(adaptive_probe, url, **options)
