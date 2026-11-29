#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF SystemManager v0212 — 薄尾(v0211 以前一字不動):一鍵的 ETF 步驟真的帶到同意閘 · 引擎單獨啟動成功帳(VDF-REQ069)

主機 2026-11-29 20:50 一鍵實錄(操作員貼回):兩道閘都開了,⑤ probe 卻印「網路工具缺席或雙閘未開」、⑥ 回補試 65 天全記缺源。
根因:v0208 / v0210 的 stream() 為了讓 hostrun 唯讀,開每一步子行程前一律拿掉 VIA_NET_CONSENT / VIA_SCRAPE_CONSENT;
  v0211 加的 ⑤⑥ 照用 stream(),閘就在子行程裡消失了(v0211 的自測只看步驟清單,沒驗子行程環境 —— 本版補上)。
本版:
  ① stream():只有「ENG078 的 probe / backfill」這兩種指令、而且操作員在這個視窗真的開了兩道閘,才把閘原樣帶進子行程;
     其餘每一步照舊拿掉(唯讀不變)。本檔只讀閘、不設、不寫進任何檔。
  ② 引擎單獨啟動成功帳(操作員:「VDF 引擎是可以單獨啟動成功一個算一個 記錄下來」):
     vv 每支引擎尾版各自 --selftest(隔離環境、不靠 VCGC)。本版把每支 PASS 的引擎記進
     VIA_Reports/vdf/manager/VDF_EngineSolo_Ledger.jsonl(只增:同一支、同一個內容雜湊只記一次;不刪、不改舊列)。
     動詞 wins [--record] [--json]:--record = 讀 VV_latest.json 的 PASS 列入帳;不加 = 只看帳。
     hostrun 在 ② vv 之後多一步「②b 單獨啟動成功帳」(= wins --record),摘要印「累計 X / Y 支」。
     帳只在跑的那台機器上(VIA_Reports 不入倉);容器跑出來的列標 Linux,主機標 Windows。
     綁定受測版本(#801 Codex P2):vv 每支引擎測之前、測之後各算一次內容雜湊,兩次相同才在結果列寫 file / sha256_lf;
     成功帳只收帶雜湊的 PASS 列、記的是「受測那一版」,不是現在磁碟上的檔(vv 之後改過的檔不會被記成過)。
     所以 hostrun 的 ② 改用本檔跑 vv(本檔載入時才換得上這層);沒帶雜湊的舊結果一律不記。
     vv --json:成功帳訊息走 stderr,stdout 只留 JSON(#801 Codex P2)。
  ③ 更新倉:VCGC 的 VIA_VCGC_FunctionLedger_v0100.jsonl(VCGC 自己的 test 會在主機上追加)也當執行期冊帶著走;
     其餘檔有改動照舊不切,兩邊都改過 git 會擋(照實回報,不丟改動)。
其餘照 v0211。不碰 TA-Lib · 不 import VCGC · 不改別的系統的檔。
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

import hashlib
import importlib.util
import json
import os
import platform
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

VERSION = "v0212"
STEM = "VDF_SystemManager"
TAG = f"VDF_SystemManager {VERSION}"
HERE = Path(__file__).resolve().parent
_NK, _SK = "VIA_NET_" + "CONSENT", "VIA_SCRAPE_" + "CONSENT"
SOLO_LEDGER = "VDF_EngineSolo_Ledger.jsonl"
NET_VERBS = ("probe", "backfill")
_ENV0: list = [None, None]          # 自測開始時本行程兩道閘的值(驗自測沒去改它)


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0211
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


V211 = PRIOR
V210 = V211.V210
V209 = V211.V209
V208 = V211.V208
V207 = V211.V207
V194 = V211.V194
_ORIG = {"stream": V208.stream, "plan_steps": V208.plan_steps, "runtime_ok": V211.RUNTIME_OK, "run_engines": V194.run_engines}
RUNTIME_OK = V211.RUNTIME_OK + ("supportive modules/registry/VIA_VCGC_FunctionLedger_v0100.jsonl",)


# ---------------------------------------------------------------- ① 閘只帶給 ETF 的兩個連外步驟
def is_etf_net_cmd(cmd: list) -> bool:
    return (isinstance(cmd, list) and len(cmd) >= 3 and Path(str(cmd[1])).name.startswith(V211.ETF_STEM + "_v")
            and str(cmd[2]) in NET_VERBS)


def child_env(cmd: list, env=None) -> dict:
    """子行程環境:預設照 v0208 拿掉兩道閘(唯讀);只有 ENG078 probe / backfill 且這個視窗兩道閘都開,才原樣帶進去。"""
    base = dict(os.environ if env is None else env, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    keep = is_etf_net_cmd(cmd) and V211.gates_open(base)
    if not keep:
        for k in (_NK, _SK):
            base.pop(k, None)
    return base


def stream(cmd: list, timeout: float, out: list, base_env=None) -> int:
    """同 v0210(每步自成行程群組 · 逾時整棵砍 · 回 124);差別只在子行程環境用 child_env()。
    base_env 只給自測用(不改本行程的 os.environ);hostrun 呼叫時不帶 = 用本行程環境。"""
    p = subprocess.Popen(cmd, cwd=tempfile.gettempdir(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", env=child_env(cmd, base_env), stdin=subprocess.DEVNULL,
                         **V210._popen_group_kwargs())
    q: queue.Queue = queue.Queue()

    def reader():
        for ln in p.stdout:
            q.put(ln)
        q.put(None)

    threading.Thread(target=reader, daemon=True).start()
    deadline = time.time() + timeout
    while True:
        try:
            ln = q.get(timeout=0.5)
        except queue.Empty:
            ln = ""
        if ln is None:
            try:
                return p.wait(timeout=60)
            except subprocess.TimeoutExpired:
                V210.kill_tree(p)
                return 124
        if ln:
            print(ln, end="", flush=True)
            out.append(ln.rstrip("\n"))
        if time.time() > deadline:
            V210.kill_tree(p)
            out.append(f"[hostrun] 逾時 {timeout}s → 整棵行程樹砍掉")
            return 124


# ---------------------------------------------------------------- ② 引擎單獨啟動成功帳
def sha_lf(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _read_ledger(f: Path) -> list:
    rows = []
    if f.is_file():
        for ln in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                rows.append(json.loads(ln))
            except ValueError:
                continue
    return rows


def record_wins(root: Path, out_dir: Path, items=None, vv_rows=None, at: str | None = None) -> dict:
    """VV_latest.json 的 PASS 列 → 成功帳(同 family + 同雜湊只記一次)。只收帶受測雜湊的列,記受測那一版。
    回 {新增, 累計曾過, 現版本已驗過, 總數, 還沒過, 沒綁版本而沒記}。"""
    items = dict(V194.engine_items(root)) if items is None else dict(items)
    if vv_rows is None:
        vvf = out_dir / "VV_latest.json"
        vv_rows = (json.loads(vvf.read_text(encoding="utf-8")).get("engine_rows") or []) if vvf.is_file() else []
    f = out_dir / SOLO_LEDGER
    old = _read_ledger(f)
    seen = {(r.get("family"), r.get("sha256_lf")) for r in old}
    at = at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    new, unbound = [], 0
    for r in vv_rows:
        fam = r.get("family")
        if r.get("result") != "PASS" or fam not in items:
            continue
        h, fname = r.get("sha256_lf"), r.get("file")
        if not h or not fname:                       # 沒帶受測版本的雜湊(舊 vv 結果、或測的期間檔被改)→ 不記
            unbound += 1
            continue
        if (fam, h) in seen:
            continue
        seen.add((fam, h))
        new.append({"at": at, "family": fam, "file": fname, "sha256_lf": h, "rc": r.get("rc"), "secs": r.get("secs"),
                    "where": platform.system() or "?", "manager": TAG, "how": "vv:隔離環境單獨 --selftest(不靠 VCGC)"})
    if new:
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(f, "a", encoding="utf-8") as fh:
            for row in new:
                fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    passed = {r.get("family") for r in old + new}
    cur = {fam: sha_lf(Path(p)) for fam, p in items.items() if Path(p).is_file()}
    current_ok = {r.get("family") for r in old + new if cur.get(r.get("family")) == r.get("sha256_lf")}
    never = sorted(fam for fam in items if fam not in passed)
    return {"new": len(new), "ever": len(passed & set(items)), "current": len(current_ok & set(items)), "total": len(items),
            "never": never, "unbound": unbound, "ledger": str(f)}


def cmd_wins(args: list, out=None) -> int:
    out = out or sys.stdout
    root = V194._p("sm_via_root")()
    out_dir = V194._p("v73_out")(root)
    if "--record" in args:
        res = record_wins(root, out_dir)
    else:
        res = record_wins(root, out_dir, vv_rows=[])
    if "--json" in args:
        print(json.dumps(res, ensure_ascii=False, indent=1), file=out)
    else:
        print(f"[單獨啟動] 成功帳 · 這一步新增 {res['new']} · 累計曾過 {res['ever']} / {res['total']} 支"
              f" · 現版本已驗過 {res['current']} / {res['total']} · 還沒過過 {len(res['never'])} 支"
              + (f" · 沒綁受測版本而沒記 {res['unbound']}" if res["unbound"] else ""), file=out, flush=True)
        if res["never"]:
            print("[單獨啟動] 還沒過過:" + " · ".join(res["never"][:20]) + (" …" if len(res["never"]) > 20 else ""), file=out, flush=True)
        print(f"[收據] {Path(res['ledger']).name}(只增;只在這台機器)", file=out, flush=True)
    return 0


def run_engines(items, *a, **k):
    """包住目前裝在 v0194 模組上的 run_engines(v0197 並行 + 逾時重跑 → v0202 主機環境):每支測前測後各算一次雜湊,
    相同才在結果列寫 file / sha256_lf(= 受測那一版);測的期間檔被改 → 寫 hash_changed_during_test,不綁版本。"""
    items = list(items)
    before = {}
    for fam, p in items:
        try:
            before[fam] = sha_lf(Path(p))
        except OSError:
            continue
    res = _ORIG["run_engines"](items, *a, **k)
    paths = {fam: Path(p) for fam, p in items}
    for r in (res or {}).get("rows", []) if isinstance(res, dict) else []:
        fam = r.get("family")
        b, p = before.get(fam), paths.get(fam)
        if not b or p is None:
            continue
        try:
            after = sha_lf(p)
        except OSError:
            after = None
        if after == b:
            r["file"], r["sha256_lf"] = p.name, b
        else:
            r["hash_changed_during_test"] = True
    return res


# ---------------------------------------------------------------- 接進 hostrun
def plan_steps(args: list) -> list:
    steps = _ORIG["plan_steps"](args)
    me = str(Path(__file__).resolve())
    for i, s in enumerate(steps):
        if s[0].startswith("②") and s[1] and len(s[1]) > 2 and s[1][2] == "vv":
            cmd = list(s[1])
            cmd[1] = me                                  # 用本檔跑 vv:受測版本的雜湊這層才換得上
            steps[i] = (s[0], cmd, s[2])
            steps.insert(i + 1, ("②b 單獨啟動成功帳", [sys.executable, me, "wins", "--record"], 300))
            break
    return steps


def install():
    V194.run_engines = run_engines
    V208.stream = stream
    V208.plan_steps = plan_steps
    V211.RUNTIME_OK = RUNTIME_OK


def uninstall():
    V194.run_engines = _ORIG["run_engines"]
    V208.stream = _ORIG["stream"]
    V208.plan_steps = _ORIG["plan_steps"]
    V211.RUNTIME_OK = _ORIG["runtime_ok"]


install()
V211.ETF_KEEP_RX = re.compile(V211.ETF_KEEP_RX.pattern + r"|\[單獨啟動\]")


def cmd_hostrun(args: list) -> int:
    return V209.cmd_hostrun(args)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    _ENV0[:] = [os.environ.get(_NK), os.environ.get(_SK)]
    print(f"[計] {TAG} 自測開始(本版 10 項 + 前版 {PRIOR_PATH.name} 自測 · 暫存夾 · 零網路)", flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("T1 加速器真的載到 · 第 3 行標記 · 網路橋在", VIA_ACCEL is not None and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and VIA_NET_TOOL_PATH is not None)
    eng = f"/x/{V211.ETF_STEM}_v0115.py"
    opened = {_NK: "YES", _SK: "YES", "PATH": "p"}
    e_probe = child_env([sys.executable, eng, "probe", "--apply"], opened)
    e_back = child_env([sys.executable, eng, "backfill"], opened)
    e_stat = child_env([sys.executable, eng, "status"], opened)
    e_vv = child_env([sys.executable, "/x/VDF_SystemManager_v0207.py", "vv"], opened)
    e_closed = child_env([sys.executable, eng, "probe", "--apply"], {_NK: "YES"})
    chk("T2 (主機實錄)閘開時 ENG078 probe / backfill 子行程帶到兩道閘;status · vv · 其他步驟照舊拿掉;只開一道 = 都不帶",
        e_probe.get(_NK) == "YES" and e_probe.get(_SK) == "YES" and e_back.get(_NK) == "YES"
        and _NK not in e_stat and _NK not in e_vv and _SK not in e_vv and _NK not in e_closed and _SK not in e_closed)
    probe_code = "import os;print('NET', os.environ.get('VIA_NET_' + 'CONSENT'), os.environ.get('VIA_SCRAPE_' + 'CONSENT'))"
    with tempfile.TemporaryDirectory(prefix="vdf_sm212_") as td:
        fake = Path(td) / f"{V211.ETF_STEM}_v0115.py"
        fake.write_text(probe_code + "\n", encoding="utf-8")
        given = dict(os.environ)
        given.update({_NK: "YES", _SK: "YES"})         # 只是交給子行程的字典;本行程的 os.environ 不動
        l1, l2 = [], []
        r1 = stream([sys.executable, str(fake), "probe", "--apply"], 30, l1, base_env=given)
        r2 = stream([sys.executable, str(fake), "status"], 30, l2, base_env=given)
    chk("T3 真的開子行程驗:probe 子行程看得到 YES YES;status 子行程看不到(None None)",
        r1 == 0 and l1 == ["NET YES YES"] and r2 == 0 and l2 == ["NET None None"], (l1, l2))
    def fake_run(items, *_a, **_k):          # 假的前版 run_engines:照給定結果回列;可在「測的期間」改檔
        rows = []
        for fam, p in items:
            if fam in mutate_during:
                Path(p).write_text("edited mid-test\n", encoding="utf-8")
            rows.append({"family": fam, "result": results.get(fam, "PASS"), "rc": 0, "secs": 0.1})
        return {"rows": rows}

    with tempfile.TemporaryDirectory(prefix="vdf_sm212_win_") as td:
        t = Path(td)
        a, b, c = t / "VDF_ENG001_A_v0101.py", t / "VDF_ENG002_B_v0103.py", t / "VDF_ENG003_C_v0100.py"
        for p, body in ((a, "a\n"), (b, "b\n"), (c, "c\n")):
            p.write_text(body, encoding="utf-8")
        items = {"VDF_ENG001_A": a, "VDF_ENG002_B": b, "VDF_ENG003_C": c}
        keep = _ORIG["run_engines"]
        _ORIG["run_engines"] = fake_run
        try:
            results, mutate_during = {"VDF_ENG001_A": "PASS", "VDF_ENG002_B": "FAIL", "VDF_ENG003_C": "NODATA"}, set()
            rows1 = run_engines(list(items.items()))["rows"]
            s1 = record_wins(t, t / "out", items=items, vv_rows=rows1, at="2026-11-29T00:00:00Z")
            s2 = record_wins(t, t / "out", items=items, vv_rows=rows1, at="2026-11-29T00:01:00Z")
            results = {"VDF_ENG002_B": "PASS"}
            rows2 = run_engines([("VDF_ENG002_B", b)])["rows"]
            s3 = record_wins(t, t / "out", items=items, vv_rows=rows2, at="2026-11-29T00:02:00Z")
            a.write_text("a changed\n", encoding="utf-8")
            s4 = record_wins(t, t / "out", items=items, vv_rows=rows1, at="2026-11-29T00:03:00Z")   # 舊 PASS 列重送
            results = {"VDF_ENG001_A": "PASS"}
            rows5 = run_engines([("VDF_ENG001_A", a)])["rows"]
            s5 = record_wins(t, t / "out", items=items, vv_rows=rows5, at="2026-11-29T00:04:00Z")
            mutate_during = {"VDF_ENG003_C"}
            results = {"VDF_ENG003_C": "PASS"}
            rows6 = run_engines([("VDF_ENG003_C", c)])["rows"]
            s6 = record_wins(t, t / "out", items=items, vv_rows=rows6, at="2026-11-29T00:05:00Z")
            s7 = record_wins(t, t / "out", items=items, vv_rows=[{"family": "VDF_ENG003_C", "result": "PASS", "rc": 0}],
                             at="2026-11-29T00:06:00Z")
        finally:
            _ORIG["run_engines"] = keep
        led = _read_ledger(t / "out" / SOLO_LEDGER)
    chk("T4 成功帳:只記 PASS(FAIL / NODATA 不記);同一支同雜湊重跑不重記;記的是受測時的檔名與雜湊",
        s1["new"] == 1 and s2["new"] == 0 and s1["ever"] == 1 and s1["never"] == ["VDF_ENG002_B", "VDF_ENG003_C"]
        and rows1[0].get("sha256_lf") and rows1[0].get("file") == a.name, (s1, s2, rows1))
    chk("T5 一個算一個:之後才過的那支加進來;累計只增", s3["new"] == 1 and s3["ever"] == 2 and s3["never"] == ["VDF_ENG003_C"], s3)
    chk("T6 (#801 Codex P2)vv 之後改了檔再送舊 PASS → 不記新版(現版本已驗過減一、累計不減);新版真的測過才記一列",
        s4["new"] == 0 and s4["ever"] == 2 and s4["current"] == 1 and s5["new"] == 1 and s5["current"] == 2 and len(led) == 3
        and led[0]["file"] == "VDF_ENG001_A_v0101.py" and led[0]["at"] == "2026-11-29T00:00:00Z", (s4, s5, led))
    chk("T10 (#801 Codex P2)測的期間檔被改 → 結果列不帶雜湊、標 hash_changed_during_test、不記;沒帶雜湊的 PASS(舊 vv 結果)也不記",
        rows6[0].get("hash_changed_during_test") is True and "sha256_lf" not in rows6[0] and s6["new"] == 0 and s6["unbound"] == 1
        and s7["new"] == 0 and s7["unbound"] == 1 and "VDF_ENG003_C" in s7["never"], (rows6, s6, s7))
    import io
    buf_out, buf_err = io.StringIO(), io.StringIO()
    with tempfile.TemporaryDirectory(prefix="vdf_sm212_json_") as td:
        saved = (V194._p, )
        root = Path(td)
        orig_p = V194._p

        def fake_p(name):
            if name == "sm_via_root":
                return lambda: root
            if name == "v73_out":
                return lambda r: root / "out"
            return orig_p(name)

        V194._p = fake_p
        keep_items = V194.engine_items
        V194.engine_items = lambda r: []
        try:
            import contextlib
            with contextlib.redirect_stdout(buf_out):
                cmd_wins(["--record"], out=buf_err)
        finally:
            V194._p = orig_p
            V194.engine_items = keep_items
    chk("T11 (#801 Codex P2)vv --json 時成功帳訊息走 stderr:stdout 一個字都沒有",
        buf_out.getvalue() == "" and "[單獨啟動]" in buf_err.getvalue(), (buf_out.getvalue()[:80], buf_err.getvalue()[:80]))
    steps = plan_steps(["--no-etf"])
    names = [s[0] for s in steps]
    chk("T7 hostrun 的 ② vv 改用本檔跑(受測雜湊這層才在);之後多一步 ②b 成功帳(wins --record);摘要留 [單獨啟動] 行",
        any(n.startswith("②b") for n in names) and names.index(next(n for n in names if n.startswith("②b"))) == 2
        and steps[2][1][-2:] == ["wins", "--record"] and Path(steps[2][1][1]).name == Path(__file__).name
        and Path(steps[1][1][1]).name == Path(__file__).name and steps[1][1][2] == "vv"
        and any("[單獨啟動]" in k for k in V207.summarize(["[單獨啟動] 成功帳 · 本輪新增 1"])), names)
    chk("T8 更新倉:VCGC 功能帳也算執行期冊(帶著走);換上的是 v0208 的 stream / plan_steps、v0211 的 RUNTIME_OK;本檔不設閘",
        "supportive modules/registry/VIA_VCGC_FunctionLedger_v0100.jsonl" in V211.RUNTIME_OK
        and V208.stream is stream and V208.plan_steps is plan_steps and V194.run_engines is run_engines and ("os.environ[" + "_NK]") not in src
        and os.environ.get(_NK) == _ENV0[0] and os.environ.get(_SK) == _ENV0[1]
        and "CGC_MDL" not in "".join(l for l in src.splitlines() if l.startswith(("import", "from"))))
    uninstall()
    try:
        rc = PRIOR.selftest() if callable(getattr(PRIOR, "selftest", None)) else 1
    finally:
        install()
    chk("T9 前版 v0211 自測照過(含整條前版鏈;跑前版自測時先還原前版函式)", rc == 0, rc)
    print(f"[計] {TAG} 自測 {sum(ok)}/{len(ok)} {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["wins"]:
        return cmd_wins(a[1:])
    if a[:1] == ["vv"]:
        rc = PRIOR.main(a)
        side = sys.stderr if "--json" in a else sys.stdout      # vv --json:stdout 只留 JSON(#801 Codex P2)
        try:
            root = V194._p("sm_via_root")()
            res = record_wins(root, V194._p("v73_out")(root))
            print(f"[單獨啟動] vv 後入帳:新增 {res['new']} 支"
                  + (f" · 沒綁受測版本而沒記 {res['unbound']}" if res["unbound"] else "")
                  + "(累計看 wins;vv 只測了部分引擎時這裡不算總數)", file=side, flush=True)
        except (OSError, ValueError) as exc:
            print(f"[單獨啟動] 成功帳沒寫成({type(exc).__name__});vv 結果照舊", file=side, flush=True)
        return rc
    return PRIOR.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
