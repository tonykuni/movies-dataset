#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0129 — 薄尾:all 的每道計時從該道真正起跑算起,跑完就停(不再一路數到最後一道結束)

操作員 2026-12-02 主機實錄:三道畫面同時顯示「727s」—— VRN 道一開跑就因報告夾不在略過(rc 3),畫面上卻跟環境道一起數到 727 秒。
  原因:v0128 Lane.render 的秒數是 time.time() − t0,道完成後仍一直往上數;t0 也是建道時間而不是起跑時間。
本版只換 v0128 Lane 的兩個方法(v0128 一字不動;三道同步 · 進度條 · 百分比 · 日誌 · 收據全照 v0128):
  ① run:起跑時重設 t0、結束時記 t_end(例外也記)。
  ② render:道完成後秒數凍結在 t_end − t0。
用法照 v0128(Invoke-VIA-One-v0116.ps1 all;OneBoot 自動取本版)。零網路 · 零 TA-Lib · 不設同意閘。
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
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0129"


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
if PRIOR_PATH.stem in sys.modules:
    PRIOR = sys.modules[PRIOR_PATH.stem]
else:
    _spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem, PRIOR_PATH)
    PRIOR = importlib.util.module_from_spec(_spec)
    sys.modules[PRIOR_PATH.stem] = PRIOR
    _spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


Lane = PRIOR.Lane
_V128_RUN, _V128_RENDER = Lane.run, Lane.render


def _run(self, popen=subprocess.Popen):
    self.t0, self.t_end = time.time(), None              # 從真正起跑算(建道到起跑之間不算)
    try:
        return _V128_RUN(self, popen=popen)
    finally:
        self.t_end = time.time()                         # 完成(含例外)就停錶


def _render(self) -> str:
    t_end = getattr(self, "t_end", None)
    if t_end is None:
        return _V128_RENDER(self)
    keep = self.t0
    self.t0 = keep + (time.time() - t_end)               # 讓 v0128 的「現在 − t0」剛好等於「t_end − 起跑」
    try:
        return _V128_RENDER(self)
    finally:
        self.t0 = keep


Lane.run, Lane.render = _run, _render


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(a)


def selftest() -> int:
    import io
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(假子行程 · 暫存夾;零網路)===" % TAG, flush=True)

    class FakeP:
        def __init__(self, lines, rc, wait=0.0):
            self.stdout = io.StringIO("".join(l + "\n" for l in lines))
            self._rc, self._w = rc, wait

        def wait(self):
            time.sleep(self._w)
            return self._rc
    with tempfile.TemporaryDirectory(prefix="hub129_") as td:
        fast = Lane("VRN", [("x", ["a"], {}, ".")], Path(td))
        slow = Lane("環境", [("y", ["b"], {}, ".")], Path(td))
        time.sleep(1.2)                                   # 建道到起跑隔 1.2 秒:不該算進去
        popen = lambda argv, **kw: FakeP(["1/1"], 3 if argv == ["a"] else 0, 0.0 if argv == ["a"] else 2.3)
        rcs = PRIOR.drive([fast, slow], out=io.StringIO(), tty=False, tick=0.05, beat=999, popen=popen)
        later = fast.render()
        secs = int(re.search(r"· (\d+)s ·", later).group(1))
        chk("① 先完成的道停錶:VRN 道 0 秒就完成,等慢道 2.3 秒跑完後再畫仍是 0s(v0128 會跟著數到 2s 以上)",
            rcs == {"VRN": 3, "環境": 0} and secs == 0 and "完成 rc 3" in later, (rcs, later))
        chk("② 起跑才開始計時(建道後等的 1.2 秒不算)· 慢道停在 2s · 停錶後 t0 還原",
            int(re.search(r"· (\d+)s ·", slow.render()).group(1)) == 2 and slow.t_end is not None
            and slow.t_end - slow.t0 < 3.0, slow.render())
        bad = Lane("VDF", [("z", ["c"], {}, ".")], Path(td) / "沒有這個夾")
        bad.run(popen=popen)
        chk("③ 道出例外(日誌夾不在)照 v0128 記 rc 1,也照樣停錶", bad.rc == 1 and bad.done and bad.t_end is not None, (bad.rc, bad.t_end))
    chk("④ v0128 的 Lane 兩個方法已換成本版(drive / build_lanes / run_parallel 用的就是這個類)",
        PRIOR.Lane.run is _run and PRIOR.Lane.render is _render)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("⑤ 前版 v0128 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("⑥ 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不出網 · 本行程不設同意閘",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+(talib|requests|urllib|httpx)", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body))
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=2400, cwd=str(HERE))
    chk("⑦ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    n = sum(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
