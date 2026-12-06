#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL102_CommandRoster v0102 — 薄尾(v0101 一字不動):短指令整合對位(VCGC-REQ336)

操作員 2026-12-03:「用 vcgc token-saving tools to restructure 引擎指令過多可用工具整合」。
本版做兩件事,都只讀 PS、只寫 VCGC 自己的冊:
  ① 正道來源改讀路由冊:v0101 的 profile_cmds() 只認舊點源(實測只剩 4 支);改讀
     VIA_ShortCommand_PyRoute_SSOT 尾版的 routes(212 支 via-* 短令,每支取最後一次定義)。
  ② routes 動詞:路由冊上 state = TODO / FORWARD 的列,`to` 全是空的(沒寫要併到哪)。
     逐支找 Register-VIA-Commands-v*.ps1 裡最後一次定義,照本體機械分類並寫出確切目標:
       ALIAS       只轉呼叫另一支 via-*(同一件事兩種打法)→ to = 被轉的那支
       VCGC_VERB   經 Invoke-VIAScopedVcgc / via-vcgc run 叫 VCGC 動詞 → to = 那個動詞
       ENGINE_GATE 經 Invoke-VIAEngineGate 叫系統引擎閘 → to = <系統> engine gate
       PS_LAUNCHER 跑一支 *-v*.ps1 啟動器 → to = 那支啟動器的 glob
       MULTI       依序叫兩支以上 via-* → to = 依序清單
       OTHER       以上都不是(照實標,不猜)
     多步編排類(all / allgreen / allinone / oneshot / pipeline / go / mobile / autorun)另標
     merge_candidate = CGC_SystemManager launch(REQ335 點名的一條龍),一律 CANDIDATE_UNVERIFIED:
     要退役原短令仍照「刪舊版先證明」,改 .ps1 不在授權內(待裁定 10)。
  routes --write-book 出路由冊下一版號(只增:既有列與欄一字不動,只補空的 to 與新欄;已存在就拒絕)。
零網路 · 零 TA-Lib · 不設同意閘 · 不改任何 .ps1 · 不寫別的系統的檔。
用法:python CGC_MDL102_CommandRoster_v0102.py [--print] | routes [--json] [--write-book] | --selftest
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
try:
    import os as _sa_os
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_hit = None
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.append(_sa_Path(_sa_os.environ["VIA_REPO"]).resolve())
    for _sa_r in _sa_roots:
        for _sa_q in (_sa_r, *_sa_r.parents):
            for _sa_c in (_sa_q / "supportive modules", _sa_q / "VeritasIntelligenceAnalytics" / "supportive modules"):
                if (_sa_c / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit:
                break
        if _sa_hit:
            break
    if _sa_hit and str(_sa_hit) not in _sa_sys.path:
        _sa_sys.path.insert(0, str(_sa_hit))
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席時照樣載得起來
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIA = HERE.parent.parent
_STEM = "CGC_MDL102_CommandRoster"
VERSION = "v0102"
TAG = f"{_STEM} {VERSION}"
BOOK_STEM = "VIA_ShortCommand_PyRoute_SSOT"
PS_GLOB = "Register-VIA-Commands-v0*.ps1"
OPEN_STATES = ("TODO", "FORWARD")
ORCHESTRATORS = ("via-all", "via-allgreen", "via-allinone", "via-oneshot", "via-pipeline",
                 "via-go", "via-mobile", "via-autorun")
LAUNCH = "CGC_SystemManager launch"


def _vnum(p) -> int:
    """Version number of a family file (-1 when absent)."""
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


_BELOW = [p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)]
if not _BELOW:   # 放錯倉:照實停,不丟例外
    print(f"[RED] {HERE} 沒有 {_STEM} 前版;這份不是主工作倉。", flush=True)
    raise SystemExit(3)
PRIOR_PATH = max(_BELOW, key=_vnum)
_spec = importlib.util.spec_from_file_location(f"cgc_prior_for_{_STEM}_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(PRIOR)


def __getattr__(name):
    return getattr(PRIOR, name)


# ---------- 讀冊 / 讀 PS(只讀) ----------
def book_tail(reg: Path = HERE):
    """路由冊尾版路徑(沒有 → None)。"""
    c = [p for p in reg.glob(BOOK_STEM + "_v*.json") if _vnum(p) >= 0]
    return max(c, key=_vnum) if c else None


def load_book(reg: Path = HERE):
    p = book_tail(reg)
    return (p, json.loads(p.read_text(encoding="utf-8"))) if p else (None, None)


def profile_cmds() -> list:
    """① 正道 = 路由冊尾版的 routes(取代 v0101 只認舊點源)。冊缺 → 退回 v0101 的盤法。"""
    _, bk = load_book()
    if not bk:
        return PRIOR.profile_cmds()
    return [{"cmd": r["name"], "kind": "PROFILE_" + str(r.get("state")), "src": r.get("defined_in", ""),
             "note": str(r.get("to") or (bk.get("states") or {}).get(r.get("state"), ""))[:70]}
            for r in bk.get("routes", [])]


def last_defs(via: Path, names: set) -> dict:
    """每個名字在 Register-VIA-Commands 各版中最後一次的 function 本體 → {name: (檔名, 本體)}。"""
    files = sorted(via.glob(PS_GLOB), key=lambda p: int(re.search(r"v(\d+)", p.stem).group(1)))
    out = {}
    for f in files:
        t = f.read_text(encoding="utf-8-sig", errors="replace")
        for m in re.finditer(r"(?im)^\s*function\s+(?:global:)?([\w-]+)\s*(?:\([^)]*\))?\s*\{", t):
            name = m.group(1).lower()
            if name not in names:
                continue
            i, depth, quote = m.end(), 1, ""
            while i < len(t) and depth:
                ch = t[i]
                if quote:
                    quote = "" if ch == quote and t[i - 1] != "`" else quote
                elif ch in "\"'":
                    quote = ch
                elif ch == "#" and (i == 0 or t[i - 1] in " \t\n;"):
                    nl = t.find("\n", i)
                    i = len(t) if nl < 0 else nl
                    continue
                else:
                    depth += {"{": 1, "}": -1}.get(ch, 0)
                i += 1
            out[name] = (f.name, t[m.end():i - 1])
    return out


def _strip(body: str) -> str:
    return "\n".join(ln.split(" #", 1)[0] for ln in body.splitlines() if not ln.strip().startswith("#")).strip()


INLINE_LINES = 8   # 本體敘述行數 ≥ 這個 = PS 內含邏輯(要先移成 Python,沒有單一目標)
_STR = re.compile(r"\"(?:[^\"`]|`.)*\"|'[^']*'")


def classify(name: str, body: str) -> dict:
    """照本體機械分類 → {kind, to, calls};認不出就 OTHER,不猜。字串裡提到的 via-* 不算呼叫。"""
    b = _strip(body)
    code = _STR.sub('""', b)
    calls = list(dict.fromkeys(c.lower() for c in re.findall(r"(?<![\w$-])(via-[\w-]+)\b", code) if c.lower() != name))
    lines = sum(1 for ln in b.splitlines() if ln.strip() and ln.strip() not in ("{", "}"))
    m = re.search(r"Invoke-VIAScopedVcgc\s+\"[^\"]+\"\s+\(@\(([^)]*)\)", b)
    if m:
        parts = [x.strip(" '\"") for x in m.group(1).split(",") if x.strip(" '\"")]
        return {"kind": "VCGC_VERB", "to": "via-vcgc run " + " ".join(parts), "calls": calls}
    gates = list(dict.fromkeys(re.findall(r"Invoke-VIAEngineGate\s+'(\w+)'", b)))
    if gates:
        return {"kind": "ENGINE_GATE", "to": " + ".join(f"{g.upper()}_SystemManager engine gate" for g in gates), "calls": calls}
    if lines >= INLINE_LINES:
        return {"kind": "PS_INLINE", "to": None, "calls": calls}
    m = re.search(r"[\"']([A-Za-z][\w-]*-v\*\.ps1)[\"']", b)
    if m:   # 啟動器勝過退路呼叫
        return {"kind": "PS_LAUNCHER", "to": m.group(1), "calls": calls}
    if calls == ["via-vcgc"]:
        v = re.search(r"\bvia-vcgc((?:\s+[A-Za-z][\w.-]*)*)", code)
        return {"kind": "VCGC_VERB", "to": ("via-vcgc" + (v.group(1) if v else "")).strip(), "calls": calls}
    if len(calls) == 1:
        a = re.search(re.escape(calls[0]) + r"((?:\s+[A-Za-z][\w-]*)*)\s*@args", code, re.I)
        return {"kind": "ALIAS", "to": (calls[0] + (a.group(1) if a else "")).strip(), "calls": calls}
    if len(calls) >= 2:
        return {"kind": "MULTI", "to": " → ".join(calls), "calls": calls}
    return {"kind": "OTHER", "to": None, "calls": calls}


def routes(via: Path = VIA, reg: Path = HERE) -> dict:
    """路由冊上 TODO / FORWARD 列的對位結果(只讀)。"""
    path, bk = load_book(reg)
    if not bk:
        return {"lamp": "RED", "error": f"找不到 {BOOK_STEM}_v*.json", "rows": []}
    want = {r["name"]: r for r in bk.get("routes", []) if r.get("state") in OPEN_STATES}
    defs = last_defs(via, set(want))
    rows = []
    for name, r in want.items():
        src, body = defs.get(name, (None, ""))
        c = classify(name, body) if src else {"kind": "NOT_FOUND", "to": None, "calls": []}
        row = {"name": name, "state": r["state"], "owner": r.get("owner"), "def": src, **c}
        if name in ORCHESTRATORS:
            row["merge_candidate"] = LAUNCH
        rows.append(row)
    kinds = {}
    for x in rows:
        kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
    unresolved = [x["name"] for x in rows if x["kind"] in ("OTHER", "NOT_FOUND")]
    # 三數:應列 = 冊上 TODO/FORWARD 列數 · 已列 = 有定義的 · 略過 = 找不到定義或分不出目標
    lamp = "GREEN" if not unresolved else "YELLOW"
    return {"lamp": lamp, "book": path.name, "should": len(want), "listed": sum(1 for x in rows if x["def"]),
            "skipped": unresolved, "kinds": kinds, "rows": rows}


def next_book(bk: dict, res: dict, src_name: str) -> dict:
    """路由冊下一版內容:既有列與欄不動,只補空的 to,另加 kind / target_def / merge_candidate / merge_status。"""
    new = json.loads(json.dumps(bk))
    by = {x["name"]: x for x in res["rows"]}
    for r in new.get("routes", []):
        x = by.get(r["name"])
        if not x:
            continue
        if not r.get("to") and x["to"]:
            r["to"] = x["to"]
        r["kind"] = x["kind"]
        r["target_def"] = x["def"]
        if x["kind"] == "PS_INLINE":
            r["calls"] = x["calls"]
        if x.get("merge_candidate"):
            r["merge_candidate"] = x["merge_candidate"]
            r["merge_status"] = "CANDIDATE_UNVERIFIED"
    v = _vnum(Path(src_name).with_suffix("")) + 1
    new["version"] = f"{v:04d}"
    new["prior"] = src_name
    new["created_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    new["route_mapping"] = {"by": TAG, "req": "VCGC-REQ336", "kinds": res["kinds"],
                            "merge_rule": "merge_candidate 只是對位;退役原短令照「刪舊版先證明」,改 .ps1 待裁定 10"}
    return new


def write_book(reg: Path, bk: dict, src: Path, res: dict) -> Path:
    """原子寫下一版號(暫存檔 → os.replace);目標已存在就拒絕。"""
    new = next_book(bk, res, src.name)
    dst = reg / f"{BOOK_STEM}_v{new['version']}.json"
    if dst.exists():
        raise FileExistsError(f"{dst.name} 已存在(版號不覆寫)")
    old_names = [r["name"] for r in bk.get("routes", [])]
    if [r["name"] for r in new["routes"]] != old_names:
        raise RuntimeError("新冊版列數 / 順序與前版不同(只增律)")
    fd, tmp = tempfile.mkstemp(prefix=dst.stem + ".", suffix=".sdd_tmp", dir=str(reg))
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(new, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    if Path(tmp).stat().st_size == 0:
        os.unlink(tmp)
        raise RuntimeError("暫存檔是空的")
    os.replace(tmp, dst)
    return dst


def cmd_routes(argv: list, via: Path = VIA, reg: Path = HERE) -> int:
    res = routes(via, reg)
    if res.get("error"):
        print(f"[{TAG}] [RED] {res['error']}")
        return 1
    if "--json" in argv:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(f"[{TAG}] routes {res['lamp']} · 冊 {res['book']} · 應列 {res['should']} · 已列 {res['listed']} · 略過 {len(res['skipped'])}"
              f" · {' · '.join(f'{k} {v}' for k, v in sorted(res['kinds'].items()))}")
        for x in sorted(res["rows"], key=lambda x: (x["kind"], x["name"])):
            mc = f"  ⇒ {x['merge_candidate']}(候選)" if x.get("merge_candidate") else ""
            print(f"  {x['kind']:<11} {x['name']:<20} → {str(x['to'])[:70]}{mc}")
        if res["skipped"]:
            print(f"  [略過] {', '.join(res['skipped'])}(分不出目標,照實列)")
    if "--write-book" in argv:
        path, bk = load_book(reg)
        try:
            dst = write_book(reg, bk, path, res)
        except (FileExistsError, RuntimeError) as e:
            print(f"[{TAG}] [RED] 不寫冊:{e}")
            return 1
        print(f"[{TAG}] 寫冊 {dst.name}(前版 {path.name} 一字不動)")
    return 0 if res["lamp"] == "GREEN" else 2


def install():
    """把 ① 新來源接進前版的 gather()(前版用模組全域名查 profile_cmds)。"""
    PRIOR.profile_cmds = profile_cmds


def uninstall():
    PRIOR.profile_cmds = _PRIOR_PROFILE


_PRIOR_PROFILE = PRIOR.profile_cmds


# ---------- 自測(全在暫存夾造資料;零網路) ----------
def selftest() -> int:
    fails, seen = [], []

    def chk(name, cond, note=""):
        seen.append(name)
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{(' · ' + note) if note else ''}")
        if not cond:
            fails.append(name)

    chk("加速器執行時載到", VIA_ACCEL is not None, "VIA_ACCEL is not None")
    chk("前版鏈", PRIOR_PATH.name == f"{_STEM}_v0101.py" or _vnum(PRIOR_PATH) < _vnum(__file__), PRIOR_PATH.name)
    c = classify("via-env", " via-envgov @args ")
    chk("ALIAS 單轉", (c["kind"], c["to"]) == ("ALIAS", "via-envgov"), str(c))
    c = classify("via-vrnval", " via-closeout vrn @args ")
    chk("ALIAS 帶固定參數", c["to"] == "via-closeout vrn", str(c))
    c = classify("via-duck", " Invoke-VIAScopedVcgc \"via-duck\" (@('CGC_MDL261_UIEngine', 'duck') + (Add-VIAUiHome $args)) ")
    chk("VCGC_VERB", (c["kind"], c["to"]) == ("VCGC_VERB", "via-vcgc run CGC_MDL261_UIEngine duck"), str(c))
    c = classify("via-cmds", " via-vcgc run CGC_MDL253_ToolingInventory cmds @args } else { via-vcgc run @va ")
    chk("VCGC_VERB 停在非字詞", c["to"] == "via-vcgc run CGC_MDL253_ToolingInventory cmds", str(c))
    c = classify("via-engines", " Invoke-VIAEngineGate 'vdf' @('list')\n Invoke-VIAEngineGate 'vrn' @('list') ")
    chk("ENGINE_GATE 兩系統", c["kind"] == "ENGINE_GATE" and "VDF_" in c["to"] and "VRN_" in c["to"], str(c))
    c = classify("via-all", " pwsh -NoProfile -File (Get-VIANewest $VIA \"Invoke-VIA-All-v*.ps1\") @args ")
    chk("PS_LAUNCHER", (c["kind"], c["to"]) == ("PS_LAUNCHER", "Invoke-VIA-All-v*.ps1"), str(c))
    c = classify("via-oneshot", " $t = (Get-ChildItem -Filter \"Invoke-VIA-OneShot-v*.ps1\"); if ($t) { & $t } else { via-unstick @args } ")
    chk("啟動器勝過退路呼叫", (c["kind"], c["to"]) == ("PS_LAUNCHER", "Invoke-VIA-OneShot-v*.ps1"), str(c))
    c = classify("via-envpy", " $p = 1; if ($p) { Write-Host \"建境:via-envgov apply\" } ")
    chk("字串裡的名字不算呼叫", c["kind"] == "OTHER" and c["calls"] == [], str(c))
    c = classify("via-bg", "\n".join(["$a = %d" % i for i in range(9)] + ["via-align @args"]))
    chk("長本體 = PS_INLINE 不給假目標", c["kind"] == "PS_INLINE" and c["to"] is None and c["calls"] == ["via-align"], str(c))
    c = classify("via-go", " via-reload; via-six --no-open; via-fixall run @args ")
    chk("MULTI 依序", (c["kind"], c["to"]) == ("MULTI", "via-reload → via-six → via-fixall"), str(c))
    c = classify("via-x", " Write-Host 'hi' ")
    chk("OTHER 不猜", (c["kind"], c["to"]) == ("OTHER", None), str(c))
    c = classify("via-y", " # via-zzz in a comment\n via-envgov @args ")
    chk("註解裡的名字不算", c["to"] == "via-envgov", str(c))

    with tempfile.TemporaryDirectory() as td:
        via = Path(td)
        reg = via / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        (via / "Register-VIA-Commands-v0100.ps1").write_text(
            "function global:via-env { via-old @args }\nfunction global:via-go { via-a; via-b @args }\n", encoding="utf-8")
        (via / "Register-VIA-Commands-v0101.ps1").write_text(
            "function global:via-env { via-envgov @args } # { brace in comment\r\n"
            "function global:via-all { pwsh -File (Get-VIANewest $VIA \"Invoke-VIA-All-v*.ps1\") @args }\r\n"
            "function global:via-str { Write-Host \"}{\" }\r\n", encoding="utf-8")
        book = {"name": BOOK_STEM, "version": "0100", "states": {"TODO": "t", "FORWARD": "f"},
                "routes": [{"name": "via-env", "state": "FORWARD", "to": None},
                           {"name": "via-go", "state": "FORWARD", "to": None},
                           {"name": "via-all", "state": "TODO", "to": None},
                           {"name": "via-str", "state": "TODO", "to": None},
                           {"name": "via-keep", "state": "PY_ALREADY", "to": "X_v*.py"}]}
        src = reg / f"{BOOK_STEM}_v0100.json"
        src.write_text(json.dumps(book), encoding="utf-8")
        before = src.read_bytes()
        res = routes(via, reg)
        by = {x["name"]: x for x in res["rows"]}
        chk("最後一次定義勝出(CRLF 檔)", by["via-env"]["to"] == "via-envgov" and by["via-env"]["def"].endswith("v0101.ps1"), str(by["via-env"]))
        chk("字串裡的大括號不斷本體", "via-str" in by and by["via-str"]["kind"] == "OTHER", str(by.get("via-str")))
        chk("編排類標 launch 候選", by["via-all"].get("merge_candidate") == LAUNCH and by["via-go"].get("merge_candidate") == LAUNCH)
        chk("三數對得上", res["should"] == 4 and res["listed"] == 4 and res["skipped"] == ["via-str"], f"{res['should']}/{res['listed']}/{res['skipped']}")
        chk("有略過 → 黃不假綠", res["lamp"] == "YELLOW")
        dst = write_book(reg, book, src, res)
        nb = json.loads(dst.read_text(encoding="utf-8"))
        chk("寫下一版號", dst.name == f"{BOOK_STEM}_v0101.json" and nb["prior"] == src.name, dst.name)
        chk("前版一字不動", src.read_bytes() == before)
        chk("列數與順序不變(只增)", [r["name"] for r in nb["routes"]] == [r["name"] for r in book["routes"]])
        keep = next(r for r in nb["routes"] if r["name"] == "via-keep")
        chk("非對位列不加欄", keep == book["routes"][-1], str(keep))
        chk("候選標未驗", next(r for r in nb["routes"] if r["name"] == "via-all")["merge_status"] == "CANDIDATE_UNVERIFIED")
        try:
            write_book(reg, book, src, res)
            chk("同版號不覆寫", False)
        except FileExistsError:
            chk("同版號不覆寫", True)
        chk("沒留暫存檔", not list(reg.glob("*.sdd_tmp")))
        install()
        chk("install 接上新來源", PRIOR.profile_cmds is profile_cmds)
        uninstall()
        chk("uninstall 還原", PRIOR.profile_cmds is _PRIOR_PROFILE)
    print(f"=== {TAG} 自測 {'PASS' if not fails else 'FAIL'} · {len(seen) - len(fails)}/{len(seen)} ===")
    return 0 if not fails else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        print(f"=== {TAG} · 自測(零網路;暫存夾造資料)===")
        return selftest()
    if argv and argv[0] == "routes":
        return cmd_routes(argv[1:])
    install()
    return PRIOR.run("--print" in argv)


if __name__ == "__main__":
    raise SystemExit(main())
