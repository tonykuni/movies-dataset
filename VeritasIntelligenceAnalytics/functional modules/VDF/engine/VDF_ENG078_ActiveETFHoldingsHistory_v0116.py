#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_ENG078_ActiveETFHoldingsHistory v0116 — 薄尾(v0115 以前一字不動):回補(backfill)的網路抓取改成按投信並行預抓

主機 2026-11-29 一鍵實錄(操作員貼回 · VDF_SystemManager v0213 telemetry):最慢的一步是 ⑥ etfhist backfill
  (P50 262s · 試 171 日 · 補 77)。本體 v0110 的 backfill 對每一檔、每一天逐一外呼(一次一個,等回應才下一個)。
操作員:「用最新的加速器及網路工具」「速度要更快」。加速器(VIA_SuperAccel_Module → SUP_MDL737 尾版)與
  統包網路工具(SUP_MDL740_NetUnified 尾版)本來就是動態取最新版,本版不換工具、只改呼叫方式:
  ① backfill 一開始照本體同一套規則算出「這輪要外呼的 (投信, 檔, 日, 車道)」清單
     (MISSING / STAGED 之外 · 庫裡已有的不抓 · 今日只給 LATEST_ONLY 的不抓 · 沒有 DATED 車道的不抓 · max_days 照截)
  ② 依投信分組,不同投信同時抓(預設最多 4 道;同一家投信仍一次一個,不對同一個站加壓)
  ③ 再跑本體原本那一圈(順序 · 檢查點 · 落庫 · 計數全照舊):每次要外呼時先拿預抓結果,沒預抓到才照舊外呼
  結果(FILLED / NO_SOURCE / 計數 / 寫庫內容)與循序版相同;預抓失敗的那一筆在第 ③ 步照舊外呼(結果與錯誤照舊)。
  VIA_ETF_PREFETCH=0 → 完全照 v0115 循序;VIA_ETF_PREFETCH_LANES=N → 道數(1–6)。
回傳多一欄 prefetch:{planned · fetched · hits · lanes · issuers · seconds}。
用法同前版:python VDF_ENG078_ActiveETFHoldingsHistory_v0116.py daily|backfill|discover|probe|status|--selftest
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
except Exception:  # noqa: BLE001
    VIA_NET_TOOL_PATH = None
# ===== [VIA:NET-BRIDGE:END] =====

import importlib.util
import os
import re
import runpy
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VDF_ENG078_ActiveETFHoldingsHistory"
VERSION = "v0116"
TAG = f"{_STEM} {VERSION}"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{_STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0115(拿它的 is_body / _Hook / 假站)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _lanes_n() -> int:
    try:
        return max(1, min(6, int(os.environ.get("VIA_ETF_PREFETCH_LANES", "4"))))
    except ValueError:
        return 4


def plan(M, cov: dict, ck: dict, max_days: int = 0, start: str = "", end: str = "") -> list:
    """照本體 v0110 backfill 同一套規則,列出這輪會外呼的 (投信, 檔, 日, DATED 車道)。只讀,不寫檢查點、不寫庫。"""
    lanes = M.load_lanes()
    today = cov["today"]
    try:
        snaps = M.snapshot_dates()
    except Exception:  # noqa: BLE001 — 讀不到庫就不預抓那些(第 ③ 步照舊處理)
        snaps = {}
    out = []
    for e in cov["etfs"]:
        st = ck["days"].get(e["ticker"], {})
        ls = M.lane_for(e["issuer"], lanes)
        dated = [l for l in ls if l["kind"] == "DATED"]
        if not dated:
            continue
        days = []
        for d, v in st.items():
            if (start and d < start) or (end and d > end):
                continue
            stt = str(v.get("state") or "")
            if stt in ("MISSING", "RETRYABLE", "GATED") or (stt == "NO_SOURCE") or (stt == "PENDING_TODAY" and d != today):
                days.append(d)
            elif stt == "STAGED":
                days.append(d)
        days = sorted(days, reverse=True)
        if max_days:
            days = days[:max_days]
        for d in days:
            if str(st.get(d, {}).get("state")) == "STAGED":
                continue                                  # 已存批次重播,不外呼
            if d in snaps.get(e["ticker"], []):
                continue                                  # 庫裡已有,本體會零外呼標 FILLED
            if d == today and any(l["kind"] == "LATEST_ONLY" for l in ls):
                continue                                  # 今日歸 ENG051
            out.append((str(e["issuer"]), e["ticker"], d, dated))
    return out


def prefetch(M, items: list, net, lanes: int, ck: dict | None = None, cov_today: str | None = None) -> tuple:
    """依投信分組並行:同一家一次一個、不同家同時抓。回 (cache {(車道id, 檔, 日): rows}, 統計)。
    抓到資料的那一天當場寫進檢查點(STAGED · 同本體外呼後、落庫前的寫法)並存檔:中途被砍,已抓到的不會丟,
    下一輪本體照舊「已存批次重播」零外呼落庫(PR #805 Codex P2)。沒資料的(空)只留在記憶體。"""
    groups: dict = {}
    for it in items:
        groups.setdefault(it[0], []).append(it)
    cache, lock, stat = {}, threading.Lock(), {"fetched": 0, "errors": 0, "staged": 0, "revived_staged": 0}
    today = None
    try:
        today = M.date.today().isoformat()
    except Exception:  # noqa: BLE001
        pass
    fd = M.fetch_dated
    box_today = [cov_today]

    def work(group):
        for _iss, t, d, dated in group:
            for l in dated:
                try:
                    hs = fd(l, t, d, net)
                except Exception:  # noqa: BLE001 — 不快取:第 ③ 步照舊外呼,錯誤照舊冒出
                    with lock:
                        stat["errors"] += 1
                    break
                with lock:
                    stat["fetched"] += 1
                    if hs and ck is not None:
                        prev = str(ck["days"].get(t, {}).get(d, {}).get("state") or "")
                        if prev == "NO_SOURCE" or (prev == "PENDING_TODAY" and d != (box_today[0] or today)):
                            stat["revived_staged"] += 1      # 本體會把它算成 revived;改走重播後由這裡補回計數
                        ck["days"].setdefault(t, {})[d] = {"state": "STAGED", "rows": hs, "src_url": l.get("url", ""), "lane": l["id"]}
                        stat["staged"] += 1
                        M._save_ckpt(ck)          # 每抓到一天就落檢查點(可復原批次)
                    else:
                        cache[(l.get("id"), t, d)] = hs
                if hs:
                    break
    t0 = time.perf_counter()
    if groups:
        with ThreadPoolExecutor(max_workers=min(lanes, len(groups)), thread_name_prefix="etfhist_prefetch") as pool:
            list(pool.map(work, groups.values()))
    stat.update(planned=len(items), issuers=len(groups), lanes=min(lanes, len(groups)) if groups else 0,
                seconds=round(time.perf_counter() - t0, 2))
    return cache, stat


def make_backfill(M):
    orig_backfill = M.backfill

    def backfill(max_days: int = 0, net=None, start: str = "", end: str = "") -> dict:
        if net is None or os.environ.get("VIA_ETF_PREFETCH") == "0":
            return orig_backfill(max_days, net, start, end)
        orig_cov, orig_fd = M.coverage, M.fetch_dated           # 呼叫當下的(v0115 換過的那支 · 或自測的假站)
        box = {"cache": {}, "stat": None, "hits": 0}

        def coverage(net_=None, ck=None, start="", end="", save=True):
            cov = orig_cov(net_, ck, start=start, end=end, save=save)
            if cov.get("state") == "OK" and ck is not None and box["stat"] is None:
                items = plan(M, cov, ck, max_days, start, end)
                box["cache"], box["stat"] = prefetch(M, items, net_, _lanes_n(), ck, cov.get("today"))
            return cov

        def fetch_dated(lane, ticker, day, net_):
            k = (lane.get("id"), ticker, day)
            if k in box["cache"]:
                box["hits"] += 1
                return box["cache"].pop(k)
            return orig_fd(lane, ticker, day, net_)
        M.coverage, M.fetch_dated = coverage, fetch_dated
        try:
            res = orig_backfill(max_days, net, start, end)
        finally:
            M.coverage, M.fetch_dated = orig_cov, orig_fd
        if isinstance(res, dict) and box["stat"] is not None:
            if res.get("state") == "OK" and isinstance(res.get("revived"), int):
                res["revived"] += box["stat"].get("revived_staged", 0)
            res["prefetch"] = {**box["stat"], "hits": box["hits"]}
        return res
    backfill.__wrapped__ = orig_backfill
    return backfill


def patch(module) -> bool:
    if vars(module).get("_V0116_PATCHED", False) or not PRIOR.is_body(module):
        return False
    module.backfill = make_backfill(module)
    module._V0116_PATCHED = True
    return True


class _Hook:
    """with 區塊裡攔 spec_from_file_location:本家族的本體一載入就換上並行預抓版 backfill;離開一定還原。"""

    def __init__(self):
        self.patched = []

    def __enter__(self):
        self.orig = importlib.util.spec_from_file_location
        hook = self

        def spec_from_file_location(name, location=None, *a, **k):
            spec = hook.orig(name, location, *a, **k)
            p = Path(str(location)) if location is not None else None
            if spec is None or p is None or not p.name.startswith(_STEM + "_v") or spec.loader is None:
                return spec
            inner = spec.loader.exec_module

            def exec_module(module, _inner=inner, _p=p):
                _inner(module)
                if patch(module):
                    hook.patched.append(_p.name)
            spec.loader.exec_module = exec_module
            return spec
        importlib.util.spec_from_file_location = spec_from_file_location
        return self

    def __exit__(self, *exc):
        importlib.util.spec_from_file_location = self.orig
        return False


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    saved = sys.argv
    sys.argv = [str(PRIOR_PATH)] + a
    try:
        with _Hook():
            runpy.run_path(str(PRIOR_PATH), run_name="__main__")
        return 0
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    finally:
        sys.argv = saved


def _load_body_for_test():
    with _Hook() as h:
        M, _p = PRIOR._load_body_for_test()
    return M, h.patched


def selftest() -> int:
    import copy
    import json
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 薄尾自測(並行預抓;零網路 · 假站 · 不碰真庫)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    M, patched = _load_body_for_test()
    chk("② 本體載入後換上並行預抓版 backfill(v0115 的 fetch_lane / probe_lanes 也照掛)",
        M is not None and vars(M).get("_V0116_PATCHED") and vars(M).get("_V0115_PATCHED")
        and getattr(M.backfill, "__wrapped__", None) is not None, patched)
    if M is None:
        print("[計] %s 本版 %d/%d · FAIL" % (TAG, sum(ok), len(ok)))
        return 1
    today = "2026-09-20"
    etfs = [{"ticker": "00981A", "issuer": "甲投信"}, {"ticker": "00982A", "issuer": "乙投信"},
            {"ticker": "00983A", "issuer": "丙投信"}, {"ticker": "00984A", "issuer": "丁投信"}]
    lanes = {"lanes": [{"id": f"L{i}", "issuer": e["issuer"], "kind": "DATED", "state": "VERIFIED"} for i, e in enumerate(etfs)]
             + [{"id": "LX", "issuer": "丁投信", "kind": "DATED", "state": "VERIFIED"}]}
    days = ["2026-09-%02d" % d for d in range(1, 13)]

    def fresh_ck():
        ck = {"days": {}}
        for e in etfs:
            ck["days"][e["ticker"]] = {d: {"state": "MISSING"} for d in days}
            ck["days"][e["ticker"]]["2026-09-10"] = {"state": "FILLED"}
            ck["days"][e["ticker"]]["2026-09-11"] = {"state": "NO_SOURCE"}
        return ck
    box = {}
    writes, calls, lock = [], [], threading.Lock()
    in_flight = {"now": 0, "max": 0, "per_issuer_max": 0}
    per_issuer = {}

    def fake_fetch_dated(l, t, d, net):
        iss = next(e["issuer"] for e in etfs if e["ticker"] == t)
        with lock:
            calls.append((l["id"], t, d))
            in_flight["now"] += 1
            in_flight["max"] = max(in_flight["max"], in_flight["now"])
            per_issuer[iss] = per_issuer.get(iss, 0) + 1
            in_flight["per_issuer_max"] = max(in_flight["per_issuer_max"], per_issuer[iss])
        time.sleep(0.03)
        with lock:
            in_flight["now"] -= 1
            per_issuer[iss] -= 1
        if l["id"] == "L3":
            return []                                  # 丁投信第一條車道空 → 換第二條 LX
        if d.endswith("05"):
            return []                                  # 這天各家都沒資料 → NO_SOURCE
        return [{"code": "2330", "day": d, "lane": l["id"]}]
    saved = {n: vars(M)[n] for n in ("coverage", "load_lanes", "lane_for", "_load_ckpt", "_save_ckpt", "snapshot_dates",
                                     "upsert_holdings", "fetch_dated")}
    try:
        M.load_lanes = lambda: lanes
        M.lane_for = lambda issuer, lanes_: [l for l in lanes_["lanes"] if l["issuer"] == issuer]
        M._load_ckpt = lambda: box["ck"]
        M._save_ckpt = lambda ck: None
        M.snapshot_dates = lambda: {"00982A": ["2026-09-12"]}
        M.upsert_holdings = lambda t, d, rows, url="": (writes.append((t, d, rows[0]["lane"])) or len(rows))
        M.coverage = lambda net=None, ck=None, start="", end="", save=True: {"state": "OK", "today": today, "etfs": etfs}
        M.fetch_dated = fake_fetch_dated
        orig = M.backfill.__wrapped__
        box["ck"] = fresh_ck()
        t0 = time.perf_counter()
        r_seq = orig(0, object())
        t_seq = time.perf_counter() - t0
        seq_writes, seq_calls, seq_ck = list(writes), sorted(calls), copy.deepcopy(box["ck"])
        writes.clear(), calls.clear()
        in_flight.update(now=0, max=0, per_issuer_max=0)
        box["ck"] = fresh_ck()
        t0 = time.perf_counter()
        r_par = M.backfill(0, object())
        t_par = time.perf_counter() - t0
        pre = r_par.pop("prefetch", {})
        def states(ck):
            return {t: {d: v.get("state") for d, v in m.items()} for t, m in ck["days"].items()}
        chk("③ 結果與循序版相同:計數 · 寫庫順序與內容 · 每一格的最終狀態(含換第二條車道 · 當日無資料 · 庫裡已有 · NO_SOURCE 復活)",
            r_seq == r_par and seq_writes == writes and states(seq_ck) == states(box["ck"]), (r_seq, r_par))
        chk("④ 外呼的 (車道, 檔, 日) 集合相同(沒多抓 · 沒漏抓)· 第 ③ 步零外呼(有資料的走檢查點重播 · 空的走預抓快取)",
            seq_calls == sorted(calls) and pre.get("fetched") == len(calls) and pre.get("staged", 0) > 0
            and pre.get("errors") == 0, pre)
        chk("⑤ 不同投信同時抓(最多 %d 道)· 同一家仍一次一個" % _lanes_n(),
            in_flight["max"] >= 2 and in_flight["max"] <= _lanes_n() and in_flight["per_issuer_max"] == 1, in_flight)
        chk("⑥ 牆鐘變快(循序 %.2fs → 並行 %.2fs)" % (t_seq, t_par), t_par < t_seq * 0.6, (t_seq, t_par))
        writes.clear(), calls.clear()
        box["ck"] = fresh_ck()
        os.environ["VIA_ETF_PREFETCH"] = "0"
        try:
            r_off = M.backfill(0, object())
        finally:
            os.environ.pop("VIA_ETF_PREFETCH", None)
        chk("⑦ VIA_ETF_PREFETCH=0 → 完全照循序(沒有 prefetch 欄 · 結果相同)", "prefetch" not in r_off and r_off == r_seq)
        writes.clear(), calls.clear()
        box["ck"] = fresh_ck()
        r_nonet = M.backfill(0, None)
        chk("⑧ 雙閘沒開(net=None)→ 不預抓、照本體誠實標 NO_SOURCE", "prefetch" not in r_nonet and not calls, r_nonet)
        writes.clear(), calls.clear()
        box["ck"] = fresh_ck()
        boom = {"n": 0}

        def flaky(l, t, d, net):
            if threading.current_thread().name.startswith("etfhist_prefetch") and t == "00981A" and boom["n"] == 0:
                boom["n"] += 1
                raise ConnectionError("prefetch blip")
            return fake_fetch_dated(l, t, d, net)
        M.fetch_dated = flaky
        r_flaky = M.backfill(0, object())
        pf = r_flaky.pop("prefetch", {})
        chk("⑨ 預抓途中出錯 → 那一筆不快取,第 ③ 步照舊外呼補上(結果仍與循序相同)", r_flaky == r_seq and pf.get("errors") == 1, (pf, r_flaky))
        M.fetch_dated = fake_fetch_dated
        saves = []
        M._save_ckpt = lambda ck: saves.append(sum(1 for m in ck["days"].values() for v in m.values() if v.get("state") == "STAGED"))
        ck_i = fresh_ck()
        items = plan(M, M.coverage(None, ck_i), ck_i)
        _c, st_i = prefetch(M, items, object(), _lanes_n(), ck_i)
        chk("⑪ 抓到一天就落檢查點(STAGED · 存檔次數 = 抓到的天數 · 每次存檔累計遞增):中途被砍也不丟已抓的",
            st_i["staged"] > 0 and len(saves) == st_i["staged"] and saves == sorted(saves) and saves[-1] == st_i["staged"], (st_i, saves[:5]))
    finally:
        for n, v in saved.items():
            setattr(M, n, v)
    import ast
    src = Path(__file__).read_text(encoding="utf-8")
    names = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names} | \
            {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑩ 第 3 行標記 · 語法樹真匯入 · 網路橋在 · 本檔不直接開 urllib / requests(外呼一律走統包網路工具)",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and "[VIA:NET-BRIDGE" in src and not ({"requests", "urllib.request", "http.client", "socket"} & names), sorted(names))
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
