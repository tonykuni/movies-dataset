#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_SystemMCP v0100 — 三系統各自一支唯讀 MCP(VCGC · VDF · VRN),放在分家夾的上一層一份設定。

操作員 2026-12-11:「…\\VeritasIntelligenceAnalytics\\03_VRN mcp to above vrn vcgc vdf」
→ 定案:上層(分家根 …\\VeritasIntelligenceAnalytics\\)一份 `.mcp.json`,登三支 MCP:
  via-vcgc → 01_VCGC · via-vdf → 02_VDF · via-vrn → 03_VRN;每支只讀自己的夾,互不跨讀;給本機 Claude Code 用。

系統獨立:本檔只用標準函式庫,不匯入任何 CGC_* / VDF_* / VRN_* 模組;VCGC 升級或壞掉,VDF / VRN 的 MCP 照常。
本檔本身放 00_Shared(共用工具);三支 MCP 是同一個檔、三個行程,各帶 --system 與 --root。

MCP 工具(全部唯讀 · 零網路 · 零寫入):
  sys_info  這個系統夾的總覽:各副檔名檔數 · 有版號的家族數 · 最近改的 10 檔
  find      檔名找檔(子字串或 glob),最多 100 筆,附行數與大小
  card      骨架卡:.py 定義樹(行號 · 簽章 · 首行說明)與 AST 錯誤 · .ps1 函式 · .json 兩層鍵 · .jsonl 欄位次數 · .md 標題;附 etag
  slice     只取一段:.py 給定義名(Class.method)· 任何文字檔給起訖行(一次最多 200 行)
  tails     家族版本鏈:列出同一家族所有版號與尾版
資料邊界:只收 .py .ps1 .psm1 .json .jsonl .md .yaml .yml .toml .cmd(不收 .txt:擷取 / OCR 文字多半落成 .txt);
VIA_Reports · via_database · 資料 / 收件 / 研報 / 擷取與 OCR 產物(staging · ocr_out · docx_struct …)· 輸出 / 日誌 / 快取夾,
與 .parquet .duckdb .csv .pdf 等一律拒絕;.jsonl 只給欄位結構、不給原列(能離開本機的只有程式碼結構與 schema)。
stdout 只給 MCP 協定;診斷一律走 stderr。

用法:
  python VIA_SystemMCP_v0100.py serve --system VRN --root <03_VRN 夾>          (Claude Code 經 .mcp.json 叫,不用手打)
  python VIA_SystemMCP_v0100.py install [--split-root <夾>] [--apply]          乾跑印出要寫的 .mcp.json;--apply 才寫
  python VIA_SystemMCP_v0100.py call --system VRN --root <夾> <工具> '<JSON 參數>'   不經 MCP 直接試一個工具
  python VIA_SystemMCP_v0100.py --selftest
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(graceful;執行時載得到才算;stdout 留給 MCP) =====
try:
    import contextlib as _sa_ctx
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_p = _sa_Path(__file__).resolve()
    while _sa_p.parent != _sa_p:
        if (_sa_p / "supportive modules" / "VIA_SuperAccel_Module.py").exists():
            _sa_sys.path.insert(0, str(_sa_p / "supportive modules"))
            break
        _sa_p = _sa_p.parent
    with _sa_ctx.redirect_stdout(_sa_sys.stderr):
        import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import argparse
import ast
import fnmatch
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

TAG = "[VIA_SystemMCP v0100]"
VERSION = "v0100"
PROTOCOL = "2025-06-18"
SYSTEMS = {"VCGC": "01_VCGC", "VDF": "02_VDF", "VRN": "03_VRN"}
ALLOW_EXT = {".py", ".ps1", ".psm1", ".json", ".jsonl", ".md", ".yaml", ".yml", ".toml", ".cmd"}
# 資料邊界:研報原文、擷取 / OCR / 解析產物、收件、輸出、日誌、快取夾一律不讀(Codex #908:VRN staging/ocr_out/docx_struct)
DENY_DIRS = {"via_reports", "via_database", "__pycache__", ".git", "node_modules",
             "data", "_data", "raw", "inbox", "_inbox", "intake", "documents", "embedded_sources",
             "staging", "ocr_out", "docx_struct", "extracted", "extract", "corpus", "research",
             "output", "outputs", "out", "output_hub", "reports", "logs", "log", "_vdf_logs",
             "cache", "_cache", "tmp", "temp", "研報", "收件", "報告"}
NO_RAW_SLICE = {".jsonl"}   # 帳 / 列資料只給 card 的欄位結構,不給原列
# .json 原文只給「核准的設定 / 冊」:在這些夾底下,或檔名是工具設定;其餘 .json 只給 card 的鍵結構(Codex #908:VDF 財報資料 .json)
RAW_JSON_DIRS = {"registry", "ssot", "config", "configs", "schema", "schemas", "contracts", "policy", "_registry"}
RAW_JSON_NAMES = {"package.json", "tsconfig.json", ".mcp.json", "settings.json", "pyproject.json"}


def raw_json_ok(root: Path, p: Path) -> bool:
    parts = [x.lower() for x in p.relative_to(root).parts[:-1]]
    return p.name.lower() in RAW_JSON_NAMES or any(x in RAW_JSON_DIRS for x in parts)
MAX_BYTES = 4 * 1024 * 1024
MAX_SLICE = 200
MAX_FIND = 100
VER_RX = re.compile(r"^(?P<fam>.+?)[-_]v(?P<ver>\d{4})(?P<ext>(?:\.[A-Za-z0-9]+)+)$")
SELF_REL = Path("00_Shared") / "supportive modules" / "registry"


def log(msg: str) -> None:
    print(f"{TAG} {msg}", file=sys.stderr, flush=True)


# ---------------------------------------------------------------- 邊界
class Denied(Exception):
    pass


def resolve_in(root: Path, rel: str) -> Path:
    """rel 只能落在 root 之內、不在禁區、副檔名在白名單。"""
    if not rel or not isinstance(rel, str):
        raise Denied("path 必填")
    p = (root / rel.replace("\\", "/")).resolve()
    try:
        inner = p.relative_to(root)
    except ValueError:
        raise Denied(f"不在本系統夾內:{rel}") from None
    for part in inner.parts[:-1]:
        if part.lower() in DENY_DIRS:
            raise Denied(f"禁區夾:{part}")
    if p.is_file() and p.suffix.lower() not in ALLOW_EXT:
        raise Denied(f"只收程式碼與冊(不收 {p.suffix or '無副檔名'})")
    return p


def walk(root: Path):
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d.lower() not in DENY_DIRS and not d.startswith("."))
        for fn in sorted(fns):
            p = Path(dp) / fn
            if p.suffix.lower() in ALLOW_EXT:
                yield p


def rel_of(root: Path, p: Path) -> str:
    return p.relative_to(root).as_posix()


def read_text(p: Path) -> str:
    if p.stat().st_size > MAX_BYTES:
        raise Denied(f"檔太大(> {MAX_BYTES // 1048576} MB),請用 slice 的起訖行")
    return p.read_bytes().decode("utf-8-sig", errors="replace").replace("\r\n", "\n")


def etag(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- 工具本體
def t_sys_info(sysname: str, root: Path, args: dict) -> dict:
    ext, fams, files = {}, set(), []
    for p in walk(root):
        e = p.suffix.lower()
        ext[e] = ext.get(e, 0) + 1
        m = VER_RX.match(p.name)
        if m:
            fams.add((p.parent.as_posix(), m.group("fam")))
        files.append(p)
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return {"system": sysname, "root": root.name, "files": len(files), "by_ext": dict(sorted(ext.items())),
            "families": len(fams),
            "recent": [{"path": rel_of(root, p), "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(p.stat().st_mtime))}
                       for p in files[:10]]}


def t_find(sysname: str, root: Path, args: dict) -> dict:
    q = str(args.get("query") or "").strip()
    if not q:
        raise Denied("query 必填(檔名子字串或 glob,例 VRN_SystemManager_v*.py)")
    glob = any(c in q for c in "*?[")
    hits, total = [], 0
    for p in walk(root):
        ok = fnmatch.fnmatch(p.name.lower(), q.lower()) if glob else q.lower() in p.name.lower()
        if ok:
            total += 1
            if len(hits) < MAX_FIND:
                hits.append({"path": rel_of(root, p), "bytes": p.stat().st_size})
    return {"system": sysname, "query": q, "total": total, "shown": len(hits), "hits": hits}


def _sig(node) -> str:
    a = node.args
    names = [x.arg for x in a.posonlyargs + a.args]
    if a.vararg:
        names.append("*" + a.vararg.arg)
    names += [x.arg for x in a.kwonlyargs]
    if a.kwarg:
        names.append("**" + a.kwarg.arg)
    return "(" + ", ".join(names) + ")"


def card_py(text: str) -> dict:
    try:
        tree = ast.parse(text)
    except SyntaxError as e:
        return {"kind": "py", "error": f"SyntaxError L{e.lineno}: {e.msg}"}
    imports, defs = set(), []

    def visit(body, depth, prefix):
        for n in body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                doc = (ast.get_docstring(n) or "").strip().splitlines()
                row = {"L": f"{n.lineno}-{getattr(n, 'end_lineno', n.lineno)}", "name": prefix + n.name,
                       "kind": "class" if isinstance(n, ast.ClassDef) else "def"}
                if not isinstance(n, ast.ClassDef):
                    row["sig"] = _sig(n)
                if doc:
                    row["doc"] = doc[0][:120]
                defs.append(row)
                if depth < 1:
                    visit(n.body, depth + 1, prefix + n.name + ".")

    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imports.update(a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            imports.add(n.module.split(".")[0])
    visit(tree.body, 0, "")
    doc = (ast.get_docstring(tree) or "").strip().splitlines()
    try:
        compile(text, "<card>", "exec")
        comp = "ok"
    except SyntaxError as e:  # ast 過、compile 不過(例:橋在 __future__ 前)
        comp = f"COMPILE L{e.lineno}: {e.msg}"
    return {"kind": "py", "doc": doc[0][:200] if doc else "", "imports": sorted(imports), "defs": defs, "compile": comp}


def card_json(text: str) -> dict:
    try:
        d = json.loads(text)
    except ValueError as e:
        return {"kind": "json", "error": str(e)[:200]}

    def shape(v):
        if isinstance(v, dict):
            return f"dict[{len(v)}]"
        if isinstance(v, list):
            return f"list[{len(v)}]"
        return type(v).__name__
    if isinstance(d, dict):
        top = {}
        for k, v in list(d.items())[:80]:
            top[k] = shape(v) if not isinstance(v, dict) else {kk: shape(vv) for kk, vv in list(v.items())[:20]}
        return {"kind": "json", "top": top, "keys": len(d)}
    return {"kind": "json", "top": shape(d)}


def card_jsonl(text: str) -> dict:
    lines = [ln for ln in text.split("\n") if ln.strip()]
    fields, bad = {}, 0
    for ln in lines[:500]:
        try:
            row = json.loads(ln)
        except ValueError:
            bad += 1
            continue
        if isinstance(row, dict):
            for k in row:
                fields[k] = fields.get(k, 0) + 1
    def keys(ln):
        try:
            r = json.loads(ln)
            return sorted(r)[:30] if isinstance(r, dict) else type(r).__name__
        except ValueError:
            return "壞列"
    return {"kind": "jsonl", "rows": len(lines), "scanned": min(500, len(lines)), "bad": bad, "fields": fields,
            "first_keys": keys(lines[0]) if lines else None, "last_keys": keys(lines[-1]) if lines else None}


def card_text(text: str, kind: str) -> dict:
    out = []
    for i, ln in enumerate(text.split("\n"), 1):
        if kind == "md" and re.match(r"^#{1,4} ", ln):
            out.append({"L": i, "h": ln[:120]})
        elif kind in ("ps1", "psm1") and re.match(r"^\s*function\s+[\w-]+", ln, re.I):
            out.append({"L": i, "fn": re.sub(r"\s*\{.*$", "", ln.strip())[:120]})
    return {"kind": kind, "outline": out[:300]}


def t_card(sysname: str, root: Path, args: dict) -> dict:
    p = resolve_in(root, args.get("path"))
    if not p.is_file():
        raise Denied("找不到這個檔(先用 find)")
    text = read_text(p)
    tag = etag(text)
    base = {"system": sysname, "path": rel_of(root, p), "lines": text.count("\n") + 1, "bytes": p.stat().st_size, "etag": tag}
    if args.get("if_etag") and args["if_etag"] == tag:
        return dict(base, status=304, note="沒變,沿用上一張卡")
    ext = p.suffix.lower().lstrip(".")
    if ext == "py":
        body = card_py(text)
    elif ext == "json":
        body = card_json(text)
    elif ext == "jsonl":
        body = card_jsonl(text)
    else:
        body = card_text(text, ext)
    return dict(base, **body)


def t_slice(sysname: str, root: Path, args: dict) -> dict:
    p = resolve_in(root, args.get("path"))
    if not p.is_file():
        raise Denied("找不到這個檔(先用 find)")
    if p.suffix.lower() in NO_RAW_SLICE:
        raise Denied(f"{p.suffix} 只給 card 的欄位結構,不給原列")
    if p.suffix.lower() == ".json" and not raw_json_ok(root, p):
        raise Denied("這支 .json 不在核准的冊 / 設定夾(registry · SSOT · config · schema …),只給 card 的鍵結構")
    name = str(args.get("name") or "").strip()
    if not name:                                  # 起訖行:逐行串流,大檔也只讀到 end 為止(Codex #908 P2)
        start = max(1, int(args.get("start") or 1))
        end = int(args.get("end") or start + MAX_SLICE - 1)
        end = min(end, start + MAX_SLICE - 1)
        got = []
        with p.open("r", encoding="utf-8-sig", errors="replace", newline=None) as fh:
            for i, ln in enumerate(fh, 1):
                if i > end:
                    break
                if i >= start:
                    got.append(f"{i:>6}  {ln.rstrip(chr(10))}")
        if not got:
            raise Denied(f"起始行 {start} 超過檔尾")
        last = start + len(got) - 1
        return {"system": sysname, "path": rel_of(root, p), "L": f"{start}-{last}", "truncated": len(got) >= MAX_SLICE,
                "text": "\n".join(got)}
    if p.suffix.lower() != ".py":
        raise Denied("name 只用在 .py;其他檔給 start / end")
    text = read_text(p)
    lines = text.split("\n")
    if name:
        tree = ast.parse(text)
        body, node = tree.body, None
        for part in name.split("."):
            node = next((n for n in body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name == part), None)
            if node is None:
                raise Denied(f"找不到定義:{name}")
            body = node.body
        start, end = node.lineno, getattr(node, "end_lineno", node.lineno)
        if node.decorator_list:
            start = min(d.lineno for d in node.decorator_list)
    start = max(1, start)
    end = min(len(lines), end, start + MAX_SLICE - 1)
    return {"system": sysname, "path": rel_of(root, p), "L": f"{start}-{end}", "truncated": end - start + 1 >= MAX_SLICE,
            "text": "\n".join(f"{i:>6}  {lines[i - 1]}" for i in range(start, end + 1))}


def t_tails(sysname: str, root: Path, args: dict) -> dict:
    fam = str(args.get("family") or "").strip()
    if not fam:
        raise Denied("family 必填(例 VRN_SystemManager)")
    m = VER_RX.match(fam)
    if m:
        fam = m.group("fam")
    vers = []
    for p in walk(root):
        mm = VER_RX.match(p.name)
        if mm and mm.group("fam") == fam:
            vers.append((int(mm.group("ver")), rel_of(root, p)))
    vers.sort()
    return {"system": sysname, "family": fam, "count": len(vers), "tail": vers[-1][1] if vers else None,
            "versions": [{"v": f"v{v:04d}", "path": r} for v, r in vers[-30:]]}


TOOLS = {
    "sys_info": (t_sys_info, "這個系統夾的總覽:各副檔名檔數、有版號的家族數、最近改的 10 檔。", {}),
    "find": (t_find, "用檔名找檔(子字串或 glob),最多 100 筆。", {"query": {"type": "string"}}),
    "card": (t_card, "骨架卡(不回全文):.py 定義樹 · .ps1 函式 · .json 兩層鍵 · .jsonl 欄位 · .md 標題;給 if_etag 沒變回 304。",
             {"path": {"type": "string"}, "if_etag": {"type": "string"}}),
    "slice": (t_slice, "只取一段:.py 給 name(Class.method),或任何文字檔給 start / end;一次最多 200 行。",
              {"path": {"type": "string"}, "name": {"type": "string"}, "start": {"type": "integer"}, "end": {"type": "integer"}}),
    "tails": (t_tails, "家族版本鏈:同一家族的所有版號與尾版。", {"family": {"type": "string"}}),
}
REQUIRED = {"find": ["query"], "card": ["path"], "slice": ["path"], "tails": ["family"]}


def tool_specs(sysname: str) -> list:
    return [{"name": n, "description": f"[{sysname} 唯讀] {d}",
             "inputSchema": {"type": "object", "properties": props, "required": REQUIRED.get(n, [])}}
            for n, (_, d, props) in TOOLS.items()]


def call_tool(sysname: str, root: Path, name: str, args: dict) -> tuple:
    if name not in TOOLS:
        return {"error": f"沒有這個工具:{name}"}, True
    try:
        return TOOLS[name][0](sysname, root, args or {}), False
    except Denied as e:
        return {"error": str(e)}, True
    except (OSError, ValueError, SyntaxError) as e:
        return {"error": f"{type(e).__name__}: {e}"[:300]}, True


# ---------------------------------------------------------------- MCP stdio
def handle(sysname: str, root: Path, msg: dict):
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:            # notification(notifications/initialized 等)不回
        return None
    if method == "initialize":
        ver = (msg.get("params") or {}).get("protocolVersion") or PROTOCOL
        res = {"protocolVersion": ver, "capabilities": {"tools": {"listChanged": False}},
               "serverInfo": {"name": f"via-{sysname.lower()}", "version": VERSION},
               "instructions": f"{sysname} 系統夾唯讀:先 sys_info / find,再 card 看骨架,只用 slice 取要的那段;不讀全文。"}
    elif method == "ping":
        res = {}
    elif method == "tools/list":
        res = {"tools": tool_specs(sysname)}
    elif method == "tools/call":
        p = msg.get("params") or {}
        out, err = call_tool(sysname, root, p.get("name"), p.get("arguments") or {})
        res = {"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}], "isError": err}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": res}


def serve(sysname: str, root: Path) -> int:
    log(f"serve {sysname} root={root} accel={'on' if VIA_ACCEL is not None else 'off'}")
    stdin = sys.stdin.buffer
    out = sys.stdout.buffer
    for raw in stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw.decode("utf-8"))
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = handle(sysname, root, msg) if isinstance(msg, dict) else None
        if reply is not None:
            out.write(json.dumps(reply, ensure_ascii=False).encode("utf-8") + b"\n")
            out.flush()
    return 0


# ---------------------------------------------------------------- install(上層一份 .mcp.json)
def default_split_root() -> Path:
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    return home / "OneDrive" / "Documents" / "VeritasIntelligenceAnalytics"


def build_config(split: Path, server: Path, python: str, old: dict) -> dict:
    cfg = dict(old) if isinstance(old, dict) else {}
    servers = dict(cfg.get("mcpServers") or {})
    for sysname, folder in SYSTEMS.items():
        servers[f"via-{sysname.lower()}"] = {
            "command": python,
            "args": [str(server), "serve", "--system", sysname, "--root", str(split / folder)],
            "env": {"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}}
    cfg["mcpServers"] = servers
    return cfg


def atomic_write(path: Path, data: bytes) -> None:
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def install(split: Path, apply: bool, python: str) -> int:
    split = split.resolve()
    if not split.is_dir():
        log(f"RED 找不到分家根:{split}")
        return 2
    missing = [f for f in SYSTEMS.values() if not (split / f).is_dir()]
    me = Path(__file__).resolve()
    dest_dir = split / SELF_REL
    server = dest_dir / me.name
    mcp = split / ".mcp.json"
    old = {}
    if mcp.exists():
        try:
            old = json.loads(mcp.read_text(encoding="utf-8-sig"))
        except ValueError:
            log(f"RED 既有 {mcp} 不是合法 JSON,不覆寫;請先看過")
            return 2
    cfg = build_config(split, server, python, old)
    kept = sorted(k for k in (old.get("mcpServers") or {}) if not k.startswith("via-") or k[4:].upper() not in SYSTEMS)
    same_self = server.exists() and server.read_bytes() == me.read_bytes()
    print(f"{TAG} {'APPLY' if apply else 'DRY-RUN(零寫入;加 --apply 才寫)'}")
    print(f"  分家根        {split}")
    print(f"  三系統夾      " + " · ".join(f"{s}→{f}{'(缺)' if f in missing else ''}" for s, f in SYSTEMS.items()))
    print(f"  MCP 本體      {server}  {'(已是同一份)' if same_self else '(要複製到 00_Shared)'}")
    print(f"  設定檔        {mcp}  {'(合併,保留既有 ' + str(len(kept)) + ' 支:' + ', '.join(kept) + ')' if kept else ('(覆寫 via-* 三支)' if old else '(新建)')}")
    print(f"  python        {python}")
    if missing:
        print(f"  YELLOW 缺夾:{', '.join(missing)}(那一支 MCP 會回空;先跑 VIA_SystemSplitCopy apply)")
    if not apply:
        print(json.dumps(cfg, ensure_ascii=False, indent=2))
        return 0
    dest_dir.mkdir(parents=True, exist_ok=True)
    if not same_self:
        atomic_write(server, me.read_bytes())
    bad = 0
    for key in (f"via-{s.lower()}" for s in SYSTEMS):   # 寫設定前先驗:照要寫進 .mcp.json 的那一行真的起行程、走 stdio
        st, note = probe(cfg["mcpServers"][key])
        bad += st != "GREEN"
        print(f"  {st} {key} {note}")
    if bad:
        print(f"{TAG} RED {bad} 支起不來 → .mcp.json 不寫(原檔不動);修好上面那一行(--python 或缺的夾)再跑一次 install --apply")
        return 1
    if mcp.exists():
        shutil.copy2(mcp, mcp.with_name(f".mcp.json.bak_{time.strftime('%Y%m%d_%H%M%S')}"))
    atomic_write(mcp, (json.dumps(cfg, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    print(f"  已寫 {mcp}")
    print("NEXT: 在分家根開 Claude Code(cd 到上面那個分家根再打 claude),第一次會問要不要啟用這三支 MCP → 選同意;/mcp 看三支是否 connected")
    return 0


def probe(entry: dict, timeout: int = 60) -> tuple:
    """照設定檔的 command / args / env 真的起一個 stdio 行程:initialize → tools/list,stdout 只能有 JSON-RPC。"""
    import subprocess
    reqs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": PROTOCOL}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    env = dict(os.environ, **(entry.get("env") or {}))
    try:
        p = subprocess.run([entry["command"], *entry["args"]], input="\n".join(json.dumps(r) for r in reqs) + "\n",
                           capture_output=True, text=True, encoding="utf-8", env=env, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "RED", f"起不來:{type(e).__name__}: {e}"[:200]
    try:
        outs = [json.loads(ln) for ln in p.stdout.splitlines() if ln.strip()]
    except ValueError:
        return "RED", f"stdout 混了非 JSON-RPC:{p.stdout[:120]!r}"
    if p.returncode != 0 or len(outs) != 2 or "result" not in outs[-1]:
        return "RED", f"rc {p.returncode} · 回 {len(outs)} 則 · stderr {p.stderr.strip()[-160:]!r}"
    n = len(outs[-1]["result"].get("tools", []))
    return ("GREEN" if n == len(TOOLS) else "RED"), f"stdio 行程 initialize + tools/list {n}"


# ---------------------------------------------------------------- 自測
def selftest() -> int:
    import subprocess
    ok = fail = 0

    def chk(n, cond, note=""):
        nonlocal ok, fail
        ok, fail = ok + bool(cond), fail + (not cond)
        print(f"  [{'OK' if cond else 'NG'}] {n}{(' · ' + str(note)[:200]) if note and not cond else ''}")

    with tempfile.TemporaryDirectory() as td:
        split = Path(td) / "VeritasIntelligenceAnalytics"
        vrn = split / "03_VRN" / "functional modules" / "VRN"
        vrn.mkdir(parents=True)
        (split / "01_VCGC").mkdir()
        (split / "02_VDF").mkdir()
        (vrn / "VRN_SystemManager_v0001.py").write_text("def a():\n    return 1\n", encoding="utf-8")
        (vrn / "VRN_SystemManager_v0002.py").write_text(
            '"""Mgr."""\nimport json\n\nclass M:\n    """M doc."""\n    def run(self, x, *a, k=1, **kw):\n        return x\n\n\ndef main():\n    return 0\n',
            encoding="utf-8")
        (vrn / "book_v0100.json").write_text('{"a": {"b": [1, 2]}, "c": 3}', encoding="utf-8")
        (vrn / "led.jsonl").write_text('{"x":1,"y":2}\r\n{"x":3}\r\nbad\r\n', encoding="utf-8")
        (vrn / "n.md").write_text("# T\ntext\n## S\n", encoding="utf-8")
        (vrn / "secret.parquet").write_bytes(b"PAR1")
        for sub, fn in (("staging/ocr_out/docx_struct/x", "text.txt"), ("staging/ocr_out/docx_struct/x", "doc.md"),
                        ("intake", "paper.md"), ("documents", "r.json")):   # Codex #908 P1:研報 / OCR 產物
            (vrn / sub).mkdir(parents=True, exist_ok=True)
            (vrn / sub / fn).write_text("研報原文", encoding="utf-8")
        (vrn / "note.txt").write_text("x", encoding="utf-8")
        (vrn / "StockReportFinancialData.json").write_text('[{"MetricRaw": "營收", "ValueRaw": "123"}]', encoding="utf-8")
        (vrn / "registry").mkdir()
        (vrn / "registry" / "Big_SSOT_v0100.json").write_text("{\n" + '  "k": 1,\n' * 500000 + '  "end": 0\n}\n', encoding="utf-8")
        (vrn / "VIA_Reports").mkdir()
        (vrn / "VIA_Reports" / "r.json").write_text("{}", encoding="utf-8")
        (split / "02_VDF" / "vdf_only.py").write_text("x = 1\n", encoding="utf-8")
        root = split / "03_VRN"
        R = lambda n, a=None: call_tool("VRN", root, n, a or {})  # noqa: E731

        info, e = R("sys_info")
        chk("sys_info 只數白名單、不進禁區", not e and info["files"] == 7, str(info.get("files")))
        f, e = R("find", {"query": "VRN_SystemManager_v*.py"})
        chk("find glob", not e and f["total"] == 2)
        c, e = R("card", {"path": "functional modules/VRN/VRN_SystemManager_v0002.py"})
        names = [d["name"] for d in c.get("defs", [])]
        chk("card .py 定義樹", not e and names == ["M", "M.run", "main"] and c["compile"] == "ok", str(names))
        chk("card .py 簽章", any(d.get("sig") == "(self, x, *a, k, **kw)" for d in c.get("defs", [])))
        c2, _ = R("card", {"path": "functional modules/VRN/VRN_SystemManager_v0002.py", "if_etag": c["etag"]})
        chk("card if_etag 沒變回 304", c2.get("status") == 304)
        j, e = R("card", {"path": "functional modules/VRN/book_v0100.json"})
        chk("card .json 兩層", not e and j["top"]["a"] == {"b": "list[2]"} and j["top"]["c"] == "int")
        jl, e = R("card", {"path": "functional modules/VRN/led.jsonl"})
        chk("card .jsonl 欄位 · 壞列 · CRLF", not e and jl["fields"] == {"x": 2, "y": 1} and jl["bad"] == 1)
        md, _ = R("card", {"path": "functional modules/VRN/n.md"})
        chk("card .md 標題", [o["L"] for o in md["outline"]] == [1, 3])
        s, e = R("slice", {"path": "functional modules/VRN/VRN_SystemManager_v0002.py", "name": "M.run"})
        chk("slice 定義名", not e and s["L"] == "6-7" and "return x" in s["text"])
        s2, _ = R("slice", {"path": "functional modules/VRN/n.md", "start": 2, "end": 9999})
        chk("slice 起訖行收在檔尾(檔只有 3 行)", s2["L"] == "2-3", s2)
        t, e = R("tails", {"family": "VRN_SystemManager"})
        chk("tails 尾版", not e and t["count"] == 2 and t["tail"].endswith("v0002.py"))
        for rp in ("staging/ocr_out/docx_struct/x/text.txt", "staging/ocr_out/docx_struct/x/doc.md", "intake/paper.md", "documents/r.json", "note.txt"):
            out, e = R("slice", {"path": "functional modules/VRN/" + rp, "start": 1})
            chk(f"拒研報 / OCR 產物 / .txt:{rp}", e and "研報原文" not in json.dumps(out, ensure_ascii=False))
        _, e = R("slice", {"path": "functional modules/VRN/led.jsonl", "start": 1})
        chk(".jsonl 不給原列(只給 card 欄位)", e)
        out, e = R("slice", {"path": "functional modules/VRN/StockReportFinancialData.json", "start": 1})
        chk("資料 .json 不給原文(Codex #908 P1)", e and "ValueRaw" not in json.dumps(out, ensure_ascii=False), out)
        c3, e = R("card", {"path": "functional modules/VRN/StockReportFinancialData.json"})
        chk("資料 .json 仍給 card 結構", not e and c3["kind"] == "json")
        big = vrn / "registry" / "Big_SSOT_v0100.json"
        out, e = R("slice", {"path": "functional modules/VRN/registry/Big_SSOT_v0100.json", "start": 1, "end": 5})
        chk("registry 大冊(> 4 MB)起訖行串流可讀(Codex #908 P2)", big.stat().st_size > MAX_BYTES and not e and out["L"] == "1-5", out)
        _, e = R("slice", {"path": "functional modules/VRN/n.md", "start": 99})
        chk("起始行超過檔尾回錯", e)
        f2, _ = R("find", {"query": "doc"})
        chk("find 不列禁區夾裡的檔", f2["total"] == 0)
        _, e = R("card", {"path": "functional modules/VRN/secret.parquet"})
        chk("拒資料檔 .parquet", e)
        _, e = R("card", {"path": "functional modules/VRN/VIA_Reports/r.json"})
        chk("拒禁區 VIA_Reports", e)
        _, e = R("card", {"path": "../02_VDF/vdf_only.py"})
        chk("拒跨系統讀(../02_VDF)", e)
        _, e = R("card", {"path": str(split / "02_VDF" / "vdf_only.py")})
        chk("拒絕對路徑跨系統", e)
        _, e = R("nope")
        chk("不明工具回錯", e)

        r = handle("VRN", root, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}})
        chk("initialize 回協定版本 · 名稱", r["result"]["protocolVersion"] == "2025-03-26" and r["result"]["serverInfo"]["name"] == "via-vrn")
        chk("notification 不回", handle("VRN", root, {"jsonrpc": "2.0", "method": "notifications/initialized"}) is None)
        chk("不明 method 回 -32601", handle("VRN", root, {"jsonrpc": "2.0", "id": 2, "method": "x"})["error"]["code"] == -32601)

        # 真的起一個 stdio 行程:stdout 只能有 JSON-RPC
        reqs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": PROTOCOL}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "tails", "arguments": {"family": "VRN_SystemManager"}}}]
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), "serve", "--system", "VRN", "--root", str(root)],
                           input="\n".join(json.dumps(x) for x in reqs) + "\n", capture_output=True, text=True,
                           encoding="utf-8", timeout=60)
        outs = [json.loads(ln) for ln in p.stdout.splitlines() if ln.strip()]
        chk("stdio 行程:stdout 全是 JSON-RPC、回 3 則", len(outs) == 3 and all(o.get("jsonrpc") == "2.0" for o in outs), p.stdout[:200])
        chk("stdio 行程:tools/call 有內容", len(outs) == 3 and "v0002" in outs[2]["result"]["content"][0]["text"])

        # install:乾跑零寫入 → apply 合併既有設定
        (split / ".mcp.json").write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}}), encoding="utf-8")
        before = (split / ".mcp.json").read_bytes()
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            rc = install(split, False, sys.executable)
        chk("install 乾跑零寫入", rc == 0 and (split / ".mcp.json").read_bytes() == before and not (split / SELF_REL).exists())
        with contextlib.redirect_stdout(io.StringIO()):
            rc = install(split, True, sys.executable)
        cfg = json.loads((split / ".mcp.json").read_text(encoding="utf-8"))
        srv = cfg["mcpServers"]
        chk("install 合併:三支 + 保留既有", rc == 0 and set(srv) == {"other", "via-vcgc", "via-vdf", "via-vrn"})
        chk("install 每支只指自己的夾", srv["via-vdf"]["args"][-1].endswith("02_VDF") and srv["via-vrn"]["args"][2:4] == ["--system", "VRN"])
        chk("install 本體複製到 00_Shared", (split / SELF_REL / Path(__file__).name).exists())
        st, note = probe(srv["via-vrn"])
        chk("install 自驗是真的起行程(照 .mcp.json 那一行)", st == "GREEN", note)
        good = (split / ".mcp.json").read_bytes()
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = install(split, True, str(Path(td) / "no_such_python"))
        chk("install 直譯器不存在 → RED、rc 1、.mcp.json 不動(Codex #908 P1)",
            rc == 1 and "RED" in buf.getvalue() and (split / ".mcp.json").read_bytes() == good)
        shutil.rmtree(split / "02_VDF")
        st, note = probe(build_config(split, split / SELF_REL / Path(__file__).name, sys.executable, {})["mcpServers"]["via-vdf"])
        chk("系統夾不在 → 那一支 RED", st == "RED", note)
        chk("install 留備份", any(x.name.startswith(".mcp.json.bak_") for x in split.iterdir()))
        (split / "bad").mkdir()
        (split / "bad" / ".mcp.json").write_text("{not json", encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = install(split / "bad", True, sys.executable)
        chk("install 既有設定壞了不覆寫", rc == 2 and (split / "bad" / ".mcp.json").read_text(encoding="utf-8") == "{not json")

    chk("不匯入任何 CGC_ / VDF_ / VRN_ 模組(系統獨立)",
        not any(m.split(".")[0].startswith(("CGC_", "VDF_", "VRN_")) for m in card_py(Path(__file__).read_text(encoding="utf-8"))["imports"]))
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    print(f"{TAG} selftest {ok}/{ok + fail} {'PASS' if not fail else 'FAIL'}")
    return 0 if not fail else 1


# ---------------------------------------------------------------- 入口
def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(prog="VIA_SystemMCP", description="VCGC · VDF · VRN 三系統各自一支唯讀 MCP")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--system", required=True, choices=sorted(SYSTEMS))
    s.add_argument("--root", required=True)
    i = sub.add_parser("install")
    i.add_argument("--split-root", default=None)
    i.add_argument("--apply", action="store_true")
    i.add_argument("--python", default=sys.executable)
    c = sub.add_parser("call")
    c.add_argument("--system", required=True, choices=sorted(SYSTEMS))
    c.add_argument("--root", required=True)
    c.add_argument("tool")
    c.add_argument("args", nargs="?", default="{}")
    a = ap.parse_args(argv)
    if a.cmd == "serve":
        root = Path(a.root).resolve()
        if not root.is_dir():
            log(f"RED root 不存在:{root}")
            return 2
        return serve(a.system, root)
    if a.cmd == "install":
        return install(Path(a.split_root) if a.split_root else default_split_root(), a.apply, a.python)
    out, err = call_tool(a.system, Path(a.root).resolve(), a.tool, json.loads(a.args))
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
