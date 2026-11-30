#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_FastRun v0106 — 薄尾(v0100–v0105 一字不動):--set precheck = 安裝前的三道並行唯讀檢查(零安裝 · 防九頭龍)

操作員 2026-11-30:「任何回復指令都是 ALL-IN-ONE PY AST 導入加速器 三步驟同步進行 但不可以產生九頭龍風險傷害引擎及系統」;
  要跑的是安裝計畫前兩步:via-health(全面檢視)+ via-envgov run(家族境模擬)。env 組(v0104/v0105)會一路裝到底,
  不能拿來只看;本版加一組只看不裝的 precheck,其餘各組照前版。
--set precheck:
  步驟 0(依序 · 外層 · 經 VCGC 之前):git fetch origin main → 只在「分支 = main 且沒有已追蹤的改動」時 merge --ff-only;
         不符合 → 不動倉、照實記黃往下跑;ff 失敗 → 紅停(印要下的那一行)。
  三道並行(各自子行程 · 自己的日誌與結果行 · 一道壞了不拖另兩道):
     ① doctor   VCGC 中樞 doctor --only envmgr gate_conflict gate_doctor accel envgov(八路 · pip check · 多層互撞 · 加速器)·
                子行程拿掉網路同意閘 → 零安裝;envtools / connect 兩項會寫已追蹤檔(環境卡 · 備份卡)→ 不在這裡跑,列成略過
                (2026-11-30 容器實跑:防九頭龍抓到 doctor 全項改了 BACKUP_CARD_latest.json / .md)
     ② envgov   CGC_MDL135 尾版 run(uv 模擬各家族境;只在這一道的子行程設網路同意閘,不寫任何檔)
     ③ delta    省 Token 卡 delta(只看跟上一輪比新增 / 已解)· 子行程拿掉網路同意閘
  防九頭龍(三道跑前跑後各量一次,不一樣 = 紅):git HEAD · 已追蹤檔的改動清單 · 本直譯器已裝套件指紋(name==version 雜湊)。
  降壓:子行程執行緒上限 2(OMP · MKL · OPENBLAS · POLARS)· 本行程降優先權(子行程繼承)· 每道上限 30 分鐘、到了停整棵子行程樹 ·
       每 20 秒一行心跳(CLAUDE.md:長跑 30 秒內至少一行)。
  收據:VIA_Reports/fastrun/<UTC>_precheck/ 每道 .log.txt + PRECHECK.txt;VIA_Reports/fastrun/PRECHECK_latest.txt;Windows 複製到剪貼簿。
  速度監控:載入時掛 VIA_Telemetry_ActionHook 尾版(同 CGC_SystemManager v0126):三道的子行程自動記 耗時 · CPU · RSS · 結束碼
       (不存參數與輸出;fail-open;VIA_TELEMETRY_OFF=1 關),之後 `CGC_SystemManager telemetry` 看哪一道最慢,好排道數。
  --timeout N 套到三道(PR #809 Codex P2);已追蹤檔比對帶內容指紋(原本就改過的檔再被改也抓得到;Codex P2)。
  rc:0 綠 · 2 黃 / 灰 · 1 紅(任一道紅或防九頭龍紅)。
用法:python VIA_FastRun_v0106.py --set precheck [--timeout 秒] | 其餘照前版 | --selftest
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

import hashlib
import importlib.metadata
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "VIA_FastRun"
TAG = "VIA_FastRun v0106"
PRECHECK = "precheck"
LANES = 3
LANE_CAP = 1800
BEAT = 20.0
NET_FLAGS = ("VIA_NET_CONSENT", "VIA_SCRAPE_CONSENT")
DOCTOR_READONLY = ("envmgr", "gate_conflict", "gate_doctor", "accel", "envgov")      # 只讀的 doctor 項
DOCTOR_WRITES = {"envtools": "寫 docs/handoff/ai/VCGC_EnvToolCard_<日>.md", "connect": "叫每日備份重寫 BACKUP_CARD(已追蹤檔)"}
THREAD_CAPS = {"OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2", "POLARS_MAX_THREADS": "2"}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0106", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0105
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V3, P2, BASE = PRIOR.V3, PRIOR.P2, PRIOR.BASE                  # v0103 · v0102 · v0100
VIA, REPO, MARK = BASE.VIA, BASE.REPO, BASE.MARK
_CHILD_ENV0 = BASE.child_env


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# ── 子行程環境:字串模式照前版;dict 模式 = {base, set, drop} ─────────────────
def apply_env(env: dict, spec: dict) -> dict:
    out = dict(env)
    for k in spec.get("drop") or ():
        out.pop(k, None)
    out.update(spec.get("set") or {})
    return out


def child_env(mode) -> dict:
    if isinstance(mode, dict):
        return apply_env(_CHILD_ENV0(mode.get("base", "vcgc")), mode)
    return _CHILD_ENV0(mode)


def _token_tool(via: Path = VIA):
    try:
        lock = json.loads((via / "supportive modules" / "registry" / "VIA_ToolVersion_Lock_v0100.json").read_text(encoding="utf-8"))
        p = Path(lock["token"]["path"])
        p = p if p.is_absolute() else (via.parent / p)
        return p if p.is_file() else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def precheck_jobs(via: Path = VIA, py: str = sys.executable, cap: int = LANE_CAP) -> tuple:
    """三道:doctor(零安裝)· envgov run(只有這道帶網路同意閘)· delta。回 (jobs, skipped)。"""
    jobs, skipped = [], []
    quiet = {"base": "vcgc", "set": dict(THREAD_CAPS), "drop": NET_FLAGS}
    hub = P2.hub_path()
    if hub is None:
        skipped.append("precheck:doctor(VCGC_CommandHub 尾版不在)")
    else:
        jobs.append({"name": "precheck:doctor", "argv": [py, str(hub), "doctor", "--only", *DOCTOR_READONLY], "env": quiet,
                     "timeout": cap})
        skipped += ["precheck:doctor:%s(%s → 不在只讀檢查裡跑)" % (k, why) for k, why in DOCTOR_WRITES.items()]
    eg = BASE.tail(via / "supportive modules" / "registry", "CGC_MDL135_EnvGovernance")
    if eg is None:
        skipped.append("precheck:envgov(CGC_MDL135 尾版不在)")
    else:
        net = {"base": "vcgc", "set": dict(THREAD_CAPS, VIA_NET_CONSENT="YES"), "drop": ("VIA_SCRAPE_CONSENT",)}
        jobs.append({"name": "precheck:envgov", "argv": [py, str(eg), "run"], "env": net, "timeout": cap})
    tk = _token_tool(via)
    if tk is None:
        skipped.append("precheck:delta(省 Token 卡鎖冊路徑不在)")
    else:
        jobs.append({"name": "precheck:delta", "argv": [py, str(tk), "delta"], "env": quiet, "timeout": cap})
    return jobs, skipped


# ── 防九頭龍:跑前跑後各量一次 ──────────────────────────────────────────
def _git(repo: Path, *args, timeout: int = 120):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout)


def _content_sha(path: Path) -> str:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    except OSError:
        return "<讀不到>"


def tracked_state(repo: Path = REPO) -> dict:
    """git HEAD + 已追蹤檔的改動清單,每列帶檔案內容指紋(PR #809 Codex P2:原本就改過的檔再被改,狀態列不變也量得到);
    未追蹤的執行產物不算。"""
    head = _git(repo, "rev-parse", "HEAD")
    st = _git(repo, "status", "--porcelain", "--untracked-files=no", "-z")
    if st.returncode != 0:
        return {"head": head.stdout.strip() if head.returncode == 0 else "", "tracked": ["<git status 失敗>"]}
    rows = []
    for ent in (e for e in st.stdout.split("\0") if e.strip()):
        rel = ent[3:]
        rows.append("%s %s" % (ent, _content_sha(repo / rel)))
    return {"head": head.stdout.strip() if head.returncode == 0 else "", "tracked": sorted(rows)}


def dist_fingerprint() -> str:
    """本直譯器看得到的已裝套件(name==version)雜湊;跑前跑後不一樣 = 有東西被裝 / 被移。"""
    rows = sorted({"%s==%s" % ((d.metadata.get("Name") or "").lower(), d.version) for d in importlib.metadata.distributions()})
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()


def git_sync(repo: Path = REPO) -> tuple:
    """步驟 0:只在 main 且沒有已追蹤改動時 fast-forward 到 origin/main;回 (燈, 說明)。"""
    if _git(repo, "remote", "get-url", "origin").returncode != 0:
        return "YELLOW", "沒有 origin → 不同步(照現在的樹檢查)"
    f = _git(repo, "fetch", "origin", "main", timeout=300)
    if f.returncode != 0:
        return "YELLOW", "git fetch 失敗 → 不同步(照現在的樹檢查):" + (f.stderr.strip().splitlines() or [""])[-1][:160]
    br = _git(repo, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()
    if br != "main":
        return "YELLOW", "目前分支 %s 不是 main → 不動倉(要同步:git switch main)" % br
    if tracked_state(repo)["tracked"]:
        return "YELLOW", "有已追蹤檔的改動 → 不動倉(先 git status 看清楚)"
    m = _git(repo, "merge", "--ff-only", "origin/main", timeout=300)
    if m.returncode != 0:
        return "RED", "merge --ff-only 失敗 → 停(手動:git merge --no-edit origin/main):" + (m.stderr.strip().splitlines() or [""])[-1][:160]
    return "GREEN", "已同步 origin/main @ " + _git(repo, "rev-parse", "--short", "HEAD").stdout.strip()


def _lower_priority() -> None:
    try:
        if os.name == "nt":
            import psutil  # noqa: PLC0415
            psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        else:
            os.nice(5)
    except Exception:  # noqa: BLE001 — 降不了照樣跑
        pass


def run_parallel(jobs: list, out: Path, cap: int, beat: float = BEAT, say=None) -> list:
    """三道同時跑(每道一個子行程 · v0102 run_job:日誌即時落檔、逾時停整棵樹);心跳每 beat 秒一行。"""
    say = say or BASE.say
    Path(out).mkdir(parents=True, exist_ok=True)
    stop, t0, results = threading.Event(), time.time(), []

    def heart():
        while not stop.wait(beat):
            with P2._LOCK:
                live = sorted(P2._RUN)
            say("心跳 · 進行中 %s · 經過 %.0f 秒" % (" · ".join(live) or "—", time.time() - t0))
    hb = threading.Thread(target=heart, daemon=True)
    hb.start()
    try:
        with ThreadPoolExecutor(max_workers=max(1, min(LANES, len(jobs))), thread_name_prefix="precheck") as pool:
            futs = [pool.submit(P2.run_job, j, out, cap) for j in jobs]
            for f in futs:
                r = f.result()
                say(BASE.line_of(r))
                results.append(r)
    finally:
        stop.set()
        hb.join(timeout=2)
    return results


def _clip(text: str) -> bool:
    if os.name != "nt":
        return False
    try:
        subprocess.run(["clip"], input=text.encode("utf-16-le"), check=True, timeout=20)
        return True
    except Exception:  # noqa: BLE001
        return False


def precheck(cap: int = LANE_CAP, repo: Path = REPO, jobs: list | None = None, out: Path | None = None, say=None,
             beat: float = BEAT) -> int:
    say = say or BASE.say
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    out = out or (VIA / "VIA_Reports" / "fastrun" / (stamp + "_precheck"))
    out.mkdir(parents=True, exist_ok=True)
    skipped = []
    if jobs is None:
        jobs, skipped = precheck_jobs(cap=cap)
    before, fp0 = tracked_state(repo), dist_fingerprint()
    say("%s · precheck · %d 道並行 · 零安裝 · 全文 %s" % (TAG, len(jobs), out))
    for s in skipped:
        say("略過 · " + s)
    results = run_parallel(jobs, out, cap, beat=beat, say=say)
    after, fp1 = tracked_state(repo), dist_fingerprint()
    hydra = []
    if after["head"] != before["head"]:
        hydra.append("git HEAD 被改:%s → %s" % (before["head"][:9], after["head"][:9]))
    if after["tracked"] != before["tracked"]:
        hydra.append("已追蹤檔被改:" + " · ".join(sorted(set(after["tracked"]) ^ set(before["tracked"])))[:300])
    if fp1 != fp0:
        hydra.append("本直譯器已裝套件變了(檢查不該裝 / 移任何件)")
    lamps = [r["lamp"] for r in results]
    worst = "RED" if hydra or "RED" in lamps else ("YELLOW" if any(x in ("YELLOW", "GRAY") for x in lamps) or skipped else "GREEN")
    lines = ["%s precheck · %s · %s · %d 道" % (MARK, worst, stamp, len(results)),
             "防九頭龍 · " + ("紅:" + " | ".join(hydra) if hydra else "綠:HEAD · 已追蹤檔 · 已裝套件 跑前跑後一致")]
    lines += [BASE.line_of(r) for r in results] + ["略過 · " + s for s in skipped]
    lines.append("全文 · " + str(out))
    text = "\n".join(lines) + "\n"
    (out / "PRECHECK.txt").write_text(text, encoding="utf-8")
    latest = VIA / "VIA_Reports" / "fastrun" / "PRECHECK_latest.txt"
    latest.parent.mkdir(parents=True, exist_ok=True)
    latest.write_text(text, encoding="utf-8")
    for ln in lines[:2]:
        say(ln.replace(MARK + " ", ""))
    if _clip(text):
        say("摘要已複製到剪貼簿 · 直接貼給 AI")
    return {"GREEN": 0, "YELLOW": 2}.get(worst, 1)


def _is_precheck(argv: list) -> bool:
    if "--set" in argv:
        i = argv.index("--set")
        return i + 1 < len(argv) and argv[i + 1].strip() == PRECHECK
    return any(a == "--set=" + PRECHECK for a in argv)


def _cap(argv: list) -> int:
    """--timeout N 與 --timeout=N 都認(PR #809 Codex P2:原本只認分開兩個字);讀不懂 → 預設 1800。"""
    for i, a in enumerate(argv):
        val = a.split("=", 1)[1] if a.startswith("--timeout=") else (argv[i + 1] if a == "--timeout" and i + 1 < len(argv) else None)
        if val is not None:
            try:
                return max(1, int(val))
            except ValueError:
                return LANE_CAP
    return LANE_CAP


def _install():
    BASE.child_env = child_env
    V3.TAG = TAG
    BASE.HERE, BASE.TAG = HERE, TAG
    P2.HERE = HERE                                     # 經 VCGC 重新進來時跑本檔


_install()

HOOK_DIR = VIA / "supportive modules" / "VCGC_TokenSavingToolkit" / "telemetry_v0100"


def _load_hook():
    """VIA_Telemetry_ActionHook 尾版;不在 / 載不起來 → None(快跑器照常)。"""
    try:
        hits = sorted(HOOK_DIR.glob("VIA_Telemetry_ActionHook_v*.py"), key=_vnum)
        if not hits:
            return None
        spec = importlib.util.spec_from_file_location("fastrun_telemetry_hook", hits[-1])
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    except Exception:  # noqa: BLE001 — 遙測缺席不擋檢查
        return None


HOOK = _load_hook()
TELEMETRY = HOOK.install(sys.modules[__name__], "VCGC", family_prefix=FAMILY) if HOOK else {"state": "ABSENT", "patched": 0}


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if _is_precheck(a):
        if os.environ.get("VIA_FROM_VCGC") != "YES":
            lamp, why = git_sync()
            print("%s 步驟 0 · 同步 · %s · %s" % (MARK, lamp, why), flush=True)
            if lamp == "RED":
                return 1
            return P2.via_vcgc(a)                      # 經 VCGC 只過一次閘,再跑本檔
        _lower_priority()
        return precheck(_cap(a))
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    import io
    import contextlib
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾 · 假工作 · 零安裝 · 零網路)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 掛在比自己小的最大版上(glob 取)· 經 VCGC 重新進來跑本檔(P2.HERE · BASE.HERE = 本檔)· 子行程環境換成支援 dict 模式",
        0 <= _vnum(PRIOR_PATH) < _vnum(HERE) and callable(getattr(PRIOR, "run_env", None)) and P2.HERE == HERE and BASE.HERE == HERE and BASE.child_env is child_env)
    jobs, skipped = precheck_jobs()
    by = {j["name"]: j for j in jobs}
    eg, dc, dl = by.get("precheck:envgov"), by.get("precheck:doctor"), by.get("precheck:delta")
    fake_parent = {"VIA_NET_CONSENT": "YES", "VIA_SCRAPE_CONSENT": "YES", "PATH": "x"}
    e_eg = apply_env(fake_parent, eg["env"]) if eg else {}
    e_dc = apply_env(fake_parent, dc["env"]) if dc else {}
    e_dl = apply_env(fake_parent, dl["env"]) if dl else {}
    chk("③ 三道:doctor · envgov run · delta(真倉找得到尾版)· doctor 只跑只讀項、會寫檔的兩項列成略過",
        len(jobs) == 3 and dc and dc["argv"][-6:] == ["--only", *DOCTOR_READONLY]
        and sorted(x.split("(")[0] for x in skipped) == ["precheck:doctor:connect", "precheck:doctor:envtools"], (list(by), skipped))
    chk("④ 只有 envgov 那道帶網路同意閘;doctor / delta 就算外面開著也被拿掉 · 三道都有執行緒上限 2 · 爬取閘全拿掉",
        e_eg.get("VIA_NET_CONSENT") == "YES" and "VIA_NET_CONSENT" not in e_dc and "VIA_NET_CONSENT" not in e_dl
        and not any("VIA_SCRAPE_CONSENT" in e for e in (e_eg, e_dc, e_dl))
        and all(e.get("OMP_NUM_THREADS") == "2" and e.get("POLARS_MAX_THREADS") == "2" for e in (e_eg, e_dc, e_dl))
        and eg["argv"][-1] == "run" and dc["argv"][2] == "doctor" and dl["argv"][-1] == "delta", (e_eg, e_dc))
    chk("⑤ 子行程環境字串模式照前版(vcgc / own 不受影響)", child_env("vcgc") == _CHILD_ENV0("vcgc"))
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        repo = t / "repo"
        repo.mkdir()
        g = lambda *a: _git(repo, *a)  # noqa: E731
        g("init", "-q", "-b", "main")
        g("config", "user.email", "t@example.invalid")
        g("config", "user.name", "t")
        (repo / "a.txt").write_text("1\n", encoding="utf-8")
        g("add", "a.txt")
        g("commit", "-q", "-m", "a")
        s0 = tracked_state(repo)
        (repo / "untracked.log").write_text("x", encoding="utf-8")
        s1 = tracked_state(repo)
        (repo / "a.txt").write_text("2\n", encoding="utf-8")
        s2 = tracked_state(repo)
        chk("⑥ 防九頭龍量法:未追蹤的執行產物不算 · 已追蹤檔一改就量得到", s0 == s1 and s2 != s0 and s0["head"], (s0, s2))
        (repo / "a.txt").write_text("3\n", encoding="utf-8")
        s3 = tracked_state(repo)
        chk("⑥b 已改過的已追蹤檔再被改成別的內容:狀態列一樣(M a.txt)但內容指紋不同 → 量得到(Codex P2)",
            s3 != s2 and [r.split()[0:2] for r in s3["tracked"]] == [r.split()[0:2] for r in s2["tracked"]], (s2, s3))
        g("checkout", "-q", "--", "a.txt")
        lamp, why = git_sync(repo)
        chk("⑦ 步驟 0:沒有 origin → 黃、不動倉(不崩)", lamp == "YELLOW" and "origin" in why and tracked_state(repo) == s0, (lamp, why))
        chk("⑧ 已裝套件指紋兩次一樣(穩定)", dist_fingerprint() == dist_fingerprint())
        py = sys.executable
        mk = lambda n, code: {"name": n, "argv": [py, "-c", code], "env": {"base": "vcgc", "set": dict(THREAD_CAPS), "drop": NET_FLAGS},
                              "timeout": 60}  # noqa: E731
        fake = [mk("t:a", "import time;time.sleep(1.2);print('{\"lamp\": \"GREEN\"}')"),
                mk("t:b", "import time;time.sleep(1.2)"), mk("t:c", "import time;time.sleep(1.2)")]
        buf = io.StringIO()
        t0 = time.time()
        with contextlib.redirect_stdout(buf):
            rc_ok = precheck(cap=60, repo=repo, jobs=fake, out=t / "o1", beat=0.3)
        secs = time.time() - t0
        chk("⑨ 三道同時跑(三支各 1.2 秒,總計 < 3 秒)· 有心跳行 · 防九頭龍綠 · 收據寫出",
            secs < 3.0 and "心跳 · 進行中" in buf.getvalue() and "防九頭龍 · 綠" in buf.getvalue()
            and (t / "o1" / "PRECHECK.txt").is_file() and rc_ok in (0, 2), (round(secs, 2), rc_ok, buf.getvalue()[-300:]))
        bad = [mk("t:hurt", "import pathlib;p=pathlib.Path(%r);p.write_text('hurt')" % str(repo / "a.txt"))]
        buf2 = io.StringIO()
        with contextlib.redirect_stdout(buf2):
            rc_bad = precheck(cap=60, repo=repo, jobs=bad, out=t / "o2", beat=5)
        chk("⑩ 有一道改到已追蹤檔 → 防九頭龍紅 · rc 1 · 點名哪一支", rc_bad == 1 and "已追蹤檔被改" in buf2.getvalue() and "a.txt" in buf2.getvalue(),
            buf2.getvalue()[-300:])
        g("checkout", "-q", "--", "a.txt")
        slow = [{"name": "t:slow", "argv": [py, "-c", "import time;time.sleep(30)"], "env": "vcgc", "timeout": 1}]
        buf3 = io.StringIO()
        with contextlib.redirect_stdout(buf3):
            rs = run_parallel(slow, t / "o3", 1, beat=5)
        chk("⑪ 一道超過上限 → 停整棵子行程 · rc 124(不拖另兩道)", rs and rs[0]["rc"] == 124, rs)
    chk("⑫b 速度監控:遙測掛鉤掛上(三道走的 v0102 run_job 那一層也換成記錄版)或掛鉤不在時照常(不崩)",
        (TELEMETRY.get("state") == "ON" and TELEMETRY.get("patched", 0) >= 1) or (HOOK is None and TELEMETRY.get("state") == "ABSENT")
        or TELEMETRY.get("state") == "OFF", TELEMETRY)
    j10, _sk = precheck_jobs(cap=10)
    chk("⑫c --timeout N 與 --timeout=N 都認、套到三道(不被固定 1800 蓋掉;Codex P2 ×2)",
        len(j10) == 3 and all(j["timeout"] == 10 for j in j10) and all(j["timeout"] == LANE_CAP for j in jobs)
        and _cap(["--set", "precheck", "--timeout", "10"]) == 10 and _cap(["--set=precheck", "--timeout=10"]) == 10
        and _cap(["--set", "precheck"]) == LANE_CAP and _cap(["--timeout=abc"]) == LANE_CAP, [j["timeout"] for j in j10])
    chk("⑫ 只認 --set precheck;其餘照前版", _is_precheck(["--set", "precheck"]) and _is_precheck(["--set=precheck"])
        and not _is_precheck(["--set", "env"]) and not _is_precheck([]))
    env = dict(os.environ, PYTHONUTF8="1")
    for k in NET_FLAGS:
        env.pop(k, None)
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=1800)
    chk("⑬ 直接前版 v0105 自測(乾淨子行程 · 不帶同意閘)rc 0", r.returncode == 0, r.stdout[-300:])
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    sets_consent = any(isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store) and isinstance(n.value, ast.Attribute)
                       and n.value.attr == "environ" for n in ast.walk(tree))
    chk("⑭ 第 3 行標記 · 語法樹真匯入加速器 · 本檔不出網(不匯入 urllib / requests / socket)· 不改本行程的 os.environ",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names) and not sets_consent, sorted(names))
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
