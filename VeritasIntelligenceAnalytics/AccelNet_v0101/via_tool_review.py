"""Local Graphify, Agent-Mem, OmniRoute and Ponytail review of the packaged engine."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
GRAPH_BUDGET = 280
MEMORY_MODEL = "via-lexical-blake2b-v1"


def graph_query(query: str, graph: Path) -> str:
    """Return only the local neighbourhood of one code query."""
    exe = shutil.which("graphify") or shutil.which(
        "graphify", path=str(Path(sys.executable).parent)
    )
    if not exe:
        raise FileNotFoundError("graphify executable")
    result = subprocess.run(
        [exe, "query", query, "--graph", str(graph), "--budget", str(GRAPH_BUDGET)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=45,
    )
    if result.returncode or not result.stdout.strip():
        raise RuntimeError("graphify query failed or returned no output")
    return result.stdout.strip()[:2400]


def lexical_vector(text: str) -> list[float]:
    """Represent words and CJK characters locally for the offline hybrid index."""
    vector = [0.0] * 256
    for word in re.findall(r"[A-Za-z0-9_]+|[\u3400-\u9fff]", text.lower()):
        digest = hashlib.blake2b(word.encode(), digest_size=2).digest()
        vector[int.from_bytes(digest, "big") % len(vector)] += 1
    return vector


def lessons(query: str, state: Path) -> list[str]:
    """Persist the three compact lessons and retrieve at most two by hybrid search."""
    from memsearch.chunker import chunk_markdown
    from memsearch.core import _records_for_chunks
    from memsearch.store import MilvusStore

    state.mkdir(parents=True, exist_ok=True)
    source = BASE / "memory" / "lessons.md"
    raw = source.read_bytes()
    collection = "via_lessons_" + hashlib.sha256(raw).hexdigest()[:12]
    with MilvusStore(
        str(state / "agent-mem.db"),
        collection=collection,
        dimension=256,
        _create_if_missing=True,
    ) as db:
        chunks = []
        for i, line in enumerate(raw.decode("utf-8").splitlines()):
            if line.strip():
                chunks.extend(chunk_markdown(line, source=f"vcgc/lessons/{i}"))
        records = _records_for_chunks(
            chunks, [lexical_vector(c.content) for c in chunks], MEMORY_MODEL
        )
        db.upsert(records)
        hits = db.search(lexical_vector(query), query_text=query, top_k=2)
        if not hits:
            raise RuntimeError("empty lesson search")
        return [row["content"] for row in hits]


def omniroute(port: int) -> dict:
    """Check a local router and, with an existing session password, test RTK."""
    if not 1 <= port <= 65535:
        raise ValueError("invalid local router port")
    cookies = {}

    def call(method: str, path: str, body: dict | None = None) -> tuple:
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=7)
        try:
            headers = {
                "Content-Type": "application/json",
                "Cookie": "; ".join(f"{k}={v}" for k, v in cookies.items()),
            }
            conn.request(
                method, path, json.dumps(body) if body is not None else None, headers
            )
            res = conn.getresponse()
            for key, value in res.getheaders():
                if key.lower() == "set-cookie":
                    k, _, v = value.split(";", 1)[0].partition("=")
                    cookies[k] = v
            data = res.read(128001)
            if res.status != 200 or len(data) > 128000:
                raise RuntimeError(f"OmniRoute HTTP {res.status}")
            return res.status, json.loads(data)
        finally:
            conn.close()

    status, _ = call("GET", "/api/health")
    password = os.environ.get("VIA_OMNI_PASSWORD")
    if password:
        call("POST", "/api/auth/login", {"password": password})
    call("GET", "/api/context/caveman/config")
    call("GET", "/api/context/rtk/config")
    _, sample = call(
        "POST",
        "/api/context/rtk/test",
        {
            "command": "pytest -v",
            "text": "test_a.py::test_cache PASSED\n" * 40 + "1 failed, 40 passed",
        },
    )
    if not sample.get("compressed") or "1 failed" not in sample.get("text", ""):
        raise RuntimeError("RTK test did not preserve failure count")
    return {
        "health": status,
        "caveman_config": True,
        "rtk_before": sample["originalTokens"],
        "rtk_after": sample["compressedTokens"],
        "summary": sample["text"],
    }


def review(query: str, state: Path, port: int) -> dict:
    """Report each integration independently so missing tools stay visible."""
    if not query.strip() or len(query) > 250:
        raise ValueError("query must be 1..250 characters")
    policy = BASE / "memory" / "lessons.md"
    result = {
        "Ponytail": {
            "mode": "local policy",
            "decision": policy.read_text(encoding="utf-8").splitlines()[-1],
        }
    }
    for name, action in (
        ("Graphify", lambda: graph_query(query, BASE / "graphify-out" / "graph.json")),
        ("Agent-Mem", lambda: lessons(query, state)),
        ("OmniRoute", lambda: omniroute(port)),
    ):
        try:
            result[name] = {"status": "OK", "detail": action()}
        except Exception as exc:
            result[name] = {
                "status": "UNAVAILABLE",
                "type": type(exc).__name__,
                "reason": str(exc)[:160],
            }
    return result
