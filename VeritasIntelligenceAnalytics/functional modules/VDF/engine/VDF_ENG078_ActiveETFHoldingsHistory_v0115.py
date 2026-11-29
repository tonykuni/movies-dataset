#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG078_ActiveETFHoldingsHistory v0115 — 薄尾:發行商歷史 PCF 車道的「擴充寫法」(前版一字不動)

操作員 2026-11-29 令「All active Taiwan stock ETF portfolio, holding from IPO till now build up this state base」
「合併後做 ETF 持股歷史」(VDF-REQ066)。本家族的回補(backfill · 自 IPO 逐日)早就在,缺的是 15 家投信的
**有日期**持股來源;2026-11-29 研究逐家實打過去日期(公開頁、不登入),多數投信的回應長相前版的 fetch_lane 讀不了:
欄位是表頭 + 列陣列、日期是 YYYY/MM/DD 或民國年、回應包在 JSON 字串裡、要先拿匿名 token、回來的是前一個交易日。

本版只做一件事:車道冊裡**帶擴充欄位**的車道改走本版的 fetch_lane_ext;沒帶的(MONEYDJ · 群益)照前版原樣。
  擴充欄位(全部選填):
    id_map           代號 → 投信基金編號(靜態對照;不必有 id_api)
    token_api        {url, method, body, pick}:先取匿名 token,之後模板可用 {token}
    headers          這條車道固定要帶的標頭(仍走統包網路工具 post_json / curl_json;雙閘在工具裡)
    json_string_keys 這些鍵的值是 JSON 字串(ASP.NET WebMethod 的 {"d": "..."}),先解開
    table            {match_key, match_value, rows_key, cols_key, col_name}:從多張表挑股票那張;列是陣列時用表頭配欄名
    fields           {code, name, shares, weight}:這家的欄名 → 標準欄名
    row_match        {欄: 值}:只留這些列(例:第一金 group=1 是股票)
    date_relation    same(回來的日期 = 要的那天,預設)| prev_trading_day(回來的是前一個交易日 = 那天公告的 PCF 籃)
    date_semantics   PCF_ANNOUNCE | HOLDINGS_ASOF(只記錄,寫進備註)
    probe_ticker     探測用的代號(這家真的有發的那一檔)
  模板新增:{date_slash} YYYY/MM/DD · {roc_date} 民國 yyy/mm/dd · {mdy} MM/DD/YYYY · {token}
  安全閘(比前版嚴):擴充車道一律要有 date_path;沒有就拒寫(避免今日持股冒充過去某日)。
探測(probe):每條車道用自己的 probe_ticker;沒給日期 = 今天之前最近的一個平日。只升「通過」的;其餘照前版。
車道種子(SEEDS):研究找到的 4 條 JSON 車道(野村 · 中信 · 第一金 · 聯博)帶 url;其餘 11 家只記 endpoint_found 與 needs
(cookie jar · XSRF · ASP.NET 表單 · HTML · Excel · 403),沒有 url 就不打。本版載入時併進本體的 DEFAULT_LANES,
本體的 sync_lanes 照舊加法式併入磁碟車道冊(probe / backfill 會先併;已有的 id 只補缺的鍵,狀態不動)。
本檔自己不連網;連網的是本體經統包網路工具(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT 由操作員在主機開,AI 不代設)。
用法同前版:python VDF_ENG078_ActiveETFHoldingsHistory_v0115.py daily|backfill|discover|probe|status|--selftest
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
import json
import re
import runpy
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
_STEM = "VDF_ENG078_ActiveETFHoldingsHistory"
VERSION = "v0115"
TAG = f"{_STEM} {VERSION}"
EXT_KEYS = ("id_map", "token_api", "headers", "json_string_keys", "table", "fields", "row_match", "date_relation")
STD = {"code": "股票代號", "name": "股票名稱", "shares": "股數", "weight": "權重"}
NOT_MINE = "該投信不發此檔"


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)


# ---------------------------------------------------------------- 純函式(不碰網路、不碰檔)
def is_ext(lane: dict) -> bool:
    return any(k in lane for k in EXT_KEYS)


def date_forms(day: str) -> dict:
    """ISO 日 → 各家寫法。空日 = 全空(前版群益 date=null 表示最新,本版擴充車道一律要日期)。"""
    if not day:
        return {"date": "", "ymd": "", "date_slash": "", "roc_date": "", "mdy": ""}
    y, m, d = day.split("-")
    return {"date": day, "ymd": y + m + d, "date_slash": f"{y}/{m}/{d}",
            "roc_date": f"{int(y) - 1911:03d}/{m}/{d}", "mdy": f"{m}/{d}/{y}"}


def iso_any(v) -> str:
    """YYYY-MM-DD · YYYY/MM/DD · YYYYMMDD · 2026-09-15T00:00:00 · MM/DD/YYYY · 民國 yyy/mm/dd → ISO;認不出 = ''。"""
    t = str(v or "").strip()
    m = re.match(r"^(\d{4})[-/](\d{1,2})[-/](\d{1,2})", t)
    if m:
        return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = re.match(r"^(\d{4})(\d{2})(\d{2})$", t)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})$", t)
    if m:
        return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    m = re.match(r"^(\d{2,3})/(\d{1,2})/(\d{1,2})$", t)
    if m:
        return f"{int(m.group(1)) + 1911}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return ""


def fill(tpl, kw: dict, url: bool = False):
    """遞迴模板代換;url=True 時值做 URL 編碼(token 可能帶 + / =)。"""
    if isinstance(tpl, dict):
        return {k: fill(v, kw, url) for k, v in tpl.items()}
    if isinstance(tpl, list):
        return [fill(v, kw, url) for v in tpl]
    if isinstance(tpl, str):
        out = tpl
        for k, v in kw.items():
            out = out.replace("{" + k + "}", quote(str(v), safe="") if url else str(v))
        return out
    return tpl


def dig(obj, path: str):
    cur = obj
    for seg in [x for x in str(path or "").split(".") if x]:
        if isinstance(cur, dict) and seg in cur:
            cur = cur[seg]
        elif isinstance(cur, list) and seg.isdigit() and int(seg) < len(cur):
            cur = cur[int(seg)]
        else:
            return None
    return cur


def unwrap_strings(payload, keys):
    """ASP.NET {"d": "<json>"}:把點名的鍵從 JSON 字串解成物件;解不開照原樣。"""
    if not keys or not isinstance(payload, dict):
        return payload
    out = dict(payload)
    for k in keys:
        v = out.get(k)
        if isinstance(v, str) and v.strip()[:1] in "[{":
            try:
                out[k] = json.loads(v)
            except ValueError:
                pass
    return out


def pick_table(picked, spec: dict):
    """多張表裡挑一張(match_key 的值含 match_value);列是陣列就用表頭的欄名配成 dict。"""
    if not spec:
        return picked
    tables = picked if isinstance(picked, list) else [picked]
    mk, mv = spec.get("match_key", ""), str(spec.get("match_value", ""))
    hit = next((t for t in tables if isinstance(t, dict) and (not mk or mv in str(t.get(mk, "")))), None)
    if hit is None:
        return None
    rows = hit.get(spec.get("rows_key", "Rows")) or []
    cols = hit.get(spec.get("cols_key", "Columns")) if spec.get("cols_key", "Columns") else None
    if rows and isinstance(rows[0], list) and isinstance(cols, list):
        names = [str(c.get(spec.get("col_name", "Name"), "")) if isinstance(c, dict) else str(c) for c in cols]
        return [dict(zip(names, r)) for r in rows if isinstance(r, list)]
    return rows


def normalize_rows(rows, fields: dict | None, row_match: dict | None):
    """這家的欄名 → 標準欄名(股票代號 · 股票名稱 · 股數 · 權重);row_match 只留指定列。"""
    if not isinstance(rows, list):
        return rows
    out = []
    for r in rows:
        if not isinstance(r, dict):
            continue
        if row_match and any(str(r.get(k)) != str(v) for k, v in row_match.items()):
            continue
        if fields:
            r = {STD[k]: r.get(src) for k, src in fields.items() if k in STD}
        out.append(r)
    return out


def prev_trading_day(day: str, cal: list) -> str:
    """cal = 交易日清單(ISO,升冪)。day 之前最近的一個交易日;cal 不夠就退回平日(標記由呼端寫)。"""
    earlier = [d for d in cal if d < day]
    if earlier:
        return earlier[-1]
    d = date.fromisoformat(day) - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d.isoformat()


def last_weekday_before(today: date | None = None) -> str:
    d = (today or date.today()) - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d.isoformat()


# ---------------------------------------------------------------- 研究找到的車道種子(2026-11-29;公開頁、不登入、逐家打過過去日期)
# 車道冊是執行期會被 --apply 改寫的檔(工作站那份與倉內分岔),所以新車道照本家族慣例放在程式碼裡,
# 由本體的 sync_lanes 加法式併入(probe / backfill 會先併):已有的 id 只補缺的鍵、狀態不動、不刪任何車道。
# 有 url 的 = 本版讀得了的 JSON 車道(CANDIDATE;主機 probe --apply 通過才升 VERIFIED)。
# 沒有 url、只有 endpoint_found 的 = 找到了但現在的網路工具做不到(要 cookie / XSRF / ASP.NET 表單 / Excel),只記不打。
_SRC = "研究 2026-11-29(公開頁、不登入、以 2026-09-15 等過去日期實打)"
SEEDS = [
    {"id": "ISSUER_ARCHIVE:野村投信", "kind": "DATED", "state": "CANDIDATE", "method": "POST",
     "url": "https://www.nomurafunds.com.tw/API/ETFAPI/api/Fund/GetFundTradeInfo",
     "body": {"FundNo": "{code}", "Date": "{date_slash}"}, "pick": "Entries.Stocks",
     "fields": {"code": "CStockCode", "name": "CStockName", "shares": "CQuantity", "weight": "CWeightsPct"},
     "date_path": "Entries.CPcfdate", "date_relation": "same", "date_semantics": "PCF_ANNOUNCE", "by_code": True,
     "probe_ticker": "00980A", "codes": ["00980A", "00985A", "00999A"],
     "history_note": "GetFundTradeInfoDate 的 AllDate 自 2025/05/05(上市日)起", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:中國信託投信", "kind": "DATED", "state": "CANDIDATE", "method": "POST",
     "url": "https://www.ctbcinvestments.com.tw/API/etf/Buyback?token={token}",
     "body": {"token": "{token}", "FID": "{fundid}", "StartDate": "{date_slash}"},
     "token_api": {"url": "https://www.ctbcinvestments.com.tw/API/home/AuthToken?token=www.ctbcinvestments.com",
                   "method": "POST", "body": {"token": "www.ctbcinvestments.com"}, "pick": "Data.token"},
     "headers": {"Referer": "https://www.ctbcinvestments.com/", "Origin": "https://www.ctbcinvestments.com"},
     "id_map": {"00995A": "E0036", "00406A": "E0038"}, "pick": "Data.Detail",
     "table": {"match_key": "Code", "match_value": "STOCK", "rows_key": "Data", "cols_key": ""},
     "fields": {"code": "code_", "name": "name_", "shares": "qty_", "weight": "weights_"},
     "date_path": "Data.Data.0.公告日", "date_relation": "same", "date_semantics": "PCF_ANNOUNCE",
     "probe_ticker": "00995A", "codes": ["00995A", "00406A"], "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:第一金投信", "kind": "DATED", "state": "CANDIDATE", "method": "POST",
     "url": "https://www.fsitc.com.tw/WebAPI.aspx/Get_hd", "body": {"pStrFundID": "{fundid}", "pStrDate": "{date_slash}"},
     "id_map": {"00994A": "182", "00408A": "183"}, "json_string_keys": ["d"], "pick": "d", "row_match": {"group": "1"},
     "fields": {"code": "A", "name": "B", "weight": "C", "shares": "D"},
     "date_path": "d.0.sdate", "date_relation": "prev_trading_day", "date_semantics": "HOLDINGS_ASOF_PREV(= 當日 PCF 籃)",
     "probe_ticker": "00994A", "codes": ["00994A", "00408A"], "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:聯博投信", "kind": "DATED", "state": "CANDIDATE", "method": "GET",
     "url": "https://webapi.alliancebernstein.com/v2/funds/tw/zh-tw/investor/{fundid}/holdings?date={date}",
     "id_map": {"00404A": "TW00000404A5"}, "pick": "domesticHoldings",
     "table": {"match_key": "holdingCategory", "match_value": "equity", "rows_key": "holdings", "cols_key": ""},
     "fields": {"code": "holdingCode", "name": "holding", "shares": "holdingShares", "weight": "holdingPerc"},
     "date_path": "domesticHoldings.0.asOfDate", "date_relation": "same", "date_semantics": "HOLDINGS_ASOF",
     "probe_ticker": "00404A", "codes": ["00404A"], "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:統一投信", "needs": ["cookie_jar"], "codes": ["00981A", "00403A"],
     "endpoint_found": "POST https://www.ezmoney.com.tw/ETF/Transaction/GetPCF {fundCode:49YTW|63YTW, date:民國 yyy/mm/dd, specificDate:true};"
                       "站台以 cookie 轉址,要 cookie jar(現在的網路工具沒有)· 日期挑選器可回 3 年", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:國泰投信", "needs": ["date_echo"], "codes": ["00400A"],
     "endpoint_found": "GET https://cwapi.cathaysite.com.tw/api/BuySale/GetStocksList?FundCode=EA&SearchDate=YYYY-MM-DD"
                       "(持股 GetETFDetailStockList 同參數)· 回應沒有日期欄,本版安全閘不收", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:富邦投信", "needs": ["aspnet_viewstate", "html"], "codes": ["00405A"],
     "endpoint_found": "https://websys.fsit.com.tw/FubonETF/Trade/Assets.aspx?stkId=00405A(Pcf.aspx)· ASP.NET 表單 sDate=yyyy/mm/dd",
     "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:安聯投信", "needs": ["xsrf_cookie"], "codes": ["00984A", "00993A"],
     "endpoint_found": "POST https://etf.allianzgi.com.tw/webapi/api/Fund/GetFundTradeInfo {FundNo:E0001|E0002, Date:YYYY-MM-DD};"
                       "要先 GET AntiForgery/GetAntiForgeryToken 拿 cookie 再帶 X-XSRF-TOKEN", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:摩根投信", "needs": ["xlsx", "window_22d"], "codes": ["00401A"],
     "endpoint_found": "GET https://am.jpmorgan.com/FundsMarketingHandler/excel?type=holding_pcf&cusip=TW00000401A1&country=tw&role=twetf&locale=zh-TW&date=YYYY-MM-DD"
                       "(.xlsx;只留約 22 個交易日,較早的回 403)", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:凱基投信", "needs": ["form_post_html"], "codes": ["00407A"],
     "endpoint_found": "POST https://www.kgifund.com.tw/Fund/RedemptionVC 表單 fundID=J024&queryDate=YYYY/MM/DD(回 HTML)", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:永豐投信", "needs": ["form_post_html"], "codes": ["00410A"],
     "endpoint_found": "POST https://sitc.sinopac.com/SinopacEtfs/Etfs/Pcf/00410A 表單 fundId=00410A&hDate=YYYY-MM-DD(回 HTML)", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:復華投信", "needs": ["shape_unverified"], "codes": ["00991A"],
     "endpoint_found": "GET https://www.fhtrust.com.tw/api/assets?fundID=ETF23&qDate=YYYY/MM/DD(全持股;回應欄位還沒對過)", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:台新投信", "needs": ["form_post_html"], "codes": ["00987A"],
     "endpoint_found": "POST https://www.tsit.com.tw/ETF/Home/Pcf 表單 ETF_ID=00987A&DATA_DATE=…&PUB_DATE=…&FUND_TYPE=ALL(回 HTML)", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:兆豐投信", "needs": ["blocked_403"], "codes": ["00996A"],
     "endpoint_found": "www.megafunds.com.tw 回 HTTP 403(Akamai);TWSE 00996A 頁也沒有 PCF 連結", "source_note": _SRC},
    {"id": "ISSUER_ARCHIVE:元大投信", "needs": ["not_applicable"],
     "endpoint_found": "元大沒有主動式台股 ETF(00990A 是全球 AI,追 Nasdaq-100);不在範圍", "source_note": _SRC},
]


SEED_BY_ID = {s_["id"]: s_ for s_ in SEEDS}


def seeds_idempotent() -> bool:
    """本體 sync_lanes 以「cur 沒有或為空」判缺鍵:種子任何鍵是空值(空串 / 空清單 / None)就會每跑一次補一次。"""
    return all(v not in ("", None, [], {}) for s_ in SEEDS for v in s_.values())


def merge_seeds(M) -> int:
    """把 SEEDS 併進本體的 DEFAULT_LANES(同 id 以本版種子的鍵補上,不刪本體原有的鍵)。回併了幾條。"""
    lanes = M.DEFAULT_LANES.setdefault("lanes", [])
    have = {l.get("id"): l for l in lanes}
    n = 0
    for seed in SEEDS:
        cur = have.get(seed["id"])
        if cur is None:
            lanes.append(json.loads(json.dumps(seed)))
        else:
            for k, v in seed.items():
                if k not in ("id",) and (k not in cur or not cur.get(k) or k in ("state",) and cur.get(k) == "PENDING_SOURCE" and seed.get("url")):
                    cur[k] = json.loads(json.dumps(v))
        n += 1
    return n


# ---------------------------------------------------------------- 換上本體的兩支(+ 併種子)
def make_fetch_lane(M):
    orig = M.fetch_lane

    def _call(net, url, method, body, headers, start):
        if headers:
            hdr = dict(getattr(M, "BROWSER_HEADERS", {}) or {})
            hdr.update(headers)
            try:
                if method == "POST":
                    r = net.post_json(url, body, headers=hdr)
                else:
                    r = net.curl_json(url, headers=hdr) if hasattr(net, "curl_json") else None
            except Exception as exc:  # noqa: BLE001
                return None, "", f"取用例外 {type(exc).__name__}"
            if isinstance(r, dict) and r.get("state") == "OK":
                return r.get("data"), ("post_json+車道標頭" if method == "POST" else "curl_json+車道標頭"), ""
            return None, "", f"{str((r or {}).get('state', '?'))}:{str((r or {}).get('note', ''))[:60]}"
        payload, mode, note = M.fetch_escalating(url, net, start, method=method, body=body)
        return payload, mode, note

    def fetch_lane(lane: dict, ticker: str, day: str, net, apply: bool = False):
        if not is_ext(lane):
            return orig(lane, ticker, day, net, apply=apply)
        if not lane.get("date_path"):
            return [], "", "擴充車道沒有 date_path:不能確認回來的是哪一天,拒寫(本版安全閘)"
        if not day:
            return [], "", "擴充車道一律要指定日期"
        method = str(lane.get("method", "GET")).upper()
        start = str(lane.get("fetch", "http"))
        kw = {**date_forms(day), "yf": ticker, "code": ticker, "fundid": "", "token": ""}
        idnote = ""
        tpl_text = json.dumps([lane.get("url", ""), lane.get("body")], ensure_ascii=False)
        if "{fundid}" in tpl_text:
            # 本體 sync_lanes 把 id_map 當執行期鍵、不併進磁碟車道冊 → 冊上沒有時用本版種子帶的對照(隨程式碼走)
            seed_map = (SEED_BY_ID.get(lane.get("id")) or {}).get("id_map") or {}
            fid = str((lane.get("id_map") or {}).get(ticker, "") or seed_map.get(ticker, "") or "")
            if not fid and lane.get("id_api"):
                fid, idnote = M.resolve_fund_id(lane, ticker, net, apply=apply)
            if not fid:
                return [], "", idnote or f"id_map 沒有 {ticker}({NOT_MINE})"
            kw["fundid"] = fid
            idnote = idnote or "id_map"
        if lane.get("token_api"):
            ta = lane["token_api"]
            tm = str(ta.get("method", "POST")).upper()
            tp, _m, tnote = _call(net, ta.get("url", ""), tm, ta.get("body") if tm == "POST" else None,
                                  lane.get("headers"), start)
            tok = dig(tp, ta.get("pick", "")) if tp is not None else None
            if not tok:
                return [], "", f"token 取不到:{tnote or ta.get('pick', '')}"
            kw["token"] = str(tok)
        url = fill(lane.get("url", ""), kw, url=True)
        body = fill(lane.get("body"), kw) if method == "POST" else None
        payload, mode, note = _call(net, url, method, body, lane.get("headers"), start)
        if payload is None:
            return [], "", (idnote + " · " if idnote else "") + note
        if isinstance(payload, (bytes, bytearray)):
            payload = payload.decode("utf-8", "replace")
        payload = unwrap_strings(payload, lane.get("json_string_keys"))
        picked = dig(payload, lane["pick"]) if lane.get("pick") else payload
        if picked is None:
            return [], mode, f"該日無資料或 pick 路徑無值({lane.get('pick')};非交易日=正常)"
        picked = pick_table(picked, lane.get("table") or {})
        if picked is None:
            return [], mode, "找不到股票那張表(table.match 不符)"
        picked = normalize_rows(picked, lane.get("fields"), lane.get("row_match"))
        rows = M.parse_holdings(picked, ticker, by_id=bool(kw["fundid"]) or bool(lane.get("by_code")))
        if not rows:
            return [], mode, f"零可解析持股列(取用 OK via {mode})"
        got = iso_any(dig(payload, lane["date_path"]))
        if not got:
            return [], mode, f"回傳無可辨日期({lane['date_path']}) 拒寫"
        rel = str(lane.get("date_relation", "same"))
        if rel == "prev_trading_day":
            try:
                cal = M.trading_days((date.fromisoformat(day) - timedelta(days=15)).isoformat(), day)
            except Exception:  # noqa: BLE001
                cal = []
            want = prev_trading_day(day, cal)
        else:
            want = day
        if got != want:
            return [], mode, f"日期不符:要 {day}({rel} → {want})回 {got}(拒寫,避免別天持股冒充)"
        return rows, mode, f"{len(rows)} 列 via {mode} · {idnote or '代號直用'} · 日期 {got}({rel})"

    fetch_lane.__doc__ = "v0115:擴充車道走本版;其餘照前版 fetch_lane。"
    return fetch_lane


def make_probe_lanes(M):
    PROMOTED = "probe 驗過"

    def probe_lanes(ticker: str = "", day: str = "", net=None, apply: bool = False, do_print: bool = True) -> dict:
        """前版判準照舊;差別:每條車道用自己的 probe_ticker、沒給日期用今天之前最近的平日。"""
        lanes = M.load_lanes()
        if net is None:
            if do_print:
                print("[探測] 網路工具缺席或雙閘未開=誠實停")
            return {"state": "NO_NET", "rows": []}
        us = M.universe()
        default_tk = us[0]["ticker"] if us else ""
        d = day or last_weekday_before()
        out, passed, demoted = [], 0, 0
        for l in lanes.get("lanes", []):
            if not l.get("url"):
                continue
            recheck = l.get("state") == "VERIFIED" and PROMOTED in str(l.get("note", ""))
            if l.get("state") == "VERIFIED" and not recheck:
                continue
            # 同前版:有 url 的非 VERIFIED 都探(sync 把種子的 url 補進 PENDING_SOURCE 那條,狀態不動,所以 PENDING 也要探);
            # 只記 endpoint_found、沒有 url 的不會走到這裡(上面已跳過)
            tk = ticker or str(l.get("probe_ticker") or default_tk)
            why, n, won = "", 0, ""
            try:
                rows, won, note = M.fetch_lane(l, tk, d, net, apply=apply)
                n = len(rows)
                why = note if not rows else note
            except Exception as exc:  # noqa: BLE001
                why = f"取用失敗 {type(exc).__name__}"
            not_mine = NOT_MINE in (why or "") and not n
            ok = M.MIN_HOLD_ROWS <= n <= M.MAX_HOLD_ROWS
            passed += 1 if ok else 0
            out.append({"id": l["id"], "ticker": tk, "rows": n, "pass": ok, "why": why, "recheck": recheck,
                        "mode": won, "not_mine": not_mine})
            if do_print:
                tag = "PASS" if ok else ("N/A" if not_mine else ("DEMOTE" if recheck else "FAIL"))
                print(f"  [{tag}] {l['id'][:40]:<40} {tk:<7} 列 {n:>4}  {why}")
            if apply and not not_mine:
                if ok and not recheck:
                    l["state"] = "VERIFIED"
                    l["fetch"] = l.get("fetch") or "http"
                    l["note"] = (str(l.get("note", "")) + f" · {PROMOTED}({tk} {d} {n} 列 via {won})").strip(" ·")
                elif not ok and recheck:
                    l["state"] = "CANDIDATE"
                    l["note"] = (str(l.get("note", "")).replace(PROMOTED, "曾升已撤") + f" · 重驗不過({why or '零列'})").strip(" ·")
                    demoted += 1
        if apply:
            M.LANES_JSON.write_text(json.dumps(lanes, ensure_ascii=False, indent=1), encoding="utf-8")
        if do_print:
            print(f"[探測] {len(out)} 條 · PASS {passed} · 撤銷 {demoted} · 日期 {d} · "
                  f"{'已寫回車道冊(只升通過者)' if apply else 'dry-run(加 --apply 才寫)'}")
        return {"state": "OK", "date": d, "rows": out, "passed": passed, "demoted": demoted}

    return probe_lanes


def is_body(module) -> bool:
    """本體 = 自己的命名空間(vars,不走 PEP 562 轉接)裡就定義了 fetch_lane · probe_lanes · load_lanes,而且有 LANES_JSON。
    薄尾(v0111–v0114)經 __getattr__ 轉接的不算,換它們不會改到本體內部的呼叫。"""
    ns = vars(module)
    fns = [ns.get(n) for n in ("fetch_lane", "probe_lanes", "load_lanes")]
    return "LANES_JSON" in ns and all(callable(f) and getattr(f, "__module__", None) == module.__name__ for f in fns)


def patch(module):
    if vars(module).get("_V0115_PATCHED", False) or not is_body(module):
        return False
    module.fetch_lane = make_fetch_lane(module)
    module.probe_lanes = make_probe_lanes(module)
    if isinstance(vars(module).get("DEFAULT_LANES"), dict):
        merge_seeds(module)
    module._V0115_PATCHED = True
    return True


class _Hook:
    """只在 with 區塊裡攔 spec_from_file_location:本家族的檔載入後,若是本體就換上兩支;離開一定還原。"""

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


# ---------------------------------------------------------------- 自測(零網路;假站在本檔內造)
def _stock_rows(n=8, start=2330):
    return [(str(start + i), f"股{i}", 1000 * (i + 1), round(10.0 / n, 2)) for i in range(n)]


class _FakeNet:
    """假統包網路工具:依 URL 回各家長相;記錄收到的 url / body / headers。"""

    def __init__(self, pages):
        self.pages, self.calls = pages, []

    def _hit(self, url, body=None, headers=None):
        self.calls.append({"url": url, "body": body, "headers": headers})
        for k, fn in self.pages.items():
            if k in url:
                return {"state": "OK", "data": fn(url, body)}
        return {"state": "FAIL", "note": "404"}

    def post_json(self, url, payload=None, headers=None, timeout=30):
        return self._hit(url, payload, headers)

    def http_json(self, url, timeout=30):
        return self._hit(url)

    def http_text(self, url, timeout=30):
        return {"state": "FAIL", "note": "no text"}

    def curl_json(self, url, headers=None, timeout=30):
        return self._hit(url, None, headers)


def _load_body_for_test():
    """由新往舊載本家族的檔(都經 _Hook),第一支「本體」(自己定義 fetch_lane 與 probe_lanes)就停。"""
    fam = sorted((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum, reverse=True)
    with _Hook() as h:
        for p in fam:
            name = "etfhist_%s_for_v0115_test" % p.stem[-5:]
            spec = importlib.util.spec_from_file_location(name, p)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[name] = mod
            try:
                spec.loader.exec_module(mod)
            except SystemExit:
                continue
            if vars(mod).get("_V0115_PATCHED", False):
                return mod, h.patched
    return None, h.patched


def selftest() -> int:
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note else ""))

    print("=== %s 薄尾自測(擴充車道;零網路,假站)===" % TAG)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    f = date_forms("2026-09-15")
    chk("② 日期寫法:YYYY/MM/DD · 民國 115/09/15 · 09/15/2026 · 20260915",
        f["date_slash"] == "2026/09/15" and f["roc_date"] == "115/09/15" and f["mdy"] == "09/15/2026" and f["ymd"] == "20260915", f)
    chk("③ 各家日期讀回 ISO(含 T 時間 · MM/DD/YYYY · 民國)",
        [iso_any(x) for x in ("2026/09/15", "2026-09-15T00:00:00", "09/15/2026", "115/09/15", "20260915", "?")]
        == ["2026-09-15"] * 5 + [""])
    chk("④ 前一個交易日:跳過週末與不在交易日曆的日子",
        prev_trading_day("2026-09-15", ["2026-09-10", "2026-09-11", "2026-09-14"]) == "2026-09-14"
        and prev_trading_day("2026-09-14", []) == "2026-09-11")
    M, patched = _load_body_for_test()
    chk("⑤ 本體載入後換上本版 fetch_lane / probe_lanes(前版檔一字不動;只換真的本體,不換轉接的薄尾)",
        M is not None and vars(M).get("_V0115_PATCHED", False) and "LANES_JSON" in vars(M) and patched == [Path(M.__file__).name]
        and vars(M)["fetch_lane"].__module__ == __name__ and vars(M)["probe_lanes"].__module__ == __name__, patched)
    if M is None:
        print("[計] %s 本版 %d/%d · FAIL" % (TAG, sum(ok), len(ok)))
        return 1
    day = "2026-09-15"
    rows = _stock_rows()
    pages = {
        "nomura/GetFundTradeInfo": lambda u, b: {"Entries": {"CPcfdate": b["Date"].replace("/", "-") + "T00:00:00",
                                                             "Stocks": [{"CStockCode": c, "CStockName": n, "CQuantity": s, "CWeightsPct": w} for c, n, s, w in rows]}},
        "ctbc/AuthToken": lambda u, b: {"Data": {"token": "tok+/="}},
        "ctbc/Buyback": lambda u, b: ({"Data": {"Data": [{"公告日": b["StartDate"]}],
                                                "Detail": [{"Code": "CASH", "Data": []},
                                                           {"Code": "STOCK", "Data": [{"code_": c, "name_": n, "qty_": s, "weights_": w} for c, n, s, w in rows]}]}}
                                      if b.get("token") == "tok+/=" and "token=tok%2B%2F%3D" in u else {"ResultCode": 401}),
        "fsitc/Get_hd": lambda u, b: {"d": json.dumps([{"fundid": b["pStrFundID"], "sdate": "2026-09-14", "group": "1", "A": c, "B": n, "C": str(w), "D": f"{s:,}"} for c, n, s, w in rows]
                                                      + [{"fundid": "182", "sdate": "2026-09-14", "group": "4", "A": "現金", "B": "", "C": "3.1", "D": ""}], ensure_ascii=False)},
        "ab/holdings": lambda u, b: {"domesticHoldings": [{"asOfDate": "09/15/2026", "holdingCategory": "holdings-section-equity",
                                                           "holdings": [{"holdingCode": c, "holding": n, "holdingShares": float(s), "holdingPerc": str(w)} for c, n, s, w in rows]}]},
        "tbl/assets": lambda u, b: {"Entries": {"Data": {"FundAsset": {"NavDate": "2026/09/15"},
                                                         "Table": [{"TableTitle": "期貨", "Columns": [], "Rows": []},
                                                                   {"TableTitle": "股票", "Columns": [{"Name": "股票代號"}, {"Name": "股票名稱"}, {"Name": "股數"}, {"Name": "權重(%)"}],
                                                                    "Rows": [[c, n, str(s), str(w)] for c, n, s, w in rows]}]}}},
        "stale/pcf": lambda u, b: {"date": "2026-11-27", "rows": [{"股票代號": c, "股數": s} for c, n, s, w in rows]},
    }
    net = _FakeNet(pages)
    L = {
        "nomura": {"id": "ISSUER_ARCHIVE:野村投信", "kind": "DATED", "state": "CANDIDATE", "method": "POST",
                   "url": "https://x/nomura/GetFundTradeInfo", "body": {"FundNo": "{code}", "Date": "{date_slash}"},
                   "pick": "Entries.Stocks", "fields": {"code": "CStockCode", "name": "CStockName", "shares": "CQuantity", "weight": "CWeightsPct"},
                   "date_path": "Entries.CPcfdate", "by_code": True},
        "ctbc": {"id": "ISSUER_ARCHIVE:中國信託投信", "kind": "DATED", "state": "CANDIDATE", "method": "POST",
                 "url": "https://x/ctbc/Buyback?token={token}", "body": {"token": "{token}", "FID": "{fundid}", "StartDate": "{date_slash}"},
                 "token_api": {"url": "https://x/ctbc/AuthToken?token=seed", "method": "POST", "body": {"token": "seed"}, "pick": "Data.token"},
                 "headers": {"Referer": "https://x/"}, "id_map": {"00995A": "E0036"},
                 "pick": "Data.Detail", "table": {"match_key": "Code", "match_value": "STOCK", "rows_key": "Data", "cols_key": ""},
                 "fields": {"code": "code_", "name": "name_", "shares": "qty_", "weight": "weights_"}, "date_path": "Data.Data.0.公告日"},
        "fsitc": {"id": "ISSUER_ARCHIVE:第一金投信", "kind": "DATED", "state": "CANDIDATE", "method": "POST",
                  "url": "https://x/fsitc/Get_hd", "body": {"pStrFundID": "{fundid}", "pStrDate": "{date_slash}"},
                  "id_map": {"00994A": "182"}, "json_string_keys": ["d"], "pick": "d", "row_match": {"group": "1"},
                  "fields": {"code": "A", "name": "B", "weight": "C", "shares": "D"}, "date_path": "d.0.sdate", "date_relation": "prev_trading_day"},
        "ab": {"id": "ISSUER_ARCHIVE:聯博投信", "kind": "DATED", "state": "CANDIDATE", "method": "GET",
               "url": "https://x/ab/holdings/{fundid}?date={date}", "id_map": {"00404A": "TW00000404A5"},
               "pick": "domesticHoldings", "table": {"match_key": "holdingCategory", "match_value": "equity", "rows_key": "holdings", "cols_key": ""},
               "fields": {"code": "holdingCode", "name": "holding", "shares": "holdingShares", "weight": "holdingPerc"}, "date_path": "domesticHoldings.0.asOfDate"},
        "tbl": {"id": "T:表頭列", "kind": "DATED", "state": "CANDIDATE", "method": "GET", "url": "https://x/tbl/assets?d={date}",
                "pick": "Entries.Data.Table", "table": {"match_key": "TableTitle", "match_value": "股票"},
                "date_path": "Entries.Data.FundAsset.NavDate", "by_code": True},
    }
    cal_orig = M.trading_days
    M.trading_days = lambda s, e: ["2026-09-10", "2026-09-11", "2026-09-14", "2026-09-15"]
    try:
        r1, _m1, n1 = M.fetch_lane(L["nomura"], "00980A", day, net)
        chk("⑥ 野村型:POST JSON · Date=YYYY/MM/DD · 自家欄名對應 · 日期 = 當天", len(r1) == 8 and r1[0]["holding_ticker"] == "2330"
            and r1[0]["shares"] == 1000 and net.calls[-1]["body"]["Date"] == "2026/09/15", n1)
        r2, _m2, n2 = M.fetch_lane(L["ctbc"], "00995A", day, net)
        chk("⑦ 中信型:先拿匿名 token(URL 編碼 + body 都帶)· 靜態編號 · 多表挑 STOCK · 車道標頭有送", len(r2) == 8
            and net.calls[-1]["headers"].get("Referer") == "https://x/" and net.calls[-1]["body"]["FID"] == "E0036", n2)
        r3, _m3, n3 = M.fetch_lane(L["fsitc"], "00994A", day, net)
        chk("⑧ 第一金型:{d: JSON 字串} 先解 · 只留 group=1 · 千分位股數 · 回的是前一交易日 → 收", len(r3) == 8 and r3[0]["shares"] == 1000, n3)
        r3b, _x, n3b = M.fetch_lane(dict(L["fsitc"], date_relation="same"), "00994A", day, net)
        chk("⑨ 同一家宣告 same → 日期對不上就拒寫(不讓前一天冒充當天)", r3b == [] and "日期不符" in n3b, n3b)
        r4, _m4, n4 = M.fetch_lane(L["ab"], "00404A", day, net)
        chk("⑩ 聯博型:GET · ISIN 編號 · MM/DD/YYYY 日期", len(r4) == 8, n4)
        r5, _m5, n5 = M.fetch_lane(L["tbl"], "00980A", day, net)
        chk("⑪ 表頭 + 列陣列(Columns/Rows)→ 配欄名", len(r5) == 8 and r5[-1]["weight"] is not None, n5)
        r6, _m6, n6 = M.fetch_lane(L["ab"], "00981A", day, net)
        chk("⑫ 代號不在 id_map → 空且標「%s」(探測記 N/A、不撤銷)" % NOT_MINE, r6 == [] and NOT_MINE in n6, n6)
        stale = {"id": "T:沒日期", "kind": "DATED", "state": "CANDIDATE", "url": "https://x/stale/pcf", "pick": "rows", "fields": {"code": "股票代號", "shares": "股數"}, "by_code": True}
        r7, _m7, n7 = M.fetch_lane(stale, "00980A", day, net)
        chk("⑬ 擴充車道沒有 date_path → 拒寫(安全閘)", r7 == [] and "date_path" in n7, n7)
        r8, _m8, n8 = M.fetch_lane(dict(stale, date_path="date"), "00980A", day, net)
        chk("⑭ 回來的是別天(最新一日)→ 拒寫", r8 == [] and "日期不符" in n8, n8)
        calls_before = len(net.calls)
        legacy = {"id": "ISSUER_ARCHIVE:群益投信", "kind": "DATED", "state": "VERIFIED", "url": "https://x/legacy", "method": "POST", "pick": "data.stocks"}
        M.fetch_lane(legacy, "00992A", day, net)
        new_calls = net.calls[calls_before:]
        chk("⑮ 沒帶擴充欄位的車道 → 照前版 fetch_lane(群益 / MONEYDJ 行為不變:原 URL、沒有本版的 token / 標頭)",
            bool(new_calls) and all(c["url"] == "https://x/legacy" and not (c["headers"] or {}).get("Referer") for c in new_calls), new_calls)
        with tempfile.TemporaryDirectory(prefix="etfhist_v0115_") as td:
            lj = Path(td) / "lanes.json"
            book = {"schema": "VIA_ActiveETF_HistoryLanes/1.0", "lanes": [
                dict(L["nomura"], probe_ticker="00980A"), dict(L["ab"], probe_ticker="00404A"),
                {"id": "ISSUER_ARCHIVE:兆豐投信", "kind": "DATED", "state": "PENDING_SOURCE", "url": "", "endpoint_found": "https://x/blocked"},
                dict(L["tbl"], id="ISSUER_ARCHIVE:同步補了 url", state="PENDING_SOURCE", probe_ticker="00980A"),
                dict(stale, id="ISSUER_ARCHIVE:沒日期", probe_ticker="00980A")]}
            lj.write_text(json.dumps(book, ensure_ascii=False), encoding="utf-8")
            saved = (M.LANES_JSON, M.universe)
            M.LANES_JSON, M.universe = lj, (lambda: [{"ticker": "00981A", "issuer": "統一投信"}])
            try:
                res = M.probe_lanes(day=day, net=net, apply=True, do_print=False)
                after = {l["id"]: l["state"] for l in json.loads(lj.read_text(encoding="utf-8"))["lanes"]}
            finally:
                M.LANES_JSON, M.universe = saved
        chk("⑯ 探測:各車道用自己的 probe_ticker;通過的升 VERIFIED(含 sync 補了 url 的 PENDING_SOURCE),沒日期的照舊 CANDIDATE,沒 url 的不打",
            after.get("ISSUER_ARCHIVE:野村投信") == "VERIFIED" and after.get("ISSUER_ARCHIVE:聯博投信") == "VERIFIED"
            and after.get("ISSUER_ARCHIVE:沒日期") == "CANDIDATE" and after.get("ISSUER_ARCHIVE:兆豐投信") == "PENDING_SOURCE"
            and after.get("ISSUER_ARCHIVE:同步補了 url") == "VERIFIED"
            and not any("blocked" in c["url"] for c in net.calls), [(r["id"][-6:], r["ticker"], r["pass"], r["why"][:50]) for r in res["rows"]] + [after])
        chk("⑰ 探測沒給日期 → 今天之前最近的平日(週一看上週五)", last_weekday_before(date(2026, 11, 30)) == "2026-11-27")
        with tempfile.TemporaryDirectory(prefix="etfhist_v0115_sync_") as td:
            lj = Path(td) / "lanes.json"
            old_book = {"schema": "VIA_ActiveETF_HistoryLanes/1.0", "lanes": [
                {"id": s_["id"], "kind": "DATED", "state": "PENDING_SOURCE", "url": "", "note": "PCF 歷史頁候源"} for s_ in SEEDS]
                + [{"id": "ISSUER_ARCHIVE:群益投信", "kind": "DATED", "state": "VERIFIED", "url": "https://keep", "note": "驗過"}]}
            lj.write_text(json.dumps(old_book, ensure_ascii=False), encoding="utf-8")
            saved = M.LANES_JSON
            M.LANES_JSON = lj
            try:
                M.sync_lanes(apply=True, do_print=False)
                again = M.sync_lanes(apply=True, do_print=False)
                got = {l["id"]: l for l in json.loads(lj.read_text(encoding="utf-8"))["lanes"]}
            finally:
                M.LANES_JSON = saved
            net2 = _FakeNet({"ctbcinvestments.com.tw/API/home/AuthToken": pages["ctbc/AuthToken"],
                             "ctbcinvestments.com.tw/API/etf/Buyback": pages["ctbc/Buyback"]})
            synced = got.get("ISSUER_ARCHIVE:中國信託投信", {})
            r_s, _ms, n_s = M.fetch_lane(synced, "00995A", day, net2)
        with_url = [s_["id"] for s_ in SEEDS if s_.get("url")]
        chk("㉓ sync 後的冊上車道沒有 id_map(本體把它當執行期鍵)→ 用本版種子的對照照樣取得到", "id_map" not in synced and len(r_s) == 8, n_s)
        doc_only = [s_["id"] for s_ in SEEDS if not s_.get("url")]
        chk("㉒ 種子沒有空值(否則本體 sync 每跑一次補一次,不冪等)", seeds_idempotent())
        chk("㉑ 種子經本體 sync_lanes 併進舊車道冊:4 條 JSON 車道補上 url / 欄位、狀態不動;11 條只補 endpoint_found / needs、沒有 url;"
            "群益不動;舊冊每條都還在(不刪);第二次併 = 冪等",
            len(with_url) == 4 and len(doc_only) == 11 and {l["id"] for l in old_book["lanes"]} <= set(got)
            and all(got[i]["url"] and got[i]["state"] == "PENDING_SOURCE" and got[i].get("date_path") for i in with_url)
            and all(not got[i]["url"] and got[i].get("endpoint_found") and got[i].get("needs") for i in doc_only)
            and got["ISSUER_ARCHIVE:群益投信"]["url"] == "https://keep" and got["ISSUER_ARCHIVE:群益投信"]["state"] == "VERIFIED"
            and got[with_url[0]]["note"] == "PCF 歷史頁候源" and not (again.get("added") or again.get("filled") or again.get("upgraded")),
            {i[15:]: (bool(got[i]["url"]), got[i]["state"]) for i in got} if got else again)
    finally:
        M.trading_days = cal_orig
    chk("⑱ 離開 with 就還原 spec_from_file_location", importlib.util.spec_from_file_location.__module__ != __name__)
    src = Path(__file__).read_text(encoding="utf-8")
    import ast
    tree = ast.parse(src)
    chk("⑲ 第 3 行加速器橋 · 網路工具橋在 · 本檔不自己開 urllib / requests · 不寫同意值 · 不含本機路徑",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "via_net_unified_v*.py" in src
        and not any(isinstance(n, (ast.Import, ast.ImportFrom)) and any(x in ast.unparse(n) for x in ("urllib.request", "requests", "http.client")) for n in ast.walk(tree))
        and ("environ[" + "\"VIA_NET") not in src and ("C:" + "\\Users") not in src
        and not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"eval", "exec"} for n in ast.walk(tree)))
    import os
    import subprocess
    env = dict(os.environ, VIA_FROM_VCGC="YES")
    p = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, cwd=str(HERE.parent), timeout=900)
    chk("⑳ 前版(%s)自測照過(另起行程)" % PRIOR_PATH.name, p.returncode == 0, "rc %s" % p.returncode)
    good = all(ok)
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"))
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
