#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0134 — 薄尾(v0133 以前一字不動):中文選擇題主控台 via-ui · Rich 兩張自適應總表 · 鎖定範本 HTML 儀表板 · PS 設定檔唯讀診斷

操作員 2026-12-05 貼來外部稿「終端機中文選擇題控制台 × 現代化動畫 HTML UI」。照現行規則收斂成本中樞一個動詞(不另立倉根檔):
  ui                    中文選擇題主控台:A~F · S · P · H · Z · Q,每一項進去還有二級選擇題,全程按一個字母。
                        每個選項都轉呼叫已經在的短令(via-doctor · via-cover · via-start · via-vrn … · via-bak),不另寫一套;
                        系統自己沒有的動詞(例:VDF 短週期快測)照實亮灰並寫「交該系統」,VCGC 不代補(待登需求 ⑬)。
  ui --smoke-render     兩張 Rich 總表在 56 / 90 / 140 / 200 欄寬各畫一次:不報錯 · 不截字(沒有「…」)· 每個短令都在。
  ui --html [--no-open] HTML 儀表板 VIA_Reports/vcgc/ui/VCGC_UI_Console_latest.html(+ .json):四頁籤(總覽 / 錯誤與修復 /
                        依賴與拓撲 / SSOT 與備份收據)· 篩選(全部 / 只看紅黃 / VRN / VDF / VCGC)· 即時搜尋 · 每列一鍵複製指令 ·
                        MODULE / ENGINE / FUNCTION-LIB / OTHERS 四區 · 第一欄燈。顏色 · 字型 · 字級只取鎖定範本
                        (VIA_UI_Template_SSOT 尾版經 CGC_MDL261 尾版;裁定 6:用鎖定值、不改),版面只排不配色;紅燈慢閃(只動透明度)。
  ui --health [--json]  外掛與加速器健康表(零假綠:沒起 = 黃,沒採用 = 灰,壞 = 紅;OmniRoute 只探測,裁定 11)。
  ui profile-check [--path <ps1>] [--measure]
                        PS 設定檔唯讀診斷:靜態找出拖慢開機的段落 + 本中樞 profile --emit 的實測毫秒;有 pwsh 就用
                        [System.Management.Automation.Language.Parser]::ParseFile 驗語法(0 錯才綠)。一個字都不寫進設定檔。
  ui prefs              長期設定(VIA_Reports/vcgc/ui/ui_preferences.json;同夾 .sdd_tmp → fsync → os.replace,保留 5 份 .sdd_bak)。
via-ui 進指令冊 → profile --emit 自動多一個 function(設定檔不用手改,REQ304 不收改 $PROFILE);長期設定 default_mode:
  menu(預設,照舊開 via)· ui(互動式 PS 開機改開 via-ui)· shell(不自動開任何選單)。
S 關機排程只在 Windows 主機:先 shutdown /a 再 shutdown /s /t <秒>,每一步都要按 Y 才做;容器 / 非 Windows 一律拒絕。
不改任何系統的檔與冊 · 不開同意閘 · 不安裝 · 零 TA-Lib · 網路只有 OmniRoute 本機探測與 E-B 的 git fetch。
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

import html
import importlib.util
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0134"
UI_DIR = Path("VIA_Reports") / "vcgc" / "ui"
PREFS_NAME = "ui_preferences.json"
PREFS_DEFAULT = {"default_mode": "menu", "animation": True, "shutdown_default": ""}
KEEP_BAK = 5
LAMPS = ("GREEN", "YELLOW", "RED", "GRAY")
ZH = {"GREEN": "綠", "YELLOW": "黃", "RED": "紅", "GRAY": "灰"}
SECTIONS = ("MODULE", "ENGINE", "FUNCTION-LIB", "OTHERS")
TABS = (("overview", "總覽"), ("errors", "錯誤與修復"), ("topology", "依賴與拓撲"), ("ssot", "SSOT 與備份收據"))
HHMM = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
if PRIOR_PATH.stem in sys.modules:
    PRIOR = sys.modules[PRIOR_PATH.stem]
else:
    _spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem, PRIOR_PATH)
    PRIOR = importlib.util.module_from_spec(_spec)
    sys.modules[PRIOR_PATH.stem] = PRIOR
    _spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


CMD_HOME, TAIL_HOME = PRIOR.CMD_HOME, PRIOR.TAIL_HOME
_HUB_ROUTE_PREV = CMD_HOME.main
NEW_CMDS = {
    "via-ui": {"name": "via-ui", "group": "主控", "title": "中文選擇題主控台(A~F · S · P · H · Z;每項有二級選擇題)",
               "target": ["ui"], "plugin": "本中樞 v0134 ui(Rich 兩表 · 鎖定範本 HTML 儀表板)",
               "help": "via-ui;via-ui --html 出儀表板;via-ui --health 外掛健康表;via-ui profile-check 唯讀診斷 PS 設定檔;"
                       "via-ui --smoke-render 驗兩張總表不截字。",
               "examples": ["via-ui", "via-ui --html", "via-ui profile-check"], "ask": [], "replaces": []},
}


def via_root() -> Path:
    return TAIL_HOME.tool_root(Path(__file__).resolve())


# ---------------------------------------------------------------- 原子寫入 · 長期設定
def atomic_write(path: Path, text: str, keep: int = KEEP_BAK) -> Path:
    """同夾 .sdd_tmp → flush + fsync → 舊檔備份成 <名>.<UTC>.sdd_bak(只留最新 keep 份)→ os.replace。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".sdd_tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    if path.exists() and keep > 0:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        shutil.copy2(path, path.with_name("%s.%s.sdd_bak" % (path.name, stamp)))
        baks = sorted(path.parent.glob(path.name + ".*.sdd_bak"))
        for old in baks[:-keep]:
            old.unlink()
    os.replace(tmp, path)
    return path


def prefs_path(via: Path | None = None) -> Path:
    return Path(via or via_root()) / UI_DIR / PREFS_NAME


def load_prefs(via: Path | None = None) -> dict:
    p = prefs_path(via)
    out = dict(PREFS_DEFAULT)
    try:
        got = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(got, dict):
            out.update({k: got[k] for k in PREFS_DEFAULT if k in got})
            out.update({k: v for k, v in got.items() if k.startswith("_")})
    except FileNotFoundError:
        return out                                     # 第一次用:全是預設值
    except (OSError, ValueError) as ex:                # 壞了:照預設值跑,但照實說(不靜默)
        print("[ui] 長期設定讀不到(%s)→ 用預設值;下次存設定會覆蓋 %s" % (type(ex).__name__, p), file=sys.stderr)
    if out.get("default_mode") not in ("menu", "ui", "shell"):
        out["default_mode"] = "menu"
    out["animation"] = bool(out.get("animation"))
    if out.get("shutdown_default") and not HHMM.match(str(out["shutdown_default"])):
        out["shutdown_default"] = ""
    return out


def save_prefs(prefs: dict, via: Path | None = None) -> Path:
    return atomic_write(prefs_path(via), json.dumps(prefs, ensure_ascii=False, indent=1) + "\n")


# ---------------------------------------------------------------- 健康探測(零假綠)
def _load_startup_engine(via: Path):
    reg = via / "supportive modules" / "registry"
    hits = sorted(reg.glob("VCGC_StartupEngine_v*.py"), key=_vnum)
    if not hits:
        return None
    stem = hits[-1].stem
    if stem in sys.modules:
        return sys.modules[stem]
    try:
        spec = importlib.util.spec_from_file_location(stem, hits[-1])
        mod = importlib.util.module_from_spec(spec)
        sys.modules[stem] = mod
        spec.loader.exec_module(mod)
        return mod
    except Exception as ex:  # noqa: BLE001 — 啟動引擎壞:健康表照實亮紅,不拖垮主控台
        sys.modules.pop(stem, None)
        print("[ui] 啟動引擎載不到:%s" % ex, file=sys.stderr)
        return None


def _lock_path(via: Path, key: str) -> Path | None:
    try:
        lock = json.loads((via / "supportive modules" / "registry" / "VIA_ToolVersion_Lock_v0100.json").read_text(encoding="utf-8"))
        rel = lock[key]["path"] if isinstance(lock[key], dict) else lock[key]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    p = Path(rel)
    for base in (via.parent, via):
        if (base / p).is_file():
            return base / p
    return None


def probe_token(via: Path, run=subprocess.run) -> dict:
    tool = _lock_path(via, "token")
    if tool is None:
        return {"lamp": "RED", "status": "鎖冊 token 那支不在", "fix": "via-vcgc token"}
    try:
        a = run([sys.executable, str(tool), "read", str(Path(__file__).resolve())], capture_output=True, text=True, timeout=60)
        et = re.search(r"etag=([0-9a-f]+)", a.stdout + a.stderr)
        if a.returncode != 0 or not et:
            return {"lamp": "RED", "status": "read rc %s · 沒有 etag" % a.returncode, "fix": "via-vcgc token"}
        b = run([sys.executable, str(tool), "read", str(Path(__file__).resolve()), "--if-etag", et.group(1)],
                capture_output=True, text=True, timeout=60)
        ok304 = "304" in (b.stdout + b.stderr)
        return {"lamp": "GREEN" if ok304 else "YELLOW", "status": "read 骨架卡 OK · --if-etag %s" % ("回 304" if ok304 else "沒回 304"),
                "evidence": "%s · etag %s" % (tool.name, et.group(1)), "fix": "via-vcgc token"}
    except (OSError, subprocess.SubprocessError) as ex:
        return {"lamp": "RED", "status": "跑不起來 %s" % type(ex).__name__, "fix": "via-vcgc token"}


def _git_dir(repo: Path) -> Path | None:
    g = repo / ".git"
    if g.is_dir():
        return g
    if g.is_file():
        m = re.match(r"gitdir:\s*(.+)", g.read_text(encoding="utf-8", errors="replace").strip())
        if m:
            p = Path(m.group(1))
            return p if p.is_absolute() else (repo / p)
    return None


def probe_all(via: Path | None = None, se=None, run=subprocess.run, which=shutil.which, token=None) -> list:
    """一列一項:key · name · lamp · status · evidence · fix · section · sys。探不到 / 沒起 = 黃,沒採用 = 灰,壞 = 紅。"""
    via = Path(via or via_root())
    repo = via.parent
    se = _load_startup_engine(via) if se is None else se
    rows = []

    def add(key, name, lamp, status, evidence="", fix="", section="FUNCTION-LIB", sysname="VCGC"):
        rows.append({"key": key, "name": name, "lamp": lamp, "status": status, "evidence": evidence, "fix": fix,
                     "section": section, "sys": sysname})

    if VIA_ACCEL is not None:
        ident = PRIOR.accel_identity()
        add("accel", "加速器(執行時)", "GREEN", "已載入", "%s → %s" % (ident.get("module"), ident.get("accelerator")), "via-cover")
    else:
        add("accel", "加速器(執行時)", "RED", "載不到(只有標記 = 假加速)", "", "via-doctor --only accel")
    t = token if token is not None else probe_token(via, run=run)
    add("token", "省 Token 工具 · ETag 304", t["lamp"], t["status"], t.get("evidence", ""), t.get("fix", ""))
    net = _lock_path(via, "network")
    if net is None:
        add("net", "網路工具(鎖冊)", "YELLOW", "鎖冊沒有 network 那支或檔不在", "", "via-doctor --only tools")
    else:
        c = se.compiles(net) if se else "ABSENT"
        add("net", "網路工具(鎖冊)", "GREEN" if c == "READY" else "RED", "檔在 · 可編譯(擷取引擎執行時才載)" if c == "READY" else c,
            net.name, "via-doctor --only tools")
    if se is None:
        add("startup", "VCGC 啟動引擎", "RED", "載不到", "", "via-start audit", section="MODULE")
    g = se.graph_status(repo) if se else {"status": "ABSENT"}
    add("graphify", "Graphify 圖譜(本機 AST)", {"FRESH": "GREEN", "STALE": "YELLOW"}.get(g["status"], "YELLOW"),
        {"FRESH": "比最新提交新", "STALE": "比最新提交舊(過期)", "ABSENT": "還沒建"}.get(g["status"], g["status"]),
        "graphify-out/graph.json", "via-graph build --sys VCGC")
    o = se.omniroute_probe(timeout=1.5) if se else {"status": "OFFLINE", "url": ""}
    add("omniroute", "OmniRoute(只探測 · 裁定 11)", "GREEN" if o["status"] in ("ONLINE", "ONLINE_AUTH_REQUIRED") else "YELLOW",
        o["status"], o.get("url", ""), "由操作員自己起;VCGC 只探測、不分流")
    mcp_tail, mcp_why = None, ".mcp.json 沒有 vcgc 伺服器"
    try:
        cfg = json.loads((repo / ".mcp.json").read_text(encoding="utf-8"))
        args = (cfg.get("mcpServers", {}).get("vcgc", {}) or {}).get("args", [])
        mcp_tail = next((repo / a for a in args if str(a).endswith(".py")), None)
    except (OSError, ValueError, AttributeError) as ex:
        mcp_why = ".mcp.json 讀不到(%s)" % type(ex).__name__
    if mcp_tail is None:
        add("mcp", "VCGC MCP(vcgc_read_card)", "YELLOW", mcp_why, "", "見 CLAUDE.md ⑭")
    else:
        c = se.compiles(mcp_tail) if se else ("READY" if mcp_tail.is_file() else "ABSENT")
        add("mcp", "VCGC MCP(vcgc_read_card)", "GREEN" if c == "READY" else ("YELLOW" if c == "ABSENT" else "RED"),
            "設定在 · stdio 隨叫隨起 · 尾版可編譯" if c == "READY" else c, mcp_tail.name, "見 CLAUDE.md ⑭")
    rc_file = None
    try:
        rc_file = Path(se.work_dir()) / "remote_control_status.json" if se else None
    except Exception:  # noqa: BLE001
        rc_file = None
    try:
        rcs = json.loads(rc_file.read_text(encoding="utf-8")) if rc_file else None
    except (OSError, ValueError):
        rcs = None
    if not rcs:
        add("remote", "遠端控制(只檢查 · 裁定 14)", "YELLOW", "沒有收據(還沒在主機檢查過)", "", "via-start remote", section="OTHERS")
    else:
        add("remote", "遠端控制(只檢查 · 裁定 14)", "GREEN" if rcs.get("status") == "ONLINE" else "YELLOW",
            "%s · %s" % (rcs.get("status"), rcs.get("checked_at", "")), str(rcs.get("where", "")), "via-start remote", section="OTHERS")
    uv = which("uv")
    if uv:
        try:
            ver = run([uv, "--version"], capture_output=True, text=True, timeout=20).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            ver = ""
        add("uv", "uv(三鏡像由安裝閘 --plan-check 解析)", "GREEN" if ver else "YELLOW", ver or "uv 在但 --version 沒回", uv, "via-health")
    else:
        add("uv", "uv(三鏡像由安裝閘 --plan-check 解析)", "YELLOW", "沒裝", "", "via-health → via-install --plan-check")
    rgs = sorted((via / "docs" / "handoff" / "ai").glob("VIA_ReworkGuard_v*.py"), key=_vnum)
    rg = rgs[-1] if rgs else None
    gd = _git_dir(repo)
    hook = (gd / "hooks" / "pre-commit") if gd else None
    hooked = bool(hook and hook.is_file() and "ReworkGuard" in hook.read_text(encoding="utf-8", errors="replace"))
    if not rg:
        add("astguard", "AST 守衛(重工守門)", "RED", "VIA_ReworkGuard 尾版不在", "", "git pull")
    else:
        add("astguard", "AST 守衛(重工守門)", "GREEN" if hooked else "YELLOW",
            "pre-commit 已掛" if hooked else "工具在 · pre-commit 沒掛", rg.name, "via-py %s hook" % rg.name)
    for key, name, why in (("agentmem", "Agent-Mem / memsearch", "採用前不接(REQ304)"),
                           ("serena", "Serena MCP", "採用前不接(REQ335)"),
                           ("ponytail", "Ponytail", "外部稿名詞;本倉只收「輸出極簡梯」(REQ304)")):
        add(key, name, "GRAY", why, "", "", section="OTHERS")
    return rows


# ---------------------------------------------------------------- Rich 兩張總表(自適應寬度 · 長字折行不截)
def _rich():
    try:
        import rich  # noqa: F401
        from rich.console import Console
        from rich.table import Table
        return Console, Table
    except ImportError:
        return None, None


RICH_STYLE = {"GREEN": "bold green", "YELLOW": "bold yellow", "RED": "bold red", "GRAY": "dim"}


def table_commands(width: int):
    _, Table = _rich()
    compact = width < 100
    t = Table(title="總表 1 · 短指令與工作流", expand=True, show_lines=False)
    t.add_column("短令", overflow="fold", no_wrap=False, ratio=2)
    if not compact:
        t.add_column("群組", overflow="fold", ratio=1)
    t.add_column("功能", overflow="fold", ratio=5)
    if not compact:
        t.add_column("例子", overflow="fold", ratio=4)
    for c in CMD_HOME.COMMANDS:
        ex = " ; ".join((c.get("examples") or [])[:2])
        row = [c["name"]] + ([c.get("group", "")] if not compact else []) + [c.get("title", "") if not compact else
                                                                            "%s(%s)" % (c.get("title", ""), c.get("group", ""))]
        t.add_row(*(row + ([ex] if not compact else [])))
    return t


def table_health(rows: list, width: int):
    _, Table = _rich()
    compact = width < 100
    t = Table(title="總表 2 · 外掛與加速器健康(零假綠)", expand=True)
    t.add_column("燈", no_wrap=True, width=2)
    t.add_column("項目", overflow="fold", ratio=3)
    t.add_column("狀態", overflow="fold", ratio=4)
    if not compact:
        t.add_column("證據", overflow="fold", ratio=3)
    t.add_column("一鍵啟動 / 修", overflow="fold", ratio=3)
    for r in rows:
        lamp = "[%s]%s[/]" % (RICH_STYLE[r["lamp"]], ZH[r["lamp"]])
        t.add_row(*([lamp, r["name"], r["status"]] + ([r.get("evidence", "")] if not compact else []) + [r.get("fix", "")]))
    return t


def plain_tables(rows: list) -> str:
    out = ["總表 1 · 短指令與工作流"] + ["  %-18s %s" % (c["name"], c.get("title", "")) for c in CMD_HOME.COMMANDS]
    out += ["總表 2 · 外掛與加速器健康"] + ["  [%s] %s · %s · %s" % (ZH[r["lamp"]], r["name"], r["status"], r.get("fix", "")) for r in rows]
    return "\n".join(out)


def render_tables(rows: list, width: int | None = None, file=None) -> str:
    """畫兩張表;回畫出來的純文字(smoke 用)。沒有 rich → 純文字(SKIP 照實印,不冒充)。"""
    Console, _ = _rich()
    if Console is None:
        txt = "[ui] 沒有 rich 套件 → 純文字表(黃:裝 rich 走安裝閘)\n" + plain_tables(rows)
        print(txt, file=file or sys.stdout)
        return txt
    buf = io.StringIO()
    if width:                                          # smoke:固定寬度 · 無色 · 寫進記憶體
        con = Console(file=buf, width=width, color_system=None, force_terminal=False)
    else:                                              # 互動:照終端機實際寬度
        con = Console(file=file) if file is not None else Console()
    w = width or con.width
    con.print(table_commands(w))
    con.print(table_health(rows, w))
    return buf.getvalue() if width else ""


def _render_one(table, width: int) -> str:
    Console, _ = _rich()
    buf = io.StringIO()
    Console(file=buf, width=width, color_system=None, force_terminal=False).print(table)
    return buf.getvalue()


def column_stream(txt: str, col: int) -> str:
    """把一欄由上往下接起來(折行的長字會接回一整串):表身每行以 │ 切格,取第 col 格。"""
    parts = []
    for ln in txt.splitlines():
        cells = ln.split("│")
        if len(cells) > col + 1:
            parts.append(cells[col + 1])
    return re.sub(r"\s+", "", "".join(parts))


def smoke_render(rows: list, widths=(56, 90, 140, 200)) -> list:
    """每個寬度一筆:(寬, 沒截字, 短令全在, 項目全在)。沒有 rich → 純文字表照比。"""
    out = []
    for w in widths:
        if _rich()[0] is None:
            txt = plain_tables(rows)
            out.append((w, "…" not in txt, all(c["name"] in txt for c in CMD_HOME.COMMANDS), all(r["name"] in txt for r in rows)))
            continue
        t1, t2 = _render_one(table_commands(w), w), _render_one(table_health(rows, w), w)
        s1, s2 = column_stream(t1, 0), column_stream(t2, 1)
        names = all(re.sub(r"\s+", "", c["name"]) in s1 for c in CMD_HOME.COMMANDS)
        items = all(re.sub(r"\s+", "", r["name"]) in s2 for r in rows)
        out.append((w, "…" not in t1 + t2, names, items))
    return out


# ---------------------------------------------------------------- 中文選擇題(每項都轉呼叫既有短令)
def _family_tail(via: Path, folder: str, family: str) -> str:
    hits = sorted((via / folder).glob(family + "_v*.py"), key=_vnum)
    return str(hits[-1]) if hits else family


def build_menu(via: Path) -> list:
    """(字母, 標題, [(字母, 標題, 動作)]);動作 = 短令清單 | "@內部" | ("GRAY", 理由)。"""
    rg = _family_tail(via, "docs/handoff/ai", "VIA_ReworkGuard")
    cs = _family_tail(via, "docs/handoff/ai", "VIA_ChangeSync")
    return [
        ("A", "開機第一步:只驗環境與工具有沒有衝突(其他不做)", [
            ("A", "環境醫生(衝突 · 遺漏 · 加速器 · 工具)", ["via-doctor"]),
            ("B", "加速器覆蓋率(執行時 × 語法樹)", ["via-cover"]),
            ("C", "環境名稱 × 實際直譯器一致性", ["via-env-check"]),
            ("D", "上面三項依序全跑", "@seq:A,B,C")]),
        ("B", "起全套省 Token 引擎與三道背景流程", [
            ("A", "起三道(先降壓 → 三道 → 就緒摘要)", ["via-start"]),
            ("B", "看三道狀態", ["via-start", "status"]),
            ("C", "全景檢查(三道並行 · 出 HTML 報告)", "@check"),
            ("D", "產生並開啟本主控台的 HTML 儀表板", "@html")]),
        ("C", "VRN 實測 · 除錯 · 頁面(走 VRN 自己的入口)", [
            ("A", "VRN 健康", ["via-vrn", "health"]),
            ("B", "VRN 實測(test)", ["via-vrn", "test"]),
            ("C", "擷取「測試項目」夾(extract)", ["via-vrn", "extract"]),
            ("D", "更新並開 VRN 頁(page)", ["via-vrn", "page"]),
            ("E", "VRN 收尾檢查(closeout)", ["via-vrn", "closeout"]),
            ("F", "pytest 蒸餾測試", ("GRAY", "VRN 倉內沒有 pytest 測試;用 B(VRN 自己的 test)"))]),
        ("D", "VDF 快測 · 驗證 · 收尾(走 VDF 自己的入口)", [
            ("A", "VDF 健康", ["via-vdf", "health"]),
            ("B", "VDF 實測(test)", ["via-vdf", "test"]),
            ("C", "Parquet 狀態", ["via-vdf", "parquet", "status"]),
            ("D", "庫與輸出對齊(datamatrix)", ["via-vdf", "datamatrix"]),
            ("E", "VDF 收尾檢查(closeout)", ["via-vdf", "closeout"]),
            ("F", "短週期快測(近 10~20 交易日)", ("GRAY", "VDF 管理器沒有這個動詞 → 交 VDF 自己加(VCGC 不代補)"))]),
        ("E", "GitHub 同步 · 重工守門 · 改動連動", [
            ("A", "本機分支 vs origin/main(fetch 後比對,只讀)", "@git"),
            ("B", "重工守門(含開著的 PR)", ["via-py", rg, "check", "--fetch-prs"]),
            ("C", "改動連動檢查", ["via-py", cs, "check"]),
            ("D", "修 CI 失敗", ("GRAY", "交 AI 線(Claude Code)處理;主控台不自動改程式碼"))]),
        ("F", "備份與穩定快照", [
            ("A", "備份狀態檢查(唯讀)", ["via-bak", "check"]),
            ("B", "增量備份 + Graphify / OmniRoute / agency-mem 快照", ["via-bak"])]),
        ("S", "今日關機排程(只限 Windows 主機)", "@shutdown"),
        ("P", "個人化長期設定", "@prefs"),
        ("H", "HTML 儀表板(產生並開啟)", "@html"),
        ("Z", "回一般 PowerShell 指令模式", "@shell"),
        ("Q", "離開", "@quit"),
    ]


CONFIRM = {"via-bak"}


def _ask(ask: Callable, prompt: str) -> str:
    try:
        return (ask(prompt) or "").strip().upper()
    except (EOFError, KeyboardInterrupt):
        return "Q"


def run_action(action, ask, dispatch, log, via: Path, ctx: dict) -> int:
    if isinstance(action, tuple) and action[0] == "GRAY":
        log("  [灰] %s" % action[1])
        return 2
    if isinstance(action, list):
        if action[0] in CONFIRM and _ask(ask, "  這一步會寫備份檔,確定執行?(Y/N) ") != "Y":
            log("  已取消")
            return 0
        t0 = time.time()
        log("  ▶ %s" % " ".join(action))
        try:
            rc = dispatch(action[0], action[1:])
        except SystemExit as ex:
            rc = ex.code if isinstance(ex.code, int) else 1
        log("  ◀ rc %s · %.1f 秒 · %s" % (rc, time.time() - t0, ZH.get(PRIOR._lamp(rc), "")))
        return rc
    return ctx["internal"](action)


def cmd_ui(args: list, ask: Callable = input, dispatch: Callable | None = None, log: Callable = print, via: Path | None = None,
           now: Callable = datetime.now, is_windows: bool | None = None, run=subprocess.run, probes: list | None = None,
           opener=None) -> int:
    via = Path(via or via_root())
    dispatch = dispatch or CMD_HOME.dispatch
    if "--smoke-render" in args:
        rows = probes if probes is not None else probe_all(via)
        res = smoke_render(rows)
        for w, nocut, names, items in res:
            log("  [%s] 寬 %3d · 沒截字 %s · 短令全在 %s · 項目全在 %s" % ("PASS" if nocut and names and items else "FAIL", w, nocut, names, items))
        doc = dashboard_doc(via, rows)
        page = render_dashboard(doc, via)
        ok_html = all(s in page for s in SECTIONS) and all(z in page for _, z in TABS)
        log("  [%s] HTML 儀表板:四頁籤 · 四區 · %d 列" % ("PASS" if ok_html else "FAIL", len(doc["rows"])))
        return 0 if ok_html and all(a and b and c for _, a, b, c in res) else 1
    if "--health" in args:
        rows = probes if probes is not None else probe_all(via)
        if "--json" in args:
            log(json.dumps(rows, ensure_ascii=False, indent=1))
        else:
            render_tables(rows)
        return PRIOR._rc_of(PRIOR._worst([r["lamp"] for r in rows if r["lamp"] != "GRAY"]))
    if "--html" in args:
        return cmd_html(via, open_page="--no-open" not in args, log=log, probes=probes, opener=opener)
    if args[:1] == ["profile-check"]:
        return cmd_profile_check(args[1:], via=via, log=log, run=run)
    prefs = load_prefs(via)
    menu = build_menu(via)
    win = (os.name == "nt") if is_windows is None else is_windows

    def internal(action) -> int:
        if action.startswith("@seq:"):
            sub = dict((k, a) for k, _, a in menu[0][2])
            rcs = [run_action(sub[k], ask, dispatch, log, via, ctx) for k in action[5:].split(",")]
            return max(rcs) if rcs else 0
        if action == "@check":
            return PRIOR.main(["check"])
        if action == "@html":
            return cmd_html(via, log=log, probes=probes, opener=opener)
        if action == "@git":
            return git_status(via.parent, run=run, log=log)
        if action == "@shutdown":
            return shutdown_menu(ask, log, via, prefs, now=now, is_windows=win, run=run)
        if action == "@prefs":
            return prefs_menu(ask, log, via, prefs)
        return 0

    ctx = {"internal": internal}
    rows = probes if probes is not None else boot_screen(via, prefs, log)
    if probes is not None:
        log(plain_tables(rows))
    _shutdown_reminder(prefs, now, log, win)
    while True:
        log("\n  ═══ VIA 中文選擇題主控台 · %s ═══" % TAG)
        for k, title, _ in menu:
            log("   [%s] %s" % (k, title))
        c = _ask(ask, "  請按字母 ")
        hit = next((m for m in menu if m[0] == c), None)
        if hit is None:
            log("  沒有 [%s];請按上面的字母" % c)
            continue
        k, title, sub = hit
        if sub == "@quit":
            return 0
        if sub == "@shell":
            log("  回到一般指令模式(要回來:via-ui)")
            if _ask(ask, "  記住為長期預設?開 PS 不再自動開選單(Y/N) ") == "Y":
                prefs["default_mode"] = "shell"
                save_prefs(prefs, via)
                log("  已記住:default_mode = shell(改回:via-ui → P)")
            return 0
        if isinstance(sub, str):
            internal(sub)
            continue
        while True:
            log("\n  ── [%s] %s" % (k, title))
            for sk, st, act in sub:
                gray = isinstance(act, tuple)
                log("   [%s] %s%s" % (sk, st, "(灰)" if gray else ""))
            log("   [Z] 回上一層")
            s = _ask(ask, "  請按字母 ")
            if s in ("Z", "Q"):
                break
            pick = next((x for x in sub if x[0] == s), None)
            if pick is None:
                log("  沒有 [%s]" % s)
                continue
            run_action(pick[2], ask, dispatch, log, via, ctx)


def boot_screen(via: Path, prefs: dict, log=print) -> list:
    """開機動畫:每項探測一步(進度條 · 脈衝 spinner · 每步秒數);沒有 rich / 關動畫 / 非互動 → 直接探測。"""
    Console, _ = _rich()
    if Console is None or not prefs.get("animation") or not sys.stdout.isatty():
        rows = probe_all(via)
        render_tables(rows) if Console else log(plain_tables(rows))
        return rows
    from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn, TimeElapsedColumn
    steps = [("啟動引擎", lambda: _load_startup_engine(via)), ("省 Token 工具 · ETag", lambda: probe_token(via)),
             ("其餘外掛", None)]
    out = {}
    t0 = time.time()
    with Progress(SpinnerColumn("dots"), TextColumn("[bold]{task.description}"), BarColumn(), TaskProgressColumn(),
                  TimeElapsedColumn(), transient=True) as pg:
        task = pg.add_task("開機掃描", total=len(steps))
        for name, fn in steps:
            pg.update(task, description="開機掃描 · %s" % name)
            s0 = time.time()
            out[name] = fn() if fn else probe_all(via, se=out.get("啟動引擎"), token=out.get("省 Token 工具 · ETag"))
            pg.advance(task)
            out[name + "_秒"] = round(time.time() - s0, 2)
    rows = out["其餘外掛"]
    render_tables(rows)
    log("  開機掃描 %.1f 秒(%s)" % (time.time() - t0, " · ".join("%s %ss" % (n, out[n + "_秒"]) for n, _ in steps)))
    return rows


def git_status(repo: Path, run=subprocess.run, log=print) -> int:
    def g(*a):
        cp = run(["git", "-C", str(repo), *a], capture_output=True, text=True, timeout=120)
        return cp.returncode, (cp.stdout or "").strip()
    rc, _ = g("fetch", "-q", "origin", "main")
    _, br = g("status", "-sb")
    _, ab = g("rev-list", "--left-right", "--count", "HEAD...origin/main")
    _, head = g("log", "-1", "--oneline")
    log("  fetch rc %s · %s" % (rc, (br.splitlines() or [""])[0]))
    log("  本機 HEAD %s" % head)
    if ab:
        ahead, behind = (ab.split() + ["0", "0"])[:2]
        log("  比 origin/main:領先 %s · 落後 %s%s" % (ahead, behind, " → git pull --ff-only origin main" if behind != "0" else ""))
    dirty = [ln for ln in br.splitlines()[1:] if ln.strip()]
    log("  工作樹 %s" % ("乾淨" if not dirty else "有 %d 個改動" % len(dirty)))
    return 0 if rc == 0 else 2


# ---------------------------------------------------------------- S 關機 · P 設定
def _shutdown_reminder(prefs: dict, now, log, win: bool) -> None:
    d = prefs.get("shutdown_default")
    st = prefs.get("_shutdown_today") or {}
    if win and d and st.get("date") != now().strftime("%Y-%m-%d"):
        log("  提醒:每日預設 %s 關機,今天還沒排程(按 S 設定)" % d)


def plan_shutdown(hhmm: str, now: datetime) -> int | None:
    m = HHMM.match(hhmm or "")
    if not m:
        return None
    target = now.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0)
    secs = int((target - now).total_seconds())
    return secs if secs > 0 else None


def shutdown_menu(ask, log, via: Path, prefs: dict, now=datetime.now, is_windows: bool = False, run=subprocess.run) -> int:
    if not is_windows:
        log("  [灰] 關機排程只在 Windows 主機用(這裡是 %s)" % platform.system())
        return 2
    today = now().strftime("%Y-%m-%d")
    st = prefs.get("_shutdown_today") or {}
    log("  ── [S] 今日關機  現在 %s · 今日排程 %s · 每日預設 %s" % (now().strftime("%H:%M"),
        st.get("at") if st.get("date") == today else "沒有", prefs.get("shutdown_default") or "沒有"))
    log("   [A] 設定今日關機時間(HH:MM)\n   [B] 取消今日關機\n   [C] 存成每日預設\n   [D] 清除每日預設\n   [Z] 回上一層")
    c = _ask(ask, "  請按字母 ")
    if c == "A":
        hhmm = _ask(ask, "  幾點關機(HH:MM,24 小時制)").strip()
        secs = plan_shutdown(hhmm, now())
        if secs is None:
            log("  時間不對或已經過了(今天只能排未來的時間)")
            return 2
        if _ask(ask, "  先取消舊排程,再設 %s 關機(%d 分鐘後)?(Y/N) " % (hhmm, secs // 60)) != "Y":
            log("  已取消")
            return 0
        run(["shutdown", "/a"], capture_output=True, text=True)        # 沒有排程時回 1116,照常往下
        cp = run(["shutdown", "/s", "/t", str(secs)], capture_output=True, text=True)
        if cp.returncode == 0:
            prefs["_shutdown_today"] = {"date": today, "at": hhmm}
            save_prefs(prefs, via)
        log("  shutdown /s /t %d → rc %s" % (secs, cp.returncode))
        return 0 if cp.returncode == 0 else 1
    if c == "B":
        cp = run(["shutdown", "/a"], capture_output=True, text=True)
        prefs.pop("_shutdown_today", None)
        save_prefs(prefs, via)
        log("  shutdown /a → rc %s%s" % (cp.returncode, "(本來就沒有排程)" if cp.returncode == 1116 else ""))
        return 0
    if c == "C":
        hhmm = _ask(ask, "  每日預設幾點(HH:MM)").strip()
        if not HHMM.match(hhmm):
            log("  格式要 HH:MM")
            return 2
        prefs["shutdown_default"] = hhmm
        save_prefs(prefs, via)
        log("  已存:每日預設 %s(開主控台會提醒,不會自己排)" % hhmm)
        return 0
    if c == "D":
        prefs["shutdown_default"] = ""
        save_prefs(prefs, via)
        log("  已清除每日預設")
    return 0


def prefs_menu(ask, log, via: Path, prefs: dict) -> int:
    log("  ── [P] 長期設定  預設啟動 %s · 動畫 %s · 每日關機 %s" % (prefs["default_mode"], "開" if prefs["animation"] else "關",
                                                         prefs.get("shutdown_default") or "沒有"))
    log("   [A] 開 PS 時自動開:中文選擇題(via-ui)\n   [B] 開 PS 時自動開:原本的主控台(via)\n   [C] 開 PS 不自動開任何選單\n"
        "   [D] 動畫 開 / 關\n   [Z] 回上一層")
    c = _ask(ask, "  請按字母 ")
    mode = {"A": "ui", "B": "menu", "C": "shell"}.get(c)
    if mode:
        prefs["default_mode"] = mode
    elif c == "D":
        prefs["animation"] = not prefs["animation"]
    else:
        return 0
    save_prefs(prefs, via)
    log("  已存 %s(下次開 PS 生效)" % prefs_path(via))
    return 0


# ---------------------------------------------------------------- PS 設定檔:emit 照長期設定 · 唯讀診斷
def emit_profile(py: str, hub: Path, host: str = "", interactive: str = "False", cmdline: str = "", env=None, via=None) -> str:
    """照前版產生(via-ui 已在指令冊 → 自動多一個 function);只改最後那一行自動開選單:menu = via(照舊)· ui = via-ui · shell = 不開。"""
    text = PRIOR.emit_profile(py, hub, host, interactive, cmdline, env)
    mode = load_prefs(via).get("default_mode", "menu")
    lines = text.rstrip("\n").split("\n")
    if lines and lines[-1] == "via":
        if mode == "ui":
            lines[-1] = "via-ui"
        elif mode == "shell":
            lines.pop()
    return "\n".join(lines) + "\n"


def _arg(args: list, key: str, default: str = "") -> str:
    """本版自己的取參(鏈上的 _opt 有 2 參與 3 參兩種,v0124 以後被蓋過;不靠它)。"""
    return args[args.index(key) + 1] if key in args and args.index(key) + 1 < len(args) else default


def cmd_profile(args: list) -> int:
    if "--emit" not in args:
        return PRIOR.cmd_profile(args)
    opt = _arg
    sys.stdout.write(emit_profile(opt(args, "--py", "python"), Path(__file__).resolve(), opt(args, "--host"),
                                  opt(args, "--interactive", "False"), opt(args, "--cmdline")))
    return 0


SLOW = [
    (re.compile(r"profile\s+--emit|VIA_ProfileLoader|Invoke-ViaHub", re.I), "VIA:每開一個 PS 叫一次 Python 中樞(載整條薄尾鏈)",
     "量 emit 毫秒(本檢查會量);要更快需新版 ProfileLoader 用快取(改 .ps1 不在授權內,待裁定)"),
    (re.compile(r"conda\s+(shell|init)|\(& .*conda.*hook|mamba\s+shell", re.I), "conda / mamba 初始化", "改成用到才 conda activate"),
    (re.compile(r"oh-my-posh|starship\s+init", re.I), "提示字元主題初始化", "主題檔放本機、關掉自動更新檢查"),
    (re.compile(r"^\s*Import-Module\b", re.I | re.M), "開機就載模組", "改靠 PS 自動載入(用到才載)"),
    (re.compile(r"Invoke-WebRequest|Invoke-RestMethod|\birm\b|\biwr\b|curl\s", re.I), "開機就連網", "移出設定檔"),
    (re.compile(r"Get-ChildItem[^\n]*-Recurse|\bgci\b[^\n]*-r\b", re.I), "開機就掃磁碟", "移出設定檔"),
    (re.compile(r"Update-Help|Update-Module|winget\s+upgrade", re.I), "開機就更新", "移到每日開機更新(via-boot-update)"),
]


def default_profile_paths() -> list:
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    cands = [home / "OneDrive" / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1",
             home / "Documents" / "PowerShell" / "Microsoft.PowerShell_profile.ps1"]
    return [p for p in cands if p.is_file()]


def ps_parse_errors(path: Path, run=subprocess.run, which=shutil.which) -> int | None:
    """pwsh 的 Parser::ParseFile 錯誤數;沒有 pwsh → None(SKIP = 黃,不冒充綠)。只解析、不執行。"""
    pw = which("pwsh")
    if not pw:
        return None
    lit = "'" + str(path).replace("'", "''") + "'"
    code = ("$t=$null;$e=$null;[void][System.Management.Automation.Language.Parser]::ParseFile(%s,[ref]$t,[ref]$e);"
            "Write-Output $e.Count" % lit)
    cp = run([pw, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", code], capture_output=True, text=True, timeout=120)
    m = re.search(r"^\s*(\d+)\s*$", cp.stdout or "", re.M)
    return int(m.group(1)) if cp.returncode == 0 and m else -1


def cmd_profile_check(args: list, via: Path | None = None, log=print, run=subprocess.run, which=shutil.which) -> int:
    via = Path(via or via_root())
    path = Path(_arg(args, "--path")) if "--path" in args else next(iter(default_profile_paths()), None)
    res = {"tag": TAG, "utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "where": platform.node(),
           "path": str(path) if path else None, "findings": [], "writes": 0}
    if path is None or not path.is_file():
        log("  [灰] 找不到 PS 設定檔(用 --path 指定)")
        res["lamp"] = "GRAY"
    else:
        before = path.stat().st_mtime_ns
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        for rx, what, fix in SLOW:
            for m in rx.finditer(text):
                ln = text.count("\n", 0, m.start()) + 1
                res["findings"].append({"line": ln, "what": what, "fix": fix})  # 不存原文:設定檔那一行可能帶金鑰(只留行號與類別)
        t0 = time.perf_counter()
        cp = run([sys.executable, "-X", "utf8", str(Path(__file__).resolve()), "profile", "--emit", "--host", "check"],
                 capture_output=True, text=True, timeout=300)
        res["emit_ms"] = round((time.perf_counter() - t0) * 1000)
        res["emit_rc"] = cp.returncode
        res["parse_errors"] = ps_parse_errors(path, run=run, which=which)
        tmp = via / UI_DIR / "_emit_check.ps1"
        if cp.returncode == 0:
            atomic_write(tmp, cp.stdout, keep=0)
            res["emit_parse_errors"] = ps_parse_errors(tmp, run=run, which=which)
            res["emit_has_via_ui"] = "function global:via-ui " in cp.stdout
        if "--measure" in args and which("pwsh"):
            env = dict(os.environ, VIA_NO_MENU="1")
            lit = "'" + str(path).replace("'", "''") + "'"
            mc = run([which("pwsh"), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command",
                      "(Measure-Command { . %s }).TotalMilliseconds" % lit], capture_output=True, text=True, timeout=300, env=env)
            got = re.findall(r"[\d.]+", mc.stdout or "")
            res["profile_ms"] = round(float(got[-1])) if got else None
        res["writes"] = int(path.stat().st_mtime_ns != before)
        pe, ee = res.get("parse_errors"), res.get("emit_parse_errors")
        res["lamp"] = ("RED" if res["writes"] or (pe not in (None, 0)) or (ee not in (None, 0)) or cp.returncode
                       else "YELLOW" if pe is None or ee is None or res["findings"] else "GREEN")
        log("  設定檔 %s · 唯讀(寫入 %d 次)" % (path, res["writes"]))
        log("  本中樞 profile --emit:%s 毫秒 · rc %s · via-ui 函式 %s" % (res["emit_ms"], cp.returncode, "在" if res.get("emit_has_via_ui") else "不在"))
        log("  語法(Parser):設定檔 %s · emit 產生的 %s" % ("SKIP(沒有 pwsh)" if pe is None else "%d 錯" % pe,
                                                          "SKIP(沒有 pwsh)" if ee is None else "%d 錯" % ee))
        if res.get("profile_ms") is not None:
            log("  實測載入整份設定檔 %s 毫秒" % res["profile_ms"])
        for f in res["findings"]:
            log("  第 %4d 行 · %s → %s" % (f["line"], f["what"], f["fix"]))
        if not res["findings"]:
            log("  靜態掃描沒找到常見的慢段落")
    out = via / UI_DIR / "PROFILE_CHECK_latest.json"
    atomic_write(out, json.dumps(res, ensure_ascii=False, indent=1) + "\n", keep=0)
    log("  [%s] 收據 %s" % (ZH[res["lamp"]], out))
    return PRIOR._rc_of(res["lamp"]) if res["lamp"] != "GRAY" else 2


# ---------------------------------------------------------------- HTML 儀表板(鎖定範本 · 四頁籤 · 四區 · 篩選 · 搜尋 · 一鍵複製)
def section_of(name: str) -> str:
    n = str(name)
    if re.search(r"_MDL\d|SystemManager|_Module\b|StartupEngine|CommandHub|Console", n):
        return "MODULE"
    if re.search(r"_ENG\d", n):
        return "ENGINE"
    if re.search(r"FNC|LIB|SUP_|Accel|Celeritas|Aegis|Token|Panorama|ReworkGuard|ChangeSync", n, re.I):
        return "FUNCTION-LIB"
    return "OTHERS"


def sys_of(name: str) -> str:
    n = str(name).upper()
    for s in ("VRN", "VDF", "VQG", "VAP"):
        if n.startswith(s) or "_%s_" % s in n or " %s" % s in n:
            return s
    return "VCGC"


def _read_json(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def receipt_lamp(label: str, p: Path):
    """收據燈照前版 part_receipts 的判法(Codex P2):VDF / VRN 沒有實跑證據(dry · 只寫環境燈)= 灰,紅照留;
    all 收據看 rc;檔在卻讀不了 = 紅;沒檔 = 灰。回 (燈, 收據內容, 說明)。"""
    if not p.is_file():
        return "GRAY", None, "沒有收據(沒跑過)"
    d = _read_json(p)
    if d is None:
        return "RED", None, "收據讀不了"
    lamp = PRIOR._receipt_lamp(d)
    note = ""
    if label in ("VDF 啟動", "VRN 啟動"):
        ran, why = PRIOR._executed(label, d)
        if not ran:
            note = "未驗證:" + why
            if lamp != "RED":
                lamp = "GRAY"
    elif label == "all 收據":
        lamp = PRIOR._lamp(d.get("rc"))
    return lamp, d, note


def container_cap(lamp: str, is_windows: bool) -> str:
    """容器 / 非 Windows 跑出的總燈最多黃(收尾成功只認主機實跑)。"""
    return "YELLOW" if (not is_windows and lamp == "GREEN") else lamp


def dashboard_doc(via: Path, probes: list, is_windows: bool | None = None) -> dict:
    rows = []

    def add(tab, name, lamp, status, evidence="", cmd="", section=None, sysname=None):
        rows.append({"tab": tab, "name": name, "lamp": lamp if lamp in LAMPS else "GRAY", "status": status, "evidence": evidence,
                     "cmd": cmd, "section": section or section_of(evidence or name), "sys": sysname or sys_of(evidence or name)})

    for p in probes:
        add("overview", p["name"], p["lamp"], p["status"], p.get("evidence", ""), p.get("fix", ""), p.get("section"), p.get("sys"))
    seat = _read_json(via / "supportive modules" / "registry" / "VIA_VCGC_SubsystemSeat_v0100.json") or {}
    se = _load_startup_engine(via)
    for sysname, fname in sorted((seat.get("tails") or {}).items()):
        fam = re.sub(r"_v\d+\.py$", "", str(fname))
        try:
            tail = TAIL_HOME.find_tail(fam)            # 中樞既有的家族索引(有快取),不整樹掃
        except Exception:  # noqa: BLE001
            tail = None
        c = se.compiles(tail) if (se and tail) else ("ABSENT" if not tail else "READY")
        n = len(list(tail.parent.glob(fam + "_v*.py"))) if tail else 0
        same = bool(tail and tail.name == fname)
        lamp = "RED" if c == "BROKEN" else ("GREEN" if c == "READY" and same else "YELLOW")
        add("topology", "%s 入口尾版" % sysname, lamp,
            "%s · 家族 %d 版%s" % (c, n, "" if same else " · 席位冊 %s ≠ 尾版 %s" % (fname, tail.name if tail else "—")),
            fname, "via-tok chain %s" % fam, sysname="VCGC" if sysname in ("VCGC", "CONSOLE", "NLP", "LAYOUT") else sysname)
    chk = _read_json(via / "VIA_Reports" / "vcgc" / "check" / "CHECK_latest.json")
    if chk:
        for c in chk.get("checks", []):
            add("overview", "全景檢查 · %s" % c.get("name"), c.get("lamp", "GRAY"), " · ".join((c.get("summary") or [c.get("note", "")])[-2:])[:200],
                chk.get("utc", ""), "via-ui → B → C", section="OTHERS")
    else:
        add("overview", "全景檢查", "GRAY", "還沒跑過(沒有 CHECK_latest.json)", "", "via-ui → B → C", section="OTHERS")
    reg = via / "supportive modules" / "registry"
    for fam, label in (("VIA_Requirements_SSOT", "需求冊"), ("VIA_VCGC_FunctionInventory_SSOT", "盤點冊"),
                       ("VIA_Policy_Laws_SSOT", "政策冊"), ("VIA_Numbering_SSOT", "編號冊")):
        hits = sorted(reg.glob(fam + "_v*.json"), key=_vnum)
        add("ssot", label, "GREEN" if hits and _read_json(hits[-1]) is not None else ("YELLOW" if not hits else "RED"),
            "尾版 %s" % hits[-1].name if hits else "找不到", hits[-1].name if hits else "", "via-vcgc ssot panorama", section="OTHERS")
    hand = _read_json(via / "docs" / "handoff" / "HANDOFF_latest.json") or {}
    add("ssot", "交接冊(handoff)", {"GREEN": "GREEN", "YELLOW": "YELLOW", "RED": "RED"}.get(str(hand.get("lamp")), "GRAY"),
        "lamp %s · 驗收 %s" % (hand.get("lamp"), hand.get("closeout_lamp")), "HANDOFF_latest.json", "via-vcgc handoff check",
        section="OTHERS")
    ledger = via / "docs" / "handoff" / "daily" / "VIA_SuccessLock_Ledger_v0100.jsonl"
    n_lock = 0
    if ledger.is_file():
        with ledger.open(encoding="utf-8") as fh:
            n_lock = sum(1 for ln in fh if ln.strip())
    add("ssot", "成功鎖定帳", "GREEN" if n_lock else "GRAY", "%d 列(只增不減)" % n_lock if n_lock else "沒有帳",
        ledger.name, "", section="OTHERS")
    for label, rel in PRIOR.RECEIPTS.items():
        lamp, d, note = receipt_lamp(label, via / "VIA_Reports" / rel)
        add("ssot", "收據 · %s" % label, lamp, note or (d or {}).get("utc") or (d or {}).get("ts") or "", rel,
            {"VDF 啟動": "via-vdf", "VRN 啟動": "via-vrn"}.get(label, "via-all --plan"), section="OTHERS",
            sysname=label.split()[0] if label.split()[0] in ("VDF", "VRN") else "VCGC")
    for r in [r for r in rows if r["lamp"] in ("RED", "YELLOW")]:
        rows.append(dict(r, tab="errors"))
    lamps = [r["lamp"] for r in rows if r["tab"] != "errors" and r["lamp"] != "GRAY"]
    green = sum(1 for x in lamps if x == "GREEN")
    worst = PRIOR._worst(lamps) if lamps else "GRAY"
    win = (os.name == "nt") if is_windows is None else is_windows
    where = "主機 " + platform.node() if win else "容器 / 非 Windows(%s)" % platform.node()
    return {"tag": TAG, "utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "where": where,
            "lamp": container_cap(worst, win), "lamp_raw": worst,
            "green": green, "total": len(lamps), "rows": rows}


def render_dashboard(doc: dict, via: Path | None = None) -> str:
    e = html.escape
    css, book = PRIOR.locked_css(via)
    var = {"GREEN": "--lamp-green", "YELLOW": "--lamp-yellow", "RED": "--lamp-red", "GRAY": "--lamp-gray"}

    def dot(lamp):
        return '<span class="lamp l-%s" style="background:var(%s)" title="%s"></span>' % (lamp.lower(), var[lamp], ZH[lamp])

    panes = []
    for key, _zh in TABS:
        mine = [r for r in doc["rows"] if r["tab"] == key]
        secs = []
        for s in SECTIONS:
            rs = [r for r in mine if r["section"] == s]
            body = "".join(
                '<tr data-lamp="%s" data-sys="%s"><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (
                    r["lamp"], e(r["sys"]), dot(r["lamp"]), e(r["name"]), e(str(r["status"])), e(str(r["evidence"])),
                    ('<button class="chip copy" data-cmd="%s">%s</button>' % (e(r["cmd"], quote=True), e(r["cmd"]))) if r["cmd"] else "—")
                for r in rs) or '<tr class="empty"><td colspan="5">—</td></tr>'
            secs.append('<h3>%s <small>%d</small></h3><div class="tw"><table><thead><tr><th>燈</th><th>項目</th><th>狀態</th>'
                        '<th>證據</th><th>指令(點一下複製)</th></tr></thead><tbody>%s</tbody></table></div>' % (s, len(rs), body))
        panes.append('<section class="pane%s" id="p-%s">%s</section>' % (" on" if key == "overview" else "", key, "".join(secs)))
    pct = round(100 * doc["green"] / doc["total"]) if doc["total"] else 0
    page = """<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VIA 主控台儀表板</title><style>
@@DESIGN@@
/* 版面(只排版;顏色 · 字型 · 字級全取鎖定範本 token;動畫只動透明度 / 位移) */
body{margin:0;padding:16px max(16px,env(safe-area-inset-left));font-size:var(--fs);line-height:var(--lh)}
h1{font-size:var(--fs-title);margin:0 0 4px}h3{font-size:var(--fs-h);margin:14px 0 6px}h3 small{color:var(--dim);font-weight:400}
.meta{color:var(--dim);font-family:var(--mono);font-size:var(--fs-note)}
.bar{height:6px;background:var(--soft);border-radius:var(--radius);overflow:hidden;margin:10px 0 4px}
.bar i{display:block;height:100%;width:0;background:var(--lamp-green);transition:width .9s cubic-bezier(.16,1,.3,1)}
.tabs{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0 6px}.tabs button{padding:6px 10px;border:1px solid transparent;border-radius:var(--radius);cursor:pointer}
.tools{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:6px 0}.tools .btn{padding:4px 10px;cursor:pointer}
.tools input{flex:1 1 180px;min-width:0;padding:5px 8px;border:1px solid var(--line);border-radius:var(--radius);font:inherit;background:var(--panel);color:var(--txt)}
.pane{display:none;animation:viaDown .25s ease}.pane.on{display:block}
.tw{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:var(--radius)}
table{border-collapse:collapse;width:100%;table-layout:auto;font-size:var(--fs)}
th,td{padding:var(--pad) 8px;border-bottom:1px solid var(--hair);text-align:left;vertical-align:top;word-wrap:break-word;overflow-wrap:anywhere}
td:first-child,th:first-child{width:1%;white-space:nowrap}
.lamp{display:inline-block;width:11px;height:11px;border-radius:50%;vertical-align:middle}
.l-red{animation:viaBlink 1.6s ease-in-out infinite}@keyframes viaBlink{50%{opacity:.35}}
.chip.copy{font-family:var(--mono);font-size:var(--fs-note);padding:2px 6px;cursor:pointer;text-align:left;overflow-wrap:anywhere}
#toast{position:fixed;right:16px;bottom:16px;padding:8px 12px;background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);opacity:0;transition:opacity .2s}
#toast.on{opacity:1}tr.hide{display:none}
@media (prefers-reduced-motion:reduce){.l-red,.pane{animation:none}.bar i{transition:none}}
</style></head><body>
<h1>@@LAMP@@ VIA 主控台儀表板</h1><div class="meta">@@TAG@@ · @@UTC@@ · 總燈 @@ZH@@ · 跑在:@@WHERE@@ · @@UITOK@@</div>
<div class="bar"><i id="bar" data-pct="@@PCT@@"></i></div><div class="meta" id="pct">綠 @@GREEN@@ / @@TOTAL@@(灰不計)· @@PCT@@%</div>
<div class="tabs">@@TABS@@</div>
<div class="tools"><button class="btn pri" data-f="all">全部</button><button class="btn" data-f="ry">只看紅黃</button>
<button class="btn" data-f="VRN">VRN</button><button class="btn" data-f="VDF">VDF</button><button class="btn" data-f="VCGC">VCGC</button>
<input id="q" type="search" placeholder="搜尋項目 · 狀態 · 指令" aria-label="搜尋"></div>
@@PANES@@
<div id="toast" role="status">已複製</div>
<script>
(function(){var f="all";function apply(){var q=(document.getElementById("q").value||"").toLowerCase();
document.querySelectorAll("tbody tr[data-lamp]").forEach(function(tr){var ok=(f==="all")||(f==="ry"?/RED|YELLOW/.test(tr.dataset.lamp):tr.dataset.sys===f);
if(ok&&q){ok=tr.textContent.toLowerCase().indexOf(q)>=0}tr.classList.toggle("hide",!ok)})}
document.querySelectorAll(".tabs button").forEach(function(b){b.onclick=function(){document.querySelectorAll(".tabs button").forEach(function(x){x.classList.toggle("on",x===b)});
document.querySelectorAll(".pane").forEach(function(p){p.classList.toggle("on",p.id==="p-"+b.dataset.t)})}});
document.querySelectorAll(".tools .btn").forEach(function(b){b.onclick=function(){f=b.dataset.f;document.querySelectorAll(".tools .btn").forEach(function(x){x.classList.toggle("pri",x===b)});apply()}});
document.getElementById("q").oninput=apply;
function toast(t){var el=document.getElementById("toast");el.textContent=t;el.classList.add("on");setTimeout(function(){el.classList.remove("on")},1400)}
document.querySelectorAll(".copy").forEach(function(b){b.onclick=function(){var c=b.dataset.cmd;
if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(c).then(function(){toast("已複製:"+c)},function(){fb(c)})}else{fb(c)}}});
function fb(c){var t=document.createElement("textarea");t.value=c;document.body.appendChild(t);t.select();try{document.execCommand("copy");toast("已複製:"+c)}catch(e){toast("請手動複製")}t.remove()}
requestAnimationFrame(function(){var b=document.getElementById("bar");b.style.width=b.dataset.pct+"%"})})();
</script></body></html>"""
    tabs = "".join('<button class="%s" data-t="%s">%s</button>' % ("on" if k == "overview" else "", k, z) for k, z in TABS)
    vals = {"DESIGN": css.replace("</", "<\\/"), "UITOK": e("UI_TOKENS=%s" % (book or "灰(鎖定範本載不到)")), "LAMP": dot(doc["lamp"]),
            "TAG": e(doc["tag"]), "UTC": e(doc["utc"]), "ZH": ZH[doc["lamp"]], "WHERE": e(doc["where"]), "PCT": str(pct),
            "GREEN": str(doc["green"]), "TOTAL": str(doc["total"]), "TABS": tabs, "PANES": "".join(panes)}
    for k, v in vals.items():
        page = page.replace("@@%s@@" % k, v)
    return page


def cmd_html(via: Path, open_page: bool = True, log=print, probes: list | None = None, opener=None) -> int:
    rows = probes if probes is not None else probe_all(via)
    doc = dashboard_doc(via, rows)
    page = render_dashboard(doc, via)
    out = via / UI_DIR / "VCGC_UI_Console_latest.html"
    atomic_write(out, page, keep=0)
    atomic_write(out.with_suffix(".json"), json.dumps(doc, ensure_ascii=False, indent=1) + "\n", keep=0)
    log("  [%s] 儀表板 %s(綠 %d / %d · %d 列)" % (ZH[doc["lamp"]], out, doc["green"], doc["total"], len(doc["rows"])))
    if open_page:
        try:
            (opener or (lambda p: os.startfile(str(p)) if os.name == "nt" else None))(out)  # noqa: S606 — 只開本機報告頁
        except Exception:  # noqa: BLE001
            log("  (開不了頁,請手動開上面的路徑)")
    return PRIOR._rc_of(doc["lamp"]) if doc["lamp"] != "GRAY" else 2


# ---------------------------------------------------------------- 接線
def hub_route(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["profile"]:
        return cmd_profile(a[1:])
    if a[:1] == ["ui"]:
        rc = PRIOR.accel_gate(a)
        return rc if rc is not None else cmd_ui(a[1:])
    return _HUB_ROUTE_PREV(a)


def install() -> None:
    CMD_HOME.main = hub_route
    for k, v in NEW_CMDS.items():
        if k not in CMD_HOME.CMD:
            CMD_HOME.COMMANDS.append(dict(v))
            CMD_HOME.CMD[k] = CMD_HOME.COMMANDS[-1]


install()


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["profile"]:                  # 開 PS 每次都叫:不經閘、不印 [accel] 行(stdout 是 PS 程式碼)
        return cmd_profile(a[1:])
    if a[:1] == ["ui"]:
        ident = PRIOR.accel_identity()
        print(PRIOR._accel_line(ident), file=sys.stderr, flush=True)
        rc = PRIOR.accel_gate(a, ident)
        return rc if rc is not None else cmd_ui(a[1:])
    return PRIOR.main(a)


def _dry_receipts_gray(via: Path) -> bool:
    """自測用:暫存夾造 VDF / VRN 的 dry 綠收據 + 一份讀不了的,收據燈要是 灰 / 灰 / 紅。"""
    rep = via / "VIA_Reports"
    vdf, vrn = rep / PRIOR.RECEIPTS["VDF 啟動"], rep / PRIOR.RECEIPTS["VRN 啟動"]
    for f in (vdf, vrn):
        f.parent.mkdir(parents=True, exist_ok=True)
    vdf.write_text(json.dumps({"lamp": "GREEN", "rc": 0, "dry": True, "flows": []}), encoding="utf-8")
    vrn.write_text(json.dumps({"lamp": "GREEN", "rc": 0, "args": {"dry": True}, "run": {"jobs": []}}), encoding="utf-8")
    a, b = receipt_lamp("VDF 啟動", vdf)[0], receipt_lamp("VRN 啟動", vrn)[0]
    vrn.write_text("{bad", encoding="utf-8")
    c = receipt_lamp("VRN 啟動", vrn)[0]
    for f in (vdf, vrn):
        f.unlink()
    return (a, b, c) == ("GRAY", "GRAY", "RED")


def selftest() -> int:
    import contextlib
    import tempfile
    ok = fail = skip = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok, fail = (ok + 1, fail) if cond else (ok, fail + 1)
        print("  [%s] %s%s" % ("PASS" if cond else "FAIL", name, "" if cond else "  ← %s" % (note,)))

    chk("① 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0133", TAG.endswith("v0134") and PRIOR_PATH.stem.endswith("v0133"), PRIOR_PATH.name)
    chk("③ via-ui 進指令冊 · target ui · 經 dispatch 走得到本版 hub_route", "via-ui" in CMD_HOME.CMD and
        CMD_HOME.CMD["via-ui"]["target"] == ["ui"] and CMD_HOME.main is hub_route)
    with tempfile.TemporaryDirectory() as td:
        via = Path(td) / "VIA"
        (via / "supportive modules").mkdir(parents=True)
        p = prefs_path(via)
        for i in range(8):
            save_prefs(dict(PREFS_DEFAULT, animation=bool(i % 2)), via)
        baks = list(p.parent.glob(p.name + ".*.sdd_bak"))
        chk("④ 原子寫入:8 次後 JSON 可讀 · .sdd_bak 只留 5 份 · 沒有殘留 .sdd_tmp",
            json.loads(p.read_text(encoding="utf-8"))["animation"] is True and len(baks) == 5
            and not list(p.parent.glob("*.sdd_tmp")), (len(baks),))
        p.write_text("{壞掉", encoding="utf-8")
        chk("⑤ 設定檔壞掉 → 用預設值、不當掉", load_prefs(via)["default_mode"] == "menu")
        hub = Path(__file__).resolve()
        outs = {}
        for mode in ("menu", "ui", "shell"):
            save_prefs(dict(PREFS_DEFAULT, default_mode=mode), via)
            outs[mode] = emit_profile("python", hub, "ConsoleHost", "True", "pwsh", env={}, via=via).rstrip("\n").split("\n")
        chk("⑥ profile --emit:via-ui 函式在 · 自動開:menu = via · ui = via-ui · shell = 不開",
            "function global:via-ui { Invoke-ViaHub x 'via-ui' @args }" in outs["menu"] and outs["menu"][-1] == "via"
            and outs["ui"][-1] == "via-ui" and outs["shell"][-1].startswith(("function", "if ")), [o[-1] for o in outs.values()])
        ep = via / "emit.ps1"
        ep.write_text("\n".join(outs["ui"]) + "\n", encoding="utf-8")
        pe = ps_parse_errors(ep)
        if pe is None:
            skip += 1
            print("  [SKIP] ⑦ emit 產生的 PS 語法(Parser::ParseFile)· 沒有 pwsh → 黃,主機上 via-ui profile-check 會驗")
        else:
            chk("⑦ emit 產生的 PS 語法 0 錯(Parser::ParseFile)", pe == 0, pe)
        calls, logs = [], []
        fake_probe = [{"key": "accel", "name": "加速器(執行時)", "lamp": "GREEN", "status": "已載入", "evidence": "", "fix": "via-cover",
                       "section": "FUNCTION-LIB", "sys": "VCGC"}]
        seq = iter(["A", "D", "Z", "D", "F", "Z", "Q"])
        rc = cmd_ui([], ask=lambda _p: next(seq), dispatch=lambda n, a: calls.append([n, *a]) or 0, log=logs.append, via=via,
                    probes=fake_probe, is_windows=False)
        chk("⑧ 選單 A → D:依序轉呼叫 via-doctor · via-cover · via-env-check(不另寫一套)",
            rc == 0 and calls == [["via-doctor"], ["via-cover"], ["via-env-check"]], calls)
        chk("⑨ 系統沒有的動詞亮灰、不呼叫(VDF 短週期快測)", any("[灰] VDF 管理器沒有這個動詞" in x for x in logs) and len(calls) == 3)
        calls.clear()
        seq = iter(["F", "B", "N", "Z", "Q"])
        cmd_ui([], ask=lambda _p: next(seq), dispatch=lambda n, a: calls.append([n, *a]) or 0, log=logs.append, via=via,
               probes=fake_probe, is_windows=False)
        chk("⑩ 會寫檔的備份要按 Y 才跑(按 N = 不呼叫)", calls == [])
        ran = []
        fake_run = lambda cmd, **k: ran.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", "")  # noqa: E731
        t22 = datetime(2026, 12, 5, 22, 0, 0)
        save_prefs(dict(PREFS_DEFAULT), via)
        pr = load_prefs(via)
        logs.clear()
        r_nonwin = shutdown_menu(lambda _p: "A", logs.append, via, pr, now=lambda: t22, is_windows=False, run=fake_run)
        seq = iter(["A", "23:30", "Y"])
        r_set = shutdown_menu(lambda _p: next(seq), logs.append, via, pr, now=lambda: t22, is_windows=True, run=fake_run)
        seq = iter(["A", "21:00"])
        r_past = shutdown_menu(lambda _p: next(seq), logs.append, via, pr, now=lambda: t22, is_windows=True, run=fake_run)
        seq = iter(["A", "9點"])
        r_bad = shutdown_menu(lambda _p: next(seq), logs.append, via, pr, now=lambda: t22, is_windows=True, run=fake_run)
        chk("⑪ 關機:非 Windows 拒絕 · 23:30 先 /a 再 /s /t 5400 · 過去時間 / 錯格式拒絕 · 狀態存進設定",
            r_nonwin == 2 and ran == [["shutdown", "/a"], ["shutdown", "/s", "/t", "5400"]] and r_set == 0 and r_past == 2 and r_bad == 2
            and load_prefs(via)["_shutdown_today"] == {"date": "2026-12-05", "at": "23:30"}, (ran, r_set, r_past, r_bad))
        seq = iter(["Z", "Y"])
        cmd_ui([], ask=lambda _p: next(seq), dispatch=lambda n, a: 0, log=logs.append, via=via, probes=fake_probe, is_windows=False)
        chk("⑫ Z 回一般模式並記住 → default_mode = shell", load_prefs(via)["default_mode"] == "shell")
        rows = [dict(fake_probe[0], name="很長的項目名稱" * 6, status="狀態說明" * 12, fix="via-ui --html --no-open " * 3)] + [
            {"key": k, "name": n, "lamp": l, "status": s, "evidence": "", "fix": "", "section": "OTHERS", "sys": "VCGC"}
            for k, n, l, s in (("g", "Graphify 圖譜(本機 AST)", "YELLOW", "還沒建"), ("o", "OmniRoute(只探測 · 裁定 11)", "YELLOW", "OFFLINE"),
                               ("s", "Serena MCP", "GRAY", "採用前不接"))]
        res = smoke_render(rows)
        if _rich()[0] is None:
            skip += 1
            print("  [SKIP] ⑬ Rich 兩表 · 沒有 rich → 黃")
        else:
            chk("⑬ Rich 兩表在 56 / 90 / 140 / 200 欄寬:沒截字 · 短令全在 · 項目全在", all(a and b and c for _, a, b, c in res), res)
        se = type("SE", (), {"compiles": staticmethod(lambda p: "READY"), "graph_status": staticmethod(lambda r: {"status": "ABSENT"}),
                             "omniroute_probe": staticmethod(lambda timeout=1.5: {"status": "OFFLINE", "url": "x"}),
                             "work_dir": staticmethod(lambda: Path(td) / "nowhere")})
        pr_rows = probe_all(via, se=se, token={"lamp": "GREEN", "status": "ok"}, which=lambda _n: None)
        lam = {r["key"]: r["lamp"] for r in pr_rows}
        chk("⑭ 零假綠:圖沒建 / OmniRoute 沒起 / 遠端沒收據 / uv 沒裝 = 黃 · 沒採用 = 灰",
            lam["graphify"] == lam["omniroute"] == lam["remote"] == lam["uv"] == "YELLOW" and lam["serena"] == lam["agentmem"] == "GRAY", lam)
        doc = dashboard_doc(via, rows)
        page = render_dashboard(doc, via)
        layout = page.split("/* 版面", 1)[1].split("</style>", 1)[0] if "/* 版面" in page else ""
        chk("⑮ HTML:四頁籤 · 四區 · 篩選 · 搜尋 · 複製鈕 · table-layout:auto · 折行 · 版面區沒有自編色碼",
            all(z in page for _, z in TABS) and all(s in page for s in SECTIONS) and 'data-f="ry"' in page and 'id="q"' in page
            and 'class="chip copy" data-cmd="via-ui --html --no-open' in page and "table-layout:auto" in page and "overflow-wrap:anywhere" in page
            and not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", layout), re.findall(r"#[0-9a-fA-F]{3,8}\b", layout)[:3])
        chk("⑯ 錯誤頁籤只收紅黃 · 灰不算進百分比 · 容器總燈最多黃 · dry 收據 = 灰", all(r["lamp"] in ("RED", "YELLOW") for r in doc["rows"] if r["tab"] == "errors")
            and doc["total"] == len([r for r in doc["rows"] if r["tab"] != "errors" and r["lamp"] != "GRAY"])
            and container_cap("GREEN", False) == "YELLOW" and container_cap("GREEN", True) == "GREEN"
            and container_cap("RED", False) == "RED"
            and dashboard_doc(via, rows, is_windows=False)["lamp"] == container_cap(doc["lamp_raw"], False) != "GREEN"
            and _dry_receipts_gray(via))
        prof = Path(td) / "prof.ps1"
        prof.write_text("Import-Module posh-git\n(& conda.exe shell.powershell hook) | Out-String | iex\n"
                        "& 'python' -X utf8 'hub.py' profile --emit --py python | Out-String | iex\n"
                        "Invoke-RestMethod https://example.invalid -Headers @{Authorization='Bearer SELFTEST_FAKE_TOKEN'}\n",
                        encoding="utf-8")
        h0 = prof.read_bytes()
        out_logs = []
        fake = lambda cmd, **k: subprocess.CompletedProcess(cmd, 0, "function global:via-ui { x }\n", "")  # noqa: E731
        rcp = cmd_profile_check(["--path", str(prof)], via=via, log=out_logs.append, run=fake, which=lambda _n: None)
        got = json.loads((via / UI_DIR / "PROFILE_CHECK_latest.json").read_text(encoding="utf-8"))
        whats = {f["what"] for f in got["findings"]}
        raw = (via / UI_DIR / "PROFILE_CHECK_latest.json").read_text(encoding="utf-8") + "\n".join(map(str, out_logs))
        chk("⑰ profile-check:找到 Import-Module · conda · VIA emit · 連網四段 · 收據與畫面不帶原文(金鑰不落檔)· 設定檔一個位元都沒動 · 沒有 pwsh = 黃",
            prof.read_bytes() == h0 and got["writes"] == 0 and len(whats) == 4 and got["lamp"] == "YELLOW" and rcp == 2
            and "SELFTEST_FAKE_TOKEN" not in raw and all("text" not in f for f in got["findings"]), (whats, got["lamp"]))
    with contextlib.redirect_stdout(io.StringIO()) as pout:
        prc = PRIOR.selftest()
    chk("⑱ 直接前版 v0133 自測單獨跑過(裁定甲)", prc == 0, pout.getvalue().strip().splitlines()[-1:] if pout.getvalue() else prc)
    # 判決字放在數字前:交接標記「[計] <TAG> 自測 PASS」不隨選配檢查(rich · pwsh)多寡改變
    print("[計] %s 自測 %s · %d/%d%s" % (TAG, "PASS" if not fail else "FAIL", ok, ok + fail, " · SKIP %d(黃)" % skip if skip else ""))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
