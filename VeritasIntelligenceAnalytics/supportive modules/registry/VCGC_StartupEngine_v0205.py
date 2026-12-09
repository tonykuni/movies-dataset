#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_StartupEngine v0205 — 薄尾(v0204 以前一字不動):onestop 一個指令 = 檢查 → 安裝計畫 → 部署 → 展開所有動作

操作員 2026-12-09:「用 VCGC token-saving tool,一個指令整合 Graphify · OmniRoute · Ponytail · agent-mem,
一鍵檢查安裝部署功能、展開所有動作」+ 貼上的五類本機工具清單(備份 · Lesson-Learn · SSOT · Regex / 同義字 · 指令版本註冊)
與「可以用 DuckDB 管理嗎」。本版只加三個動詞,其餘照前版:
  onestop [--check-only] [--no-graph]   ① 省 Token 工具在不在 ② 四樣清點(v0204 inventory)③ 五類套件在不在
                                        ④ 寫安裝計畫(只寫不裝)⑤ 部署:過期的圖重建(本機 AST)+ core build ⑥ 展開所有動作
  core build | tables | ask <字>        五類正本(JSON / JSONL 冊)→ parquet → DuckDB view;正本不變,DuckDB 只是索引(REQ339)
  actions                               只印第 ⑥ 步
參數全在規則冊 VIA_VCGC_OneStop_Rules 尾版;冊不在 = fail closed(rc 2,不猜)。
不裝、不 pip、不設同意閘(裁定 8)· OmniRoute 只探測(裁定 11)· 零網路(不下載 DuckDB 擴充)· 不碰 TA-Lib。
用法:python <本檔> onestop | core build | core ask <字> | actions | --selftest(其餘動詞照前版)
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

VERSION = "v0205"
STEM = "VCGC_StartupEngine"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve()
RULES_GLOB = "VIA_VCGC_OneStop_Rules_v*.json"
RECEIPT = "onestop_status.json"
PLAN = "onestop_install_plan.json"
VERBS = ("onestop", "core", "actions")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + HERE.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0204
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V0200 = PRIOR._owner_of("omniroute_probe") if "omniroute_probe" not in vars(PRIOR) else PRIOR
V0202 = PRIOR._owner_of("graph_status")
VIA = V0200.VIA


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


class RulesMissing(RuntimeError):
    pass


def rules(folder: Path | None = None) -> dict:
    """規則冊尾版;不在或讀不了 = fail closed。"""
    hits = sorted((folder or HERE.parent).glob(RULES_GLOB), key=_vnum)
    if not hits:
        raise RulesMissing(f"規則冊 {RULES_GLOB} 不在")
    try:
        d = json.loads(hits[-1].read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RulesMissing(f"規則冊 {hits[-1].name} 讀不了:{type(exc).__name__}") from exc
    for k in ("actions", "libs", "core"):
        if k not in d:
            raise RulesMissing(f"規則冊 {hits[-1].name} 少了 {k}")
    return dict(d, _file=hits[-1].name)


def _tail(folder: Path, pattern: str) -> Path | None:
    hits = sorted(folder.glob(pattern), key=lambda p: (_vnum(p), p.name))
    return hits[-1] if hits else None


def token_check() -> dict:
    """省 Token 工具:鎖冊上的那一支在不在、verbs 跑不跑得起來(只跑 verbs,不掃倉)。"""
    lock = HERE.parent / "VIA_ToolVersion_Lock_v0100.json"
    try:
        rel = json.loads(lock.read_text(encoding="utf-8"))["token"]["path"]
    except (OSError, ValueError, KeyError) as exc:
        return {"ok": False, "detail": f"鎖冊讀不到 token:{type(exc).__name__}", "verbs": 0, "file": ""}
    p = V0200.REPO / rel if hasattr(V0200, "REPO") else VIA.parent / rel
    if not p.is_file():
        return {"ok": False, "detail": f"鎖冊上的檔不在:{Path(rel).name}", "verbs": 0, "file": Path(rel).name}
    r = subprocess.run([sys.executable, str(p), "verbs"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
    m = re.search(r"(\d+)\s*個", r.stdout.splitlines()[0] if r.stdout else "")
    n = int(m.group(1)) if m else 0
    return {"ok": r.returncode == 0 and n > 0, "detail": f"{p.name} · verbs rc {r.returncode} · {n} 個動詞", "verbs": n, "file": p.name}


def libs_check(book: dict, find=importlib.util.find_spec) -> dict:
    """五類清單在不在(find_spec,不匯入);三數 = 應查 · 已查 · 略過。"""
    out, total, seen = {}, 0, 0
    for cat, items in book["libs"].items():
        rows = []
        for it in items:
            total += 1
            if it["kind"] == "exe":
                have = any((Path(d) / (it["module"] + e)).is_file() for d in os.environ.get("PATH", "").split(os.pathsep) if d for e in ("", ".exe"))
            else:
                try:
                    have = find(it["module"]) is not None
                except (ImportError, ValueError):
                    have = False
            seen += 1
            rows.append(dict(it, present=have))
        out[cat] = rows
    flat = [r for rows in out.values() for r in rows]
    return {"by_cat": out, "expected": total, "checked": seen, "skipped": [],
            "present": sum(r["present"] for r in flat), "missing": [r["name"] for r in flat if not r["present"]]}


def install_plan(inv: dict, libs: dict, book: dict, write: bool = True) -> dict:
    """只寫計畫:四樣各自的修法 + 沒裝的候選;一律走安裝閘,由操作員的手。"""
    need = [r for r in libs["by_cat"].get("engine", []) if not r["present"]]
    plan = {"tool": TAG, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "where": V0200.where() if hasattr(V0200, "where") else "",
            "route": "via-health → via-install --plan-check → via-install --from-plan --yes(操作員在主機下;本工具不裝)",
            "tools": [{"tool": r["tool"], "in_use": r["in_use"], "fix": r["fix"]} for r in inv["rows"] if r.get("fix") and r["fix"] != "—"],
            "required_missing": [r["name"] for r in need],
            "candidates_missing": {c: [r["name"] for r in rows if not r["present"]] for c, rows in libs["by_cat"].items() if c != "engine"},
            "note": "候選沒裝 = 灰(未採用);要採用先出 Baseline 新版再走安裝閘。"}
    if write:
        V0200.save(V0200.work_dir() / PLAN, plan)
    return plan


# ---------- core:五類正本 → parquet → DuckDB view ----------
def _rows_for(spec: dict, via: Path) -> tuple:
    """回 (列, 來源檔名[]);來源不在 = 空列,由呼叫端點名。"""
    kind, cols = spec["kind"], spec["cols"]
    files = sorted(via.glob(spec["glob"]))
    if kind == "book_tails":
        fam = {}
        for p in files:
            fam.setdefault(re.sub(r"_v\d{4}$", "", p.stem), []).append(p)
        rows = []
        for name, ps in sorted(fam.items()):
            t = max(ps, key=_vnum)
            b = t.read_bytes().replace(b"\r\n", b"\n")
            rows.append({"family": name, "version": t.stem[-5:], "file": t.name, "bytes": len(b),
                         "sha256_16": hashlib.sha256(b).hexdigest()[:16], "versions": len(ps)})
        return rows, [f"{len(files)} 檔 / {len(fam)} 家族"]
    if kind == "json_files":
        rows = []
        for p in files:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            rows.append({c: d.get(c) for c in cols})
        return rows, [f"{len(files)} 檔"]
    src = max(files, key=lambda p: (_vnum(p), p.name)) if files else None
    if src is None:
        return [], []
    if kind == "jsonl":
        rows = []
        for line in src.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                rows.append({c: d.get(c) for c in cols})
        return rows, [src.name]
    part = json.loads(src.read_text(encoding="utf-8")).get(spec["key"]) or {}
    if kind == "json_dict":
        rows = [dict({c: (v.get(c) if isinstance(v, dict) else None) for c in cols}, name=k) for k, v in part.items()]
    elif kind == "json_synonyms":
        rows = [{"canonical_name": k, "alias": a} for k, v in part.items() for a in (v if isinstance(v, list) else [])]
    else:                                                        # json_list
        rows = [{c: d.get(c) for c in cols} for d in part if isinstance(d, dict)]
    return rows, [src.name]


def _cell(v):
    return v if v is None or isinstance(v, (str, int, float, bool)) else json.dumps(v, ensure_ascii=False)


def core_build(book: dict | None = None, via: Path | None = None, out: Path | None = None) -> dict:
    book = rules() if book is None else book
    via = VIA if via is None else via
    spec = book["core"]
    lack = [m for m in spec["required"] if importlib.util.find_spec(m) is None]
    if lack:
        return {"lamp": "YELLOW", "why": f"缺 {', '.join(lack)}(SKIP 不是綠;列進安裝計畫)", "tables": [], "expected": len(spec["tables"]), "built": 0, "skipped": [t["table"] for t in spec["tables"]]}
    import duckdb
    import pyarrow as pa
    import pyarrow.parquet as pq
    out = via / spec["out"] if out is None else out
    out.mkdir(parents=True, exist_ok=True)
    done, skipped, views = [], [], []
    for t in spec["tables"]:
        rows, src = _rows_for(t, via)
        if not rows:
            skipped.append({"table": t["table"], "why": "來源不在或 0 列"})
            continue
        cols = t["cols"]
        same = _uniform(rows, cols)
        data = {}
        for c in cols:
            vals = [_cell(r.get(c)) for r in rows]
            if not same or all(v is None for v in vals):
                data[c] = pa.array([None if v is None else str(v) for v in vals], type=pa.string())
            else:
                data[c] = pa.array(vals)
        tbl = pa.table(data)
        pqf = out / f"{t['table']}_latest.parquet"
        tmp = pqf.with_name(f".{pqf.name}.{os.getpid()}.sdd_tmp")
        pq.write_table(tbl, tmp)
        os.replace(tmp, pqf)
        done.append({"table": t["table"], "domain": t["domain"], "rows": len(rows), "source": src, "parquet": pqf.name})
        views.append((t["table"], pqf))
    db, db_note = out / spec["db"], "OK"
    try:
        con = duckdb.connect(str(db))
        for name, pqf in views:
            con.execute(f"CREATE OR REPLACE VIEW {name} AS SELECT * FROM read_parquet('{pqf.as_posix()}')")
        con.execute("CREATE OR REPLACE MACRO normalize_term(t) AS COALESCE((SELECT canonical_name FROM synonym_registry "
                    "WHERE lower(alias) = lower(trim(t)) LIMIT 1), trim(t))" if any(n == "synonym_registry" for n, _ in views) else "SELECT 1")
        con.close()
    except Exception as exc:  # noqa: BLE001 — 檔鎖等照實回報;parquet 仍是資料本體
        db_note = f"{type(exc).__name__}: {str(exc)[:120]}"
    res = {"tool": TAG, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "rules": book.get("_file", ""), "out": str(out), "db": spec["db"], "db_note": db_note,
           "expected": len(spec["tables"]), "built": len(done), "skipped": skipped, "tables": done,
           "lamp": "GREEN" if len(done) == len(spec["tables"]) and db_note == "OK" else "YELLOW"}
    V0200.save(out / "core_status.json", res)
    return res


def _uniform(rows: list, cols: list) -> bool:
    """每欄的非空值同一型別才照原型別寫;否則整張轉字串(不猜)。"""
    for c in cols:
        kinds = {type(_cell(r.get(c))) for r in rows if r.get(c) is not None}
        if len(kinds - {int, float}) > 1 or (kinds & {int, float} and kinds - {int, float}):
            return False
    return True


def core_query(sql: str, params: list | None = None, out: Path | None = None, book: dict | None = None) -> list:
    import duckdb
    book = rules() if book is None else book
    db = (VIA / book["core"]["out"] if out is None else out) / book["core"]["db"]
    con = duckdb.connect(str(db), read_only=True)
    try:
        cur = con.execute(sql, params or [])
        names = [d[0] for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]
    finally:
        con.close()


def core_ask(word: str, table: str | None = None, limit: int = 5, out: Path | None = None, book: dict | None = None) -> list:
    book = rules() if book is None else book
    table = table or book["core"]["ask_default"]
    spec = next((t for t in book["core"]["tables"] if t["table"] == table), None)
    if spec is None:
        raise ValueError(f"沒有這張表:{table}")
    where = " OR ".join(f'CAST("{c}" AS VARCHAR) ILIKE ?' for c in spec["cols"])   # 欄名加引號(check 是保留字)
    return core_query(f"SELECT * FROM {table} WHERE {where} LIMIT {int(limit)}", [f"%{word}%"] * len(spec["cols"]), out, book)


def graph_deploy(inv: dict, runner=None) -> list:
    """過期 / 沒有的圖重建(只跑本機 AST;一次一張,每張一行心跳)。工具不在就不跑,照實寫。"""
    g = V0202.graph_status(V0200.REPO if hasattr(V0200, "REPO") else VIA.parent)
    todo = [s for s, v in g["systems"].items() if v != "FRESH"]
    if g["tool"] != "READY":
        return [{"system": s, "state": "SKIP", "why": f"graphify 工具 {g['tool']}(列進安裝計畫)"} for s in todo]
    hub = _tail(HERE.parent, "CGC_MDL280_VCGCAgentOSHub_v*.py")
    rows = []
    for s in todo:
        t0 = time.time()
        if runner is not None:
            rc, tail = runner(s)
        else:
            r = subprocess.run([sys.executable, str(hub), "graphify", "run", "--system", s], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", env=dict(os.environ, VIA_FROM_VCGC="YES"), timeout=1800)
            rc, tail = r.returncode, (r.stdout.strip().splitlines() or [""])[-1]
        rows.append({"system": s, "state": "GREEN" if rc == 0 else "RED", "rc": rc, "sec": round(time.time() - t0, 1), "tail": tail[:200]})
        print(f"  [graph] {s} rc {rc} · {rows[-1]['sec']}s · {tail[:120]}", flush=True)
    return rows


def print_actions(book: dict) -> int:
    hub = _tail(HERE.parent, "CGC_MDL280_VCGCAgentOSHub_v*.py")
    n = sum(len(v) for v in book["actions"].values())
    print(f"[actions] {TAG} · {len(book['actions'])} 組 · {n} 個動作 · $S = {HERE.name} · $H = {hub.name if hub else '?'} · $E = 鎖冊 token 那一支 · $V = CGC_MDL149 尾版", flush=True)
    for grp, items in book["actions"].items():
        print(f"  {grp}", flush=True)
        for it in items:
            print(f"    {it['do']:<24} {it['cmd']}", flush=True)
    return 0


def onestop(check_only: bool = False, graph: bool = True, book: dict | None = None) -> dict:
    book = rules() if book is None else book
    accel = V0200.accel_env()["accel_loaded"]
    print(f"[onestop] {TAG} · 規則冊 {book.get('_file')} · 加速器 {'載到' if accel else '沒載到(假加速 = 黃)'}", flush=True)
    tok = token_check()
    print(f"[1 省 Token] {'OK' if tok['ok'] else 'RED'} · {tok['detail']}", flush=True)
    inv = PRIOR.inventory()
    print(f"[2 四樣] {inv['summary']} · {inv['lamp']}", flush=True)
    for r in inv["rows"]:
        print(f"  {r['tool']:<10} 裝了 {'是' if r['installed'] else '否'} · 在用 {r['in_use']}", flush=True)
    libs = libs_check(book)
    print(f"[3 套件] 應查 {libs['expected']} · 已查 {libs['checked']} · 略過 {len(libs['skipped'])} · 在 {libs['present']} · 不在 {len(libs['missing'])}", flush=True)
    for cat, rows in libs["by_cat"].items():
        print(f"  {cat:<8} 在 {sum(r['present'] for r in rows)}/{len(rows)} · 不在:{'、'.join(r['name'] for r in rows if not r['present']) or '—'}", flush=True)
    plan = install_plan(inv, libs, book)
    print(f"[4 安裝計畫] 只寫不裝 · 四樣待修 {len(plan['tools'])} · 必要缺 {len(plan['required_missing'])} · {V0200.work_dir() / PLAN}", flush=True)
    graphs, core = [], {"lamp": "GRAY", "why": "--check-only"}
    if not check_only:
        print("[5 部署] 圖重建(本機 AST)+ core build", flush=True)
        graphs = graph_deploy(inv) if graph else [{"system": "*", "state": "SKIP", "why": "--no-graph"}]
        core = core_build(book)
        print(f"  [core] 應建 {core['expected']} · 已建 {core['built']} · 略過 {len(core['skipped'])} · {core['lamp']}"
              + (f" · {core.get('db_note')}" if core.get("db_note", "OK") != "OK" else ""), flush=True)
        inv = PRIOR.inventory()                                   # 部署後再清點一次
        print(f"  [四樣 · 部署後] {inv['summary']} · {inv['lamp']}", flush=True)
    else:
        print("[5 部署] 略過(--check-only)", flush=True)
    print("[6 動作]", flush=True)
    print_actions(book)
    red = (not tok["ok"]) or any(g.get("state") == "RED" for g in graphs)
    green = tok["ok"] and accel and inv["lamp"] == "GREEN" and core["lamp"] == "GREEN" and not plan["required_missing"] and not red
    res = {"tool": TAG, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "where": inv.get("where"), "rules": book.get("_file"), "accel_loaded": accel,
           "token": tok, "inventory": {"summary": inv["summary"], "lamp": inv["lamp"], "rows": [{k: r[k] for k in ("tool", "installed", "in_use")} for r in inv["rows"]]},
           "libs": {k: libs[k] for k in ("expected", "checked", "skipped", "present", "missing")}, "plan": PLAN, "graphs": graphs,
           "core": {k: core.get(k) for k in ("lamp", "expected", "built", "skipped", "db_note", "why")},
           "lamp": "RED" if red else ("GREEN" if green else "YELLOW")}
    V0200.save(V0200.work_dir() / RECEIPT, res)
    print(f"[onestop] {res['lamp']} · {res['where']} · 收據 {V0200.work_dir() / RECEIPT}", flush=True)
    return res


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["selftest"], ["test"], ["--selftest"]):
        rows = selftest()
        failed = [r for r in rows if not r["ok"]]
        mine = [r for r in rows if r["name"].startswith(VERSION + " ")]
        for row in rows:
            if row in mine or not row["ok"]:
                print(f"[{'PASS' if row['ok'] else 'FAIL'}] {row['name']} — {row['detail']}", flush=True)
        print(f"[計] {TAG} 本版 {sum(r['ok'] for r in mine)}/{len(mine)} · 前版 {PRIOR_PATH.stem} {sum(r['ok'] for r in rows if r not in mine)}/{len(rows) - len(mine)}", flush=True)
        print(f"{len(rows) - len(failed)}/{len(rows)}", flush=True)
        return 1 if failed else 0
    if a[:1] and a[0] in VERBS:
        try:
            book = rules()
        except RulesMissing as exc:
            print(f"[{a[0]}] RED · {exc}(fail closed)", flush=True)
            return 2
        if a[0] == "actions":
            return print_actions(book)
        if a[0] == "onestop":
            res = onestop("--check-only" in a, "--no-graph" not in a, book)
            return {"GREEN": 0, "YELLOW": 2, "RED": 1}[res["lamp"]]
        sub = a[1] if len(a) > 1 else "tables"
        if sub == "build":
            res = core_build(book)
            for t in res["tables"]:
                print(f"  {t['table']:<18} {t['rows']:>6} 列 · {t['domain']:<8} · {'、'.join(t['source'])}", flush=True)
            for s in res["skipped"]:
                print(f"  略過 {s if isinstance(s, str) else s['table'] + ' · ' + s['why']}", flush=True)
            print(f"[core] 應建 {res['expected']} · 已建 {res['built']} · 略過 {len(res['skipped'])} · {res['lamp']} · {res.get('why') or res.get('out')}", flush=True)
            return 0 if res["lamp"] == "GREEN" else 2
        try:
            if sub == "tables":
                for t in book["core"]["tables"]:
                    n = core_query(f"SELECT count(*) AS n FROM {t['table']}", book=book)[0]["n"]
                    print(f"  {t['table']:<18} {n:>6} 列 · {t['domain']}", flush=True)
                return 0
            if sub == "ask" and len(a) > 2:
                table = a[a.index("--table") + 1] if "--table" in a else None
                limit = int(a[a.index("--limit") + 1]) if "--limit" in a else 5
                hits = core_ask(a[2], table, limit, book=book)
                for h in hits:
                    print("  " + " · ".join(f"{k}={str(v)[:90]}" for k, v in h.items() if v not in (None, "")), flush=True)
                print(f"[core ask] {a[2]} · {table or book['core']['ask_default']} · {len(hits)} 列(上限 {limit})", flush=True)
                return 0
        except Exception as exc:  # noqa: BLE001 — 庫不在 / 表不在照實回報
            print(f"[core] RED · {type(exc).__name__}: {str(exc)[:160]} · 先跑 core build", flush=True)
            return 1
        print("用法:core build | core tables | core ask <字> [--table <表>] [--limit N]", flush=True)
        return 2
    if a[:1] in (["help"], []):
        print(f"{TAG} 本版:onestop [--check-only] [--no-graph] · core build|tables|ask · actions", flush=True)
    return PRIOR.main(a)


def selftest() -> list:
    rows = list(PRIOR.selftest())

    def row(name, ok, detail=""):
        rows.append({"name": f"{VERSION} {name}", "ok": bool(ok), "detail": str(detail)[:240]})

    row("T1 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None, type(VIA_ACCEL).__name__)
    book = rules()
    row("T2 規則冊尾版讀得到:四樣 + token + core 的動作、五類各 10 項",
        all(k in book["actions"] for k in ("token", "Graphify", "OmniRoute", "Ponytail", "agent-mem", "core"))
        and all(len(book["libs"][c]) == 10 for c in ("backup", "lesson", "ssot", "regex", "command")), book["_file"])
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        try:
            rules(root)
            miss = False
        except RulesMissing:
            miss = True
        row("T3 規則冊不在 = fail closed(RulesMissing,不退回寫死值)", miss)
        fake = {"libs": {"x": [{"name": "A", "module": "json", "kind": "builtin"}, {"name": "B", "module": "no_such_mod_zz", "kind": "pkg"},
                               {"name": "C", "module": "no_such_exe_zz", "kind": "exe"}], "engine": []}}
        lc = libs_check(fake)
        row("T4 套件檢查三數對得上:應查 3 · 已查 3 · 在 1 · 不在 B、C", (lc["expected"], lc["checked"], lc["present"], lc["missing"]) == (3, 3, 1, ["B", "C"]), lc["missing"])
        inv = {"rows": [{"tool": "OmniRoute", "in_use": "OFFLINE", "fix": "走安裝閘"}, {"tool": "agent-mem", "in_use": "ACTIVE", "fix": ""}]}
        pl = install_plan(inv, lc, fake, write=False)
        row("T5 安裝計畫只寫不裝:待修 1 樣、路線是安裝閘", len(pl["tools"]) == 1 and "via-install" in pl["route"] and pl["candidates_missing"] == {"x": ["B", "C"]}, pl["tools"])
        via = root / "via"
        (via / "d").mkdir(parents=True)
        (via / "d" / "L_v0100.jsonl").write_text('{"id":"LL-1","problem":"DuckDB 鎖死","fix":"單一寫入"}\n{"id":"LL-2","problem":"CRLF\\r\\n","fix":"LF"}\n', encoding="utf-8")
        (via / "d" / "RX_v0100.json").write_text(json.dumps({"regex": {"old": {"pattern": "x"}}}), encoding="utf-8")
        (via / "d" / "RX_v0101.json").write_bytes(json.dumps({"regex": {"TW": {"pattern": "^[1-9]\\d{3}$", "locked": True}},
                                                             "synonyms": {"RATING_BUY": ["買進", "Buy"]}}, ensure_ascii=False).encode("utf-8").replace(b"\n", b"\r\n"))
        fb = {"core": {"out": "o", "db": "t.duckdb", "required": ["duckdb", "pyarrow"], "ask_default": "lesson_learns", "tables": [
            {"table": "lesson_learns", "domain": "lesson", "kind": "jsonl", "glob": "d/L_v*.jsonl", "cols": ["id", "problem", "fix"]},
            {"table": "regex_registry", "domain": "regex", "kind": "json_dict", "glob": "d/RX_v*.json", "key": "regex", "cols": ["name", "pattern", "locked"]},
            {"table": "synonym_registry", "domain": "regex", "kind": "json_synonyms", "glob": "d/RX_v*.json", "key": "synonyms", "cols": ["canonical_name", "alias"]},
            {"table": "ssot_books", "domain": "ssot", "kind": "book_tails", "glob": "d/*_v[0-9][0-9][0-9][0-9].json", "cols": ["family", "version", "file", "bytes", "sha256_16", "versions"]},
            {"table": "gone", "domain": "backup", "kind": "jsonl", "glob": "d/NOPE_v*.jsonl", "cols": ["a"]}]}}
        if importlib.util.find_spec("duckdb") and importlib.util.find_spec("pyarrow"):
            cb = core_build(fb, via)
            row("T6 core build:來源缺一張 → 應建 5 · 已建 4 · 略過點名 · 燈黃(不是綠)",
                (cb["expected"], cb["built"], cb["lamp"]) == (5, 4, "YELLOW") and cb["skipped"][0]["table"] == "gone", cb["skipped"])
            out = via / "o"
            rx = core_query("SELECT name, pattern FROM regex_registry", out=out, book=fb)
            row("T7 取尾版冊(v0101 蓋 v0100)· CRLF 檔照讀", rx == [{"name": "TW", "pattern": "^[1-9]\\d{3}$"}], rx)
            fb["core"]["tables"][0]["cols"] = ["id", "problem", "fix", "check"]      # 保留字欄名也查得動
            core_build(fb, via)
            hit = [{k: v for k, v in h.items() if k != "check"} for h in core_ask("鎖死", out=out, book=fb)]
            nt = core_query("SELECT normalize_term(' buy ') AS a, normalize_term('沒登記') AS b", out=out, book=fb)[0]
            row("T8 core ask 關鍵字查得到;normalize_term 同義字 → 正名、沒登記照原樣", [h["id"] for h in hit] == ["LL-1"] and nt == {"a": "RATING_BUY", "b": "沒登記"}, (hit, nt))
            bt = core_query("SELECT family, version, versions FROM ssot_books", out=out, book=fb)
            row("T9 冊尾版表:家族 RX 取 v0101、共 2 版", bt == [{"family": "RX", "version": "v0101", "versions": 2}], bt)
            before = (via / "d" / "RX_v0101.json").read_bytes()
            core_build(fb, via)
            row("T10 重跑可重入、正本位元不變(DuckDB 只是索引)", (via / "d" / "RX_v0101.json").read_bytes() == before and (out / "lesson_learns_latest.parquet").is_file())
        else:
            row("T6 core 需要 duckdb + pyarrow(本境沒有 → 黃,不是綠)", core_build(fb, via)["lamp"] == "YELLOW")
        calls = []
        _g, V0202.graph_status = V0202.graph_status, lambda repo: {"tool": "READY", "systems": {"A": "STALE", "B": "FRESH", "C": "ABSENT"}}
        try:
            gd = graph_deploy({}, runner=lambda s: (calls.append(s), (0, "ok"))[1])
            V0202.graph_status = lambda repo: {"tool": "MISSING", "systems": {"A": "STALE"}}
            gs = graph_deploy({}, runner=lambda s: (calls.append("X"), (0, ""))[1])
        finally:
            V0202.graph_status = _g
        row("T11 圖只重建不新的(A、C);工具不在 = SKIP 不跑、不假造", calls == ["A", "C"] and [g["state"] for g in gd] == ["GREEN", "GREEN"] and gs[0]["state"] == "SKIP", (calls, gs))
    src = HERE.read_text(encoding="utf-8")
    row("T12 本檔不裝、不設同意閘、不出網", not re.search(r"pip\s+install|VIA_CONSENT\s*=|urllib|requests\.|INSTALL\s+(fts|vss)", src.split("def selftest")[0]))
    row("T13 前版公開名稱照樣拿得到(TAILAPI)", all(callable(getattr(sys.modules[__name__], n)) for n in ("inventory", "ponytail_probe", "agent_mem_probe", "lane2")))
    return rows


if __name__ == "__main__":
    sys.exit(main())
