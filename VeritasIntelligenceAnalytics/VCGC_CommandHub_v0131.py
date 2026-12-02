#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0131 — 薄尾:all 的進度條只讀真正的進度 n/N、百分比只往前走、矩陣道不印舊檔語法警告

容器 2026-12-02 實跑 v0130 all 看到三件(操作員令「啟動 vdf vrn 若有問題邊啟動邊解決」):
  ① VDF 道一起跑就跳到 93%「14982/16087」—— 那是 ActivateVDF 印的「可用 14982/16087 MB」記憶體,不是進度。
     本版 frac_of:n/N 後面緊接單位(MB · GB · KB · MiB · GiB · TB · 秒 · s · ms · %)或前面是「可用 / 記憶體 / RAM / DRAM / 剩」就不算。
  ② 同一步裡各子階段各報各的 n/N(VRN 先 8/94 → 9%,再 1/7 → 14%,又可能更小)→ 百分比忽上忽下。
     本版每道記住已顯示過的最高百分比,同一道只往前走(換步驟本來就往上;完成 = 100)。
  ③ 矩陣道的最後一行是被掃描的舊檔 SyntaxWarning(「invalid escape sequence」)。本版矩陣道子行程帶 PYTHONWARNINGS=ignore::SyntaxWarning
     (只壓這一類警告,不改被掃的檔;掃描結果照舊)。
v0128 三道同步 · v0129 停錶 · v0130 研報夾 / 矩陣 / 連結道全照舊(前版一字不動)。用法照 v0130:Invoke-VIA-One-v0116.ps1 all。
零網路 · 零 TA-Lib · 本行程不設同意閘。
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
TAG = "VCGC_CommandHub v0131"
UNIT_RX = re.compile(r"^\s*(?:[KMGT]i?B\b|MB|GB|KB|TB|ms\b|s\b|秒|%)", re.I)
MEM_BEFORE_RX = re.compile(r"(可用|記憶體|RAM|DRAM|剩)\s*$", re.I)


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


V128 = PRIOR.V128                                      # v0130 已解出的那一層(Lane · drive · frac_of · build_lanes)
Lane = V128.Lane
_V128_PCT = Lane.pct
_V130_BUILD = V128.build_lanes                         # 已是 v0130 的五道版


# ---------------------------------------------------------------- ① 只讀真正的進度
def frac_of(line: str):
    """最後一個合理的 n/N(0 ≤ n ≤ N,N ≥ 2);n/N 後面接單位、或前面是記憶體字樣的不算。"""
    best = None
    s = line or ""
    for m in V128.FRAC_RX.finditer(s):
        a, b = int(m.group(1)), int(m.group(2))
        if b < 2 or not 0 <= a <= b:
            continue
        if UNIT_RX.match(s[m.end():]) or MEM_BEFORE_RX.search(s[:m.start(1)]):
            continue
        best = (a, b)
    return best


# ---------------------------------------------------------------- ② 百分比只往前走
def _pct(self):
    p = _V128_PCT(self)
    if p is None:
        return getattr(self, "_peak", None)
    peak = max(p, getattr(self, "_peak", None) or 0.0)
    self._peak = peak
    return peak


# ---------------------------------------------------------------- ③ 矩陣道不印舊檔語法警告
def build_lanes(*a, **kw) -> list:
    lanes = _V130_BUILD(*a, **kw)
    for ln in lanes:
        if ln.name == "矩陣":
            ln.steps = [(lb, argv, dict(env or {}, PYTHONWARNINGS="ignore::SyntaxWarning"), cwd) for lb, argv, env, cwd in ln.steps]
    return lanes


V128.frac_of, Lane.pct, V128.build_lanes = frac_of, _pct, build_lanes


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
    mem = "  ① CPU/DRAM:核 4 · 可用 14982/16087 MB → 並行 3 條"
    chk("① 記憶體行不當進度:「可用 14982/16087 MB」· 「3.5/16 GiB」· 「剩 120/500 秒」都不算;真進度「[4/117] GREEN」· 「8/94」照讀;日期 2026/12 仍不算",
        frac_of(mem) is None and frac_of("記憶體 3/16 GiB") is None and frac_of("剩 120/500 秒") is None
        and frac_of("· engine_launch 00:49 · [4/117] GREEN 9.2s") == (4, 117) and frac_of("[進度] 8/94 ② 診斷") == (8, 94)
        and frac_of("2026/12/02 開始") is None and frac_of("可用 14982/16087 MB · [5/96] 綠") == (5, 96))
    with tempfile.TemporaryDirectory(prefix="hub131_") as td:
        ln = Lane("VRN", [("a", [], {}, "."), ("b", [], {}, ".")], Path(td))
        seq = []
        for i, fr in ((0, (8, 94)), (0, (1, 7)), (0, (3, 94)), (0, None), (1, (1, 50))):
            ln.i, ln.frac = i, fr
            seq.append(round(ln.pct(), 1))
        chk("② 百分比只往前走:同一步子階段換了分母(8/94 → 1/7 → 3/94)不倒退;讀不到 n/N 時沿用已顯示的;換下一步照常往上",
            seq == sorted(seq) and seq[0] == round(100 * 8 / 94 / 2, 1) and seq[1] == round(100 * 1 / 7 / 2, 1) and seq[2] == seq[1]
            and seq[3] == seq[1] and seq[4] > 50, seq)
        fresh = Lane("VDF", [("a", [], {}, ".")], Path(td))
        chk("②b 還沒讀到 n/N 的第一步照舊顯示 —%(不編數字)· 完成 = 100", fresh.pct() is None and "  —%" in fresh.render())

        class FakeP:
            def __init__(self, lines, rc):
                self.stdout, self._rc = io.StringIO("".join(x + "\n" for x in lines)), rc

            def wait(self):
                return self._rc
        lane = Lane("VDF", [("x", ["a"], {}, ".")], Path(td))
        buf = io.StringIO()
        V128.drive([lane], out=buf, tty=True, tick=0.01, popen=lambda argv, **kw: FakeP([mem, "[3/117] GREEN"], 0))
        frames = [x for x in buf.getvalue().split("\x1b[2K") if "VDF" in x]
        chk("③ 真跑一道:記憶體行出現時進度條不會跳到 93%(只看得到 n/117 或 100%)", not any("93%" in f for f in frames) and "100%" in frames[-1],
            frames[-3:])
        via = Path(td) / "VeritasIntelligenceAnalytics"
        reg = via / V128.REG
        reg.mkdir(parents=True)
        for f in ("CGC_MDL137_RunGate_v0109.py", "CGC_MDL135_EnvGovernance_v0118.py", "CGC_MDL253_ToolingInventory_v0107.py"):
            (reg / f).write_text("", encoding="utf-8")
        PRIOR.STATE.update({"sources": None, "matrix": True})
        lanes = V128.build_lanes(via, "PY", None, {}, {"A": "1"}, Path(td))
        mx = next(x for x in lanes if x.name == "矩陣")
        others = [x for x in lanes if x.name != "矩陣"]
        chk("④ 矩陣道子行程帶 PYTHONWARNINGS=ignore::SyntaxWarning(只壓這一類,其他環境照帶)· 其他道不動 · 五道照舊",
            [x.name for x in lanes] == ["環境", "VDF", "VRN", "矩陣", "連結"]
            and mx.steps[0][2].get("PYTHONWARNINGS") == "ignore::SyntaxWarning" and mx.steps[0][2].get("A") == "1"
            and mx.steps[0][2].get("VIA_FROM_VCGC") == "YES"
            and all("PYTHONWARNINGS" not in (s[2] or {}) for x in others for s in x.steps), [(x.name, x.steps[0][2]) for x in lanes])
    chk("⑤ v0128 的 frac_of · Lane.pct · build_lanes 已換成本版;v0130 的 cmd_all · run_parallel · v0129 停錶照舊",
        V128.frac_of is frac_of and Lane.pct is _pct and V128.build_lanes is build_lanes
        and V128.cmd_all is PRIOR.cmd_all and V128.run_parallel is PRIOR.run_parallel and Lane.run.__name__ == "_run")
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("⑥ 前版 v0130 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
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
