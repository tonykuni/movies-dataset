#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG057_TradingValueBackfill v0114 — 薄尾:TWSE / TPEX 回挑戰頁(非 JSON)照 VDF 參數冊重試,不當傳輸敗丟掉(VDF-REQ079)

容器 2026-12-04 實查:tw_trading_daily 停在 2018-07-17。最後一輪(12-02)跑到 124 / 4176 日×車道就被外部中斷(進度檔停在 RUN),
那 124 件裡敗 68;TWSE MI_INDEX 只拿到 130 個交易日裡的 72 天。本體(v0107)的 curl_json 遇到非 JSON(TWSE 挑戰頁)
就回 None = 傳輸敗,不重試;同一網址稍後再打即回 JSON(12-04 抽 8 天全回 JSON)。
本版只改一件事:載入本體時把它的 curl_json 換成「照 VDF 參數冊尾版 fetch.max_retries / retry_delay_s / timeout_s /
http_headers(VDF-PAR-026 / 027 / 039)重試」的版本;同意閘 DENY 不重試;冊缺或壞 = run 直接 FAIL、零外呼(不退回寫死的值)。
run 結束多印一行重試計數(挑戰頁 · 暫時失敗 · 重試後拿到 · 放棄);放棄的日×車道照本體規則不記 done,下次照抓(不跳過)。
其餘(日曆 ∪ 官方指數日 · 同意尺 · 寫庫 upsert · 驗證)全照 v0113。不代設同意閘;不碰 TA-Lib;零網路自測(假本體 · 假網路工具)。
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
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT);缺席回 None(誠實)。本檔自己不連網,連網的是回補本體。"""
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

import importlib.util
import io
import json
import re
import sys
import tempfile
import threading
import time
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
VDF_DIR = HERE.parent
_STEM = "VDF_ENG057_TradingValueBackfill"
VERSION = "v0114"
TAG = f"{_STEM} {VERSION}"
PARAMS_GLOB = "VDF_Unified_Params_v*.json"


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location("_vdf_eng057_prior_for_" + VERSION, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)          # v0113(import 不出網)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
P112 = PRIOR.PRIOR                                      # v0112:鉤子 _Hook 與擴充點 _wrap_spec 在這一支


def __getattr__(name):
    return getattr(PRIOR, name)


def load_fetch_params(folder: Path = VDF_DIR):
    """fetch.max_retries / retry_delay_s / timeout_s / http_headers from VDF's own params book tail; None when missing or malformed."""
    books = [p for p in Path(folder).glob(PARAMS_GLOB) if _vnum(p) >= 0]
    if not books:
        return None
    book = max(books, key=_vnum)
    try:
        f = json.loads(book.read_text(encoding="utf-8")).get("fetch") or {}
        tries, delay, tmo, headers = f["max_retries"], f["retry_delay_s"], f["timeout_s"], f["http_headers"]
    except (OSError, ValueError, KeyError, AttributeError):
        return None
    if isinstance(tries, bool) or not isinstance(tries, int) or tries < 0:
        return None
    for v in (delay, tmo):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            return None
    if tmo <= 0 or not isinstance(headers, dict) or not headers:
        return None
    return {"max_retries": tries, "retry_delay_s": float(delay), "timeout_s": int(tmo), "http_headers": dict(headers), "book": book.name}


PARAMS = load_fetch_params()
STATS = {"challenge": 0, "transient": 0, "retried_ok": 0, "gave_up": 0}
_LOCK = threading.Lock()
_sleep = time.sleep


def _bump(key: str) -> None:
    with _LOCK:
        STATS[key] += 1


def _retrying_curl_json(mod):
    """The body's curl_json, retried per the params book. JSON → data · DENY → None at once · retries used up → None (not marked done)."""
    def curl_json(url: str):
        if mod._NET is None:
            mod._NET = mod._net_or_none() or False
        net = mod._NET
        if not (net and hasattr(net, "curl_json")):
            return None
        P = PARAMS
        for i in range(P["max_retries"] + 1):
            r = net.curl_json(url, headers=P["http_headers"], timeout=P["timeout_s"]) or {}
            state = r.get("state")
            if state == "OK" and isinstance(r.get("data"), (dict, list)):
                if i:
                    _bump("retried_ok")
                return r["data"]
            if state != "FAIL":                         # DENY(同意閘關)或其他:不重試,照本體回 None
                return None
            note = str(r.get("note", ""))
            _bump("challenge" if "非 JSON" in note else "transient")
            if i < P["max_retries"]:
                _sleep(P["retry_delay_s"] * (i + 1))
        _bump("gave_up")
        return None
    curl_json._v0114 = True
    curl_json._orig = mod.curl_json
    return curl_json


def _counted_run(mod):
    orig = mod.run

    def run(*a, **k):
        if PARAMS is None:
            print(f"[FAIL] {TAG}:VDF 參數冊({PARAMS_GLOB})缺或 fetch.max_retries / retry_delay_s / timeout_s / http_headers 不對"
                  f" —— 不退回寫死的值,零外呼")
            return 1
        with _LOCK:
            for k_ in STATS:
                STATS[k_] = 0
        rc = orig(*a, **k)
        print(f"[重試] {TAG} · 參數冊 {PARAMS['book']}(重試 {PARAMS['max_retries']} · 間隔 {PARAMS['retry_delay_s']:g}s 遞增)"
              f" · 挑戰頁 {STATS['challenge']} · 暫時失敗 {STATS['transient']} · 重試後拿到 {STATS['retried_ok']} · 放棄 {STATS['gave_up']}"
              + ("(放棄的日×車道不記 done,下次從同一天照抓,不跳過)" if STATS["gave_up"] else ""))
        return rc
    run._v0114 = True
    run._orig = orig
    return run


def patch_fetch(mod) -> bool:
    """After the body loads: swap curl_json for the retrying one and wrap run with the counter. Not the body / already patched = untouched."""
    cj, rn = getattr(mod, "curl_json", None), getattr(mod, "run", None)
    if not (callable(cj) and callable(rn) and callable(getattr(mod, "fetch_lane", None)) and hasattr(mod, "_net_or_none")
            and hasattr(mod, "_NET")) or getattr(cj, "_v0114", False):
        return False
    mod.curl_json = _retrying_curl_json(mod)
    mod.run = _counted_run(mod)
    return True


_WRAP_V0113 = P112._wrap_spec


def _wrap_spec_v0114(spec, p, hook):
    spec = _WRAP_V0113(spec, p, hook)
    if spec is None or spec.loader is None or p is None or not Path(p).name.startswith(_STEM + "_v"):
        return spec
    loader = spec.loader
    orig_exec = loader.exec_module

    def exec_module(module):
        orig_exec(module)
        if patch_fetch(module):
            hook.used.append(("挑戰頁照參數冊重試", Path(p).name))
    loader.exec_module = exec_module
    return spec


P112._wrap_spec = _wrap_spec_v0114


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    return PRIOR.main(a)                                # v0113 的 main(鉤子疊在 v0112 的擴充點上,本版的換裝跟著生效)


def selftest() -> int:
    global PARAMS, _sleep
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)) if note and not cond else ""))

    P112._wrap_spec = _WRAP_V0113                        # 前版自測看的是它自己的擴充點
    try:
        with redirect_stdout(io.StringIO()) as pout:
            rc0 = PRIOR.selftest()
    finally:
        P112._wrap_spec = _wrap_spec_v0114
    print("=== %s 薄尾自測(挑戰頁照參數冊重試;零網路 · 假本體 · 假網路工具)===" % TAG)
    chk("⓪ 前版 v0113 自測過", rc0 == 0 and "[計]" in pout.getvalue(), f"rc {rc0}")
    _nb = _via_net()
    chk("① 加速器執行時載到 · 網路工具橋執行時載得到(只載模組、零外呼)", VIA_ACCEL is not None and _nb is not None, (VIA_ACCEL is not None, _nb is not None))
    keep_p, keep_s = PARAMS, _sleep
    waits = []
    _sleep = waits.append
    try:
        with tempfile.TemporaryDirectory(prefix="eng057_v0114_") as td:
            t = Path(td)
            book = {"fetch": {"max_retries": 2, "retry_delay_s": 1.5, "timeout_s": 9, "http_headers": {"User-Agent": "X", "Accept": "application/json"}}}
            (t / "VDF_Unified_Params_v0100.json").write_text(json.dumps(book), encoding="utf-8")
            P = load_fetch_params(t)
            chk("② 參數冊尾版讀得到四個鍵", P and P["max_retries"] == 2 and P["timeout_s"] == 9 and P["http_headers"]["User-Agent"] == "X", P)
            (t / "VDF_Unified_Params_v0101.json").write_text(json.dumps({"fetch": {"max_retries": 2}}), encoding="utf-8")
            chk("③ 尾版缺鍵 = None(不退回前版、不用寫死的值)", load_fetch_params(t) is None)
            chk("④ 夾裡沒有冊 = None", load_fetch_params(t / "nope") is None)
            PARAMS = P

            class FakeNet:
                def __init__(self, replies):
                    self.replies, self.calls = list(replies), []

                def curl_json(self, url, headers=None, timeout=30):
                    self.calls.append((url, dict(headers or {}), timeout))
                    return self.replies.pop(0) if self.replies else {"state": "FAIL", "note": "非 JSON:<html>"}

            src = t / f"{_STEM}_v9999.py"
            src.write_text("_NET = None\ncalls = []\ndef _net_or_none():\n    return None\ndef curl_json(url):\n    return None\n"
                           "def fetch_lane(day, lane):\n    return curl_json('u://' + day)\n"
                           "def run(**k):\n    calls.append(fetch_lane('2018-07-18', 'twse_mi'))\n    return 0\n", encoding="utf-8")
            with P112._Hook() as h:
                sp = importlib.util.spec_from_file_location("eng057_fake_body_v0114", src)
                m = importlib.util.module_from_spec(sp)
                sp.loader.exec_module(m)
            chk("⑤ 載本體時換裝(curl_json · run)且記在鉤子收據", getattr(m.curl_json, "_v0114", False) and getattr(m.run, "_v0114", False)
                and ("挑戰頁照參數冊重試", src.name) in h.used, h.used)
            m._NET = FakeNet([{"state": "FAIL", "note": "非 JSON:<html>"}, {"state": "FAIL", "note": "curl rc28:timeout"}, {"state": "OK", "data": {"stat": "OK"}}])
            waits.clear()
            with redirect_stdout(io.StringIO()) as o:
                rc = m.run()
            chk("⑥ 挑戰頁 → 暫時失敗 → JSON:拿到資料 · 帶參數冊表頭與逾時 · 間隔遞增",
                rc == 0 and m.calls[-1] == {"stat": "OK"} and len(m._NET.calls) == 3 and all(c[1]["User-Agent"] == "X" and c[2] == 9 for c in m._NET.calls)
                and waits == [1.5, 3.0], (rc, m.calls, waits))
            chk("⑦ 收據行:挑戰頁 1 · 暫時失敗 1 · 重試後拿到 1 · 放棄 0",
                "挑戰頁 1 · 暫時失敗 1 · 重試後拿到 1 · 放棄 0" in o.getvalue(), o.getvalue().strip()[-160:])
            m._NET = FakeNet([])
            with redirect_stdout(io.StringIO()) as o:
                m.run()
            chk("⑧ 一直挑戰頁:打 1 + 重試 2 次就放棄 → None(不記 done)· 收據寫放棄與「下次照抓」",
                m.calls[-1] is None and len(m._NET.calls) == 3 and "放棄 1" in o.getvalue() and "不跳過" in o.getvalue(), o.getvalue()[-200:])
            m._NET = FakeNet([{"state": "DENY", "note": "fail-closed"}])
            with redirect_stdout(io.StringIO()):
                m.run()
            chk("⑨ 同意閘 DENY = 打一次就停(不重試)", m.calls[-1] is None and len(m._NET.calls) == 1)
            m._NET = False
            with redirect_stdout(io.StringIO()):
                m.run()
            chk("⑩ 網路工具缺席 = None(不自己打 curl)", m.calls[-1] is None)
            PARAMS = None
            m._NET = FakeNet([{"state": "OK", "data": {}}])
            with redirect_stdout(io.StringIO()) as o:
                rcf = m.run()
            chk("⑪ 參數冊缺 = run FAIL rc 1 · 零外呼", rcf == 1 and not m._NET.calls and "[FAIL]" in o.getvalue(), (rcf, m._NET.calls))
            PARAMS = P
            chk("⑫ 再換一次 = 不動(冪等)", patch_fetch(m) is False)
            sp2 = importlib.util.spec_from_file_location("eng057_fake_body2_v0114", src)
            m2 = importlib.util.module_from_spec(sp2)
            sp2.loader.exec_module(m2)
            chk("⑬ 鉤子外載入 = 原樣(離開 with 一定還原)", not getattr(m2.curl_json, "_v0114", False))
        body = sorted(p for p in HERE.glob(_STEM + "_v010*.py") if _vnum(p) >= 107)
        real = None
        if body:
            with P112._Hook() as h2:
                sp3 = importlib.util.spec_from_file_location("eng057_real_body_v0114", body[0])
                real = importlib.util.module_from_spec(sp3)
                sp3.loader.exec_module(real)
        nt = real._net_or_none() if real is not None else None
        chk("⑭ 真本體(v0107)經鉤子載入也換裝 · 它的統包網路工具(curl_json 車道)執行時載得到(只載模組、零外呼)",
            real is not None and getattr(real.curl_json, "_v0114", False) and getattr(real.run, "_v0114", False) and hasattr(nt, "curl_json"),
            body[0].name if body else "本體不在")
    finally:
        PARAMS, _sleep = keep_p, keep_s
    chk("⑮ 換裝:v0112 的擴充點 _wrap_spec = 本版", P112._wrap_spec is _wrap_spec_v0114)
    src_txt = Path(__file__).read_text(encoding="utf-8")
    head = src_txt.split("def selftest", 1)[0]
    chk("⑯ 加速器橋 · 網路橋在;不碰 TA-Lib;不寫同意閘", "[VIA:ACCEL-BRIDGE:v0100]" in src_txt and "[VIA:NET-BRIDGE:v0100]" in src_txt
        and not re.search(r"^\s*(import|from)\s+talib", src_txt, re.M) and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", head))
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    chk("⑰ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in names), f"{len(names)} 支")
    print("  [計] %s 自測 %d/%d %s · 直接前版 v0113 %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL", "PASS" if rc0 == 0 else "FAIL"))
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
