#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_OperatorRules v0100 — CLAUDE.md 2026-11-30「1–4 全加」(VCGC-REQ304)四條寫成可執行的 VCGC 動詞

操作員 2026-11-30「將剛才對話中的功能展開寫成 py 功能整合進」。四條規則各一個動詞(只讀為主;寫入只寫本機產物與兩本只增帳):
  ① ladder <關鍵字…>        輸出極簡梯:先查「VCGC 現成工具 / 動詞 → 標準函式庫 → 本境已裝套件」有沒有現成的,
                             依序列出命中;都沒有才印「最小實作 + 自測」與缺口一行(照 REQ265 第 3 步收據寫黃)。
  ② graph <系統> node|nbr|community <名稱> [--max 15] [--allow-stale]
                             Graphify 只查局部:讀本機 graph.json(VCGC_StartupEngine 尾版的 graph_out),只印一個節點、
                             它的鄰居(上限 15)或一個社群(上限 15 個節點 + 總數);圖過期預設拒答、印重建指令。不讀 GRAPH_REPORT。
  ③ install-check [--env 名]  安裝前:基線要綠(envgov 的 RUN_latest / LKGC_latest),不綠就停並說先修。
     install-record --env 名 --plan 檔 --rc N --finished <安裝完成 UTC> --after 裝後指紋 [--before 指紋]
                             安裝後:rc 0 → 成功鎖帳寫一列 + 檢查「安裝完成之後」的 LKGC 快照(含這個境)與每日備份;缺一 = 黃「沒完成」。
                             rc ≠ 0 → 每日教訓帳寫一列、不碰成功鎖帳(基線不推進)。本動詞不裝任何東西(裁定 8)。
  ④ batch <夾> [--size 5] [--next | --done <批號> --note <結論>]
                             全景分批:按家族(去掉 _vNNNN)切成每批 ≤ 5 檔;--next 印下一批與省 Token 指令;
                             --done 把結論寫進每日教訓帳(PANORAMA_BATCH 列)並前移游標。游標存在 VIA_Reports(不入倉)。
不出網 · 不裝套件 · 不改任何引擎;只增帳一律尾端附加。
用法:python VIA_OperatorRules_v0100.py <動詞> … | --selftest
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(graceful;執行時載得到才算) =====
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "VIA_OperatorRules"
TAG = "VIA_OperatorRules v0100"
VERBS = ("ladder", "graph", "install-check", "install-record", "batch", "--selftest")
VIA = HERE.parents[3]
REG = VIA / "supportive modules" / "registry"
DAILY = VIA / "docs" / "handoff" / "daily"
LOCK_LEDGER = DAILY / "VIA_SuccessLock_Ledger_v0100.jsonl"
LESSONS = DAILY / "VIA_DailyLessons_Ledger_v0100.jsonl"
ENVGOV_OUT = VIA / "VIA_Reports" / "env_governance"
BACKUP_DIR = VIA / "docs" / "handoff" / "backup"
CURSOR_DIR = VIA / "VIA_Reports" / "operator_rules"
MAX_NEIGHBORS = 15
BATCH_SIZE = 5


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


def _tail(folder: Path, family: str):
    hits = [p for p in Path(folder).glob(family + "_v*.py") if _vnum(p) >= 0]
    return max(hits, key=_vnum) if hits else None


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _append(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _read_json(path: Path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


# ---------------------------------------------------------------- ① ladder
def _token_tool():
    lock = _read_json(REG / "VIA_ToolVersion_Lock_v0100.json") or {}
    path = (lock.get("token") or {}).get("path")
    p = (VIA.parent / path) if path and not Path(path).is_absolute() else (Path(path) if path else None)
    return p if p is not None and p.is_file() else None


def tool_registry() -> list:
    """VCGC 現成的動作:鎖冊工具(token tools --json)+ 省 Token 動詞(verbs)+ via-* 短指令(Register-VIA-Commands 尾版)。"""
    rows = []
    tok = _token_tool()
    if tok is not None:
        for args in (["tools", "--json"], ["verbs"]):
            try:
                r = subprocess.run([sys.executable, str(tok), *args], capture_output=True, text=True, encoding="utf-8",
                                   errors="replace", timeout=120, cwd=str(VIA.parent))
            except (OSError, subprocess.SubprocessError):
                continue
            if args[0] == "tools":
                try:
                    rows += json.loads(r.stdout[r.stdout.find("{"):]).get("rows") or []
                except ValueError:
                    pass
            else:
                rows += [{"family": "token " + ln.split()[0], "what": ln.strip()[:160]} for ln in r.stdout.splitlines()
                         if ln.startswith("  ") and ln.strip() and not ln.strip().startswith(("何時", "python3")) and ln.split()[0][0].isalpha()]
    fams = {}                                                      # VCGC 自己的家族尾版(registry 的 CGC_* · 交接 ai 夾的 VIA_* / VCGC_*)
    for folder, pat in ((REG, "CGC_*_v*.py"), (REG, "VCGC_*_v*.py"), (HERE.parent, "VIA_*_v*.py")):
        for f in folder.glob(pat):
            fam = re.sub(r"_v\d{4}$", "", f.stem)
            if _vnum(f) > _vnum(fams.get(fam, "x_v0000")):
                fams[fam] = f.name
    rows += [{"family": k, "what": "VCGC 家族尾版 " + v} for k, v in sorted(fams.items())]
    hub = max(VIA.glob("VCGC_CommandHub_v*.py"), key=_vnum, default=None)   # via-* 短指令也有寫在 Python 中樞的(via-graph …)
    hub_names = sorted(set(re.findall(r"[\"'](via-[a-z][\w-]*)[\"']", hub.read_text(encoding="utf-8", errors="replace")))) if hub else []
    rows += [{"family": n, "what": "VCGC 中樞短指令 · " + hub.name} for n in hub_names]
    seen = set()                                                   # 尾版是薄轉接、短指令散在整條鏈 → 新到舊取聯集、同名取最新
    for reg in sorted(VIA.glob("Register-VIA-Commands-v*.ps1"), key=lambda q: _vnum(q.stem.replace("-v", "_v")), reverse=True):
        txt = reg.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"function\s+global:(via-[\w-]+)[^\n]*", txt):
            if m.group(1) not in seen and m.group(1) not in hub_names:
                seen.add(m.group(1))
                rows.append({"family": m.group(1), "what": m.group(0)[:160], "from": reg.name})
    return rows


def ladder(words: list, tools: list | None = None, stdlib: set | None = None, dists: set | None = None) -> dict:
    """依序:VCGC 現成工具 → 標準函式庫 → 本境已裝套件;第一個有命中的台階就是答案。"""
    keys = [w.lower() for w in words if w.strip()]
    tools = tool_registry() if tools is None else tools
    stdlib = set(getattr(sys, "stdlib_module_names", ())) if stdlib is None else stdlib
    if dists is None:
        dists = {(d.metadata.get("Name") or "").lower() for d in importlib.metadata.distributions()}
    hit_tools = [t for t in tools if any(k in json.dumps(t, ensure_ascii=False).lower() for k in keys)]
    hit_std = sorted(m for m in stdlib if any(k in m.lower() for k in keys))
    hit_pkg = sorted(d for d in dists if d and any(k in d for k in keys))
    steps = [("VCGC 現成工具 / 動詞", [t.get("family") or t.get("name") or t.get("role") or str(t)[:60] for t in hit_tools]),
             ("標準函式庫", hit_std), ("本境已裝套件", hit_pkg)]
    first = next((name for name, hits in steps if hits), None)
    return {"words": keys, "steps": [{"step": n, "hits": h[:10], "count": len(h)} for n, h in steps],
            "answer": first or "最小實作 + 自測",
            "gap": None if first else "缺口:%s · 最接近的現有動作:無命中 · 差在哪:三階都沒有現成的" % " ".join(keys)}


# ---------------------------------------------------------------- ② graph
def graph_paths(system: str):
    se = _tail(REG, "VCGC_StartupEngine")
    out = None
    status = {"status": "UNKNOWN"}
    if se is not None:
        try:
            m = _load(se, se.stem + "_rules")
            out = m.graph_out()
            status = m.graph_status(VIA.parent, out=out, tool={"state": "READY"})
        except Exception as e:  # noqa: BLE001 — 拿不到就照實回 UNKNOWN
            status = {"status": "UNKNOWN", "why": "%s: %s" % (type(e).__name__, str(e)[:120])}
    out = Path(out) if out else VIA / "VIA_Reports" / "vcgc" / "agentos" / "graphify"
    sys_state = (status.get("systems") or {}).get(system, "ABSENT" if not (out / system / "graphify-out" / "graph.json").is_file() else "UNKNOWN")
    return out / system / "graphify-out" / "graph.json", sys_state


def graph_query(graph: dict, mode: str, name: str, cap: int = MAX_NEIGHBORS) -> dict:
    """只回局部:一個節點 / 它的鄰居 / 一個社群;上限 cap,總數照報。"""
    cap = max(1, min(int(cap), MAX_NEIGHBORS))
    nodes = graph.get("nodes") or []
    links = graph.get("links") or graph.get("edges") or []
    key = name.lower()

    def slim(n):
        return {k: n.get(k) for k in ("id", "label", "community", "source_file", "source_location") if n.get(k) is not None}
    match = [n for n in nodes if str(n.get("id", "")).lower() == key or str(n.get("label", "")).lower() == key] or \
            [n for n in nodes if key in str(n.get("id", "")).lower()][:cap]
    if mode == "node":
        return {"mode": "node", "matches": len(match), "nodes": [slim(n) for n in match[:cap]]}
    if mode == "nbr":
        if not match:
            return {"mode": "nbr", "matches": 0, "neighbors": [], "total": 0}
        nid = match[0].get("id")
        nb = [(l.get("target"), l.get("relation"), "out") for l in links if l.get("source") == nid] + \
             [(l.get("source"), l.get("relation"), "in") for l in links if l.get("target") == nid]
        return {"mode": "nbr", "node": slim(match[0]), "total": len(nb),
                "neighbors": [{"id": a, "relation": r, "dir": d} for a, r, d in nb[:cap]]}
    if mode == "community":
        if match and match[0].get("community") is not None and not key.isdigit():
            cid = match[0]["community"]
        else:
            cid = int(key) if key.isdigit() else None
        members = [n for n in nodes if n.get("community") == cid]
        return {"mode": "community", "community": cid, "total": len(members), "nodes": [slim(n) for n in members[:cap]]}
    raise ValueError("mode 只收 node · nbr · community")


# ---------------------------------------------------------------- ③ install
def _ts(v):
    """LKGC ts(20261129_180011_1805)· BACKUP 檔名(20261130_010101Z)· ISO → datetime(UTC);讀不懂回 None。"""
    if not v:
        return None
    s = str(v)
    for fmt, n in (("%Y%m%d_%H%M%S", 15), ("%Y-%m-%dT%H:%M:%S", 19)):
        try:
            return datetime.strptime(s[:n], fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def baseline(env: str | None = None, out: Path = ENVGOV_OUT) -> dict:
    """安裝前的基線:只看「現在」乾不乾淨(RUN_latest;指定境看該境那一列)。舊的 LKGC 只代表有回滾點,
    不代表現在乾淨(PR #812 Codex P2:lkgc_promote 會保留前一次成功快照)。"""
    run = _read_json(out / "RUN_latest.json") or {}
    lk = _read_json(out / "LKGC_latest.json") or {}
    row = next((r for r in run.get("via_rows") or [] if r.get("env") == env), None) if env else None
    if env and row is not None:
        ok = row.get("status") == "OK" and not row.get("conflicts")
        src = "RUN_latest · %s %s · 衝突 %s" % (env, row.get("status"), row.get("conflicts"))
    elif env:
        ok, src = False, "RUN_latest 沒有 %s 這一列(先跑 via-envgov run)" % env
    else:
        ok = run.get("verdict") == "GREEN"
        src = "RUN_latest 總判 %s" % run.get("verdict", "沒跑過")
    origin = ("LKGC" if lk.get("eligible") else "修好後的基線") if ok else None
    return {"lamp": "GREEN" if ok else ("GRAY" if not run else "RED"), "origin": origin, "source": src,
            "lkgc_ts": lk.get("ts"), "rollback": bool(lk.get("eligible")), "run_ts": run.get("ts"),
            "next": None if ok else "現在的基線不綠:先 via-envgov plan → 操作員 via-envgov apply --approve,修好再裝(裁定 8);舊 LKGC 只是回滾點"}


def install_record(env: str, plan: str, rc: int, before: str = "", after: str = "", today: str | None = None,
                   lock_path: Path = LOCK_LEDGER, lessons_path: Path = LESSONS, out: Path = ENVGOV_OUT,
                   backup_dir: Path = BACKUP_DIR, git_head: str | None = None, finished: str | None = None) -> dict:
    """成功 → 成功鎖帳一列 + 這次安裝之後的 LKGC 快照(含這個境)+ 這次安裝之後的每日備份,缺一 = 沒完成;
    失敗 → 教訓帳一列、不推進基線。快照與備份都要晚於安裝完成時間(PR #812 Codex P2:不吃舊快照 / 早上的備份)。"""
    today = today or datetime.now(timezone.utc).strftime("%Y%m%d")
    if rc != 0:
        row = {"id": "LL-%s-INST-%s" % (today, hashlib.sha256((env + plan + _now()).encode()).hexdigest()[:6]),
               "date": "%s-%s-%s" % (today[:4], today[4:6], today[6:]), "status": "INSTALL_FAILED",
               "problem": "安裝失敗 · 境 %s · 計畫 %s · rc %d" % (env, plan, rc), "cause": "見安裝閘日誌",
               "fix": "不推進基線;回上一個 LKGC", "check": "下一輪先 install-check(基線綠才裝)"}
        _append(lessons_path, row)
        return {"done": False, "lamp": "RED", "wrote": [str(lessons_path)], "missing": [], "why": "安裝 rc %d → 只寫教訓帳" % rc}
    fin = _ts(finished)
    lk = _read_json(out / "LKGC_latest.json") or {}
    rec = (lk.get("envs") or {}).get(env) or {}                    # 逐境晉升(MDL135 lkgc_promote):看這個境自己的 good_at,
    lk_at = _ts(rec.get("good_at"))                                 # 不看全境 ts / eligible(別的境壞不擋這個境;PR #812 Codex P2)
    lk_ok = bool(fin and lk_at and lk_at >= fin and not rec.get("stale_since"))
    bks = [(_ts(p.stem.replace("BACKUP_MANIFEST_", "")), p) for p in backup_dir.glob("BACKUP_MANIFEST_2*.json")] if backup_dir.is_dir() else []
    bk_ok = bool(fin and any(t and t >= fin for t, _ in bks))
    row = {"locked_at": _now(), "git_head": git_head or _git_head(), "kind": "INSTALL", "env": env, "plan": plan,
           "dist_fp_before": before, "dist_fp_after": after, "finished": finished, "lkgc_ts": rec.get("good_at"),
           "lkgc_after_install": lk_ok, "backup_after_install": bk_ok, "what": "安裝成功 · 境 %s(VCGC-REQ304 ③)" % env}
    _append(lock_path, row)
    missing = [n for n, ok in (("安裝完成時間 --finished", bool(fin)), ("裝後指紋 --after", bool(after)),
                               ("安裝之後的 LKGC 快照(含 %s)" % env, lk_ok), ("安裝之後的每日備份", bk_ok)) if not ok]
    return {"done": not missing, "lamp": "GREEN" if not missing else "YELLOW", "wrote": [str(lock_path)], "missing": missing,
            "why": "四樣齊全" if not missing else "缺 %s → 沒完成,補齊前不推進基線" % " · ".join(missing)}


def _git_head() -> str:
    try:
        return subprocess.run(["git", "-C", str(VIA.parent), "rev-parse", "--short=9", "HEAD"], capture_output=True,
                              text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


# ---------------------------------------------------------------- ④ batch
def batches(folder: Path, size: int = BATCH_SIZE) -> list:
    """按家族(檔名去掉 _vNNNN)分組,每批 ≤ size 檔;同一家族不拆到兩批(家族大於 size 就自成多批)。"""
    files = sorted(p for p in Path(folder).rglob("*.py") if "__pycache__" not in p.parts)
    fam = {}
    for p in files:
        fam.setdefault(re.sub(r"_v\d{4}$", "", p.stem), []).append(p)
    out, cur = [], []
    for name in sorted(fam):
        group = fam[name]
        if len(cur) + len(group) > size and cur:
            out.append(cur)
            cur = []
        while len(group) > size:
            out.append(group[:size])
            group = group[size:]
        cur += group
    if cur:
        out.append(cur)
    return out


def _cursor_path(folder: Path, root: Path = CURSOR_DIR) -> Path:
    return root / ("batch_%s.json" % hashlib.sha256(str(Path(folder).resolve()).encode()).hexdigest()[:12])


def batch_next(folder: Path, size: int = BATCH_SIZE, root: Path = CURSOR_DIR) -> dict:
    plan = batches(folder, size)
    cur = (_read_json(_cursor_path(folder, root)) or {}).get("done", 0)
    if cur >= len(plan):
        return {"batch": None, "total": len(plan), "done": cur, "files": []}
    rel = [str(p.relative_to(VIA)) if VIA in p.parents else str(p) for p in plan[cur]]
    return {"batch": cur + 1, "total": len(plan), "done": cur, "files": rel,
            "cmds": ['python3 "$E" read "%s"' % r for r in rel]}


def batch_done(folder: Path, number: int, note: str, size: int = BATCH_SIZE, root: Path = CURSOR_DIR,
               lessons_path: Path = LESSONS) -> dict:
    nxt = batch_next(folder, size, root)
    if nxt["batch"] != number:
        return {"ok": False, "why": "目前待做的是第 %s 批,不是第 %d 批" % (nxt["batch"], number)}
    if not note.strip():
        return {"ok": False, "why": "--note 不能空:結論要當輪落帳"}
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    _append(lessons_path, {"id": "LL-%s-PB%03d" % (today, number), "date": "%s-%s-%s" % (today[:4], today[4:6], today[6:]),
                           "status": "PANORAMA_BATCH", "problem": "全景第 %d/%d 批:%s" % (number, nxt["total"], " · ".join(nxt["files"]))[:600],
                           "cause": str(folder), "fix": note.strip()[:600], "check": "下一批先讀本帳與交接冊"})
    cp = _cursor_path(folder, root)
    cp.parent.mkdir(parents=True, exist_ok=True)
    cp.write_text(json.dumps({"folder": str(folder), "done": number, "at": _now()}, ensure_ascii=False), encoding="utf-8")
    return {"ok": True, "done": number, "total": nxt["total"]}


# ---------------------------------------------------------------- CLI
def _opt(a: list, name: str, default=None):
    if name in a:
        i = a.index(name)
        return a[i + 1] if i + 1 < len(a) else default
    return default


def _say(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=1), flush=True)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] in ("-h", "help"):
        print(__doc__)
        return 0
    verb, rest = a[0], a[1:]
    if verb in ("--selftest", "selftest"):
        return selftest()
    if verb == "ladder":
        r = ladder([w for w in rest if not w.startswith("--")])
        _say(r)
        return 0 if r["gap"] is None else 2
    if verb == "graph":
        if len(rest) < 3:
            print("用法:graph <系統> node|nbr|community <名稱> [--max 15] [--allow-stale]")
            return 2
        gp, state = graph_paths(rest[0])
        if not gp.is_file():
            _say({"lamp": "GRAY", "why": "沒有 %s 的圖" % rest[0], "fix": "via-graph build --sys %s(只跑本機 AST)" % rest[0]})
            return 3
        if state == "STALE" and "--allow-stale" not in rest:
            _say({"lamp": "YELLOW", "why": "%s 的圖過期,不拿過期圖下結論" % rest[0], "fix": "via-graph build --sys %s" % rest[0]})
            return 2
        r = graph_query(json.loads(gp.read_text(encoding="utf-8")), rest[1], rest[2], int(_opt(rest, "--max", MAX_NEIGHBORS)))
        r["graph_state"] = state
        _say(r)
        return 0
    if verb == "install-check":
        r = baseline(_opt(rest, "--env"))
        _say(r)
        return {"GREEN": 0, "GRAY": 3}.get(r["lamp"], 1)
    if verb == "install-record":
        env, plan, rc = _opt(rest, "--env"), _opt(rest, "--plan", ""), _opt(rest, "--rc")
        if not env or rc is None:
            print("用法:install-record --env 名 --plan 檔 --rc N --finished <UTC> --after 指紋 [--before 指紋]")
            return 2
        r = install_record(env, plan, int(rc), _opt(rest, "--before", ""), _opt(rest, "--after", ""), finished=_opt(rest, "--finished"))
        _say(r)
        return 0 if r["done"] else (2 if r["lamp"] == "YELLOW" else 1)
    if verb == "batch":
        if not rest:
            print("用法:batch <夾> [--size 5] [--next | --done <批號> --note <結論>]")
            return 2
        folder = Path(rest[0]) if Path(rest[0]).is_absolute() else VIA / rest[0]
        size = int(_opt(rest, "--size", BATCH_SIZE))
        if "--done" in rest:
            r = batch_done(folder, int(_opt(rest, "--done")), _opt(rest, "--note", "") or "", size)
            _say(r)
            return 0 if r["ok"] else 1
        _say(batch_next(folder, size))
        return 0
    print("未知動詞 %s;已知:%s" % (verb, " · ".join(VERBS)))
    return 2


def selftest() -> int:
    import ast
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 零網路 · 零安裝 · 不寫真帳)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    r1 = ladder(["json"], tools=[{"family": "CGC_MDL158_VIAPanoramaAuditRepair", "role": "省 Token read json"}], stdlib={"json", "os"}, dists={"orjson"})
    r2 = ladder(["zzqq"], tools=[], stdlib={"json"}, dists={"numpy"})
    r3 = ladder(["fancyjson"], tools=[], stdlib={"json"}, dists={"fancyjson"})
    chk("② ladder:先 VCGC 工具、再標準庫、再已裝套件;三階都沒有 → 最小實作 + 缺口一行",
        r1["answer"].startswith("VCGC") and r2["answer"] == "最小實作 + 自測" and r2["gap"].startswith("缺口")
        and r3["answer"] == "本境已裝套件", (r1["answer"], r2, r3["answer"]))
    g = {"nodes": [{"id": "a", "label": "A", "community": 1}] + [{"id": "n%d" % i, "community": 1 if i < 3 else 2} for i in range(30)],
         "links": [{"source": "a", "target": "n%d" % i, "relation": "calls"} for i in range(30)]}
    q1, q2, q3 = graph_query(g, "node", "a"), graph_query(g, "nbr", "a", 99), graph_query(g, "community", "a")
    chk("③ graph 只回局部:節點 · 鄰居上限 15(總數照報 30)· 社群上限 15",
        q1["nodes"][0]["id"] == "a" and len(q2["neighbors"]) == MAX_NEIGHBORS and q2["total"] == 30
        and q3["community"] == 1 and q3["total"] == 4, (q1, q2["total"], q3))
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        out = t / "eg"
        out.mkdir()
        (out / "RUN_latest.json").write_text(json.dumps({"verdict": "RED", "ts": "x", "via_rows": [
            {"env": "via_x", "status": "OK", "conflicts": 0}, {"env": "via_bad", "status": "CONFLICT", "conflicts": 3}]}), encoding="utf-8")
        (out / "LKGC_latest.json").write_text(json.dumps({"ts": "20261129_180011_1805", "eligible": True, "envs": {"via_bad": {}, "via_x": {}}}), encoding="utf-8")
        b_red, b_env, b_bad = baseline(None, out), baseline("via_x", out), baseline("via_bad", out)
        b_gray = baseline(None, t / "none")
        chk("④ install-check:總判紅 → 停 · 指定境乾淨 → 綠 · 舊 LKGC eligible 但現在有衝突 → 紅(Codex P2)· 沒跑過 → 灰",
            b_red["lamp"] == "RED" and "先 via-envgov plan" in b_red["next"] and b_env["lamp"] == "GREEN" and b_env["origin"] == "LKGC"
            and b_bad["lamp"] == "RED" and b_bad["rollback"] and b_gray["lamp"] == "GRAY", (b_red, b_env, b_bad, b_gray))
        lock, les, bk = t / "lock.jsonl", t / "les.jsonl", t / "bk"
        bk.mkdir()
        (bk / "BACKUP_MANIFEST_20261130_010101Z.json").write_text("{}", encoding="utf-8")
        kw = dict(lock_path=lock, lessons_path=les, out=out, backup_dir=bk, git_head="h")
        f1 = install_record("via_x", "p.json", 1, **kw)
        f2 = install_record("via_x", "p.json", 0, after="fp", finished="2026-11-30T09:00:00", **kw)
        (out / "LKGC_latest.json").write_text(json.dumps({"ts": "20261129_180011_1805", "eligible": False, "envs": {
            "via_x": {"good_at": "20261130_100000_0001"}, "via_bad": {"good_at": "20261130_100000_0001", "stale_since": "20261130_100000_0001"}}}),
            encoding="utf-8")
        (bk / "BACKUP_MANIFEST_20261130_100500Z.json").write_text("{}", encoding="utf-8")
        f3 = install_record("via_x", "p.json", 0, after="fp", finished="2026-11-30T09:00:00", **kw)
        f4 = install_record("via_y", "p.json", 0, after="fp", finished="2026-11-30T09:00:00", **kw)
        f5 = install_record("via_x", "p.json", 0, finished=None, **kw)
        f6 = install_record("via_bad", "p.json", 0, after="fp", finished="2026-11-30T09:00:00", **kw)
        lock_rows = lock.read_text(encoding="utf-8").splitlines()
        chk("⑤ install-record:失敗只寫教訓帳 · 舊 LKGC / 早上的備份不算(Codex P2)· 該境自己的 good_at 在安裝之後(全境 ts 舊、別的境壞也算;Codex P2)+ 備份 → 綠 · 該境 stale / 別的境 / 沒給完成時間與裝後指紋 → 黃",
            not f1["done"] and les.is_file() and not f2["done"] and len(f2["missing"]) == 2 and f3["done"]
            and not f4["done"] and any("via_y" in m for m in f4["missing"]) and not f5["done"] and len(f5["missing"]) >= 3
            and not f6["done"] and len(lock_rows) == 5 and json.loads(lock_rows[-1])["kind"] == "INSTALL", (f2, f3, f4, f5, f6))
        src = t / "src"
        src.mkdir()
        for n in ("A_v0100", "A_v0101", "B_v0100", "C_v0100", "C_v0101", "C_v0102", "D_v0100"):
            (src / (n + ".py")).write_text("x = 1\n", encoding="utf-8")
        plan = batches(src, 5)
        cur = t / "cur"
        n1 = batch_next(src, 5, cur)
        bad = batch_done(src, 2, "x", 5, cur, les)
        empty = batch_done(src, 1, " ", 5, cur, les)
        d1 = batch_done(src, 1, "A/B 沒問題", 5, cur, les)
        n2 = batch_next(src, 5, cur)
        chk("⑥ batch:每批 ≤ 5 檔 · 同家族不拆 · --next 給下一批與 read 指令 · --done 要對批號且結論不能空 · 結論進教訓帳並前移",
            all(len(b) <= 5 for b in plan) and [len(b) for b in plan] == [3, 4] and n1["batch"] == 1 and n1["cmds"]
            and not bad["ok"] and not empty["ok"] and d1["ok"] and n2["batch"] == 2
            and "PANORAMA_BATCH" in les.read_text(encoding="utf-8"), ([len(b) for b in plan], n1, n2))
    rc_unknown = main(["nope"])
    chk("⑦ CLI:未知動詞 rc 2 · 動詞表含四條規則的動詞", rc_unknown == 2 and {"ladder", "graph", "install-check", "install-record", "batch"} <= set(VERBS))
    srcs = HERE.read_text(encoding="utf-8")
    tree = ast.parse(srcs)
    names = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑧ 第 3 行標記 · 語法樹真匯入加速器 · 不出網(不匯入 urllib / requests / socket)· 不呼叫 pip / 安裝閘 · 不寫同意閘",
        srcs.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names)
        and ('"' + "p" + "ip" + '"') not in srcs and ("environ[\"VIA_NET_" + "CONSENT\"] =") not in srcs, sorted(names))
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
