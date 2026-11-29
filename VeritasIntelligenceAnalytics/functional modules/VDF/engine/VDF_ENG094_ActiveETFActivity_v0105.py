#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG094_ActiveETFActivity v0105 — 薄尾(v0104 一字不動):新動詞 attribution(主動式台股 ETF 每檔 AUM 變動拆解)

操作員 2026-11-29:「用主動式台股 ETF 清單的引擎作為輸入,計算每一檔的 AUM breakdown:cash inflow / outflow 與淨值波動
(提領、注資等)」。
現成的不重做:
  清單   VDF_ENG077 ActiveETFUniverse(TWSE 官方 A 碼冊 · 消失候查 · 退役冊)→ VDF_ENG087 active_etf_codes = 本支 fetch 的宇宙
  原料   本支 fetch → etf_daily_metrics(規模 aum · 淨值 nav · 發行單位數 units_outstanding · 淨流量;kind OFFICIAL|ESTIMATE)
  公式   VDF_ENG096 aum_flow(單位數缺時的估法)
本版只加一個唯讀動詞(零網路、不寫庫):
  attribution [--db 檔] [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--etf 代碼,…] [--adjustments 檔] [--json] [--out 夾]
    每檔每兩個相鄰日期(前一日 p · 當日 t):
      ΔAUM            = AUM_t − AUM_p
      淨值波動         = 單位數_p × (NAV_t − NAV_p)            單位數缺時 = AUM_p × (NAV_t / NAV_p − 1)
      資金淨流(注資/提領)= (單位數_t − 單位數_p) × NAV_t        單位數缺時 = ΔAUM − 淨值波動(同 ENG096 aum_flow)
      分割 / 合併:--adjustments 給已驗證的調整紀錄(格式同 v0100 fund_adjustment,加 etf_ticker;用 v0100 adjustment() 驗)→
        前日單位數 × 係數、前日 NAV ÷ 係數再拆;沒有紀錄但「單位數倍數變動 × 淨值反向同比例、AUM 幾乎不變」→ REVIEW 不歸因(#796 Codex P2)
      缺值的日子 MISSING、單位數 × NAV 有但 AUM 缺的日子 INCOMPLETE(殘差未驗):兩者都不進對帳彙總、不補 0,彙總標 reconciled=False
      流入 / 流出      = 淨流為正記流入、為負記流出(**日淨額**,不是毛申購 / 毛贖回 —— 那兩項沒有任何官方端點,照實 ABSENT)
      殘差            = ΔAUM − 淨值波動 − 資金淨流(AUM 與 單位數×NAV 來源不同、四捨五入、配息日等;不歸到任何一邊)
    期間彙總:期初 / 期末 AUM · Σ流入 · Σ流出 · Σ淨流 · Σ淨值波動 · Σ殘差 · 天數 · OFFICIAL / ESTIMATE 天數。
    寫 VIA_Reports/vdf/etf_attribution/ETF_AUM_ATTRIBUTION_latest.json + _daily.csv(報告,不入湖);rc:有列 0 · 沒資料 2。
  入口:VIA_FROM_VCGC=YES 或 VDF 自己的管理器標記 VIA_FROM_VDFSM=YES(唯讀動詞不只認別的系統的入口)。
其餘動詞全照 v0104(fetch · metrics · breakdown · sources · build …)。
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

import csv
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VDF_ENG094_ActiveETFActivity"
VERSION = Path(__file__).stem.rsplit("_v", 1)[-1]
TAG = f"{_STEM} v{VERSION}"
VIA = HERE.parents[2]


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location("eng094_prior_for_v" + VERSION, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)          # v0104
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
BODY = PRIOR.BODY


def __getattr__(name: str):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# 同 v0103 / v0104:build 內部叫的 analyze 走本模組這一格(CI 取家族尾版後 patch 這裡)
analyze = BODY.analyze


def build(*args, **kwargs):
    orig = BODY.analyze
    BODY.analyze = globals()["analyze"]
    try:
        return BODY.build(*args, **kwargs)
    finally:
        BODY.analyze = orig


def _f(v):
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


OFFICIAL_LEVEL_TAGS = ("units=TWSE_t187ap47_L", "nav=TWSE_etfNav")
NON_OFFICIAL_LEVEL_TAGS = ("YAHOO", "(ESTIMATE)", "DATE_MISMATCH")
FLOW_TAG = " · flow="


def levels_official(row: dict) -> bool:
    """這一列的「水位」(單位數 · NAV)是不是官方的,跟流量是不是估算分開判(#796 Codex P2)。
    v0101 compute_flows 算了淨流量就把整列改成 kind=ESTIMATE,並在 source 尾端接「 · flow=…」;
    所以 kind=ESTIMATE 時,只看 flow 標記之前那段 source:兩個官方標記都在、沒有 Yahoo / 日期對不上 → 水位官方。
    沒有 flow 標記的 ESTIMATE = 水位本身就是估的。"""
    kind = str(row.get("kind") or "")
    if kind == "OFFICIAL":
        return True
    src = str(row.get("source") or "")
    if kind != "ESTIMATE" or FLOW_TAG not in src:
        return False
    levels = src.split(FLOW_TAG, 1)[0]
    return all(t in levels for t in OFFICIAL_LEVEL_TAGS) and not any(t in levels for t in NON_OFFICIAL_LEVEL_TAGS)


SPLIT_UNIT_RATIO = 1.5      # 單位數一天變 ≥1.5 倍(或 ≤1/1.5)
SPLIT_AUM_TOL = 0.05        # 且 單位數倍率 × 淨值倍率 ≈ 1(AUM 幾乎不變)→ 疑似分割 / 合併
SPLIT_NAV_MOVE = 0.30       # 單位數缺時:淨值變動 >30% 且 AUM 變動 <10% → 疑似分割 / 合併(台股單日漲跌幅上限 10%)


def suspected_split(u0, u1, n0, n1, a0, a1) -> float | None:
    """回推估的係數(單位數倍率)或 None。只當「疑似」用:沒有已驗證的調整紀錄就不歸因(#796 Codex P2)。"""
    if None not in (u0, u1, n0, n1) and u0 and n0:
        ur, nr = u1 / u0, n1 / n0
        if (ur >= SPLIT_UNIT_RATIO or ur <= 1 / SPLIT_UNIT_RATIO) and abs(ur * nr - 1.0) <= SPLIT_AUM_TOL:
            return ur
        return None
    if None not in (n0, n1, a0, a1) and n0 and a0:
        nr = n1 / n0
        if abs(nr - 1.0) > SPLIT_NAV_MOVE and abs(a1 / a0 - 1.0) < 0.10:
            return 1.0 / nr
    return None


def _adj_key(etf, start, end) -> tuple:
    return (str(etf).upper(), str(start), str(end))


def load_adjustments(path) -> dict:
    """--adjustments 檔:list[記錄],格式同 v0100 的 fund_adjustment(state=VERIFIED · start · end · as_of · factor ·
    source_url · fetched_at_utc)再加 etf_ticker。驗證交給 v0100 的 adjustment()(同一把尺)。"""
    if not path:
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = data if isinstance(data, list) else data.get("adjustments", [])
    return {_adj_key(r.get("etf_ticker"), r.get("start"), r.get("end")): r for r in rows if isinstance(r, dict)}


def attribute(rows: list, adjustments: dict | None = None) -> tuple:
    """rows = etf_daily_metrics 的列(dict)。→ (逐日列, 每檔彙總)。只用相鄰兩個日期;缺值的那一天照實列 MISSING,不補 0。
    分割 / 合併:有已驗證的調整紀錄 → 前日單位數 × 係數、前日 NAV ÷ 係數再拆;沒有但數字像分割 → REVIEW 不歸因(#796 Codex P2)。"""
    adjustments = adjustments or {}
    daily, last = [], {}
    for r in sorted(rows, key=lambda x: (str(x["etf_ticker"]), str(x["date"]))):
        t = str(r["etf_ticker"])
        p = last.get(t)
        last[t] = r
        if p is None or str(p["date"]) == str(r["date"]):
            continue
        a0, a1, n0, n1 = _f(p.get("aum")), _f(r.get("aum")), _f(p.get("nav")), _f(r.get("nav"))
        u0, u1 = _f(p.get("units_outstanding")), _f(r.get("units_outstanding"))
        row = {"etf_ticker": t, "date_prev": str(p["date"]), "date": str(r["date"]), "aum_prev": a0, "aum": a1,
               "nav_prev": n0, "nav": n1, "units_prev": u0, "units": u1, "delta_aum": None, "value_change": None,
               "net_flow": None, "inflow": None, "outflow": None, "residual": None, "method": "", "kind": "",
               "state": "OK"}
        rec = adjustments.get(_adj_key(t, p["date"], r["date"]))
        factor, issues = None, []
        if rec is not None:
            factor = BODY.adjustment(rec, str(p["date"]), str(r["date"]), issues, "FUND")
        guess = suspected_split(u0, u1, n0, n1, a0, a1)
        if rec is not None and (issues or factor is None):
            row["state"] = "REVIEW"
            row["method"] = "分割調整紀錄未通過驗證:" + ",".join(issues or ["FUND:INVALID_ADJUSTMENT_FACTOR"])
        elif factor is not None and None not in (u0, u1, n0, n1) and n0:
            u0a, n0a = u0 * factor, n0 / factor
            row["value_change"] = u0a * (n1 - n0a)
            row["net_flow"] = (u1 - u0a) * n1
            row["method"] = f"units×NAV(分割調整 ×{factor:g} 已驗證)"
        elif factor is not None:
            row["state"] = "REVIEW"
            row["method"] = "有已驗證的分割調整,但這一天缺單位數 / NAV,無法調整 → 不歸因"
        elif guess is not None:
            row["state"] = "REVIEW"
            row["method"] = f"疑似分割 / 合併(係數≈{guess:.4g}),沒有已驗證的調整紀錄 → 不歸因(給 --adjustments)"
        elif u0 is not None and u1 is not None and n0 is not None and n1 is not None:
            row["value_change"] = u0 * (n1 - n0)
            row["net_flow"] = (u1 - u0) * n1
            row["method"] = "units×NAV"
        elif None not in (a0, a1, n0, n1) and n0:
            row["value_change"] = a0 * (n1 / n0 - 1.0)
            row["net_flow"] = (a1 - a0) - row["value_change"]
            row["method"] = "AUM×NAV報酬(ENG096 aum_flow 同式)"
        elif row["state"] != "REVIEW":
            row["state"] = "MISSING"
            row["method"] = "缺 " + ",".join(k for k, v in (("aum", a1), ("aum_prev", a0), ("nav", n1), ("nav_prev", n0)) if v is None)
        if a0 is not None and a1 is not None:
            row["delta_aum"] = a1 - a0
        if row["net_flow"] is not None:
            row["inflow"] = max(row["net_flow"], 0.0)
            row["outflow"] = max(-row["net_flow"], 0.0)
            if row["delta_aum"] is not None:
                row["residual"] = row["delta_aum"] - row["value_change"] - row["net_flow"]
            else:                                         # 單位數 × NAV 有、AUM 缺:殘差無從驗,不當成 0(#796 Codex P2)
                row["state"] = "INCOMPLETE"
                row["method"] += " · 缺 AUM(殘差未驗)"
        both_official = levels_official(p) and levels_official(r)
        row["kind"] = "OFFICIAL_LEVELS" if both_official and row["method"].startswith("units×NAV") else "ESTIMATE"
        daily.append(row)
    summary = {}
    for row in daily:
        s = summary.setdefault(row["etf_ticker"], {"etf_ticker": row["etf_ticker"], "date_from": row["date_prev"],
                                                   "date_to": row["date"], "aum_start": row["aum_prev"], "aum_end": row["aum"],
                                                   "inflow": 0.0, "outflow": 0.0, "net_flow": 0.0, "value_change": 0.0,
                                                   "residual": 0.0, "days": 0, "days_official": 0, "days_missing": 0,
                                                   "days_incomplete": 0, "days_review": 0, "reconciled": True})
        s["date_to"], s["aum_end"] = row["date"], row["aum"]
        s["days"] += 1
        if row["state"] in ("MISSING", "INCOMPLETE", "REVIEW"):   # 缺值 / 殘差未驗 / 疑似分割的日子不進對帳彙總(不補 0)
            s[{"MISSING": "days_missing", "INCOMPLETE": "days_incomplete", "REVIEW": "days_review"}[row["state"]]] += 1
            s["reconciled"] = False
            continue
        s["days_official"] += row["kind"] == "OFFICIAL_LEVELS"
        for k in ("inflow", "outflow", "net_flow", "value_change"):
            s[k] += row[k] or 0.0
        s["residual"] += row["residual"] or 0.0
    return daily, sorted(summary.values(), key=lambda x: x["etf_ticker"])


def _in_range(r, d_from, d_to) -> bool:
    d = str(r["date"])
    return (d_from is None or d >= d_from) and (d_to is None or d <= d_to)


def attribution(db=None, d_from=None, d_to=None, etfs=None, out_dir=None, adjustments=None) -> dict:
    db = Path(db) if db else Path(PRIOR.DB)
    rows = BODY.read_metrics(db)
    if etfs:
        want = {e.strip().upper() for e in etfs if e.strip()}
        rows = [r for r in rows if str(r["etf_ticker"]).upper() in want]
    # 區間起點要看到前一日才能算第一天的變動:起點前的最後一列一起帶進來
    if d_from:
        keep, prev = [], {}
        for r in sorted(rows, key=lambda x: (str(x["etf_ticker"]), str(x["date"]))):
            if str(r["date"]) < d_from:
                prev[r["etf_ticker"]] = r
            elif _in_range(r, None, d_to):
                if r["etf_ticker"] in prev:
                    keep.append(prev.pop(r["etf_ticker"]))
                keep.append(r)
        rows = keep
    elif d_to:
        rows = [r for r in rows if _in_range(r, None, d_to)]
    daily, summary = attribute(rows, adjustments)
    res = {"tool": TAG, "db": str(db), "from": d_from, "to": d_to, "etfs": len(summary), "days": len(daily),
           "summary": summary, "notes": ["流入 / 流出 = 日淨額的正負拆分;毛申購 / 毛贖回 沒有官方端點(ABSENT)",
                                         "殘差 = ΔAUM − 淨值波動 − 資金淨流(來源不同 · 四捨五入 · 配息日),不歸到任何一邊",
                                         "分割 / 合併:沒有已驗證的調整紀錄(--adjustments)就標 REVIEW、不歸因"]}
    out = Path(out_dir) if out_dir else VIA / "VIA_Reports" / "vdf" / "etf_attribution"
    if daily:
        out.mkdir(parents=True, exist_ok=True)
        (out / "ETF_AUM_ATTRIBUTION_latest.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        with open(out / "ETF_AUM_ATTRIBUTION_daily.csv", "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(daily[0].keys()))
            w.writeheader()
            w.writerows(daily)
        res["out"] = str(out)
    return res


def _fmt(v) -> str:
    return "—" if v is None else f"{v / 1e8:,.2f}"


def print_attribution(res: dict) -> int:
    print(f"[{TAG}] attribution · 庫 {res['db']} · 期間 {res['from'] or '最早'} → {res['to'] or '最新'} · {res['etfs']} 檔 · {res['days']} 個日變動")
    if not res["summary"]:
        print("  沒有可算的列(etf_daily_metrics 不在、或每檔不到兩個日期)→ 先跑 fetch --apply 累積日資料")
        return 2
    print("  單位:億元   代碼        期初AUM     期末AUM     資金流入    資金流出    淨流(注資-提領)  淨值波動    殘差   天數(官方/缺/未驗/待查)")
    for s in res["summary"]:
        print(f"  {s['etf_ticker']:<10} {_fmt(s['aum_start']):>10} {_fmt(s['aum_end']):>10} {_fmt(s['inflow']):>10} {_fmt(s['outflow']):>10} "
              f"{_fmt(s['net_flow']):>14} {_fmt(s['value_change']):>10} {_fmt(s['residual']):>8}   {s['days']}({s['days_official']}/{s['days_missing']}/{s['days_incomplete']}/{s['days_review']})"
              + ("" if s["reconciled"] else "  ← 有缺值 / 未驗 / 疑似分割的日子,彙總只含完整的日子"))
    for n in res["notes"]:
        print("  註:" + n)
    if res.get("out"):
        print(f"[收據] {res['out']}")
    return 0


def selftest() -> int:
    import contextlib
    import io
    import shutil
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:300]) if note and not cond else ""))

    buf = io.StringIO()
    keep = os.environ.get("VIA_FROM_VCGC")
    try:
        with contextlib.redirect_stdout(buf):
            rc0 = PRIOR.selftest()
    finally:
        if keep is None:
            os.environ.pop("VIA_FROM_VCGC", None)
        else:
            os.environ["VIA_FROM_VCGC"] = keep
    print("=== %s 薄尾自測(attribution;暫存庫 · 零網路)===" % TAG)
    chk("⓪ 前版 %s 自測照過" % PRIOR_PATH.name, rc0 == 0, buf.getvalue()[-300:])
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    rows = [  # 單位數 × NAV:第 2 天 NAV +2%、單位數 +10 萬;第 3 天 NAV −1%、單位數 −5 萬
        {"etf_ticker": "00981A", "date": "2026-11-25", "aum": 1_000_000 * 10.0, "nav": 10.0, "units_outstanding": 1_000_000, "kind": "OFFICIAL"},
        {"etf_ticker": "00981A", "date": "2026-11-26", "aum": 1_100_000 * 10.2, "nav": 10.2, "units_outstanding": 1_100_000, "kind": "OFFICIAL"},
        {"etf_ticker": "00981A", "date": "2026-11-27", "aum": 1_050_000 * 10.098, "nav": 10.098, "units_outstanding": 1_050_000, "kind": "OFFICIAL"},
        {"etf_ticker": "00982A", "date": "2026-11-26", "aum": 500.0, "nav": 10.0, "units_outstanding": None, "kind": "ESTIMATE"},
        {"etf_ticker": "00982A", "date": "2026-11-27", "aum": 560.0, "nav": 10.5, "units_outstanding": None, "kind": "ESTIMATE"},
        {"etf_ticker": "00983A", "date": "2026-11-26", "aum": 100.0, "nav": None, "units_outstanding": None, "kind": "ESTIMATE"},
        {"etf_ticker": "00983A", "date": "2026-11-27", "aum": 110.0, "nav": 10.0, "units_outstanding": None, "kind": "ESTIMATE"},
    ]
    daily, summ = attribute(rows)
    d1 = [d for d in daily if d["etf_ticker"] == "00981A"]
    chk("② 單位數 × NAV:淨值波動 = 前日單位數 × ΔNAV;淨流 = Δ單位數 × 當日 NAV;兩者相加 = ΔAUM(殘差 0)",
        abs(d1[0]["value_change"] - 1_000_000 * 0.2) < 1e-6 and abs(d1[0]["net_flow"] - 100_000 * 10.2) < 1e-6
        and all(abs(d["residual"]) < 1e-6 for d in d1), d1[:1])
    chk("③ 流入 / 流出 = 淨流正負拆分(第 2 天流入、第 3 天流出)",
        d1[0]["inflow"] > 0 and d1[0]["outflow"] == 0 and d1[1]["outflow"] > 0 and d1[1]["inflow"] == 0)
    d2 = [d for d in daily if d["etf_ticker"] == "00982A"][0]
    chk("④ 單位數缺 → AUM × NAV 報酬估(同 ENG096 aum_flow):淨值波動 25、淨流 35、標 ESTIMATE",
        abs(d2["value_change"] - 25.0) < 1e-9 and abs(d2["net_flow"] - 35.0) < 1e-9 and d2["kind"] == "ESTIMATE", d2)
    eng096 = BODY._eng("VDF_ENG096_ActiveETFMeasures")
    chk("⑤ 估法與 ENG096 aum_flow 同一個數", eng096 is not None and abs(eng096.aum_flow(500.0, 560.0, 0.05)["net"] - d2["net_flow"]) < 1e-9)
    d3 = [d for d in daily if d["etf_ticker"] == "00983A"][0]
    chk("⑥ 前日 NAV 缺 → 該日 MISSING、不補 0、不算進彙總", d3["state"] == "MISSING" and d3["net_flow"] is None
        and [s for s in summ if s["etf_ticker"] == "00983A"][0]["days_missing"] == 1)
    inc = [  # 單位數 + NAV 都在、當日 AUM 缺(v0101 snapshot_rows 用 Yahoo NAV 補位時會出現)
        {"etf_ticker": "00984A", "date": "2026-11-26", "aum": 1000.0, "nav": 10.0, "units_outstanding": 100.0, "kind": "OFFICIAL"},
        {"etf_ticker": "00984A", "date": "2026-11-27", "aum": None, "nav": 10.5, "units_outstanding": 110.0, "kind": "ESTIMATE"}]
    d_inc, s_inc = attribute(inc)
    chk("⑥b 單位數 × NAV 有、AUM 缺 → INCOMPLETE、殘差不給 0、不進對帳彙總、reconciled=False(#796 Codex P2)",
        d_inc[0]["state"] == "INCOMPLETE" and d_inc[0]["residual"] is None and s_inc[0]["days_incomplete"] == 1
        and s_inc[0]["residual"] == 0.0 and s_inc[0]["net_flow"] == 0.0 and s_inc[0]["reconciled"] is False, (d_inc, s_inc))
    sp = [{"etf_ticker": "00985A", "date": "2026-11-26", "aum": 10000.0, "nav": 10.0, "units_outstanding": 1000.0, "kind": "OFFICIAL"},
          {"etf_ticker": "00985A", "date": "2026-11-27", "aum": 10000.0, "nav": 5.0, "units_outstanding": 2000.0, "kind": "OFFICIAL"}]
    d_sp, s_sp = attribute(sp)
    chk("⑥c 分割(單位數 ×2、NAV ÷2、AUM 不變)沒有已驗證紀錄 → REVIEW、不報流入 5000 / 虧損 −5000、不進彙總、reconciled=False(#796 Codex P2)",
        d_sp[0]["state"] == "REVIEW" and d_sp[0]["net_flow"] is None and d_sp[0]["value_change"] is None
        and s_sp[0]["days_review"] == 1 and s_sp[0]["net_flow"] == 0.0 and s_sp[0]["reconciled"] is False, d_sp)
    rec = {"etf_ticker": "00985A", "state": "VERIFIED", "start": "2026-11-26", "end": "2026-11-27", "as_of": "2026-11-27",
           "factor": 2, "source_url": "https://example.test/split", "fetched_at_utc": "2026-11-27T10:00:00Z"}
    d_ok, s_ok = attribute(sp, {_adj_key("00985A", "2026-11-26", "2026-11-27"): rec})
    chk("⑥d 有已驗證的分割調整(v0100 adjustment() 同一把尺)→ 淨流 0 · 淨值波動 0 · 殘差 0(同 test_fund_split_is_not_subscription)",
        d_ok[0]["state"] == "OK" and abs(d_ok[0]["net_flow"]) < 1e-9 and abs(d_ok[0]["value_change"]) < 1e-9
        and abs(d_ok[0]["residual"]) < 1e-9 and s_ok[0]["reconciled"] is True, d_ok)
    bad = dict(rec, state="CANDIDATE")
    d_bad, _ = attribute(sp, {_adj_key("00985A", "2026-11-26", "2026-11-27"): bad})
    chk("⑥e 調整紀錄沒驗證(state≠VERIFIED)→ REVIEW、不歸因", d_bad[0]["state"] == "REVIEW" and d_bad[0]["net_flow"] is None, d_bad)
    sp2 = [{"etf_ticker": "00986A", "date": "2026-11-26", "aum": 10000.0, "nav": 10.0, "units_outstanding": None, "kind": "ESTIMATE"},
           {"etf_ticker": "00986A", "date": "2026-11-27", "aum": 10100.0, "nav": 5.0, "units_outstanding": None, "kind": "ESTIMATE"}]
    d_sp2, _ = attribute(sp2)
    chk("⑥f 單位數缺:NAV 腰斬但 AUM 幾乎不變 → 疑似分割 REVIEW(不用 AUM × NAV 報酬硬拆)", d_sp2[0]["state"] == "REVIEW", d_sp2)
    snaps = BODY.snapshot_rows(["00989A"], {"00989A": {"units": 1000.0, "as_of": "2026-11-25"}},
                               {"00989A": {"nav": 10.0, "date": "2026-11-25"}}, {}, "2026-11-25T10:00:00Z", "2026-11-25")
    lv = []
    for d, u, n in (("2026-11-26", 1100.0, 10.2), ("2026-11-27", 1050.0, 10.098)):
        r0 = BODY.snapshot_rows(["00989A"], {"00989A": {"units": u, "as_of": d}}, {"00989A": {"nav": n, "date": d}}, {}, d + "T10:00:00Z", d)
        lv += r0
    flows = BODY.compute_flows(snaps + lv, aum_flow=eng096.aum_flow)
    d_of, s_of = attribute(flows)
    chk("⑥g 三列官方水位先過 v0101 compute_flows(整列被改 ESTIMATE)再拆 → 兩個區間仍是 OFFICIAL_LEVELS、days_official=2(#796 Codex P2)",
        all(r["kind"] == "ESTIMATE" for r in flows[1:]) and [r["kind"] for r in d_of] == ["OFFICIAL_LEVELS", "OFFICIAL_LEVELS"]
        and s_of[0]["days_official"] == 2, [(r["kind"], r["source"][:60]) for r in flows])
    yh = BODY.snapshot_rows(["00989A"], {"00989A": {"units": 1200.0, "as_of": "2026-11-28"}}, {},
                            {"00989A": {"nav": 10.3, "aum": 12360.0}}, "2026-11-28T10:00:00Z", "2026-11-28")
    f2 = BODY.compute_flows(lv[-1:] + yh, aum_flow=eng096.aum_flow)
    d_yh, _ = attribute(f2)
    chk("⑥h 一邊用了 Yahoo NAV(水位是估的)→ ESTIMATE(不被當官方)", d_yh[0]["kind"] == "ESTIMATE" and not levels_official(f2[-1]), f2[-1].get("source"))
    s1 = [s for s in summ if s["etf_ticker"] == "00981A"][0]
    chk("⑦ 期間彙總:期初 + Σ淨流 + Σ淨值波動 + Σ殘差 = 期末;官方天數 2",
        abs(s1["aum_start"] + s1["net_flow"] + s1["value_change"] + s1["residual"] - s1["aum_end"]) < 1e-6 and s1["days_official"] == 2, s1)
    td = Path(tempfile.mkdtemp(prefix="vdf_eng094_v0105_"))
    try:
        import duckdb
        db = td / "ActiveTWETF.duckdb"
        con = duckdb.connect(str(db))
        con.execute(BODY.METRICS_DDL)
        cols = BODY.METRICS_COLS
        for r in rows:
            vals = {c: None for c in cols}
            vals.update({k: v for k, v in r.items() if k in vals})
            con.execute(f"INSERT INTO {BODY.METRICS_TABLE} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [vals[c] for c in cols])
        con.close()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = print_attribution(attribution(db, d_from="2026-11-26", out_dir=td / "rep"))
        res = json.loads((td / "rep" / "ETF_AUM_ATTRIBUTION_latest.json").read_text(encoding="utf-8"))
        a = [s for s in res["summary"] if s["etf_ticker"] == "00981A"][0]
        chk("⑧ 端到端(暫存庫):--from 2026-11-26 仍帶入前一日算第一天;寫 json + csv 報告;rc 0",
            rc == 0 and a["days"] == 2 and a["date_from"] == "2026-11-25" and (td / "rep" / "ETF_AUM_ATTRIBUTION_daily.csv").is_file(), out.getvalue()[-300:])
        with contextlib.redirect_stdout(io.StringIO()):
            rc_none = print_attribution(attribution(td / "missing.duckdb", out_dir=td / "rep2"))
        chk("⑨ 庫不在 → 沒有可算的列 rc 2、不寫報告", rc_none == 2 and not (td / "rep2").exists())
    except ImportError:
        print("  [SKIP] ⑧⑨ 需 duckdb(本機缺件)→ 黃")
    finally:
        shutil.rmtree(td, ignore_errors=True)
    import ast
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    chk("⑩ 本版沒有 eval / exec、不出網(attribution 只讀庫);第 3 行是加速器橋標記",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and not any(isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id in ("eval", "exec") for x in ast.walk(tree)))
    print("  [計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"))
    return 0 if all(ok) else 1


def _opt(a: list, flag: str):
    return a[a.index(flag) + 1] if flag in a and a.index(flag) + 1 < len(a) else None


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a or "selftest" in a:
        return selftest()
    if a[:1] == ["attribution"]:
        if os.environ.get("VIA_FROM_VCGC") != "YES" and os.environ.get("VIA_FROM_VDFSM") != "YES":
            print(json.dumps({"via": "vdf", "state": "DENY", "why": "只經 VDF 管理器(VIA_FROM_VDFSM=YES)或 VCGC(VIA_FROM_VCGC=YES)"}, ensure_ascii=False))
            return 2
        etfs = _opt(a, "--etf")
        res = attribution(_opt(a, "--db"), _opt(a, "--from"), _opt(a, "--to"), etfs.split(",") if etfs else None, _opt(a, "--out"),
                          load_adjustments(_opt(a, "--adjustments")))
        if "--json" in a:
            print(json.dumps(res, ensure_ascii=False, indent=1))
            return 0 if res["summary"] else 2
        return print_attribution(res)
    return PRIOR.main(argv)


if __name__ == "__main__":
    sys.exit(main())
