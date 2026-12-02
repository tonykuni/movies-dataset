#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0125 — 薄尾(v0124 以前一字不動):每天開機更新進 Python(動詞 boot-update)

操作員 2026-12-01:「All functions should be embedded in PY codes … The only function for PS code you just to activate PY codes」
+「繼續」「Help me (re)place the older」(第一批:每天會碰到的 PS)。supportive modules/registry/via_boot_update.ps1 在 PS 裡跑 47 步
(擷取前查庫 → 增量缺口 → OmniFetch … → ⑳ 收尾閘);本版把同一張步驟表、同一套規則搬進來,舊 .ps1 一字不動(L70,留檔回退):
  動詞 boot-update [--plan] [--yes] [--force]
  · --plan:只列步驟(各步解析到的尾版 · 缺件)與家族境 python,零寫入、不開同意閘。
  · 其餘:先印計畫,操作員輸入 YES(或明帶 --yes)才開網路同意閘,且只放進子行程的環境(本行程與本檔都不設;同 via-run 前例)。
  · 規則照 .ps1:鎖夾 .last_boot_update.lock(已有 = BUSY rc 3)· 今天(台北)已更且已驗 = SKIP rc 0(--force 照跑)·
    家族境 python 取 CGC_MDL136 EntryBridge `envpy vdf --json`(取不到 = base 退路並寫進日誌)· 前兩步失敗即停 rc 2 ·
    ⑪ 起子行程帶 VIA_NO_OPEN=1 · 缺件記 ABSENT(rc 3)· 全部 rc 0 才寫 marker 與 verified(COMPLETE rc 0),否則 INCOMPLETE rc 1 ·
    日誌 VIA_Reports/boot_update_logs/BOOT_<時間>_py.log(每步 rc 一行,與 .ps1 同格式)。
  · 每一步都經 --accel-boot 以家族境 python 起(子行程先載加速器);終端機每步一行進度(長跑心跳)。
操作員的打法:Invoke-VIA-One-v0114.ps1 boot-update(唯一啟動 PS);容器的 via_boot_update.sh 不動。零 TA-Lib。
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
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import importlib.util
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0125"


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
_HUB_ROUTE_PREV = CMD_HOME.main             # v0124 的 hub_route
TPE = timezone(timedelta(hours=8))           # 台北沒有夏令時間;不靠 tzdata(Windows 的 python 常常沒有)
DIRS = {"REG": "supportive modules/registry", "ENG": "functional modules/VDF/engine", "VRN": "functional modules/VRN",
        "GRP": "functional modules/GroupIndex/engine", "VIA:functional modules/VAP/engine": "functional modules/VAP/engine"}
MEGA = "functional modules/VDF/output_hub/mega"
STOP_FIRST = 2                               # 前兩步(查庫 · 增量缺口)失敗即停
NO_OPEN_FROM = "⑪"                           # ⑪ 起子行程帶 VIA_NO_OPEN=1
ENVPY_FAMILY = "CGC_MDL136_EntryBridge"
# (標籤, 夾, 尾版樣式或 =固定檔名, 參數) —— 逐列取自 via_boot_update.ps1 的 Step 行(同序 47 步)
STEPS = (
    ('擷取前查庫（正主目錄；失敗即停）', 'REG', 'CGC_MDL123_DataHome_v*.py', ('catalog',)),
    ('增量缺口（不使用舊目錄猜）', 'ENG', 'VDF_ENG089_IncrementalFetchGate_v*.py', ('plan', '--deep')),
    ('① OmniFetch 全車道', 'ENG', 'VDF_ENG055_OmniFetch_v*.py', ('run',)),
    ('② 價格增量', 'ENG', 'VDF_ENG054_TWDailyBackfill_v*.py', ('run',)),
    ('②b 調整後價格層(批178)', 'ENG', 'VDF_ENG060_AdjPriceLayer_v*.py', ('build',)),
    ('②c 因子庫(批188)', 'ENG', 'VDF_ENG061_FeatureStore_v*.py', ('build',)),
    ('③ 籌碼增量+衍生', 'ENG', 'VDF_ENG056_ChipBackfill_v*.py', ('run',)),
    ('③b 籌碼衍生', 'ENG', 'VDF_ENG056_ChipBackfill_v*.py', ('--derive',)),
    ('④a 主動 ETF 宇宙日更(批374;A 碼律+國內成分揭露律;ENG077)', 'ENG', 'VDF_ENG077_ActiveETFUniverse_v*.py', ('run',)),
    ('④ 主動 ETF 持股(PARTIAL 常態)', 'ENG', '=VDF_ENG051_ActiveTWETF_Holdings.py', ()),
    ('④b 主動 ETF 每日持股史深覆蓋+缺口回補(批375;ENG078;IPO 起)', 'ENG', 'VDF_ENG078_ActiveETFHoldingsHistory_v*.py', ('daily',)),
    ('⑥ 逐股成交值增量(批154)', 'ENG', 'VDF_ENG057_TradingValueBackfill_v*.py', ('run',)),
    ('⑦ 分析師估值快照(批155)', 'ENG', 'VDF_ENG059_EstimateBands_v*.py', ('run',)),
    ('⑦b 驗證共識庫(批176)', 'VRN', 'VRN_ENG069_ConsensusDB_v*.py', ('build',)),
    ('⑦c Yahoo 共識(批194)', 'VRN', 'VRN_ENG070_YahooConsensus_v*.py', ('run',)),
    ('⑦d 月營收(批194)', 'ENG', 'VDF_ENG063_MonthlyRevenue_v*.py', ('run',)),
    ('⑦e 鉅亨 FactSet 共識(批199)', 'VRN', 'VRN_ENG071_CnyesFusion_v*.py', ('run',)),
    ('⑦f 共識新快照 ADJ 重算(ENG069 正主)', 'VRN', 'VRN_ENG069_ConsensusDB_v*.py', ('build',)),
    ('⑧ 台股輪動日快照(批153)', 'GRP', 'GRP_ENG040_GroupingRotationRunner_v*.py', ('run', 'tw')),
    ('⑧b 族群因子層(批193)', 'ENG', 'VDF_ENG062_GroupFeatureLayer_v*.py', ('build',)),
    ('⑤ 對帳', 'ENG', 'VDF_ENG055_OmniFetch_v*.py', ('--status',)),
    ('⑨a 五系統分頁', 'REG', 'CGC_MDL088_SystemTestPages_v*.py', ('run',)),
    ('⑨b 系統樞紐', 'REG', 'CGC_MDL090_SystemHub_v*.py', ('run',)),
    ('⑨b2 統一殼四頁(批324)', 'REG', 'CGC_MDL116_UnifiedShell_v*.py', ()),
    ('⑨b4 系統總台六主體(批332)', 'REG', 'CGC_MDL120_SystemUI_v*.py', ()),
    ('⑨b3 治理主控台(批324)', 'REG', 'CGC_MDL105_GovernanceConsole_v*.py', ()),
    ('⑨c 儀表板', 'VIA:functional modules/VAP/engine', 'VAP_ENG009_DashboardUI_v*.py', ('run',)),
    ('⑨d 每日觀察', 'VRN', 'VRN_ENG068_DailyBrief_v*.py', ('run',)),
    ('⑩a ETF 持股×共識增益(批243)', 'ENG', 'VDF_ENG067_ConsensusEnrichment_v*.py', ('run',)),
    ('⑩b 主動 ETF×共識分析(批264)', 'ENG', 'VDF_ENG068_ETFConsensusAnalysis_v*.py', ('run',)),
    ('⑩c 月營收×共識分析(批264)', 'ENG', 'VDF_ENG069_RevenueConsensusAnalysis_v*.py', ('run',)),
    ('⑩c2 主動 ETF×月營收合流(批373;ENG076)', 'ENG', 'VDF_ENG076_ETFRevenueMomentum_v*.py', ('run',)),
    ('⑩d 測試總表(批257)', 'REG', 'CGC_MDL104_TestResultsHub_v*.py', ()),
    ('⑩e 三軌矩陣(批267)', 'REG', 'CGC_MDL110_TriTestMatrix_v*.py', ()),
    ('⑩f 標準儀表板模板(批279)', 'VIA:functional modules/VAP/engine', 'VAP_ENG014_StdDashboardTemplate_v*.py', ('run',)),
    ('⑩g 統一編號冊(批287)', 'REG', 'CGC_MDL113_UnifiedRegistry_v*.py', ()),
    ('⑩h AIO 健康圖(批288)', 'REG', 'CGC_MDL114_CommandCenterBridge_v*.py', ('run',)),
    ('⑪ 四專案完工矩陣(批368;MDL131)', 'REG', 'CGC_MDL131_ProjectCompletion_v*.py', ('build',)),
    ('⑫ 產品資格閘(批376;MDL133;九閘;只讀存證)', 'REG', 'CGC_MDL133_ProductGate_v*.py', ('build',)),
    ('⑬ 環境治理全景(批381;MDL135;唯讀 run --offline;LKGC 快照)', 'REG', 'CGC_MDL135_EnvGovernance_v*.py', ('run', '--offline', '--quiet')),
    ('⑭ 單一入口燈板(批383;MDL136;零網路;VIA_Reports/entry)', 'REG', 'CGC_MDL136_EntryBridge_v*.py', ('status', '--quiet')),
    ('⑮ 本機三庫整併盤點(批383;ENG079;scan 唯讀;三庫不在=誠實 ABSENT 不寫)', 'ENG', 'VDF_ENG079_LocalDbConsolidate_v*.py', ('scan',)),
    ('⑯ 能跑閘(批384;MDL137;家族境 python 真跑引擎自測 --fast;境缺=base 退路誠實黃)', 'REG', 'CGC_MDL137_RunGate_v*.py', ('run', '--fast', '--quiet')),
    ('⑰ 台股日交易×籌碼數量對齊核對(批390;VDF_ENG081 check;唯讀;庫缺/籌碼落後=誠實不假綠)', 'ENG', 'VDF_ENG081_UniverseAlign_v*.py', ('check',)),
    ('⑱ 輸入主控台頁再生(批390;MDL139 build;零 CDN;零網路)', 'REG', 'CGC_MDL139_InputConsole_v*.py', ('build',)),
    ('⑲ 接棒狀態台再生(批392;MDL140 build;只讀現役 *_latest.json;零網路)', 'REG', 'CGC_MDL140_HandoverConsole_v*.py', ('build',)),
    ('⑳ 收尾閘(批398;MDL141 all 只讀:VRN 逐份五段鏈+核對態、VAP 逐圖驗;無報告/無圖=誠實黃)', 'REG', 'CGC_MDL141_ClosingGate_v*.py', ('all',)),
)
NEW_CMDS = {
    "via-boot-update": {"name": "via-boot-update", "group": "主控", "title": "每天開機更新(47 步 · 每日首跑才實跑)",
                        "target": ["boot-update"], "plugin": "本中樞(步驟表取自 via_boot_update.ps1;經加速器預載)",
                        "help": "先印計畫,輸入 YES 才開網路同意閘且只放進子行程;--plan 只列 · --yes 不問 · --force 今天已更也照跑。"
                                "鎖 · 今日 marker · 家族境 python · 前兩步失敗即停 · ⑪ 起不開頁,規則照 via_boot_update.ps1。",
                        "examples": ["via-boot-update --plan", "via-boot-update", "via-boot-update --yes"], "ask": [], "replaces": []},
}


def resolve(via: Path, steps=STEPS) -> list:
    """每步解析到的檔:樣式 → 同夾檔名排序最後一支(同 .ps1 Newest:Sort-Object Name);=檔名 → 固定檔。"""
    out = []
    first = next((i for i, st in enumerate(steps) if st[0].startswith(NO_OPEN_FROM)), len(steps))
    for i, (label, d, pat, args) in enumerate(steps):
        base = via / DIRS[d]
        if pat.startswith("="):
            p = base / pat[1:]
            path = p if p.is_file() else None
        else:
            hits = sorted(base.glob(pat), key=lambda q: q.name) if base.is_dir() else []
            path = hits[-1] if hits else None
        out.append({"label": label, "path": path, "args": list(args), "no_open": i >= first})
    return out


def family_python(via: Path, run=subprocess.run) -> tuple:
    """CGC_MDL136 EntryBridge `envpy vdf --json` → (python, 狀態);取不到 = (目前這支 python, base 退路與理由)。"""
    t = sorted((via / DIRS["REG"]).glob(ENVPY_FAMILY + "_v*.py"), key=lambda q: q.name)
    if not t:
        return sys.executable, "base(尺缺:%s_v*.py 不在)" % ENVPY_FAMILY
    try:
        cp = run([sys.executable, str(t[-1]), "envpy", "vdf", "--json"], capture_output=True, text=True, timeout=120, cwd=str(via))
        line = [ln for ln in (cp.stdout or "").splitlines() if ln.strip()][-1:]
        r = json.loads(line[0]) if line else {}
    except (subprocess.TimeoutExpired, OSError, ValueError, IndexError) as e:
        return sys.executable, "base(envpy 失敗:%s)" % type(e).__name__
    py = str(r.get("python") or "")
    if py and Path(py).exists():
        return py, "%s(%s)" % (r.get("state"), r.get("source"))
    return sys.executable, "base(envpy 無解:%s)" % (line[0][:120] if line else "空")


def today_tpe(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).astimezone(TPE).strftime("%Y-%m-%d")


def boot_update(via: Path | None = None, plan: bool = False, yes: bool = False, force: bool = False, steps=STEPS,
                run=subprocess.run, ask=None, py: str | None = None, log=print) -> int:
    via = TAIL_HOME.tool_root(Path(__file__).resolve()) if via is None else Path(via)
    rows = resolve(via, steps)
    py, py_state = (py, "指定") if py else family_python(via, run)
    absent = [r["label"] for r in rows if r["path"] is None]
    log("[boot-update] %d 步 · 缺件 %d · 家族境 python %s · %s" % (len(rows), len(absent), py, py_state), flush=True)
    if plan:
        for i, r in enumerate(rows, 1):
            log("  %2d/%d %-6s %s%s" % (i, len(rows), "ABSENT" if r["path"] is None else "OK", r["label"][:60],
                                       "" if r["path"] is None else " → %s %s" % (r["path"].name, " ".join(r["args"]))))
        return 0
    mega = via / MEGA
    mark, verified, lock = mega / ".last_boot_update", mega / ".last_boot_update.verified", mega / ".last_boot_update.lock"
    logd = via / "VIA_Reports" / "boot_update_logs"
    logd.mkdir(parents=True, exist_ok=True)
    mega.mkdir(parents=True, exist_ok=True)
    today = today_tpe()
    try:
        os.mkdir(lock)
    except FileExistsError:
        log("[boot-update] BUSY:%s(另一輪尚未釋放;異常中斷須先核對工作站行程)" % lock)
        return 3
    try:
        if not force and _read(mark) == today and _read(verified) == today:
            with open(logd / "skip.log", "a", encoding="utf-8") as f:
                f.write("[boot-update] %s 已更(marker)=SKIP(py)\n" % today)
            log("[boot-update] %s 今天已更且已驗 → SKIP(--force 照跑)" % today)
            return 0
        if not TAIL_HOME._yes("本次要開網路同意閘(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT,只在子行程)並跑 %d 步?輸入 YES 繼續:" % len(rows), yes) \
                if ask is None else not ask():
            log("[取消] 同意閘未開,未執行。")
            return 1
        logf = logd / ("BOOT_%s_py.log" % datetime.now().strftime("%Y%m%d_%H%M%S"))
        base_env = TAIL_HOME._child_env(root=via)
        base_env.update({"VIA_NET_CONSENT": "YES", "VIA_SCRAPE_CONSENT": "YES"})       # 只進子行程的環境
        failed, t0 = 0, time.time()
        with open(logf, "a", encoding="utf-8") as lf:
            lf.write("=== VIA 開機更新 %s(py 載體;步驟表 = via_boot_update.ps1 同序)===\n" % today)
            lf.write("--- ⓪ 家族境 python(尺=CGC_MDL136 envpy):%s · %s(本檔不裝套件;境缺=操作員的手)\n" % (py, py_state))
            for i, r in enumerate(rows, 1):
                lf.write("--- %s\n" % r["label"])
                lf.flush()
                log("[boot-update] %2d/%d %s(已 %.0f 秒)" % (i, len(rows), r["label"][:50], time.time() - t0), flush=True)
                if r["path"] is None:
                    lf.write("  [ABSENT] 引擎缺(誠實)\n")
                    rc = 3
                else:
                    env = dict(base_env)
                    if r["no_open"]:
                        env["VIA_NO_OPEN"] = "1"
                    try:
                        cp = run([py, str(Path(__file__).resolve()), "--accel-boot", str(r["path"]), *r["args"]],
                                 stdout=lf, stderr=subprocess.STDOUT, cwd=str(via), env=env)
                        rc = cp.returncode
                    except OSError as e:
                        lf.write("  [FAIL] %s\n" % e)
                        rc = 1
                lf.write("[boot-step] rc=%s script=%s\n" % (rc, r["path"]))
                lf.flush()
                if rc != 0:
                    failed += 1
                    if i <= STOP_FIRST:
                        log("[boot-update] 第 %d 步失敗即停 · rc %s · log=%s" % (i, rc, logf))
                        return 2
            lf.write("=== 畢(誠實三態見上)===\n")
        if failed == 0:
            mark.write_text(today + "\n", encoding="utf-8")
            verified.write_text(today + "\n", encoding="utf-8")
            log("[boot-update] COMPLETE:子步 rc 全為 0;資料涵蓋仍以各閘為準 · log=%s" % logf)
            return 0
        log("[boot-update] INCOMPLETE:%d 個子步非零;同日可重試 · log=%s" % (failed, logf))
        return 1
    finally:
        try:
            os.rmdir(lock)
        except OSError as e:
            log("[boot-update] 鎖夾移不掉(%s):%s" % (type(e).__name__, lock))


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def cmd_boot_update(args: list) -> int:
    return boot_update(plan="--plan" in args, yes="--yes" in args, force="--force" in args)


def hub_route(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["boot-update"]:
        rc = PRIOR.accel_gate(a) if "--plan" not in a else None
        return rc if rc is not None else cmd_boot_update(a[1:])
    return _HUB_ROUTE_PREV(a)


def install() -> None:
    CMD_HOME.main = hub_route
    for k, v in NEW_CMDS.items():
        if k not in CMD_HOME.CMD:
            CMD_HOME.COMMANDS.append(dict(v))
            CMD_HOME.CMD[k] = CMD_HOME.COMMANDS[-1]


install()


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["boot-update"]:
        ident = PRIOR.accel_identity()
        print(PRIOR._accel_line(ident), file=sys.stderr, flush=True)
        rc = PRIOR.accel_gate(a, ident) if "--plan" not in a else None
        return rc if rc is not None else cmd_boot_update(a[1:])
    return PRIOR.main(a)


def selftest() -> int:
    import contextlib
    import io
    import tempfile
    ok = fail = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok, fail = (ok + 1, fail) if cond else (ok, fail + 1)
        print("  [%s] %s%s" % ("PASS" if cond else "FAIL", name, "" if cond else "  ← %s" % (note,)))

    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 本行程不設同意閘(只進子行程環境)· 不 import 他系統 · 不含本機路徑",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+talib", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body) and "os.environ.update" not in body
        and not re.search(r"^\s*(import|from)\s+(VDF_|VRN_|VQG_|VAP_|CGC_)", body, re.M)
        and not re.search(r"[A-Za-z]:\\\\Users|/home/[a-z]", body))
    ps1 = HERE / "supportive modules" / "registry" / "via_boot_update.ps1"
    want = []
    if ps1.is_file():
        rx = re.compile(r'^Step "([^"]+)"\s+\((?:Newest|Join-Path)')
        want = [m.group(1) for m in (rx.match(ln.strip()) for ln in ps1.read_text(encoding="utf-8").splitlines()) if m]
    chk("② 步驟表與 via_boot_update.ps1 的 Step 行逐列同序(47 步)", [s[0] for s in STEPS] == want and len(STEPS) == 47, (len(STEPS), len(want)))
    with tempfile.TemporaryDirectory(prefix="hub125_") as td:
        via = Path(td)
        for d in ("supportive modules/registry", "functional modules/VDF/engine"):
            (via / d).mkdir(parents=True)
        reg, eng = via / "supportive modules" / "registry", via / "functional modules" / "VDF" / "engine"
        rec = via / "rec.jsonl"
        code = ("import json, os, sys\nopen(%r, 'a').write(json.dumps({'s': os.path.basename(__file__), 'a': sys.argv[1:], "
                "'net': os.environ.get('VIA_NET_CONSENT'), 'noopen': os.environ.get('VIA_NO_OPEN'), "
                "'accel': 'VIA_SuperAccel_Module' in sys.modules}) + '\\n')\nraise SystemExit(int(os.environ.get('RC_' + os.path.basename(__file__)[:4], '0')))\n" % str(rec))
        for name in ("AAA1_v0100.py", "AAA1_v0101.py", "BBB2_v0100.py", "CCC3_v0100.py", "DDD4_v0100.py"):
            (eng if name[0] != "A" else reg).joinpath(name).write_text(code, encoding="utf-8")
        steps = (("查庫", "REG", "AAA1_v*.py", ("catalog",)), ("缺口", "ENG", "BBB2_v*.py", ("plan", "--deep")),
                 ("① 抓", "ENG", "CCC3_v*.py", ("run",)), ("② 缺", "ENG", "ZZZ9_v*.py", ()), ("⑪ 頁", "ENG", "=DDD4_v0100.py", ("build",)))
        rs = resolve(via, steps)
        chk("③ 解析:樣式取檔名排序最後一支 · =固定檔 · 找不到 = 缺件 · ⑪ 起標不開頁",
            rs[0]["path"].name == "AAA1_v0101.py" and rs[4]["path"].name == "DDD4_v0100.py" and rs[3]["path"] is None
            and [r["no_open"] for r in rs] == [False, False, False, False, True], [(r["label"], r["path"]) for r in rs])
        before = {k: os.environ.get(k) for k in ("VIA_NET_CONSENT", "VIA_SCRAPE_CONSENT")}
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc_plan = boot_update(via, plan=True, steps=steps, py=sys.executable)
        chk("④ --plan:零寫入(沒有日誌夾 · 沒有鎖)· 列 5 步含 1 缺件", rc_plan == 0 and not (via / "VIA_Reports").exists()
            and "ABSENT" in out.getvalue(), out.getvalue()[-200:])
        with contextlib.redirect_stdout(io.StringIO()):
            rc_no = boot_update(via, steps=steps, py=sys.executable, ask=lambda: False)
        chk("⑤ 沒輸入 YES → 不跑(rc 1)· 一步都沒起", rc_no == 1 and not rec.exists())
        with contextlib.redirect_stdout(io.StringIO()):
            rc_inc = boot_update(via, steps=steps, py=sys.executable, ask=lambda: True)
        got = [json.loads(ln) for ln in rec.read_text(encoding="utf-8").splitlines()] if rec.exists() else []
        mega = via / MEGA
        chk("⑥ 照跑:4 支真起(缺件記 ABSENT rc 3)· 參數照傳 · 同意閘只在子行程 · ⑪ 起 VIA_NO_OPEN=1 · 子行程先有加速器 · "
            "有非零 → INCOMPLETE rc 1、不寫 marker · 本行程環境沒被改 · 鎖已收",
            rc_inc == 1 and [g["s"] for g in got] == ["AAA1_v0101.py", "BBB2_v0100.py", "CCC3_v0100.py", "DDD4_v0100.py"]
            and got[1]["a"] == ["plan", "--deep"] and all(g["net"] == "YES" and g["accel"] for g in got)
            and [g["noopen"] for g in got] == [None, None, None, "1"] and not (mega / ".last_boot_update").exists()
            and {k: os.environ.get(k) for k in before} == before and not (mega / ".last_boot_update.lock").exists(), (rc_inc, got))
        logs = sorted((via / "VIA_Reports" / "boot_update_logs").glob("BOOT_*_py.log"))
        txt = logs[-1].read_text(encoding="utf-8") if logs else ""
        chk("⑦ 日誌:每步 [boot-step] rc= 一行(5 行)· 缺件寫 [ABSENT] · 結尾「畢」", txt.count("[boot-step] rc=") == 5 and "[ABSENT]" in txt
            and "=== 畢" in txt, txt[-300:])
        steps_ok = tuple(s for s in steps if s[2] != "ZZZ9_v*.py")
        rec.unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            rc_ok = boot_update(via, steps=steps_ok, py=sys.executable, yes=True)
        with contextlib.redirect_stdout(io.StringIO()) as so:
            rc_skip = boot_update(via, steps=steps_ok, py=sys.executable, yes=True)
        n_after_skip = len(rec.read_text(encoding="utf-8").splitlines())
        chk("⑧ 全部 rc 0 → COMPLETE rc 0 · 寫 marker 與 verified(台北今天)· 同日再跑 = SKIP rc 0、一步都不起",
            rc_ok == 0 and _read(mega / ".last_boot_update") == today_tpe() and _read(mega / ".last_boot_update.verified") == today_tpe()
            and rc_skip == 0 and "SKIP" in so.getvalue() and n_after_skip == 4, (rc_ok, rc_skip, n_after_skip))
        os.environ["RC_AAA1"] = "5"
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rc_stop = boot_update(via, steps=steps_ok, py=sys.executable, yes=True, force=True)
        finally:
            os.environ.pop("RC_AAA1", None)
        chk("⑨ --force 今天已更也照跑 · 第一步失敗即停 rc 2(後面不起)", rc_stop == 2
            and len(rec.read_text(encoding="utf-8").splitlines()) == n_after_skip + 1)
        os.mkdir(mega / ".last_boot_update.lock")
        with contextlib.redirect_stdout(io.StringIO()) as so2:
            rc_busy = boot_update(via, steps=steps_ok, py=sys.executable, yes=True, force=True)
        chk("⑩ 鎖夾在 = BUSY rc 3、不動別人的鎖", rc_busy == 3 and "BUSY" in so2.getvalue() and (mega / ".last_boot_update.lock").is_dir())
    chk("⑪ 台北日期:UTC 2026-12-01 16:30 → 2026-12-02(+8,無夏令)",
        today_tpe(datetime(2026, 12, 1, 16, 30, tzinfo=timezone.utc)) == "2026-12-02")
    with contextlib.redirect_stdout(io.StringIO()) as nps:
        CMD_HOME.cmd_names(True)
    chk("⑫ via-boot-update 進指令冊 COMMANDS(names --ps · help · 選單 · 設定檔函式)", "via-boot-update" in nps.getvalue())
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑬ 前版 v0124 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    pr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, timeout=1200,
                        env=TAIL_HOME._child_env())
    chk("⑭ 直接前版 %s 自測單獨跑過" % PRIOR_PATH.name, pr.returncode == 0, pr.stdout[-300:])
    print("[計] %s 自測 %d/%d %s" % (TAG, ok, ok + fail, "PASS" if not fail else "FAIL"))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
