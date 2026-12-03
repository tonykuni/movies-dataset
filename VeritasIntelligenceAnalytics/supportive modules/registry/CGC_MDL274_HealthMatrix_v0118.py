#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL274_HealthMatrix v0118 — 薄尾(v0117 以前一字不動):健康矩陣頁頂加「三燈提醒」與「問題矩陣」,大表預設收合

操作員 2026-12-03:「USE STANDARD TEMPLATE WITH SMALLER WORDS · AUTO OPTIMIZING MATRIX FORMATS & LAYOUTS ·
THREE LIGHTS REMINDER FOR VRN VDF AND VCGC FOR CURRENT STAGE · SIMPLE CLEAR WELL-ORGANIZED」(並貼上 10-13 的舊健康矩陣頁)。
本版只在 matrix 動詞跑完後,對同一張頁(VIA_Reports/review/vcgc_health/HEALTH_MATRIX_latest.html)加三件事:
  ① 三燈提醒(每系統一列):健康 · 驗證 · 主機。現階段 = 第一盞不是綠的燈,後面一行下一步。
     健康 = 本頁各系統燈(各 SystemManager 自報,母系統只讀);驗證 = VCGC 交接(handoff)燈 / VDF · VRN 啟動收據燈
     (讀 VCGC_CommandHub check 的 CHECK_latest.json,沒有 = 灰);主機 = check 在 Windows 主機跑過才綠,否則灰「未在主機實跑」。
  ② 問題矩陣:非綠的檔族依原因分列(AST 壞 · 網橋缺 · 無號 · 未登記 · 無橋 · 舊網橋 · 副本檔名 · 版號有洞 · 同版號重複 · 尾版無版號 · 其他)× 系統,只放數字。
  ③ 原本的大表(檔案 / 引擎)改為預設收合;篩選鈕與內容不變。
顏色只用前版的燈色(LAMP)與範本 CSS 變數;不新增色碼、不改字體。重跑不重複插。只寫同一張頁與同夾 JSON 旁註。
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
import json
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL274_HealthMatrix"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})\.py$", str(p))
    return int(m.group(1)) if m else -1


_SELF_N = _vnum(__file__)
PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v[0-9][0-9][0-9][0-9].py") if _vnum(p) < _SELF_N), key=_vnum)
_spec = importlib.util.spec_from_file_location("cgc_mdl274_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
VERSION = "v%04d" % _SELF_N
SYSTEMS = ("VCGC", "VDF", "VRN")
STAGES = ("健康", "驗證", "主機")
MARK = "<!-- VIA:THREE-LIGHTS:v0118 -->"
NEXT = {
    ("VCGC", "健康"): "黃列看下方問題矩陣:補號 · 登記 · 版號語意(副本檔名照裁定 2 三條件才刪)",
    ("VCGC", "驗證"): "via-vcgc handoff check → 相依變了的案 handoff test <案> → handoff checkpoint",
    ("VDF", "健康"): "VDF_SystemManager 自己補:登記 · 號 · 版號語意(VCGC 只讀)",
    ("VDF", "驗證"): "VDF_SystemManager 尾版重跑啟動(ACTIVATE_VDF 收據);紅照收據的 flows 逐項看",
    ("VRN", "健康"): "VRN_SystemManager 自己補:網橋缺 · 登記 · 號(VCGC 只讀)",
    ("VRN", "驗證"): "VRN_SystemManager 尾版重跑啟動(VRN_Launch 收據)",
}
HOST_NEXT = "主機一行:Invoke-VIA-One check(VCGC_CommandHub check;容器結果不算主機)"
REASONS = (("AST 壞", "RED"), ("網橋缺", "RED"), ("無號", "YELLOW"), ("未登記", "YELLOW"), ("無橋", "YELLOW"),
           ("舊網橋", "YELLOW"), ("副本檔名", "YELLOW"), ("版號有洞", "YELLOW"), ("同版號重複", "YELLOW"),
           ("尾版無版號", "YELLOW"), ("其他", "YELLOW"))


def __getattr__(name: str):
    """薄尾轉接:本版沒蓋的公開名稱照前版(TAILAPI)。"""
    return getattr(PRIOR, name)


def _lamp_color(l: str) -> str:
    return PRIOR.LAMP.get(l, PRIOR.LAMP["GRAY"])


def _dot(l: str) -> str:
    return f"<i class='lp {html.escape(l)}' style='background:{_lamp_color(l)}'></i>"


def _read(p: Path) -> dict:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def lights(health: dict, check: dict) -> list:
    """每系統三燈 + 現階段 + 下一步。health = HEALTH_MATRIX_latest.json;check = CHECK_latest.json(可空)。"""
    subs = health.get("subs") or {}
    parts = check.get("parts") or {}
    rec = (parts.get("receipts") or {}).get("rows") or {}
    if isinstance(rec, str):
        try:
            rec = json.loads(rec)
        except ValueError:
            rec = {}
    host = bool(check.get("host")) and check.get("lamp") in ("GREEN", "YELLOW", "RED")
    out = []
    for s in SYSTEMS:
        h = (subs.get(s) or {}).get("lamp") or "GRAY"
        if s == "VCGC":
            v = (parts.get("handoff") or {}).get("lamp") or "GRAY"
            vsrc = "交接 handoff"
        else:
            r = rec.get(f"{s} 啟動") or {}
            v = r.get("lamp") or "GRAY"
            vsrc = f"啟動收據 {str(r.get('at') or '')[:10]}".strip()
        hs = "GREEN" if host else "GRAY"
        lamps = {"健康": h, "驗證": v, "主機": hs}
        stage = next((k for k in STAGES if lamps[k] != "GREEN"), None)
        nxt = "全綠:照常監控" if stage is None else (HOST_NEXT if stage == "主機" else NEXT.get((s, stage), ""))
        out.append({"sys": s, "lamps": lamps, "stage": stage or "完成", "next": nxt, "verify_src": vsrc,
                    "health_ts": str((subs.get(s) or {}).get("ts") or "")[:10]})
    return out


def reason_of(r: dict) -> list:
    sem = str(r.get("semantic") or "")
    out = []
    if r.get("ast_ok") is False:
        out.append("AST 壞")
    if r.get("net_use") and not r.get("net_ok"):
        out.append("網橋缺")
    if not r.get("number") or r.get("number") == "—":
        out.append("無號")
    if r.get("registered") is False:
        out.append("未登記")
    if r.get("accel") is False:
        out.append("無橋")
    if str(r.get("net_note") or "").startswith("舊版"):
        out.append("舊網橋")
    for key, lab in (("副本檔名", "副本檔名"), ("版號有洞", "版號有洞"), ("同版號重複", "同版號重複"), ("尾版無版號", "尾版無版號")):
        if key in sem:
            out.append(lab)
    if not out and r.get("lamp") == "YELLOW":
        out.append("舊網橋")   # 前版黃燈規則刪去其他條件後只剩 net_old(檔內有舊網橋字樣;不出網的檔 net_note 空白)
    return out or ["其他"]


def problem_matrix(health: dict) -> dict:
    subs = health.get("subs") or {}
    m = {lab: {s: 0 for s in SYSTEMS} for lab, _ in REASONS}
    for s in SYSTEMS:
        for r in (subs.get(s) or {}).get("files") or []:
            if r.get("lamp") in ("GREEN", None):
                continue
            for lab in reason_of(r):
                m[lab][s] += 1
    return m


def block_html(L: list, M: dict) -> str:
    e = html.escape
    css = ("<style>.tl{margin:6px 0 10px}.tl table{border-collapse:collapse;width:100%;font-size:var(--fs-note,12px)}"
           ".tl th,.tl td{border-bottom:1px solid var(--line);padding:3px 6px;text-align:left;vertical-align:middle;word-break:break-word}"
           ".tl th{color:var(--dim);font-weight:600}.tl .n{font-family:var(--mono);text-align:right}.tl .z{color:var(--dim)}"
           ".tl h2{font-size:var(--fs-title,14px);margin:8px 0 4px}.tl .row3{white-space:nowrap}</style>")
    rows = []
    for x in L:
        three = " ".join(f"{_dot(x['lamps'][k])}{e(k)}" for k in STAGES)
        rows.append(f"<tr><td><b>{e(x['sys'])}</b></td><td class='row3'>{three}</td><td><b>{e(x['stage'])}</b></td>"
                    f"<td>{e(x['next'])}</td><td class='z'>健康 {e(x['health_ts'] or '—')} · 驗證 {e(x['verify_src'] or '—')}</td></tr>")
    t1 = ("<h2>三燈提醒 · 現階段</h2><table><thead><tr><th>系統</th><th>健康 · 驗證 · 主機</th><th>現階段</th><th>下一步</th><th>來源</th></tr></thead>"
          f"<tbody>{''.join(rows)}</tbody></table>")
    mrows = []
    for lab, sev in REASONS:
        c = M.get(lab) or {}
        tot = sum(c.values())
        if not tot:
            continue
        cells = "".join(f"<td class='n{'' if c[s] else ' z'}'>{c[s] if c[s] else '·'}</td>" for s in SYSTEMS)
        mrows.append(f"<tr><td>{_dot(sev)}{e(lab)}</td>{cells}<td class='n'><b>{tot}</b></td></tr>")
    t2 = ("<h2>問題矩陣 · 非綠檔族依原因(一族可多因)</h2><table><thead><tr><th>原因</th>"
          + "".join(f"<th class='n'>{s}</th>" for s in SYSTEMS) + "<th class='n'>合計</th></tr></thead>"
          f"<tbody>{''.join(mrows) or '<tr><td colspan=5>全綠</td></tr>'}</tbody></table>")
    return f"{MARK}{css}<div class='tl'>{t1}{t2}</div>"


def enhance(out_dir: Path, check_path: Path) -> dict:
    """對同一張健康矩陣頁插三燈與問題矩陣、大表收合;重跑先拿掉舊塊再插(不重複)。回 {lights, matrix, page}。"""
    page = out_dir / "HEALTH_MATRIX_latest.html"
    health = _read(out_dir / "HEALTH_MATRIX_latest.json")
    if not page.exists() or not health:
        return {"error": "健康矩陣頁或 JSON 不在(先跑 matrix)"}
    L, M = lights(health, _read(check_path)), problem_matrix(health)
    t = page.read_text(encoding="utf-8")
    t = re.sub(re.escape(MARK) + r"<style>.*?</style><div class='tl'>.*?</table></div>", "", t, flags=re.S)
    blk = block_html(L, M)
    anchor = t.find('<div class="grid">')
    t = (t[:anchor] + blk + t[anchor:]) if anchor >= 0 else t.replace("<body>", "<body>" + blk, 1)
    t = t.replace("<details open><summary>檔案 / 引擎", "<details><summary>檔案 / 引擎", 1)
    page.write_text(t, encoding="utf-8")
    side = {"engine": Path(__file__).stem, "lights": L, "matrix": M}
    (out_dir / "THREE_LIGHTS_latest.json").write_text(json.dumps(side, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"lights": L, "matrix": M, "page": str(page)}


def card(res: dict) -> str:
    sym = {"GREEN": "綠", "YELLOW": "黃", "RED": "紅", "GRAY": "灰"}
    lines = [f"[三燈] {x['sys']:<4} 健康 {sym.get(x['lamps']['健康'], '灰')} · 驗證 {sym.get(x['lamps']['驗證'], '灰')} · 主機 {sym.get(x['lamps']['主機'], '灰')}"
             f" → 現階段 {x['stage']} · {x['next']}" for x in res.get("lights") or []]
    tot = {s: sum((res.get("matrix") or {}).get(lab, {}).get(s, 0) for lab, _ in REASONS) for s in SYSTEMS}
    lines.append("[問題矩陣] " + " · ".join(f"{s} {tot[s]}" for s in SYSTEMS) + f" · 頁 {res.get('page', '')}")
    return "\n".join(lines)


def main(argv=None) -> int:
    if os.environ.get("VIA_FROM_VCGC") != "YES":
        print("[VCGC] 拒絕。只能經 via-vcgc。")
        return 2
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a[:2]:
        return selftest()
    rc = PRIOR.main(a)
    if a and a[0] == "matrix":
        P = PRIOR._paths()
        res = enhance(P["out"], P["reports"] / "vcgc" / "check" / "CHECK_latest.json")
        print(card(res) if "error" not in res else f"[三燈] 灰 · {res['error']}")
    return rc


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    prc = PRIOR.selftest()
    chk("⓪ 前版 v0117 整條鏈自測 PASS", prc == 0, f"rc {prc}")
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋在第 3 行且執行時載到", src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and VIA_ACCEL is not None)
    f = lambda **k: dict({"lamp": "YELLOW", "number": "N1", "registered": True, "accel": True, "net_use": False, "net_ok": True, "ast_ok": True, "semantic": ""}, **k)  # noqa: E731
    health = {"subs": {
        "VCGC": {"lamp": "GREEN", "ts": "2026-12-03T00:00:00", "files": [f(lamp="GREEN")]},
        "VDF": {"lamp": "YELLOW", "ts": "2026-12-02T00:00:00", "files": [f(semantic="副本檔名((1)/_sha)→ DORMANT 候選", number="—"), f(semantic="版號有洞(100–105 共 4)")]},
        "VRN": {"lamp": "RED", "ts": "2026-12-01T00:00:00", "files": [f(lamp="RED", net_use=True, net_ok=False), f(lamp="RED", ast_ok=False, registered=False)]}}}
    check = {"host": False, "lamp": "RED", "parts": {"handoff": {"lamp": "RED"}, "receipts": {"rows": json.dumps(
        {"VDF 啟動": {"lamp": "GREEN", "at": "2026-12-02T23:28:59"}, "VRN 啟動": {"lamp": "YELLOW", "at": "2026-12-02T23:22:18Z"}})}}}
    L = {x["sys"]: x for x in lights(health, check)}
    chk("② 三燈:VCGC 健康綠 → 現階段 驗證(交接紅)", L["VCGC"]["lamps"] == {"健康": "GREEN", "驗證": "RED", "主機": "GRAY"} and L["VCGC"]["stage"] == "驗證", L["VCGC"])
    chk("③ 三燈:VDF 健康黃 → 現階段 健康;驗證讀啟動收據(綠)", L["VDF"]["stage"] == "健康" and L["VDF"]["lamps"]["驗證"] == "GREEN" and "2026-12-02" in L["VDF"]["verify_src"])
    chk("④ 非主機 = 主機燈灰、不冒充綠;沒有 check = 驗證灰", all(x["lamps"]["主機"] == "GRAY" for x in L.values())
        and all(x["lamps"]["驗證"] == "GRAY" for x in lights(health, {})))
    allg = {"subs": {s: {"lamp": "GREEN", "files": []} for s in SYSTEMS}}
    G = lights(allg, {"host": True, "lamp": "GREEN", "parts": {"handoff": {"lamp": "GREEN"}, "receipts": {"rows": {"VDF 啟動": {"lamp": "GREEN"}, "VRN 啟動": {"lamp": "GREEN"}}}}})
    chk("⑤ 三燈全綠(主機跑過)→ 現階段 完成", all(x["stage"] == "完成" for x in G))
    M = problem_matrix(health)
    chk("⑥ 問題矩陣:原因 × 系統計數對(一族可多因 · 綠列不算)", M["副本檔名"]["VDF"] == 1 and M["無號"]["VDF"] == 1 and M["版號有洞"]["VDF"] == 1
        and M["網橋缺"]["VRN"] == 1 and M["AST 壞"]["VRN"] == 1 and M["未登記"]["VRN"] == 1 and sum(M[k]["VCGC"] for k in M) == 0 and M["其他"]["VRN"] == 0, M)
    chk("⑥b 舊網橋 · 尾版無版號 各自成列;黃燈無其他因 = 舊網橋字樣,紅燈無因才落「其他」", reason_of(f(net_note="舊版網橋(無版號)→ 改接")) == ["舊網橋"]
        and reason_of(f(semantic="尾版無版號")) == ["尾版無版號"] and reason_of(f()) == ["舊網橋"] and reason_of(f(lamp="RED")) == ["其他"])
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "HEALTH_MATRIX_latest.json").write_text(json.dumps(health), encoding="utf-8")
        (d / "HEALTH_MATRIX_latest.html").write_text('<html><body><h1>x</h1><div class="grid">G</div><details open><summary>檔案 / 引擎(每族一列)</summary><table></table></details></body></html>', encoding="utf-8")
        (d / "CHECK_latest.json").write_text(json.dumps(check), encoding="utf-8")
        r1 = enhance(d, d / "CHECK_latest.json")
        t1 = (d / "HEALTH_MATRIX_latest.html").read_text(encoding="utf-8")
        enhance(d, d / "CHECK_latest.json")
        t2 = (d / "HEALTH_MATRIX_latest.html").read_text(encoding="utf-8")
        chk("⑦ 頁:三燈與問題矩陣插在系統卡前 · 大表收合", t1.index(MARK) < t1.index('<div class="grid">') and "<details><summary>檔案 / 引擎" in t1
            and "三燈提醒" in t1 and "問題矩陣" in t1)
        chk("⑧ 重跑不重複插(冪等)", t1 == t2 and t2.count(MARK) == 1)
        hexes = set(re.findall(r"#[0-9a-fA-F]{6}\b", t1[t1.index(MARK):t1.index('<div class="grid">')]))
        chk("⑨ 只用前版燈色,不新增色碼", hexes <= set(PRIOR.LAMP.values()), hexes)
        chk("⑩ 卡:每系統一行三燈 + 問題矩陣一行", card(r1).count("[三燈]") == 3 and "[問題矩陣]" in card(r1))
        chk("⑪ 頁或 JSON 不在 = 誠實回錯、不寫檔", "error" in enhance(d / "nope", d / "CHECK_latest.json"))
    n, p = len(ok), sum(ok)
    print(f"[計] {STEM} {VERSION} 自測 {p}/{n} {'PASS' if p == n else 'FAIL'}")
    return 0 if p == n else 1


if __name__ == "__main__":
    sys.exit(main())
