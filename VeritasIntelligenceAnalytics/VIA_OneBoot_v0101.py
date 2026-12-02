#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_OneBoot v0101 — 薄尾(v0100 一字不動):拉齊醫生跑的時候有動態進度條、百分比與心跳,不再看起來卡死

操作員 2026-12-02(主機實跑 CGC_MDL143_MergeMedic sync --apply):「卡斷 · 要加入動態進度條及百分比」。醫生每一步 git 做完才印一行;
OneDrive 上 stash / 快轉 1,300 多個檔可能要好幾分鐘,中間一片空白。本版只換 v0100 的拉齊那一步:
  · 醫生子行程的輸出照常一行一行印(不吞;子行程帶 PYTHONUNBUFFERED=1,導進管線也逐行送出),同時畫一條進度條:
      暫存(髒樹 stash)25% → 分歧判定 40% → 快轉 / 合併 80% → stash 還原 95% → 終態 100%(照醫生自己印的字樣推進)
  · 安靜超過 2 秒就在同一行顯示心跳:目前階段 · 已過秒數(「OneDrive 上 git 可能要幾分鐘,別按 Ctrl+C」)。
  · 不是終端機就每 15 秒印一行心跳。醫生 rc 照實回傳;其餘(找倉 · 交給中樞)照 v0100。
  · 前版 v0100 不在載入時硬找:本檔夾 → $VIA_REPO → 工作目錄往上 → 家目錄下的 movies-dataset;都沒有就 rc 3 並印下載那一行(不丟例外)。
  · 一開始印加速器與網路工具(SUP_MDL740)狀態各一行(執行時真的載到 = 綠;載不到照實黃,不擋拉齊;本行程不出網)。
零網路(拉齊由 git 做)· 零 TA-Lib · 不設同意閘。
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
    VIA_ACCEL = None  # graceful:放在 Downloads 跑、倉還沒找到時照樣載得起來
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

TAG = "VIA_OneBoot v0101"
_STEM = "VIA_OneBoot"
HERE = Path(__file__).resolve().parent
PHASES = (("終態", 100, "完成"), ("stash 還原", 95, "還原暫存"), ("快轉", 80, "快轉 / 合併"), ("合併", 80, "快轉 / 合併"),
          ("分歧判定", 40, "分歧判定"), ("stash", 25, "暫存改動"))
BAR_W = 24


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


def prior_dirs(env=None, cwd=None, home=None, here=None) -> list:
    """找前版 v0100 的地方:本檔夾 → $VIA_REPO → 工作目錄往上 → 家目錄下 OneDrive/Documents/movies-dataset · Documents/movies-dataset
    (每個候選都看它本身與它底下的 VeritasIntelligenceAnalytics 夾)。本檔單獨被複製到 Downloads 時也找得到倉裡那支。"""
    env = os.environ if env is None else env
    roots = [Path(here) if here else HERE]
    if env.get("VIA_REPO"):
        roots.append(Path(env["VIA_REPO"]))
    c = Path(cwd) if cwd else Path.cwd()
    roots += [c, *c.parents]
    h = Path(home) if home else Path.home()
    roots += [h / "OneDrive" / "Documents" / "movies-dataset", h / "Documents" / "movies-dataset"]
    out = []
    for r in roots:
        for d in (r, r / "VeritasIntelligenceAnalytics"):
            if d not in out:
                out.append(d)
    return out


def load_prior(dirs=None):
    """(前版模組, 路徑);到處都找不到回 (None, None)——不在載入時丟例外,由 boot() 照實回 rc 3。"""
    for d in (prior_dirs() if dirs is None else dirs):
        try:
            c = [p for p in Path(d).glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)]
        except OSError:
            continue
        if c:
            pp = max(c, key=_vnum)
            spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, pp)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = mod
            spec.loader.exec_module(mod)
            return mod, pp
    return None, None


PRIOR, PRIOR_PATH = load_prior()
MISSING_PRIOR = ("[one-boot] 紅 · 找不到前版 VIA_OneBoot_v0100.py(本檔夾、$VIA_REPO、工作目錄往上、家目錄下的 movies-dataset 都沒有)。"
                 "把它下載到本檔同一夾:Invoke-WebRequest https://raw.githubusercontent.com/tonykuni/movies-dataset/main/"
                 "VeritasIntelligenceAnalytics/VIA_OneBoot_v0100.py -OutFile <本檔所在夾>\\VIA_OneBoot_v0100.py(rc 3)")


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    if PRIOR is None:
        raise AttributeError(name)
    return getattr(PRIOR, name)


def phase_of(line: str, cur: tuple) -> tuple:
    """醫生印的一行 → (百分比, 階段名);只往前不往回。"""
    for key, pct, label in PHASES:
        if key in (line or "") and pct > cur[0]:
            return pct, label
    return cur


def bar(pct: int, label: str, secs: float) -> str:
    fill = int(round(BAR_W * pct / 100))
    return "[拉齊] [%s] %3d%% · %s · 已 %d 秒%s" % ("█" * fill + "░" * (BAR_W - fill), pct, label, int(secs),
                                                "" if pct >= 100 else "(OneDrive 上 git 可能要幾分鐘,別按 Ctrl+C)")


def run_with_progress(argv: list, cwd=None, out=None, tty: bool | None = None, popen=subprocess.Popen, quiet: float = 2.0,
                      beat: float = 15.0, tick: float = 0.5) -> int:
    out = out or sys.stdout
    tty = (hasattr(out, "isatty") and out.isatty()) if tty is None else tty
    if tty and os.name == "nt":
        os.system("")
    st = {"cur": (5, "開始"), "last": time.time(), "done": False, "t0": time.time(), "bar_on": False}
    lock = threading.Lock()

    def clear_bar():
        if st["bar_on"]:
            out.write("\r\x1b[2K")
            st["bar_on"] = False

    env = dict(os.environ, PYTHONUNBUFFERED="1")             # 輸出導進管線時 python 預設整塊緩衝 → 強制逐行,階段才會即時推進
    p = popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
              encoding="utf-8", errors="replace", bufsize=1)

    def reader():
        for line in iter(p.stdout.readline, ""):
            with lock:
                if tty:
                    clear_bar()
                out.write(line if line.endswith("\n") else line + "\n")
                st["cur"] = phase_of(line, st["cur"])
                st["last"] = time.time()
                out.flush()
        st["done"] = True
    t = threading.Thread(target=reader, daemon=True)
    t.start()
    last_beat = 0.0
    while t.is_alive():
        time.sleep(tick)
        with lock:
            now = time.time()
            if tty and now - st["last"] >= quiet:
                out.write("\r\x1b[2K" + bar(st["cur"][0], st["cur"][1], now - st["t0"]))
                st["bar_on"] = True
                out.flush()
            elif not tty and now - last_beat >= beat and now - st["last"] >= quiet:
                out.write(bar(st["cur"][0], st["cur"][1], now - st["t0"]) + "\n")
                out.flush()
                last_beat = now
    rc = p.wait()
    with lock:
        if tty:
            clear_bar()
        out.write(bar(100 if rc == 0 else st["cur"][0], "完成" if rc == 0 else "醫生 rc %s" % rc, time.time() - st["t0"]) + "\n")
        out.flush()
    return rc


class _ProgressRun:
    """交給 v0100 的 boot() 當 run:醫生那一步換成有進度條的版本,其餘(中樞)照原樣 subprocess.run。"""

    def __init__(self, base=subprocess.run, runner=run_with_progress):
        self.base, self.runner = base, runner

    def __call__(self, cmd, **kw):
        if any("CGC_MDL143_MergeMedic" in str(c) for c in cmd):
            return subprocess.CompletedProcess(cmd, self.runner(list(cmd), cwd=kw.get("cwd")))
        return self.base(cmd, **kw)


# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(glob 最新;嚴禁寫死版號;本行程只驗載得到,不出網) =====
def _net_or_none():
    import glob as _g
    import importlib.util as _il
    try:
        base = _sa_hit  # 加速器橋找到的 supportive modules 夾(從倉外跑、找不到倉時是 None)
    except NameError:
        base = None
    if not base:
        return None
    hits = sorted(_g.glob(str(Path(base) / "network" / "SUP_MDL740_NetUnified_v*.py")))
    if not hits:
        return None
    try:
        hits = [max(hits, key=_vn_tool)]                 # 數字版號最大(不靠字串排序)
        spec = _il.spec_from_file_location("via_net_dyn_oneboot101", hits[-1])
        mod = _il.module_from_spec(spec)
        sys.modules["via_net_dyn_oneboot101"] = mod
        spec.loader.exec_module(mod)
        return mod
    except Exception:  # noqa: BLE001 — 載不起來照實黃,不擋拉齊
        return None
# ===== [VIA:NET-BRIDGE:END] =====


def _vn_tool(p) -> int:
    m = re.search(r"_v(\d+)$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


def _newest_tool(folder, pattern):
    """夾內數字版號最大的那支(不用字串排序;嚴禁寫死版號)。"""
    c = [p for p in Path(folder).glob(pattern) if _vn_tool(p) >= 0] if folder and Path(folder).is_dir() else []
    return max(c, key=_vn_tool) if c else None


def tool_versions(sm, accel, net) -> list:
    """加速器 / 網路工具各兩層(本體 → 核心):[(層, 載到的檔, 夾內最新檔)]。載到 ≠ 最新照實報,不自己換版(換版走 via-vcgc tools activate)。"""
    rows = []
    sm = Path(sm) if sm else None
    if accel is not None:
        canon = sys.modules.get("SUP_MDL737_SuperAccelModule")
        rows.append(("加速器本體", getattr(canon, "__file__", None), _newest_tool(sm, "SUP_MDL737_SuperAccelModule_v*.py")))
        try:
            import VeritasCeleritas as _cel  # 加速器本體把這個名字指到鎖冊的加速器核心
            cel = getattr(_cel, "__file__", None)
        except Exception:  # noqa: BLE001
            cel = None
        rows.append(("加速器核心", cel, _newest_tool(sm, "VeritasCeleritas_v*.py")))
    if net is not None:
        rows.append(("網路工具本體", getattr(net, "__file__", None), _newest_tool(sm / "network" if sm else None, "SUP_MDL740_NetUnified_v*.py")))
        aeg = getattr(net, "VIA_AEGIS_PATH", None)
        if not aeg and callable(getattr(net, "_resolve_aegis_path", None)):
            try:
                aeg = net._resolve_aegis_path()
            except Exception:  # noqa: BLE001
                aeg = None
        rows.append(("網路核心", aeg, _newest_tool(sm / "network" if sm else None, "VeritasAegisNexus_v*.py")))
    return rows


def _ver_text(rows, kinds) -> tuple:
    """回 (全是最新?, '本體 vNNNN → 核心 vNNNN' 字串, 不是最新的說明)。"""
    parts, lag = [], []
    for k, got, new in rows:
        if k not in kinds:
            continue
        gn = Path(str(got)).stem if got else "沒載到"
        parts.append(gn)
        if not got or (new is not None and _vn_tool(got) < _vn_tool(new)):
            lag.append("%s 載到 %s、夾內最新 %s" % (k, gn, Path(new).stem if new else "—"))
    return (not lag and bool(parts)), " → ".join(parts), ";".join(lag)


def net_line() -> str:
    net = _net_or_none()
    if net is None:
        return "[網路工具] 黃 · SUP_MDL740_NetUnified 載不到(從倉外跑、還找不到倉時正常;拉齊由 git 做)"
    ok, txt, lag = _ver_text(tool_versions(globals().get("_sa_hit"), None, net), ("網路工具本體", "網路核心"))
    if not ok:
        return "[網路工具] 黃 · 不是最新:%s" % lag
    return "[網路工具] 綠 · 最新 %s · 本行程不出網(拉齊由 git;擷取在中樞的子行程、經同意閘)" % txt


def accel_line() -> str:
    """加速器狀態一行(執行時真的載到才算綠;載不到照實黃,不擋拉齊)。"""
    if VIA_ACCEL is None:
        return "[加速器] 黃 · 沒載到(這支從倉外跑、還找不到倉時正常;拉齊完由中樞驗)"
    ok, txt, lag = _ver_text(tool_versions(globals().get("_sa_hit"), VIA_ACCEL, None), ("加速器本體", "加速器核心"))
    if not ok:
        return "[加速器] 黃 · 不是最新:%s(換版走 via-vcgc tools activate)" % lag
    return "[加速器] 綠 · 最新 %s(執行時載到)" % txt


def boot(args: list, **kw) -> int:
    (kw.get("log") or print)(accel_line())
    (kw.get("log") or print)(net_line())
    if PRIOR is None:
        (kw.get("log") or print)(MISSING_PRIOR)
        return 3
    kw.setdefault("run", _ProgressRun())
    return PRIOR.boot(args, **kw)


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--selftest"]:
        return selftest()
    return boot(a)


def selftest() -> int:
    import io
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(假醫生子行程;零網路)===" % TAG, flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不設同意閘",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+talib", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body))
    cur = (5, "開始")
    seq = []
    for ln in ("  [OK] 髒樹 stash · 已 stash 1 件", "  [OK] 分歧判定 BEHIND", "  [OK] ff 快轉 · Updating files", "  [OK] stash 還原 · 原樣還原",
               "[醫生] 終態 OK", "  [OK] 髒樹 stash(不應倒退)"):
        cur = phase_of(ln, cur)
        seq.append(cur[0])
    chk("② 階段照醫生字樣推進:25 → 40 → 80 → 95 → 100,只往前不倒退", seq == [25, 40, 80, 95, 100, 100], seq)

    class SlowP:
        def __init__(self, lines, gap, rc):
            self._lines, self._gap, self._rc = list(lines), gap, rc
            self.stdout = self

        def readline(self):
            if not self._lines:
                return ""
            time.sleep(self._gap)
            return self._lines.pop(0) + "\n"

        def wait(self):
            return self._rc
    buf = io.StringIO()
    rc = run_with_progress(["py", "CGC_MDL143_MergeMedic_v0105.py"], out=buf, tty=True, quiet=0.05, tick=0.02,
                           popen=lambda *a, **k: SlowP(["  [OK] 髒樹 stash", "  [OK] ff 快轉", "[醫生] 終態 OK"], 0.2, 0))
    txt = buf.getvalue()
    chk("③ 安靜時畫進度條與心跳(同一行重畫)· 醫生每一行照印 · 結束 100% 完成 · rc 照回",
        rc == 0 and "[拉齊] [" in txt and "\r\x1b[2K" in txt and "髒樹 stash" in txt and "終態 OK" in txt
        and " 100% · 完成" in txt and "別按 Ctrl+C" in txt, txt[-300:])
    seen_kw = []
    run_with_progress(["x"], out=io.StringIO(), tty=False, quiet=9, tick=0.01,
                      popen=lambda *a, **k: seen_kw.append(k) or SlowP(["[醫生] 終態 OK"], 0.0, 0))
    chk("③b 醫生子行程帶 PYTHONUNBUFFERED=1(管線裡逐行輸出,進度才會即時推進)",
        seen_kw and seen_kw[0].get("env", {}).get("PYTHONUNBUFFERED") == "1", seen_kw[:1])
    buf2 = io.StringIO()
    rc2 = run_with_progress(["x"], out=buf2, tty=False, quiet=0.01, beat=0.05, tick=0.02,
                            popen=lambda *a, **k: SlowP(["  [OK] 髒樹 stash", "[醫生] 終態 FAIL"], 0.15, 1))
    t2 = buf2.getvalue()
    chk("④ 不是終端機:不寫游標序列、印心跳行 · 醫生失敗 rc 1 照回、結尾寫醫生 rc", rc2 == 1 and "\x1b[" not in t2 and "醫生 rc 1" in t2, t2)
    seen = []
    pr = _ProgressRun(base=lambda cmd, **kw: seen.append(("base", cmd)) or subprocess.CompletedProcess(cmd, 0),
                      runner=lambda argv, cwd=None: seen.append(("prog", argv)) or 0)
    with tempfile.TemporaryDirectory(prefix="oneboot101_") as td:
        repo = Path(td) / "movies-dataset"
        reg = repo / "VeritasIntelligenceAnalytics" / "supportive modules" / "registry"
        reg.mkdir(parents=True)
        (reg / "CGC_MDL143_MergeMedic_v0105.py").write_text("", encoding="utf-8")
        (repo / "VeritasIntelligenceAnalytics" / "VCGC_CommandHub_v0128.py").write_text("", encoding="utf-8")
        rc3 = boot(["all", "--plan"], repo=repo, run=pr, py="PY", log=lambda *a, **k: None)
    chk("⑤ all:醫生那一步走進度條版本,中樞那一步照原樣;順序 醫生 → 中樞 · rc 0",
        rc3 == 0 and [k for k, _ in seen] == ["prog", "base"] and "CGC_MDL143_MergeMedic_v0105.py" in seen[0][1][3]
        and seen[1][1][-2:] == ["all", "--plan"], seen)
    chk("⑤b 一開始印加速器與網路工具狀態(本行程載到 = 綠)· 網路橋區塊在 · 本行程不出網",
        accel_line().startswith("[加速器] 綠 · 最新") and net_line().startswith("[網路工具] 綠 · 最新") and "[VIA:NET-BRIDGE:v0100]" in src
        and not re.search(r"^\s*(import|from)\s+(requests|urllib|httpx|aiohttp)", body, re.M), (accel_line(), net_line()))
    with tempfile.TemporaryDirectory(prefix="oneboot101_alone_") as td:
        alone = Path(td) / "Downloads"
        alone.mkdir()
        (alone / Path(__file__).name).write_text(src, encoding="utf-8")
        cp0 = subprocess.run([sys.executable, str(alone / Path(__file__).name), "all", "--plan"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=300, cwd=str(alone),
                             env=dict(os.environ, VIA_REPO=str(Path(td) / "nowhere"), HOME=str(td), USERPROFILE=str(td)))
        fake = Path(td) / "repo" / "VeritasIntelligenceAnalytics"
        fake.mkdir(parents=True)
        (fake / "VIA_OneBoot_v0100.py").write_text(PRIOR_PATH.read_text(encoding="utf-8"), encoding="utf-8")
        mod, pp = load_prior(prior_dirs(env={"VIA_REPO": str(Path(td) / "repo")}, cwd=alone, home=Path(td) / "h", here=alone))
    chk("⑤c 單獨被複製到別的夾、到處都沒有前版 → 不丟例外,rc 3 + 印下載前版那一行;$VIA_REPO 指到倉 → 從倉裡找到前版",
        cp0.returncode == 3 and "Traceback" not in (cp0.stdout + cp0.stderr) and "VIA_OneBoot_v0100.py -OutFile" in cp0.stdout
        and mod is not None and pp == fake / "VIA_OneBoot_v0100.py", (cp0.returncode, (cp0.stdout + cp0.stderr)[-300:]))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("⑥ 前版 v0100 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=600, cwd=str(HERE))
    chk("⑦ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    n = sum(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
