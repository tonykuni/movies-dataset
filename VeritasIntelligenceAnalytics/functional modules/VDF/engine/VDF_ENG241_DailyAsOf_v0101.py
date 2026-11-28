#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG241_DailyAsOf v0101 — 薄尾(v0100 一字不動):認 factset_earnings 的日期欄 published;一個來源壞了不拖垮其他來源

2026-11-28 主機實跑(操作員貼回):
  ValueError: gl__factset_earnings: 找不到日期欄(候選 ('date', 'as_of', 'asof', 'obs_date', 'report_date', 'trade_date', 'Date', '日期'))
  表頭冊 gl_factset_earnings 的欄是 published · metric · period · value · source · flag(ENG055 v0118:1038 upsert 鍵 published+metric+period+value),
  日期欄叫 published(FactSet Earnings Insight 的發布日),v0100 的候選清單沒有它 → 整個 run 在第三個來源丟例外,前兩個來源也沒寫出來。
本版三件:
  ⓪ to_long 的 melt 值欄改用暫名 _val(factset_earnings 本身有一欄叫 value,v0100 的 melt(value_name="value") 會丟 ValueError;
     本版自測用主機那張表的形狀先重現)
  ⓪b 預設三個來源明定穩定序列鍵(SERIES_KEYS):factset = metric+period · sentiment = index · proxy = symbol;
     文章網址(source)· 出處標記(flag)· 評級文字(rating)不進序列鍵(#786 Codex P2:每篇文章各成一條序列)
  ① 日期候選加 published(排在最後:前面任何一欄命中就照舊用前面的)
  ② run 逐來源接住「找不到日期欄」這類資料形狀錯:該來源記 NO_DATE(點名、帶欄名),其他來源照轉照寫;有 NO_DATE 時 rc 2(黃),不假綠
其餘全照 v0100(as-of 向後取值 · 不內插 · 不前視 · STALE 上限 · 原子替換)。
用法同 v0100:run [--home DIR] [--start 2018-01-01] [--end YYYY-MM-DD] [--sources a,b] [--dry] | --list | --selftest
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
import importlib.util
import re
import sys
from pathlib import Path

VERSION = "v0101"
FAMILY = "VDF_ENG241_DailyAsOf"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve()


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0101", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
_ORIG = {"DATE_CANDIDATES": PRIOR.DATE_CANDIDATES, "run": PRIOR.run, "to_long": PRIOR.to_long, "TAG": PRIOR.TAG}
DATE_CANDIDATES = tuple(_ORIG["DATE_CANDIDATES"]) + ("published",)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# 每個預設來源的穩定序列鍵(表頭冊 gl_sentiment_daily · gl_index_valuation_proxy · gl_factset_earnings 的身分欄)。
# 不在這張表的來源照 v0100:非數值欄全當鍵。#786 Codex P2:factset 的 source 是文章網址、flag 是出處標記,
# sentiment 的 rating 是分數的文字標籤 —— 當成鍵會讓同一條序列每篇文章 / 每次評級變動就斷成新序列(各自只剩一筆 → IRR → STALE)。
SERIES_KEYS = {
    "gl__sentiment_daily": ("index",),
    "gl__index_valuation_proxy": ("symbol",),
    "gl__factset_earnings": ("metric", "period"),
}


def to_long(df, dataset: str):
    """同 v0100 的寬→長,只改一處:melt 的值欄用暫名 _val 再改回 value。
    主機實錄:gl__factset_earnings 本身就有一欄叫 value → v0100 的 melt(value_name="value") 丟 ValueError。"""
    import pandas as pd
    dcol = next((c for c in PRIOR.DATE_CANDIDATES if c in df.columns), None)
    if dcol is None:
        raise ValueError(f"{dataset}: 找不到日期欄(候選 {PRIOR.DATE_CANDIDATES})")
    d = df.copy()
    d["_date"] = pd.to_datetime(d[dcol], errors="coerce").dt.normalize()
    d = d[d["_date"].notna()]
    num = [c for c in d.columns if c not in (dcol, "_date") and pd.api.types.is_numeric_dtype(d[c])]
    spec = SERIES_KEYS.get(dataset)
    if spec is not None:                                 # 冊上來源:只用穩定的身分欄當序列鍵;出處欄(文章網址 · 標記 · 評級文字)不進鍵
        keys = [c for c in spec if c in d.columns]
    else:
        keys = [c for c in d.columns if c not in (dcol, "_date") and c not in num]
    if not num:
        return pd.DataFrame(columns=["date", "series_id", "dataset", "value"])
    long = d.melt(id_vars=["_date"] + keys, value_vars=num, var_name="_col", value_name="_val")
    long = long[long["_val"].notna()]
    parts = [long[k].astype(str).radd(f"{k}=") for k in keys] + [long["_col"].astype(str)]
    sid = pd.Series([dataset] * len(long), index=long.index).str.cat(parts, sep="|")
    out = pd.DataFrame({"date": long["_date"], "series_id": sid, "dataset": dataset, "value": long["_val"].astype(float)})
    return out.sort_values(["series_id", "date"]).drop_duplicates(["series_id", "date"], keep="last")


def run(home, start: str, end: str, sources: list, dry: bool) -> int:
    import pandas as pd
    if not (PRIOR.DATE_RX.match(start) and PRIOR.DATE_RX.match(end)):
        print(f"[FAIL] 日期格式錯:start={start} end={end}")
        return 2
    if home is None or not home.exists():
        print(f"[FAIL] 資料家不在:{home}(設 VDF_DATA_HOME 或 --home)")
        return 2
    longs, report = [], []
    for name in sources:
        p = home / f"{name}.parquet"
        if not p.exists():
            report.append((name, "MISSING", 0, 0, ""))
            continue
        df = pd.read_parquet(p)
        try:
            lg = PRIOR.to_long(df, name)
        except ValueError as exc:                        # 資料形狀錯(找不到日期欄):點名這個來源,其他照轉
            report.append((name, "NO_DATE", len(df), 0, f"欄 {list(df.columns)[:12]} · {exc}"))
            continue
        longs.append(lg)
        report.append((name, "OK", len(df), lg["series_id"].nunique(), ""))
    for name, st, n, s, note in report:
        print(f"  [來源] {name:30} {st:8} 列 {n:>8} · 序列 {s}" + (f" · {note[:220]}" if note else ""))
    bad = [r[0] for r in report if r[1] == "NO_DATE"]
    if not longs:
        print("[FAIL] 沒有任何來源可轉" + (f"(NO_DATE:{', '.join(bad)})" if bad else ""))
        return 1
    daily = PRIOR.expand_daily(pd.concat(longs, ignore_index=True), start, end)
    by = daily.groupby("status").size().to_dict()
    print(f"  [日資料] {len(daily)} 列 · 序列 {daily['series_id'].nunique()} · {by} · "
          f"{daily['date'].min().date() if len(daily) else '-'} → {daily['date'].max().date() if len(daily) else '-'}")
    if dry:
        print("  [乾跑] 不寫檔")
        return 2 if bad else 0
    out = home / f"{PRIOR.OUT_NAME}.parquet"
    PRIOR.write_parquet_atomic(daily, out)
    print(f"  [寫入] {out.name}(ZSTD · 原子替換)" + (f" · 黃:{', '.join(bad)} 沒轉(NO_DATE)" if bad else ""))
    return 2 if bad else 0


def install():
    PRIOR.DATE_CANDIDATES = DATE_CANDIDATES
    PRIOR.run = run
    PRIOR.to_long = to_long
    PRIOR.TAG = TAG


def uninstall():
    PRIOR.DATE_CANDIDATES = _ORIG["DATE_CANDIDATES"]
    PRIOR.run = _ORIG["run"]
    PRIOR.to_long = _ORIG["to_long"]
    PRIOR.TAG = _ORIG["TAG"]


install()


def _raises(fn, df) -> bool:
    saved = PRIOR.DATE_CANDIDATES
    PRIOR.DATE_CANDIDATES = DATE_CANDIDATES                 # 兩邊都給 published,只比 melt 那一步
    try:
        fn(df, "gl__factset_earnings")
        return False
    except ValueError:
        return True
    finally:
        PRIOR.DATE_CANDIDATES = saved


def selftest() -> int:
    import contextlib
    import io
    import shutil
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        note = "" if note is None else str(note)
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + note[:300]) if note and not cond else ''}", flush=True)

    buf = io.StringIO()
    uninstall()
    try:
        with contextlib.redirect_stdout(buf):
            rc0 = PRIOR.selftest()
    finally:
        install()
    print(f"=== {TAG} · 薄尾自測(暫存夾 · 零網路)===", flush=True)
    chk("⓪ 前版 %s 自測照過" % PRIOR_PATH.name, rc0 == 0, buf.getvalue()[-300:])
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    try:
        import pandas as pd
        td = Path(tempfile.mkdtemp(prefix="vdf_eng241_v0101_"))
        try:
            fs = pd.DataFrame({"published": ["2026-11-14", "2026-11-21"], "metric": ["fwd_pe"] * 2, "period": ["SP500"] * 2,
                               "value": [22.1, 22.4], "source": ["https://ex.test/a1", "https://ex.test/a2"], "flag": ["PRESS_RELEASE"] * 2})
            lg = PRIOR.to_long(fs, "gl__factset_earnings")
            chk("② factset_earnings 用 published 當日期欄(主機實錄的那張表形狀)", len(lg) == 2
                and lg["series_id"].str.startswith("gl__factset_earnings|metric=fwd_pe|period=SP500").all(), lg)
            both = pd.DataFrame({"date": ["2026-01-02"], "published": ["2026-01-09"], "x": [1.0]})
            chk("②a 兩篇不同網址的文章 → 同一條序列(metric+period),不是兩條;series_id 不含網址",
                lg["series_id"].nunique() == 1 and not lg["series_id"].str.contains("ex.test").any()
                and lg["series_id"].iloc[0] == "gl__factset_earnings|metric=fwd_pe|period=SP500|value", lg["series_id"].tolist())
            sen = pd.DataFrame({"date": ["2026-01-05", "2026-01-06"], "index": ["CNN_FEAR_GREED"] * 2,
                                "score": [24.0, 61.0], "rating": ["extreme fear", "greed"]})
            chk("②c 情緒評級文字變了仍是同一條序列(rating 不進鍵)",
                PRIOR.to_long(sen, "gl__sentiment_daily")["series_id"].nunique() == 1)
            d_fs = PRIOR.expand_daily(pd.concat([PRIOR.to_long(fs.assign(published=["2026-01-09", "2026-01-16"]), "gl__factset_earnings")]),
                                      "2026-01-09", "2026-01-23")
            chk("②d 週發布 → 推頻 W、兩篇之間沿用(ASOF_FFILL),不是每篇各一筆就 STALE",
                set(d_fs["source_freq"]) == {"W"} and "ASOF_FFILL" in set(d_fs["status"]) and d_fs["series_id"].nunique() == 1,
                d_fs[["date", "status", "source_freq"]].head(8).to_string())
            chk("②b 前版 to_long 對同一張表丟 ValueError(重現主機下一個會撞的錯);本版不會",
                _raises(_ORIG["to_long"], fs) and not _raises(PRIOR.to_long, fs))
            chk("③ date 與 published 都在 → 照舊用 date(候選順序不變)", str(PRIOR.to_long(both, "t")["date"].iloc[0].date()) == "2026-01-02")
            home = td / "home"
            home.mkdir()
            pd.DataFrame({"date": ["2026-01-01", "2026-01-08"], "index": ["AAII"] * 2, "bullish": [40.0, 35.0]}).to_parquet(
                home / "gl__sentiment_daily.parquet", index=False)
            pd.DataFrame({"when": ["2026-01-01"], "v": [1.0]}).to_parquet(home / "gl__index_valuation_proxy.parquet", index=False)
            fs.assign(published=["2026-01-09", "2026-01-16"]).to_parquet(home / "gl__factset_earnings.parquet", index=False)
            out_buf = io.StringIO()
            with contextlib.redirect_stdout(out_buf):
                rc = run(home, "2025-12-01", "2026-01-31", PRIOR.DEFAULT_SOURCES, dry=False)
            out = pd.read_parquet(home / f"{PRIOR.OUT_NAME}.parquet")
            text = out_buf.getvalue()
            chk("④ 一個來源找不到日期欄 → 點名 NO_DATE、其他兩個照轉照寫、rc 2(黃,不假綠)",
                rc == 2 and "NO_DATE" in text and "gl__index_valuation_proxy" in text
                and out["series_id"].str.startswith("gl__sentiment_daily").any() and out["series_id"].str.startswith("gl__factset_earnings").any(), text[-400:])
            with contextlib.redirect_stdout(io.StringIO()):
                rc_main = PRIOR.main.__globals__["run"] is run
            chk("⑤ v0100 的 main 走本版 run(命令列 run 也用到新判法)", rc_main)
        finally:
            shutil.rmtree(td, ignore_errors=True)
    except ImportError:
        print("  [SKIP] ②–⑤ 需 pandas / pyarrow(本機缺件)→ 黃", flush=True)
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    chk("⑥ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in pub), f"{len(pub)} 支")
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    sys.argv = [sys.argv[0]] + a
    return PRIOR.main()


if __name__ == "__main__":
    sys.exit(main())
