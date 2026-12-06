#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_SystemManager v0295 — 薄尾(v0294 以前一字不動):矩陣頁頁首寫「實際在跑的尾版」· extract 頁看得到每份的狀態與原因

實錄(2026-12-04 17:54 UTC 主機 extract 頁,97 份):
  ① 頁首永遠寫「引擎 VRN_SystemManager_v0119.py · mtime 10-06」與「VRN_SystemManager v0118」:整條鏈只有 v0118 / v0119
     有出頁(emit_matrix_html),v0119 蓋戳用它自己的 __file__、v0118 用它自己的 TAG —— 跑 v0294 也寫 v0119,看不出跑了哪一版。
  ② 頁首統計 {'?': 97}:統計讀 state / verdict / lamp,extract 的列只有 status · why;欄位又自動取「filename + 字母序前 4 欄」,
     所以 status · why 都不在頁上,filename 欄放的是檔名解析後的整包 JSON。
本版(只在動詞執行期間換鏈上 v0119 那一個名字,跑完還原;前版檔一個字都不改):
  ① 頁首:引擎戳換成實際在跑的尾版(已載入的本家族模組裡版號最大的那一支,通常就是 __main__)與它的 mtime;
     「VRN_SystemManager v0118」換成實跑尾版的版號。前版印的 [引擎戳] 那行也照樣換。
  ② extract 頁:每列改成 檔名 · state(= status)· 代號 · 報告日 · 券商 · 文件類 · verdict(= why)· lamp · next
     + 分類 · 用到的引擎 · 頁數 · 文字字數;lamp:READ / TEXT_DOC 綠 · REVIEW / NODATA 黃 · ERROR 紅。
     NODATA(無文字無表)的 next 寫「掃描件:要 OCR(VRN 管理器還沒有 OCR 動詞)」。
     只改頁上怎麼顯示;RESULT_extract_latest.json · 帳本 · 回傳的 dict 一字不變。
零網路 · 不碰 TA-Lib · 不讀寫同意閘 · 不替別的系統設入口旗標。自測:python <本檔> --selftest(只在暫存夾 / 行程內驗)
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

import contextlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import types
from pathlib import Path

VERSION = "v0295"
FAMILY = "VRN_SystemManager"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent
ENTRY_ENV = "VIA_FROM_VCGC"
PAGE_FN = "emit_matrix_html"
LAMP = {"READ": "GREEN", "TEXT_DOC": "GREEN", "REVIEW": "YELLOW", "NODATA": "YELLOW", "ERROR": "RED"}
NEXT = {"NODATA": "掃描件:要 OCR(VRN 管理器還沒有 OCR 動詞)", "ERROR": "看 verdict 的例外;單檔重跑 extract"}


def _vnum(p) -> int:
    """Version number of a family file (-1 when the stem has no _vNNNN)."""
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0294
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def chain_modules() -> list:
    """This module followed by the prior chain (head first)."""
    return [sys.modules[__name__]] + PRIOR.chain_modules()


def entry_source() -> str:
    """'VCGC' when started through VCGC (VIA_FROM_VCGC=YES), else 'VRN' (started on its own). Read only."""
    return "VCGC" if os.environ.get("VIA_FROM_VCGC") == "YES" else "VRN"


def running_tail() -> Path:
    """The family file actually running: the highest version among loaded family modules (the entry script included)."""
    files = {Path(__file__).resolve()}
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if f and re.fullmatch(FAMILY + r"_v\d{4}\.py", Path(f).name):
            files.add(Path(f).resolve())
    return max(files, key=_vnum)


def _chain():
    """Walk each version's own PRIOR from this head (stops where a version keeps no PRIOR, e.g. the v0269 single file)."""
    m, seen, out = sys.modules[__name__], set(), []
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        out.append(m)
        m = vars(m).get("PRIOR")
    return out


def owners(load_extract_host: bool = False) -> list:
    """Every loaded module that defines the page function itself (v0119 copies).
    extract (v0270+) runs a separate copy of the v0262 chain via host(); with load_extract_host that copy is loaded first."""
    if load_extract_host:
        for m in _chain():
            h = vars(m).get("host")
            if callable(h):
                h()
                break
    seen, out = set(), []
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None) or ""
        if Path(f).name == FAMILY + "_v0119.py" and PAGE_FN in vars(m) and id(m) not in seen:
            seen.add(id(m))
            out.append(m)
    return out


def page_rows(verb: str, rows: list) -> list:
    """extract rows → rows the page can show (state · verdict · lamp · next); other verbs unchanged."""
    if verb != "extract" or not rows or not all(isinstance(r, dict) and "status" in r for r in rows):
        return rows
    out = []
    for r in rows:
        fn = r.get("filename") if isinstance(r.get("filename"), dict) else {}
        st = r.get("status")
        d = {"filename": r.get("file") or fn.get("filename"), "state": st, "codes": fn.get("codes"),
             "report_date": fn.get("report_date"), "broker_std": fn.get("broker_std"), "doc_kind": fn.get("doc_kind"),
             "verdict": r.get("why"), "lamp": LAMP.get(st, "YELLOW"), "next": NEXT.get(st),
             "categories": r.get("categories"), "engines_used": r.get("engines_used"),
             "pages": r.get("pages"), "text_chars": r.get("text_chars")}
        out.append(d)
    return out


def _fix_stamp(text: str, tail: Path) -> str:
    """Replace the v0119 own-file stamp and the v0118 TAG with the running tail."""
    import datetime

    mt = datetime.datetime.fromtimestamp(tail.stat().st_mtime, datetime.timezone.utc).strftime("%m-%d %H:%M")
    ver = re.search(r"_v(\d{4})$", tail.stem).group(1)
    text = re.sub(r"引擎 " + FAMILY + r"_v\d{4}\.py · mtime [0-9-]+ [0-9:]+", f"引擎 {tail.name}(實跑尾版)· mtime {mt}", text)
    return re.sub(r"(<h3>(?:\[[^\]]*\] · )?)" + FAMILY + r" v\d{4} · ", r"\g<1>" + f"{FAMILY} v{ver} · ", text, count=1)


def make_page_fn(orig):
    """Wrap the chain's page function: show extract rows properly, then stamp the running tail."""

    def emit_matrix_html(verb: str, result: dict) -> str:
        res = result
        rows = result.get("rows") if isinstance(result, dict) else None
        if rows:
            shown = page_rows(verb, rows)
            if shown is not rows:
                res = dict(result, rows=shown)
        no_open = os.environ.get("VIA_NO_OPEN")
        os.environ["VIA_NO_OPEN"] = "1"                 # 先寫完、蓋好戳再跳出
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                p = orig(verb, res)
        finally:
            if no_open is None:
                os.environ.pop("VIA_NO_OPEN", None)
            else:
                os.environ["VIA_NO_OPEN"] = no_open
        tail = running_tail()
        for ln in buf.getvalue().splitlines():
            if "[VIA_NO_OPEN] 抑制跳出" in ln:              # 這行由本版在最後依操作員的設定自己印
                continue
            print(_fix_stamp(ln, tail))
        try:
            fp = Path(p)
            fp.write_text(_fix_stamp(fp.read_text(encoding="utf-8"), tail), encoding="utf-8")
        except OSError as exc:
            print(f"  [引擎戳] 改寫失敗 {type(exc).__name__}(頁照出)")
        if no_open is None:
            import webbrowser

            webbrowser.open(Path(p).as_uri())
            print(f"  [U/I] 矩陣已跳出 {Path(p).name}")
        else:
            print(f"  [VIA_NO_OPEN] 抑制跳出 {p}")
        return p

    emit_matrix_html.__wrapped__ = orig
    return emit_matrix_html


@contextlib.contextmanager
def page_patch(load_extract_host: bool = False):
    """Swap the page function on every v0119 copy for the duration of one verb; always restore."""
    swapped = []
    for own in owners(load_extract_host):
        orig = vars(own)[PAGE_FN]
        if getattr(orig, "__wrapped__", None) is not None:
            continue
        setattr(own, PAGE_FN, make_page_fn(orig))
        swapped.append((own, orig))
    try:
        yield [o for o, _ in swapped]
    finally:
        for own, orig in swapped:
            setattr(own, PAGE_FN, orig)


# ── 鏈頭換成本版(同 v0294:函式本體是 v0287 / v0290,全域表換成本版的)──
P287 = PRIOR.P287
_G = dict(vars(P287))
_G.update(TAG=TAG, __file__=__file__, __name__=__name__, PRIOR_PATH=PRIOR_PATH, chain_modules=chain_modules)
for _n in ("chain_report", "verb_table", "cmd_version", "health_extra", "cmd_health", "cmd_help", "cmd_verbs"):
    _f = vars(P287)[_n]
    _G[_n] = types.FunctionType(_f.__code__, _G, _n, _f.__defaults__, _f.__closure__)
    globals()[_n] = _G[_n]
_P290 = PRIOR._P290
_GH = dict(vars(_P290))
_GH.update(_HELP0=_G["cmd_help"])
cmd_help = types.FunctionType(_P290.cmd_help.__code__, _GH, "cmd_help")
_G["cmd_help"] = cmd_help


def main(argv=None) -> int:
    """Entry source on stderr; version / health / verbs / help on this head; every other verb goes to v0294 with the page fix in place."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    src = entry_source()
    print(f"[{TAG}] 入口來源 = {src}{'' if src == 'VCGC' else '(獨立啟動)'}", file=sys.stderr, flush=True)
    if not args or args[:1] == ["help"]:
        return cmd_help()
    if args[:1] == ["dualtrack"]:
        return PRIOR.cmd_dualtrack(args[1:])
    if args[:1] == ["version"] and "--legacy" not in args:
        return cmd_version(args[1:])
    if args[:1] == ["health"] and "--legacy" not in args:
        return cmd_health(args[1:])
    if args[:1] == ["verbs"]:
        return cmd_verbs(args[1:])
    with page_patch(load_extract_host=args[:1] == ["extract"]):
        return PRIOR.main(args)


def _fake_extract_rows() -> list:
    fn = lambda code, d: {"codes": [code] if code else [], "report_date": d, "broker_std": "MQ", "doc_kind": "EQUITY"}
    return [
        {"file": "MQ-1560 20260520.pdf", "status": "NODATA", "why": "無文字無表(掃描件 → OCR 閘)", "pages": 4, "text_chars": 0,
         "tables": 0, "categories": {}, "engines_used": [], "issues": 0, "dir": "x", "filename": fn("1560", "2026-05-20")},
        {"file": "A-2330 20250718.pdf", "status": "READ", "why": "3 表有類別且算術過", "pages": 9, "text_chars": 9000,
         "tables": 5, "categories": {"IS": 2}, "engines_used": ["pdfplumber"], "issues": 0, "dir": "x", "filename": fn("2330", "2025-07-18")},
        {"file": "B.pdf", "status": "ERROR", "why": "ValueError:x", "pages": 0, "tables": 0, "secs": 0},
    ]


def selftest() -> int:
    """Temp folder / in-process only. Page stamp names the running tail · extract rows show state / verdict / lamp · owner restored · prior v0294 selftest."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), str(note)))

    chk("① 加速器執行時載到", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0294", TAG.endswith("v0295") and PRIOR_PATH.stem.endswith("v0294"), PRIOR_PATH.name)
    owns = owners(load_extract_host=True)
    chk("③ 出頁函式的本家 = v0119(含 extract 走的 v0262 副本鏈)· 至少一份", len(owns) >= 1, len(owns))
    own = owns[0]
    chk("④ 實跑尾版 = 已載入家族檔裡版號最大的(此刻是本檔)", running_tail().name == Path(__file__).name, running_tail().name)
    fake = _fake_extract_rows()
    shown = page_rows("extract", fake)
    chk("⑤ extract 列 → state / verdict / lamp / next;filename 是檔名不是整包 JSON",
        [r["state"] for r in shown] == ["NODATA", "READ", "ERROR"] and [r["lamp"] for r in shown] == ["YELLOW", "GREEN", "RED"]
        and shown[0]["filename"] == "MQ-1560 20260520.pdf" and "OCR" in shown[0]["next"] and shown[0]["codes"] == ["1560"], shown[0])
    chk("⑥ 別的動詞的列原樣不動", page_rows("read", [{"state": "x"}]) == [{"state": "x"}] and page_rows("extract", [{"a": 1}]) == [{"a": 1}])
    orig = vars(own)[PAGE_FN]
    with tempfile.TemporaryDirectory() as td:
        keep = {k: os.environ.get(k) for k in ("VIA_VRN_UI_DIR", "VIA_NO_OPEN")}
        os.environ["VIA_VRN_UI_DIR"], os.environ["VIA_NO_OPEN"] = td, "1"
        try:
            res = {"verb": "extract", "rows": fake, "lamp": "RED"}
            snap = json.dumps(res, ensure_ascii=False, sort_keys=True)
            with page_patch(load_extract_host=True) as swapped:
                patched = own in swapped and getattr(own, PAGE_FN) is not orig
                with contextlib.redirect_stdout(io.StringIO()) as pout:
                    p = getattr(own, PAGE_FN)("extract", res)
            html = Path(p).read_text(encoding="utf-8")
            h3 = re.search(r"<h3>(.*?)</h3>", html).group(1)
        finally:
            for k, v in keep.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    chk("⑦ 執行期間換上;結束後還原", patched and vars(own)[PAGE_FN] is orig)
    chk("⑧ 頁首寫實跑尾版 · 不再寫 v0119.py 與 v0118", Path(__file__).name in h3 and "v0119.py" not in h3
        and f"{FAMILY} {VERSION} ·" in h3 and "v0118" not in h3, h3[:140])
    chk("⑨ 頁首統計沒有 '?' · 依狀態計數", "'?'" not in h3 and "'NODATA': 1" in h3 and "'READ': 1" in h3 and "'ERROR': 1" in h3, h3[-80:])
    chk("⑩ 表頭有 state · verdict · lamp · next;終端印的 [引擎戳] 也換成實跑尾版",
        all(f"<th>{c}</th>" in html for c in ("filename", "state", "verdict", "lamp", "next"))
        and "v0119.py" not in pout.getvalue() and Path(__file__).name in pout.getvalue(), pout.getvalue().strip()[:120])
    chk("⑪ 回傳 / 落檔用的結果 dict 一字不變", json.dumps(res, ensure_ascii=False, sort_keys=True) == snap)
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(["version"])
    chk("⑫ version 報本版 · 入口行只在 stderr", rc == 0 and VERSION in out.getvalue() and "入口來源" not in out.getvalue(),
        out.getvalue().splitlines()[0][:80] if out.getvalue() else rc)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑬ 不碰 TA-Lib · 無網路匯入", not re.search(r"^\s*(import|from)\s+(talib|requests|httpx|aiohttp|urllib)", src, re.M))
    with contextlib.redirect_stdout(io.StringIO()) as pout2, contextlib.redirect_stderr(io.StringIO()):
        prc = PRIOR.selftest()
    fails = [ln for ln in pout2.getvalue().splitlines() if "[FAIL]" in ln]
    newer = [ln for ln in fails if "磁碟上" in ln or "v0293 自測" in ln or "報本版" in ln]
    # 前版的「version 報本版 / 前版自測」兩項會因為磁碟上有本版(更新的版)而失敗(設計如此);只有這類失敗時照實標註、不算前版壞
    chk("⑭ 直接前版 v0294 自測(裁定甲;只容許「磁碟上有更新版」類失敗)", prc == 0 or (fails and len(newer) == len(fails)),
        "PASS" if prc == 0 else fails)
    ok = all(c for _, c, _ in rows)
    for n, c, note in rows:
        print(f"  [{'PASS' if c else 'FAIL'}] {n}{(' · ' + note) if note else ''}")
    print(f"[{TAG}] selftest {'PASS' if ok else 'FAIL'} · {sum(c for _, c, _ in rows)}/{len(rows)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
