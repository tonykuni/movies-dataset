#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_SystemSplitCopy v0100 — 把倉內 VCGC / VDF / VRN 的「最新完成版本」分家複製到各自的資料夾(倉一字不動)。

操作員 2026-12-06(VCGC-REQ364):「上傳所有最新備份指令到 GITHUB 並將 VCGC VDR 分開移動到指定位置」;
逐題定案:複製最新完成的版本(倉不動)· 照對照表分類 · 開 PR 合進 main。

目標根(--dest;預設 <家目錄>/OneDrive/Documents/VeritasIntelligenceAnalytics)底下:
  00_Shared   加速器 / 網路工具 / SUP_MDL* / 共用冊(需求 · 交接 · 編號 · 鎖 · 元件 …)
  01_VCGC     supportive modules/registry 的 CGC_* · VCGC_* · VIA_*VCGC* 冊 · VCGC_CommandHub · docs/handoff/ai 的 VCGC 工具 · VCGC 啟動器
  02_VDF      functional modules/VDF · VDF_FetchEngines · 名稱帶 VDF 的冊與啟動器
  03_VRN      functional modules/VRN · 名稱帶 VRN 的冊與啟動器
  VIA_Reports 倉內 VIA_Reports(含本機產出;同內容略過)
  _archive    上面各家同一家族的非尾版(舊版號 · _sha 分身)
其他(VQG · VAP · docs 其餘 · 其他 supportive 子夾)本版不動,列在「略過」並寫原因。
目標根已有、但不是本工具寫過的檔(例:Activate-VIA.ps1 · sitecustomize.py)一律不碰。

「最新完成」= git 已提交且工作樹沒改過的檔;改過沒提交的略過並點名(不是完成品)。
每檔保留它在 VeritasIntelligenceAnalytics/ 下的相對路徑(不改名、不壓扁),可逆、可重做。
預設乾跑:印三數(應複製 · 已複製/將複製 · 略過)與位元組;--apply 才寫。寫法:暫存檔 → 驗雜湊 → 原子換檔;
目標已是同內容 = 略過(不重寫);目標內容不同且不是上一輪本工具寫的 = CONFLICT,不覆寫。
清單寫 <dest>/VIA_Reports/system_split/SPLIT_MANIFEST_latest.json(本工具下一輪據此判斷哪些是自己寫的)。
零網路 · 不刪任何檔 · 不碰 via_database。

用法:python VIA_SystemSplitCopy_v<尾版>.py plan|apply [--dest <夾>] [--no-reports] [--no-archive] [--json] [--rows]
      (--rows 印逐檔清單,可導到檔:plan --rows > split_plan.tsv)
      python VIA_SystemSplitCopy_v<尾版>.py --selftest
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
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import argparse
import contextlib
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

TAG = "[VIA_SystemSplitCopy v0100]"
VIA = "VeritasIntelligenceAnalytics"
TARGETS = ("00_Shared", "01_VCGC", "02_VDF", "03_VRN", "VIA_Reports", "_archive")
MANIFEST_REL = Path("VIA_Reports") / "system_split" / "SPLIT_MANIFEST_latest.json"
VER_RX = re.compile(r"^(?P<fam>.+?)[-_]v(?P<ver>\d{4})(?P<ext>(?:\.[A-Za-z0-9]+)+)$")
SHA_RX = re.compile(r"_sha[0-9a-f]{8}(?=\.)")
REPORTS = "VIA_Reports/"


# ---------------------------------------------------------------- 分類(純函式;自測直接餵路徑)
def classify(rel: str):
    """rel = VeritasIntelligenceAnalytics/ 之下的相對路徑(/ 分隔)。回 (目標夾, 原因) 或 (None, 略過原因)。"""
    name = rel.rsplit("/", 1)[-1]
    up = name.upper()
    if rel.startswith(REPORTS):
        return "VIA_Reports", "報表"
    if rel.startswith("functional modules/VDF/") or rel.startswith("VDF_FetchEngines/"):
        return "02_VDF", "VDF 子系統夾"
    if rel.startswith("functional modules/VRN/"):
        return "03_VRN", "VRN 子系統夾"
    if rel.startswith("functional modules/"):
        return None, "其他子系統(VQG · VAP …)本版不動"
    if rel.startswith("supportive modules/registry/"):
        if name.startswith("CGC_") or "VCGC" in up:
            return "01_VCGC", "VCGC 正主 / 冊"
        if re.search(r"(^|_)VDF(_|$)", name.split(".")[0]):
            return "02_VDF", "VDF 冊"
        if re.search(r"(^|_)VRN(\d)?(_|$)", name.split(".")[0]):
            return "03_VRN", "VRN 冊"
        return "00_Shared", "共用冊 / 工具"
    if rel.startswith("supportive modules/"):
        sub = rel[len("supportive modules/"):]
        if "/" not in sub and (name.startswith(("VeritasCeleritas", "VeritasAegisNexus", "SUP_MDL"))
                               or name == "VIA_SuperAccel_Module.py"):
            return "00_Shared", "加速器 / 網路 / SUP 共用件"
        if sub.startswith(("network/", "accelerator/", "bootstrap/")):
            return "00_Shared", "加速器 / 網路 / 開機共用件"
        return None, "其他 supportive 子夾本版不動"
    if rel.startswith("docs/handoff/ai/") and "/" not in rel[len("docs/handoff/ai/"):] and name.endswith(".py"):
        return "01_VCGC", "VCGC 交接工具(備份 · 守門 · 連動 …)"
    if rel.startswith("docs/"):
        return None, "文件本版不動"
    if "/" not in rel:                                   # VeritasIntelligenceAnalytics/ 根層的啟動器 / 入口
        if name.startswith("VCGC_") or "-VCGC" in up or "VCGC" in up.split(".")[0]:
            return "01_VCGC", "VCGC 入口 / 啟動器"
        if "VDF" in up:
            return "02_VDF", "VDF 啟動器"
        if "VRN" in up:
            return "03_VRN", "VRN 啟動器"
        if name.startswith(("Register-VIA-Commands", "VIA_SYSTEM_MANAGER", "VIA_ProfileLoader")):
            return "01_VCGC", "VCGC 統一入口"
        return None, "根層其他啟動器本版不動"
    return None, "不在對照表"


def family_key(rel: str):
    """同一夾內的家族鍵與版號;沒有版號的檔回 (None, None)。_sha 分身回 (本名鍵, -1)。"""
    d, _, name = rel.rpartition("/")
    if SHA_RX.search(name):
        return (d, SHA_RX.sub("", name)), -1
    m = VER_RX.match(name)
    if not m:
        return None, None
    return (d, m.group("fam") + m.group("ext")), int(m.group("ver"))


def pick_tails(rels):
    """回 {rel: True(尾版 / 無版號) | False(非尾版)}。"""
    best = {}
    for r in rels:
        k, v = family_key(r)
        if k is not None and v is not None and v >= 0 and v > best.get(k, -2):
            best[k] = v
    out = {}
    for r in rels:
        k, v = family_key(r)
        if k is None:
            out[r] = True
        elif v == -1:
            out[r] = False                               # _sha 分身永遠不是本體
        else:
            out[r] = (v == best.get(k))
    return out


# ---------------------------------------------------------------- 倉 · 雜湊
def find_repo(start: Path) -> Path:
    for d in [start] + list(start.parents):
        if (d / ".git").exists() and (d / VIA).is_dir():
            return d
    raise SystemExit(f"{TAG} [RED] 找不到倉根(往上找不到 .git + {VIA}/)")


def git(repo: Path, *args) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=True).stdout


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def default_dest() -> Path:
    return Path.home() / "OneDrive" / "Documents" / VIA


# ---------------------------------------------------------------- 規劃 · 寫入
def build_plan(repo: Path, dest: Path, reports: bool = True, archive: bool = True) -> dict:
    via = repo / VIA
    tracked = [l[len(VIA) + 1:] for l in git(repo, "ls-files", "-z", "--", VIA).split("\0") if l.startswith(VIA + "/")]
    dirty = set()
    for l in git(repo, "status", "--porcelain", "-z", "--untracked-files=no", "--", VIA).split("\0"):
        if len(l) > 3 and l[3:].startswith(VIA + "/"):
            dirty.add(l[3 + len(VIA) + 1:])
    files = set(tracked) if reports else {t for t in tracked if not t.startswith(REPORTS)}   # --no-reports 連已追蹤的報表也不算
    if reports and (via / "VIA_Reports").is_dir():   # 報表含本機產出(未追蹤)
        for p in (via / "VIA_Reports").rglob("*"):
            if p.is_file():
                files.add(p.relative_to(via).as_posix())
    prior, prior_rows = {}, []
    mp = dest / MANIFEST_REL
    if mp.is_file():
        try:
            prior_rows = [r for r in json.loads(mp.read_text(encoding="utf-8")).get("rows", [])
                          if r.get("owned") and r.get("dest") and r.get("sha256")]   # 只認本工具寫過的(同內容 ≠ 本工具的)
            prior = {r["dest"]: r["sha256"] for r in prior_rows}
        except Exception:  # noqa: BLE001 - 壞清單 = 當成沒有(只會更保守:不同內容一律 CONFLICT)
            prior, prior_rows = {}, []
    classed = {r: classify(r) for r in sorted(files)}
    in_scope = [r for r, (t, _) in classed.items() if t and t != "VIA_Reports"]
    tails = pick_tails(in_scope)
    rows = []
    for r in sorted(files):
        t, why = classed[r]
        row = {"src": r, "target": t, "why": why}
        if t is None:
            row["state"] = "SKIP"
        elif r in dirty:
            row.update(state="SKIP", why="工作樹改過沒提交(不是完成品)")
        else:
            if t != "VIA_Reports" and (not tails.get(r, True) or "/_superseded/" in "/" + r):
                if not archive:
                    row.update(state="SKIP", why="非尾版(--no-archive)")
                    rows.append(row)
                    continue
                row.update(target="_archive", why=("_superseded 退役夾" if "/_superseded/" in "/" + r else "非尾版")
                           + " → _archive(原屬 " + t + ")")
            src = via / r
            d = dest / row["target"] / r
            row["dest"] = (Path(row["target"]) / r).as_posix()
            if not src.is_file():
                row.update(state="SKIP", why="倉內沒有實體檔(稀疏 / LFS)")
            else:
                row["bytes"] = src.stat().st_size
                if d.is_file():                              # 只在目標已有檔時算雜湊(乾跑快;空目標不讀內容)
                    s, ds = sha256(src), sha256(d)
                    row["sha256"] = s
                    if ds == s:
                        row.update(state="SAME", owned=row["dest"] in prior)   # 同內容只代表不用寫;歸屬照舊紀錄
                    elif prior.get(row["dest"]) == ds:
                        row.update(state="COPY", owned=True)  # 上一輪本工具寫的 → 可更新
                    else:
                        row.update(state="CONFLICT", why="目標已有不同內容,且不是本工具寫的 → 不覆寫")
                else:
                    row.update(state="COPY", owned=True)
        rows.append(row)
    out = summarize(repo, dest, rows)
    out["prior_rows"] = prior_rows                   # apply 寫清單時照留(本輪略過的檔仍是本工具寫的)
    return out


def summarize(repo: Path, dest: Path, rows: list) -> dict:
    cnt = {}
    for r in rows:
        cnt[r["state"]] = cnt.get(r["state"], 0) + 1
    per = {}
    for r in rows:
        if r["state"] in ("COPY", "SAME"):
            p = per.setdefault(r["target"], {"files": 0, "bytes": 0})
            p["files"] += 1
            p["bytes"] += r.get("bytes", 0)
    should = sum(1 for r in rows if r["state"] != "SKIP")
    skip_why = {}
    for r in rows:
        if r["state"] == "SKIP":
            skip_why[r["why"]] = skip_why.get(r["why"], 0) + 1
    head = ""
    try:
        head = git(repo, "rev-parse", "--short", "HEAD").strip()
    except Exception:  # noqa: BLE001
        pass
    return {"tool": Path(__file__).stem, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "repo_head": head,
            "dest": str(dest), "counts": cnt, "should": should, "skipped": cnt.get("SKIP", 0), "per_target": per,
            "skip_reasons": skip_why, "rows": rows}


def apply_plan(plan: dict, dest: Path, via: Path) -> dict:
    done = 0
    for r in plan["rows"]:
        if r["state"] != "COPY":
            continue
        d = dest / r["dest"]
        d.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=".split_", suffix=".tmp", dir=str(d.parent))
        try:
            h = hashlib.sha256()
            with os.fdopen(fd, "wb") as w, open(via / r["src"], "rb") as f:
                for b in iter(lambda: f.read(1 << 20), b""):
                    h.update(b)
                    w.write(b)
            src_sha = h.hexdigest()
            if r.get("sha256") and r["sha256"] != src_sha:
                raise OSError("來源在乾跑後被改過")
            if sha256(Path(tmp)) != src_sha:
                raise OSError("暫存檔雜湊不符")
            r["sha256"] = src_sha
            os.replace(tmp, d)
            r["state"] = "COPIED"
            done += 1
        except Exception as e:  # noqa: BLE001 - 一檔失敗照實記,不假裝成功
            r.update(state="FAILED", why=f"{type(e).__name__}: {e}"[:200])
            try:
                os.unlink(tmp)
            except OSError:
                pass
    prior_rows = plan.get("prior_rows", [])
    plan = summarize(find_repo(via), dest, plan["rows"])
    plan["copied"] = done
    mp = dest / MANIFEST_REL
    mp.parent.mkdir(parents=True, exist_ok=True)
    rows = [dict(r, state=("COPY" if r["state"] == "COPIED" else r["state"])) for r in plan["rows"] if r.get("dest")]
    owned = {r["dest"] for r in rows if r.get("owned") and r["state"] in ("COPY", "SAME")}
    # 本輪略過(例:工作樹改過沒提交)的檔不在這輪的列裡;上一輪本工具寫過的紀錄照留,下輪才不會誤判 CONFLICT
    rows += [dict(r, carried=True) for r in prior_rows if r["dest"] not in owned]
    fd, tmp = tempfile.mkstemp(prefix=".manifest_", suffix=".tmp", dir=str(mp.parent))
    with os.fdopen(fd, "w", encoding="utf-8") as w:
        json.dump({k: v for k, v in plan.items() if k != "rows"} | {"rows": rows}, w, ensure_ascii=False, indent=1)
    os.replace(tmp, mp)
    plan["manifest"] = str(mp)
    return plan


def report(plan: dict, applied: bool) -> int:
    c = plan["counts"]
    fails = c.get("FAILED", 0)
    lamp = "RED" if fails else ("YELLOW" if c.get("CONFLICT", 0) else "GREEN")
    print(f"{TAG} {'apply' if applied else 'plan(乾跑,零寫入)'} · {lamp} · 倉 {plan['repo_head']} · 目標 {plan['dest']}")
    print(f"  三數:應複製 {plan['should']} · {'已複製' if applied else '將複製'} {c.get('COPIED', c.get('COPY', 0))}"
          f" · 同內容略過 {c.get('SAME', 0)} · 衝突不覆寫 {c.get('CONFLICT', 0)} · 失敗 {fails} · 略過(不在範圍){plan['skipped']}")
    for t in TARGETS:
        p = plan["per_target"].get(t)
        if p:
            print(f"  {t:<12} {p['files']:>6} 檔 · {p['bytes'] / 1e6:,.1f} MB")
    for why, n in sorted(plan["skip_reasons"].items(), key=lambda x: -x[1]):
        print(f"  略過 {n:>6} · {why}")
    for r in [r for r in plan["rows"] if r["state"] in ("CONFLICT", "FAILED")][:20]:
        print(f"  [{r['state']}] {r.get('dest')} · {r['why']}")
    if plan.get("manifest"):
        print(f"  清單 {plan['manifest']}")
    if not applied:
        print("  NEXT: 確認上面清單後加 apply 執行(只複製,倉不動)")
    return 1 if fails else 0


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    ap = argparse.ArgumentParser(prog=Path(__file__).name)
    ap.add_argument("verb", choices=["plan", "apply"])
    ap.add_argument("--dest", default=None)
    ap.add_argument("--no-reports", action="store_true")
    ap.add_argument("--no-archive", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--rows", action="store_true", help="逐檔清單(狀態 · 目標夾 · 來源 · 原因;Tab 分隔)")
    o = ap.parse_args(a)
    repo = find_repo(Path(__file__).resolve().parent)
    dest = Path(o.dest).expanduser().resolve() if o.dest else default_dest()
    try:
        dest.relative_to(repo)
        print(f"{TAG} [RED] 目標在倉裡面({dest})→ 拒絕,零寫入")
        return 2
    except ValueError:
        pass
    plan = build_plan(repo, dest, not o.no_reports, not o.no_archive)
    if o.verb == "apply":
        plan = apply_plan(plan, dest, repo / VIA)
    if o.rows:
        for r in plan["rows"]:
            print(f"{r['state']}\t{r.get('target') or '-'}\t{r['src']}\t{r['why']}")
    if o.json:
        print(json.dumps({k: v for k, v in plan.items() if k not in ("rows", "prior_rows")}, ensure_ascii=False, indent=1))
        return 1 if plan["counts"].get("FAILED") else 0
    return report(plan, o.verb == "apply")


# ---------------------------------------------------------------- 自測(暫存假倉;不吃本機狀態)
def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    print(f"=== {TAG} 自測 ===")
    chk("① 分類:VDF / VRN / VCGC / 共用 / 報表 / 略過", classify("functional modules/VDF/engine/a.py")[0] == "02_VDF"
        and classify("VDF_FetchEngines/Flow/x.py")[0] == "02_VDF" and classify("functional modules/VRN/b.py")[0] == "03_VRN"
        and classify("supportive modules/registry/CGC_MDL240_EnvManager_v0102.py")[0] == "01_VCGC"
        and classify("supportive modules/registry/VIA_VCGC_FunctionInventory_SSOT_v0428.json")[0] == "01_VCGC"
        and classify("supportive modules/registry/VIA_Workflow_VDF_SSOT_v0136.json")[0] == "02_VDF"
        and classify("supportive modules/registry/VIA_Workflow_VRN_SSOT_v0127.json")[0] == "03_VRN"
        and classify("supportive modules/registry/VIA_Requirements_SSOT_v0436.json")[0] == "00_Shared"
        and classify("supportive modules/VeritasCeleritas_v1148.py")[0] == "00_Shared"
        and classify("supportive modules/network/VeritasAegisNexus_v1653.py")[0] == "00_Shared"
        and classify("docs/handoff/ai/VIA_DailyBackup_v0106.py")[0] == "01_VCGC"
        and classify("Invoke-VIA-VCGC-Backup.ps1")[0] == "01_VCGC" and classify("via-vdffetch.cmd")[0] == "02_VDF"
        and classify("via-vrnrun.cmd")[0] == "03_VRN" and classify("VIA_Reports/x/y.json")[0] == "VIA_Reports"
        and classify("functional modules/VQG/q.py")[0] is None and classify("docs/x.md")[0] is None)
    t = pick_tails(["d/A_v0101.py", "d/A_v0102.py", "d/B.py", "d/A_sha0123abcd.py", "e/A_v0100.py",
                    "Register-VIA-Commands-v0279.ps1", "Register-VIA-Commands-v0280.ps1"])
    chk("② 尾版:同夾同家族取最大版號;無版號 = 本體;_sha 分身 = 非尾版;不同夾各自算;-vNNNN 也認",
        t == {"d/A_v0101.py": False, "d/A_v0102.py": True, "d/B.py": True, "d/A_sha0123abcd.py": False, "e/A_v0100.py": True,
              "Register-VIA-Commands-v0279.ps1": False, "Register-VIA-Commands-v0280.ps1": True})
    with tempfile.TemporaryDirectory() as td:
        repo, dest = Path(td) / "repo", Path(td) / "dest"
        via = repo / VIA
        files = {"functional modules/VDF/engine/E_v0101.py": "a", "functional modules/VDF/engine/E_v0102.py": "b",
                 "functional modules/VRN/R.py": "r", "supportive modules/registry/CGC_X_v0100.py": "c",
                 "supportive modules/registry/VIA_Requirements_SSOT_v0100.json": "{}",
                 "functional modules/VQG/Q.py": "q", "supportive modules/registry/_superseded/CGC_Old.py": "o", "VIA_Reports/rep.json": "{}", "functional modules/VRN/dirty.py": "d0"}
        for k, v in files.items():
            (via / k).parent.mkdir(parents=True, exist_ok=True)
            (via / k).write_text(v, encoding="utf-8")
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
        for c in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "x"]):
            subprocess.run(["git", "-C", str(repo), *c], check=True, env=env, capture_output=True)
        (via / "functional modules/VRN/dirty.py").write_text("d1", encoding="utf-8")
        (via / "VIA_Reports/local_out.parquet").write_bytes(b"PAR1")
        dest.mkdir()
        (dest / "Activate-VIA.ps1").write_text("operator", encoding="utf-8")
        (dest / "03_VRN" / "functional modules/VRN").mkdir(parents=True)
        (dest / "03_VRN" / "functional modules/VRN/R.py").write_text("someone else", encoding="utf-8")
        p = build_plan(repo, dest)
        st = {r["src"]: (r["state"], r.get("target")) for r in p["rows"]}
        chk("③ 乾跑零寫入:目標只有原本兩個檔", sorted(x.relative_to(dest).as_posix() for x in dest.rglob("*") if x.is_file())
            == ["03_VRN/functional modules/VRN/R.py", "Activate-VIA.ps1"])
        chk("④ 非尾版 / _superseded → _archive;尾版 → 02_VDF", st["functional modules/VDF/engine/E_v0101.py"] == ("COPY", "_archive")
            and st["supportive modules/registry/_superseded/CGC_Old.py"] == ("COPY", "_archive")
            and st["functional modules/VDF/engine/E_v0102.py"] == ("COPY", "02_VDF"))
        chk("⑤ 改過沒提交 = 略過;不在範圍 = 略過;報表含本機未追蹤產出",
            st["functional modules/VRN/dirty.py"][0] == "SKIP" and st["functional modules/VQG/Q.py"][0] == "SKIP"
            and st["VIA_Reports/local_out.parquet"] == ("COPY", "VIA_Reports"))
        chk("⑥ 目標已有別人寫的不同內容 = CONFLICT,不覆寫", st["functional modules/VRN/R.py"][0] == "CONFLICT")
        chk("⑦ 三數對得上:應複製 = COPY + SAME + CONFLICT;應複製 + 略過 = 全部",
            p["should"] == sum(p["counts"].get(k, 0) for k in ("COPY", "SAME", "CONFLICT")) and p["should"] + p["skipped"] == len(p["rows"]))
        a = apply_plan(p, dest, via)
        chk("⑧ apply:檔落到位、內容一致;目標根原有檔不動;衝突檔不動",
            (dest / "02_VDF/functional modules/VDF/engine/E_v0102.py").read_text(encoding="utf-8") == "b"
            and (dest / "_archive/functional modules/VDF/engine/E_v0101.py").read_text(encoding="utf-8") == "a"
            and (dest / "Activate-VIA.ps1").read_text(encoding="utf-8") == "operator"
            and (dest / "03_VRN/functional modules/VRN/R.py").read_text(encoding="utf-8") == "someone else"
            and a["counts"].get("COPIED", 0) == a["copied"] >= 5 and (dest / MANIFEST_REL).is_file())
        chk("⑨ 沒有殘留暫存檔", not [x for x in dest.rglob(".split_*")] and not [x for x in dest.rglob(".manifest_*")])
        p2 = build_plan(repo, dest)
        chk("⑩ 再跑一次:全部同內容略過,0 檔要複製(冪等)", p2["counts"].get("COPY", 0) == 0 and p2["counts"].get("SAME", 0) == a["copied"])
        (via / "functional modules/VDF/engine/E_v0102.py").write_text("b2", encoding="utf-8")
        for c in (["add", "-A", "--", f"{VIA}/functional modules/VDF"], ["commit", "-q", "-m", "y"]):
            subprocess.run(["git", "-C", str(repo), *c], check=True, env=env, capture_output=True)
        p3 = build_plan(repo, dest)
        st3 = {r["src"]: r["state"] for r in p3["rows"]}
        chk("⑪ 倉內提交了新內容 → 本工具上一輪寫的檔可更新(COPY),不是衝突", st3["functional modules/VDF/engine/E_v0102.py"] == "COPY")
        apply_plan(p3, dest, via)
        rep = "VIA_Reports/rep.json"
        chk("⑮ --no-reports:已追蹤的報表也不列、不複製(PR #895 Codex P2)",
            rep not in {r["src"] for r in build_plan(repo, dest, reports=False)["rows"]})
        vf = "functional modules/VDF/engine/E_v0102.py"
        (via / vf).write_text("b3-dirty", encoding="utf-8")         # 改了沒提交 → 這輪略過
        p4 = apply_plan(build_plan(repo, dest), dest, via)
        mrows = json.loads((dest / MANIFEST_REL).read_text(encoding="utf-8"))["rows"]
        kept = [r for r in mrows if r["dest"] == "02_VDF/" + vf]
        for c in (["add", "-A", "--", f"{VIA}/functional modules/VDF"], ["commit", "-q", "-m", "z"]):
            subprocess.run(["git", "-C", str(repo), *c], check=True, env=env, capture_output=True)
        st5 = {r["src"]: r["state"] for r in build_plan(repo, dest)["rows"]}
        chk("⑯ 某輪略過(未提交)的檔,本工具的紀錄照留;提交後下一輪 = COPY 不是 CONFLICT(PR #895 Codex P2)",
            {r["src"]: r["state"] for r in p4["rows"]}[vf] == "SKIP" and len(kept) == 1 and kept[0].get("carried")
            and st5[vf] == "COPY")
        (dest / "03_VRN/functional modules/VRN/R.py").write_text("r", encoding="utf-8")   # 操作員自己放的檔,剛好同內容
        p6 = apply_plan(build_plan(repo, dest), dest, via)
        r6 = {r["src"]: r for r in p6["rows"]}["functional modules/VRN/R.py"]
        (via / "functional modules/VRN/R.py").write_text("r2", encoding="utf-8")
        for c in (["add", "-A", "--", f"{VIA}/functional modules/VRN/R.py"], ["commit", "-q", "-m", "w"]):
            subprocess.run(["git", "-C", str(repo), *c], check=True, env=env, capture_output=True)
        st7 = {r["src"]: r["state"] for r in build_plan(repo, dest)["rows"]}
        chk("⑰ 目標原本就有同內容的別人檔 = SAME 但不算本工具的;來源改了提交後 = CONFLICT,不覆寫(PR #895 Codex P2)",
            r6["state"] == "SAME" and not r6.get("owned") and st7["functional modules/VRN/R.py"] == "CONFLICT"
            and (dest / "03_VRN/functional modules/VRN/R.py").read_text(encoding="utf-8") == "r")
    real_via = find_repo(Path(__file__).resolve().parent) / VIA
    with contextlib.redirect_stdout(io.StringIO()):
        rc_in = main(["plan", "--dest", str(real_via / "_split_probe_never_written")])
    chk("⑫ 目標在倉裡面 = 拒絕(rc 2)、零寫入", rc_in == 2 and not (real_via / "_split_probe_never_written").exists())
    chk("⑬ 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑭ 第 3 行加速器橋標記 · 沒有本機絕對路徑 · 不碰 TA-Lib", src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE")
        and not re.search(r"[A-Za-z]:\\\\Users", src) and not re.search(r"^\s*(import|from)\s+talib", src, re.M))
    good = all(ok)
    print(f"  [計] VIA_SystemSplitCopy v0100 {sum(ok)}/{len(ok)} · {'PASS' if good else 'FAIL'}")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
