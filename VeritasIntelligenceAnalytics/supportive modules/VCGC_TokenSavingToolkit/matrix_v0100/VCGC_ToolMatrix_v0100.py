#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VCGC_ToolMatrix v0100 — VCGC 全景式工具 / 指令矩陣(一支 Python 重建;唯讀來源 · 只寫本夾的 md / csv)

操作員 2026-11-29:「VCGC 全景式檢視所有工具指令 上傳完善 VCGC 的功能 用矩陣整理好 串聯好 PR #790 #800 #802」。
來源全部是 VCGC 既有的冊與動作,本檔不另立正本、不發號、不啟用:
  ① 註冊工具      CGC_MDL158 尾版(鎖冊 token)`tools --json` = 鎖冊 × 引擎版本冊 × AI 功能卡
  ② 省 Token 動詞 同一支 `verbs`(文字表 → 解析)
  ③ 系統動詞      各系統 SystemManager 尾版 `verbs --json`(裁定 ⑬:沒有這個動詞 = 灰,VCGC 不代補)
  ④ 工具包候選    toolkit.index.json(v0300 凍結 · v0311 #790 · v0312 #800 · telemetry v0100 #802)
  ⑤ 能力目錄      v0312 的 VIA_VCGC_TokenTools_Matrix_v0312.csv(省 Token 能力 · 原生狀態)
  ⑥ 加速器        工具包內每支 .py:語法樹真的匯入 VIA_SuperAccel_Module / 經加速器入口(AccelRunner)/ 測試檔 / 缺
  ⑦ 待上傳        本夾 VCGC_ToolMatrix_Inputs_v0100.json 列的主機檔(AI 讀不到操作員的 Downloads;照實列)
用法:python VCGC_ToolMatrix_v0100.py build [--out <夾>] · check(只印不寫)· --selftest
零網路 · 不執行被掃的檔(只 ast.parse)· 子行程只跑 VCGC / 各系統管理器的唯讀動詞。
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

import ast
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0100"
TAG = "VCGC_ToolMatrix " + VERSION
HERE = Path(__file__).resolve().parent
KIT = HERE.parent
VIA = KIT.parents[1]
INPUTS = HERE / "VCGC_ToolMatrix_Inputs_v0100.json"
OUT_MD = "VCGC_ToolCommand_Matrix_v0100.md"
OUT_CSV = "VCGC_ToolCommand_Matrix_v0100.csv"
COLS = ["section", "id", "name", "system", "entry", "command", "state", "accel", "evidence", "note"]
MANAGERS = (("VCGC", "supportive modules/registry", "CGC_SystemManager_v*.py"),
            ("VDF", "functional modules/VDF", "VDF_SystemManager_v*.py"),
            ("VRN", "functional modules/VRN", "VRN_SystemManager_v*.py"),
            ("VQG", "functional modules/VQG", "VQG_SystemManager_v*.py"),
            ("VAP", "functional modules/VAP", "VAP_SystemManager_v*.py"))
VERB_RX = re.compile(r"^\s{2}(\S+)\s+(.+)$")          # 名字長到 10 字的動詞(--selftest)只隔一格空白
WHEN_RX = re.compile(r"^\s{4,}何時[::](.*?)(?:\s·\s做什麼[::](.*))?$")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})\.py$", str(p))
    return int(m.group(1)) if m else -1


def tail(folder: Path, pattern: str) -> Path | None:
    hits = sorted(folder.glob(pattern), key=_vnum)
    return hits[-1] if hits else None


def token_tool(via: Path) -> Path | None:
    try:
        lock = json.loads((via / "supportive modules" / "registry" / "VIA_ToolVersion_Lock_v0100.json").read_text(encoding="utf-8"))
        p = via.parent / lock["token"]["path"]
        return p if p.is_file() else None
    except (OSError, ValueError, KeyError):
        return None


def run_py(path: Path, args: list, timeout: int = 300) -> str:
    env = dict(os.environ, VIA_FROM_VCGC="YES", VIA_FROM_VDFSM="YES", PYTHONUTF8="1", PYTHONWARNINGS="ignore")
    for k in ("VIA_NET_" + "CONSENT", "VIA_SCRAPE_" + "CONSENT"):   # 唯讀動詞:同意閘一律不帶
        env.pop(k, None)
    try:
        cp = subprocess.run([sys.executable, str(path), *args], capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=timeout, env=env, cwd=tempfile.gettempdir(), stdin=subprocess.DEVNULL)
        return cp.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def first_json(text: str):
    for i, ch in enumerate(text or ""):
        if ch in "{[":
            try:
                return json.loads(text[i:])
            except ValueError:
                continue
    return None


def parse_verbs(text: str) -> list:
    """`verbs` 文字表 → [{verb, usage, when, what}]。"""
    rows = []
    for ln in (text or "").splitlines():
        m = WHEN_RX.match(ln)
        if m and rows:
            rows[-1]["when"], rows[-1]["what"] = (m.group(1) or "").strip(), (m.group(2) or "").strip()
            continue
        m = VERB_RX.match(ln)
        if m and not ln.startswith("    ") and not m.group(1).startswith(("何時", "[")):
            rows.append({"verb": m.group(1), "usage": m.group(2).strip(), "when": "", "what": ""})
    return rows


def accel_state(path: Path) -> tuple:
    """(state, note):AST 真匯入 → REAL;同夾有 AccelRunner 載它 → RUNNER;測試檔 → TEST;否則 MARKER_ONLY / NONE。"""
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src)
    except (OSError, SyntaxError) as exc:
        return "SYNTAX", type(exc).__name__
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names |= {a.name for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            names.add(n.module)
    if "VIA_SuperAccel_Module" in names:
        return "REAL", "語法樹真匯入"
    if path.name.startswith("test_"):
        return "TEST", "測試檔(橋規只管引擎)"
    for runner in path.parent.glob("*_AccelRunner_v*.py"):
        rs = runner.read_text(encoding="utf-8", errors="replace")
        m = re.search(r'ENGINE_GLOB\s*=\s*"([^"]+)"', rs)
        if m and path.match(m.group(1)):
            return "RUNNER", runner.name
    return ("MARKER_ONLY" if "[VIA:ACCEL-BRIDGE" in src else "NONE"), "只有標記(假加速)" if "[VIA:ACCEL-BRIDGE" in src else "沒有橋"


def row(section, id_, name, system="VCGC", entry="", command="", state="", accel="", evidence="", note="") -> dict:
    return {"section": section, "id": id_, "name": name, "system": system, "entry": entry, "command": command,
            "state": state, "accel": accel, "evidence": evidence, "note": note}


def collect(via: Path = VIA, kit: Path = KIT, inputs: Path = INPUTS, live: bool = True) -> list:
    rows = []
    tok = token_tool(via)
    if live and tok:
        d = first_json(run_py(tok, ["tools", "--json"])) or {}
        for r in d.get("rows") or []:
            rows.append(row("① 註冊工具", r.get("code", ""), r.get("family", ""), "VCGC", r.get("file", ""), r.get("use", ""),
                            r.get("lamp", ""), "", "tools --json(鎖冊 × 引擎版本冊 × AI 功能卡)", r.get("what", "")))
        for v in parse_verbs(run_py(tok, ["verbs"])):
            rows.append(row("② 省 Token 動詞", "TOKEN-" + v["verb"], v["verb"], "VCGC", tok.name, v["usage"], "GREEN", "",
                            "verbs", (v["what"] or v["when"])[:160]))
    for sysn, rel, pat in MANAGERS:
        m = tail(via / rel, pat) if live else None
        if m is None:
            rows.append(row("③ 系統動詞", sysn + "-verbs", sysn + " SystemManager", sysn, "", "verbs --json", "GRAY", "",
                            "找不到管理器尾版" if live else "離線", "裁定 ⑬:沒有 = 灰,VCGC 不代補"))
            continue
        d = first_json(run_py(m, ["verbs", "--json"]))
        verbs = d.get("verbs") if isinstance(d, dict) else None
        if isinstance(verbs, list) and verbs:
            for v in verbs:
                name = v.get("verb") if isinstance(v, dict) else str(v)
                rows.append(row("③ 系統動詞", f"{sysn}-{name}", name, sysn, m.name, f"{m.name} {name}", "GREEN", "",
                                "verbs --json", (v.get("how", "") if isinstance(v, dict) else "")))
        else:
            rows.append(row("③ 系統動詞", sysn + "-verbs", sysn + " SystemManager", sysn, m.name, "verbs --json", "GRAY", "",
                            "verbs --json 沒回動詞表", "裁定 ⑬:沒有這個動詞 = 灰,VCGC 不代補;交該系統補"))
    idx = json.loads((kit / "toolkit.index.json").read_text(encoding="utf-8"))
    cand = [("v0300", idx.get("frozen_implementation", ""), "FROZEN", "v0300 凍結交付")]
    for ver, sc in (idx.get("superseded_candidates") or {}).items():
        cand.append((ver, sc.get("entrypoint", ""), "SUPERSEDED", f"{sc.get('pr', '')} · 測試 {sc.get('fixture_tests', '')}"))
    val = idx.get("validation") or {}
    cand.append((idx.get("available_candidate", ""), idx.get("entrypoint", ""), idx.get("upgrade_status", "CANDIDATE"),
                 f"測試 {val.get('fixture_tests', '')} · HTTP/DOM {val.get('http_dom_checks', '')} · 原生 {val.get('native_registration', '')}"))
    for name, comp in (idx.get("components") or {}).items():
        cand.append((f"{name} {comp.get('version', '')}", comp.get("entrypoint", ""), "CANDIDATE",
                     f"測試 {comp.get('fixture_tests', '')} · 原生掛載 {comp.get('native_hook_coverage', '')}"))
    pr_of = {"v0311": "#790", idx.get("available_candidate", ""): "#800", "telemetry v0100": "#802"}
    for ver, entry, state, ev in cand:
        p = kit / entry if entry else None
        acc, note = accel_state(p) if p and p.is_file() else ("NONE", "入口不在")
        runner = ""
        if p and p.is_file():
            hit = [r.name for r in p.parent.glob("*_AccelRunner_v*.py")]
            runner = hit[0] if hit else ""
        cmd = f"python {Path(entry).parent}/{runner} …" if runner else (f"python {entry} …" if entry else "")
        rows.append(row("④ 工具包候選", "KIT-" + ver.replace(" ", "-"), ver, "VCGC", entry, cmd, state, acc, ev,
                        f"{pr_of.get(ver, '')} · {note}".strip(" ·")))
    capf = kit / (idx.get("matrix_csv") or "v0312/VIA_VCGC_TokenTools_Matrix_v0312.csv")
    if capf.is_file():
        for r in csv.DictReader(io.StringIO(capf.read_text(encoding="utf-8-sig"))):
            rows.append(row("⑤ 能力目錄", r.get("id", ""), r.get("name", ""), "VCGC", r.get("module", ""), "",
                            r.get("native", ""), "", r.get("integration", ""), (r.get("contract", "") or "")[:160]))
    for p in sorted(kit.rglob("*.py")):
        rel = p.relative_to(kit).as_posix()
        acc, note = accel_state(p)
        rows.append(row("⑥ 加速器", "PY-" + rel, p.name, "VCGC", rel, "", {"REAL": "GREEN", "RUNNER": "GREEN", "TEST": "GRAY"}.get(acc, "YELLOW"),
                        acc, "ast.parse(不執行)", note))
    try:
        pend = json.loads(inputs.read_text(encoding="utf-8")).get("pending_host_uploads") or []
    except (OSError, ValueError):
        pend = []
    for i, f in enumerate(pend, 1):
        rows.append(row("⑦ 待上傳", f"HOST-{i:02d}", f.get("name", ""), f.get("system", "VCGC"), f.get("host_path", ""), "",
                        "NOT_IN_REPO", "UNKNOWN", "AI 讀不到主機 Downloads", f.get("note", "")))
    return rows


def render_md(rows: list) -> str:
    by = {}
    for r in rows:
        by.setdefault(r["section"], []).append(r)
    out = [f"# VCGC 全景工具 / 指令矩陣({TAG})", "",
           "由 `matrix_v0100/VCGC_ToolMatrix_v0100.py build` 重建;來源全是 VCGC 既有冊與唯讀動作,不另立正本、不發號、不啟用。", "",
           "| 區 | 列數 | GREEN | YELLOW | GRAY | 其他 |", "|---|---|---|---|---|---|"]
    for s, rs in by.items():
        c = {k: sum(1 for r in rs if r["state"] == k) for k in ("GREEN", "YELLOW", "GRAY")}
        out.append(f"| {s} | {len(rs)} | {c['GREEN']} | {c['YELLOW']} | {c['GRAY']} | {len(rs) - sum(c.values())} |")
    for s, rs in by.items():
        out += ["", f"## {s}", "", "| id | 名稱 | 系統 | 入口 | 指令 | 狀態 | 加速器 | 證據 | 備註 |", "|---|---|---|---|---|---|---|---|---|"]
        for r in rs:
            cells = [str(r[k]).replace("|", "\\|").replace("\n", " ") for k in ("id", "name", "system", "entry", "command", "state", "accel", "evidence", "note")]
            out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


def render_csv(rows: list) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def build(out: Path = HERE, live: bool = True) -> dict:
    rows = collect(live=live)
    out.mkdir(parents=True, exist_ok=True)
    for name, text in ((OUT_MD, render_md(rows)), (OUT_CSV, render_csv(rows))):
        tmp = out / (name + ".sdd_tmp")
        tmp.write_text(text, encoding="utf-8")
        if not tmp.stat().st_size:
            raise OSError("空輸出不換檔:" + name)
        os.replace(tmp, out / name)
    secs = {}
    for r in rows:
        secs[r["section"]] = secs.get(r["section"], 0) + 1
    return {"rows": len(rows), "sections": secs, "out": str(out)}


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:200]) if note and not cond else ""), flush=True)

    chk("① 加速器執行時真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    sample = ('[CGC_MDL158 動詞表] 2 個\n  read       python3 "$E" read <檔>\n             何時:讀大檔 · 做什麼:骨架卡\n'
              '  slice      python3 "$E" slice <檔> <名>\n             何時:只要一段\n'
              '  --selftest python3 "$E" --selftest\n')
    v = parse_verbs(sample)
    chk("② 解析 verbs 文字表:動詞 · 用法 · 何時 · 做什麼(名字 10 字只隔一格的也收)", [x["verb"] for x in v] == ["read", "slice", "--selftest"] and v[0]["what"] == "骨架卡"
        and v[1]["when"] == "只要一段", v)
    with tempfile.TemporaryDirectory(prefix="vcgc_matrix_") as td:
        t = Path(td)
        kit = t / "kit"
        (kit / "v1").mkdir(parents=True)
        (kit / "v1" / "Eng_v0101.py").write_text("# [VIA:ACCEL-BRIDGE]\nx = 1\n", encoding="utf-8")
        (kit / "v1" / "Eng_AccelRunner_v0100.py").write_text('import VIA_SuperAccel_Module\nENGINE_GLOB = "Eng_v*.py"\n', encoding="utf-8")
        (kit / "v1" / "test_eng.py").write_text("import unittest\n", encoding="utf-8")
        (kit / "v1" / "Lone_v0100.py").write_text("# [VIA:ACCEL-BRIDGE]\ny = 2\n", encoding="utf-8")
        (kit / "v1" / "caps.csv").write_text("\ufeffid,name,module,contract,integration,native,source\nTS01,指紋,SCOPE,c,LOCAL,PENDING,s\n", encoding="utf-8")
        (kit / "toolkit.index.json").write_text(json.dumps({"available_candidate": "v1", "entrypoint": "v1/Eng_v0101.py",
                                                            "matrix_csv": "v1/caps.csv", "validation": {"fixture_tests": 3}}), encoding="utf-8")
        inp = t / "inputs.json"
        inp.write_text(json.dumps({"pending_host_uploads": [{"name": "X.py", "host_path": "Downloads/X.py"}]}), encoding="utf-8")
        rows = collect(via=t, kit=kit, inputs=inp, live=False)
        acc = {r["name"]: r["accel"] for r in rows if r["section"] == "⑥ 加速器"}
        chk("③ 加速器分類:經 AccelRunner = RUNNER · 測試檔 = TEST · 只有標記 = MARKER_ONLY(黃)· 語法樹真匯入 = REAL",
            acc == {"Eng_v0101.py": "RUNNER", "Eng_AccelRunner_v0100.py": "REAL", "test_eng.py": "TEST", "Lone_v0100.py": "MARKER_ONLY"}, acc)
        kitrow = [r for r in rows if r["section"] == "④ 工具包候選" and r["name"] == "v1"]
        chk("④ 工具包候選:入口經加速器入口跑、指令寫 AccelRunner", kitrow and kitrow[0]["accel"] == "RUNNER"
            and "Eng_AccelRunner_v0100.py" in kitrow[0]["command"], kitrow)
        chk("⑤ 能力目錄與待上傳照列;離線時系統動詞照實灰(不假裝有)",
            any(r["id"] == "TS01" for r in rows) and any(r["state"] == "NOT_IN_REPO" for r in rows)
            and all(r["state"] == "GRAY" for r in rows if r["section"] == "③ 系統動詞"), [r["section"] for r in rows])
        md, cv = render_md(rows), render_csv(rows)
        chk("⑥ md 有總表與各區;csv 欄位固定、列數相同", md.startswith("# VCGC 全景工具") and "| ④ 工具包候選 |" in md
            and cv.splitlines()[0] == ",".join(COLS) and len(cv.strip().splitlines()) == len(rows) + 1)
    src = Path(__file__).read_text(encoding="utf-8")
    names = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names}
    chk("⑦ 第 3 行標記 · 語法樹真匯入 · 本檔不出網 · 不設同意閘",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "socket", "urllib.request", "http.client"} & names) and ("environ[" + '"VIA_NET') not in src)
    good = all(ok)
    print("[計] " + TAG + " 本版 %d/%d · %s" % (sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    if a[:1] == ["check"]:
        rows = collect()
        print(render_md(rows).split("\n## ")[0])
        return 0
    if a[:1] == ["build"]:
        out = Path(a[a.index("--out") + 1]) if "--out" in a else HERE
        r = build(out)
        print(f"[{TAG}] build · {r['rows']} 列 · " + " · ".join(f"{k} {v}" for k, v in r["sections"].items()) + f" · 寫到 {r['out']}")
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
