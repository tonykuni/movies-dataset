#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VRN_ENG402 FinAlignCheck v0104 — v0103 薄尾(v0100 · v0101 · v0102 · v0103 一字不動):parquet 沒寫成 = 輸出沒成功,燈與 rc 照實

緣由(PR #866 Codex P2,2026-12-03;依操作員裁定 15 另開 PR):v0100 _write 寫 parquet 失敗(例:Windows 讀者鎖住目的檔、沒裝 pandas)
  只把例外記進 rec["parquet"],先前算好的 GREEN 燈不動;接著照樣出 HTML / JSON,v0101 main 只看燈 → rc 0。
  結果:舊的 VRN2_FinAligned_latest.parquet 還在,新報告卻說成功。
本版:v0101 的 _write 經全域名 _WRITE_V0100 叫 v0100 的寫檔;本檔把那個名字換成包一層的版本——
  有資料列(long 非空)而 parquet 沒寫成(rec["parquet"] 是 error 或 None)→ 燈 RED、why 寫明「parquet 沒寫成」、HTML 依新燈重畫(原子換檔);
  之後 v0101 照舊重寫 JSON 收據(帶新燈),main 看到 RED → rc 1。沒有資料列 = 沒有 parquet 可寫,不算失敗,燈不動。
動詞同 v0103(run · --fin · --out · --no-open · --open · --selftest)。本檔沒定義的公開名稱一律轉給前版(PEP 562)。
自測只寫暫存夾 · 不連網 · 不碰 TA-Lib;前版鏈自測不在這裡重跑(要看請 v0103 --selftest)。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
try:
    import os as _sa_os
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_hit = None
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.append(_sa_Path(_sa_os.environ["VIA_REPO"]).resolve())
    for _sa_r in _sa_roots:
        for _sa_q in (_sa_r, *_sa_r.parents):
            for _sa_c in (_sa_q / "supportive modules", _sa_q / "VeritasIntelligenceAnalytics" / "supportive modules"):
                if (_sa_c / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit:
                break
        if _sa_hit:
            break
    if _sa_hit and str(_sa_hit) not in _sa_sys.path:
        _sa_sys.path.insert(0, str(_sa_hit))
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測會把它記成黃)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import ast
import importlib.util
import json
import os
import re
import sys
import tempfile
from pathlib import Path

VERSION = "v0104"
STEM = "VRN_ENG402_FinAlignCheck"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + VERSION, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _chain():
    """PRIOR 鏈上每一版的模組(新到舊)。"""
    out, m, seen = [], PRIOR, set()
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        out.append(m)
        m = vars(m).get("PRIOR")
    return out


CHAIN = _chain()
WRITER = next(m for m in CHAIN if "_WRITE_V0100" in vars(m))     # v0101:它的 _write 經這個全域名叫 v0100 寫檔
BASE = CHAIN[-1]                                                  # v0100:render_html 本體
_ORIG_WRITE = WRITER._WRITE_V0100


def parquet_failed(rec: dict, long: list) -> str | None:
    """有資料列卻沒寫成 parquet → 回原因;沒資料列或寫成了 → None。"""
    if not long:
        return None
    pq = rec.get("parquet")
    if isinstance(pq, dict) and pq.get("path") and not pq.get("error"):
        return None
    if isinstance(pq, dict) and pq.get("error"):
        return str(pq["error"])[:200]
    return "沒有 parquet 結果"


def _write_checked(rec: dict, long: list, out, chk_rows, open_page: bool) -> dict:
    rec = _ORIG_WRITE(rec, long, out, chk_rows, open_page)
    why = parquet_failed(rec, long)
    if why is None:
        return rec
    rec["lamp_before_publish"] = rec.get("lamp")
    rec["lamp"] = "RED"
    rec["why"] = f"parquet 沒寫成({why})· 原燈 {rec['lamp_before_publish']} · {rec.get('why') or ''}".rstrip(" ·")
    html = Path(rec.get("html") or Path(out) / "VRN2_FinAlign_latest.html")
    tmp = html.with_suffix(".html.tmp")
    tmp.write_text(BASE.render_html(rec), encoding="utf-8")
    os.replace(tmp, html)
    return rec


WRITER._WRITE_V0100 = _write_checked
for _m in CHAIN:
    _m.VERSION = VERSION                      # 收據 · 頁 · 印出的引擎版本 = 本版(前版檔不動)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:240]) if note else ''}", flush=True)

    print(f"=== {STEM} {VERSION} · 自測(只寫暫存夾 · 零網路)===", flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器執行時載到(VIA_ACCEL is not None)· 第 3 行標記", VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:"))
    chk("② 前版鏈:寫檔中介在 v0101 · 本體在 v0100 · 直接前版 v0103",
        Path(WRITER.__file__).stem == STEM + "_v0101" and Path(BASE.__file__).stem == STEM + "_v0100"
        and PRIOR_PATH.stem == STEM + "_v0103", f"{Path(WRITER.__file__).stem} {Path(BASE.__file__).stem} {PRIOR_PATH.stem}")
    rows = [{"FILENAME": "f", "ITEM": "營收", "STD": "revenue", "YEAR": 2025, "VALUE": 1.0}]
    base = {"lamp": "GREEN", "why": "全過", "mapping": {"rows": 1, "mapped": 1}, "checks": {"tally": {}}}
    with tempfile.TemporaryDirectory(prefix="eng402_v0104_") as td:
        t = Path(td)
        # ③ 寫不成:目的檔位置是個非空資料夾 → os.replace 失敗(等同 Windows 讀者鎖檔)
        bad = t / "bad"
        (bad / "output" / "VRN2_FinAligned_latest.parquet").mkdir(parents=True)
        (bad / "output" / "VRN2_FinAligned_latest.parquet" / "keep").write_text("x", encoding="utf-8")
        r = WRITER._write(dict(base), rows, bad, [], False)
        js = json.loads((bad / "VRN2_FinAlign_latest.json").read_text(encoding="utf-8"))
        page = (bad / "VRN2_FinAlign_latest.html").read_text(encoding="utf-8")
        chk("③ parquet 寫不成 → 燈 RED(main 回 rc 1)· 收據 JSON 也是 RED · 頁照新燈重畫 · 原燈留底",
            r["lamp"] == "RED" and r["lamp"] not in ("GREEN", "YELLOW") and js.get("lamp") == "RED"
            and js.get("lamp_before_publish") == "GREEN" and "parquet 沒寫成" in str(js.get("why")) and "RED" in page,
            f"{r['lamp']} · {js.get('lamp')} · {str(js.get('why'))[:80]}")
        # ④ 寫得成:燈不動
        good = t / "good"
        r2 = WRITER._write(dict(base), rows, good, [], False)
        have_pq = (good / "output" / "VRN2_FinAligned_latest.parquet").is_file()
        chk("④ parquet 寫成 → 燈照原樣(GREEN)· 沒有 lamp_before_publish" if have_pq else "④ 這個境沒有 pandas/pyarrow → parquet 寫不成也照實 RED",
            (r2["lamp"] == "GREEN" and "lamp_before_publish" not in r2) if have_pq else r2["lamp"] == "RED", r2.get("parquet"))
        # ⑤ 沒資料列:沒有 parquet 可寫,不算失敗
        empty = t / "empty"
        r3 = WRITER._write(dict(base, lamp="YELLOW", why="沒對上的列 3"), [], empty, [], False)
        chk("⑤ 沒資料列 → parquet None 不算失敗 · 燈照原樣(YELLOW)", r3["lamp"] == "YELLOW" and r3.get("parquet") is None, r3.get("parquet"))
    chk("⑥ 判定函式:error / None / 寫成 / 沒列", parquet_failed({"parquet": {"error": "OSError: x"}}, rows) == "OSError: x"
        and parquet_failed({"parquet": None}, rows) == "沒有 parquet 結果"
        and parquet_failed({"parquet": {"path": "p", "rows": 1}}, rows) is None and parquet_failed({"parquet": None}, []) is None)
    me = sys.modules[__name__]
    miss = [n for n in dir(PRIOR) if not n.startswith("_") and not hasattr(me, n)]
    chk("⑦ TAILAPI:%s 的公開名稱都拿得到 · 鏈上 VERSION = 本版" % PRIOR_PATH.stem,
        not miss and all(getattr(m, "VERSION", None) == VERSION for m in CHAIN), miss[:5])
    try:
        ast.parse(src)
        compile(src, __file__, "exec")
        good_src = True
    except SyntaxError:
        good_src = False
    chk("⑧ ast.parse + compile 過", good_src)
    good = all(ok)
    print(f"[{STEM} {VERSION}] 自測 {sum(ok)}/{len(ok)} · {'PASS' if good else 'FAIL'}(前版鏈自測不在這裡重跑;要看請 v0103 --selftest)", flush=True)
    return 0 if good else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        return selftest()
    return PRIOR.main(argv)


if __name__ == "__main__":
    sys.exit(main())
