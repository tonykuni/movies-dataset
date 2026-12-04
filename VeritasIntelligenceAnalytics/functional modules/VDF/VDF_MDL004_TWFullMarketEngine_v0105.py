#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_MDL004_TWFullMarketEngine v0105 — 薄尾(v0100–v0104 一字不動):技術分析去 SMA 殘留

操作員 2026-12-04「技術分析不可出現 sma 刪掉 · 照你說的做」。SMA / 均量 在批720 已停算、不產欄位;
本版只拿掉還留著的四處,算法與欄位一字不動:
  ① 計算類別名 SMAVolMcapCalculator → YTDMcapCalculator(子類;舊名經 __getattr__ 照轉接,TAILAPI)。
  ② 輸出表名 sma_avgvol_mcap → ytd_mcap(parquet 檔名 · DuckDB 表名;對照表在參數冊 OUTPUT_RENAME)。
  ③ 畫面摘要表拿掉 SMA20 / SMA60 兩個空欄頭(前版每列只給 8 格、欄頭 10 個 → YTD% 值落在「SMA20」底下,一起修正)。
  ④ 歷史日線只抓今年:YF_HISTORY_PERIOD 1y → ytd;一年第 YF_HISTORY_EARLY_DAYS 天以內改抓 YF_HISTORY_PERIOD_EARLY。
另:前版 run() 日誌兩行的 SMA 字樣照參數冊 LOG_REWRITE 換字。
擷取系統(MDL008 子行程)裡:本體 BASE_DIR 設回 --home(v0102 的 BASE_DIR 由參數冊推,MDL008 的舊路徑改寫碰不到;PR #876 P1);
擷取系統換上的網路替身往下交給前版鏈,v0102 本體 net_consent() 才讀得到(fixture 測試不靠真閘;PR #876 P2)。
參數全在 VDF_Unified_Params 尾版 engine_params.VDF_MDL004_TWFullMarketEngine;缺任何一個 = 擷取不跑、rc 3(fail closed,VCGC-REQ339)。
資料不離開本機;不碰 TA-Lib;不設同意閘(閘照前版:main_governed 閘沒開回 rc 4)。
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

# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(VDF 全導入令;惰性載入=import 時零網路、零行為變更) =====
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


def _via_net():
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT;網路只認 AegisNexus);缺席回 None(誠實)"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        _nb_spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        _nb_mod = _nb_ilu.module_from_spec(_nb_spec)
        _nb_spec.loader.exec_module(_nb_mod)
        return _nb_mod
    except Exception:  # noqa: BLE001
        return None
# ===== [VIA:NET-BRIDGE:END] =====

import contextlib
import importlib.util
import io
import json
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAMILY = "VDF_MDL004_TWFullMarketEngine"
TAG = "VDF_MDL004_TWFullMarketEngine v0105"
NEED = ("YF_HISTORY_PERIOD", "YF_HISTORY_PERIOD_EARLY", "YF_HISTORY_EARLY_DAYS", "OUTPUT_RENAME", "LOG_REWRITE")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0105", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0104(→ v0103 → v0102 本體)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _body():
    """沿 PRIOR 鏈找到定義 TWFullMarketEngine 的本體模組(v0102)。"""
    m = PRIOR
    while "SMAVolMcapCalculator" not in vars(m):
        m = vars(m)["PRIOR"]
    return m


B = _body()


def chain_modules() -> list:
    """本版之下的前版鏈:v0104 → v0103 → v0102 本體(由上到下)。"""
    out, m = [], PRIOR
    while m is not None:
        out.append(m)
        m = None if m is B else vars(m).get("PRIOR")
    return out


# 擷取系統(VDF_MDL008 子行程)跑本檔時:先 chdir 到 --home、以 __name__ = "__vdf_fetch_body__" 執行本體。
# v0100 的 BASE_DIR 是舊佈局絕對路徑,MDL008 的語法樹改寫把它換成 --home;v0102 本體的 BASE_DIR 改由參數冊推,
# 改寫碰不到 → 本版在擷取子行程裡把本體 BASE_DIR 設回 --home(PR #876 Codex P1)。其他情境(直接跑 · 自測)不動。
FETCH_BODY_NAME = "__vdf_fetch_body__"


def apply_fetch_home(name: str, cwd: Path):
    """name 是擷取子行程的本體名 → 本體 BASE_DIR = cwd(= --home)並回傳;否則回 None、不動。"""
    if name != FETCH_BODY_NAME:
        return None
    vars(B)["BASE_DIR"] = str(cwd)
    return cwd


FETCH_HOME = apply_fetch_home(__name__, Path.cwd())
_BASE_ENGINE = B.TWFullMarketEngine
_BASE_CALC = B.SMAVolMcapCalculator
_BASE_LOG = B._log


def load_cfg(folders=(HERE, HERE.parent)):
    """讀 VDF 參數冊尾版的 MDL004 五個鍵;回 (cfg | None, 冊名 | None, 原因)。缺冊 / 缺鍵 / 型別不對 = None。"""
    hits = sorted({q for d in folders for q in Path(d).glob("VDF_Unified_Params_v*.json")}, key=lambda q: _vnum(q))
    if not hits:
        return None, None, "找不到 VDF_Unified_Params_v*.json"
    book = hits[-1]
    try:
        ep = (json.loads(book.read_text(encoding="utf-8")).get("engine_params") or {}).get(FAMILY) or {}
        v = {k: (ep.get(k) or {}).get("value") for k in NEED}
    except Exception as e:  # noqa: BLE001
        return None, book.name, f"冊讀不出來:{type(e).__name__}"
    bad = [k for k in NEED if v[k] is None]
    if bad:
        return None, book.name, "冊缺鍵:" + ", ".join(bad)
    ok = (isinstance(v["YF_HISTORY_PERIOD"], str) and v["YF_HISTORY_PERIOD"] and isinstance(v["YF_HISTORY_PERIOD_EARLY"], str)
          and v["YF_HISTORY_PERIOD_EARLY"] and isinstance(v["YF_HISTORY_EARLY_DAYS"], int) and v["YF_HISTORY_EARLY_DAYS"] >= 0
          and isinstance(v["OUTPUT_RENAME"], dict) and all(isinstance(a, str) and isinstance(b, str) and b for a, b in v["OUTPUT_RENAME"].items())
          and isinstance(v["LOG_REWRITE"], list) and all(isinstance(p, list) and len(p) == 2 and all(isinstance(s, str) for s in p) for p in v["LOG_REWRITE"]))
    if not ok:
        return None, book.name, "冊值型別不對"
    return {"period": v["YF_HISTORY_PERIOD"], "early": v["YF_HISTORY_PERIOD_EARLY"], "early_days": v["YF_HISTORY_EARLY_DAYS"],
            "rename": dict(v["OUTPUT_RENAME"]), "log": [tuple(p) for p in v["LOG_REWRITE"]]}, book.name, ""


CFG, CFG_BOOK, CFG_WHY = load_cfg()


def history_period(cfg: dict, today: date | None = None) -> str:
    d = today or date.today()
    return cfg["early"] if d.timetuple().tm_yday <= cfg["early_days"] else cfg["period"]


def rewrite(msg: str, pairs) -> str:
    for a, b in pairs:
        msg = msg.replace(a, b)
    return msg


def _log(level: str, msg: str):
    return _BASE_LOG(level, rewrite(str(msg), CFG["log"] if CFG else ()))


def wrap_save(om, rename: dict):
    """把 OutputManager.save 的表名照對照表換掉(parquet / DuckDB / CSV 同名);回原本的 save。"""
    orig = om.save

    def save(name, df, *a, **k):
        return orig(rename.get(name, name), df, *a, **k)

    om.save = save
    return orig


def rename_results(results: dict, rename: dict) -> dict:
    for old, new in rename.items():
        if old in results:
            results[new] = results.pop(old)
    return results


class YTDMcapCalculator(_BASE_CALC):
    """YTD 報酬 · 市值 · 最新價量(SMA / 均量 批720 已停;本版只換名,算法照前版)。"""


class TWFullMarketEngine(_BASE_ENGINE):
    """前版管線照跑;只換輸出表名、歷史期間與畫面字樣(見檔頭 ①–④)。"""

    def __init__(self, *a, **k):
        if CFG is None:
            raise RuntimeError(f"{TAG}:參數冊不齊({CFG_WHY})— fail closed")
        super().__init__(*a, **k)
        if self.output_mgr is not None:
            wrap_save(self.output_mgr, CFG["rename"])

    def run(self) -> int:
        B.YF_HISTORY_PERIOD = history_period(CFG)
        rc = super().run()
        rename_results(self.save_results, CFG["rename"])
        return rc

    def show_header(self):
        hist = "⏭️ skip" if self.no_history else f"✅ period={B.YF_HISTORY_PERIOD}(YTD · 市值)"
        info = f"""
🎯 VDF MDL004 · TW Full Market Engine v{self.VERSION} · {TAG}

🔒 SSOT Regex      : {B.TW_TICKER_REGEX}
📁 Output dir      : {Path(B.BASE_DIR) / B.OUTPUT_DIR}
🎛️  Max tickers    : {self.max_n or '全市場 ~1,900'}
🌐 YF bulk batch   : {B.YF_BULK_BATCH_SIZE} 檔/批 · {B.YF_BULK_WORKERS} workers
💼 YF consensus    : {'⏭️ skip' if self.no_consensus else f'{B.YF_INFO_WORKERS} workers'}
📊 History         : {hist}
💾 Output formats  : Parquet={B.OUTPUT_PARQUET} · DuckDB={B.OUTPUT_DUCKDB} · CSV={B.OUTPUT_CSV} · JSON={B.OUTPUT_JSON}
"""
        if B.RICH_AVAILABLE:
            B.console.print(B.Panel(info.strip(), title="[bold blue]🇹🇼 VDF MDL004 · TW Full Market[/bold blue]", border_style="blue"))
        else:
            print(info)

    def _print_rich_summary(self):
        rename_results(self.save_results, CFG["rename"])
        if not B.RICH_AVAILABLE:
            return self._plain_summary()
        pd, Table, box, Panel, console = B.pd, B.Table, B.box, B.Panel, B.console
        elapsed = round(B.time.time() - self.start_time, 2)
        console.rule("[bold cyan]🎯 VDF MDL004 · TW Full Market · Summary Matrix[/bold cyan]")

        t = Table(title="🚀 [bold]1. Pipeline Steps[/bold]", box=box.ROUNDED, header_style="bold magenta")
        t.add_column("Step", style="cyan", width=24)
        t.add_column("Source", style="yellow", width=16)
        t.add_column("Result", style="green", width=14, justify="right")
        t.add_column("Status", style="green", width=10, justify="center")
        t.add_row("1 · Daily Quote", "TWSE+TPEX", f"{len(self.df_quote) if self.df_quote is not None else 0:,} 檔",
                  "✅" if self.df_quote is not None and not self.df_quote.empty else "❌")
        t.add_row("2 · YF History", "yfinance bulk",
                  f"{self.yf_history.stats['tickers_ok']:,} OK" if not self.no_history else "⏭️ skipped",
                  "✅" if (not self.no_history and self.yf_history.stats['tickers_ok'] > 0) else "⏭️")
        t.add_row("3 · YF Consensus", "yfinance info",
                  f"{self.yf_consensus.stats['ok']:,} OK" if not self.no_consensus else "⏭️ skipped",
                  "✅" if (not self.no_consensus and self.yf_consensus.stats['ok'] > 0) else "⏭️")
        t.add_row("4 · FactSet stub", "stub", f"{self.fs_consensus.stats['ok']:,} stub", "⏭️")
        t.add_row("5 · Calc YTD/MCap", "internal", f"{len(self.df_calc) if self.df_calc is not None else 0:,} 行",
                  "✅" if self.df_calc is not None and not self.df_calc.empty else "❌")
        console.print(t)

        if self.df_final is not None and not self.df_final.empty:
            t = Table(title=f"📋 [bold]2. Final Schema ({len(self.df_final.columns)} cols)[/bold]", box=box.ROUNDED, header_style="bold magenta")
            t.add_column("Group", style="cyan", width=14)
            t.add_column("Columns", style="yellow", width=72)
            groups = {
                "Identity": ["ticker", "code", "yf_ticker", "name", "market"],
                "Daily": ["open", "high", "low", "close", "change", "volume", "turnover", "transactions", "adj_close"],
                "YTD": ["ytd_pct"],
                "MarketCap": ["market_cap", "shares_outstanding"],
                "YF Cons": ["target_mean", "target_median", "target_high", "target_low", "num_analysts", "recommendation",
                            "trailing_pe", "forward_pe", "dividend_rate", "dividend_yield"],
                "FactSet": ["fs_target_mean", "fs_target_median", "fs_num_analysts"],
            }
            for grp, cols in groups.items():
                present = [c for c in cols if c in self.df_final.columns]
                if present:
                    t.add_row(grp, ", ".join(present)[:70])
            console.print(t)

            top = self.df_final.head(8)
            t = Table(title=f"📊 [bold]3. Sample Snapshot (top {len(top)})[/bold]", box=box.ROUNDED, header_style="bold magenta")
            for name, style, width in (("Code", "cyan", 8), ("Name", "yellow", 14), ("Mkt", "green", 6), ("Close", "green", 10),
                                       ("Volume", "green", 12), ("MCap", "green", 12), ("YTD%", "yellow", 8), ("TgtMean", "yellow", 10)):
                t.add_column(name, style=style, width=width, justify="left" if name in ("Code", "Name", "Mkt") else "right")

            def f(v, dec=2):
                if v is None or pd.isna(v):
                    return "—"
                try:
                    if abs(v) > 1e9:
                        return f"{v / 1e9:.1f}B"
                    if abs(v) > 1e6:
                        return f"{v / 1e6:.1f}M"
                    if abs(v) > 1e3:
                        return f"{v / 1e3:.1f}K"
                    return f"{v:.{dec}f}"
                except Exception:  # noqa: BLE001
                    return "—"
            for r in top.to_dict("records"):
                t.add_row(str(r.get("code", "")), str(r.get("name", ""))[:12], str(r.get("market", "")),
                          f(r.get("close") or r.get("adj_close")), f(r.get("volume")), f(r.get("market_cap")),
                          f(r.get("ytd_pct"), 1), f(r.get("target_mean")))
            console.print(t)

        if self.save_results:
            t = Table(title="💾 [bold]4. Multi-Format Output[/bold]", box=box.ROUNDED, header_style="bold magenta")
            t.add_column("Table", style="cyan", width=30)
            t.add_column("Rows", style="green", width=10, justify="right")
            for col in ("Parquet", "CSV", "JSON", "DuckDB"):
                t.add_column(col, style="yellow", width=10 if col == "Parquet" else 8, justify="center")
            for tbl, info in self.save_results.items():
                fmts = {o.get("format"): ("✅" if "error" not in o else "❌") for o in info.get("outputs", [])}
                t.add_row(tbl, f"{info['rows']:,}", fmts.get("parquet", "—"), fmts.get("csv", "—"), fmts.get("json", "—"), fmts.get("duckdb", "—"))
            console.print(t)

        n_total = len(self.df_quote) if self.df_quote is not None else 0
        n_final_rows = len(self.df_final) if self.df_final is not None else 0
        n_final_cols = len(self.df_final.columns) if self.df_final is not None else 0
        overall = ("[bold green]✅ Pipeline 全綠[/bold green]" if n_total > 0 and n_final_rows > 0 else "[bold yellow]⚠️ 部分管道異常[/bold yellow]")
        summary = (
            f"[bold]Universe[/bold]        : {n_total:,} 檔 (TWSE+TPEX)\n"
            f"[bold]YF History[/bold]      : {self.yf_history.stats.get('tickers_ok', 0):,} 檔 OK(period={B.YF_HISTORY_PERIOD})\n"
            f"[bold]YF Consensus[/bold]    : {self.yf_consensus.stats.get('ok', 0):,} 檔 OK\n"
            f"[bold]Final shape[/bold]     : {n_final_rows:,} × {n_final_cols} cols\n"
            f"[bold]Output tables[/bold]   : {len(self.save_results)}\n"
            f"[bold]耗時[/bold]            : {elapsed} 秒\n\n{overall}"
        )
        console.print(Panel.fit(summary, title="[bold cyan]🎯 整體狀態[/bold cyan]", border_style="cyan"))


# 掛到本體(前版 main / main_governed 以模組全域名稱建引擎、算指標、寫日誌 → 跑的是本版)
B.TWFullMarketEngine = TWFullMarketEngine
B.SMAVolMcapCalculator = YTDMcapCalculator
if CFG is not None:
    B._log = _log


def selftest() -> int:
    global CFG
    rc_prior = PRIOR.selftest()                                 # v0104(→ v0103 → v0102 子行程)照跑
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print(f"[計] {TAG} 薄尾加檢開始(零網路 · 暫存夾造資料)", flush=True)
    chk("S1 參數冊尾版五鍵讀得到:ytd · 年初 1mo · 10 天 · sma_avgvol_mcap → ytd_mcap · 兩行換字",
        CFG is not None and CFG["period"] == "ytd" and CFG["early"] == "1mo" and CFG["early_days"] == 10
        and CFG["rename"].get("sma_avgvol_mcap") == "ytd_mcap" and len(CFG["log"]) == 2, (CFG_BOOK, CFG_WHY))
    with tempfile.TemporaryDirectory(prefix="mdl004_105_") as td:
        none, _, why0 = load_cfg((Path(td),))
        bk = Path(td) / "VDF_Unified_Params_v0999.json"
        bk.write_text(json.dumps({"engine_params": {FAMILY: {"YF_HISTORY_PERIOD": {"value": "ytd"}}}}), encoding="utf-8")
        part, _, why1 = load_cfg((Path(td),))
        good = {k: {"value": v} for k, v in (("YF_HISTORY_PERIOD", "ytd"), ("YF_HISTORY_PERIOD_EARLY", "1mo"), ("YF_HISTORY_EARLY_DAYS", "x"),
                                            ("OUTPUT_RENAME", {"a": "b"}), ("LOG_REWRITE", []))}
        bk.write_text(json.dumps({"engine_params": {FAMILY: good}}), encoding="utf-8")
        badtype, _, why2 = load_cfg((Path(td),))
    chk("S2 fail closed:沒冊 · 缺鍵 · 型別不對 都回 None", none is None and part is None and badtype is None, (why0, why1, why2))
    cfg = {"period": "ytd", "early": "1mo", "early_days": 10}
    chk("S3 歷史期間:1/5 → 1mo · 1/10 → 1mo · 1/11 → ytd · 6/1 → ytd",
        [history_period(cfg, date(2027, 1, 5)), history_period(cfg, date(2027, 1, 10)), history_period(cfg, date(2027, 1, 11)),
         history_period(cfg, date(2026, 6, 1))] == ["1mo", "1mo", "ytd", "ytd"])
    pd = B.pd
    hist = pd.DataFrame({"date": pd.to_datetime(["2026-01-02", "2026-06-01", "2026-12-03"]), "Close": [100.0, 110.0, 120.0],
                         "Volume": [1000, 2000, 3000]})
    row = B.SMAVolMcapCalculator.calc_one("2330.TW", hist, shares_outstanding=10.0)
    chk("S4 本體掛上新名:引擎 / 計算類別是本版 · YTD 20% · 市值 1200 · 沒有任何 sma_ / avg_vol_ 欄",
        B.TWFullMarketEngine is TWFullMarketEngine and B.SMAVolMcapCalculator is YTDMcapCalculator
        and abs(row["ytd_pct"] - 20.0) < 1e-9 and row["market_cap"] == 1200.0
        and not any(k.startswith(("sma_", "avg_vol_")) for k in row), row)

    class _OM:
        def __init__(self):
            self.names = []

        def save(self, name, df):
            self.names.append(name)
            return {"rows": 1, "outputs": [{"format": "parquet"}]}
    om = _OM()
    wrap_save(om, {"sma_avgvol_mcap": "ytd_mcap"})
    om.save("sma_avgvol_mcap", None)
    om.save("raw_quote", None)
    res = rename_results({"sma_avgvol_mcap": 1, "raw_quote": 2}, {"sma_avgvol_mcap": "ytd_mcap"})
    chk("S5 輸出換名:存檔名 ytd_mcap · 其他表名不動 · 結果表的鍵也換", om.names == ["ytd_mcap", "raw_quote"] and res == {"raw_quote": 2, "ytd_mcap": 1}, (om.names, res))

    if B.RICH_AVAILABLE:
        eng = object.__new__(TWFullMarketEngine)
        S = type("S", (), {})
        eng.start_time = B.time.time()
        eng.no_history = eng.no_consensus = False
        eng.yf_history, eng.yf_consensus, eng.fs_consensus = S(), S(), S()
        eng.yf_history.stats, eng.yf_consensus.stats, eng.fs_consensus.stats = {"tickers_ok": 1}, {"ok": 1}, {"ok": 0}
        eng.df_quote = pd.DataFrame({"code": ["2330"]})
        eng.df_calc = pd.DataFrame({"yf_ticker": ["2330.TW"]})
        eng.df_final = pd.DataFrame({"code": ["2330"], "name": ["台積電"], "market": ["TWSE"], "close": [120.0], "volume": [3000],
                                     "market_cap": [1200.0], "ytd_pct": [20.0], "target_mean": [150.0]})
        eng.save_results = {"sma_avgvol_mcap": {"rows": 1, "outputs": [{"format": "parquet"}]}}
        keep = B.console
        B.console = B.Console(width=200, record=True, file=io.StringIO())
        try:
            eng._print_rich_summary()
            txt = B.console.export_text()
        finally:
            B.console = keep
        line = next((s for s in txt.splitlines() if "2330" in s and "TWSE" in s), "")
        hdr = next((s for s in txt.splitlines() if "YTD%" in s), "")
        chk("S6 摘要表:沒有 SMA 字樣 · YTD% 值 20.0 落在 YTD% 欄 · 輸出表顯示 ytd_mcap",
            "SMA" not in txt and "ytd_mcap" in txt and "sma_avgvol" not in txt and hdr and line
            and [c.strip() for c in hdr.split("│")].index("YTD%") == [c.strip() for c in line.split("│")].index("20.0"), (hdr, line))
    else:
        chk("S6 摘要表(rich 不在 → 跳過,照實列)", True)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        keep_rich, B.RICH_AVAILABLE = B.RICH_AVAILABLE, False
        try:
            B._log("INFO", "Step 5/5: Calculate SMA / AvgVol / MarketCap / YTD")
            B._log("WARN", "Step 2/5: --no-history specified, SMA/AvgVol will be NaN")
        finally:
            B.RICH_AVAILABLE = keep_rich
    chk("S7 前版 run() 日誌經本體 _log 換字:沒有 SMA", "SMA" not in buf.getvalue() and "YTD / MarketCap" in buf.getvalue(), buf.getvalue())

    seen = {}
    keep_run = _BASE_ENGINE.run
    _BASE_ENGINE.run = lambda self: seen.update(p=B.YF_HISTORY_PERIOD) or 0
    try:
        eng2 = object.__new__(TWFullMarketEngine)
        eng2.save_results = {"sma_avgvol_mcap": 1}
        rc2 = eng2.run()
    finally:
        _BASE_ENGINE.run = keep_run
    chk("S8 run():先設本體歷史期間再跑前版管線 · 跑完結果表鍵換名", rc2 == 0 and seen.get("p") == history_period(CFG)
        and eng2.save_results == {"ytd_mcap": 1}, (seen, eng2.save_results))
    keep_cfg = CFG
    CFG = None
    try:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc3 = main(["--offline-probe"])
        try:
            TWFullMarketEngine()
            raised = False
        except RuntimeError:
            raised = True
    finally:
        CFG = keep_cfg
    chk("S9 冊不齊:main 回 rc 3 不建引擎 · 直接建引擎丟例外", rc3 == 3 and raised, (rc3, raised))
    src = Path(__file__).read_text(encoding="utf-8")
    keep_base = vars(B)["BASE_DIR"]
    with tempfile.TemporaryDirectory() as td:
        try:
            r_off = apply_fetch_home("__main__", Path(td))
            same = vars(B)["BASE_DIR"] == keep_base
            r_on = apply_fetch_home(FETCH_BODY_NAME, Path(td))
            chk("S11 擷取子行程(__vdf_fetch_body__)裡本體 BASE_DIR = --home;直接跑不動(PR #876 P1)",
                r_off is None and same and r_on == Path(td) and B.BASE_DIR == str(Path(td)) and FETCH_HOME is None, B.BASE_DIR)
        finally:
            vars(B)["BASE_DIR"] = keep_base
    keep_net = {id(m): vars(m).get("_via_net") for m in chain_modules()}

    class _Fake:
        def gate_state(self):
            return {"open": True}

    fake = _Fake()
    try:
        n_same = forward_net(_OWN_VIA_NET)
        n = forward_net(lambda: fake)
        chk("S12 擷取系統換上的網路替身往下交到 v0102 本體:本體 net_consent() 讀到替身的開閘(PR #876 P2)· 沒換不動",
            n_same == 0 and n >= 1 and B.net_consent() is True and len(chain_modules()) >= 3 and chain_modules()[-1] is B, n)
    finally:
        for m in chain_modules():
            if keep_net.get(id(m)) is not None:
                vars(m)["_via_net"] = keep_net[id(m)]
    chk("S10 加速器真的載到 · 第 3 行標記 · 網路橋在 · 不碰 TA-Lib · 不用 iterrows",
        VIA_ACCEL is not None and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and VIA_NET_TOOL_PATH is not None
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M) and ".iter" + "rows(" not in src)
    good = rc_prior == 0 and all(ok)
    print(f"[計] {TAG} 自測 本版 {sum(ok)}/{len(ok)} · 前版 v0104 {'PASS' if rc_prior == 0 else 'FAIL'} · 合計 {'PASS' if good else 'FAIL'}", flush=True)
    return 0 if good else 1


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        return selftest()
    if CFG is None:
        print(f"  [FAIL-CLOSED] {TAG}:參數冊不齊({CFG_BOOK or '—'} · {CFG_WHY});不建引擎、不發請求 · rc 3", flush=True)
        return 3
    forward_net(globals().get("_via_net"))
    return PRIOR.main(args)


def forward_net(fn) -> int:
    """擷取系統把本檔的 _via_net 換成替身(fixture 測試)時,同一個替身往下交給前版鏈:閘況判定在 v0102 本體的
    net_consent() 裡,它讀的是本體自己的 _via_net(PR #876 Codex P2)。沒被換 = 不動;回交出去的層數。"""
    if fn is None or fn is _OWN_VIA_NET:
        return 0
    n = 0
    for m in chain_modules():
        if "_via_net" in vars(m):
            vars(m)["_via_net"] = fn
            n += 1
    return n


_OWN_VIA_NET = _via_net


if __name__ == "__main__":
    raise SystemExit(main())
