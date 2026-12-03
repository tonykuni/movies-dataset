#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN2_MarketFetch v0115 — 薄尾(載入旁邊的 v0114 · 不改它一字 · VDF 引擎也不改):過去視窗要「整段都有」才算落盤 / 才記帳。

為什麼(PR 審查 2026-12-03 兩則 P1,對 v0114 實證):
  a. v0114 的落盤判定只比「每檔日期 = 聯集」+「結束日前最後平日在聯集」:單一代號時「等於聯集」必成立 → 分區只有視窗最後一天
     也算落盤;多檔同缺前面同一天(那天整天報價請求失敗,引擎 def_collect_daily 記 issue 後照跑下一天)也算落盤 → 永遠略過。
  b. v0114 對 rc 2 一律記帳:引擎 v039 抓不到資料(暫時斷線 · 報價失敗)也回 2(PARTIAL),記帳後 settled_in_ledger 永遠略過,
     歷史缺口要等 --refetch-all 才補。
v0115 規則(只換三個判定;視窗怎麼排、引擎怎麼跑照 v0114 / v0113):
  ① 休市日只認證據:引擎自己的事件帳 <vdf>/logs/fetch_ledger.jsonl 裡官方回「查無資料」的日子(OFFICIAL_NO_DATA / NO_SESSION_DATA)。
  ② 落盤 = 視窗內每個「非休市平日」每個代號都有列(停牌 / 新上市缺日 → 不算 → 照跑一次)。
  ③ 記帳(rc 0 / 2)= 視窗內每個「非休市平日」至少一個代號有列(整天抓到了;個別代號缺 = 停牌,終態)。
     有一天全部代號都沒有、又不是官方休市 = 那天沒抓到 → 不記帳,下輪照跑。一列都沒有 → 不記帳。
  ④ v0114 寫的帳(沒有 rule 欄)不算數 → 那些視窗再跑一次,過了 ③ 才用 v0115 的規則記回去。
  ⑤ --refetch-all 照舊(回 v0113 行為)。帳仍只記視窗與 rc(不含價格),原子寫入(暫存檔 + os.replace · LF)。
動詞與參數同 v0114(--fetch / --fill / --doctor / --refetch-all / --selftest);本檔沒定義的公開名稱經 PEP 562 轉給 v0114。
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

import datetime as _dt
import importlib.util
import json
import os
import sys
import tempfile
from pathlib import Path

VERSION = "v0115"
HERE = Path(__file__).resolve().parent
FAMILY = "VRN2_MarketFetch"
COVERAGE_RULE = "coverage-v0115"                     # 帳列帶這個欄才算數(v0114 的帳列沒有)
CLOSED_EVENTS = ("OFFICIAL_NO_DATA", "NO_SESSION_DATA")


def _prior_file(folder=None):
    """本檔旁「比自己小的最大版」(glob 取 · 不釘死前版檔名;換版不斷)。沒有 = None。"""
    best = (-1, None)
    for p in Path(folder or HERE).glob(FAMILY + "_v*.py"):
        tail = p.stem[len(FAMILY) + 2:]
        if tail.isdigit() and len(tail) == 4 and best[0] < int(tail) < int(VERSION[1:]):
            best = (int(tail), p)
    return best[1]


PRIOR_FILE = _prior_file()


def _load_prior():
    p = PRIOR_FILE
    if p is None or not p.exists():
        raise FileNotFoundError("前版不在本檔旁(%s)· 先 git restore 前版" % HERE)
    spec = importlib.util.spec_from_file_location("vrn2_marketfetch_prior_" + p.stem[-5:], str(p))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


M = _load_prior()                                    # v0114(它在載入時已把 v0113 的 plan_windows / _run_engine / fetch 換成自己的)
_STATE = M._STATE
_ORIG_SETTLED_ON_DISK = M.settled_on_disk
_ORIG_RECORD = M.record_window
_CLOSED_CACHE = {}


def closed_days(vdf: Path) -> set:
    """引擎事件帳裡官方回「查無資料」的日子(全部);讀不到 → 空集合(只會多跑)。依檔案大小 + mtime 快取。"""
    p = Path(vdf) / "logs" / "fetch_ledger.jsonl"
    try:
        st = p.stat()
    except OSError:
        return set()
    key = (str(p), st.st_size, st.st_mtime_ns)
    if key in _CLOSED_CACHE:
        return _CLOSED_CACHE[key]
    out, bad = set(), 0
    try:
        with p.open(encoding="utf-8", errors="replace") as fh:
            for ln in fh:
                if "NO_" not in ln:
                    continue
                try:
                    ev = json.loads(ln)
                except ValueError:                                          # 半行(引擎正在寫)/ 壞行 → 計數、照報
                    bad += 1
                    continue
                if isinstance(ev, dict) and ev.get("event") in CLOSED_EVENTS and ev.get("date"):
                    out.add(str(ev["date"])[:10])
    except OSError as exc:                                                    # 讀不到就當沒有休市證據(只會多跑)
        _STATE["read_note"] = (_STATE.get("read_note") or "") + " closed:%s" % type(exc).__name__
        return set()
    if bad:
        _STATE["read_note"] = (_STATE.get("read_note") or "") + " closed:壞行%d" % bad
    _CLOSED_CACHE.clear()
    _CLOSED_CACHE[key] = out
    return out


def trading_days(vdf: Path, s0: str, e0: str) -> list:
    """[s0, e0] 的平日,扣掉有官方休市證據的日子。"""
    closed = closed_days(vdf)
    d, end, out = _dt.date.fromisoformat(s0), _dt.date.fromisoformat(e0), []
    while d <= end:
        if d.weekday() < 5 and d.isoformat() not in closed:
            out.append(d.isoformat())
        d += _dt.timedelta(days=1)
    return out


def settled_on_disk(vdf: Path, tickers, s0: str, e0: str) -> bool:
    """落盤 = 每個非休市平日每個代號都有列。"""
    got = M.stored_dates(vdf, tickers, s0, e0)
    want = set(trading_days(vdf, s0, e0))
    if not got or not want:
        return False
    return all(want <= v for v in got.values())


def acquired_window(vdf: Path, tickers, s0: str, e0: str) -> bool:
    """這一跑真的抓到整段:每個非休市平日至少一個代號有列(個別代號缺 = 停牌 / 未上市,是終態)。"""
    got = M.stored_dates(vdf, tickers, s0, e0)
    want = set(trading_days(vdf, s0, e0))
    if not got or not want:
        return False
    return want <= set().union(*got.values())


def settled_in_ledger(vdf: Path, tickers, s0: str, e0: str) -> bool:
    ts = set(tickers)
    return any(w.get("start") == s0 and w.get("end") == e0 and ts <= set(w.get("tickers", [])) and w.get("rc") in (0, 2)
               and w.get("rule") == COVERAGE_RULE for w in M.read_ledger(vdf))


def record_window(vdf: Path, tickers, s0: str, e0: str, rc: int) -> bool:
    if rc not in (0, 2):
        return False
    if not acquired_window(vdf, tickers, s0, e0):
        _STATE["unsettled"] = _STATE.get("unsettled", 0) + 1                   # 有一天整天沒抓到 → 不記帳,下輪照跑
        return False
    rows = [w for w in M.read_ledger(vdf) if not (w.get("start") == s0 and w.get("end") == e0 and set(w.get("tickers", [])) <= set(tickers))]
    rows.append({"start": s0, "end": e0, "tickers": sorted(set(tickers)), "rc": rc, "rule": COVERAGE_RULE,
                 "ts": _dt.datetime.now().isoformat(timespec="seconds"), "by": FAMILY + " " + VERSION})
    p = M._ledger_path(vdf)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".settled_", suffix=".tmp", dir=str(p.parent))
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"version": VERSION, "note": "只記視窗與 rc · 不含價格", "windows": rows}, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, p)
    return True


M.settled_on_disk = settled_on_disk                  # v0114 的 plan_windows / _run_engine 以全域名稱叫這三個 → 在 v0114 模組裡換
M.settled_in_ledger = settled_in_ledger
M.record_window = record_window


def __getattr__(name: str):
    """PEP 562:本檔沒定義的公開名稱一律轉給前版 v0114(它再轉 v0113)。"""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(M, name)


def selftest(argv: list) -> int:
    res = []

    def chk(name, ok, note=""):
        res.append(bool(ok)); print("  [%s] %s%s" % ("OK" if ok else "NG", name, (" · " + note) if note else ""), flush=True)

    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋執行時載到 · 第 3 行標記", VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:"))
    me = sys.modules.get(__name__)
    chk("② 前版 v0114 經 glob 載入 · 三個判定在 v0114 模組裡換掉 · 公開名稱轉前版",
        M.VERSION == "v0114" and M.settled_on_disk is settled_on_disk and M.settled_in_ledger is settled_in_ledger
        and M.record_window is record_window and me is not None and getattr(me, "plan_windows") is M.plan_windows, PRIOR_FILE.name)
    import subprocess
    r = subprocess.run([sys.executable, "-X", "utf8", str(PRIOR_FILE), "--selftest"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900)
    chk("③ 前版 v0114 自測照過(子行程 · 不受本檔換綁影響)", r.returncode == 0 and "PASS" in r.stdout, (r.stdout.strip().splitlines() or ["(無輸出)"])[-1][:80])
    try:
        import pandas  # noqa: F401
        has_pd = True
    except ImportError:
        has_pd = False
    if not has_pd:
        chk("④–⑫ 落盤 / 記帳判定(缺 pandas → 黃 · 造不了分區)", False)
    else:
        with tempfile.TemporaryDirectory(prefix="vrn2_mf115_") as td:
            vdf = Path(td) / "vdf"
            wk = ["2025-05-26", "2025-05-27", "2025-05-28", "2025-05-29", "2025-05-30"]     # 週一 ~ 週五
            s0, e0 = "2025-05-24", "2025-05-31"
            M._write_part(vdf, "2330", wk); M._write_part(vdf, "6488", wk)
            chk("④ 整段都有 → 算落盤", settled_on_disk(vdf, ["2330", "6488"], s0, e0))
            M._write_part(vdf, "1101", wk[-1:])
            chk("⑤ P1:單一代號只有最後一天 → 不算(v0114 判成落盤 = 重現)",
                not settled_on_disk(vdf, ["1101"], s0, e0) and _ORIG_SETTLED_ON_DISK(vdf, ["1101"], s0, e0))
            M._write_part(vdf, "2002", wk[1:]); M._write_part(vdf, "2603", wk[1:])
            chk("⑥ P1:多檔同缺前面同一天(沒有休市證據)→ 不算(v0114 判成落盤 = 重現)",
                not settled_on_disk(vdf, ["2002", "2603"], s0, e0) and _ORIG_SETTLED_ON_DISK(vdf, ["2002", "2603"], s0, e0))
            (vdf / "logs").mkdir(parents=True, exist_ok=True)
            with (vdf / "logs" / "fetch_ledger.jsonl").open("w", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"at": "x", "event": "OFFICIAL_NO_DATA", "market": "TWSE", "date": "2025-05-26 00:00:00"}) + "\n")
                fh.write(json.dumps({"at": "x", "event": "FETCH", "date": "2025-05-27"}) + "\n")
            chk("⑦ 缺的那天有官方休市證據(事件帳 OFFICIAL_NO_DATA)→ 算落盤", settled_on_disk(vdf, ["2002", "2603"], s0, e0))
            (vdf / "logs" / "fetch_ledger.jsonl").write_text("", encoding="utf-8")
            chk("⑧ P1:rc 2 但一列都沒抓到 → 不記帳(v0114 會記 = 重現)",
                not record_window(vdf, ["9999"], s0, e0, 2) and not M.settled_in_ledger(vdf, ["9999"], s0, e0)
                and _ORIG_RECORD(Path(td) / "vdf_v0114", ["9999"], s0, e0, 2))
            chk("⑨ P1:rc 2 有一天全部代號都沒有(報價請求失敗)→ 不記帳", not record_window(vdf, ["2002", "2603"], s0, e0, 2))
            M._write_part(vdf, "6669", wk[:2] + wk[3:])
            chk("⑩ rc 2 個別代號缺日(停牌)但每天都有人有 → 記帳(帶 rule)· 之後帳上算數 · 帳不含價格 · LF",
                record_window(vdf, ["2330", "6669"], s0, e0, 2) and settled_in_ledger(vdf, ["6669"], s0, e0)
                and "close" not in M._ledger_path(vdf).read_text(encoding="utf-8").lower() and b"\r\n" not in M._ledger_path(vdf).read_bytes())
            old = json.loads(M._ledger_path(vdf).read_text(encoding="utf-8"))
            old["windows"].append({"start": "2025-01-01", "end": "2025-01-07", "tickers": ["1101"], "rc": 2, "by": "VRN2_MarketFetch v0114"})
            M._ledger_path(vdf).write_text(json.dumps(old), encoding="utf-8")
            chk("⑪ v0114 寫的帳列(沒有 rule)不算數 → 照跑", not settled_in_ledger(vdf, ["1101"], "2025-01-01", "2025-01-07"))
            _STATE.update(vdf=vdf, refetch_all=False)
            rows = [{"TICKER": "1101", "REPORT_DATE": "2025-06-01"}]
            w, _, _ = M.plan_windows(rows, _dt.date(2026, 12, 3), None)
            chk("⑫ 經 v0114 plan_windows:只有最後一天的過去視窗照排進去(沒被略過)",
                any("1101" in ts and e < "2026-11-26" for (s, e), ts in w) and not _STATE["skipped"], str([x[0] for x in w]))
            _STATE.update(vdf=None)
    import ast
    try:
        tree = ast.parse(src); compile(src, __file__, "exec")
        mods = {(n.module or "") for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        ok = "VIA_SuperAccel_Module" in mods and not any(m.split(".")[0].lower() == "ta" + "lib" for m in mods)
    except SyntaxError:
        ok = False
    chk("⑬ ast.parse + compile 過 · 語法樹匯入加速器 · 不含 TA-Lib", ok)
    n, bad = len(res), res.count(False)
    print("[計] VRN2_MarketFetch %s 自測 %d/%d · %s" % (VERSION, n - bad, n, "PASS" if not bad else "FAIL"), flush=True)
    return 0 if not bad else 1


def main(argv: list) -> int:
    if "--selftest" in argv:
        return selftest(argv)
    return M.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
