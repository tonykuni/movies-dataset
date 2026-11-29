#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VIA-SYS-ENG-006 : Authority Audit.

三件事其實是同一件事的三個面向 —— **找出誰是權威**。

    重複檔案    同一份內容散在多處，哪一份是正本
    JSON 參數   同一個參數在多個檔案有不同值，哪個值算數
    控制腳本    誰在指揮誰，誰才是真正的 system manager

本工具做後兩件（第一件由 VIA_SameNameConsolidator 負責，這裡只交叉標註）。

一、JSON 參數全檢視整合去重
    把所有 .json 攤平成「鍵路徑 -> 值」，跨檔案分組後分三類：
        AGREED    多檔都有且值一致 -> 可以抽出來集中管理，安全
        CONFLICT  多檔都有但值不同 -> **這才是真正的問題**，必須裁決
        SINGLE    只有一個檔案有   -> 保留原處
    產出 via_parameters_ssot.json（只含 AGREED）與衝突清單。
    資料檔（頂層是陣列、或鍵數爆多）自動判為 DATA 排除，不當設定看待。

二、控制層識別
    對每支 .ps1 / .py 評分，分成控制訊號與引擎訊號：
        控制訊號  會生子行程、依名稱派工、param 帶 Mode/Task/Action ValidateSet、
                  字面量提到別的 .py/.ps1、動態 import
        引擎訊號  定義類別與函式、沒有進入點、被別人引用
    再建呼叫圖，依 fan-out / fan-in 定位：
        SYSTEM_MANAGER  fan-out 高且沒有人叫它 -> 它就是最上層
        ORCHESTRATOR    會叫別人，但自己也被叫
        ENGINE          被叫，不叫別人
        LIBRARY         沒有進入點
    **重點是找出「有幾個 SYSTEM_MANAGER」** —— 超過一個就代表控制權分裂。

只讀不改。純標準庫。

用法：
    python VIA_AuthorityAudit.py --root <母系統資料夾>
"""

from __future__ import annotations

import argparse
import ast
import collections
import hashlib
import json
import os
import re
import sys
import webbrowser
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

URN_SELF = "VIA-SYS-ENG-006"
VERSION = "v0100"
SPEC_VERSION = "VIA-SSOT-SPEC-v0100"

SKIP_DIRS = {
    "_superseded", "_legacy", "_to_delete", "_backup", "_recover", "_duplicates",
    "_versionguard", "_governance", "_hardening", "_deepprobe", "_audit",
    ".git", "__pycache__", ".venv", "venv", "node_modules", "site-packages",
    "out", "output", "logs", ".idea", ".vs",
}

# 這些 JSON 是產物或資料，不是設定，不納入參數整合
DERIVED_JSON = re.compile(
    r"(_snapshot_|_report_|_matrix_|_audit_|_index|manifest|"
    r"registry|ledger|history|\.preview\.)", re.I)

CONTROL_SIGNALS_PS = [
    (r"Start-Process", 3, "生子行程"),
    (r"ProcessStartInfo", 3, "生子行程"),
    (r"Invoke-Expression", 2, "動態執行"),
    (r"\[ValidateSet\([^)]*\)\]\s*\r?\n\s*\[string\]\s*\$(Mode|Task|Action|Target|Command)", 3, "模式派工參數"),
    (r"&\s*\$\w*(exe|Exe|Path|Script)", 2, "呼叫外部程式"),
    (r"Import-Module\s+[\"']?\.", 1, "載入本地模組"),
    (r"(?i)\bswitch\s*\(\s*\$(Mode|Task|Action|Target)\b", 3, "依模式分派"),
]
CONTROL_SIGNALS_PY = [
    (r"\bsubprocess\.(run|Popen|call)", 3, "生子行程"),
    (r"importlib\.util\.spec_from_file_location", 3, "動態載入模組"),
    (r"add_subparsers", 2, "子命令派工"),
    (r"\bchoices\s*=\s*[\[(]", 1, "選項派工"),
    (r"(?m)^\s*DISPATCH|_REGISTRY\s*[:=]\s*\{", 2, "派工表"),
    (r"ThreadPoolExecutor|ProcessPoolExecutor", 2, "併發調度"),
]
ENTRYPOINT_PY = re.compile(r'if\s+__name__\s*==\s*["\']__main__["\']')
ENTRYPOINT_PS = re.compile(r"(?m)^\s*param\s*\(")
REFERENCE = re.compile(r"['\"]([A-Za-z0-9_\-.]+\.(?:py|ps1|psm1))['\"]")


def now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def iso_now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Console:
    def __init__(self) -> None:
        self.lines: List[str] = []

    def say(self, message: str, level: str = "INFO") -> None:
        line = "[%s][%s] %s" % (datetime.now().strftime("%H:%M:%S"), level, message)
        self.lines.append(line)
        print(line, flush=True)


LOG = Console()


def read_text(path: Path, limit: int = 4 * 1024 * 1024) -> str:
    try:
        raw = path.open("rb").read(limit)
    except OSError:
        return ""
    for enc in ("utf-8-sig", "utf-8", "cp950", "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def walk_files(roots: List[Path], suffixes: Set[str], cap: int = 60000) -> List[Path]:
    out: List[Path] = []
    for root in roots:
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d.lower() not in SKIP_DIRS]
            for name in filenames:
                if Path(name).suffix.lower() in suffixes:
                    out.append(Path(dirpath) / name)
                    if len(out) >= cap:
                        return out
    return out


# ---------------------------------------------------------------------------
# §1  JSON 參數整合去重
# ---------------------------------------------------------------------------

@dataclass
class ParamGroup:
    key: str
    verdict: str                       # AGREED | CONFLICT | SINGLE
    values: Dict[str, List[str]] = field(default_factory=dict)   # value -> files
    file_count: int = 0


def flatten(node: Any, prefix: str = "", out: Optional[Dict[str, Any]] = None,
            depth: int = 0) -> Dict[str, Any]:
    if out is None:
        out = {}
    if depth > 8:
        return out
    if isinstance(node, dict):
        for key, value in node.items():
            flatten(value, "%s.%s" % (prefix, key) if prefix else str(key), out, depth + 1)
    elif isinstance(node, list):
        # 陣列只記純量清單的內容雜湊，避免把資料列當成參數
        if node and all(isinstance(v, (str, int, float, bool)) for v in node) and len(node) <= 40:
            out[prefix] = "[" + ",".join(str(v) for v in node) + "]"
    elif isinstance(node, (str, int, float, bool)) or node is None:
        out[prefix] = node
    return out


class ParameterAudit:
    def __init__(self, files: List[Path], root: Path, max_keys: int = 400) -> None:
        self.files = files
        self.root = root
        self.max_keys = max_keys
        self.config_files: List[Path] = []
        self.data_files: List[Tuple[Path, str]] = []
        self.groups: List[ParamGroup] = []
        self.duplicate_json: List[Dict[str, Any]] = []

    def run(self) -> None:
        index: Dict[str, Dict[str, List[str]]] = collections.defaultdict(
            lambda: collections.defaultdict(list))
        hashes: Dict[str, List[str]] = collections.defaultdict(list)

        for path in self.files:
            rel = os.path.relpath(str(path), str(self.root))
            text = read_text(path)
            if not text.strip():
                continue
            digest = hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()[:16]
            hashes[digest].append(rel)

            if DERIVED_JSON.search(path.name):
                self.data_files.append((path, "產物或台帳，非設定"))
                continue
            try:
                doc = json.loads(text)
            except (json.JSONDecodeError, ValueError):
                self.data_files.append((path, "無法解析"))
                continue
            if isinstance(doc, list):
                self.data_files.append((path, "頂層是陣列，視為資料"))
                continue
            flat = flatten(doc)
            if len(flat) > self.max_keys:
                self.data_files.append((path, "鍵數 %d 超過上限，視為資料" % len(flat)))
                continue
            self.config_files.append(path)
            for key, value in flat.items():
                index[key][json.dumps(value, ensure_ascii=False, sort_keys=True)].append(rel)

        for key, values in index.items():
            files = sum(len(v) for v in values.values())
            if len(values) == 1 and files == 1:
                verdict = "SINGLE"
            elif len(values) == 1:
                verdict = "AGREED"
            else:
                verdict = "CONFLICT"
            self.groups.append(ParamGroup(key=key, verdict=verdict,
                                          values={k: v for k, v in values.items()},
                                          file_count=files))

        for digest, rels in hashes.items():
            if len(rels) > 1:
                self.duplicate_json.append({"hash": digest, "count": len(rels),
                                            "files": sorted(rels)})

        agreed = len([g for g in self.groups if g.verdict == "AGREED"])
        conflict = len([g for g in self.groups if g.verdict == "CONFLICT"])
        LOG.say("JSON：設定檔 %d，資料/產物 %d；鍵 %d 個（一致 %d，衝突 %d），內容重複 %d 組"
                % (len(self.config_files), len(self.data_files), len(self.groups),
                   agreed, conflict, len(self.duplicate_json)),
                "FAIL" if conflict else "OK")

    def ssot(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {}
        for group in self.groups:
            if group.verdict != "AGREED":
                continue
            raw = list(group.values.keys())[0]
            try:
                payload[group.key] = json.loads(raw)
            except (json.JSONDecodeError, ValueError):
                payload[group.key] = raw
        return payload


# ---------------------------------------------------------------------------
# §2  控制層識別
# ---------------------------------------------------------------------------

@dataclass
class ScriptRecord:
    name: str
    rel: str
    path: str
    language: str
    control_score: int = 0
    engine_score: int = 0
    entrypoint: bool = False
    signals: List[str] = field(default_factory=list)
    references: List[str] = field(default_factory=list)
    fan_out: int = 0
    fan_in: int = 0
    tier: str = "SCRIPT"
    controlled_by: List[str] = field(default_factory=list)


class ControlAudit:
    def __init__(self, files: List[Path], root: Path) -> None:
        self.files = files
        self.root = root
        self.records: List[ScriptRecord] = []
        self.edges: List[Tuple[str, str]] = []

    def run(self) -> None:
        by_name: Dict[str, ScriptRecord] = {}
        for path in self.files:
            text = read_text(path)
            if not text:
                continue
            language = "powershell" if path.suffix.lower() in (".ps1", ".psm1") else "python"
            record = ScriptRecord(
                name=path.name, rel=os.path.relpath(str(path), str(self.root)),
                path=str(path), language=language)

            signals = CONTROL_SIGNALS_PS if language == "powershell" else CONTROL_SIGNALS_PY
            for pattern, weight, label in signals:
                if re.search(pattern, text):
                    record.control_score += weight
                    record.signals.append(label)

            if language == "python":
                record.entrypoint = bool(ENTRYPOINT_PY.search(text))
                try:
                    tree = ast.parse(text)
                    record.engine_score += 2 * len([n for n in ast.walk(tree)
                                                    if isinstance(n, ast.ClassDef)])
                    funcs = len([n for n in ast.walk(tree)
                                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))])
                    record.engine_score += min(3, funcs // 2)
                except SyntaxError:
                    record.signals.append("語法錯誤")
            else:
                record.entrypoint = bool(ENTRYPOINT_PS.search(text))
                record.engine_score += 2 * len(re.findall(r"(?im)^\s*function\s+[\w-]+", text))

            refs = {r for r in REFERENCE.findall(text) if r.lower() != path.name.lower()}
            record.references = sorted(refs)
            self.records.append(record)
            by_name.setdefault(path.name.lower(), record)

        for record in self.records:
            for ref in record.references:
                target = by_name.get(ref.lower())
                if target is None or target.path == record.path:
                    continue
                record.fan_out += 1
                target.fan_in += 1
                target.controlled_by.append(record.name)
                self.edges.append((record.name, target.name))

        for record in self.records:
            if record.control_score >= 3 and record.fan_out >= 3 and record.fan_in == 0:
                record.tier = "SYSTEM_MANAGER"
            elif record.control_score >= 3 and record.fan_out >= 1:
                record.tier = "ORCHESTRATOR"
            elif record.fan_in >= 1 and record.fan_out == 0:
                record.tier = "ENGINE"
            elif record.control_score >= 5 and record.entrypoint:
                record.tier = "ORCHESTRATOR"
            elif not record.entrypoint and record.engine_score >= 1:
                record.tier = "LIBRARY"
            else:
                record.tier = "SCRIPT"

        managers = [r for r in self.records if r.tier == "SYSTEM_MANAGER"]
        LOG.say("控制層：腳本 %d，呼叫邊 %d；SYSTEM_MANAGER %d 個"
                % (len(self.records), len(self.edges), len(managers)),
                "FAIL" if len(managers) > 1 else ("OK" if managers else "WARN"))
        for manager in sorted(managers, key=lambda r: -r.fan_out):
            LOG.say("  最上層候選：%s（fan-out %d，訊號 %s）"
                    % (manager.name, manager.fan_out, "、".join(manager.signals[:3])), "WARN")


# ---------------------------------------------------------------------------
# §3  輸出
# ---------------------------------------------------------------------------

def esc(value: Any) -> str:
    return (str(value).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def klass(value: str) -> str:
    upper = str(value).upper()
    if upper in ("AGREED", "OK", "GREEN", "ENGINE", "LIBRARY"):
        return "ok"
    if upper in ("CONFLICT", "FAIL", "RED", "SYSTEM_MANAGER"):
        return "fail"
    if upper in ("SINGLE", "WARN", "AMBER", "ORCHESTRATOR", "SCRIPT"):
        return "warn"
    return ""


def table(items: List[Dict[str, Any]], fields: List[str], status: str = "",
          limit: int = 400) -> str:
    if not items:
        return "<tr><td colspan='%d' class='muted'>—— 無 ——</td></tr>" % len(fields)
    out = []
    for item in items[:limit]:
        cells = []
        for name in fields:
            value = item.get(name, "")
            if isinstance(value, (list, tuple)):
                value = " ／ ".join(str(v) for v in value)
            cls = " class='%s'" % klass(str(value)) if name == status else ""
            cells.append("<td%s>%s</td>" % (cls, esc(value)))
        out.append("<tr>%s</tr>" % "".join(cells))
    if len(items) > limit:
        out.append("<tr><td colspan='%d' class='muted'>…… 其餘 %d 筆見 JSON</td></tr>"
                   % (len(fields), len(items) - limit))
    return "".join(out)


CSS = """
:root{--paper:#f2f2f3;--ink:#1d1f20;--line:#d8d8d9;--red:#b0453d;--green:#3f7d5e;--amber:#c4943a;--panel:#fff}
*{box-sizing:border-box}
body{margin:0;padding:22px 26px;background:var(--paper);color:var(--ink);font-family:"Noto Sans TC","Segoe UI",system-ui,sans-serif;font-size:12px;line-height:1.45}
.seal{display:inline-flex;width:38px;height:38px;align-items:center;justify-content:center;background:var(--red);color:#fff;font-family:"Noto Serif TC",serif;font-size:21px;border-radius:3px}
h1{font-family:"Noto Serif TC",Georgia,serif;font-size:16px;letter-spacing:.14em;text-transform:uppercase;margin:10px 0 3px}
h2{font-family:"Noto Serif TC",Georgia,serif;font-size:14px;margin:22px 0 5px}
.lede{color:#6c6e70;font-size:11.5px;margin:0 0 12px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(112px,1fr));gap:9px;margin:14px 0 4px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:3px;padding:10px 12px}
.card .k{font-size:10px;letter-spacing:.1em;color:#8a8c8e;text-transform:uppercase}
.card .v{font-size:20px;font-family:"Noto Serif TC",Georgia,serif;margin-top:3px}
table{width:100%;border-collapse:collapse;background:var(--panel);border:1px solid var(--line);font-size:11.5px;table-layout:fixed}
th,td{border-bottom:1px solid #ececed;padding:5px 7px;text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{background:#eeeeef;font-size:10px;letter-spacing:.08em;text-transform:uppercase;color:#5c5e60}
.ok{color:var(--green);font-weight:600}.warn{color:var(--amber);font-weight:600}.fail{color:var(--red);font-weight:600}
.muted{color:#9a9c9e;text-align:center;padding:12px}
pre{background:var(--panel);border:1px solid var(--line);padding:11px;font-size:11px;white-space:pre-wrap;max-height:26vh;overflow:auto}
code{background:#ececed;padding:1px 5px;border-radius:2px}
"""


def render(params: ParameterAudit, control: ControlAudit, stamp: str,
           verdict: str, ssot_path: Path) -> str:
    conflicts = [g for g in params.groups if g.verdict == "CONFLICT"]
    conflict_rows = []
    for group in sorted(conflicts, key=lambda g: -g.file_count):
        detail = " ｜ ".join(
            "%s = %s" % (", ".join(files[:3]) + ("…" if len(files) > 3 else ""), value)
            for value, files in list(group.values.items())[:4])
        conflict_rows.append({"key": group.key, "variants": len(group.values),
                              "files": group.file_count, "detail": detail})
    agreed_rows = [{"key": g.key, "files": g.file_count,
                    "value": list(g.values.keys())[0][:90]}
                   for g in sorted([g for g in params.groups if g.verdict == "AGREED"],
                                   key=lambda g: -g.file_count)]
    dup_rows = [{"count": d["count"], "hash": d["hash"], "files": d["files"]}
                for d in sorted(params.duplicate_json, key=lambda d: -d["count"])]
    data_rows = [{"file": os.path.relpath(str(p), str(params.root)), "reason": why}
                 for p, why in params.data_files]

    tiers = collections.Counter(r.tier for r in control.records)
    control_rows = [{"tier": r.tier, "name": r.name, "language": r.language,
                     "control": r.control_score, "engine": r.engine_score,
                     "fan_out": r.fan_out, "fan_in": r.fan_in,
                     "signals": r.signals[:4], "rel": r.rel}
                    for r in sorted(control.records,
                                    key=lambda r: (-r.fan_out, -r.control_score))
                    if r.tier != "SCRIPT" or r.fan_out or r.fan_in]
    edge_rows = [{"caller": a, "callee": b} for a, b in sorted(set(control.edges))]
    managers = [r for r in control.records if r.tier == "SYSTEM_MANAGER"]

    return """<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>VIA Authority Audit</title><style>%s</style></head><body>
<div class="seal">權</div>
<h1>Authority Audit</h1>
<p class="lede">%s · 判定 <span class="%s">%s</span> · 只讀不改</p>
<div class="cards">
  <div class="card"><div class="k">設定檔</div><div class="v">%d</div></div>
  <div class="card"><div class="k">參數鍵</div><div class="v">%d</div></div>
  <div class="card"><div class="k">值一致</div><div class="v ok">%d</div></div>
  <div class="card"><div class="k">值衝突</div><div class="v fail">%d</div></div>
  <div class="card"><div class="k">JSON 內容重複</div><div class="v warn">%d</div></div>
  <div class="card"><div class="k">腳本</div><div class="v">%d</div></div>
  <div class="card"><div class="k">最上層</div><div class="v %s">%d</div></div>
</div>

<h2>控制權在誰手上</h2>
<p class="lede">%s</p>
<table><colgroup><col style="width:13%%"><col style="width:20%%"><col style="width:8%%"><col style="width:6%%"><col style="width:6%%"><col style="width:6%%"><col style="width:6%%"><col style="width:35%%"></colgroup>
<tr><th>層級</th><th>檔名</th><th>語言</th><th>控制分</th><th>引擎分</th><th>叫出</th><th>被叫</th><th>訊號／路徑</th></tr>%s</table>

<h2>呼叫關係</h2>
<table><colgroup><col style="width:50%%"><col style="width:50%%"></colgroup>
<tr><th>Caller</th><th>Callee</th></tr>%s</table>

<h2>JSON 參數衝突（必須裁決）</h2>
<p class="lede">同一個鍵在多個設定檔有不同的值。在裁決之前，任何「以某一份為準」的整併都是賭博。</p>
<table><colgroup><col style="width:26%%"><col style="width:8%%"><col style="width:8%%"><col style="width:58%%"></colgroup>
<tr><th>鍵路徑</th><th>值種類</th><th>檔數</th><th>各檔的值</th></tr>%s</table>

<h2>值一致的參數（可集中管理）</h2>
<p class="lede">已寫入 <code>%s</code>，可作為統一參數來源；原檔保留不動。</p>
<table><colgroup><col style="width:34%%"><col style="width:10%%"><col style="width:56%%"></colgroup>
<tr><th>鍵路徑</th><th>檔數</th><th>值</th></tr>%s</table>

<h2>內容完全相同的 JSON</h2>
<table><colgroup><col style="width:8%%"><col style="width:14%%"><col style="width:78%%"></colgroup>
<tr><th>份數</th><th>Hash</th><th>檔案</th></tr>%s</table>

<h2>判為資料／產物而排除的 JSON</h2>
<table><colgroup><col style="width:58%%"><col style="width:42%%"></colgroup>
<tr><th>檔案</th><th>排除理由</th></tr>%s</table>

<h2>執行日誌</h2>
<pre>%s</pre>
</body></html>""" % (
        CSS, stamp, klass(verdict), verdict,
        len(params.config_files), len(params.groups),
        len([g for g in params.groups if g.verdict == "AGREED"]),
        len(conflicts), len(params.duplicate_json), len(control.records),
        "fail" if len(managers) > 1 else "ok", len(managers),
        ("找到 %d 個最上層控制者。<strong>超過一個就代表控制權分裂</strong>——"
         "沒有人能保證它們不會同時動同一批檔案。" % len(managers))
        if len(managers) != 1 else "只有一個最上層控制者，控制權集中。",
        table(control_rows, ["tier", "name", "language", "control", "engine",
                             "fan_out", "fan_in", "rel"], "tier"),
        table(edge_rows, ["caller", "callee"]),
        table(conflict_rows, ["key", "variants", "files", "detail"]),
        esc(str(ssot_path)),
        table(agreed_rows, ["key", "files", "value"]),
        table(dup_rows, ["count", "hash", "files"]),
        table(data_rows, ["file", "reason"]),
        esc("\n".join(LOG.lines)),
    )


# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="VIA_AuthorityAudit.py",
        description="VIA-SYS-ENG-006 JSON 參數整合去重 + 控制層識別")
    parser.add_argument("--root", action="append", default=[], help="掃描根目錄（可重複）")
    parser.add_argument("--out", default="", help="輸出目錄（預設 <root>/_authority）")
    parser.add_argument("--max-keys", type=int, default=400,
                        help="超過此鍵數的 JSON 視為資料而非設定")
    parser.add_argument("--no-open", action="store_true")
    parser.add_argument("--json", action="store_true")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    raw_roots = args.root or ["."]
    roots: List[Path] = []
    for item in raw_roots:
        for piece in str(item).split(","):
            piece = piece.strip().strip("'\"")
            if not piece:
                continue
            path = Path(piece).expanduser().resolve()
            if path.is_dir():
                roots.append(path)
            else:
                LOG.say("略過不存在的路徑：%s" % path, "WARN")
    if not roots:
        print("沒有有效的 --root", file=sys.stderr)
        return 2

    stamp = now_stamp()
    out_dir = Path(args.out).expanduser().resolve() if args.out else roots[0] / "_authority"
    out_dir.mkdir(parents=True, exist_ok=True)

    LOG.say("%s Authority Audit %s 啟動" % (URN_SELF, VERSION), "OK")
    LOG.say("掃描 %s" % "、".join(str(r) for r in roots))

    json_files = walk_files(roots, {".json"})
    script_files = walk_files(roots, {".ps1", ".psm1", ".py"})
    LOG.say("JSON %d 個、腳本 %d 個" % (len(json_files), len(script_files)), "OK")

    params = ParameterAudit(json_files, roots[0], max_keys=args.max_keys)
    params.run()
    control = ControlAudit(script_files, roots[0])
    control.run()

    conflicts = len([g for g in params.groups if g.verdict == "CONFLICT"])
    managers = [r for r in control.records if r.tier == "SYSTEM_MANAGER"]
    verdict = "GREEN"
    if params.duplicate_json or len(managers) == 0:
        verdict = "AMBER"
    if conflicts or len(managers) > 1:
        verdict = "RED"

    ssot_path = out_dir / "via_parameters_ssot.json"
    ssot_path.write_text(json.dumps({
        "schema": "VIA.ParameterSSOT", "spec": SPEC_VERSION, "generated": iso_now(),
        "note": "只收錄跨檔案值一致的參數；衝突的鍵不在此，必須先裁決",
        "source_files": len(params.config_files),
        "parameters": params.ssot(),
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    html_path = out_dir / ("VIA_AuthorityAudit_%s.html" % stamp)
    json_path = out_dir / ("authority_audit_%s.json" % stamp)
    html_path.write_text(render(params, control, stamp, verdict, ssot_path),
                         encoding="utf-8")
    json_path.write_text(json.dumps({
        "schema": "VIA.AuthorityAudit", "spec": SPEC_VERSION, "engine": URN_SELF,
        "version": VERSION, "generated": iso_now(), "stamp": stamp,
        "roots": [str(r) for r in roots], "verdict": verdict,
        "gates": [
            {"code": "A01", "title": "PARAM_NO_CONFLICT",
             "status": "PASS" if not conflicts else "FAIL",
             "detail": "%d 個參數鍵跨檔案值不一致" % conflicts},
            {"code": "A02", "title": "SINGLE_SYSTEM_MANAGER",
             "status": "PASS" if len(managers) == 1 else ("WARN" if not managers else "FAIL"),
             "detail": "最上層控制者 %d 個：%s"
                       % (len(managers), ", ".join(m.name for m in managers) or "無")},
            {"code": "A03", "title": "NO_DUPLICATE_JSON",
             "status": "PASS" if not params.duplicate_json else "WARN",
             "detail": "%d 組內容完全相同的 JSON" % len(params.duplicate_json)},
        ],
        "parameters": {
            "config_files": [os.path.relpath(str(p), str(roots[0])) for p in params.config_files],
            "excluded": [{"file": os.path.relpath(str(p), str(roots[0])), "reason": w}
                         for p, w in params.data_files],
            "groups": [asdict(g) for g in params.groups],
            "duplicate_json": params.duplicate_json,
        },
        "control": {
            "records": [asdict(r) for r in control.records],
            "edges": [{"caller": a, "callee": b} for a, b in control.edges],
            "managers": [r.name for r in managers],
        },
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    LOG.say("參數 SSOT -> %s" % ssot_path.name, "OK")
    LOG.say("報告 -> %s" % html_path, "OK")
    print("")
    print("=" * 60)
    print(" VIA AUTHORITY AUDIT  ->  %s" % verdict)
    print(" 參數衝突 %d ｜ JSON 重複 %d 組 ｜ 最上層控制者 %d 個"
          % (conflicts, len(params.duplicate_json), len(managers)))
    print("=" * 60)
    if not args.no_open and not args.json:
        try:
            webbrowser.open(html_path.as_uri())
        except Exception:                                # noqa: BLE001
            pass
    if args.json:
        print(json.dumps({"verdict": verdict, "conflicts": conflicts,
                          "managers": [m.name for m in managers]}, ensure_ascii=False))
    return 0 if verdict != "RED" else 1


if __name__ == "__main__":
    sys.exit(main())
