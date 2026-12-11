#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_VCGCToolBoard v0104 — 薄尾(v0100–v0103 一字不動):gate = 開發唯一入口的引導 · 流程圖 · 工具交互連結 · 可新增工具

操作員 2026-12-11:「用開發唯一入口流程引導使用工具 流程圖 workflow 工具可新增 plotly dashboard seaborn」
  「全部裝進取工具註冊功能寫齊交互連 節省 token 最大 帶品質還提升」。
正本是冊 `VCGC_DevEntryGate_SSOT` 尾版(supportive modules/registry):steps = CLAUDE.md §1 的 ①–⑤;tools = 「要做什麼 → 用哪個工具」
每列帶 kw(引導用字)· cmd · not(不要做的)· links(交互連結:做完這個通常接哪幾個)· fam(省 Token 工具鎖冊的家;有就以鎖冊為準)。
動詞(全部只讀,只有 gate add --apply 寫一本新冊版;零網路):
  gate guide "<要做什麼>"   印 ①–⑤ 一行版 + 最合的 1–3 個工具(指令 · 不要做的 · 接下來);都不合 → 缺口行範本(⑤)
  gate check               每列一燈:file = path 找得到 · shortcmd = VCGC_CommandHub 家族(薄尾鏈)有這個 via- 名 · mcp = 倉根 .mcp.json 有登 · external = 灰
  gate map [--png] [--open] [--cdn] [--no-write]
                           VIA_Reports/vcgc/GATEMAP_latest.{html,json,mmd}:Plotly ① 入口流程圖(入口 → ①–④ → 類別 → 工具,線色 = 燈)
                           ② 交互連結圖(工具 → 接下來的工具)③ 類別 × 燈矩陣 + 步驟卡 + 工具卡(可點的交互連結、複製指令)+ 頁內引導框;
                           --png 另出 seaborn GATEMAP_gap.png(並嵌進頁面);Plotly 不在 → --cdn 改用 cdnjs 的 plotly.js,再不行就純表格(內容不缺)。
  gate add --task … --tool … --cmd … [--cat …] [--kw a,b] [--kind file|shortcmd|mcp|external] [--path glob] [--fam 家] [--links T01,T05] [--apply]
                           新增一個工具 → 冊出下一個版號(前版一字不動);沒 --apply = 乾跑只印新列
gate map 頁的色 · 字 · 字級全取鎖:主題 = VIA_VisualSpecLock 尾版 theme_css(),燈 = VIA_UI_FormatLock 尾版 lamp_css;本檔骨架只用 var(--vl-…)(Codex #910 P1)。其餘動詞(run · vrnvdf · map)照 v0103。
用法:gate guide|check|map|add … · 其餘照 v0103 · --selftest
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

import base64
import glob as _glob
import html
import importlib.util
import json
import math
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve()
STEM = "VIA_VCGCToolBoard"
TAG = "VIA_VCGCToolBoard v0104"
VERBS = ("run", "vrnvdf", "map", "gate", "--selftest")
GATE_STEM = "VCGC_DevEntryGate_SSOT"
LAMPS = ("GREEN", "YELLOW", "RED", "GRAY")
LVAR = {"GREEN": "g", "YELLOW": "y", "RED": "r", "GRAY": "n"}
PLOTLY_CDN = "https://cdnjs.cloudflare.com/ajax/libs/plotly.js/2.35.2/plotly.min.js"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_v0104", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0103
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
VIA = PRIOR.VIA


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# 視覺(Codex #910 P1):入口頁的色 · 字 · 字級全取鎖 —— 主題 = VIA_VisualSpecLock 尾版 theme_css();
# 燈 = VIA_UI_FormatLock 尾版 lamp_css;本檔只加版面骨架,骨架裡只准 var(--…),不寫色碼、字體名、字級 px。
STRUCT_CSS = """*{box-sizing:border-box}
body{margin:0;background:var(--vl-bg);color:var(--vl-ink);font-family:var(--vl-font-cjk);font-size:var(--vl-size-base);line-height:1.45}
header{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:8px 16px;background:var(--vl-white);border-bottom:1px solid var(--vl-border)}
header h1{margin:0;font-size:var(--vl-size-title);color:var(--vl-title);font-weight:600}header .meta{margin-left:auto;color:var(--vl-muted);font-size:var(--vl-size-label)}
main{max-width:1400px;margin:0 auto;padding:10px 16px 24px}
h2{margin:14px 0 6px;font-size:var(--vl-size-primary);color:var(--vl-title)}
.strip{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:8px;margin:8px 0 12px}
.cats{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:8px}
.tile{min-width:0;padding:7px 9px;background:var(--vl-white);border:1px solid var(--vl-border);border-radius:6px}
.tile .t{margin:2px 0;font-family:var(--vl-font-mono);font-size:var(--vl-size-primary);font-weight:600}
.tile strong{font-size:var(--vl-size-primary);color:var(--vl-title)}
.s{color:var(--vl-muted);font-size:var(--vl-size-label);overflow-wrap:anywhere}.lt{font-size:var(--vl-size-status);font-weight:600;color:var(--vl-muted)}
.cnt{margin:3px 0}code{padding:0 3px;border-radius:3px;background:var(--vl-row);font-family:var(--vl-font-mono);font-size:var(--vl-size-numeric);overflow-wrap:anywhere}
a{color:var(--vl-success-ink)}input,button{font-family:inherit;font-size:var(--vl-size-base)}
@media(max-width:700px){.strip{grid-template-columns:1fr 1fr}.cats{grid-template-columns:1fr}}
"""
_THEME: dict = {}


def theme() -> dict:
    """回 {'vars', 'theme_css', 'lamp_css', 'src'};鎖找不到照實寫在 src(頁面退回瀏覽器預設,不自己補色)。"""
    if _THEME:
        return _THEME
    t = {"vars": {}, "theme_css": "", "lamp_css": "", "src": []}
    tails = sorted(HERE.parent.glob("VIA_VisualSpecLock_v*.py"), key=_vnum)
    if tails:
        try:
            spec = importlib.util.spec_from_file_location("VIA_VisualSpecLock_for_v0104", tails[-1])
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            t["vars"], t["theme_css"] = m.theme_vars() or {}, m.theme_css() or ""
            t["src"].append("視覺鎖 " + tails[-1].name)
        except Exception as ex:  # noqa: BLE001
            t["src"].append(f"視覺鎖載不到({type(ex).__name__})")
    else:
        t["src"].append("視覺鎖不在")
    books = sorted((VIA / "supportive modules" / "registry").glob("VIA_UI_FormatLock_v*.json"), key=_vnum)
    if books:
        try:
            t["lamp_css"] = json.loads(books[-1].read_text(encoding="utf-8")).get("lamp_css", "")
            t["src"].append("燈 " + books[-1].name)
        except (OSError, ValueError) as ex:
            t["src"].append(f"燈鎖讀不到({type(ex).__name__})")
    _THEME.update(t)
    return _THEME


def _css() -> str:
    t = theme()
    return t["theme_css"] + "\n" + t["lamp_css"] + "\n" + STRUCT_CSS


def _tok(*keys: str) -> str | None:
    """取鎖裡的實值(跟著 var(--x) 追一層)。"""
    v = theme()["vars"]
    for k in keys:
        x = (v.get(k) or "").strip()
        m = re.fullmatch(r"var\((--[\w-]+)\)", x)
        x = (v.get(m.group(1)) or "").strip() if m else x
        if x:
            return x
    return None


def _px(*keys: str) -> float | None:
    """字級 token → 數字(clamp(a,b,c) 取上限 c,圖表沒有 vw)。"""
    x = _tok(*keys)
    nums = re.findall(r"([\d.]+)px", x or "")
    return float(nums[-1]) if nums else None


def _color(lamp: str) -> str:
    m = re.search(r"\.lamp\.%s\{background:(#[0-9a-fA-F]{3,8})" % lamp, theme()["lamp_css"])
    return m.group(1) if m else (_tok("--vl-muted") or "gray")


def _line() -> str:
    return _tok("--vl-border", "--line") or "gray"


def _lamp(k: str) -> str:
    return '<span class="lamp %s"></span><span class="lt">%s</span>' % (k, k)


def _font() -> dict:
    f = {"family": _tok("--vl-font-cjk", "--sans"), "size": _px("--vl-size-primary"), "color": _tok("--vl-ink", "--ink")}
    return {k: v for k, v in f.items() if v}


# ---------------------------------------------------------------- 冊
def gate_book_path(via: Path = VIA) -> Path | None:
    books = sorted((via / "supportive modules" / "registry").glob(GATE_STEM + "_v*.json"), key=_vnum)
    return books[-1] if books else None


def load_gate(via: Path = VIA) -> dict:
    p = gate_book_path(via)
    if not p:
        raise FileNotFoundError(f"找不到 {GATE_STEM}_v*.json(supportive modules/registry)")
    d = json.loads(p.read_text(encoding="utf-8"))
    d["_path"] = str(p)
    return d


def _lock(via: Path) -> dict:
    p = via / "supportive modules" / "registry" / "VIA_ToolVersion_Lock_v0100.json"
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _hub_text(via: Path) -> str:
    """VCGC_CommandHub 是薄尾鏈:短令散在各版(前版的短令尾版照樣有),所以整個家族一起看。"""
    return "\n".join(h.read_text(encoding="utf-8", errors="replace") for h in sorted(via.glob("VCGC_CommandHub_v*.py"), key=_vnum))


def _mcp_keys(via: Path) -> set:
    try:
        return set((json.loads((via.parent / ".mcp.json").read_text(encoding="utf-8")).get("mcpServers") or {}).keys())
    except (OSError, ValueError):
        return set()


def lamp_of(row: dict, via: Path, lock: dict, hub: str, mcp: set) -> tuple:
    """(燈, 依據)。有 fam 且鎖冊有這一家 → 以鎖冊現役檔為準。"""
    fam = row.get("fam")
    if fam and isinstance(lock.get(fam), dict) and lock[fam].get("path"):
        lp = lock[fam]["path"]
        f = via.parent / lp
        return ("GREEN", f"鎖冊 {fam} → {Path(lp).name}") if f.is_file() else ("RED", f"鎖冊 {fam} 指的檔不在:{lp}")
    kind = row.get("kind", "file")
    if kind == "external":
        return "GRAY", "主機工具(不在倉)"
    if kind == "shortcmd":
        names = re.findall(r"via-[a-z0-9-]+", row.get("cmd", ""))
        miss = [n for n in names if n not in hub]
        if not names:
            return "GRAY", "沒寫 via- 短令名"
        return ("GREEN", "VCGC_CommandHub 家族有 " + " · ".join(names)) if not miss else ("YELLOW", "CommandHub 家族沒有 " + " · ".join(miss))
    if kind == "mcp":
        ok_mcp = bool(mcp & {"vcgc", "via-vcgc"})
        if row.get("path") and not _glob.glob(str(via / row["path"]), recursive=True):
            return "RED", f"MCP 本體不在:{row['path']}"
        return ("GREEN", "倉根 .mcp.json 有登") if ok_mcp else ("YELLOW", "倉根 .mcp.json 沒登")
    pat = row.get("path")
    if not pat:
        return "GRAY", "沒寫 path"
    hits = sorted(_glob.glob(str(via / pat), recursive=True), key=_vnum)
    return ("GREEN", "尾版 " + Path(hits[-1]).name) if hits else ("RED", f"找不到 {pat}")


def gate_check(via: Path = VIA) -> dict:
    g = load_gate(via)
    lock, hub, mcp = _lock(via), _hub_text(via), _mcp_keys(via)
    rows = []
    for r in g["tools"]:
        lamp, why = lamp_of(r, via, lock, hub, mcp)
        rows.append(dict(r, lamp=lamp, why=why))
    ids = {r["id"] for r in rows}
    dangling = [(r["id"], x) for r in rows for x in r.get("links", []) if x not in ids]
    counts = {k: sum(1 for r in rows if r["lamp"] == k) for k in LAMPS}
    worst = "RED" if counts["RED"] or dangling else ("YELLOW" if counts["YELLOW"] else "GREEN")
    return {"book": Path(g["_path"]).name, "steps": g["steps"], "rows": rows, "counts": counts, "dangling": dangling,
            "lamp": worst, "at": time.strftime("%Y-%m-%d %H:%M:%S %z"), "accel": VIA_ACCEL is not None}


# ---------------------------------------------------------------- 引導
def _score(row: dict, q: str) -> int:
    ql = q.lower()
    s = sum(len(k) * 2 for k in row.get("kw", []) if k and k.lower() in ql)
    s += sum(1 for ch in set(re.findall(r"[一-鿿]", row.get("task", ""))) if ch in q)
    return s


def gate_guide(query: str, via: Path = VIA, top: int = 3) -> dict:
    chk = gate_check(via)
    by = {r["id"]: r for r in chk["rows"]}
    ranked = sorted(((_score(r, query), r) for r in chk["rows"]), key=lambda x: (-x[0], x[1]["id"]))
    lead = ranked[0][0] if ranked else 0
    best = [r for s, r in ranked if s >= max(2, lead * 0.6)][:top]   # 只留跟第一名差不多合的,不湊數
    return {"query": query, "steps": chk["steps"], "hits": best,
            "next": [{"from": r["id"], "to": [by[x] for x in r.get("links", []) if x in by]} for r in best],
            "gap": None if best else f"缺口:{query} · 最接近的現有動作 {ranked[0][1]['tool'] if ranked else '—'} · 差在哪 <寫一句>",
            "book": chk["book"]}


def print_guide(res: dict) -> None:
    print(f"[開發唯一入口] {res['query']}  (冊 {res['book']})")
    for s in res["steps"][:4]:
        print(f"  {s['name']}:{s['cmd']}")
    if not res["hits"]:
        print(f"  {res['steps'][-1]['name']}:{res['gap']}")
        print("  → 照極簡梯做,收據記黃;做好的工具用 gate add 登進冊(出新版號)")
        return
    for r in res["hits"]:
        print(f"  [{r['lamp']}] {r['id']} {r['task']} → {r['tool']}")
        print(f"         指令:{r['cmd']}")
        if r.get("not"):
            print(f"         不要:{r['not']}")
    for n in res["next"]:
        if n["to"]:
            print(f"  接下來({n['from']}):" + " · ".join(f"{t['id']} {t['task']}" for t in n["to"]))


# ---------------------------------------------------------------- 圖(Plotly 圖用純 dict 描述;有 plotly 就離線內嵌,沒有可用 cdnjs)
def figures(chk: dict) -> dict:
    rows, steps = chk["rows"], chk["steps"]
    cats = sorted({r["category"] for r in rows})
    entry = "開發動作(唯一入口)"
    sname = [s["name"] for s in steps]
    labels = [entry] + sname + cats + [f"{r['id']} {r['tool']}" for r in rows]
    ix = {n: i for i, n in enumerate(labels)}
    src, tgt, val, col = [], [], [], []

    def link(a, b, v, c):
        src.append(ix[a]); tgt.append(ix[b]); val.append(v); col.append(c)
    n = len(rows)
    line = _line()
    link(entry, sname[0], n + 1, line)
    for a, b in zip(sname[:3], sname[1:4]):
        link(a, b, n + 1, line)
    link(sname[3], sname[4], 1, _color("YELLOW"))
    for c in cats:
        link(sname[3], c, sum(1 for r in rows if r["category"] == c), line)
    for r in rows:
        link(r["category"], f"{r['id']} {r['tool']}", 1, _color(r["lamp"]))
    node_col = [line] * (1 + len(sname) + len(cats)) + [_color(r["lamp"]) for r in rows]
    sankey = {"data": [{"type": "sankey", "arrangement": "snap",
                        "node": {"label": labels, "pad": 8, "thickness": 12, "color": node_col},
                        "link": {"source": src, "target": tgt, "value": val, "color": col}}],
              "layout": {"height": max(560, 26 * n), "margin": {"l": 4, "r": 4, "t": 4, "b": 4}, "paper_bgcolor": "rgba(0,0,0,0)",
                         "font": _font()}}
    # 交互連結圖:依類別排成一圈,邊 = links
    order = sorted(rows, key=lambda r: (r["category"], r["id"]))
    pos = {r["id"]: (math.cos(2 * math.pi * i / max(1, n)), math.sin(2 * math.pi * i / max(1, n))) for i, r in enumerate(order)}
    ex, ey = [], []
    for r in rows:
        for t in r.get("links", []):
            if t in pos:
                ex += [pos[r["id"]][0], pos[t][0], None]
                ey += [pos[r["id"]][1], pos[t][1], None]
    edges = {"type": "scatter", "mode": "lines", "x": ex, "y": ey, "hoverinfo": "skip", "line": {"width": 1, "color": line}}
    nodes = {"type": "scatter", "mode": "markers+text", "x": [pos[r["id"]][0] for r in order], "y": [pos[r["id"]][1] for r in order],
             "text": [r["id"] for r in order], "textposition": "top center",
             "marker": {"size": 14, "color": [_color(r["lamp"]) for r in order], "line": {"width": 1, "color": line}},
             "customdata": [[r["task"], r["tool"], " · ".join(r.get("links", []))] for r in order],
             "hovertemplate": "%{text} %{customdata[0]}<br>%{customdata[1]}<br>接下來 %{customdata[2]}<extra></extra>"}
    graph = {"data": [edges, nodes], "layout": {"height": 520, "showlegend": False, "margin": {"l": 4, "r": 4, "t": 4, "b": 4},
                                               "xaxis": {"visible": False}, "yaxis": {"visible": False, "scaleanchor": "x"}, "font": _font(),
                                               "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)"}}
    z = [[sum(1 for r in rows if r["category"] == c and r["lamp"] == k) for k in LAMPS] for c in cats]
    heat = {"data": [{"type": "heatmap", "z": z, "x": list(LAMPS), "y": cats, "text": z, "texttemplate": "%{text}", "showscale": False,
                      "colorscale": [[0, _tok("--vl-white", "--white") or "white"], [1, _color("YELLOW")]], "xgap": 1, "ygap": 1}],
            "layout": {"height": max(300, 30 * len(cats)), "margin": {"l": 4, "r": 4, "t": 4, "b": 4}, "yaxis": {"autorange": "reversed"}, "font": _font(),
                       "paper_bgcolor": "rgba(0,0,0,0)", "plot_bgcolor": "rgba(0,0,0,0)"}}
    return {"sankey": sankey, "graph": graph, "heat": heat}


def plot_html(figs: dict, cdn: bool) -> tuple:
    """回 (三段 HTML 或 None, 來源說明)。"""
    try:
        import plotly.io as pio  # noqa: PLC0415
        out, first = {}, True
        for k, f in figs.items():
            out[k] = pio.to_html(f, full_html=False, include_plotlyjs=first, div_id=f"gate-{k}")
            first = False
        return out, "Plotly(python,離線內嵌)"
    except ImportError:
        if not cdn:
            return None, "Plotly 不在這個境(加 --cdn 改用 cdnjs 的 plotly.js;或經 via-install 裝)"
    out = {k: f"<div id='gate-{k}'></div><script>Plotly.newPlot('gate-{k}',{json.dumps(f['data'], ensure_ascii=False)},"
              f"{json.dumps(f['layout'], ensure_ascii=False)},{{displaylogo:false,responsive:true}});</script>" for k, f in figs.items()}
    out["sankey"] = f"<script src='{PLOTLY_CDN}'></script>" + out["sankey"]
    return out, "Plotly(cdnjs plotly.js 2.35.2)"


def gate_png(chk: dict, path: Path) -> str:
    """seaborn 快照:類別 × 燈;seaborn / matplotlib 不在 → GRAY 原因。"""
    try:
        import matplotlib  # noqa: PLC0415
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # noqa: PLC0415
        from matplotlib import font_manager  # noqa: PLC0415
        import seaborn as sns  # noqa: PLC0415
    except ImportError as ex:
        return "GRAY:%s 不在這個境" % ex.name
    have = {f.name for f in font_manager.fontManager.ttflist}
    fams = [x.strip().strip("'\"") for x in (_tok("--vl-font-cjk", "--sans") or "").split(",")]
    fn = next((x for x in fams if x in have), None)      # 鎖裡的字體;本機沒有就用 matplotlib 預設(不自選)
    if fn:
        plt.rcParams["font.family"] = fn
    rows = chk["rows"]
    cats = sorted({r["category"] for r in rows})
    z = [[sum(1 for r in rows if r["category"] == c and r["lamp"] == k) for k in LAMPS] for c in cats]
    fig, ax = plt.subplots(figsize=(5.2, max(2.6, 0.34 * len(cats))))
    sns.heatmap(z, annot=True, fmt="d", cbar=False, xticklabels=list(LAMPS), yticklabels=cats, ax=ax,
                cmap=sns.light_palette(_color("YELLOW"), as_cmap=True), linewidths=0.5, linecolor=_line())
    ax.tick_params(labelsize=_px("--vl-size-label") or "small")
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return "OK"


def to_mermaid(chk: dict) -> str:
    out = ["flowchart TD", '  E["開發動作(唯一入口)"]']
    prev = "E"
    for i, s in enumerate(chk["steps"][:4], 1):
        out.append(f'  S{i}["{s["name"]}"]')
        out.append(f"  {prev} --> S{i}")
        prev = f"S{i}"
    out.append(f'  S5["{chk["steps"][4]["name"]}"]')
    out.append("  S4 -. 都沒有 .-> S5")
    for c in sorted({r["category"] for r in chk["rows"]}):
        cid = "C" + str(abs(hash(c)) % 10 ** 6)
        out.append(f'  {cid}["{c}"]')
        out.append(f"  S4 --> {cid}")
        for r in chk["rows"]:
            if r["category"] == c:
                out.append(f'  {r["id"]}["{r["id"]} {r["tool"]} ({r["lamp"]})"]')
                out.append(f"  {cid} --> {r['id']}")
    for r in chk["rows"]:
        for t in r.get("links", []):
            out.append(f"  {r['id']} -.-> {t}")
    return "\n".join(out) + "\n"


JS_GATE = """
<script>
var GATE = %s;
function gateScore(r,q){q=q.toLowerCase();var s=0;(r.kw||[]).forEach(function(k){if(k&&q.indexOf(k.toLowerCase())>=0){s+=k.length*2}});
 var seen={};(r.task||'').split('').forEach(function(ch){if(/[\\u4e00-\\u9fff]/.test(ch)&&!seen[ch]&&q.indexOf(ch)>=0){seen[ch]=1;s+=1}});return s}
function gateGuide(){var q=document.getElementById('gq').value||'';var out=document.getElementById('ga');
 var rs=GATE.map(function(r){return [gateScore(r,q),r]}).sort(function(a,b){return b[0]-a[0]});var lead=rs.length?rs[0][0]:0;
 rs=rs.filter(function(x){return x[0]>=Math.max(2,lead*0.6)}).slice(0,3);
 if(!rs.length){out.textContent='⑤ 缺口:'+q+' · 先寫缺口行,照極簡梯做,收據記黃;做好用 gate add 登進冊';return false}
 out.innerHTML=rs.map(function(x){var r=x[1];return '<div><span class="lamp '+r.lamp+'"></span><span class="lt">'+r.lamp+'</span> <a href="#'+r.id+'">'+r.id+' '+r.task+'</a> → '+r.tool+'<div class="s"><code>'+r.cmd.replace(/</g,'&lt;')+'</code></div></div>'}).join('');return false}
function gateCopy(a){var p=a.getAttribute('data-p');if(navigator.clipboard){navigator.clipboard.writeText(p)};a.textContent='已複製';return false}
</script>
"""


def to_html_gate(chk: dict, parts, psrc: str, png_b64: str | None) -> str:
    e = html.escape
    c = chk["counts"]
    out = ["<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
           "<title>VCGC 開發唯一入口</title><style>%s</style></head><body>" % _css(),
           '<header>%s<h1>VCGC 開發唯一入口 · 工具流程圖</h1><span class="meta">%s · 工具 %d</span></header><main>'
           % (_lamp(chk["lamp"]), e(chk["at"][:16]), len(chk["rows"])),
           '<section class="strip">']
    for k, note in (("GREEN", "工具在、可用"), ("YELLOW", "短令 / MCP 沒接上"), ("RED", "冊上寫的檔不在"), ("GRAY", "主機工具 / 不在倉")):
        out.append('<div class="tile">%s<div class="t">%d</div><div class="s">%s</div></div>' % (_lamp(k), c[k], note))
    out.append("</section>")
    out.append("<h2>引導:要做什麼?</h2><div class='tile'><form onsubmit='return gateGuide()'><input id='gq' size='24' "
               "placeholder='例:看大檔 · 推送前 · 部署檢查 · 改冊'> <button>找工具</button></form><div id='ga' class='s'></div></div>")
    if parts:
        out += ["<h2>① 入口流程圖(入口 → ①–④ → 類別 → 工具 · 線色 = 燈)</h2>", parts["sankey"],
                "<h2>② 交互連結(工具 → 接下來的工具)</h2>", parts["graph"],
                "<h2>③ 類別 × 燈</h2>", parts["heat"]]
    out.append("<div class='s'>冊 %s · 圖:%s%s · 鎖:%s</div>" % (e(chk["book"]), e(psrc), " · seaborn 快照在下" if png_b64 else "",
                                                                e(" · ".join(theme()["src"]))))
    if png_b64:
        out.append("<img alt='類別 × 燈(seaborn)' style='max-width:100%%' src='data:image/png;base64,%s'>" % png_b64)
    out.append("<h2>④ 固定順序</h2><div class='cats'>")
    for s in chk["steps"]:
        out.append("<div class='tile'><strong>%s</strong><div class='s'>%s</div><div class='cnt'><code>%s</code></div></div>"
                   % (e(s["name"]), e(s.get("why", "")), e(s["cmd"])))
    out.append("</div><h2>⑤ 工具卡(點「接下來」跳到下一張)</h2><div class='cats'>")
    by = {r["id"]: r for r in chk["rows"]}
    for r in sorted(chk["rows"], key=lambda r: (r["category"], r["id"])):
        nxt = " · ".join("<a href='#%s'>%s %s</a>" % (x, x, e(by[x]["task"])) for x in r.get("links", []) if x in by)
        out.append("<div class='tile' id='%s'>%s <strong>%s %s</strong><div class='s'>%s · %s</div>"
                   "<div class='cnt'><code>%s</code></div>%s<div class='s'>依據:%s</div>%s"
                   "<div class='s'><a href='#' data-p='%s' onclick='return gateCopy(this)'>複製指令</a></div></div>"
                   % (r["id"], _lamp(r["lamp"]), r["id"], e(r["task"]), e(r["category"]), e(r["tool"]), e(r["cmd"]),
                      ("<div class='s'>不要:%s</div>" % e(r["not"])) if r.get("not") else "", e(r["why"]),
                      ("<div class='s'>接下來:%s</div>" % nxt) if nxt else "", e(r["cmd"])))
    out.append("</div></main>")
    slim = [{k: r.get(k) for k in ("id", "task", "tool", "cmd", "kw", "lamp")} for r in chk["rows"]]
    out.append(JS_GATE % json.dumps(slim, ensure_ascii=False).replace("</", "<\\/"))
    out.append("</body></html>")
    return "".join(out)


def gate_map(via: Path = VIA, png: bool = False, cdn: bool = False, no_write: bool = False, out: Path | None = None) -> dict:
    chk = gate_check(via)
    figs = figures(chk)
    out = out or (via / "VIA_Reports" / "vcgc")
    res = {"lamp": chk["lamp"], "counts": chk["counts"], "dangling": chk["dangling"], "files": [], "png": None}
    if no_write:
        res["plot"] = plot_html(figs, cdn)[1]
        return res
    out.mkdir(parents=True, exist_ok=True)
    b64 = None
    if png:
        res["png"] = gate_png(chk, out / "GATEMAP_gap.png")
        if res["png"] == "OK":
            b64 = base64.b64encode((out / "GATEMAP_gap.png").read_bytes()).decode()
    parts, psrc = plot_html(figs, cdn)
    res["plot"] = psrc
    for name, text in (("GATEMAP_latest.json", json.dumps(dict(chk, figures=figs), ensure_ascii=False, indent=1)),
                       ("GATEMAP_latest.mmd", to_mermaid(chk)), ("GATEMAP_latest.html", to_html_gate(chk, parts, psrc, b64))):
        tmp = out / (name + ".sdd_tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(out / name)
        res["files"].append(str(out / name))
    return res


# ---------------------------------------------------------------- 新增工具(冊出新版號)
def gate_add(via: Path, task: str, tool: str, cmd: str, cat: str = "其他", kw=(), kind: str = "file", path: str = "",
             fam: str = "", links=(), apply: bool = False) -> dict:
    if not (task and tool and cmd):
        raise ValueError("--task --tool --cmd 必填")
    src = gate_book_path(via)
    book = json.loads(src.read_text(encoding="utf-8"))
    ids = {r["id"] for r in book["tools"]}
    bad = [x for x in links if x not in ids]
    if bad:
        raise ValueError("links 指到不存在的工具:" + ", ".join(bad))
    if any(r["task"] == task for r in book["tools"]):
        raise ValueError(f"已有同名 task:{task}(要改就出新版號手改,不重複登)")
    nid = "T%02d" % (max(int(r["id"][1:]) for r in book["tools"]) + 1)
    row = {"id": nid, "category": cat, "task": task, "kw": [k for k in kw if k], "tool": tool, "kind": kind}
    if fam:
        row["fam"] = fam
    if path:
        row["path"] = path
    row.update(cmd=cmd, links=list(links))
    ver = _vnum(src) + 1
    new = dict(book, version=f"v{ver:04d}", prior=src.name, tools=book["tools"] + [row])
    dst = src.with_name(f"{GATE_STEM}_v{ver:04d}.json")
    if apply:
        if dst.exists():
            raise FileExistsError(f"{dst.name} 已存在(不覆寫)")
        tmp = dst.with_suffix(".json.sdd_tmp")
        tmp.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        tmp.replace(dst)
    return {"row": row, "to": dst.name, "applied": apply}


# ---------------------------------------------------------------- 入口
def _arg(a: list, k: str, default=None):
    return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else default


def main_gate(a: list) -> int:
    root = _arg(a, "--root")
    via = Path(root).resolve() if root else VIA
    if (via / "VeritasIntelligenceAnalytics").is_dir():
        via = via / "VeritasIntelligenceAnalytics"
    sub = a[1] if len(a) > 1 else "check"
    if sub == "guide":
        q = " ".join(x for x in a[2:] if not x.startswith("--") and x != root)
        print_guide(gate_guide(q, via))
        return 0
    if sub == "check":
        chk = gate_check(via)
        c = chk["counts"]
        print(f"[開發唯一入口] {chk['lamp']} · 工具 {len(chk['rows'])}(應列 {len(chk['rows'])} · 已列 {len(chk['rows']) - c['GRAY']} · 略過 {c['GRAY']})"
              f" · GREEN {c['GREEN']} · YELLOW {c['YELLOW']} · RED {c['RED']} · GRAY {c['GRAY']} · 斷連 {len(chk['dangling'])} · 冊 {chk['book']}")
        for r in chk["rows"]:
            print(f"  [{r['lamp']}] {r['id']} {r['task']} → {r['tool']} · {r['why']}")
        return 0 if chk["lamp"] == "GREEN" else (1 if chk["lamp"] == "RED" else 2)
    if sub == "map":
        r = gate_map(via, png="--png" in a, cdn="--cdn" in a, no_write="--no-write" in a)
        print(f"[開發唯一入口 · 圖] {r['lamp']} · " + " · ".join(f"{k} {v}" for k, v in r["counts"].items()) + f" · 圖 {r['plot']}")
        for f in r["files"]:
            print("  " + f)
        if r.get("png"):
            print("  GATEMAP_gap.png · " + r["png"])
        if "--open" in a and r["files"]:
            import webbrowser  # noqa: PLC0415
            webbrowser.open(Path(r["files"][-1]).as_uri())
        return 0 if r["lamp"] == "GREEN" else (1 if r["lamp"] == "RED" else 2)
    if sub == "add":
        res = gate_add(via, _arg(a, "--task", ""), _arg(a, "--tool", ""), _arg(a, "--cmd", ""), _arg(a, "--cat", "其他"),
                       (_arg(a, "--kw", "") or "").split(","), _arg(a, "--kind", "file"), _arg(a, "--path", ""), _arg(a, "--fam", ""),
                       [x for x in (_arg(a, "--links", "") or "").split(",") if x], apply="--apply" in a)
        print(("[寫入] " if res["applied"] else "[乾跑] ") + f"{res['to']} +{res['row']['id']}:" + json.dumps(res["row"], ensure_ascii=False))
        return 0
    print("用法:gate guide \"<要做什麼>\" | gate check | gate map [--png] [--cdn] [--open] | gate add --task … --tool … --cmd … [--apply]")
    return 2


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["gate"]:
        return main_gate(a)
    return PRIOR.main(a)


# ---------------------------------------------------------------- 自測(暫存夾夾具 · 零網路)
def selftest() -> int:
    import contextlib
    import io
    import shutil
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 零網路 · 只在暫存夾寫冊)===" % TAG, flush=True)
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "repo"
        via = root / "VeritasIntelligenceAnalytics"
        reg = via / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        (via / "docs" / "handoff" / "ai").mkdir(parents=True)
        (reg / "CGC_MDL158_X_v0125.py").write_text("x=1\n", encoding="utf-8")
        (via / "docs" / "handoff" / "ai" / "VIA_ReworkGuard_v0108.py").write_text("x=1\n", encoding="utf-8")
        (via / "VCGC_CommandHub_v0136.py").write_text("ALIASES = {'via-health': 1}\n", encoding="utf-8")
        (root / ".mcp.json").write_text(json.dumps({"mcpServers": {"vcgc": {}}}), encoding="utf-8")
        (reg / "VIA_ToolVersion_Lock_v0100.json").write_text(json.dumps({"token": {"path": "VeritasIntelligenceAnalytics/supportive modules/registry/CGC_MDL158_X_v0125.py"}}), encoding="utf-8")
        steps = [{"id": f"S{i}", "name": n, "cmd": "c", "why": "w"} for i, n in enumerate(("① 讀", "② token", "③ 清點", "④ 選", "⑤ 缺口"), 1)]
        tools = [
            {"id": "T01", "category": "讀碼", "task": "看一個大檔", "kw": ["大檔", "read"], "tool": "read", "kind": "file", "fam": "token", "cmd": "python3 \"$E\" read <檔>", "links": ["T02"]},
            {"id": "T02", "category": "推送", "task": "推送前守門", "kw": ["推送", "push"], "tool": "ReworkGuard", "kind": "file", "path": "docs/handoff/ai/VIA_ReworkGuard_v*.py", "cmd": "check", "links": ["T01"]},
            {"id": "T03", "category": "環境", "task": "環境檢查", "kw": ["環境"], "tool": "via-health", "kind": "shortcmd", "cmd": "via-health → via-install --plan-check", "links": []},
            {"id": "T04", "category": "讀碼", "task": "外部 AI 讀碼", "kw": ["mcp"], "tool": "MCP", "kind": "mcp", "cmd": ".mcp.json", "links": []},
            {"id": "T05", "category": "讀碼", "task": "對話紀錄", "kw": ["對話"], "tool": "agent-memory", "kind": "external", "cmd": "memory_search", "links": []},
            {"id": "T06", "category": "部署", "task": "不在的工具", "kw": ["部署"], "tool": "ghost", "kind": "file", "path": "docs/handoff/ai/Ghost_v*.py", "cmd": "x", "links": []},
        ]
        (reg / f"{GATE_STEM}_v0100.json").write_text(json.dumps({"version": "v0100", "steps": steps, "tools": tools}, ensure_ascii=False), encoding="utf-8")
        c = gate_check(via)
        lam = {r["id"]: r["lamp"] for r in c["rows"]}
        chk("燈:鎖冊家(token)= 綠", lam["T01"] == "GREEN", c["rows"][0]["why"])
        chk("燈:path 找得到 = 綠", lam["T02"] == "GREEN")
        chk("燈:短令在 CommandHub = 綠(via-install 不在 → 黃)", lam["T03"] == "YELLOW", c["rows"][2]["why"])
        chk("燈:MCP 有登 = 綠 · external = 灰", lam["T04"] == "GREEN" and lam["T05"] == "GRAY")
        chk("燈:path 找不到 = 紅 · 總燈紅", lam["T06"] == "RED" and c["lamp"] == "RED")
        g = gate_guide("我要推送到 GitHub 前先檢查", via)
        chk("引導:推送 → T02 第一名 · 帶接下來 T01", g["hits"] and g["hits"][0]["id"] == "T02" and g["next"][0]["to"][0]["id"] == "T01", g["hits"][:1])
        g2 = gate_guide("幫我畫一張量子力學圖", via)
        chk("引導:都不合 → 缺口行(⑤)", not g2["hits"] and g2["gap"].startswith("缺口:"))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            print_guide(g)
        chk("引導印出 ①–④ 與指令", "② token" in buf.getvalue() and "指令:check" in buf.getvalue())
        figs = figures(c)
        sk = figs["sankey"]["data"][0]
        chk("流程圖:入口 → ①–④ → 類別 → 工具都在節點裡", sk["node"]["label"][0].startswith("開發動作") and "T06 ghost" in sk["node"]["label"])
        chk("流程圖:每個工具一條線,色 = 燈", sum(1 for t in sk["link"]["target"] if sk["node"]["label"][t].startswith("T")) == 6)
        chk("交互連結圖:邊數 = links 數", figs["graph"]["data"][0]["x"].count(None) == 2)
        parts, psrc = plot_html(figs, cdn=True)
        chk("沒有 python plotly 時 --cdn 用 cdnjs(或有 plotly 時離線內嵌)", parts and ("cdnjs" in psrc or "離線" in psrc))
        r = gate_map(via, png=True, cdn=True, out=Path(td) / "out")
        h = (Path(td) / "out" / "GATEMAP_latest.html").read_text(encoding="utf-8")
        chk("map 出三檔 · HTML 有引導框 · 工具卡 · 交互連結錨點", len(r["files"]) == 3 and "gateGuide" in h and "id='T02'" in h and "href='#T01'" in h)
        chk("map 只一段 <style>", h.count("<style>") == 1)
        th = theme()
        chk("視覺:主題取 VisualSpecLock 尾版 · 燈取 UI_FormatLock 尾版(原文照搬)",
            th["theme_css"] and th["theme_css"] in h and th["lamp_css"] and th["lamp_css"] in h, th["src"])
        chk("視覺:骨架 CSS 沒有色碼 · 字體名 · 字級 px(只准 var(--…))",
            not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", STRUCT_CSS)
            and all(v.strip().startswith("var(") for v in re.findall(r"font-size:([^;}]+)", STRUCT_CSS))
            and all(v.strip() in ("inherit",) or v.strip().startswith("var(") for v in re.findall(r"font-family:([^;}]+)", STRUCT_CSS)))
        vsl = sorted(HERE.parent.glob("VIA_VisualSpecLock_v*.py"), key=_vnum)
        if vsl:
            sp = importlib.util.spec_from_file_location("VSL_audit_v0104", vsl[-1])
            vm = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(vm)
            au = vm.audit_text(h.replace(th["lamp_css"], ""), vm._lock_spec(None))
            chk("視覺:VisualSpecLock audit 綠(燈色另由燈鎖管)", au["lamp"] == "GREEN", au)
        fz = figs["sankey"]["layout"]["font"]
        chk("圖:字級 / 字體取鎖 token(--vl-size-primary · --vl-font-cjk)",
            fz.get("size") == _px("--vl-size-primary") and fz.get("family") == _tok("--vl-font-cjk"), fz)
        chk("圖:燈色 = 燈鎖色", _color("RED").lower() in th["lamp_css"].lower(), _color("RED"))
        chk("Mermaid:入口鏈 + 虛線交互連結", "E --> S1" in (Path(td) / "out" / "GATEMAP_latest.mmd").read_text(encoding="utf-8")
            and "T01 -.-> T02" in (Path(td) / "out" / "GATEMAP_latest.mmd").read_text(encoding="utf-8"))
        chk("seaborn 快照:OK 或照實 GRAY", r["png"] == "OK" or str(r["png"]).startswith("GRAY"), r["png"])
        dry = gate_add(via, "部署檢查", "DeployCheck", "run --src x", "部署", ["部署"], links=["T02"])
        chk("add 乾跑:新 id T07 · 不寫檔", dry["row"]["id"] == "T07" and not (reg / f"{GATE_STEM}_v0101.json").exists())
        res = gate_add(via, "部署檢查", "DeployCheck", "run --src x", "部署", ["部署"], links=["T02"], apply=True)
        chk("add --apply:出 v0101 · 前版一字不動", (reg / f"{GATE_STEM}_v0101.json").exists() and json.loads((reg / f"{GATE_STEM}_v0100.json").read_text(encoding="utf-8"))["tools"][-1]["id"] == "T06")
        chk("新版冊被讀到(尾版)", gate_check(via)["book"].endswith("v0101.json") and len(gate_check(via)["rows"]) == 7)
        for bad in ({"links": ["T99"]}, {"task": "看一個大檔"}):
            try:
                gate_add(via, bad.get("task", "新的"), "x", "y", links=bad.get("links", []))
                chk(f"add 擋壞輸入 {bad}", False)
            except ValueError:
                chk(f"add 擋壞輸入 {bad}", True)
        shutil.rmtree(reg / "VIA_ToolVersion_Lock_v0100.json", ignore_errors=True)
    real = gate_book_path(VIA)
    if real:
        rc = gate_check(VIA)
        chk("本倉冊:沒有斷連 · 沒有紅(工具都在)", not rc["dangling"] and rc["counts"]["RED"] == 0,
            [(r["id"], r["why"]) for r in rc["rows"] if r["lamp"] == "RED"] or rc["dangling"])
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    n = sum(ok)
    print("%s selftest %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"))
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
