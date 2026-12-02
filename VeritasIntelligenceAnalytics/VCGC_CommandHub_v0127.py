#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0127 — 薄尾(v0126 以前一字不動):環境名稱 × 實際直譯器一致性檢查清單,規劃更新後自動登記(動詞 env-check;all 自動跑)

操作員 2026-12-02(主機 via-envgov plan 之後):「重新檢查環境名稱跟內部澃是否一致 · 更新規劃後自動註冊清單 check list」。
主機實錄:9 境名實不符(*_311 / *_312 的活直譯器是 3.13)· via_vdf_312 / via_vrn_312 等 5 境 REBUILD · BASE 換了 --base-python
後 BASE 衝突 154。判斷都已在環境治理引擎 CGC_MDL135 裡(每一跑的 RUN JSON:env_identity = 名字 / pyvenv.cfg / 活直譯器 /
原生輪子標籤 四者對照;via_rows = 每境狀態與衝突數),本版不另寫一套,只把它整理成一張清單並登記:
  動詞 env-check [--json] [--run <RUN_*.json>]
  · 讀 VIA_Reports/env_governance 最新那一跑(RUN_latest.json,沒有就取最新的 RUN_*.json);一境一列:
    名字宣告 · pyvenv.cfg · 活直譯器 · 身分(OK / NAME_LIES / HOME_DRIFT / ABI_MISMATCH / NODATA)· 治理狀態(OK / WARN /
    REBUILD / BROKEN)· 衝突數 · 該下的指令(照 MDL135 自己的修法:名實不符 / 漂移 / ABI 錯配 / REBUILD / BROKEN → via-rebuild --env
    <名>;WARN → 看 RUN JSON 的 core_violations;OK → 無)。BASE 另列:直譯器 · 換人與否 · 衝突數。
  · 三數:應列(本跑掃到的境)· 已列 · 略過,對不上 = 紅。
  · 登記:VIA_Reports/env_governance/ENV_CHECKLIST_latest.json + .md(覆寫成最新)· ENV_CHECKLIST_ledger.jsonl(只增一列:
    時間 · 那一跑的 run_id · 三數 · 各狀態件數 · 清單 sha256)。
  · rc:全 OK 0 · 有不一致 / 要重建 2(照實黃,不冒充綠)· 找不到 RUN JSON 3(灰)· 三數對不上 1。
  · 本動詞只讀那一跑、只寫上面三個檔;不改冊、不裝件、不重建、不出網。重建是操作員的手(裁定 8)。
  all:照 v0126(拉齊 → 能跑閘 → 環境治理 plan / apply → 兩系統各自視窗),在 ③ 之後、④ 之前自動跑一次 env-check。
零網路 · 零 TA-Lib · 不設同意閘。操作員的打法:Invoke-VIA-One-v0115.ps1 all · Invoke-VIA-One-v0115.ps1 env-check。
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

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0127"
ENVGOV = Path("VIA_Reports") / "env_governance"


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


CMD_HOME, TAIL_HOME = PRIOR.CMD_HOME, PRIOR.TAIL_HOME
_HUB_ROUTE_PREV = CMD_HOME.main             # v0126 的 hub_route
_RUN_ALL_PREV = PRIOR.run_all
BAD_ID = ("ABI_MISMATCH", "HOME_DRIFT", "NAME_LIES")
NEW_CMDS = {
    "via-env-check": {"name": "via-env-check", "group": "環境", "title": "環境名稱 × 實際直譯器一致性清單(規劃後自動登記)",
                      "target": ["env-check"], "plugin": "本中樞(讀 CGC_MDL135 最新一跑的 RUN JSON;只讀)",
                      "help": "一境一列:名字宣告 · pyvenv.cfg · 活直譯器 · 身分 · 治理狀態 · 衝突 · 該下的指令;寫 ENV_CHECKLIST_latest.json / .md,"
                              "帳 ENV_CHECKLIST_ledger.jsonl 只增一列。all 在環境治理之後自動跑。--json 印清單 · --run <RUN_*.json> 指定那一跑。",
                      "examples": ["via-env-check", "via-env-check --json"], "ask": [], "replaces": []},
}


def latest_run(via: Path) -> Path | None:
    d = Path(via) / ENVGOV
    p = d / "RUN_latest.json"
    if p.is_file():
        return p
    runs = sorted(d.glob("RUN_*.json"), key=lambda q: q.stat().st_mtime) if d.is_dir() else []
    return runs[-1] if runs else None


def _action(ident: str, status: str, env: str) -> str:
    if ident in BAD_ID or status in ("REBUILD", "BROKEN"):
        return "via-rebuild --env %s" % env
    if status == "WARN":
        return "看 RUN JSON 的 via_rows.core_violations(白名單外件)"
    if ident == "NODATA":
        return "探針沒跑起來:先 via-envgov plan 看該境 python"
    return ""


def build_checklist(run: dict, src: str = "") -> dict:
    ident = {r.get("env"): r for r in (run.get("env_identity") or []) if r.get("env")}
    via_rows = {r.get("env"): r for r in (run.get("via_rows") or []) if r.get("env")}
    scanned = [((p.get("env") or {}).get("name")) for p in (run.get("panorama") or [])]
    scanned = [s for s in scanned if s]
    names = list(dict.fromkeys(scanned + list(ident) + list(via_rows)))
    base_conf = sum(1 for c in (run.get("conflicts") or []) if c.get("env") == "BASE")
    rows = []
    for n in names:
        i, v = ident.get(n, {}), via_rows.get(n, {})
        st = "OK" if n == "BASE" and not base_conf else ("BASE_CONFLICTS" if n == "BASE" else (v.get("status") or "—"))
        idst = i.get("state") or "—"
        if n == "BASE":
            acts = []
            if idst in BAD_ID:
                acts.append("BASE 身分不一致(%s):%s → 照 MDL135 說明換回或重建 BASE 直譯器(你的手)" % (idst, i.get("why", "")[:120]))
            if idst == "NODATA" or n not in ident:
                acts.append("BASE 探針沒跑起來 / 沒量到(NODATA):這一跑沒驗 BASE → 先 via-envgov plan 看 BASE 直譯器,不當健康")
            if base_conf:
                acts.append("照 via-envgov plan 的段檔修 BASE(%d 條衝突)" % base_conf)
            act = " · ".join(acts)
        else:
            act = _action(idst, st, n)
        rows.append({"env": n, "name_says": i.get("name_says", ""), "cfg": i.get("cfg", ""), "live": i.get("live") or v.get("python") or "",
                     "identity": idst, "status": st, "conflicts": base_conf if n == "BASE" else v.get("conflicts", ""),
                     "action": act, "why": i.get("why", "")})
    counts = {}
    for r in rows:
        for k in ("identity", "status"):
            counts["%s:%s" % (k, r[k])] = counts.get("%s:%s" % (k, r[k]), 0) + 1
    todo = [r for r in rows if r["action"]]
    drift = run.get("base_identity_drift")
    changed = isinstance(drift, dict) and drift.get("state") == "CHANGED"     # MDL135:SAME / NODATA / CHANGED
    return {"tag": TAG, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "src": src, "run_id": run.get("run_id"),
            "verdict": run.get("verdict"), "base_python": run.get("base_python"), "base_drift": changed,
            "base_drift_detail": drift if isinstance(drift, dict) else None,
            "should": len(names), "listed": len(rows), "skipped": 0, "counts": counts, "todo": len(todo), "rows": rows}


def render_md(ck: dict) -> str:
    out = ["# 環境名稱 × 實際直譯器一致性清單", "",
           "- 那一跑:`%s` · 環境治理裁決 %s · BASE `%s`%s" % (ck["run_id"], ck["verdict"], ck["base_python"],
                                                       " · **BASE 換人(兩跑不能相比)**" if ck["base_drift"] else ""),
           "- 應列 %d · 已列 %d · 略過 %d · 要處理 %d" % (ck["should"], ck["listed"], ck["skipped"], ck["todo"]), "",
           "| 境 | 名字宣告 | pyvenv.cfg | 活直譯器 | 身分 | 治理狀態 | 衝突 | 該下的指令 |", "|---|---|---|---|---|---|---|---|"]
    for r in sorted(ck["rows"], key=lambda r: (not r["action"], r["env"])):
        out.append("| %s | %s | %s | %s | %s | %s | %s | %s |" % (r["env"], r["name_says"] or "—", r["cfg"] or "—", r["live"] or "—",
                                                            r["identity"], r["status"], r["conflicts"], r["action"] or "—"))
    out += ["", "重建 / 移除是操作員的手(裁定 8);本清單只讀那一跑,不改冊、不裝件。"]
    return "\n".join(out) + "\n"


def env_check(via: Path | None = None, run_path: Path | None = None, write: bool = True, as_json: bool = False, log=print) -> int:
    via = TAIL_HOME.tool_root(Path(__file__).resolve()) if via is None else Path(via)
    p = Path(run_path) if run_path else latest_run(via)
    if p is None or not p.is_file():
        log("[env-check] 灰 · 找不到環境治理 RUN JSON(%s)→ 先跑 via-envgov plan" % (via / ENVGOV))
        return 3
    try:
        run = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        log("[env-check] 紅 · RUN JSON 讀不了(%s):%s" % (type(e).__name__, p))
        return 1
    ck = build_checklist(run, str(p))
    if ck["should"] != ck["listed"] + ck["skipped"]:
        log("[env-check] 紅 · 三數對不上:應列 %d · 已列 %d · 略過 %d" % (ck["should"], ck["listed"], ck["skipped"]))
        return 1
    if write:
        d = via / ENVGOV
        d.mkdir(parents=True, exist_ok=True)
        body = json.dumps(ck, ensure_ascii=False, indent=1)
        (d / "ENV_CHECKLIST_latest.json").write_text(body, encoding="utf-8")
        (d / "ENV_CHECKLIST_latest.md").write_text(render_md(ck), encoding="utf-8")
        row = {"utc": ck["utc"], "run_id": ck["run_id"], "should": ck["should"], "listed": ck["listed"], "skipped": ck["skipped"],
               "todo": ck["todo"], "counts": ck["counts"], "sha256": hashlib.sha256(body.encode("utf-8")).hexdigest()}
        with open(d / "ENV_CHECKLIST_ledger.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    if as_json:
        log(json.dumps(ck, ensure_ascii=False, indent=1))
    else:
        log("[env-check] 那一跑 %s · 裁決 %s · BASE %s%s · 應列 %d · 已列 %d · 略過 %d · 要處理 %d"
            % (ck["run_id"], ck["verdict"], ck["base_python"], " · BASE 換人" if ck["base_drift"] else "",
               ck["should"], ck["listed"], ck["skipped"], ck["todo"]))
        for r in sorted(ck["rows"], key=lambda r: r["env"]):
            if r["action"]:
                log("  %-26s 名 %-4s cfg %-8s 活 %-8s %-12s %-14s 衝突 %-4s → %s" % (
                    r["env"], r["name_says"] or "—", r["cfg"] or "—", r["live"] or "—", r["identity"], r["status"], r["conflicts"], r["action"]))
        if write:
            log("[env-check] 已登記:%s(.json / .md)· 帳 ENV_CHECKLIST_ledger.jsonl +1 列" % (via / ENVGOV / "ENV_CHECKLIST_latest"))
    return 0 if ck["todo"] == 0 else 2


def run_all(via: Path | None = None, plan: bool = False, yes: bool = False, skip_env: bool = False, no_launch: bool = False,
            bp_override: str | None = None, run=subprocess.run, popen=subprocess.Popen, is_windows: bool | None = None,
            ask=None, log=print, write_receipt: bool = True, check=None) -> int:
    """v0126 的 all 照跑;② ③ 之後、④ 之前插一步 env-check(先跑 ①②③ 不起跑,再 env-check,再只起跑)。"""
    check = env_check if check is None else check
    if plan:
        rc = _RUN_ALL_PREV(via, plan=True, skip_env=skip_env, no_launch=no_launch, bp_override=bp_override, run=run, popen=popen,
                           is_windows=is_windows, ask=ask, log=log, write_receipt=False)
        if not skip_env:
            log("  ③b env-check(在 ④ 起跑之前跑):讀這一跑的 RUN JSON → 名字 × 直譯器一致性清單,登記 ENV_CHECKLIST_latest.* · 帳 +1 列")
        return rc
    rc = _RUN_ALL_PREV(via, yes=yes, skip_env=skip_env, no_launch=True, bp_override=bp_override, run=run, popen=popen,
                       is_windows=is_windows, ask=ask, log=log, write_receipt=write_receipt)
    if rc == 2 and not skip_env and _pull_failed(via, write_receipt):
        return rc                                    # ① 落後就停:不跑清單、不起跑
    rc_ck = None
    if not skip_env:
        rc_ck = check(via, log=log)
    rc_launch = 0
    if not no_launch:
        rc_launch = _RUN_ALL_PREV(via, yes=True, skip_env=True, no_launch=False, bp_override=bp_override, run=run, popen=popen,
                                  is_windows=is_windows, ask=ask, log=log, write_receipt=False)
        if rc_launch != 0:
            log("[all] ④ 起跑那一段 rc %s(它會再驗一次拉齊;落後就不開視窗)→ 照實回傳,不算成功" % rc_launch)
    final = max(rc, 0 if rc_ck in (None, 0) else 2, rc_launch or 0)
    _final_receipt(via, final, rc, rc_ck, None if no_launch else rc_launch, write_receipt, log)
    return final


def _final_receipt(via, final: int, rc_steps: int, rc_ck, rc_launch, write: bool, log=print) -> None:
    """把 ①②③ 的收據補上 env-check 與 ④ 的結果、改成合併後的 rc,收據與指令結果一致。"""
    if not write:
        return
    p = (Path(via) if via else TAIL_HOME.tool_root(Path(__file__).resolve())) / "VIA_Reports" / "vcgc" / "all" / "ALL_latest.json"
    try:
        res = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        res = {"tag": TAG, "steps": []}
    res.update({"tag": TAG, "rc": final, "rc_steps": rc_steps, "rc_env_check": rc_ck, "rc_launch": rc_launch,
                "utc_final": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e:
        log("[all] 收據寫不了(%s):%s" % (type(e).__name__, p))


def _pull_failed(via, write_receipt: bool) -> bool:
    if not write_receipt:
        return False
    p = (Path(via) if via else TAIL_HOME.tool_root(Path(__file__).resolve())) / "VIA_Reports" / "vcgc" / "all" / "ALL_latest.json"
    try:
        steps = json.loads(p.read_text(encoding="utf-8")).get("steps") or []
    except (OSError, ValueError):
        return False
    pull = next((s for s in steps if s.get("name") == "pull"), {})
    return pull.get("behind") is None or (pull.get("behind") or 0) > 0


def _opt(a: list, name: str):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None


def cmd_env_check(args: list) -> int:
    r = _opt(args, "--run")
    return env_check(run_path=Path(r) if r else None, as_json="--json" in args)


def cmd_all(args: list) -> int:
    return run_all(plan="--plan" in args, yes="--yes" in args, skip_env="--skip-env" in args,
                   no_launch="--no-launch" in args, bp_override=_opt(args, "--base-python"))


def hub_route(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["env-check"]:
        rc = PRIOR.accel_gate(a)
        return rc if rc is not None else cmd_env_check(a[1:])
    if a[:1] == ["all"]:
        rc = PRIOR.accel_gate(a) if "--plan" not in a else None
        return rc if rc is not None else cmd_all(a[1:])
    return _HUB_ROUTE_PREV(a)


def launch_cmds(py: str) -> list:
    """④ 的兩個視窗經本檔(尾版)起,不經前版。"""
    me = str(Path(__file__).resolve())
    return [(sysname, [py, me, *args]) for sysname, args in PRIOR.LAUNCH]


def install() -> None:
    CMD_HOME.main = hub_route
    PRIOR.launch_cmds = launch_cmds              # v0126 的 run_all 在自己的模組裡叫這個名字
    for k, v in NEW_CMDS.items():
        if k not in CMD_HOME.CMD:
            CMD_HOME.COMMANDS.append(dict(v))
            CMD_HOME.CMD[k] = CMD_HOME.COMMANDS[-1]


install()


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] in (["env-check"], ["all"]):
        ident = PRIOR.accel_identity()
        print(PRIOR._accel_line(ident), file=sys.stderr, flush=True)
        rc = PRIOR.accel_gate(a, ident) if "--plan" not in a else None
        if rc is not None:
            return rc
        return cmd_env_check(a[1:]) if a[0] == "env-check" else cmd_all(a[1:])
    return PRIOR.main(a)


def selftest() -> int:
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存樹 · 造好的 RUN JSON;不讀本機狀態)===" % TAG, flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不設同意閘 · 不出網",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+(talib|requests|urllib|httpx)", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body))
    run = {"run_id": "20261202_172414_6748", "verdict": "RED", "base_python": "3.13.7", "base_identity_drift": {"state": "CHANGED", "fields": ["python"]},
           "panorama": [{"env": {"name": n}} for n in ("BASE", "camelot_311", "via_vdf_312", "via_core", "via_ok_313", "via_dead")],
           "env_identity": [
               {"env": "BASE", "state": "OK", "live": "3.13.7", "cfg": "", "name_says": "", "why": "一致"},
               {"env": "camelot_311", "state": "NAME_LIES", "live": "3.13.7", "cfg": "3.13.7", "name_says": "3.11", "why": "名字騙人"},
               {"env": "via_vdf_312", "state": "NAME_LIES", "live": "3.13.7", "cfg": "3.13.7", "name_says": "3.12", "why": "名字騙人"},
               {"env": "via_core", "state": "OK", "live": "3.13.7", "cfg": "3.13.7", "name_says": "", "why": "一致"},
               {"env": "via_ok_313", "state": "OK", "live": "3.13.7", "cfg": "3.13.7", "name_says": "3.13", "why": "一致"},
               {"env": "via_dead", "state": "NODATA", "live": "", "cfg": "3.13.7", "name_says": "", "why": "探針沒跑起來"}],
           "via_rows": [{"env": "via_vdf_312", "python": "3.13.7", "conflicts": 2, "status": "REBUILD"},
                        {"env": "via_core", "python": "3.13.7", "conflicts": 0, "status": "WARN"},
                        {"env": "via_ok_313", "python": "3.13.7", "conflicts": 0, "status": "OK"},
                        {"env": "via_dead", "python": None, "conflicts": 0, "status": "BROKEN"}],
           "conflicts": [{"env": "BASE"}, {"env": "BASE"}, {"env": "via_vdf_312"}]}
    ck = build_checklist(run, "x")
    by = {r["env"]: r for r in ck["rows"]}
    chk("② 一境一列 · 三數對得上(應列 6 = 已列 6 + 略過 0)", (ck["should"], ck["listed"], ck["skipped"]) == (6, 6, 0), ck)
    chk("③ 名實不符 → via-rebuild --env(照 MDL135 修法);REBUILD 同;BROKEN 同;WARN 指 core_violations;一致的不列指令",
        by["camelot_311"]["action"] == "via-rebuild --env camelot_311" and by["via_vdf_312"]["action"] == "via-rebuild --env via_vdf_312"
        and by["via_dead"]["action"] == "via-rebuild --env via_dead" and "core_violations" in by["via_core"]["action"]
        and by["via_ok_313"]["action"] == "", ck["rows"])
    chk("④ BASE:衝突數取 conflicts 裡 env=BASE 的(2)· 換人旗標照抄 · 名字宣告 / cfg / 活直譯器照抄",
        by["BASE"]["conflicts"] == 2 and "BASE" in by["BASE"]["action"] and ck["base_drift"]
        and (by["camelot_311"]["name_says"], by["camelot_311"]["cfg"], by["camelot_311"]["live"]) == ("3.11", "3.13.7", "3.13.7"), by["BASE"])
    md = render_md(ck)
    chk("⑤ .md:要處理的排前面 · 寫明 BASE 換人 · 重建是操作員的手",
        md.index("camelot_311") < md.index("via_ok_313") and "BASE 換人" in md and "裁定 8" in md)
    with tempfile.TemporaryDirectory(prefix="hub127_") as td:
        via = Path(td)
        rc_gray = env_check(via, log=lambda *a, **k: None)
        (via / ENVGOV).mkdir(parents=True)
        (via / ENVGOV / "RUN_20261202_172414_6748.json").write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")
        logs = []
        rc1 = env_check(via, log=lambda *a, **k: logs.append(" ".join(map(str, a))))
        rc2 = env_check(via, log=lambda *a, **k: None)
        led = (via / ENVGOV / "ENV_CHECKLIST_ledger.jsonl").read_text(encoding="utf-8").splitlines()
        latest = json.loads((via / ENVGOV / "ENV_CHECKLIST_latest.json").read_text(encoding="utf-8"))
        chk("⑥ 沒有 RUN JSON = 灰 rc 3 · 有 = 取最新那一跑 · 有不一致 rc 2(不冒充綠)· latest 覆寫 · 帳只增(兩次 = 2 列)",
            rc_gray == 3 and rc1 == 2 and rc2 == 2 and len(led) == 2 and latest["run_id"] == "20261202_172414_6748"
            and (via / ENVGOV / "ENV_CHECKLIST_latest.md").is_file() and any("via-rebuild --env camelot_311" in l for l in logs), logs)
        run_ok = dict(run, env_identity=[{"env": "BASE", "state": "OK"}, {"env": "via_ok_313", "state": "OK"}],
                      via_rows=[{"env": "via_ok_313", "status": "OK", "conflicts": 0}], conflicts=[],
                      panorama=[{"env": {"name": "BASE"}}, {"env": {"name": "via_ok_313"}}], base_identity_drift=None)
        (via / ENVGOV / "RUN_latest.json").write_text(json.dumps(run_ok), encoding="utf-8")
        chk("⑦ RUN_latest.json 優先 · 全一致 rc 0", env_check(via, write=False, log=lambda *a, **k: None) == 0)
        same = build_checklist(dict(run_ok, base_identity_drift={"state": "SAME", "why": "同一支"}))
        first = build_checklist(dict(run_ok, base_identity_drift={"state": "NODATA", "why": "首跑"}))
        chk("⑦b BASE 換人只認 state == CHANGED(SAME / NODATA 不算換人)", not same["base_drift"] and not first["base_drift"] and ck["base_drift"])
        run_bid = dict(run_ok, env_identity=[{"env": "BASE", "state": "HOME_DRIFT", "why": "pyvenv.cfg 漂移"}, {"env": "via_ok_313", "state": "OK"}])
        (via / ENVGOV / "RUN_latest.json").write_text(json.dumps(run_bid), encoding="utf-8")
        bid = build_checklist(run_bid)
        nod = build_checklist(dict(run_ok, env_identity=[{"env": "BASE", "state": "NODATA", "why": "探針沒跑起來"}, {"env": "via_ok_313", "state": "OK"}]))
        chk("⑦d BASE 探針失敗(NODATA · 沒有衝突)→ 不當健康:有指令 · todo 1",
            nod["todo"] == 1 and "NODATA" in next(r for r in nod["rows"] if r["env"] == "BASE")["action"], nod["rows"])
        chk("⑦c BASE 身分不一致(沒有衝突也算)→ 有指令 · todo 1 · env-check rc 2(不冒充綠)",
            bid["todo"] == 1 and "HOME_DRIFT" in next(r for r in bid["rows"] if r["env"] == "BASE")["action"]
            and env_check(via, write=False, log=lambda *a, **k: None) == 2, bid["rows"])
        (via / ENVGOV / "RUN_latest.json").write_text("{壞", encoding="utf-8")
        chk("⑧ RUN JSON 壞 = 紅 rc 1", env_check(via, write=False, log=lambda *a, **k: None) == 1)
    order = []

    launch_rc = [0]

    def fake_prev(via=None, plan=False, yes=False, skip_env=False, no_launch=False, **kw):
        order.append(("plan" if plan else ("launch" if not no_launch else "steps"), skip_env))
        return launch_rc[0] if not no_launch else 0
    saved = globals()["_RUN_ALL_PREV"]
    try:
        globals()["_RUN_ALL_PREV"] = fake_prev
        rc_a = run_all(Path("/nonexistent"), yes=True, write_receipt=False, check=lambda v, log=print: order.append(("check", None)) or 2,
                       log=lambda *a, **k: None)
        order_full = list(order)
        order.clear()
        run_all(Path("/nonexistent"), yes=True, skip_env=True, write_receipt=False, check=lambda v, log=print: order.append(("check", None)) or 0,
                log=lambda *a, **k: None)
        order_skip = list(order)
        launch_rc[0] = 2
        rc_lf = run_all(Path("/nonexistent"), yes=True, write_receipt=False, check=lambda v, log=print: 0, log=lambda *a, **k: None)
    finally:
        globals()["_RUN_ALL_PREV"] = saved
    chk("⑨ all:①②③(不起跑)→ env-check → 只起跑 ④;清單黃讓 all rc 2;--skip-env 不跑清單",
        order_full == [("steps", False), ("check", None), ("launch", True)] and rc_a == 2
        and order_skip == [("steps", True), ("launch", True)], (order_full, order_skip))
    chk("⑨b ④ 起跑那一段失敗(再驗拉齊落後)→ all 照實回 rc 2,不吞掉", rc_lf == 2, rc_lf)
    with tempfile.TemporaryDirectory(prefix="hub127r_") as td:
        rp = Path(td) / "VIA_Reports" / "vcgc" / "all" / "ALL_latest.json"
        rp.parent.mkdir(parents=True)
        rp.write_text(json.dumps({"rc": 0, "steps": [{"name": "pull", "behind": 0}]}), encoding="utf-8")
        _final_receipt(Path(td), 2, 0, 0, 2, True, log=lambda *a, **k: None)
        rr = json.loads(rp.read_text(encoding="utf-8"))
    chk("⑨c 收據補上合併結果:rc 2 · rc_launch 2 · 原本的步驟留著(收據與指令結果一致)",
        rr["rc"] == 2 and rr["rc_launch"] == 2 and rr["rc_env_check"] == 0 and rr["steps"][0]["name"] == "pull", rr)
    chk("⑩ 動詞 env-check 已登 COMMANDS · main 經 hub_route(含加速器閘)· ④ 兩個視窗經本檔起",
        CMD_HOME.CMD.get("via-env-check") in CMD_HOME.COMMANDS and CMD_HOME.main is hub_route
        and PRIOR.launch_cmds is launch_cmds and all(c[1] == str(Path(__file__).resolve()) for _, c in PRIOR.launch_cmds("PY")))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("⑪ 前版 v0126 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=2400, cwd=str(HERE))
    chk("⑫ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    n = sum(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
