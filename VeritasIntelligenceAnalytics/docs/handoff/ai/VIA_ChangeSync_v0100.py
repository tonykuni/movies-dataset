#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_ChangeSync v0100 — 改動連動守門:一個改動出現時,哪幾本冊 / 清單必須跟著改,沒跟上的逐項點名

操作員 2026-11-28:「常常會發生增加一些新功能或是做了一些改變很多東西都沒有及時隨之自動更新,造成進度丟失、
邏輯丟失、記憶丟失。每次更新一定要用最少額度的方式記錄下變動;啟動指令、清點清單、註冊清單要自動隨之更新;
功能子系統都要有一個主要是跟誰連動。」

規則全在冊 VIA_ChangeLinkage_SSOT 尾版(kinds → needs;systems → 管理器 · 工作流冊 · 圖),本檔只做判法。
動詞:
  plan    列這一輪的改動(對 merge-base)分成哪幾種、各要哪幾項連動(只讀)
  check   逐項查連動在不在;缺的印「燈 · 項 · 檔 · 解法」(rc 0 綠 / 2 黃 / 1 紅)
  record  在改動紀錄帳尾加一列:AST 定義增減 · 匯入增減 · 缺項 · 過期的圖(最少額度的「圖」紀錄;同一輪不重寫)
  link    <家族名或路徑>:主要連動卡(系統 · 管理器尾版 · 工作流步 · 交接案 · 需求 · 盤點站 · 編號 · 鎖 · 圖)
  apply   能安全自動做的先做:registry-sync(乾跑撞號 0 · 元件冊無重複 key 才 --apply)→ 已提交檔的編號 → record;
          要寫內容的冊(需求 · 交接案 · 盤點站)只印要補什麼,不代寫
  --selftest
旗標:--base <ref>(預設 origin/main)· --hook(只看要提交的那一份:已提交 + 已暫存,讀 index)· --json · --graph(apply 時順手建過期的圖)
只讀(apply / record 例外,且只寫 VCGC 自己的冊與帳)。零網路。不讀資料庫。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0100] SuperAccel 加速器橋(批102 全樹導入令;graceful 零行為變更) =====
try:
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_p = _sa_Path(__file__).resolve()
    while _sa_p.parent != _sa_p:
        if (_sa_p / "supportive modules" / "VIA_SuperAccel_Module.py").exists():
            _sa_sys.path.insert(0, str(_sa_p / "supportive modules"))
            break
        _sa_p = _sa_p.parent
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====
import ast
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

VERSION = "v0100"
TAG = "VIA_ChangeSync " + VERSION
HERE = Path(__file__).resolve()
VIA = HERE.parents[3] if HERE.parent.name == "ai" else HERE.parent
BOOK_GLOB = "supportive modules/registry/VIA_ChangeLinkage_SSOT_v*.json"
VIA_DIR = "VeritasIntelligenceAnalytics"
ORDER = {"GREEN": 0, "INFO": 1, "GRAY": 1, "YELLOW": 2, "RED": 3}
PY_MARK = "[VIA:ACCEL-BRIDGE"
PS_MARK = "CELERITAS-TEMPLATE-" + "JOIN"          # 拆寫:本支不是模板
TAIL_RE = re.compile(r"^(?P<fam>.+)_v(?P<ver>\d{4})$")
BOOK_RE = re.compile(r"_SSOT_v\d{4}\.json$")
KNOWN_KINDS = {"K-PY-TAIL", "K-PY-NEW", "K-VERB", "K-PS1", "K-BOOK", "K-REQ", "K-STEP", "K-CASE", "K-ANY"}   # 本版會分類的改動種類


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


def tail(via: Path, pattern: str) -> Path | None:
    hits = [p for p in via.glob(pattern) if _vnum(p) >= 0]
    return max(hits, key=_vnum) if hits else None


def glob_rel(via: Path, pattern: str, hook: bool = False, ctx: dict | None = None) -> list:
    """符合樣式的 VIA 相對路徑:一般看磁碟;鉤模式只看 index(未暫存的檔不能改變要提交那一份的判定)。"""
    if not (hook and ctx):
        return sorted(p.relative_to(via).as_posix() for p in via.glob(pattern) if p.is_file())
    d = ctx["prefix"] + Path(pattern).parent.as_posix()
    names = [p[len(ctx["prefix"]):] for p in git(ctx["repo"], "ls-files", "--cached", "-z", "--", d).split("\0") if p]
    return sorted(p for p in names if fnmatch.fnmatch(p, pattern))


def tail_for(via: Path, pattern: str, hook: bool = False, ctx: dict | None = None) -> Path | None:
    """冊的尾版:一般看磁碟;鉤模式只從 index 裡的路徑挑。"""
    if not (hook and ctx):
        return tail(via, pattern)
    hits = [p for p in glob_rel(via, pattern, hook, ctx) if _vnum(p) >= 0]
    return via / max(hits, key=_vnum) if hits else None


def older_versions(via: Path, rel: str, ext: str, hook: bool = False, ctx: dict | None = None) -> list:
    """同家族比 rel 舊的版本(VIA 相對路徑,舊 → 新);鉤模式只看 index。"""
    m = TAIL_RE.match(Path(rel).stem)
    if not m:
        return []
    pat = (Path(rel).parent / (m.group("fam") + "_v*" + ext)).as_posix()
    return sorted((p for p in glob_rel(via, pat, hook, ctx) if 0 <= _vnum(p) < _vnum(rel)), key=_vnum)


def load_json(p: Path | None, text: str | None = None):
    try:
        return json.loads(text if text is not None else p.read_text(encoding="utf-8"))
    except (OSError, ValueError, AttributeError):
        return None


def git(repo: Path, *a, check=False) -> str:
    cp = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and cp.returncode:
        raise RuntimeError(cp.stderr.strip())
    return cp.stdout if cp.returncode == 0 else ""


def repo_of(via: Path) -> Path:
    top = git(via, "rev-parse", "--show-toplevel").strip()
    return Path(top) if top else via.parent


def prefix_of(repo: Path, via: Path) -> str:
    try:
        rel = via.resolve().relative_to(repo.resolve()).as_posix()
    except ValueError:
        return ""
    return "" if rel == "." else rel + "/"


def changes(via: Path, base: str = "origin/main", hook: bool = False) -> dict:
    """{VIA 相對路徑: 狀態 A/M/D/R}。對 merge-base(base, HEAD);一般 = 工作樹 + 未追蹤;hook = 已提交 + 已暫存。"""
    repo = repo_of(via)
    pre = prefix_of(repo, via)
    mb = git(repo, "merge-base", base, "HEAD").strip() or base
    out = {}
    cmd = ["diff", "--name-status", "--no-renames", "-z"] + (["--cached"] if hook else []) + [mb]
    tok = git(repo, *cmd).split("\0")                    # -z:路徑不加 C 式引號(中文檔名照原樣)· 狀態\0路徑\0
    for st, p in zip(tok[0::2], tok[1::2]):
        if st and p:
            out[p] = st[:1]
    if not hook:
        for p in git(repo, "ls-files", "--others", "--exclude-standard", "-z").split("\0"):
            if p:
                out.setdefault(p, "A")
    res = {}
    for p, st in out.items():
        if pre and not p.startswith(pre):
            continue
        res[p[len(pre):]] = st
    return {"mb": mb, "repo": repo, "prefix": pre, "files": res}


def read_now(via: Path, rel: str, hook: bool = False, ctx: dict | None = None) -> str:
    if hook and ctx:
        return git(ctx["repo"], "show", ":" + ctx["prefix"] + rel)
    try:
        return (via / rel).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def read_base(ctx: dict, rel: str) -> str:
    return git(ctx["repo"], "show", "%s:%s%s" % (ctx["mb"], ctx["prefix"], rel))


def book(via: Path, hook: bool = False, ctx: dict | None = None) -> dict:
    """連動冊尾版;鉤模式版本與內容都從 index 讀(未暫存的規則改動不能壓掉要提交那一份的檢查)。"""
    p = tail_for(via, BOOK_GLOB, hook, ctx)
    d = load_json(None, read_now(via, p.relative_to(via).as_posix(), hook, ctx)) if p else None
    return d if isinstance(d, dict) else {}


def exempt(rel: str, bk: dict, frozen: set) -> bool:
    return rel in frozen or any(fnmatch.fnmatch(rel, g) for g in bk.get("exempt_globs") or [])


def system_of(rel: str, bk: dict) -> str:
    for name, s in (bk.get("systems") or {}).items():
        if any(fnmatch.fnmatch(rel, g) for g in s.get("roots") or []):
            return name
    return "OTHER"


class Books:
    """這一輪要對照的冊(讀一次)。"""

    def __init__(self, via: Path, bk: dict, ctx: dict, hook: bool):
        b = bk.get("books") or {}
        self.via, self.bk, self.ctx, self.hook = via, bk, ctx, hook

        def j(key, glob_tail=True):
            pat = b.get(key)
            if not pat:
                return None, None
            p = tail_for(via, pat, hook, ctx) if glob_tail and "*" in pat else via / pat
            if p is None:
                return None, None
            rel = p.relative_to(via).as_posix()
            return rel, load_json(None, read_now(via, rel, hook, ctx))

        self.req_rel, self.req = j("requirements")
        self.inv_rel, self.inv = j("inventory")
        self.cont_rel, self.cont = j("continuity")
        self.comp_rel, self.comp = j("components")
        self.ack_rel, self.ack = j("ack_debt")
        self.comp_src = {r.get("source") for r in ((self.comp or {}).get("records") or []) if isinstance(r, dict)}
        cont = self.cont or {}
        self.cases = cont.get("test_cases") or {}
        self.work = cont.get("work_items") or []
        fz = cont.get("frozen_sources") or {}
        self.frozen = set(fz) if isinstance(fz, (dict, list)) else set()
        self.numbers = ""
        for rel in glob_rel(via, b.get("numbers") or "-", hook, ctx):          # 鉤模式讀 index 裡的編號冊
            self.numbers += read_now(via, rel, hook, ctx)
        self.locks = set()
        for ln in read_now(via, b.get("locks") or "-", hook, ctx).splitlines():  # 鎖定帳同上
            r = load_json(None, ln)
            if isinstance(r, dict):
                self.locks.add(r.get("path"))


def defs_of(src: str) -> tuple:
    """(定義名集合, 匯入根名集合);語法錯 = (None, None)。"""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return None, None
    names, imps = set(), set()

    def walk(node, pre=""):
        for n in ast.iter_child_nodes(node):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                q = pre + n.name
                names.add(q)
                walk(n, q + ".")
            elif not isinstance(n, (ast.Lambda,)):
                walk(n, pre) if isinstance(n, (ast.If, ast.Try, ast.With, ast.For, ast.While)) else None
    walk(tree)
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            imps.update(a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            imps.add(n.module.split(".")[0])
    return names, imps


VERB_RE = re.compile(r"^[a-z][a-z0-9-]{1,23}$")
COMMON_VERBS = {"help", "selftest", "test", "version"}      # 每支都有的通用動詞,不要求另列


def verbs_of(src: str) -> set:
    """動詞(語法樹):a[:1] == ["x"] · a[0] in ("x", …) · verb == "x" · VERBS = (…) · add_parser("x")。"""
    try:
        tree = ast.parse(src)
    except (SyntaxError, ValueError):
        return set()
    out = set()

    def strs(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            return [n.value]
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            return [e.value for e in n.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
        return []
    for n in ast.walk(tree):
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], (ast.Eq, ast.In)):
            left = n.left
            argv_like = (isinstance(left, ast.Subscript)
                         and (isinstance(left.value, ast.Name) and left.value.id in ("a", "argv", "args", "rest")
                              or isinstance(left.value, ast.Attribute) and left.value.attr == "argv")
                         and (isinstance(left.slice, ast.Slice) or isinstance(left.slice, ast.Constant) and isinstance(left.slice.value, int)))
            sub = argv_like or (isinstance(left, ast.Name) and left.id in ("verb", "cmd", "sub", "act", "action"))
            if sub:
                out.update(strs(n.comparators[0]))
        elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id.upper() in ("VERBS", "COMMANDS") for t in n.targets):
            out.update(strs(n.value))
            if isinstance(n.value, ast.Dict):
                out.update(k.value for k in n.value.keys if isinstance(k, ast.Constant) and isinstance(k.value, str))
        elif isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "add_parser" and n.args:
            out.update(strs(n.args[0]))
    return {v for v in out if VERB_RE.match(v) and v not in COMMON_VERBS}


def new_verbs(via: Path, rel: str, src: str, hook: bool = False, ctx: dict | None = None) -> set:
    if not TAIL_RE.match(Path(rel).stem):
        return set()
    old = set()
    for p in older_versions(via, rel, ".py", hook, ctx):
        old |= verbs_of(read_now(via, p, hook, ctx))
    return verbs_of(src) - old


def classify(via: Path, ctx: dict, bk: dict, B: Books) -> list:
    """改動 → [(kind, 目標, 系統)];目標是檔或冊內代碼。"""
    items = []
    for rel, st in sorted(ctx["files"].items()):
        if st == "D" or exempt(rel, bk, B.frozen):
            continue
        sysn = system_of(rel, bk)
        name = Path(rel).name
        if st == "A" and name.endswith(".py"):
            m = TAIL_RE.match(Path(rel).stem)
            items.append(("K-PY-TAIL" if m else "K-PY-NEW", rel, sysn))
            if m and m.group("fam") in (bk.get("command_families") or {}):
                for v in sorted(new_verbs(via, rel, read_now(via, rel, B.hook, ctx), B.hook, ctx)):
                    items.append(("K-VERB", "%s:%s" % (rel, v), sysn))
        elif st == "A" and name.lower().endswith(".ps1"):
            items.append(("K-PS1", rel, sysn))
        elif st == "A" and BOOK_RE.search(name):
            items.append(("K-BOOK", rel, sysn))
    # 冊內新代碼:尾版現在 vs base 的尾版
    def codes_new(pattern, pick):
        now_p = tail_for(via, pattern, B.hook, ctx)
        if now_p is None:
            return set()
        now = load_json(None, read_now(via, now_p.relative_to(via).as_posix(), B.hook, ctx)) or {}
        base_names = [ln.split("\t")[-1] for ln in git(ctx["repo"], "ls-tree", "-r", "--name-only", ctx["mb"], "--",
                                                   ctx["prefix"] + str(Path(pattern).parent)).splitlines()]
        cand = sorted((p for p in base_names if fnmatch.fnmatch(p[len(ctx["prefix"]):], pattern)), key=_vnum)
        old = load_json(None, read_base(ctx, cand[-1][len(ctx["prefix"]):])) if cand else {}
        return pick(now) - pick(old or {})

    req_pat = (bk.get("books") or {}).get("requirements")
    if req_pat:
        for c in sorted(codes_new(req_pat, lambda d: {r.get("code") for r in d.get("requirements") or [] if isinstance(r, dict)})):
            items.append(("K-REQ", c, c.split("-REQ")[0]))
    for sysn, s in (bk.get("systems") or {}).items():
        if s.get("workflow_book"):
            def steps(d):
                return {st.get("code") for w in d.get("workflows") or [] for st in w.get("steps") or [] if isinstance(st, dict)}
            for c in sorted(codes_new(s["workflow_book"], steps)):
                items.append(("K-STEP", c, sysn))
    if B.cont_rel:
        old = load_json(None, read_base(ctx, B.cont_rel)) or {}
        for k in sorted(set(B.cases) - set(old.get("test_cases") or {})):
            items.append(("K-CASE", k, "VCGC"))
    return items


def case_covers(rel: str, cases: dict) -> list:
    name, stem = Path(rel).name, Path(rel).stem
    m = TAIL_RE.match(stem)
    fam, ver = (m.group("fam"), "v" + m.group("ver")) if m else (stem, "")
    hit = []
    for k, c in cases.items():
        if not isinstance(c, dict):
            continue
        argv = " ".join(str(x) for x in c.get("argv") or [])
        deps = c.get("dependencies") or []
        marker = str(c.get("success_marker") or "")
        if name in argv or rel in deps or stem in marker or (ver and fam in argv and "%s %s" % (fam, ver) in marker):
            hit.append(k)
    return hit


def need_ok(need: str, kind: str, target: str, sysn: str, via: Path, ctx: dict, bk: dict, B: Books) -> tuple:
    """(燈, 說明);燈 GREEN = 在。"""
    spec = (bk.get("needs") or {}).get(need) or {}
    miss = spec.get("lamp", "YELLOW")
    sysd = (bk.get("systems") or {}).get(sysn) or {}
    if need == "bridge":
        head = read_now(via, target, B.hook, ctx).splitlines()[:8]
        return ("GREEN", "") if any(PY_MARK in ln for ln in head) else (miss, "前 8 行沒有橋章")
    if need == "component":
        return ("GREEN", "") if target in B.comp_src else (miss, "元件冊沒有 source = 這個路徑")
    if need == "number":
        keys = ('"source":' + json.dumps(target, ensure_ascii=False), '"source": ' + json.dumps(target, ensure_ascii=False))
        return ("GREEN", "") if any(k in B.numbers for k in keys) else (miss, "編號冊沒有這支")
    if need == "handoff_case":
        hit = case_covers(target, B.cases)
        return ("GREEN", ",".join(hit[:3])) if hit else (miss, "沒有交接案點到這一版")
    if need == "requirement":
        name = Path(target).name
        for r in (B.req or {}).get("requirements") or []:
            if isinstance(r, dict) and (name in (r.get("modules") or []) or any(name in str(h) for h in r.get("homes") or [])):
                return "GREEN", r.get("code", "")
        return ("GRAY", "%s 自己的冊(VCGC 只讀,不代補)" % sysn) if sysd.get("owner") not in ("VCGC", None) and sysn == "VRN" else (miss, "需求冊尾版沒有需求寫到這支")
    if need == "lock":
        return ("GREEN", "") if target in B.locks else (miss, "鎖定帳還沒有(驗過才鎖)")
    if need == "ps_stamp":
        acked = {str(f).replace("\\", "/") for f in (B.ack or {}).get("files") or []}
        acked |= {str(e.get("file", e) if isinstance(e, dict) else e).replace("\\", "/") for e in (B.ack or {}).get("files_added") or []}
        if PS_MARK in read_now(via, target, B.hook, ctx) or target in acked:
            return "GREEN", ""
        return miss, "沒有模板章,也不在既有債帳"
    if need == "book_prior":
        d = load_json(None, read_now(via, target, B.hook, ctx)) or {}
        if _vnum(target) == 100:
            return "GREEN", "第一版"
        prev = older_versions(via, target, ".json", B.hook, ctx)
        want = Path(prev[-1]).name if prev else None
        return ("GREEN", "") if want and d.get("prior") == want else (miss, "prior = %s,應為 %s" % (d.get("prior"), want))
    if need in ("number_req", "number_stp"):
        return ("GREEN", "") if ('"name":"%s ' % target) in B.numbers or ('"name": "%s ' % target) in B.numbers else (miss, "編號冊沒有這個代碼")
    if need == "inventory_workflow":
        if not sysd.get("inventory_workflow"):
            return "GREEN", "此系統不要求"
        return ("GREEN", "") if target in (((B.inv or {}).get("coverage") or {}).get("workflow") or {}) else (miss, "盤點冊 coverage.workflow 沒有")
    if need == "inventory_case":
        return ("GREEN", "") if target in (((B.inv or {}).get("coverage") or {}).get("case") or {}) else (miss, "盤點冊 coverage.case 沒有")
    if need == "verb_listed":
        rel, verb = target.rsplit(":", 1)
        fam = TAIL_RE.match(Path(rel).stem).group("fam")
        how = ((bk.get("command_families") or {}).get(fam) or {}).get("listing")
        if how == "inventory.coverage.verb":
            return ("GREEN", "") if verb in (((B.inv or {}).get("coverage") or {}).get("verb") or {}) else (miss, "盤點冊 coverage.verb 沒有 %s" % verb)
        try:
            doc = ast.get_docstring(ast.parse(read_now(via, rel, B.hook, ctx))) or ""
        except (SyntaxError, ValueError):
            doc = ""
        return ("GREEN", "") if re.search(r"(?<![\w-])%s(?![\w-])" % re.escape(verb), doc) else (miss, "說明沒寫到新動詞 %s" % verb)
    if need == "work_item":
        return ("GREEN", "") if any(isinstance(w, dict) and w.get("case") == target for w in B.work) else (miss, "交接冊 work_items 沒有 case = 這個案")
    return "GRAY", "冊上有這項,本版沒有判法"


def uncommitted_systems(via: Path, ctx: dict, bk: dict, hook: bool = False, frozen: set = frozenset()) -> set:
    """有沒提交進 HEAD 的改動的系統(一般 = 工作樹 + 未追蹤;鉤模式 = 已暫存)。圖快照只記到 HEAD,這些改動一定沒進圖。"""
    pre = ctx["prefix"]
    cmd = ["diff", "--name-only", "-z"] + (["--cached"] if hook else []) + ["HEAD"]
    paths = [p for p in git(ctx["repo"], *cmd).split("\0") if p]
    if not hook:
        paths += [p for p in git(ctx["repo"], "ls-files", "--others", "--exclude-standard", "-z").split("\0") if p]
    out = set()
    for p in paths:
        if pre and not p.startswith(pre):
            continue
        rel = p[len(pre):]
        if not exempt(rel, bk, frozen):
            out.add(system_of(rel, bk))
    return out


def graph_findings(via: Path, ctx: dict, bk: dict, touched: set, dirty: set = frozenset()) -> list:
    out = []
    pat = (bk.get("books") or {}).get("graph_snapshot") or ""
    head = git(ctx["repo"], "rev-parse", "HEAD").strip()
    for sysn in sorted(touched):
        g = ((bk.get("systems") or {}).get(sysn) or {}).get("graph")
        if not g:
            continue
        snap = load_json(via / pat.format(sys=g)) if pat else None
        if not isinstance(snap, dict):
            out.append({"lamp": "GRAY", "need": "graph", "target": g, "why": "沒有圖快照", "fix": "via-graph build --sys %s" % g})
        elif (snap.get("source_commit") or "") != head:
            out.append({"lamp": "INFO", "need": "graph", "target": g, "why": "圖快照是 %s,改動在其後" % (snap.get("source_commit") or "—")[:12],
                        "fix": "via-graph build --sys %s" % g})
        elif sysn in dirty:                                       # 快照 = HEAD,但這個系統有沒提交的改動 → 圖照樣過期
            out.append({"lamp": "INFO", "need": "graph", "target": g, "why": "圖快照是 HEAD,但 %s 有未提交的改動" % sysn,
                        "fix": "via-graph build --sys %s" % g})
    return out


def run_check(via: Path = VIA, base: str = "origin/main", hook: bool = False) -> dict:
    ctx = changes(via, base, hook)
    bk = book(via, hook, ctx)
    if not bk:
        return {"tool": TAG, "lamp": "RED", "findings": [{"lamp": "RED", "need": "book", "target": BOOK_GLOB, "why": "連動冊不在" + ("(index)" if hook else ""), "fix": "git pull"}],
                "counts": {"should": 0, "done": 0, "skipped": []}, "ctx": ctx, "items": [], "touched": []}
    B = Books(via, bk, ctx, hook)
    kinds = {k["id"]: k for k in bk.get("kinds") or []}
    items = classify(via, ctx, bk, B)
    findings, done, touched = [], 0, set()
    skipped = sorted(r for r, st in ctx["files"].items() if st != "D" and exempt(r, bk, B.frozen))
    for kind, target, sysn in items:
        touched.add(sysn)
        for need in (kinds.get(kind) or {}).get("needs") or []:
            lamp, why = need_ok(need, kind, target, sysn, via, ctx, bk, B)
            done += 1
            if lamp != "GREEN":
                findings.append({"lamp": lamp, "need": need, "kind": kind, "target": target, "system": sysn, "why": why,
                                 "fix": ((bk.get("needs") or {}).get(need) or {}).get("fix", "")})
    for rel, st in ctx["files"].items():
        if not exempt(rel, bk, B.frozen):                         # 刪檔也算動到那個系統(圖要重建);要讀內容的檢查照舊不看刪檔
            touched.add(system_of(rel, bk))
    any_needs = (kinds.get("K-ANY") or {}).get("needs") or []        # 整輪一次的連動項:冊上寫了就一定查,不靠 classify
    rfiles = round_files(ctx, skipped, bk)
    if rfiles:
        for need in any_needs:
            done += 1
            spec = (bk.get("needs") or {}).get(need) or {}
            if need == "graph":
                findings += graph_findings(via, ctx, bk, touched, uncommitted_systems(via, ctx, bk, hook, B.frozen))
            elif need == "record":
                fp = round_fingerprint(via, ctx, rfiles, hook)
                if not recorded(via, bk, fp, hook, ctx):
                    findings.append({"lamp": spec.get("lamp", "INFO"), "need": "record", "kind": "K-ANY", "target": ledger_rel(bk), "system": "VCGC",
                                     "why": "這一輪(指紋 %s)還沒寫進改動紀錄帳" % fp, "fix": spec.get("fix", "")})
            else:
                findings.append({"lamp": "GRAY", "need": need, "kind": "K-ANY", "target": "-", "system": "VCGC",
                                 "why": "冊上有這項,本版沒有判法", "fix": spec.get("fix", "")})
    for kid in sorted(set(kinds) - KNOWN_KINDS):                   # 冊上有、本版認不得的改動種類:照列灰,不默默略過
        findings.append({"lamp": "GRAY", "need": "kind", "kind": kid, "target": kid, "system": "VCGC",
                         "why": "連動冊有這種改動,本版沒有分類判法(未查)", "fix": "ChangeSync 出新版號補判法"})
    lamp = max((f["lamp"] for f in findings), key=lambda x: ORDER[x], default="GREEN")
    return {"tool": TAG, "lamp": lamp, "base": ctx["mb"][:12], "hook": hook, "items": items, "findings": findings,
            "touched": sorted(touched), "counts": {"should": len(ctx["files"]), "done": len(ctx["files"]) - len(skipped), "skipped": skipped},
            "checks": done, "ctx": ctx}


def ast_delta(via: Path, ctx: dict, rel: str, st: str, hook: bool) -> dict | None:
    now_defs, now_imp = defs_of(read_now(via, rel, hook, ctx))
    if now_defs is None:
        return {"ast": "SYNTAX"}
    if st == "A":
        prev = older_versions(via, rel, ".py", hook, ctx)
        old_src = read_now(via, prev[-1], hook, ctx) if prev else ""
        against = Path(prev[-1]).name if prev else None
    else:
        old_src, against = read_base(ctx, rel), "base"
    old_defs, old_imp = defs_of(old_src) if old_src else (set(), set())
    old_defs, old_imp = old_defs or set(), old_imp or set()
    add, rem = sorted(now_defs - old_defs), sorted(old_defs - now_defs)
    return {"vs": against, "+": add[:12], "-": rem[:12], "n+": len(add), "n-": len(rem),
            "imp+": sorted(now_imp - old_imp)[:8], "imp-": sorted(old_imp - now_imp)[:8]}


def ledger_rel(bk: dict) -> str:
    return (bk.get("books") or {}).get("change_record") or "docs/handoff/daily/VIA_ChangeRecord_Ledger_v0100.jsonl"


def round_files(ctx: dict, skipped, bk: dict) -> dict:
    """這一輪算進紀錄的改動:扣掉豁免與改動紀錄帳自己。"""
    led = ledger_rel(bk)
    return {k: v for k, v in ctx["files"].items() if k not in set(skipped) and k != led}


def round_fingerprint(via: Path, ctx: dict, files: dict, hook: bool = False) -> str:
    """內容雜湊(先統一 LF)+ HEAD + base:只有真的同一輪才去重。check 與 record 共用同一把。"""
    ident = [(k, v, hashlib.sha256(read_now(via, k, hook, ctx).replace("\r\n", "\n").encode("utf-8", "replace")).hexdigest()[:16] if v != "D" else "")
             for k, v in sorted(files.items())]
    head_sha = git(ctx["repo"], "rev-parse", "HEAD").strip()
    return hashlib.sha256(json.dumps([head_sha, ctx["mb"], ident], ensure_ascii=False).encode()).hexdigest()[:16]


def recorded(via: Path, bk: dict, fp: str, hook: bool = False, ctx: dict | None = None) -> bool:
    for ln in read_now(via, ledger_rel(bk), hook, ctx).splitlines():
        if (load_json(None, ln) or {}).get("fingerprint") == fp:
            return True
    return False


def record(via: Path = VIA, base: str = "origin/main", hook: bool = False, r: dict | None = None) -> dict:
    r = r or run_check(via, base, hook)
    ctx = r.pop("ctx")
    bk = book(via, hook, ctx)                                       # 跟 check 同一本規則(鉤模式從 index 讀)
    led_rel = ledger_rel(bk)
    led = via / led_rel
    files = round_files(ctx, r["counts"]["skipped"], bk)
    fp = round_fingerprint(via, ctx, files, hook)
    if recorded(via, bk, fp):
        return {"written": False, "fingerprint": fp, "why": "同一輪已記過"}
    py = {k: ast_delta(via, ctx, k, v, hook) for k, v in sorted(files.items()) if k.endswith(".py") and v != "D"}
    row = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "head": git(ctx["repo"], "rev-parse", "--short=9", "HEAD").strip(),
           "base": ctx["mb"][:9], "fingerprint": fp,
           "files": {"A": sum(v == "A" for v in files.values()), "M": sum(v == "M" for v in files.values()), "D": sum(v == "D" for v in files.values())},
           "kinds": {k: sum(1 for i in r["items"] if i[0] == k) for k in sorted({i[0] for i in r["items"]})},
           "touched": r["touched"], "py_delta": {k: v for k, v in list(py.items())[:30]}, "py_more": max(0, len(py) - 30),
           "missing": [f"{f['need']}:{f['target']}" for f in r["findings"] if f["lamp"] in ("YELLOW", "RED")][:40],
           "graph_stale": sorted({f["target"] for f in r["findings"] if f["need"] == "graph"}), "lamp": r["lamp"], "tool": TAG}
    led.parent.mkdir(parents=True, exist_ok=True)
    with open(led, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"written": True, "fingerprint": fp, "ledger": led.relative_to(via).as_posix(), "py": len(py)}


def link(via: Path, what: str) -> dict:
    bk = book(via)
    stem = Path(what).stem
    m = TAIL_RE.match(stem)
    fam = m.group("fam") if m else stem
    files = sorted((p for p in via.rglob(fam + "_v*.py") if "VIA_RetiredEngines" not in p.parts and "intake" not in p.parts), key=_vnum)
    rel = files[-1].relative_to(via).as_posix() if files else what
    sysn = system_of(rel, bk)
    sysd = (bk.get("systems") or {}).get(sysn) or {}
    mgr = tail(via, sysd["manager"]) if sysd.get("manager") else None
    steps = []
    for s in (bk.get("systems") or {}).values():
        wb = tail(via, s["workflow_book"]) if s.get("workflow_book") else None
        for w in (load_json(wb) or {}).get("workflows") or [] if wb else []:
            for st in w.get("steps") or []:
                eng = st.get("engine")
                engs = eng if isinstance(eng, list) else [eng]
                if any(e and (fam in str(e)) for e in engs):
                    steps.append(st.get("code"))
    ctx = {"repo": repo_of(via), "prefix": "", "mb": "HEAD", "files": {}}
    B = Books(via, bk, ctx, False)
    cases = [k for k, c in B.cases.items() if isinstance(c, dict) and (fam in " ".join(map(str, c.get("argv") or [])) or any(fam in str(d) for d in c.get("dependencies") or []))]
    reqs = [r.get("code") for r in (B.req or {}).get("requirements") or [] if isinstance(r, dict) and any(fam in str(x) for x in (r.get("modules") or []) + (r.get("homes") or []))]
    stations = [s.get("id") for s in (B.inv or {}).get("stations") or [] if isinstance(s, dict) and fam in json.dumps(s, ensure_ascii=False)]
    nums = sorted(set(re.findall(r'"code":"(VIA-[A-Z0-9-]+)","full":"[^"]*?' + re.escape(fam), B.numbers)))
    return {"family": fam, "tail": rel, "versions": len(files), "system": sysn, "owner": sysd.get("owner"),
            "manager": mgr.relative_to(via).as_posix() if mgr else None, "workflow_steps": steps, "handoff_cases": cases,
            "requirements": reqs, "stations": stations, "numbers": nums[-5:], "locked": rel in B.locks, "graph": sysd.get("graph"),
            "note": sysd.get("note")}


def _console(via: Path) -> Path | None:
    return tail(via, "supportive modules/registry/CGC_MDL149_VeritasCentralGovernanceConsole_v*.py")


def _run_console(via: Path, *a, timeout=1500) -> tuple:
    v = _console(via)
    if v is None:
        return 3, "主控台不在"
    env = dict(os.environ, VIA_FROM_VCGC="YES")
    cp = subprocess.run([sys.executable, str(v), *a], capture_output=True, text=True, encoding="utf-8", errors="replace",
                        cwd=str(repo_of(via)), env=env, timeout=timeout)
    return cp.returncode, cp.stdout + cp.stderr


def dup_keys(via: Path, bk: dict) -> int:
    d = load_json(via / ((bk.get("books") or {}).get("components") or "-")) or {}
    seen, dup = set(), 0
    for r in d.get("records") or []:
        k = r.get("key") if isinstance(r, dict) else None
        dup += k in seen
        seen.add(k)
    return dup


def _build_graph(via: Path, sysname: str) -> int:
    hub = tail(via, "VCGC_CommandHub_v*.py")
    if hub is None:
        return 3
    return subprocess.run([sys.executable, str(hub), "graph", "build", "--sys", sysname], cwd=str(via)).returncode


def _worse(a: int, b: int) -> int:
    """結束碼取較嚴重的一個:1(紅)> 2(黃)> 0(綠)。"""
    rank = {0: 0, 2: 1, 1: 2}
    return a if rank.get(a, 2) >= rank.get(b, 2) else b


def apply(via: Path = VIA, base: str = "origin/main", graph: bool = False) -> int:
    r = run_check(via, base)
    bk = book(via)
    need = {f["need"] for f in r["findings"] if f["lamp"] in ("YELLOW", "RED")}
    worst = 0
    if "component" in need:
        d = dup_keys(via, bk)
        rc, out = _run_console(via, "registry-sync")
        m = re.search(r"撞號 (\d+) 筆", out)
        clash = int(m.group(1)) if m else -1
        if d or clash != 0:
            print(f"[{TAG}] [RED] registry-sync 不套用:元件冊重複 key {d} · 乾跑撞號 {clash}(要 0 / 0;先查來源,不讓它改發號)")
            return 1
        rc, out = _run_console(via, "registry-sync", "--apply")
        print(f"[{TAG}] registry-sync --apply rc {rc} · " + next((ln.strip() for ln in out.splitlines() if "元件自動編號冊" in ln), "")[:160])
        worst = _worse(worst, 0 if rc in (0, 2) else 1)
    if need & {"number", "number_req", "number_stp"}:
        ctx = r["ctx"]
        files = [f["target"] for f in r["findings"] if f["need"] == "number"]
        books = bk.get("books") or {}
        if "number_req" in need and books.get("requirements"):
            p = tail(via, books["requirements"])
            files += [p.relative_to(via).as_posix()] if p else []
        for f in r["findings"]:
            if f["need"] == "number_stp":
                wb = ((bk.get("systems") or {}).get(f.get("system")) or {}).get("workflow_book")
                p = tail(via, wb) if wb else None
                if p and p.relative_to(via).as_posix() not in files:
                    files.append(p.relative_to(via).as_posix())
        committed = [f for f in files if git(ctx["repo"], "ls-files", "--error-unmatch", ctx["prefix"] + f).strip()
                     and not git(ctx["repo"], "status", "--porcelain", "--", ctx["prefix"] + f).strip()]
        if committed:
            rc, out = _run_console(via, "run", "CGC_MDL237_NumberingSystem", "--apply", "--scope", *committed)
            print(f"[{TAG}] 編號 {len(committed)} 支 rc {rc} · " + next((ln.strip() for ln in out.splitlines() if "編號只增稽核" in ln), "")[:160])
            if rc not in (0, 2):                                            # 2 = 稽核黃(冊內不一致)照舊算完成;其餘 = 編號沒做完
                print(f"[{TAG}] [RED] 編號子行程 rc {rc}:編號沒完成")
                worst = 1
        if len(committed) < len(files):
            print(f"[{TAG}] [YELLOW] {len(files) - len(committed)} 支還沒提交 → 先提交再編號(CGC_MDL237 規則)")
    for f in r["findings"]:
        if f["need"] == "graph":
            if graph:
                hub = tail(via, "VCGC_CommandHub_v*.py")
                rc = _build_graph(via, f["target"])
                print(f"[{TAG}] 建圖 {f['target']} rc {rc}")
                if rc != 0:
                    print(f"[{TAG}] [RED] 建圖 {f['target']} 沒完成(rc {rc}{' · 找不到 Hub' if rc == 3 else ''})")
                    worst = _worse(worst, 1)
            else:
                print(f"[{TAG}] [圖] {f['target']}:{f['fix']}(apply --graph 才自動建)")
    left = [f for f in run_check(via, base)["findings"] if f["lamp"] in ("YELLOW", "RED")]
    auto = {"component", "number", "number_req", "number_stp"}
    for f in left:
        if f["need"] in auto:
            print(f"[{TAG}] [YELLOW] 自動項沒補上:{f['need']} · {f['target']} → {f['fix']}")
            worst = _worse(worst, 2)
        else:
            print(f"[{TAG}] 要寫內容(不代寫):{f['need']} · {f['target']} → {f['fix']}")
    print(f"[{TAG}] record " + json.dumps(record(via, base), ensure_ascii=False))
    return worst


def show(r: dict, as_json: bool = False) -> int:
    rc = {"GREEN": 0, "INFO": 0, "GRAY": 0, "YELLOW": 2, "RED": 1}[r["lamp"]]
    if as_json:
        r = dict(r)
        r.pop("ctx", None)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return rc
    c = r["counts"]
    print(f"[{TAG}] {r['lamp']} · 對 {r.get('base', '—')}{' · 要提交的那一份' if r.get('hook') else ''} · 應掃 {c['should']} · 已掃 {c['done']} · 略過 {len(c['skipped'])}"
          f" · 連動項 {len(r.get('items') or [])} 種 / 查 {r.get('checks', 0)} 項 · 缺 {sum(f['lamp'] in ('YELLOW', 'RED') for f in r['findings'])}")
    for f in sorted(r["findings"], key=lambda f: -ORDER[f["lamp"]])[:60]:
        print(f"  {f['lamp']:6} {f['need']:18} {f['target']}  ({f['why']}) → {f['fix']}")
    return rc


# ----------------------------------------------------------------------------------------------- selftest
def selftest() -> int:
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' (' + note + ')') if note else ''}", flush=True)

    print(f"=== {TAG} 自測(暫存 git 倉,不吃本機狀態)===")
    real = tail(VIA, BOOK_GLOB)
    chk("① 連動冊尾版在而且讀得到(kinds · needs · systems)", real is not None and bool(book(VIA).get("kinds")), real.name if real else "-")
    chk("② 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        via = repo / VIA_DIR
        reg = via / "supportive modules" / "registry"
        (reg / "VIA_NumberBooks").mkdir(parents=True)
        (via / "docs" / "handoff" / "daily").mkdir(parents=True)
        bk = json.loads(real.read_text(encoding="utf-8"))
        (reg / "VIA_ChangeLinkage_SSOT_v0100.json").write_text(json.dumps(bk, ensure_ascii=False), encoding="utf-8")
        wj = lambda p, d: p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        wj(reg / "VIA_Requirements_SSOT_v0100.json", {"requirements": [{"code": "VCGC-REQ001", "modules": []}]})
        wj(reg / "VIA_Workflow_VCGC_SSOT_v0100.json", {"workflows": [{"code": "VCGC-WKF001", "steps": [{"code": "VCGC-WKF001-STP001", "engine": "x"}]}]})
        wj(reg / "VIA_VCGC_FunctionInventory_SSOT_v0100.json", {"stations": [], "coverage": {"case": {}, "workflow": {"VCGC-WKF001-STP001": {}}}})
        wj(reg / "VIA_Handoff_Continuity_SSOT_v0100.json", {"test_cases": {}, "work_items": [], "frozen_sources": {}})
        wj(reg / "VIA_Component_Inventory_SSOT_v0100.json", {"records": []})
        (reg / "VIA_NumberBooks" / "VIA_NumberBook_MDL_v0100.jsonl").write_text("", encoding="utf-8")
        (reg / "CGC_MDL999_Demo_v0100.py").write_text("def a():\n    pass\n", encoding="utf-8")
        g = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, text=True)
        g("init", "-q", "-b", "main")
        g("add", "-A")
        g("commit", "-q", "-m", "base")
        g("branch", "base")
        # 一輪改動:新尾版(沒橋) · 新 PS(沒章) · 新冊版(沒 prior) · 新需求 · 新步 · 新交接案 · 一個豁免路徑
        (reg / "CGC_MDL999_Demo_v0101.py").write_bytes(b"#!/usr/bin/env python3\r\nimport json\r\ndef a():\r\n    pass\r\ndef b():\r\n    pass\r\n")
        (via / "Invoke-Demo-v0100.ps1").write_text("Write-Host hi\n", encoding="utf-8")
        wj(reg / "VIA_Requirements_SSOT_v0101.json", {"requirements": [{"code": "VCGC-REQ001", "modules": []}, {"code": "VCGC-REQ002", "modules": []}]})
        wj(reg / "VIA_Workflow_VCGC_SSOT_v0101.json", {"prior": "VIA_Workflow_VCGC_SSOT_v0100.json",
                                                       "workflows": [{"code": "VCGC-WKF001", "steps": [{"code": "VCGC-WKF001-STP001", "engine": "x"},
                                                                                                    {"code": "VCGC-WKF001-STP002", "engine": "supportive modules/registry/CGC_MDL999_Demo_v*.py"}]}]})
        wj(reg / "VIA_Handoff_Continuity_SSOT_v0100.json", {"test_cases": {"C-demo-v0101": {"argv": ["CGC_MDL999_Demo", "--selftest"], "success_marker": "CGC_MDL999_Demo v0101 PASS"}},
                                                            "work_items": [], "frozen_sources": {}})
        (via / "supportive modules" / "intake").mkdir()
        (via / "supportive modules" / "intake" / "Junk_v0100.py").write_text("x=1\n", encoding="utf-8")
        r = run_check(via, "base")
        miss = {(f["need"], f["target"]) for f in r["findings"] if f["lamp"] in ("YELLOW", "RED")}
        T = "supportive modules/registry/CGC_MDL999_Demo_v0101.py"
        want = {("bridge", T), ("component", T), ("number", T), ("requirement", T), ("ps_stamp", "Invoke-Demo-v0100.ps1"),
                ("book_prior", "supportive modules/registry/VIA_Requirements_SSOT_v0101.json"), ("number_req", "VCGC-REQ002"),
                ("number_stp", "VCGC-WKF001-STP002"), ("inventory_workflow", "VCGC-WKF001-STP002"), ("inventory_case", "C-demo-v0101"),
                ("work_item", "C-demo-v0101")}
        chk("③ 一輪改動的缺項全點到(橋 · 元件 · 編號 · 需求 · PS 章 · 冊 prior · 需求號 · 步號 · 盤點步 · 盤點案 · work_item)",
            want <= miss, f"漏 {sorted(want - miss)}")
        chk("④ 交接案用「家族 + 版號」的標記也算點到這一版(不誤報)", ("handoff_case", T) not in miss)
        chk("⑤ 豁免路徑(收容夾)不查;三數對得上(應掃 = 已掃 + 略過)",
            "supportive modules/intake/Junk_v0100.py" in r["counts"]["skipped"] and not any("intake" in f["target"] for f in r["findings"])
            and r["counts"]["should"] == r["counts"]["done"] + len(r["counts"]["skipped"]))
        chk("⑥ 有缺 → 黃(rc 2),不是綠", r["lamp"] == "YELLOW" and show(dict(r, ctx=None)) == 2)
        # 補齊
        (reg / "CGC_MDL999_Demo_v0101.py").write_text("#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n# [VIA:ACCEL-BRIDGE:v0111]\nimport json\ndef a():\n    pass\ndef b():\n    pass\n", encoding="utf-8")
        (via / "Invoke-Demo-v0100.ps1").write_text("# " + PS_MARK + "\nWrite-Host hi\n", encoding="utf-8")
        wj(reg / "VIA_Requirements_SSOT_v0101.json", {"prior": "VIA_Requirements_SSOT_v0100.json",
                                                      "requirements": [{"code": "VCGC-REQ001", "modules": []}, {"code": "VCGC-REQ002", "modules": ["CGC_MDL999_Demo_v0101.py"]}]})
        wj(reg / "VIA_Component_Inventory_SSOT_v0100.json", {"records": [{"key": "module|CGC_MDL999_Demo", "source": T, "code": "VIA-MDL-0001"}]})
        (reg / "VIA_NumberBooks" / "VIA_NumberBook_MDL_v0100.jsonl").write_text(
            json.dumps({"code": "VIA-VCGC-MDL0001", "full": "VIA-VCGC-MDL0001 CGC_MDL999_Demo_v0101", "name": "CGC_MDL999_Demo_v0101", "source": T}, separators=(",", ":")) + "\n"
            + json.dumps({"code": "VIA-VCGC-REQ002", "name": "VCGC-REQ002 x"}, separators=(",", ":")) + "\n"
            + json.dumps({"code": "VIA-VCGC-WKF001-STP002", "name": "VCGC-WKF001-STP002 y"}, separators=(",", ":")) + "\n", encoding="utf-8")
        wj(reg / "VIA_VCGC_FunctionInventory_SSOT_v0100.json", {"stations": [{"id": "C-demo-v0101", "argv": ["CGC_MDL999_Demo"]}],
                                                                "coverage": {"case": {"C-demo-v0101": {}}, "workflow": {"VCGC-WKF001-STP001": {}, "VCGC-WKF001-STP002": {}}}})
        wj(reg / "VIA_Handoff_Continuity_SSOT_v0100.json", {"test_cases": {"C-demo-v0101": {"argv": ["CGC_MDL999_Demo", "--selftest"], "success_marker": "CGC_MDL999_Demo v0101 PASS"}},
                                                            "work_items": [{"id": "VCGC-REQ002:C-demo-v0101", "case": "C-demo-v0101", "state": "PENDING"}], "frozen_sources": {}})
        r2 = run_check(via, "base")
        left = [(f["need"], f["target"]) for f in r2["findings"] if f["lamp"] in ("YELLOW", "RED")]
        chk("⑦ 補齊後缺 0(圖 / 鎖只是資訊)", not left and r2["lamp"] in ("GREEN", "INFO", "GRAY"), f"{left}")
        rec1, rec2 = record(via, "base"), record(via, "base")
        led = via / "docs" / "handoff" / "daily" / "VIA_ChangeRecord_Ledger_v0100.jsonl"
        rows = [json.loads(x) for x in led.read_text(encoding="utf-8").splitlines()]
        d = rows[-1]["py_delta"].get(T) or {}
        chk("⑧ record 寫一列 · 同一輪不重寫 · AST 增減對前版(+b · 匯入 +json)",
            rec1["written"] and not rec2["written"] and len(rows) == 1 and d.get("+") == ["b"] and d.get("imp+") == ["json"] and d.get("vs") == "CGC_MDL999_Demo_v0100.py", f"{d}")
        card = link(via, "CGC_MDL999_Demo")
        chk("⑨ link 卡:系統 · 尾版 · 工作流步 · 交接案 · 需求 · 盤點站 · 編號",
            card["system"] == "VCGC" and card["tail"] == T and card["workflow_steps"] == ["VCGC-WKF001-STP002"] and card["handoff_cases"] == ["C-demo-v0101"]
            and card["requirements"] == ["VCGC-REQ002"] and card["stations"] == ["C-demo-v0101"] and card["numbers"] == ["VIA-VCGC-MDL0001"], f"{card}")
        # 鉤模式:只看已暫存;工作樹後來加的新檔不算
        g("add", "-A")
        (via / "Invoke-Late-v0100.ps1").write_text("Write-Host late\n", encoding="utf-8")
        rh = run_check(via, "base", hook=True)
        chk("⑩ 鉤模式只看要提交的那一份(未暫存的新 PS 不算)", not any(f["target"] == "Invoke-Late-v0100.ps1" for f in rh["findings"])
            and any(f["target"] == "Invoke-Late-v0100.ps1" for f in run_check(via, "base")["findings"]))
        (via / "VCGC_CommandHub_v0100.py").write_text('"""hub: old"""\ndef main(a):\n    if a[:1] == ["old"]:\n        return 0\n', encoding="utf-8")
        g("add", "VeritasIntelligenceAnalytics/VCGC_CommandHub_v0100.py")
        g("commit", "-q", "-m", "hub v0100")
        g("branch", "-f", "base")
        hub = "VCGC_CommandHub_v0101.py"
        (via / hub).write_text('"""hub: old"""\ndef main(a):\n    if a[:1] == ["old"]:\n        return 0\n    if a[0] in ("via-boot",):\n        return 1\n', encoding="utf-8")
        v1 = {f["target"] for f in run_check(via, "base")["findings"] if f["need"] == "verb_listed"}
        (via / hub).write_text('"""hub: old · via-boot(一行啟動)"""\ndef main(a):\n    if a[:1] == ["old"]:\n        return 0\n    if a[0] in ("via-boot",):\n        return 1\n', encoding="utf-8")
        v2 = {f["target"] for f in run_check(via, "base")["findings"] if f["need"] == "verb_listed"}
        chk("⑫ 啟動指令:Hub 新尾版多了 via-boot、說明沒寫 → 點名;舊動詞 old 不算新;說明補上就清",
            v1 == {hub + ":via-boot"} and not v2, f"{v1} → {v2}")
        cn = "supportive modules/registry/中文_v0100.py"
        (via / cn).write_text("x = 1\n", encoding="utf-8")
        chk("⑬ 中文檔名照原樣進改動清單(-z,不吃 C 式引號)", cn in changes(via, "base")["files"])
        (via / cn).unlink()
        r2b = reg / "VIA_Requirements_SSOT_v0102.json"
        wj(r2b, {"prior": "VIA_Requirements_SSOT_v0101.json", "requirements": [{"code": "VCGC-REQ001", "modules": []}, {"code": "VCGC-REQ002", "modules": []},
                                                                                 {"code": "VCGC-REQ003", "modules": []}]})
        g("add", "VeritasIntelligenceAnalytics/supportive modules/registry/VIA_Requirements_SSOT_v0102.json")
        wj(reg / "VIA_Requirements_SSOT_v0103.json", {"prior": "VIA_Requirements_SSOT_v0102.json", "requirements": [{"code": "VCGC-REQ004", "modules": []}]})
        hk = {f["target"] for f in run_check(via, "base", hook=True)["findings"] if f["need"] == "number_req"}
        chk("⑭ 鉤模式冊尾版從 index 挑:未暫存的 v0103 不會蓋掉已暫存 v0102 的新需求", "VCGC-REQ003" in hk and "VCGC-REQ004" not in hk, f"{hk}")
        (reg / "VIA_Requirements_SSOT_v0103.json").unlink()
        nbk = reg / "VIA_NumberBooks" / "VIA_NumberBook_MDL_v0100.jsonl"
        keep_nb = nbk.read_text(encoding="utf-8")
        nbk.write_text(keep_nb + json.dumps({"code": "VIA-VCGC-REQ003", "name": "VCGC-REQ003 z"}, separators=(",", ":")) + "\n", encoding="utf-8")
        hk2 = {f["target"] for f in run_check(via, "base", hook=True)["findings"] if f["need"] == "number_req"}
        nk2 = {f["target"] for f in run_check(via, "base")["findings"] if f["need"] == "number_req"}
        chk("⑯ 鉤模式編號冊讀 index:未暫存的編號列不能讓已暫存的新需求算已編號", "VCGC-REQ003" in hk2 and "VCGC-REQ003" not in nk2, f"鉤 {hk2} · 工作樹 {nk2}")
        nbk.write_text(keep_nb, encoding="utf-8")
        z = "supportive modules/registry/CGC_MDL998_Z_v0100.py"
        (via / z).write_text("#!/usr/bin/env python3\n# -*- coding: utf-8 -*-\n# [VIA:ACCEL-BRIDGE:v0111]\nx = 1\n", encoding="utf-8")
        comp = json.loads((reg / "VIA_Component_Inventory_SSOT_v0100.json").read_text(encoding="utf-8"))
        comp["records"].append({"key": "module|CGC_MDL998_Z", "source": z, "code": "VIA-MDL-0002"})
        wj(reg / "VIA_Component_Inventory_SSOT_v0100.json", comp)
        g("add", "-A")
        g("commit", "-q", "-m", "z")
        calls = []
        keep_rc = globals()["_run_console"]
        globals()["_run_console"] = lambda v, *a, **k: (calls.append(a) or ((0, "[發號] 撞號 0 筆") if a[:1] == ("registry-sync",) else (1, "boom")))
        try:
            with open(os.devnull, "w", encoding="utf-8") as dn:
                import contextlib
                with contextlib.redirect_stdout(dn):
                    arc = apply(via, "base")
        finally:
            globals()["_run_console"] = keep_rc
        chk("⑰ apply:編號子行程失敗 → 結束碼非 0(不假綠)", arc == 1 and any("CGC_MDL237_NumberingSystem" in a for a in calls), f"rc {arc} · {calls[:2]}")
        (via / "docs" / "note_x.md").write_text("# x\n", encoding="utf-8")
        miss_rec = [f for f in run_check(via, "base")["findings"] if f["need"] == "record"]
        record(via, "base")
        after_rec = [f for f in run_check(via, "base")["findings"] if f["need"] == "record"]
        chk("⑱ 整輪連動 K-ANY → record:這一輪沒記 → 點名;記了 → 清(指紋與 record 同一把)", len(miss_rec) == 1 and not after_rec, f"{miss_rec} → {after_rec}")
        keep_bg = globals()["_build_graph"]
        globals()["_run_console"] = lambda v, *a, **k: ((0, "[發號] 撞號 0 筆") if a[:1] == ("registry-sync",) else (0, ""))
        globals()["_build_graph"] = lambda v, s: 1
        try:
            with open(os.devnull, "w", encoding="utf-8") as dn:
                with contextlib.redirect_stdout(dn):
                    grc = apply(via, "base", graph=True)
        finally:
            globals()["_run_console"], globals()["_build_graph"] = keep_rc, keep_bg
        chk("⑲ apply --graph:建圖失敗 → 結束碼 1(不假綠)", grc == 1, f"rc {grc}")
        nk = json.loads(real.read_text(encoding="utf-8"))
        nk["kinds"].append({"id": "K-FUTURE", "what": "x", "needs": ["bridge"]})
        wj(reg / "VIA_ChangeLinkage_SSOT_v0101.json", nk)
        fut = [f for f in run_check(via, "base")["findings"] if f["need"] == "kind"]
        (reg / "VIA_ChangeLinkage_SSOT_v0101.json").unlink()
        g("add", "-A")
        (via / "supportive modules" / "registry" / "CGC_MDL997_Y_v0100.py").write_text("x = 1\n", encoding="utf-8")
        g("add", "VeritasIntelligenceAnalytics/supportive modules/registry/CGC_MDL997_Y_v0100.py")
        lax = json.loads(real.read_text(encoding="utf-8"))
        lax["kinds"] = [k for k in lax["kinds"] if k["id"] not in ("K-PY-TAIL", "K-ANY")]
        wj(reg / "VIA_ChangeLinkage_SSOT_v0100.json", lax)        # 只改工作樹的規則(未暫存)
        hy = {f["need"] for f in run_check(via, "base", hook=True)["findings"] if f["target"].endswith("CGC_MDL997_Y_v0100.py")}
        wy = {f["need"] for f in run_check(via, "base")["findings"] if f["target"].endswith("CGC_MDL997_Y_v0100.py")}
        g("checkout", "--", "VeritasIntelligenceAnalytics/supportive modules/registry/VIA_ChangeLinkage_SSOT_v0100.json")
        chk("㉑ 鉤模式連動冊也從 index 讀:未暫存的規則改動壓不掉已暫存新檔的檢查", "bridge" in hy and "number" in hy and not wy, f"鉤 {sorted(hy)} · 工作樹 {sorted(wy)}")
        g("add", "-A")
        g("commit", "-q", "-m", "snap")
        snapd = via / "VIA_Reports" / "vcgc" / "agentos" / "graphify"
        snapd.mkdir(parents=True, exist_ok=True)
        head_now = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        (snapd / "SNAPSHOT_VCGC_latest.json").write_text(json.dumps({"source_commit": head_now}), encoding="utf-8")
        clean = [f for f in run_check(via, "base")["findings"] if f["need"] == "graph"]
        (via / "supportive modules" / "registry" / "CGC_MDL996_W_v0100.py").write_text("x = 1\n", encoding="utf-8")
        stale = [f for f in run_check(via, "base")["findings"] if f["need"] == "graph"]
        (via / "supportive modules" / "registry" / "CGC_MDL996_W_v0100.py").unlink()
        chk("㉒ 圖快照 = HEAD 但有未提交的新模組 → 照算圖過期(apply --graph 才會重建)",
            not clean and len(stale) == 1 and stale[0]["target"] == "VCGC", f"乾淨 {clean} · 未提交 {stale}")
        g("add", "-A")
        g("commit", "-q", "-m", "pre-del")
        head_now = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        (snapd / "SNAPSHOT_VCGC_latest.json").write_text(json.dumps({"source_commit": head_now}), encoding="utf-8")
        (via / "supportive modules" / "registry" / "CGC_MDL998_Z_v0100.py").unlink()
        rd = run_check(via, "base")
        delg = [f for f in rd["findings"] if f["need"] == "graph"]
        g("checkout", "--", "VeritasIntelligenceAnalytics/supportive modules/registry/CGC_MDL998_Z_v0100.py")
        chk("㉓ 只刪了一支模組 → 那個系統照算動到、圖過期(apply --graph 會重建)", "VCGC" in rd["touched"] and len(delg) == 1 and delg[0]["target"] == "VCGC", f"touched {rd['touched']} · {delg}")
        g("add", "-A")
        (via / "docs" / "note_y.md").write_text("# y\n", encoding="utf-8")
        g("add", "VeritasIntelligenceAnalytics/docs/note_y.md")
        alt = json.loads(real.read_text(encoding="utf-8"))
        alt["books"]["change_record"] = "docs/handoff/daily/unstaged_ledger.jsonl"
        wj(reg / "VIA_ChangeLinkage_SSOT_v0100.json", alt)           # 只改工作樹的規則:換紀錄帳
        rh = record(via, "base", hook=True)
        g("checkout", "--", "VeritasIntelligenceAnalytics/supportive modules/registry/VIA_ChangeLinkage_SSOT_v0100.json")
        wrong = (via / "docs" / "handoff" / "daily" / "unstaged_ledger.jsonl").exists()
        chk("㉔ record --hook 用 index 的規則:紀錄寫進已暫存規則指定的帳,不被未暫存的改動帶走",
            rh.get("written") and rh.get("ledger") == "docs/handoff/daily/VIA_ChangeRecord_Ledger_v0100.jsonl" and not wrong, f"{rh} · 誤寫 {wrong}")
        chk("⑳ 冊上本版認不得的改動種類 → 灰一條(不默默略過)", len(fut) == 1 and fut[0]["target"] == "K-FUTURE" and fut[0]["lamp"] == "GRAY", f"{fut}")
        record(via, "base")
        (reg / "CGC_MDL999_Demo_v0101.py").write_text((reg / "CGC_MDL999_Demo_v0101.py").read_text(encoding="utf-8") + "def c():\n    pass\n", encoding="utf-8")
        rec3 = record(via, "base")
        chk("⑮ 同路徑同狀態但內容變了 → 照記新的一列(指紋含內容雜湊 · HEAD · base)", rec3["written"], f"{rec3}")
        bad = json.loads(real.read_text(encoding="utf-8"))
        bad["kinds"] = [k for k in bad["kinds"] if k["id"] != "K-PS1"]
        wj(reg / "VIA_ChangeLinkage_SSOT_v0101.json", bad)
        chk("⑪ 規則在冊不在碼:冊尾版拿掉 K-PS1 → 新 PS 不再查(換冊不改碼)",
            not any(f["need"] == "ps_stamp" for f in run_check(via, "base")["findings"]))
    ok = all(results)
    print(f"  [計] {TAG} 自測 {sum(results)}/{len(results)} · {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if a[0] in ("--selftest", "selftest"):
        return selftest()
    base = a[a.index("--base") + 1] if "--base" in a else "origin/main"
    hook, as_json = "--hook" in a, "--json" in a
    verb = a[0]
    if verb in ("check", "plan"):
        r = run_check(VIA, base, hook)
        if verb == "plan":
            for k, t, s in r["items"]:
                need = next((x.get("needs") for x in book(VIA).get("kinds") or [] if x["id"] == k), [])
                print(f"  {k:10} {s:5} {t}  → {' · '.join(need)}")
            return 0
        return show(r, as_json)
    if verb == "record":
        print(json.dumps(record(VIA, base, hook), ensure_ascii=False))
        return 0
    if verb == "link":
        if len(a) < 2:
            print("用法:link <家族名或路徑>")
            return 2
        card = link(VIA, a[1])
        if as_json:
            print(json.dumps(card, ensure_ascii=False, indent=1))
        else:
            for k, v in card.items():
                print(f"  {k:15} {v}")
        return 0
    if verb == "apply":
        return apply(VIA, base, "--graph" in a)
    print(f"不認識的動詞 {verb}(plan · check · record · link · apply · --selftest)")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
