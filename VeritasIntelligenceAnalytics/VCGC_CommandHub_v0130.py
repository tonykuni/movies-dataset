#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_CommandHub v0130 — 薄尾:all 一次做完 拉齊 · 環境 · VDF · VRN(每個研報夾)· 系統矩陣 · 資料夾連結檢,五道同步各一條動態進度條

操作員 2026-12-02:「integrate into one ps code with 動態進度條 百分比 不卡斷 加速器」。
  PS 仍是同一支 Invoke-VIA-One-v0116.ps1 all(它叫 OneBoot 尾版 → 先拉齊 → 交給本中樞尾版);判斷全在這裡。
本版只加三件,v0128 / v0129 的三道同步 · 進度條 · 百分比 · 心跳 · 日誌 · 收據 · 停錶全照舊(前版一字不動):
  ① VRN 道吃研報夾:每個夾一步(run --vrn-only --yes --vrn-source <夾>)。夾從哪裡來(第一個有的就用):
       all --vrn-source <夾>(可重複)> 環境變數 VIA_VRN_SOURCES(用路徑分隔符隔開)>
       自動找:VIA 夾 / 倉根 / VIA_ROOT 下的 private\\,與家目錄下 OneDrive\\Documents 或 Documents 的 VeritasIntelligenceAnalytics\\private\\ ——
       其下一層「裡面有 PDF」的子夾,每個一步。都沒有 = 照 v0128 那一步(VRN 自己照實報缺夾,rc 3)。
  ② 第四道「矩陣」:CGC_MDL253 尾版 matrix --summary(經本中樞 --accel-boot 先載加速器;現掃並落檔);
     四道都跑完後,在終端機原樣印 matrix --cached(Rich 依視窗寬度自動排版:系統總表 + 每支引擎一列)。--no-matrix 不跑這道。
  ③ 第五道「連結」(本中樞 links 動詞;起跑前也先印一次,只讀):VDF output_hub · output_hub\\universe · output_hub\\mega · via_database 是不是
     斷掉的連結 / 被同名檔案佔住(mkdir 會丟 WinError 183 的兩種情況)。紅 = 照實點名與處理方式、該道 rc 2 → 進收據 ALL_latest.json
     與「畢 · rc」(PR #846 Codex P2);AI 不代刪、不代改連結。--vrn-source / VIA_VRN_SOURCES 的相對路徑照呼叫端工作目錄解成絕對。
用法:Invoke-VIA-One-v0116.ps1 all [--vrn-source <夾>]… [--no-matrix] [--plan] [--yes] [--apply] [--serial] [--no-launch]
零網路(本行程不出網;擷取在子行程、經同意閘)· 零 TA-Lib · 本行程不設同意閘。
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
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "VCGC_CommandHub"
TAG = "VCGC_CommandHub v0130"
VRN_HOME_CANDS = (Path("OneDrive") / "Documents" / "VeritasIntelligenceAnalytics" / "private",
                  Path("Documents") / "VeritasIntelligenceAnalytics" / "private")
LINK_PATHS = ("functional modules/VDF/output_hub", "functional modules/VDF/output_hub/universe",
              "functional modules/VDF/output_hub/mega", "via_database")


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


V128 = PRIOR.PRIOR                                     # 定義 Lane · drive · build_lanes · run_parallel 的那一層
_V128_BUILD, _V128_RUN_PARALLEL = V128.build_lanes, V128.run_parallel
STATE = {"sources": None, "matrix": True, "built": False}
_RUN = subprocess.run                                  # 自測可換


# ---------------------------------------------------------------- ① VRN 研報夾
def _has_pdf(d: Path) -> bool:
    try:
        return any(p.is_file() and p.suffix.lower() == ".pdf" for p in d.iterdir())
    except OSError:
        return False


def _abs(x) -> Path:
    """相對路徑照呼叫端的工作目錄解成絕對路徑(子行程在 VIA 夾跑,相對路徑會指錯;PR #846 Codex P2)。"""
    return Path(os.path.abspath(os.path.expanduser(str(x))))


def vrn_sources(via: Path, explicit: list | None = None, env: dict | None = None, home: Path | None = None,
                data_root: Path | None = None) -> tuple[list, str]:
    """回 (夾清單, 來源說明)。指定 > 環境變數 > 自動找(private 下一層有 PDF 的子夾)。"""
    env = os.environ if env is None else env
    if explicit:
        return [_abs(x) for x in explicit], "指令 --vrn-source"
    if env.get("VIA_VRN_SOURCES"):
        return [_abs(x) for x in env["VIA_VRN_SOURCES"].split(os.pathsep) if x.strip()], "環境變數 VIA_VRN_SOURCES"
    home = home or Path.home()
    roots = [via / "private", via.parent / "private"] + ([Path(data_root) / "private"] if data_root else []) \
        + [home / c for c in VRN_HOME_CANDS]
    out, seen = [], set()
    for r in roots:
        try:
            subs = sorted(p for p in r.iterdir() if p.is_dir()) if r.is_dir() else []
        except OSError:
            subs = []
        for s in subs:
            k = os.path.normcase(str(s.resolve()))
            if k not in seen and _has_pdf(s):
                seen.add(k)
                out.append(s)
    return out, ("自動找(private 下有 PDF 的子夾)" if out else "沒找到(VRN 照實報缺夾)")


# ---------------------------------------------------------------- ③ 資料夾連結檢
def data_links(via: Path) -> list:
    """[(相對路徑, 燈, 說明)]。只讀;斷掉的連結或被檔案佔住 = 紅(mkdir 會丟 WinError 183)。"""
    rows = []
    for rel in LINK_PATHS:
        p = via / rel
        try:
            link = p.is_symlink() or bool(getattr(p, "is_junction", lambda: False)())
        except OSError:
            link = False
        lex, ex = os.path.lexists(p), p.exists()
        tgt = ""
        if link:
            try:
                tgt = os.readlink(p)
            except OSError:
                tgt = "?"
        if not lex:
            rows.append((rel, "GRAY", "不在(第一次寫入時會建)"))
        elif link and not ex:
            rows.append((rel, "RED", f"斷掉的連結 → {tgt}(目標不在)· 這就是 WinError 183 的來源:把連結指回存在的資料夾,或移走這個連結(資料不在這裡);AI 不代刪"))
        elif p.is_file():
            rows.append((rel, "RED", "被同名檔案佔住(要的是資料夾)· mkdir 會丟 WinError 183:把這個檔改名或移走;AI 不代刪"))
        else:
            rows.append((rel, "GREEN", ("連結 → " + tgt) if link else "資料夾"))
    return rows


# ---------------------------------------------------------------- ② 四道
def _mdl253(via: Path):
    return getattr(V128, "_tail", None) and V128._tail(via / V128.REG, "CGC_MDL253_ToolingInventory_v*.py") \
        or max((p for p in (via / V128.REG).glob("CGC_MDL253_ToolingInventory_v*.py") if _vnum(p) >= 0), key=_vnum, default=None)


def build_lanes(via: Path, py: str, bp, env_c: dict, env_plain: dict, logdir: Path, no_launch: bool = False, gov_done: bool = False) -> list:
    lanes = _V128_BUILD(via, py, bp, env_c, env_plain, logdir, no_launch, gov_done=gov_done)
    me = str(Path(__file__).resolve())
    srcs = STATE["sources"]
    if srcs is None:
        srcs, _ = vrn_sources(via, data_root=getattr(PRIOR.CMD_HOME, "DATA_ROOT", None))
    for ln in lanes:
        if ln.name == "VRN" and srcs:
            ln.steps = [("VRN · " + Path(s).name, [py, me, "run", "--vrn-only", "--yes", "--vrn-source", str(s)], env_plain, str(via))
                        for s in srcs]
    m = _mdl253(via)
    if STATE["matrix"] and m is not None:
        env_m = dict(env_plain, VIA_FROM_VCGC="YES")
        lanes.append(V128.Lane("矩陣", [("系統矩陣現掃", [py, me, "--accel-boot", str(m), "matrix", "--summary", "--width", "160"], env_m, str(via))],
                               logdir))
    lanes.append(V128.Lane("連結", [("資料夾連結檢", [py, me, "links", str(via)], env_plain, str(via))], logdir))
    STATE["built"] = True
    return lanes


def run_parallel(*a, **kw) -> int:
    via = Path(kw.get("via") or (a[0] if a else PRIOR.TAIL_HOME.tool_root(Path(__file__).resolve())))
    log = kw.get("log") or print
    plan = kw.get("plan", False)
    srcs, why = (STATE["sources"], "指令 --vrn-source") if STATE["sources"] else vrn_sources(via, data_root=getattr(PRIOR.CMD_HOME, "DATA_ROOT", None))
    STATE["sources"] = srcs or None
    log("[all] VRN 研報夾 %d 個 · %s%s" % (len(srcs), why, "".join("\n        - %s" % s for s in srcs)))
    links = data_links(via)
    bad = [r for r in links if r[1] == "RED"]
    log("[all] 資料夾連結檢 · %s" % ("紅 %d" % len(bad) if bad else "綠"))
    for rel, lamp, note in links:
        if lamp != "GREEN" or plan:
            log("        %s %s · %s" % ({"RED": "紅", "GRAY": "灰", "GREEN": "綠"}[lamp], rel, note))
    STATE["built"] = False
    rc = _V128_RUN_PARALLEL(*a, **kw)
    m = _mdl253(via)
    if not plan and STATE["built"] and STATE["matrix"] and m is not None:
        log("[all] ④ 系統 × 輸入 · 參數 · 輸出 · 模組矩陣(上面「矩陣」道剛現掃的結果)")
        _RUN([sys.executable, str(Path(__file__).resolve()), "--accel-boot", str(m), "matrix", "--cached"],
             env=dict(os.environ, VIA_FROM_VCGC="YES"), cwd=str(via))
    return rc                                          # 連結檢是「連結」道:紅 rc 2 已進前版的收據 ALL_latest.json 與「畢 · rc」那一行


V128.build_lanes, V128.run_parallel = build_lanes, run_parallel
_V128_CMD_ALL = V128.cmd_all


def cmd_all(args: list) -> int:
    """all 的共同入口:v0128 的 main 與 hub_route(短令 via-all 走這條)都叫這個名字 → 新選項在這裡統一剝(PR #846 Codex P2)。"""
    return _V128_CMD_ALL(_strip_opts(list(args)))


V128.cmd_all = cmd_all


def links_main(a: list) -> int:
    """「連結」道:印每個資料夾的燈;有紅 rc 2(進收據與總 rc,不冒充綠)。"""
    via = Path(a[0]) if a else PRIOR.TAIL_HOME.tool_root(Path(__file__).resolve())
    rows = data_links(via)
    for i, (rel, lamp, note) in enumerate(rows, 1):
        print("[%d/%d] %s %s · %s" % (i, len(rows), {"RED": "紅", "GRAY": "灰", "GREEN": "綠"}[lamp], rel, note), flush=True)
    bad = sum(1 for r in rows if r[1] == "RED")
    print("[計] 資料夾連結檢 · %s" % ("紅 %d(擷取會撞 WinError 183)" % bad if bad else "綠"), flush=True)
    return 2 if bad else 0


def _strip_opts(a: list) -> list:
    """剝掉本版的 --vrn-source(可重複)與 --no-matrix,其餘原樣交給 v0128 cmd_all;每次呼叫都重設狀態。"""
    STATE["matrix"] = True
    out, srcs, i = [], [], 0
    while i < len(a):
        if a[i] == "--vrn-source" and i + 1 < len(a):
            srcs.append(a[i + 1])
            i += 2
            continue
        if a[i] == "--no-matrix":
            STATE["matrix"] = False
        else:
            out.append(a[i])
        i += 1
    STATE["sources"] = [str(_abs(x)) for x in srcs] or None
    return out


def main(argv: list | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["links"]:
        return links_main(a[1:])
    return PRIOR.main(a)                               # all 由 v0128 main → cmd_all(本版已換)剝選項


def selftest() -> int:
    import io
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存樹 · 假子行程;零網路)===" % TAG, flush=True)
    with tempfile.TemporaryDirectory(prefix="hub130_") as td:
        t = Path(td)
        via = t / "repo" / "VeritasIntelligenceAnalytics"
        reg = via / V128.REG
        reg.mkdir(parents=True)
        for f in ("CGC_MDL137_RunGate_v0109.py", "CGC_MDL135_EnvGovernance_v0118.py", "CGC_MDL253_ToolingInventory_v0107.py"):
            (reg / f).write_text("", encoding="utf-8")
        home = t / "home"
        priv = home / "OneDrive" / "Documents" / "VeritasIntelligenceAnalytics" / "private"
        for name, pdf in (("測試樣本報告", True), ("知識文件_非報告", True), ("空夾", False)):
            (priv / name).mkdir(parents=True)
            if pdf:
                (priv / name / "a.PDF").write_bytes(b"%PDF-1.4")
        s_auto, why = vrn_sources(via, env={}, home=home)
        s_env, _ = vrn_sources(via, env={"VIA_VRN_SOURCES": os.pathsep.join(["X", "Y"])}, home=home)
        s_cli, _ = vrn_sources(via, explicit=["Z"], env={"VIA_VRN_SOURCES": "X"}, home=home)
        chk("① VRN 研報夾:自動找家目錄 OneDrive\\Documents\\VeritasIntelligenceAnalytics\\private 下有 PDF 的子夾(副檔名不分大小寫;空夾不算)·"
            " 環境變數優先於自動 · 指令優先於全部",
            [p.name for p in s_auto] == sorted(["知識文件_非報告", "測試樣本報告"]) and "自動" in why
            and s_env == [Path(os.path.abspath("X")), Path(os.path.abspath("Y"))] and s_cli == [Path(os.path.abspath("Z"))]
            and all(p.is_absolute() for p in s_env + s_cli), ([p.name for p in s_auto], s_env, s_cli))
        STATE.update({"sources": s_auto, "matrix": True})
        lanes = build_lanes(via, "PY", None, {"VIA_NET_CONSENT": "YES"}, {}, t)
        vrn = next(ln for ln in lanes if ln.name == "VRN")
        mx = next((ln for ln in lanes if ln.name == "矩陣"), None)
        chk("② 五道:環境 · VDF · VRN(每個研報夾一步 run --vrn-only --yes --vrn-source)· 矩陣(--accel-boot CGC_MDL253 尾版 matrix --summary,帶 VIA_FROM_VCGC)· 連結(links)",
            [ln.name for ln in lanes] == ["環境", "VDF", "VRN", "矩陣", "連結"] and len(vrn.steps) == 2
            and lanes[-1].steps[0][1][2:4] == ["links", str(via)]
            and vrn.steps[0][1][-2:] == ["--vrn-source", str(s_auto[0])] and "--yes" in vrn.steps[0][1]
            and mx and mx.steps[0][1][2:4] == ["--accel-boot", str(reg / "CGC_MDL253_ToolingInventory_v0107.py")]
            and mx.steps[0][1][4:6] == ["matrix", "--summary"] and mx.steps[0][2].get("VIA_FROM_VCGC") == "YES"
            and mx.steps[0][2].get("VIA_NET_CONSENT") != "YES", [(ln.name, [s[0] for s in ln.steps]) for ln in lanes])
        STATE["matrix"] = False
        chk("③ --no-matrix:不跑矩陣道(環境 · VDF · VRN · 連結)", [ln.name for ln in build_lanes(via, "PY", None, {}, {}, t)] == ["環境", "VDF", "VRN", "連結"])
        STATE["matrix"] = True
        seen_all = []
        global _V128_CMD_ALL
        keep_ca = _V128_CMD_ALL
        try:
            _V128_CMD_ALL = lambda args: seen_all.append((list(args), list(STATE["sources"] or []), STATE["matrix"])) or 0
            argv = ["all", "--vrn-source", "A B", "--yes", "--vrn-source", "C", "--no-matrix", "--plan"]
            rc_m = main(list(argv))                        # 直接叫本檔
            rc_h = V128.CMD_HOME.main(list(argv))           # 短令 via-all 走的 v0128 hub_route
            rc_p = main(["all", "--plan"])                 # 下一次沒帶新選項:狀態重設
        finally:
            _V128_CMD_ALL = keep_ca
        want = (["--yes", "--plan"], [os.path.abspath("A B"), os.path.abspath("C")], False)
        chk("④ 新選項在共同入口剝:直接叫本檔與短令 via-all(v0128 hub_route)結果一樣 · --vrn-source 可重複、相對路徑解成絕對 ·"
            " --no-matrix 生效 · 其餘原樣交給前版 · 下一次沒帶就重設",
            rc_m == rc_h == rc_p == 0 and seen_all[:2] == [want, want] and seen_all[2] == (["--plan"], [], True)
            and V128.cmd_all is cmd_all, seen_all)
        STATE.update({"sources": None, "matrix": True})
        hub = via / "functional modules" / "VDF" / "output_hub"
        hub.mkdir(parents=True)
        os.symlink(str(t / "不存在的家"), str(hub / "universe"))
        (hub / "mega").write_text("佔位", encoding="utf-8")
        rows = {r[0]: (r[1], r[2]) for r in data_links(via)}
        chk("⑤ 資料夾連結檢:資料夾 = 綠 · 斷掉的連結 = 紅(點名目標)· 被同名檔案佔住 = 紅 · 不在 = 灰(只讀,不代刪)",
            rows["functional modules/VDF/output_hub"][0] == "GREEN" and rows["functional modules/VDF/output_hub/universe"][0] == "RED"
            and "不存在的家" in rows["functional modules/VDF/output_hub/universe"][1] and rows["functional modules/VDF/output_hub/mega"][0] == "RED"
            and rows["via_database"][0] == "GRAY", rows)

        class CP:
            def __init__(self, rc, out=""):
                self.returncode, self.stdout, self.stderr = rc, out, ""

        class FakeP:
            def __init__(self, rc):
                self.stdout, self._rc = io.StringIO("1/1\n"), rc

            def wait(self):
                return self._rc

        def fake_popen(argv, **kw):                      # 連結道照真的跑 links_main(印到緩衝、回它的 rc);其餘道 rc 0
            if "links" in argv:
                buf = io.StringIO()
                import contextlib as _cl
                with _cl.redirect_stdout(buf):
                    rc_l = links_main([argv[argv.index("links") + 1]])
                p = FakeP(rc_l)
                p.stdout = io.StringIO(buf.getvalue())
                return p
            return FakeP(0)
        so = io.StringIO()
        import contextlib as _cl2
        with _cl2.redirect_stdout(so):
            rc_links = links_main([str(via)])
        chk("⑤b 連結道(links):每個資料夾一行 n/N 給進度條 · 有紅 rc 2 · [計] 行點名紅幾個",
            rc_links == 2 and "[1/4]" in so.getvalue() and "紅 2" in so.getvalue(), so.getvalue()[-300:])
        printed, logs = [], []
        global _RUN
        keep_run = _RUN
        try:
            _RUN = lambda cmd, **kw: printed.append(cmd) or CP(0)
            rc_ok = V128.run_parallel(via, yes=True, run=lambda c, **k: CP(0, "0" if "rev-list" in c else ""),
                                      popen=fake_popen, log=lambda *x, **k: logs.append(" ".join(map(str, x))),
                                      out=io.StringIO(), tty=False, write_receipt=True)
            n_after_ok = len(printed)
            rc_behind = V128.run_parallel(via, yes=True, run=lambda c, **k: CP(0, "3" if "rev-list" in c else ""),
                                          popen=lambda argv, **kw: FakeP(0), log=lambda *x, **k: None, out=io.StringIO(), tty=False,
                                          write_receipt=False)
        finally:
            _RUN = keep_run
        rcpt = json.loads((via / "VIA_Reports" / "vcgc" / "all" / "ALL_latest.json").read_text(encoding="utf-8"))
        chk("⑥ all 經前版 run_parallel 走本版:各道跑完 → 終端機印 matrix --cached 一次 · 連結紅 = 連結道 rc 2,收據 ALL_latest.json 與「畢 · rc」都是 2(不冒充綠)·"
            " 落後即停時不印矩陣、rc 2",
            n_after_ok == 1 and printed[0][-2:] == ["matrix", "--cached"] and "--accel-boot" in printed[0] and rc_ok == 2
            and rcpt["rc"] == 2 and rcpt["lanes"]["連結"]["rc"] == 2 and any("畢 · rc 2" in x for x in logs)
            and any("資料夾連結檢 · 紅 2" in x for x in logs) and rc_behind == 2 and len(printed) == 1, (rc_ok, rc_behind, printed, rcpt.get("rc"), logs[-3:]))
    chk("⑦ 前版 v0128 的 build_lanes / run_parallel 已換成本版(cmd_all 與 --plan 都走它)· v0129 停錶照舊",
        V128.build_lanes is build_lanes and V128.run_parallel is run_parallel and V128.Lane.run.__name__ == "_run")
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules[__name__]
    chk("⑧ 前版 v0129 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("⑨ 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不出網 · 本行程不設同意閘 · 新檔不含本機路徑",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+(talib|requests|urllib|httpx)", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body) and not re.search(r"[A-Z]:\\{1,2}Users", src))
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=2400, cwd=str(HERE))
    chk("⑩ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    n = sum(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
