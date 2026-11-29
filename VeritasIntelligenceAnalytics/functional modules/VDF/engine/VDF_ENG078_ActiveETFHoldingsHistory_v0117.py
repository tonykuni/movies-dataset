#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_ENG078_ActiveETFHoldingsHistory v0117 — 薄尾(v0116 以前一字不動):外呼遇到暫時性錯誤自動重試 · 回補有心跳

主機 2026-11-29 一鍵實錄(操作員貼回):⑤ probe 中信 00995A「token 取不到:FAIL:curl rc52:Empty reply from server」;
  同一天半小時前同一條車道在主機 PASS 56 列(只差在那一刻站台回空)—— 一次暫時性失敗就讓整條車道這輪沒升 VERIFIED、
  ⑥ 回補也跳過它。另外 v0116 的並行預抓跑完前不印任何字,視窗看起來像卡住(CLAUDE.md:長跑每 30 秒內至少一行)。
本版:
  ① 本體取統包網路工具的 _net_or_none() 改回傳「重試外殼」:post_json · http_json · http_text · http_bytes · curl_json
     遇到暫時性錯誤(curl rc 52/56/28/7/35 · Empty reply · timed out · connection reset/refused/aborted · 502/503/504)
     等 1s · 2s 再試(共 3 次);404 / 403 / 解析錯 / 閘沒開這類不是暫時性的照舊一次就回,不重試。
     工具仍是統包網路工具尾版(SUP_MDL740_NetUnified)本身,雙閘 · 法遵 · 合約全在它那一層,本檔只在外面包重試。
  ② 回補心跳:外呼進行中由計時執行緒每 15 秒(VIA_ETF_HEARTBEAT_S 可調)印一行「[回補] 進行中 · 已外呼 N 次 · 在跑 K · 經過 T 秒」,
     不等外呼回來(PR #806 Codex P2:單次請求含重試可能沉默約 93 秒);時鐘在第一次外呼開始前起算。
  ③ 檢查點換檔(主機 2026-11-29 第二輪實錄:⑥ 回補 PermissionError [WinError 32] holdings_history_checkpoint.tmp → .json,
     檔案被另一個程序佔住 —— OneDrive 同步 / 防毒正在讀它 —— 整輪回補當場中斷):
     暫存檔改唯一檔名(行程 · 執行緒 · 時間),os.replace 遇 PermissionError 等 0.2 · 0.5 · 1 · 2 · 4 秒再試;
     還是被佔住 → 這次先不落檔、記成「待補存」(檢查點是累積的,下一次存檔一起寫進去,不丟資料),印一行黃;
     待補存期間本體重讀檢查點(_load_ckpt)讀到的是待補存那份,不是磁碟舊檔(PR #806 Codex P2);
     整輪結束時還有待補存 → 再試一次(較長退避),仍失敗 → 結束碼 1 並點名檔案(照實紅,不假裝存好)。
其餘照 v0116(依投信並行預抓 · 預抓到一天就落檢查點)。VIA_ETF_RETRY=0 → 不重試。
用法同前版:python VDF_ENG078_ActiveETFHoldingsHistory_v0117.py daily|backfill|discover|probe|status|--selftest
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VDF_ENG078_ActiveETFHoldingsHistory"
VERSION = "v0117"
TAG = f"{_STEM} {VERSION}"
RETRY_METHODS = ("post_json", "http_json", "http_text", "http_bytes", "curl_json")
TRANSIENT_RX = re.compile(r"rc\s*:?\s*(52|56|28|7|35)\b|Empty reply|timed?\s*out|Connection (reset|refused|aborted)"
                          r"|RemoteDisconnected|Remote end closed|temporar|\b50[234]\b", re.I)
BACKOFF = (1.0, 2.0)
REPLACE_BACKOFF = (0.2, 0.5, 1.0, 2.0, 4.0)        # 換檔被佔住(WinError 32)時的等待
FINAL_BACKOFF = (1.0, 2.0, 4.0, 8.0, 15.0)         # 收尾補存的等待
_DEFER: dict = {"ck": None, "target": None, "count": 0}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{_STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0116
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def is_transient(res) -> bool:
    """統包網路工具回 {"state": "FAIL", "note": …} 而且原因是暫時性的(站台回空 · 逾時 · 連線被斷 · 50x)。"""
    if not isinstance(res, dict) or str(res.get("state", "")).upper() not in ("FAIL", "ERROR"):
        return False
    text = " ".join(str(res.get(k, "")) for k in ("note", "error", "err", "reason", "detail"))
    return bool(TRANSIENT_RX.search(text))


class RetryNet:
    """包在統包網路工具外面:只對五種取用車道加暫時性錯誤重試;其餘屬性原樣轉給工具本身。"""

    def __init__(self, net, sleep=time.sleep, backoff=BACKOFF):
        self._net, self._sleep, self._backoff = net, sleep, tuple(backoff)
        self.via_retries = 0

    def __getattr__(self, name):
        attr = getattr(self._net, name)
        if name not in RETRY_METHODS or not callable(attr) or os.environ.get("VIA_ETF_RETRY") == "0":
            return attr

        def call(*a, **k):
            for i in range(len(self._backoff) + 1):
                last_try = i == len(self._backoff)
                try:
                    res = attr(*a, **k)
                except (ConnectionError, TimeoutError) as exc:   # 例外型的暫時性錯誤:最後一次照原樣丟
                    if last_try:
                        raise
                    res, exc_seen = None, exc
                else:
                    exc_seen = None
                    if not is_transient(res) or last_try:
                        return res
                self.via_retries += 1
                self._sleep(self._backoff[i])
            return res
        return call


def _gap() -> float:
    try:
        return float(os.environ.get("VIA_ETF_HEARTBEAT_S", "15"))
    except ValueError:
        return 15.0


def _counter_wrap(fn, clock=time.monotonic, out=None):
    """回補心跳(PR #806 Codex P2):外呼「進行中」也由計時執行緒定時印一行,不等它回來;外呼完成後距上一行超過 N 秒也印。
    時鐘在第一次外呼「開始前」就起算。預抓的工作執行緒 · 循序模式都適用;沒有外呼在跑時計時執行緒自己收掉。"""
    st = {"n": 0, "active": 0, "t0": None, "last": None, "ticker": None}
    lock = threading.Lock()
    stop = threading.Event()
    say = out or (lambda line: print(line, flush=True))

    def _line(now):
        st["last"] = now
        return "[回補] 進行中 · 已外呼 %d 次 · 在跑 %d · 經過 %.0f 秒" % (st["n"], st["active"], now - st["t0"])

    def _tick():
        while True:
            gap = _gap()
            if stop.wait(min(max(gap / 3.0, 0.05), 5.0)):
                return
            line = None
            with lock:
                if st["active"] == 0:
                    st["ticker"] = None
                    return
                now = clock()
                if gap > 0 and now - st["last"] >= gap:
                    line = _line(now)
            if line:
                say(line)

    def fetch_dated(lane, ticker, day, net):
        with lock:
            now = clock()
            if st["t0"] is None:
                st["t0"] = st["last"] = now
            st["active"] += 1
            if _gap() > 0 and st["ticker"] is None:
                st["ticker"] = threading.Thread(target=_tick, name="etfhist_heartbeat", daemon=True)
                st["ticker"].start()
        try:
            return fn(lane, ticker, day, net)
        finally:
            line = None
            with lock:
                st["n"] += 1
                st["active"] -= 1
                now = clock()
                if now - st["last"] >= _gap():
                    line = _line(now)
            if line:
                say(line)
    fetch_dated.__wrapped__ = fn
    fetch_dated.via_heartbeat = st
    fetch_dated.via_stop = stop
    return fetch_dated


def atomic_write(target: Path, text: str, backoff=REPLACE_BACKOFF, sleep=time.sleep, replace=os.replace) -> int:
    """唯一暫存檔名 + 原子換檔;換檔遇 PermissionError(Windows 檔案被佔住)照 backoff 再試。回傳試了幾次;都失敗 → 丟出最後那次。"""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name("%s.%d.%d.%d.tmp" % (target.stem, os.getpid(), threading.get_ident(), time.time_ns()))
    tmp.write_text(text, encoding="utf-8")
    try:
        for i, wait in enumerate((*backoff, None), 1):
            try:
                replace(tmp, target)
                return i
            except PermissionError:
                if wait is None:
                    raise
                sleep(wait)
    finally:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
    return 0


def make_save_ckpt(module, sleep=time.sleep, replace=os.replace):
    """換掉本體的 _save_ckpt:atomic_write + 被佔住就記待補存(下一次存檔一起寫),不讓整輪回補中斷。"""
    import json as _json

    def _save_ckpt(ck: dict) -> None:
        target = Path(module.CKPT)
        text = _json.dumps(ck, ensure_ascii=False, indent=1)
        try:
            atomic_write(target, text, sleep=sleep, replace=replace)
        except PermissionError as exc:
            _DEFER.update(ck=ck, target=target, count=_DEFER["count"] + 1)
            print("[回補] 黃 · 檢查點被另一個程序佔住(%s)→ 這次先不落檔,下一次存檔一起寫 · 待補存 %d 次"
                  % (type(exc).__name__, _DEFER["count"]), flush=True)
            return
        _DEFER.update(ck=None, target=None)
    _save_ckpt.__wrapped__ = vars(module).get("_save_ckpt")
    return _save_ckpt


def make_load_ckpt(module):
    """換掉本體的 _load_ckpt(PR #806 Codex P2):還有待補存時,讀到的是待補存那份(最新 · 含 STAGED),不是磁碟上的舊檔;
    回傳複本(呼叫端改了沒存,不會偷改待補存那份)。沒有待補存 → 照本體原樣讀磁碟。"""
    import json as _json
    orig = module._load_ckpt

    def _load_ckpt() -> dict:
        pend, target = _DEFER["ck"], _DEFER["target"]
        if pend is not None and target is not None and Path(target) == Path(module.CKPT):
            return _json.loads(_json.dumps(pend, ensure_ascii=False))
        return orig()
    _load_ckpt.__wrapped__ = orig
    return _load_ckpt


def flush_deferred(sleep=time.sleep, replace=os.replace) -> int:
    """整輪結束時還有待補存 → 較長退避再寫一次。0 = 沒待補存或補存成功;1 = 仍被佔住(照實紅)。"""
    if _DEFER["ck"] is None:
        return 0
    import json as _json
    target = _DEFER["target"]
    try:
        atomic_write(target, _json.dumps(_DEFER["ck"], ensure_ascii=False, indent=1), backoff=FINAL_BACKOFF, sleep=sleep, replace=replace)
    except PermissionError as exc:
        print("[回補] 紅 · 收尾補存檢查點仍失敗:%s 被另一個程序佔住(%s)→ 關掉佔住它的程序(OneDrive 暫停同步 / 防毒排除)後重跑;"
              "已抓到的資料這輪沒寫進檢查點" % (target, exc), flush=True)
        return 1
    print("[回補] 收尾補存檢查點成功 · %s" % Path(target).name, flush=True)
    _DEFER.update(ck=None, target=None)
    return 0


def _base_is_body(module) -> bool:
    m = PRIOR
    while m is not None and not hasattr(m, "is_body"):
        m = vars(m).get("PRIOR")
    return bool(m) and m.is_body(module)


def patch(module) -> bool:
    if vars(module).get("_V0117_PATCHED", False) or not _base_is_body(module):
        return False
    orig_net = module._net_or_none

    def _net_or_none():
        net = orig_net()
        return RetryNet(net) if net is not None else None
    _net_or_none.__wrapped__ = orig_net
    module._net_or_none = _net_or_none
    module.fetch_dated = _counter_wrap(module.fetch_dated)
    if "_save_ckpt" in vars(module) and "CKPT" in vars(module):
        module._save_ckpt = make_save_ckpt(module)
        if "_load_ckpt" in vars(module):
            module._load_ckpt = make_load_ckpt(module)
    module._V0117_PATCHED = True
    return True


class _Hook:
    """with 區塊裡攔 spec_from_file_location:本家族的本體一載入就換上重試外殼與心跳;離開一定還原。"""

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
    rc = 0
    try:
        with _Hook():
            runpy.run_path(str(PRIOR_PATH), run_name="__main__")
    except SystemExit as exc:
        rc = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    finally:
        sys.argv = saved
    return flush_deferred() or rc


def selftest() -> int:
    import ast
    import io
    import contextlib
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 薄尾自測(重試外殼 · 心跳;零網路 · 假站)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)

    class FakeNet:
        def __init__(self, script):
            self.script, self.calls = list(script), []

        def post_json(self, url, payload=None, headers=None, timeout=30):
            self.calls.append(url)
            r = self.script.pop(0)
            if isinstance(r, Exception):
                raise r
            return r
        curl_json = http_json = post_json
        gate = "untouched"
    sleeps = []
    n1 = FakeNet([{"state": "FAIL", "note": "FAIL:curl rc52:curl: (52) Empty reply from server"},
                  {"state": "FAIL", "note": "timed out"}, {"state": "OK", "data": {"Data": {"token": "t"}}}])
    r1 = RetryNet(n1, sleep=sleeps.append).post_json("https://x/AuthToken", {"token": "x"})
    chk("② curl rc52 · 逾時 → 等 1s · 2s 再試,第 3 次成功就回成功", r1.get("state") == "OK" and len(n1.calls) == 3 and sleeps == [1.0, 2.0], (r1, sleeps))
    sleeps.clear()
    n2 = FakeNet([{"state": "FAIL", "note": "HTTP 404"}])
    r2 = RetryNet(n2, sleep=sleeps.append).http_json("https://x/none")
    chk("③ 404 不是暫時性 → 一次就回,不重試", r2.get("note") == "HTTP 404" and len(n2.calls) == 1 and not sleeps)
    sleeps.clear()
    n3 = FakeNet([{"state": "FAIL", "note": "rc 52"}] * 3)
    r3 = RetryNet(n3, sleep=sleeps.append).curl_json("https://x")
    chk("④ 三次都暫時性失敗 → 回最後那次的 FAIL(照實,不假裝成功)· 共 3 次", r3.get("state") == "FAIL" and len(n3.calls) == 3, r3)
    sleeps.clear()
    n4 = FakeNet([ConnectionError("reset"), {"state": "OK", "data": 1}])
    r4 = RetryNet(n4, sleep=sleeps.append).post_json("https://x")
    n5 = FakeNet([ConnectionError("a"), ConnectionError("b"), ConnectionError("c")])
    try:
        RetryNet(n5, sleep=lambda s: None).post_json("https://x")
        raised = False
    except ConnectionError:
        raised = True
    chk("⑤ 連線例外也重試;三次都例外 → 照原樣丟出", r4.get("state") == "OK" and raised and len(n5.calls) == 3)
    rn = RetryNet(n2)
    os.environ["VIA_ETF_RETRY"] = "0"
    try:
        n6 = FakeNet([{"state": "FAIL", "note": "rc52"}, {"state": "OK"}])
        r6 = RetryNet(n6, sleep=lambda s: None).post_json("https://x")
    finally:
        os.environ.pop("VIA_ETF_RETRY", None)
    chk("⑥ 非取用屬性原樣轉給工具 · VIA_ETF_RETRY=0 → 不重試", rn.gate == "untouched" and r6.get("state") == "FAIL" and len(n6.calls) == 1)
    with _Hook() as h:
        M, _p = PRIOR._load_body_for_test()
    chk("⑦ 本體載入後:_net_or_none 回重試外殼 · fetch_dated 帶心跳 · v0116 並行預抓與 v0115 車道照掛",
        M is not None and vars(M).get("_V0117_PATCHED") and vars(M).get("_V0116_PATCHED") and vars(M).get("_V0115_PATCHED")
        and getattr(M._net_or_none, "__wrapped__", None) is not None and hasattr(M.fetch_dated, "via_heartbeat"), h.patched)
    if M is not None:
        try:
            got = M._net_or_none()          # 容器:統包網路工具在 → RetryNet;不在 → None
        except Exception:  # noqa: BLE001
            got = None
        chk("⑦b _net_or_none 有工具時回 RetryNet、沒有時回 None(不硬造)", got is None or isinstance(got, RetryNet), type(got).__name__)
        os.environ["VIA_ETF_HEARTBEAT_S"] = "0"
        try:
            f = _counter_wrap(lambda l, t, d, n: [1])
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                f({}, "00981A", "2026-09-01", None)
                f({}, "00981A", "2026-09-02", None)
        finally:
            os.environ.pop("VIA_ETF_HEARTBEAT_S", None)
        chk("⑧ 心跳:外呼完成後印「[回補] 進行中 · 已外呼 N 次」(間隔可調;回傳值原樣)",
            "[回補] 進行中 · 已外呼 2 次" in buf.getvalue() and f({}, "x", "d", None) == [1], buf.getvalue())
        os.environ["VIA_ETF_HEARTBEAT_S"] = "0.1"
        try:
            got_lines, during = [], []

            def slow(l, t, d, n):
                time.sleep(0.6)
                during.extend(got_lines)          # 還沒回來之前就已經有心跳行
                return [2]
            g = _counter_wrap(slow, out=got_lines.append)
            res = g({}, "00981A", "2026-09-03", None)
            time.sleep(0.2)
            ticker_gone = g.via_heartbeat["ticker"] is None
        finally:
            os.environ.pop("VIA_ETF_HEARTBEAT_S", None)
        chk("⑧c 外呼還在跑就有心跳(計時執行緒 · 第一次外呼開始前起算;Codex P2)· 回傳值原樣 · 沒外呼在跑計時執行緒自己收掉",
            res == [2] and any("已外呼 0 次 · 在跑 1" in x for x in during) and ticker_gone, (during[:2], got_lines[-1:], ticker_gone))
        chk("⑧b 本體的 _save_ckpt 換成防佔住版(唯一暫存檔 · 換檔重試 · 待補存)· _load_ckpt 先看待補存", hasattr(M._load_ckpt, "__wrapped__")
            and hasattr(M._save_ckpt, "__wrapped__")
            and M._save_ckpt.__wrapped__ is not None and M._save_ckpt.__code__.co_name == "_save_ckpt"
            and M._save_ckpt.__code__ is not M._save_ckpt.__wrapped__.__code__)
    import tempfile
    import json as _json
    with tempfile.TemporaryDirectory() as td:
        tgt = Path(td) / "holdings_history_checkpoint.json"
        calls, waits = [], []

        def busy(n):
            def rep(a, b):
                calls.append(Path(a).name)
                if len(calls) <= n:
                    raise PermissionError(32, "being used by another process")
                os.replace(a, b)
            return rep
        tries = atomic_write(tgt, '{"a": 1}', sleep=waits.append, replace=busy(2))
        left = sorted(x.name for x in Path(td).iterdir())
        chk("⑪ 換檔被佔住(WinError 32)兩次 → 等 0.2 · 0.5 秒第 3 次換成 · 暫存檔名唯一(行程 · 執行緒 · 時間)· 不留暫存檔",
            tries == 3 and waits == [0.2, 0.5] and _json.loads(tgt.read_text()) == {"a": 1} and left == [tgt.name]
            and calls[0] != "holdings_history_checkpoint.tmp" and calls[0].endswith(".tmp"), (tries, waits, left, calls[:1]))

        class Body:
            CKPT = tgt
        calls.clear()
        _DEFER.update(ck=None, target=None, count=0)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            sv = make_save_ckpt(Body, sleep=lambda s: None, replace=busy(99))
            sv({"days": {"00981A": {"2026-09-01": {"state": "STAGED"}}}})
        still = _json.loads(tgt.read_text())
        deferred = _DEFER["ck"] is not None and _DEFER["count"] == 1
        with contextlib.redirect_stdout(buf):
            rc_locked = flush_deferred(sleep=lambda s: None, replace=busy(10 ** 6))
            rc_ok = flush_deferred(sleep=lambda s: None, replace=os.replace)
            rc_none = flush_deferred()
        chk("⑫ 一直被佔住 → 不丟例外、不中斷、記待補存並印黃;收尾補存仍被佔住 → rc 1 點名檔案;能寫時補存成功 rc 0、已存內容 = 最新檢查點",
            still == {"a": 1} and deferred and "待補存 1 次" in buf.getvalue() and rc_locked == 1 and "仍失敗" in buf.getvalue()
            and rc_ok == 0 and rc_none == 0 and _json.loads(tgt.read_text())["days"]["00981A"]["2026-09-01"]["state"] == "STAGED"
            and sorted(x.name for x in Path(td).iterdir()) == [tgt.name], buf.getvalue()[-300:])
        _DEFER.update(ck=None, target=None, count=0)
        tgt.write_text('{"days": {}}', encoding="utf-8")

        class Body2:
            CKPT = tgt

            @staticmethod
            def _load_ckpt():
                return _json.loads(tgt.read_text(encoding="utf-8"))
        with contextlib.redirect_stdout(io.StringIO()):
            sv2 = make_save_ckpt(Body2, sleep=lambda s: None, replace=busy(10 ** 6))
            ld2 = make_load_ckpt(Body2)
            sv2({"days": {"00981A": {"2026-09-04": {"state": "STAGED", "rows": [1]}}}})   # 被佔住 → 待補存
            again = ld2()                                                                  # 下一輪 coverage 重讀
            again["days"].setdefault("00982A", {})["2026-09-04"] = {"state": "NO_SOURCE"}
            sv2(again)                                                                     # 仍被佔住 → 待補存換成新的
            rc_f = flush_deferred(sleep=lambda s: None, replace=os.replace)
        disk = _json.loads(tgt.read_text(encoding="utf-8"))["days"]
        plain = make_load_ckpt(Body2)()
        chk("⑫b 待補存期間重讀檢查點 → 讀到待補存那份(含 STAGED · 不是磁碟舊檔;Codex P2)→ 再存仍被佔住也不丟 → 收尾補存後磁碟兩筆都在 · 沒待補存照讀磁碟",
            again["days"].get("00981A", {}).get("2026-09-04", {}).get("state") == "STAGED" and rc_f == 0
            and disk.get("00981A", {}).get("2026-09-04", {}).get("state") == "STAGED" and "00982A" in disk and plain["days"] == disk,
            (again, disk))
        _DEFER.update(ck=None, target=None, count=0)
    r = __import__("subprocess").run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True,
                                     encoding="utf-8", errors="replace", timeout=900,
                                     env=dict(os.environ, PYTHONUTF8="1", VIA_FROM_VDFSM="YES"))
    tail = [ln for ln in r.stdout.splitlines() if "[計]" in ln][-1:] or [""]
    chk("⑨ 直接前版自測(乾淨子行程)rc 0 · " + tail[0][:60], r.returncode == 0, r.stdout[-300:])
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
