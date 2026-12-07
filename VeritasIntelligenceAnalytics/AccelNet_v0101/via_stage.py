"""Stage immutable candidate bytes per unique Git blob in a ZIP, without touching a checkout."""

from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import warnings
import zipfile
from via_ast import candidate_bytes


def stage(repo: Path, out: Path) -> dict:
    """Compile every candidate and record original Git and SHA evidence even when parsing fails."""
    rev = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    if out.exists():
        raise FileExistsError(out)
    tree = subprocess.check_output(
        ["git", "-C", str(repo), "ls-tree", "-rz", rev]
    ).split(b"\0")
    rows = []
    memo = {}
    fail = 0
    with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        with (
            zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as z,
            subprocess.Popen(
                ["git", "-C", str(repo), "cat-file", "--batch"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            ) as git,
        ):
            for item in filter(None, tree):
                hdr, name = item.split(b"\t", 1)
                mode, kind, oid = hdr.decode().split()
                name = name.decode()
                if mode not in ("100644", "100755") or not name.lower().endswith(
                    (".py", ".pyw")
                ):
                    continue
                if oid not in memo:
                    git.stdin.write(oid.encode() + b"\n")
                    git.stdin.flush()
                    h = git.stdout.readline().split()
                    if len(h) != 3:
                        raise IOError("missing blob")
                    raw = git.stdout.read(int(h[2]))
                    git.stdout.read(1)
                    try:
                        with warnings.catch_warnings():
                            warnings.simplefilter("ignore", SyntaxWarning)
                            data = candidate_bytes(raw, name)
                        # Keep a compact exact insertion recipe instead of redistributing each entire source.
                        before = raw.splitlines(keepends=True)
                        after = data.splitlines(keepends=True)
                        i = 0
                        while (
                            i < len(before) and i < len(after) and before[i] == after[i]
                        ):
                            i += 1
                        j = 0
                        while (
                            j < len(before) - i
                            and j < len(after) - i
                            and before[~j] == after[~j]
                        ):
                            j += 1
                        import base64

                        fragment = b"".join(after[i : len(after) - j])
                        assert (
                            b"".join(before[:i])
                            + fragment
                            + b"".join(before[len(before) - j :])
                            == data
                        )
                        memo[oid] = dict(
                            before=hashlib.sha256(raw).hexdigest(),
                            after=hashlib.sha256(data).hexdigest(),
                            line_index=i,
                            remove_lines=len(before) - j - i,
                            insert_b64=base64.b64encode(fragment).decode(),
                        )
                    except (SyntaxError, ValueError, UnicodeError, RecursionError) as e:
                        memo[oid] = dict(error=str(e)[:200])
                rows.append((name, oid))
                fail += int("error" in memo[oid])
            git.stdin.close()
            summary = dict(
                commit=rev, files=len(rows), compiled=len(rows) - fail, blocked=fail
            )
            z.writestr(
                "plan.json",
                json.dumps(
                    dict(summary=summary, paths=dict(rows), changes=memo),
                    ensure_ascii=True,
                ),
            )
        os.link(path, out)
        return summary
    finally:
        path.unlink(missing_ok=True)


def materialize(plan: Path, repo: Path, name: str, out: Path) -> dict:
    """Rebuild a single selected candidate only when local bytes exactly match the plan."""
    import base64

    with zipfile.ZipFile(plan) as z:
        m = json.loads(z.read("plan.json"))
    r = m["changes"][m["paths"][name]]
    if "error" in r:
        raise ValueError(r["error"])
    p = (repo / name).resolve()
    p.relative_to(repo.resolve())
    raw = p.read_bytes()
    if hashlib.sha256(raw).hexdigest() != r["before"]:
        raise ValueError("source differs from plan")
    lines = raw.splitlines(keepends=True)
    i = r["line_index"]
    data = (
        b"".join(lines[:i])
        + base64.b64decode(r["insert_b64"])
        + b"".join(lines[i + r["remove_lines"] :])
    )
    if hashlib.sha256(data).hexdigest() != r["after"]:
        raise ValueError("candidate hash mismatch")
    compile(data, name, "exec")
    with out.open("xb") as f:
        f.write(data)
    return {"path": name, "sha256": r["after"]}
