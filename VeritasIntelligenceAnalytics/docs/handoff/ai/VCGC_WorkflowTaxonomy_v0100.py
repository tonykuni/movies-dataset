#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_WorkflowTaxonomy v0100 — VCGC · VRN · VDF 全部工作流大歸類(只讀三本工作流冊,不寫回)。

操作員 2026-12-11:「所有流程也要大歸類 workflow for vcgc vrn vdf」。
規則正本 = 冊 `VCGC_WorkflowTaxonomy_SSOT` 尾版(supportive modules/registry):九個大類 · 每類關鍵字 · overrides(要寫 why)。
本檔只放做法:讀 VIA_Workflow_{VCGC,VRN,VDF}_SSOT 尾版 → 每條流程一個大類 + 信心 + 命中字 → 報告。
VRN / VDF 的工作流冊與步驟正主一個字都不動(系統獨立:VCGC 只讀別人的冊)。零網路。
動詞:
  classify [--system VCGC|VRN|VDF] [--no-write] [--open]
        印「大類 × 系統」矩陣 + 每條流程一行;寫 VIA_Reports/vcgc/WFTAX_latest.{json,html}(--no-write 只印)
        燈:UNCLASSIFIED(零分)= 紅 · REVIEW(信心 < 0.6)= 黃 · 其餘綠;overrides 指到不存在的流程 = 紅
  show <WKF 代碼>   一條流程的分數明細(每類命中哪些字)
  --selftest
頁面色 · 字 · 字級全取鎖:VIA_VisualSpecLock 尾版 theme_css() + VIA_UI_FormatLock 尾版 lamp_css;骨架只用 var(--vl-…)。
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
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve()
VIA = HERE.parents[3]
REG = VIA / "supportive modules" / "registry"
TAG = "VCGC_WorkflowTaxonomy v0100"
BOOK_STEM = "VCGC_WorkflowTaxonomy_SSOT"
SYSTEMS = ("VCGC", "VRN", "VDF")
REVIEW_BELOW = 0.6
UNCLASSIFIED = "UNCLASSIFIED"


def _vnum(p: Path) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


def _tail(d: Path, stem: str) -> Path | None:
    xs = sorted(d.glob(stem + "_v*.json"), key=_vnum)
    return xs[-1] if xs else None


def load_rules(reg: Path = REG) -> dict:
    p = _tail(reg, BOOK_STEM)
    if not p:
        raise FileNotFoundError(f"找不到 {BOOK_STEM}_v*.json({reg})")
    d = json.loads(p.read_text(encoding="utf-8"))
    d["_path"] = p.name
    return d


def load_workflows(reg: Path = REG, systems=SYSTEMS) -> tuple[list[dict], dict]:
    """回 (流程列, {系統: 冊名});冊不在 = 該系統記 None(照實,不補)。"""
    rows, books = [], {}
    for s in systems:
        p = _tail(reg, f"VIA_Workflow_{s}_SSOT")
        books[s] = p.name if p else None
        if not p:
            continue
        for w in json.loads(p.read_text(encoding="utf-8")).get("workflows", []):
            rows.append({"system": s, "code": w.get("code", ""), "alias": w.get("alias") or "", "name": w.get("name") or "",
                         "kind": w.get("kind") or "", "steps": len(w.get("steps") or [])})
    return rows, books


def score(text: str, classes: list[dict]) -> list[tuple[str, int, list[str]]]:
    t = text.lower()
    out = []
    for c in classes:
        hit = [k for k in c["kw"] if k.lower() in t]
        out.append((c["id"], len(hit), hit))
    return out


def classify_one(w: dict, rules: dict) -> dict:
    classes = rules["classes"]
    sc = score(f"{w['alias']} {w['name']}", classes)
    order = {c["id"]: i for i, c in enumerate(classes)}
    ranked = sorted(sc, key=lambda x: (-x[1], order[x[0]]))
    ov = (rules.get("overrides") or {}).get(w["code"])
    if ov:
        cid, conf, how, hits = ov["class"], 1.0, "override:" + ov.get("why", ""), next((h for i, _, h in sc if i == ov["class"]), [])
    elif ranked[0][1] == 0:
        cid, conf, how, hits = UNCLASSIFIED, 0.0, "零分", []
    else:
        a, b = ranked[0][1], ranked[1][1]
        cid, conf, how, hits = ranked[0][0], round(a / (a + b), 2), "keywords", ranked[0][2]
    lamp = "RED" if cid == UNCLASSIFIED else ("YELLOW" if conf < REVIEW_BELOW else "GREEN")
    return dict(w, cls=cid, conf=conf, how=how, hits=hits, lamp=lamp,
                scores={i: n for i, n, _ in sc if n})


def classify(reg: Path = REG, systems=SYSTEMS) -> dict:
    rules = load_rules(reg)
    wf, books = load_workflows(reg, systems)
    rows = [classify_one(w, rules) for w in wf]
    codes = {w["code"] for w in wf}
    dangling = sorted(c for c in (rules.get("overrides") or {}) if c not in codes and c.split("-")[0] in systems)
    ids = [c["id"] for c in rules["classes"]] + [UNCLASSIFIED]
    matrix = {cid: {s: sum(1 for r in rows if r["cls"] == cid and r["system"] == s) for s in systems} for cid in ids}
    counts = {k: sum(1 for r in rows if r["lamp"] == k) for k in ("GREEN", "YELLOW", "RED")}
    lamp = "RED" if counts["RED"] or dangling else ("YELLOW" if counts["YELLOW"] or None in books.values() else "GREEN")
    return {"tool": TAG, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "rules": rules["_path"], "books": books,
            "classes": rules["classes"], "rows": rows, "matrix": matrix, "counts": counts, "dangling_overrides": dangling,
            "total": len(rows), "lamp": lamp}


def print_matrix(res: dict, detail: bool = True) -> None:
    sy = [s for s in res["books"]]
    print(f"[{TAG}] {res['lamp']} · 流程 {res['total']} · 綠 {res['counts']['GREEN']} · 黃 {res['counts']['YELLOW']} · 紅 {res['counts']['RED']}"
          f" · 規則 {res['rules']} · 冊 " + " · ".join(f"{s}={b}" for s, b in res["books"].items()))
    name = {c["id"]: c["zh"] for c in res["classes"]}
    name[UNCLASSIFIED] = "未歸類"
    print("  大類".ljust(22) + "".join(s.rjust(6) for s in sy) + "   合計")
    for cid, per in res["matrix"].items():
        tot = sum(per.values())
        if tot or cid != UNCLASSIFIED:
            print(f"  {cid:3} {name[cid]:<16}" + "".join(str(per[s]).rjust(6) for s in sy) + str(tot).rjust(7))
    if res["dangling_overrides"]:
        print("  [紅] overrides 指到不存在的流程:" + ", ".join(res["dangling_overrides"]))
    if detail:
        for r in sorted(res["rows"], key=lambda r: (r["cls"], r["code"])):
            print(f"  {r['lamp']:6} {r['cls']:3} {r['code']:12} {r['conf']:.2f} {r['name'][:48]}")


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
code{font-family:var(--vl-font-mono);font-size:var(--vl-size-numeric)}details{margin:4px 0}summary{cursor:pointer;color:var(--vl-title);font-size:var(--vl-size-primary)}
@media(max-width:700px){th.h,td.h{display:none}}
"""


def theme(via: Path = VIA) -> dict:
    t = {"css": "", "lamp": "", "src": []}
    tails = sorted((via / "docs" / "handoff" / "ai").glob("VIA_VisualSpecLock_v*.py"), key=_vnum)
    if tails:
        try:
            spec = importlib.util.spec_from_file_location("VIA_VisualSpecLock_for_WFTAX", tails[-1])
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
    sy = list(res["books"])
    name = {c["id"]: c for c in res["classes"]}
    o = ["<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         "<title>工作流大歸類</title><style>%s\n%s\n%s</style></head><body>" % (th["css"], th["lamp"], STRUCT_CSS),
         "<header>%s<h1>工作流大歸類 · VCGC · VRN · VDF</h1><span class='meta'>%s · 流程 %d · 規則 %s · %s</span></header><main>"
         % (_lamp(res["lamp"]), e(res["at"][:16]), res["total"], e(res["rules"]), e(" · ".join(th["src"]))),
         "<h2>大類 × 系統</h2><div class='wrap'><table><thead><tr><th>大類</th><th class='h'>English</th>"
         + "".join(f"<th class='n'>{e(s)}</th>" for s in sy) + "<th class='n'>合計</th></tr></thead><tbody>"]
    for cid, per in res["matrix"].items():
        tot = sum(per.values())
        if cid == UNCLASSIFIED and not tot:
            continue
        c = name.get(cid, {"zh": "未歸類", "en": "Unclassified"})
        o.append(f"<tr><td><a href='#{cid}'>{e(cid)} {e(c['zh'])}</a></td><td class='h'>{e(c['en'])}</td>"
                 + "".join(f"<td class='n'>{per[s]}</td>" for s in sy) + f"<td class='n'>{tot}</td></tr>")
    o.append("</tbody></table></div>")
    if res["dangling_overrides"]:
        o.append("<p class='s'>%s overrides 指到不存在的流程:%s</p>" % (_lamp("RED"), e(", ".join(res["dangling_overrides"]))))
    o.append("<h2>逐類流程</h2>")
    for cid in res["matrix"]:
        rs = sorted((r for r in res["rows"] if r["cls"] == cid), key=lambda r: r["code"])
        if not rs:
            continue
        c = name.get(cid, {"zh": "未歸類", "en": "Unclassified", "kw": []})
        o.append(f"<details id='{e(cid)}' open><summary>{e(cid)} {e(c['zh'])} · {len(rs)}</summary><div class='wrap'><table>"
                 "<thead><tr><th style='width:22px'></th><th style='width:110px'>代碼</th><th>名稱</th>"
                 "<th class='n h' style='width:70px'>信心</th><th class='h'>依據</th></tr></thead><tbody>")
        for r in rs:
            why = r["how"] if r["how"].startswith("override") else "命中:" + " · ".join(r["hits"])
            o.append(f"<tr><td class='l'><span class='lamp {r['lamp']}' title='{r['lamp']}'></span></td><td><code>{e(r['code'])}</code></td>"
                     f"<td>{e(r['name'])}</td><td class='n h'>{r['conf']:.2f}</td><td class='s h'>{e(why)}</td></tr>")
        o.append("</tbody></table></div></details>")
    o.append("<p class='s'>只讀:%s。歸類不寫回工作流冊。</p></main></body></html>" % e(" · ".join(f"{s} {b}" for s, b in res["books"].items())))
    return "".join(o)


def write(res: dict, out: Path, via: Path = VIA) -> list[str]:
    out.mkdir(parents=True, exist_ok=True)
    files = []
    for nm, text in (("WFTAX_latest.json", json.dumps(res, ensure_ascii=False, indent=1)), ("WFTAX_latest.html", to_html(res, via))):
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
        rules = {"version": "v0100", "classes": [
            {"id": "C1", "zh": "入口", "en": "Entry", "kw": ["入口", "hub"]},
            {"id": "C2", "zh": "擷取", "en": "Fetch", "kw": ["fetch", "日更"]},
            {"id": "C3", "zh": "驗證", "en": "Check", "kw": ["驗收", "verify"]}],
            "overrides": {"VDF-WKF003": {"class": "C3", "why": "測"}, "VRN-WKF099": {"class": "C1", "why": "斷"}}}
        (reg / f"{BOOK_STEM}_v0100.json").write_text(json.dumps(rules, ensure_ascii=False), encoding="utf-8")
        wf = {"VCGC": [{"code": "VCGC-WKF001", "alias": "hub", "name": "中樞入口流程"},
                       {"code": "VCGC-WKF002", "alias": "x", "name": "看不出來的流程"}],
              "VDF": [{"code": "VDF-WKF001", "alias": "daily_fetch", "name": "日更 fetch 驗收"},
                      {"code": "VDF-WKF003", "alias": "y", "name": "日更"}]}
        for s, ws in wf.items():
            (reg / f"VIA_Workflow_{s}_SSOT_v0100.json").write_text(json.dumps({"workflows": ws}, ensure_ascii=False), encoding="utf-8")
        before = {p.name: p.read_bytes() for p in reg.iterdir()}
        r = classify(reg, ("VCGC", "VRN", "VDF"))
        by = {x["code"]: x for x in r["rows"]}
        chk("關鍵字:hub / 入口 → C1 · 信心 1.0 · 綠", by["VCGC-WKF001"]["cls"] == "C1" and by["VCGC-WKF001"]["lamp"] == "GREEN")
        chk("零分 → UNCLASSIFIED 紅", by["VCGC-WKF002"]["cls"] == UNCLASSIFIED and by["VCGC-WKF002"]["lamp"] == "RED")
        chk("兩類各命中 → 取多者;信心 = 2/3 綠", by["VDF-WKF001"]["cls"] == "C2" and abs(by["VDF-WKF001"]["conf"] - 0.67) < 0.01, by["VDF-WKF001"])
        chk("overrides 優先於分數", by["VDF-WKF003"]["cls"] == "C3" and by["VDF-WKF003"]["how"].startswith("override"))
        chk("overrides 指到不存在的流程 → 列出 · 總燈紅", r["dangling_overrides"] == ["VRN-WKF099"] and r["lamp"] == "RED")
        chk("冊不在的系統照實記 None(VRN)", r["books"]["VRN"] is None)
        chk("矩陣:每條流程正好算一次", sum(sum(v.values()) for v in r["matrix"].values()) == r["total"] == 4)
        chk("只讀:三本冊與規則冊一個位元組都沒變", before == {p.name: p.read_bytes() for p in reg.iterdir()})
        h = to_html(r)
        chk("頁面:一段 <style> · 每條流程一列 · 錨點", h.count("<style>") == 1 and "VDF-WKF003" in h and "id='C1'" in h)
        chk("骨架 CSS 沒有色碼 · 字級只用 var(--…)",
            not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(", STRUCT_CSS)
            and all(v.strip().startswith("var(") for v in re.findall(r"font-size:([^;}]+)", STRUCT_CSS)))
        files = write(r, reg / "out")
        chk("寫 WFTAX_latest.json / .html", all(Path(f).is_file() for f in files))
    real = _tail(REG, BOOK_STEM)
    if real:
        rr = classify()
        chk("本倉:三本冊都讀到 · 沒有未歸類 · overrides 沒斷", all(rr["books"].values()) and not rr["counts"]["RED"] and not rr["dangling_overrides"],
            [(x["code"], x["name"]) for x in rr["rows"] if x["lamp"] == "RED"] or rr["dangling_overrides"])
        th = theme()
        vsl = sorted((VIA / "docs" / "handoff" / "ai").glob("VIA_VisualSpecLock_v*.py"), key=_vnum)
        if vsl:
            sp = importlib.util.spec_from_file_location("VSL_audit_WFTAX", vsl[-1])
            vm = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(vm)
            au = vm.audit_text(to_html(rr).replace(th["lamp"], ""), vm._lock_spec(None))
            chk("頁面:VisualSpecLock audit 綠(燈色由燈鎖管)", au["lamp"] == "GREEN", au)
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    n = sum(ok)
    print("%s selftest %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"))
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=TAG)
    ap.add_argument("verb", nargs="?", choices=["classify", "show"], default="classify")
    ap.add_argument("code", nargs="?")
    ap.add_argument("--system", choices=SYSTEMS)
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--brief", action="store_true", help="只印矩陣,不印逐條")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    res = classify(systems=(a.system,) if a.system else SYSTEMS)
    if a.verb == "show":
        r = next((x for x in res["rows"] if x["code"] == a.code), None)
        if not r:
            print(f"[{TAG}] 找不到 {a.code}")
            return 1
        print(json.dumps({k: r[k] for k in ("code", "name", "cls", "conf", "how", "hits", "scores", "lamp")}, ensure_ascii=False, indent=1))
        return 0
    print_matrix(res, detail=not a.brief)
    if not a.no_write:
        files = write(res, VIA / "VIA_Reports" / "vcgc")
        print("  [頁] " + " · ".join(files))
        if a.open:
            import webbrowser  # noqa: PLC0415
            webbrowser.open(Path(files[1]).as_uri())
    print(f"NEXT: {'補關鍵字或 overrides(紅 / 黃列)' if res['lamp'] != 'GREEN' else '看 WFTAX_latest.html;新流程進冊後重跑 classify'}")
    return 0 if res["lamp"] != "RED" else 1


if __name__ == "__main__":
    sys.exit(main())
