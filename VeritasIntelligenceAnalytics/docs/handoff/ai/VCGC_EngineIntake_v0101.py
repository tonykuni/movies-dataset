#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_EngineIntake v0101 — 薄尾:橋標記只認「真的註解」,字串裡的標記不算(v0100 一字不動)。

操作員 2026-12-11 23:08 令的全景檢視(VCGC-REQ384)實跑:EngineIntake v0100 把自己判紅「MOPS 檔掛了網路橋」——
它自測裡的假 MOPS 檔是一段字串,含 `# [VIA:NET-BRIDGE]` 與 mops.twse.com.tw;v0100 用 `marker in text` 找標記,
字串裡的也算 → 網路橋 MARKER_ONLY + 字串常值有 MOPS 主機 = 紅。誤判。
v0101:analyze_py 之後用 tokenize 只看 COMMENT 記號;標記不在任何註解裡 → REAL 降成 IMPORT_ONLY、MARKER_ONLY 降成 NONE
(加速器橋 · 網路橋都一樣)。其餘照 v0100(動詞 · 冊 · 輸出 · 燈)。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(graceful;執行時載得到才算) =====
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import io
import re
import sys
import tokenize
from pathlib import Path

VERSION = "v0101"
HERE = Path(__file__).resolve()
FAMILY = "VCGC_EngineIntake"
TAG = "VCGC_EngineIntake " + VERSION


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0101", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
_PRIOR_ANALYZE = PRIOR.analyze_py
_PRIOR_TAG = getattr(PRIOR, "TAG", PRIOR_PATH.stem)
_DOWN = {"REAL": "IMPORT_ONLY", "MARKER_ONLY": "NONE"}


def comments(raw: bytes) -> str:
    """原始碼裡所有真的註解(tokenize COMMENT);剖不過就回空字串(交給 v0100 的語法燈)。"""
    try:
        text = raw.decode("utf-8-sig", errors="replace")
        return "\n".join(t.string for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.COMMENT)
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return ""


def analyze_py(raw: bytes, name: str, book: dict, scenario):
    out = _PRIOR_ANALYZE(raw, name, book, scenario)
    if out.get("syntax"):
        return out
    cm = comments(raw)
    for key in ("accel", "net"):
        if out.get(key) in _DOWN and book["bridges"][key]["marker"] not in cm:
            out[key] = _DOWN[out[key]]                    # 標記只在字串 / 文件字串裡 → 不算有標記
    return out


def _install():
    PRIOR.analyze_py = analyze_py
    PRIOR.TAG = TAG                                     # run 的 paste 包標 v0101


_install()


def main(argv=None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if "--selftest" in argv:
        return selftest()
    return PRIOR.main(argv)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  ← {note}"))

    book = PRIOR.load_book(PRIOR.REG)
    mk = book["bridges"]["net"]["marker"]
    in_string = f"FIX = {mk!r} + 'https://mops.twse.com.tw/x'\n".encode()
    in_comment = f"# {mk}\nimport VeritasAegisNexus\nURL = 'https://mops.twse.com.tw/x'\n".encode()
    a1 = analyze_py(in_string, "Probe_v0100.py", book, None)
    a2 = analyze_py(in_comment, "Probe_v0100.py", book, None)
    chk("橋標記只在字串裡 → 不算(網路橋 NONE,MOPS 不判違規)", a1["net"] == "NONE", a1.get("net"))
    chk("橋標記在真的註解 + 真匯入 → 照舊 REAL(MOPS 掛網路橋照樣抓)", a2["net"] == "REAL" and a2["mops"], (a2.get("net"), a2.get("mops")))
    for f in (PRIOR_PATH, HERE):
        a = analyze_py(f.read_bytes(), f.name, book, None)
        chk(f"不再自判紅:{f.name} 網路橋 {a['net']} · 加速器橋 {a['accel']}", a["net"] == "NONE" and a["accel"] == "REAL", a)
    print("  — v0100 自測(換上 v0101 的 analyze_py)—")
    PRIOR.TAG = _PRIOR_TAG
    try:
        rc_prior = PRIOR.selftest()
    finally:
        PRIOR.TAG = TAG
    chk("v0100 自測全過(行為除本修正外不變)", rc_prior == 0)
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    n = sum(ok)
    print("%s selftest %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"))
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
