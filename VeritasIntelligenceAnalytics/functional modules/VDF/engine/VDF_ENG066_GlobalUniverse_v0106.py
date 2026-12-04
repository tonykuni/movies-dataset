#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG066_GlobalUniverse v0106 — 薄尾(v0105 以前一字不動):全球日價批內平行,速度參數走 VDF 參數冊(VDF-REQ081)

操作員 2026-12-04「yfinance fred 最快化最佳化 · 參數 json 統一管理」。
病因:本體 v0102 的 run 每批 BATCH 檔整批丟給網路工具 yahoo_chart,而 yahoo_chart 是逐檔、每檔後睡 pause_s
(SUP_MDL740 · VCGC 的檔,本系統不改它)→ 全宇宙一檔接一檔。容器實測 24 檔 · 10 日:逐檔 108.7s;同一批拆 6 份平行 18.2s
(成 23 · 敗 1 都一樣,敗的是 ^SSEC 404)。
本版只做兩件事:
  ① 載入時讀 VDF 參數冊尾版 engine_speed.e066(workers · batch · pause_s),寫進本體的 BATCH / PAUSE_S;
  ② 本體拿到的網路工具外面包一層:yahoo_chart 把一批照 workers 交錯拆份平行打(每份仍逐檔 + pause_s),回傳照原格式併回
     (rows 照原順序 · failed 全列 · 有一份 DENY / SKIP 就整批照原樣回,不假裝成功)。
冊沒有 engine_speed.e066 = run 一個請求都不發、rc 3(fail closed;不退回寫死的值)。
同站名額(VDF_MDL012 v0114 host_lanes · yahoo 2)管的是同時幾支引擎;本版管一支引擎裡幾份平行 → 同站峰值 = 名額 × workers。
自測零網路(假網路工具在暫存夾);不設同意閘;不用 TA-Lib。用法同前:run [--cats …] [--start …] [--end …] | --list | --selftest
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
# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(批115 VDF 全導入令;graceful 零行為變更) =====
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
except Exception:
    VIA_NET_TOOL_PATH = None


def _via_net():
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT);缺席回 None(誠實)"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        _nb_spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        _nb_mod = _nb_ilu.module_from_spec(_nb_spec)
        _nb_spec.loader.exec_module(_nb_mod)
        return _nb_mod
    except Exception:
        return None
# ===== [VIA:NET-BRIDGE:END] =====

import concurrent.futures
import importlib.util
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
VDF_DIR = HERE.parent
_STEM = "VDF_ENG066_GlobalUniverse"
TAG = f"{_STEM} v{Path(__file__).stem.rsplit('_v', 1)[-1]}"
SPEED_KEY = "e066"
PARAMS_GLOB = "VDF_Unified_Params_v*.json"
PASS_THROUGH = ("DENY", "SKIP")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)              # v0105
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _body():
    """沿前版鏈找本體:自己有 BATCH · PAUSE_S · _net 的那一支(v0102)。"""
    seen, m = set(), PRIOR
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        v = vars(m)
        if "BATCH" in v and "PAUSE_S" in v and callable(v.get("_net")):
            return m
        m = v.get("PRIOR")
    raise RuntimeError("前版鏈找不到本體(BATCH · PAUSE_S · _net)")


BODY = _body()
_ORIG = {"BATCH": BODY.BATCH, "PAUSE_S": BODY.PAUSE_S, "_net": BODY._net, "run": BODY.run}


def load_speed(folder=VDF_DIR):
    """VDF 參數冊尾版 engine_speed.e066 → (dict | None, 冊名 | None, 理由)。值不合 = None(不猜)。"""
    books = sorted(Path(folder).glob(PARAMS_GLOB), key=_vnum)
    if not books:
        return None, None, "找不到 VDF 參數冊"
    p = books[-1]
    try:
        sec = (json.loads(p.read_text(encoding="utf-8")).get("engine_speed") or {}).get(SPEED_KEY)
    except Exception as exc:
        return None, p.name, f"參數冊讀不出:{str(exc)[:80]}"
    if not isinstance(sec, dict):
        return None, p.name, f"參數冊 {p.name} 沒有 engine_speed.{SPEED_KEY}"
    w, b, ps = sec.get("workers"), sec.get("batch"), sec.get("pause_s")
    if not (isinstance(w, int) and w >= 1 and isinstance(b, int) and b >= 1 and isinstance(ps, (int, float)) and ps >= 0):
        return None, p.name, f"engine_speed.{SPEED_KEY} 值不合(workers / batch 要正整數 · pause_s ≥ 0):{sec}"
    return {"workers": w, "batch": b, "pause_s": float(ps)}, p.name, "ok"


def split(tickers: list, workers: int) -> list:
    """交錯拆份(第 i 份 = tickers[i::n]);空份不留。"""
    n = max(1, min(int(workers), len(tickers)))
    return [list(tickers[i::n]) for i in range(n) if tickers[i::n]]


def merge(tickers: list, parts: list) -> dict:
    """各份結果併回原格式;有 DENY / SKIP 整批照原樣回。rows 照原 tickers 順序。"""
    for r in parts:
        if isinstance(r, dict) and r.get("state") in PASS_THROUGH:
            return r
    order = {t: i for i, t in enumerate(tickers)}
    rows, failed = [], []
    for r in parts:
        if not isinstance(r, dict):
            continue
        rows += r.get("rows") or []
        failed += r.get("failed") or []
    rows.sort(key=lambda x: order.get(x.get("ticker"), len(order)))
    state = "OK" if rows else ("FAIL" if failed else "EMPTY")
    ok_n = len({x.get("ticker") for x in rows})
    return {"state": state, "rows": rows, "failed": failed, "note": f"{ok_n} 標的成·{len(failed)} 敗(批內平行 {len(parts)} 份)"}


class ParallelNet:
    """網路工具外包一層:只換 yahoo_chart(拆份平行),其餘名稱照原工具。"""

    def __init__(self, net, workers: int):
        self._net, self._workers = net, workers

    def __getattr__(self, name):
        return getattr(self._net, name)

    def yahoo_chart(self, tickers, start_epoch, end_epoch, pause_s=None):
        tickers = list(tickers)
        ps = BODY.PAUSE_S if pause_s is None else pause_s
        subs = split(tickers, self._workers)
        if len(subs) <= 1:
            return self._net.yahoo_chart(tickers, start_epoch, end_epoch, pause_s=ps)

        def one(sub):
            try:
                return self._net.yahoo_chart(sub, start_epoch, end_epoch, pause_s=ps)
            except Exception as exc:
                return {"state": "FAIL", "rows": [], "failed": [{"ticker": t, "note": str(exc)[:80]} for t in sub]}
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(subs)) as ex:
            parts = list(ex.map(one, subs))
        return merge(tickers, parts)


STATE = {"speed": None, "book": None, "why": None}


def _net_parallel():
    return ParallelNet(_ORIG["_net"](), STATE["speed"]["workers"])


def run(*a, **k):
    """先讀參數冊;冊缺 / 值不合 = 不發請求、rc 3。過了才把速度參數裝進本體再跑前版 run。"""
    sp, book, why = load_speed()
    STATE.update(speed=sp, book=book, why=why)
    if sp is None:
        print(f"[全球宇宙] FAIL · {why} → 一個請求都不發(fail closed;參數冊 engine_speed.{SPEED_KEY})", flush=True)
        return 3
    BODY.BATCH, BODY.PAUSE_S, BODY._net = sp["batch"], sp["pause_s"], _net_parallel
    print(f"[全球宇宙] 速度參數 {book} engine_speed.{SPEED_KEY}:每批 {sp['batch']} 檔 · 平行 {sp['workers']} 份 · 每檔間隔 {sp['pause_s']}s", flush=True)
    try:
        return _ORIG["run"](*a, **k)
    finally:
        BODY.BATCH, BODY.PAUSE_S, BODY._net = _ORIG["BATCH"], _ORIG["PAUSE_S"], _ORIG["_net"]


BODY.run = run                                    # 本體 main 以模組全域叫 run


def load_roster() -> dict:                       # 必備 API 照前版(合併冊)
    return PRIOR.load_roster()


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    return PRIOR.main()


class _FakeNet:
    """假網路工具:每檔睡 delay、記同時在跑幾份;bad 裡的檔回 failed。"""

    def __init__(self, delay=0.05, bad=(), state=None):
        import threading
        self.delay, self.bad, self.state = delay, set(bad), state
        self.lock, self.live, self.peak, self.calls = threading.Lock(), 0, 0, []

    def yahoo_chart(self, tickers, se, ee, pause_s=0.4):
        if self.state:
            return {"state": self.state, "rows": [], "failed": [], "note": self.state}
        with self.lock:
            self.live += 1
            self.peak = max(self.peak, self.live)
            self.calls.append((list(tickers), pause_s))
        rows, failed = [], []
        for t in tickers:
            time.sleep(self.delay)
            if t in self.bad:
                failed.append({"ticker": t, "note": "HTTP Error 404"})
            else:
                rows.append({"date": "2026-12-01", "ticker": t, "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0, "adj_close": 1.0, "volume": 1})
        with self.lock:
            self.live -= 1
        return {"state": "OK" if rows else "FAIL", "rows": rows, "failed": failed, "note": ""}


def selftest() -> int:
    import tempfile
    ok = fail = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok += bool(cond)
        fail += not cond
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {str(note)[:240]}" if note and not cond else ""), flush=True)

    # 前版 v0105 自測:本體換回原件(BATCH · PAUSE_S · _net · run)再跑,跑完裝回
    BODY.run = _ORIG["run"]
    try:
        rc_prior = PRIOR.selftest()
    finally:
        BODY.run = run
    print(f"=== {TAG} · 薄尾自測(批內平行 · 參數冊 engine_speed;零網路)===", flush=True)
    chk("① 直接前版 v0105 自測照過(本體原件狀態下跑)", rc_prior == 0, f"rc {rc_prior}")
    chk("② 加速器真的載到(VIA_ACCEL is not None)· 網路工具橋在位", VIA_ACCEL is not None and VIA_NET_TOOL_PATH is not None)
    T = [f"S{i:02d}" for i in range(12)]
    chk("③ 交錯拆份:12 檔 4 份 = 每份 3 檔、不漏不重;份數不超過檔數",
        split(T, 4) == [T[0::4], T[1::4], T[2::4], T[3::4]] and len(split(T[:2], 6)) == 2 and split([], 3) == [])
    seq, par = _FakeNet(), _FakeNet()
    t0 = time.time(); r_seq = seq.yahoo_chart(T, 0, 1, pause_s=0); a = time.time() - t0
    t0 = time.time(); r_par = ParallelNet(par, 4).yahoo_chart(T, 0, 1, pause_s=0); b = time.time() - t0
    chk("④ 平行:同一批 12 檔 4 份 → 同時在跑 4 份 · 列數與逐檔相同 · 順序照原批 · 明顯較快",
        par.peak == 4 and [x["ticker"] for x in r_par["rows"]] == T and len(r_par["rows"]) == len(r_seq["rows"]) and b < a * 0.6,
        (par.peak, round(a, 2), round(b, 2)))
    bad = _FakeNet(bad={"S03", "S07"})
    r_bad = ParallelNet(bad, 3).yahoo_chart(T, 0, 1, pause_s=0)
    chk("⑤ 敗的照列:2 檔 404 → failed 2 · rows 10 · state OK", r_bad["state"] == "OK" and len(r_bad["failed"]) == 2 and len(r_bad["rows"]) == 10, r_bad["note"])
    r_deny = ParallelNet(_FakeNet(state="DENY"), 3).yahoo_chart(T, 0, 1, pause_s=0)
    chk("⑥ 同意閘關(DENY)→ 整批照原樣回 DENY,不併成假成功", r_deny.get("state") == "DENY")
    pz = _FakeNet()
    ParallelNet(pz, 2).yahoo_chart(T[:4], 0, 1, pause_s=0.123)
    chk("⑦ 每份仍逐檔 + pause_s 照傳(網路工具的節流不拿掉)", all(p == 0.123 for _, p in pz.calls) and len(pz.calls) == 2)
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        sp0, _, why0 = load_speed(d)
        (d / "VDF_Unified_Params_v0001.json").write_text(json.dumps({"fetch": {}}), encoding="utf-8")
        sp1, _, why1 = load_speed(d)
        (d / "VDF_Unified_Params_v0002.json").write_text(json.dumps({"engine_speed": {SPEED_KEY: {"workers": 0, "batch": 30, "pause_s": 0.3}}}), encoding="utf-8")
        sp2, _, _ = load_speed(d)
        (d / "VDF_Unified_Params_v0003.json").write_text(json.dumps({"engine_speed": {SPEED_KEY: {"workers": 6, "batch": 30, "pause_s": 0.3}}}), encoding="utf-8")
        sp3, b3, _ = load_speed(d)
        chk("⑧ 讀冊:沒冊 / 沒段 / 值不合 = None(不猜);尾版有段 = 照冊值",
            sp0 is None and sp1 is None and "engine_speed" in why1 and sp2 is None and sp3 == {"workers": 6, "batch": 30, "pause_s": 0.3} and b3.endswith("v0003.json"),
            (why0, why1, sp2, sp3))
    calls = []
    keep_ls, keep_run = globals()["load_speed"], _ORIG["run"]
    try:
        globals()["load_speed"] = lambda folder=VDF_DIR: (None, None, "測:冊缺")
        _ORIG["run"] = lambda *a, **k: calls.append(1) or 0
        rc3 = run()
        globals()["load_speed"] = lambda folder=VDF_DIR: ({"workers": 5, "batch": 33, "pause_s": 0.2}, "測冊", "ok")
        seen = {}
        _ORIG["run"] = lambda *a, **k: seen.update(b=BODY.BATCH, p=BODY.PAUSE_S, n=BODY._net) or 0
        rc0 = run()
    finally:
        globals()["load_speed"], _ORIG["run"] = keep_ls, keep_run
    chk("⑨ 冊缺 → run rc 3、前版 run 一次都沒叫(零請求)", rc3 == 3 and calls == [])
    chk("⑩ 冊在 → 跑時本體 BATCH / PAUSE_S 是冊值、_net 換成平行版;跑完還原原件",
        rc0 == 0 and seen.get("b") == 33 and seen.get("p") == 0.2 and seen.get("n") is _net_parallel
        and BODY.BATCH == _ORIG["BATCH"] and BODY.PAUSE_S == _ORIG["PAUSE_S"] and BODY._net is _ORIG["_net"], seen)
    sp, book, why = load_speed()
    chk("⑪ 倉內參數冊尾版有 engine_speed.e066 且值合", sp is not None, (book, why))
    chk("⑫ 本體 main 叫到的 run = 本版", BODY.run is run)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑬ 前版 v0105 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    src = Path(__file__).read_text(encoding="utf-8")
    body_src = src.split('"""', 2)[-1]
    chk("⑭ 檔面:第 3 行加速器標記 · glob 取前版 · 零 TA-Lib · 不設同意閘 · 速度值不寫死在本檔(只在自測假資料)",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and "HERE.glob(_STEM" in src
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and not re.search(r"^(BATCH|PAUSE_S|WORKERS)\s*=", body_src, re.M) and "C:\\Users\\" + "tonyk" not in src)
    print(f"  [計] {TAG} 自測 OK {ok} · FAIL {fail}", flush=True)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
