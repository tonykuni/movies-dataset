#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0132 — 薄尾:all 的百分比照「子階段」算 —— 完成摘要 n/n 不推進度、換子階段重新起算、同一子階段只往前、跑完前最多 99%

容器 2026-12-02 照操作員授權「from your side … test … show me the results and the speed」實跑 v0131 all 看到:
  VDF 道只有一步,ActivateVDF 在中途印「[完成] lists_run_009 … [驗收] 輸出 2/2 檔合格」→ 2/2 被當進度 = 100%;
  v0131 的「只往前」讓這一道之後一直停在 100%(後面還要擷取幾千檔)。這是 v0131 自己帶進來的錯。
本版只換 v0131 的 Lane.pct(前版一字不動;記憶體行不當進度 · 矩陣道壓 SyntaxWarning · v0130 五道 · v0129 停錶都照舊):
  ① n/n(分子 = 分母)而且分母不是目前這個子階段的 → 是別處的「完成 / 合格」摘要,不推進度。
  ② 分母換了(或換步驟)= 新的子階段 → 從新的 n/N 重新起算(可以比上一個子階段低,畫面上的 n/N 會跟著換)。
  ③ 同一子階段(同步驟、同分母)只往前,不倒退。
  ④ 這一道還沒跑完前最多 99%;跑完才是 100%。讀不到 n/N 的第一步仍是 —%。
用法照 v0130 / v0131:Invoke-VIA-One-v0116.ps1 all。零網路 · 零 TA-Lib · 本行程不設同意閘。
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0132"
CAP = 99.0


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


V128 = PRIOR.V128
Lane = V128.Lane


def _pct(self):
    """子階段百分比:完成摘要不推 · 換子階段重算 · 同子階段只往前 · 跑完前 ≤ 99。"""
    n = len(self.steps) or 1
    if self.done:
        return 100.0
    fr = self.frac
    if fr and fr[0] == fr[1] and (self.i, fr[1]) != getattr(self, "_key", None):
        fr = None                                      # 別處的「n/n 完成 / 合格」摘要
    if fr is None:
        if getattr(self, "_shown", None) is not None and getattr(self, "_key", (None,))[0] == self.i:
            return self._shown                         # 同一步還沒有新的 n/N:沿用剛才顯示的
        return None if self.i == 0 else min(100.0 * self.i / n, CAP)
    key = (self.i, fr[1])
    if key != getattr(self, "_key", None):
        self._key, self._peak = key, 0.0               # 新的子階段:重新起算
    self._peak = max(100.0 * (self.i + fr[0] / fr[1]) / n, self._peak)
    self._shown = min(self._peak, CAP)
    return self._shown


Lane.pct = _pct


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
    with tempfile.TemporaryDirectory(prefix="hub132_") as td:
        ln = Lane("VDF", [("VDF 擷取", [], {}, ".")], Path(td))
        seq = []
        for fr in ((40, 4176), (2, 2), (5, 117), (3, 117), (100, 4176), (117, 117), None, (4176, 4176)):
            ln.frac = fr
            seq.append(round(ln.pct(), 2))
        chk("① 一步的長道:「2/2 合格」不推進度(停在 0.96)· 新子階段 5/117 重算 · 同子階段 3/117 不倒退 · 再換子階段 100/4176 照實變小 ·"
            " 別處的 117/117 不推 · 讀不到 n/N 沿用 · 本子階段 4176/4176 也只到 99",
            seq == [0.96, 0.96, 4.27, 4.27, 2.39, 2.39, 2.39, 99.0], seq)
        ln.done = True
        chk("② 跑完才 100%", ln.pct() == 100.0)
        two = Lane("環境", [("a", [], {}, "."), ("b", [], {}, ".")], Path(td))
        two.frac = None
        first = two.pct()
        two.i, two.frac = 1, None
        mid = two.pct()
        two.frac = (1, 2)
        chk("③ 多步道:第一步讀不到 n/N 是 —% · 第二步開始 = 50% · 第二步 1/2 = 75%", first is None and mid == 50.0 and two.pct() == 75.0,
            (first, mid, two.pct()))

        class FakeP:
            def __init__(self, lines, rc):
                self.stdout, self._rc = io.StringIO("".join(x + "\n" for x in lines)), rc

            def wait(self):
                return self._rc
        lane = Lane("VDF", [("x", ["a"], {}, ".")], Path(td))
        buf = io.StringIO()
        lines = ["  ① CPU/DRAM:核 4 · 可用 14982/16087 MB", "[完成] lists_run_009 · GREEN · rc 0 · [驗收] 輸出 2/2 檔合格",
                 "· fetch_lanes · [vdf_tw_market] 40/4176"]
        V128.drive([lane], out=buf, tty=True, tick=0.01, popen=lambda argv, **kw: FakeP(lines, 0))
        frames = [x for x in buf.getvalue().split("\x1b[2K") if "VDF" in x]
        running = [f for f in frames if "完成 rc" not in f]
        chk("④ 真跑一道(記憶體行 · 2/2 合格 · 40/4176):跑完前沒有任何一格是 100% 或 93% · 跑完 = 100%",
            not any(("100%" in f or "93%" in f) for f in running) and "100%" in frames[-1], frames[-3:])
    chk("⑤ 本版只換 Lane.pct;v0131 的 frac_of(記憶體行不算)· 矩陣道 build_lanes · v0130 cmd_all / run_parallel · v0129 停錶照舊",
        Lane.pct is _pct and V128.frac_of is PRIOR.frac_of and V128.build_lanes is PRIOR.build_lanes
        and V128.cmd_all.__module__ == PRIOR.PRIOR.__name__ and Lane.run.__name__ == "_run", V128.cmd_all.__module__)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("⑥ 前版 v0131 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("⑦ 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不出網 · 本行程不設同意閘 · 新檔不含本機路徑",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+(talib|requests|urllib|httpx)", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body) and not re.search(r"[A-Z]:\\{1,2}Users", src))
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=2400, cwd=str(HERE))
    chk("⑧ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    n = sum(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
