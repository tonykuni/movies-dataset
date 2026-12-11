#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_SystemSplitCopy v0102 — v0101 薄尾(v0100 · v0101 一字不動):前版鏈跟著尾版走 · 01_VCGC 自足可單獨跑 · VCGC 工具冊入夾。

操作員 2026-12-11:「implement all tool to …\\VeritasIntelligenceAnalytics\\01_VCGC and integrate with the existing engines」,
選「01_VCGC 自足(Recommended)」。容器實測(分家副本裡直接跑):01_VCGC 裡 ToolBoard · DailyBackup · LibsInventory · 主控台
CGC_MDL149 全部起不來 —— 兩個根因:
  ① 薄尾只放尾版:前版一律進 _archive,但薄尾在**自己的夾**用 glob 載前版(STEM_v*.py)→ ValueError / 找不到前版。
  ② 01_VCGC 只看自己的根:加速器 VIA_SuperAccel_Module · 尾版取用 SUP_MDL751 · 共用冊(工具鎖 · 環境冊 · 需求冊 …)在 00_Shared,
     主控台 import 時就 RuntimeError;別系統的冊(VRN / VDF 工作流冊)在 02_VDF / 03_VRN。
  ③ docs/handoff/ai 頂層的 .json(工具參數 · 鎖冊,例 VIA_VisualSpecLock_v0101.json)被當「文件本版不動」沒帶 → 頁面色字沒鎖。
本版(分類 · 尾版 · 雜湊 · 原子換檔 · 衝突不覆寫 · 清單 · --only / --wip 全部照前版):
  ① 前版鏈(預設開;--no-chains 關):每個複製的尾版 .py,同家族比它小的版號(非 _sha 分身、非 _superseded、沒改過)也複製到**尾版所在的夾**
     同一相對路徑(_archive 照舊也有一份)。清單列記 chain=true。
  ② 01_VCGC 自足(預設開;--no-self 關;--only 有點 01_VCGC 才生效):
     00_Shared 的每一列(尾版 + 前版鏈)也複製一份進 01_VCGC(self_copy=true);
     02_VDF / 03_VRN 在 supportive modules/registry/ 的 .json 冊(尾版)也複製一份進 01_VCGC(read_copy=true,VCGC 只讀,正主仍在各系統)。
  ③ docs/handoff/ai 頂層 .json → 01_VCGC(與同夾 .py 工具放一起);review/(視覺鎖正本站)與 supportive modules/70_VRN_Rules/
     (工具鎖釘的 layout · nlp · pdfplumber)→ 00_Shared(01_VCGC 也有自足副本)。
  ④ 01_VCGC 的工具鎖冊副本把路徑前綴 VeritasIntelligenceAnalytics/ 換成 01_VCGC/(transform=lock_paths):
     消費者都用 REPO / path(REPO = 根的上一層),分家後 01_VCGC 的上一層是分家根 → 換前綴後指到 01_VCGC 裡的現役檔;
     VDF / VRN 自己的檔(例:praddle 在 functional modules/VRN)指到 02_VDF / 03_VRN(只讀,沒分出那個夾就照實找不到)。
     正本(00_Shared 那份)一個字不改;清單記換過之後的雜湊,下一輪照常判 SAME / COPY。
不刪任何檔 · 零網路 · 不碰 via_database;目標在倉裡面 = 拒絕、零寫入。

用法:python VIA_SystemSplitCopy_v0102.py plan|apply [--only 夾,夾] [--wip 夾,夾] [--dest <夾>] [--no-chains] [--no-self]
                                        [--no-reports] [--no-archive] [--json] [--rows]
      python VIA_SystemSplitCopy_v0102.py --selftest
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
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0102"
TAG = f"[VIA_SystemSplitCopy {VERSION}]"
_ME = int(VERSION[1:])
PRIOR_PATH = max((p for p in Path(__file__).parent.glob("VIA_SystemSplitCopy_v[0-9][0-9][0-9][0-9].py")
                  if int(p.stem[-4:]) < _ME), key=lambda p: int(p.stem[-4:]))   # 比自己小的最大版(換版不斷)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(PRIOR)                      # v0101(它自己再載 v0100)
BASE = PRIOR.PRIOR                                   # v0100:classify / build_plan / apply_plan 的本體
PRIOR.TAG = BASE.TAG = TAG                           # 只改行程內的副本,前版檔不動
VIA, TARGETS = BASE.VIA, BASE.TARGETS
MANIFEST_REL, REPORTS, VER_RX, SHA_RX = BASE.MANIFEST_REL, BASE.REPORTS, BASE.VER_RX, BASE.SHA_RX
family_key, pick_tails, find_repo = BASE.family_key, BASE.pick_tails, BASE.find_repo
git, sha256, default_dest, summarize = BASE.git, BASE.sha256, BASE.default_dest, BASE.summarize
apply_plan, report, parse_targets = BASE.apply_plan, BASE.report, PRIOR.parse_targets
SYSTEMS = ("00_Shared", "01_VCGC", "02_VDF", "03_VRN")
CHAIN_WHY = "前版鏈:薄尾在同夾 glob 載前版 → 跟尾版同夾"
SELF_WHY = "自足副本:00_Shared 共用件(01_VCGC 單獨可跑;正主在 00_Shared)"
READ_WHY = "唯讀副本:別系統的冊(VCGC 只讀;正主在 {t})"
NOT_CANDIDATE = ("工作樹改過", "倉內沒有實體檔", "進行中但非尾版")


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


_classify_v0100 = BASE.classify


def classify(rel: str):
    """v0100 分類 + docs/handoff/ai 頂層 .json → 01_VCGC(工具參數 · 鎖冊,與同夾 .py 放一起)。"""
    if rel.startswith("docs/handoff/ai/") and "/" not in rel[len("docs/handoff/ai/"):] and rel.endswith(".json"):
        return "01_VCGC", "VCGC 工具的參數 / 鎖冊(與同夾 .py 一起)"
    if rel.startswith("review/"):
        return "00_Shared", "視覺鎖正本站(VisualSpecLock 認 VIA 根要有 review/)"
    if rel.startswith("supportive modules/70_VRN_Rules/"):
        return "00_Shared", "工具鎖釘的共用工具夾(layout · nlp · pdfplumber · OCR 車道)"
    return _classify_v0100(rel)


BASE.classify = classify                              # v0100 / v0101 的 build_plan 都從 BASE 取 classify(行程內)


def _prior_index(plan: dict) -> dict:
    return {r["dest"]: r["sha256"] for r in plan.get("prior_rows", []) if r.get("dest") and r.get("sha256")}


LOCK_REL = "supportive modules/registry/VIA_ToolVersion_Lock_v0100.json"
LOCK_PREFIX = VIA + "/"


def lock_transform(raw: bytes, target: str = "01_VCGC") -> bytes:
    """工具鎖冊副本:每個 path 的前綴 VeritasIntelligenceAnalytics/ → <target>/(其他欄位一字不動)。"""
    d = json.loads(raw.decode("utf-8"))

    def home(rel: str) -> str:
        t = classify(rel)[0]
        return t if t in ("02_VDF", "03_VRN") else target        # 別系統的檔指回它自己的夾(只讀);其餘都在自足的 01_VCGC

    def walk(o):
        if isinstance(o, dict):
            return {k: (home(v[len(LOCK_PREFIX):]) + "/" + v[len(LOCK_PREFIX):]
                        if k == "path" and isinstance(v, str) and v.startswith(LOCK_PREFIX) else walk(v)) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(x) for x in o]
        return o
    out = walk(d)
    out["_split_note"] = f"分家副本:path 前綴換成 {target}/(VIA_SystemSplitCopy {VERSION});正本在 00_Shared,換版只在倉裡做"
    return (json.dumps(out, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def _state_transform(row: dict, via: Path, dest: Path, prior: dict) -> dict:
    """照 _state 的判法,但比對的是換過前綴之後的內容。"""
    src, d = via / row["src"], dest / row["target"] / row["src"]
    row["dest"] = (Path(row["target"]) / row["src"]).as_posix()
    if not src.is_file():
        return row | {"state": "SKIP", "why": "倉內沒有實體檔(稀疏 / LFS)"}
    body = lock_transform(src.read_bytes(), row["target"])
    s = hashlib.sha256(body).hexdigest()
    row.update(bytes=len(body), sha256=s, transform="lock_paths")
    if d.is_file():
        ds = sha256(d)
        if ds == s:
            return row | {"state": "SAME", "owned": row["dest"] in prior}
        if prior.get(row["dest"]) == ds:
            return row | {"state": "COPY", "owned": True}
        return row | {"state": "CONFLICT", "why": "目標已有不同內容,且不是本工具寫的 → 不覆寫"}
    return row | {"state": "COPY", "owned": True}


def apply_plan(plan: dict, dest: Path, via: Path) -> dict:
    """前版 apply(換前綴的列先擋下)→ 換前綴的列自己寫(暫存檔 → 驗雜湊 → 原子換檔)→ 清單補記。"""
    tf = [r for r in plan["rows"] if r.get("transform") == "lock_paths" and r["state"] == "COPY"]
    for r in tf:
        r["state"] = "_TF"
    out = BASE.apply_plan(plan, dest, via)
    done = 0
    for r in out["rows"]:
        if r["state"] != "_TF":
            continue
        d = dest / r["dest"]
        try:
            body = lock_transform((via / r["src"]).read_bytes(), r["target"])
            if hashlib.sha256(body).hexdigest() != r["sha256"]:
                raise OSError("來源在乾跑後被改過")
            d.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(prefix=".split_", suffix=".tmp", dir=str(d.parent))
            with os.fdopen(fd, "wb") as w:
                w.write(body)
            if sha256(Path(tmp)) != r["sha256"]:
                os.unlink(tmp)
                raise OSError("暫存檔雜湊不符")
            os.replace(tmp, d)
            r["state"] = "COPIED"
            done += 1
        except Exception as e:  # noqa: BLE001 - 照實記
            r.update(state="FAILED", why=f"{type(e).__name__}: {e}"[:200])
    if tf:
        mp = dest / MANIFEST_REL
        man = json.loads(mp.read_text(encoding="utf-8"))
        fix = {r["dest"]: r for r in out["rows"] if r.get("transform")}
        for m in man["rows"]:
            if m.get("dest") in fix:
                f = fix[m["dest"]]
                m.update(state="COPY" if f["state"] == "COPIED" else f["state"], sha256=f["sha256"], transform="lock_paths",
                         owned=f["state"] == "COPIED" or m.get("owned"))
        cnt = {}
        for r in out["rows"]:
            cnt[r["state"]] = cnt.get(r["state"], 0) + 1
        out["counts"] = cnt
        out["copied"] = out.get("copied", 0) + done
        man["counts"], man["copied"] = cnt, out["copied"]
        fd, tmp = tempfile.mkstemp(prefix=".manifest_", suffix=".tmp", dir=str(mp.parent))
        with os.fdopen(fd, "w", encoding="utf-8") as w:
            json.dump(man, w, ensure_ascii=False, indent=1)
        os.replace(tmp, mp)
    return out


def extend_rows(rows: list, via: Path, dest: Path, prior: dict, only, chains: bool = True, self_vcgc: bool = True) -> list:
    """在前版的列後面加 ① 前版鏈 ② 01_VCGC 自足副本 / 唯讀副本。回新增的列(已定 COPY / SAME / CONFLICT)。"""
    only = tuple(only or TARGETS)
    st = PRIOR._state
    have = {(r.get("target"), r["src"]) for r in rows if r.get("dest")}
    added = []

    def add(row):
        key = (row["target"], row["src"])
        if key in have:
            return None
        have.add(key)
        r = (_state_transform if row["src"] == LOCK_REL and row["target"] == "01_VCGC" else st)(row, via, dest, prior)
        added.append(r)
        return r

    if chains:
        fams = {}
        for r in rows:
            k, v = family_key(r["src"])
            if k is not None and v is not None and v >= 0 and r["src"].endswith(".py") and "/_superseded/" not in "/" + r["src"]:
                fams.setdefault(k, []).append((v, r))
        for k, members in fams.items():
            members.sort(key=lambda x: x[0])
            tv, tail = members[-1]
            t = tail.get("target")
            if tail["state"] == "SKIP" or t not in SYSTEMS:
                continue
            tgt = t if t in only else ("01_VCGC" if self_vcgc and t == "00_Shared" and "01_VCGC" in only else None)
            if not tgt:
                continue
            for v, r in members[:-1]:
                if any(str(r.get("why", "")).startswith(x) for x in NOT_CANDIDATE):
                    continue
                add({"src": r["src"], "target": tgt, "why": CHAIN_WHY if tgt == t else SELF_WHY + "(前版鏈)", "chain": True,
                     **({"self_copy": True} if tgt != t else {})})
    if self_vcgc and "01_VCGC" in only:
        for r in rows + list(added):
            if r["state"] == "SKIP":
                continue
            t = r.get("target")
            if t == "00_Shared":
                add({"src": r["src"], "target": "01_VCGC", "why": SELF_WHY, "self_copy": True})
            elif t in ("02_VDF", "03_VRN") and r["src"].startswith("supportive modules/registry/") and r["src"].endswith(".json") \
                    and not r.get("chain"):
                add({"src": r["src"], "target": "01_VCGC", "why": READ_WHY.format(t=t), "read_copy": True})
    return added


def build_plan(repo: Path, dest: Path, only=None, wip=None, reports: bool = True, archive: bool = True,
               chains: bool = True, self_vcgc: bool = True) -> dict:
    """v0101 的規劃,再加前版鏈與 01_VCGC 自足 / 唯讀副本(只排 --only 點名的夾)。"""
    plan = PRIOR.build_plan(repo, dest, only, wip, reports, archive)
    rows = plan["rows"]
    # 00_Shared 沒點名但 01_VCGC 要自足 → 00_Shared 的列在前版被標「不在 --only」;自足副本要照樣帶
    need = ("00_Shared", "02_VDF", "03_VRN")
    if self_vcgc and only and "01_VCGC" in only and any(t not in only for t in need):
        full = PRIOR.build_plan(repo, dest, tuple(dict.fromkeys(tuple(only) + need)), wip, reports, archive)["rows"]
        shared = [r for r in full if r.get("target") in need and r.get("target") not in only and r["state"] != "SKIP"]
    else:
        shared = []
    added = extend_rows(rows + [dict(r, _shadow=True) for r in shared], repo / VIA, dest, _prior_index(plan),
                        only, chains, self_vcgc)
    out = summarize(repo, dest, rows + added)
    out.update(tool=Path(__file__).stem, only=list(only or TARGETS), wip=list(wip or ()), prior_rows=plan.get("prior_rows", []),
               chains=chains, self_vcgc=self_vcgc,
               added={"chain": sum(1 for r in added if r.get("chain")), "self_copy": sum(1 for r in added if r.get("self_copy")),
                      "read_copy": sum(1 for r in added if r.get("read_copy"))})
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
    ap.add_argument("--no-chains", action="store_true", help="前版不跟尾版同夾(v0101 行為)")
    ap.add_argument("--no-self", action="store_true", help="01_VCGC 不帶 00_Shared 與別系統冊的副本(v0101 行為)")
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
    repo = find_repo(Path(__file__).resolve().parent)
    dest = Path(o.dest).expanduser().resolve() if o.dest else default_dest()
    if dest.is_relative_to(repo):
        print(f"{TAG} [RED] 目標在倉裡面({dest})→ 拒絕,零寫入")
        return 2
    plan = build_plan(repo, dest, only, wip, not o.no_reports, not o.no_archive, not o.no_chains, not o.no_self)
    if o.verb == "apply":
        keep = {k: plan[k] for k in ("tool", "only", "wip", "chains", "self_vcgc", "added")}
        plan = apply_plan(plan, dest, repo / VIA) | keep
    ad = plan["added"]
    print(f"{TAG} 範圍 --only {','.join(plan['only'])}" + (f" · --wip {','.join(plan['wip'])}" if plan["wip"] else "")
          + f" · 前版鏈 {ad['chain']} · 01_VCGC 自足副本 {ad['self_copy']} · 唯讀副本 {ad['read_copy']}"
          + f" · 加速器 {'載到' if VIA_ACCEL is not None else '沒載到(假加速 = 黃)'}")
    if o.rows:
        for r in plan["rows"]:
            print(f"{r['state']}\t{r.get('target') or '-'}\t{r['src']}\t{r['why']}")
    if o.json:
        print(json.dumps({k: v for k, v in plan.items() if k not in ("rows", "prior_rows")}, ensure_ascii=False, indent=1))
        return 1 if plan["counts"].get("FAILED") else 0
    return report(plan, o.verb == "apply")


# ---------------------------------------------------------------- 自測(全在暫存夾造假倉)
def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    print(f"=== {TAG} 自測(前版 v0101 自測照跑)===")
    prior_rc = PRIOR.selftest()
    chk("⓪ 前版 v0101 自測全過", prior_rc == 0, f"rc {prior_rc}")
    chk("① 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② docs/handoff/ai 頂層 .json → 01_VCGC;子夾 .json · .md 照 v0100 不動",
        classify("docs/handoff/ai/VIA_VisualSpecLock_v0101.json")[0] == "01_VCGC"
        and classify("docs/handoff/ai/sub/x.json")[0] is None and classify("docs/handoff/ai/A.md")[0] is None
        and classify("docs/handoff/ai/T_v0101.py")[0] == "01_VCGC")
    with tempfile.TemporaryDirectory() as td:
        repo, dest = Path(td) / "repo", Path(td) / "dest"
        via = repo / VIA
        tail_src = ("from pathlib import Path\nimport importlib.util,sys\nH=Path(__file__).resolve()\n"
                    "q=H\nwhile q.parent!=q:\n    if (q/'supportive modules'/'VIA_SuperAccel_Module.py').exists():\n"
                    "        sys.path.insert(0,str(q/'supportive modules'));break\n    q=q.parent\n"
                    "P=max(p for p in H.parent.glob('VCGC_T_v*.py') if p.stem<H.stem)\n"
                    "s=importlib.util.spec_from_file_location('p',P);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\n"
                    "import VIA_SuperAccel_Module\nprint('OK',m.X)\n")
        files = {"docs/handoff/ai/VCGC_T_v0100.py": "X=1\n", "docs/handoff/ai/VCGC_T_v0101.py": tail_src,
                 "docs/handoff/ai/VIA_VisualSpecLock_v0101.json": "{}",
                 "supportive modules/VIA_SuperAccel_Module.py": "A=1\n",
                 "supportive modules/registry/VIA_ToolVersion_Lock_v0100.json":
                     json.dumps({"token": {"path": VIA + "/docs/handoff/ai/VCGC_T_v0101.py", "sha256": "x"}}),
                 "review/Site/index.html": "<style>a{}</style>",
                 "supportive modules/registry/VIA_Workflow_VRN_SSOT_v0100.json": "{\"v\":0}",
                 "supportive modules/registry/VIA_Workflow_VRN_SSOT_v0101.json": "{\"v\":1}",
                 "functional modules/VRN/R_v0100.py": "r0", "functional modules/VRN/R_v0101.py": "r1",
                 "functional modules/VRN/_superseded/R_v0099.py": "old",
                 "supportive modules/registry/CGC_D_v0100.py": "d0", "supportive modules/registry/CGC_D_v0101.py": "d1"}
        for k, v in files.items():
            (via / k).parent.mkdir(parents=True, exist_ok=True)
            (via / k).write_text(v, encoding="utf-8")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        for c in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "x"]):
            subprocess.run(["git", "-C", str(repo), *c], check=True, env=env, capture_output=True)
        (via / "supportive modules/registry/CGC_D_v0100.py").write_text("d0-改", encoding="utf-8")     # 前版改過沒提交 → 不帶
        p = build_plan(repo, dest, ("01_VCGC", "03_VRN"), None, reports=False, archive=False)
        st = {(r.get("target"), r["src"]): r for r in p["rows"]}
        chk("③ 前版鏈:VCGC_T_v0100 跟尾版進 01_VCGC(chain);VRN 前版進 03_VRN;_superseded 不帶",
            st.get(("01_VCGC", "docs/handoff/ai/VCGC_T_v0100.py"), {}).get("chain")
            and st.get(("03_VRN", "functional modules/VRN/R_v0100.py"), {}).get("state") == "COPY"
            and not st.get(("03_VRN", "functional modules/VRN/_superseded/R_v0099.py"), {}).get("chain"), p["added"])
        chk("④ 前版改過沒提交 → 不進前版鏈(不是完成品)",
            not st.get(("01_VCGC", "supportive modules/registry/CGC_D_v0100.py"), {}).get("chain")
            and st.get(("01_VCGC", "supportive modules/registry/CGC_D_v0101.py"), {}).get("state") == "COPY")
        chk("⑤ 01_VCGC 自足:00_Shared 沒點名也帶加速器 / 工具鎖副本進 01_VCGC(self_copy);00_Shared 本身不寫",
            st.get(("01_VCGC", "supportive modules/VIA_SuperAccel_Module.py"), {}).get("self_copy")
            and st.get(("01_VCGC", "supportive modules/registry/VIA_ToolVersion_Lock_v0100.json"), {}).get("state") == "COPY"
            and "00_Shared" not in p["per_target"], p["per_target"])
        chk("⑥ 唯讀副本:VRN 工作流冊尾版進 01_VCGC(read_copy),前版冊不帶",
            st.get(("01_VCGC", "supportive modules/registry/VIA_Workflow_VRN_SSOT_v0101.json"), {}).get("read_copy")
            and ("01_VCGC", "supportive modules/registry/VIA_Workflow_VRN_SSOT_v0100.json") not in st)
        chk("⑦ 鎖冊 .json 進 01_VCGC", st.get(("01_VCGC", "docs/handoff/ai/VIA_VisualSpecLock_v0101.json"), {}).get("state") == "COPY")
        a = apply_plan(p, dest, via)
        root = dest / "01_VCGC"
        r = subprocess.run([sys.executable, "-I", str(root / "docs/handoff/ai/VCGC_T_v0101.py")], capture_output=True, text=True)
        chk("⑧ apply 後在 01_VCGC 裡直接跑薄尾:載得到前版 · 加速器(單獨可跑)", r.returncode == 0 and "OK 1" in r.stdout,
            (r.returncode, r.stderr[-200:]))
        man = json.loads((dest / MANIFEST_REL).read_text(encoding="utf-8"))
        chk("⑨ 清單記 chain / self_copy / read_copy 列 · 失敗 0",
            any(x.get("chain") for x in man["rows"]) and any(x.get("self_copy") for x in man["rows"])
            and any(x.get("read_copy") for x in man["rows"]) and not a["counts"].get("FAILED"), a["counts"])
        p2 = build_plan(repo, dest, ("01_VCGC", "03_VRN"), None, reports=False, archive=False)
        chk("⑩ 第二輪:全部 SAME(冪等,不重寫)", not p2["counts"].get("COPY") and p2["counts"].get("SAME", 0) >= 8, p2["counts"])
        lk = json.loads((root / LOCK_REL).read_text(encoding="utf-8"))
        chk("⑫ 01_VCGC 工具鎖副本:path 換成 01_VCGC/ 前綴 → 分家根 / path 指到現役檔;正本內容不動;review/ 也帶進 01_VCGC",
            lk["token"]["path"] == "01_VCGC/docs/handoff/ai/VCGC_T_v0101.py" and (dest / lk["token"]["path"]).is_file()
            and lk["token"]["sha256"] == "x" and "_split_note" in lk
            and json.loads((via / LOCK_REL).read_text(encoding="utf-8"))["token"]["path"].startswith(VIA + "/")
            and (root / "review/Site/index.html").is_file(), lk)
        p3 = build_plan(repo, dest, ("01_VCGC",), None, reports=False, archive=False, chains=False, self_vcgc=False)
        chk("⑪ --no-chains --no-self = v0101 行為(不加列)", p3["added"] == {"chain": 0, "self_copy": 0, "read_copy": 0}, p3["added"])
    n = sum(ok)
    print(f"{TAG} selftest {n}/{len(ok)} {'PASS' if n == len(ok) else 'FAIL'}")
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
