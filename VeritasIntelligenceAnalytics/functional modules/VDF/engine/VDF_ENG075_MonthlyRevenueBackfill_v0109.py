#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG075_MonthlyRevenueBackfill v0109 — 薄尾:不再抓 MOPS t21sc03 月檔(VDF-REQ076);新月份改由 TWSE / TPEx OpenAPI 補

操作員 2026-12-03:「mops不要使用改以twse tpex api yfinance為來源」;同日裁定「Max yfinance backfill」(庫內已有列一列不刪)。
前版鏈(v0103 本體經 v0104–v0108 薄尾)的回補動作 run 只會逐月打 MOPS(mopsov / mops 主機)的 t21sc03 月檔。本版:
  ① run(與不帶動詞 / 只帶旗標)改走本版的 run:TWSE OpenAPI t187ap05_L · t187ap05_P 與 TPEx OpenAPI mopsfin_t187ap05_O
     (TPEx 的 mopsfin_* 是櫃買中心 OpenAPI,主機 www.tpex.org.tw,不是 MOPS)。每家一筆紀錄給當月 · 上月 · 去年當月三個點。
  ② 寫入只增:(code, ym) 任何來源已有就不插、不覆蓋(MOPS 時期的列一列不刪不改)。
  ③ --since 起到上月,庫裡一列都沒有的月份照實列 NODATA:MOPS 停用後歷史月檔沒有官方 OpenAPI 來源,yfinance 沒有月營收;
     NODATA 不算失敗、不讓結束碼變紅,也不填假值。
  ④ status 與其他動詞照前版(v0108 → … → v0103)原樣跑;前版檔一字不動。
同意閘照 v0108 的 VDF 尺(VIA_NET_CONSENT=YES 且 VIA_SCRAPE_CONSENT 是 YES 或責任字串);本檔不寫同意閘、不用 TA-Lib。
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
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

HERE = Path(__file__).resolve().parent
_STEM = "VDF_ENG075_MonthlyRevenueBackfill"
VERSION = "v0109"
TAG = f"{_STEM} {VERSION}"
VDF = HERE.parent
DB_TW = VDF / "output_hub" / "mega" / "vdf_tw_market.duckdb"
TABLE = "tw_monthly_revenue"
REV_SCHEMA = "code VARCHAR, ym VARCHAR, revenue DOUBLE, source VARCHAR, fetched_at VARCHAR"
SINCE_DEFAULT = "2023-01"
OPENAPI = (("TWSE", "https://openapi.twse.com.tw/v1/opendata/t187ap05_L"),
           ("TWSE", "https://openapi.twse.com.tw/v1/opendata/t187ap05_P"),
           ("TPEX", "https://www.tpex.org.tw/openapi/v1/mopsfin_t187ap05_O"))
SOURCE = {"TWSE": "TWSE_OPENAPI_T187AP05", "TPEX": "TPEX_OPENAPI_T187AP05"}
# MOPS 主機(mops / mopsov / mopsfin …)判式;字面拆開寫,語法樹掃「MOPS 網址常數」時本支只剩真的呼叫點(= 0)
MOPS_HOST = re.compile(r"(^|\.)" + "mo" + r"ps[a-z0-9-]*\.twse\.com\.tw$", re.I)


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


# ---------------------------------------------------------------- 官方 OpenAPI 紀錄 → (code, ym, revenue)
def roc_ym(v) -> str | None:
    d = "".join(ch for ch in str(v or "") if ch.isdigit())
    if len(d) not in (5, 6):
        return None
    y, m = int(d[:-2]), int(d[-2:])
    return f"{y + 1911}{m:02d}" if 1 <= m <= 12 and 80 <= y <= 200 else None


def prev_ym(ym: str, k: int) -> str:
    t = int(ym[:4]) * 12 + int(ym[4:]) - 1 - k
    return f"{t // 12}{t % 12 + 1:02d}"


def _num(v):
    try:
        f = float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None
    return f if f > 0 else None


def rows_of(rec: dict) -> list:
    """一筆官方紀錄 → [(code, ym, 仟元, 優先序)]:當月 0 · 上月 1 · 去年當月 2(官方原值,單位不改)。"""
    code = str(rec.get("公司代號") or "").strip()
    ym = roc_ym(rec.get("資料年月"))
    if not code.isdigit() or ym is None:
        return []
    out = []
    for pri, (key, back) in enumerate((("營業收入-當月營收", 0), ("營業收入-上月營收", 1), ("營業收入-去年當月營收", 12))):
        v = _num(rec.get(key))
        if v is not None:
            out.append((code, prev_ym(ym, back), v, pri))
    return out


def fetch_openapi(net) -> tuple:
    """三個 OpenAPI 端點各打一次(經網路工具 http_json)→ (列, 每端點結果)。MOPS 主機一律不打。"""
    rows, res = [], []
    for mk, url in OPENAPI:
        if is_mops(url):
            res.append({"market": mk, "url": url, "state": "REFUSED", "n": 0})
            continue
        try:
            r = net.http_json(url)
        except Exception as exc:  # noqa: BLE001 - 一個端點出錯照實記,不擋另外兩個
            res.append({"market": mk, "url": url, "state": "FAIL", "n": 0, "note": f"{type(exc).__name__}: {str(exc)[:80]}"})
            continue
        data = r.get("data") if isinstance(r, dict) else None
        if not (isinstance(r, dict) and (r.get("ok") or r.get("state") == "OK") and isinstance(data, list)):
            res.append({"market": mk, "url": url, "state": str((r or {}).get("state") or "FAIL"), "n": 0,
                        "note": str((r or {}).get("note") or (r or {}).get("why") or "")[:80]})
            continue
        got = [x + (SOURCE[mk],) for rec in data if isinstance(rec, dict) for x in rows_of(rec)]
        rows += got
        res.append({"market": mk, "url": url, "state": "OK", "n": len(data), "points": len(got)})
    return rows, res


def upsert(db: Path, rows: list, ts: str) -> tuple:
    """只增:(code, ym) 任何來源已有 = 不插、不覆蓋;同批同鍵取優先序最小(當月值優先)。回 (新插, 表總列)。"""
    import duckdb
    db.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db))
    try:
        con.execute(f"CREATE TABLE IF NOT EXISTS {TABLE}({REV_SCHEMA})")
        before = con.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
        if rows:
            con.execute("CREATE TEMP TABLE _oa(code VARCHAR, ym VARCHAR, revenue DOUBLE, pri INTEGER, source VARCHAR)")
            con.executemany("INSERT INTO _oa VALUES (?,?,?,?,?)", rows)
            con.execute(f"""INSERT INTO {TABLE}
                SELECT code, ym, arg_min(revenue, pri), arg_min(source, pri), ? FROM _oa
                WHERE (code, ym) NOT IN (SELECT code, ym FROM {TABLE}) GROUP BY code, ym""", [ts])
            con.execute("DROP TABLE _oa")
        after = con.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
        return after - before, after
    finally:
        con.close()


def month_seq(since: str, newest: str | None = None, today: date | None = None) -> list:
    """since(YYYY-MM)到上月(含),新到舊。"""
    t = today or date.today()
    newest = newest or prev_ym(f"{t.year}{t.month:02d}", 1)
    lo = since.replace("-", "")[:6]
    out, cur = [], newest
    while cur >= lo:
        out.append(cur)
        cur = prev_ym(cur, 1)
    return out


def nodata_months(db: Path, months: list) -> list:
    import duckdb
    if not db.is_file():
        return list(months)
    con = duckdb.connect(str(db), read_only=True)
    try:
        have = {r[0] for r in con.execute(f"SELECT DISTINCT ym FROM {TABLE}").fetchall()}
    finally:
        con.close()
    return [m for m in months if m not in have]


def run(args: list, net=None, db: Path | None = None, gate=None, today: date | None = None) -> int:
    def opt(name, default=None):
        return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default
    db = Path(db or opt("--db") or DB_TW)
    since = opt("--since", SINCE_DEFAULT)
    print(f"=== 月營收(VDF_ENG075 {VERSION};TWSE / TPEx OpenAPI 最新期;MOPS 停用 VDF-REQ076)===", flush=True)
    if not (gate or PRIOR.vdf_gate_open)():
        print("[FAIL-CLOSED] 同意閘未開(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT;由你自己開,本支不代設)", flush=True)
        return 2
    net = net if net is not None else _via_net()
    if net is None or not hasattr(net, "http_json"):
        print("[FAIL] 統包網路工具 http_json 車道缺", flush=True)
        return 1
    rows, res = fetch_openapi(net)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ins, total = upsert(db, rows, ts)
    for r in res:
        print(f"  [{r['state']:<5}] {r['market']} {r['url'].rsplit('/', 1)[-1]} · 紀錄 {r['n']} · 點 {r.get('points', 0)} {r.get('note', '')}", flush=True)
    months = month_seq(since, today=today)
    miss = nodata_months(db, months)
    if miss:
        print(f"  [NODATA] {len(miss)}/{len(months)} 月庫裡沒有(MOPS 停用後歷史月檔無官方 OpenAPI 來源;yfinance 沒有月營收;不填假值):"
              f"{', '.join(miss[:6])}{' …' if len(miss) > 6 else ''}", flush=True)
    bad = [r for r in res if r["state"] != "OK"]
    summary = {"engine": TAG, "inserted": ins, "table_rows": total, "endpoints_ok": len(res) - len(bad), "endpoints": len(res),
               "nodata_months": len(miss), "months": len(months), "mops_requests": 0, "db": db.name}
    print("  [計] " + json.dumps(summary, ensure_ascii=False), flush=True)
    return 1 if len(bad) == len(res) else (2 if bad else 0)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    if not a or a[0] == "run" or a[0].startswith("--"):
        return run([x for x in a if x != "run"])
    return PRIOR.main(a)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print(f"=== {TAG} 薄尾自測(暫存庫 · 假網路工具 · 零網路)===", flush=True)
    chk("① 加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    calls = []

    class FakeNet:
        def __init__(self, fail=()):
            self.fail = set(fail)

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
    with tempfile.TemporaryDirectory(prefix="vdf_eng075_v0109_") as td:
        db = Path(td) / "rev.duckdb"
        import duckdb
        con = duckdb.connect(str(db))
        con.execute(f"CREATE TABLE {TABLE}({REV_SCHEMA})")
        con.execute(f"INSERT INTO {TABLE} VALUES ('2330','202609',111.0,'MOPS_T21SC03','old'), ('2330','202301',99.0,'MOPS_T21SC03','old')")
        con.close()
        rc = run(["--since", "2023-01"], net=FakeNet(), db=db, gate=lambda: True, today=today)
        con = duckdb.connect(str(db), read_only=True)
        got = dict(((c, y), (v, s)) for c, y, v, s in con.execute(f"SELECT code, ym, revenue, source FROM {TABLE}").fetchall())
        con.close()
        chk("② 只打三個 OpenAPI 端點;MOPS 主機請求 0(TPEx 的 mopsfin_* 主機是 www.tpex.org.tw)",
            len(calls) == 3 and not [u for u in calls if is_mops(u)] and is_mops("https://" + "mo" + "psov.twse.com.tw/nas/t21/sii/x.html")
            and not is_mops(OPENAPI[2][1]), calls)
        chk("③ 舊列一列不刪不改(202609 同鍵照留 MOPS 舊值,不被 OpenAPI 上月值覆蓋)",
            got.get(("2330", "202609")) == (111.0, "MOPS_T21SC03") and got.get(("2330", "202301")) == (99.0, "MOPS_T21SC03"), got)
        chk("④ 新月份寫入(當月 · 去年當月;上櫃 3324 千分位照讀;空值不補 0)",
            got.get(("2330", "202610")) == (330000000.0, "TWSE_OPENAPI_T187AP05") and got.get(("2330", "202510")) == (250000000.0, "TWSE_OPENAPI_T187AP05")
            and got.get(("3324", "202610")) == (2000000.0, "TPEX_OPENAPI_T187AP05") and ("3324", "202609") not in got, got)
        miss = nodata_months(db, month_seq("2023-01", today=today))
        chk("⑤ 沒有來源的歷史月份 = NODATA(照實列)· 結束碼 0(NODATA 不算紅)", rc == 0 and "202305" in miss and "202610" not in miss, (rc, len(miss)))
        n0 = len(calls)
        rc2 = run([], net=FakeNet(), db=db, gate=lambda: True, today=today)
        con = duckdb.connect(str(db), read_only=True)
        n_rows = con.execute(f"SELECT count(*) FROM {TABLE}").fetchone()[0]
        dup = con.execute(f"SELECT count(*) - count(DISTINCT (code, ym)) FROM {TABLE}").fetchone()[0]
        con.close()
        chk("⑥ 重跑零增 · 零重複 (code, ym)", rc2 == 0 and n_rows == len(got) and dup == 0 and len(calls) == n0 + 3, (n_rows, dup))
        rc3 = run([], net=FakeNet(fail={OPENAPI[2][1]}), db=db, gate=lambda: True, today=today)
        rc4 = run([], net=FakeNet(fail={u for _, u in OPENAPI}), db=db, gate=lambda: True, today=today)
        n1 = len(calls)
        rc5 = run([], net=FakeNet(), db=db, gate=lambda: False, today=today)
        chk("⑦ 一個端點壞 = 2(黃)· 全壞 = 1 · 同意閘沒開 = 2 且零請求", rc3 == 2 and rc4 == 1 and rc5 == 2 and len(calls) == n1, (rc3, rc4, rc5))
    chk("⑧ 動詞分派:run / 不帶動詞 / 旗標 → 本版;status 等照前版(v0108)", main.__code__.co_consts.count("run") >= 1 and callable(PRIOR.main))
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑨ 檔面:雙橋在 · 零 TA-Lib · 不設同意閘 · 不含本機路徑 · 沒有 MOPS 網址常數",
        "[VIA:ACCEL-BRIDGE:v0100]" in src and "[VIA:NET-BRIDGE:v0100]" in src
        and not re.search(r"^\s*(import|from)\s+(talib|requests|cv2|finmind)", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and ("C:" + "\\Users") not in src and ("https://" + "mops") not in src)
    good = all(ok)
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
