#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_VCGCToolBoard v0102 — 薄尾(v0100 · v0101 一字不動):map 動詞 = VCGC 工具串接地圖(流程圖 · 缺口矩陣 · 卡片 · AI 用 Mermaid)

操作員 2026-11-30:「vcgc 的工具很多 很多功能組裝好 很多只有動詞 如何善用流程圖 卡片 矩陣等視覺化方式顯示他的串接
  引導 ai 使用 顯示不足功能 plotly seaborn 動態更新連結」「完善上述功能視覺化檢視」。
map 只讀三本冊(不另立正本):工作流冊尾版(VCGC-WKF* 的步 · 引擎 · 動詞)× 盤點冊尾版(coverage.workflow 站)× 鎖冊(省 Token 工具)。
每一步判一個狀態(燈 = 看板原本的四色,不加新色):
  READY      引擎家族在 · 動詞字樣在家族任一版的語法樹(字串常數 / 定義名)裡 · 盤點冊有站        → 綠
  VERB_ONLY  引擎家族在,但動詞字樣在語法樹裡找不到(只有冊上的動詞,程式裡沒看到)           → 黃
  UNCOVERED  引擎與動詞都在,盤點冊沒有這一步的站(沒人實測)                                 → 黃
  MISSING    冊上寫的引擎檔一支都找不到                                                    → 紅
  MANUAL     步沒有引擎(人工步 / PS 一步)                                                    → 灰
輸出(VIA_Reports/vcgc/,不入倉):
  TOOLMAP_latest.json  節點 · 邊 · 缺口(gaps 只列黃紅,附「補什麼」)
  TOOLMAP_latest.mmd   給 AI 讀的 Mermaid(每個工作流一行鏈,缺口步標 ⚠;不讀整張圖也知道先後與斷點)
  TOOLMAP_latest.html  Plotly 流程圖(工作流 → 引擎家族,線色 = 狀態)+ 缺口熱力矩陣(工作流 × 狀態)+ 卡片網格;
                       點流程圖或矩陣的工作流 → 卡片只留那條流程用到的家族;每張缺口卡有「複製給 AI 的補齊指令」鈕。
                       Plotly 不在 → 同一份資料改出純表格(不缺內容)。--png 另出 seaborn 快照 TOOLMAP_gap.png(缺 seaborn = 灰)。
  --watch [--interval 秒]  三本冊任何一本換版或改動就重建;頁面帶自動重新整理(預設 15 秒)。
顏色字體全取 v0100 看板的 CSS(視覺鎖定:不新增任何色碼)。不出網 · 不執行被掃的檔(只 ast.parse)· 不寫任何冊。
用法:map [--root <VIA 根>] [--no-write] [--png] [--watch [--interval 10]] [--open] · 其餘照 v0101 / v0100 · --selftest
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

import ast
import glob
import html
import importlib.util
import json
import re
import sys
import time
import warnings
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve()
STEM = "VIA_VCGCToolBoard"
TAG = "VIA_VCGCToolBoard v0102"
VERBS = ("run", "vrnvdf", "map", "--selftest")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_v0102", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0101
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
VIA = PRIOR.VIA
BASE = vars(PRIOR).get("PRIOR") or PRIOR                       # v0100(CSS 在這)
CSS = getattr(BASE, "CSS", "")
STATUS = ("READY", "VERB_ONLY", "UNCOVERED", "MISSING", "MANUAL")
LAMP = {"READY": "g", "VERB_ONLY": "y", "UNCOVERED": "y", "MISSING": "r", "MANUAL": "n"}
FIX = {"VERB_ONLY": "在家族新版號檔把這個動詞接上(或冊上的動詞改成程式裡的實名),出新版號、前版不動",
       "UNCOVERED": "盤點冊出新版號,coverage.workflow 加這一步的站(--selftest 或 handoff 案)",
       "MISSING": "冊上的引擎檔不在:確認檔名 / 版號,或冊上改指現役家族(出冊新版號)"}


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def css_color(var: str, css: str = CSS) -> str:
    """從看板 CSS 取色(視覺鎖定:只讀既有色碼,不新增)。"""
    m = re.search(r"--%s:(#[0-9a-fA-F]{3,8})" % re.escape(var), css)
    return m.group(1) if m else "#7a8290"


def _tail_book(via: Path, family: str):
    hits = [p for p in (via / "supportive modules" / "registry").glob(family + "_v*.json") if _vnum(p) >= 0]
    return max(hits, key=_vnum) if hits else None


def _family_files(via: Path, pattern: str) -> list:
    """引擎欄是 glob(…_v*.py);也接受精確檔名。回整個家族(各版)。"""
    pat = pattern if any(c in pattern for c in "*?[") else re.sub(r"_v\d{4}(\.\w+)$", r"_v*\1", pattern)
    hits = sorted(Path(p) for p in glob.glob(str(via / pat)))
    if not hits:
        hits = sorted(Path(p) for p in glob.glob(str(via / "**" / Path(pat).name), recursive=True))[:40]
    return hits


def _file_like(eg: str) -> bool:
    """冊上的引擎欄是不是倉裡的檔(.py / .ps1 / .psm1 / .json);外部工具(git · playwright · 瀏覽器)不算。"""
    return bool(re.search(r"\.(py|ps1|psm1|json)$", str(eg).strip()))


_SYMS: dict = {}


def _symbols(files: list) -> set:
    """家族各版語法樹裡的字串常數與定義名(不執行檔;.ps1 只取 function 名與字串)。"""
    out = set()
    for f in files:
        key = (str(f), f.stat().st_mtime if f.exists() else 0)
        if key not in _SYMS:
            s = set()
            try:
                src = f.read_text(encoding="utf-8", errors="replace")
                if f.suffix == ".py":
                    with warnings.catch_warnings():                   # 被掃的舊檔有無效跳脫:只讀語法樹,不把警告印出來
                        warnings.simplefilter("ignore")
                        tree = ast.parse(src)
                    for n in ast.walk(tree):
                        if isinstance(n, ast.Constant) and isinstance(n.value, str) and len(n.value) < 80:
                            s.add(n.value.strip())
                        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)):
                            s.add(n.name)
                else:
                    s |= set(re.findall(r"function\s+(?:global:)?([\w-]+)", src)) | set(re.findall(r"['\"]([\w\- ]{1,40})['\"]", src))
            except (OSError, SyntaxError, ValueError):
                pass
            _SYMS[key] = s
        out |= _SYMS[key]
    return out


def verb_tokens(verb) -> list:
    """冊上的動詞欄(自由文字)→ 要在程式裡找得到的字樣:每段第一個字;(預設)/ 帶圈數字 / 中文說明不算。"""
    if not verb or not isinstance(verb, str):
        return []
    toks = []
    for seg in re.split(r"\s*[|·;,/]\s*", verb):
        seg = re.sub(r"\([^)]*\)|\uff08[^\uff09]*\uff09|\[[^\]]*\]|<[^>]*>", " ", seg).strip()
        words = re.findall(r"--?[A-Za-z][\w-]*|[A-Za-z][\w-]*", seg)[:2]     # 第一個字 + 第二個字(「ssot panorama」這種子動詞)
        if words:
            toks.append(" ".join(words))
    return toks


def _found(tok: str, syms: set) -> bool:
    return any(_found1(w, syms) for w in tok.split())


def _found1(tok: str, syms: set) -> bool:
    t = tok.lstrip("-")
    if t.startswith("via-") and (t[4:] in syms or t[4:].replace("-", "_") in syms):
        return True
    if tok in syms or t in syms or ("--" + t) in syms or t.replace("-", "_") in syms:
        return True
    return any(s.split()[:1] == [tok] or s.split()[:1] == [t] for s in syms if " " in s)


def _station(v):
    """盤點冊 coverage.workflow 的值有字串也有物件(station / by)。"""
    return v if isinstance(v, str) else ((v or {}).get("station") or (v or {}).get("by"))


def build_map(via: Path = VIA, wf_path: Path | None = None, inv_path: Path | None = None, lock_path: Path | None = None) -> dict:
    """三本冊 → 節點(步 / 家族)· 邊(工作流內步序 · 步 → 家族)· 缺口。"""
    wf_path = wf_path or _tail_book(via, "VIA_Workflow_VCGC_SSOT")
    inv_path = inv_path or _tail_book(via, "VIA_VCGC_FunctionInventory_SSOT")
    lock_path = lock_path or (via / "supportive modules" / "registry" / "VIA_ToolVersion_Lock_v0100.json")
    wf = json.loads(Path(wf_path).read_text(encoding="utf-8")) if wf_path and Path(wf_path).is_file() else {"workflows": []}
    inv = json.loads(Path(inv_path).read_text(encoding="utf-8")) if inv_path and Path(inv_path).is_file() else {}
    cov = ((inv.get("coverage") or {}).get("workflow") or {})
    steps, edges, fams = [], [], {}
    for w in wf.get("workflows") or []:
        prev = None
        for s in w.get("steps") or []:
            engines = s.get("engine")
            engines = engines if isinstance(engines, list) else ([engines] if engines else [])
            files, fam_names, fam_tail = [], [], {}
            for eg in engines:
                ff = _family_files(via, eg)
                files += ff
                fn = re.sub(r"_v\*?\d*\.\w+$|\.\w+$", "", Path(eg).name).rstrip("_v").rstrip("*").rstrip("_")
                fam_names.append(fn)
                fam_tail[fn] = max((f.name for f in ff), key=lambda n: _vnum(Path(n)), default=None)
            toks = verb_tokens(s.get("verb"))
            if not engines or not any(_file_like(eg) for eg in engines):
                st = "MANUAL"                                          # 沒有引擎,或引擎是外部工具(git · playwright · 瀏覽器 · sha256sum)
            elif not files:
                st = "MISSING"
            elif toks and not any(_found(t, _symbols(files)) for t in toks):
                st = "VERB_ONLY"
            elif s.get("code") not in cov:
                st = "UNCOVERED"
            else:
                st = "READY"
            row = {"wf": w.get("code"), "wf_alias": w.get("alias"), "code": s.get("code"), "alias": s.get("alias"),
                   "name": (s.get("name") or "")[:120], "families": fam_names, "verb": s.get("verb"), "tokens": toks,
                   "status": st, "station": _station(cov.get(s.get("code"))),
                   "tail": max((f.name for f in files), key=lambda n: _vnum(Path(n)), default=None)}
            steps.append(row)
            if prev:
                edges.append({"from": prev, "to": row["code"], "wf": w.get("code")})
            prev = row["code"]
            for fn in fam_names:
                c = fams.setdefault(fn, {"family": fn, "tail": fam_tail.get(fn), "workflows": set(), "verbs": set(), "worst": "READY"})
                c["workflows"].add(w.get("code"))
                c["verbs"].update(toks)
                order = ["READY", "MANUAL", "UNCOVERED", "VERB_ONLY", "MISSING"]
                if order.index(st) > order.index(c["worst"]):
                    c["worst"] = st
    lock = json.loads(lock_path.read_text(encoding="utf-8")) if lock_path.is_file() else {}
    tools = [{"family": k, "path": (v or {}).get("path") if isinstance(v, dict) else None} for k, v in lock.items() if isinstance(v, dict) and v.get("path")]
    gaps = [{"wf": r["wf"], "step": r["code"], "status": r["status"], "families": r["families"], "verb": r["verb"],
             "fix": FIX[r["status"]],
             "ai_prompt": "VCGC 缺口 %s %s(%s):%s。照 CLAUDE.md 選動作順序與 REQ304 輸出極簡梯補,出新版號、前版不動、走註冊鏈。"
                          % (r["code"], r["status"], " · ".join(r["families"]) or "無引擎", FIX[r["status"]])}
            for r in steps if r["status"] in FIX]
    counts = {s: sum(1 for r in steps if r["status"] == s) for s in STATUS}
    return {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sources": {"workflow": str(wf_path), "inventory": str(inv_path),
            "lock": str(lock_path)}, "counts": counts, "steps": steps, "edges": edges,
            "families": [dict(v, workflows=sorted(v["workflows"]), verbs=sorted(v["verbs"])) for v in sorted(fams.values(), key=lambda x: x["family"])],
            "tools": tools, "gaps": gaps,
            "three": {"should": len(steps), "done": len(steps), "skipped": 0}}


def to_mermaid(m: dict, max_lines: int = 400) -> str:
    """給 AI 讀的極簡鏈:每個工作流一行,缺口步加 ⚠ 與狀態。"""
    by = {}
    for r in m["steps"]:
        by.setdefault(r["wf"], []).append(r)
    lines = ["%%%% VCGC 工具串接(%s)· 步 %d · 綠 %d · 缺口 %d" % (m["at"], len(m["steps"]), m["counts"]["READY"], len(m["gaps"])), "flowchart LR"]
    for wf, rows in by.items():
        chain = " --> ".join('%s["%s%s"]' % (re.sub(r"\W", "_", r["code"] or "x"), (r["alias"] or r["code"] or "?")[:28],
                                             "" if r["status"] in ("READY", "MANUAL") else " ⚠" + r["status"]) for r in rows)
        lines.append("  %%%% %s" % wf)
        lines.append("  " + chain)
        if len(lines) >= max_lines:
            lines.append("  %% …(截斷;全文看 TOOLMAP_latest.json)")
            break
    return "\n".join(lines) + "\n"


def _plotly_parts(m: dict):
    """Plotly 流程圖(工作流 → 家族)+ 缺口熱力矩陣;Plotly 不在 → None。"""
    try:
        import plotly.graph_objects as go  # noqa: PLC0415
    except ImportError:
        return None
    col = {s: css_color(LAMP[s]) for s in STATUS}
    wfs = sorted({r["wf"] for r in m["steps"]})
    fams = sorted({f for r in m["steps"] for f in r["families"]} | {"(人工步)"})
    idx = {n: i for i, n in enumerate(wfs + fams)}
    agg = {}
    for r in m["steps"]:
        for f in (r["families"] or ["(人工步)"]):
            k = (r["wf"], f, r["status"])
            agg[k] = agg.get(k, 0) + 1
    link = {"source": [], "target": [], "value": [], "color": [], "label": []}
    for (w, f, st), n in agg.items():
        link["source"].append(idx[w]); link["target"].append(idx[f]); link["value"].append(n)
        link["color"].append(col[st]); link["label"].append(st)
    sankey = go.Figure(go.Sankey(node={"label": wfs + fams, "pad": 6, "thickness": 10, "color": css_color("line")},
                                 link=link, arrangement="snap"))
    sankey.update_layout(height=max(500, 14 * len(wfs)), margin={"l": 4, "r": 4, "t": 4, "b": 4},
                         paper_bgcolor="rgba(0,0,0,0)", font={"size": 11})
    heat = go.Figure()
    for st in STATUS:                                                   # 每一欄用自己的燈色(看板 CSS 變數),0 = 卡片底色
        z = [[sum(1 for r in m["steps"] if r["wf"] == w and r["status"] == st)] for w in wfs]
        heat.add_trace(go.Heatmap(z=z, x=[st], y=wfs, colorscale=[[0, css_color("card")], [1, col[st]]], zmin=0,
                                  zmax=max(1, max(v[0] for v in z)), text=z, texttemplate="%{text}", showscale=False,
                                  xgap=1, ygap=1, hovertemplate="%{y} · %{x}:%{z}<extra></extra>"))
    heat.update_xaxes(type="category", categoryorder="array", categoryarray=list(STATUS))
    heat.update_layout(height=max(420, 16 * len(wfs)), margin={"l": 4, "r": 4, "t": 4, "b": 4},
                       paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font={"size": 11}, yaxis={"autorange": "reversed"})
    return (sankey.to_html(full_html=False, include_plotlyjs=True, div_id="vcgc-sankey"),
            heat.to_html(full_html=False, include_plotlyjs=False, div_id="vcgc-heat"))


EXTRA_CSS = """
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:8px}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:8px;font-size:12px;overflow-wrap:anywhere}
.card b{font-size:13px}.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;vertical-align:middle;flex:none}
.dot.g{background:var(--g)}.dot.y{background:var(--y)}.dot.r{background:var(--r)}.dot.n{background:var(--n)}
.card button{margin-top:6px;font:inherit;font-size:11px;border:1px solid var(--line);background:var(--bg);color:var(--fg);border-radius:6px;padding:2px 8px;cursor:pointer}
.mute{color:var(--mute)}.hidden{display:none}.bar{display:flex;flex-wrap:wrap;gap:12px;margin:8px 0}
table.gaps{border-collapse:collapse;width:100%;font-size:12px}table.gaps td,table.gaps th{border:1px solid var(--line);padding:3px 6px;text-align:left;overflow-wrap:anywhere}
"""

JS = """
<script>
function vcgcFilter(wf){document.querySelectorAll('.card').forEach(function(c){c.classList.toggle('hidden', wf && (c.dataset.wf||'').split(' ').indexOf(wf)<0)});
 var t=document.getElementById('flt'); if(t){t.textContent = wf ? ('只顯示 '+wf+' 用到的家族 · 點空白處還原') : '全部家族'}}
function vcgcCopy(b){var p=b.getAttribute('data-p'); if(navigator.clipboard){navigator.clipboard.writeText(p)}; b.textContent='已複製'}
window.addEventListener('load',function(){
 var s=document.getElementById('vcgc-sankey'), h=document.getElementById('vcgc-heat');
 if(s&&s.on){s.on('plotly_click',function(d){var p=d.points&&d.points[0]; var lb=p&&(p.label||(p.source&&p.source.label)); if(lb&&/^[A-Z]+-WKF/.test(lb)){vcgcFilter(lb)}})}
 if(h&&h.on){h.on('plotly_click',function(d){var p=d.points&&d.points[0]; if(p){vcgcFilter(p.y)}})}
 document.getElementById('reset').addEventListener('click',function(){vcgcFilter('')});
});
</script>
"""


def to_html_map(m: dict, refresh: int = 0, plotly_parts=None) -> str:
    e = html.escape
    parts = _plotly_parts(m) if plotly_parts is None else plotly_parts
    c = m["counts"]
    head = ("<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            + ("<meta http-equiv='refresh' content='%d'>" % refresh if refresh else "")
            + "<title>VCGC 工具串接地圖</title><style>%s%s</style></head><body><main style='padding:12px'>" % (CSS, EXTRA_CSS))
    out = [head, "<h1 style='font-size:18px;margin:4px 0'>VCGC 工具串接地圖</h1>",
           "<div class='bar'>%s</div>" % " ".join("<span><span class='dot %s'></span>%s %d</span>" % (LAMP[s], s, c[s]) for s in STATUS),
           "<p class='mute'>%s · 步 應掃 %d · 已掃 %d · 略過 %d · 來源:工作流冊 %s · 盤點冊 %s</p>"
           % (e(m["at"]), m["three"]["should"], m["three"]["done"], m["three"]["skipped"], e(Path(m["sources"]["workflow"]).name), e(Path(m["sources"]["inventory"]).name))]
    if parts:
        out += ["<h2 style='font-size:15px'>① 串接流程圖(工作流 → 引擎家族 · 線色 = 狀態 · 點工作流篩卡片)</h2>", parts[0],
                "<h2 style='font-size:15px'>② 缺口矩陣(工作流 × 狀態 · 點格子篩卡片)</h2>", parts[1]]
    else:
        out.append("<p class='mute'>Plotly 不在這個境:流程圖與矩陣改出表格(內容相同)。</p>")
        out.append("<table class='gaps'><tr><th>工作流</th>%s</tr>%s</table>" % ("".join("<th>%s</th>" % s for s in STATUS), "".join(
            "<tr><td><a href='#' onclick=\"vcgcFilter('%s');return false\">%s</a></td>%s</tr>" % (e(w), e(w), "".join(
                "<td>%d</td>" % sum(1 for r in m["steps"] if r["wf"] == w and r["status"] == s) for s in STATUS))
            for w in sorted({r["wf"] for r in m["steps"]}))))
    out.append("<h2 style='font-size:15px'>③ 缺口清單(黃 / 紅 · %d 項 · 每項附給 AI 的補齊指令)</h2>" % len(m["gaps"]))
    out.append("<table class='gaps'><tr><th>燈</th><th>步</th><th>家族</th><th>冊上動詞</th><th>補什麼</th><th></th></tr>%s</table>" % "".join(
        "<tr><td><span class='dot %s'></span>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td><button data-p='%s' onclick='vcgcCopy(this)'>複製給 AI</button></td></tr>"
        % (LAMP[g["status"]], g["status"], e(g["step"]), e(" · ".join(g["families"])), e(str(g["verb"])[:80]), e(g["fix"]), e(g["ai_prompt"]))
        for g in m["gaps"]))
    out.append("<h2 style='font-size:15px'>④ 家族卡片 <span id='flt' class='mute'>全部家族</span> <button id='reset'>全部</button></h2><div class='cards'>")
    for f in m["families"]:
        out.append("<div class='card' data-wf='%s'><span class='dot %s'></span><b>%s</b><div class='mute'>%s</div><div>動詞:%s</div><div class='mute'>用在:%s</div></div>"
                   % (e(" ".join(f["workflows"])), LAMP[f["worst"]], e(f["family"]), e(f.get("tail") or "尾版不在"),
                      e(" · ".join(f["verbs"]) or "(冊上沒寫)"), e(" · ".join(f["workflows"]))))
    for t in m["tools"]:
        out.append("<div class='card' data-wf=''><span class='dot g'></span><b>鎖冊工具 · %s</b><div class='mute'>%s</div></div>" % (e(t["family"]), e(Path(t["path"] or "").name)))
    out.append("</div><p class='mute'>給 AI:讀 TOOLMAP_latest.mmd(鏈與斷點)與 TOOLMAP_latest.json 的 gaps,不讀整張頁。</p></main>%s</body></html>" % JS)
    return "".join(out)


def gap_png(m: dict, path: Path) -> str:
    """seaborn 快照(缺口矩陣);seaborn / matplotlib 不在 → 回 GRAY 原因。"""
    try:
        import matplotlib  # noqa: PLC0415
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # noqa: PLC0415
        import seaborn as sns  # noqa: PLC0415
    except ImportError as ex:
        return "GRAY:%s 不在這個境" % ex.name
    wfs = sorted({r["wf"] for r in m["steps"]})
    z = [[sum(1 for r in m["steps"] if r["wf"] == w and r["status"] == s) for s in STATUS] for w in wfs]
    fig, ax = plt.subplots(figsize=(7, max(4, 0.22 * len(wfs))))
    sns.heatmap(z, annot=True, fmt="d", cbar=False, xticklabels=list(STATUS), yticklabels=wfs, ax=ax,
                cmap=sns.light_palette(css_color("y"), as_cmap=True), linewidths=0.5, linecolor=css_color("line"))
    ax.tick_params(labelsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return "OK"


def run_map(via: Path = VIA, no_write: bool = False, png: bool = False, refresh: int = 0, out: Path | None = None) -> dict:
    m = build_map(via)
    out = out or (via / "VIA_Reports" / "vcgc")
    res = {"counts": m["counts"], "gaps": len(m["gaps"]), "files": []}
    if not no_write:
        out.mkdir(parents=True, exist_ok=True)
        for name, text in (("TOOLMAP_latest.json", json.dumps(m, ensure_ascii=False, indent=1)),
                           ("TOOLMAP_latest.mmd", to_mermaid(m)), ("TOOLMAP_latest.html", to_html_map(m, refresh))):
            tmp = out / (name + ".sdd_tmp")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(out / name)
            res["files"].append(str(out / name))
        if png:
            res["png"] = gap_png(m, out / "TOOLMAP_gap.png")
    return res


def _sources_sig(via: Path) -> str:
    paths = [_tail_book(via, "VIA_Workflow_VCGC_SSOT"), _tail_book(via, "VIA_VCGC_FunctionInventory_SSOT"),
             via / "supportive modules" / "registry" / "VIA_ToolVersion_Lock_v0100.json"]
    return "|".join("%s:%s" % (p, p.stat().st_mtime if p and p.exists() else 0) for p in paths)


def watch(via: Path = VIA, interval: float = 10, refresh: int = 15, png: bool = False, rounds: int = 0, say=print) -> int:
    """三本冊換版或改動就重建(標準庫輪詢,不靠 watchdog);rounds = 0 表示一直跑到 Ctrl+C。"""
    last, n = None, 0
    try:
        while True:
            sig = _sources_sig(via)
            if sig != last:
                r = run_map(via, png=png, refresh=refresh)
                say("[%s] 重建 · %s · 缺口 %d" % (datetime.now().strftime("%H:%M:%S"), r["counts"], r["gaps"]))
                last = sig
            n += 1
            if rounds and n >= rounds:
                return 0
            time.sleep(max(1.0, interval))
    except KeyboardInterrupt:
        return 0


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["map"]:
        root = a[a.index("--root") + 1] if "--root" in a else None
        via = Path(root).resolve() if root else VIA
        if (via / "VeritasIntelligenceAnalytics").is_dir():
            via = via / "VeritasIntelligenceAnalytics"
        if "--watch" in a:
            iv = float(a[a.index("--interval") + 1]) if "--interval" in a else 10
            return watch(via, interval=iv, png="--png" in a)
        r = run_map(via, no_write="--no-write" in a, png="--png" in a)
        c = r["counts"]
        print("[VCGC 工具地圖] 步 %d · READY %d · VERB_ONLY %d · UNCOVERED %d · MISSING %d · MANUAL %d · 缺口 %d"
              % (sum(c.values()), c["READY"], c["VERB_ONLY"], c["UNCOVERED"], c["MISSING"], c["MANUAL"], r["gaps"]), flush=True)
        for f in r["files"]:
            print("  " + f, flush=True)
        if r.get("png"):
            print("  TOOLMAP_gap.png · " + r["png"], flush=True)
        if "--open" in a and r["files"]:
            import webbrowser  # noqa: PLC0415
            webbrowser.open(Path(r["files"][-1]).as_uri())
        return 0 if not (c["MISSING"] or c["VERB_ONLY"] or c["UNCOVERED"]) else 2
    return PRIOR.main(a)


def selftest() -> int:
    import subprocess
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 零網路 · 不寫任何冊)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 動詞欄解析:取每段第一個字 · (預設)/ [選項] / 中文說明不算",
        verb_tokens("read | slice | digest | pack") == ["read", "slice", "digest", "pack"]
        and verb_tokens("(預設)· --record") == ["--record"] and verb_tokens("registry-sync [--apply] · --apply") == ["registry-sync", "--apply"]
        and verb_tokens("ssot panorama [--full]") == ["ssot panorama"] and _found("via-boot", {"boot"}) and not _found("via-zz", {"boot"})
        and not _file_like("git · GitHub PR") and _file_like("a/CGC_X_v*.py")
        and verb_tokens(None) == [] and verb_tokens("⑦") == [])
    with tempfile.TemporaryDirectory() as td:
        via = Path(td) / "VeritasIntelligenceAnalytics"
        reg = via / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        (reg / "CGC_MDL900_Good_v0100.py").write_text('VERBS = ("scan", "--apply")\ndef scan():\n    return 1\n', encoding="utf-8")
        (reg / "CGC_MDL901_Thin_v0100.py").write_text('X = "page"\n', encoding="utf-8")
        (reg / "CGC_MDL901_Thin_v0101.py").write_text('Y = 1\n', encoding="utf-8")
        (reg / "VIA_ToolVersion_Lock_v0100.json").write_text(json.dumps({"token": {"path": "x/CGC_MDL158_A_v0125.py"}}), encoding="utf-8")
        wf = {"workflows": [{"code": "VCGC-WKF900", "alias": "a", "steps": [
            {"code": "VCGC-WKF900-STP001", "alias": "ok", "engine": "supportive modules/registry/CGC_MDL900_Good_v*.py", "verb": "scan · --apply"},
            {"code": "VCGC-WKF900-STP002", "alias": "thin", "engine": "supportive modules/registry/CGC_MDL901_Thin_v*.py", "verb": "page"},
            {"code": "VCGC-WKF900-STP003", "alias": "only", "engine": "supportive modules/registry/CGC_MDL900_Good_v*.py", "verb": "frobnicate"},
            {"code": "VCGC-WKF900-STP004", "alias": "gone", "engine": "supportive modules/registry/CGC_MDL999_Gone_v*.py", "verb": "run"},
            {"code": "VCGC-WKF900-STP005", "alias": "hand", "engine": None, "verb": "⑦"},
            {"code": "VCGC-WKF900-STP006", "alias": "ext", "engine": "playwright(scratch x.js)", "verb": "node"}]}]}
        (reg / "VIA_Workflow_VCGC_SSOT_v0100.json").write_text(json.dumps(wf), encoding="utf-8")
        inv = {"coverage": {"workflow": {"VCGC-WKF900-STP001": {"station": "C-x"}, "VCGC-WKF900-STP003": {"station": "C-y"}}}}
        (reg / "VIA_VCGC_FunctionInventory_SSOT_v0100.json").write_text(json.dumps(inv), encoding="utf-8")
        m = build_map(via)
        st = {r["alias"]: r["status"] for r in m["steps"]}
        chk("③ 狀態判定:READY · 動詞在前版也算(thin 沒站 → UNCOVERED)· 動詞字樣找不到 → VERB_ONLY · 引擎不在 → MISSING · 無引擎 / 外部工具 → MANUAL",
            st == {"ok": "READY", "thin": "UNCOVERED", "only": "VERB_ONLY", "gone": "MISSING", "hand": "MANUAL", "ext": "MANUAL"}, st)
        chk("④ 缺口只列黃紅(3 項)· 每項有補什麼與給 AI 的指令 · 邊 = 工作流內步序(5 條)· 三數相符",
            len(m["gaps"]) == 3 and all(g["fix"] and g["ai_prompt"] for g in m["gaps"]) and len(m["edges"]) == 5
            and m["three"]["should"] == m["three"]["done"] == 6, (len(m["gaps"]), len(m["edges"])))
        mmd = to_mermaid(m)
        chk("⑤ Mermaid 給 AI:flowchart · 一個工作流一行鏈 · 缺口步帶 ⚠ 狀態", mmd.splitlines()[1] == "flowchart LR"
            and "⚠VERB_ONLY" in mmd and "⚠MISSING" in mmd and mmd.count("-->") == 5, mmd)
        page = to_html_map(m, refresh=15)
        plain = to_html_map(m, plotly_parts=False)
        chk("⑥ 頁面:Plotly 流程圖 + 矩陣 div · 點擊篩卡片 JS · 缺口「複製給 AI」鈕 · 自動重新整理 · Plotly 不在 → 表格版內容不缺",
            "vcgc-sankey" in page and "vcgc-heat" in page and "plotly_click" in page and "vcgcCopy" in page
            and "http-equiv='refresh' content='15'" in page and 'id="vcgc-sankey"' in page and 'id="vcgc-sankey"' not in plain and "VCGC-WKF900" in plain and "複製給 AI" in plain
            if _plotly_parts(m) else ("VCGC-WKF900" in plain), page[:200])
        css_new = set(re.findall(r"#[0-9a-fA-F]{3,8}\b", EXTRA_CSS + JS))
        chk("⑦ 視覺鎖定:新增的 CSS / JS 沒有任何新色碼,顏色只取看板 CSS 變數", not css_new and css_color("g").startswith("#"), css_new)
        out = Path(td) / "out"
        r = run_map(via, png=True, out=out)
        r2 = run_map(via, no_write=True, out=Path(td) / "none")
        n_say = []
        rc_w = watch(via, interval=1, rounds=1, say=n_say.append)
        chk("⑧ 落檔 json · mmd · html(原子換檔,無 .sdd_tmp 殘留)· --png seaborn(不在 = GRAY 照報)· --no-write 不落檔 · watch 一輪重建一次",
            len(r["files"]) == 3 and all(Path(f).is_file() for f in r["files"]) and not list(out.glob("*.sdd_tmp"))
            and (r.get("png") == "OK" and (out / "TOOLMAP_gap.png").is_file() or str(r.get("png", "")).startswith("GRAY"))
            and not r2["files"] and rc_w == 0 and len(n_say) == 1, (r, n_say))
    env = {"VIA_FROM_VCGC": "YES", "PYTHONUTF8": "1", "PATH": __import__("os").environ.get("PATH", "")}
    p = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=900)
    src = HERE.read_text(encoding="utf-8")
    names = {x.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for x in n.names} | \
            {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑨ 直接前版 v0101 自測 rc 0 · 第 3 行標記 · 語法樹真匯入加速器 · 不出網",
        p.returncode == 0 and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names), p.stdout[-300:])
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
