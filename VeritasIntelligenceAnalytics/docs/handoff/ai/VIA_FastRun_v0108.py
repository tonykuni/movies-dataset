#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_FastRun v0108 — 薄尾(v0100–v0107 一字不動):--set closure = 安裝前檢查 → 8 段逐段單獨啟動 → 綠一段備份一段

操作員 2026-11-30「給我主機一行 ALL IN ONE PS TO HANDLE ALL」(VIA-VCGC-FULL-STREAM-CLOSURE)。本版只做其中
不違反現行裁定、而且倉裡有現成引擎的部分:
  步驟 0  同步(照 v0106:只在 main 且乾淨時 ff)→ 經 VCGC 閘重入尾版。
  步驟 1  precheck(照 v0107:三道並行 · 零安裝 · envgov 帶基準冊 BASE;envgov run 的報告就是安裝計畫乾跑)。
  步驟 2  上線清點(唯讀):VCGC_StartupEngine 尾版 inventory(write=False)→ Graphify 圖新舊 · OmniRoute · agent-mem。
          不拉起任何服務、不代按遠端控制同意(裁定 11 · 14)。
  步驟 3  8 段依序:每段在暫存夾當工作目錄的乾淨子行程裡單獨冷啟動(不帶 VIA_FROM_VCGC · 不帶任何同意閘 · 零網路),
          段內每支都 rc 0 才算綠;綠 → 立刻原子備份該段的整個薄尾家族(含前版鏈)+ 收據,才准進下一段。
          段紅 → 停,後面的段不跑。沒有對應引擎的段(VAP 只有對接口 · VQG 沒有 Python 管理器)亮灰、不備份、照實寫。
  備份閘(Fail-Closed):precheck 不是綠(含環境衝突)→ 所有段只做單獨啟動,備份一律「擋下 · 環境閘」,不寫任何備份。
  備份位置:倉外(VIA_BACKUP_ROOT;沒設 → Windows %LOCALAPPDATA%\\VIA\\_via_backups · 其他 ~/.local/share/VIA/_via_backups),
          每段一夾 · 先寫 .sdd_tmp 再 os.replace · 每段保留最新 5 份 · 收據逐列只增寫進同夾 closure_ledger.jsonl。
          不寫倉內任何已追蹤檔(成功鎖帳由 AI 收到摘要後在容器補列)→ 全程防九頭龍:HEAD · 已追蹤檔 · 已裝套件跑前跑後一致。
  不做(裁定 / 不在倉):裝套件(裁定 8:操作員看過計畫才 apply)· 改 CLAUDE.md / $PROFILE / 既有 .ps1 · 拉起 OmniRoute /
          遠端控制 · 寫 universal_ledger(棘輪帳就是鎖定帳)· 任務稿點名但倉裡沒有的檔(verb_router · lesson_compactor ·
          Ticker_Interceptor · via_vcgc_mcp_server · tests/test_*.py)。
用法:python VIA_FastRun_v0108.py --set closure [--timeout 秒] | --set precheck(照 v0107)| 其餘照前版 | --selftest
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
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "VIA_FastRun"
TAG = "VIA_FastRun v0108"
CLOSURE = "closure"
KEEP = 5
STEP_CAP = 1800


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0108", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0107
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
P2, BASE = PRIOR.P2, PRIOR.BASE
VIA, MARK = BASE.VIA, BASE.MARK
REPO = VIA.parent
TRK = PRIOR.PRIOR                                               # v0106:tracked_state · dist_fingerprint · git_sync · _clip


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _install():
    """經 VCGC 重新進來時要跑本檔(PR #811 Codex P1:前版 _install 把 P2.HERE 設成 v0107,closure 會掉回 v0107)。"""
    PRIOR.TAG = TAG
    BASE.HERE, BASE.TAG = HERE, TAG
    P2.HERE = HERE


_install()


# 8 段:(段號, 系統, [(夾, 家族, 動詞…)], 沒有引擎時的說明)
STAGES = (
    ("ENG-LIST-STOCK", "VDF", [("functional modules/VDF/engine", "VDF_ENG087_MarketListGovernance", ["--selftest"]),
                               ("functional modules/VDF/engine", "VDF_ENG066_GlobalUniverse", ["--selftest"])], ""),
    ("ENG-LIST-ETF", "VDF", [("functional modules/VDF/engine", "VDF_ENG077_ActiveETFUniverse", ["--selftest"])], ""),
    ("ENG-INDEX-FEED", "VDF", [("functional modules/VDF/engine", "VDF_ENG232_TWIndexOfficial", ["--selftest"])], ""),
    ("SUBSYS-VDF", "VDF", [("functional modules/VDF", "VDF_SystemManager", ["selftest"])], ""),
    ("SUBSYS-VRN", "VRN", [("functional modules/VRN", "VRN_SystemManager", ["health"])], ""),
    ("SUBSYS-VAP", "VAP", [], "VAP_SystemManager 只回「對接口在」,沒有自測動詞 → 灰(VAP 自己補動詞,VCGC 不代補)"),
    ("SUBSYS-VQG", "VQG", [], "VQG 沒有 Python SystemManager(只有 VIA_GrokSpace 的 TS 稿)→ 灰"),
    ("CORE-VCGC", "VCGC", [("supportive modules/registry", "CGC_SystemManager", ["status"]),
                           ("supportive modules/registry", "VCGC_StartupEngine", ["--selftest"])], ""),
)


def tail_of(folder: Path, family: str):
    hits = [p for p in Path(folder).glob(family + "_v*.py") if _vnum(p) >= 0]
    return max(hits, key=_vnum) if hits else None


def chain_files(folder: Path, family: str) -> list:
    """整個薄尾家族(尾版靠前版鏈跑,備份要整條)。"""
    return sorted((p for p in Path(folder).glob(family + "_v*.py") if _vnum(p) >= 0), key=_vnum)


def backup_root(env=None) -> Path:
    env = os.environ if env is None else env
    if env.get("VIA_BACKUP_ROOT"):
        return Path(env["VIA_BACKUP_ROOT"])
    if os.name == "nt" and env.get("LOCALAPPDATA"):
        return Path(env["LOCALAPPDATA"]) / "VIA" / "_via_backups"
    return Path.home() / ".local" / "share" / "VIA" / "_via_backups"


def boot_env() -> dict:
    """單獨冷啟動:不帶 VCGC 入口標記、不帶任何同意閘;執行緒上限照 v0106。"""
    env = PRIOR.child_env({"base": "vcgc"}) if callable(getattr(PRIOR, "child_env", None)) else dict(os.environ)
    for k in ("VIA_FROM_VCGC", "VIA_NET_CONSENT", "VIA_SCRAPE_CONSENT"):
        env.pop(k, None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def boot(stage: tuple, via: Path, out: Path, py: str, cap: int, runner=subprocess.run) -> dict:
    sid, sysname, steps, why = stage
    if not steps:
        return {"id": sid, "sys": sysname, "lamp": "GRAY", "note": why, "steps": [], "files": []}
    rows, files = [], []
    for folder, fam, args in steps:
        t = tail_of(via / folder, fam)
        if t is None:
            rows.append({"family": fam, "rc": 3, "secs": 0, "note": "尾版不在"})
            break
        files += chain_files(via / folder, fam)
        log = out / ("%s__%s.log" % (sid, fam))
        t0 = time.time()
        with tempfile.TemporaryDirectory(prefix="via_boot_") as cwd:
            try:
                r = runner([py, str(t), *args], cwd=cwd, env=boot_env(), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=cap)
                rc, text = r.returncode, (r.stdout or "") + (r.stderr or "")
            except subprocess.TimeoutExpired:
                rc, text = 124, "逾時 %d 秒" % cap
        log.write_text(text, encoding="utf-8")
        last = [ln.strip() for ln in text.splitlines() if ln.strip() and "SyntaxWarning" not in ln]
        rows.append({"family": fam, "tail": t.name, "rc": rc, "secs": round(time.time() - t0, 1),
                     "note": (last[-1] if last else "")[:160]})
        if rc != 0:
            break
    rcs = [r["rc"] for r in rows]
    lamp = "GREEN" if rcs and all(c == 0 for c in rcs) and len(rows) == len(steps) else ("YELLOW" if rcs and all(c in (0, 2) for c in rcs) else "RED")
    return {"id": sid, "sys": sysname, "lamp": lamp, "note": "", "steps": rows, "files": files}


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def backup_stage(res: dict, root: Path, via: Path, receipts: dict, stamp: str) -> dict:
    """原子備份:整個家族鏈 + MANIFEST(各檔 sha256 · 本段啟動結果 · precheck / 上線清點收據)→ .sdd_tmp → os.replace;留 5 份。"""
    d = root / res["id"]
    d.mkdir(parents=True, exist_ok=True)
    final = d / ("%s_%s.zip" % (res["id"], datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%fZ")))   # 微秒:同一秒兩跑不互蓋
    tmp = d / (final.name + ".sdd_tmp")
    man = {"engine": res["id"], "system": res["sys"], "stamp": stamp, "boot": res["steps"], "receipts": receipts,
           "files": [{"path": str(p.relative_to(via)).replace("\\", "/"), "sha256": _sha(p)} for p in res["files"]]}
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for p in res["files"]:
                z.write(p, str(p.relative_to(via)).replace("\\", "/"))
            z.writestr("MANIFEST.json", json.dumps(man, ensure_ascii=False, indent=1))
        with zipfile.ZipFile(tmp) as z:
            bad = z.testzip()
        if bad is not None or tmp.stat().st_size == 0:
            raise OSError("備份檔驗不過:%s" % (bad or "空檔"))
        os.replace(tmp, final)
    finally:
        if tmp.exists():
            tmp.unlink()
    olds = sorted(d.glob(res["id"] + "_*.zip"))
    for p in olds[:-KEEP]:
        p.unlink()
    row = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "engine": res["id"], "zip": final.name,
           "sha256": _sha(final), "files": len(res["files"]), "kept": min(len(olds), KEEP), "lkgc": True}
    with open(root / "closure_ledger.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return row


def online_probe(via: Path = VIA) -> dict:
    """唯讀上線清點:StartupEngine 尾版 inventory(write=False);載不起來照實回 GRAY。"""
    t = tail_of(via / "supportive modules" / "registry", "VCGC_StartupEngine")
    if t is None:
        return {"lamp": "GRAY", "why": "VCGC_StartupEngine 尾版不在"}
    try:
        spec = importlib.util.spec_from_file_location(t.stem + "_probe_v0108", t)
        m = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = m
        spec.loader.exec_module(m)
        inv = m.inventory(via.parent, write=False)
    except Exception as e:  # noqa: BLE001 — 清點壞了不擋檢查,照實寫
        return {"lamp": "GRAY", "why": "%s: %s" % (type(e).__name__, str(e)[:160])}
    return {"lamp": "OK", "inventory": inv}


def _inv_lines(probe: dict) -> list:
    if probe.get("lamp") != "OK":
        return ["上線清點 · 灰 · " + probe.get("why", "")]
    inv = probe["inventory"]
    rows = inv.get("rows") or inv.get("tools") or []
    if isinstance(rows, dict):
        rows = [dict(v, name=k) if isinstance(v, dict) else {"name": k, "state": v} for k, v in rows.items()]
    out = []
    for r in rows if isinstance(rows, list) else []:
        if isinstance(r, dict):
            bits = [str(r.get(k)) for k in ("name", "tool", "installed", "status", "state", "in_use", "fix") if r.get(k) not in (None, "")]
            out.append("上線清點 · " + " · ".join(bits)[:220])
    return out or ["上線清點 · " + json.dumps(inv, ensure_ascii=False)[:220]]


def _hydra(before: dict, fp0: str, repo: Path) -> list:
    """跑前快照 vs 現在:HEAD · 已追蹤檔(含內容指紋)· 已裝套件;回不一致的項目(空 = 綠)。"""
    after, fp1 = TRK.tracked_state(repo), TRK.dist_fingerprint()
    out = []
    if after["head"] != before["head"]:
        out.append("git HEAD 被改")
    if after["tracked"] != before["tracked"]:
        out.append("已追蹤檔被改:" + " · ".join(sorted(set(after["tracked"]) ^ set(before["tracked"])))[:300])
    if fp1 != fp0:
        out.append("已裝套件變了")
    return out


def closure(cap: int = STEP_CAP, via: Path = VIA, repo: Path = REPO, out: Path | None = None, say=None, pre=None,
            runner=subprocess.run, root: Path | None = None, probe=None, py: str = sys.executable) -> int:
    say = say or BASE.say
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    out = out or (via / "VIA_Reports" / "fastrun" / (stamp + "_closure"))
    out.mkdir(parents=True, exist_ok=True)
    root = root or backup_root()
    before, fp0 = TRK.tracked_state(repo), TRK.dist_fingerprint()
    say("%s · closure · 步驟 1 precheck(三道並行 · 零安裝)" % TAG)
    pre_rc = (pre or PRIOR.precheck)(cap)
    pre_lamp = {0: "GREEN", 2: "YELLOW"}.get(pre_rc, "RED")
    gate = pre_lamp == "GREEN"
    say("步驟 2 上線清點(唯讀 · 不拉起服務)")
    pr = (probe or online_probe)(via)
    receipts = {"precheck": pre_lamp, "precheck_file": "VIA_Reports/fastrun/PRECHECK_latest.txt",
                "online": pr.get("inventory", pr), "git_head": before["head"]}
    say("步驟 3 · 8 段逐段單獨啟動 · 備份閘 %s · 備份夾 %s" % ("開(precheck 綠)" if gate else "關(precheck %s → 只啟動、不備份)" % pre_lamp, root))
    results, stop = [], False
    for st in STAGES:
        if stop:
            results.append({"id": st[0], "sys": st[1], "lamp": "SKIP", "note": "前一段紅 → 不跑", "steps": [], "backup": None})
            continue
        r = boot(st, via, out, py, cap, runner=runner)
        r["backup"] = None
        bad = _hydra(before, fp0, repo)                         # 備份前先驗(PR #811 Codex P2):這段改了倉或套件 → 不備份、停
        if bad and r["lamp"] in ("GREEN", "YELLOW"):
            r["lamp"], r["note"] = "RED", "防九頭龍 · 本段啟動後:" + " | ".join(bad)[:200] + " → 不備份"
        if r["lamp"] == "GREEN":
            if gate:
                try:
                    r["backup"] = backup_stage(r, root, via, receipts, stamp)
                except Exception as e:  # noqa: BLE001 — 備份失敗 = 這段不算完成 → 停
                    r["lamp"], r["note"] = "RED", "備份失敗:%s: %s" % (type(e).__name__, str(e)[:160])
                    stop = True
            else:
                r["note"] = "備份擋下 · 環境閘(precheck %s)" % pre_lamp
        elif r["lamp"] in ("RED", "YELLOW"):
            stop = True
        say("  %-15s %-6s %s" % (r["id"], r["lamp"], (r["backup"] or {}).get("sha256", "")[:16] or r["note"][:90]))
        results.append(r)
    hydra = _hydra(before, fp0, repo)
    lamps = [r["lamp"] for r in results]
    worst = "RED" if hydra or "RED" in lamps or pre_lamp == "RED" else (
        "YELLOW" if not gate or any(x in ("YELLOW", "GRAY", "SKIP") for x in lamps) else "GREEN")
    lines = ["%s closure · %s · %s" % (MARK, worst, stamp),
             "防九頭龍 · " + ("紅:" + " | ".join(hydra) if hydra else "綠:HEAD · 已追蹤檔 · 已裝套件 跑前跑後一致"),
             "precheck · %s(全文 %s)· 備份閘 %s" % (pre_lamp, receipts["precheck_file"], "開" if gate else "關")]
    lines += _inv_lines(pr)
    for r in results:
        st = " · ".join("%s rc %s %ss" % (s.get("tail", s["family"]), s["rc"], s.get("secs", 0)) for s in r["steps"])
        bk = r["backup"]
        lines.append("%-15s %-6s %s%s" % (r["id"], r["lamp"], st or r["note"],
                                           (" · 備份 %s sha256 %s" % (bk["zip"], bk["sha256"][:16])) if bk else (" · " + r["note"] if r["note"] and st else "")))
    lines += ["備份夾 · " + str(root), "全文 · " + str(out),
              "NEXT: " + ("把這份貼給 AI;AI 在容器補成功鎖列" if worst == "GREEN" else
                          "precheck 不綠 → 把 PRECHECK_latest.txt 與本摘要貼給 AI 審安裝計畫(先不要 apply)" if not gate else
                          "把紅的那段日誌(全文夾)貼給 AI")]
    text = "\n".join(lines) + "\n"
    (out / "CLOSURE.txt").write_text(text, encoding="utf-8")
    (via / "VIA_Reports" / "fastrun" / "CLOSURE_latest.txt").write_text(text, encoding="utf-8")
    for ln in lines:
        say(ln.replace(MARK + " ", ""))
    if TRK._clip(text):
        say("摘要已複製到剪貼簿 · 直接貼給 AI")
    return {"GREEN": 0, "YELLOW": 2}.get(worst, 1)


def _is_closure(argv: list) -> bool:
    if "--set" in argv:
        i = argv.index("--set")
        return i + 1 < len(argv) and argv[i + 1] == CLOSURE
    return any(a == "--set=" + CLOSURE for a in argv)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if _is_closure(a):
        if os.environ.get("VIA_FROM_VCGC") != "YES":
            lamp, why = TRK.git_sync()
            print("%s 步驟 0 · 同步 · %s · %s" % (MARK, lamp, why), flush=True)
            if lamp == "RED":
                return 1
            return P2.via_vcgc(a)
        TRK._lower_priority()
        return closure(TRK._cap(a))
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 假子行程 · 零網路 · 零安裝)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    miss = [f for _, _, steps, _ in STAGES for d, f, _ in steps if tail_of(VIA / d, f) is None]
    chk("② 8 段點名的家族在真樹裡都有尾版 · 灰段寫明原因", not miss and len(STAGES) == 8
        and all(why for _, _, steps, why in STAGES if not steps), miss)

    def fake_runner(red=None):
        def run(argv, **kw):
            assert kw.get("cwd") and "VIA_FROM_VCGC" not in kw["env"] and "VIA_NET_CONSENT" not in kw["env"]
            rc = 1 if red and red in Path(argv[1]).name else 0
            return subprocess.CompletedProcess(argv, rc, "[計] fake %s rc %d\n" % (Path(argv[1]).name, rc), "")
        return run

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        repo = t / "repo"
        via = repo / "VeritasIntelligenceAnalytics"
        for _, _, steps, _ in STAGES:
            for d, f, _ in steps:
                (via / d).mkdir(parents=True, exist_ok=True)
                for v in ("0100", "0101"):
                    (via / d / ("%s_v%s.py" % (f, v))).write_text("x = %s\n" % v, encoding="utf-8")
        (via / "VIA_Reports" / "fastrun").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"], check=True)
        root, said = t / "bk", []
        kw = dict(via=via, repo=repo, say=said.append, probe=lambda v: {"lamp": "GRAY", "why": "夾具"}, root=root)
        rcs = [closure(cap=30, out=t / ("o%d" % i), pre=lambda c: 0, runner=fake_runner(), **kw) for i in range(6)]
        zips = {p.parent.name: len(list(p.parent.glob("*.zip"))) for p in root.rglob("*.zip")}
        led = [json.loads(x) for x in (root / "closure_ledger.jsonl").read_text(encoding="utf-8").splitlines()]
        z0 = sorted((root / "ENG-LIST-STOCK").glob("*.zip"))[-1]
        with zipfile.ZipFile(z0) as z:
            names = set(z.namelist())
            man = json.loads(z.read("MANIFEST.json"))
        chk("③ precheck 綠:6 段綠的逐段備份(含整條家族鏈 + MANIFEST sha256)· 灰段(VAP · VQG)不備份 · 每段只留 5 份 · 收據只增",
            set(zips) == {"ENG-LIST-STOCK", "ENG-LIST-ETF", "ENG-INDEX-FEED", "SUBSYS-VDF", "SUBSYS-VRN", "CORE-VCGC"}
            and all(n == KEEP for n in zips.values()) and len(led) == 36 and all(r["lkgc"] and len(r["sha256"]) == 64 for r in led)
            and "functional modules/VDF/engine/VDF_ENG087_MarketListGovernance_v0100.py" in names and len(man["files"]) == 4
            and rcs == [2] * 6 and not list(root.rglob("*.sdd_tmp")), (zips, len(led), rcs, sorted(names)[:3]))
        root2 = t / "bk2"
        rc_red = closure(cap=30, out=t / "or", pre=lambda c: 0, runner=fake_runner(red="VDF_ENG232"), **dict(kw, root=root2))
        txt = (via / "VIA_Reports" / "fastrun" / "CLOSURE_latest.txt").read_text(encoding="utf-8")
        chk("④ 段紅 → 停在那段:前兩段已備份、紅段不備份、後面全 SKIP · 總燈紅",
            rc_red == 1 and sorted(p.name for p in root2.iterdir() if p.is_dir()) == ["ENG-LIST-ETF", "ENG-LIST-STOCK"]
            and "ENG-INDEX-FEED  RED" in txt and txt.count("SKIP") == 5, txt[-600:])
        root3 = t / "bk3"
        rc_env = closure(cap=30, out=t / "oe", pre=lambda c: 1, runner=fake_runner(), **dict(kw, root=root3))
        txt3 = (via / "VIA_Reports" / "fastrun" / "CLOSURE_latest.txt").read_text(encoding="utf-8")
        chk("⑤ precheck 紅(環境衝突)→ Fail-Closed:各段照樣單獨啟動,但一份備份都不寫 · 總燈紅 · NEXT 叫人先審計畫不 apply",
            rc_env == 1 and not root3.exists() and txt3.count("備份擋下 · 環境閘") == 6 and "先不要 apply" in txt3, txt3[-500:])

        def dirty_runner(argv, **kw2):
            (via / "functional modules/VDF/engine/VDF_ENG087_MarketListGovernance_v0100.py").write_text("y = 1\n", encoding="utf-8")
            return subprocess.CompletedProcess(argv, 0, "", "")
        rc_h = closure(cap=30, out=t / "oh", pre=lambda c: 0, runner=dirty_runner, **dict(kw, root=t / "bk4"))
        txt4 = (via / "VIA_Reports" / "fastrun" / "CLOSURE_latest.txt").read_text(encoding="utf-8")
        bk4_written = (t / "bk4").exists()
    chk("⑥ 防九頭龍:某段 rc 0 但改了已追蹤檔 → 那段紅、不寫任何備份與收據(PR #811 Codex P2)· 後面 SKIP · 總燈紅並點名",
        rc_h == 1 and "防九頭龍 · 紅" in txt4 and "ENG-LIST-STOCK  RED" in txt4 and not bk4_written and txt4.count("SKIP") == 7,
        txt4[:500])
    env = boot_env()
    chk("⑦ 單獨冷啟動的環境:不帶 VIA_FROM_VCGC · 不帶任何同意閘 · 備份夾在倉外",
        not ({"VIA_FROM_VCGC", "VIA_NET_CONSENT", "VIA_SCRAPE_CONSENT"} & set(env))
        and REPO not in backup_root().parents and backup_root({"VIA_BACKUP_ROOT": "/x/y"}) == Path("/x/y"))
    seen = []

    class _Stop(Exception):
        pass

    def _fake_popen(cmd, **kw):
        seen.append(list(cmd))
        raise _Stop()
    keep_popen = P2.subprocess.Popen
    P2.subprocess.Popen = _fake_popen
    try:
        P2.via_vcgc(["--set", "closure"])
    except _Stop:
        pass
    finally:
        P2.subprocess.Popen = keep_popen
    chk("⑧ 只認 --set closure;--set precheck 與其餘照前版 · 一般啟動經 VCGC 重入的是本檔(P2.HERE · BASE.HERE = v0108;PR #811 Codex P1)",
        _is_closure(["--set", "closure"]) and _is_closure(["--set=closure"]) and not _is_closure(["--set", "precheck"])
        and not _is_closure([]) and P2.HERE == HERE and BASE.HERE == HERE
        and bool(seen) and seen[0][3] == HERE.relative_to(VIA).as_posix() and seen[0][-2:] == ["--set", "closure"], seen)
    e2 = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1")
    e2.pop("VIA_NET_CONSENT", None)
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=e2, timeout=1200)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑨ 直接前版 v0107 自測 rc 0 · 第 3 行標記 · 語法樹真匯入加速器 · 本檔不出網 · 不寫同意閘",
        r.returncode == 0 and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names)
        and "environ[\"VIA_NET_CONSENT\"] =" not in src, r.stdout[-300:])
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
