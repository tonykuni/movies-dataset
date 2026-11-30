#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_FastRun v0109 — 薄尾(v0100–v0108 一字不動):--set host5 = 主機一支 PS 叫起的五道並行 + 綠一段備份一段

操作員 2026-11-30「給我主機一行 ALL IN ONE PS 任何啟動指令都用 py 寫並加入最新加速器 ast 導入 100% 覆蓋 五的獨立步驟並行,
  然後用一個 ps 檔啟動,重寫以上」。本版把今天交出去的主機指令(precheck · closure · 工具地圖 · 安裝前基線)收成一個動詞:
  步驟 0  照 v0106:只在乾淨 main 上 ff 同步 → 經 VCGC 閘重入本檔(v0108 的 P2.HERE 教訓:本版 _install 指回本檔)。
  步驟 1  五道並行(互不相依 · 各自子行程 · 各自日誌 · 20 秒心跳 · 執行緒上限 2 · 降優先權):
          ① doctor   中樞 doctor 只讀項(八路 · pip check · 加速器)       ← v0106
          ② envgov   CGC_MDL135 run --base-python <基準冊 BASE>(= 安裝計畫乾跑)← v0107
          ③ delta    省 Token 全景差異                                   ← v0106
          ④ toolmap  VIA_VCGCToolBoard 尾版 map --png(串接地圖 · 缺口)   ← REQ305
          ⑤ boots    8 段逐段單獨冷啟動(只啟動、不備份;結果寫 JSON)     ← v0108
  步驟 2  備份閘:① ② 都綠 + 防九頭龍此刻仍綠 → ⑤ 綠的段才逐段原子備份(倉外 · 每段 5 份 · closure_ledger 只增);否則一份都不寫。
  步驟 3  摘要 HOST5_latest.txt(剪貼簿)· 全程防九頭龍(HEAD · 已追蹤檔內容 · 已裝套件跑前跑後一致)。--open 開工具地圖頁。
零安裝 · 只有 ② 那道子行程帶網路同意閘(照 v0106)· 不寫任何冊。
用法:python VIA_FastRun_v0109.py --set host5 [--timeout 秒] [--open] | 其餘照前版 | --selftest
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

import importlib.util
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "VIA_FastRun"
TAG = "VIA_FastRun v0109"
HOST5 = "host5"
LANES5 = ("host:doctor", "host:envgov", "host:delta", "host:toolmap", "host:boots")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0109", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0108
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
P2, BASE, TRK = PRIOR.P2, PRIOR.BASE, PRIOR.TRK              # v0102 重入 · v0100 共用 · v0106 防九頭龍 / 並行
V107 = PRIOR.PRIOR                                            # v0107:precheck_jobs(envgov 帶 BASE)
VIA, MARK, REPO = BASE.VIA, BASE.MARK, PRIOR.REPO


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _install():
    """經 VCGC 重入時跑本檔(LL-20261130-03:每出一版都要指回自己)。"""
    PRIOR.TAG = TAG
    BASE.HERE, BASE.TAG = HERE, TAG
    P2.HERE = HERE


_install()


def host_jobs(via: Path = VIA, py: str = sys.executable, cap: int = 1800, out: Path | None = None, base: dict | None = None) -> tuple:
    """五道:沿用 v0107 的 doctor · envgov · delta 三道,加 toolmap · boots 兩道;名字改成 host:*。"""
    jobs, skipped = V107.precheck_jobs(via, py, cap, base)
    for j in jobs:
        j["name"] = j["name"].replace("precheck:", "host:")
    skipped = [s.replace("precheck:", "host:") for s in skipped]
    quiet = {"base": "vcgc", "set": dict(TRK.THREAD_CAPS), "drop": TRK.NET_FLAGS}
    tb = PRIOR.tail_of(via / "docs" / "handoff" / "ai", "VIA_VCGCToolBoard")
    if tb is None:
        skipped.append("host:toolmap(VIA_VCGCToolBoard 尾版不在)")
    else:
        jobs.append({"name": "host:toolmap", "argv": [py, str(tb), "map", "--png"], "env": quiet, "timeout": cap})
    boots_json = (out or (via / "VIA_Reports" / "fastrun")) / "HOST5_boots.json"
    jobs.append({"name": "host:boots", "argv": [py, str(HERE), "--boots-json", str(boots_json), "--timeout", str(cap)],
                 "env": quiet, "timeout": cap})
    return jobs, skipped, boots_json


def boots_to_json(path: Path, cap: int = 1800, via: Path = VIA, runner=subprocess.run) -> int:
    """⑤ 道本體:8 段逐段單獨冷啟動(v0108 boot,只啟動不備份);結果與家族檔清單寫 JSON;段紅就停後面。"""
    out = Path(path).parent / "boots_logs"
    out.mkdir(parents=True, exist_ok=True)
    rows, stop = [], False
    for st in PRIOR.STAGES:
        if stop:
            rows.append({"id": st[0], "sys": st[1], "lamp": "SKIP", "note": "前一段紅 → 不跑", "steps": [], "files": []})
            continue
        r = PRIOR.boot(st, via, out, sys.executable, cap, runner=runner)
        r["files"] = [str(p.relative_to(via)).replace("\\", "/") for p in r["files"]]
        rows.append(r)
        stop = r["lamp"] in ("RED", "YELLOW")
        print("%s   %-15s %-6s" % (MARK, r["id"], r["lamp"]), flush=True)
    Path(path).write_text(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "stages": rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    worst = "RED" if any(r["lamp"] == "RED" for r in rows) else ("YELLOW" if any(r["lamp"] in ("YELLOW", "SKIP") for r in rows) else "GREEN")
    print("%s boots %s · 綠 %d · 灰 %d · 紅 %d" % (MARK, worst, sum(r["lamp"] == "GREEN" for r in rows),
                                                 sum(r["lamp"] == "GRAY" for r in rows), sum(r["lamp"] == "RED" for r in rows)), flush=True)
    return {"GREEN": 0, "YELLOW": 2}.get(worst, 1)


def _parallel(jobs: list, out: Path, cap: int, say) -> list:
    """沿用 v0106 run_parallel(心跳 · 逾時停整棵樹),道數暫時放寬到五。"""
    keep = TRK.LANES
    TRK.LANES = max(keep, len(jobs))
    try:
        return TRK.run_parallel(jobs, out, cap, beat=TRK.BEAT, say=say)
    finally:
        TRK.LANES = keep


def host5(cap: int = 1800, via: Path = VIA, repo: Path = REPO, out: Path | None = None, say=None, jobs=None,
          root: Path | None = None, open_page: bool = False, parallel=None) -> int:
    say = say or BASE.say
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%SZ")
    out = out or (via / "VIA_Reports" / "fastrun" / (stamp + "_host5"))
    out.mkdir(parents=True, exist_ok=True)
    root = root or PRIOR.backup_root()
    before, fp0 = TRK.tracked_state(repo), TRK.dist_fingerprint()
    skipped, boots_json = [], out / "HOST5_boots.json"
    if jobs is None:
        jobs, skipped, boots_json = host_jobs(via, sys.executable, cap, out)
    base = dict(getattr(V107, "_BASE_INFO", {}) or {})
    if base:
        say("BASE · %s · %s · 來源 %s" % (base.get("python"), base.get("exe"), base.get("source")))
    say("%s · host5 · %d 道並行 · 零安裝 · 全文 %s" % (TAG, len(jobs), out))
    for s in skipped:
        say("略過 · " + s)
    results = (parallel or _parallel)(jobs, out, cap, say)
    lamp = {r["name"]: r.get("lamp", "RED") for r in results}
    gate = lamp.get("host:doctor") == "GREEN" and lamp.get("host:envgov") == "GREEN"
    hydra_mid = PRIOR._hydra(before, fp0, repo)
    boots = (json.loads(boots_json.read_text(encoding="utf-8")) if boots_json.is_file() else {"stages": []})["stages"]
    receipts = {"host5": lamp, "stamp": stamp, "git_head": before["head"], "base": base.get("exe")}
    backed = []
    for b in boots:
        b["backup"] = None
        if b.get("lamp") != "GREEN":
            continue
        if not gate:
            b["note"] = "備份擋下 · 環境閘(doctor %s · envgov %s)" % (lamp.get("host:doctor"), lamp.get("host:envgov"))
            continue
        if hydra_mid:
            b["note"] = "備份擋下 · 防九頭龍:" + " | ".join(hydra_mid)[:120]
            continue
        res = dict(b, files=[via / f for f in b.get("files", [])])
        try:
            b["backup"] = PRIOR.backup_stage(res, root, via, receipts, stamp)
            backed.append(b["id"])
        except Exception as e:  # noqa: BLE001 — 備份失敗照實寫,不算完成
            b["note"] = "備份失敗:%s: %s" % (type(e).__name__, str(e)[:120])
            b["lamp"] = "RED"
    hydra = PRIOR._hydra(before, fp0, repo)
    lamps = [r.get("lamp") for r in results] + [b.get("lamp") for b in boots]
    worst = "RED" if hydra or "RED" in lamps else ("YELLOW" if not gate or any(x in ("YELLOW", "GRAY", "SKIP") for x in lamps) or skipped else "GREEN")
    lines = ["%s host5 · %s · %s · 五道" % (MARK, worst, stamp),
             "防九頭龍 · " + ("紅:" + " | ".join(hydra) if hydra else "綠:HEAD · 已追蹤檔 · 已裝套件 跑前跑後一致"),
             "加速器 · 本行程 %s" % ("載到" if VIA_ACCEL is not None else "載不到(黃)")]
    lines += [BASE.line_of(r) for r in results] + ["略過 · " + s for s in skipped]
    lines.append("備份閘 · %s(doctor %s · envgov %s)· 已備份 %d 段 · 備份夾 %s" % ("開" if gate else "關", lamp.get("host:doctor"),
                                                                       lamp.get("host:envgov"), len(backed), root))
    for b in boots:
        bk = b.get("backup")
        lines.append("  %-15s %-6s %s" % (b["id"], b.get("lamp"), ("備份 %s sha256 %s" % (bk["zip"], bk["sha256"][:16])) if bk else (b.get("note") or "")))
    tm = via / "VIA_Reports" / "vcgc" / "TOOLMAP_latest.html"
    lines += ["工具地圖 · " + (str(tm) if tm.is_file() else "沒產出(看 host:toolmap 日誌)"), "全文 · " + str(out),
              "NEXT: " + ("把這份貼給 AI" if worst == "GREEN" else
                          "環境閘沒開 → 貼 PRECHECK / 本摘要給 AI 審安裝計畫(先不要 apply)" if not gate else "把紅的那道日誌(全文夾)貼給 AI")]
    text = "\n".join(lines) + "\n"
    (out / "HOST5.txt").write_text(text, encoding="utf-8")
    (via / "VIA_Reports" / "fastrun" / "HOST5_latest.txt").write_text(text, encoding="utf-8")
    for ln in lines[:3] + lines[3 + len(results) + len(skipped):]:
        say(ln.replace(MARK + " ", ""))
    if TRK._clip(text):
        say("摘要已複製到剪貼簿 · 直接貼給 AI")
    if open_page and tm.is_file():
        import webbrowser  # noqa: PLC0415
        webbrowser.open(tm.as_uri())
    return {"GREEN": 0, "YELLOW": 2}.get(worst, 1)


def _is_host5(argv: list) -> bool:
    if "--set" in argv:
        i = argv.index("--set")
        return i + 1 < len(argv) and argv[i + 1] == HOST5
    return any(a == "--set=" + HOST5 for a in argv)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["--boots-json"]:
        return boots_to_json(Path(a[1]), TRK._cap(a))
    if _is_host5(a):
        if os.environ.get("VIA_FROM_VCGC") != "YES":
            lamp, why = TRK.git_sync()
            print("%s 步驟 0 · 同步 · %s · %s" % (MARK, lamp, why), flush=True)
            if lamp == "RED":
                return 1
            return P2.via_vcgc(a)
        TRK._lower_priority()
        return host5(TRK._cap(a), open_page="--open" in a)
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 假並行 · 零網路 · 零安裝)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    base = {"exe": sys.executable, "python": "3.x", "source": "selftest", "lamp": "GREEN", "expected": ""}
    with tempfile.TemporaryDirectory() as td:
        jobs, skipped, bj = host_jobs(VIA, sys.executable, 60, Path(td), base)
    names = [j["name"] for j in jobs]
    chk("② 五道:doctor · envgov(帶 --base-python)· delta · toolmap(map --png)· boots(--boots-json)· 名字都換成 host:*",
        set(names) <= set(LANES5) and {"host:toolmap", "host:boots"} <= set(names) and len(names) + len(skipped) >= 5
        and all("--base-python" in j["argv"] for j in jobs if j["name"] == "host:envgov")
        and any(j["argv"][-2:] == ["map", "--png"] for j in jobs if j["name"] == "host:toolmap"), (names, skipped))
    seen = []

    class _Stop(Exception):
        pass

    def _fake_popen(cmd, **kw):
        seen.append(list(cmd))
        raise _Stop()
    keep = P2.subprocess.Popen
    P2.subprocess.Popen = _fake_popen
    try:
        P2.via_vcgc(["--set", "host5"])
    except _Stop:
        pass
    finally:
        P2.subprocess.Popen = keep
    chk("③ 一般啟動經 VCGC 重入的是本檔(P2.HERE · BASE.HERE = v0109)· 只認 --set host5",
        P2.HERE == HERE and BASE.HERE == HERE and seen and seen[0][3] == HERE.relative_to(VIA).as_posix()
        and _is_host5(["--set", "host5"]) and _is_host5(["--set=host5"]) and not _is_host5(["--set", "closure"]), seen)
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        repo = t / "repo"
        via = repo / "VeritasIntelligenceAnalytics"
        for _, _, steps, _ in PRIOR.STAGES:
            for d, f, _ in steps:
                (via / d).mkdir(parents=True, exist_ok=True)
                (via / d / ("%s_v0100.py" % f)).write_text("x = 1\n", encoding="utf-8")
        (via / "VIA_Reports" / "fastrun").mkdir(parents=True)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "x"], check=True)

        def ok_runner(argv, **kw):
            assert "VIA_FROM_VCGC" not in kw["env"]
            return subprocess.CompletedProcess(argv, 0, "[計] ok\n", "")
        bj = t / "o" / "HOST5_boots.json"
        bj.parent.mkdir()
        rc_b = boots_to_json(bj, 30, via, ok_runner)
        stages = json.loads(bj.read_text(encoding="utf-8"))["stages"]
        chk("④ boots 道:8 段逐段單獨啟動寫 JSON(6 綠 · VAP / VQG 灰)· 檔案是相對路徑 · 不寫備份",
            len(stages) == 8 and sum(s["lamp"] == "GREEN" for s in stages) == 6 and sum(s["lamp"] == "GRAY" for s in stages) == 2
            and all(not f.startswith("/") for s in stages for f in s["files"]) and rc_b == 0, [s["lamp"] for s in stages])

        def fake_parallel(lamps):
            def run(jobs, out, cap, say):
                return [{"name": n, "lamp": lamps.get(n, "GREEN"), "rc": 0 if lamps.get(n, "GREEN") == "GREEN" else 1,
                         "secs": 1.0, "log": "", "line": n} for n in LANES5]
            return run
        orig_line = BASE.line_of
        BASE.line_of = lambda r: "%s %s" % (r["name"], r["lamp"])
        try:
            said = []
            kw = dict(via=via, repo=repo, say=said.append, jobs=[{"name": n} for n in LANES5])
            rc_g = host5(30, out=bj.parent, root=t / "bk", parallel=fake_parallel({}), **kw)
            txt = (via / "VIA_Reports" / "fastrun" / "HOST5_latest.txt").read_text(encoding="utf-8")
            zips = sorted(p.parent.name for p in (t / "bk").rglob("*.zip"))
            rc_r = host5(30, out=bj.parent, root=t / "bk2", parallel=fake_parallel({"host:envgov": "RED"}), **kw)
            txt_r = (via / "VIA_Reports" / "fastrun" / "HOST5_latest.txt").read_text(encoding="utf-8")
        finally:
            BASE.line_of = orig_line
        chk("⑤ 環境閘開(doctor · envgov 綠)→ 6 個綠段逐段備份(倉外 zip + sha256)· 灰段不備份",
            len(zips) == 6 and "備份閘 · 開" in txt and "已備份 6 段" in txt and rc_g in (0, 2), (zips, txt[-400:]))
        chk("⑥ envgov 紅 → Fail-Closed:一份都不備份 · 總燈紅 · NEXT 叫人先審計畫不 apply",
            rc_r == 1 and not (t / "bk2").exists() and "備份閘 · 關" in txt_r and "先不要 apply" in txt_r, txt_r[-300:])
    e2 = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1")
    e2.pop("VIA_NET_CONSENT", None)
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=e2, timeout=1500)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑦ 直接前版 v0108 自測 rc 0 · 第 3 行標記 · 語法樹真匯入加速器 · 本檔不出網",
        r.returncode == 0 and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names), r.stdout[-300:])
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
