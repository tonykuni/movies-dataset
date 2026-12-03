#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VRN_ENG402 FinAlignCheck v0101 — v0100 薄尾(v0100 一字不動):收編 InvestmentRegexPattern_VALIDATED 正則 · 開頁照實 · schema 回貼包

緣由(操作員 2026-12-03 主機實跑 v0100 + 附檔 InvestmentRegexPattern_VALIDATED.py):
  主機 11905 列只對上 7284(61%)、4621 列(474 種列標)沒對上;頁沒開(收據「開頁 None」)。
  附檔 = 倉內 VRN 現役件 functional modules/VRN/InvestmentRegexPattern_VALIDATED.py 的 v3.0 原文(倉內版只多加速器橋),
  141 個 PatternDef · 499 條正則,v0100 沒用到它。
本版三件:
  ① 第二段比對:冊內字面(resolve · exact · strip)比不到時,才用正則。正則從那支檔用語法樹讀出(不 import、不執行),
     旗標同來源(IGNORECASE | UNICODE),但用 fullmatch(整個列標吻合;來源用 search 會讓「現金」吃到「現金股利」)。
     來源鍵 → 標準鍵的對照在冊 VRN_FinLexicon_SSOT v0111 的 regex_source.map(141/141)。
     一個列標吻合兩個以上不等價標準鍵 → 不對(算沒對上,另記 regex_ambiguous,不猜)。字面比得到的列不被正則覆蓋。
  ② 開頁照實:v0100 在 VIA_NO_OPEN=1 時收據寫 None(看不出為什麼沒開)。本版寫原因(skipped:VIA_NO_OPEN=1 · skipped:--no-open);
     --open 蓋過環境變數;Windows 上 webbrowser 開不了再用 os.startfile。
  ③ schema 回貼包 VRN2_FinAlign_SchemaPack_latest.txt:只有列標名 · 次數 · 驗算式 · 標準鍵(沒有代號 · 檔名 · 數值),
     主機跑完可以貼回(資料邊界:能離開本機的只有程式碼結構與 schema)。
裁定甲:本版自測驗本版 + 直接前版 v0100(子行程跑它的 --selftest)。不連網 · 自測只寫暫存夾 · 不碰 TA-Lib。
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

import argparse
import ast
import collections
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path

VERSION = "v0101"
STEM = "VRN_ENG402_FinAlignCheck"
HERE = Path(__file__).resolve().parent
PRIOR_SHA256 = "2f0f64ac8f7335f1d2bc"   # v0100 發布時位元組 SHA-256 前 20 碼(交接收據 C-vrn-finalign-v0100)
IRP_FILE = HERE / "InvestmentRegexPattern_VALIDATED.py"
PACK_NAME = "VRN2_FinAlign_SchemaPack_latest.txt"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
PRIOR.VERSION = VERSION                     # 收據 · 頁 · 印出的引擎版本 = 本版(前版檔不動)
Lexicon = PRIOR.Lexicon
_LOOKUP_V0100 = PRIOR.Lexicon.lookup
_WRITE_V0100 = PRIOR._write


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# ── ① 正則第二段 ─────────────────────────────────────────────────────────────
def load_irp(path=None) -> dict:
    """語法樹讀 PatternDef(不 import、不執行)→ {來源鍵: [pattern 字串…]}。檔不在 / 讀不了 = {}。"""
    try:
        tree = ast.parse(Path(path or IRP_FILE).read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 — 讀不了 = 沒有第二段(照 v0100 算,不假綠)
        return {}
    out = {}
    for n in tree.body:
        if not (isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict)):
            continue
        for k, v in zip(n.value.keys, n.value.values):
            if isinstance(k, ast.Constant) and isinstance(v, ast.Call) and getattr(v.func, "id", "") == "PatternDef":
                for kw in v.keywords:
                    if kw.arg == "patterns" and isinstance(kw.value, (ast.List, ast.Tuple)):
                        out[k.value] = [e.value for e in kw.value.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return out


def regex_table(lex, irp: dict) -> tuple:
    """(rx 清單 [(編好的 pattern, 代表鍵)], 編不起來的數)。對照取冊的 regex_source.map;冊沒對照的來源鍵不用。"""
    m = ((lex.book.get("regex_source") or {}).get("map") or {})
    table, bad = [], 0
    for key, pats in irp.items():
        std = m.get(key)
        if not std:
            continue
        for p in pats:
            try:
                table.append((re.compile(p, re.IGNORECASE | re.UNICODE), lex.rep(std)))
            except re.error:
                bad += 1
    return table, bad


def _lookup(self, label):
    std, how, cand = _LOOKUP_V0100(self, label)
    if how != "miss":
        return std, how, cand
    rx = getattr(self, "_rx", None)
    if rx is None:
        rx, self._rx_bad = regex_table(self, load_irp())
        self._rx = rx
        self._rx_amb = collections.Counter()
    s1 = str(label or "").strip()
    hits = set()
    for t in {s1, self.strip(s1)}:
        if t:
            hits |= {std2 for p, std2 in rx if p.fullmatch(t)}
    if len(hits) == 1:
        h = next(iter(hits))
        return h, "regex", [h]
    if len(hits) > 1:
        self._rx_amb[(s1, tuple(sorted(hits)))] += 1
    return None, "miss", sorted(hits)


PRIOR.Lexicon.lookup = _lookup


# ── ② 開頁照實 · ③ schema 回貼包 ─────────────────────────────────────────────
_OPEN = {"force": False}


def _open(html: Path, open_page: bool) -> object:
    if not open_page:
        return "skipped:--no-open"
    if os.environ.get("VIA_NO_OPEN") == "1" and not _OPEN["force"]:
        return "skipped:VIA_NO_OPEN=1(加 --open 照開)"
    try:
        if webbrowser.open(html.resolve().as_uri()):
            return True
    except Exception:  # noqa: BLE001
        pass
    if hasattr(os, "startfile"):
        try:
            os.startfile(str(html.resolve()))  # noqa: S606 — Windows 本機開自己剛寫的頁
            return True
        except OSError:
            return False
    return False


def schema_pack(rec: dict, long: list, chk_rows) -> str:
    """只放 schema:列標名 · 次數 · 方式 · 驗算式 · 標準鍵。不放代號 · 檔名 · 數值。"""
    m = rec.get("mapping") or {}
    miss = collections.Counter(x["ITEM"] for x in long if not x.get("STD"))
    rx = collections.Counter((x["ITEM"], x["STD"]) for x in long if x.get("MATCH") == "regex")
    fails = collections.Counter()
    for g in chk_rows or []:
        for r in g.get("results") or []:
            if r.get("state") == "FAIL":
                fails[(r.get("id"), r.get("expr"))] += 1
    ov = collections.Counter((d.get("STD"), d.get("MEASURE"), d.get("KIND"), d.get("SUBKIND")) for d in (rec.get("overlap") or {}).get("disagree_top") or [])
    tn = rec.get("three_numbers") or {}
    lines = [f"# {STEM} {VERSION} schema 回貼包(只有列標 · 標準鍵 · 驗算式 · 次數;沒有代號 · 檔名 · 數值)",
             f"lamp {rec.get('lamp')} · {rec.get('why')}",
             f"三數 應掃 {tn.get('should')} · 已掃 {tn.get('scanned')} · 略過 {len(tn.get('skipped') or [])}",
             f"對上 {m.get('mapped')}/{m.get('rows')} · 方式 {json.dumps(m.get('by_how'), ensure_ascii=False)} · 冊 {rec.get('lexicon')}",
             f"正則第二段 {json.dumps(rec.get('regex_stage'), ensure_ascii=False)}",
             f"驗算 {json.dumps((rec.get('checks') or {}).get('tally'), ensure_ascii=False)}",
             f"重疊不一致 {(rec.get('overlap') or {}).get('disagree')}(前 {sum(ov.values())} 組的鍵)", "", "## 驗算不過(式子 · 組數)"]
    lines += [f"{i}\t{e}\t{n}" for (i, e), n in fails.most_common()] or ["(無)"]
    lines += ["", "## 重疊不一致(標準鍵 · 量 · 期別種類 · 子欄 · 組數)"]
    lines += [f"{a}\t{b}\t{c}\t{d}\t{n}" for (a, b, c, d), n in ov.most_common()] or ["(無)"]
    lines += ["", "## 正則第二段對上的列標(列標 · 標準鍵 · 列數)"]
    lines += [f"{a}\t{b}\t{n}" for (a, b), n in rx.most_common()] or ["(無)"]
    lines += ["", f"## 沒對上的列標(全部 {len(miss)} 種;列標 · 列數)"]
    lines += [f"{a}\t{n}" for a, n in miss.most_common()] or ["(無)"]
    return "\n".join(lines) + "\n"


def _write(rec: dict, long: list, out: Path, chk_rows, open_page: bool) -> dict:
    lex_amb = rec.pop("_rx_amb", None)
    if lex_amb is not None:
        rec["regex_stage"] = lex_amb
    rec = _WRITE_V0100(rec, long, out, chk_rows, False)
    try:
        p = Path(out) / PACK_NAME
        tmp = p.with_suffix(".txt.tmp")
        tmp.write_text(schema_pack(rec, long, chk_rows), encoding="utf-8")
        os.replace(tmp, p)
        rec["schema_pack"] = str(p)
    except OSError as e:
        rec["schema_pack"] = f"error: {e}"
    rec["opened"] = _open(Path(rec["html"]), open_page)
    js = Path(rec.get("json") or Path(out) / "VRN2_FinAlign_latest.json")
    tmp = js.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({k: v for k, v in rec.items() if k != "json"}, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, js)
    return rec


_RUN_V0100 = PRIOR.run


def run(fin=None, out=None, lex_dir=None, via=None, open_page: bool = True) -> dict:
    """v0100 run + 正則第二段統計(用到的冊 · 規則數 · 編不起來 · 一詞多鍵沒對)。"""
    seen = {}

    def _load(folder=HERE / "SSOT"):
        lex, p = _LOAD_V0100(folder)
        seen["lex"] = lex
        return lex, p

    PRIOR.load_lexicon = _load
    stage = {}

    def _w(rec, long, out_, chk_rows, op):
        lex = seen.get("lex")
        if lex is not None:
            rx = getattr(lex, "_rx", None)
            if rx is None:
                rx, lex._rx_bad = regex_table(lex, load_irp())
                lex._rx, lex._rx_amb = rx, collections.Counter()
            amb = getattr(lex, "_rx_amb", collections.Counter())
            stage.update({"source": IRP_FILE.name, "rules": len(rx), "compile_error": getattr(lex, "_rx_bad", 0),
                          "mapped_rows": sum(1 for x in long if x.get("MATCH") == "regex"),
                          "ambiguous_rows": sum(amb.values()),
                          "ambiguous_top": [{"ITEM": i, "std": list(c), "rows": n} for (i, c), n in amb.most_common(10)]})
            rec["_rx_amb"] = stage
        return _write(rec, long, out_, chk_rows, op)

    PRIOR._write = _w
    try:
        kw = {k: v for k, v in (("fin", fin), ("out", out), ("lex_dir", lex_dir), ("via", via)) if v is not None}
        return _RUN_V0100(open_page=open_page, **kw)
    finally:
        PRIOR.load_lexicon, PRIOR._write = _LOAD_V0100, _WRITE_V0100


_LOAD_V0100 = PRIOR.load_lexicon


# ── 自測 ─────────────────────────────────────────────────────────────────────
def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)) if note else ""), flush=True)

    print(f"=== {STEM} {VERSION} 薄尾自測(裁定甲:本版 + 直接前版 v0100;暫存夾造資料 · 不連網)===", flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋執行時載到 · 第 3 行標記 · 不碰 TA-Lib",
        VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M))
    have = hashlib.sha256(PRIOR_PATH.read_bytes()).hexdigest()
    chk("② 前版 v0100 一字不動(SHA 前 20 碼 = 交接收據記的)", PRIOR_PATH.stem.endswith("v0100") and have.startswith(PRIOR_SHA256), have[:20])
    irp = load_irp()
    chk("③ 正則來源用語法樹讀(不 import):141 定義 · 499 條 · 來源模組沒被載入",
        len(irp) == 141 and sum(len(v) for v in irp.values()) == 499
        and not any("InvestmentRegexPattern" in k for k in sys.modules), (len(irp), sum(len(v) for v in irp.values())))
    book = {"rows": [{"std": "cash", "cat": "BS", "zh": ["現金"], "en": []},
                     {"std": "dps", "cat": "IS", "zh": [], "en": ["DPS"]},
                     {"std": "revenue", "cat": "IS", "zh": [], "en": ["Revenue"]},
                     {"std": "sales", "cat": "IS", "zh": [], "en": []}],
            "label_unit_strip": r"(?i)\s*(\((nt\$|twd|%|x|m)\)|\*+)\s*$",
            "regex_source": {"map": {"k_cash": "cash", "k_div": "dps", "k_rev": "revenue", "k_sales": "sales"}}}
    fake = {"k_cash": [r"cash\s*(?:and|&)?\s*cash\s*equivalents?", r"現金(?:$|[^一-鿿])"],
            "k_div": [r"現金股利", r"cash\s*dividends?"], "k_rev": [r"net\s*sales"], "k_sales": [r"net\s*sales"], "k_none": [r"("]}
    L = Lexicon(book, "fixture")
    L._rx, L._rx_bad = regex_table(L, fake)
    L._rx_amb = collections.Counter()
    got = [L.lookup(x)[:2] for x in ("Cash and cash equivalents (NT$)", "現金股利", "現金", "DPS", "Cash flow", "Net sales")]
    chk("④ 第二段:字面比不到才用 · 全字吻合(現金股利 ≠ 現金)· 去單位尾也比 · 一詞兩鍵不對 · 部分吻合不算",
        got == [("cash", "regex"), ("dps", "regex"), ("cash", "exact"), ("dps", "exact"), (None, "miss"), (None, "miss")]
        and sum(L._rx_amb.values()) == 1, got)
    real, rp = _LOAD_V0100(HERE / "SSOT")
    prev = json.loads(sorted((HERE / "SSOT").glob("VRN_FinLexicon_SSOT_v0110.json"))[0].read_text(encoding="utf-8")) if (HERE / "SSOT" / "VRN_FinLexicon_SSOT_v0110.json").is_file() else {}
    mp = (real.book.get("regex_source") or {}).get("map") or {} if real else {}
    stds = {real.rep(r["std"]) for r in real.book["rows"]} if real else set()
    chk("⑤ 實冊尾版:冊內衝突 0 · 只增(v0110 的列一字不動)· 141 個來源鍵全有對照且對到冊內鍵",
        real is not None and not real.conflicts() and real.book["rows"][:len(prev.get("rows") or [])] == prev.get("rows")
        and set(mp) == set(irp) and all(real.rep(v) in stds for v in mp.values()),
        (rp.name if rp else None, len(mp), [k for k, v in mp.items() if real and real.rep(v) not in stds][:5]))
    if real is not None:
        rx, bad = regex_table(real, irp)
        loose = [p.pattern for p, _ in rx if any(p.fullmatch(w) for w in ("", "total", "net", "other", "合計", "其他", "淨額", "2025E", "%"))]
    else:
        rx, bad, loose = [], -1, ["no lexicon"]
    chk("⑥ 實冊正則:全部編得起來 · 沒有一條會吃掉空字串或泛用字(total · net · 合計 · 其他 · 期別)", rx and bad == 0 and not loose, (len(rx), bad, loose[:3]))
    with tempfile.TemporaryDirectory(prefix="eng402v0101_") as td:
        td = Path(td)
        (td / "SSOT").mkdir()
        (td / "SSOT" / "VRN_FinLexicon_SSOT_v0001.json").write_text(json.dumps(book), encoding="utf-8")
        rows = [{"FILENAME": "ZZ-9999 secret.pdf", "TICKER": "9999", "BROKER": "ZZ", "PAGE": 1, "TABLE": "P1·F·01·TB", "ROW": i,
                 "ITEM": it, "PERIOD": "2025E", "VALUE": "123,457", "VERIFY": "", "SOURCE": ""}
                for i, it in enumerate(("Cash and cash equivalents", "現金", "Mystery line", "Net sales"))]
        fin = td / "fin.json"
        fin.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        saved = (IRP_FILE,)
        globals()["IRP_FILE"] = td / "irp.py"
        (td / "irp.py").write_text("X = {\n" + "".join(f"    {k!r}: PatternDef(patterns={v!r}),\n" for k, v in fake.items()) + "}\n", encoding="utf-8")
        os.environ["VIA_NO_OPEN"] = "1"
        try:
            rec = run(fin=fin, out=td / "out", lex_dir=td / "SSOT", via=td)
        finally:
            globals()["IRP_FILE"] = saved[0]
            os.environ.pop("VIA_NO_OPEN", None)
        pack = (td / "out" / PACK_NAME).read_text(encoding="utf-8") if (td / "out" / PACK_NAME).is_file() else ""
        js = json.loads((td / "out" / "VRN2_FinAlign_latest.json").read_text(encoding="utf-8"))
        chk("⑦ 端到端:三數對得上 · 方式有 regex · 正則統計進收據 · 頁開不開寫原因(不是 None)",
            rec["three_numbers"]["should"] == rec["three_numbers"]["scanned"] == 4 and rec["mapping"]["by_how"].get("regex") == 1
            and js.get("regex_stage", {}).get("mapped_rows") == 1 and str(js.get("opened", "")).startswith("skipped:VIA_NO_OPEN"),
            (rec["mapping"]["by_how"], js.get("opened"), js.get("regex_stage", {}).get("mapped_rows")))
        chk("⑧ schema 回貼包:有沒對上的列標 · 沒有代號 · 檔名 · 數值",
            "Mystery line" in pack and "9999" not in pack and "secret" not in pack and "123,457" not in pack and "123457" not in pack, len(pack))
        chk("⑧b --no-open 照寫原因;Windows 才用 os.startfile", _open(td / "x.html", False) == "skipped:--no-open")
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, timeout=900,
                       env=dict(os.environ, VIA_NO_OPEN="1"))
    tail = (r.stdout.strip().splitlines() or [""])[-1]
    chk("⑨ 直接前版 v0100 自測照過(子行程)", r.returncode == 0 and tail.startswith("[PASS]"), tail[:90])
    n = sum(ok)
    print("[%s] %s %s selftest · 本版 %d/%d" % ("PASS" if n == len(ok) else "FAIL", STEM, VERSION, n, len(ok)), flush=True)
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=STEM, description="VRN2 財報列標對齊 v0101 · 正則第二段 · 開頁照實 · schema 回貼包")
    ap.add_argument("verb", nargs="?", default="run", choices=("run",))
    ap.add_argument("--fin", default=str(PRIOR.FIN_DEFAULT))
    ap.add_argument("--out", default=str(PRIOR.OUT_DEFAULT))
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--open", action="store_true", help="VIA_NO_OPEN=1 也照開頁")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    _OPEN["force"] = a.open
    rec = run(Path(a.fin), Path(a.out), open_page=not a.no_open)
    m = rec.get("mapping") or {}
    ck = (rec.get("checks") or {}).get("tally") or {}
    rs = rec.get("regex_stage") or {}
    print(f"[{STEM} {VERSION}] {rec['lamp']} · {rec.get('why')} · 對上 {m.get('mapped')}/{m.get('rows')}(正則 {rs.get('mapped_rows', 0)} · 多鍵沒對 {rs.get('ambiguous_rows', 0)})"
          f" · 驗算 {ck} · 頁 {rec.get('html')} · 開頁 {rec.get('opened')} · 回貼包 {rec.get('schema_pack')}")
    return 0 if rec["lamp"] in ("GREEN", "YELLOW") else 1


if __name__ == "__main__":
    sys.exit(main())
