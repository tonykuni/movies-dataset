#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VRN_ENG402 FinAlignCheck v0103 — v0102 薄尾(v0100 · v0101 · v0102 一字不動):子欄種類照冊上的順序與全部鍵判

緣由(主機 v0137 貼回 2026-12-03 210607,容器重跑 ENG402 v0102 · 冊 v0112):重疊不一致 181 組裡 79 組是同一張表、同一列標、
  同一期別,只差子欄 YoY (%) · 差異(%) · 調幅(%)。v0100 的 measure_of 只認冊上 change · previous · consensus 三個鍵、順序寫死,
  三種「變動」全落到 change 同一組 → 值當然不一樣 → 重疊不一致。
本版:measure_of 依冊 measure_rules.subcol 的鍵順序逐一比(全部鍵 · 跳過 _ 開頭的說明鍵),第一個對上的就是子欄種類;
  冊沒寫 subcol 時退回 v0100 的固定三鍵。冊 v0112 在 change 前面加 yoy · revision 兩鍵,所以 YoY 與調幅分到自己的種類;
  舊引擎讀到 v0112 只認原三鍵,行為與 v0111 時一樣(相容)。驗算只取 '' · house(冊 check_subkinds),本版不改。
動詞同 v0102(run · --fin · --out · --no-open · --open · --selftest)。本檔沒定義的公開名稱一律轉給前版(PEP 562)。
自測驗本版 + 直接前版 v0102(子行程跑它的 --selftest)· 只寫暫存夾 · 不連網 · 不碰 TA-Lib。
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
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0103"
STEM = "VRN_ENG402_FinAlignCheck"
HERE = Path(__file__).resolve().parent
FIXED_ORDER = ("change", "previous", "consensus")   # v0100 的寫死順序(冊沒寫 subcol 時退回)


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _base(mod):
    """沿 PRIOR 鏈走到最底(定義 measure_of 與 run 本體的那一版 = v0100)。"""
    seen = set()
    while getattr(mod, "PRIOR", None) is not None and id(mod) not in seen:
        seen.add(id(mod))
        mod = mod.PRIOR
    return mod


BASE = _base(PRIOR)
_MEASURE_V0100 = BASE.measure_of


def subcol_order(rules: dict) -> list:
    """冊上 subcol 的鍵(照冊上順序 · 跳過 _ 開頭);冊沒寫就是 v0100 的固定三鍵。"""
    sc = (rules or {}).get("subcol") or {}
    keys = [k for k in sc if not str(k).startswith("_")]
    return keys or list(FIXED_ORDER)


def measure_of(std, cat: str, section: str, subcol: str, raw: str, rules: dict):
    """→ (MEASURE, SUBKIND)。SUBKIND 照冊上 subcol 的鍵順序第一個對上的;都沒對上 = house;沒子欄 = ''。MEASURE 同 v0100。"""
    measure, _ = _MEASURE_V0100(std, cat, section, "", raw, rules)
    sub = str(subcol or "").strip()
    if not sub:
        return measure, ""
    sc = (rules or {}).get("subcol") or {}
    for k in subcol_order(rules):
        rx = sc.get(k)
        if rx and re.search(rx, sub):
            return measure, k
    return measure, "house"


BASE.measure_of = measure_of
for _m in {id(PRIOR): PRIOR, id(getattr(PRIOR, "PRIOR", PRIOR)): getattr(PRIOR, "PRIOR", PRIOR), id(BASE): BASE}.values():
    _m.VERSION = VERSION                      # 收據 · 頁 · 印出的引擎版本 = 本版(前版檔不動)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("[%s] %s%s" % ("PASS" if cond else "FAIL", name, (" · " + str(note)[:160]) if note and not cond else ""), flush=True)

    print("=== %s %s 自測(暫存夾 · 不連網)===" % (STEM, VERSION), flush=True)
    chk("① 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 前版鏈 v0102 → v0101 → v0100 載入 · 本體 measure_of 換成本版", PRIOR_PATH.name.endswith("_v0102.py")
        and BASE.measure_of is measure_of and _MEASURE_V0100 is not measure_of)
    old = {"subcol": {"change": "(?i)chg|change|diff|%", "previous": "(?i)prev|old|prior", "consensus": "(?i)cons"}}
    new = {"subcol": {"yoy": "(?i)yoy|y/y|年增", "revision": "(?i)調幅|revision", "change": "(?i)chg|change|diff|%|差異",
                      "previous": "(?i)prev|old|prior|修正前", "consensus": "(?i)cons|共識"}}
    cases = [("YoY (%)", "yoy"), ("差異(%)", "change"), ("調幅 (%)", "revision"), ("修正前", "previous"), ("市場共識", "consensus"),
             ("修正後", "house"), ("", "")]
    got = [measure_of("revenue", "IS", "", s, "1", new)[1] for s, _ in cases]
    chk("③ 冊上順序:YoY · 差異 · 調幅 · 修正前 · 共識 · 修正後 · 空 → %s" % "/".join(k for _, k in cases), got == [k for _, k in cases], got)
    same = all(measure_of("revenue", "IS", "成長", s, "1%", old) == _MEASURE_V0100("revenue", "IS", "成長", s, "1%", old)
               for s in ("YoY (%)", "Prev", "Cons.", "House", "", "Old EPS"))
    chk("④ 冊只寫原三鍵時與 v0100 結果完全一樣(相容)", same)
    chk("⑤ 冊沒寫 subcol → 退回 v0100 固定三鍵", subcol_order({}) == list(FIXED_ORDER) and subcol_order({"subcol": {"_why": "x", "a": "b"}}) == ["a"])
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        lex = HERE / "SSOT"
        books = sorted(lex.glob("VRN_FinLexicon_SSOT_v*.json"), key=_vnum)
        tail = json.loads(books[-1].read_text(encoding="utf-8")) if books else {}
        order = subcol_order(tail.get("measure_rules") or {})
        chk("⑥ 本倉冊尾版的 subcol:yoy · revision 排在 change 前(%s)" % (books[-1].name if books else "沒有冊"),
            order[:3] == ["yoy", "revision", "change"], order)
        rows = []
        for i, sub in enumerate(("YoY (%)", "差異(%)", "調幅(%)")):
            rows.append({"ITEM": "營業收入", "PERIOD": "2025F", "VALUE": str(10 + i), "SUBCOL": sub, "SECTION": "", "TICKER": "0000",
                         "FILENAME": "t.pdf", "PAGE": 1, "TABLE": "T1", "ROW": i, "BROKER": "b", "REPORT_DATE": "20250101", "VERIFY": "", "SOURCE": ""})
        fin = td / "fin.json"
        fin.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        rec = PRIOR.PRIOR.run(fin, td / "out", lex_dir=lex, open_page=False) if hasattr(PRIOR.PRIOR, "run") else BASE.run(fin, td / "out", lex_dir=lex, open_page=False)
        dis = (rec.get("overlap") or {}).get("disagree")
        chk("⑦ 暫存資料:同表同列同期別 YoY / 差異 / 調幅 三欄 → 重疊不一致 0(v0102 會算 1)", dis == 0, dis)
        chk("⑧ 收據引擎版本 = 本版", str(rec.get("engine", "")).endswith(VERSION), rec.get("engine"))
    import ast
    src = Path(__file__).read_text(encoding="utf-8")
    try:
        tree = ast.parse(src)
        compile(src, str(Path(__file__)), "exec")
        mods = {n.names[0].name for n in ast.walk(tree) if isinstance(n, ast.Import)} | {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        chk("⑨ ast + compile 過 · 匯入有 VIA_SuperAccel_Module · 沒有 talib", "VIA_SuperAccel_Module" in mods and not any("talib" in str(m).lower() for m in mods))
    except SyntaxError as error:
        chk("⑨ ast + compile 過", False, error)
    r = subprocess.run([sys.executable, "-X", "utf8", str(PRIOR_PATH), "--selftest"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900)
    lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
    chk("⑩ 前版 v0102 自測照過(子行程)· %s" % (lines[-1][:80] if lines else ""), r.returncode == 0, (r.stderr or "")[-200:])
    n = sum(ok)
    print("[%s] %s %s --selftest · %d 項 · 不過 %d" % ("PASS" if n == len(ok) else "FAIL", STEM, VERSION, len(ok), len(ok) - n), flush=True)
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        return selftest()
    return PRIOR.main(argv)


if __name__ == "__main__":
    sys.exit(main())
