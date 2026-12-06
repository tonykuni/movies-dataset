#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VIA_DailyBackup v0106 — 薄尾(v0105 以前一字不動):full 加速 + 20 格動態進度條(百分比)

操作員 2026-12-05:主機 `full --keep 5 --no-install` 跑了 2170 秒(三閘 1306 秒 · 備份與 extras 864 秒),
畫面只有每 20 秒一行「心跳 · 還在跑」→ 要加速,並改成動態進度條與百分比。本版只改 full 的排程與畫面,判燈與 Fail-Closed 照舊:

  ① 進度條:20 格 `[████░░…] 42.0%`,終端機上同一行即時更新(\r,不用 ANSI 色碼);不是終端機(導到檔 / CI)就每 20 秒印一行帶百分比。
     百分比 = 已完成工作量 / 總工作量;每一段的工作量取上一輪實測秒數(備份根 _manifests/TIMINGS_latest.json),沒有就用預設值。
     CODE.zip 打包中依「暫存檔大小 / 上一輪 CODE.zip 大小」顯示部分進度(上限 90%,驗證完才算完)。
  ② CODE.zip 與三閘同時打包:git archive 是 HEAD 的固定快照,不受三閘影響 → 先寫到系統暫存夾,三閘無紅才移進備份夾;
     三閘有紅就停掉 git、刪暫存檔(備份根照舊零寫入)。
  ③ CODE.zip 沿用:上一份備份的 EXTRAS_MANIFEST 記的 git_head 等於這次 HEAD → 硬連結(不行就複製)那份,
     重算 SHA-256 必須等於當時記的值才收;對不上 = 紅,不沿用。
  ④ 圖沿用:工作樹沒有未提交 / 未追蹤的程式檔(.py .ps1 .psm1 .js .ts .cmd .bat),且某系統的 graph.json 建於 HEAD
     或建圖提交到 HEAD 之間沒有任何程式檔變動 → 不重建(圖是 code-only AST 模式,從工作樹讀程式檔;git 輸出用 -z,非 ASCII 檔名不被引號騙過);
     `--graph-force` 一律重建。
  ⑤ 各閘的秒數改成各自真的完成時間(前版依序收結果,三閘都印成最慢那一閘的秒數);收尾印各段耗時並點名最慢的一段。
  ⑥ 小的 extras(BOOKS · BOOKS_FRAMES · GRAPHIFY)並行壓縮;EXTRAS_MANIFEST 加 git_head(下一輪沿用 CODE.zip 靠它)。

不改:三閘的判燈 · 補裝流程 · 前版 backup / card / rotate / restore · 備份根位置規則 · 輪替份數。
不用 TA-Lib · 不設同意閘 · 不出網。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0100] SuperAccel 加速器橋(批102 全樹導入令;graceful 零行為變更) =====
try:
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    import os as _sa_os
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.insert(0, _sa_Path(_sa_os.environ["VIA_REPO"]).resolve() / "VeritasIntelligenceAnalytics")
    for _sa_p in _sa_roots:
        _sa_hit = None
        while True:
            for _sa_c in (_sa_p, _sa_p / "VeritasIntelligenceAnalytics"):
                if (_sa_c / "supportive modules" / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit or _sa_p.parent == _sa_p:
                break
            _sa_p = _sa_p.parent
        if _sa_hit:
            _sa_sys.path.insert(0, str(_sa_hit / "supportive modules"))
            break
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import argparse
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unicodedata
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

VERSION = "v0106"
FAMILY = "VIA_DailyBackup"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve()
CELLS = 20                                   # 進度條格數(一格 5%)
BEAT = 20.0                                  # 不是終端機時每幾秒印一行
CODE_EXT = (".py", ".ps1", ".psm1", ".js", ".ts", ".cmd", ".bat")
TIMINGS = "TIMINGS_latest.json"
DEFAULT_W = {"books": 60, "graph": 420, "G2_doctor": 600, "G3_tools": 300, "code": 900, "backup": 120,
             "extras": 60, "finish": 10, "G2_doctor_re": 600, "G3_tools_re": 300}
SNAP_RE = re.compile(r"\d{8}_\d{6}Z")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + VERSION, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
B = getattr(PRIOR, "PRIOR", PRIOR)            # full 的本體(三閘 · 壓縮 · 輪替)所在的那一版(v0104;v0105 的 G2 已裝在它身上)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def say(msg: str) -> None:
    B.say(msg)


# ---------------------------------------------------------------- 進度條
def _cw(c: str) -> int:
    return 2 if unicodedata.east_asian_width(c) in "WF" else 1


def fit(s: str, width: int):
    """依顯示寬度截斷(中日韓字算 2 格),回 (字串, 寬度)。"""
    out, n = [], 0
    for c in s:
        k = _cw(c)
        if n + k > width:
            break
        out.append(c)
        n += k
    return "".join(out), n


class Bar:
    """20 格動態進度條。工作量 = 每一段的權重(上一輪實測秒數);同時跑的段各自計。"""

    def __init__(self, weights: dict, stream=None, tty=None, beat: float = BEAT, tick: float = 0.5, width=None):
        self.w = {k: float(v) for k, v in weights.items()}
        self.stream = stream or sys.stdout
        try:
            isatty = bool(self.stream.isatty())
        except Exception:  # noqa: BLE001 - 沒有 isatty 就當不是終端機
            isatty = False
        self.tty = isatty if tty is None else tty
        self.beat, self.tick, self.width = beat, tick, width
        self.done, self.part, self.run = {}, {}, {}
        self.lock = threading.RLock()
        self.stop_ev = threading.Event()
        self.shown, self.mid_line, self.cells = 0, False, ("█", "░")
        self.t0 = time.time()
        self.th = None

    def pct(self) -> float:
        with self.lock:
            tot = sum(self.w.values()) or 1.0
            got = sum(self.w.get(k, 0.0) for k in self.done)
            got += sum(self.w.get(k, 0.0) * min(max(f, 0.0), 0.99) for k, f in self.part.items() if k not in self.done)
            return min(100.0, 100.0 * got / tot)

    def start(self, k: str) -> None:
        with self.lock:
            self.run[k] = time.time()
            self.done.pop(k, None)
            self.part[k] = 0.0

    def set(self, k: str, frac: float) -> None:
        with self.lock:
            self.part[k] = frac

    def finish(self, k: str) -> None:
        with self.lock:
            t0 = self.run.pop(k, None)
            self.part.pop(k, None)
            self.done[k] = max(0.001, round(time.time() - t0, 3)) if t0 else 0.0     # 真的跑過 > 0;0 只留給沿用 / 跳過

    def skip(self, k: str) -> None:
        with self.lock:
            self.run.pop(k, None)
            self.part.pop(k, None)
            self.done[k] = 0.0

    def line(self) -> str:
        with self.lock:
            p = self.pct()
            n = min(CELLS, int(p * CELLS / 100.0))
            now = time.time()
            lanes = " · ".join(f"{k} {now - t:.0f}s" + (f" {self.part[k] * 100:.0f}%" if self.part.get(k) else "")
                               for k, t in sorted(self.run.items(), key=lambda x: x[1]))
            return (f"[{self.cells[0] * n}{self.cells[1] * (CELLS - n)}] {p:5.1f}% · {now - self.t0:.0f}s"
                    + (f" · 跑著 {lanes}" if lanes else ""))

    def _write(self, s: str) -> None:
        try:
            self.stream.write(s)
        except UnicodeEncodeError:
            self.cells = ("#", "-")
            self.stream.write(s.encode("ascii", "replace").decode("ascii"))
        self.stream.flush()

    def draw(self) -> None:
        if not self.tty:
            return
        with self.lock:
            if self.mid_line:
                return
            cols = self.width or shutil.get_terminal_size((100, 20)).columns
            s, n = fit(self.line(), max(20, cols - 1))
            self._write("\r" + s + " " * max(0, self.shown - n))
            self.shown = n

    def clear(self) -> None:
        with self.lock:
            if self.tty and self.shown:
                self._write("\r" + " " * self.shown + "\r")
                self.shown = 0

    def _loop(self) -> None:
        last = time.time()
        while not self.stop_ev.wait(self.tick if self.tty else 1.0):
            if self.tty:
                self.draw()
            elif time.time() - last >= self.beat:
                last = time.time()
                with self.lock:
                    self._write(f"[{time.time() - B._T0:6.1f}s] 進度 {self.line()}\n")

    def begin(self) -> None:
        self.th = threading.Thread(target=self._loop, daemon=True)
        self.th.start()

    def end(self) -> None:
        self.stop_ev.set()
        if self.th:
            self.th.join(timeout=5)
        self.clear()


class BarOut(io.TextIOBase):
    """包住 stdout:別的程式碼印字前先擦掉進度條,印完一整行再畫回來(不會疊成一行)。"""

    def __init__(self, real, bar: Bar):
        super().__init__()
        self.real, self.bar = real, bar

    def write(self, s):
        with self.bar.lock:
            if not self.bar.mid_line:
                self.bar.clear()
            self.real.write(s)
            self.bar.mid_line = bool(s) and not s.endswith("\n")
            if not self.bar.mid_line:
                self.real.flush()
                self.bar.draw()
        return len(s)

    def flush(self):
        self.real.flush()

    def isatty(self):
        return self.bar.tty

    @property
    def encoding(self):
        return getattr(self.real, "encoding", "utf-8")


# ---------------------------------------------------------------- git · 圖沿用
def git(repo: Path, *args: str):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")


def head_sha(repo: Path) -> str:
    r = git(repo, "rev-parse", "HEAD")
    return r.stdout.strip() if r.returncode == 0 else ""


def built_commit(g: Path) -> str:
    """graph.json 尾端的 built_at_commit(大檔只讀最後 8 KB;同 VCGC_StartupEngine v0202 的讀法)。"""
    try:
        with g.open("rb") as f:
            f.seek(max(0, g.stat().st_size - 8192))
            tail = f.read().decode("utf-8", "replace")
    except OSError:
        return ""
    m = re.search(r'"built_at_commit"\s*:\s*"([0-9a-f]{7,40})"', tail)
    return m.group(1) if m else ""


def graph_fresh(via: Path, system: str, repo: Path, head: str):
    """可以沿用回理由字串;要重建回 None。只認建圖提交,看不懂一律重建。"""
    g = via / B.GRAPH_REL / system / "graphify-out" / "graph.json"
    if not head or not g.is_file():
        return None
    b = built_commit(g)
    if not b:
        return None
    st = git(repo, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")   # 建圖讀工作樹:有沒提交的程式檔就重建
    if st.returncode != 0 or any(e.lower().endswith(CODE_EXT) for e in st.stdout.split("\0") if e):
        return None
    if head.startswith(b) or b.startswith(head):
        return f"圖建於同一提交 {b[:8]}"
    r = git(repo, "diff", "--name-only", "-z", "--no-renames", b, head)         # -z:非 ASCII 檔名不加引號 · --no-renames:改名兩邊都列(.py → .txt 也算動到程式)
    if r.returncode != 0:
        return None
    files = [x for x in r.stdout.split("\0") if x]
    if any(x.lower().endswith(CODE_EXT) for x in files):
        return None
    return f"圖建於 {b[:8]},到 HEAD {head[:8]} 之間沒有程式檔變動(非程式檔 {len(files)} 個)"


def gate_graphify(via: Path, systems: list, books_apply: bool = True, force: bool = False, bar: Bar | None = None) -> dict:
    """同 v0104 的 G1(三冊重產 → 逐系統建圖 → 三冊可解析),加:進度條逐段計 · 圖沒過期就沿用。"""
    bar = bar or Bar({}, stream=io.StringIO(), tty=False)
    out = {"gate": "G1_graphify", "systems": {}, "books": {}, "notes": []}
    bar.start("books")
    out["books_sync"] = B.run_books(via, books_apply)
    bar.finish("books")
    repo, head = via.parent, head_sha(via.parent)
    for s in systems:
        k = "graph:" + s
        why = None if force else graph_fresh(via, s, repo, head)
        if why:
            bar.skip(k)
            out["systems"][s] = {"rc": 0, "lamp": "GREEN", "absent_env": False, "skipped": why, "tail": ""}
            say(f"G1 {s} 圖沿用:{why}")
            continue
        bar.start(k)
        rc, tail = B.hub_run(via, ["graph", "build", "--sys", s], timeout=3600)
        bar.finish(k)
        absent = "ABSENT" in tail or "沒有隔離環境" in tail
        out["systems"][s] = {"rc": rc, "lamp": "GREEN" if rc == 0 else "RED", "absent_env": absent, "tail": tail[-600:]}
    for d, pat in B.BOOKS:
        p = B.newest(via / d, pat)
        if p is None:
            out["books"][pat] = {"lamp": "RED", "note": "不在"}
            continue
        try:
            json.loads(p.read_text(encoding="utf-8"))
            out["books"][pat] = {"lamp": "GREEN", "tail": p.name, "sha12": B.sha256(p)[:12]}
        except Exception as e:  # noqa: BLE001
            out["books"][pat] = {"lamp": "RED", "tail": p.name, "note": f"{type(e).__name__}: {e}"}
    reds = [k for k, v in {**out["systems"], **out["books"], "books_sync": out["books_sync"]}.items() if v["lamp"] == "RED"]
    out["red"] = reds
    out["lamp"] = "RED" if reds else ("YELLOW" if out["books_sync"]["lamp"] == "YELLOW" else "GREEN")
    if any(v.get("absent_env") for v in out["systems"].values()):
        out["fix"] = "桌機先建 Graphify 隔離境(via-graph status 印的那一行;建境由操作員下)"
    return out


def run_gates(jobs: dict, bar: Bar, units: dict | None = None) -> dict:
    """三閘並行;誰先完成誰先報,秒數是各自真的完成時間。"""
    units = units or {k: k for k in jobs}
    res, t0s = {}, {}
    with ThreadPoolExecutor(max_workers=len(jobs)) as ex:
        futs = {}
        for k, fn in jobs.items():
            t0s[k] = time.time()
            if units.get(k) in bar.w:
                bar.start(units[k])
            futs[ex.submit(fn)] = k
        for f in as_completed(futs):
            k = futs[f]
            try:
                res[k] = f.result()
            except Exception as e:  # noqa: BLE001 - 一閘爆 = 該閘紅
                res[k] = {"gate": k, "lamp": "RED", "red": [f"{type(e).__name__}: {e}"]}
            res[k]["seconds"] = round(time.time() - t0s[k], 1)
            if units.get(k) in bar.w:
                bar.finish(units[k])
            say(f"{k} · {res[k]['lamp']} · {res[k]['seconds']}s"
                + (" · 紅:" + " · ".join(map(str, res[k].get('red', [])))[:300] if res[k].get("red") else ""))
    return res


# ---------------------------------------------------------------- CODE.zip(與三閘同時 · 沿用)
def snapshots(out: Path) -> list:
    return sorted((p for p in out.iterdir() if p.is_dir() and SNAP_RE.fullmatch(p.name)), reverse=True) if out.is_dir() else []


class CodeJob:
    def __init__(self, repo: Path, out: Path, bar: Bar, expect_bytes: int = 0):
        self.repo, self.out, self.bar, self.expect = repo, out, bar, int(expect_bytes or 0)
        self.head = head_sha(repo) if (repo / ".git").exists() else ""
        self.reuse, self.reuse_skips = None, []
        self.row, self.err, self.tmp, self.tmpdir = None, None, None, None
        self.proc, self.th, self.cancelled = None, None, False

    def find_reuse(self):
        for snap in snapshots(self.out):
            mf = snap / "extras" / "EXTRAS_MANIFEST.json"
            try:
                m = json.loads(mf.read_text(encoding="utf-8"))
            except Exception as e:  # noqa: BLE001 - 舊版沒寫這份 / 讀不到 = 不沿用(記下原因)
                self.reuse_skips.append(f"{snap.name}:{type(e).__name__}")
                m = {}
            row = next((r for r in m.get("rows", []) if r.get("file") == "CODE.zip"), None)
            src = snap / "extras" / "CODE.zip"
            if m.get("git_head") == self.head and row and row.get("sha256") and src.is_file() and src.stat().st_size == row.get("bytes"):
                return src, row
        return None

    def start(self) -> None:
        if not self.head:
            self.bar.skip("code")
            return
        self.reuse = self.find_reuse()
        if self.reuse:
            self.bar.skip("code")
            return
        self.th = threading.Thread(target=self._run, daemon=True)
        self.th.start()

    def _run(self) -> None:
        self.bar.start("code")
        try:
            self.tmpdir = Path(tempfile.mkdtemp(prefix="via_code_"))
            tmp = self.tmpdir / "CODE.zip.sdd_tmp"
            errf = self.tmpdir / "git_err.txt"
            with errf.open("wb") as ef:
                self.proc = subprocess.Popen(["git", "-C", str(self.repo), "archive", "--format=zip", "-o", str(tmp), self.head],
                                             stdout=subprocess.DEVNULL, stderr=ef)
                while self.proc.poll() is None:
                    time.sleep(0.5)
                    if self.expect and tmp.exists():
                        self.bar.set("code", min(0.9, 0.9 * tmp.stat().st_size / self.expect))
            if self.cancelled:
                return
            if self.proc.returncode != 0:
                raise RuntimeError(f"git archive rc {self.proc.returncode}:" + errf.read_text(encoding="utf-8", errors="replace")[-300:])
            if not tmp.exists() or tmp.stat().st_size == 0:
                raise RuntimeError("CODE.zip 空檔")
            with zipfile.ZipFile(tmp) as z:
                if z.testzip() is not None:
                    raise RuntimeError("CODE.zip 壓縮檔壞")
                n = len(z.namelist())
            self.bar.set("code", 0.95)
            self.row = {"file": "CODE.zip", "entries": n, "bytes": tmp.stat().st_size, "sha256": B.sha256(tmp), "git_head": self.head}
            self.tmp = tmp
        except Exception as e:  # noqa: BLE001 - 收尾時當紅報
            self.err = f"{type(e).__name__}: {e}"
        finally:
            self.bar.finish("code")

    def cancel(self) -> None:
        self.cancelled = True
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
        if self.th is not None:
            self.th.join(timeout=60)
        self.cleanup()

    def cleanup(self) -> None:
        if self.tmpdir is not None:
            shutil.rmtree(self.tmpdir, ignore_errors=True)
            self.tmpdir = None

    def place(self, ex: Path):
        """把 CODE.zip 放進 extras(原子換檔);沿用時重算雜湊必須等於當時記的值。"""
        dest = ex / "CODE.zip"
        stage = dest.with_name(dest.name + ".sdd_tmp")
        if self.reuse:
            src, row = self.reuse
            try:
                os.link(src, stage)
            except OSError:
                shutil.copy2(src, stage)
            sha = B.sha256(stage)
            if sha != row["sha256"]:
                stage.unlink(missing_ok=True)
                raise RuntimeError(f"沿用的 CODE.zip 雜湊對不上(記 {row['sha256'][:12]} · 實 {sha[:12]})")
            os.replace(stage, dest)
            return {"file": "CODE.zip", "entries": row.get("entries"), "bytes": dest.stat().st_size, "sha256": sha,
                    "git_head": self.head, "reused": src.parent.parent.name}
        if self.th is None:
            return None
        self.th.join()
        if self.err or self.tmp is None:
            self.cleanup()
            raise RuntimeError(self.err or "CODE.zip 沒產出")
        shutil.move(str(self.tmp), str(stage))
        os.replace(stage, dest)
        self.cleanup()
        if dest.stat().st_size != self.row["bytes"]:
            raise RuntimeError("CODE.zip 移動後大小不符")
        return dict(self.row)


def write_extras(bdir: Path, via: Path, gates: dict, systems: list, code: CodeJob) -> dict:
    """同 v0104 的 extras(檔名 · 順序 · SHA256SUMS 不變),CODE.zip 由 CodeJob 交出,小檔並行壓,清單多記 git_head。"""
    ex = bdir / "extras"
    ex.mkdir(exist_ok=True)
    books = [b for b in (B.newest(via / d, pat) for d, pat in B.BOOKS) if b]
    fr = sorted((via / "VIA_Reports" / "books_sync").glob("2*"))
    ffiles = [p for p in fr[-1].iterdir() if p.is_file()] if fr else []
    gfiles = [p for s in systems for p in (via / B.GRAPH_REL / s / "graphify-out").rglob("*") if p.is_file()]
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = []
        if books:
            futs.append(pool.submit(B._atomic_zip, ex / "BOOKS.zip", B._zip_files(books, via)))
        if ffiles:
            futs.append(pool.submit(B._atomic_zip, ex / "BOOKS_FRAMES.zip", B._zip_files(ffiles, via)))
        if gfiles:
            futs.append(pool.submit(B._atomic_zip, ex / "GRAPHIFY.zip", B._zip_files(gfiles, via)))
        crow = code.place(ex)
        small = [f.result() for f in futs]
    rows = ([crow] if crow else []) + small
    gp = ex / "GATES.json"
    tmp = gp.with_name(gp.name + ".sdd_tmp")
    tmp.write_text(json.dumps(gates, ensure_ascii=False, indent=1, default=sorted), encoding="utf-8")
    os.replace(tmp, gp)
    rows.append({"file": gp.name, "bytes": gp.stat().st_size, "sha256": B.sha256(gp)})
    (ex / "SHA256SUMS.txt").write_text("".join(f"{r['sha256']}  {r['file']}\n" for r in rows), encoding="utf-8")
    (ex / "EXTRAS_MANIFEST.json").write_text(json.dumps({"engine": TAG, "git_head": code.head, "rows": rows}, ensure_ascii=False, indent=1),
                                             encoding="utf-8")
    return {"rows": rows, "graph_files": len(gfiles), "books": [b.name for b in books]}


# ---------------------------------------------------------------- 實測秒數(下一輪的進度權重)
def load_timings(out: Path) -> dict:
    try:
        return json.loads((out / "_manifests" / TIMINGS).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - 第一次跑沒有
        return {}


def save_timings(out: Path, hist: dict, done: dict, code_bytes: int, total: float) -> None:
    units = dict(hist.get("units") or {})
    units.update({k: v for k, v in done.items() if v and v > 0})       # 沿用 / 跳過的段(0 秒)不蓋掉上一輪的實測
    d = {"engine": TAG, "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "units": units,
         "code_bytes": code_bytes or hist.get("code_bytes", 0), "total_seconds": round(total, 1)}
    p = out / "_manifests" / TIMINGS
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".sdd_tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def weights_for(systems: list, hist: dict, has_git: bool) -> dict:
    u = hist.get("units") or {}

    def w(k, base):
        return max(5.0, float(u.get(k) or DEFAULT_W.get(base, 60)))
    ws = {"books": w("books", "books"), "G2_doctor": w("G2_doctor", "G2_doctor"), "G3_tools": w("G3_tools", "G3_tools"),
          "backup": w("backup", "backup"), "extras": w("extras", "extras"), "finish": w("finish", "finish")}
    ws.update({"graph:" + s: w("graph:" + s, "graph") for s in systems})
    if has_git:
        ws["code"] = w("code", "code")
    return ws


# ---------------------------------------------------------------- full
def do_full(via: Path, out: Path, keep: int = 5, install: bool = True, systems=None, books_apply: bool = True,
            graph_force: bool = False, tty=None, stream=None) -> int:
    systems = systems or ["VCGC", "VDF", "VRN"]
    repo = via.parent
    why = B.bad_out(out, repo)
    if why:
        say(f"[RED] {why}:{out} → 拒絕,零寫入(用 --out 指到本機非 OneDrive 的夾)")
        return 1
    hist = load_timings(out)
    real = stream or sys.stdout
    bar = Bar(weights_for(systems, hist, (repo / ".git").exists()), stream=real, tty=tty)
    code = CodeJob(repo, out, bar, hist.get("code_bytes", 0))
    keep_out = sys.stdout
    sys.stdout = BarOut(real, bar)
    bar.begin()
    t_start = time.time()
    try:
        code.start()
        say(f"{TAG} full · VIA {via} · 備份根 {out} · 加速器 {'載入' if VIA_ACCEL is not None else '沒載到(黃)'}"
            f" · 進度條 {'動態 20 格' if bar.tty else f'每 {BEAT:.0f} 秒一行'}"
            f" · CODE.zip {('沿用 ' + code.reuse[0].parent.parent.name) if code.reuse else ('與三閘同時打包' if code.th else '不打包(沒有 .git)')}")
        say("① 三閘並行:G1 Graphify + 三冊 · G2 環境衝突(doctor)· G3 工具安裝來源")
        gates = run_gates({"G1_graphify": lambda: gate_graphify(via, systems, books_apply, graph_force, bar),
                           "G2_doctor": lambda: B.gate_doctor(via), "G3_tools": lambda: B.gate_tools(via)}, bar)
        need = gates["G2_doctor"].get("plan_pip") or gates["G3_tools"].get("missing") or gates["G3_tools"].get("optional_missing")
        if install and need:
            bar.w.update({"G2_doctor_re": bar.w.get("G2_doctor", 600.0), "G3_tools_re": bar.w.get("G3_tools", 300.0)})
            gates["repair"] = B.repair(via, gates["G2_doctor"], gates["G3_tools"])
            say("② 補裝後重驗 G2 · G3")
            gates.update(run_gates({"G2_doctor": lambda: B.gate_doctor(via), "G3_tools": lambda: B.gate_tools(via)}, bar,
                                   {"G2_doctor": "G2_doctor_re", "G3_tools": "G3_tools_re"}))
        reds = [k for k in ("G1_graphify", "G2_doctor", "G3_tools") if gates[k]["lamp"] == "RED"]
        if reds:
            code.cancel()
            say("[RED] Fail-Closed:" + " · ".join(reds) + " 紅 → 不備份(零寫入備份根;CODE.zip 暫存已刪)")
            for k in reds:
                g = gates[k]
                say(f"  {k}:" + " · ".join(map(str, g.get("red", [])))[:400] + (f" · 解法:{g['fix']}" if g.get("fix") else ""))
            if gates["G2_doctor"]["lamp"] == "RED":
                say("  衝突 / 互撞只列不動:via-envgov plan 看重建計畫,由你下 via-envgov apply --approve")
            return 1
        say("③ 三閘無紅 → 備份(前版 backup,MANIFEST 寫備份根 _manifests,倉內零寫入)")
        out.mkdir(parents=True, exist_ok=True)
        mdir = out / "_manifests"
        bar.start("backup")
        rc = B.PRIOR.main(["backup", "--via", str(via), "--out", str(out), "--manifest-dir", str(mdir)])
        bar.finish("backup")
        try:
            bdir = Path(json.loads((out / "BACKUP_latest.json").read_text(encoding="utf-8"))["backup_dir"])
        except Exception as e:  # noqa: BLE001
            code.cancel()
            say(f"[RED] 前版 backup 沒留下 BACKUP_latest.json({type(e).__name__})rc {rc}")
            return 1
        bar.start("extras")
        try:
            ex = write_extras(bdir, via, gates, systems, code)
        except Exception as e:  # noqa: BLE001 - extras 做不完 = 紅(備份夾留著給人看,不算成功)
            code.cancel()
            bar.finish("extras")
            say(f"[RED] extras 失敗:{type(e).__name__}: {e} · 備份夾 {bdir}(不算完成)")
            return 1
        bar.finish("extras")
        for r in ex["rows"]:
            say(f"  extras/{r['file']} · {r['bytes']} B · sha {r['sha256'][:12]}" + (f" · 沿用 {r['reused']}(雜湊相符)" if r.get("reused") else ""))
        gone = B.rotate(out, keep)
        if gone:
            say(f"⑤ 輪替:留 {keep} 份,刪最舊 " + " · ".join(gone))
        bar.start("finish")
        B.PRIOR.main(["card", "--via", str(via), "--out", str(out), "--manifest-dir", str(mdir)])
        bar.finish("finish")
        lamps = [gates[k]["lamp"] for k in ("G1_graphify", "G2_doctor", "G3_tools")] + (["YELLOW"] if VIA_ACCEL is None else [])
        total = "YELLOW" if "YELLOW" in lamps or rc != 0 else "GREEN"
        secs = time.time() - t_start
        code_bytes = next((r["bytes"] for r in ex["rows"] if r["file"] == "CODE.zip"), 0)
        save_timings(out, hist, dict(bar.done), code_bytes, secs)
        spent = sorted(((k, v) for k, v in bar.done.items() if v), key=lambda x: -x[1])
        say("耗時(各段,並行的各自計):" + " · ".join(f"{k} {v:.0f}s" for k, v in spent)
            + (f" · 最慢 {spent[0][0]}" if spent else "")
            + " · 沿用:" + (" · ".join(k for k, v in bar.done.items() if not v) or "無"))
        say(f"完成 · {total} · {bdir} · 總計 {secs:.0f}s(Q6 純本地:沒碰 git)")
        return 0 if total == "GREEN" else 2
    finally:
        if code.th is not None and code.th.is_alive():
            code.cancel()
        code.cleanup()
        bar.end()
        sys.stdout = keep_out


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if argv[:1] != ["full"]:
        return PRIOR.main(argv)
    ap = argparse.ArgumentParser(prog=HERE.name)
    ap.add_argument("verb", choices=["full"])
    ap.add_argument("--via", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--keep", type=int, default=5)
    ap.add_argument("--no-install", action="store_true")
    ap.add_argument("--sys", default="VCGC,VDF,VRN")
    ap.add_argument("--books-check-only", action="store_true", help="三冊只查不寫(預設 Mode C 先刷齊)")
    ap.add_argument("--graph-force", action="store_true", help="圖一律重建(預設:沒有程式檔變動就沿用)")
    ap.add_argument("--no-bar", action="store_true", help="不畫動態條,改每 20 秒一行")
    a = ap.parse_args(argv)
    via = Path(a.via).resolve() if a.via else B.BASE.VIA
    return do_full(via, Path(a.out) if a.out else B.default_out(), a.keep, not a.no_install, [s for s in a.sys.split(",") if s],
                   not a.books_check_only, a.graph_force, tty=False if a.no_bar else None)


# ---------------------------------------------------------------- 自測(全在暫存夾造資料)
def _fixture(td: Path):
    """同 v0104 自測的假倉(假中樞 · 鎖冊 · 三冊 · 三入口),圖檔帶 built_at_commit(= FAKE_HEAD)。"""
    repo = td / "repo"
    via = repo / "VeritasIntelligenceAnalytics"
    reg = via / "supportive modules" / "registry"
    reg.mkdir(parents=True)
    hub_src = B.FAKE_HUB.replace('(g / "graph.json").write_text("{}", encoding="utf-8")',
                                 '(g / "graph.json").write_text(json.dumps({"built_at_commit": os.environ.get("FAKE_HEAD", "")}), encoding="utf-8")')
    assert hub_src != B.FAKE_HUB, "前版假中樞的建圖行變了"
    (via / "VCGC_CommandHub_v0116.py").write_text(hub_src, encoding="utf-8")
    (via / "supportive modules" / "network").mkdir()
    (via / "supportive modules" / "network" / "VeritasAegisNexus_v1652.py").write_text("# [VIA:ACCEL-BRIDGE:v0111]\nimport json\n", encoding="utf-8")
    (via / "supportive modules" / "VeritasCeleritas_v1141.py").write_text(
        "# [VIA:ACCEL-BRIDGE:v0111]\nimport os\ntry:\n    import numba\nexcept ImportError:\n    numba = None\n", encoding="utf-8")
    (reg / "VIA_ToolVersion_Lock_v0100.json").write_text(json.dumps({
        "accelerator": {"path": "VeritasIntelligenceAnalytics/supportive modules/VeritasCeleritas_v1141.py"},
        "network": {"path": "VeritasIntelligenceAnalytics/supportive modules/network/VeritasAegisNexus_v1652.py"}}), encoding="utf-8")
    (reg / "VIA_Lib_Registry_v0100.json").write_text(json.dumps({"schema": "x", "ledger": [{"packages": [{"name": "rich==13"}]}]}), encoding="utf-8")
    for d, pat in B.BOOKS:
        (via / d).mkdir(parents=True, exist_ok=True)
        (via / d / pat.replace("v*", "v0101")).write_text('{"k": 1}', encoding="utf-8")
    for sub in ("functional modules/VDF/VDF_SystemManager_v0191.py", "functional modules/VRN/VRN_SystemManager_v0290.py",
                "supportive modules/registry/CGC_SystemManager_v0120.py"):
        (via / sub).parent.mkdir(parents=True, exist_ok=True)
        (via / sub).write_text("# [VIA:ACCEL-BRIDGE:v0111]\nimport json\n", encoding="utf-8")
    (repo / ".gitignore").write_text("VeritasIntelligenceAnalytics/VIA_Reports/\nVeritasIntelligenceAnalytics/hub_calls.txt\n", encoding="utf-8")
    _commit(repo, "t0")
    return repo, via


def _commit(repo: Path, msg: str) -> str:
    if not (repo / ".git").exists():
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for a in (["add", "-A"], ["commit", "-qm", msg]):
        subprocess.run(["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", *a], check=True)
    return head_sha(repo)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {str(note)[:300]}" if note and not cond else ""), flush=True)

    chk("① 加速器真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 前版經 glob 載入(v0105)· full 本體在 v0104", PRIOR_PATH.name == FAMILY + "_v0105.py" and B.VERSION == "v0104", (PRIOR_PATH.name, B.VERSION))

    b = Bar({"a": 1, "b": 3}, stream=io.StringIO(), tty=False)
    b.finish("a")
    p1 = b.pct()
    b.start("b")
    b.set("b", 0.5)
    ln = b.line()
    chk("③ 百分比 = 已完成工作量 / 總量(a 完成 25% · b 一半 62.5%)· 20 格", abs(p1 - 25.0) < 0.01 and "62.5%" in ln
        and ln.count("█") + ln.count("░") == CELLS, (p1, ln))
    s, n = fit("進度ab", 5)
    chk("④ 依顯示寬度截斷(中文算 2 格)", s == "進度a" and n == 5, (s, n))

    buf = io.StringIO()
    tb = Bar({"x": 1}, stream=buf, tty=True, width=80)
    tb.start("x")
    tb.draw()
    bo = BarOut(buf, tb)
    bo.write("半行")
    tb.draw()
    bo.write("\n")
    text = buf.getvalue()
    i = text.find("半行")
    seg = text[i:text.find("\n", i)] if i >= 0 else "\r"
    chk("⑤ 終端機:\\r 原地更新 · 別人印字前先擦條 · 半行時不畫(不疊成一行)· 換行後畫回",
        text.startswith("\r[") and i > 0 and "\r" not in seg and text.rfind("\r[") > i, repr(text[-160:]))
    nb = io.StringIO()
    q = Bar({"x": 1}, stream=nb, tty=False, beat=0.0)
    q.start("x")
    q.begin()
    time.sleep(1.3)
    q.end()
    chk("⑥ 不是終端機:每 beat 秒印一行帶百分比(不用 \\r)", "進度 [" in nb.getvalue() and "\r" not in nb.getvalue(), repr(nb.getvalue()[:120]))

    keep_env = {k: os.environ.get(k) for k in ("FAKE_DOCTOR", "FAKE_GRAPH_RC", "FAKE_HEAD", "VIA_PY_CORE", "VIA_PY_VDF", "VIA_PY_VRN", "LOCALAPPDATA")}
    keep_tmp = tempfile.tempdir
    try:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            tempfile.tempdir = str(td / "tmp")
            (td / "tmp").mkdir()
            repo, via = _fixture(td)
            for k in ("CORE", "VDF", "VRN"):
                os.environ["VIA_PY_" + k] = sys.executable
            h0 = head_sha(repo)
            gdir = via / B.GRAPH_REL / "VDF" / "graphify-out"
            gdir.mkdir(parents=True)
            (gdir / "graph.json").write_text(json.dumps({"nodes": [], "built_at_commit": h0}), encoding="utf-8")
            f1 = graph_fresh(via, "VDF", repo, h0)
            (via / "supportive modules" / "registry" / "VIA_Lib_Registry_v0100.json").write_text('{"schema": "y"}', encoding="utf-8")
            h1 = _commit(repo, "json only")
            f2 = graph_fresh(via, "VDF", repo, h1)
            (via / "functional modules" / "VDF" / "VDF_SystemManager_v0191.py").write_text("# [VIA:ACCEL-BRIDGE:v0111]\nimport os\n", encoding="utf-8")
            h2 = _commit(repo, "code")
            f3 = graph_fresh(via, "VDF", repo, h2)
            chk("⑦ 圖沿用:同提交沿用 · 只改 .json 沿用 · 改了 .py 重建 · 沒圖重建",
                bool(f1) and "同一提交" in f1 and bool(f2) and "沒有程式檔變動" in f2 and f3 is None and graph_fresh(via, "VRN", repo, h2) is None,
                (f1, f2, f3))
            (gdir / "graph.json").write_text(json.dumps({"built_at_commit": h2}), encoding="utf-8")
            mgr = via / "functional modules" / "VDF" / "VDF_SystemManager_v0191.py"
            keep_src = mgr.read_text(encoding="utf-8")
            f4 = graph_fresh(via, "VDF", repo, h2)
            mgr.write_text(keep_src + "x = 1\n", encoding="utf-8")
            f5 = graph_fresh(via, "VDF", repo, h2)
            mgr.write_text(keep_src, encoding="utf-8")
            (via / "functional modules" / "VDF" / "新引擎.py").write_text("# 未追蹤\n", encoding="utf-8")
            f6 = graph_fresh(via, "VDF", repo, h2)
            h3 = _commit(repo, "non-ascii code")
            f7 = graph_fresh(via, "VDF", repo, h3)
            chk("⑦b 工作樹有未提交的 .py → 重建 · 未追蹤的 .py → 重建 · 提交了非 ASCII 檔名的 .py → 重建(Codex P2 ×2)",
                bool(f4) and f5 is None and f6 is None and f7 is None, (f4, f5, f6, f7))
            git(repo, "config", "diff.renames", "true")
            git(repo, "config", "status.renames", "true")
            (gdir / "graph.json").write_text(json.dumps({"built_at_commit": h3}), encoding="utf-8")
            f8 = graph_fresh(via, "VDF", repo, h3)
            mv = git(repo, "mv", str(via / "functional modules" / "VDF" / "新引擎.py"), str(via / "functional modules" / "VDF" / "新引擎.txt"))
            f9 = graph_fresh(via, "VDF", repo, h3)
            h4 = _commit(repo, "rename code to txt")
            f10 = graph_fresh(via, "VDF", repo, h4)
            chk("⑦c 改名把 .py 改成 .txt(diff.renames 開著)· 暫存中 → 重建 · 已提交 → 重建(Codex P2 第三則)",
                mv.returncode == 0 and bool(f8) and f9 is None and f10 is None, (mv.stderr[-120:], f8, f9, f10))

            os.environ["LOCALAPPDATA"] = str(td / "local")
            out = td / "local" / "bk"
            os.environ["FAKE_DOCTOR"] = "RED"
            sink = io.StringIO()
            rc_red = do_full(via, out, install=False, tty=False, stream=sink)
            chk("⑧ Fail-Closed:三閘紅 → 不備份 · 備份根零寫入 · CODE.zip 暫存已刪",
                rc_red == 1 and not out.exists() and not list((td / "tmp").glob("via_code_*")), (rc_red, list((td / "tmp").iterdir())))

            h2 = head_sha(repo)
            os.environ["FAKE_HEAD"] = h2
            calls_before = (via / "hub_calls.txt").read_text(encoding="utf-8").count("graph build")
            sink = io.StringIO()
            rc1 = do_full(via, out, keep=5, tty=False, stream=sink)
            log1 = sink.getvalue()
            snaps = snapshots(out)
            ex = snaps[0] / "extras" if snaps else td
            man = json.loads((ex / "EXTRAS_MANIFEST.json").read_text(encoding="utf-8")) if (ex / "EXTRAS_MANIFEST.json").exists() else {}
            sums = (ex / "SHA256SUMS.txt").read_text(encoding="utf-8").split() if (ex / "SHA256SUMS.txt").exists() else ["", ""]
            chk("⑨ 補裝 → 重驗 → 備份(黃)· extras 六檔齊 · SHA256SUMS = 實檔 · 清單記 git_head · 沒有 .sdd_tmp",
                rc1 == 2 and all((ex / f).exists() for f in ("CODE.zip", "BOOKS.zip", "BOOKS_FRAMES.zip", "GRAPHIFY.zip", "GATES.json", "SHA256SUMS.txt"))
                and sums[0] == B.sha256(ex / sums[1]) and man.get("git_head") == h2 and not list(out.rglob("*.sdd_tmp")), (rc1, log1[-600:]))
            tm = load_timings(out)
            chk("⑩ 實測秒數寫進備份根 _manifests(下一輪的進度權重)· 收尾點名最慢的一段",
                "code" in tm.get("units", {}) and tm.get("code_bytes", 0) > 0 and "最慢" in log1 and not (via / "docs" / "handoff" / "backup").exists(), tm)
            chk("⑪ 不是終端機時印的百分比行不帶 \\r", "\r" not in log1)
            chk("⑫ 前版 restore 驗證認得這份備份", PRIOR.verify_backup(snaps[0])["ok"])
            calls_mid = (via / "hub_calls.txt").read_text(encoding="utf-8").count("graph build")
            time.sleep(1.1)                                                  # 快照夾名到秒
            sink = io.StringIO()
            rc2 = do_full(via, out, keep=5, install=False, tty=False, stream=sink)
            log2 = sink.getvalue()
            snaps2 = snapshots(out)
            ex2 = snaps2[0] / "extras"
            man2 = json.loads((ex2 / "EXTRAS_MANIFEST.json").read_text(encoding="utf-8"))
            crow = next(r for r in man2["rows"] if r["file"] == "CODE.zip")
            calls_after = (via / "hub_calls.txt").read_text(encoding="utf-8").count("graph build")
            chk("⑬ 同一 HEAD 再跑:CODE.zip 沿用上一份(雜湊相符)· 圖沿用不重建",
                rc2 in (0, 2) and len(snaps2) == 2 and crow.get("reused") == snaps[0].name and crow["sha256"] == B.sha256(ex2 / "CODE.zip")
                and calls_after == calls_mid and calls_mid > calls_before, (rc2, crow, calls_before, calls_mid, calls_after, log2[-500:]))
            man2["rows"][0]["sha256"] = "0" * 64
            (ex2 / "EXTRAS_MANIFEST.json").write_text(json.dumps(man2), encoding="utf-8")
            job = CodeJob(repo, out, Bar({}, stream=io.StringIO(), tty=False))
            job.start()
            (td / "ex3").mkdir()
            try:
                job.place(td / "ex3")
                bad = False
            except RuntimeError as e:
                bad = "雜湊對不上" in str(e)
            chk("⑭ 沿用的 CODE.zip 雜湊跟清單對不上 → 紅,不留檔", bad and not (td / "ex3" / "CODE.zip").exists()
                and not (td / "ex3" / "CODE.zip.sdd_tmp").exists())
            chk("⑮ 收尾後沒有留下 CODE 暫存夾", not list((td / "tmp").glob("via_code_*")), list((td / "tmp").iterdir()))
    finally:
        tempfile.tempdir = keep_tmp
        for k, v in keep_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    rc_p = PRIOR.selftest()
    chk("⑯ 前版 v0105(含 v0104)自測照過", rc_p == 0, rc_p)
    src = HERE.read_text(encoding="utf-8")
    chk("⑰ 檔面:第 3 行加速器標記 · glob 取前版 · 零 TA-Lib · 不設同意閘 · 沒有本機路徑",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and "HERE.parent.glob(FAMILY" in src
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and not re.search(r"[A-Za-z]:\\\\Users", src))
    print(f"{TAG} selftest {sum(ok)}/{len(ok)}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
