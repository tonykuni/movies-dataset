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
  ② 回補心跳:每次外呼完成後若距上一行超過 15 秒(VIA_ETF_HEARTBEAT_S 可調),印一行「[回補] 進行中 · 已外呼 N 次 · 經過 T 秒」。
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


def _counter_wrap(fn):
    """回補心跳:外呼完成後距上一行超過 N 秒就印一行(預抓的工作執行緒 · 循序模式都適用)。"""
    st = {"n": 0, "t0": None, "last": None}
    lock = threading.Lock()

    def fetch_dated(lane, ticker, day, net):
        try:
            return fn(lane, ticker, day, net)
        finally:
            try:
                gap = float(os.environ.get("VIA_ETF_HEARTBEAT_S", "15"))
            except ValueError:
                gap = 15.0
            now = time.monotonic()
            line = None
            with lock:
                st["n"] += 1
                if st["t0"] is None:
                    st["t0"] = st["last"] = now
                if now - st["last"] >= gap:
                    st["last"] = now
                    line = "[回補] 進行中 · 已外呼 %d 次 · 經過 %.0f 秒" % (st["n"], now - st["t0"])
            if line:
                print(line, flush=True)
    fetch_dated.__wrapped__ = fn
    fetch_dated.via_heartbeat = st
    return fetch_dated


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
    try:
        with _Hook():
            runpy.run_path(str(PRIOR_PATH), run_name="__main__")
        return 0
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    finally:
        sys.argv = saved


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
