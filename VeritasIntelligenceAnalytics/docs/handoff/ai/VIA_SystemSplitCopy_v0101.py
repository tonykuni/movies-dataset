#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_SystemSplitCopy v0101 — v0100 薄尾(v0100 一字不動):--only 只複製點名的夾 · --wip 連進行中的改動一起帶。

操作員 2026-12-07:「先把目前成功的 VCGC 放到 …\\VeritasIntelligenceAnalytics\\01_VCGC」
「再把目前仍在進行的 VRN 放入 …\\VeritasIntelligenceAnalytics\\03_VRN」。
v0100 一次搬全部六個夾,沒有只搬一家的開關;本版加兩個開關,分類 · 尾版 · 雜湊 · 原子換檔 · 清單全部照 v0100:
  --only 01_VCGC,03_VRN   只複製這幾個目標夾;其餘列成「略過:不在 --only」(不寫、不記成本工具的檔)。
  --wip 03_VRN            這幾個夾連「工作樹改過沒提交」與「沒追蹤的新檔」一起帶(v0100 一律略過);
                          清單每列記 wip=true;__pycache__ / .pyc / 暫存檔不帶。沒點名的夾照 v0100 只帶已提交的完成品。
不給 --only = 跟 v0100 一樣全部六夾。目標在倉裡面 = 拒絕、零寫入;--only / --wip 寫了不存在的夾 = rc 2、零寫入。
零網路 · 不刪任何檔 · 不碰 via_database。

用法:python VIA_SystemSplitCopy_v0101.py plan|apply [--only 夾,夾] [--wip 夾,夾] [--dest <夾>] [--json] [--rows]
      python VIA_SystemSplitCopy_v0101.py --selftest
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

import argparse
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0101"
TAG = f"[VIA_SystemSplitCopy {VERSION}]"
_ME = int(VERSION[1:])
PRIOR_PATH = max((p for p in Path(__file__).parent.glob("VIA_SystemSplitCopy_v[0-9][0-9][0-9][0-9].py")
                  if int(p.stem[-4:]) < _ME), key=lambda p: int(p.stem[-4:]))   # 比自己小的最大版(換版不斷)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(PRIOR)
PRIOR.TAG = TAG                      # 前版的報表 / 自測標頭印本版名(只改行程內的副本,前版檔不動)
VIA, TARGETS = PRIOR.VIA, PRIOR.TARGETS
# 前版公開名稱照轉(TAILAPI:尾版不少名稱)
MANIFEST_REL, REPORTS, VER_RX, SHA_RX = PRIOR.MANIFEST_REL, PRIOR.REPORTS, PRIOR.VER_RX, PRIOR.SHA_RX
classify, family_key, pick_tails, find_repo = PRIOR.classify, PRIOR.family_key, PRIOR.pick_tails, PRIOR.find_repo
git, sha256, default_dest, summarize = PRIOR.git, PRIOR.sha256, PRIOR.default_dest, PRIOR.summarize
apply_plan, report = PRIOR.apply_plan, PRIOR.report


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)
SKIP_ONLY = "不在 --only(本輪沒點名這個夾)"
WIP_WHY = "進行中:工作樹改過或沒追蹤(--wip)"
WIP_RETIRED = "進行中但非尾版 / _superseded 退役 → 不帶(--wip 只帶尾版)"
JUNK_PARTS = ("__pycache__", ".pytest_cache", ".ipynb_checkpoints")
JUNK_SUFFIX = (".pyc", ".pyo", ".tmp", ".bak", ".swp")


def parse_targets(text: str | None) -> tuple[str, ...] | None:
    """'01_VCGC,03_VRN' → ('01_VCGC', '03_VRN');空 = None;有不認得的夾 → ValueError。"""
    if not text:
        return None
    got = tuple(t.strip() for t in text.split(",") if t.strip())
    bad = [t for t in got if t not in TARGETS]
    if bad:
        raise ValueError(f"不認得的夾 {bad}(只收 {', '.join(TARGETS)})")
    return got


def _junk(rel: str) -> bool:
    parts = rel.split("/")
    return any(p in JUNK_PARTS for p in parts) or rel.endswith(JUNK_SUFFIX)


def _state(row: dict, via: Path, dest: Path, prior: dict) -> dict:
    """照 v0100 build_plan 的判法給一列定 COPY / SAME / CONFLICT / SKIP(來源不在)。"""
    src, d = via / row["src"], dest / row["target"] / row["src"]
    row["dest"] = (Path(row["target"]) / row["src"]).as_posix()
    if not src.is_file():
        return row | {"state": "SKIP", "why": "倉內沒有實體檔(稀疏 / LFS)"}
    row["bytes"] = src.stat().st_size
    if d.is_file():
        s, ds = PRIOR.sha256(src), PRIOR.sha256(d)
        row["sha256"] = s
        if ds == s:
            return row | {"state": "SAME", "owned": row["dest"] in prior}
        if prior.get(row["dest"]) == ds:
            return row | {"state": "COPY", "owned": True}
        return row | {"state": "CONFLICT", "why": "目標已有不同內容,且不是本工具寫的 → 不覆寫"}
    return row | {"state": "COPY", "owned": True}


def build_plan(repo: Path, dest: Path, only=None, wip=None, reports: bool = True, archive: bool = True) -> dict:
    only = tuple(only) if only else TARGETS
    wip = tuple(wip or ())
    plan = PRIOR.build_plan(repo, dest, reports and "VIA_Reports" in only, archive and "_archive" in only)
    prior_rows = plan.get("prior_rows", [])
    prior = {r["dest"]: r["sha256"] for r in prior_rows}
    via = repo / VIA
    seen = {r["src"] for r in plan["rows"]}
    untracked = []
    if wip:
        out = PRIOR.git(repo, "ls-files", "-z", "--others", "--exclude-standard", "--", VIA)
        for l in sorted(x for x in out.split("\0") if x.startswith(VIA + "/")):
            rel = l[len(VIA) + 1:]
            if rel in seen or _junk(rel):
                continue
            t, _why = PRIOR.classify(rel)
            if t in wip and t in only and (reports or t != "VIA_Reports"):    # --no-reports 也擋沒追蹤的報表
                untracked.append((rel, t))
    # 尾版照前版的判法,但連本輪要帶的沒追蹤檔一起算;報表不分版本
    scope = [x for x in seen if PRIOR.classify(x)[0] not in (None, "VIA_Reports")] + [u for u, t in untracked if t != "VIA_Reports"]
    tails = PRIOR.pick_tails(scope) if wip else {}

    def _wip_row(src, t):
        if t != "VIA_Reports" and (not tails.get(src, True) or "/_superseded/" in "/" + src):
            return {"src": src, "target": t, "state": "SKIP", "why": WIP_RETIRED}     # 非尾版 / 退役不帶進現役夾
        return _state({"src": src, "target": t, "why": WIP_WHY, "wip": True}, via, dest, prior)

    rows = []
    for r in plan["rows"]:
        if wip and r["state"] != "SKIP" and r.get("target") in wip and r["target"] != "VIA_Reports" and not tails.get(r["src"], True):
            t = r["target"]                                  # 已提交的尾版被進行中的新版蓋過 → 照前版非尾版的判法
            if archive and "_archive" in only:
                r = _state({"src": r["src"], "target": "_archive", "why": "非尾版(進行中新版蓋過)→ _archive(原屬 " + t + ")"},
                           via, dest, prior)
            else:
                r = {"src": r["src"], "target": t, "state": "SKIP", "why": "非尾版(進行中新版蓋過;_archive 沒點名)"}
        if r["state"] != "SKIP" and r.get("target") not in only:
            r = {"src": r["src"], "target": r.get("target"), "state": "SKIP", "why": SKIP_ONLY}   # 不留 dest/owned/sha:不記成本工具的檔
        elif wip and r["state"] == "SKIP" and r["why"].startswith("工作樹改過") and r.get("target") in wip and r.get("target") in only:
            r = _wip_row(r["src"], r["target"])
        rows.append(r)
    rows += [_wip_row(u, t) for u, t in untracked]
    out = PRIOR.summarize(repo, dest, rows)
    out.update(tool=Path(__file__).stem, only=list(only), wip=list(wip), prior_rows=prior_rows)
    return out


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    ap = argparse.ArgumentParser(prog=Path(__file__).name)
    ap.add_argument("verb", choices=["plan", "apply"])
    ap.add_argument("--only", default=None, help="只複製這幾個夾(逗號分隔):" + ",".join(TARGETS))
    ap.add_argument("--wip", default=None, help="這幾個夾連進行中(未提交 / 沒追蹤)的檔一起帶")
    ap.add_argument("--dest", default=None)
    ap.add_argument("--no-reports", action="store_true")
    ap.add_argument("--no-archive", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--rows", action="store_true")
    o = ap.parse_args(a)
    try:
        only, wip = parse_targets(o.only), parse_targets(o.wip)
    except ValueError as e:
        print(f"{TAG} [RED] {e} → 拒絕,零寫入")
        return 2
    repo = PRIOR.find_repo(Path(__file__).resolve().parent)
    dest = Path(o.dest).expanduser().resolve() if o.dest else PRIOR.default_dest()
    if dest.is_relative_to(repo):
        print(f"{TAG} [RED] 目標在倉裡面({dest})→ 拒絕,零寫入")
        return 2
    plan = build_plan(repo, dest, only, wip, not o.no_reports, not o.no_archive)
    if o.verb == "apply":
        keep = {k: plan[k] for k in ("tool", "only", "wip")}
        plan = PRIOR.apply_plan(plan, dest, repo / VIA) | keep
    print(f"{TAG} 範圍 --only {','.join(plan['only'])}" + (f" · --wip {','.join(plan['wip'])}" if plan["wip"] else "")
          + f" · 加速器 {'載到' if VIA_ACCEL is not None else '沒載到(假加速 = 黃)'}")
    if o.rows:
        for r in plan["rows"]:
            print(f"{r['state']}\t{r.get('target') or '-'}\t{r['src']}\t{r['why']}")
    if o.json:
        print(json.dumps({k: v for k, v in plan.items() if k not in ("rows", "prior_rows")}, ensure_ascii=False, indent=1))
        return 1 if plan["counts"].get("FAILED") else 0
    return PRIOR.report(plan, o.verb == "apply")


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    print(f"=== {TAG} 自測(前版 v0100 自測照跑)===")
    prior_rc = PRIOR.selftest()
    chk("⓪ 前版 v0100 自測全過", prior_rc == 0, f"rc {prior_rc}")
    chk("⑦ 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    try:
        parse_targets("01_VCGC,99_X")
        bad_rejected = False
    except ValueError:
        bad_rejected = True
    chk("⑧ --only / --wip 只收六個夾名,其他拒絕", bad_rejected and parse_targets("01_VCGC, 03_VRN") == ("01_VCGC", "03_VRN")
        and parse_targets("") is None)
    with tempfile.TemporaryDirectory() as td:
        repo, dest = Path(td) / "repo", Path(td) / "dest"
        via = repo / VIA
        files = {"supportive modules/registry/CGC_X_v0100.py": "c", "supportive modules/registry/CGC_X_v0101.py": "c2",
                 "functional modules/VRN/R_v0100.py": "r", "functional modules/VRN/W.py": "w0",
                 "functional modules/VDF/D.py": "d", "supportive modules/registry/CGC_Y.py": "y0",
                 "functional modules/VRN/T_v0100.py": "t0", "functional modules/VRN/T_v0101.py": "t1",
                 "functional modules/VRN/_superseded/Old.py": "o"}
        for k, v in files.items():
            (via / k).parent.mkdir(parents=True, exist_ok=True)
            (via / k).write_text(v, encoding="utf-8")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        for c in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "x"]):
            subprocess.run(["git", "-C", str(repo), *c], check=True, env=env, capture_output=True)
        (via / "functional modules/VRN/W.py").write_text("w1-進行中", encoding="utf-8")          # VRN 改過沒提交
        (via / "functional modules/VRN/R_v0101.py").write_text("r-new", encoding="utf-8")       # VRN 沒追蹤新檔
        (via / "functional modules/VRN/__pycache__").mkdir()
        (via / "functional modules/VRN/__pycache__/R.cpython-313.pyc").write_bytes(b"x")
        (via / "supportive modules/registry/CGC_Y.py").write_text("y1-進行中", encoding="utf-8")  # VCGC 改過沒提交
        (via / "functional modules/VRN/T_v0100.py").write_text("t0-改", encoding="utf-8")       # 非尾版改過 → 不帶
        (via / "functional modules/VRN/_superseded/Old.py").write_text("o-改", encoding="utf-8")  # 退役改過 → 不帶
        (via / "VIA_Reports").mkdir()
        (via / "VIA_Reports/new.json").write_text("{}", encoding="utf-8")                   # 沒追蹤報表
        p = build_plan(repo, dest, ("01_VCGC", "03_VRN"), ("03_VRN",))
        st = {r["src"]: (r["state"], r.get("target")) for r in p["rows"]}
        st1 = {r["src"]: r["state"] for r in build_plan(repo, dest, ("01_VCGC",), ("03_VRN",))["rows"]}   # --wip 點名但 --only 沒點名 → 不帶
        chk("⑨ --only:只排 01_VCGC / 03_VRN;VDF 列成略過、不留 dest;--wip 夾不在 --only 也不帶",
            st.get("functional modules/VDF/D.py") == ("SKIP", "02_VDF")
            and st1.get("functional modules/VRN/W.py") == "SKIP" and "functional modules/VRN/R_v0101.py" not in st1
            and not any(r.get("dest") for r in p["rows"] if r["src"] == "functional modules/VDF/D.py")
            and set(p["per_target"]) == {"01_VCGC", "03_VRN"}, p["per_target"])
        chk("⑩ VCGC 只帶已提交的尾版;改過沒提交的照 v0100 略過;非尾版不進 _archive(沒點名)",
            st.get("supportive modules/registry/CGC_X_v0101.py") == ("COPY", "01_VCGC")
            and st.get("supportive modules/registry/CGC_X_v0100.py", ("SKIP",))[0] == "SKIP"
            and st.get("supportive modules/registry/CGC_Y.py", ("",))[0] == "SKIP")
        st4 = {r["src"]: r["state"] for r in build_plan(repo, dest, ("VIA_Reports",), ("VIA_Reports",), reports=False)["rows"]}
        chk("⑪ --wip 03_VRN:改過沒提交 + 沒追蹤新檔都帶,.pyc 不帶;非尾版 / _superseded 不帶;--no-reports 不帶沒追蹤報表",
            st.get("functional modules/VRN/W.py") == ("COPY", "03_VRN")
            and st.get("functional modules/VRN/T_v0100.py") == ("SKIP", "03_VRN")
            and st.get("functional modules/VRN/T_v0101.py") == ("COPY", "03_VRN")
            and st.get("functional modules/VRN/R_v0100.py") == ("SKIP", "03_VRN")     # 已提交前版被沒追蹤的 R_v0101 蓋過
            and st.get("functional modules/VRN/_superseded/Old.py", ("",))[0] == "SKIP"
            and st4.get("VIA_Reports/new.json") is None
            and st.get("functional modules/VRN/R_v0101.py") == ("COPY", "03_VRN")
            and not any("__pycache__" in s for s in st), {k: v for k, v in st.items() if "VRN" in k})
        p = PRIOR.apply_plan(p, dest, via)
        man = json.loads((dest / PRIOR.MANIFEST_REL).read_text(encoding="utf-8"))
        chk("⑫ apply:只寫兩個夾;WIP 內容是工作樹那份;清單 wip 列有記",
            (dest / "03_VRN/functional modules/VRN/W.py").read_text(encoding="utf-8") == "w1-進行中"
            and (dest / "01_VCGC/supportive modules/registry/CGC_X_v0101.py").is_file()
            and not (dest / "02_VDF").exists() and not (dest / "_archive").exists()
            and any(r.get("wip") for r in man["rows"]), p["counts"])
        p2 = build_plan(repo, dest, ("01_VCGC", "03_VRN"), ("03_VRN",))
        chk("⑬ 重跑同內容 = 全部略過不重寫(冪等)", p2["counts"].get("COPY", 0) == 0 and p2["counts"].get("SAME", 0) >= 4,
            p2["counts"])
        rc = main(["plan", "--only", "01_VCGC,XX"])
        chk("⑭ --only 錯夾名 → rc 2 零寫入", rc == 2)
        rc = main(["plan", "--dest", str(PRIOR.find_repo(Path(__file__).resolve().parent) / "tmp_x")])
        chk("⑮ 目標在倉裡 → rc 2 零寫入", rc == 2)
    n = len(ok)
    print(f"[計] {TAG} {sum(ok)}/{n}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
