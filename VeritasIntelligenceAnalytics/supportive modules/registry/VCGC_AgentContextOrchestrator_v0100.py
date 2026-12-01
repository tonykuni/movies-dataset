#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VCGC_AgentContextOrchestrator v0100 — AI 分批閱讀閘道:局部查詢 → 一批一社群(≤5 檔)→ 落地筆記 → 下一批先讀筆記

操作員 2026-12-01:採用「VCGC_AgentContextOrchestrator」接在全景盤點之後,把 Graphify 圖譜包成「局部查詢 → 分批精讀 →
落地筆記 → 清空視窗」的固定迴圈,避免 AI 在大型專案失憶或空燒 Token;「善用 temp 協助不足的記憶體」。
本版照現行裁定收斂(與附件稿不同的地方都寫在這裡,不自己選邊):
  · OmniRoute 只在 AI 工具層(裁定 11):本支不呼叫、不轉送任何內容;emit-config 只在 Cline 設定裡寫它的位址給 AI 工具用。
  · memsearch / agent-mem 採用待重裁(VCGC-REQ185 · REQ304「記憶工具採用前不接」):本支不接記憶工具;
    每批結論寫進交接區的只增帳 docs/handoff/daily/VCGC_ContextBatch_Ledger_v0100.jsonl(本機檔,下一批先讀它)。
  · 號碼只由 VCGC 編號引擎發(CGC_MDL237);附件稿的 SSOT-VCGC-V01-ENG0240 · CNFG0241 不用。
  · Graphify CLI 沒有 mcp 指令(實查 graphify --help:只有 query / path / explain):附件稿 `uvx graphify mcp` 那段跑不起來;
    本支自己做社群查詢,emit-config 的 MCP 指到 VCGC 自己的 MCP 伺服器(CGC_MDL279 尾版)。
  · 圖只讀本機 via-graph 產物(VIA_Reports/vcgc/agentos/graphify/<系統>/graphify-out/graph.json),不出網。
TEMP 協助記憶體:第一次查某張圖時把它壓成 TEMP 底下的 SQLite 索引(<TEMP>/VIA/ctxorch/<系統>_<圖sha12>.sqlite),
  之後的查詢只開這個小索引、不再把整張 graph.json(VCGC 約 26 MB)讀進記憶體;圖一換 sha 就換新索引。
動詞:
  status                               各系統圖在不在 · 索引 · 已完成批數 · OmniRoute / 記憶工具照實(讀 StartupEngine 收據,不出網)
  communities --sys S [--top N]        列社群(大到小;id · 節點數 · 代表檔)
  next --sys S [--files 5]             下一個還沒做的社群 → 批次卡:≤5 個代表檔 + 省 Token 指令(read / slice)+ 鄰居 ≤15
  done --sys S --community ID --note "…"   本批結論寫進只增帳(落地筆記);下一次 next 跳過它
  emit-config [--out DIR]              產 Cline 用的 cline_mcp_settings.json + .clinerules(預設寫到 TEMP;路徑執行時算,不寫死本機路徑)
  --selftest
零網路 · 不用 TA-Lib · 不設同意閘 · 不改他系統的檔。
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

import argparse
import collections
import datetime as _dt
import hashlib
import json
import os
import re
import sqlite3
import sys
import tempfile
from pathlib import Path

FAMILY = "VCGC_AgentContextOrchestrator"
VERSION = "v0100"
TAG = FAMILY + " " + VERSION
HERE = Path(__file__).resolve().parent                      # supportive modules/registry
VIA = HERE.parent.parent                                    # VeritasIntelligenceAnalytics
GRAPH_REL = Path("VIA_Reports") / "vcgc" / "agentos" / "graphify"
LEDGER_REL = Path("docs") / "handoff" / "daily" / "VCGC_ContextBatch_Ledger_v0100.jsonl"
INVENTORY_REL = Path("VIA_Reports") / "vcgc" / "startup_v0200" / "tool_inventory_status.json"
SYSTEMS = ("VCGC", "VDF", "VRN", "VRN_Shared", "VQG", "AOS")
MAX_FILES = 5                                               # 一批最多 5 個檔片段(REQ304 全景分批)
MAX_NEIGHBORS = 15                                          # Graphify 只查局部:鄰居最多 15(REQ304)
MAX_NOTES = 5                                               # next 帶回最近 5 條結論(每條 ≤600 字),新視窗不靠對話記憶
NOTE_CHARS = 600
OMNIROUTE_URL = "http://localhost:20128/v1"                 # 只寫進 Cline 設定給 AI 工具層用(裁定 11);本支不連
LADDER = ("刪掉或不做能不能解決", "倉內現成功能(先查 Graphify / token 卡 tools 清單)", "標準函式庫",
          "該境已裝的套件(鎖冊上的)", "一行表達", "最小實作 + 自測")


def err(*parts) -> None:
    print(*parts, file=sys.stderr, flush=True)


def _utc() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def source_root(system: str, via: Path = None) -> str:
    """這個系統的圖是從哪個夾建的(VIA 根相對):取 CGC_MDL280 尾版的 GRAPHIFY_SYSTEMS(v0102 起 VRN 跟著管理器走);讀不到用備份表。"""
    fallback = {"VRN": "functional modules/VRN", "VRN_Shared": "functional modules/VRN", "VDF": "functional modules/VDF",
                "VCGC": "supportive modules/registry", "VQG": "functional modules/VQG", "AOS": "supportive modules/agent_os"}
    try:
        import importlib.util as _iu
        reg = (via or VIA) / "supportive modules" / "registry"
        tail = sorted(reg.glob("CGC_MDL280_VCGCAgentOSHub_v*.py"), key=lambda q: q.stem)[-1]
        spec = _iu.spec_from_file_location("ctxorch_mdl280_rules", tail)
        mod = _iu.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return str(mod.GRAPHIFY_SYSTEMS.get(system) or fallback[system])
    except Exception:  # noqa: BLE001 — 尾版不在 / 載不起來就用備份表(同 CommandHub v0117 的作法)
        return fallback[system]


def graph_path(system: str, via: Path = None) -> Path:
    return (via or VIA) / GRAPH_REL / system / "graphify-out" / "graph.json"


def temp_root() -> Path:
    """TEMP 協助記憶體:索引與暫存都放 <TEMP>/VIA/ctxorch(VIA_CTXORCH_TEMP 可改到空間大的碟)。"""
    root = Path(os.environ.get("VIA_CTXORCH_TEMP") or Path(tempfile.gettempdir()) / "VIA" / "ctxorch")
    root.mkdir(parents=True, exist_ok=True)
    return root


def _sha12(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()[:12]


def build_index(system: str, via: Path = None) -> Path:
    """graph.json → TEMP 底下的 SQLite(節點 · 社群 · 邊)。同一張圖(sha 相同)只建一次;原子換檔。"""
    src = graph_path(system, via)
    if not src.is_file():
        raise FileNotFoundError("GRAPH_ABSENT:%s(先跑 via-graph build --sys %s)" % (src, system))
    target = temp_root() / ("%s_%s.sqlite" % (system, _sha12(src)))
    if target.is_file():
        return target
    graph = json.loads(src.read_text(encoding="utf-8"))
    fd, staging_name = tempfile.mkstemp(dir=target.parent, prefix=target.stem + ".", suffix=".sdd_tmp")   # 每個建索引的人一個暫存檔
    os.close(fd)
    staging = Path(staging_name)
    con = sqlite3.connect(staging)
    try:
        con.executescript("CREATE TABLE node(id TEXT PRIMARY KEY, label TEXT, community INTEGER, file TEXT, loc TEXT);"
                          "CREATE TABLE edge(src TEXT, dst TEXT, rel TEXT);"
                          "CREATE INDEX n_c ON node(community); CREATE INDEX e_s ON edge(src); CREATE INDEX e_d ON edge(dst);")
        con.executemany("INSERT OR REPLACE INTO node VALUES(?,?,?,?,?)",
                        ((n.get("id"), n.get("label"), n.get("community"), n.get("source_file"), n.get("source_location"))
                         for n in graph.get("nodes", [])))
        con.executemany("INSERT INTO edge VALUES(?,?,?)",
                        ((e.get("source"), e.get("target"), e.get("relation")) for e in (graph.get("links") or graph.get("edges") or [])))
        con.commit()
    finally:
        con.close()
    del graph                                                   # 整張圖只在建索引時讀一次,建完就放掉
    if target.is_file():                                        # 別人已先建好同一張圖(同 sha)→ 用它,丟掉自己的
        staging.unlink(missing_ok=True)
        return target
    os.replace(staging, target)                                 # 關檔後才原子發布
    return target


def _con(system: str, via: Path = None) -> sqlite3.Connection:
    return sqlite3.connect(build_index(system, via))


def communities(system: str, top: int = 20, via: Path = None) -> list:
    con = _con(system, via)
    try:
        rows = con.execute("SELECT community, COUNT(*) AS n FROM node WHERE community IS NOT NULL "
                           "%sORDER BY n DESC, community LIMIT ?" % READABLE, (top,)).fetchall()
        out = []
        for cid, count in rows:
            files = [r[0] for r in con.execute("SELECT file, COUNT(*) c FROM node WHERE community=? AND file IS NOT NULL AND file<>'' "
                                               "GROUP BY file ORDER BY c DESC, file LIMIT 3", (cid,))]
            out.append({"community": cid, "nodes": count, "files": files})
        return out
    finally:
        con.close()


READABLE = "GROUP BY community HAVING SUM(CASE WHEN file IS NOT NULL AND file<>'' THEN 1 ELSE 0 END)>0 "   # 沒有倉內檔的社群(只有外部套件)不排批


def ledger_path(via: Path = None) -> Path:
    return (via or VIA) / LEDGER_REL


def graph_rev(system: str, via: Path = None) -> str:
    """圖的版本 = graph.json 的 sha256 前 12 碼(索引檔名同一個);沒有圖 = ""(沒有任何完成記號套得上)。"""
    path = graph_path(system, via)
    return _sha12(path) if path.is_file() else ""


def ledger_rows(system: str, via: Path = None) -> list:
    path = ledger_path(via)
    if not path.is_file():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("system") == system:
            rows.append(row)
    return rows


def done_set(system: str, via: Path = None) -> set:
    """只算「同一版圖」做過的社群:圖重建後社群可能重組,舊的完成記號不套到新圖(新圖要重新排批)。"""
    rev = graph_rev(system, via)
    return {row.get("community") for row in ledger_rows(system, via) if rev and row.get("graph") == rev}


def recent_notes(system: str, limit: int = MAX_NOTES, via: Path = None) -> list:
    """下一批先讀的筆記:這個系統最近的結論(最多 limit 條 · 每條截短);舊版圖的也給,但標明是哪一版。"""
    rev = graph_rev(system, via)
    rows = ledger_rows(system, via)[-limit:]
    return [{"community": r.get("community"), "at": r.get("at"), "same_graph": r.get("graph") == rev,
             "note": str(r.get("note", ""))[:NOTE_CHARS]} for r in reversed(rows)]


def next_batch(system: str, max_files: int = MAX_FILES, via: Path = None) -> dict:
    """下一個還沒做的社群(大到小)→ 批次卡。只回結構:檔名 · 行位 · 鄰居,不讀檔內容。"""
    done = done_set(system, via)
    con = _con(system, via)
    try:
        readable = con.execute("SELECT community, COUNT(*) n FROM node WHERE community IS NOT NULL "
                               "%sORDER BY n DESC, community" % READABLE).fetchall()
        for cid, count in readable:
            if cid in done:
                continue
            files = [r[0] for r in con.execute(
                "SELECT n.file, COUNT(e.src) deg FROM node n LEFT JOIN edge e ON e.src=n.id OR e.dst=n.id "
                "WHERE n.community=? AND n.file IS NOT NULL AND n.file<>'' GROUP BY n.file ORDER BY deg DESC, n.file LIMIT ?", (cid, max_files))]
            members = {r[0] for r in con.execute("SELECT id FROM node WHERE community=?", (cid,))}
            in_repo = {r[0] for r in con.execute("SELECT id FROM node WHERE file IS NOT NULL AND file<>''")}
            outside = collections.Counter()
            for src, dst in con.execute("SELECT src, dst FROM edge WHERE src IN (SELECT id FROM node WHERE community=?) "
                                        "OR dst IN (SELECT id FROM node WHERE community=?)", (cid, cid)):
                for other in (src, dst):
                    if other not in members:
                        outside[other] += 1
            ranked = [k for k, _ in outside.most_common()]
            neighbors = ([k for k in ranked if k in in_repo] + [k for k in ranked if k not in in_repo])[:MAX_NEIGHBORS]   # 倉內節點優先,外部套件墊後
            base = source_root(system, via)
            paths = ["VeritasIntelligenceAnalytics/" + base.rstrip("/") + "/" + f.lstrip("/") for f in files]
            token_tool = "python3 \"$E\""                     # $E = 鎖冊 token 工具(CLAUDE.md 第一步;在倉根跑)
            return {"system": system, "community": cid, "nodes": count, "files": paths, "neighbors": neighbors,
                    "notes": recent_notes(system, via=via),
                    "read_cmds": [token_tool + " read \"" + f + "\"" for f in paths],
                    "remaining": sum(1 for c, _ in readable if c not in done) - 1,
                    "rule": "先讀 notes(前幾批的結論)· 一批只做這一個社群;先 read 骨架卡,要看內文再 slice 一個定義;做完 done 寫結論,再開新視窗跑下一批"}
        return {"system": system, "community": None, "remaining": 0, "rule": "全部社群都做完了"}
    finally:
        con.close()


def record_done(system: str, community: int, note: str, via: Path = None) -> dict:
    """落地筆記:只增帳一列(作業系統層 O_APPEND;不改舊列)。"""
    if not note.strip():
        raise ValueError("NOTE_EMPTY:每批要寫結論(輸入/輸出契約 · 上下游 · 風險 · 下一批建議)")
    row = {"at": _utc(), "system": system, "community": int(community), "graph": graph_rev(system, via), "note": note.strip()[:4000], "by": TAG}
    path = ledger_path(via)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def mcp_server_tail(via: Path = None) -> str:
    reg = (via or VIA) / "supportive modules" / "registry"
    hits = sorted(reg.glob("CGC_MDL279_MCPServer_v*.py"), key=lambda p: p.stem)
    return str(hits[-1].relative_to((via or VIA).parent)).replace(os.sep, "/") if hits else ""


def vcgc_mcp_entry(via: Path = None) -> dict:
    """VCGC MCP 伺服器怎麼啟動:照倉根 .mcp.json 的 vcgc 那一筆(同一份,不另寫一套);讀不到才自己組(--serve 必帶,否則只印用法 rc 2)。"""
    via = via or VIA
    try:
        entry = json.loads((via.parent / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["vcgc"]
        if "--serve" in entry.get("args", []):
            return {"command": entry.get("command", "python"), "args": list(entry["args"]), "env": dict(entry.get("env", {}))}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return {"command": "python", "args": [mcp_server_tail(via), "--serve", "--root", "VeritasIntelligenceAnalytics"],
            "env": {"PYTHONUTF8": "1", "VIA_FROM_VCGC": "YES"}}


def emit_config(out: Path = None, via: Path = None) -> dict:
    """Cline 用的兩個檔(寫到 out,預設 TEMP):MCP 指 VCGC 自己的 MCP 伺服器;.clinerules 收 REQ304 規則。
    路徑都是倉根相對 + 執行時解析,不寫死任何本機路徑;OmniRoute 位址只寫在說明給 AI 工具層用。"""
    out = Path(out) if out else temp_root() / "cline_config"
    out.mkdir(parents=True, exist_ok=True)
    server = mcp_server_tail(via)
    entry = vcgc_mcp_entry(via)
    settings = {"mcpServers": {"vcgc": dict(entry, disabled=False, autoApprove=["vcgc_read_card"])},
                "_note": {"cwd": "倉根(movies-dataset)", "omniroute": "AI 工具層才用:Cline 的 OpenAI Compatible Base URL 設 " + OMNIROUTE_URL
                          + "(裁定 11:不進任何引擎或 VCGC 動詞)", "memsearch": "未接:採用待操作員重裁 VCGC-REQ185",
                          "graphify": "Graphify CLI 沒有 mcp 指令;社群查詢用 " + FAMILY + " communities / next"}}
    rules = "\n".join(["# VCGC x Cline 規則(VCGC-REQ311 · 由 " + TAG + " 產生)", "",
                       "## 寫程式前的極簡梯(REQ304)"] + ["%d. %s" % (i, s) for i, s in enumerate(LADDER, 1)] + [
                       "", "## Token 與視窗",
                       "- 不把整份 GRAPH_REPORT.md 或 graph.json 讀進對話;一次只查一個社群、鄰居最多 15。",
                       "- 一批最多 5 個檔片段:先 token 工具 read 骨架卡,要看內文才 slice 一個定義。",
                       "- 每批做完用 `" + FAMILY + " done` 寫結論;下一批先跑 `next`(它會跳過同一版圖做過的社群),",
                       "  先讀它回的 `notes`(前幾批的結論 · 上下游 · 風險 · 下一批建議)再動手,不靠對話記憶。",
                       "- 回覆只寫結論與證據,不寫客套話與沒被要求的重構。",
                       "", "## VCGC 邊界",
                       "- 能離開本機的只有程式碼結構與 schema;市場資料 / 研報 / 庫內容不送任何外部模型。",
                       "- stdio MCP 模組的 stdout 只給協定,診斷一律走 stderr。",
                       "- 改檔走 TEMP 暫存 → 驗過 → 原子換檔;薄尾出新版號,前版不動。", ""])
    files = {"cline_mcp_settings.json": json.dumps(settings, ensure_ascii=False, indent=2) + "\n", ".clinerules": rules}
    for name, text in files.items():
        tmp = out / (name + ".sdd_tmp")
        tmp.write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, out / name)
    return {"out": str(out), "files": sorted(files), "mcp_server": server, "mcp_args": entry["args"]}


def status(via: Path = None) -> dict:
    via = via or VIA
    graphs = {}
    for system in SYSTEMS:
        path = graph_path(system, via)
        graphs[system] = {"graph": path.is_file(), "batches_done": len(done_set(system, via))}
    inv = {}
    try:
        data = json.loads((via / INVENTORY_REL).read_text(encoding="utf-8"))
        for row in data.get("tools", data.get("rows", [])) if isinstance(data, dict) else []:
            if isinstance(row, dict) and row.get("tool") in ("OmniRoute", "agent-mem", "Graphify"):
                inv[row["tool"]] = {k: row.get(k) for k in ("installed", "in_use", "state", "where") if k in row}
    except (OSError, ValueError):
        inv = {"note": "沒有 StartupEngine 收據(先跑 VCGC_StartupEngine 尾版 inventory)"}
    return {"engine": TAG, "temp": str(temp_root()), "graphs": graphs, "tool_inventory": inv,
            "memory_tool": "NOT_ADOPTED(VCGC-REQ185 待重裁)", "omniroute": "AI 工具層才用(裁定 11);本支不連"}


# ── 自測(全部在暫存夾造資料,不吃本機狀態)────────────────────────────────
def selftest() -> int:
    import ast
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        err(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""))

    err("=== %s 自測 ===" % TAG)
    with tempfile.TemporaryDirectory() as td:
        via = Path(td) / "VeritasIntelligenceAnalytics"
        os.environ["VIA_CTXORCH_TEMP"] = str(Path(td) / "tmp")
        g = graph_path("VCGC", via)
        g.parent.mkdir(parents=True)
        nodes = [{"id": "a%d" % i, "label": "A%d" % i, "community": 0, "source_file": "f%d.py" % (i % 7), "source_location": "L%d" % i}
                 for i in range(20)] + [{"id": "b%d" % i, "label": "B%d" % i, "community": 1, "source_file": "g.py"} for i in range(5)] \
                + [{"id": "a_blank", "label": "blank", "community": 0, "source_file": ""}, {"id": "json", "label": "json", "community": 9, "source_file": ""}]
        links = [{"source": "a%d" % i, "target": "a%d" % (i + 1), "relation": "calls"} for i in range(19)] + \
                [{"source": "a0", "target": "b%d" % i, "relation": "imports_from"} for i in range(5)] + \
                [{"source": "a1", "target": "x%d" % i, "relation": "calls"} for i in range(30)] + \
                [{"source": "a%d" % i, "target": "json", "relation": "imports_from"} for i in range(20)]
        g.write_text(json.dumps({"nodes": nodes, "links": links}), encoding="utf-8")
        idx = build_index("VCGC", via)
        chk("① 索引建在 TEMP(VIA_CTXORCH_TEMP)· 檔名帶圖 sha · 同一張圖再叫不重建",
            idx.parent == Path(td) / "tmp" and idx.name.startswith("VCGC_") and build_index("VCGC", via) == idx and idx.is_file())
        import threading
        idx.unlink()
        results, errors = [], []
        barrier = threading.Barrier(4)

        def builder():
            try:
                barrier.wait()
                results.append(build_index("VCGC", via))
            except Exception as e:  # noqa: BLE001
                errors.append(repr(e))
        threads = [threading.Thread(target=builder) for _ in range(4)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        con = sqlite3.connect(idx)
        n_nodes = con.execute("SELECT COUNT(*) FROM node").fetchone()[0]
        con.close()
        chk("①b 四個同時第一次建同一張圖:都成功 · 同一個索引 · 內容完整 · 不留暫存檔",
            not errors and len(set(results)) == 1 and n_nodes == len(nodes) and not list(idx.parent.glob("*.sdd_tmp")), errors[:1])
        cs = communities("VCGC", via=via)
        chk("② 社群大到小:社群 0 在前 · 代表檔 ≤3 · 只有外部套件的社群(9:json)不列", [c["community"] for c in cs] == [0, 1] and cs[0]["nodes"] == 21
            and len(cs[0]["files"]) <= 3 and "" not in cs[0]["files"], cs)
        b1 = next_batch("VCGC", via=via)
        chk("③ next:先給最大的社群 · 檔 ≤5 · 鄰居 ≤15 · 每檔一行 read 指令", b1["community"] == 0 and len(b1["files"]) <= MAX_FILES
            and len(b1["neighbors"]) <= MAX_NEIGHBORS and len(b1["read_cmds"]) == len(b1["files"]), b1)
        chk("③b 空檔名不算檔 · 路徑是倉根相對(系統來源夾 + 檔名)· 倉內鄰居排在外部套件(json)前面",
            all(f.startswith("VeritasIntelligenceAnalytics/supportive modules/registry/f") for f in b1["files"])
            and b1["neighbors"][0].startswith("b") and (b1["neighbors"].index("json") > b1["neighbors"].index("b0") if "json" in b1["neighbors"] else True), b1)
        try:
            record_done("VCGC", 0, "   ", via)
            empty_ok = False
        except ValueError:
            empty_ok = True
        record_done("VCGC", 0, "社群 0:輸入 f*.py · 輸出 calls 鏈 · 風險無", via)
        b2 = next_batch("VCGC", via=via)
        chk("④ done 寫只增帳 → next 跳過做過的 · 空結論拒寫", empty_ok and b2["community"] == 1 and done_set("VCGC", via) == {0}, b2)
        record_done("VCGC", 1, "社群 1 完", via)
        chk("⑤ 全部做完 → community None · 帳只增(兩列)",
            next_batch("VCGC", via=via)["community"] is None and len(ledger_path(via).read_text(encoding="utf-8").splitlines()) == 2)
        chk("⑤b done 之後的 next 批次卡帶回前一批結論(新視窗先讀它)",
            b2.get("notes") and b2["notes"][0]["community"] == 0 and b2["notes"][0]["note"].startswith("社群 0") and b2["notes"][0]["same_graph"] is True,
            b2.get("notes"))
        record_done("VCGC", 0, "x" * 2000, via)
        notes = recent_notes("VCGC", via=via)
        chk("⑤c 筆記上限與截短", len(notes) <= MAX_NOTES and notes[0]["community"] == 0 and len(notes[0]["note"]) == NOTE_CHARS
            and notes[0]["same_graph"] is True, notes[:1])
        g.write_text(json.dumps({"nodes": nodes + [{"id": "new", "label": "New", "community": 0, "source_file": "new.py"}], "links": links}), encoding="utf-8")
        b4 = next_batch("VCGC", via=via)
        chk("⑤d 圖重建(sha 變)→ 舊的完成記號不套到新圖:社群 0 重新排批 · notes 標 same_graph=False",
            b4["community"] == 0 and done_set("VCGC", via) == set() and b4["notes"] and b4["notes"][0]["same_graph"] is False, b4.get("community"))
        reg = via / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        (reg / "CGC_MDL279_MCPServer_v0108.py").write_text("#", encoding="utf-8")
        res = emit_config(Path(td) / "cfg", via)
        settings = (Path(td) / "cfg" / "cline_mcp_settings.json").read_text(encoding="utf-8")
        rules = (Path(td) / "cfg" / ".clinerules").read_text(encoding="utf-8")
        chk("⑥ emit-config:MCP 指 VCGC 自己的 MCP 尾版且帶 --serve(沒 .mcp.json 時自己組)· 沒有 graphify mcp / memsearch 伺服器 · 不寫死本機路徑 · 規則收極簡梯",
            res["mcp_server"].endswith("CGC_MDL279_MCPServer_v0108.py") and "--serve" in res["mcp_args"]
            and res["mcp_args"][0].endswith("CGC_MDL279_MCPServer_v0108.py") and "\"memsearch\"" not in settings.split("_note")[0]
            and "graphify\": {" not in settings and not re.search(r"[A-Za-z]:\\\\|/home/|/Users/", settings + rules)
            and all(step in rules for step in LADDER), res)
        (via.parent / ".mcp.json").write_text(json.dumps({"mcpServers": {"vcgc": {"command": "python", "args": ["X/CGC_MDL279_MCPServer_v0108.py", "--serve", "--root", "VeritasIntelligenceAnalytics"],
                                                                  "env": {"PYTHONUTF8": "1", "VIA_FROM_VCGC": "YES"}}}}), encoding="utf-8")
        res2 = emit_config(Path(td) / "cfg2", via)
        chk("⑥b 倉根有 .mcp.json → 照它的 vcgc 那一筆(同一份)", res2["mcp_args"] == ["X/CGC_MDL279_MCPServer_v0108.py", "--serve", "--root", "VeritasIntelligenceAnalytics"], res2["mcp_args"])
        try:
            build_index("VDF", via)
            absent = False
        except FileNotFoundError as e:
            absent = str(e).startswith("GRAPH_ABSENT")
        chk("⑦ 沒有圖 = GRAPH_ABSENT(照實,不假造)· status 照實列", absent and status(via)["graphs"]["VDF"]["graph"] is False)
        os.environ.pop("VIA_CTXORCH_TEMP", None)
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑧ 第 3 行標記 · 加速器真匯入且載到 · 零網路 · 不用 TA-Lib · 不寫同意閘",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", src))
    n = sum(ok)
    print("[計] %s 本版 %d/%d · %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=FAMILY, description="AI 分批閱讀閘道(局部查詢 · 一批一社群 · 落地筆記)")
    ap.add_argument("verb", nargs="?", default="status", choices=["status", "communities", "next", "done", "emit-config"])
    ap.add_argument("--sys", default="VCGC", choices=SYSTEMS)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--files", type=int, default=MAX_FILES)
    ap.add_argument("--community", type=int)
    ap.add_argument("--note", default="")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    try:
        if a.verb == "status":
            res = status()
        elif a.verb == "communities":
            res = communities(a.sys, a.top)
        elif a.verb == "next":
            res = next_batch(a.sys, max(1, min(a.files, MAX_FILES)))
        elif a.verb == "done":
            if a.community is None:
                err("[done] 要 --community ID 與 --note")
                return 2
            res = record_done(a.sys, a.community, a.note)
        else:
            res = emit_config(Path(a.out) if a.out else None)
    except FileNotFoundError as e:
        err("[%s] %s" % (a.verb, e))
        return 3
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
