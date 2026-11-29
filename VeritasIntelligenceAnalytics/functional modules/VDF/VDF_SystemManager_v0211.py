#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF SystemManager v0211 — 薄尾(v0210 以前一字不動):hostrun 一鍵也跑主動式 ETF 持股史(VDF-REQ067)

操作員 2026-11-29:「ALL IN ONE PS TO HANDLE ALL」。主機一鍵(Invoke-VDF-HostRun 尾版 → 本管理器 hostrun)原本四步:
tidy 乾跑 · vv · outputs · ENG232 check-db。持股史(ENG078 尾版 · via-etfhist)要另外打三行。本版把它接成第 ⑤⑥⑦ 步:
  ⑤ etfhist probe --apply   探測有日期的投信車道(先併種子;通過才升 VERIFIED)
  ⑥ etfhist backfill         自 IPO 逐日回補(VERIFIED 車道才呼;已補的不重抓;可中斷續跑)
  ⑦ etfhist status           覆蓋率帳(唯讀)
同意閘:⑤⑥ 要連外。兩道閘(VIA_NET_CONSENT=YES · VIA_SCRAPE_CONSENT=YES 或責任字串)由操作員在同一個視窗開;
  本檔只讀、不設、不寫進任何檔。閘沒開 → ⑤⑥ 略過亮黃(SKIP 不是綠),⑦ 照跑。
參數(加在 hostrun 後面,PS 尾版會轉交):--etf-days N(⑥ 每檔最多補 N 天;0 = 全部,預設)· --no-etf(不跑 ⑤⑥⑦)
燈號(#798 Codex P2):ENG078 的 probe / backfill / status 不論有沒有做到都回 0,所以這三步不能只看 rc:
  ⑤ 探測 0 條、PASS 0、有 FAIL / 撤銷、或網路閘沒開 → 黃;⑥ 回補 state ≠ OK(例:宇宙缺 SKIP)、有 NO_SOURCE、試了卻一天都沒補到、
  讀不到回補結果 → 黃;⑦ 日格 0、或有 FILLED / PENDING_TODAY 以外的日格(缺源 · 待補)→ 黃。rc ≠ 0 照前版判。
摘要開頭原本寫「唯讀 · 不擷取」;閘開跑了 ⑤⑥ 時改寫成「閘開:ETF 持股史有擷取」,照實。
更新倉:probe --apply 會改寫倉內的車道冊(VIA_ActiveETF_HistoryLanes_v0100.json,執行期冊),v0209 一看到未提交改動
  就不切分支 → 一鍵從此更新不了。本版只把「這一支執行期冊」當成可帶著走的改動:其餘檔有改動照舊不切;
  切的時候 git 自己會擋(那支冊兩邊都改過就切不過去,照實回報,不丟改動、不 stash、不 reset)。
其餘照 v0210。不碰 TA-Lib · 不 import VCGC · 不改別的系統的檔。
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

# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(VDF 全導入令;惰性載入=import 時零網路、零行為變更) =====
VIA_NET_TOOL_PATH = None
try:
    from pathlib import Path as _nb_Path
    _nb_p = _nb_Path(__file__).resolve()
    while _nb_p.parent != _nb_p:
        _nb_dir = _nb_p / "supportive modules" / "network"
        if _nb_dir.exists():
            _nb_hits = sorted(_nb_dir.glob("via_net_unified_v*.py"))
            if _nb_hits:
                VIA_NET_TOOL_PATH = str(_nb_hits[-1])
            break
        _nb_p = _nb_p.parent
except Exception:  # noqa: BLE001
    VIA_NET_TOOL_PATH = None
# ===== [VIA:NET-BRIDGE:END] =====

import ast
import importlib.util
import os
import re
import sys
import tempfile
from pathlib import Path

VERSION = "v0211"
STEM = "VDF_SystemManager"
TAG = f"VDF_SystemManager {VERSION}"
HERE = Path(__file__).resolve().parent
ETF_STEM = "VDF_ENG078_ActiveETFHoldingsHistory"
_TOKEN = "I_ACCEPT_RESPONSIBLE_" + "SCRAPING"
_NK, _SK = "VIA_NET_" + "CONSENT", "VIA_SCRAPE_" + "CONSENT"
RUNTIME_OK = ("supportive modules/registry/VIA_ActiveETF_HistoryLanes_v0100.json",)   # 引擎執行期會改寫的已追蹤冊
ETF_KEEP_RX = re.compile(r"\[(PASS|FAIL|N/A|DEMOTE)\]|\[探測\]|\[回補\]|\[車道併入\]|checkpoint 日格|\[etfhist\]")
READONLY_TXT = "唯讀(tidy 只乾跑 · 不擷取 · 不搬)"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0210
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


V210 = PRIOR
V209 = V210.V209
V208 = V210.V208
V207 = V208.V207
V194 = V208.V194
_ORIG = {"classify": V208.classify, "plan_steps": V208.plan_steps, "summarize": V207.summarize, "hostrun208": V208.cmd_hostrun, "update": V209.update}
_STATE = {"fetched": False}


def gates_open(env=None) -> bool:
    """VDF 自己的同一把尺(與 ENG078 v0114 vdf_gate_open 相同):只讀環境變數,不設、不印原值。"""
    env = os.environ if env is None else env
    return env.get(_NK) == "YES" and (env.get(_SK) or "") in ("YES", _TOKEN)


def split_etf_args(args: list) -> tuple:
    """把本版的參數拿掉再交給前版(前版不認得)。→ (其餘參數, etf_days, no_etf)。--etf-days 不是整數 = 0(全部)。"""
    rest, days, no_etf, i = [], 0, False, 0
    a = list(args)
    while i < len(a):
        if a[i] == "--no-etf":
            no_etf = True
        elif a[i] == "--etf-days" and i + 1 < len(a):
            try:
                days = max(0, int(a[i + 1]))
            except ValueError:
                days = 0
            i += 1
        else:
            rest.append(a[i])
        i += 1
    return rest, days, no_etf


def _skip_cmd(msg: str, rc: int = 2) -> list:
    return [sys.executable, "-c", f"print({msg!r}, flush=True); raise SystemExit({rc})"]


def etf_steps(days: int, env=None, via: Path | None = None) -> list:
    via = via or V194._p("sm_via_root")()
    eng = V207.tail_of(via / "functional modules" / "VDF" / "engine", ETF_STEM)
    if eng is None:
        return [("⑤ etfhist", _skip_cmd(f"[etfhist] 找不到 {ETF_STEM} 尾版 → 略過"), 60)]
    steps = []
    if gates_open(env):
        steps.append(("⑤ etfhist probe --apply", [sys.executable, str(eng), "probe", "--apply"], 900))
        bf = [sys.executable, str(eng), "backfill"] + (["--max-days", str(days)] if days else [])
        steps.append(("⑥ etfhist backfill" + (f" --max-days {days}" if days else "(全部)"), bf, 7200))
    else:
        msg = ("[etfhist] 網路閘沒開 → 略過 probe / backfill(要跑:在同一個視窗先打 "
               "$env:VIA_NET_CONSENT='YES'; $env:VIA_SCRAPE_CONSENT='YES' 再跑一鍵;閘只活在這個視窗)")
        steps.append(("⑤ etfhist probe/backfill", _skip_cmd(msg), 60))
    steps.append(("⑦ etfhist status", [sys.executable, str(eng), "status"], 300))
    return steps


_PROBE_RX = re.compile(r"\[探測\]\s*(\d+)\s*條\s*·\s*PASS\s*(\d+)")
_CKPT_RX = re.compile(r"checkpoint 日格\s*(\d+)\s*·\s*(\{.*?\})")
DONE_STATES = {"FILLED", "PENDING_TODAY"}


def etf_lamp(name: str, lines: list) -> tuple:
    """⑤⑥⑦ rc 0 時看輸出判燈 → (燈, 理由)。看不懂一律黃(不當綠)。"""
    text = "\n".join(lines)
    if name.startswith("⑤"):
        m = _PROBE_RX.search(text)
        if "雙閘未開" in text or "網路工具缺席" in text:
            return "YELLOW", "網路工具缺席或雙閘未開"
        if not m:
            return "YELLOW", "讀不到探測結果"
        n, passed = int(m.group(1)), int(m.group(2))
        bad = sum(1 for ln in lines if "[FAIL]" in ln or "[DEMOTE]" in ln)
        if n == 0 or passed == 0:
            return "YELLOW", f"探測 {n} 條 · PASS {passed}"
        if bad:
            return "YELLOW", f"探測 {n} 條 · PASS {passed} · 不過 {bad}"
        return "GREEN", f"探測 {n} 條全過"
    if name.startswith("⑥"):
        res = None
        for ln in lines:
            if "[回補]" in ln:
                try:
                    res = ast.literal_eval(ln.split("[回補]", 1)[1].strip())
                except (ValueError, SyntaxError):
                    res = None
        if not isinstance(res, dict):
            return "YELLOW", "讀不到回補結果"
        if res.get("state") != "OK":
            return "YELLOW", f"回補 state {res.get('state')}:{str(res.get('note', ''))[:60]}"
        tried, filled, nosrc = int(res.get("tried") or 0), int(res.get("filled") or 0), int(res.get("no_source") or 0)
        if nosrc:
            return "YELLOW", f"回補 試 {tried} · 補到 {filled} · 缺源 {nosrc}"
        if tried and not filled:
            return "YELLOW", f"回補 試 {tried} 天一天都沒補到"
        return "GREEN", f"回補 試 {tried} · 補到 {filled}"
    if name.startswith("⑦"):
        m = _CKPT_RX.search(text)
        if not m:
            return "YELLOW", "讀不到覆蓋率帳"
        try:
            states = ast.literal_eval(m.group(2))
        except (ValueError, SyntaxError):
            return "YELLOW", "覆蓋率帳格式看不懂"
        if int(m.group(1)) == 0:
            return "YELLOW", "覆蓋率帳 0 格(還沒回補過)"
        rest = {k: v for k, v in (states or {}).items() if k not in DONE_STATES}
        if rest:
            return "YELLOW", "未補齊:" + " · ".join(f"{k} {v}" for k, v in rest.items())
        return "GREEN", "日格都已補齊"
    return "GREEN", ""


def classify(name: str, rc: int, lines: list) -> str:
    if rc == 0 and name[:1] in ("⑤", "⑥", "⑦") and "etfhist" in name:
        lamp, why = etf_lamp(name, lines)
        if why:
            lines.append(f"[etfhist] {name} 判燈 {lamp}:{why}")
        return lamp
    return _ORIG["classify"](name, rc, lines)


def plan_steps(args: list) -> list:
    rest, days, no_etf = split_etf_args(args)
    steps = _ORIG["plan_steps"](rest)
    if not no_etf:
        steps += etf_steps(days)
        _STATE["fetched"] = gates_open()
    return steps


def summarize(lines: list) -> list:
    keep = _ORIG["summarize"](lines)
    extra = [ln for ln in lines if ETF_KEEP_RX.search(ln) and ln not in keep]
    return keep + extra


def hostrun208(args: list) -> int:
    """v0208 的 hostrun 照跑;跑完若 ⑤⑥ 真的有擷取,把摘要開頭的「唯讀 · 不擷取」照實改掉。"""
    _STATE["fetched"] = False
    rc = _ORIG["hostrun208"](args)
    if _STATE["fetched"]:
        try:
            via = V194._p("sm_via_root")()
            f = V194._p("v73_out")(via) / "HOSTRUN_latest.txt"
            if f.is_file():
                t = f.read_text(encoding="utf-8")
                f.write_text(t.replace(READONLY_TXT, "閘開:ETF 持股史有擷取(其餘照舊唯讀:tidy 只乾跑 · 不搬)", 1), encoding="utf-8")
        except OSError as exc:
            print(f"[hostrun] 摘要開頭改寫失敗({type(exc).__name__});內容照舊", flush=True)
    return rc


def _porcelain_path(line: str) -> str:
    p = line[3:].strip()
    if " -> " in p:
        p = p.split(" -> ", 1)[1]
    return p.strip('"')


def update(repo: Path, branch: str) -> list:
    """同 v0209:fetch → 有未提交改動就不切 → 乾淨就切到 origin/<branch>。差別:只有執行期冊(RUNTIME_OK)有改動時照樣切,
    改動由 git 帶著走;git 擋下(兩邊都改過)就照實回報、照現在的版本跑。"""
    _git = V209._git
    f = _git(repo, "fetch", "-q", "origin", branch)
    if f.returncode != 0:
        return [f"[hostrun] 更新:抓不到 origin/{branch}(rc {f.returncode})→ 照現在的版本跑 · {(f.stderr or '').strip()[:160]}"]
    d = _git(repo, "-c", "core.quotepath=off", "status", "--porcelain", "--untracked-files=no")
    dirty = [ln for ln in (d.stdout or "").splitlines() if ln.strip()]
    carried = [ln for ln in dirty if _porcelain_path(ln).endswith(RUNTIME_OK)]
    others = [ln for ln in dirty if ln not in carried]
    if others:
        notes = [f"[hostrun] 更新:本機有 {len(others)} 個未提交的改動(可能是另一個工作階段在用)→ 不切分支、照現在的版本跑"]
        return notes + [f"[hostrun]   {ln}" for ln in others[:10]]
    s = _git(repo, "switch", "-q", "-C", V209.LOCAL_BRANCH, f"origin/{branch}")
    if s.returncode != 0:
        return [f"[hostrun] 更新:切不到 origin/{branch}(rc {s.returncode})→ 照現在的版本跑 · {(s.stderr or '').strip()[:160]}"]
    head = _git(repo, "rev-parse", "--short", "HEAD").stdout.strip()
    notes = [f"[hostrun] 更新:已切到 origin/{branch} @ {head}(本機分支 {V209.LOCAL_BRANCH})"]
    if carried:
        notes.append(f"[hostrun] 更新:執行期冊的改動照帶著走({len(carried)} 支:{', '.join(Path(_porcelain_path(c)).name for c in carried)})")
    return notes


def install():
    V208.classify = classify
    V208.plan_steps = plan_steps
    V207.summarize = summarize
    V208.cmd_hostrun = hostrun208
    V209.update = update


def uninstall():
    V208.classify = _ORIG["classify"]
    V208.plan_steps = _ORIG["plan_steps"]
    V207.summarize = _ORIG["summarize"]
    V208.cmd_hostrun = _ORIG["hostrun208"]
    V209.update = _ORIG["update"]


install()


def cmd_hostrun(args: list) -> int:
    return V209.cmd_hostrun(args)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print(f"[計] {TAG} 自測開始(本版 11 項 + 前版 {PRIOR_PATH.name} 自測 · 暫存夾 · 零網路)", flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("T1 加速器真的載到 · 第 3 行標記 · 網路橋在", VIA_ACCEL is not None and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and VIA_NET_TOOL_PATH is not None)
    combos = [{}, {_NK: "YES"}, {_SK: "YES"}, {_NK: "YES", _SK: "OFF"}, {_NK: "YES", _SK: "YES"}, {_NK: "YES", _SK: _TOKEN}, {_NK: "NO", _SK: "YES"}]
    chk("T2 同意閘只讀:八種組合同 ENG078 v0114 的尺(兩道都開才開)", [gates_open(c) for c in combos] == [False, False, False, False, True, True, False])
    chk("T3 本版參數拿掉再交前版:--etf-days N · --no-etf;壞值 = 0(全部)",
        split_etf_args(["--full", "--etf-days", "5", "--no-etf"]) == (["--full"], 5, True)
        and split_etf_args(["--etf-days", "x"]) == ([], 0, False) and split_etf_args([]) == ([], 0, False))
    with tempfile.TemporaryDirectory(prefix="vdf_sm211_") as td:
        via = Path(td) / "VIA"
        eng_dir = via / "functional modules" / "VDF" / "engine"
        eng_dir.mkdir(parents=True)
        (eng_dir / (ETF_STEM + "_v0110.py")).write_text("print('old')\n", encoding="utf-8")
        (eng_dir / (ETF_STEM + "_v0115.py")).write_text("print('new')\n", encoding="utf-8")
        closed = etf_steps(0, env={}, via=via)
        opened = etf_steps(5, env={_NK: "YES", _SK: "YES"}, via=via)
        full = etf_steps(0, env={_NK: "YES", _SK: "YES"}, via=via)
        none_dir = etf_steps(0, env={}, via=Path(td) / "nowhere")
    chk("T4 閘沒開:⑤⑥ 略過(rc 2 = 黃,不是綠)、⑦ status 照跑;不打網路的那一步不帶 probe / backfill",
        len(closed) == 2 and "SystemExit(2)" in closed[0][1][-1] and closed[1][1][-1] == "status"
        and not any("probe" in c or "backfill" in c for c in closed[0][1][1:2]), closed)
    chk("T5 閘開:⑤ probe --apply · ⑥ backfill --max-days 5 · ⑦ status;用的是 ENG078 尾版(v0115,不是 v0110)",
        [s[1][2:] for s in opened] == [["probe", "--apply"], ["backfill", "--max-days", "5"], ["status"]]
        and all(Path(s[1][1]).name == ETF_STEM + "_v0115.py" for s in opened), opened)
    chk("T6 --etf-days 0 = 全部(不帶 --max-days);找不到 ENG078 → 一步略過亮黃", full[1][1][2:] == ["backfill"] and len(none_dir) == 1
        and "SystemExit(2)" in none_dir[0][1][-1], (full, none_dir))
    keep = summarize(["  [PASS] ISSUER_ARCHIVE:野村投信  00980A 列 49", "[探測] 4 條 · PASS 3", "[回補] {'filled': 3}",
                      "  checkpoint 日格 10 · {}", "[心跳] x", "vv GREEN 8/8"])
    chk("T7 摘要留下 ⑤⑥⑦ 的判決行(PASS/FAIL · 探測 · 回補 · checkpoint),前版規則照舊(心跳不留)",
        any("[PASS]" in k for k in keep) and any("[探測]" in k for k in keep) and any("[回補]" in k for k in keep)
        and any("checkpoint" in k for k in keep) and not any("[心跳]" in k for k in keep) and any("vv GREEN" in k for k in keep), keep)
    import shutil
    import subprocess
    git = shutil.which("git")
    if git:
        with tempfile.TemporaryDirectory(prefix="vdf_sm211_git_") as td:
            t = Path(td)
            run = lambda cwd, *a: subprocess.run([git, *a], cwd=str(cwd), capture_output=True, text=True)
            run(t, "init", "-q", "--bare", "-b", "main", "origin.git")
            run(t, "init", "-q", "-b", "main", "work")
            w = t / "work"
            for k, v in (("user.email", "t@example.invalid"), ("user.name", "t")):
                run(w, "config", k, v)
            book = w / RUNTIME_OK[0]
            book.parent.mkdir(parents=True)
            book.write_text("{}\n", encoding="utf-8")
            (w / "other.txt").write_text("a\n", encoding="utf-8")
            run(w, "add", "-A"); run(w, "commit", "-q", "-m", "c1")
            run(w, "remote", "add", "origin", str(t / "origin.git")); run(w, "push", "-q", "origin", "main")
            (w / "new.txt").write_text("n\n", encoding="utf-8")
            run(w, "add", "-A"); run(w, "commit", "-q", "-m", "c2"); run(w, "push", "-q", "origin", "main")
            run(w, "reset", "-q", "--hard", "HEAD~1")
            book.write_text('{"probe": 1}\n', encoding="utf-8")
            n1 = update(w, "main")
            ok1 = (w / "new.txt").exists() and book.read_text(encoding="utf-8") == '{"probe": 1}\n'
            (w / "other.txt").write_text("b\n", encoding="utf-8")
            n2 = update(w, "main")
        chk("T10 更新倉:只有執行期車道冊改過 → 照樣切到 origin、改動帶著走;別的檔改過 → 照舊不切",
            ok1 and any("已切到" in x for x in n1) and any("帶著走" in x for x in n1) and any("不切分支" in x for x in n2), (n1, n2))
    else:
        chk("T10 更新倉(這台沒有 git → 照實記灰,不算過)", False, "no git")
    cases = [
        ("⑤ etfhist probe --apply", ["  [PASS] a", "  [PASS] b", "[探測] 2 條 · PASS 2 · 撤銷 0"], "GREEN"),
        ("⑤ etfhist probe --apply", ["  [PASS] a", "  [FAIL] b token", "[探測] 2 條 · PASS 1 · 撤銷 0"], "YELLOW"),
        ("⑤ etfhist probe --apply", ["[探測] 0 條 · PASS 0 · 撤銷 0"], "YELLOW"),
        ("⑤ etfhist probe --apply", ["[探測] 網路工具缺席或雙閘未開=誠實停"], "YELLOW"),
        ("⑥ etfhist backfill(全部)", ["[回補] {'state': 'SKIP', 'note': '宇宙缺(先 via-etfuniv)', 'etfs': []}"], "YELLOW"),
        ("⑥ etfhist backfill(全部)", ["[回補] {'state': 'OK', 'tried': 30, 'filled': 30, 'no_source': 0}"], "GREEN"),
        ("⑥ etfhist backfill(全部)", ["[回補] {'state': 'OK', 'tried': 30, 'filled': 20, 'no_source': 10}"], "YELLOW"),
        ("⑥ etfhist backfill(全部)", ["[回補] {'state': 'OK', 'tried': 5, 'filled': 0, 'no_source': 0}"], "YELLOW"),
        ("⑥ etfhist backfill(全部)", ["沒有結果行"], "YELLOW"),
        ("⑦ etfhist status", ["  checkpoint 日格 0 · {} · 車道冊 在"], "YELLOW"),
        ("⑦ etfhist status", ["  checkpoint 日格 40 · {'FILLED': 39, 'PENDING_TODAY': 1} · 車道冊 在"], "GREEN"),
        ("⑦ etfhist status", ["  checkpoint 日格 40 · {'FILLED': 30, 'NO_SOURCE': 10} · 車道冊 在"], "YELLOW"),
    ]
    got = [classify(n, 0, list(ls)) for n, ls, _w in cases]
    chk("T11 (#798 Codex P2)⑤⑥⑦ rc 0 也看輸出判燈:SKIP / 缺源 / 試了沒補到 / 探測有 FAIL / 日格 0 → 黃;做到了才綠;其他步驟照前版",
        got == [w for _n, _l, w in cases] and classify("② vv 上一輪沒過的", 0, []) == "GREEN" and classify("⑥ etfhist backfill(全部)", 124, []) == "RED",
        [(c[0][:3], g, c[2]) for c, g in zip(cases, got)])
    chk("T8 換上的是 v0208 的 plan_steps / cmd_hostrun · v0207 的 summarize · v0209 的 update;本檔不設同意閘、不 import VCGC",
        V208.plan_steps is plan_steps and V208.classify is classify and V208.cmd_hostrun is hostrun208 and V207.summarize is summarize and V209.update is update
        and ("environ[" + "_NK") not in src and "CGC_MDL" not in "".join(l for l in src.splitlines() if l.startswith(("import", "from"))))
    uninstall()
    try:
        rc = PRIOR.selftest() if callable(getattr(PRIOR, "selftest", None)) else 1
    finally:
        install()
    chk("T9 前版 v0210 自測照過(含整條前版鏈;跑前版自測時先還原前版函式)", rc == 0, rc)
    print(f"[計] {TAG} 自測 {sum(ok)}/{len(ok)} {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
