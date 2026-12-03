#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_HostCloseout v0100 — 主機一鍵收尾:把 VCGC 剩下的兩盞紅燈在主機真跑,打成一包貼回。

操作員 2026-12-03:「Into one ps code to handle all above with accelerating functions」。
照 CLAUDE.md(L117 · REQ266 · 交給操作員的 PS 只有一支):邏輯全在本檔,PS 不另立新檔,
由既有唯一入口 `Invoke-VIA-One-v0116.ps1 py VCGC_HostCloseout` 叫起(中樞 py 動詞先載加速器、驗 VIA_ACCEL)。

做什麼(全部走 VCGC 既有動作,本檔只排程、心跳、摘要、打包;不改任何冊、不裝任何件、不推 git):
  ① 先降壓:子行程執行緒上限(OMP / MKL / OPENBLAS / POLARS)· 本行程降優先權(有 psutil 才降)
  ② 兩道同步(互不相依):
       A 道 交接案 `handoff test C-viaunified-v0100`(要 pwsh;主機才有 → 交接閘最後一盞紅)
       B 道 `via-envgov panorama`(CGC_MDL135_EnvGovernance 尾版:唯讀環境全景,寫 env_governance/RUN_latest.json;零安裝)
     每道 ≤20 秒一行心跳;單道逾時只停那一道。
  ③ A 道之後:`handoff check`(只留判決行)
  ④ 打包:Downloads\\VCGC_HostCloseout_<UTC>.zip(先寫 .sdd_tmp、驗非空再換名)
       內含 C-viaunified-v0100.json / .txt(收據原檔)· summary.json(各道 rc / 秒 · 收據判決 · 交接閘計數 ·
       環境稽核摘要:判決 · 衝突列 · 九頭龍非綠)· handoff_check.txt(判決行)· MANIFEST.json(sha256)
     本機路徑一律換成 <VIA> / <HOME>;不含市場資料、研報、庫內容。
  ⑤ 印總燈與一行 NEXT(把 zip 貼回對話;checkpoint 由 AI 在分支上做,不在主機寫交接冊)。

旗標:--plan(只列步驟)· --no-health(只跑 A 道)· --timeout 秒(單道,預設 1800)· --out <夾> · --selftest
結果標記:platform = win32 → 「主機」;其餘 → 「容器」(容器跑出來的不算主機實跑)。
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
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

VERSION = "v0100"
NAME = "VCGC_HostCloseout"
CASE = "C-viaunified-v0100"
REG_REL = Path("supportive modules") / "registry"
THREAD_CAPS = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "POLARS_MAX_THREADS", "NUMEXPR_MAX_THREADS")
_VER_RX = re.compile(r"_v(\d{4})\.py$")
HEARTBEAT = 20


def where_label(platform: str | None = None) -> str:
    return "主機" if (platform or sys.platform) == "win32" else "容器"


def find_root(start: Path) -> Path | None:
    """往上找含 supportive modules/registry 的夾 = VIA 根。"""
    p = Path(start).resolve()
    for c in (p, *p.parents):
        if (c / REG_REL).is_dir():
            return c
    return None


def newest(folder: Path, family: str) -> Path | None:
    """家族 <family>_vNNNN.py 的最大版號;照版號比,不照字串。"""
    best = (-1, None)
    for f in Path(folder).glob(f"{family}_v*.py"):
        m = _VER_RX.search(f.name)
        if m and f.name == f"{family}_v{m.group(1)}.py" and int(m.group(1)) > best[0]:
            best = (int(m.group(1)), f)
    return best[1]


def scrub(text: str, root: Path | None) -> str:
    """把本機路徑換成記號:<VIA> · <HOME>(兩種斜線都換)。"""
    out = str(text)
    pairs = []
    if root:
        pairs.append((str(root), "<VIA>"))
    pairs.append((str(Path.home()), "<HOME>"))
    for raw, tag in pairs:
        for form in {raw, raw.replace("\\", "/"), raw.replace("/", "\\")}:
            if form and len(form) > 3:
                out = out.replace(form, tag)
    return out


def calm_env(base: dict | None = None, cores: int | None = None) -> dict:
    """先降壓:子行程執行緒上限 = 邏輯核數 - 2(至少 1),已設的不蓋。"""
    env = dict(os.environ if base is None else base)
    n = max(1, (cores if cores is not None else (os.cpu_count() or 2)) - 2)
    for k in THREAD_CAPS:
        env.setdefault(k, str(n))
    env["VIA_FROM_VCGC"] = "YES"
    env.setdefault("PYTHONIOENCODING", "utf-8")
    return env


def lower_priority() -> str:
    try:
        import psutil  # type: ignore
        p = psutil.Process()
        p.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 10)
        return "已降(psutil)"
    except Exception as exc:  # noqa: BLE001
        return f"沿用(沒有 psutil 或不能降:{type(exc).__name__})"


def run_lane(name: str, argv: list, log: Path, cwd: Path, env: dict, timeout: int, beat: int = HEARTBEAT,
             say=print) -> dict:
    """跑一道子行程:輸出寫日誌;每 beat 秒一行心跳;逾時只停這一道。"""
    t0 = time.time()
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "w", encoding="utf-8", errors="replace") as fh:
        proc = subprocess.Popen(argv, cwd=str(cwd), env=env, stdout=fh, stderr=subprocess.STDOUT)
        timed_out = False
        while True:
            try:
                proc.wait(timeout=beat)
                break
            except subprocess.TimeoutExpired:
                secs = int(time.time() - t0)
                fh.flush()
                try:
                    lines = sum(1 for _ in open(log, encoding="utf-8", errors="replace"))
                except OSError:
                    lines = -1
                say(f"  [心跳] {name} · 已 {secs}s · 日誌 {lines} 行", flush=True)
                if secs >= timeout:
                    proc.kill()
                    proc.wait()
                    timed_out = True
                    break
    rc = proc.returncode if not timed_out else 124
    return {"lane": name, "rc": rc, "secs": round(time.time() - t0, 1), "timed_out": timed_out, "log": str(log)}


def digest_handoff(text: str) -> dict:
    """handoff check 輸出 → 只留判決:紅黃各規則計數 · 紅項 id。"""
    red, yellow = {}, {}
    red_ids, lines = [], []
    for ln in text.splitlines():
        m = re.match(r"^\[(RED|YELLOW)\]\s+(\S+)\s*(.*)$", ln)
        if not m:
            continue
        lamp, rule, rest = m.groups()
        bucket = red if lamp == "RED" else yellow
        bucket[rule] = bucket.get(rule, 0) + 1
        lines.append(ln[:400])
        if lamp == "RED":
            mid = re.search(r"'id':\s*'([^']+)'", rest)
            red_ids.append(mid.group(1) if mid else rest.strip()[:160])
    return {"red": red, "yellow": yellow, "red_ids": red_ids, "n_red": sum(red.values()),
            "n_yellow": sum(yellow.values()), "lines": lines}


def env_summary(env_dir: Path) -> dict:
    """環境稽核產物摘要(RUN_latest · LKGC_latest):只留判決、衝突列、九頭龍非綠;不帶路徑。"""
    out = {"run": None, "lkgc": None}
    run = env_dir / "RUN_latest.json"
    if run.is_file():
        try:
            d = json.loads(run.read_text(encoding="utf-8"))
            out["run"] = {
                "ts": d.get("ts"), "verdict": d.get("verdict"), "mode": d.get("mode"),
                "conflicts": [{k: r.get(k) for k in ("env", "kind", "requirer", "required", "spec", "installed")}
                              for r in (d.get("conflicts") or [])][:50],
                "hydra_not_green": [{k: h.get(k) for k in ("code", "sev", "env")}
                                    for h in (d.get("hydra") or []) if h.get("sev") != "GREEN"],
            }
        except (OSError, ValueError) as exc:
            out["run"] = {"error": type(exc).__name__}
    lk = env_dir / "LKGC_latest.json"
    if lk.is_file():
        try:
            d = json.loads(lk.read_text(encoding="utf-8"))
            out["lkgc"] = {"ts": d.get("ts"), "verdict": d.get("verdict"), "envs": sorted((d.get("envs") or {}).keys())}
        except (OSError, ValueError) as exc:
            out["lkgc"] = {"error": type(exc).__name__}
    return out


def read_receipt(path: Path) -> dict | None:
    if not path.is_file():
        return None
    d = json.loads(path.read_bytes().decode("utf-8-sig"))
    return {k: d.get(k) for k in ("case", "rc", "target_marker_seen", "started_at", "completed_at", "environment")}


def verdict(receipt: dict | None, hand: dict | None, health: dict | None,
            lanes: dict | None = None, started: str | None = None) -> tuple:
    """總燈:收據 rc 0 + 標記 + 交接閘零紅 = 綠;收據沒過 / 交接閘有紅 = 紅;環境稽核非綠 = 黃(環境由操作員裝)。
    這一輪的子行程要真的跑完:A 道(handoff test)rc 0 · C 道(handoff check)沒逾時、rc 0/2,rc 1 要有紅行
    (崩了沒印紅行 ≠ 零紅);收據 completed_at 要晚於本輪開跑(舊收據不算這一輪的證據)。
    環境稽核也要是這一輪的:B 道(via-envgov panorama)跑完(沒逾時、rc 0/1)且 RUN_latest 的 ts 晚於開跑,
    才看它的判決;沒跑 / 沒跑完 / 舊產物 → 黃(不拿舊的綠或紅當本輪結果)。"""
    why = []
    if not receipt or str(receipt.get("rc")) != "0" or str(receipt.get("target_marker_seen")) != "True":
        why.append(f"{CASE} 沒過(rc {receipt.get('rc') if receipt else '—'})")
    elif started and str(receipt.get("completed_at") or "") < started:
        why.append(f"{CASE} 收據不是這一輪的(completed_at {receipt.get('completed_at') or '—'} 早於開跑 {started})")
    lanes = lanes or {}
    a = lanes.get("A")
    if a is not None and (a.get("timed_out") or a.get("rc") != 0):
        why.append(f"A 道 {a.get('lane')} rc {a.get('rc')}" + (" · 逾時" if a.get("timed_out") else ""))
    c = lanes.get("C")
    if c is not None and (c.get("timed_out") or c.get("rc") not in (0, 1, 2)
                          or (c.get("rc") == 1 and hand is not None and not hand["n_red"])):
        why.append(f"handoff check 沒跑完(rc {c.get('rc')}" + (" · 逾時" if c.get("timed_out") else "") + " · 判決行不可信)")
    if hand is None:
        why.append("handoff check 沒跑")
    elif hand["n_red"]:
        why.append(f"交接閘紅 {hand['n_red']}:" + " ; ".join(hand["red_ids"][:5]))
    if why:
        return "RED", why
    run = (health or {}).get("run") or {}
    b = lanes.get("B")
    if b is None:
        return "YELLOW", ["這一輪沒跑環境稽核(B 道 via-envgov panorama;--no-health 或環境總管缺)"]
    if b.get("timed_out") or b.get("rc") not in (0, 1):
        return "YELLOW", [f"環境稽核沒跑完(B 道 rc {b.get('rc')}" + (" · 逾時" if b.get("timed_out") else "") + ")"]
    if not started or str(run.get("ts") or "") < started:
        return "YELLOW", [f"環境稽核產物不是這一輪的(ts {run.get('ts') or '—'} · 開跑 {started or '—'})"]
    if str(run.get("verdict") or "").upper() not in {"GREEN", "PASS", "OK"}:
        return "YELLOW", [f"環境稽核 {run.get('verdict') or '沒有產物'}(衝突 {len(run.get('conflicts') or [])};"
                          "照 via-install --plan-check → via-install --from-plan --yes,由操作員裝)"]
    return "GREEN", ["交接閘零紅 · 環境稽核綠"]


def pack(out_dir: Path, members: dict, stamp: str) -> Path:
    """原子打包:.sdd_tmp → 驗非空、zip 可讀 → 換名。members = {包內名: bytes}。附 MANIFEST.json(sha256)。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    final = out_dir / f"{NAME}_{stamp}.zip"
    tmp = final.with_suffix(".zip.sdd_tmp")
    manifest = {"tool": f"{NAME}_{VERSION}", "stamp": stamp,
                "files": {k: hashlib.sha256(v).hexdigest() for k, v in sorted(members.items())}}
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for k, v in sorted(members.items()):
            z.writestr(k, v)
        z.writestr("MANIFEST.json", json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8"))
    with open(tmp, "r+b") as fh:                                           # Windows: fsync needs a writable handle ("rb" → EBADF, tmp left behind)
        os.fsync(fh.fileno())
    if tmp.stat().st_size == 0:
        raise OSError("打包結果是空檔")
    with zipfile.ZipFile(tmp) as z:
        if z.testzip() is not None:
            raise OSError("打包結果驗不過")
    os.replace(tmp, final)
    return final


def default_out() -> Path:
    d = Path.home() / "Downloads"
    return d if d.is_dir() else Path(tempfile.gettempdir())


def plan_lines(root: Path) -> list:
    reg = root / REG_REL
    con = newest(reg, "CGC_MDL149_VeritasCentralGovernanceConsole")
    envg = newest(reg, "CGC_MDL135_EnvGovernance")
    return [
        f"① 先降壓:{' · '.join(THREAD_CAPS)} = 核數-2 · 本行程降優先權",
        f"② A 道:{con.name if con else '主控台缺'} handoff test {CASE}(pwsh {'在' if shutil.which('pwsh') else '缺 → 會 SKIP'})",
        f"   B 道:{envg.name if envg else '環境總管缺'} panorama(唯讀環境全景,零安裝)",
        "③ A 道後:handoff check(只留判決行)",
        f"④ 打包到 {scrub(str(default_out()), root)}\\{NAME}_<UTC>.zip",
        "⑤ 總燈 + NEXT",
    ]


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        return selftest()
    accel_ok = VIA_ACCEL is not None
    print(f"[{NAME} {VERSION}] 加速器 {'載到' if accel_ok else '沒載到(黃:只有標記不算)'} · 在{where_label()}", flush=True)
    root = find_root(Path(__file__).parent) or find_root(Path.cwd())
    if root is None:
        print("[誠實停] 找不到 VIA 根(含 supportive modules/registry);先 cd 到 movies-dataset\\VeritasIntelligenceAnalytics")
        return 2
    if "--plan" in args:
        for ln in plan_lines(root):
            print("  " + ln)
        return 0
    timeout = 1800
    if "--timeout" in args:
        timeout = int(args[args.index("--timeout") + 1])
    out_dir = Path(args[args.index("--out") + 1]) if "--out" in args else default_out()
    reg = root / REG_REL
    con = newest(reg, "CGC_MDL149_VeritasCentralGovernanceConsole")
    envg = newest(reg, "CGC_MDL135_EnvGovernance")
    if con is None:
        print("[誠實停] 主控台 CGC_MDL149 尾版不在;先 git pull")
        return 2
    if not shutil.which("pwsh"):
        print(f"  [黃] PATH 上沒有 pwsh:{CASE} 會 SKIP(rc 2 不算過)")
    print(f"  [降壓] 執行緒上限 · 優先權 {lower_priority()}", flush=True)
    env = calm_env()
    t0 = datetime.now(timezone.utc)
    stamp = t0.strftime("%Y%m%d_%H%M%S")
    started = t0.isoformat(timespec="seconds")
    logs = Path(tempfile.mkdtemp(prefix=f"{NAME}_"))
    py = sys.executable
    lanes = {"A": (f"handoff test {CASE}", [py, str(con), "handoff", "test", CASE])}
    if "--no-health" not in args and envg is not None:
        lanes["B"] = ("via-envgov panorama", [py, str(envg), "panorama"])
    res = {}
    with ThreadPoolExecutor(max_workers=len(lanes)) as ex:
        futs = {k: ex.submit(run_lane, name, cmd, logs / f"lane_{k}.log", root, env, timeout)
                for k, (name, cmd) in lanes.items()}
        for k, f in futs.items():
            res[k] = f.result()
            print(f"  [{k} 道] {res[k]['lane']} · rc {res[k]['rc']} · {res[k]['secs']}s"
                  + (" · 逾時停" if res[k]["timed_out"] else ""), flush=True)
    chk = run_lane("handoff check", [py, str(con), "handoff", "check"], logs / "check.log", root, env, timeout)
    hand = digest_handoff(Path(chk["log"]).read_text(encoding="utf-8", errors="replace"))
    ev = root / "docs" / "handoff" / "evidence"
    receipt = read_receipt(ev / f"{CASE}.json")
    health = env_summary(root / "VIA_Reports" / "env_governance")
    lamp, why = verdict(receipt, hand, health, {**res, "C": chk}, started)
    summary = {
        "tool": f"{NAME}_{VERSION}", "where": where_label(), "platform": sys.platform,
        "python": sys.version.split()[0], "accel_loaded": accel_ok, "stamp": stamp,
        "lanes": {k: {kk: v for kk, v in r.items() if kk != "log"} for k, r in {**res, "C": chk}.items()},
        "receipt": receipt, "handoff": {k: v for k, v in hand.items() if k != "lines"},
        "env": health, "lamp": lamp, "why": why,
    }
    members = {
        "summary.json": scrub(json.dumps(summary, ensure_ascii=False, indent=1), root).encode("utf-8"),
        "handoff_check.txt": scrub("\n".join(hand["lines"]) + "\n", root).encode("utf-8"),
    }
    for suf in (".json", ".txt"):
        f = ev / f"{CASE}{suf}"
        if f.is_file():
            members[f"evidence/{CASE}{suf}"] = f.read_bytes()
    z = pack(out_dir, members, stamp)
    print(f"[{NAME}] {lamp} · 在{where_label()} · " + " ; ".join(why))
    print(f"  包:{z.name}({z.stat().st_size} B)· 日誌夾 {scrub(str(logs), root)}")
    print(f"NEXT: 把 {z.name} 貼回對話(AI 在分支上落收據 → handoff checkpoint → 推送)")
    return 0 if lamp != "RED" else 1


def selftest() -> int:
    results = []

    def chk(name, cond, note=""):
        results.append((name, bool(cond)))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f" · {note}" if note and not cond else ""), flush=True)

    chk("① 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        (t / "via" / REG_REL).mkdir(parents=True)
        deep = t / "via" / "docs" / "handoff" / "ai"
        deep.mkdir(parents=True)
        chk("② 往上找 VIA 根", find_root(deep) == (t / "via").resolve())
        chk("②b 沒有根 → None", find_root(t) is None)
        reg = t / "via" / REG_REL
        for n in ("Fam_v0099.py", "Fam_v0100.py", "Fam_v0205.py", "FamX_v0999.py", "Fam_v0300_sha.py"):
            (reg / n).write_text("x", encoding="utf-8")
        chk("③ 尾版照版號取(不吃同字首別家 · 不吃 _sha 分身)", newest(reg, "Fam").name == "Fam_v0205.py")
        txt = ("[RED] EVIDENCE_INVALID {'id': 'X-REQ1:C-a', 'why': ['x']}\n"
               "[RED] CHANGED_CODE_WITHOUT_TEST path/a_v0101.py\n[YELLOW] REQ_CHANGED a\n[YELLOW] REQ_CHANGED b\nother\n")
        h = digest_handoff(txt)
        chk("④ 交接閘判決行摘要", h["n_red"] == 2 and h["n_yellow"] == 2 and h["red_ids"][0] == "X-REQ1:C-a"
            and h["yellow"] == {"REQ_CHANGED": 2}, str(h))
        envd = t / "env"
        envd.mkdir()
        (envd / "RUN_latest.json").write_text(json.dumps({
            "ts": "T", "verdict": "RED", "mode": "offline/plan",
            "conflicts": [{"env": "BASE", "kind": "MISSING", "requirer": "a", "required": "b", "spec": ">=3",
                           "installed": "", "raw": "/secret/path"}],
            "hydra": [{"code": "H1", "sev": "YELLOW", "env": "BASE"}, {"code": "H3", "sev": "GREEN"}]}), encoding="utf-8")
        (envd / "LKGC_latest.json").write_text(json.dumps({"ts": "L", "verdict": "RED", "envs": {"e1": {}}}),
                                               encoding="utf-8")
        s = env_summary(envd)
        chk("⑤ 環境摘要只留判決 · 衝突列不帶原文路徑", s["run"]["verdict"] == "RED" and len(s["run"]["conflicts"]) == 1
            and "raw" not in s["run"]["conflicts"][0] and s["run"]["hydra_not_green"] == [{"code": "H1", "sev": "YELLOW", "env": "BASE"}]
            and s["lkgc"]["envs"] == ["e1"], str(s))
        chk("⑤b 沒有產物 → None 不丟例外", env_summary(t / "nope") == {"run": None, "lkgc": None})
        env = calm_env({"PATH": os.environ.get("PATH", "")}, cores=8)
        chk("⑥ 先降壓:執行緒上限 = 核數-2 · 帶入口標記", env["OMP_NUM_THREADS"] == "6" and env["VIA_FROM_VCGC"] == "YES")
        quiet = []
        ok = run_lane("ok", [sys.executable, "-c", "print('hi')"], t / "l1.log", t, env, 30, beat=1, say=lambda *a, **k: quiet.append(a))
        bad = run_lane("bad", [sys.executable, "-c", "import sys;sys.exit(3)"], t / "l2.log", t, env, 30, beat=1,
                       say=lambda *a, **k: quiet.append(a))
        slow = run_lane("slow", [sys.executable, "-c", "import time;time.sleep(30)"], t / "l3.log", t, env, 1, beat=1,
                        say=lambda *a, **k: quiet.append(a))
        chk("⑦ 子行程 rc 照實 · 日誌落檔 · 逾時只停該道且有心跳",
            ok["rc"] == 0 and "hi" in (t / "l1.log").read_text(encoding="utf-8") and bad["rc"] == 3
            and slow["timed_out"] and slow["rc"] == 124 and len(quiet) >= 1, f"{ok} {bad} {slow}")
        rec = t / "r.json"
        rec.write_bytes(b'{\r\n "case": "C", "rc": 0, "target_marker_seen": true\r\n}\r\n')
        r = read_receipt(rec)
        chk("⑧ CRLF 收據照讀", r["rc"] == 0 and r["target_marker_seen"] is True)
        bok = {"B": {"lane": "b", "rc": 0, "timed_out": False}}
        g = verdict({"rc": 0, "target_marker_seen": True, "completed_at": "2026-12-03T17:33:05+00:00"}, {"n_red": 0, "red_ids": []},
                    {"run": {"verdict": "GREEN", "ts": "2026-12-03T17:40:00+00:00"}}, bok, "2026-12-03T17:20:00+00:00")
        sk = verdict({"rc": "2", "target_marker_seen": "False"}, {"n_red": 1, "red_ids": ["x"]}, None)
        y = verdict({"rc": "0", "target_marker_seen": "True", "completed_at": "2026-12-03T17:33:05+00:00"}, {"n_red": 0, "red_ids": []},
                    {"run": {"verdict": "RED", "ts": "2026-12-03T17:40:00+00:00"}}, {"B": {"lane": "b", "rc": 1, "timed_out": False}},
                    "2026-12-03T17:20:00+00:00")
        chk("⑨ 總燈:全過綠 · SKIP 不算過(紅)· 環境非綠只黃", g[0] == "GREEN" and sk[0] == "RED" and y[0] == "YELLOW",
            f"{g} {sk} {y}")
        ok_r = {"rc": 0, "target_marker_seen": True, "completed_at": "2026-12-03T17:33:05+00:00"}
        zero = {"n_red": 0, "red_ids": []}
        envg = {"run": {"verdict": "GREEN", "ts": "2026-12-03T17:40:00+00:00"}}
        fine = {"A": {"lane": "a", "rc": 0, "timed_out": False}, "B": {"lane": "b", "rc": 0, "timed_out": False},
                "C": {"lane": "c", "rc": 0, "timed_out": False}}
        crash = verdict(ok_r, zero, envg, {**fine, "C": {"lane": "c", "rc": 1, "timed_out": False}}, "2026-12-03T17:20:00+00:00")
        tout = verdict(ok_r, zero, envg, {**fine, "C": {"lane": "c", "rc": 124, "timed_out": True}}, "2026-12-03T17:20:00+00:00")
        afail = verdict(ok_r, zero, envg, {**fine, "A": {"lane": "a", "rc": 1, "timed_out": False}}, "2026-12-03T17:20:00+00:00")
        stale = verdict(ok_r, zero, envg, fine, "2026-12-03T18:00:00+00:00")
        fresh = verdict(ok_r, zero, envg, fine, "2026-12-03T17:20:00+00:00")
        chk("⑨b 這一輪真的跑完才綠:check 崩了沒紅行 / 逾時 · A 道失敗 · 舊收據 → 紅;新收據全過 → 綠",
            [crash[0], tout[0], afail[0], stale[0], fresh[0]] == ["RED", "RED", "RED", "RED", "GREEN"],
            f"{crash[0]} {tout[0]} {afail[0]} {stale[0]} {fresh[0]}")
        st0 = "2026-12-03T17:20:00+00:00"
        no_b = verdict(ok_r, zero, envg, {k: v for k, v in fine.items() if k != "B"}, st0)
        b_tout = verdict(ok_r, zero, envg, {**fine, "B": {"lane": "b", "rc": 124, "timed_out": True}}, st0)
        b_crash = verdict(ok_r, zero, envg, {**fine, "B": {"lane": "b", "rc": 2, "timed_out": False}}, st0)
        old_green = verdict(ok_r, zero, {"run": {"verdict": "GREEN", "ts": "2026-12-01T09:00:00+00:00"}}, fine, st0)
        no_ts = verdict(ok_r, zero, {"run": {"verdict": "GREEN"}}, fine, st0)
        now_green = verdict(ok_r, zero, envg, fine, st0)
        chk("⑨c 環境稽核要是這一輪的:B 道沒跑 / 逾時 / 崩 · 舊 RUN_latest 的綠 · 沒 ts → 黃;本輪跑完且綠 → 綠",
            [no_b[0], b_tout[0], b_crash[0], old_green[0], no_ts[0], now_green[0]]
            == ["YELLOW", "YELLOW", "YELLOW", "YELLOW", "YELLOW", "GREEN"],
            f"{no_b} {b_tout[0]} {b_crash[0]} {old_green} {no_ts[0]} {now_green[0]}")
        z = pack(t / "out", {"a.txt": b"abc", "evidence/x.json": b"{}"}, "20261203_000000")
        with zipfile.ZipFile(z) as zz:
            man = json.loads(zz.read("MANIFEST.json"))
            names = set(zz.namelist())
        chk("⑩ 原子打包:無殘留暫存 · MANIFEST sha256 對得上",
            z.is_file() and not list((t / "out").glob("*.sdd_tmp")) and names == {"a.txt", "evidence/x.json", "MANIFEST.json"}
            and man["files"]["a.txt"] == hashlib.sha256(b"abc").hexdigest())
        _real_fsync = os.fsync

        def _win_fsync(fd):                                                # Windows rule: fsync on a read-only handle fails
            if os.name == "posix":
                import fcntl
                if fcntl.fcntl(fd, fcntl.F_GETFL) & os.O_ACCMODE == os.O_RDONLY:
                    raise OSError(9, "Bad file descriptor (read-only handle)")
            return _real_fsync(fd)
        os.fsync = _win_fsync
        try:
            z2 = pack(t / "out2", {"a.txt": b"abc"}, "20261203_000001")
            z2_ok = z2.is_file() and not list((t / "out2").glob("*.sdd_tmp"))
        except OSError as ex:
            z2_ok = ex
        finally:
            os.fsync = _real_fsync
        chk("⑩b fsync with Windows rules (read-only handle refused) → still renamed, no .sdd_tmp left", z2_ok is True, z2_ok)
        fake_root = t / "via"
        chk("⑪ 本機路徑換記號(兩種斜線)", scrub(f"{fake_root}/x and {str(fake_root).replace('/', chr(92))}\\y", fake_root)
            == "<VIA>/x and <VIA>\\y")
        chk("⑫ 在哪裡跑照實標", where_label("win32") == "主機" and where_label("linux") == "容器")
    n_ok = sum(1 for _, ok in results if ok)
    lamp = "PASS" if n_ok == len(results) else "FAIL"
    print(f"[{NAME} {VERSION}] 自測 {n_ok}/{len(results)} · {lamp}")
    return 0 if lamp == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
