#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0128 — 薄尾(v0127 以前一字不動):all 改成三道同步推進 + 每道動態進度條與百分比

操作員 2026-12-02(主機實跑):「卡斷 · 要加入動態進度條及百分比 · 三流程同步推進」。v0127 的 all 一步一步跑、子行程的輸出照原樣
倒出來,長的一步(環境治理 plan 100 秒、VDF / VRN 擷取幾十分鐘)看起來就像卡住。本版:
  動詞 all [--plan] [--yes] [--apply] [--serial] [--base-python <python>] [--no-launch]
  · ① 拉齊檢照舊(HEAD 落後 origin/main 就紅停)。
  · 一次輸入 YES(或 --yes),同意閘只放進子行程環境(本行程與本檔都不設);之後三道同時起跑,各自獨立子行程:
      環境道:能跑閘(CGC_MDL137 run --fast --family vdf,vrn)→ 環境治理 plan(--base-python)→ env-check 清單登記
      VDF 道:本中樞 run --vdf-only --yes(VDF launch --run)
      VRN 道:本中樞 run --vrn-only --yes(VRN_MDL260)
    --no-launch:只跑環境道。
  · 進度:每道一條動態進度條 [████░░░░] 百分比 · 第幾步 / 幾步 · 目前步驟 · 子行程最近一次報的 n/N · 已過秒數 · 最後一行。
    百分比 = (已完成步數 + 本步內 n/N)÷ 步數;本步沒有 n/N 可讀就只顯示秒數與「—%」,不編數字。終端機每 0.5 秒原地重畫;
    不是終端機(導到檔案)就每 15 秒印一行心跳。
  · 每道的完整輸出寫到 VIA_Reports/vcgc/all/LANE_<道>_<時間>.log(畫面只留進度);收據 ALL_latest.json 寫三道 rc 與合併 rc。
  · --apply:環境治理 apply --approve 會在境裡裝件,不能跟 VDF / VRN 同時跑;帶 --apply 時先單獨跑完它(也有進度條),再開三道。
    重建 / 移除仍不跑(裁定 8)。
  · --serial:照 v0127 一步一步跑(含 apply)、兩個系統各開視窗。
  · rc:三道都 0 → 0;任一道非 0 → 照實取最大(不冒充綠)。
  · 最上面兩行:加速器(執行時載到)· 網路工具 SUP_MDL740(載得到;本行程不出網,擷取在子行程、經同意閘)。
零網路(本檔不出網;擷取在子行程,經同意閘)· 零 TA-Lib。操作員的打法:Invoke-VIA-One-v0115.ps1 all。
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
import os
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0128"
FRAC_RX = re.compile(r"(?:^|[\s\[(·|:])(\d{1,6})\s*/\s*(\d{1,6})(?=$|[\s\])·|,%])")
BAR_W = 24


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


CMD_HOME, TAIL_HOME = PRIOR.CMD_HOME, PRIOR.TAIL_HOME
_HUB_ROUTE_PREV = CMD_HOME.main             # v0127 的 hub_route
V126 = PRIOR.PRIOR                          # 定義 behind / plan_steps / base_python / LAUNCH 的那一層
REG = "supportive modules/registry"


# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(glob 最新;嚴禁寫死版號;本行程只驗載得到,不出網) =====
def _net_or_none():
    import glob as _g
    import importlib.util as _il
    hits = sorted(_g.glob(str(HERE / "supportive modules" / "network" / "SUP_MDL740_NetUnified_v*.py")))
    if not hits:
        return None
    try:
        spec = _il.spec_from_file_location("via_net_dyn_hub128", hits[-1])
        mod = _il.module_from_spec(spec)
        sys.modules["via_net_dyn_hub128"] = mod
        spec.loader.exec_module(mod)
        return mod
    except Exception:  # noqa: BLE001 — 載不起來照實黃,不擋
        return None
# ===== [VIA:NET-BRIDGE:END] =====


def tool_lines() -> list:
    """進度畫面最上面兩行:加速器 · 網路工具(執行時真的載到才綠;擷取仍在子行程、經同意閘)。"""
    acc = ("[加速器]   綠 · 執行時載到 %s" % Path(getattr(VIA_ACCEL, "__file__", "") or "VIA_SuperAccel_Module").name) if VIA_ACCEL is not None \
        else "[加速器]   黃 · 沒載到"
    net = _net_or_none()
    nl = ("[網路工具] 綠 · 載得到 %s · 擷取只在子行程、經同意閘(本行程不出網)" % Path(getattr(net, "__file__", "") or "SUP_MDL740").name) \
        if net is not None else "[網路工具] 黃 · SUP_MDL740_NetUnified 載不到(擷取道會照實報)"
    return [acc, nl]


def frac_of(line: str):
    """從一行輸出取最後一個合理的 n/N(0 ≤ n ≤ N,N ≥ 2);沒有回 None。日期(2026/12)這種 n > N 的不算。"""
    best = None
    for m in FRAC_RX.finditer(line or ""):
        a, b = int(m.group(1)), int(m.group(2))
        if b >= 2 and 0 <= a <= b:
            best = (a, b)
    return best


class Lane:
    def __init__(self, name: str, steps: list, logdir: Path):
        self.name, self.steps = name, steps            # steps: [(標籤, argv, env)]
        self.i, self.frac, self.last, self.rc, self.done = 0, None, "", None, False
        self.t0 = time.time()
        self.log = logdir / ("LANE_%s_%s.log" % (name, datetime.now().strftime("%Y%m%d_%H%M%S")))
        self.rcs = []

    def pct(self):
        n = len(self.steps) or 1
        if self.done:
            return 100.0
        if self.frac is None:
            return None if self.i == 0 else 100.0 * self.i / n
        return 100.0 * (self.i + self.frac[0] / self.frac[1]) / n

    def render(self) -> str:
        p = self.pct()
        fill = int(round(BAR_W * (p or 0) / 100))
        bar = "█" * fill + "░" * (BAR_W - fill)
        step = self.steps[min(self.i, len(self.steps) - 1)][0] if self.steps else "—"
        state = ("完成 rc %s" % self.rc) if self.done else ("第 %d/%d 步 %s" % (min(self.i + 1, len(self.steps)), len(self.steps), step))
        nn = (" · %d/%d" % self.frac) if (self.frac and not self.done) else ""
        return "  %-4s [%s] %5s · %s%s · %ds · %s" % (self.name, bar, ("%3.0f%%" % p) if p is not None else "  —%", state, nn,
                                                      int(time.time() - self.t0), (self.last or "")[:60])

    def run(self, popen=subprocess.Popen):
        with open(self.log, "w", encoding="utf-8", errors="replace") as lf:
            for k, (label, argv, env, cwd) in enumerate(self.steps):
                self.i, self.frac = k, None
                lf.write("=== %s · %s\n" % (label, " ".join(map(str, argv))))
                lf.flush()
                try:
                    env = dict(env or os.environ, PYTHONUNBUFFERED="1")   # 管線裡 python 預設整塊緩衝 → 強制逐行,進度才即時
                    p = popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                              text=True, encoding="utf-8", errors="replace", bufsize=1)
                    for raw in iter(p.stdout.readline, ""):
                        for line in raw.replace("\r", "\n").splitlines():
                            lf.write(line + "\n")
                            s = line.strip()
                            if s:
                                self.last = s
                                f = frac_of(s)
                                if f:
                                    self.frac = f
                    lf.flush()
                    rc = p.wait()
                    if rc is not None and rc < 0:            # POSIX:被訊號終止(-9 OOM · -15 SIGTERM)→ 128+N,照失敗算,不當 0
                        lf.write("[被訊號 %d 終止]\n" % -rc)
                        rc = 128 - rc
                except OSError as e:
                    lf.write("[起不來] %s\n" % e)
                    rc = 1
                self.rcs.append((label, rc))
                lf.write("--- rc %s\n" % rc)
        self.i, self.frac, self.done = len(self.steps), None, True
        self.rc = max((r for _, r in self.rcs), default=0)
        return self.rc


def drive(lanes: list, out=None, tty: bool | None = None, tick: float = 0.5, beat: float = 15.0, popen=subprocess.Popen) -> dict:
    """三道各起一條執行緒同時跑;主執行緒畫進度。回 {道: rc}。"""
    out = out or sys.stdout
    tty = (hasattr(out, "isatty") and out.isatty()) if tty is None else tty
    if tty and os.name == "nt":
        os.system("")                            # 開 Windows 主控台的 VT 序列(PS7 / Windows Terminal 本來就開)
    ths = [threading.Thread(target=ln.run, kwargs={"popen": popen}, daemon=True) for ln in lanes]
    for t in ths:
        t.start()
    drawn, last_beat = False, 0.0
    while True:
        alive = any(t.is_alive() for t in ths)
        if tty:
            if drawn:
                out.write("\x1b[%dF" % len(lanes))
            for ln in lanes:
                out.write("\x1b[2K" + ln.render() + "\n")
            out.flush()
            drawn = True
        elif time.time() - last_beat >= beat or not alive:
            for ln in lanes:
                out.write(ln.render() + "\n")
            out.flush()
            last_beat = time.time()
        if not alive:
            break
        time.sleep(tick)
    return {ln.name: ln.rc for ln in lanes}


def build_lanes(via: Path, py: str, bp: str | None, env_c: dict, env_plain: dict, logdir: Path, no_launch: bool = False) -> list:
    reg = via / REG
    me = str(Path(__file__).resolve())
    tail = getattr(V126, "_tail")
    gate, gov = tail(reg, "CGC_MDL137_RunGate_v*.py"), tail(reg, "CGC_MDL135_EnvGovernance_v*.py")
    bpa = ["--base-python", bp] if bp else []
    env_steps = []
    if gate:
        env_steps.append(("能跑閘", [py, me, "--accel-boot", str(gate), "run", "--fast", "--family", "vdf,vrn"], env_c, str(via)))
    if gov:
        env_steps.append(("環境治理 plan", [py, me, "--accel-boot", str(gov), "plan", *bpa], env_c, str(via)))
    env_steps.append(("env-check 清單", [py, me, "env-check"], env_plain, str(via)))
    lanes = [Lane("環境", env_steps, logdir)]
    if not no_launch:
        lanes.append(Lane("VDF", [("VDF 擷取", [py, me, "run", "--vdf-only", "--yes"], env_plain, str(via))], logdir))
        lanes.append(Lane("VRN", [("VRN 擷取", [py, me, "run", "--vrn-only", "--yes"], env_plain, str(via))], logdir))
    return lanes


def run_parallel(via: Path | None = None, plan: bool = False, yes: bool = False, apply: bool = False, no_launch: bool = False,
                 bp_override: str | None = None, run=subprocess.run, popen=subprocess.Popen, ask=None, log=print,
                 out=None, tty: bool | None = None, write_receipt: bool = True) -> int:
    via = TAIL_HOME.tool_root(Path(__file__).resolve()) if via is None else Path(via)
    py = sys.executable
    bp = V126.base_python(bp_override)
    logdir = via / "VIA_Reports" / "vcgc" / "all"
    if plan:
        log("[all] 三道同步 · 倉 %s · base python %s" % (via.parent, bp or "(取不到,不帶)"))
        for ln in tool_lines():
            log("  " + ln)
        log("  ① 拉齊:git fetch → HEAD 落後 origin/main 就停")
        if apply:
            log("  ② 先單獨跑 環境治理 apply --approve(會裝件,不跟三道同時跑)")
        for ln in build_lanes(via, py, bp, {}, {}, Path("."), no_launch):
            log("  ③ %s 道:%s" % (ln.name, " → ".join(s[0] for s in ln.steps)))
        log("  每道一條動態進度條 · 百分比 = 已完成步數 + 本步 n/N;日誌 %s" % (logdir / "LANE_<道>_<時間>.log"))
        return 0
    n, why = V126.behind(via.parent, run)
    if n is None or n > 0:
        log("[all] 紅 · %s → 先跑 CGC_MDL143_MergeMedic 尾版 sync --apply --branch main" % why)
        return 2
    log("[all] ① 已拉齊(%s)" % why)
    for ln in tool_lines():
        log(ln)
    if not TAIL_HOME._yes("要開網路同意閘(只在子行程)並三道同時跑:環境(能跑閘 · 治理 plan · 清單)· VDF · VRN?輸入 YES 繼續:", yes) \
            if ask is None else not ask():
        log("[取消] 同意閘未開,未執行。")
        return 1
    logdir.mkdir(parents=True, exist_ok=True)
    env_plain = TAIL_HOME._child_env(root=via)
    env_c = dict(env_plain, VIA_NET_CONSENT="YES", VIA_SCRAPE_CONSENT="YES")     # 只進子行程
    rc_apply = None
    if apply:
        gov = getattr(V126, "_tail")(via / REG, "CGC_MDL135_EnvGovernance_v*.py")
        if gov:
            log("[all] ② 環境治理 apply --approve(先單獨跑完;重建 / 移除不跑)")
            ap = Lane("治理", [("環境治理 apply", [py, str(Path(__file__).resolve()), "--accel-boot", str(gov), "apply", "--approve",
                                                *(["--base-python", bp] if bp else [])], env_c, str(via))], logdir)
            rc_apply = drive([ap], out=out, tty=tty, popen=popen)[ap.name]
    lanes = build_lanes(via, py, bp, env_c, env_plain, logdir, no_launch)
    log("[all] ③ %d 道同時起跑(畫面只留進度;完整輸出在各道日誌)" % len(lanes))
    rcs = drive(lanes, out=out, tty=tty, popen=popen)
    final = max([r or 0 for r in rcs.values()] + [rc_apply or 0])
    for ln in lanes:
        log("[all] %s 道 rc %s · 日誌 %s · %s" % (ln.name, ln.rc, ln.log, " · ".join("%s rc %s" % x for x in ln.rcs)))
    if write_receipt:
        res = {"tag": TAG, "utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "mode": "parallel", "rc": final,
               "rc_apply": rc_apply, "lanes": {ln.name: {"rc": ln.rc, "steps": ln.rcs, "log": str(ln.log)} for ln in lanes}}
        (logdir / "ALL_latest.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    log("[all] 畢 · rc %s%s" % (final, "" if final == 0 else "(有道非 0:看該道日誌,不冒充綠)"))
    return final


def _opt(a: list, name: str):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else None


def cmd_all(args: list) -> int:
    if "--serial" in args:
        return PRIOR.cmd_all([x for x in args if x != "--serial"])
    return run_parallel(plan="--plan" in args, yes="--yes" in args, apply="--apply" in args, no_launch="--no-launch" in args,
                        bp_override=_opt(args, "--base-python"))


def hub_route(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["all"]:
        rc = PRIOR.accel_gate(a) if "--plan" not in a else None
        return rc if rc is not None else cmd_all(a[1:])
    return _HUB_ROUTE_PREV(a)


def install() -> None:
    CMD_HOME.main = hub_route
    row = CMD_HOME.CMD.get("via-all")
    if row is not None:
        row["title"] = "一鍵:拉齊 → 三道同步(環境 · VDF · VRN)各一條動態進度條"
        row["help"] = ("一次 YES,三道同時跑、每道進度條與百分比;--apply 先單獨跑環境治理 apply;--serial 照舊一步一步;"
                       "--plan 只列;--no-launch 只跑環境道。")


install()


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["all"]:
        ident = PRIOR.accel_identity()
        print(PRIOR._accel_line(ident), file=sys.stderr, flush=True)
        rc = PRIOR.accel_gate(a, ident) if "--plan" not in a else None
        return rc if rc is not None else cmd_all(a[1:])
    return PRIOR.main(a)


def selftest() -> int:
    import io
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(假子行程 · 暫存樹;零網路)===" % TAG, flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 本行程不設同意閘",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+talib", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body))
    chk("② n/N 讀法:取最後一個合理的 · 日期 2026/12 不算 · 沒有回 None",
        frac_of("[███] 12/51 · 3s") == (12, 51) and frac_of("[計] OK 13 · 7/7 PASS") == (7, 7)
        and frac_of("2026/12/02 開始") is None and frac_of("沒有數字") is None and frac_of("[ 3/10] … [ 4/10]") == (4, 10))

    class FakeP:
        def __init__(self, lines, rc):
            self.stdout = io.StringIO("".join(l + "\n" for l in lines))
            self._rc = rc

        def wait(self):
            time.sleep(0.05)
            return self._rc
    script = {"gate": (["  [OK] vdf 1/3", "  [OK] vdf 3/3"], 0), "gov": (["  [█░] 12/51 · 探針", "  [██] 51/51"], 0),
              "check": (["[env-check] 要處理 2"], 2), "vdf": (["[ 5/96] 綠 VDF_ENG001"], 0), "vrn": (["RoundAll 10/40"], 1)}
    seen_env = []

    def fake_popen(argv, **kw):
        seen_env.append((argv, kw.get("env") or {}))
        a = " ".join(argv)
        key = "gate" if "RunGate" in a else "gov" if "EnvGovernance" in a else "check" if "env-check" in a else "vdf" if "--vdf-only" in a else "vrn"
        return FakeP(*script[key])
    with tempfile.TemporaryDirectory(prefix="hub128_") as td:
        via = Path(td) / "VeritasIntelligenceAnalytics"
        reg = via / REG
        reg.mkdir(parents=True)
        for f in ("CGC_MDL137_RunGate_v0109.py", "CGC_MDL135_EnvGovernance_v0118.py"):
            (reg / f).write_text("", encoding="utf-8")
        lanes = build_lanes(via, "PY", "/x/base", {"VIA_NET_CONSENT": "YES"}, {}, Path(td))
        chk("③ 三道:環境(能跑閘 → 治理 plan 帶 --base-python → 清單)· VDF(run --vdf-only --yes)· VRN(run --vrn-only --yes)",
            [ln.name for ln in lanes] == ["環境", "VDF", "VRN"] and [s[0] for s in lanes[0].steps] == ["能跑閘", "環境治理 plan", "env-check 清單"]
            and lanes[0].steps[1][1][-2:] == ["--base-python", "/x/base"] and lanes[1].steps[0][1][-2:] == ["--vdf-only", "--yes"]
            and lanes[2].steps[0][1][-2:] == ["--vrn-only", "--yes"])
        buf = io.StringIO()
        t0 = time.time()
        rcs = drive(lanes, out=buf, tty=True, tick=0.02, popen=fake_popen)
        txt = buf.getvalue()
        chk("④ 三道同時跑完 · rc 照各道(環境 2 · VDF 0 · VRN 1)· 終端機原地重畫(游標上移)· 每道畫到 100%",
            rcs == {"環境": 2, "VDF": 0, "VRN": 1} and "\x1b[3F" in txt and txt.count("100%") >= 3 and time.time() - t0 < 10, (rcs, txt[-400:]))
        chk("⑤b 每道子行程都帶 PYTHONUNBUFFERED=1(管線裡逐行輸出,進度條才會即時推進)",
            seen_env and all(e.get("PYTHONUNBUFFERED") == "1" for _, e in seen_env), [e.get("PYTHONUNBUFFERED") for _, e in seen_env])
        chk("⑤ 只有治理 / 能跑閘子行程帶同意閘;VDF / VRN 道靠 --yes 自己在子行程開,清單道不帶",
            all(e.get("VIA_NET_CONSENT") == "YES" for a, e in seen_env if any("RunGate" in x or "EnvGovernance" in x for x in a))
            and all(e.get("VIA_NET_CONSENT") != "YES" for a, e in seen_env if "env-check" in a or "--vdf-only" in a or "--vrn-only" in a))
        logs = [ln.log.read_text(encoding="utf-8") for ln in lanes]
        chk("⑥ 每道完整輸出寫進自己的日誌(畫面只留進度)", "12/51" in logs[0] and "--- rc 2" in logs[0] and "5/96" in logs[1] and "10/40" in logs[2])
        mid = Lane("環境", [("a", [], {}, "."), ("b", [], {}, ".")], Path(td))
        mid.i, mid.frac = 1, (12, 51)
        nofr = Lane("VDF", [("a", [], {}, ".")], Path(td))
        chk("⑦ 百分比 =(已完成步數 + 本步 n/N)÷ 步數;還沒讀到 n/N 的第一步顯示 —%(不編數字)",
            abs(mid.pct() - 100 * (1 + 12 / 51) / 2) < 0.01 and nofr.pct() is None and "  —%" in nofr.render())
        buf2 = io.StringIO()
        drive([Lane("VDF", [("x", ["a"], {}, ".")], Path(td))], out=buf2, tty=False, tick=0.01, beat=999,
              popen=lambda argv, **kw: FakeP(["1/2"], 0))
        chk("⑧ 不是終端機:不寫游標序列,印心跳行與結束行", "\x1b[" not in buf2.getvalue() and "完成 rc 0" in buf2.getvalue())
        sig = Lane("VDF", [("x", ["a"], {}, ".")], Path(td))
        sig.run(popen=lambda argv, **kw: FakeP(["1/2"], -15))
        okl = Lane("VRN", [("x", ["a"], {}, ".")], Path(td))
        okl.run(popen=lambda argv, **kw: FakeP(["2/2"], 0))
        chk("⑧b 被訊號終止的道(rc -15)算失敗:正規化成 143,合併取最大 ≠ 0;日誌記下訊號",
            sig.rc == 143 and max(sig.rc, okl.rc) == 143 and "被訊號 15 終止" in sig.log.read_text(encoding="utf-8"), sig.rc)

        class CP:
            def __init__(self, rc, out=""):
                self.returncode, self.stdout, self.stderr = rc, out, ""
        logs_out = []
        rc_b = run_parallel(via, yes=True, run=lambda c, **k: CP(0, "4" if "rev-list" in c else ""), popen=fake_popen,
                            log=lambda *a, **k: logs_out.append(" ".join(map(str, a))), out=io.StringIO(), tty=False, write_receipt=False)
        chk("⑨ HEAD 落後 → rc 2,一道都不起", rc_b == 2 and any("先跑 CGC_MDL143" in l for l in logs_out))
        seen_env.clear()
        rc_n = run_parallel(via, yes=True, run=lambda c, **k: CP(0, "0" if "rev-list" in c else ""), popen=fake_popen, ask=lambda: False,
                            log=lambda *a, **k: None, out=io.StringIO(), tty=False, write_receipt=False)
        chk("⑩ 沒輸入 YES → rc 1,一個子行程都不起", rc_n == 1 and not seen_env)
        seen_env.clear()
        rc_a = run_parallel(via, yes=True, apply=True, run=lambda c, **k: CP(0, "0" if "rev-list" in c else ""), popen=fake_popen,
                            log=lambda *a, **k: None, out=io.StringIO(), tty=False, write_receipt=True)
        order = [" ".join(a) for a, _ in seen_env]
        rcpt = json.loads((via / "VIA_Reports" / "vcgc" / "all" / "ALL_latest.json").read_text(encoding="utf-8"))
        chk("⑪ --apply:apply 先單獨跑完(第一個子行程)才開三道 · 合併 rc 取最大(2)· 收據寫三道 rc",
            "apply --approve" in order[0] and len(order) == 6 and rc_a == 2 and rcpt["rc"] == 2
            and set(rcpt["lanes"]) == {"環境", "VDF", "VRN"}, (order, rcpt))
    tl = tool_lines()
    chk("⑫b 加速器與網路工具都經語法樹導入、執行時載得到(兩行都綠)· 網路橋區塊在 · 本行程不出網",
        "[VIA:NET-BRIDGE:v0100]" in src and tl[0].startswith("[加速器]   綠") and tl[1].startswith("[網路工具] 綠")
        and not re.search(r"^\s*(import|from)\s+(requests|urllib|httpx|aiohttp)", body, re.M), tl)
    chk("⑫ 動詞 all 經本版 hub_route(含加速器閘)· --serial 走 v0127", CMD_HOME.main is hub_route and callable(PRIOR.cmd_all))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("⑬ 前版 v0127 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=2400, cwd=str(HERE))
    chk("⑭ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    n = sum(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
