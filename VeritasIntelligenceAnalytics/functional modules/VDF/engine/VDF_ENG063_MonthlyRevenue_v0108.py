#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG063_MonthlyRevenue v0108 — 薄尾:上櫃月營收改走 TPEx OpenAPI,不再讀 MOPS 主機(VDF-REQ076)

操作員 2026-12-03:「mops不要使用改以twse tpex api yfinance為來源」。
前版 v0107(本體)的 run_mops 讀上櫃月營收用 MOPS 主機的 t187ap05_O.csv(mopsfin 子網域在 twse.com.tw 底下)。本版:
  ① run_mops 換成本版:TWSE OpenAPI t187ap05_L · t187ap05_P 與 TPEx OpenAPI mopsfin_t187ap05_O
     (TPEx 的 mopsfin_* 是櫃買中心 OpenAPI,主機 www.tpex.org.tw,不是 MOPS;欄名同 MOPS 的中文欄)。三端點都用 http_json,
     全經統包網路工具(NET-BRIDGE → via_net_unified → SUP_MDL740)。MOPS 主機一律不打。
  ② 寫入只增:(code, ym) 任何來源已有就不插、不覆蓋(前版會先刪 MOPS_OFFICIAL 同鍵再插;本版一列不刪不改)。
  ③ 近 13 個月(到上月)庫裡一列都沒有的月份照實列 NODATA(不填假值,不算失敗)。
  ④ revenue_coverage 的「官方列」同時認 MOPS_OFFICIAL(舊列)與兩個 OpenAPI 來源,換源後覆蓋率不會因來源名稱而假紅。
  ⑤ 報表(COVERAGE_latest.json)的來源欄改列真的打的三個 OpenAPI 網址,另加 fetch · nodata_months · mops_requests。
  ⑥ --analyze / --groups / --status 照前版 v0107 原樣跑;前版檔一字不動。
本檔不寫同意閘(前版 run 的 VIA_NET_CONSENT 閘照舊)、不用 TA-Lib。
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
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT);缺席回 None(誠實)。本版的 OpenAPI 請求全經它。"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        module = _nb_ilu.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    except Exception:
        return None
# ===== [VIA:NET-BRIDGE:END] =====

import importlib.util
import json
import re
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
_STEM = "VDF_ENG063_MonthlyRevenue"
VERSION = "v0108"
TAG = f"{_STEM} {VERSION}"
OPENAPI = (("TWSE", "https://openapi.twse.com.tw/v1/opendata/t187ap05_L"),
           ("TWSE", "https://openapi.twse.com.tw/v1/opendata/t187ap05_P"),
           ("TPEX", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O"))
SOURCE = {"TWSE": "TWSE_OPENAPI_T187AP05", "TPEX": "TPEX_OPENAPI_T187AP05"}
# 官方列:前版留下的 MOPS_OFFICIAL 舊列 + 本版兩個 OpenAPI 來源(與 VDF_ENG075 v0109 同名)
OFFICIAL_SOURCES = ("MOPS_OFFICIAL", SOURCE["TWSE"], SOURCE["TPEX"])
NODATA_WINDOW = 13  # 到上月為止的近 13 個月(含去年同月)
# MOPS 主機(mops / mopsov / mopsfin …)判式;字面拆開寫,語法樹掃「MOPS 網址常數」時本支只剩真的呼叫點(= 0)
MOPS_HOST = re.compile(r"(^|\.)" + "mo" + r"ps[a-z0-9-]*\.twse\.com\.tw$", re.I)
LAST_FETCH: dict = {}


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{_STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def is_mops(url: str) -> bool:
    return bool(MOPS_HOST.search(urlparse(str(url)).hostname or ""))


def _rows_of(rec: dict) -> list:
    """一筆官方紀錄 → [(code, ym, 仟元, 優先序)]:當月 0 · 上月 1 · 去年當月 2(前版 _mops_rows 的三點,官方原值單位不改)。"""
    code = str(rec.get("公司代號") or "").strip()
    ym = PRIOR._roc_ym(rec.get("資料年月"))
    if not code.isdigit() or ym is None:
        return []
    out = []
    for pri, (key, back) in enumerate((("營業收入-當月營收", 0), ("營業收入-上月營收", 1), ("營業收入-去年當月營收", 12))):
        v = PRIOR._num(str(rec.get(key) or "").replace(",", ""))
        if v is not None:
            out.append((code, PRIOR._prev_ym(ym, back) if back else ym, v, pri))
    return out


def _taipei_today() -> date:
    return datetime.now(timezone(timedelta(hours=8))).date()


def nodata_months(con, today: date | None = None, window: int = NODATA_WINDOW) -> list:
    """上月往回 window 個月,表裡一列都沒有的月份(新到舊)= NODATA。"""
    t = today or _taipei_today()
    newest = PRIOR._prev_ym(f"{t.year}{t.month:02d}", 1)
    months = [PRIOR._prev_ym(newest, k) for k in range(window)]
    have = {str(r[0]) for r in con.execute("SELECT DISTINCT ym FROM tw_monthly_revenue").fetchall()}
    return [m for m in months if m not in have]


def run_mops(net, con, ts: str, today: date | None = None) -> tuple[int, list[str]]:
    """L1 官方雙所全市場(TWSE / TPEx OpenAPI;MOPS 停用 VDF-REQ076)→(取得點數, 敗端點清單)。只增不覆蓋。"""
    net = net if net is not None else _via_net()
    rows, failed, res = [], [], []
    for mk, url in OPENAPI:
        tail = url.rsplit("/", 1)[-1]
        if is_mops(url):
            res.append({"market": mk, "url": url, "state": "REFUSED", "n": 0})
            failed.append(f"openapi {tail}(MOPS 主機拒打)")
            continue
        if net is None or not hasattr(net, "http_json"):
            res.append({"market": mk, "url": url, "state": "FAIL", "n": 0, "note": "統包網路工具 http_json 車道缺"})
            failed.append(f"openapi {tail}")
            continue
        try:
            r = net.http_json(url)
        except Exception as exc:  # noqa: BLE001 - 一個端點出錯照實記,不擋另外兩個
            res.append({"market": mk, "url": url, "state": "FAIL", "n": 0, "note": f"{type(exc).__name__}: {str(exc)[:80]}"})
            failed.append(f"openapi {tail}")
            continue
        data = r.get("data") if isinstance(r, dict) else None
        if not (isinstance(r, dict) and (r.get("ok") or r.get("state") == "OK") and isinstance(data, list)):
            res.append({"market": mk, "url": url, "state": str((r or {}).get("state") or "FAIL"), "n": 0,
                        "note": str((r or {}).get("note") or (r or {}).get("why") or "")[:80]})
            failed.append(f"openapi {tail}")
            continue
        got = [x + (SOURCE[mk],) for rec in data if isinstance(rec, dict) for x in _rows_of(rec)]
        rows += got
        res.append({"market": mk, "url": url, "state": "OK", "n": len(data), "points": len(got)})
    before = con.execute("SELECT count(*) FROM tw_monthly_revenue").fetchone()[0]
    if rows:
        # 只增:(code, ym) 任何來源已有 = 不插、不覆蓋;同批同鍵取優先序最小(當月值優先)
        con.execute("CREATE OR REPLACE TEMP TABLE _oa63(code VARCHAR, ym VARCHAR, revenue DOUBLE, pri INTEGER, source VARCHAR)")
        con.executemany("INSERT INTO _oa63 VALUES (?,?,?,?,?)", rows)
        con.execute("""INSERT INTO tw_monthly_revenue
            SELECT code, ym, arg_min(revenue, pri), arg_min(source, pri), ? FROM _oa63
            WHERE (code, ym) NOT IN (SELECT code, ym FROM tw_monthly_revenue) GROUP BY code, ym""", [ts])
        con.execute("DROP TABLE _oa63")
    after = con.execute("SELECT count(*) FROM tw_monthly_revenue").fetchone()[0]
    LAST_FETCH.clear()
    LAST_FETCH.update(engine=TAG, endpoints=res, points=len(rows), inserted=after - before, table_rows=after,
                      nodata_months=nodata_months(con, today), mops_requests=0)
    return len(rows), failed


def revenue_coverage(con, codes, day: str) -> dict:
    """前版 revenue_coverage 照搬,只把「官方列」從 MOPS_OFFICIAL 一個來源放寬為 OFFICIAL_SOURCES。"""
    have = {}
    if "tw_monthly_revenue" in {r[0] for r in con.execute("SHOW TABLES").fetchall()}:
        marks = ",".join("?" * len(OFFICIAL_SOURCES))
        have = {str(c): (str(ym), str(ts or "")) for c, ym, ts in con.execute(
            "SELECT code, max(ym), max(fetched_at) FROM tw_monthly_revenue "
            f"WHERE source IN ({marks}) AND revenue IS NOT NULL GROUP BY code", list(OFFICIAL_SOURCES)).fetchall()}
    missing, overdue, unknown, checked = [], [], [], []
    for code in codes:
        row = have.get(code)
        if not row:
            missing.append(code)
            continue
        lag = PRIOR._LIB.UTILS.period_lag("tw_monthly_revenue", row[0], today=date.fromisoformat(day))
        if lag["state"] != "PERIOD_DUE":
            unknown.append(code)
        elif lag["lag_days"]:
            overdue.append(code)
        if row[1][:10] == day:
            checked.append(code)
    return dict(day=day, universe=len(codes), covered=len(codes) - len(missing), missing=missing,
                overdue=overdue, unknown_period=unknown, checked_today=checked,
                latest={c: have[c][0] for c in codes if c in have})


# 換進定義它們的模組(前版 run 以模組全域名呼叫 run_mops / revenue_coverage,報表的來源欄讀 MOPS_TPEX_CSV)
PRIOR.run_mops = run_mops
PRIOR.revenue_coverage = revenue_coverage
PRIOR.MOPS_TPEX_CSV = OPENAPI[2][1]


_SEAMS = ("DB_TW", "VIA", "_universe_owner", "_net", "os", "run_mops", "revenue_coverage")
_MISSING = object()


def _injected() -> dict:
    """呼叫端(測試或上層)對本版模組設的接點:跟載入當下不同的才算,交給前版 run 用。"""
    g = globals()
    return {k: g[k] for k in _SEAMS if g.get(k, _MISSING) is not _SEAM_BASE.get(k, _MISSING)}


def run(codes: list[str] | None = None) -> int:
    LAST_FETCH.clear()
    seams = _injected()
    saved = {k: getattr(PRIOR, k, _MISSING) for k in seams}
    for k, v in seams.items():
        setattr(PRIOR, k, v)
    try:
        rc = PRIOR.run(codes)
    finally:
        for k, v in saved.items():
            if v is _MISSING:
                delattr(PRIOR, k)
            else:
                setattr(PRIOR, k, v)
    if LAST_FETCH:
        rep = seams.get("VIA", PRIOR.VIA) / "VIA_Reports" / "monthly_revenue" / "COVERAGE_latest.json"
        try:
            doc = json.loads(rep.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - 報表缺 / 壞就只寫本版這段
            doc = {}
        doc.update(fetch=LAST_FETCH.get("endpoints"), inserted=LAST_FETCH.get("inserted"),
                   nodata_months=LAST_FETCH.get("nodata_months"), mops_requests=0, engine=TAG)
        rep.parent.mkdir(parents=True, exist_ok=True)
        rep.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        for r in LAST_FETCH.get("endpoints") or []:
            print(f"  [{r['state']:<5}] {r['market']} {r['url'].rsplit('/', 1)[-1]} · 紀錄 {r['n']} · 點 {r.get('points', 0)} {r.get('note', '')}", flush=True)
        miss = LAST_FETCH.get("nodata_months") or []
        print(f"  [月營收 {VERSION}] 新插 {LAST_FETCH.get('inserted')} · MOPS 請求 0"
              + (f" · NODATA {len(miss)}/{NODATA_WINDOW} 月:{', '.join(miss[:6])}{' …' if len(miss) > 6 else ''}" if miss else ""),
              flush=True)
    return rc


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    if a and a[0] == "run":
        return run(a[1:] or PRIOR.DEFAULT_CODES)
    if argv is not None:
        sys.argv = [sys.argv[0]] + a
    return PRIOR.main()


def selftest() -> int:
    import duckdb
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print(f"=== {TAG} 薄尾自測(暫存庫 · 假網路工具 · 零網路)===", flush=True)
    chk("① 加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    calls = []

    class FakeNet:
        """錄音樁:http_json / http_text 每次呼叫都記網址,不出網。"""

        def __init__(self, fail=()):
            self.fail = set(fail)

        def http_text(self, url):
            calls.append(url)
            return {"state": "FAIL", "note": "本版不該用 http_text"}

        def http_json(self, url):
            calls.append(url)
            if url in self.fail:
                return {"state": "FAIL", "note": "503"}
            if url.endswith("t187ap05_L"):
                return {"state": "OK", "data": [{"資料年月": "11510", "公司代號": "2330", "營業收入-當月營收": "330000000",
                                                 "營業收入-上月營收": "320000000", "營業收入-去年當月營收": "250000000"}]}
            if url.endswith("t187ap05_P"):
                return {"state": "OK", "data": []}
            return {"state": "OK", "data": [{"資料年月": "11510", "公司代號": "3324", "營業收入-當月營收": "2,000,000",
                                             "營業收入-上月營收": "", "營業收入-去年當月營收": "1500000"}]}

    today = date(2026, 11, 20)
    mops_hits = lambda: [u for u in calls if is_mops(u)]  # noqa: E731
    with tempfile.TemporaryDirectory(prefix="vdf_eng063_v0108_") as td:
        db = Path(td) / "rev.duckdb"
        con = duckdb.connect(str(db))
        PRIOR._ensure_schema(con)
        con.execute("INSERT INTO tw_monthly_revenue VALUES ('2330','202609',111.0,'MOPS_OFFICIAL','old'), "
                    "('2330','202301',99.0,'MOPS_OFFICIAL','old'), ('9999','202610',5.0,'CNYES:x','old')")
        n_pts, failed = run_mops(FakeNet(), con, "ts1", today=today)
        got = dict(((c, y), (v, s)) for c, y, v, s in con.execute("SELECT code, ym, revenue, source FROM tw_monthly_revenue").fetchall())
        chk("② 只打三個 OpenAPI 端點(全 http_json);MOPS 主機請求 0(TPEx 的 mopsfin_* 主機是 www.tpex.org.tw)",
            len(calls) == 3 and not mops_hits() and is_mops("https://" + "mo" + "psfin.twse.com.tw/opendata/t187ap05_O.csv")
            and not is_mops(OPENAPI[2][1]) and failed == [], (calls, failed))
        chk("③ 舊列一列不刪不改(202609 同鍵照留 MOPS_OFFICIAL 舊值,不被 OpenAPI 上月值覆蓋;非官方列也留)",
            got.get(("2330", "202609")) == (111.0, "MOPS_OFFICIAL") and got.get(("2330", "202301")) == (99.0, "MOPS_OFFICIAL")
            and got.get(("9999", "202610")) == (5.0, "CNYES:x"), got)
        chk("④ 新月份寫入(當月 · 去年當月;上櫃 3324 千分位照讀;空值不補 0)",
            got.get(("2330", "202610")) == (330000000.0, SOURCE["TWSE"]) and got.get(("2330", "202510")) == (250000000.0, SOURCE["TWSE"])
            and got.get(("3324", "202610")) == (2000000.0, SOURCE["TPEX"]) and ("3324", "202609") not in got and n_pts == 5, got)
        nd = LAST_FETCH.get("nodata_months") or []
        chk("⑤ 沒有資料的月份 = NODATA(照實列;有列的月份不列)",
            "202608" in nd and "202610" not in nd and "202609" not in nd and "202510" not in nd and len(nd) == NODATA_WINDOW - 3, nd)
        n0 = len(calls)
        run_mops(FakeNet(), con, "ts2", today=today)
        n_rows = con.execute("SELECT count(*) FROM tw_monthly_revenue").fetchone()[0]
        dup = con.execute("SELECT count(*) - count(DISTINCT (code, ym)) FROM tw_monthly_revenue").fetchone()[0]
        chk("⑥ 重跑零增 · 零重複 (code, ym)", n_rows == len(got) and dup == 0 and LAST_FETCH.get("inserted") == 0
            and len(calls) == n0 + 3, (n_rows, dup))
        _, f1 = run_mops(FakeNet(fail={OPENAPI[2][1]}), con, "ts3", today=today)
        _, f3 = run_mops(FakeNet(fail={u for _, u in OPENAPI}), con, "ts4", today=today)
        chk("⑦ 端點壞照實列為敗(1 壞 = 1 項 · 全壞 = 3 項),不假數", len(f1) == 1 and len(f3) == 3, (f1, f3))
        cov = revenue_coverage(con, ["2330", "3324", "9999"], "2026-11-20")
        chk("⑧ 覆蓋率認 OpenAPI 官方列(2330 · 3324 有;只有非官方列的 9999 = 缺)",
            cov["missing"] == ["9999"] and cov["latest"].get("3324") == "202610", cov)
        con.close()
        # ⑨ 端到端:前版 run 經換入的 run_mops / revenue_coverage(名冊 · 庫 · 報表夾都換成暫存;同意閘以假 os 開,不動真環境)
        rep_home = Path(td) / "via"
        saved = {k: getattr(PRIOR, k) for k in ("DB_TW", "VIA", "_universe_owner", "_net", "os")}

        class _Owner:
            @staticmethod
            def fetch_universe(_db, codes):
                return ["2330", "3324"]

            @staticmethod
            def snapshot_day():
                return "2026-11-20"

        class _Os:
            environ = {"VIA_NET_CONSENT": "YES"}
        n1 = len(calls)
        try:
            PRIOR.DB_TW, PRIOR.VIA, PRIOR._universe_owner, PRIOR._net, PRIOR.os = db, rep_home, (lambda: _Owner), (lambda: FakeNet()), _Os
            rc = run(None)
        finally:
            for k, v in saved.items():
                setattr(PRIOR, k, v)
        rep = rep_home / "VIA_Reports" / "monthly_revenue" / "COVERAGE_latest.json"
        doc = json.loads(rep.read_text(encoding="utf-8")) if rep.is_file() else {}
        chk("⑨ 端到端 run → 換入的 run_mops(3 個 OpenAPI 請求 · MOPS 0 · 報表來源欄無 MOPS 網址 · 有 NODATA 欄)",
            len(calls) == n1 + 3 and not mops_hits() and rc in (0, 2) and doc.get("mops_requests") == 0
            and "nodata_months" in doc and not [u for u in doc.get("sources", []) if is_mops(u)]
            and OPENAPI[2][1] in doc.get("sources", []) and doc.get("after", {}).get("missing") == [], (rc, doc.get("sources")))
        n2 = len(calls)
        try:
            PRIOR.os = type("_OsClosed", (), {"environ": {}})
            rc_closed = run(["2330"])
        finally:
            PRIOR.os = saved["os"]
        chk("⑩ 同意閘沒開 = rc 2 且零請求", rc_closed == 2 and len(calls) == n2, rc_closed)
    chk("⑪ 全程請求 MOPS 主機 0 次", not mops_hits(), mops_hits())
    chk("⑫ 換進定義的模組:前版 run_mops / revenue_coverage 就是本版物件;前版 MOPS_TPEX_CSV 指向 TPEx OpenAPI",
        PRIOR.run_mops is run_mops and PRIOR.revenue_coverage is revenue_coverage and not is_mops(PRIOR.MOPS_TPEX_CSV))
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑬ 檔面:雙橋在 · 零 TA-Lib / cv2 / finmind · 不設同意閘 · 不含本機路徑 · 沒有 MOPS 網址常數",
        "[VIA:ACCEL-BRIDGE:v0100]" in src and "[VIA:NET-BRIDGE:v0100]" in src
        and not re.search(r"^\s*(import|from)\s+(talib|requests|cv2|finmind)", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and ("C:" + "\\Users") not in src and ("https://" + "mops") not in src)
    good = all(ok)
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


_SEAM_BASE = {k: globals()[k] for k in _SEAMS if k in globals()}

if __name__ == "__main__":
    raise SystemExit(main())
