#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_ReworkGuard v0107 — 薄尾(v0106 以前一字不動;已鎖成功,修改開新版):R13「冊與相依沒跟著改」接上 VIA_ChangeSync

操作員 2026-11-28:新功能 / 改動常常沒有隨之更新啟動指令、清點清單、註冊清單,造成進度 · 邏輯 · 記憶丟失。
VIA_ChangeSync 照連動冊 VIA_ChangeLinkage_SSOT 查「這一輪的改動,哪幾本冊必須跟著改」;本版讓重工守門
在 check(一般 · --hook pre-commit · CI)時順手跑它,缺的那幾項當 R13 列出(最高黃,不擋別線的 PR)。
找 ChangeSync 的順序:本檔同一夾 → 被檢查的倉 VeritasIntelligenceAnalytics/docs/handoff/ai(CI 暫存夾只帶本家族)。
找不到 / 跑壞 = 一條灰,不影響其餘偵測。其餘全照 v0106。
用法同 v0106:python VIA_ReworkGuard_v0107.py check [--fetch-prs] [--hook] | report | causes | hook install|status | --selftest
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
CS_STEM = "VIA_ChangeSync"
CS_REL = "VeritasIntelligenceAnalytics/docs/handoff/ai"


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


def find_changesync(repo) -> Path | None:
    """ChangeSync 尾版:本檔同一夾優先,再找被檢查的倉。"""
    for d in (HERE.parent, Path(repo) / CS_REL):
        hits = [p for p in d.glob(CS_STEM + "_v*.py") if _vnum(p) >= 0]
        if hits:
            return max(hits, key=_vnum)
    return None


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem + "_for_" + HERE.stem, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def d_linkage(repo, base) -> list:
    """R13:連動冊上的必跟項沒跟上 → 每項一條黃;ChangeSync 不在 / 跑壞 → 一條灰。"""
    p = find_changesync(repo)
    if p is None:
        return [("GRAY", "R13", "連動守門 `%s` 不在(本夾與 %s 都沒有)→ 未跑" % (CS_STEM, CS_REL))]
    try:
        cs = _load(p)
        via = Path(repo) / "VeritasIntelligenceAnalytics"
        r = cs.run_check(via if via.is_dir() else Path(repo), base, PRIOR.hook_mode())
    except Exception as e:  # noqa: BLE001 — 守門不因輔助偵測壞掉而倒,照實記灰
        return [("GRAY", "R13", "連動守門 `%s` 跑壞:%s" % (p.name, str(e)[:160]))]
    out = []
    for f in r.get("findings") or []:
        if f.get("lamp") in ("YELLOW", "RED"):
            out.append(("YELLOW", "R13", "連動沒跟上:%s · `%s` · %s → %s" % (f.get("need"), f.get("target"), f.get("why"), f.get("fix"))))
    return out


def run_check(repo, base="origin/main", head="HEAD", fetch=False, open_prs=None) -> dict:
    r = _PRIOR_RUN_CHECK(repo, base, head, fetch, open_prs)
    r["findings"] += [{"lamp": a, "cause": b, "what": c} for a, b, c in d_linkage(repo, base)]
    r["lamp"] = max((f["lamp"] for f in r["findings"] if f["lamp"] != "GRAY"), key=lambda x: BASE.ORDER[x], default="GREEN")
    r["tool"] = TAG
    return r


def _install():
    PRIOR._install()
    BASE.run_check = run_check
    BASE.TAG = TAG
    for c in BASE.CAUSES:
        c["cmd"] = c["cmd"].replace(PRIOR_PATH.name, HERE.name)


def _uninstall():
    PRIOR._install()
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
    print(f"=== {TAG} · 薄尾自測(R13 連動守門;暫存倉 · 零網路)===", flush=True)
    chk("⓪ 前版 %s 自測照過" % PRIOR_PATH.name, rc0 == 0, buf.getvalue()[-300:])
    acc_file = next((q / "supportive modules" / "VIA_SuperAccel_Module.py" for q in HERE.parents
                     if (q / "supportive modules" / "VIA_SuperAccel_Module.py").exists()), None)
    if acc_file is None:
        print("  [GRAY] ① 加速器橋:這棵樹上沒有 VIA_SuperAccel_Module.py(CI 暫存夾)→ 載入檢查未跑", flush=True)
    else:
        chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None, str(acc_file))
    td = Path(tempfile.mkdtemp(prefix="via_rework107_"))
    try:
        # ② 假 ChangeSync:回一黃一資訊 → 只收黃,當 R13 黃
        fake = td / CS_REL / (CS_STEM + "_v0100.py")
        fake.parent.mkdir(parents=True)
        fake.write_text("def run_check(via, base, hook):\n    return {'findings': [{'lamp': 'YELLOW', 'need': 'number', 'target': 'a.py', 'why': 'w', 'fix': 'f'},"
                        " {'lamp': 'INFO', 'need': 'lock', 'target': 'a.py', 'why': 'w', 'fix': 'f'}]}\n", encoding="utf-8")
        real_find = globals()["find_changesync"]
        globals()["find_changesync"] = lambda repo: fake
        try:
            got = d_linkage(td, "origin/main")
        finally:
            globals()["find_changesync"] = real_find
        chk("② ChangeSync 的黃 → R13 黃一條;資訊不收", got == [("YELLOW", "R13", "連動沒跟上:number · `a.py` · w → f")], got)
        fake.write_text("def run_check(via, base, hook):\n    raise RuntimeError('boom')\n", encoding="utf-8")
        real_find = globals()["find_changesync"]
        globals()["find_changesync"] = lambda repo: fake
        try:
            boom = d_linkage(td, "origin/main")
        finally:
            globals()["find_changesync"] = real_find
        chk("③ ChangeSync 跑壞 → 一條灰,不倒", len(boom) == 1 and boom[0][0] == "GRAY" and "boom" in boom[0][2], boom)
        globals()["find_changesync"] = lambda repo: None
        try:
            none = d_linkage(td, "origin/main")
        finally:
            globals()["find_changesync"] = real_find
        chk("④ ChangeSync 不在 → 一條灰(未跑)", len(none) == 1 and none[0][0] == "GRAY" and "不在" in none[0][2], none)
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip()
        real = find_changesync(Path(top) if top else td)
        no_repo = not top or not (Path(top) / CS_REL).is_dir()
        if real is None and no_repo:
            print("  [GRAY] ⑤ 這裡看不到倉的 docs/handoff/ai(暫存夾)→ 找真檔未跑", flush=True)
        else:
            chk("⑤ 真的 ChangeSync 找得到(本夾或倉)", real is not None and real.name.startswith(CS_STEM), real)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    chk("⑥ main 走本版 run_check(v0100 模組全域已換上)", BASE.run_check is run_check and BASE.TAG == TAG)
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    chk("⑦ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in pub), f"{len(pub)} 支")
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    bad = [n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("eval", "exec")]
    chk("⑧ 本版沒有 eval / exec;第 3 行是加速器橋標記", not bad and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]", bad)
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
