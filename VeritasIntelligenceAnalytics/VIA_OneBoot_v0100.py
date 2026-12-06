#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_OneBoot v0100 — Invoke-VIA-One-v0115.ps1 的 Python 本體:找倉 →(all 時)先拉齊 → 交給 VCGC_CommandHub 尾版

操作員 2026-12-02 實錄:Invoke-VIA-One-v0114.ps1 只在自己所在的夾找中樞;倉還停在舊提交(git pull 被本地改過的
VIA_VCGC_FunctionLedger_v0100.jsonl 擋下)時,中樞新版根本不在,PS 也就起不來。找倉與拉齊屬判斷,依「PS 只啟動 PY」
放在這裡,PS 只叫本檔一次。本檔可以跟 PS 一起放在任何資料夾(例如 Downloads),也可以在倉裡。
  ① 找倉(第一個符合就用):$VIA_REPO · 本檔所在夾往上 · 工作目錄往上 · 家目錄下 OneDrive/Documents/movies-dataset ·
     Documents/movies-dataset。認倉 = 有 VeritasIntelligenceAnalytics/supportive modules/registry。找不到 = rc 3,印要設的變數。
  ② 第一個參數是 all:先叫倉內拉齊醫生 CGC_MDL143_MergeMedic 尾版 sync --apply --branch main(stash → 合併 → 帳本聯集 →
     pop;本地帳本行只增不丟)。醫生失敗照實印,不冒充已拉齊;中樞 all 自己會再驗 HEAD 有沒有落後,落後就停。
  ③ 把參數原樣交給倉內 VCGC_CommandHub 尾版(子行程;rc 原樣回傳)。
零網路(本檔不出網;拉齊由 git 做)· 零 TA-Lib · 不設同意閘。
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
    VIA_ACCEL = None  # graceful:放在 Downloads 跑、倉還沒找到時照樣載得起來
# ===== [VIA:ACCEL-BRIDGE:END] =====

import os
import re
import subprocess
import sys
from pathlib import Path

TAG = "VIA_OneBoot v0100"
VIA_DIR = "VeritasIntelligenceAnalytics"
MARK = Path(VIA_DIR) / "supportive modules" / "registry"
HOME_CANDS = (Path("OneDrive") / "Documents" / "movies-dataset", Path("Documents") / "movies-dataset")


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


def _tail(folder: Path, pattern: str):
    c = [p for p in Path(folder).glob(pattern) if _vnum(p) >= 0]
    return max(c, key=_vnum) if c else None


def candidates(here: Path | None = None, cwd: Path | None = None, home: Path | None = None, env: dict | None = None) -> list:
    env = os.environ if env is None else env
    out = []
    if env.get("VIA_REPO"):
        out.append(Path(env["VIA_REPO"]))
    for start in (here or Path(__file__).resolve().parent, cwd or Path.cwd()):
        out.extend([start, *start.parents])
    h = home or Path.home()
    out.extend(h / c for c in HOME_CANDS)
    return out


def find_repo(cands) -> Path | None:
    for c in cands:
        c = Path(c)
        if (c / MARK).is_dir():
            return c
        if c.name == VIA_DIR and (c.parent / MARK).is_dir():
            return c.parent
    return None


def boot(args: list, repo: Path | None = None, run=subprocess.run, py: str | None = None, log=print, cands=None) -> int:
    repo = repo or find_repo(candidates() if cands is None else cands)
    if repo is None:
        log("[one-boot] 找不到倉:先設 $env:VIA_REPO = '<movies-dataset 的路徑>' 再跑(rc 3)")
        return 3
    py = py or os.environ.get("VIA_PY") or sys.executable
    via = repo / VIA_DIR
    if args[:1] == ["all"]:
        medic = _tail(via / "supportive modules" / "registry", "CGC_MDL143_MergeMedic_v*.py")
        if medic is None:
            log("[one-boot] 拉齊醫生不在(CGC_MDL143_MergeMedic_v*.py)· 中樞 all 會照實驗 HEAD")
        else:
            log("[one-boot] ① 拉齊:%s sync --apply --branch main" % medic.name, flush=True)
            rc = run([py, "-X", "utf8", str(medic), "sync", "--apply", "--branch", "main"], cwd=str(repo)).returncode
            if rc != 0:
                log("[one-boot] 拉齊醫生 rc %s(照實;中樞 all 會再驗 HEAD 落後就停)" % rc)
    hub = _tail(via, "VCGC_CommandHub_v*.py")
    if hub is None:
        log("[one-boot] 找不到 VCGC_CommandHub_v*.py:先跑 git -C \"%s\" pull --ff-only origin main(rc 3)" % repo)
        return 3
    return run([py, "-X", "utf8", str(hub), *args], cwd=str(via)).returncode


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--selftest"]:
        return selftest()
    return boot(a)


def selftest() -> int:
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存倉 · 假子行程;零網路)===" % TAG, flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不設同意閘 · 不出網",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+(talib|requests|urllib|httpx)", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body))

    class CP:
        def __init__(self, rc):
            self.returncode = rc

    with tempfile.TemporaryDirectory(prefix="oneboot_") as td:
        t = Path(td)
        repo = t / "OneDrive" / "Documents" / "movies-dataset"
        reg = repo / MARK
        reg.mkdir(parents=True)
        for f in ("CGC_MDL143_MergeMedic_v0104.py", "CGC_MDL143_MergeMedic_v0105.py"):
            (reg / f).write_text("", encoding="utf-8")
        for f in ("VCGC_CommandHub_v0125.py", "VCGC_CommandHub_v0126.py"):
            (repo / VIA_DIR / f).write_text("", encoding="utf-8")
        dl = t / "Downloads"
        dl.mkdir()
        c1 = find_repo(candidates(here=dl, cwd=dl, home=t, env={}))
        c2 = find_repo(candidates(here=dl, cwd=dl, home=t / "nohome", env={"VIA_REPO": str(repo)}))
        c3 = find_repo(candidates(here=repo / VIA_DIR, cwd=dl, home=t / "nohome", env={}))
        c4 = find_repo(candidates(here=dl, cwd=dl, home=t / "nohome", env={}))
        chk("② 找倉:從 Downloads 靠家目錄 OneDrive 路徑 · 靠 VIA_REPO · 從倉內夾往上 · 都沒有 = None",
            c1 == repo and c2 == repo and c3 == repo and c4 is None, (c1, c2, c3, c4))
        calls = []

        def run(cmd, **kw):
            calls.append((cmd, kw))
            return CP(0)
        rc = boot(["all", "--plan"], repo=repo, run=run, py="PY", log=lambda *a, **k: None)
        chk("③ all:先拉齊醫生尾版 sync --apply --branch main(cwd = 倉),再交給中樞尾版 all --plan(cwd = VIA 夾)",
            rc == 0 and len(calls) == 2
            and calls[0][0] == ["PY", "-X", "utf8", str(reg / "CGC_MDL143_MergeMedic_v0105.py"), "sync", "--apply", "--branch", "main"]
            and calls[0][1]["cwd"] == str(repo)
            and calls[1][0] == ["PY", "-X", "utf8", str(repo / VIA_DIR / "VCGC_CommandHub_v0126.py"), "all", "--plan"]
            and calls[1][1]["cwd"] == str(repo / VIA_DIR), calls)
        calls.clear()
        rc = boot(["via-vdf", "health"], repo=repo, run=run, py="PY", log=lambda *a, **k: None)
        chk("④ 其他動詞:不拉齊,參數原樣交給中樞尾版", rc == 0 and len(calls) == 1 and calls[0][0][-2:] == ["via-vdf", "health"], calls)

        def run_rc(cmd, **kw):
            calls.append(cmd)
            return CP(1 if "sync" in cmd else 7)
        calls.clear()
        logs = []
        rc = boot(["all"], repo=repo, run=run_rc, py="PY", log=lambda *a, **k: logs.append(" ".join(map(str, a))))
        chk("⑤ 醫生失敗照實印、仍交給中樞(中樞 all 自己驗落後就停)· 中樞 rc 原樣回傳",
            rc == 7 and len(calls) == 2 and any("rc 1" in l for l in logs), logs)
        (repo / VIA_DIR / "VCGC_CommandHub_v0125.py").unlink()
        (repo / VIA_DIR / "VCGC_CommandHub_v0126.py").unlink()
        rc = boot(["all"], repo=repo, run=run, py="PY", log=lambda *a, **k: None)
        chk("⑥ 中樞不在 → rc 3(印 git pull 那一行)", rc == 3)
        calls.clear()
        rc = boot(["all"], run=run, py="PY", log=lambda *a, **k: None, cands=[t / "x", t / "Downloads"])
        chk("⑦ 倉找不到 → rc 3 · 一個子行程都不起", rc == 3 and not calls)
    n = sum(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
