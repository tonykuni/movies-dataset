#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_SystemManager v0130 — 薄尾(v0129 以前一字不動):SDD §3 A 群身分動詞 + 250 字跨 AI 交接卡(VCGC-REQ345 · REQ346)

緣由:省 Token 缺口盤點(2026-12-04)的 #1 #2;操作員 2026-12-04「好 先做1跟2」。
  SDD §3 A 群要每個 SystemManager 有 help · version · verbs [--json];本家族 v0100–v0129 沒有,三個字都落到前版鏈底的資料座卡。
  CLAUDE.md 第六章 6.1 第四組要「250 字以內的標準跨 AI 交接狀態卡」;倉裡沒有產生它的動作,每次靠 AI 手寫。
本版新增(其餘動詞原樣交 v0129):
  verbs [--json]   本管理器自己的動詞:語法樹掃整條版本鏈(main 的 argv[:1] == [...] · argv[0] == "x" · "x" in sys.argv · VERBS 常數),
                   每個動詞記 首見版 · 最上層版 · 經手版;主控台(CGC_MDL149)的動詞從 VIA_VCGC_FunctionInventory_SSOT 尾版的 coverage.verb 讀,
                   不另抄。三數:應列 = 自有 + 主控台 · 已列 · 略過(旗標類 --x 另列,不算動詞)。收據 VIA_Reports/vcgc/verbs/VERBS_latest.json。
  version          檔名取版本(不寫死)· 前版 · 鏈長。
  help             一動詞一行:A 群 · 本管理器自有 · 主控台轉接(只列名字與站號)。
  card [--since YYYY-MM-DD]
                   250 字內交接卡,四欄照 6.1:[整體健康度] [最新基準點] [今日已閉環] [明日第一動]。
                   來源只讀三份:交接冊 HANDOFF_latest(lamp · closeout_lamp · pending)· 成功鎖帳 VIA_SuccessLock_Ledger(當日列,附 SHA)· git(分支 @ HEAD)。
                   健康度取交接燈與驗收燈較差者;非 Windows 主機一律加註「容器」(容器跑的結果不能寫成主機實跑)。
                   超過 250 字依序縮:閉環項 3→2→1 → 下一動說明 → 分支名;最後仍超就硬截並以「…」收尾,絕不超過。
                   缺來源 = 燈灰、rc 3,略過清單點名;不猜、不補。收據 VIA_Reports/vcgc/card/CARD_latest.json + .md,帳 CARD_LEDGER.jsonl 只增。
rc:0 綠 · 1 紅 · 2 黃 · 3 缺件(SDD §3)。零網路 · 不設同意閘 · 不寫別的系統的檔 · 只寫 VIA_Reports/vcgc/ 底下自己的收據。
用法:VIA_FROM_VCGC=YES python CGC_SystemManager_v0130.py verbs [--json] | version | help | card [--since YYYY-MM-DD] | --selftest | 其他 → v0129
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
try:
    import os as _sa_os
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_hit = None
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.append(_sa_Path(_sa_os.environ["VIA_REPO"]).resolve())
    for _sa_r in _sa_roots:
        for _sa_q in (_sa_r, *_sa_r.parents):
            for _sa_c in (_sa_q / "supportive modules", _sa_q / "VeritasIntelligenceAnalytics" / "supportive modules"):
                if (_sa_c / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit:
                break
        if _sa_hit:
            break
    if _sa_hit and str(_sa_hit) not in _sa_sys.path:
        _sa_sys.path.insert(0, str(_sa_hit))
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席時照樣載得起來
# ===== [VIA:ACCEL-BRIDGE:END] =====

import ast
import datetime as _dt
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_SystemManager"
VERSION = "v" + re.search(r"_v(\d{4})$", Path(__file__).stem).group(1)
TAG = f"{_STEM} {VERSION}"
CARD_LIMIT = 250
INVENTORY_GLOB = "VIA_VCGC_FunctionInventory_SSOT_v*.json"
CONSOLE_GLOB = "CGC_MDL149_VeritasCentralGovernanceConsole_v*.py"
LEDGER_REL = "docs/handoff/daily/VIA_SuccessLock_Ledger_v0100.jsonl"
HANDOFF_REL = "docs/handoff/HANDOFF_latest.json"
NATIVE = {   # 本版自己處理的動詞(SDD §3 A 群 + 交接卡)
    "help": "一動詞一行:A 群 · 自有 · 主控台轉接",
    "version": "檔名取版本 · 前版 · 鏈長",
    "verbs": "動詞表(--json 機器可讀;三數)",
    "card": "250 字內跨 AI 交接卡(CLAUDE.md 6.1)",
}


def _vnum(p) -> int:
    """Version number of a family file (-1 when absent)."""
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


_BELOW = [p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)]
if not _BELOW:   # 放錯倉:照實停,不丟例外(同 v0122 起的作法)
    print(f"[RED] {HERE} 沒有 {_STEM} 前版;這份不是主工作倉。", flush=True)
    raise SystemExit(3)
PRIOR_PATH = max(_BELOW, key=_vnum)
_spec = importlib.util.spec_from_file_location(f"cgc_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _via() -> Path:
    """VIA root = registry 的上兩層(supportive modules 的上一層)。"""
    return HERE.parent.parent


def _newest(folder: Path, glob: str):
    fs = [p for p in folder.glob(glob) if _vnum(p) >= 0]
    return max(fs, key=_vnum) if fs else None


def _atomic_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.sdd_tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.sdd_tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _append(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


# ---------- verbs:語法樹掃版本鏈 ----------
VERB_RE = re.compile(r"-{0,2}[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
_ARGV_NAMES = {"a", "argv", "args", "sys.argv[1:]", "cmd", "verb", "sub", "action"}


def verbs_in_source(src: str) -> set:
    """One file's verbs, by AST only (never imports or runs it)."""
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return set()
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Compare) and len(n.comparators) == 1:
            left, comp = ast.unparse(n.left), n.comparators[0]
            # a[:1] == ["x"] · argv[:1] == ["x", ...] · a[:1] in (["x"], ["y"])
            if "[:1]" in left:
                for e in ast.walk(comp):
                    if isinstance(e, ast.Constant) and isinstance(e.value, str):
                        out.add(e.value)
            # a[0] == "x" · cmd == "x" · verb in ("x", "y")
            elif left in _ARGV_NAMES or re.fullmatch(r"(a|argv|args|sys\.argv)\[[01]\]", left):
                for e in ast.walk(comp):
                    if isinstance(e, ast.Constant) and isinstance(e.value, str):
                        out.add(e.value)
            # "x" in sys.argv[1:] · "x" in argv
            elif isinstance(n.left, ast.Constant) and isinstance(n.left.value, str) and isinstance(n.ops[0], ast.In) \
                    and ast.unparse(comp) in ("sys.argv", "sys.argv[1:]", "argv", "a", "args"):
                out.add(n.left.value)
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "VERBS" for t in n.targets):
            for e in ast.walk(n.value):
                if isinstance(e, ast.Constant) and isinstance(e.value, str):
                    out.add(e.value)
    return out


def own_verbs(folder: Path = HERE, stem: str = _STEM, upto: int | None = None) -> list:
    """Every verb the family's own chain dispatches, oldest version first seen → newest that touches it."""
    files = sorted((p for p in folder.glob(stem + "_v*.py") if _vnum(p) >= 0 and (upto is None or _vnum(p) <= upto)), key=_vnum)
    seen: dict = {}
    for p in files:
        for v in verbs_in_source(p.read_text(encoding="utf-8", errors="ignore")):
            seen.setdefault(v, []).append("v%04d" % _vnum(p))
    rows = []
    for v, vers in seen.items():
        if not VERB_RE.fullmatch(v):          # 路徑樣板、句子等不是動詞的字串不列
            continue
        rows.append({"verb": v, "added": vers[0], "top": vers[-1], "touched": vers, "how": "版本鏈語法樹(argv 比對 · VERBS 常數)"})
    return sorted(rows, key=lambda r: (r["top"], r["verb"]), reverse=True)


def console_verbs(via: Path) -> dict:
    """主控台動詞:只讀盤點冊尾版的 coverage.verb(站表正本),不另抄、不跑主控台。"""
    reg = via / "supportive modules" / "registry"
    inv = _newest(reg, INVENTORY_GLOB)
    con = _newest(reg, CONSOLE_GLOB)
    if inv is None:
        return {"inventory": None, "console": con.name if con else None, "verbs": [], "missing": INVENTORY_GLOB}
    d = json.loads(inv.read_text(encoding="utf-8"))
    cov = (d.get("coverage") or {}).get("verb") or {}
    rows = [{"verb": k, "station": (v or {}).get("station"), "via": f"CGC_MDL149 主控台 {('v%04d' % _vnum(con)) if con else '?'}"}
            for k, v in sorted(cov.items())]
    return {"inventory": inv.name, "console": con.name if con else None, "verbs": rows, "missing": None}


def verb_table(via: Path | None = None, folder: Path = HERE) -> dict:
    via = via or _via()
    found = own_verbs(folder, upto=_vnum(__file__))
    flags = [r for r in found if r["verb"].startswith("-")]
    own = [r for r in found if not r["verb"].startswith("-") and r["verb"] not in NATIVE]
    native = [{"verb": k, "added": VERSION, "top": VERSION, "touched": [VERSION], "how": "原生處理器 " + VERSION, "what": w} for k, w in NATIVE.items()]
    con = console_verbs(via)
    should = len(native) + len(own) + len(con["verbs"])
    listed = native + own
    rec = {
        "tool": TAG, "system": "VCGC", "verb": "verbs", "version": VERSION,
        "utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verbs": listed,
        "console": con,
        "flags": [r["verb"] for r in flags],
        "counts": {"should": should, "listed": len(listed) + len(con["verbs"]), "skipped": len(flags),
                   "skipped_list": [r["verb"] for r in flags], "note": "旗標類(--x)不是動詞,另列不算"},
        "older": f"其餘字交 {PRIOR_PATH.stem}(前版鏈底是資料座)",
    }
    ok = rec["counts"]["should"] == rec["counts"]["listed"] and con["missing"] is None
    rec["lamp"], rec["rc"] = ("GREEN", 0) if ok else ("GRAY", 3)
    return rec


def cmd_verbs(argv: list, via: Path | None = None, out: Path | None = None) -> int:
    via = via or _via()
    rec = verb_table(via)
    _atomic_json((out or via / "VIA_Reports" / "vcgc" / "verbs") / "VERBS_latest.json", rec)
    if "--json" in argv:
        print(json.dumps(rec, ensure_ascii=False, indent=1))
    else:
        c = rec["counts"]
        print(f"[{TAG}] verbs {rec['lamp']} · 應列 {c['should']} · 已列 {c['listed']} · 略過 {c['skipped']}({' '.join(c['skipped_list']) or '無'})")
        for r in rec["verbs"]:
            print(f"  {r['verb']:<14} {r['top']:<6} 首見 {r['added']} · {r['how']}")
        print(f"  主控台 {rec['console']['console']} · {len(rec['console']['verbs'])} 個動詞(盤點冊 {rec['console']['inventory']};看 help)")
    return rec["rc"]


def cmd_version() -> int:
    chain = sorted(p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) <= _vnum(__file__))
    print(f"{TAG} · 前版 {PRIOR_PATH.stem} · 鏈長 {len(chain)} · 加速器 {'載到' if VIA_ACCEL is not None else '沒載到'}")
    return 0


def cmd_help(via: Path | None = None) -> int:
    rec = verb_table(via)
    print(f"[{TAG}] 用法:VIA_FROM_VCGC=YES python {Path(__file__).name} <動詞>")
    print("  A 群(本版原生)")
    for k, w in NATIVE.items():
        print(f"    {k:<12} {w}")
    print("  本管理器自有(版本鏈)")
    for r in rec["verbs"]:
        if r["verb"] not in NATIVE:
            print(f"    {r['verb']:<12} 最上層 {r['top']}")
    print(f"  主控台轉接({rec['console']['console']};VIA_FROM_VCGC=YES python <主控台> <動詞>)")
    print("    " + " · ".join(r["verb"] for r in rec["console"]["verbs"]))
    return 0


# ---------- card:250 字跨 AI 交接卡 ----------
RANK = {"GREEN": 0, "YELLOW": 1, "RED": 2}


def _worse(a: str, b: str) -> str:
    return a if RANK.get(a, 1) >= RANK.get(b, 1) else b


def _git(repo: Path, *args) -> str | None:
    try:
        r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None
    except (OSError, subprocess.SubprocessError):
        return None


def card_sources(via: Path, since: str, git=_git) -> dict:
    """三份來源只讀;缺哪份就記哪份。"""
    src = {"handoff": None, "ledger": None, "git": None, "skipped": []}
    h = via / HANDOFF_REL
    if h.is_file():
        d = json.loads(h.read_text(encoding="utf-8"))
        src["handoff"] = {"lamp": d.get("lamp") or "GRAY", "closeout": d.get("closeout_lamp") or "GRAY",
                          "pending": [p for p in (d.get("pending") or []) if isinstance(p, dict)]}
    else:
        src["skipped"].append(HANDOFF_REL)
    led = via / LEDGER_REL
    if led.is_file():
        rows, bad = [], 0
        for line in led.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                bad += 1                      # 壞列照實計數,寫進收據(不吞)
                r = None
            if isinstance(r, dict) and str(r.get("locked_at", "")) >= since:
                rows.append(r)
        src["ledger"] = rows
        src["ledger_bad_lines"] = bad
    else:
        src["skipped"].append(LEDGER_REL)
    branch, head = git(via.parent, "rev-parse", "--abbrev-ref", "HEAD"), git(via.parent, "rev-parse", "--short=9", "HEAD")
    if branch and head:
        src["git"] = {"branch": branch, "head": head}
    else:
        src["skipped"].append("git")
    return src


def _closed(rows: list, n: int) -> list:
    out, seen = [], set()
    if n <= 0:
        return out
    for r in sorted(rows, key=lambda r: str(r.get("locked_at", "")), reverse=True):
        p = Path(str(r.get("path", ""))).stem
        if not p or p in seen:
            continue
        seen.add(p)
        sha = str(r.get("sha256_16") or r.get("sha256_lf") or "")[:8]
        out.append(f"{p}@{sha}" if sha else p)
        if len(out) == n:
            break
    return out


def _next_step(src: dict) -> str:
    h = src["handoff"]
    if h is None:
        return "via-vcgc handoff check(交接冊不在)"
    if h["lamp"] != "GREEN":
        return "via-vcgc handoff check(交接燈 %s)" % h["lamp"]
    for p in h["pending"]:
        if p.get("state") in ("BLOCKED", "PARTIAL", "PENDING"):
            return f"{p.get('id')}:{str(p.get('next') or p.get('topic') or '').strip()}"
    return "python3 \"$E\" delta"


def compose_card(src: dict, host: bool, since: str, limit: int = CARD_LIMIT) -> dict:
    h = src["handoff"]
    if h is None:
        health, why = "GRAY", "交接冊不在"
    else:
        health = _worse(h["lamp"] if h["lamp"] in RANK else "YELLOW", h["closeout"] if h["closeout"] in RANK else "YELLOW")
        why = f"交接 {h['lamp']} · 驗收 {h['closeout']}"
    if not host:
        why += " · 容器"
        if health == "GREEN":  # 容器跑出的結果最高 YELLOW(PR #870 Codex P1);來源燈照寫在說明裡
            health, why = "YELLOW", why + "上限 YELLOW"
    g = src["git"]
    branch, head = (g["branch"], g["head"]) if g else ("無 git", "-")
    rows = src["ledger"] or []
    nxt = _next_step(src)

    def render(n_closed: int, nxt_cap: int, br_cap: int) -> str:
        items = _closed(rows, n_closed)
        total = len({Path(str(r.get('path', ''))).stem for r in rows if r.get('path')})
        if items:
            closed = " ".join(f"{'①②③'[i]}{x}" for i, x in enumerate(items))
        elif total:
            closed = f"{total} 項(清單見 CARD_latest.json)"
        else:
            closed = f"0 項(成功鎖帳 {since} 起無新列)"
        more = total - len(items)
        if items and more > 0:
            closed += f" 另{more}"
        b = branch if len(branch) <= br_cap else branch[: max(br_cap - 1, 1)] + "…"
        x = nxt if len(nxt) <= nxt_cap else nxt[: max(nxt_cap - 1, 1)] + "…"
        return (f"[整體健康度] {health}({why})\n[最新基準點] {b} @ {head}\n"
                f"[今日已閉環] {closed}\n[明日第一動] {x}")

    text = None
    for n_closed, nxt_cap, br_cap in ((3, 200, 80), (2, 200, 80), (1, 200, 80), (1, 60, 80), (1, 40, 30), (0, 30, 20)):
        t = render(n_closed, nxt_cap, br_cap)
        if len(t) <= limit:
            text = t
            break
    if text is None:
        text = render(0, 20, 12)
        if len(text) > limit:
            text = text[: limit - 1] + "…"
    rc = {"GREEN": 0, "YELLOW": 2, "RED": 1}.get(health, 3)
    if src["skipped"]:
        rc = 3 if rc in (0, 2) else rc
    return {"text": text, "chars": len(text), "lamp": health, "rc": rc, "closed_count": len(_closed(rows, 10 ** 6))}


def cmd_card(argv: list, via: Path | None = None, out: Path | None = None, git=_git, host: bool | None = None, today: str | None = None) -> int:
    via = via or _via()
    since = today or _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d")
    if "--since" in argv:
        i = argv.index("--since")
        val = argv[i + 1] if i + 1 < len(argv) else ""
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", val):
            print(f"[{TAG}] card --since 要 YYYY-MM-DD,收到 {val!r};零寫入", flush=True)
            return 1
        since = val
    host = (os.name == "nt") if host is None else host
    src = card_sources(via, since, git=git)
    c = compose_card(src, host, since)
    rec = {"system": "VCGC", "verb": "card", "version": VERSION, "tool": TAG,
           "utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "rc": c["rc"], "lamp": c["lamp"], "since": since, "host": "主機" if host else "容器",
           "counts": {"should": 3, "read": 3 - len(src["skipped"]), "skipped": len(src["skipped"]), "skipped_list": src["skipped"]},
           "chars": c["chars"], "limit": CARD_LIMIT, "closed_today": c["closed_count"], "card": c["text"],
           "ledger_bad_lines": src.get("ledger_bad_lines", 0),
           "sources": [HANDOFF_REL, LEDGER_REL, "git rev-parse"]}
    od = out or via / "VIA_Reports" / "vcgc" / "card"
    _atomic_json(od / "CARD_latest.json", rec)
    _atomic_text(od / "CARD_latest.md", c["text"] + "\n")
    _append(od / "CARD_LEDGER.jsonl", {k: rec[k] for k in ("utc", "version", "rc", "lamp", "host", "chars", "closed_today")})
    print(c["text"])
    print(f"[{TAG}] card {c['lamp']} · {c['chars']}/{CARD_LIMIT} 字 · 來源 應 3 · 已 {rec['counts']['read']} · 略過 {rec['counts']['skipped']}"
          f"{('(' + ' · '.join(src['skipped']) + ')') if src['skipped'] else ''}", flush=True)
    return c["rc"]


def main() -> int:
    """verbs | version | help | card | --selftest → 本版;其他 → v0129。"""
    a = sys.argv[1:]
    if a[:1] == ["--selftest"]:
        return selftest()
    if a[:1] == ["verbs"]:
        return cmd_verbs(a[1:])
    if a[:1] == ["version"]:
        return cmd_version()
    if a[:1] == ["help"]:
        return cmd_help()
    if a[:1] == ["card"]:
        return cmd_card(a[1:])
    return PRIOR.main()


def selftest() -> int:
    """Temp-dir only: synthetic chain, inventory, handoff and ledger; git is stubbed; zero network."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), note))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:200]) if note else ''}")

    import contextlib
    import io
    src_me = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器執行時載到(VIA_ACCEL is not None)· 第 3 行標記", VIA_ACCEL is not None and src_me.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:"))
    chk("② 前版鏈 = 直接下一版 · launch 經前版拿得到", _vnum(PRIOR_PATH) == _vnum(__file__) - 1 and callable(getattr(PRIOR, "launch", None)), PRIOR_PATH.name)
    chk("③ 版本由檔名取(不寫死)", VERSION == "v%04d" % _vnum(__file__))
    with tempfile.TemporaryDirectory(prefix="cgc_sm_v0130_") as td:
        t = Path(td)
        fam = t / "fam"
        fam.mkdir()
        (fam / "Fake_SM_v0001.py").write_text('import sys\ndef main():\n    a = sys.argv[1:]\n    if a[:1] == ["alpha"]:\n        return 1\n', encoding="utf-8")
        (fam / "Fake_SM_v0002.py").write_text('import sys\nVERBS = ("gamma",)\ndef main():\n    argv = sys.argv\n    if argv[1] == "beta":\n        return 1\n'
                                              '    if "delta" in sys.argv[1:]:\n        return 2\n    if argv[:1] == ["alpha", "--x"]:\n        return 3\n', encoding="utf-8")
        (fam / "Fake_SM_v0003.py").write_text("def main(:\n", encoding="utf-8")   # 壞檔:語法錯也不炸
        vs = {r["verb"]: r for r in own_verbs(fam, "Fake_SM")}
        chk("④ 語法樹抓四種寫法 · 首見 / 最上層 / 經手版對 · 壞檔不炸",
            set(vs) == {"alpha", "beta", "gamma", "delta", "--x"} and vs["alpha"]["added"] == "v0001" and vs["alpha"]["top"] == "v0002"
            and vs["alpha"]["touched"] == ["v0001", "v0002"] and vs["beta"]["added"] == "v0002", sorted(vs))
        real = {r["verb"]: r for r in own_verbs(HERE, _STEM, upto=_vnum(__file__))}
        chk("⑤ 真鏈:launch 最上層 v0129+ · schedule · toolbox · engine-matrix · telemetry 都在 · 本版四個原生字",
            all(k in real for k in ("launch", "schedule", "toolbox", "engine-matrix", "telemetry", "verbs", "card"))
            and real["launch"]["top"] >= "v0129" and real["card"]["added"] == VERSION, " ".join(sorted(real)[:20]))
        via = t / "VeritasIntelligenceAnalytics"
        reg = via / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        (reg / "VIA_VCGC_FunctionInventory_SSOT_v0001.json").write_text(json.dumps({"coverage": {"verb": {"token": {"station": "V-token"}, "help": {"station": "V-help"}}}}), encoding="utf-8")
        (reg / "VIA_VCGC_FunctionInventory_SSOT_v0002.json").write_text(json.dumps({"coverage": {"verb": {"token": {"station": "V-token"}, "help": {"station": "V-help"}, "sdd": {"station": "V-sdd"}}}}), encoding="utf-8")
        (reg / "CGC_MDL149_VeritasCentralGovernanceConsole_v0009.py").write_text("# stub\n", encoding="utf-8")
        cv = console_verbs(via)
        chk("⑥ 主控台動詞只讀盤點冊尾版(v0002 · 3 個)· 主控台尾版名對", cv["inventory"].endswith("v0002.json") and len(cv["verbs"]) == 3
            and cv["verbs"][0]["via"].endswith("v0009"), cv["inventory"])
        out = t / "out_verbs"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cmd_verbs(["--json"], via=via, out=out)
        rec = json.loads(buf.getvalue())
        c = rec["counts"]
        chk("⑦ verbs --json 可剖析 · 三數對得上(應 = 已列)· 旗標另列 · rc 0 · 收據落檔",
            rc == 0 and c["should"] == c["listed"] and "--selftest" in c["skipped_list"] and c["skipped"] == len(c["skipped_list"])
            and (out / "VERBS_latest.json").is_file() and rec["version"] == VERSION, c)
        empty = t / "empty_via"
        (empty / "supportive modules" / "registry").mkdir(parents=True)
        with contextlib.redirect_stdout(io.StringIO()):
            rc_m = cmd_verbs([], via=empty, out=t / "out_m")
        chk("⑧ 盤點冊不在 → 灰 · rc 3(缺件不丟例外)", rc_m == 3)
        # ---- card ----
        (via / "docs" / "handoff" / "daily").mkdir(parents=True)
        (via / HANDOFF_REL).write_text(json.dumps({"lamp": "GREEN", "closeout_lamp": "YELLOW", "pending": [
            {"id": "VCGC-REQ001", "state": "REVIEW", "next": "skip me"}, {"id": "VCGC-REQ002", "state": "PARTIAL", "next": "跑 handoff test x"}]}), encoding="utf-8")
        led = [{"locked_at": "2026-01-01T01:00:00Z", "path": "a/Old_v0001.py", "sha256_lf": "0" * 64}] + [
            {"locked_at": f"2026-01-02T0{i}:00:00Z", "path": f"x/Done{i}_v0001.py", "sha256_lf": f"{i}" * 64} for i in range(1, 5)]
        (via / LEDGER_REL).write_text("\n".join(json.dumps(r) for r in led) + "\nnot json\n", encoding="utf-8")
        stub_git = lambda repo, *a: {"--abbrev-ref": "claude/test-branch", "--short=9": "abc123def"}.get(a[1] if len(a) > 1 else "", None)  # noqa: E731
        oc = t / "out_card"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = cmd_card([], via=via, out=oc, git=stub_git, host=False, today="2026-01-02")
        cr = json.loads((oc / "CARD_latest.json").read_text(encoding="utf-8"))
        txt = cr["card"]
        chk("⑨ 卡四欄齊 · ≤250 字 · 健康 = 較差者 YELLOW · 容器加註 · rc 2",
            all(k in txt for k in ("[整體健康度]", "[最新基準點]", "[今日已閉環]", "[明日第一動]")) and cr["chars"] <= CARD_LIMIT
            and cr["lamp"] == "YELLOW" and "容器" in txt and rc == 2, cr["chars"])
        chk("⑩ 今日閉環:只取當日列 · 新的在前 · 最多 3 · 附 SHA · 另計餘數 · 壞列略過",
            "Done4_v0001@44444444" in txt and "Done2_v0001@" in txt and "Done1_v0001@" not in txt and "Old" not in txt and "另1" in txt and cr["closed_today"] == 4, txt)
        chk("⑪ 下一動 = 第一個未完成(跳過 REVIEW)· 基準點 = 分支 @ HEAD", "VCGC-REQ002:跑 handoff test x" in txt and "claude/test-branch @ abc123def" in txt)
        chk("⑫ 收據原子寫 · .md 同卡 · 帳只增 · 不留暫存 · 壞列計 1", cr["ledger_bad_lines"] == 1 and (oc / "CARD_latest.md").read_text(encoding="utf-8").strip() == txt
            and len((oc / "CARD_LEDGER.jsonl").read_text(encoding="utf-8").splitlines()) == 1 and not list(oc.glob("*.sdd_tmp")))
        long_src = {"handoff": {"lamp": "GREEN", "closeout": "GREEN", "pending": [{"id": "X", "state": "PENDING", "next": "長" * 400}]},
                    "ledger": [{"locked_at": "2026-01-02T00:00:00Z", "path": f"p/{'名' * 90}{i}_v0001.py", "sha256_lf": "f" * 64} for i in range(5)],
                    "git": {"branch": "b" * 120, "head": "1234567"}, "skipped": []}
        lc = compose_card(long_src, True, "2026-01-02")
        chk("⑬ 超長來源照縮序壓到 ≤250 · 四欄仍在 · 主機不加容器", lc["chars"] <= CARD_LIMIT and lc["text"].count("[") >= 4 and "容器" not in lc["text"]
            and lc["lamp"] == "GREEN", lc["chars"])
        cg = compose_card({**long_src, "git": {"branch": "b", "head": "1234567"}}, False, "2026-01-02")
        chk("⑬b 容器:兩個來源燈都綠也只到 YELLOW · rc 2 · 說明照寫來源燈(PR #870 Codex P1)",
            cg["lamp"] == "YELLOW" and cg["rc"] == 2 and "交接 GREEN · 驗收 GREEN · 容器上限 YELLOW" in cg["text"], cg["text"].splitlines()[0])
        red = compose_card({"handoff": {"lamp": "RED", "closeout": "GREEN", "pending": []}, "ledger": [], "git": None, "skipped": ["git"]}, True, "2026-01-02")
        chk("⑭ 交接紅 → 健康紅 · 下一動 = handoff check · rc 1 · 今日 0 項照寫", red["lamp"] == "RED" and red["rc"] == 1
            and "via-vcgc handoff check" in red["text"] and "0 項" in red["text"])
        with contextlib.redirect_stdout(io.StringIO()):
            rc_g = cmd_card([], via=t / "nothing_here", out=t / "out_g", git=lambda *a: None, host=True)
        gr = json.loads((t / "out_g" / "CARD_latest.json").read_text(encoding="utf-8"))
        chk("⑮ 三份來源全缺 → 灰 · rc 3 · 略過清單點名三份", rc_g == 3 and gr["lamp"] == "GRAY" and gr["counts"]["skipped"] == 3)
        with contextlib.redirect_stdout(io.StringIO()):
            rc_bad = cmd_card(["--since", "1/2/2026"], via=via, out=t / "out_bad", git=stub_git, host=True)
        chk("⑯ --since 錯形 → rc 1 · 零寫入", rc_bad == 1 and not (t / "out_bad").exists())
    seen = []
    orig_main, orig_argv = PRIOR.main, sys.argv
    PRIOR.main = lambda: seen.append(list(sys.argv[1:])) or 7
    try:
        sys.argv = ["x", "launch", "--plan"]
        rc_p = main()
    finally:
        PRIOR.main, sys.argv = orig_main, orig_argv
    chk("⑰ 其他動詞原樣交 v0129", rc_p == 7 and seen == [["launch", "--plan"]])
    with contextlib.redirect_stdout(io.StringIO()) as b:
        cmd_version()
    chk("⑱ version 印本版 · 前版 · 鏈長", VERSION in b.getvalue() and PRIOR_PATH.stem in b.getvalue())
    me = sys.modules[__name__]
    miss = [n for n in dir(PRIOR) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑲ TAILAPI:前版公開名稱都拿得到", not miss, miss[:5])
    tree = ast.parse(src_me)
    compile(src_me, __file__, "exec")
    net = sorted({(a.name if isinstance(n, ast.Import) else (n.module or "")).split(".")[0]
                  for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names} & {"socket", "requests", "urllib", "httpx", "aiohttp", "http"})
    chk("⑳ ast.parse + compile 過 · 零網路匯入", not net, net)
    ok = all(c for _, c, _ in rows)
    print(f"[{TAG}] 自測 {sum(c for _, c, _ in rows)}/{len(rows)} · {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
