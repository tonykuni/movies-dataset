#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0133 — 薄尾:新動詞 check = VCGC 省 Token 工具全景檢查,三道並行、各一條動態進度條,跑完出 HTML 報告

操作員 2026-12-02:「USE VCGC ALL TOKEN-SAVING TOOLS TO PANORAMATIC CHECK … CHECKLIST … WORKFLOW CHARTS … DID YOU ACTIVATE VDF VRN …
DO VCGC VRN VDF HAVE THEIR OWN HTML U/I」→ 先由 AI 手動做了一次;再令「this code should be generated in python and implemented with the
latest version of 加速器 · ps 只是單獨啟動它而已 · 三流程並行 · 生出來前可先測試一次 · ps 要附上動態進度條跟百分比」。
本版把那次手動檢查寫成 Python 動詞(v0132 的五道 all · 進度條 · 百分比全照舊;前版一字不動):
  Invoke-VIA-One-v0116.ps1 check [--no-open] [--fresh-matrix]   (PS 只叫 OneBoot → 本中樞;不拉齊、不擷取、不開同意閘、只讀)
  三道同時跑(v0128 的 Lane / drive:每道一條進度條 · 百分比照子階段 · 心跳 · 各道日誌):
    ① 工具道:token 第一步卡 → 工具註冊清單(鎖冊 token 那支 tools)→ 系統矩陣(CGC_MDL253 尾版 matrix --summary;有快取就 --cached)
    ② 交接道:handoff check → test --quick(VCGC 主控台尾版)
    ③ 系統道:需求冊與交接案(最近 15 條 VCGC 需求 · 狀態 · 交接案燈)→ 三系統 HTML 介面盤點 → VDF / VRN / 環境 / all 的最新收據
  外部那幾支一律經本中樞 --accel-boot 起(先載最新加速器 SUP_MDL737 尾版 → 鎖冊 Celeritas;載不到 = 紅,目標不跑)。
  內部動詞 check-part <run|req|ui|receipts> …:只給 check 的各道子行程用(run = 跑一支外部工具並收判決行;其餘三個是系統道的只讀盤點)。
  每一步寫一份 JSON(rc · 秒數 · 判決行);跑完彙總成四個答案(裝好了嗎 · 新功能 · VDF / VRN 驗證 · 各有 HTML 介面嗎)+ 檢查清單,
  寫 VIA_Reports/vcgc/check/CHECK_latest.html / .json(+ 帶時戳的一份),終端機印一張總表;沒帶 --no-open 就開報告頁。
  總 rc 照總燈(綠 0 · 黃 / 灰 2 · 紅 1;有一項紅就紅)。容器 / 非主機的總燈最多黃;子行程當掉沒寫結果算紅;
  VDF / VRN 收據要有實跑證據(VDF live 有 flows · VRN run.jobs 全跑完),只有環境燈或 dry 的收據 = 灰(未驗證),不冒充綠。主機以外跑出來的結果照實標「容器」。
零網路 · 零 TA-Lib · 本行程與子行程都不設同意閘 · 不寫任何系統的冊(只寫 VIA_Reports/vcgc/check/)。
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
import platform
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0133"
CHECK_DIR = Path("VIA_Reports") / "vcgc" / "check"
SUMMARY_RX = re.compile(r"\[(GREEN|YELLOW|RED|GRAY|OK|FAIL) *\]|\[計\]|\[交接防遺漏\]|\[工具註冊清單\]|\[AI 第一步|^(?:VDF|VRN|VCGC)\s+\d+\s")
LAMP_OF_RC = {0: "GREEN", 2: "YELLOW"}
UI_PAGES = {
    "VCGC": ["vcgc/VCGC_UI_Hub_latest.html", "vcgc/VCGC_Overview_latest.html", "panorama/dashboard_latest.html",
             "vcgc/startup_v0200/BOOT_LINKS_latest.html"],
    "VDF": ["vdf/manager/VDF_UI_Hub_latest.html", "vdf/activate/ACTIVATE_VDF_latest.html", "vdf/ENGINE_MATRIX_latest.html",
            "vdf/VDF_UI_latest.html"],
    "VRN": ["vrn2/manager/VRN_UI_Hub_latest.html", "vrn2/manager/VRN_MANAGER_MATRIX_latest.html", "vrn/launch/VRN_Launch_latest.html",
            "vrn/VRN_UI_latest.html"],
}
RECEIPTS = {
    "VDF 啟動": "vdf/activate/ACTIVATE_VDF_latest.json",
    "VRN 啟動": "vrn/launch/VRN_Launch_latest.json",
    "環境清單": "env_governance/ENV_CHECKLIST_latest.json",
    "all 收據": "vcgc/all/ALL_latest.json",
}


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


V128 = PRIOR.V128


def _newest(folder: Path, pattern: str):
    c = [p for p in Path(folder).glob(pattern) if _vnum(p) >= 0]
    return max(c, key=_vnum) if c else None


def _lamp(rc) -> str:
    return LAMP_OF_RC.get(rc, "RED") if rc is not None else "GRAY"


def _worst(lamps) -> str:
    order = ["RED", "YELLOW", "GRAY", "GREEN"]
    ls = [x for x in lamps if x]
    return next((o for o in order if o in ls), "GRAY")


def _rc_of(lamp: str) -> int:
    return {"GREEN": 0, "YELLOW": 2, "GRAY": 2}.get(lamp, 1)


# ---------------------------------------------------------------- 各步(子行程裡跑;每步寫一份 JSON)
def matrix_verdict(cmd: list) -> tuple:
    """系統矩陣的判決:同一支工具再叫一次 --json --cached(只讀快取,零重掃),把各系統 summary.lamps 併成一盞燈。
    有紅 → 紅;有黃 → 黃;全綠 / 灰 → 綠;讀不到 JSON → 黃(不冒充綠)。回 (燈, [判決行])。"""
    argv, skip = [], False
    for x in cmd:
        if skip:
            skip = False
            continue
        if x == "--width":
            skip = True
            continue
        if x != "--summary":
            argv.append(x)
    argv += [x for x in ("--json", "--cached") if x not in argv]
    try:
        cp = subprocess.run(argv, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600,
                            stdin=subprocess.DEVNULL)
        txt = cp.stdout or ""
        data = json.loads(txt[txt.index("{"):])
        tot = {"GREEN": 0, "YELLOW": 0, "RED": 0, "NA": 0}
        line = []
        for sysname, v in data.items():
            lm = (v.get("summary") or {}).get("lamps") or {}
            for k in tot:
                tot[k] += int(lm.get(k, 0) or 0)
            line.append("%s 綠 %s · 黃 %s · 紅 %s · 灰 %s" % (sysname, lm.get("GREEN", 0), lm.get("YELLOW", 0), lm.get("RED", 0), lm.get("NA", 0)))
        if not line:
            raise ValueError("JSON 沒有任何系統")
    except Exception as ex:                            # 讀不到判決 = 沒驗過,照實黃
        return "YELLOW", ["[矩陣燈] 讀不到 --json 判決(%s):不冒充綠" % type(ex).__name__]
    lamp = "RED" if tot["RED"] else ("YELLOW" if tot["YELLOW"] else "GREEN")
    return lamp, ["[矩陣燈] " + " | ".join(line) + " → " + lamp]


def part_run(name: str, out: Path, cmd: list) -> int:
    """跑一支外部工具(已經是 --accel-boot 的命令):逐行原樣印(進度條讀得到 n/N),收判決行,寫 JSON。"""
    t0 = time.time()
    keep, rc = [], None
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                             encoding="utf-8", errors="replace", bufsize=1, env=dict(os.environ, PYTHONUNBUFFERED="1"))
        for raw in iter(p.stdout.readline, ""):
            line = raw.rstrip("\n")
            print(line, flush=True)
            if SUMMARY_RX.search(line.strip()) and len(keep) < 40:
                keep.append(line.strip()[:240])
        rc = p.wait()
        rc = 128 - rc if rc is not None and rc < 0 else rc
    except OSError as e:
        keep.append("[起不來] %s" % e)
        rc = 1
    lamp = _lamp(rc)
    if name == "matrix" and rc == 0:                   # 畫得出來 ≠ 驗過:引擎卡的診斷燈要併進這一項(PR 849 Codex P2)
        lamp, extra = matrix_verdict(cmd)
        keep += extra
        rc = _rc_of(lamp)
    doc = {"name": name, "kind": "run", "rc": rc, "lamp": lamp, "seconds": round(time.time() - t0, 1), "summary": keep,
           "cmd": [Path(str(x)).name if i < 4 else str(x) for i, x in enumerate(cmd)]}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[計] %s · rc %s · %s · %.1fs" % (name, rc, doc["lamp"], doc["seconds"]), flush=True)
    return rc if rc is not None else 1


def part_req(via: Path, out: Path, last: int = 15) -> dict:
    """需求冊尾版最近 N 條 VCGC 需求 + 交接案狀態(只讀)。"""
    reg = via / V128.REG
    rq = _newest(reg, "VIA_Requirements_SSOT_v*.json")
    doc = {"name": "需求與交接案", "kind": "req", "book": rq.name if rq else None, "rows": []}
    if rq is None:
        doc.update(lamp="GRAY", note="需求冊不在")
    else:
        reqs = [x for x in json.loads(rq.read_text(encoding="utf-8")).get("requirements", []) if str(x.get("code", "")).startswith("VCGC-REQ")]
        reqs.sort(key=lambda x: int(re.sub(r"\D", "", x["code"]) or 0))
        hp = reg / "VIA_Handoff_Continuity_SSOT_v0100.json"
        items = json.loads(hp.read_text(encoding="utf-8")).get("work_items", []) if hp.is_file() else []
        by = {}
        for w in items:
            by.setdefault(w.get("requirement"), []).append({"case": w.get("case"), "state": w.get("state")})
        for x in reqs[-last:]:
            cases = by.get(x["code"], [])
            doc["rows"].append({"code": x["code"], "status": x.get("status"), "topic": str(x.get("topic", ""))[:160],
                                "modules": x.get("modules", [])[:4], "cases": cases,
                                "verified": sum(1 for c in cases if c["state"] == "VERIFIED"), "case_n": len(cases)})
        open_cases = sum(r["case_n"] - r["verified"] for r in doc["rows"])
        partial = sum(1 for r in doc["rows"] if r["status"] != "DONE")
        doc.update(lamp="GREEN" if open_cases == 0 and partial == 0 else "YELLOW", open_cases=open_cases, partial=partial,
                   note="最近 %d 條 · 交接案沒驗過 %d · 需求還沒收尾(主機未驗收)%d" % (len(doc["rows"]), open_cases, partial))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[計] %s · %s · %s" % (doc["name"], doc["lamp"], doc.get("note", "")), flush=True)
    return doc


def part_ui(via: Path, out: Path) -> dict:
    """三系統 HTML 介面盤點(只看檔在不在與時間,不開頁)。"""
    rep = via / "VIA_Reports"
    sys_rows = {}
    for i, (s, pages) in enumerate(UI_PAGES.items(), 1):
        rows = []
        for rel in pages:
            p = rep / rel
            rows.append({"page": rel, "exists": p.is_file(),
                         "mtime": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M") if p.is_file() else None})
        hub_ok = rows[0]["exists"]
        sys_rows[s] = {"lamp": "GREEN" if hub_ok else ("YELLOW" if any(r["exists"] for r in rows) else "RED"), "pages": rows}
        print("[%d/%d] %s 介面 · %s · 總入口 %s" % (i, len(UI_PAGES), s, sys_rows[s]["lamp"], "有" if hub_ok else "沒有"), flush=True)
    doc = {"name": "三系統 HTML 介面", "kind": "ui", "systems": sys_rows, "lamp": _worst(v["lamp"] for v in sys_rows.values()),
           "note": " · ".join("%s %d/%d 頁" % (s, sum(r["exists"] for r in v["pages"]), len(v["pages"])) for s, v in sys_rows.items())}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return doc


def _receipt_lamp(d: dict) -> str:
    for k in ("lamp", "verdict", "overall", "state"):
        v = str(d.get(k, "")).upper()
        if v in ("GREEN", "YELLOW", "RED", "GRAY", "OK", "PASS", "FAIL"):
            return {"OK": "GREEN", "PASS": "GREEN", "FAIL": "RED"}.get(v, v)
    if isinstance(d.get("rc"), int):
        return _lamp(d["rc"])
    return "GRAY"


def _executed(name: str, d: dict):
    """收據有沒有「真的跑過」的證據(Codex P1):VDF 要 live、不是 dry、flows 有東西;VRN 要 run.jobs 有東西且都跑完、不是 dry。
    回 (有沒有, 說明);沒有證據的收據燈最多灰,不當作「啟動並全過驗證」。"""
    if name == "VDF 啟動":
        flows = d.get("flows") or []
        if d.get("dry") or str(d.get("mode", "live")) != "live":
            return False, "dry / 非 live"
        if not flows:
            return False, "沒有 flows(沒跑任何流程)"
        return True, "flows %d" % len(flows)
    if name == "VRN 啟動":
        jobs = (d.get("run") or {}).get("jobs") or []
        if (d.get("args") or {}).get("dry"):
            return False, "run --dry"
        if not jobs:
            return False, "沒有 run.jobs(check / dry 只寫了環境燈)"
        undone = [j.get("id") for j in jobs if j.get("state") != "DONE"]
        if undone:
            return False, "還有 %d 步沒跑完:%s" % (len(undone), ",".join(map(str, undone[:4])))
        return True, "jobs %d 全跑完" % len(jobs)
    return True, ""


def part_receipts(via: Path, out: Path) -> dict:
    """VDF / VRN / 環境 / all 的最新收據(只讀):燈 · 時間 · all 的各道 rc。"""
    rep = via / "VIA_Reports"
    rows = {}
    for i, (name, rel) in enumerate(RECEIPTS.items(), 1):
        p = rep / rel
        if not p.is_file():
            rows[name] = {"file": rel, "lamp": "GRAY", "note": "還沒有收據(沒跑過)"}
        else:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                row = {"file": rel, "lamp": _receipt_lamp(d), "at": d.get("utc") or d.get("at") or d.get("ts") or d.get("stamp"),
                       "tag": d.get("tag") or d.get("engine")}
                if name in ("VDF 啟動", "VRN 啟動"):
                    ran, why = _executed(name, d)
                    row["executed"], row["evidence"] = ran, why
                    if not ran and row["lamp"] != "RED":
                        row["lamp"] = "GRAY"                   # 沒有實跑證據 = 未驗證,不給綠也不給黃
                if name == "all 收據":
                    row["lanes"] = {k: v.get("rc") for k, v in (d.get("lanes") or {}).items()}
                    row["lamp"] = _lamp(d.get("rc"))
                rows[name] = row
            except (OSError, ValueError) as e:
                rows[name] = {"file": rel, "lamp": "RED", "note": "讀不了:%s" % type(e).__name__}
        print("[%d/%d] %s · %s" % (i, len(RECEIPTS), name, rows[name]["lamp"]), flush=True)
    doc = {"name": "系統收據", "kind": "receipts", "rows": rows, "lamp": _worst(r["lamp"] for r in rows.values()),
           "note": " · ".join("%s %s" % (k, v["lamp"]) for k, v in rows.items())}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return doc


def part_main(a: list) -> int:
    """check-part <種類> …(只給 check 的各道子行程用)。"""
    kind = a[0] if a else ""
    if kind == "run" and "--" in a:
        name, out = a[1], Path(a[2])
        return part_run(name, out, a[a.index("--") + 1:])
    via = Path(a[1]) if len(a) > 1 else PRIOR.TAIL_HOME.tool_root(Path(__file__).resolve())
    out = Path(a[2]) if len(a) > 2 else via / CHECK_DIR / ("part_%s.json" % kind)
    fn = {"req": part_req, "ui": part_ui, "receipts": part_receipts}.get(kind)
    if fn is None:
        print("[%s] check-part 不認得:%s" % (TAG, kind))
        return 2
    return _rc_of(fn(via, out)["lamp"])


# ---------------------------------------------------------------- 三道
def check_lanes(via: Path, py: str, work: Path, logdir: Path, fresh_matrix: bool = False) -> list:
    me = str(Path(__file__).resolve())
    reg = via / V128.REG
    env = dict(PRIOR.TAIL_HOME._child_env(root=via), VIA_FROM_VCGC="YES", PYTHONWARNINGS="ignore::SyntaxWarning")
    for k in ("VIA_NET_CONSENT", "VIA_SCRAPE_CONSENT"):
        env.pop(k, None)                               # 只讀檢查:同意閘一律不帶
    console = _newest(reg, "CGC_MDL149_VeritasCentralGovernanceConsole_v*.py")
    try:
        token = via.parent / json.loads((reg / "VIA_ToolVersion_Lock_v0100.json").read_text(encoding="utf-8"))["token"]["path"]
    except (OSError, ValueError, KeyError):
        token = None
    mdl253 = _newest(reg, "CGC_MDL253_ToolingInventory_v*.py")
    cached = (via / "VIA_Reports" / "tooling" / "ENGINE_PARAMS_VCGC_latest.json").is_file() and not fresh_matrix

    def run(label, name, target, *args):
        if target is None or not Path(target).is_file():
            return (label, [py, me, "check-part", "run", name, str(work / (name + ".json")), "--", py, "-c",
                            "import sys; print('[RED] %s 不在'); sys.exit(3)" % name], env, str(via))
        return (label, [py, me, "check-part", "run", name, str(work / (name + ".json")), "--", py, me, "--accel-boot", str(target), *args],
                env, str(via))

    def part(label, kind):
        return (label, [py, me, "check-part", kind, str(via), str(work / (kind + ".json"))], env, str(via))
    Lane = V128.Lane
    return [
        Lane("工具", [run("token 第一步卡", "token", console, "token"), run("工具註冊清單", "tools", token, "tools"),
                    run("系統矩陣", "matrix", mdl253, "matrix", "--summary", "--width", "160", *(["--cached"] if cached else []))], logdir),
        Lane("交接", [run("handoff check", "handoff", console, "handoff", "check"), run("test --quick", "test", console, "test", "--quick")],
             logdir),
        Lane("系統", [part("需求與交接案", "req"), part("HTML 介面盤點", "ui"), part("系統收據", "receipts")], logdir),
    ]


# ---------------------------------------------------------------- 彙總
def summarize(work: Path, env_label: str, host: bool | None = None, step_rc: dict | None = None) -> dict:
    parts = {}
    for f in sorted(work.glob("*.json")):
        try:
            parts[f.stem] = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            parts[f.stem] = {"name": f.stem, "lamp": "RED", "summary": ["JSON 讀不了"]}
    step_rc = step_rc or {}

    def g(k):
        if k in parts:
            return parts[k]
        rc = step_rc.get(k)
        if rc is not None:                                 # Codex P2:子行程起不來 / 當掉沒寫結果 = 執行失敗(紅),不是「沒資料」
            return {"name": k, "lamp": "RED", "summary": ["這一步沒寫出結果(子行程 rc %s)" % rc]}
        return {"name": k, "lamp": "GRAY", "summary": ["這一步沒有結果"]}
    rec = g("receipts").get("rows", {})
    vdf, vrn, allr = rec.get("VDF 啟動", {}), rec.get("VRN 啟動", {}), rec.get("all 收據", {})
    q3_lamp = _worst([vdf.get("lamp", "GRAY"), vrn.get("lamp", "GRAY")])
    req = g("req")
    ui = g("ui").get("systems", {})
    answers = [
        {"q": "東西都裝好了嗎?", "lamp": _worst([g("token")["lamp"], g("tools")["lamp"], g("test")["lamp"]]),
         "a": "token 第一步 %s · 工具註冊清單 %s · VCGC 串測 %s" % (g("token")["lamp"], g("tools")["lamp"], g("test")["lamp"])},
        {"q": "新功能都做好了嗎?", "lamp": req.get("lamp", "GRAY"), "a": req.get("note", "沒有結果")},
        {"q": "VDF、VRN 啟動並全過驗證了嗎?", "lamp": q3_lamp,
         "a": "VDF 啟動收據 %s · VRN 啟動收據 %s%s" % (vdf.get("lamp", "GRAY"), vrn.get("lamp", "GRAY"),
                                                    (" · all 各道 rc " + json.dumps(allr.get("lanes"), ensure_ascii=False)) if allr.get("lanes") else "")},
        {"q": "VCGC、VDF、VRN 各有自己的 HTML 介面嗎?", "lamp": _worst(v["lamp"] for v in ui.values()) if ui else "GRAY",
         "a": " · ".join("%s %s" % (s, "有總入口頁" if v["pages"][0]["exists"] else "沒有總入口頁") for s, v in ui.items()) or "沒有結果"},
    ]
    checks = [g(k) for k in ("token", "tools", "matrix", "handoff", "test", "req", "ui", "receipts")]
    lamp = _worst(c.get("lamp") for c in checks)
    host = (os.name == "nt") if host is None else host
    capped = False
    if not host and lamp == "GREEN":                       # Codex P1:容器 / 非主機的結果最多黃(AGENTS.md §6)
        lamp, capped = "YELLOW", True
    return {"tag": TAG, "host": host, "capped": capped, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "where": env_label, "lamp": lamp,
            "rc": _rc_of(lamp), "answers": answers, "checks": checks, "parts": parts}


def locked_css(via=None) -> tuple:
    """→ (css, 冊名):顏色 · 字型 · 字級只取鎖定範本(尾版 CGC_MDL261_UIEngine 的 design_book / design_css 讀 VIA_UI_Template_SSOT 尾版);
    載不到或冊不在 → ("", None),頁面照出但不帶色,頁首標 UI_TOKENS=灰(不自編色碼)。"""
    via = Path(via or HERE)
    try:
        hits = sorted((via / "supportive modules" / "registry").glob("CGC_MDL261_UIEngine_v*.py"), key=_vnum)
        if not hits:
            return "", None
        spec = importlib.util.spec_from_file_location("via_ui_engine_locked", hits[-1])
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        db = mod.design_book(root=via)
        css = mod.design_css(db) if db.get("tokens") else ""
        return css, (db.get("book") if css else None)
    except Exception as ex:                            # 範本壞 / 引擎壞:照實回空,由頁首標灰
        print("[check] 鎖定範本載不到:%s" % ex, file=sys.stderr)
        return "", None


def render_html(doc: dict, via=None) -> str:
    e = html.escape
    zh = {"GREEN": "綠", "YELLOW": "黃", "RED": "紅", "GRAY": "灰"}
    var = {"GREEN": "--lamp-green", "YELLOW": "--lamp-yellow", "RED": "--lamp-red", "GRAY": "--lamp-gray"}
    dot = lambda l: '<span class="lamp" style="background:var(%s)" title="%s"></span>' % (var.get(l, var["GRAY"]), zh.get(l, l))  # noqa: E731
    css, book = locked_css(via)
    cards = "".join('<div class="card"><h3>%s %s</h3><p>%s</p></div>' % (dot(a["lamp"]), e(a["q"]), e(a["a"])) for a in doc["answers"])
    rows = "".join("<tr><td>%s</td><td>%s</td><td class=num>%s</td><td>%s</td></tr>" % (
        dot(c.get("lamp", "GRAY")), e(str(c.get("name"))), e(str(c.get("seconds", "—"))),
        e(" · ".join((c.get("summary") or [c.get("note", "")])[-6:]))) for c in doc["checks"])
    req = doc["parts"].get("req", {}).get("rows", [])
    rq = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s/%s</td></tr>" % (
        e(r["code"]), e(str(r["status"])), e(r["topic"]), r["verified"], r["case_n"]) for r in req)
    ui = doc["parts"].get("ui", {}).get("systems", {})
    uirows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td></tr>" % (
        e(s), dot(v["lamp"]), "<br>".join("%s %s%s" % ("✓" if p["exists"] else "✗", e(p["page"]), (" · " + e(p["mtime"])) if p["mtime"] else "")
                                         for p in v["pages"])) for s, v in ui.items())
    flow = ("flowchart LR\n  PS[\"Invoke-VIA-One-v0116.ps1 check\"] --> OB[\"VIA_OneBoot\"] --> HUB[\"VCGC_CommandHub v0133 · 最新加速器\"]\n"
            "  HUB --> A[\"工具道 · token → tools → 系統矩陣\"]\n  HUB --> B[\"交接道 · handoff check → test --quick\"]\n"
            "  HUB --> C[\"系統道 · 需求 → HTML 介面 → 收據\"]\n  A & B & C --> R[\"CHECK_latest.html / .json\"]")
    page = """<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VIA 全景檢查</title><style>
@@DESIGN@@
/* 版面(只排版;顏色 · 字型 · 字級全取鎖定範本 token) */
body{margin:0;padding:18px max(16px,env(safe-area-inset-left));font-size:var(--fs);line-height:var(--lh)}
h1{font-size:var(--fs-title);margin:0 0 4px}h2{font-size:var(--fs-h);margin:18px 0 8px}.meta{color:var(--dim);font-family:var(--mono);font-size:var(--fs-note)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:10px}.card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:10px 12px}
.card h3{margin:0 0 4px;font-size:var(--fs)}.card p{margin:0;color:var(--dim)}.lamp{display:inline-block;width:11px;height:11px;border-radius:50%;vertical-align:middle}
.tw{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:var(--radius)}table{border-collapse:collapse;width:100%;font-size:var(--fs)}
th,td{padding:var(--pad) 8px;border-bottom:1px solid var(--hair);text-align:left;vertical-align:top;overflow-wrap:anywhere}td.num{text-align:right;font-variant-numeric:tabular-nums}
pre.mermaid{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:10px;overflow-x:auto}
</style></head><body>
<h1>@@LAMP@@ VIA 全景檢查</h1><div class="meta">@@TAG@@ · @@UTC@@ · 總燈 @@ZH@@ · rc @@RC@@ · 跑在:@@WHERE@@ · @@UITOK@@</div>
<h2>四個答案</h2><div class="cards">@@CARDS@@</div>
<h2>檢查清單</h2><div class="tw"><table><thead><tr><th>燈</th><th>檢查</th><th>秒</th><th>判決行</th></tr></thead><tbody>@@ROWS@@</tbody></table></div>
<h2>流程</h2><pre class="mermaid">@@FLOW@@</pre>
<h2>最近的 VCGC 需求</h2><div class="tw"><table><thead><tr><th>需求</th><th>狀態</th><th>內容</th><th>交接案驗過</th></tr></thead><tbody>@@RQ@@</tbody></table></div>
<h2>三系統 HTML 介面</h2><div class="tw"><table><thead><tr><th>系統</th><th>燈</th><th>頁</th></tr></thead><tbody>@@UI@@</tbody></table></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/mermaid/10.9.1/mermaid.min.js"></script><script>try{mermaid.initialize({startOnLoad:true})}catch(e){}</script>
</body></html>"""
    vals = {"DESIGN": css.replace("</", "<\\/"), "UITOK": e("UI_TOKENS=%s" % (book or "灰(鎖定範本載不到)")),
            "LAMP": dot(doc["lamp"]), "TAG": e(doc["tag"]), "UTC": e(doc["utc"]), "ZH": zh.get(doc["lamp"], doc["lamp"]),
            "RC": str(doc["rc"]), "WHERE": e(doc["where"]), "CARDS": cards, "ROWS": rows, "FLOW": e(flow), "RQ": rq, "UI": uirows}
    for k, v in vals.items():                          # 用記號換值(CSS 裡有 %,不用 % 格式化)
        page = page.replace("@@%s@@" % k, v)
    return page


def console_table(doc: dict) -> str:
    zh = {"GREEN": "綠", "YELLOW": "黃", "RED": "紅", "GRAY": "灰"}
    out = ["", "  ═══ VIA 全景檢查 · 總燈 %s · rc %s · %s ═══" % (zh.get(doc["lamp"]), doc["rc"], doc["where"])]
    for a in doc["answers"]:
        out.append("  [%s] %s  %s" % (zh.get(a["lamp"]), a["q"], a["a"][:120]))
    out.append("  ── 檢查清單")
    for c in doc["checks"]:
        last = (c.get("summary") or [c.get("note", "")])[-1:] or [""]
        out.append("  [%s] %-14s %6ss  %s" % (zh.get(c.get("lamp", "GRAY")), str(c.get("name"))[:14], c.get("seconds", "—"), str(last[0])[:90]))
    return "\n".join(out)


def cmd_check(args: list, via: Path | None = None, popen=subprocess.Popen, out=None, tty=None, log=print, opener=None) -> int:
    via = PRIOR.TAIL_HOME.tool_root(Path(__file__).resolve()) if via is None else Path(via)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    work = via / CHECK_DIR / ("run_" + stamp)
    work.mkdir(parents=True, exist_ok=True)
    for ln in PRIOR.tool_lines():
        log(ln)
    log("[check] 三道同時跑(只讀 · 不開同意閘 · 外部工具一律經 --accel-boot 先載加速器)· 結果 %s" % (via / CHECK_DIR))
    lanes = check_lanes(via, sys.executable, work, work, fresh_matrix="--fresh-matrix" in args)
    V128.drive(lanes, out=out, tty=tty, popen=popen)
    where = "主機 " + platform.node() if os.name == "nt" else "容器 / 非 Windows(%s;總燈最多黃)" % platform.node()
    step_rc = {}
    for ln in lanes:                                       # ln.rcs = [(步標籤, rc)];道例外時最後一筆是 ("道例外 …", 1)
        got = {lb: rc for lb, rc in ln.rcs}
        crashed = next((rc for lb, rc in ln.rcs if str(lb).startswith("道例外")), None)
        for lb, argv, _e, _c in ln.steps:
            rc = got.get(lb, crashed)
            if rc is None or "check-part" not in argv:
                continue
            k = argv[argv.index("check-part") + 1]
            step_rc[argv[argv.index("check-part") + 2] if k == "run" else k] = rc
    doc = summarize(work, where, step_rc=step_rc)
    doc["lanes"] = {ln.name: {"rc": ln.rc, "steps": ln.rcs, "log": str(ln.log)} for ln in lanes}
    page = render_html(doc, via)
    for name in ("CHECK_latest", "CHECK_" + stamp):
        (via / CHECK_DIR / (name + ".html")).write_text(page, encoding="utf-8")
        (via / CHECK_DIR / (name + ".json")).write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    log(console_table(doc))
    hp = via / CHECK_DIR / "CHECK_latest.html"
    log("  ── 報告頁 %s" % hp)
    if "--no-open" not in args:
        try:
            (opener or (lambda p: os.startfile(str(p)) if os.name == "nt" else None))(hp)  # noqa: S606 — 只開本機報告頁
        except Exception:  # noqa: BLE001 — 開不了照實印路徑即可
            log("  (開不了報告頁,請手動開上面的路徑)")
    return doc["rc"]


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["check"]:
        ident = PRIOR.accel_identity()
        print(PRIOR._accel_line(ident), file=sys.stderr, flush=True)
        rc = PRIOR.accel_gate(a, ident)
        return rc if rc is not None else cmd_check(a[1:])
    if a[:1] == ["check-part"]:
        return part_main(a[1:])
    return PRIOR.main(a)


def selftest() -> int:
    import contextlib
    import io
    import tempfile
    import threading
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存倉 · 假工具子行程;零網路)===" % TAG, flush=True)
    with tempfile.TemporaryDirectory(prefix="hub133_") as td:
        t = Path(td)
        via = t / "repo" / "VeritasIntelligenceAnalytics"
        reg = via / V128.REG
        reg.mkdir(parents=True)
        fake = ("import sys\nargs=sys.argv[1:]\nprint('[AI 第一步 · 省 Token] 已啟用 6/6')\nprint('[進度] 1/3')\nprint('[GREEN] a 站')\n"
                "print('[進度] 3/3')\nprint('[YELLOW] b 站')\nprint('[計] 假工具 ' + ' '.join(args))\n"
                "sys.exit(2 if 'test' in args else (1 if 'handoff' in args else 0))\n")
        (reg / "CGC_MDL149_VeritasCentralGovernanceConsole_v0205.py").write_text(fake, encoding="utf-8")
        (reg / "CGC_MDL253_ToolingInventory_v0107.py").write_text(fake, encoding="utf-8")
        (reg / "CGC_MDL158_VIAPanoramaAuditRepair_v0125.py").write_text(fake, encoding="utf-8")
        (reg / "VIA_ToolVersion_Lock_v0100.json").write_text(json.dumps({"token": {
            "path": "VeritasIntelligenceAnalytics/supportive modules/registry/CGC_MDL158_VIAPanoramaAuditRepair_v0125.py"}}), encoding="utf-8")
        (reg / "VIA_Requirements_SSOT_v0401.json").write_text(json.dumps({"requirements": [
            {"code": "VCGC-REQ326", "status": "PARTIAL", "topic": "進度條只讀真進度", "modules": ["demo_a.py"]},
            {"code": "VCGC-REQ327", "status": "PARTIAL", "topic": "百分比照子階段算", "modules": ["demo_b.py"]},
            {"code": "VDF-REQ001", "status": "DONE", "topic": "別系統的不算"}]}), encoding="utf-8")
        (reg / "VIA_Handoff_Continuity_SSOT_v0100.json").write_text(json.dumps({"work_items": [
            {"requirement": "VCGC-REQ326", "case": "C-demo-a", "state": "VERIFIED"},
            {"requirement": "VCGC-REQ327", "case": "C-demo-b", "state": "OPEN"}]}), encoding="utf-8")
        rep = via / "VIA_Reports"
        for rel in ("vcgc/VCGC_UI_Hub_latest.html", "vdf/manager/VDF_UI_Hub_latest.html", "vrn/launch/VRN_Launch_latest.html"):
            (rep / rel).parent.mkdir(parents=True, exist_ok=True)
            (rep / rel).write_text("<p>ui</p>", encoding="utf-8")
        (rep / "vdf/activate").mkdir(parents=True)
        (rep / "vdf/activate/ACTIVATE_VDF_latest.json").write_text(json.dumps({"tag": "VDF_MDL013", "lamp": "RED", "ts": "x"}), encoding="utf-8")
        (rep / "vrn/launch/VRN_Launch_latest.json").write_text(json.dumps({"lamp": "YELLOW", "at": "y", "run": {"jobs": [{"id": "gate", "state": "DONE"}]}}), encoding="utf-8")
        work = t / "work"
        lanes = check_lanes(via, sys.executable, work, t)
        argvs = [s[1] for ln in lanes for s in ln.steps]
        chk("① 三道:工具(token · tools · 矩陣)· 交接(handoff check · test --quick)· 系統(需求 · 介面 · 收據);外部工具一律經 --accel-boot;"
            "子行程帶 VIA_FROM_VCGC、不帶同意閘",
            [ln.name for ln in lanes] == ["工具", "交接", "系統"] and [len(ln.steps) for ln in lanes] == [3, 2, 3]
            and all("--accel-boot" in a for a in argvs if "run" in a[2:4])
            and all(s[2].get("VIA_FROM_VCGC") == "YES" and "VIA_NET_CONSENT" not in s[2] for ln in lanes for s in ln.steps),
            [(ln.name, [s[0] for s in ln.steps]) for ln in lanes])
        so = io.StringIO()
        with contextlib.redirect_stdout(so):
            rc_t = part_run("test", work / "test.json", [sys.executable, str(reg / "CGC_MDL149_VeritasCentralGovernanceConsole_v0205.py"),
                                                         "test", "--quick"])
        jt = json.loads((work / "test.json").read_text(encoding="utf-8"))
        chk("② 跑一支外部工具:逐行原樣印(進度 1/3 → 3/3 給進度條)· 收判決行 · rc 2 = 黃 · 寫 JSON(秒數)",
            rc_t == 2 and jt["lamp"] == "YELLOW" and "[進度] 3/3" in so.getvalue() and any("[YELLOW] b 站" in x for x in jt["summary"])
            and jt["seconds"] >= 0, jt)
        with contextlib.redirect_stdout(io.StringIO()):
            jr = part_req(via, work / "req.json")
            ju = part_ui(via, work / "ui.json")
            jx = part_receipts(via, work / "receipts.json")
        chk("③ 需求:只算 VCGC 需求 · 交接案驗過數 · 沒收尾的照實黃",
            [r["code"] for r in jr["rows"]] == ["VCGC-REQ326", "VCGC-REQ327"] and jr["open_cases"] == 1 and jr["partial"] == 2
            and jr["lamp"] == "YELLOW", jr)
        chk("④ HTML 介面:VCGC / VDF 有總入口 = 綠 · VRN 只有啟動頁沒總入口 = 黃",
            ju["systems"]["VCGC"]["lamp"] == "GREEN" and ju["systems"]["VDF"]["lamp"] == "GREEN" and ju["systems"]["VRN"]["lamp"] == "YELLOW", ju)
        chk("⑤ 收據:VDF RED · VRN YELLOW · 沒跑過的 all 收據 = 灰(不編)",
            jx["rows"]["VDF 啟動"]["lamp"] == "RED" and jx["rows"]["VRN 啟動"]["lamp"] == "YELLOW" and jx["rows"]["all 收據"]["lamp"] == "GRAY", jx)

        class FakeP:
            def __init__(self, text, rc):
                self.stdout, self._rc = io.StringIO(text), rc

            def wait(self):
                return self._rc

        gate = threading.Lock()

        def bridge(argv, **kw):                         # 子行程改在本行程跑同一段程式(輸出收進緩衝;三道是執行緒,換 stdout 要排隊)
            buf = io.StringIO()
            with gate, contextlib.redirect_stdout(buf):
                rc = part_main(argv[argv.index("check-part") + 1:])
            return FakeP(buf.getvalue(), rc)
        opened, logs = [], []
        rc_all = cmd_check([], via=via, popen=bridge, out=io.StringIO(), tty=False, log=lambda *x, **k: logs.append(" ".join(map(str, x))),
                           opener=opened.append)
        rj = json.loads((via / CHECK_DIR / "CHECK_latest.json").read_text(encoding="utf-8"))
        page = (via / CHECK_DIR / "CHECK_latest.html").read_text(encoding="utf-8")
        chk("⑥ 整趟 check:三道跑完 → 四個答案 · 八項檢查 · 總燈 = 最差一項 · 有紅 rc 1(handoff 1 → 紅)· 寫 CHECK_latest.html / .json + 時戳一份 ·"
            " 終端機印總表 · 開報告頁一次",
            rc_all == 1 and rj["lamp"] == "RED" and len(rj["answers"]) == 4 and len(rj["checks"]) == 8 and "四個答案" in page
            and "VDF、VRN 啟動並全過驗證了嗎?" in page and len(list((via / CHECK_DIR).glob("CHECK_2*.html"))) == 1
            and any("VIA 全景檢查 · 總燈 紅" in x for x in logs) and opened == [via / CHECK_DIR / "CHECK_latest.html"],
            (rc_all, rj.get("lamp"), logs[-4:]))
        opened.clear()
        cmd_check(["--no-open"], via=via, popen=bridge, out=io.StringIO(), tty=False, log=lambda *x, **k: None, opener=opened.append)
        chk("⑦ --no-open 不開頁;報告裡的四個答案照收據:第三題紅(VDF 收據紅)", not opened and rj["answers"][2]["lamp"] == "RED", rj["answers"][2])
        # ── Codex P1 / P1 / P2
        rx = via / "VIA_Reports"
        (rx / "vrn/launch/VRN_Launch_latest.json").write_text(json.dumps({"lamp": "GREEN", "env": {"lamp": "GREEN"}}), encoding="utf-8")
        (rx / "vdf/activate/ACTIVATE_VDF_latest.json").write_text(json.dumps({"lamp": "GREEN", "dry": True, "flows": [{"flow": "db"}]}),
                                                                   encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            j1 = part_receipts(via, work / "r1.json")
        (rx / "vrn/launch/VRN_Launch_latest.json").write_text(json.dumps({"lamp": "GREEN", "run": {"jobs": [
            {"id": "gate", "state": "DONE"}, {"id": "roundall", "state": "DONE"}]}}), encoding="utf-8")
        (rx / "vdf/activate/ACTIVATE_VDF_latest.json").write_text(json.dumps({"lamp": "GREEN", "mode": "live", "dry": False,
                                                                              "flows": [{"flow": "db"}]}), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            j2 = part_receipts(via, work / "r2.json")
        chk("⑫ 收據要有實跑證據(Codex P1):VRN 只有環境燈(check / dry)= 灰 · VDF dry = 灰;VRN jobs 全跑完 · VDF live 有 flows 才保留綠",
            j1["rows"]["VRN 啟動"]["lamp"] == "GRAY" and j1["rows"]["VDF 啟動"]["lamp"] == "GRAY"
            and j1["rows"]["VRN 啟動"]["executed"] is False
            and j2["rows"]["VRN 啟動"]["lamp"] == "GREEN" and j2["rows"]["VDF 啟動"]["lamp"] == "GREEN", (j1["rows"], j2["rows"]))
        gw = t / "allgreen"
        gw.mkdir()
        for k in ("token", "tools", "matrix", "handoff", "test", "req", "ui", "receipts"):
            (gw / (k + ".json")).write_text(json.dumps({"name": k, "lamp": "GREEN"}), encoding="utf-8")
        sc, sh = summarize(gw, "容器", host=False), summarize(gw, "主機", host=True)
        chk("⑬ 容器結果最多黃(Codex P1):八項全綠在容器 = 黃 rc 2(capped)· 同一份在主機 = 綠 rc 0",
            sc["lamp"] == "YELLOW" and sc["rc"] == 2 and sc["capped"] and sh["lamp"] == "GREEN" and sh["rc"] == 0, (sc["lamp"], sh["lamp"]))
        (gw / "test.json").unlink()
        sf, sm = summarize(gw, "主機", host=True, step_rc={"test": 1}), summarize(gw, "主機", host=True)
        chk("⑭ 子行程當掉沒寫結果 = 紅 rc 1(Codex P2);沒跑到也沒 rc 的照舊灰",
            sf["lamp"] == "RED" and sf["rc"] == 1 and sm["lamp"] == "GRAY", (sf["lamp"], sm["lamp"]))

        def crash(argv, **kw):                          # ui 那一步子行程當掉、沒寫 JSON
            if "ui" in argv[argv.index("check-part") + 1:argv.index("check-part") + 2]:
                return FakeP("Traceback: boom\n", 1)
            return bridge(argv, **kw)
        for k in ("vrn/launch/VRN_Launch_latest.json", "vdf/activate/ACTIVATE_VDF_latest.json"):
            (rx / k).unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            cmd_check(["--no-open"], via=via, popen=crash, out=io.StringIO(), tty=False, log=lambda *x, **k: None)
        rk = json.loads((via / CHECK_DIR / "CHECK_latest.json").read_text(encoding="utf-8"))
        uic = next(c for c in rk["checks"] if c.get("name") in ("ui", "三系統 HTML 介面"))
        chk("⑭b 整趟 check:ui 子行程當掉 → 那一項紅、總燈紅", uic["lamp"] == "RED" and rk["lamp"] == "RED", (uic, rk["lamp"]))
        bare = render_html(rk, via)                        # 暫存倉沒有 UIEngine / 範本冊 → 不自編色碼,頁首標灰
        real = render_html(rk, HERE)                       # 本倉:鎖定範本尾版
        own = re.compile(r"#171614|#e0604f|13px/1\.55|#[0-9a-fA-F]{3,6}\b(?![^<]*\*/)")
        css_bare = bare.split("<style>", 1)[1].split("</style>", 1)[0]
        chk("⑮ 頁面只用鎖定範本:有冊 → [VIA:DESIGN:<冊>] + 燈色走 --lamp-* token;沒冊 → UI_TOKENS=灰、頁內零自編色碼與字級",
            "[VIA:DESIGN:VIA_UI_Template_SSOT_v" in real and "UI_TOKENS=VIA_UI_Template_SSOT_v" in real
            and "var(--lamp-red)" in real and "UI_TOKENS=灰" in bare and not own.search(css_bare)
            and not re.search(r"#171614|#e0604f|13px/1\.55", real) and 'style="background:#' not in real,
            (len(css_bare), bool(own.search(css_bare))))
        fake = via / "fake_matrix.py"                      # 假矩陣:畫表 rc 0;--json 回各系統燈數(--lamps 指定)
        fake.write_text("import json,sys\nif '--json' in sys.argv:\n    print(json.dumps({s: {'summary': {'lamps': dict("
                        "zip(['GREEN','YELLOW','RED','NA'], map(int, sys.argv[sys.argv.index('--lamps') + 1].split(','))))}}"
                        " for s in ('VDF', 'VRN')}))\nelse:\n    print('表格 1/1')\n", encoding="utf-8")
        got = {}
        for tag, lm in (("red", "5,1,1,0"), ("yel", "5,2,0,0"), ("grn", "5,0,0,1")):
            out = via / ("mx_%s.json" % tag)
            rc = part_run("matrix", out, [sys.executable, str(fake), "--summary", "--width", "160", "--lamps", lm])
            got[tag] = (rc, json.loads(out.read_text(encoding="utf-8"))["lamp"])
        bad = via / "mx_bad.json"
        rc_bad = part_run("matrix", bad, [sys.executable, "-c", "print('表格')"])
        got["bad"] = (rc_bad, json.loads(bad.read_text(encoding="utf-8"))["lamp"])
        got["other"] = _lamp(part_run("tools", via / "mx_tools.json", [sys.executable, "-c", "print('ok')"]))
        chk("⑯ 系統矩陣的燈 = 引擎卡診斷燈(有紅紅 · 有黃黃 · 全綠綠 · 讀不到 --json 黃)· 別的步照舊看 rc",
            got["red"] == (1, "RED") and got["yel"] == (2, "YELLOW") and got["grn"] == (0, "GREEN")
            and got["bad"] == (2, "YELLOW") and got["other"] == "GREEN", got)
    chk("⑧ 動詞 check / check-part 由本版處理;all · 進度條(v0132 Lane.pct)照舊", V128.Lane.pct.__module__ == PRIOR.__name__)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("⑨ 前版 v0132 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("⑩ 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不出網 · 不設同意閘 · 新檔不含本機路徑",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+(talib|requests|urllib|httpx)", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", body) and not re.search(r"[A-Z]:\\{1,2}Users", src))
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=2400, cwd=str(HERE))
    chk("⑪ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    n = sum(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
