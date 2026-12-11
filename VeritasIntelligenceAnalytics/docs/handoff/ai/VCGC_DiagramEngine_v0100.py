#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_DiagramEngine v0100 — VCGC 繪圖引擎:Mermaid · Graphviz · Diagrams · D2 · React Flow + Plotly · Seaborn,視覺全取圖表視覺鎖冊。

操作員 2026-12-11 18:18:貼「VCGC · VRN 系統圖」頁 +「視覺鎖定 風格鎖定 顏色鎖定 HEADER 上鎖凍住」+ 五個繪圖工具;
裁示:出一本圖表視覺鎖冊 · 做繪圖引擎,搭配 PLOTLY SEABORN(VCGC-REQ383)。
缺口:VIA_VisualSpecLock / UI_FormatLock 只管表格頁,沒有圖;ToolBoard 只畫入口閘;沒有一支把五種繪圖後端與 Plotly / Seaborn 接起來 → 本檔。

規則:
  視覺 = 冊 `supportive modules/registry/VCGC_ChartVisualLock_SSOT` 尾版:先驗 lock_sha256(不符 = 紅、不出圖);
         頁面 CSS 只用 tokens(var(--…));圖的配色只用 series / sequential / lamps;HEADER 照鎖冊 header.html 三行(品牌 · 標題 · 說明)。
  後端 = 冊 `VCGC_DiagramEngine_SSOT` 尾版 backends(偵測 · 角色 · 所屬環境家族);沒裝 = 黃(該圖退成原文),React Flow = 灰(只產 nodes/edges JSON)。
  資料 = 只讀:工具鎖冊家族 · VIA_VCGC_ENG01 註冊冊(NLP 區 49 支)。不連外(Google 字型連結失敗就退系統字)、不碰 TA-Lib、不讀寫同意閘。
動詞:
  check                 後端燈(裝了沒 · 哪個環境家族)+ 視覺鎖冊驗證
  build [--open]        出 VIA_Reports/vcgc/diagram/DIAGRAM_latest.html + 各圖檔(.svg .png .mmd .dot .d2 .json)
  lock [--html <頁>]    驗鎖冊;給 --html 再驗那頁的 <style> 與內嵌 SVG 只用鎖冊色
  --selftest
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
import contextlib
import base64
import hashlib
import html
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import webbrowser
from collections import Counter, defaultdict
from pathlib import Path

TAG = "VCGC_DiagramEngine v0100"
HERE = Path(__file__).resolve().parent


def find_via(start: Path = HERE) -> Path:
    p = start
    while p.parent != p:
        if (p / "supportive modules").is_dir():
            return p
        p = p.parent
    return start


VIA = find_via()
REG = VIA / "supportive modules" / "registry"


def progress(pct: float, msg: str) -> None:
    print(f"[PROGRESS:{max(0, min(100, int(pct))):d}%] {msg}", file=sys.stderr, flush=True)


def _tail(folder: Path, stem: str) -> Path | None:
    c = sorted(folder.glob(f"{stem}_v*.json"), key=lambda p: int(m.group(1)) if (m := re.search(r"_v(\d{4})\.json$", p.name)) else -1)
    return c[-1] if c else None


# ---------------------------------------------------------------- 視覺鎖
def lock_digest(book: dict) -> str:
    canon = json.dumps({"tokens": book["tokens"], "header": book["header"]}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def load_lock(reg: Path = REG) -> dict:
    p = _tail(reg, "VCGC_ChartVisualLock_SSOT")
    if not p:
        raise FileNotFoundError("找不到 VCGC_ChartVisualLock_SSOT_v*.json")
    d = json.loads(p.read_text(encoding="utf-8"))
    d["_path"] = p.name
    d["_ok"] = lock_digest(d) == d.get("lock_sha256")
    return d


def load_book(reg: Path = REG) -> dict:
    p = _tail(reg, "VCGC_DiagramEngine_SSOT")
    if not p:
        raise FileNotFoundError("找不到 VCGC_DiagramEngine_SSOT_v*.json")
    d = json.loads(p.read_text(encoding="utf-8"))
    d["_path"] = p.name
    return d


def palette(lock: dict) -> set:
    t = lock["tokens"]
    vals = list(t["colors"].values()) + [v for k, v in t["lamps"].items() if v.startswith("#")] + t["series"] + t["sequential"]
    return {v.lower() for v in vals}


def css(lock: dict) -> str:
    t = lock["tokens"]
    v = [f"--{k.replace('_', '-')}:{c}" for k, c in t["colors"].items()]
    v += [f"--lamp-{k}:{c}" for k, c in t["lamps"].items() if c.startswith("#")]
    v += [f"--{k}:{f}" for k, f in t["fonts"].items() if k != "google_css"]
    v += [f"--{k.replace('_', '-')}:{s}" for k, s in t["sizes"].items()]
    root = ":root{" + ";".join(v) + ";color-scheme:light}"
    body = ("*{box-sizing:border-box;min-width:0}"
            "body{background:var(--bg);color:var(--txt);font:400 var(--fs)/var(--lh) var(--font);margin:0}"
            ".wrap{max-width:var(--max-width);margin:0 auto;padding-block:20px 40px;padding-left:max(16px,env(safe-area-inset-left,0px));"
            "padding-right:max(16px,env(safe-area-inset-right,0px));display:grid;gap:14px}"
            ".panel{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:14px;display:grid;gap:10px;align-content:start}"
            ".panel-head{display:flex;flex-wrap:wrap;align-items:baseline;justify-content:space-between;gap:6px 14px}"
            "h2{font:700 var(--fs-h)/1.3 var(--font);margin:0}"
            ".note{font-size:var(--fs-note);color:var(--dim)}"
            ".tag{font:400 var(--fs-note)/1.6 var(--mono);background:var(--chip);border:1px solid var(--hair);border-radius:4px;padding:0 6px;color:var(--ink2)}"
            ".scroll{overflow-x:auto}.tall{max-height:760px;overflow:auto;border:1px solid var(--hair);border-radius:6px}.fig svg{max-width:100%;height:auto}.fig img{max-width:min(100%,820px);height:auto}"
            "pre{font:400 var(--fs-note)/1.45 var(--mono);background:var(--chip);border:1px solid var(--hair);border-radius:6px;padding:8px;overflow-x:auto;margin:0}"
            "table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--hair);vertical-align:top}"
            "th{font-size:var(--fs-note);color:var(--dim);font-weight:700}"
            ".lamp{display:inline-block;width:9px;height:9px;border-radius:50%;background:var(--lamp-gray)}"
            ".L-GREEN{background:var(--lamp-green)}.L-YELLOW{background:var(--lamp-yellow)}.L-GRAY{background:var(--lamp-gray)}"
            ".L-RED{background:var(--lamp-red);animation:blink 1.2s steps(2,start) infinite}@keyframes blink{to{visibility:hidden}}"
            "@media (prefers-reduced-motion:reduce){.L-RED{animation:none}}"
            ".two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(360px,100%),1fr));gap:14px}")
    return root + body + lock["header"]["css"]


def font_stack(lock: dict) -> list:
    """鎖冊字型(CSS 堆疊)→ 字族名清單(照鎖冊順序,去引號)。各後端字型一律從這裡來,不在程式裡寫死字名。"""
    return [x.strip().strip('"\'') for x in lock["tokens"]["fonts"]["font"].split(",") if x.strip()]


def css_font(lock: dict) -> str:
    """給吃 CSS font-family 的後端(Mermaid · Plotly):鎖冊原字串。"""
    return lock["tokens"]["fonts"]["font"]


def plain_font(lock: dict) -> str:
    """給 Graphviz / Diagrams 的 fontname:同一份堆疊,不帶引號(dot 字串裡不能有引號)。"""
    return ", ".join(font_stack(lock))


def header(lock: dict, title: str, note: str) -> str:
    h = lock["header"]
    return h["html"].format(brand=html.escape(h["brand_text"]), title=html.escape(title), note=html.escape(note))


# ---------------------------------------------------------------- 後端偵測
def detect(book: dict) -> list:
    out = []
    for b in book["backends"]:
        d = b["detect"]
        clis = {c: shutil.which(c) for c in d.get("cli", [])}
        pys = {m: importlib.util.find_spec(m) is not None for m in d.get("py", [])}
        needs = {c: shutil.which(c) for c in d.get("needs", [])}
        r = b.get("render", {})                 # 渲染前提 = 引擎實際呼叫的東西(冊 render 欄);只裝 Python 包不算
        missing = ([r["cli"]] if r.get("cli") and not shutil.which(r["cli"]) else []) + \
                  [m for m in r.get("py", []) if importlib.util.find_spec(m) is None]
        if b["key"] == "reactflow":
            have, lamp = bool(clis.get("node")), "GRAY"
        else:
            have = bool(r) and not missing
            lamp = "GREEN" if have else "YELLOW"
        out.append({**{k: b[k] for k in ("key", "zh", "rank", "family", "role")}, "have": have, "lamp": lamp, "missing": missing,
                    "cli": {k: bool(v) for k, v in clis.items()}, "py": pys, "needs": {k: bool(v) for k, v in needs.items()}})
    return out


# ---------------------------------------------------------------- 資料(只讀)
def read_sources(book: dict, via: Path = VIA) -> dict:
    lock_p = via / book["sources"]["tool_lock"]
    reg_p = via / book["sources"]["eng01_registry"]
    fams = []
    if lock_p.is_file():
        d = json.loads(lock_p.read_text(encoding="utf-8"))
        for k, v in d.items():
            if isinstance(v, dict) and "path" in v:
                folder = Path(v["path"]).parent.name
                fams.append({"family": k, "file": Path(v["path"]).name, "folder": folder, "version": v.get("version", "")})
    mods = []
    if reg_p.is_file():
        r = json.loads(reg_p.read_text(encoding="utf-8"))
        mods = [{"id": m["id"], "kind": m["kind"], "cap": m["cap_tag"], "lib": m["lib"], "name": m["new_name"],
                 "n": len(m["functions"]) + sum(len(c["methods"]) for c in m["classes"])} for m in r.get("modules", [])]
    return {"families": fams, "modules": mods, "lock_path": str(lock_p), "reg_path": str(reg_p)}


def _q(s: str) -> str:
    return re.sub(r"[^\w]", "_", s)


# ---------------------------------------------------------------- 各後端出圖
def mermaid_text(src: dict, lock: dict) -> str:
    t = lock["tokens"]["colors"]
    lines = ["flowchart LR", f"  classDef fam fill:{t['chip']},stroke:{t['line']},color:{t['txt']}",
             f"  classDef grp fill:{t['sys_bg']},stroke:{t['seal']},color:{t['seal']}"]
    by = defaultdict(list)
    for f in src["families"]:
        by[f["folder"]].append(f)
    lines.append(f"  VCGC[\"VCGC 工具鎖冊 · {len(src['families'])} 家\"]:::grp")
    for folder, fs in sorted(by.items()):
        gid = "G_" + _q(folder)
        lines.append(f"  subgraph {gid}[\"{folder}\"]")
        for f in fs:
            lines.append(f"    {_q(f['family'])}[\"{f['family']}<br/>{f['version']}\"]:::fam")
        lines.append("  end")
        lines.append(f"  VCGC --> {gid}")
    return "\n".join(lines) + "\n"


def d2_text(src: dict, lock: dict) -> str:
    t = lock["tokens"]["colors"]
    out = ["direction: right", f"VCGC: \"VCGC 工具鎖冊\" {{style.fill: \"{t['sys_bg']}\"; style.stroke: \"{t['seal']}\"}}"]
    by = defaultdict(list)
    for f in src["families"]:
        by[f["folder"]].append(f)
    for folder, fs in sorted(by.items()):
        g = _q(folder)
        out.append(f"{g}: \"{folder}\" {{")
        for f in fs:
            out.append(f"  {_q(f['family'])}: \"{f['family']} {f['version']}\" {{style.fill: \"{t['chip']}\"; style.stroke: \"{t['line']}\"}}")
        out.append("}")
        out.append(f"VCGC -> {g}")
    return "\n".join(out) + "\n"


def dot_text(src: dict, lock: dict) -> str:
    t, s = lock["tokens"]["colors"], lock["tokens"]["series"]
    caps = sorted({m["cap"] for m in src["modules"]})
    col = {c: s[i % len(s)] for i, c in enumerate(caps)}
    o = ["digraph G {", f"  graph [rankdir=LR, bgcolor=\"transparent\", fontname=\"{plain_font(lock)}\", nodesep=0.12, ranksep=0.6];",
         f"  node [fontname=\"{plain_font(lock)}\", fontsize=9, color=\"{t['line']}\", fontcolor=\"{t['txt']}\", style=filled, fillcolor=\"{t['chip']}\"];",
         f"  edge [color=\"{t['mut2']}\", arrowsize=0.5];",
         f"  ENG01 [label=\"VIA_VCGC_ENG01\\nSystemManager\", shape=box, fillcolor=\"{t['sys_bg']}\", color=\"{t['seal']}\", fontcolor=\"{t['seal']}\"];"]
    for c in caps:
        o.append(f"  cap_{c} [label=\"{c}\", shape=box, style=\"filled,rounded\", fillcolor=\"{col[c]}\", fontcolor=\"{t['panel']}\", color=\"{col[c]}\"];")
        o.append(f"  ENG01 -> cap_{c};")
    for m in src["modules"]:
        shape = "box" if m["kind"] == "CLS" else "ellipse"
        o.append(f"  {_q(m['id'])} [label=\"{m['id'].replace('VIA_VCGC_', '')}\\n{m['lib']}\", shape={shape}];")
        o.append(f"  cap_{m['cap']} -> {_q(m['id'])} [color=\"{col[m['cap']]}\"];")
    return "\n".join(o) + "\n}\n"


def render_cli(cmd: list, text: str, suffix: str, timeout: int = 180, cfg: str = "") -> tuple[str | None, str]:
    with tempfile.TemporaryDirectory() as td:
        src = Path(td) / f"in{suffix}"
        dst = Path(td) / "out.svg"
        src.write_text(text, encoding="utf-8")
        (Path(td) / "cfg.json").write_text(cfg or "{}", encoding="utf-8")
        argv = [a.replace("{in}", str(src)).replace("{out}", str(dst)).replace("{cfg}", str(Path(td) / "cfg.json")) for a in cmd]
        try:
            cp = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        except (OSError, subprocess.SubprocessError) as ex:
            return None, f"{type(ex).__name__}: {ex}"
        if cp.returncode != 0 or not dst.is_file():
            return None, (cp.stderr or cp.stdout or "").strip()[-300:]
        return dst.read_text(encoding="utf-8"), ""


def locked_svg(svg: str | None, lock: dict) -> str | None:
    return clamp_colors(svg, lock)[0] if svg else svg


def strip_svg(svg: str) -> str:
    svg = re.sub(r"<\?xml[^>]*>|<!DOCTYPE[^>]*>|<!--.*?-->", "", svg, flags=re.S)
    return svg.strip()


def _rgb(h: str) -> tuple:
    h = h.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


_HEX = re.compile(r"(?<=[:\s\"'(,=])#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


# ---- SVG 色值:屬性(單 / 雙引號)· style="…" · <style> 宣告;hex / rgb(a) / hsl(a) / 色名一律正規化成 #rrggbb
_COLOR_ATTR = re.compile(r"""(?<![\w-])(fill|stroke|stop-color|flood-color|lighting-color|color)(\s*=\s*)(["'])(.*?)\3""", re.S)
_COLOR_DECL = re.compile(r"""(?<![\w-])(fill|stroke|stop-color|flood-color|lighting-color|color|background(?:-color)?|border(?:-[a-z]+)*-color|outline-color)(\s*:\s*)([^;}"'<>]+)""", re.I)
_TOKEN = re.compile(r"#[0-9a-fA-F]{3,8}\b|(?:rgba?|hsla?)\([^)]*\)|url\([^)]*\)|[A-Za-z][A-Za-z-]*")
_KEYWORDS = {"none", "transparent", "currentcolor", "inherit", "initial", "unset", "revert", "important", "solid", "dashed", "dotted", "context-fill", "context-stroke"}
_NAMES_MIN = {"black": "#000000", "white": "#ffffff", "red": "#ff0000", "green": "#008000", "blue": "#0000ff", "gray": "#808080",
              "grey": "#808080", "silver": "#c0c0c0", "yellow": "#ffff00", "orange": "#ffa500", "purple": "#800080", "navy": "#000080",
              "lightgray": "#d3d3d3", "lightgrey": "#d3d3d3", "darkgray": "#a9a9a9", "darkgrey": "#a9a9a9", "maroon": "#800000",
              "teal": "#008080", "olive": "#808000", "lime": "#00ff00", "aqua": "#00ffff", "fuchsia": "#ff00ff"}


def _named() -> dict:
    try:
        from matplotlib.colors import CSS4_COLORS          # 有 matplotlib 就用完整 CSS 色名表
        return {k.lower(): v.lower() for k, v in CSS4_COLORS.items()}
    except Exception:  # noqa: BLE001 — 沒有就用內建常見色名;不認得的色名照樣判越界(fail closed)
        return dict(_NAMES_MIN)


_NAMED = _named()


def norm_color(tok: str):
    """色值字樣 → '#rrggbb';不是顏色(none · url(#…) · 關鍵字)→ None;認不得的 → '?字樣'。"""
    t = tok.strip().lower()
    if not t or t in _KEYWORDS or t.startswith("url("):
        return None
    if t.startswith("#"):
        h = t[1:]
        if len(h) in (3, 4):
            return "#" + "".join(c * 2 for c in h[:3])
        if len(h) in (6, 8):
            return "#" + h[:6]
        return "?" + t
    m = re.fullmatch(r"(rgba?|hsla?)\((.*)\)", t)
    if m:
        parts = [x for x in re.split(r"[\s,/]+", m.group(2).strip()) if x]
        try:
            if m.group(1).startswith("rgb"):
                v = [round(float(x[:-1]) * 2.55) if x.endswith("%") else round(float(x)) for x in parts[:3]]
            else:
                import colorsys
                hh = float(parts[0].replace("deg", "")) / 360 % 1
                ss, ll = (float(x.rstrip("%")) / 100 for x in parts[1:3])
                v = [round(c * 255) for c in colorsys.hls_to_rgb(hh, ll, ss)]
            return "#" + "".join(f"{max(0, min(255, c)):02x}" for c in v)
        except (ValueError, IndexError):
            return "?" + t
    if t in _NAMED:
        return _NAMED[t]
    return "?" + t if re.fullmatch(r"[a-z][a-z-]*", t) else None


def svg_colors(svg: str) -> list:
    """SVG 裡每個上色值(屬性 + 宣告)拆成色值字樣後正規化;回 [(原字樣, 正規化)]。"""
    vals = [m.group(4) for m in _COLOR_ATTR.finditer(svg)] + [m.group(3) for m in _COLOR_DECL.finditer(svg)]
    out = []
    for v in vals:
        for tok in _TOKEN.findall(v):
            n = norm_color(tok)
            if n is not None:
                out.append((tok, n))
    return out


def clamp_colors(svg: str, lock: dict) -> tuple[str, int]:
    """後端自帶的預設色(Mermaid 主題 · D2 主題 · Graphviz 色名)一律換成鎖冊裡最近的那一色;回 (新 SVG, 換了幾處)。
    認不得的色名不動 → conform 照樣判紅(fail closed)。"""
    pal = sorted(palette(lock) | {"#ffffff"})
    rgbs = [(c, _rgb(c)) for c in pal]
    n = 0

    def nearest(hexv: str) -> str:
        r = _rgb(hexv)
        return min(rgbs, key=lambda t: sum((a - b) ** 2 for a, b in zip(t[1], r)))[0]

    def fix_value(v: str) -> str:
        nonlocal n

        def one(m):
            nonlocal n
            c = norm_color(m.group(0))
            if c is None or c.startswith("?") or (c in pal and m.group(0).lower() == c):
                return m.group(0)
            n += 1
            return nearest(c) if c not in pal else c
        return _TOKEN.sub(one, v)

    svg = _COLOR_ATTR.sub(lambda m: m.group(1) + m.group(2) + m.group(3) + fix_value(m.group(4)) + m.group(3), svg)
    svg = _COLOR_DECL.sub(lambda m: m.group(1) + m.group(2) + fix_value(m.group(3)), svg)
    return svg, n


def mermaid_config(lock: dict) -> str:
    t = lock["tokens"]["colors"]
    return json.dumps({"theme": "base", "themeVariables": {
        "background": t["panel"], "primaryColor": t["chip"], "primaryTextColor": t["txt"], "primaryBorderColor": t["line"],
        "secondaryColor": t["zebra"], "tertiaryColor": t["sys_bg"], "lineColor": t["mut2"], "textColor": t["txt"],
        "mainBkg": t["chip"], "nodeBorder": t["line"], "clusterBkg": t["zebra"], "clusterBorder": t["hair"],
        "titleColor": t["ink2"], "edgeLabelBackground": t["panel"], "fontFamily": css_font(lock)}})


def mpl_fonts(lock: dict) -> list:
    """鎖冊字型堆疊 → matplotlib font.family:只留本機真的有的字族(照鎖冊順序),最後一定接鎖冊的通用族(sans-serif)。"""
    from matplotlib import font_manager
    have = {f.name for f in font_manager.fontManager.ttflist}
    stack = font_stack(lock)
    generic = [x for x in stack if x in ("sans-serif", "serif", "monospace")] or ["sans-serif"]
    return [x for x in stack if x in have] + generic[:1]


def seaborn_png(src: dict, lock: dict) -> tuple[str | None, str]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import seaborn as sns
        from matplotlib.colors import LinearSegmentedColormap
        import pandas as pd
    except ImportError as ex:
        return None, f"缺 {ex.name}"
    t = lock["tokens"]
    df = pd.DataFrame(src["modules"])
    if df.empty:
        return None, "ENG01 註冊冊沒有模組"
    mat = df.pivot_table(index="cap", columns="lib", values="n", aggfunc="sum", fill_value=0)
    cmap = LinearSegmentedColormap.from_list("vl", t["sequential"])
    fams = mpl_fonts(lock)
    with matplotlib.rc_context({"font.family": fams}):   # 字型照鎖冊(PNG 頁面 CSS 管不到),只在這一張圖的範圍內
        fig, ax = plt.subplots(figsize=(6.4, 0.32 * len(mat) + 1.2), dpi=150)
        fig.patch.set_facecolor(t["colors"]["panel"])
        sns.heatmap(mat, annot=True, fmt="d", cmap=cmap, linewidths=0.5, linecolor=t["colors"]["hair"], cbar=False, ax=ax,
                    annot_kws={"fontsize": 7, "color": t["colors"]["txt"]})
        ax.set_xlabel("source lib", fontsize=8, color=t["colors"]["dim"])
        ax.set_ylabel("capability", fontsize=8, color=t["colors"]["dim"])
        ax.tick_params(labelsize=7, colors=t["colors"]["ink2"])
        buf = io.BytesIO()
        fig.tight_layout()
        fig.savefig(buf, format="png", facecolor=fig.get_facecolor())
        plt.close(fig)
    note = "" if fams[0] != "sans-serif" else "本機沒有鎖冊字族,用鎖冊最後的通用族 sans-serif"
    return base64.b64encode(buf.getvalue()).decode("ascii"), note


def plotly_div(src: dict, lock: dict) -> tuple[str | None, str]:
    try:
        import plotly.graph_objects as go
    except ImportError as ex:
        return None, f"缺 {ex.name}"
    t = lock["tokens"]
    caps = sorted({m["cap"] for m in src["modules"]})
    col = {c: t["series"][i % len(t["series"])] for i, c in enumerate(caps)}
    ids, labels, parents, values, colors = ["NLP"], ["NLP 區"], [""], [0], [t["colors"]["sys_bg"]]
    for c in caps:
        ids.append(c)
        labels.append(c)
        parents.append("NLP")
        values.append(0)
        colors.append(col[c])
        for k in ("CLS", "FNC"):
            ms = [m for m in src["modules"] if m["cap"] == c and m["kind"] == k]
            if not ms:
                continue
            kid = f"{c}/{k}"
            ids.append(kid)
            labels.append(k)
            parents.append(c)
            values.append(0)
            colors.append(col[c])
            for m in ms:
                ids.append(m["id"])
                labels.append(m["id"].replace("VIA_VCGC_", ""))
                parents.append(kid)
                values.append(max(1, m["n"]))
                colors.append(t["colors"]["chip"])
    fig = go.Figure(go.Sunburst(ids=ids, labels=labels, parents=parents, values=values, branchvalues="remainder",
                                marker={"colors": colors, "line": {"color": t["colors"]["line"], "width": 0.5}},
                                insidetextfont={"color": t["colors"]["txt"]}))
    fig.update_layout(margin={"t": 4, "l": 4, "r": 4, "b": 4}, height=460, paper_bgcolor=t["colors"]["panel"],
                      font={"family": css_font(lock), "size": 11, "color": t["colors"]["txt"]})
    return fig.to_html(full_html=False, include_plotlyjs="inline", config={"displaylogo": False}), ""


def diagrams_svg(src: dict, lock: dict) -> tuple[str | None, str]:
    """mingrammer Diagrams:不用圖示(圖示是外部 PNG、不吃鎖冊色),節點 · 群組 · 連線 · 字型全取鎖冊;出 SVG 再過鎖色器。"""
    try:
        from diagrams import Cluster, Diagram, Node
    except Exception as ex:  # noqa: BLE001 — 套件版本不同時照實記
        return None, f"{type(ex).__name__}: {ex}"
    t = lock["tokens"]["colors"]
    font = plain_font(lock)
    libs = Counter(m["lib"] for m in src["modules"])
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "eng01"
        try:
            with Diagram("", filename=str(out), outformat="svg", show=False, direction="LR",
                         graph_attr={"bgcolor": "transparent", "fontname": font, "fontcolor": t["ink2"], "pad": "0.3", "splines": "spline"},
                         node_attr={"shape": "box", "style": "filled,rounded", "fillcolor": t["chip"], "color": t["line"], "fontcolor": t["txt"],
                                    "fontname": font, "fontsize": "10", "fixedsize": "false", "width": "0", "height": "0",
                                    "margin": "0.14,0.07", "labelloc": "c"},
                         edge_attr={"color": t["mut2"], "arrowsize": "0.6"}):
                mgr = Node("VIA_VCGC_ENG01\nSystemManager", fillcolor=t["sys_bg"], color=t["seal"], fontcolor=t["seal"])
                with Cluster("NLP 來源庫", graph_attr={"bgcolor": t["zebra"], "pencolor": t["hair"], "fontcolor": t["dim"], "fontname": font}):
                    nodes = [Node(f"{lb}\n{n} 支") for lb, n in sorted(libs.items())]
                for nd in nodes:
                    nd >> mgr
        except Exception as ex:  # noqa: BLE001
            return None, f"{type(ex).__name__}: {ex}"
        svg = out.with_suffix(".svg")
        return (svg.read_text(encoding="utf-8"), "") if svg.is_file() else (None, "沒產出 SVG")


def reactflow_json(src: dict, lock: dict) -> dict:
    t = lock["tokens"]["colors"]
    nodes = [{"id": "VCGC", "position": {"x": 0, "y": 0}, "data": {"label": "VCGC 工具鎖冊"},
              "style": {"background": t["sys_bg"], "border": f"1px solid {t['seal']}", "color": t["seal"]}}]
    edges = []
    for i, f in enumerate(src["families"]):
        nodes.append({"id": f["family"], "position": {"x": 260, "y": i * 56}, "data": {"label": f"{f['family']} {f['version']}"},
                      "style": {"background": t["chip"], "border": f"1px solid {t['line']}", "color": t["txt"]}})
        edges.append({"id": f"e-{f['family']}", "source": "VCGC", "target": f["family"]})
    return {"format": "React Flow (@xyflow/react) nodes/edges", "nodes": nodes, "edges": edges}


# ---------------------------------------------------------------- build
def build(out: Path, reg: Path = REG, via: Path = VIA, force_missing: set | None = None) -> dict:
    lock = load_lock(reg)
    book = load_book(reg)
    if not lock["_ok"]:
        return {"lamp": "RED", "why": f"視覺鎖冊 {lock['_path']} 雜湊不符(被改過):不出圖", "figures": [], "backends": []}
    progress(5, "ACC08_SSOT 視覺鎖冊驗過")
    be = {b["key"]: b for b in detect(book)}
    for k in force_missing or ():
        be[k].update(have=False, lamp="YELLOW")
    src = read_sources(book, via)
    out.mkdir(parents=True, exist_ok=True)
    figs = []

    def add(key, title, body, files, lamp, why=""):
        figs.append({"key": key, "title": title, "body": body, "files": files, "lamp": lamp, "why": why})

    progress(15, "ACC09_MATRIX Mermaid 工具家族圖")
    mmd = mermaid_text(src, lock)
    (out / "vcgc_tools.mmd").write_text(mmd, encoding="utf-8")
    svg, why = (None, "沒有 mmdc")
    if be["mermaid"]["have"] and be["mermaid"]["cli"].get("mmdc"):
        svg, why = render_cli([shutil.which("mmdc") or "mmdc", "-i", "{in}", "-o", "{out}", "-b", "transparent", "-c", "{cfg}"], mmd, ".mmd",
                              cfg=mermaid_config(lock))
        svg = locked_svg(svg, lock)
    if svg:
        (out / "vcgc_tools_mermaid.svg").write_text(svg, encoding="utf-8")
    add("mermaid", "VCGC 工具家族(Mermaid)", f"<div class='fig scroll'>{strip_svg(svg)}</div>" if svg else f"<pre>{html.escape(mmd)}</pre>",
        ["vcgc_tools.mmd"] + (["vcgc_tools_mermaid.svg"] if svg else []), "GREEN" if svg else ("RED" if be["mermaid"]["have"] else "YELLOW"), why if not svg else "")

    progress(35, "ACC04_TOPO Graphviz NLP 區模組地圖")
    dot = dot_text(src, lock)
    (out / "nlp_zone.dot").write_text(dot, encoding="utf-8")
    svg, why = (None, "沒有 dot")
    if be["graphviz"]["have"] and be["graphviz"]["cli"].get("dot"):
        flat = dot
        if shutil.which("unflatten"):  # 葉節點錯層,免得 49 支排成一長條
            try:
                cp = subprocess.run([shutil.which("unflatten"), "-l", "4", "-f"], input=dot, capture_output=True, text=True, timeout=60)
                flat = cp.stdout if cp.returncode == 0 and cp.stdout.strip() else dot
            except (OSError, subprocess.SubprocessError):
                flat = dot
        svg, why = render_cli([shutil.which("dot") or "dot", "-Tsvg", "{in}", "-o", "{out}"], flat, ".dot")
        svg = locked_svg(svg, lock)
    if svg:
        (out / "nlp_zone_graphviz.svg").write_text(svg, encoding="utf-8")
    add("graphviz", "NLP 區:ENG01 → 功能 → 模組(Graphviz)", f"<div class='fig scroll tall'>{strip_svg(svg)}</div>" if svg else f"<pre>{html.escape(dot[:4000])}</pre>",
        ["nlp_zone.dot"] + (["nlp_zone_graphviz.svg"] if svg else []), "GREEN" if svg else ("RED" if be["graphviz"]["have"] else "YELLOW"), why if not svg else "")

    progress(50, "ACC19_MULTIENGINE Diagrams 架構圖")
    svg, why = diagrams_svg(src, lock) if be["diagrams"]["have"] else (None, "沒裝:" + "/".join(be["diagrams"]["missing"]))
    svg = locked_svg(svg, lock)
    if svg:
        (out / "eng01_diagrams.svg").write_text(svg, encoding="utf-8")
    add("diagrams", "ENG01 與來源庫(Diagrams)", f"<div class='fig scroll'>{strip_svg(svg)}</div>" if svg else "",
        ["eng01_diagrams.svg"] if svg else [], "GREEN" if svg else ("RED" if be["diagrams"]["have"] else "YELLOW"), why if not svg else "")

    progress(60, "ACC09_MATRIX D2 工具家族圖")
    d2 = d2_text(src, lock)
    (out / "vcgc_tools.d2").write_text(d2, encoding="utf-8")
    svg, why = (None, "沒有 d2 CLI")
    if be["d2"]["have"]:
        svg, why = render_cli([shutil.which("d2") or "d2", "{in}", "{out}"], d2, ".d2")
        svg = locked_svg(svg, lock)
    add("d2", "VCGC 工具家族(D2)", f"<div class='fig scroll'>{strip_svg(svg)}</div>" if svg else f"<pre>{html.escape(d2[:3000])}</pre>",
        ["vcgc_tools.d2"], "GREEN" if svg else ("RED" if be["d2"]["have"] else "YELLOW"), why if not svg else "")

    progress(70, "ACC12_SYNC React Flow nodes/edges")
    rf = reactflow_json(src, lock)
    (out / "vcgc_tools_reactflow.json").write_text(json.dumps(rf, ensure_ascii=False, indent=1), encoding="utf-8")
    add("reactflow", "VCGC 工具家族(React Flow 資料)", f"<div class='note'>nodes {len(rf['nodes'])} · edges {len(rf['edges'])} → vcgc_tools_reactflow.json(前端專案直接吃)</div>",
        ["vcgc_tools_reactflow.json"], "GRAY", "前端元件:本引擎只產資料,不建 Node 專案")

    progress(80, "ACC11_PERF Plotly 旭日圖")
    div, why = plotly_div(src, lock) if be["plotly"]["have"] else (None, "沒裝 plotly(plot_ui 家族,走 via-install)")
    add("plotly", "NLP 區:功能 → 類型 → 模組(Plotly 旭日圖)", div or "", [], "GREEN" if div else ("RED" if be["plotly"]["have"] else "YELLOW"), why if not div else "")

    progress(90, "ACC09_MATRIX Seaborn 熱度圖")
    png, why = seaborn_png(src, lock) if be["seaborn"]["have"] else (None, "沒裝 seaborn / matplotlib")
    if png:
        (out / "nlp_cap_lib_heatmap.png").write_bytes(base64.b64decode(png))
    add("seaborn", "功能 × 來源庫(Seaborn 熱度圖)", f"<div class='fig'><img alt='功能 × 來源庫熱度圖' src='data:image/png;base64,{png}'></div>" if png else "",
        ["nlp_cap_lib_heatmap.png"] if png else [], "GREEN" if png else ("RED" if be["seaborn"]["have"] else "YELLOW"), why)

    cnt = Counter(f["lamp"] for f in figs)
    lamp = "RED" if cnt["RED"] else ("YELLOW" if cnt["YELLOW"] else "GREEN")
    res = {"tool": TAG, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "lamp": lamp, "lock": lock["_path"], "lock_sha256": lock["lock_sha256"],
           "book": book["_path"], "families": len(src["families"]), "modules": len(src["modules"]), "figures": figs,
           "backends": list(be.values()), "counts": dict(cnt)}
    page = render_page(res, lock)
    (out / "DIAGRAM_latest.html").write_text(page, encoding="utf-8")
    res["conform"] = conform(page, lock)            # 出好的頁自己也要過鎖冊對位;不過 = 整次 build 紅(結果 · JSON · 結束碼一致)
    if res["conform"]["lamp"] == "RED":
        res["lamp"] = "RED"
        res["why"] = (f"出好的頁沒過視覺鎖對位:越界色 {res['conform']['bad_colors'] or 0} · "
                      f"HEADER {'對' if res['conform']['header_ok'] else '錯'} · 樣式 {'對' if res['conform']['style_ok'] else '被改'}")
    (out / "DIAGRAM_latest.json").write_text(json.dumps({k: v for k, v in res.items() if k != "figures"} | {"figures": [{k: f[k] for k in f if k != "body"} for f in figs]},
                                                        ensure_ascii=False, indent=1), encoding="utf-8")
    progress(100, "ACC20_DEPLOY 完成")
    return res


def render_page(res: dict, lock: dict) -> str:
    rows = "".join(f"<tr><td><i class='lamp L-{b['lamp']}'></i></td><td>{html.escape(b['zh'])}</td><td class='tag'>{html.escape(b['family'])}</td>"
                   f"<td>{html.escape(b['role'])}</td></tr>" for b in sorted(res["backends"], key=lambda x: x["rank"]))
    figs = []
    for f in res["figures"]:
        files = " · ".join(html.escape(x) for x in f["files"])
        figs.append(f"<section class='panel'><div class='panel-head'><h2><i class='lamp L-{f['lamp']}'></i> {html.escape(f['title'])}</h2>"
                    f"<span class='note'>{files}</span></div>" + (f"<div class='note'>{html.escape(f['why'])}</div>" if f["why"] else "") + f["body"] + "</section>")
    note = f"繪圖引擎 · 視覺鎖冊 {res['lock']} · 工具家族 {res['families']} · NLP 模組 {res['modules']} · {res['at']}"
    return ("<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            "<title>VCGC 繪圖引擎</title>"
            f"<link rel='stylesheet' href='{lock['tokens']['fonts']['google_css']}'><style>{css(lock)}</style></head><body><div class='wrap'>"
            + header(lock, "VCGC 繪圖引擎 · 系統圖", note)
            + f"<section class='panel'><div class='panel-head'><h2>後端</h2><span class='tag'>{html.escape(res['book'])}</span></div>"
              f"<div class='scroll'><table><thead><tr><th>燈</th><th>後端</th><th>環境家族</th><th>這頁用它畫什麼</th></tr></thead><tbody>{rows}</tbody></table></div></section>"
            + "".join(figs) + "</div></body></html>")


# ---------------------------------------------------------------- 鎖冊驗證(頁面)
def header_rx(lock: dict) -> re.Pattern:
    """鎖冊 HEADER 模板 → 正則:結構 · class · 品牌字一字不差,只有標題與說明兩格可變(不得含標籤)。"""
    h = lock["header"]
    tpl = re.escape(h["html"].replace("{brand}", html.escape(h["brand_text"])))
    for k in ("title", "note"):
        tpl = tpl.replace(re.escape("{" + k + "}"), r"[^<>]+")
    return re.compile(tpl)


def conform(page: str, lock: dict) -> dict:
    """驗本引擎寫的部分:頁面 <style> 必須正好是鎖冊產的那一份;HEADER 照鎖冊模板(只換標題 · 說明);
    內嵌 SVG 的色碼只用鎖冊色、SVG 內樣式不得碰 .vl-*;排除 plotly 腳本。"""
    body = re.sub(r"<script.*?</script>", "", page, flags=re.S)
    svg_list = re.findall(r"<svg.*?</svg>", body, flags=re.S)
    svgs = "".join(svg_list)
    outside = re.sub(r"<svg.*?</svg>", "", body, flags=re.S)
    page_styles = re.findall(r"<style>(.*?)</style>", outside, flags=re.S)
    svg_styles = "".join(re.findall(r"<style[^>]*>(.*?)</style>", svgs, flags=re.S))
    style_ok = page_styles == [css(lock)] and "vl-" not in svg_styles
    allowed = palette(lock) | {"#ffffff", "#fff"}
    found = {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b", "".join(page_styles) + svg_styles)}
    sc = svg_colors(svgs)
    found_svg = {c for _t, c in sc}
    bad = sorted({c for c in (found | found_svg) - allowed if not c.startswith("?")} | {c for c in found_svg if c.startswith("?")})
    markup = re.sub(r"<style>.*?</style>", "", outside, flags=re.S)
    head_ok = len(header_rx(lock).findall(markup)) == 1 and markup.count("vl-head") == 1
    return {"lamp": "GREEN" if not bad and head_ok and style_ok else "RED", "bad_colors": bad, "header_ok": head_ok,
            "style_ok": style_ok, "checked": {"style": len(found), "svg": len(found_svg)}}


# ---------------------------------------------------------------- 顯示 · main
def print_check(be: list, lock: dict) -> None:
    print(f"[{TAG}] 視覺鎖冊 {lock['_path']} " + ("驗過" if lock["_ok"] else "雜湊不符(紅)"))
    for b in sorted(be, key=lambda x: x["rank"]):
        print(f"  {b['lamp']:6} {b['zh']:28} 家族 {b['family']:14} " + ("裝了" if b["have"] else "沒裝:" + "/".join(b["missing"] or ["node"])))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=TAG)
    ap.add_argument("verb", nargs="?", choices=["check", "build", "lock"], default="check")
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--html")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    lock = load_lock()
    if a.verb == "check":
        be = detect(load_book())
        print_check(be, lock)
        lamp = "RED" if not lock["_ok"] else ("YELLOW" if any(b["lamp"] == "YELLOW" for b in be) else "GREEN")
        print(f"NEXT: {'沒裝的照 via-install 補(plot_ui / process_mining / webui 家族);D2 是外部 CLI' if lamp == 'YELLOW' else 'build --open'}")
        return 0 if lamp != "RED" else 1
    if a.verb == "lock":
        r = {"lock": lock["_path"], "ok": lock["_ok"], "sha256": lock["lock_sha256"]}
        if a.html:
            r["page"] = conform(Path(a.html).read_text(encoding="utf-8"), lock)
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0 if lock["_ok"] and (not a.html or r["page"]["lamp"] == "GREEN") else 1
    out = (Path(a.out) if a.out else VIA / "VIA_Reports" / "vcgc" / "diagram").resolve()   # 相對路徑也要能轉成 file:// 開頁
    res = build(out)
    print(f"[{TAG}] {res['lamp']} · 工具家族 {res.get('families', 0)} · NLP 模組 {res.get('modules', 0)} · 圖 {res.get('counts', {})}")
    for f in res.get("figures", []):
        print(f"  {f['lamp']:6} {f['title']}" + (f" — {f['why']}" if f["why"] else ""))
    if res.get("why"):
        print(f"  [紅] {res['why']}")
    page = out / "DIAGRAM_latest.html"
    if page.is_file():
        c = res.get("conform") or conform(page.read_text(encoding="utf-8"), lock)
        print(f"  視覺鎖對位 {c['lamp']} · 頁面色碼 {c['checked']} · 越界 {c['bad_colors'] or 0} · HEADER {'對' if c['header_ok'] else '錯'}"
              f" · 樣式 {'對' if c['style_ok'] else '被改'}")
        print(f"  [頁] {page}")
        if a.open:
            webbrowser.open(page.as_uri())
    print("NEXT: " + {"GREEN": "全綠", "YELLOW": "黃 = 有後端沒裝(該圖退成原文);要補走 via-install", "RED": "紅那幾行貼回 AI"}[res["lamp"]])
    return 0 if res["lamp"] != "RED" else 1


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  ← {note}"))

    lock = load_lock()
    chk("視覺鎖冊載到且雜湊對", lock["_ok"], lock.get("_path"))
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        reg = t / "VIA" / "supportive modules" / "registry"
        (reg / "VIA_VCGC_NLP").mkdir(parents=True)
        for stem in ("VCGC_ChartVisualLock_SSOT", "VCGC_DiagramEngine_SSOT"):
            p = _tail(REG, stem)
            shutil.copyfile(p, reg / p.name)
        (reg / "VIA_ToolVersion_Lock_v0100.json").write_text(json.dumps({
            "token": {"path": "X/supportive modules/registry/CGC_MDL158_A_v0125.py", "version": "v0125"},
            "devgate": {"path": "X/docs/handoff/ai/VIA_VCGCToolBoard_v0104.py", "version": "v0104"}}), encoding="utf-8")
        (reg / "VIA_VCGC_NLP" / "VIA_VCGC_ENG01_Registry_v0100.json").write_text(json.dumps({"modules": [
            {"id": "VIA_VCGC_CLS01", "kind": "CLS", "cap_tag": "Markdown", "lib": "L02", "new_name": "a", "functions": ["f"], "classes": [{"name": "C", "methods": ["m", "n"]}]},
            {"id": "VIA_VCGC_FNC01", "kind": "FNC", "cap_tag": "System", "lib": "L01", "new_name": "b", "functions": ["g", "h"], "classes": []}]}), encoding="utf-8")
        via = t / "VIA"
        out = t / "out"
        res = build(out, reg=reg, via=via)
        page = (out / "DIAGRAM_latest.html").read_text(encoding="utf-8")
        chk("出頁:七個後端各一格 · Mermaid / D2 / DOT / React Flow 原始檔都在",
            len(res["figures"]) == 7 and all((out / f).is_file() for f in ("vcgc_tools.mmd", "vcgc_tools.d2", "nlp_zone.dot", "vcgc_tools_reactflow.json")), res["counts"])
        c = conform(page, lock)
        chk("頁面 <style> 與內嵌 SVG 只用鎖冊色 · HEADER 三行照鎖冊", c["lamp"] == "GREEN", c)
        chk("HEADER 凍結:品牌行文字與 class 完全照鎖冊", header(lock, "X", "Y") in page.replace("VCGC 繪圖引擎 · 系統圖", "X").replace(page.split("vl-note\">")[1].split("<")[0], "Y"))
        drop = re.sub(r'<h1 class="vl-title">[^<]*</h1>|<div class="vl-note">[^<]*</div>', "", page)
        big = page.replace("</body>", "<div class='fig'><svg xmlns='http://www.w3.org/2000/svg'><style>.vl-title{font-size:80px;position:fixed}</style></svg></div></body>", 1)
        extra = page.replace("</style>", "</style><style>.vl-title{font-size:80px}</style>", 1)
        chk("HEADER 少了標題 / 說明、SVG 或另一段 <style> 改了 .vl-* → 對位紅",
            all(conform(x, lock)["lamp"] == "RED" for x in (drop, big, extra)) and conform(page, lock)["lamp"] == "GREEN",
            [conform(x, lock)["lamp"] for x in (drop, big, extra)])
        bk = load_book(reg)
        real_which, real_spec = shutil.which, importlib.util.find_spec
        try:                                   # 只裝 Python 包、沒有它真正呼叫的 CLI → 不算有(黃),不會跑成紅
            shutil.which = lambda c, *a, **k: None
            importlib.util.find_spec = lambda m, *a, **k: object()
            dd = {b["key"]: b for b in detect(bk)}
        finally:
            shutil.which, importlib.util.find_spec = real_which, real_spec
        chk("偵測看渲染前提:有 mermaid / graphviz 包但沒 mmdc / dot / d2 → 黃;Plotly · Seaborn 只要包",
            all(not dd[k]["have"] and dd[k]["lamp"] == "YELLOW" for k in ("mermaid", "graphviz", "d2", "diagrams"))
            and dd["plotly"]["have"] and dd["seaborn"]["have"], {k: (v["have"], v["missing"]) for k, v in dd.items()})
        if all(importlib.util.find_spec(m) is not None for m in ("matplotlib", "seaborn", "pandas")):   # 熱度圖真的會畫才驗字型
            import matplotlib
            import matplotlib.pyplot as plt
            seen, real_sub, before = [], plt.subplots, list(matplotlib.rcParams["font.family"])
            plt.subplots = lambda *a, **k: (seen.append(list(matplotlib.rcParams["font.family"])), real_sub(*a, **k))[1]
            try:
                seaborn_png({"modules": [{"cap": "A", "lib": "L1", "n": 1}]}, lock)
            finally:
                plt.subplots = real_sub
            fams = mpl_fonts(lock)
            chk("Seaborn 字型照鎖冊堆疊(本機有的鎖冊字族 + 通用族),畫完不汙染全域",
                seen == [fams] and fams[-1] == "sans-serif" and list(matplotlib.rcParams["font.family"]) == before, (seen, fams, before))
        import os
        opened, real_open, cwd = [], webbrowser.open, os.getcwd()
        webbrowser.open = lambda u, *a, **k: opened.append(u) or True
        try:
            os.chdir(t)
            with contextlib.redirect_stdout(io.StringIO()):
                rc_rel = main(["build", "--out", "rel_charts", "--open"])
        finally:
            os.chdir(cwd)
            webbrowser.open = real_open
        chk("build --out <相對路徑> --open:不倒、開的是絕對 file:// 頁",
            rc_rel in (0, 1) and len(opened) == 1 and opened[0].startswith("file://") and (t / "rel_charts" / "DIAGRAM_latest.html").is_file(), (rc_rel, opened))
        real_rp = globals()["render_page"]               # 不靠任何後端:直接讓出好的頁帶一個認不得的顏色
        globals()["render_page"] = lambda r, lk: real_rp(r, lk).replace("</body>", "<svg xmlns='http://www.w3.org/2000/svg'><rect fill='blurple'/></svg></body>", 1)
        try:
            res_bad = build(t / "out_bad", reg=reg, via=via, force_missing={"mermaid", "graphviz", "plotly", "seaborn", "diagrams", "d2"})
        finally:
            globals()["render_page"] = real_rp
        jb = json.loads((t / "out_bad" / "DIAGRAM_latest.json").read_text(encoding="utf-8"))
        chk("出好的頁沒過鎖冊對位 → build 紅 · JSON 紅 · 帶原因(後端吐出認不得的顏色)",
            res_bad["lamp"] == "RED" and jb["lamp"] == "RED" and jb["conform"]["lamp"] == "RED" and "視覺鎖" in res_bad.get("why", ""), (res_bad["lamp"], jb.get("conform")))
        lk2 = json.loads(json.dumps(lock))
        lk2["tokens"]["fonts"]["font"] = '"X Lock One","Y Two",sans-serif'
        src0 = {"families": [{"family": "a", "folder": "f", "version": "v1"}], "modules": [{"id": "M1", "kind": "CLS", "cap": "C", "lib": "L1", "n": 1}]}
        own = Path(__file__).read_text(encoding="utf-8")
        code_only = own.split("def selftest()")[0]
        chk("各後端字型全從鎖冊來:改鎖冊字型 → DOT · Mermaid 跟著換;程式裡沒有寫死字名",
            'fontname="X Lock One, Y Two, sans-serif"' in dot_text(src0, lk2)
            and json.loads(mermaid_config(lk2))["themeVariables"]["fontFamily"] == lk2["tokens"]["fonts"]["font"]
            and "DM Sans" not in code_only and "Noto Sans TC" not in code_only, dot_text(src0, lk2)[:300])
        chk("React Flow = 灰(只產資料)· 不會讓總燈變紅", next(f for f in res["figures"] if f["key"] == "reactflow")["lamp"] == "GRAY")
        res2 = build(t / "out2", reg=reg, via=via, force_missing={"mermaid", "graphviz", "plotly", "seaborn", "diagrams", "d2"})
        chk("後端全沒裝:不倒、總燈黃、各圖退成原文", res2["lamp"] == "YELLOW" and "<pre>" in (t / "out2" / "DIAGRAM_latest.html").read_text(encoding="utf-8"), res2["counts"])
        bad = page.replace("</style>", ".x{color:#123456}</style>", 1)
        chk("頁面塞了鎖冊外的顏色 → 對位紅", conform(bad, lock)["lamp"] == "RED")
        lk = json.loads((reg / _tail(reg, "VCGC_ChartVisualLock_SSOT").name).read_text(encoding="utf-8"))
        lk["tokens"]["colors"]["seal"] = "#ff0000"
        (reg / "VCGC_ChartVisualLock_SSOT_v0100.json").write_text(json.dumps(lk, ensure_ascii=False), encoding="utf-8")
        res3 = build(t / "out3", reg=reg, via=via)
        chk("鎖冊被改(雜湊不符)→ 紅、不出圖", res3["lamp"] == "RED" and not (t / "out3" / "DIAGRAM_latest.html").exists(), res3.get("why"))
    nasty = ("<svg><rect fill='red'/><rect fill=\"rgb(255, 0, 0)\"/><rect style=\"fill: hsl(120, 100%, 25%); stroke:#123\"/>"
             "<style>.a{color:rgba(1,2,3,.5)}</style><rect fill=\"url(#g)\" stroke=\"none\"/></svg>")
    hdr = header(lock, "T", "N")
    base_pg = f"<html><head><style>{css(lock)}</style></head><body>{hdr}</body></html>"
    bad_pg = base_pg.replace("</body>", nasty + "</body>")
    fixed_pg = base_pg.replace("</body>", clamp_colors(nasty, lock)[0] + "</body>")
    weird = base_pg.replace("</body>", "<svg><rect fill='blurple'/></svg></body>")
    cb, cf, cw = conform(bad_pg, lock), conform(fixed_pg, lock), conform(weird, lock)
    chk("SVG 色值全形式都驗:色名 · rgb() · hsl() · style 宣告 · 單引號 → 紅;鎖色器收進鎖冊色後綠;認不得的色名 → 紅",
        cb["lamp"] == "RED" and len(cb["bad_colors"]) >= 4 and cf["lamp"] == "GREEN" and cw["lamp"] == "RED", (cb, cf, cw))
    cs, k = clamp_colors('<svg><rect fill="#123456" stroke="#b5291a"/><style>.a{color:#000}</style></svg>', lock)
    chk("鎖色器:鎖冊外的色換成最近鎖冊色、鎖冊內的不動", k == 2 and "#b5291a" in cs and "#123456" not in cs and "#000}" not in cs, cs)
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    n = sum(ok)
    print("%s selftest %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"))
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
