#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN2_MarketFetch v0114 — 薄尾(載入旁邊的 v0113 · 不改它一字 · VDF 引擎也不改):已落盤的過去視窗不再每輪重跑。

為什麼(主機 v0137 兩輪貼回 2026-12-03 080702 / 210607 實證):
  ⑥e 每輪把每份報告的過去日線視窗全部重跑一次。VDF 引擎 v039 只在「那天每個代號都在、而且全部 COMPLETE」時才略過一天;
  過去的 PARTIAL(例:沒有當沖資料)/ REVIEW(例:CLOSE_MISMATCH)是終態,永遠不會變 COMPLETE → 那幾天每輪都重寫分區。
  兩輪重複的過去日 17 個;2026-05-13~05-20(9 檔)那一跑在日迴圈後又寫了約 2700 秒 → 早上 3051 秒跑完、晚上撞 1920 秒被殺,
  最新視窗因此沒跑到;被殺時子行程寫已關的管線 → Windows 回 [Errno 22] Invalid argument(是被殺的後果,不是另一個錯)。

v0114 規則(只動「要不要送進引擎」,引擎怎麼抓、怎麼還原一律照舊):
  ① 最新視窗(今天 - 7 天 ~ 今天 · 全部代號)每輪都跑,而且排第一個跑 → 引擎每跑一次就對這些代號的全部既存歷史重算 Yahoo 還原因子,
     所以過去日子的還原價照樣每輪更新(v0104「價格 / 還原價每輪重抓」的目的不變)。
  ② 過去視窗(結束日早於今天 - 7 天 = 引擎 DEFAULT_REFRESH_DAYS · 官方 T+2 更正期已過)在下列任一成立時略過:
       a. 已落盤:<vdf>/parquet/tw_equity_daily/ticker=*/year=*/data.parquet 裡,視窗內每個代號的日期都等於全部代號日期的聯集,
          而且視窗結束日(含)以前最後一個平日也在聯集裡(中途被殺 → 尾端缺日 → 不算落盤)
       b. 帳上有:本檔自己的帳 <vdf>/VRN2_MarketFetch_settled.json 記過同一視窗(同起訖 · 代號為其子集)跑完 rc 0 / 2
     停牌 / 新上市造成的缺日、連假造成的結束日休市 → a 不成立 → 照跑一次,跑完 rc 0 / 2 記帳,之後靠 b 略過。
  ③ --refetch-all = 回到 v0113 行為(全部視窗照跑、不讀帳、不寫帳)。
  帳只記視窗與 rc(不含任何價格),原子寫入(暫存檔 + os.replace · LF)。讀不到 parquet(沒裝 pyarrow / pandas)→ a 不成立,只靠 b。

動詞與參數同 v0113(--fetch / --fill / --doctor / --selftest)· 新增 --refetch-all。本檔沒定義的公開名稱經 PEP 562 轉給 v0113。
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

VERSION = "v0114"
HERE = Path(__file__).resolve().parent
FAMILY = "VRN2_MarketFetch"


def _prior_file(folder=None):
    """本檔旁「比自己小的最大版」(glob 取 · 不釘死前版檔名;換版不斷)。沒有 = None。"""
    best = (-1, None)
    for p in Path(folder or HERE).glob(FAMILY + "_v*.py"):
        tail = p.stem[len(FAMILY) + 2:]
        if tail.isdigit() and len(tail) == 4 and best[0] < int(tail) < int(VERSION[1:]):
            best = (int(tail), p)
    return best[1]


PRIOR_FILE = _prior_file()
PRIOR_NAME = PRIOR_FILE.name if PRIOR_FILE else "(本檔旁沒有比 %s 小的 %s)" % (VERSION, FAMILY)
SETTLE_DAYS = 7                                    # = VDF 引擎 DEFAULT_REFRESH_DAYS(T+2 更正 + 週末)
LEDGER_NAME = "VRN2_MarketFetch_settled.json"
_STATE = {"vdf": None, "refetch_all": False, "skipped": [], "recorded": 0, "read_note": ""}


def _load_prior():
    p = PRIOR_FILE
    if p is None or not p.exists():
        raise FileNotFoundError("前版 %s 不在本檔旁(%s)· 先 git restore 前版" % (PRIOR_NAME, HERE))
    spec = importlib.util.spec_from_file_location("vrn2_marketfetch_prior_" + p.stem[-5:], str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PRIOR = _load_prior()
_ORIG_PLAN = PRIOR.plan_windows
_ORIG_RUN = PRIOR._run_engine
_ORIG_FETCH = PRIOR.fetch


def _iso(x) -> str:
    return str(x)[:10]


def _last_weekday(e0: _dt.date) -> _dt.date:
    d = e0
    while d.weekday() >= 5:
        d -= _dt.timedelta(days=1)
    return d


def _read_dates(p: Path):
    try:
        import pyarrow.parquet as pq
        return [_iso(v) for v in pq.read_table(str(p), columns=["date"]).column("date").to_pylist() if v is not None]
    except Exception as exc:  # noqa: BLE001 — 沒有 pyarrow 或讀不到 → 記下原因、改試 pandas
        _STATE["read_note"] = "pyarrow:%s" % type(exc).__name__
    try:
        import pandas as pd
        return [_iso(v) for v in pd.read_parquet(str(p), columns=["date"])["date"].dropna().tolist()]
    except Exception as exc:  # noqa: BLE001 — 讀不到就當沒落盤(只會多跑,不會少跑)
        _STATE["read_note"] += " pandas:%s" % type(exc).__name__
        return None


def stored_dates(vdf: Path, tickers, s0: str, e0: str):
    """每個代號在 [s0, e0] 已落盤的日期集合;任一分區讀不到 → 回 None(不判落盤)。"""
    out = {}
    y0, y1 = int(s0[:4]), int(e0[:4])
    base = Path(vdf) / "parquet" / "tw_equity_daily"
    for t in tickers:
        got = set()
        for y in range(y0, y1 + 1):
            p = base / ("ticker=%s" % t) / ("year=%d" % y) / "data.parquet"
            if not p.exists():
                continue
            ds = _read_dates(p)
            if ds is None:
                return None
            got.update(d for d in ds if s0 <= d <= e0)
        out[t] = got
    return out


def settled_on_disk(vdf: Path, tickers, s0: str, e0: str) -> bool:
    got = stored_dates(vdf, tickers, s0, e0)
    if not got:
        return False
    union = set().union(*got.values())
    if not union or any(v != union for v in got.values()):
        return False
    return _last_weekday(_dt.date.fromisoformat(e0)).isoformat() in union


def _ledger_path(vdf: Path) -> Path:
    return Path(vdf) / LEDGER_NAME


def read_ledger(vdf: Path) -> list:
    p = _ledger_path(vdf)
    if not p.exists():
        return []
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:                                        # 壞帳 → 當空帳(只會多跑)並留原因
        _STATE["read_note"] += " ledger:%s" % type(exc).__name__
        return []
    return [w for w in d.get("windows", []) if isinstance(w, dict)]


def settled_in_ledger(vdf: Path, tickers, s0: str, e0: str) -> bool:
    ts = set(tickers)
    return any(w.get("start") == s0 and w.get("end") == e0 and ts <= set(w.get("tickers", [])) and w.get("rc") in (0, 2) for w in read_ledger(vdf))


def record_window(vdf: Path, tickers, s0: str, e0: str, rc: int) -> bool:
    if rc not in (0, 2):
        return False
    rows = [w for w in read_ledger(vdf) if not (w.get("start") == s0 and w.get("end") == e0 and set(w.get("tickers", [])) <= set(tickers))]
    rows.append({"start": s0, "end": e0, "tickers": sorted(set(tickers)), "rc": rc, "ts": _dt.datetime.now().isoformat(timespec="seconds"), "by": "VRN2_MarketFetch " + VERSION})
    p = _ledger_path(vdf)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".settled_", suffix=".tmp", dir=str(p.parent))
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"version": VERSION, "note": "只記視窗與 rc · 不含價格", "windows": rows}, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, p)
    return True


def plan_windows(basic_rows: list, today: _dt.date, tickers_only: list = None) -> tuple:
    """v0113 的視窗 → 最新視窗排第一 · 已落盤 / 帳上有的過去視窗拿掉(--refetch-all 時照 v0113)。"""
    merged, fin, allt = _ORIG_PLAN(basic_rows, today, tickers_only)
    vdf = _STATE["vdf"]
    if _STATE["refetch_all"] or vdf is None:
        return merged, fin, allt
    cut = (today - _dt.timedelta(days=SETTLE_DAYS)).isoformat()
    keep, skipped = [], []
    for (s0, e0), ts in merged:
        if e0 < cut and (settled_on_disk(vdf, sorted(ts), s0, e0) or settled_in_ledger(vdf, sorted(ts), s0, e0)):
            skipped.append("%s~%s(%d檔)" % (s0, e0, len(ts)))
        else:
            keep.append(((s0, e0), ts))
    keep.sort(key=lambda w: (w[0][1] < cut, w[0][0]))                      # 未過更正期(含最新)先跑 · 其餘照起日
    _STATE["skipped"] = skipped
    return keep, fin, allt


def _run_engine(eng, py, tickers, extra, vdf, timeout, standalone=False):
    rc, tail = _ORIG_RUN(eng, py, tickers, extra, vdf, timeout, standalone)
    try:
        if not _STATE["refetch_all"] and "--datasets" in extra and extra[extra.index("--datasets") + 1] == "daily" and "--start" in extra and "--end" in extra:
            s0, e0 = extra[extra.index("--start") + 1], extra[extra.index("--end") + 1]
            if e0 < (_dt.date.today() - _dt.timedelta(days=SETTLE_DAYS)).isoformat() and record_window(vdf, tickers, s0, e0, rc):
                _STATE["recorded"] += 1
    except Exception as exc:  # noqa: BLE001 — 記帳失敗只是下輪多跑,不影響本輪結果
        tail = list(tail) + ["記帳失敗(下輪照跑):%s" % str(exc)[:80]]
    return rc, tail


def fetch(args: dict) -> dict:
    _STATE.update(vdf=Path(args["out"]) / "vdf", skipped=[], recorded=0, read_note="")
    r = _ORIG_FETCH(args)
    if isinstance(r, dict) and r.get("msg") is not None and not _STATE["refetch_all"]:
        r["msg"] = "v0114 略過已落盤過去視窗 %d(%s)· 新記帳 %d%s · %s" % (len(_STATE["skipped"]), " ".join(_STATE["skipped"])[:160] or "無", _STATE["recorded"],
                                                                (" · 讀檔註記 " + _STATE["read_note"].strip()) if _STATE["read_note"] else "", r["msg"])
        r["skipped_windows"] = list(_STATE["skipped"])
    return r


PRIOR.plan_windows = plan_windows
PRIOR._run_engine = _run_engine
PRIOR.fetch = fetch


def __getattr__(name: str):
    """PEP 562:本檔沒定義的公開名稱(engine_path · fill · doctor · forms …)一律轉給前版 v0113。"""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _write_part(root: Path, t: str, dates: list) -> None:
    import pandas as pd
    by = {}
    for d in dates:
        by.setdefault(int(d[:4]), []).append(d)
    for y, ds in by.items():
        p = root / "parquet" / "tw_equity_daily" / ("ticker=%s" % t) / ("year=%d" % y) / "data.parquet"
        p.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame({"date": pd.to_datetime(ds), "ticker": t}).to_parquet(p, index=False)


def selftest(argv: list) -> int:
    global _ORIG_RUN
    res = []

    def chk(name, ok, note=""):
        res.append(bool(ok)); print("  [%s] %s%s" % ("OK" if ok else "NG", name, (" · " + note) if note else ""), flush=True)

    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋執行時載到 · 第 3 行標記", VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:"))
    me = sys.modules.get(__name__)
    chk("② 前版 v0113 一字不動載入 · 動詞轉接 · 公開名稱轉前版(PEP 562)", PRIOR.VERSION == "v0113" and PRIOR.plan_windows is plan_windows and PRIOR._run_engine is _run_engine
        and PRIOR.fetch is fetch and me is not None and getattr(me, "fill") is PRIOR.fill and getattr(me, "engine_path") is PRIOR.engine_path)
    import subprocess
    r = subprocess.run([sys.executable, "-X", "utf8", str(PRIOR_FILE), "--selftest"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    chk("③ 前版自測照過", r.returncode == 0 and "PASS" in r.stdout, (r.stdout.strip().splitlines() or ["(無輸出)"])[-1][:80])
    try:
        import pandas  # noqa: F401
        has_pd = True
    except ImportError:
        has_pd = False
    with tempfile.TemporaryDirectory(prefix="vrn2_mf114_") as td:
        vdf = Path(td) / "vdf"
        today = _dt.date(2026, 12, 3)
        days = ["2025-05-26", "2025-05-27", "2025-05-28", "2025-05-29", "2025-05-30"]     # 週一 ~ 週五
        if has_pd:
            _write_part(vdf, "2330", days); _write_part(vdf, "6488", days)
            _write_part(vdf, "3706", days[:-1])                                           # 尾端缺日(中途被殺)
            _write_part(vdf, "6669", days[:2] + days[3:])                                 # 中間缺一日(停牌)
            chk("④ 全落盤 + 結束日前最後平日在 → 算落盤", settled_on_disk(vdf, ["2330", "6488"], "2025-05-24", "2025-05-31"))
            chk("⑤ 尾端缺日 → 不算(中途被殺照跑)", not settled_on_disk(vdf, ["3706"], "2025-05-24", "2025-05-31"))
            chk("⑥ 某檔缺日 → 不算(停牌照跑一次)", not settled_on_disk(vdf, ["2330", "6669"], "2025-05-24", "2025-05-31"))
            chk("⑦ 沒分區 → 不算", not settled_on_disk(vdf, ["1101"], "2025-05-24", "2025-05-31"))
        else:
            for n in "④⑤⑥⑦":
                chk(n + " 落盤判定(缺 pandas → 黃 · 只靠帳)", False)
        chk("⑧ rc 1 / 124 不記帳 · rc 2 記帳 · 帳不含價格", not record_window(vdf, ["6669"], "2025-05-24", "2025-05-31", 124) and not record_window(vdf, ["6669"], "2025-05-24", "2025-05-31", 1)
            and record_window(vdf, ["6669", "2330"], "2025-05-24", "2025-05-31", 2) and "close" not in _ledger_path(vdf).read_text(encoding="utf-8").lower())
        chk("⑨ 帳上有(代號子集)→ 算 · 帳寫 LF", settled_in_ledger(vdf, ["6669"], "2025-05-24", "2025-05-31") and not settled_in_ledger(vdf, ["6669", "9999"], "2025-05-24", "2025-05-31")
            and b"\r\n" not in _ledger_path(vdf).read_bytes())
        rows = [{"TICKER": "2330", "REPORT_DATE": "2025-06-01"}, {"TICKER": "3706", "REPORT_DATE": "2025-06-01"}, {"TICKER": "6488", "REPORT_DATE": "2026-11-30"}]
        _STATE.update(vdf=vdf, refetch_all=False)
        w, _, allt = plan_windows(rows, today, None)
        latest = (today - _dt.timedelta(days=7)).isoformat()
        chk("⑩ 最新視窗(結束日 = 今天 · 全部代號 · 可併入近期報告視窗)排第一", w and w[0][0][1] == today.isoformat() and w[0][0][0] <= latest and w[0][1] == set(allt), str([x[0] for x in w]))
        chk("⑪ 過去視窗有缺(3706 尾端缺日)→ 照跑", any(x[0][1] == "2025-05-31" for x in w) if has_pd else True)
        if has_pd:
            _write_part(vdf, "3706", days)
        w2, _, _ = plan_windows(rows, today, None)
        chk("⑫ 補齊後過去視窗略過 · 只剩最新", has_pd and [x[0][1] for x in w2] == [today.isoformat()] and _STATE["skipped"] == ["2025-05-25~2025-05-31(2檔)"], str(_STATE["skipped"]))
        _STATE["refetch_all"] = True
        w3, _, _ = plan_windows(rows, today, None)
        chk("⑬ --refetch-all = v0113 視窗原樣", w3 == _ORIG_PLAN(rows, today, None)[0])
        _STATE["refetch_all"] = False
        calls = []
        keep = _ORIG_RUN
        _ORIG_RUN = lambda *a, **k: (calls.append(a) or (2, ["ok"]))                       # noqa: E731
        try:
            _run_engine(Path("e.py"), "py", ["1101"], ["--datasets", "daily", "--start", "2025-01-01", "--end", "2025-01-07"], vdf, 5)
            _run_engine(Path("e.py"), "py", ["1101"], ["--datasets", "daily", "--start", latest, "--end", today.isoformat()], vdf, 5)
            _run_engine(Path("e.py"), "py", ["1101"], ["--datasets", "financial", "--quarters", "latest"], vdf, 5)
        finally:
            _ORIG_RUN = keep
        led = read_ledger(vdf)
        chk("⑭ 只記過去日線視窗(最新 / 財報不記)", len(calls) == 3 and sum(1 for x in led if x["tickers"] == ["1101"]) == 1 and any(x["end"] == "2025-01-07" for x in led))
        _STATE.update(vdf=None)
    import ast
    try:
        tree = ast.parse(src); compile(src, __file__, "exec")
        mods = {(n.module or "") for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)} | {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        ok = "VIA_SuperAccel_Module" in mods and not any(m.split(".")[0].lower() == "ta" + "lib" for m in mods)
    except SyntaxError:
        ok = False
    chk("⑮ ast.parse + compile 過 · 語法樹匯入加速器 · 不含 TA-Lib", ok)
    n, bad = len(res), res.count(False)
    print("[計] VRN2_MarketFetch %s 自測 %d/%d · %s" % (VERSION, n - bad, n, "PASS" if not bad else "FAIL"), flush=True)
    return 0 if not bad else 1


def main(argv: list) -> int:
    if "--selftest" in argv:
        return selftest(argv)
    if "--refetch-all" in argv:
        _STATE["refetch_all"] = True
        argv = [a for a in argv if a != "--refetch-all"]
    return PRIOR.main(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
