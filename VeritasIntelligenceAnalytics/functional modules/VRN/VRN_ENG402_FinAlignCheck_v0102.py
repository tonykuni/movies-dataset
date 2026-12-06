#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VRN_ENG402 FinAlignCheck v0102 — v0101 薄尾(v0100 · v0101 一字不動):開頁走乾淨子行程 · 回值照實

緣由(操作員 2026-12-03 主機實跑 v0101 --open):收據「開頁 True」,但同時印了兩行「[VIA_NO_OPEN] 抑制跳出 …」,頁其實沒跳。
  主機設了 VIA_NO_OPEN=1 → 加速器橋載入的 SUP_MDL737(v0104 起 install_no_open_guard)把 webbrowser.open* 與 os.startfile
  換成「印一行、回 False」的抑制函式。v0101 的 _open:webbrowser.open 回 False 後改叫 os.startfile,被換掉的版本不丟例外、回 False,
  v0101 把「沒丟例外」當成開了 → 寫 True(假綠);--open 也蓋不過,因為兩個開頁函式在行程裡都已被換掉。
本版:要開頁時(預設,或 --open 蓋過 VIA_NO_OPEN=1)另起一個乾淨子行程(python -I,不載加速器、環境拿掉 VIA_NO_OPEN)只做開頁,
  子行程回 0 才寫 True;不開寫原因(skipped:--no-open · skipped:VIA_NO_OPEN=1);開不了寫 False + 原因。抑制閘本身不動(那是 SUP 的件)。
裁定甲:本版自測驗本版 + 直接前版 v0101(子行程跑它的 --selftest)。不連網 · 自測只寫暫存夾 · 不碰 TA-Lib。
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
import hashlib
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0102"
STEM = "VRN_ENG402_FinAlignCheck"
HERE = Path(__file__).resolve().parent
PRIOR_SHA256 = "5197727ec111590bcdf3"   # v0101 發布時位元組 SHA-256 前 20 碼(commit c260977e9)
_RUNNER = None   # 自測注入假子行程用
_OPENER = "import sys, webbrowser\nsys.exit(0 if webbrowser.open(sys.argv[1]) else 3)\n"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
PRIOR.VERSION = PRIOR.PRIOR.VERSION = VERSION   # 收據 · 頁 · 印出的引擎版本 = 本版(前版檔不動)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _clean_open(html: Path, runner=None) -> tuple:
    """乾淨子行程開頁(python -I · 不載加速器 · 環境拿掉 VIA_NO_OPEN)→ (opened, 原因)。"""
    env = {k: v for k, v in os.environ.items() if k != "VIA_NO_OPEN"}
    cmd = [sys.executable, "-I", "-c", _OPENER, Path(html).resolve().as_uri()]
    try:
        r = (runner or _RUNNER or subprocess.run)(cmd, env=env, capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        return False, f"開頁子行程起不來:{type(e).__name__}"
    if r.returncode == 0:
        return True, ""
    return False, "這台沒有可用的瀏覽器(webbrowser.open 回 False)" if r.returncode == 3 else f"開頁子行程 rc {r.returncode}"


def _open(html: Path, open_page: bool) -> object:
    if not open_page:
        return "skipped:--no-open"
    if os.environ.get("VIA_NO_OPEN") == "1" and not PRIOR._OPEN["force"]:
        return "skipped:VIA_NO_OPEN=1(加 --open 照開)"
    ok, why = _clean_open(html)
    return True if ok else f"False:{why}"


PRIOR._open = _open
run = PRIOR.run
schema_pack = PRIOR.schema_pack


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)) if note else ""), flush=True)

    print(f"=== {STEM} {VERSION} 薄尾自測(裁定甲:本版 + 直接前版 v0101;暫存夾 · 不連網 · 不真的開瀏覽器)===", flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋執行時載到 · 第 3 行標記 · 不碰 TA-Lib",
        VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M))
    have = hashlib.sha256(PRIOR_PATH.read_bytes()).hexdigest()
    chk("② 前版 v0101 一字不動(SHA 前 20 碼 = 發布時記的)", PRIOR_PATH.stem.endswith("v0101") and have.startswith(PRIOR_SHA256), have[:20])
    seen = {}

    class _R:
        def __init__(self, rc):
            self.returncode = rc

    def fake(rc):
        def _run(cmd, env=None, **k):
            seen.update(cmd=cmd, env=env)
            return _R(rc)
        return _run

    with tempfile.TemporaryDirectory(prefix="eng402v0102_") as td:
        h = Path(td) / "x.html"
        h.write_text("<p>x</p>", encoding="utf-8")
        os.environ["VIA_NO_OPEN"] = "1"
        try:
            got_ok = _clean_open(h, runner=fake(0))
            env_clean = "VIA_NO_OPEN" not in (seen.get("env") or {"VIA_NO_OPEN": 1}) and seen["cmd"][1] == "-I"
            got_no = _clean_open(h, runner=fake(3))
            got_err = _clean_open(h, runner=lambda *a, **k: (_ for _ in ()).throw(OSError("x")))
            skip_env = _open(h, True)
            skip_flag = _open(h, False)
        finally:
            os.environ.pop("VIA_NO_OPEN", None)
        chk("③ 開頁走乾淨子行程:python -I · 環境拿掉 VIA_NO_OPEN · 子行程回 0 才算開",
            got_ok == (True, "") and env_clean, (got_ok, seen.get("cmd", [])[:2]))
        chk("④ 開不了照實:沒瀏覽器 → False + 原因 · 子行程起不來 → False + 原因(不再把沒丟例外當成開了)",
            got_no[0] is False and "瀏覽器" in got_no[1] and got_err[0] is False and "OSError" in got_err[1], (got_no, got_err))
        chk("⑤ 不開寫原因:VIA_NO_OPEN=1 沒 --open → skipped · --no-open → skipped",
            str(skip_env).startswith("skipped:VIA_NO_OPEN=1") and skip_flag == "skipped:--no-open", (skip_env, skip_flag))
        guard_ok = False
        if VIA_ACCEL is not None and callable(getattr(VIA_ACCEL, "install_no_open_guard", None)):
            import webbrowser as _wb
            saved = {n: getattr(_wb, n) for n in ("open", "open_new", "open_new_tab") if hasattr(_wb, n)}
            g = globals()
            try:
                VIA_ACCEL.install_no_open_guard(force=True)
                suppressed = _wb.open(h.as_uri()) is False
                PRIOR._OPEN["force"] = True
                os.environ["VIA_NO_OPEN"] = "1"
                seen.clear()
                g["_RUNNER"] = fake(0)
                res = _open(h, True)
                guard_ok = suppressed and res is True and "VIA_NO_OPEN" not in (seen.get("env") or {"VIA_NO_OPEN": 1})
            finally:
                g["_RUNNER"] = None
                PRIOR._OPEN["force"] = False
                os.environ.pop("VIA_NO_OPEN", None)
                for n, f in saved.items():
                    setattr(_wb, n, f)
                st = getattr(VIA_ACCEL, "_NO_OPEN", None)
                if isinstance(st, dict):
                    st["installed"] = False
        else:
            guard_ok = True   # 加速器沒有抑制閘 = 沒有這個問題
        chk("⑥ 行程內抑制閘裝上時(主機 VIA_NO_OPEN=1 的實況)· --open 仍經子行程開,不受行程內換掉的 webbrowser 影響", guard_ok)
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, timeout=1200,
                       env=dict(os.environ, VIA_NO_OPEN="1"))
    tail = (r.stdout.strip().splitlines() or [""])[-1]
    chk("⑦ 直接前版 v0101 自測照過(子行程)", r.returncode == 0 and tail.startswith("[PASS]"), tail[:90])
    n = sum(ok)
    print("[%s] %s %s selftest · 本版 %d/%d" % ("PASS" if n == len(ok) else "FAIL", STEM, VERSION, n, len(ok)), flush=True)
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=STEM, description="VRN2 財報列標對齊 v0102 · 開頁走乾淨子行程")
    ap.add_argument("verb", nargs="?", default="run", choices=("run",))
    ap.add_argument("--fin", default=str(PRIOR.PRIOR.FIN_DEFAULT))
    ap.add_argument("--out", default=str(PRIOR.PRIOR.OUT_DEFAULT))
    ap.add_argument("--no-open", action="store_true")
    ap.add_argument("--open", action="store_true", help="VIA_NO_OPEN=1 也照開頁(經乾淨子行程)")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    PRIOR._OPEN["force"] = a.open
    rec = run(Path(a.fin), Path(a.out), open_page=not a.no_open)
    m = rec.get("mapping") or {}
    ck = (rec.get("checks") or {}).get("tally") or {}
    rs = rec.get("regex_stage") or {}
    print(f"[{STEM} {VERSION}] {rec['lamp']} · {rec.get('why')} · 對上 {m.get('mapped')}/{m.get('rows')}(正則 {rs.get('mapped_rows', 0)} · 多鍵沒對 {rs.get('ambiguous_rows', 0)})"
          f" · 驗算 {ck} · 頁 {rec.get('html')} · 開頁 {rec.get('opened')} · 回貼包 {rec.get('schema_pack')}")
    return 0 if rec["lamp"] in ("GREEN", "YELLOW") else 1


if __name__ == "__main__":
    sys.exit(main())
