"""Convert explicitly approved public JSON GET sites in simple modules to the managed gateway."""

from __future__ import annotations
import ast
import io
import tokenize
from pathlib import Path
import json
from via_ast import candidate_bytes
from via_unified import validate_url


def migrate(source: Path, spec: Path, out: Path) -> dict:
    """Convert only an unshadowed requests.get(literal).json() matching the supplied endpoint registry."""
    raw = source.read_bytes()
    enc, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
    text = raw.decode(enc)
    tree = ast.parse(text)
    rows = json.loads(spec.read_text(encoding="utf-8-sig"))
    approved = {r["url"]: r.get("required") for r in rows}
    lines = text.splitlines(keepends=True)
    imports = [
        n
        for n in tree.body
        if isinstance(n, ast.Import)
        and len(n.names) == 1
        and n.names[0].name == "requests"
        and not n.names[0].asname
    ]
    if len(imports) != 1:
        raise ValueError("one standalone import requests required")
    edits = []
    covered = set()
    bindings = set()
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bindings.add(n.name)
        if isinstance(n, ast.arg):
            bindings.add(n.arg)
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            bindings.add(n.id)
        if isinstance(n, ast.alias) and n is not imports[0].names[0]:
            bindings.add(n.asname or n.name.split(".")[0])
        if isinstance(n, ast.ExceptHandler) and n.name:
            bindings.add(n.name)
        if (
            not isinstance(n, ast.Call)
            or not isinstance(n.func, ast.Attribute)
            or n.func.attr != "json"
            or n.args
            or n.keywords
        ):
            continue
        get = n.func.value
        if (
            not isinstance(get, ast.Call)
            or not isinstance(get.func, ast.Attribute)
            or get.func.attr != "get"
            or not isinstance(get.func.value, ast.Name)
            or get.func.value.id != "requests"
        ):
            continue
        if (
            len(get.args) != 1
            or not isinstance(get.args[0], ast.Constant)
            or not isinstance(get.args[0].value, str)
        ):
            continue
        url = get.args[0].value
        if url not in approved:
            continue
        validate_url(url)
        timeout = 8
        if get.keywords:
            if (
                len(get.keywords) != 1
                or get.keywords[0].arg != "timeout"
                or not isinstance(get.keywords[0].value, ast.Constant)
            ):
                continue
            timeout = get.keywords[0].value.value
            if type(timeout) not in (float, int) or not 0 < timeout <= 60:
                continue
        edits.append(
            (n, f"_via_json({url!r},required={approved[url]!r},timeout={timeout!r})")
        )
        covered.add(id(get.func.value))
    if (
        not covered
        or {"*", "requests", "_via_json"} & bindings
        or any(
            isinstance(n, ast.Name)
            and (n.id == "_via_json" or (n.id == "requests" and id(n) not in covered))
            for n in ast.walk(tree)
        )
    ):
        raise ValueError("unmatched or ambiguous network use; preserve source")
    edits.append((imports[0], "from via_unified import fetch_json as _via_json"))
    for node, replace in sorted(
        edits, key=lambda v: (v[0].lineno, v[0].col_offset), reverse=True
    ):
        if node.lineno != node.end_lineno:
            raise ValueError("multiline call requires review")
        i = node.lineno - 1
        line = lines[i].encode("utf-8")
        lines[i] = (
            line[: node.col_offset] + replace.encode() + line[node.end_col_offset :]
        ).decode()
    data = candidate_bytes("".join(lines).encode(enc), str(source))
    with out.open("xb") as f:
        f.write(data)
    return {"sites_converted": len(covered), "candidate": str(out)}
