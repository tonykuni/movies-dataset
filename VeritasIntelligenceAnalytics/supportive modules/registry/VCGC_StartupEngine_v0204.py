#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_StartupEngine v0204 — 薄尾(v0203 以前一字不動):自動清點補 Ponytail 一列、agent-mem 認 Claude Code 外掛

操作員 2026-12-05(VCGC-REQ355):「用 VCGC TOKEN-SAVING TOOLS GRAPHIFY OMNIROUTE PONYTAIL AGENT-MEM 啟動全部功能」。
v0202 的 inventory 只清三樣(Graphify · OmniRoute · agent-mem),而且 agent-mem 只找 Python 模組 / 指令 / 家目錄夾,
找不到 Claude Code 外掛(agent-memory),所以就算裝了、在用也報 NOT_ADOPTED。本版只補這兩件:
  ① Ponytail 一列:Claude Code 外掛 ponytail@ponytail(只在操作員本機;倉內零改動)。
     看 ~/.claude/settings.json 的 enabledPlugins · ~/.claude/plugins/installed_plugins.json · ~/.claude/plugins 下各外掛的
     .claude-plugin/plugin.json(名字 = ponytail)。有裝而且啟用 = ENABLED;有裝沒啟用 = INSTALLED_DISABLED;沒有 = ABSENT。
  ② agent-mem:前版判法照跑,另認 Claude Code 外掛 agent-memory;外掛的資料檔(~/.claude/plugins/data/agent-memory*/memory.db)
     7 天內有寫 = ACTIVE(在用),有外掛沒寫 = INSTALLED;採用依 REQ350 Stage 2(只存治理狀態與程式結構,不存研報 / 市場資料)。
  ③ OmniRoute 探測到在跑(ONLINE)就算有裝:服務可能不在 PATH 上(Node 跑的),前版只看 PATH 會把在跑的報成沒裝。
  ④ 開機第 2 道改用本版清點(收據同名 tool_inventory_status.json,四列);v0202 的三列判法與自測一字不動。
OmniRoute 照裁定 11 只探測;本支什麼都不裝、不接、不啟動(修法只給一行,安裝由操作員的手)。
零網路 · 不碰 TA-Lib · 不設同意閘。用法:python <本檔> inventory | boot | links | --selftest(其餘動詞照前版)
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

import ast
import importlib.util
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

VERSION = "v0204"
STEM = "VCGC_StartupEngine"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve()
IN_USE_OK = ("FRESH", "ONLINE", "ONLINE_AUTH_REQUIRED", "ENABLED", "ACTIVE")
ACTIVE_DAYS = 7
PLUGIN_SCAN_DEPTH = 5


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + HERE.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0203
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _owner_of(name: str):
    """沿前版鏈往下找真正定義 name 的那一層。"""
    m, seen = PRIOR, set()
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        if name in vars(m):
            return m
        m = vars(m).get("PRIOR")
    return None


V0202 = _owner_of("inventory")                                   # 三列清點 · agent-mem 探測的那一層
V0200 = _owner_of("omniroute_probe")                             # 三道 · save · where 的那一層
INVENTORY_FILE = V0202.INVENTORY_FILE
_ORIG = {"lane2": V0200.lane2, "HERE": V0200.HERE, "TAG": V0200.TAG}


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _json(p: Path) -> dict:
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def claude_plugins(home: Path | None = None) -> dict:
    """Claude Code 外掛清單(只讀):{名字: {"installed": 來源[], "enabled": True/False/None}}。"""
    home = Path.home() if home is None else home
    root = home / ".claude" / "plugins"
    seen: dict = {}

    def add(name: str, src: str, enabled=None):
        e = seen.setdefault(name, {"installed": [], "enabled": None})
        e["installed"].append(src)
        if enabled is not None:
            e["enabled"] = bool(enabled) if e["enabled"] is None else (e["enabled"] or bool(enabled))

    for key in (_json(root / "installed_plugins.json").get("plugins") or {}):
        add(str(key).split("@", 1)[0], "installed_plugins.json")
    if root.is_dir():
        base = len(root.parts)
        for dirpath, dirnames, filenames in os.walk(root):
            if len(Path(dirpath).parts) - base >= PLUGIN_SCAN_DEPTH:
                dirnames[:] = []
            dirnames[:] = [d for d in dirnames if d not in ("node_modules", ".git", "data")]
            if Path(dirpath).name == ".claude-plugin" and "plugin.json" in filenames:
                name = _json(Path(dirpath) / "plugin.json").get("name")
                if name:
                    rel = Path(dirpath).parent.relative_to(root).as_posix()
                    add(str(name), rel, True if rel.startswith("synced/") else None)   # 組織同步的外掛 = 已啟用
    for key, on in (_json(home / ".claude" / "settings.json").get("enabledPlugins") or {}).items():
        name = str(key).split("@", 1)[0]
        e = seen.setdefault(name, {"installed": [], "enabled": None})
        e["enabled"] = bool(on)
    return seen


def ponytail_probe(home: Path | None = None, plugins: dict | None = None) -> dict:
    """Ponytail = Claude Code 外掛 ponytail@ponytail(只在操作員本機;倉內零改動);只看有沒有、有沒有啟用。"""
    plugins = claude_plugins(home) if plugins is None else plugins
    e = plugins.get("ponytail")
    if not e or not e["installed"]:
        return {"status": "ABSENT", "in_use": "ABSENT", "found": []}
    return {"status": "PRESENT", "in_use": "ENABLED" if e["enabled"] else "INSTALLED_DISABLED", "found": e["installed"]}


def agent_mem_probe(home: Path | None = None, plugins: dict | None = None, now: float | None = None) -> dict:
    """前版判法(Python 模組 · 指令 · 家目錄夾)照跑,另認 Claude Code 外掛 agent-memory 與它的資料檔新舊。"""
    home = Path.home() if home is None else home
    prior = V0202.agent_mem_probe(home)
    plugins = claude_plugins(home) if plugins is None else plugins
    e = plugins.get("agent-memory") or {}
    found = list(prior.get("found") or []) + ["plugin:" + s for s in e.get("installed", [])]
    data = home / ".claude" / "plugins" / "data"
    dbs = sorted(data.glob("agent-memory*/memory.db")) if data.is_dir() else []
    newest = max((p.stat().st_mtime for p in dbs), default=None)
    now = time.time() if now is None else now
    fresh = newest is not None and now - newest <= ACTIVE_DAYS * 86400
    if dbs:
        found.append("data:" + dbs[0].parent.name + "/memory.db")
    if e.get("installed") and e.get("enabled") is False:
        in_use = "INSTALLED_DISABLED"                   # settings.json 明寫停用:資料檔再新也不算在用
    elif e.get("installed") and fresh:
        in_use = "ACTIVE"
    elif e.get("installed"):
        in_use = "INSTALLED"
    else:
        in_use = "NOT_ADOPTED" if found else "ABSENT"
    return {"status": "PRESENT" if found else "ABSENT", "found": found, "in_use": in_use, "adopted": bool(e.get("installed")), "enabled": e.get("enabled"),
            "last_write": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(newest)) if newest else None,
            "why": "採用依 REQ350 Stage 2(Claude Code 外掛 agent-memory;只存治理狀態與程式結構,不存研報 / 市場資料)"}


def inventory(repo: Path | None = None, graph: dict | None = None, omni: dict | None = None, mem: dict | None = None,
              pony: dict | None = None, write: bool = True, home: Path | None = None) -> dict:
    """自動清點四樣:Graphify · OmniRoute(前版兩列照用)· agent-mem(本版判法)· Ponytail(本版新增)。"""
    plugins = claude_plugins(home)
    mem = agent_mem_probe(home, plugins) if mem is None else mem
    pony = ponytail_probe(home, plugins) if pony is None else pony
    base = V0202.inventory(repo, graph, omni, {"status": mem.get("status"), "found": mem.get("found") or []}, write=False)
    rows = [r for r in base["rows"] if r["tool"] != "agent-mem"]
    for r in rows:
        if r["tool"] == "OmniRoute" and r["in_use"] in ("ONLINE", "ONLINE_AUTH_REQUIRED"):
            r["installed"] = True                      # 在跑就是有裝(服務不一定在 PATH 上)
    rows.append({"tool": "agent-mem", "installed": mem.get("status") == "PRESENT", "in_use": mem.get("in_use", "NOT_ADOPTED"),
                 "detail": " · ".join(mem.get("found") or []) or "沒有找到",
                 "why_lost": "Claude Code 外掛:跟著操作員帳號同步;容器 / 新機器上外掛在、資料檔(memory.db)是空的或舊的",
                 "fix": "" if mem.get("in_use") == "ACTIVE" else
                        "操作員在 Claude Code 啟用 agent-memory 外掛(只存治理狀態與程式結構)→ 再跑 inventory"})
    rows.append({"tool": "Ponytail", "installed": pony.get("status") == "PRESENT", "in_use": pony.get("in_use", "ABSENT"),
                 "detail": " · ".join(pony.get("found") or []) or "沒有找到",
                 "why_lost": "Claude Code 外掛 ponytail@ponytail,只裝在操作員本機;容器 / 雲端工作階段沒有它(倉內零改動)",
                 "fix": "" if pony.get("in_use") == "ENABLED" else
                        "操作員本機 Claude Code:/plugin install ponytail@ponytail(或 /plugin enable)→ 再跑 inventory"})
    ok = [r for r in rows if r["installed"] and r["in_use"] in IN_USE_OK]
    res = dict(base, tool=TAG, rows=rows, summary=f"{len(ok)}/{len(rows)} 在用", lamp="GREEN" if len(ok) == len(rows) else "YELLOW",
               checked_at=time.strftime("%Y-%m-%dT%H:%M:%S"))
    if write:
        V0200.save(V0200.work_dir() / INVENTORY_FILE, res)
    return res


def lane2(fake: bool = False) -> dict:
    r = _ORIG["lane2"](fake)                            # v0202 第 2 道照跑
    if not fake:
        mem = agent_mem_probe()
        r["agent_mem"] = mem
        inv = inventory(graph=r.get("graphify"), omni=r.get("omniroute"), mem=mem)
        r["inventory"] = {"summary": inv["summary"], "lamp": inv["lamp"], "file": INVENTORY_FILE}
    return r


def install():
    V0200.lane2 = lane2
    V0200.LANES[2] = lane2
    V0200.HERE = HERE                                   # 三道子行程跑本檔;清孤兒認本檔名
    V0200.TAG = TAG


def uninstall():
    V0200.lane2 = _ORIG["lane2"]
    V0200.LANES[2] = _ORIG["lane2"]
    V0200.HERE = _ORIG["HERE"]
    V0200.TAG = _ORIG["TAG"]


install()


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["selftest"], ["test"], ["--selftest"]):
        rows = selftest()
        failed = [r for r in rows if not r["ok"]]
        mine = [r for r in rows if r["name"].startswith(VERSION + " ")]
        for row in rows:
            if row in mine or not row["ok"]:
                print(f"[{'PASS' if row['ok'] else 'FAIL'}] {row['name']} — {row['detail']}", flush=True)
        prior_ok = sum(r["ok"] for r in rows if r not in mine)
        print(f"[計] {TAG} 本版 {sum(r['ok'] for r in mine)}/{len(mine)} · 前版 {PRIOR_PATH.stem} {prior_ok}/{len(rows) - len(mine)}", flush=True)
        print(f"{len(rows) - len(failed)}/{len(rows)}", flush=True)
        return 1 if failed else 0
    if a[:1] == ["inventory"]:
        if not V0200.accel_env()["accel_loaded"]:
            print("[accel] 加速器橋沒載到(假加速 = 黃),照實往下跑", flush=True)
        return V0202.print_inventory(inventory())
    if a[:1] in (["help"], []):
        print(f"{TAG} 本版:inventory 清點四樣(Graphify · OmniRoute 只探測 · agent-mem · Ponytail)", flush=True)
    return PRIOR.main(a)


def selftest() -> list:
    uninstall()                                         # 前版照它自己的判法跑
    try:
        rows = list(PRIOR.selftest())
    finally:
        install()

    def row(name, ok, detail=""):
        rows.append({"name": f"{VERSION} {name}", "ok": bool(ok), "detail": str(detail)[:240]})

    def plugin(root: Path, rel: str, name: str):
        d = root / rel / ".claude-plugin"
        d.mkdir(parents=True, exist_ok=True)
        (d / "plugin.json").write_text(json.dumps({"name": name}), encoding="utf-8")

    with tempfile.TemporaryDirectory() as td:
        home = Path(td)
        pl = home / ".claude" / "plugins"
        p0, m0 = ponytail_probe(home), agent_mem_probe(home)
        row("T1 什麼都沒有 → Ponytail ABSENT · agent-mem ABSENT(不假造)",
            p0["status"] == "ABSENT" and m0["status"] == "ABSENT" and m0["in_use"] == "ABSENT", (p0, m0))
        plugin(pl, "cache/ponytail/ponytail/1.0.0", "ponytail")
        (home / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"ponytail@ponytail": False}}), encoding="utf-8")
        p1 = ponytail_probe(home)
        (home / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"ponytail@ponytail": True}}), encoding="utf-8")
        p2 = ponytail_probe(home)
        row("T2 Ponytail 外掛在但沒啟用 = INSTALLED_DISABLED;settings 啟用 = ENABLED",
            p1["in_use"] == "INSTALLED_DISABLED" and p2["in_use"] == "ENABLED" and p2["status"] == "PRESENT", (p1, p2))
        plugin(pl, "synced/org_acct/abc", "agent-memory")
        db = pl / "data" / "agent-memory-synced" / "memory.db"
        db.parent.mkdir(parents=True)
        db.write_bytes(b"x")
        now = time.time()
        os.utime(db, (now - 2 * 86400, now - 2 * 86400))
        m1 = agent_mem_probe(home, now=now)
        os.utime(db, (now - 30 * 86400, now - 30 * 86400))
        m2 = agent_mem_probe(home, now=now)
        row("T3 agent-memory 外掛 + 7 天內有寫 = ACTIVE;30 天沒寫 = INSTALLED(不算在用)",
            m1["in_use"] == "ACTIVE" and m1["adopted"] and m2["in_use"] == "INSTALLED", (m1["in_use"], m2["in_use"]))
        os.utime(db, (now - 2 * 86400, now - 2 * 86400))
        (home / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"agent-memory@x": False}}), encoding="utf-8")
        m3 = agent_mem_probe(home, now=now)
        off = inventory(home.parent, {"tool": "READY", "status": "FRESH", "systems": {"VCGC": "FRESH"}, "fix": ""},
                        {"status": "ONLINE", "url": "x"}, m3, p2, write=False, home=home)
        mrow = [r for r in off["rows"] if r["tool"] == "agent-mem"][0]
        row("T9 agent-memory 外掛在 settings 明寫停用 → 資料檔 2 天內有寫也是 INSTALLED_DISABLED(不算在用、留修法、燈不綠)",
            m3["in_use"] == "INSTALLED_DISABLED" and m3["enabled"] is False and mrow["fix"] and off["lamp"] == "YELLOW",
            (m3["in_use"], off["summary"]))
        (home / ".claude" / "settings.json").write_text(json.dumps({"enabledPlugins": {"ponytail@ponytail": True}}), encoding="utf-8")
        graph = {"tool": "READY", "status": "FRESH", "systems": {"VCGC": "FRESH"}, "fix": ""}
        inv = inventory(home.parent, graph, {"status": "OFFLINE", "url": "http://127.0.0.1:9/v1"}, m2, p1, write=False, home=home)
        full = inventory(home.parent, graph, {"status": "ONLINE", "url": "x"}, m1, p2, write=False, home=home)
        row("T4 inventory 四列(Graphify · OmniRoute · agent-mem · Ponytail)都有 為何不見;有缺 → YELLOW + 修法;四樣在用 → GREEN",
            [r["tool"] for r in inv["rows"]] == ["Graphify", "OmniRoute", "agent-mem", "Ponytail"] and all(r["why_lost"] for r in inv["rows"])
            and inv["lamp"] == "YELLOW" and all(r["fix"] for r in inv["rows"][1:]) and full["lamp"] == "GREEN"
            and full["summary"] == "4/4 在用", (inv["summary"], full["summary"]))
        bad = [r["fix"] for r in inv["rows"]]
        row("T5 修法不叫 AI 裝:不直接 pip / npm install(安裝由操作員的手)",
            not any(re.search(r"\bpip install\b|\bnpm (i|install)\b", f or "") for f in bad), bad)
    row("T6 開機第 2 道改用本版清點(三道子行程跑本檔);自測結束後仍是本版",
        V0200.lane2 is lane2 and V0200.LANES[2] is lane2 and V0200.HERE == HERE and V0200.TAG == TAG)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    body = src.split("def selftest", 1)[0]
    consts = [n.value for n in ast.walk(ast.parse(body)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    row("T7 尾版保有前版公開名稱(TAILAPI)· 前版靠 glob(不釘檔名)",
        all(getattr(sys.modules[__name__], n, None) is not None for n in names) and not any(re.search(r"_v\d{4}\.py", c) for c in consts),
        f"{len(names)} 支")
    row("T8 第 3 行標記 · 加速器真匯入且載到(VIA_ACCEL is not None)· 零網路匯入 · 不用 TA-Lib · 不設同意閘",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib", "httpx"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src))
    return rows


if __name__ == "__main__":
    sys.exit(main())
