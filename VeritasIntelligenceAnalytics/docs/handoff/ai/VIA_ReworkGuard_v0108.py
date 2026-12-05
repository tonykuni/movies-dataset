#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_ReworkGuard v0108 — 薄尾(v0107 以前一字不動;已鎖成功,修改開新版):R14「萬用規則冊」接上 VIA_UniversalRuleEngine

操作員 2026-12-05(VCGC-REQ356):萬用規則測試引擎要進 pre-commit 與每次提交的棘輪檢查。
本版在 check(一般 · --hook pre-commit · CI)時跑規則引擎尾版的 run_all:
  規則違反 = R14 紅(擋提交;成功只增不減)· 缺依賴沒跑 = R14 黃 · 目標不在本倉 = 不列 · 引擎不在 / 跑壞 = 一條灰。
找引擎的順序:本檔同一夾 → 被檢查的倉 VeritasIntelligenceAnalytics/docs/handoff/ai(CI 暫存夾只帶本家族)。
其餘全照 v0107(含 R13 連動守門)。用法同 v0107:check [--fetch-prs] [--hook] | report | causes | hook install|status | --selftest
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
import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path

VERSION = "v" + Path(__file__).stem.rsplit("_v", 1)[-1]
HERE = Path(__file__).resolve()
STEM = "VIA_ReworkGuard"
TAG = STEM + " " + VERSION
RE_STEM = "VIA_UniversalRuleEngine"
RE_REL = "VeritasIntelligenceAnalytics/docs/handoff/ai"
RB_STEM = "VIA_UniversalTestRules"
R14_CAUSE = {"code": "R14", "name": "萬用規則冊的規則被違反(資料契約 · 公式不變量 · 模糊測試 · AST 守門)", "lessons": ["(2026-12-05 VCGC-REQ356)"],
             "kw": ["規則冊", "不變量", "契約", "反面案例", "模糊測試"], "detector": "R14(VIA_UniversalRuleEngine 尾版 run_all)",
             "fix": "照違反行修程式或資料;規則本身要改就出規則冊新版號(前版一字不動);缺依賴的黃照環境規範經 via-install 補。",
             "cmd": "python \"VeritasIntelligenceAnalytics/docs/handoff/ai/" + RE_STEM + "_v0100.py\" run"}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + HERE.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
BASE = PRIOR.BASE
VIA = BASE.VIA
HOOK_ENV = PRIOR.HOOK_ENV
_PRIOR_RUN_CHECK = PRIOR.run_check


def __getattr__(name):
    return getattr(PRIOR, name)


def find_rule_engine(repo) -> Path | None:
    """規則引擎尾版:只找本檔同一夾(倉內 = docs/handoff/ai;CI = base 拷貝夾)。

    不退回被檢查的倉:CI 的守門只跑 base 上的程式,PR 帶的引擎不載(Codex P1 on #885)。"""
    hits = [p for p in HERE.parent.glob(RE_STEM + "_v*.py") if _vnum(p) >= 0]
    return max(hits, key=_vnum) if hits else None


def _outside(repo) -> bool:
    """守門檔不在被檢查的倉裡 = CI base 拷貝模式(只讀 PR,不執行 PR 程式)。"""
    try:
        HERE.relative_to(Path(repo).resolve())
        return False
    except ValueError:
        return True


def _book_beside() -> Path | None:
    """CI 模式的規則冊:workflow 從 base 拷到本檔同一夾(PR 改的冊不算)。"""
    hits = sorted(HERE.parent.glob(RB_STEM + "_v[0-9][0-9][0-9][0-9].json"))
    return hits[-1] if hits else None


def d_rules(repo) -> list:
    """R14:規則違反 → 紅一條一規則;缺依賴(含引擎缺件)→ 黃;引擎 / 冊不在或跑壞 → 一條灰。"""
    p = find_rule_engine(repo)
    if p is None:
        return [("GRAY", "R14", "萬用規則引擎 `%s` 不在守門同一夾(%s)→ 未跑" % (RE_STEM, HERE.parent.name))]
    ci = _outside(repo)
    try:
        eng = PRIOR._load(p)
    except ImportError as e:
        return [("YELLOW", "R14", "萬用規則引擎 `%s` 缺依賴沒跑(SKIP 不是綠):%s" % (p.name, str(e)[:160]))]
    except Exception as e:  # noqa: BLE001 — 守門不因輔助偵測壞掉而倒,照實記灰
        return [("GRAY", "R14", "萬用規則引擎 `%s` 載入壞:%s" % (p.name, str(e)[:160]))]
    try:
        if ci:
            book = _book_beside()
            if book is None:
                return [("GRAY", "R14", "CI:base 上沒有規則冊 `%s_v*.json`(拷貝夾沒有)→ 未跑" % RB_STEM)]
            res = eng.run_all(Path(repo), book, allow_repo_import=False)
        else:
            res = eng.run_all(Path(repo))
    except Exception as e:  # noqa: BLE001
        return [("GRAY", "R14", "萬用規則引擎 `%s` 跑壞:%s" % (p.name, str(e)[:160]))]
    if res.get("why"):
        return [("RED", "R14", "萬用規則:%s" % res["why"])]
    out = []
    for r in res.get("rules") or []:
        if r.get("lamp") == "RED":
            out.append(("RED", "R14", "規則 `%s` 違反 %d 項:%s" % (r["rule_id"], len(r["violations"]), " | ".join(r["violations"][:3])[:300])))
        elif r.get("lamp") == "YELLOW":
            out.append(("YELLOW", "R14", "規則 `%s` 沒跑完:%s" % (r["rule_id"], r.get("note") or "")))
    return out


def run_check(repo, base="origin/main", head="HEAD", fetch=False, open_prs=None) -> dict:
    r = _PRIOR_RUN_CHECK(repo, base, head, fetch, open_prs)
    r["findings"] += [{"lamp": a, "cause": b, "what": c} for a, b, c in d_rules(repo)]
    r["lamp"] = max((f["lamp"] for f in r["findings"] if f["lamp"] != "GRAY"), key=lambda x: BASE.ORDER[x], default="GREEN")
    r["tool"] = TAG
    return r


def _install():
    PRIOR._install()
    BASE.run_check = run_check
    BASE.TAG = TAG
    if not any(c.get("code") == "R14" for c in BASE.CAUSES):
        BASE.CAUSES.append(dict(R14_CAUSE))
    for c in BASE.CAUSES:
        c["cmd"] = c["cmd"].replace(PRIOR_PATH.name, HERE.name)


def _uninstall():
    PRIOR._install()
    BASE.CAUSES[:] = [c for c in BASE.CAUSES if c.get("code") != "R14"]
    for c in BASE.CAUSES:
        c["cmd"] = c["cmd"].replace(HERE.name, PRIOR_PATH.name)


_install()


def selftest() -> int:
    import contextlib
    import io
    import shutil
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)

    buf = io.StringIO()
    _uninstall()
    try:
        with contextlib.redirect_stdout(buf):
            rc0 = PRIOR.selftest()                        # 裁定甲:直接前版照它自己的判法跑
    finally:
        _install()
    print(f"=== {TAG} · 薄尾自測(R14 萬用規則;暫存倉 · 零網路)===", flush=True)
    chk("⓪ 前版 %s 自測照過" % PRIOR_PATH.name, rc0 == 0, buf.getvalue()[-300:])
    acc_file = next((q / "supportive modules" / "VIA_SuperAccel_Module.py" for q in HERE.parents
                     if (q / "supportive modules" / "VIA_SuperAccel_Module.py").exists()), None)
    if acc_file is None:
        print("  [GRAY] ① 加速器橋:這棵樹上沒有 VIA_SuperAccel_Module.py(CI 暫存夾)→ 載入檢查未跑", flush=True)
    else:
        chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None, str(acc_file))
    td = Path(tempfile.mkdtemp(prefix="via_rework108_"))
    real_find = globals()["find_rule_engine"]
    try:
        fake = td / RE_REL / (RE_STEM + "_v0100.py")
        fake.parent.mkdir(parents=True)

        tbook = td / (RB_STEM + "_v0100.json")
        tbook.write_text("{}", encoding="utf-8")
        real_book = globals()["_book_beside"]

        def with_fake(body, book=tbook):
            fake.write_text(body, encoding="utf-8")
            globals()["find_rule_engine"] = lambda repo: fake
            globals()["_book_beside"] = lambda: book
            try:
                return d_rules(td)
            finally:
                globals()["find_rule_engine"] = real_find
                globals()["_book_beside"] = real_book

        got = with_fake("def run_all(root, *a, **k):\n    return {'rules': [{'rule_id': 'A', 'lamp': 'RED', 'violations': ['v1', 'v2']},"
                        " {'rule_id': 'B', 'lamp': 'YELLOW', 'violations': [], 'note': 'no hypothesis'},"
                        " {'rule_id': 'C', 'lamp': 'GRAY', 'violations': [], 'note': 'not here'},"
                        " {'rule_id': 'D', 'lamp': 'GREEN', 'violations': []}]}\n")
        chk("② 規則紅 → R14 紅(擋提交)· 黃 → R14 黃 · 灰與綠不列",
            [x[:2] for x in got] == [("RED", "R14"), ("YELLOW", "R14")] and "v1 | v2" in got[0][2] and "no hypothesis" in got[1][2], got)
        miss = with_fake("def run_all(root, *a, **k):\n    return {'rules': [], 'why': 'book missing'}\n")
        chk("③ 規則冊不在 → R14 紅(fail closed)", miss == [("RED", "R14", "萬用規則:book missing")], miss)
        boom = with_fake("def run_all(root, *a, **k):\n    raise RuntimeError('boom')\n")
        chk("④ 引擎跑壞 → 一條灰,不倒", len(boom) == 1 and boom[0][0] == "GRAY" and "boom" in boom[0][2], boom)
        globals()["find_rule_engine"] = lambda repo: None
        try:
            none = d_rules(td)
        finally:
            globals()["find_rule_engine"] = real_find
        chk("⑤ 引擎不在 → 一條灰(未跑)", len(none) == 1 and none[0][0] == "GRAY" and "不在" in none[0][2], none)
        (td / RE_REL / (RE_STEM + "_v9999.py")).write_text("x = 1\n", encoding="utf-8")
        found = real_find(td)
        chk("⑤b 引擎只取守門同一夾,不退回被檢查的倉(PR 帶的引擎不載)", found is None or found.parent == HERE.parent, found)
        ci = with_fake("def run_all(root, book=None, allow_repo_import=True):\n    return {'rules': [{'rule_id': 'K', 'lamp': 'YELLOW',"
                       " 'violations': [], 'note': '%s|%s' % (getattr(book, 'name', book), allow_repo_import)}]}\n")
        chk("⑤c CI 模式(守門不在被檢查的倉):用 base 拷來的規則冊 · 不執行倉內程式", len(ci) == 1 and "%s|False" % tbook.name in ci[0][2], ci)
        dep = with_fake("import no_such_dependency_for_r14\n")
        chk("⑤d 引擎缺依賴(例 pydantic)→ R14 黃(SKIP 不是綠,算進總燈)", len(dep) == 1 and dep[0][0] == "YELLOW" and "缺依賴" in dep[0][2], dep)
        nob = with_fake("def run_all(root, *a, **k):\n    return {'rules': []}\n", book=None)
        chk("⑤e CI 模式 base 上沒有規則冊 → 一條灰(未跑)", len(nob) == 1 and nob[0][0] == "GRAY" and "規則冊" in nob[0][2], nob)
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
        real = find_rule_engine(Path(top) if top else td)
        if real is None:
            print("  [GRAY] ⑥ 守門同一夾沒有規則引擎(CI 的 base 還沒有它)→ 找真檔未跑", flush=True)
        else:
            chk("⑥ 真的規則引擎找得到(守門同一夾)", real is not None and real.name.startswith(RE_STEM), real)
            if real is not None and top:
                live = d_rules(Path(top))
                chk("⑦ 本倉規則冊現況沒有 R14 紅", not any(x[0] == "RED" for x in live), live)
    finally:
        globals()["find_rule_engine"] = real_find
        shutil.rmtree(td, ignore_errors=True)
    chk("⑧ main 走本版 run_check(v0100 模組全域已換上)· 根因表多 R14", BASE.run_check is run_check and BASE.TAG == TAG
        and sum(1 for c in BASE.CAUSES if c.get("code") == "R14") == 1)
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    chk("⑨ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in pub), f"{len(pub)} 支")
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    bad = [n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("eval", "exec")]
    chk("⑩ 本版沒有 eval / exec;第 3 行是加速器橋標記", not bad and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]", bad)
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["hook"]:
        return PRIOR.hook(a[1] if len(a) > 1 else "status", a[a.index("--repo") + 1] if "--repo" in a else None)
    if "--hook" in a:
        a.remove("--hook")
        os.environ[HOOK_ENV] = "1"
    _install()
    return BASE.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
