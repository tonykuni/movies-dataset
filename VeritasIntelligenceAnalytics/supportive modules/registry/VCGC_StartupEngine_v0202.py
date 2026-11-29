#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_StartupEngine v0202 — 薄尾(v0201 以前一字不動):第 2 道看對 Graphify 的圖 + 自動清點 Graphify · OmniRoute · agent-mem

操作員 2026-11-29:「GRAPHIFY OMNIROUTE AGENCY-MEM 有被安裝使用嗎 · 為何老是憑空消失」「自動清點狀況功能」。
實錄(容器):`via-graph status` 顯示 VCGC · VDF 兩張圖都在(VIA_Reports/vcgc/agentos/graphify/<系統>/graphify-out/graph.json),
但 v0200 第 2 道的 graph_status 去倉根找 graphify-out/graph.json(.gitignore 擋掉、也不是 via-graph build 的輸出夾)→ 每次開機都報 ABSENT,
看起來像「裝了又消失」。本版:
  ① graph_status 改看 via-graph build 的輸出夾(= CGC_MDL280 預設輸出夾),逐系統 FRESH / STALE / ABSENT;
     FRESH = 圖的 built_at_commit 等於 HEAD,或圖比 HEAD 提交時間新;另報 graphify 工具本身在不在(CGC_MDL280 的偵測)。
  ② 新動詞 inventory(自動清點):Graphify · OmniRoute · agent-mem 各一列:裝了沒 · 有沒有在用 · 在哪台 · 為什麼會不見 · 修法一行;
     寫 tool_inventory_status.json。第 2 道每次 boot 也順手寫這份(開機就自動清點)。
  ③ agent-mem 只探測有沒有(Python 模組 · 指令 · 資料夾),不裝、不接:採用要操作員重裁 VCGC-REQ185。OmniRoute 照裁定 11 只探測。
其餘全照 v0201(換上 v0200 模組的 graph_status / lane2 / LANES[2];子行程改跑本檔)。
用法:python VCGC_StartupEngine_v0202.py inventory | boot | audit | backup | remote | scan | lanes | --selftest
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
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

FAMILY = "VCGC_StartupEngine"
HERE = Path(__file__).resolve()
VERSION = "v" + HERE.stem.rsplit("_v", 1)[-1]
TAG = f"{FAMILY} {VERSION}"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
if PRIOR_PATH.stem in sys.modules:
    PRIOR = sys.modules[PRIOR_PATH.stem]
else:
    _spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem, PRIOR_PATH)
    PRIOR = importlib.util.module_from_spec(_spec)
    sys.modules[PRIOR_PATH.stem] = PRIOR
    _spec.loader.exec_module(PRIOR)


def _owner_of(name: str):
    """沿前版鏈往下找真正定義 name 的那一層(現為 v0200)。"""
    m, seen = PRIOR, set()
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        if name in vars(m):
            return m
        m = vars(m).get("PRIOR")
    return None


V0200 = _owner_of("lane2")
VIA = V0200.VIA
_ORIG = {"graph_status": V0200.graph_status, "lane2": V0200.lane2, "HERE": V0200.HERE, "TAG": V0200.TAG}
GRAPH_SYSTEMS = ("VRN", "VRN_Shared", "VDF", "VCGC", "VQG", "AOS")       # = CGC_MDL280 GRAPHIFY_SYSTEMS
MDL280 = "CGC_MDL280_VCGCAgentOSHub"
INVENTORY_FILE = "tool_inventory_status.json"


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


GATED_INSTALL = "via-health → via-install --plan-check → via-install --from-plan --yes(操作員在主機下;不直接 pip / npm)"


def graph_out() -> Path:
    """via-graph build 的輸出夾(= CGC_MDL280 預設輸出夾);VCGC_GRAPH_OUT 可改。"""
    return Path(os.environ.get("VCGC_GRAPH_OUT") or VIA / "VIA_Reports" / "vcgc" / "agentos" / "graphify")


def graphify_tool() -> dict:
    """graphify 工具本身在不在:用 VCGC 自己的 CGC_MDL280 尾版偵測(隔離 venv · VIA_GRAPHIFY_PY · PATH);載不到照實回 UNKNOWN。"""
    p = V0200.tail(VIA / "supportive modules" / "registry", MDL280)
    if p is None:
        return {"state": "UNKNOWN", "why": f"找不到 {MDL280} 尾版"}
    try:
        spec = importlib.util.spec_from_file_location(p.stem + "_for_" + HERE.stem, p)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)
        return dict(mod.graphify_status())
    except Exception as e:  # noqa: BLE001 — 偵測壞掉照實記,不拖垮第 2 道
        return {"state": "UNKNOWN", "why": f"{p.name}:{type(e).__name__}: {e}"[:200]}


def _head(repo: Path) -> tuple:
    try:
        out = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%H %ct"], capture_output=True, text=True, timeout=30).stdout.split()
        return out[0], int(out[1])
    except (OSError, ValueError, IndexError, subprocess.SubprocessError):
        return "", 0


def built_commit(g: Path) -> str:
    """圖檔尾端的 built_at_commit(大檔只讀最後 8 KB)。"""
    try:
        with g.open("rb") as f:
            f.seek(max(0, g.stat().st_size - 8192))
            tail_text = f.read().decode("utf-8", "replace")
    except OSError:
        return ""
    m = re.search(r'"built_at_commit"\s*:\s*"([0-9a-f]{7,40})"', tail_text)
    return m.group(1) if m else ""


def graph_status(repo: Path, out: Path | None = None, tool: dict | None = None) -> dict:
    out = graph_out() if out is None else out
    tool = graphify_tool() if tool is None else tool
    sha, ct = _head(repo)
    systems = {}
    for s in GRAPH_SYSTEMS:
        g = out / s / "graphify-out" / "graph.json"
        if not g.is_file():
            systems[s] = "ABSENT"
            continue
        b = built_commit(g)
        fresh = bool(sha and b and (sha.startswith(b) or b.startswith(sha))) or (ct > 0 and g.stat().st_mtime >= ct)
        systems[s] = "FRESH" if fresh else "STALE"
    have = [s for s, v in systems.items() if v != "ABSENT"]
    status = "ABSENT" if not have else ("FRESH" if any(v == "FRESH" for v in systems.values()) else "STALE")
    try:
        shown = str(out.relative_to(VIA)).replace("\\", "/")
    except ValueError:
        shown = str(out)
    fix = "" if status == "FRESH" else (
        "graphify 工具不在:隔離 venv(專屬境 via_graphify)要列進安裝計畫,照安裝閘 " + GATED_INSTALL
        + ";安裝閘還裝不了隔離 venv 就記為待補,不走手動 bootstrap → 裝好再 via-graph build --sys <系統>" if tool.get("state") != "READY"
        else "via-graph build --sys <系統>(只跑本機 AST;一次一張)")
    return {"status": status, "tool": tool.get("state"), "systems": systems, "path": shown,
            "legacy_root_graph": (repo / "graphify-out" / "graph.json").is_file(), "fix": fix}


def agent_mem_probe(home: Path | None = None) -> dict:
    """只看有沒有(Python 模組 · 指令 · 資料夾),不裝、不接;採用要操作員重裁 VCGC-REQ185。"""
    home = Path.home() if home is None else home
    found = []
    for mod in ("agentmemory", "agent_memory", "claude_mem"):
        try:
            if importlib.util.find_spec(mod) is not None:
                found.append("py:" + mod)
        except (ImportError, ValueError):
            pass
    for exe in ("agentmemory", "agent-memory", "claude-mem"):
        if shutil.which(exe):
            found.append("cli:" + exe)
    for d in (".agentmemory", ".agent-memory", ".claude-mem"):
        if (home / d).is_dir():
            found.append("data:" + d)
    return {"status": "PRESENT" if found else "ABSENT", "found": found, "adopted": False,
            "why": "採用要操作員重裁 VCGC-REQ185;裁定前不裝、不接,只探測"}


def omniroute_fix(installed: bool, status: str | None) -> str:
    """在跑 → 不用修;裝了沒在跑 → 只提示啟動;沒裝 → 走安裝閘(環境規範 REQ258 · 裁定 8 / 13)。"""
    if status in ("ONLINE", "ONLINE_AUTH_REQUIRED"):
        return ""
    if installed:
        return "已裝、沒在跑:在主機啟動 OmniRoute 服務 → 再跑 inventory"
    return "沒裝:先列進安裝計畫,照安裝閘 " + GATED_INSTALL + " → 啟動 → 再跑 inventory"


def inventory(repo: Path | None = None, graph: dict | None = None, omni: dict | None = None, mem: dict | None = None,
              write: bool = True) -> dict:
    """自動清點:三樣工具各一列(裝了沒 · 有沒有在用 · 在哪台 · 為什麼會不見 · 修法)。"""
    repo = VIA.parent if repo is None else repo
    graph = graph_status(repo) if graph is None else graph
    omni = V0200.omniroute_probe() if omni is None else omni
    mem = agent_mem_probe() if mem is None else mem
    here = V0200.where()
    box = here == "容器"
    rows = [
        {"tool": "Graphify", "installed": graph.get("tool") == "READY", "in_use": graph.get("status"),
         "detail": " · ".join(f"{k} {v}" for k, v in graph.get("systems", {}).items() if v != "ABSENT") or "一張圖都沒有",
         "why_lost": ("容器回收就清空:隔離 venv 在家目錄 envs/via_graphify、圖在 VIA_Reports(.gitignore,不進倉)" if box
                      else "圖在 VIA_Reports(.gitignore,不進倉);換機 / 清夾 / 新副本都要重建"),
         "fix": graph.get("fix") or "—"},
        {"tool": "OmniRoute", "installed": bool(shutil.which("omniroute")), "in_use": omni.get("status"),
         "detail": omni.get("url", ""),
         "why_lost": "它是主機上的服務:要經安裝閘裝好、啟動後才會 ONLINE;容器不常駐,重開就沒有;只在 AI 工具層用(裁定 11)",
         "fix": omniroute_fix(bool(shutil.which("omniroute")), omni.get("status"))},
        {"tool": "agent-mem", "installed": mem.get("status") == "PRESENT", "in_use": "NOT_ADOPTED",
         "detail": " · ".join(mem.get("found") or []) or "沒有找到",
         "why_lost": "從沒裝過、也沒接:採用待操作員重裁 VCGC-REQ185(不是裝了又消失)",
         "fix": "操作員重裁 VCGC-REQ185 後,照安裝閘 " + GATED_INSTALL},
    ]
    ok = [r for r in rows if r["installed"] and r["in_use"] in ("FRESH", "ONLINE", "ONLINE_AUTH_REQUIRED")]
    res = {"tool": TAG, "where": here, "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows,
           "summary": f"{len(ok)}/{len(rows)} 在用", "lamp": "GREEN" if len(ok) == len(rows) else "YELLOW"}
    if write:
        V0200.save(V0200.work_dir() / INVENTORY_FILE, res)
    return res


def lane2(fake: bool = False) -> dict:
    r = _ORIG["lane2"](fake)                            # v0200 第 2 道照跑(graph_status 已換成本版)
    if not fake:
        mem = agent_mem_probe()
        r["agent_mem"] = mem
        inv = inventory(graph=r.get("graphify"), omni=r.get("omniroute"), mem=mem)
        r["inventory"] = {"summary": inv["summary"], "lamp": inv["lamp"], "file": INVENTORY_FILE}
    return r


def print_inventory(res: dict) -> int:
    print(f"[inventory] {res['tool']} · {res['where']} · {res['summary']} · {res['lamp']}", flush=True)
    for r in res["rows"]:
        print(f"  {r['tool']:<10} 裝了 {'是' if r['installed'] else '否'} · 在用 {r['in_use']} · {r['detail']}", flush=True)
        print(f"  {'':<10} 為何不見:{r['why_lost']}", flush=True)
        if r["fix"] and r["fix"] != "—":
            print(f"  {'':<10} 修法:{r['fix']}", flush=True)
    print(f"[inventory] 收據 {V0200.work_dir() / INVENTORY_FILE}", flush=True)
    return 0 if res["lamp"] == "GREEN" else 2


def install():
    V0200.graph_status = graph_status
    V0200.lane2 = lane2
    V0200.LANES[2] = lane2
    V0200.HERE = HERE                                     # 三道子行程跑本檔;清孤兒認本檔名
    V0200.TAG = TAG


def uninstall():
    V0200.graph_status = _ORIG["graph_status"]
    V0200.lane2 = _ORIG["lane2"]
    V0200.LANES[2] = _ORIG["lane2"]
    V0200.HERE = _ORIG["HERE"]
    V0200.TAG = _ORIG["TAG"]


install()


def _git_fixture(td: Path) -> str:
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    subprocess.run(["git", "init", "-q", str(td)], check=True, env=env)
    (td / "a.txt").write_text("a\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(td), "add", "a.txt"], check=True, env=env)
    subprocess.run(["git", "-C", str(td), "commit", "-q", "-m", "a"], check=True, env=env)
    return subprocess.run(["git", "-C", str(td), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def selftest() -> list:
    uninstall()                                           # 裁定甲:直接前版照它自己的判法跑(HERE / lane2 回到 v0201 裝的樣子)
    try:
        rows = list(PRIOR.selftest())
    finally:
        install()
    mine = []

    def chk(name, ok, detail=""):
        mine.append({"name": "v0202 " + name, "ok": bool(ok), "detail": str(detail)[:300]})

    chk("T1 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    td = Path(tempfile.mkdtemp(prefix="vcgc_v0202_"))
    old = os.environ.get("VCGC_STARTUP_WORK")
    try:
        repo = td / "repo"
        repo.mkdir()
        sha = _git_fixture(repo)
        out = td / "graphs"
        for s, commit in (("VCGC", sha), ("VDF", "0" * 40)):
            g = out / s / "graphify-out" / "graph.json"
            g.parent.mkdir(parents=True)
            g.write_text(json.dumps({"nodes": [], "links": [], "built_at_commit": commit}), encoding="utf-8")
        os.utime(out / "VDF" / "graphify-out" / "graph.json", (1, 1))          # 舊圖、別的提交 → STALE
        (repo / "graphify-out").mkdir()
        (repo / "graphify-out" / "graph.json").write_text("{}", encoding="utf-8")
        ready = {"state": "READY"}
        g1 = graph_status(repo, out, ready)
        chk("T2 圖看 via-graph 輸出夾:同提交 FRESH · 舊提交舊檔 STALE · 沒圖 ABSENT;總燈 FRESH",
            g1["systems"]["VCGC"] == "FRESH" and g1["systems"]["VDF"] == "STALE" and g1["systems"]["VRN"] == "ABSENT" and g1["status"] == "FRESH", g1)
        chk("T3 倉根 graphify-out 只列出來,不當成有圖", g1["legacy_root_graph"] is True)
        (out / "VCGC" / "graphify-out" / "graph.json").unlink()
        g2 = graph_status(repo, out, ready)
        g3 = graph_status(repo, td / "none", {"state": "ABSENT"})
        chk("T4 只剩舊圖 → STALE(修法 via-graph build);一張都沒有且工具不在 → ABSENT(修法先建 venv)",
            g2["status"] == "STALE" and "via-graph build" in g2["fix"] and g3["status"] == "ABSENT" and "venv" in g3["fix"], (g2, g3))
        home = td / "home"
        home.mkdir()
        m0 = agent_mem_probe(home)
        (home / ".claude-mem").mkdir()
        m1 = agent_mem_probe(home)
        chk("T5 agent-mem 只探測:沒有 → ABSENT;有資料夾 → PRESENT;一律 adopted=False(待重裁 REQ185)",
            m0["status"] in ("ABSENT", "PRESENT") and m1["status"] == "PRESENT" and "data:.claude-mem" in m1["found"] and not m1["adopted"], (m0, m1))
        os.environ["VCGC_STARTUP_WORK"] = str(td / "work")
        inv = inventory(repo, g1, {"status": "OFFLINE", "url": "http://127.0.0.1:9/v1"}, m0)
        saved = json.loads((td / "work" / INVENTORY_FILE).read_text(encoding="utf-8"))
        chk("T6 inventory:三列(Graphify · OmniRoute · agent-mem)都有 為何不見 / 修法;有缺 → YELLOW;收據寫出",
            [r["tool"] for r in inv["rows"]] == ["Graphify", "OmniRoute", "agent-mem"] and all(r["why_lost"] for r in inv["rows"])
            and inv["lamp"] == "YELLOW" and saved["summary"] == inv["summary"], inv["summary"])
        full = inventory(repo, g1, {"status": "ONLINE"}, {"status": "PRESENT", "found": ["py:x"]}, write=False)
        chk("T7 agent-mem 沒採用就不算在用 → 不會假綠", full["lamp"] == "YELLOW" and full["rows"][2]["in_use"] == "NOT_ADOPTED", full["summary"])
        fixes = [omniroute_fix(False, "OFFLINE"), omniroute_fix(True, "OFFLINE"), omniroute_fix(True, "ONLINE")]
        every = fixes + [r["fix"] for r in inv["rows"] + full["rows"]] + [g2["fix"], g3["fix"]]
        chk("T7b 修法只走安裝閘:沒裝 → via-install 計畫;裝了沒在跑 → 只提示啟動;在跑 → 不用修;任何修法都不出現直接 npm / pip 安裝或手動 bootstrap",
            "via-install --plan-check" in fixes[0] and "啟動" in fixes[1] and "via-install" not in fixes[1] and fixes[2] == ""
            and "via-install --plan-check" in g3["fix"]
            and not any(re.search(r"\b(npm\s+(i|install)|pip\s+install)\b|via_graphify_v0\d{3}", f or "") for f in every), fixes)
    finally:
        if old is None:
            os.environ.pop("VCGC_STARTUP_WORK", None)
        else:
            os.environ["VCGC_STARTUP_WORK"] = old
        shutil.rmtree(td, ignore_errors=True)
    chk("T8 v0200 模組已換上本版 graph_status / lane2,子行程跑本檔",
        V0200.graph_status is graph_status and V0200.LANES[2] is lane2 and V0200.lane2 is lane2 and V0200.HERE == HERE)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    chk("T9 本版沒有 eval / exec、沒有匯入別的系統;第 3 行是加速器橋標記",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"eval", "exec"} for n in ast.walk(tree))
        and not any(isinstance(n, (ast.Import, ast.ImportFrom)) and any(x in ast.unparse(n) for x in ("VDF_", "VRN", "VQG_", "VAP_", "talib")) for n in ast.walk(tree)))
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    chk("T10 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in pub), f"{len(pub)} 支")
    return rows + mine


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["selftest"], ["test"], ["--selftest"]):
        rows = selftest()
        failed = [r for r in rows if not r["ok"]]
        mine = [r for r in rows if r["name"].startswith("v0202 ")]
        for row in rows:
            if row in mine or not row["ok"]:
                print(f"[{'PASS' if row['ok'] else 'FAIL'}] {row['name']} — {row['detail']}", flush=True)
        print(f"[計] {TAG} 本版 {sum(r['ok'] for r in mine)}/{len(mine)} · 前版 {PRIOR_PATH.stem} {sum(r['ok'] for r in rows if r not in mine)}/{len(rows) - len(mine)}", flush=True)
        print(f"{len(rows) - len(failed)}/{len(rows)}", flush=True)
        return 1 if failed else 0
    if a[:1] == ["inventory"]:
        accel = V0200.accel_env()
        if not accel["accel_loaded"]:
            print("[accel] 加速器橋沒載到(假加速 = 黃),照實往下跑", flush=True)
        return print_inventory(inventory())
    if a[:1] in (["help"], []):
        print(f"{TAG} 新動詞:inventory(自動清點 Graphify · OmniRoute · agent-mem)", flush=True)
    return PRIOR.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
