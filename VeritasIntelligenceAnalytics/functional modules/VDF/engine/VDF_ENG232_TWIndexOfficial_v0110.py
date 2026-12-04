#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_ENG232_TWIndexOfficial v0110 — 薄尾(v0100–v0109 一字不動):TWSE 回挑戰頁(HTML)要重試,不當成「來源回空」

緣由(容器 2026-12-04 實測,VDF-REQ 待登):加權 2018-10 連兩輪 GAP、停在 2018-10-01。逐支外呼計數(乾跑,不寫庫):
  FMTQIK(加權月收盤)唯一一次外呼拿到 HTML 挑戰頁 → 整月沒加權列 → v0103 判 GAP、寫「來源回空」。同月 TWSE 日端點也有約四成拿到
  HTML(BFI82U 10/23 · MI_MARGN 14/23 · TWTB4U 12/23),那幾天的法人 / 融資 / 當沖欄就默默空著。同一個網址再打一次就回 JSON。
  前版 _NetHttp.get_json 對「不是 JSON」一律回 {};v0102 的 _SkipDead 又把「從沒成功過、連 2 次空」的端點整輪跳過。
本版只換兩處(_install;自測前後照樣還原):
  ① v0100 的 _NetHttp.get_json:回的不是 JSON(挑戰頁 / 暫時失敗)→ 等 retry_delay_s × 第幾次 再打,最多 max_retries 次;
     同意閘沒開(DENY)照舊立刻停、不重試;重試完還是沒有 → 照舊回 {}(不猜、不補值)。
     次數 · 等待 · 標頭只讀 VDF 自己的參數冊尾版 VDF_Unified_Params_v*.json 的 fetch.max_retries / fetch.retry_delay_s /
     fetch.http_headers(VDF_ParamControl_SSOT 登記 VDF-PAR-026 / 027 / 039);冊不在或欄不對 = run 回 FAIL、零外呼(fail closed)。
  ② v0106 模組全域 run(= v0107 的 run,前版 main 的 run 動詞以它叫):外面包一層,只做兩件事 ——
     這一輪挑戰頁 / 重試的計數寫進結果的 retry 欄;GAP 而且這一輪有重試仍拿不到 JSON 的外呼 → note 照實改寫成「TWSE 回挑戰頁」,
     state 仍是 GAP(rc 照舊 2,下次從同一天接著抓;不跳過、不改判洞規則)。
沒動:端點 · 切段 · 判洞 · 寫庫 · 欄型修補 · 櫃買路徑。自測:python <本檔> --selftest(只在行程內 / 暫存夾驗;零外呼)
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

import contextlib
import importlib.util
import io
import json
import re
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlencode

HERE = Path(__file__).resolve().parent
VDF_DIR = HERE.parent
STEM = "VDF_ENG232_TWIndexOfficial"
VERSION = "v0110"
TAG = f"{STEM} {VERSION}"
PARAMS_GLOB = "VDF_Unified_Params_v*.json"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)              # v0109
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _chain() -> list:
    """Prior chain head-first (v0109 … v0100), following each module's PRIOR."""
    out, m = [], PRIOR
    while m is not None and m not in out:
        out.append(m)
        m = getattr(m, "PRIOR", None)
    return out


def _by_version(v: str):
    hit = [m for m in _chain() if Path(getattr(m, "__file__", "")).stem == f"{STEM}_{v}"]
    if not hit:
        raise ImportError(f"{STEM}_{v} 不在前版鏈")
    return hit[0]


BASE = _by_version("v0100")       # _NetHttp · GateDenied · net_tool
V0106 = _by_version("v0106")      # main 的 run 動詞以模組全域 run 叫
_GET_JSON_PRIOR = BASE._NetHttp.get_json
_RUN_PRIOR = V0106.run            # = v0107 的 run(v0107 import 時已換裝)
STATS = {"challenge": 0, "transient": 0, "retried_ok": 0, "gave_up": 0}
_sleep = time.sleep


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def load_fetch_params(folder: Path = VDF_DIR):
    """fetch.max_retries / retry_delay_s / http_headers from VDF's own params book tail; None when the book or a key is missing or malformed."""
    books = [p for p in Path(folder).glob(PARAMS_GLOB) if _vnum(p) >= 0]
    if not books:
        return None
    book = max(books, key=_vnum)
    try:
        f = json.loads(book.read_text(encoding="utf-8")).get("fetch") or {}
        tries, delay, headers = f["max_retries"], f["retry_delay_s"], f["http_headers"]
    except (OSError, ValueError, KeyError, AttributeError):
        return None
    if isinstance(tries, bool) or not isinstance(tries, int) or tries < 0:
        return None
    if isinstance(delay, bool) or not isinstance(delay, (int, float)) or delay < 0:
        return None
    if not isinstance(headers, dict) or not headers:
        return None
    return {"max_retries": tries, "retry_delay_s": float(delay), "http_headers": dict(headers), "book": book.name}


PARAMS = load_fetch_params()


def get_json(self, url: str, params=None, timeout: int = 30):
    """v0100 semantics (DENY stops at once; no JSON → {}), plus: a non-JSON answer is retried up to max_retries times with a growing wait."""
    if PARAMS is None:
        return {}
    if params:
        url = f"{url}{'&' if '?' in url else '?'}{urlencode(params)}"
    tries, delay = PARAMS["max_retries"], PARAMS["retry_delay_s"]
    for i in range(tries + 1):
        rb = self.net.curl_bytes(url, timeout=timeout, follow=True, headers=dict(PARAMS["http_headers"]))
        self.calls += 1
        if rb.get("state") == "DENY":
            raise BASE.GateDenied("同意閘沒開(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT 是操作員的手)")
        data = rb.get("data") or b""
        if rb.get("state") == "OK":
            try:
                j = json.loads(data.decode("utf-8", "replace") or "{}")
            except ValueError:
                j = None
            if isinstance(j, (dict, list)):
                if i:
                    STATS["retried_ok"] += 1
                return j
        STATS["challenge" if data.lstrip()[:1] == b"<" else "transient"] += 1
        if i < tries:
            _sleep(delay * (i + 1))
    STATS["gave_up"] += 1
    return {}


def run(start=None, end=None, net=None, db=None, dry: bool = False, inner=None, http=None, echo=print, sleep=None) -> dict:
    """Fail closed without the params book; else the prior run, plus the retry counters and an honest note on a challenge-page GAP."""
    if PARAMS is None:
        return {"state": "FAIL", "start": start, "end": end, "fetched": 0, "added": 0, "calls": 0, "engine": TAG,
                "note": f"參數冊缺或欄不對(VDF {PARAMS_GLOB} 尾版的 fetch.max_retries / retry_delay_s / http_headers);零外呼"}
    for k in STATS:
        STATS[k] = 0
    r = _RUN_PRIOR(start, end, net=net, db=db, dry=dry, inner=inner, http=http, echo=echo, sleep=sleep)
    if not isinstance(r, dict):
        return r
    r["retry"] = dict(STATS, max_retries=PARAMS["max_retries"], retry_delay_s=PARAMS["retry_delay_s"], book=PARAMS["book"])
    if r.get("state") == "GAP" and STATS["gave_up"]:
        r["note"] = ("%s:TWSE 回挑戰頁 / 非 JSON,重試 %d 次仍拿不到(這一輪 %d 支外呼放棄)—— 不是來源沒資料;"
                     "停在這裡,下次從同一天接著抓(不跳過)" % (r.get("stopped_at") or "", PARAMS["max_retries"], STATS["gave_up"]))
    r["engine"] = TAG
    return r


def _install() -> None:
    BASE._NetHttp.get_json = get_json
    V0106.run = run


def _restore() -> None:
    BASE._NetHttp.get_json = _GET_JSON_PRIOR
    V0106.run = _RUN_PRIOR


_install()


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(args)


class _FakeNet:
    """Scripted curl_bytes: each call pops the next answer ('json' · 'html' · 'deny' · 'err')."""

    def __init__(self, script):
        self.script, self.urls, self.headers = list(script), [], []

    def curl_bytes(self, url, timeout=30, follow=True, headers=None):
        self.urls.append(url)
        self.headers.append(headers or {})
        kind = self.script.pop(0) if self.script else "html"
        if kind == "deny":
            return {"state": "DENY"}
        if kind == "err":
            return {"state": "FAIL", "data": b""}
        if kind == "html":
            return {"state": "OK", "data": b"<html><script>challenge</script></html>"}
        return {"state": "OK", "data": b'{"stat":"OK","data":[["107/10/01","1","2","3","11,051.80","45.46"]]}'}


def selftest() -> int:
    global PARAMS, _sleep
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print(f"=== {TAG} · 自測(行程內 / 暫存夾;零外呼)===", flush=True)
    _nb, _nt = _via_net(), BASE.net_tool()           # 只載模組、零外呼:覆蓋以「執行時載得到」計
    chk("① 加速器執行時載到 · 網路工具橋與統包網路工具(curl_bytes 車道)執行時都載得到",
        VIA_ACCEL is not None and _nb is not None and _nt is not None and hasattr(_nt, "curl_bytes"),
        (VIA_ACCEL is not None, _nb is not None, _nt is not None))
    keep_params, keep_sleep = PARAMS, _sleep
    waits = []
    try:
        with tempfile.TemporaryDirectory() as td:
            book = Path(td) / "VDF_Unified_Params_v0100.json"
            book.write_text(json.dumps({"fetch": {"max_retries": 2, "retry_delay_s": 1.5, "timeout_s": 30,
                                                  "http_headers": {"User-Agent": "UA-from-book"}}}), encoding="utf-8")
            p = load_fetch_params(Path(td))
            chk("② 參數只讀 VDF 參數冊尾版(次數 · 等待 · 標頭)", p == {"max_retries": 2, "retry_delay_s": 1.5,
                                                         "http_headers": {"User-Agent": "UA-from-book"}, "book": book.name}, p)
            bad = Path(td) / "bad"
            bad.mkdir()
            (bad / "VDF_Unified_Params_v0100.json").write_text(json.dumps({"fetch": {"max_retries": "3"}}), encoding="utf-8")
            chk("③ 冊不在 / 欄不對 = None(不退回寫死的值)", load_fetch_params(Path(td) / "none") is None and load_fetch_params(bad) is None)
            PARAMS = p
        _sleep = waits.append

        class H:
            net, calls = None, 0
        h = H()
        for k in STATS:
            STATS[k] = 0
        h.net = _FakeNet(["html", "html", "json"])
        j = get_json(h, "https://www.twse.com.tw/exchangeReport/FMTQIK", {"response": "json", "date": "20181001"})
        chk("④ 挑戰頁兩次後拿到 JSON:回 JSON · 打 3 次 · 等 1.5 / 3.0 秒 · 標頭取自冊", j.get("stat") == "OK" and h.calls == 3
            and waits == [1.5, 3.0] and STATS["challenge"] == 2 and STATS["retried_ok"] == 1
            and all(x.get("User-Agent") == "UA-from-book" for x in h.net.headers), (j, h.calls, waits, dict(STATS)))
        waits.clear()
        h.net, h.calls = _FakeNet(["html"] * 5), 0
        j2 = get_json(h, "https://www.twse.com.tw/fund/BFI82U", {"dayDate": "20181001"})
        chk("⑤ 一直是挑戰頁:重試 2 次後回 {}(不猜、不補值)· 記 gave_up", j2 == {} and h.calls == 3 and STATS["gave_up"] == 1, (j2, h.calls, dict(STATS)))
        h.net, h.calls = _FakeNet(["err", "json"]), 0
        chk("⑥ 暫時失敗也重試(記 transient)", get_json(h, "https://x/a") .get("stat") == "OK" and STATS["transient"] == 1)
        h.net, h.calls = _FakeNet(["deny", "json"]), 0
        try:
            get_json(h, "https://x/a")
            denied = False
        except BASE.GateDenied:
            denied = True
        chk("⑦ 同意閘沒開 = 立刻停、不重試", denied and h.calls == 1, h.calls)
        keep_run = globals()["_RUN_PRIOR"]
        try:
            globals()["_RUN_PRIOR"] = lambda *a, **k: (STATS.__setitem__("gave_up", 3), {"state": "GAP", "stopped_at": "TAIEX 2018-10-01",
                                                                                      "note": "來源回空"})[1]
            g = run("2018-10-01", "2018-10-31", dry=True)
            globals()["_RUN_PRIOR"] = lambda *a, **k: {"state": "GAP", "stopped_at": "TAIEX 2018-10-01", "note": "來源回空"}
            g2 = run("2018-10-01", "2018-10-31", dry=True)
        finally:
            globals()["_RUN_PRIOR"] = keep_run
        chk("⑧ GAP 且有放棄的外呼:note 改寫成挑戰頁 · state 仍 GAP · 帶 retry 計數", g["state"] == "GAP" and "挑戰頁" in g["note"]
            and g["retry"]["gave_up"] == 3 and g["engine"] == TAG, g)
        chk("⑨ GAP 但沒有放棄的外呼:note 照前版(真的回空)", g2["note"] == "來源回空" and g2["retry"]["gave_up"] == 0, g2)
        PARAMS = None
        f = run("2018-10-01", "2018-10-31", dry=True)
        chk("⑩ 參數冊缺:run 回 FAIL · 零外呼(fail closed)", f["state"] == "FAIL" and f["calls"] == 0 and "參數冊" in f["note"], f)
        chk("⑪ rc 對照:FAIL → 1 · GAP → 2(前版 _RC)", V0106._RC.get("FAIL", 1) == 1 and V0106._RC.get("GAP") == 2)
    finally:
        PARAMS, _sleep = keep_params, keep_sleep
    chk("⑫ 換裝在:v0100 _NetHttp.get_json · v0106 run 都是本版", BASE._NetHttp.get_json is get_json and V0106.run is run)
    _restore()
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc_p = PRIOR.selftest()
    finally:
        _install()
    fails = [ln.strip()[:160] for ln in buf.getvalue().splitlines() if "[FAIL]" in ln]
    chk("⑬ 直接前版 v0109 自測 PASS(裁定甲;跑時先還原本版換裝,跑完再裝回)", rc_p == 0 and not fails, (rc_p, fails[:3]))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑭ 前版 v0109 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑮ 第 3 行加速器標記 · 零 TA-Lib · 不設同意閘 · 不含本機路徑", src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and not re.search(r"[A-Za-z]:\\\\Users\\\\|/home/[a-z]", src))
    good = all(ok)
    print(f"[計] {TAG} 自測 {sum(ok)}/{len(ok)} {'PASS' if good else 'FAIL'} · 直接前版 v0109 {'PASS' if rc_p == 0 else 'rc ' + str(rc_p)}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
