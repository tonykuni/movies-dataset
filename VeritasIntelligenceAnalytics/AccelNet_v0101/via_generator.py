"""Rebuild single-endpoint Python adapters from data-only declarations."""

from __future__ import annotations
import ast
import hashlib
import json
import os
from pathlib import Path
import tempfile
from via_unified import validate_url


def publish(path: Path, data: bytes) -> None:
    """Atomically publish a fully built file on the destination filesystem."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def generate(spec_path: Path, directory: Path) -> dict:
    """Generate content-addressed adapters, then switch a single manifest to the complete batch."""
    from keyword import iskeyword

    spec = json.loads(spec_path.read_text(encoding="utf-8-sig"))
    if not isinstance(spec, list) or not spec:
        raise ValueError("expected a nonempty list")
    manifest = {}
    built = {}
    for row in spec:
        if set(row) - {"name", "url", "required"}:
            raise ValueError("unknown endpoint field")
        name = row["name"]
        url = row["url"]
        field = row.get("required")
        if (
            not isinstance(name, str)
            or not name.isascii()
            or not name.isidentifier()
            or iskeyword(name)
            or name in manifest
        ):
            raise ValueError("invalid or duplicate endpoint")
        if field is not None and not isinstance(field, str):
            raise ValueError("required field must be a string")
        validate_url(url)
        src = (
            '"""Generated VIA single-endpoint adapter."""\nfrom via_boot import activate\nfrom via_unified import fetch_json\n'
            'activate()\n\ndef fetch(**context):\n    """Return validated JSON from the registered endpoint."""\n'
            "    return fetch_json("
            + repr(url)
            + ", required="
            + repr(field)
            + ", **context)\n"
        )
        tree = ast.parse(src)
        compile(tree, name, "exec")
        data = src.encode()
        digest = hashlib.sha256(data).hexdigest()
        manifest[name] = digest + ".py"
        built[digest + ".py"] = data
    for f, data in built.items():
        target = directory / f
        if (
            not target.exists()
            or hashlib.sha256(target.read_bytes()).digest()
            != hashlib.sha256(data).digest()
        ):
            publish(target, data)
    publish(directory / "active.json", json.dumps(manifest, sort_keys=True).encode())
    return manifest
