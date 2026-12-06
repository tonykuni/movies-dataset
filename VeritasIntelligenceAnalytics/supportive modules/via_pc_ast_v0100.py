#!/usr/bin/env python3
"""[VIA:ACCEL-BRIDGE] Hash-checked AST adapters for immutable VIA sources."""
from __future__ import annotations

VERSION = "v0100"
PATH_OPERATION = "relative_to"

import ast
import hashlib
from pathlib import Path


class CanonicalPaths(ast.NodeTransformer):
    """Serialize relative paths identically on Windows and POSIX."""

    def __init__(self):
        self.changed = 0

    def visit_Call(self, node):
        node = self.generic_visit(node)
        if (isinstance(node.func, ast.Name) and node.func.id == "str"
                and len(node.args) == 1 and not node.keywords
                and isinstance(node.args[0], ast.Call)
                and isinstance(node.args[0].func, ast.Attribute)
                and node.args[0].func.attr == PATH_OPERATION):
            replacement = ast.Call(func=ast.Attribute(value=node.args[0], attr="as_posix", ctx=ast.Load()), args=[], keywords=[])
            self.changed += 1
            return ast.copy_location(replacement, node)
        return node


def execute_source(module, expected_sha256: str, *, paths: bool = True, bodies: dict | None = None, injected: dict | None = None) -> dict:
    """Execute verified source with explicit adapters; never rewrite the file."""
    path = Path(module.__file__)
    raw = path.read_bytes()
    hashes = {hashlib.sha256(raw).hexdigest(), hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()}
    if expected_sha256 not in hashes:
        raise ValueError("AST source hash mismatch: " + path.name)
    tree = ast.parse(raw.decode("utf-8-sig"), filename=str(path))
    normalizer = CanonicalPaths()
    if paths:
        tree = normalizer.visit(tree)
    replacements = {}
    for name, source in (bodies or {}).items():
        matches = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
        if len(matches) != 1:
            raise ValueError("AST adapter requires one definition: " + name)
        replacement = ast.parse(source).body[0]
        matches[0].body = replacement.body
        replacements[name] = 1
    ast.fix_missing_locations(tree)
    module.__dict__.update(injected or {})
    record = {"adapter": VERSION, "source": str(path), "source_sha256": expected_sha256,
              "canonical_paths": normalizer.changed, "bounded_bootstrap": replacements}
    module.__dict__["_VDF_PC_AST"] = record
    exec(compile(tree, str(path), "exec", dont_inherit=True), module.__dict__)
    return record
