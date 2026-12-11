#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CpuToolkit v0100 — 純 CPU 工具鏈(五組 × 10 件)逐件燈:有沒有登家族 · 目標環境 · 這個直譯器裝了沒。

操作員 2026-12-11 貼外部清單「純 CPU 輕量工具鏈」(心智圖與拓撲 · 知識體與本體 · 本地知識庫與檢索 · 資產盤點與全景掃描 ·
確定性自動編碼重構)+「new py」,選「登記 + 檢查」。
清單正本 = 冊 `VCGC_CpuToolkit_SSOT` 尾版;pip 件的用途家族與目標環境正本 = `VIA_EnvGovernance_Baseline` 尾版。
宣告索引不另寫:直接借 `VIA_LibsInventory` 尾版的 declared_index / import_map(同一把尺)。
燈:GREEN 已登 + 這個直譯器 import 得到(stdlib 件實測)· YELLOW 已登但沒裝 · RED 冊上沒有家族 · GRAY js 前端件。
只讀、零網路、不裝任何件(裝件經 via-install,操作員的手)。
動詞:
  check [--group G1..G5] [--no-write] [--open]   印矩陣 + 逐件;寫 VIA_Reports/vcgc/CPUTOOLKIT_latest.{json,html}
  --selftest
頁面色 · 字 · 字級取鎖:VIA_VisualSpecLock 尾版 theme_css() + VIA_UI_FormatLock 尾版 lamp_css;骨架只用 var(--vl-…)。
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
import html
import importlib.util
import json
import re
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve()
VIA = HERE.parents[3]
REG = VIA / "supportive modules" / "registry"
TAG = "VCGC_CpuToolkit v0100"
BOOK_STEM = "VCGC_CpuToolkit_SSOT"
LAMPS = ("GREEN", "YELLOW", "RED", "GRAY")


def _vnum(p: Path) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


def _tail(d: Path, stem: str, ext: str = ".json") -> Path | None:
    xs = sorted(d.glob(stem + "_v*" + ext), key=_vnum)
    return xs[-1] if xs else None


def _inventory():
    """借 VIA_LibsInventory 尾版的宣告索引(同一把尺,不另寫)。"""
    p = _tail(HERE.parent, "VIA_LibsInventory", ".py")
    if not p:
        raise FileNotFoundError("找不到 VIA_LibsInventory_v*.py(docs/handoff/ai)")
    spec = importlib.util.spec_from_file_location("VIA_LibsInventory_for_CpuToolkit", p)
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m, p.name


def _fts5() -> tuple[bool, str]:
    try:
        con = sqlite3.connect(":memory:")
        con.execute("CREATE VIRTUAL TABLE t USING fts5(x)")
        con.close()
        return True, f"sqlite {sqlite3.sqlite_version} 有 FTS5"
    except sqlite3.Error as ex:
        return False, f"sqlite {sqlite3.sqlite_version} 沒有 FTS5({ex})"


def _installed(imp: str) -> bool:
    try:
        return importlib.util.find_spec(imp) is not None
    except (ImportError, ValueError):
        return False


def check(reg: Path = REG, groups=None, installed=_installed) -> dict:
    inv, inv_name = _inventory()
    bp = _tail(reg, BOOK_STEM)
    if not bp:
        raise FileNotFoundError(f"找不到 {BOOK_STEM}_v*.json({reg})")
    book = json.loads(bp.read_text(encoding="utf-8"))
    blp = _tail(reg, "VIA_EnvGovernance_Baseline")
    bl = json.loads(blp.read_text(encoding="utf-8")) if blp else {}
    idx, imap = inv.declared_index(bl), inv.import_map(bl)
    rows = []
    for g in book["groups"]:
        if groups and g["id"] not in groups:
            continue
        for t in g["tools"]:
            r = {"group": g["id"], "group_zh": g["zh"], "name": t["name"], "kind": t["kind"], "pkg": t["pkg"], "use": t["use"],
                 "families": [], "envs": [], "installed": None}
            if t["kind"] == "js":
                r.update(lamp="GRAY", why=f"前端 JS(npm {t['pkg']});不進 python 環境,頁面要用走允許的 CDN、版號釘死")
            elif t["kind"] == "stdlib":
                ok, why = _fts5() if t["name"].startswith("SQLite FTS5") else (installed(t["import"]), "標準函式庫")
                r.update(installed=ok, lamp="GREEN" if ok else "YELLOW", why=why, envs=["(內建)"])
            else:
                pip, _found = inv.pip_of(t["import"], idx, imap)
                decl = idx.get(inv.norm(t["pkg"])) or idx.get(pip) or []
                r["families"] = sorted({b.split("/", 1)[1] if b.startswith("family/") else b.split("/", 1)[0] for b, _ in decl})
                r["envs"] = sorted({e for _, e in decl if e and e != "?"})
                r["installed"] = installed(t["import"])
                if not decl:
                    r.update(lamp="RED", why="環境治理冊沒有家族 → 冊出新版號補登")
                elif r["installed"]:
                    r.update(lamp="GREEN", why="已登 · 這個直譯器 import 得到")
                else:
                    r.update(lamp="YELLOW", why="已登 · 這個直譯器沒裝(裝件:via-install --plan-check,操作員的手)")
            rows.append(r)
    counts = {k: sum(1 for r in rows if r["lamp"] == k) for k in LAMPS}
    matrix = {g["id"]: {k: sum(1 for r in rows if r["group"] == g["id"] and r["lamp"] == k) for k in LAMPS}
              for g in book["groups"] if not groups or g["id"] in groups}
    lamp = "RED" if counts["RED"] else ("YELLOW" if counts["YELLOW"] else "GREEN")
    return {"tool": TAG, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "book": bp.name, "baseline": blp.name if blp else None,
            "inventory_engine": inv_name, "interpreter": sys.executable, "groups": [{k: g[k] for k in ("id", "zh", "en")} for g in book["groups"]],
            "rows": rows, "counts": counts, "matrix": matrix, "lamp": lamp, "total": len(rows)}


def print_check(res: dict) -> None:
    c = res["counts"]
    print(f"[{TAG}] {res['lamp']} · {res['total']} 件 · GREEN {c['GREEN']} · YELLOW {c['YELLOW']} · RED {c['RED']} · GRAY {c['GRAY']}"
          f" · 清單 {res['book']} · 環境冊 {res['baseline']} · 直譯器 {res['interpreter']}")
    zh = {g["id"]: g["zh"] for g in res["groups"]}
    for gid, per in res["matrix"].items():
        print(f"  {gid} {zh[gid]:<14}" + "".join(f"{k[0]} {per[k]:>2}  " for k in LAMPS))
    for r in res["rows"]:
        print(f"  {r['lamp']:6} {r['group']} {r['name']:<26} {','.join(r['families']) or '-':<22} {','.join(r['envs']) or '-':<34} {r['why']}")


# ---------------------------------------------------------------- 頁面(色字取鎖)
STRUCT_CSS = """*{box-sizing:border-box}
body{margin:0;background:var(--vl-bg);color:var(--vl-ink);font-family:var(--vl-font-cjk);font-size:var(--vl-size-base);line-height:1.45}
header{display:flex;align-items:center;gap:6px;flex-wrap:wrap;padding:8px 16px;background:var(--vl-white);border-bottom:1px solid var(--vl-border)}
header h1{margin:0;font-size:var(--vl-size-title);color:var(--vl-title);font-weight:600}.meta{margin-left:auto;color:var(--vl-muted);font-size:var(--vl-size-label);overflow-wrap:anywhere}
main{max-width:1400px;margin:0 auto;padding:10px 16px 24px}h2{margin:14px 0 6px;font-size:var(--vl-size-primary);color:var(--vl-title)}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;table-layout:fixed;font-size:var(--vl-size-base)}
th,td{padding:4px 6px;border-bottom:1px solid var(--vl-border);text-align:left;vertical-align:top;overflow-wrap:anywhere}
th{color:var(--vl-muted);font-size:var(--vl-size-label);font-weight:600}td.n,th.n{font-family:var(--vl-font-mono);font-size:var(--vl-size-numeric);text-align:right}
td.l{width:22px}.lt{font-size:var(--vl-size-status);font-weight:600;color:var(--vl-muted)}.s{color:var(--vl-muted);font-size:var(--vl-size-label)}
code{font-family:var(--vl-font-mono);font-size:var(--vl-size-numeric)}
@media(max-width:700px){th.h,td.h{display:none}}
"""


def theme(via: Path = VIA) -> dict:
    t = {"css": "", "lamp": "", "src": []}
    tails = sorted((via / "docs" / "handoff" / "ai").glob("VIA_VisualSpecLock_v*.py"), key=_vnum)
    if tails:
        try:
            spec = importlib.util.spec_from_file_location("VIA_VisualSpecLock_for_CpuToolkit", tails[-1])
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            t["css"] = m.theme_css() or ""
            t["src"].append("視覺鎖 " + tails[-1].name)
        except Exception as ex:  # noqa: BLE001
            t["src"].append(f"視覺鎖載不到({type(ex).__name__})")
    p = _tail(via / "supportive modules" / "registry", "VIA_UI_FormatLock")
    if p:
        try:
            t["lamp"] = json.loads(p.read_text(encoding="utf-8")).get("lamp_css", "")
            t["src"].append("燈 " + p.name)
        except (OSError, ValueError) as ex:
            t["src"].append(f"燈鎖讀不到({type(ex).__name__})")
    return t


def _lamp(k: str) -> str:
    return '<span class="lamp %s"></span><span class="lt">%s</span>' % (k, k)


def to_html(res: dict, via: Path = VIA) -> str:
    e = html.escape
    th = theme(via)
    o = ["<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         "<title>純 CPU 工具鏈</title><style>%s\n%s\n%s</style></head><body>" % (th["css"], th["lamp"], STRUCT_CSS),
         "<header>%s<h1>純 CPU 工具鏈 · 登記與安裝</h1><span class='meta'>%s · %d 件 · %s · %s · %s</span></header><main>"
         % (_lamp(res["lamp"]), e(res["at"][:16]), res["total"], e(res["book"]), e(str(res["baseline"])), e(" · ".join(th["src"]))),
         "<h2>組 × 燈</h2><div class='wrap'><table><thead><tr><th>組</th>" + "".join(f"<th class='n'>{k}</th>" for k in LAMPS)
         + "</tr></thead><tbody>"]
    zh = {g["id"]: g for g in res["groups"]}
    for gid, per in res["matrix"].items():
        o.append(f"<tr><td><a href='#{gid}'>{e(gid)} {e(zh[gid]['zh'])}</a></td>" + "".join(f"<td class='n'>{per[k]}</td>" for k in LAMPS) + "</tr>")
    o.append("</tbody></table></div>")
    for gid in res["matrix"]:
        o.append(f"<h2 id='{e(gid)}'>{e(gid)} {e(zh[gid]['zh'])} · {e(zh[gid]['en'])}</h2><div class='wrap'><table><thead><tr>"
                 "<th style='width:22px'></th><th>工具</th><th class='h'>用途</th><th>家族</th><th>目標環境</th><th class='h'>說明</th></tr></thead><tbody>")
        for r in (x for x in res["rows"] if x["group"] == gid):
            o.append(f"<tr><td class='l'><span class='lamp {r['lamp']}' title='{r['lamp']}'></span></td><td><strong>{e(r['name'])}</strong>"
                     f"<div class='s'><code>{e(r['pkg'])}</code> · {e(r['kind'])}</div></td><td class='h'>{e(r['use'])}</td>"
                     f"<td>{e(', '.join(r['families']) or '—')}</td><td><code>{e(', '.join(r['envs']) or '—')}</code></td><td class='s h'>{e(r['why'])}</td></tr>")
        o.append("</tbody></table></div>")
    o.append("<p class='s'>只讀 · 零網路 · 不裝件;直譯器 %s。裝件經 via-install(操作員的手)。</p></main></body></html>" % e(res["interpreter"]))
    return "".join(o)


def write(res: dict, out: Path, via: Path = VIA) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for nm, text in (("CPUTOOLKIT_latest.json", json.dumps(res, ensure_ascii=False, indent=1)), ("CPUTOOLKIT_latest.html", to_html(res, via))):
        tmp = out / (nm + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(out / nm)
        files.append(str(out / nm))
    return files


# ---------------------------------------------------------------- 自測
def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  ← {note}"))

    with tempfile.TemporaryDirectory() as td:
        reg = Path(td)
        book = {"version": "v0100", "groups": [{"id": "G1", "zh": "組一", "en": "One", "tools": [
            {"name": "Json", "kind": "pip", "pkg": "fakejsonlib", "import": "json", "use": "u"},
            {"name": "Ghost", "kind": "pip", "pkg": "ghostpkg", "import": "ghostpkg_zz", "use": "u"},
            {"name": "Nope", "kind": "pip", "pkg": "notregistered", "import": "notregistered_zz", "use": "u"},
            {"name": "Mermaid", "kind": "js", "pkg": "mermaid", "import": None, "use": "u"},
            {"name": "SQLite FTS5", "kind": "stdlib", "pkg": "sqlite3", "import": "sqlite3", "use": "u"}]}]}
        (reg / f"{BOOK_STEM}_v0100.json").write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")
        bl = {"families": {"docs": {"members": ["fakejsonlib", "ghostpkg"], "target_env": "via_docs"}}}
        (reg / "VIA_EnvGovernance_Baseline_v0100.json").write_text(json.dumps(bl), encoding="utf-8")
        before = {p.name: p.read_bytes() for p in reg.iterdir()}
        r = check(reg)
        by = {x["name"]: x for x in r["rows"]}
        chk("已登 + import 得到 → GREEN · 帶家族與目標環境", by["Json"]["lamp"] == "GREEN" and by["Json"]["envs"] == ["via_docs"], by["Json"])
        chk("已登 · 沒裝 → YELLOW", by["Ghost"]["lamp"] == "YELLOW")
        chk("冊上沒有家族 → RED · 總燈 RED", by["Nope"]["lamp"] == "RED" and r["lamp"] == "RED")
        chk("js 件 → GRAY(不進 python 環境)", by["Mermaid"]["lamp"] == "GRAY")
        chk("SQLite FTS5 實測(建虛擬表)", by["SQLite FTS5"]["lamp"] in ("GREEN", "YELLOW") and "FTS5" in by["SQLite FTS5"]["why"])
        chk("只讀:清單冊與環境冊一個位元組都沒變", before == {p.name: p.read_bytes() for p in reg.iterdir()})
        h = to_html(r)
        chk("頁面:一段 <style> · 每件一列", h.count("<style>") == 1 and all(n in h for n in by))
        chk("骨架 CSS 沒有色碼 · 字級只用 var(--…)",
            not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", STRUCT_CSS)
            and all(v.strip().startswith("var(") for v in re.findall(r"font-size:([^;}]+)", STRUCT_CSS)))
        chk("寫 CPUTOOLKIT_latest.json / .html", all(Path(f).is_file() for f in write(r, reg / "out")))
    if _tail(REG, BOOK_STEM):
        rr = check()
        chk("本倉:50 件 · 五組 · 紅 0(pip 件全有家族)", rr["total"] == 50 and len(rr["matrix"]) == 5 and rr["counts"]["RED"] == 0,
            [x["name"] for x in rr["rows"] if x["lamp"] == "RED"])
        vsl = sorted((VIA / "docs" / "handoff" / "ai").glob("VIA_VisualSpecLock_v*.py"), key=_vnum)
        if vsl:
            sp = importlib.util.spec_from_file_location("VSL_audit_CpuToolkit", vsl[-1])
            vm = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(vm)
            au = vm.audit_text(to_html(rr).replace(theme()["lamp"], ""), vm._lock_spec(None))
            chk("頁面:VisualSpecLock audit 綠(燈色由燈鎖管)", au["lamp"] == "GREEN", au)
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    n = sum(ok)
    print("%s selftest %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"))
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=TAG)
    ap.add_argument("verb", nargs="?", choices=["check"], default="check")
    ap.add_argument("--group", action="append", choices=["G1", "G2", "G3", "G4", "G5"])
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    res = check(groups=a.group)
    print_check(res)
    if not a.no_write:
        files = write(res, VIA / "VIA_Reports" / "vcgc")
        print("  [頁] " + " · ".join(files))
        if a.open:
            import webbrowser  # noqa: PLC0415
            webbrowser.open(Path(files[1]).as_uri())
    nxt = {"RED": "紅 = 環境治理冊補登(冊出新版號)", "YELLOW": "黃 = 要用再經 via-install --plan-check 裝進目標環境(操作員的手)",
           "GREEN": "全綠"}[res["lamp"]]
    print(f"NEXT: {nxt}")
    return 0 if res["lamp"] != "RED" else 1


if __name__ == "__main__":
    sys.exit(main())
