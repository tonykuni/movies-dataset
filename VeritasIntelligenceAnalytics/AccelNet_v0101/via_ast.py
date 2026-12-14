"""Build per-file coverage evidence and produce an isolated, compile-checked candidate."""

from __future__ import annotations
import ast
import csv
import hashlib
import io
from pathlib import Path
import subprocess
import tokenize
import warnings

TRANSPORTS = {
    "requests",
    "httpx",
    "urllib.request",
    "aiohttp",
    "curl_cffi",
    "niquests",
    "http.client",
    "socket",
    "urllib3",
    "yfinance",
}
OPS = {
    "get",
    "request",
    "post",
    "put",
    "delete",
    "urlopen",
    "urlretrieve",
    "create_connection",
    "connect",
    "download",
    "history",
    "read_html",
}
BRIDGES = {"VIA_SuperAccel_Module", "VeritasCeleritas", "via_unified", "via_boot"}
NETWORK = {"via_net_unified_v0101", "VeritasAegisNexus", "via_unified"}


def analyze(raw: bytes) -> dict:
    """Count syntactic evidence without importing the inspected file."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        tree = ast.parse(raw)
    aliases = {}
    accel = False
    registered = False
    calls = []
    direct = []
    incoming = []
    for n in ast.walk(tree):
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                module = (n.module or "") if isinstance(n, ast.ImportFrom) else a.name
                full = (
                    module + "." + a.name if isinstance(n, ast.ImportFrom) else a.name
                )
                aliases[
                    a.asname
                    or (
                        a.name
                        if isinstance(n, ast.ImportFrom)
                        else a.name.split(".")[0]
                    )
                ] = (
                    full
                    if a.asname or isinstance(n, ast.ImportFrom)
                    else a.name.split(".")[0]
                )
                accel |= module in BRIDGES
                registered |= module in NETWORK
        if isinstance(n, ast.Call):
            calls.append(n)

    def name(n):
        if isinstance(n, ast.Name):
            return aliases.get(n.id, n.id)
        if isinstance(n, ast.Attribute):
            return name(n.value) + "." + n.attr
        if isinstance(n, ast.Call):
            return name(n.func)
        return ""

    for n in ast.walk(tree):
        if isinstance(n, (ast.Assign, ast.withitem, ast.AnnAssign)):
            expr = n.context_expr if isinstance(n, ast.withitem) else n.value
            targets = (
                [n.optional_vars]
                if isinstance(n, ast.withitem)
                else n.targets
                if isinstance(n, ast.Assign)
                else [n.target]
            )
            if isinstance(expr, ast.Call):
                q = name(expr.func)
                if q.rsplit(".", 1)[-1] in (
                    "ClientSession",
                    "Session",
                    "Client",
                    "AsyncClient",
                    "PoolManager",
                    "HTTPConnection",
                    "HTTPSConnection",
                    "Ticker",
                    "socket",
                ):
                    for t in targets:
                        if isinstance(t, ast.Name):
                            aliases[t.id] = q
    for n in calls:
        q = name(n.func)
        op = q.rsplit(".", 1)[-1]
        if op in OPS and any(q.startswith(t + ".") for t in TRANSPORTS):
            direct.append(n.lineno)
        if q in ("via_unified.fetch_json", "via_unified.adaptive_probe") or (
            op in {"http_json", "http_text", "http_bytes"}
            and (
                any(q.startswith(t + ".") for t in NETWORK) or q.startswith("_via_net.")
            )
        ):
            incoming.append(n.lineno)
    return dict(
        defs=sum(
            isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            for n in ast.walk(tree)
        ),
        accel_import=accel,
        accel_call=any(
            name(n.func)
            in (
                "via_unified.activate",
                "via_boot.activate",
                "VIA_SuperAccel_Module.activate",
                "VeritasCeleritas.apply_thread_limits",
            )
            for n in calls
        ),
        net_import=registered,
        net_calls=sorted(incoming),
        direct_calls=sorted(direct),
    )


def inventory(repo: Path, out: Path) -> dict:
    """Inspect every tracked Python blob at one commit, including retired versions."""

    commit = subprocess.check_output(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], text=True
    ).strip()
    names = subprocess.check_output(
        ["git", "-C", str(repo), "ls-tree", "-rz", commit]
    ).split(b"\0")
    cache = {}
    totals = dict(
        files=0,
        parsed=0,
        errors=0,
        accel_import=0,
        accel_call=0,
        net_calls=0,
        direct_calls=0,
    )
    with (
        subprocess.Popen(
            ["git", "-C", str(repo), "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
        ) as git,
        out.open("w", encoding="utf-8", newline="") as dest,
    ):
        writer = csv.writer(dest)
        writer.writerow(
            [
                "path",
                "oid",
                "defs",
                "accel_import",
                "accel_call",
                "net_import",
                "net_call_lines",
                "raw_call_lines",
                "error",
            ]
        )
        for item in filter(None, names):
            hdr, p = item.split(b"\t", 1)
            path = p.decode()
            mode, kind, oid = hdr.decode().split()
            if mode not in ("100644", "100755") or not path.lower().endswith(
                (".py", ".pyw")
            ):
                continue
            totals["files"] += 1
            if oid not in cache:
                git.stdin.write(oid.encode() + b"\n")
                git.stdin.flush()
                h = git.stdout.readline().split()
                if len(h) != 3:
                    raise IOError("unavailable source blob " + oid)
                raw = git.stdout.read(int(h[2]))
                git.stdout.read(1)
                try:
                    cache[oid] = analyze(raw)
                except (SyntaxError, ValueError, RecursionError, UnicodeError) as e:
                    cache[oid] = str(e)[:180]
            r = cache[oid]
            if isinstance(r, str):
                writer.writerow([path, oid, *[""] * 6, r])
                totals["errors"] += 1
                continue
            writer.writerow([path, oid, *r.values(), ""])
            totals["parsed"] += 1
            for k in ("accel_import", "accel_call", "net_calls", "direct_calls"):
                totals[k] += int(bool(r[k]))
        git.stdin.close()
    return dict(commit=commit, **totals)


def candidate_bytes(raw: bytes, source: str) -> bytes:
    """Create a new sibling-compatible candidate after encoding declarations and future imports."""
    enc, _ = tokenize.detect_encoding(io.BytesIO(raw).readline)
    text = raw.decode(enc)
    tree = ast.parse(text)
    lines = text.splitlines(keepends=True)
    # Insert immediately before the first executable statement, respecting decorators.
    pos = len(lines)
    for i, n in enumerate(tree.body):
        if (
            i == 0
            and isinstance(n, ast.Expr)
            and isinstance(n.value, ast.Constant)
            and isinstance(n.value.value, str)
        ) or (isinstance(n, ast.ImportFrom) and n.module == "__future__"):
            continue
        pos = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])]) - 1
        break
    marker = "import via_boot as _via_runtime"
    expected = ast.parse(marker + "\n_via_runtime.activate()").body
    first, second = map(ast.dump, expected)
    previous = any(
        isinstance(a, ast.Import)
        and isinstance(b, ast.Expr)
        and ast.dump(a) == first
        and ast.dump(b) == second
        for a, b in zip(tree.body, tree.body[1:])
    )
    if not previous:
        if any(
            (isinstance(n, ast.Name) and n.id == "_via_runtime")
            or (isinstance(n, ast.alias) and n.asname == "_via_runtime")
            for n in ast.walk(tree)
        ):
            raise ValueError("binding collision")
        if (
            tree.body
            and ast.get_docstring(tree, clean=False) is not None
            and pos < tree.body[0].end_lineno
        ):
            raise ValueError("shared module docstring line")
        nl = "\r\n" if "\r\n" in text else "\n"
        if pos and not lines[pos - 1].endswith(("\r", "\n")):
            lines[pos - 1] += nl
        lines.insert(pos, marker + nl + "_via_runtime.activate()" + nl)
    data = "".join(lines).encode(enc)
    compile(data, str(source), "exec")
    return data


def candidate(source: Path, output: Path) -> dict:
    """Emit a new isolated source file and a list of raw network sites requiring review."""
    raw = source.read_bytes()
    data = candidate_bytes(raw, str(source))
    with output.open("xb") as f:
        f.write(data)
    return dict(
        changed=data != raw,
        before=hashlib.sha256(raw).hexdigest(),
        after=hashlib.sha256(data).hexdigest(),
        net=analyze(data)["direct_calls"],
    )
