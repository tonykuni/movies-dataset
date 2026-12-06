#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_HostBoot v0111 — 薄尾(v0100–v0110 一字不動):新增 testloop 動詞 = 主機自動測試迴圈 + 回饋推送(VCGC-REQ365)

操作員 2026-12-06:「Generate a Ps code to handle all of the above and authorize you to connect PS in my pc and proceed
with the following testing automatically, and you could get a feedback and modify test most till I'll put it perfect」。
雲端工作階段連不到主機(Remote Control 資料夾清單一直是空的),所以改成主機自己跑、把摘要推回 GitHub,AI 讀摘要再修:

  每一輪(都用各系統自己的入口,子行程,不 import 他系統):
    ⓪ 同步:git fetch + pull --ff-only main(不在 main 且有改動 → 不切換、停下回報;不 reset、不 stash)
    ① VRN extract --dir <樣本夾>(輸出改到 TEMP:VIA_VRN_EXTRACT_OUT,倉內輸出不動)
    ② VIA_SystemSplitCopy plan(乾跑,零寫入)
    ③ VIA_DailyBackup check(唯讀)
  回饋:FEEDBACK_latest.json / .md + R<時間>.json,只有判決行(rc · 秒數 · [計] / [YEL] / [RED] / 進度行 · 失敗尾 20 行);
        本機路徑一律換成 <repo> / <samples> / <home>;研報內容、表格數值、資料檔一律不帶(資料邊界)。
        以 git 底層指令(hash-object · mktree · commit-tree)推到 origin/host-feedback/testloop,
        不動工作樹、不動索引、不動 main;--no-push 只寫本機 TEMP。
  一輪跑完:本輪自己改到的已追蹤檔先備份到 TEMP 再還原(下一輪 pull 才不被擋;收據點名)。
  迴圈:每 --every 秒(預設 300)看一次 origin/main;main 有新提交(AI 修好合併)→ 自動再跑一輪;
        --rounds(預設 12)或 --hours(預設 8)到就停;--once 只跑一輪;Ctrl+C 隨時停。
  長跑心跳:子行程每 30 秒至少印一行。同意閘不在本檔設;零 TA-Lib;容器跑的結果照實標「容器」。

同步前清路(2026-12-06 主機實錄:pull 被 VRN_NUMBER_REQUEST_latest.json · BACKUP_CARD_latest.md 的改動與
  未追蹤的 VRN_Asset_Register_v0106 / v0107 擋下):工具收據檔(*_latest.* · VIA_Reports/ · docs/handoff/backup/)先備份到 TEMP 再還原;
  未追蹤擋路檔同內容移除、不同內容搬到備份;其他已追蹤改動一律不碰,點名後停。
引導模式:本檔從 TEMP 單獨起(旁邊沒有前版)→ 只做同步,再交給倉裡的 VIA_HostBoot 尾版、原參數照傳;
  倉裡還沒有本版(PR 未合併)→ 紅,照實說。
用法(PS 一行;作業系統自己的 python):
  python <本檔> --repo <倉> testloop --samples <樣本夾> [--once] [--every 300] [--rounds 12] [--hours 8] [--no-push]
其他動詞(up …)照 v0110。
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
    VIA_ACCEL = None  # graceful:載不到時總燈最好只到黃
# ===== [VIA:ACCEL-BRIDGE:END] =====
import argparse
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

FAMILY = "VIA_HostBoot"
VERSION = "v0111"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve()
VIA_REL = "VeritasIntelligenceAnalytics"
DEFAULT_REF = "host-feedback/testloop"
KEEP_ROUNDS = 40
BEAT = 30


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


_BELOW = [p for p in HERE.parent.glob(FAMILY + "_v[0-9][0-9][0-9][0-9].py") if 0 <= _vnum(p) < _vnum(HERE)]
PRIOR = None          # 從 TEMP 單獨起(旁邊沒有前版)= 引導模式:只同步倉,再交給倉裡的尾版跑
if _BELOW:
    PRIOR_PATH = max(_BELOW, key=_vnum)
    _spec = importlib.util.spec_from_file_location(f"{FAMILY}_prior_for_{VERSION}", PRIOR_PATH)
    PRIOR = importlib.util.module_from_spec(_spec)
    sys.modules[_spec.name] = PRIOR
    _spec.loader.exec_module(PRIOR)
    say = PRIOR.say
else:
    def say(msg: str) -> None:
        print(f"[{TAG}] {msg}", flush=True)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__") or PRIOR is None:
        raise AttributeError(name)
    return getattr(PRIOR, name)


# ---------------------------------------------------------------- git
def g(repo: Path, *a, data=None, env=None, timeout=300):
    """git 子行程;data 給 bytes 就走 stdin。回 (rc, stdout 文字, stderr 文字)。"""
    p = subprocess.run(["git", "-C", str(repo), *a], input=data, capture_output=True, timeout=timeout,
                       env={**os.environ, **(env or {})})
    dec = lambda b: (b or b"").decode("utf-8", "replace").strip()  # noqa: E731
    return p.returncode, dec(p.stdout), dec(p.stderr)


def tracked_dirty(repo: Path) -> set:
    """已追蹤且有改動的檔(-z:不剝前導空白、不加引號,中文檔名照原字)。"""
    p = subprocess.run(["git", "-C", str(repo), "status", "--porcelain=v1", "-z", "--untracked-files=no"], capture_output=True)
    if p.returncode:
        return set()
    parts, out, i = p.stdout.decode("utf-8", "replace").split("\0"), set(), 0
    while i < len(parts):
        ent = parts[i]
        if len(ent) > 3:
            out.add(ent[3:])
            if ent[0] in "RC":          # 改名 / 複製:下一段是舊名
                i += 1
        i += 1
    return out


def untracked(repo: Path) -> set:
    """未追蹤、未被 .gitignore 擋的檔(只點名,不刪)。"""
    p = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--others", "--exclude-standard"], capture_output=True)
    return {x for x in p.stdout.decode("utf-8", "replace").split("\0") if x} if p.returncode == 0 else set()


RECEIPT_RX = re.compile(r"_latest\.(json|jsonl|md|html|csv|txt)$|(^|/)VIA_Reports/|/docs/handoff/backup/")


def _backup(repo: Path, rels: list, bkdir: Path) -> None:
    for rel in rels:
        src = repo / rel
        if src.is_file():
            dst = bkdir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def clear_way(repo: Path, target: str, bkdir: Path) -> tuple:
    """同步前清路:工具寫的收據檔(*_latest.* · VIA_Reports/ · docs/handoff/backup/)有改動 → 備份後還原;
    未追蹤卻擋住快轉的檔:跟目標一模一樣 → 移除,不一樣 → 搬到備份夾(不刪)。其他已追蹤改動一律不碰、回報。
    回 (ok, 說明列, 擋路的其他改動)。"""
    notes, dirty = [], sorted(tracked_dirty(repo))
    receipts = [x for x in dirty if RECEIPT_RX.search(x)]
    others = [x for x in dirty if x not in receipts]
    if others:
        return False, notes, others
    if receipts:
        _backup(repo, receipts, bkdir / "tracked")
        rc, _, err = g(repo, "restore", "--source=HEAD", "--staged", "--worktree", "--", *receipts)
        if rc:
            return False, notes + ["還原收據檔失敗:" + err[-160:]], []
        notes.append(f"工具收據檔 {len(receipts)} 個:已備份再還原(" + ", ".join(Path(x).name for x in receipts[:6]) + ")")
    ut = untracked(repo)
    if ut:
        rc, out, _ = g(repo, "ls-tree", "-r", "--name-only", "-z", target)
        hits = [x for x in out.split("\0") if x and x in ut]
        for rel in hits:
            same = g(repo, "hash-object", "--", rel)[1] == g(repo, "rev-parse", f"{target}:{rel}")[1]
            if same:
                (repo / rel).unlink()
            else:
                dst = bkdir / "untracked" / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(repo / rel), str(dst))
        if hits:
            notes.append(f"擋路的未追蹤檔 {len(hits)} 個:同內容移除、不同內容搬到備份(" + ", ".join(Path(x).name for x in hits[:6]) + ")")
    return True, notes, []


def sync(repo: Path, branch: str = "main", bkdir: Path = None) -> tuple:
    """回 (ok, note, head)。只 fast-forward;不 reset、不 stash;先清工具收據與擋路檔(都先備份),其他改動不碰。"""
    rc, cur, err = g(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if rc:
        return False, "不是 git 倉:" + err[:120], ""
    rc, _, err = g(repo, "fetch", "-q", "origin", branch)
    if rc:
        return False, "fetch 失敗:" + err[-160:], ""
    bkdir = bkdir or Path(tempfile.gettempdir()) / "via_testloop" / "pre_sync_backup" / time.strftime("%Y%m%d_%H%M%S")
    ok, notes, others = clear_way(repo, f"origin/{branch}", bkdir)
    if not ok:
        return False, (f"分支 {cur} 有 {len(others)} 個不是工具收據的已追蹤改動,沒有碰:" + ", ".join(others[:8])
                       + "(先自己提交或還原)") if others else "; ".join(notes), ""
    if cur != branch:
        rc, _, err = g(repo, "switch", "-q", branch)
        if rc:
            return False, f"切到 {branch} 失敗:" + err[-160:], ""
    rc, _, err = g(repo, "merge", "--ff-only", "-q", f"origin/{branch}")
    if rc:
        return False, "pull --ff-only 失敗(本機 main 有 origin 沒有的提交?):" + err[-200:], ""
    extra = (" · " + " · ".join(notes) + f" · 備份 {bkdir}") if notes else ""
    return True, f"{branch} 已同步" + (f"(從 {cur} 切回)" if cur != branch else "") + extra, g(repo, "rev-parse", "HEAD")[1]


def remote_head(repo: Path, branch: str = "main") -> str:
    rc, out, _ = g(repo, "ls-remote", "origin", f"refs/heads/{branch}", timeout=60)
    return out.split()[0] if rc == 0 and out else ""


def _ident(repo: Path) -> dict:
    env = {}
    if not g(repo, "config", "user.name")[1]:
        env.update(GIT_AUTHOR_NAME="VIA HostBoot", GIT_COMMITTER_NAME="VIA HostBoot")
    if not g(repo, "config", "user.email")[1]:
        env.update(GIT_AUTHOR_EMAIL="via-hostboot@localhost", GIT_COMMITTER_EMAIL="via-hostboot@localhost")
    return env


def push_feedback(repo: Path, ref: str, files: dict, msg: str) -> tuple:
    """底層指令建一個提交推到 origin/<ref>;不動工作樹、索引、目前分支。回 (ok, note)。"""
    entries, parent = {}, None
    if g(repo, "fetch", "-q", "origin", f"refs/heads/{ref}")[0] == 0:
        parent = g(repo, "rev-parse", "FETCH_HEAD")[1]
        for ln in g(repo, "ls-tree", parent)[1].splitlines():
            meta, _, name = ln.partition("\t")
            if meta.split()[1:2] == ["blob"]:
                entries[name] = ln
    for name, data in files.items():
        rc, sha, err = g(repo, "hash-object", "-w", "--stdin", data=data)
        if rc:
            return False, "hash-object 失敗:" + err[:120]
        entries[name] = f"100644 blob {sha}\t{name}"
    rounds = sorted(n for n in entries if re.match(r"R\d", n))
    for old in rounds[:-KEEP_ROUNDS]:
        entries.pop(old)
    rc, tree, err = g(repo, "mktree", data=("\n".join(entries.values()) + "\n").encode("utf-8"))
    if rc:
        return False, "mktree 失敗:" + err[:120]
    rc, commit, err = g(repo, "commit-tree", tree, *(["-p", parent] if parent else []), "-m", msg, env=_ident(repo))
    if rc:
        return False, "commit-tree 失敗:" + err[:120]
    rc, _, err = g(repo, "push", "-q", "origin", f"{commit}:refs/heads/{ref}", timeout=180)
    return (True, f"origin/{ref} @ {commit[:9]}") if rc == 0 else (False, "push 失敗:" + err[-200:])


# ---------------------------------------------------------------- steps
def tail(folder: Path, family: str):
    hits = [p for p in folder.glob(family + "_v[0-9][0-9][0-9][0-9].py")]
    return max(hits, key=_vnum) if hits else None


def plan_steps(via: Path, samples: Path, out: Path, py: str) -> list:
    """回 [(key, 標題, argv 或 None, env, 缺件說明)]。"""
    ai = via / "docs" / "handoff" / "ai"
    vrn = tail(via / "functional modules" / "VRN", "VRN_SystemManager")
    split = tail(ai, "VIA_SystemSplitCopy")
    bak = tail(ai, "VIA_DailyBackup")
    ext = out / "vrn_extract"
    rows = [("VRN", "① VRN extract(樣本夾)", vrn and [py, "-X", "utf8", str(vrn), "extract", "--dir", str(samples)],
             {"VIA_VRN_EXTRACT_OUT": str(ext)}, "VRN_SystemManager 不在(先 git pull)"),
            ("SPLIT", "② 分家複製 plan(乾跑)", split and [py, "-X", "utf8", str(split), "plan"], {},
             "VIA_SystemSplitCopy 不在(先 git pull)"),
            ("BACKUP", "③ 備份 check(唯讀)", bak and [py, "-X", "utf8", str(bak), "check"], {},
             "VIA_DailyBackup 不在(先 git pull)")]
    if not samples.is_dir():
        rows[0] = (rows[0][0], rows[0][1], None, {}, "樣本夾不在:<samples>")
    return rows


def _kill_tree(p) -> None:
    """整棵子行程樹停掉(Codex P2 · #896):POSIX 殺整個行程群組;Windows taskkill /T。等它真的結束。"""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        p.kill()
    except OSError:
        pass
    p.wait()


def run_step(argv: list, env: dict, cwd: Path, timeout: int, title: str, beat: int = BEAT, log=say) -> tuple:
    """子行程跑一支(自成行程群組);每 beat 秒至少印一行心跳;逾時或 Ctrl+C 連子孫一起停掉(逾時 rc 124)。
    回 (rc, 全部輸出行, 秒數)。"""
    t0, lines = time.time(), []
    grp = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
    p = subprocess.Popen(argv, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", **env}, **grp)

    def pump():
        for b in iter(p.stdout.readline, b""):
            lines.append(b.decode("utf-8", "replace").rstrip("\r\n"))
    th = threading.Thread(target=pump, daemon=True)
    th.start()
    last = time.time()
    try:
        while p.poll() is None:
            time.sleep(0.2)
            now = time.time()
            if now - t0 > timeout:
                _kill_tree(p)
                th.join(5)
                return 124, lines + [f"[RED] 逾時 {timeout}s,已連子行程一起停掉"], round(time.time() - t0, 1)
            if now - last >= beat:
                log(f"… {title} 還在跑 {int(now - t0)}s · 已 {len(lines)} 行")
                last = now
    except KeyboardInterrupt:
        _kill_tree(p)
        raise
    th.join(5)
    return p.returncode, lines, round(time.time() - t0, 1)


# 上傳回饋只收「判決行」:行首是各入口自己的狀態標記(白名單)。VRN 的 ↳ 問題行(可能帶財務數值)、
# 任意尾行一律不上傳;完整日誌只留主機 <out>(Codex P1 · #896)。
KEEP_RX = re.compile(r"^\s*(?:\[(?:計|進度[^\]]*|OK|YEL|YELLOW|GREEN|RED|FAIL|CONFLICT|FAILED|注|灰|變|引擎戳)\]|總判|三數)"
                     r"|^[A-Za-z][A-Za-z0-9_]* v\d{4}\b")   # 工具自己的總判行(例:VIA_SystemSplitCopy v0100 plan · YELLOW · …)
_VERDICT_HEAD = re.compile(r"^[A-Za-z][A-Za-z0-9_]* v\d{4}\b")
_EXC_RX = re.compile(r"^([A-Za-z_][\w.]*(?:Error|Exception|Interrupt|Exit))\b")
_FRAME_RX = re.compile(r'^\s*File "([^"]+)", line (\d+), in (\S+)\s*$')


def lamp_of(rc: int, lines: list) -> str:
    if rc not in (0, 2):
        return "RED"
    stat = [x for x in lines if re.search(r"\[計\]|總判|\[(?:RED|FAIL|FAILED|YEL|YELLOW|CONFLICT)\]", x) or _VERDICT_HEAD.match(x)]
    if any(re.search(r"\[(?:RED|FAIL|FAILED)\]|總判\S*\s*RED|·\s*RED\b", x) for x in stat):
        return "RED"
    if rc == 2 or any(re.search(r"\[(?:YEL|YELLOW|CONFLICT)\]|\bYELLOW\b", x) for x in stat):
        return "YELLOW"
    return "GREEN"


def sanitize(text: str, subs: list) -> str:
    """本機路徑換成記號(長的先換;正反斜線兩種寫法;Windows 不分大小寫)。"""
    for real, token in sorted(((str(r), t) for r, t in subs if r), key=lambda x: -len(x[0])):
        for form in {real, real.replace("\\", "/"), real.replace("/", "\\")}:
            text = re.sub(re.escape(form), token, text, flags=re.I)
    text = re.sub(r"[A-Za-z]:[\\/]+Users[\\/]+[^\\/\s\"']+", "<home>", text)
    return re.sub(r"/(?:home|Users)/[^/\s\"']+", "<home>", text)


def summarize(lines: list, rc: int) -> list:
    """上傳用摘要:白名單判決行;失敗時另附「程式位置 + 例外類別」(不附例外訊息、不附原始尾行)。"""
    kept = [x for x in lines if KEEP_RX.match(x) and "↳" not in x][:160]
    if rc not in (0, 2):
        diag = []
        for x in lines:
            m = _FRAME_RX.match(x)
            if m:
                diag.append(f'  File "{m.group(1)}", line {m.group(2)}, in {m.group(3)}')
                continue
            e = _EXC_RX.match(x.strip())
            if e:
                diag.append(f"{e.group(1)}(訊息只留本機)")
        kept += ["--- 失敗診斷:只有程式位置與例外類別;原始輸出只留本機 <out> ---"] + diag[-12:]
    return kept


def restore_touched(repo: Path, before: set, out: Path) -> list:
    """本輪自己改到的已追蹤檔:先備份到 out/touched 再還原。回檔名清單。"""
    touched = sorted(tracked_dirty(repo) - before)
    for rel in touched:
        src = repo / rel
        if src.is_file():
            dst = out / "touched" / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    if touched:
        g(repo, "restore", "--", *touched)
    return touched


def md_of(pack: dict) -> str:
    z = {"GREEN": "綠", "YELLOW": "黃", "RED": "紅", "GRAY": "灰"}
    out = [f"# 主機測試回饋 · 第 {pack['round']} 輪 · {pack['at']}", "",
           f"- 工具 {pack['tool']} · main @ {pack['head'][:9]} · 總燈 **{z.get(pack['lamp'], pack['lamp'])}** · 加速器 {'載到' if pack['accel'] else '沒載到'}",
           f"- 本輪改到又還原的已追蹤檔 {len(pack['touched'])}:{', '.join(pack['touched'][:8]) or '無'}",
           f"- 本輪新出現的未追蹤檔 {len(pack.get('new_untracked', []))}:{', '.join(pack.get('new_untracked', [])[:8]) or '無'}(只點名,不刪)", ""]
    for s in pack["steps"]:
        out += [f"## {s['title']} · {z.get(s['lamp'], s['lamp'])} · rc {s['rc']} · {s['secs']}s", "```"] + s["lines"] + ["```", ""]
    return "\n".join(out) + "\n"


def one_round(repo: Path, samples: Path, n: int, head: str, py: str, timeout: int, outroot: Path, beat: int = BEAT) -> dict:
    via = repo / VIA_REL
    stamp = time.strftime("%Y%m%d_%H%M%S")
    out = outroot / f"R{stamp}"
    out.mkdir(parents=True, exist_ok=True)
    subs = [(repo, "<repo>"), (samples, "<samples>"), (out, "<out>"), (Path.home(), "<home>")]
    before = tracked_dirty(repo)
    untracked0 = untracked(repo)
    steps = []
    for key, title, argv, env, missing in plan_steps(via, samples, out, py):
        if not argv:
            steps.append({"key": key, "title": title, "lamp": "GRAY", "rc": None, "secs": 0, "lines": [sanitize(missing, subs)]})
            say(f"[灰] {title} · {missing}")
            continue
        say(f"▶ {title}")
        rc, lines, secs = run_step(argv, env, repo, timeout, title, beat)
        (out / f"{key}.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
        lamp = lamp_of(rc, lines)
        steps.append({"key": key, "title": title, "lamp": lamp, "rc": rc, "secs": secs,
                      "lines": [sanitize(x, subs)[:300] for x in summarize(lines, rc)]})
        say(f"  {lamp} · rc {rc} · {secs}s")
    touched = restore_touched(repo, before, out)
    new_files = sorted(untracked(repo) - untracked0)
    order = ["RED", "YELLOW", "GRAY", "GREEN"]
    lamp = min((s["lamp"] for s in steps), key=order.index) if steps else "GRAY"
    if VIA_ACCEL is None and lamp == "GREEN":
        lamp = "YELLOW"
    pack = {"tool": TAG, "round": n, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "head": head, "lamp": lamp,
            "accel": VIA_ACCEL is not None, "touched": [sanitize(t, subs) for t in touched],
            "new_untracked": [sanitize(t, subs) for t in new_files][:50], "steps": steps,
            "local_out": "<out>(主機 TEMP;完整日誌只留本機)", "boundary": "只有判決行;研報內容與數值不出本機"}
    (out / "FEEDBACK.json").write_text(json.dumps(pack, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "FEEDBACK.md").write_text(md_of(pack), encoding="utf-8")
    pack["_out"] = str(out)
    pack["_stamp"] = stamp
    return pack


def testloop(repo: Path, a: list) -> int:
    ap = argparse.ArgumentParser(prog=f"{HERE.name} --repo <倉> testloop")
    ap.add_argument("--samples", default=None, help="樣本夾(預設 <倉>/測試項目/測試項目)")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--every", type=int, default=300)
    ap.add_argument("--rounds", type=int, default=12)
    ap.add_argument("--hours", type=float, default=8.0)
    ap.add_argument("--timeout", type=int, default=3600, help="每一步上限秒數")
    ap.add_argument("--no-push", action="store_true")
    ap.add_argument("--no-sync", action="store_true", help="不 fetch / pull(只測本機現況)")
    ap.add_argument("--ref", default=DEFAULT_REF)
    ap.add_argument("--python", default=sys.executable)
    ap.add_argument("--outroot", default=None)
    o = ap.parse_args(a)
    samples = Path(o.samples).expanduser().resolve() if o.samples else repo / "測試項目" / "測試項目"
    outroot = Path(o.outroot) if o.outroot else Path(tempfile.gettempdir()) / "via_testloop"
    say(f"{TAG} · testloop · 加速器 {'載到' if VIA_ACCEL is not None else '沒載到(黃)'} · 樣本夾 {'在' if samples.is_dir() else '不在'}"
        f" · 回饋 {'不推(--no-push)' if o.no_push else 'origin/' + o.ref} · 每 {o.every}s 看 main · 最多 {o.rounds} 輪 / {o.hours} 小時")
    t0, n, last, lamp = time.time(), 0, None, "GRAY"
    while True:
        n += 1
        if o.no_sync:
            ok, note, head = True, "不同步(--no-sync)", g(repo, "rev-parse", "HEAD")[1]
        else:
            ok, note, head = sync(repo)
        say(f"⓪ 同步 · {note}" + (f" · main @ {head[:9]}" if head else ""))
        if not ok:
            pack = {"tool": TAG, "round": n, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "head": "", "lamp": "RED",
                    "accel": VIA_ACCEL is not None, "touched": [], "boundary": "只有判決行",
                    "steps": [{"key": "SYNC", "title": "⓪ 同步", "lamp": "RED", "rc": 1, "secs": 0,
                               "lines": [sanitize(note, [(repo, "<repo>"), (Path.home(), "<home>")])]}]}
            if not o.no_push:
                body = json.dumps(pack, ensure_ascii=False, indent=1).encode("utf-8")
                say("回饋 · " + push_feedback(repo, o.ref, {"FEEDBACK_latest.json": body,
                                                           "FEEDBACK_latest.md": md_of(pack).encode("utf-8")},
                                             f"testloop R{n} RED sync")[1])
            say("[RED] 同步失敗,停下;照上面那行處理後再跑")
            return 1
        pack = one_round(repo, samples, n, head, o.python, o.timeout, outroot)
        lamp, last = pack["lamp"], head
        say("本輪 · " + " · ".join(f"{s['key']} {s['lamp']}" for s in pack["steps"]) + f" · 總燈 {lamp} · 本機收據 {pack['_out']}")
        if not o.no_push:
            pub = {k: v for k, v in pack.items() if not k.startswith("_")}
            body = json.dumps(pub, ensure_ascii=False, indent=1).encode("utf-8")
            ok2, note2 = push_feedback(repo, o.ref, {"FEEDBACK_latest.json": body, "FEEDBACK_latest.md": md_of(pub).encode("utf-8"),
                                                    f"R{pack['_stamp']}.json": body}, f"testloop R{n} {lamp} main@{head[:9]}")
            say(("回饋已推 → " if ok2 else "[YEL] 回饋沒推上:") + note2)
        if o.once or n >= o.rounds or time.time() - t0 > o.hours * 3600:
            break
        say(f"等 main 有新提交(AI 修好合併後自動再跑)· 每 {o.every}s 看一次 · Ctrl+C 停")
        while True:
            time.sleep(max(5, o.every))
            if time.time() - t0 > o.hours * 3600:
                say(f"到 {o.hours} 小時上限,停")
                return {"GREEN": 0, "YELLOW": 2}.get(lamp, 1)
            rh = remote_head(repo)
            if rh and rh != last:
                say(f"main 有新提交 {rh[:9]} → 第 {n + 1} 輪")
                break
            say(f"… 等 main · 已 {int((time.time() - t0) / 60)} 分 · main @ {(rh or last)[:9]} 沒變")
    say(f"testloop 結束 · {n} 輪 · 最後總燈 {lamp}")
    return {"GREEN": 0, "YELLOW": 2}.get(lamp, 1)


def bootstrap(repo: Path, rest: list) -> int:
    """引導模式(本檔從 TEMP 起、旁邊沒有前版):先同步倉,再交給倉裡的 VIA_HostBoot 尾版跑 testloop。"""
    ok, note, head = sync(repo)
    say(f"引導 · ⓪ 同步 · {note}" + (f" · main @ {head[:9]}" if head else ""))
    if not ok:
        say("[RED] 同步失敗,停下;照上面那行處理後再跑")
        return 1
    ai = repo / VIA_REL / "docs" / "handoff" / "ai"
    tails = [p for p in ai.glob(FAMILY + "_v[0-9][0-9][0-9][0-9].py")]
    t = max(tails, key=_vnum) if tails else None
    if t is None or _vnum(t) < _vnum(HERE):
        say(f"[RED] 倉裡的 {FAMILY} 尾版是 {t.name if t else '不在'},還沒有 {VERSION}(PR 還沒合進 main)")
        return 1
    say(f"交給倉裡的尾版 {t.name}")
    return subprocess.run([sys.executable, "-X", "utf8", str(t), "--repo", str(repo), "testloop", *rest]).returncode


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if "testloop" not in a:
        if PRIOR is None:
            say("[RED] 引導模式只收 testloop(其他動詞請從倉裡的尾版跑)")
            return 1
        return PRIOR.main(a)
    i = a.index("testloop")
    head, rest = a[:i], a[i + 1:]
    if "--repo" not in head:
        say("[RED] 要 --repo <倉>")
        return 1
    repo = Path(head[head.index("--repo") + 1]).expanduser().resolve()
    if not (repo / VIA_REL).is_dir():
        say(f"[RED] 不是 VIA 倉:{repo}")
        return 1
    try:
        if PRIOR is None:
            return bootstrap(repo, rest)
        return testloop(repo, rest)
    except KeyboardInterrupt:
        say("Ctrl+C · 停")
        return 130


# ---------------------------------------------------------------- selftest
def _git_init(d: Path, *a):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(d), *a], check=True, capture_output=True)


def _fake_repo(td: Path) -> tuple:
    """暫存夾造 origin(bare)+ 本機 clone + 假入口三支;回 (origin, repo, samples)。"""
    origin, repo = td / "origin.git", td / "repo"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(repo)], check=True, capture_output=True)
    via = repo / VIA_REL
    (via / "functional modules" / "VRN").mkdir(parents=True)
    (via / "docs" / "handoff" / "ai").mkdir(parents=True)
    stamp = via / "stamp.json"
    stamp.write_text("{}\n", encoding="utf-8")
    (via / "functional modules" / "VRN" / "VRN_SystemManager_v0001.py").write_text(
        "import os,sys,pathlib\n"
        "pathlib.Path(__file__).resolve().parents[2].joinpath('stamp.json').write_text('{\"t\":1}\\n')\n"
        "pathlib.Path(__file__).resolve().parents[2].joinpath('new_by_round.txt').write_text('x')\n"
        "print('  [進度 1/1] READ · a.pdf')\nprint('  [YEL] REVIEW · b.pdf · ' + os.environ.get('VIA_VRN_EXTRACT_OUT','?'))\n"
        "print('[計] extract 檔 2 · READ 1 REVIEW 1 · YELLOW')\nprint('payload-line-not-kept')\n", encoding="utf-8")
    (via / "docs" / "handoff" / "ai" / "VIA_SystemSplitCopy_v0001.py").write_text(
        "print('[計] 應複製 3 · 略過 1')\n", encoding="utf-8")
    (via / "docs" / "handoff" / "ai" / "VIA_DailyBackup_v0001.py").write_text(
        "import sys\nprint('[RED] gate down');sys.exit(1)\n", encoding="utf-8")
    _git_init(repo, "add", "-A")
    _git_init(repo, "commit", "-q", "-m", "init")
    _git_init(repo, "push", "-q", "origin", "main")
    samples = td / "samples"
    samples.mkdir()
    return origin, repo, samples


def selftest() -> int:
    ok, bad = [], []

    def chk(name, cond, note=""):
        (ok if cond else bad).append(name)
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    import ast
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    imports = {n.name for x in ast.walk(tree) if isinstance(x, ast.Import) for n in x.names}
    chk("① 第 3 行橋標記 · 語法樹匯入 VIA_SuperAccel_Module · 執行時載到", src.splitlines()[2].strip() == "# [VIA:ACCEL-BRIDGE:v0111]"
        and "VIA_SuperAccel_Module" in imports and VIA_ACCEL is not None)
    chk("② 燈:rc 0 無黃 = 綠 · [計] 帶 YELLOW = 黃 · [RED] = 紅 · rc 1 = 紅 · rc 2 = 黃",
        lamp_of(0, ["[計] ok"]) == "GREEN" and lamp_of(0, ["[計] x · YELLOW"]) == "YELLOW"
        and lamp_of(0, ["[RED] gate"]) == "RED" and lamp_of(1, ["[計] ok"]) == "RED" and lamp_of(2, []) == "YELLOW")
    drv, bs = "C" + ":", chr(92)              # 範例路徑在執行時才拼(檔內不留本機路徑字樣)
    sample = (bs.join([drv, "Users", "someone", "OneDrive", "x", "a.pdf"]) + " · " + "/".join([drv, "Users", "someone", "q"])
              + " · " + "/".join(["", "home", "bob", "z"]) + " · " + bs.join(["D" + ":", "R", "VeritasIntelligenceAnalytics", "f.py"]))
    s = sanitize(sample, [(bs.join(["D" + ":", "R"]), "<repo>")])
    chk("③ 路徑去本機:倉 · 家目錄(正反斜線)全換掉", "someone" not in s and "bob" not in s and "<repo>" in s and bs.join(["D" + ":", "R"]) not in s, s)
    beats = []
    rc, lines, _ = run_step([sys.executable, "-c", "import time;print('a',flush=True);time.sleep(2.5);print('b')"], {}, HERE.parent,
                            30, "t", beat=1, log=beats.append)
    rc2, lines2, _ = run_step([sys.executable, "-c", "import time;time.sleep(30)"], {}, HERE.parent, 1, "t2", beat=60, log=beats.append)
    chk("④ 子行程:心跳每 beat 秒至少一行 · 輸出全收 · 逾時停掉 rc 124", rc == 0 and lines == ["a", "b"] and len(beats) >= 1
        and rc2 == 124 and "逾時" in lines2[-1], f"心跳 {len(beats)}")
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        origin, repo, samples = _fake_repo(td)
        head0 = g(repo, "rev-parse", "HEAD")[1]
        r1 = push_feedback(repo, "host-feedback/t", {"A.json": b"1", "R1.json": b"1"}, "m1")
        r2 = push_feedback(repo, "host-feedback/t", {"A.json": b"2", "R2.json": b"2"}, "m2")
        tip = g(origin, "rev-parse", "refs/heads/host-feedback/t")[1]
        names = g(origin, "ls-tree", "--name-only", tip)[1].split()
        par = g(origin, "rev-list", "--count", tip)[1]
        chk("⑤ 回饋推送:底層指令建提交 · 第二次接在第一次之上 · 舊回合檔保留 · 工作樹 / HEAD / 分支不動",
            r1[0] and r2[0] and names == ["A.json", "R1.json", "R2.json"] and par == "2"
            and g(origin, "show", f"{tip}:A.json")[1] == "2" and g(repo, "rev-parse", "HEAD")[1] == head0
            and not tracked_dirty(repo) and g(repo, "rev-parse", "--abbrev-ref", "HEAD")[1] == "main", f"{names} · 提交數 {par}")
        other = td / "other"
        subprocess.run(["git", "clone", "-q", str(origin), str(other)], check=True, capture_output=True)
        (other / "new.txt").write_text("n\n", encoding="utf-8")
        _git_init(other, "add", "-A")
        _git_init(other, "commit", "-q", "-m", "n")
        _git_init(other, "push", "-q", "origin", "main")
        rh = remote_head(repo)
        okk, note, head1 = sync(repo)
        chk("⑥ 同步:看得到 main 新提交 · fast-forward 到新頭", rh == head1 and head1 != head0 and okk and (repo / "new.txt").exists(), note)
        _git_init(repo, "switch", "-q", "-c", "side")
        (repo / "new.txt").write_text("dirty\n", encoding="utf-8")
        okb, noteb, _ = sync(repo)
        chk("⑦ 反控:別的分支有不是收據的改動 → 不切換、不還原、停下並點名", not okb and "沒有碰" in noteb and "new.txt" in noteb
            and (repo / "new.txt").read_text(encoding="utf-8") == "dirty\n", noteb)
        _git_init(repo, "checkout", "-q", "--", "new.txt")
        _git_init(repo, "switch", "-q", "main")
        pack = one_round(repo, samples, 1, head1, sys.executable, 60, td / "out")
        st = {x["key"]: x for x in pack["steps"]}
        vrn_lines = "\n".join(st["VRN"]["lines"])
        chk("⑧ 一輪:三步各自燈(VRN 黃 · 分家綠 · 備份紅)· 總燈紅 · 只帶判決行 · 輸出改到 TEMP 並去路徑",
            st["VRN"]["lamp"] == "YELLOW" and st["SPLIT"]["lamp"] == "GREEN" and st["BACKUP"]["lamp"] == "RED" and pack["lamp"] == "RED"
            and "payload-line-not-kept" not in vrn_lines and "<out>" in vrn_lines and str(td) not in json.dumps(
                {k: v for k, v in pack.items() if not k.startswith("_")}, ensure_ascii=False), pack["lamp"])
        chk("⑨ 本輪改到的已追蹤檔:先備份再還原(下一輪 pull 不被擋)· 收據點名 · 新出現的未追蹤檔只點名",
            pack["touched"] == [f"{VIA_REL}/stamp.json"] and not tracked_dirty(repo)
            and pack["new_untracked"] == [f"{VIA_REL}/new_by_round.txt"] and (repo / VIA_REL / "new_by_round.txt").exists()
            and (Path(pack["_out"]) / "touched" / VIA_REL / "stamp.json").read_text() == '{"t":1}\n', pack["touched"])
        rc_loop = main(["--repo", str(repo), "testloop", "--samples", str(samples), "--once", "--outroot", str(td / "o2")])
        fb = g(origin, "show", f"refs/heads/{DEFAULT_REF}:FEEDBACK_latest.json")[1]
        chk("⑩ 動詞入口:testloop --once 推回饋到 origin/host-feedback/testloop · rc 照總燈(紅 = 1)",
            rc_loop == 1 and json.loads(fb or "{}").get("round") == 1 and json.loads(fb)["head"] == g(repo, "rev-parse", "HEAD")[1])
        miss = plan_steps(repo / VIA_REL, td / "nope", td / "o3", sys.executable)
        chk("⑪ 樣本夾不在 → VRN 那步灰、照實寫原因(不猜)", miss[0][2] is None and "樣本夾不在" in miss[0][4])
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        origin, repo, samples = _fake_repo(td)
        rcp = [f"{VIA_REL}/docs/handoff/backup/BACKUP_CARD_latest.md", f"{VIA_REL}/c/VRN_NUMBER_REQUEST_latest.json"]
        for r in rcp:
            (repo / r).parent.mkdir(parents=True, exist_ok=True)
            (repo / r).write_text("v1\n", encoding="utf-8")
        _git_init(repo, "add", "-A")
        _git_init(repo, "commit", "-q", "-m", "receipts")
        _git_init(repo, "push", "-q", "origin", "main")
        other = td / "other"
        subprocess.run(["git", "clone", "-q", str(origin), str(other)], check=True, capture_output=True)
        for name, body in (("reg_v0107.json", "A"), ("reg_v0106.json", "C")):
            (other / VIA_REL / name).write_text(body, encoding="utf-8")
        _git_init(other, "add", "-A")
        _git_init(other, "commit", "-q", "-m", "regs")
        _git_init(other, "push", "-q", "origin", "main")
        _git_init(repo, "switch", "-q", "-c", "side")
        for r in rcp:
            (repo / r).write_text("tool rewrote\n", encoding="utf-8")
        (repo / VIA_REL / "reg_v0107.json").write_text("A", encoding="utf-8")
        (repo / VIA_REL / "reg_v0106.json").write_text("B", encoding="utf-8")
        bk = td / "bk"
        okc, notec, headc = sync(repo, bkdir=bk)
        chk("⑬ 主機實錄(2026-12-06):收據檔有改動 + 未追蹤擋路檔 → 收據備份後還原 · 同內容移除 · 不同內容搬備份 · 切回 main 快轉",
            okc and g(repo, "rev-parse", "--abbrev-ref", "HEAD")[1] == "main" and headc == g(origin, "rev-parse", "main")[1]
            and all((repo / r).read_text(encoding="utf-8") == "v1\n" for r in rcp)
            and (bk / "tracked" / rcp[0]).read_text(encoding="utf-8") == "tool rewrote\n"
            and (bk / "untracked" / VIA_REL / "reg_v0106.json").read_text(encoding="utf-8") == "B"
            and (repo / VIA_REL / "reg_v0106.json").read_text(encoding="utf-8") == "C"
            and not (bk / "untracked" / VIA_REL / "reg_v0107.json").exists() and not tracked_dirty(repo), notec[:120])
        solo = td / "solo"
        solo.mkdir()
        shutil.copy2(HERE, solo / HERE.name)
        p1 = subprocess.run([sys.executable, "-X", "utf8", str(solo / HERE.name), "--repo", str(repo), "testloop", "--once", "--no-push"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        (repo / VIA_REL / "docs" / "handoff" / "ai" / f"{FAMILY}_v0999.py").write_text(
            "import sys\nprint('HANDOFF ' + ' '.join(sys.argv[1:]))\n", encoding="utf-8")
        _git_init(repo, "add", "-A")
        _git_init(repo, "commit", "-q", "-m", "tail")
        _git_init(repo, "push", "-q", "origin", "main")
        (repo / rcp[1]).write_text("tool rewrote again\n", encoding="utf-8")
        p2 = subprocess.run([sys.executable, "-X", "utf8", str(solo / HERE.name), "--repo", str(repo), "testloop", "--once", "--no-push"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
        chk("⑭ 引導模式(從 TEMP 單獨起):倉裡沒有新尾版 → 紅、照實說 PR 還沒合;有 → 先清路同步再交給倉裡尾版原參數",
            p1.returncode == 1 and "還沒有" in p1.stdout and p2.returncode == 0
            and f"HANDOFF --repo {repo} testloop --once --no-push" in p2.stdout and not tracked_dirty(repo), (p1.stdout + p2.stdout)[-160:])
    chk("⑮ 燈:[YELLOW] 狀態行(VIA_DailyBackup check 的寫法)= 黃,不當綠",
        lamp_of(0, ["[YELLOW] VIA_DailyBackup check · changed 1"]) == "YELLOW" and lamp_of(0, ["[GREEN] ok"]) == "GREEN")
    split = ["VIA_SystemSplitCopy v0100 plan(乾跑,零寫入) · YELLOW · 倉 abc · 目標 <dest>", "  三數:應複製 3 · 衝突不覆寫 1",
             "  [CONFLICT] <dest>/a.py · 目標已有不同內容"]
    chk("⑱ 燈:工具自己的總判行(不帶方括號)· [CONFLICT] 列 = 黃,且上傳摘要保留總判與衝突列",
        lamp_of(0, split) == "YELLOW" and lamp_of(0, split[2:]) == "YELLOW" and summarize(split, 0) == split
        and lamp_of(0, ["VIA_SystemSplitCopy v0100 plan(乾跑,零寫入) · GREEN · 倉 abc"]) == "GREEN")
    secret = "98765" + "4321"
    sm = summarize(["[計] extract 檔 1 · REVIEW 1 · YELLOW", "  [變] READ → REVIEW · a.pdf · x",
                    "      ↳ p3 IS · 營收 " + secret + " ≠ 1", "Traceback (most recent call last):",
                    '  File "x.py", line 7, in f', "ValueError: bad " + secret, "raw tail " + secret], 1)
    joined = "\n".join(sm)
    chk("⑯ 上傳摘要只留白名單判決行;↳ 問題行 · 例外訊息 · 原始尾行都不上傳(財務數值不出本機)",
        secret not in joined and "[計] extract" in joined and "[變] READ" in joined
        and "ValueError(訊息只留本機)" in joined and 'line 7, in f' in joined, joined[-160:])
    with tempfile.TemporaryDirectory() as td:
        flag = Path(td) / "grandchild_ran.txt"
        kid = ("import subprocess,sys,time;subprocess.Popen([sys.executable,'-c',"
               f"\"import time,pathlib;time.sleep(3);pathlib.Path(r'{flag}').write_text('x')\"]);time.sleep(30)")
        rc3, _, _ = run_step([sys.executable, "-c", kid], {}, HERE.parent, 1, "t3", beat=60, log=beats.append)
        time.sleep(4)
        chk("⑰ 逾時連子孫一起停掉(子行程開的工作行程不會在回報停掉後繼續寫檔)", rc3 == 124 and not flag.exists())
    chk("⑫ 前版動詞照舊轉給 v0110(TAILAPI 轉接 up 的 run_up)", callable(getattr(sys.modules[__name__], "run_up", None))
        and PRIOR.TAG.endswith("v0110"))
    print(f"  [計] {TAG} 薄尾 {len(ok)}/{len(ok) + len(bad)} · {'PASS' if not bad else 'FAIL'}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
