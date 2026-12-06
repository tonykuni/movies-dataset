#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""CGC_MDL280_VCGCAgentOSHub v0103 — 薄尾(v0100–v0102 一字不動):graphify atlas = 跨模組相依圖(單檔 HTML · 原生 SVG · 高耦合熱點 · 循環邊)

操作員 2026-12-01:「請使用最新的加速器 確認最新版本清點一切 GRAPHIFY 請擴充 render_panoramic_dashboard.py,使用純原生 SVG 與輕量
力導向/分層排版演算法,在單檔 HTML 中直接繪製跨模組相依關係圖並標示高耦合熱點」。本倉沒有 render_panoramic_dashboard.py;
VCGC 既有的圖工具是本家族的 graphify(本機 AST 模式,graphify run --system S → graphify-out/graph.json)。照「重複功能先併再簡化」,
把那份設計掛成本家族的新動詞,不另立一支:
  graphify atlas [--system VCGC|VDF|VRN | --graph <graph.json>] [--top 80] [--out <html>]
  ① 讀 graphify 的 graph.json(只讀本機產物;不重跑、不出網)。檔案層的邊(imports · imports_from · calls · references · indirect_call ·
     uses · inherits)併成「模組家族」圖:家族 = 檔名去掉 _vNNNN 版號,同家族各版合成一個節點;references / intake / 隔離夾不算;
     指向外部套件(沒有 source_file)的邊不算進內部圖,只記外部引用數。
  ② 指標:入度 · 出度 · 耦合分 = 入度×2 + 出度 + 外部引用 // 3;熱點門檻 = max(3, 前 20% 那一名的分數),且入 + 出 ≥ 2。
     循環邊 = 強連通分量(Tarjan,非遞迴)內的邊。分層:只出不入 = 入口層 · 有進有出 = 核心層 · 只進不出或孤立 = 基礎層。
  ③ 頁:單檔 HTML、原生 SVG + 原生 JS(零 CDN · 零外部圖表庫):分層 / 力導向兩種排版即時切換、拖曳節點、點節點只亮它的上下游、
     熱點雙圈 + 前五名膠囊、循環邊虛線。顏色字型只取 VIA_UI_Template_SSOT 尾版的 tokens(冊不在 = 不上色,照實印 UI_TOKENS=ABSENT)。
     節點太多時只畫耦合分前 --top 名(全量數字照樣算、照樣列在頁首與 atlas.json)。
  ④ 另寫 atlas.json(只有家族名 · 指標 · 邊;是程式結構,不含資料)。預設落在 VIA_Reports/vcgc/agentos/graphify/<S>/(不進倉)。
其餘動詞原樣轉交 v0102。不碰 TA-Lib · 不出網 · 不設同意閘 · 不改別的系統的檔。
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

import html
import importlib.util
import json
import math
import os
import re
import sys
import tempfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIA = HERE.parents[1]
STEM = "CGC_MDL280_VCGCAgentOSHub"
TAG = "CGC_MDL280_VCGCAgentOSHub v0103"
EDGE_REL = {"imports", "imports_from", "calls", "references", "indirect_call", "uses", "inherits"}
SKIP_PARTS = {"references", "intake", "_quarantine", "_superseded", "VIA_RetiredEngines", "__pycache__"}
VER_RX = re.compile(r"_v\d{2,4}[A-Za-z0-9]*$")
TOKENS_USED = ("bg", "panel", "line", "txt", "dim", "acc", "hair", "chip", "seal", "sys-bg", "lamp-red", "lamp-green", "lamp-yellow",
               "lamp-gray", "font", "mono", "fs", "fs-title", "fs-h", "fs-note", "w-bold", "lh", "radius", "pad")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0103", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# ---------------------------------------------------------------- ① 家族圖
def family_of(source_file: str) -> str | None:
    p = Path(str(source_file).replace("\\", "/"))
    if not p.suffix or set(p.parts[:-1]) & SKIP_PARTS:
        return None
    return VER_RX.sub("", p.stem) or None


def build_family_graph(graph: dict) -> dict:
    nodes = graph.get("nodes") or []
    links = graph.get("links") or graph.get("edges") or []
    nfile = {n.get("id"): n.get("source_file") for n in nodes if n.get("id") is not None}
    fams, langs = set(), {}
    for n in nodes:
        f = family_of(n.get("source_file") or "")
        if f:
            fams.add(f)
            langs.setdefault(f, Path(str(n.get("source_file"))).suffix.lower().lstrip(".") or "?")
    w = defaultdict(int)
    ext = defaultdict(int)
    for e in links:
        if (e.get("relation") or e.get("type")) not in EDGE_REL:
            continue
        sf = family_of(e.get("source_file") or nfile.get(e.get("source")) or "")
        if not sf:
            continue
        tfile = nfile.get(e.get("target"))
        if tfile and set(Path(str(tfile).replace("\\", "/")).parts[:-1]) & SKIP_PARTS:
            continue                                     # 目標在排除夾(references / intake …):整條不算,也不算外部(Codex P2)
        tf = family_of(tfile) if tfile else None
        if tf and tf != sf:
            w[(sf, tf)] += 1
        elif not tf:
            ext[sf] += 1
    return {"families": sorted(fams), "lang": langs, "edges": dict(w), "ext": dict(ext)}


def cycle_edges(fams, edges) -> set:
    """Tarjan 強連通分量(非遞迴);分量大小 > 1 裡的邊就是循環邊。"""
    adj = defaultdict(list)
    for (u, v) in edges:
        adj[u].append(v)
    index, low, on, stack, comp, idx = {}, {}, set(), [], {}, 0
    for root in fams:
        if root in index:
            continue
        work = [(root, iter(adj[root]))]
        index[root] = low[root] = idx
        idx += 1
        stack.append(root)
        on.add(root)
        while work:
            v, it = work[-1]
            nxt = next(it, None)
            if nxt is not None:
                if nxt not in index:
                    index[nxt] = low[nxt] = idx
                    idx += 1
                    stack.append(nxt)
                    on.add(nxt)
                    work.append((nxt, iter(adj[nxt])))
                elif nxt in on:
                    low[v] = min(low[v], index[nxt])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[v])
            if low[v] == index[v]:
                members = []
                while True:
                    x = stack.pop()
                    on.discard(x)
                    members.append(x)
                    if x == v:
                        break
                for x in members:
                    comp[x] = (v, len(members))
    return {(u, v) for (u, v) in edges if comp.get(u, (None, 0))[0] == comp.get(v, (None, 1))[0] and comp[u][1] > 1}


def analyse(fg: dict, top: int = 80) -> dict:
    fams, edges, ext = fg["families"], fg["edges"], fg["ext"]
    ind, outd = defaultdict(int), defaultdict(int)
    for (u, v) in edges:
        outd[u] += 1
        ind[v] += 1
    score = {f: ind[f] * 2 + outd[f] + ext.get(f, 0) // 3 for f in fams}
    ranked = sorted(score.values(), reverse=True)
    thr = max(3, ranked[max(0, min(len(ranked) - 1, math.ceil(len(ranked) * 0.2) - 1))]) if ranked else 3
    cyc = cycle_edges(fams, edges)
    recs = []
    for f in fams:
        i, o = ind[f], outd[f]
        layer = 0 if (i == 0 and o > 0) else (1 if (i > 0 and o > 0) else 2)
        recs.append({"id": f, "lang": fg["lang"].get(f, "?"), "in_deg": i, "out_deg": o, "ext_deg": ext.get(f, 0), "score": score[f],
                     "hotspot": score[f] >= thr and (i + o) >= 2, "layer": layer})
    recs.sort(key=lambda r: (-r["score"], r["id"]))
    shown = {r["id"] for r in recs[:max(1, top)]}
    w, h, ly = 1100, 520, {0: 90, 1: 260, 2: 430}
    for layer in (0, 1, 2):
        row = [r for r in recs if r["id"] in shown and r["layer"] == layer]
        for k, r in enumerate(row):
            r["x"], r["y"] = round(w * (k + 1) / (len(row) + 1), 1), float(ly[layer])
    vis_nodes = [r for r in recs if r["id"] in shown]
    vis_edges = [{"source": u, "target": v, "weight": n, "cycle": (u, v) in cyc} for (u, v), n in sorted(edges.items())
                 if u in shown and v in shown]
    hot = [r for r in recs if r["hotspot"]]
    return {"canvas": [w, h], "threshold": thr, "families": len(fams), "edges": len(edges), "cycle_edges": len(cyc),
            "hotspots": len(hot), "top_hotspots": [{k: r[k] for k in ("id", "in_deg", "out_deg", "score")} for r in hot[:5]],
            "shown": len(vis_nodes), "nodes": vis_nodes, "links": vis_edges}


# ---------------------------------------------------------------- ③ 頁(鎖定 tokens · 原生 SVG)
def load_ui_tokens(registry: Path | None = None) -> tuple:
    reg = Path(registry or HERE)
    books = sorted(reg.glob("VIA_UI_Template_SSOT_v*.json"), key=_vnum)
    if not books:
        return {}, None
    try:
        tok = json.loads(books[-1].read_text(encoding="utf-8")).get("tokens") or {}
    except (OSError, ValueError) as exc:
        print("[%s] UI_TOKENS=ABSENT · %s: %s" % (TAG, books[-1].name, type(exc).__name__), file=sys.stderr)
        return {}, None
    return {k: str(tok[k]) for k in TOKENS_USED if k in tok}, books[-1].name


PAGE = r"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VIA Dependency Atlas</title>
<style>
:root{%(root)s}
*{box-sizing:border-box}
body{margin:0;padding:calc(var(--pad)*2);background:var(--bg);color:var(--txt);font-family:var(--font);font-size:var(--fs);line-height:var(--lh)}
.wrap{margin:0 auto}
h1{font-size:var(--fs-title);margin:0 0 var(--pad)}
.meta{color:var(--dim);font-family:var(--mono);font-size:var(--fs-note)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(calc(var(--pad)*25),1fr));gap:var(--pad);margin:calc(var(--pad)*2) 0}
.kpi{background:var(--panel);border:thin solid var(--line);border-radius:var(--radius);padding:var(--pad) calc(var(--pad)*1.5)}
.kpi b{display:block;font-size:var(--fs-h)} .kpi span{color:var(--dim);font-size:var(--fs-note)}
.red{color:var(--lamp-red)} .green{color:var(--lamp-green)}
.panel{background:var(--panel);border:thin solid var(--line);border-radius:var(--radius);padding:calc(var(--pad)*1.5);margin-bottom:calc(var(--pad)*2)}
.bar{display:flex;flex-wrap:wrap;gap:var(--pad);align-items:center;margin-bottom:var(--pad)}
button{font:inherit;border:thin solid var(--line);background:var(--chip);color:var(--txt);border-radius:var(--radius);padding:calc(var(--pad)/1.5) calc(var(--pad)*1.5);cursor:pointer}
button.on{background:var(--acc);color:var(--panel)}
.pill{border:thin solid var(--lamp-red);color:var(--lamp-red);background:var(--sys-bg);border-radius:var(--radius);padding:calc(var(--pad)/3) var(--pad);cursor:pointer;font-family:var(--mono)}
.stage{border:thin solid var(--line);border-radius:var(--radius);background:var(--chip);overflow:hidden}
svg{width:100%%;height:auto;display:block;user-select:none}
.e{fill:none;stroke:var(--dim);stroke-width:1.1;opacity:.5}
.e.cyc{stroke:var(--lamp-red);stroke-dasharray:5 3;opacity:.9}
.e.act{stroke:var(--acc);stroke-width:2;opacity:.95}
.e.dim{opacity:.08}
.n circle.core{fill:var(--panel);stroke:var(--txt);stroke-width:2}
.n circle.halo{fill:var(--sys-bg);stroke:var(--lamp-red);stroke-width:1.5;stroke-dasharray:3 2}
.n.hot circle.core{stroke:var(--lamp-red)}
.n text{font-family:var(--mono);font-size:var(--fs-note);fill:var(--txt)} .n text.deg{font-weight:var(--w-bold)}
.n.hot text{fill:var(--lamp-red)} .n.dim{opacity:.18} .n.sel circle.core{stroke-width:3.5}
.guide{stroke:var(--hair);stroke-dasharray:4 4} .glbl{fill:var(--dim);font-family:var(--mono);font-size:var(--fs-note)}
.legend{color:var(--dim);font-size:var(--fs-note);margin-top:var(--pad)}
</style></head><body><div class="wrap">
<h1>%(title)s</h1>
<div class="meta">%(meta)s</div>
<div class="kpis">
<div class="kpi"><b>%(families)s</b><span>模組家族(同家族各版合併)</span></div>
<div class="kpi"><b>%(edges)s</b><span>內部相依邊</span></div>
<div class="kpi"><b class="red">%(hotspots)s</b><span>高耦合熱點 · 門檻 ≥ %(threshold)s</span></div>
<div class="kpi"><b class="%(cyc_cls)s">%(cycles)s</b><span>循環依賴邊</span></div>
<div class="kpi"><b>%(shown)s</b><span>本圖畫出(耦合分前 N 名)</span></div>
</div>
<div class="panel"><div class="bar">
<button id="bL" class="on" type="button">分層排版</button><button id="bF" type="button">力導向排版</button><button id="bR" type="button">重置高亮</button>
<span class="meta">熱點:</span>%(pills)s</div>
<div class="stage"><svg id="g" viewBox="0 0 %(w)s %(h)s" role="img" aria-label="module dependency graph">
<defs><marker id="ar" viewBox="0 0 10 10" refX="22" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 1.5L10 5L0 8.5z" style="fill:var(--dim)"/></marker>
<marker id="arc" viewBox="0 0 10 10" refX="22" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0 1.5L10 5L0 8.5z" style="fill:var(--lamp-red)"/></marker></defs>
<g id="gd"></g><g id="ge"></g><g id="gn"></g></svg></div>
<div class="legend">紅雙圈 = 高耦合熱點(耦合分 = 入度×2 + 出度 + 外部引用÷3)· 紅虛線 = 循環依賴邊 · 圓心數字 = 入度 + 出度 · 拖曳節點可移位 · 點節點只亮它的上下游</div>
</div></div>
<script>
const D=%(data)s;const NS="http://www.w3.org/2000/svg";const W=D.canvas[0],H=D.canvas[1];
const N=D.nodes.map(n=>Object.assign({},n,{ox:n.x,oy:n.y,vx:0,vy:0}));const M=Object.fromEntries(N.map(n=>[n.id,n]));const E=D.links;
let sel=null,drag=null;
function el(t,a,p){const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);if(p)p.appendChild(e);return e;}
function guides(on){const g=document.getElementById("gd");g.textContent="";if(!on)return;[[90,"入口層 Entrypoints"],[260,"核心層 Core"],[430,"基礎層 Foundation"]].forEach(([y,t])=>{el("line",{x1:20,x2:W-20,y1:y,y2:y,class:"guide"},g);el("text",{x:24,y:y-28,class:"glbl"},g).textContent=t;});}
function draw(){const ge=document.getElementById("ge"),gn=document.getElementById("gn");ge.textContent="";gn.textContent="";
const near=new Set();if(sel){near.add(sel);E.forEach(e=>{if(e.source===sel)near.add(e.target);if(e.target===sel)near.add(e.source);});}
E.forEach(e=>{const s=M[e.source],t=M[e.target];if(!s||!t)return;const rel=!sel||e.source===sel||e.target===sel;
const dx=t.x-s.x,dy=t.y-s.y;const d="M"+s.x+" "+s.y+" C"+(s.x+dx*.25)+" "+(s.y+dy*.65)+","+(t.x-dx*.25)+" "+(t.y-dy*.65)+","+t.x+" "+t.y;
el("path",{d:d,class:"e"+(e.cycle?" cyc":"")+(sel&&rel?" act":"")+(rel?"":" dim"),"marker-end":e.cycle?"url(#arc)":"url(#ar)"},ge);});
N.forEach(n=>{const g=el("g",{transform:"translate("+n.x+","+n.y+")",class:"n"+(n.hotspot?" hot":"")+(sel&&!near.has(n.id)?" dim":"")+(n.id===sel?" sel":"")},gn);
const r=n.hotspot?16:Math.min(14,9+n.in_deg+n.out_deg);if(n.hotspot)el("circle",{r:r+5,class:"halo"},g);el("circle",{r:r,class:"core"},g);
el("text",{y:4,"text-anchor":"middle",class:"deg"},g).textContent=String(n.in_deg+n.out_deg);
const lb=n.id.length>28?n.id.slice(0,26)+"…":n.id;el("text",{y:r+14,"text-anchor":"middle"},g).textContent=lb;
el("title",{},g).textContent=n.id+" ["+n.lang+"]\n入度 "+n.in_deg+" · 出度 "+n.out_deg+" · 外部 "+n.ext_deg+" · 耦合分 "+n.score;
g.addEventListener("mousedown",ev=>{ev.stopPropagation();drag=n;});g.addEventListener("click",ev=>{ev.stopPropagation();sel=sel===n.id?null:n.id;draw();});});}
function force(){document.getElementById("bF").classList.add("on");document.getElementById("bL").classList.remove("on");guides(false);
N.forEach((n,i)=>{n.x+=((i*53)%%13)-6;n.y+=(((i*29)%%17)-8)*3;});
for(let k=0;k<160;k++){N.forEach(n=>{n.vx=0;n.vy=0;});
for(let i=0;i<N.length;i++)for(let j=i+1;j<N.length;j++){const a=N[i],b=N[j];const dx=a.x-b.x,dy=a.y-b.y;const q=dx*dx+dy*dy+1,d=Math.sqrt(q),f=9000/q;a.vx+=dx/d*f;a.vy+=dy/d*f;b.vx-=dx/d*f;b.vy-=dy/d*f;}
E.forEach(e=>{const s=M[e.source],t=M[e.target];if(!s||!t)return;const dx=t.x-s.x,dy=t.y-s.y,d=Math.sqrt(dx*dx+dy*dy)+.1,f=.03*(d-140);s.vx+=dx/d*f;s.vy+=dy/d*f;t.vx-=dx/d*f;t.vy-=dy/d*f;});
N.forEach(n=>{const gr=n.hotspot?.05:.02;n.vx+=(W/2-n.x)*gr;n.vy+=(H/2-n.y)*gr;n.x=Math.max(60,Math.min(W-60,n.x+n.vx*.25));n.y=Math.max(40,Math.min(H-50,n.y+n.vy*.25));});}draw();}
function layered(){document.getElementById("bL").classList.add("on");document.getElementById("bF").classList.remove("on");N.forEach(n=>{n.x=n.ox;n.y=n.oy;});guides(true);draw();}
function focusId(id){sel=id;draw();}
const svg=document.getElementById("g");
svg.addEventListener("mousemove",ev=>{if(!drag)return;const r=svg.getBoundingClientRect();drag.x=Math.max(40,Math.min(W-40,(ev.clientX-r.left)*W/r.width));drag.y=Math.max(30,Math.min(H-40,(ev.clientY-r.top)*H/r.height));draw();});
window.addEventListener("mouseup",()=>{drag=null;});svg.addEventListener("click",()=>{if(sel){sel=null;draw();}});
document.getElementById("bL").onclick=layered;document.getElementById("bF").onclick=force;document.getElementById("bR").onclick=()=>{sel=null;draw();};
document.querySelectorAll(".pill").forEach(p=>p.onclick=()=>focusId(p.dataset.id));
guides(true);draw();
</script></body></html>
"""


def render_html(res: dict, title: str, tokens: dict, book: str | None) -> str:
    esc = html.escape
    root = ";".join("--%s:%s" % (k, v) for k, v in tokens.items())
    pills = "".join('<span class="pill" data-id="%s" title="入度 %d · 出度 %d · 耦合分 %d">%s</span>'
                    % (esc(h["id"]), h["in_deg"], h["out_deg"], h["score"], esc(h["id"])) for h in res["top_hotspots"]) \
        or '<span class="meta">沒有超過門檻的模組</span>'
    meta = "%s · 來源 graphify(本機 AST)· 模板 %s · %s" % (esc(res.get("source", "")), esc(book or "UI_TOKENS=ABSENT"),
                                                          datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"))
    data = json.dumps({"canvas": res["canvas"], "nodes": res["nodes"], "links": res["links"]}, ensure_ascii=False).replace("</", "<\\/")
    return PAGE % {"root": root, "title": esc(title), "meta": meta, "families": res["families"], "edges": res["edges"],
                   "hotspots": res["hotspots"], "threshold": res["threshold"], "cycles": res["cycle_edges"],
                   "cyc_cls": "red" if res["cycle_edges"] else "green", "shown": res["shown"], "pills": pills,
                   "w": res["canvas"][0], "h": res["canvas"][1], "data": data}


def _atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def _opt(a: list, k: str, d=None):
    return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


def atlas(args: list) -> int:
    system = _opt(args, "--system", "VCGC")
    gpath = Path(_opt(args, "--graph") or VIA / "VIA_Reports" / "vcgc" / "agentos" / "graphify" / system / "graphify-out" / "graph.json")
    if not gpath.is_file():
        print("[%s] graphify atlas GRAY · 找不到 %s → 先跑 graphify run --system %s" % (TAG, gpath, system))
        return 2
    try:
        top = max(1, int(_opt(args, "--top", "80")))
    except ValueError:
        print("[%s] graphify atlas RED · --top 要整數" % TAG)
        return 1
    res = analyse(build_family_graph(json.loads(gpath.read_text(encoding="utf-8"))), top)
    res["source"] = "%s · %s" % (system, gpath.name)
    out = Path(_opt(args, "--out") or gpath.parent.parent / "ATLAS_latest.html")
    tokens, book = load_ui_tokens()
    _atomic(out, render_html(res, "%s 跨模組相依圖 · 高耦合熱點" % system, tokens, book))
    _atomic(out.with_suffix(".json"), json.dumps({k: res[k] for k in res if k != "canvas"}, ensure_ascii=False, indent=1))
    lamp = "YELLOW" if res["cycle_edges"] else "GREEN"
    print("[計] %s graphify atlas %s · %s · 家族 %d · 邊 %d · 熱點 %d(門檻 %d)· 循環邊 %d · 畫出 %d · %s"
          % (TAG, lamp, system, res["families"], res["edges"], res["hotspots"], res["threshold"], res["cycle_edges"], res["shown"], out))
    return 0 if lamp == "GREEN" else 2


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if args[:2] == ["graphify", "atlas"]:
        return atlas(args[2:])
    return PRIOR.main(args)



def _fixture() -> dict:
    files = {"a1": "pkg/Alpha_v%04d.py" % 100, "a2": "pkg/Alpha_v%04d.py" % 101, "b": "pkg/Beta.py", "c": "pkg/Gamma.py",
             "d": "pkg/Delta.ps1", "x": "references/intake/Old.py"}
    nodes = [{"id": k, "source_file": v} for k, v in files.items()]
    links = [{"source": "a2", "target": "b", "relation": "imports", "source_file": files["a2"]},
             {"source": "b", "target": "a1", "relation": "calls", "source_file": files["b"]},
             {"source": "c", "target": "a2", "relation": "imports", "source_file": files["c"]},
             {"source": "d", "target": "a1", "relation": "references", "source_file": files["d"]},
             {"source": "d", "target": "b", "relation": "calls", "source_file": files["d"]},
             {"source": "c", "target": "sys", "relation": "imports", "source_file": files["c"]},
             {"source": "x", "target": "a1", "relation": "imports", "source_file": files["x"]},
             {"source": "a1", "target": "a2", "relation": "contains", "source_file": files["a1"]}]
    return {"nodes": nodes, "links": links}


def selftest() -> int:
    import contextlib
    import io
    import subprocess
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存圖;不讀本機狀態)===" % TAG, flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋在且執行時載到 · 零 TA-Lib · 不設同意閘 · 不含本機路徑", VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M) and "C:\\Users\\" + "tonyk" not in src)
    fg = build_family_graph(_fixture())
    chk("② 家族圖:同家族各版合成一個節點 · intake 不算 · contains 與外部套件邊不進內部圖(外部記數)",
        fg["families"] == ["Alpha", "Beta", "Delta", "Gamma"] and fg["edges"] == {("Alpha", "Beta"): 1, ("Beta", "Alpha"): 1,
        ("Gamma", "Alpha"): 1, ("Delta", "Alpha"): 1, ("Delta", "Beta"): 1} and fg["ext"] == {"Gamma": 1}, fg)
    res = analyse(fg, top=80)
    by = {n["id"]: n for n in res["nodes"]}
    chk("③ 指標:Alpha 入 3 出 1 分 7 · 門檻 max(3, 前 20% 那一名) = 7 · 熱點只有 Alpha", by["Alpha"]["score"] == 7 and res["threshold"] == 7
        and [n["id"] for n in res["nodes"] if n["hotspot"]] == ["Alpha"], (res["threshold"], by["Alpha"]))
    cyc = {(e["source"], e["target"]) for e in res["links"] if e["cycle"]}
    chk("④ 循環邊:Alpha ↔ Beta 兩條(強連通分量)· 其他不算", cyc == {("Alpha", "Beta"), ("Beta", "Alpha")} and res["cycle_edges"] == 2, cyc)
    chk("⑤ 分層:Gamma / Delta 只出不入 = 入口層 · Alpha / Beta = 核心層", by["Gamma"]["layer"] == 0 and by["Delta"]["layer"] == 0
        and by["Alpha"]["layer"] == 1 and by["Beta"]["layer"] == 1)
    tokens, book = load_ui_tokens()
    page = render_html(res, "fixture", tokens, book)
    after_root = page.split(":root{", 1)[1].split("}", 1)[1]
    chk("⑥ 單檔 HTML:原生 SVG · 零外部 script / link / 網址 · 顏色只用 var(--token)(:root 以外沒有 #hex)· 熱點膠囊與循環資料都在",
        "<svg" in page and "<script src" not in page and "<link" not in page
        and not re.search(r"https?://(?!www\.w3\.org/2000/svg)", page) and not re.search(r"#[0-9a-fA-F]{3,6}\b", after_root)
        and 'data-id="Alpha"' in page and '"cycle": true' in page and book is not None, book)
    chk("⑥b 字型只用鎖定 token:font-size / font-weight / line-height 一律 var(--token)、沒有字面值(Codex P1)· 用到的 token 都在 TOKENS_USED",
        not re.search(r"(font-size|font-weight|line-height)\s*:\s*[0-9]", page)
        and all(t in TOKENS_USED for t in re.findall(r"var\(--([a-z0-9-]+)\)", page)),
        sorted(set(re.findall(r"var\(--([a-z0-9-]+)\)", page)) - set(TOKENS_USED)))
    css = page.split("<style>", 1)[-1].split("</style>", 1)[0]
    css = re.sub(r":root\s*\{[^}]*\}", "", css)          # :root 裡是模板 token 本身的值,不算頁面字面值
    chk("⑥c 版面只用鎖定 token:CSS 沒有任何 px 字面值(間距 / 寬度 / 斷點都由 var(--pad) 推)· pad 在 TOKENS_USED(Codex P1)",
        not re.search(r"\d\s*px", css) and "@media" not in css and "pad" in TOKENS_USED, re.findall(r"[^;{]*\d\s*px[^;}]*", css)[:3])
    fx = _fixture()
    fx["links"] += [{"source": "c", "target": "x", "relation": "imports", "source_file": "pkg/Gamma.py"} for _ in range(6)]
    chk("⑥d 目標在排除夾(references / intake)的邊整條不算,也不灌進外部記數(Codex P2)",
        build_family_graph(fx)["ext"] == fg["ext"], (build_family_graph(fx)["ext"], fg["ext"]))
    chk("⑥e 力導向開跑前先給確定性的錯位(打破全部同一條水平線的對稱;Codex P2)",
        re.search(r"guides\(false\);\s*N\.forEach\(\(n,i\)=>\{n\.x\+=[^}]*n\.y\+=", page) is not None)
    r2 = analyse(fg, top=2)
    chk("⑦ 前 N 名:--top 2 只畫兩個節點、數字照全量算", r2["shown"] == 2 and r2["families"] == 4, (r2["shown"], r2["families"]))
    with tempfile.TemporaryDirectory(prefix="mdl280_103_") as td:
        g = Path(td) / "graph.json"
        g.write_text(json.dumps(_fixture()), encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main(["graphify", "atlas", "--graph", str(g), "--out", str(Path(td) / "a.html")])
        chk("⑧ 動詞 graphify atlas:寫出 HTML + atlas.json · 有循環邊 → rc 2(黃,照實)· [計] 行", rc == 2 and (Path(td) / "a.html").is_file()
            and (Path(td) / "a.json").is_file() and "[計]" in buf.getvalue(), (rc, buf.getvalue()[-200:]))
        with contextlib.redirect_stdout(io.StringIO()):
            rc2 = main(["graphify", "atlas", "--graph", str(Path(td) / "none.json")])
        chk("⑨ 圖不在 → GRAY rc 2,不造假頁", rc2 == 2 and not (Path(td) / "ATLAS_latest.html").exists())
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑩ 前版 v0102 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    pr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    chk("⑪ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, pr.returncode == 0, pr.stdout[-300:])
    good = all(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
