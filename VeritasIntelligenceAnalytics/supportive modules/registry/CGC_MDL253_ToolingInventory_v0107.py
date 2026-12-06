#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""CGC_MDL253_ToolingInventory v0107 — 薄尾:① 全景鎖版雜湊照 LF 比(Windows CRLF 不再誤擋)② matrix 動詞:系統 × 輸入 · 參數 · 輸出 · 模組 Rich 矩陣(依終端寬度自動排版)

實錄(2026-12-02 主機 all):VDF 道 engine_list RED「0 支要啟動」、fetch_lanes YELLOW「鎖版全景雜湊不符(鎖 cd87415f25e0 ≠ 檔 4635dfa20e3f)」。
  根因:鎖冊 token 席位的 sha256 是 LF 位元組算的;主機 git 以 CRLF 簽出,v0100 panorama_path() 拿原始位元組比 → 不符 → engines() 丟例外 →
  VDF / VRN 管理器的 engine list · prep · check 全部拿不到引擎。容器實算:LF = cd87415f25e0(= 鎖)· 同檔轉 CRLF = 4635dfa20e3f(= 主機)。
  CLAUDE.md「跨平台位元組:算雜湊前先統一成 LF」。本版把 v0100 的 panorama_path 換成「原始或 LF 任一相符即過」;內容真的被改仍擋(照實印 LF 雜湊)。
操作員 2026-12-02:「PRINT SYSTEM INPUT PARAMETER OUTPUT MODULE SUMMARY MATRIX BY RICH WITH AUTO OPTIMIZING & ADJUSTING U/I FORMAT」→
  matrix [--sys VDF,VRN,VCGC] [--cached] [--lamp RED,YELLOW] [--grep 字] [--width N] [--summary] [--json]
  資料只取 v0102 的 engine prep 卡(prep_v0102:① 輸入參數 · ② 環境變數 / 同意閘 · ③ SSOT 冊 · ⑧ 輸出 · ⑨ 掛入工具 · ⑦ 啟動),不另寫掃描器;
  --cached 讀 VIA_Reports/tooling/ENGINE_PARAMS_<系統>_latest.json(上一輪 prep 的落檔)不重掃。VCGC 也進 ENGINE_SPEC(supportive modules/registry 的 CGC_MDL*)。
  版面依終端寬度自動選:寬(≥ 170 欄)九欄 · 中(110–169)六欄合併 · 窄(< 110)每支兩欄卡片;清單超過上限收成「+N」,長字自動摺行。
  先印系統總表(每系統一列:引擎數 · 燈 · 有輸入 · 用冊 · 有輸出 · 同意閘 · 掛鎖版工具 · 三數 應列 / 已列 / 略過),再印各系統明細。
  燈色取 VIA_UI_FormatLock 鎖定色(綠 #16a34a · 黃 #f59e0b · 紅 #dc2626 · 灰 #9ca3af);不改任何視覺鎖值。
  入口只在本支 matrix 動詞(經 VCGC:VIA_FROM_VCGC=YES)。VDF 管理器的 engine matrix 是 VDF 自己的引擎矩陣(另一件事),本版不碰各系統管理器。
  rich 沒裝的境:照實印「rich 沒裝」與 --json 退路、rc 1(安裝只走 via-install,AI 不代裝)。
只讀:不改任何被讀的檔;prep 照前版只寫 VIA_Reports/tooling/(不進 git)。零網路;不用 TA-Lib;不代設同意閘。前版 v0100 … v0106 一字不動。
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

import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_MDL253_ToolingInventory"
TAG = f"{_STEM} v{Path(__file__).stem.rsplit('_v', 1)[-1]}"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)          # v0106 → v0105 → … → v0100
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _root(m):
    """沿 PRIOR 往下走到本體 v0100(沒有自己 PRIOR 的那一層)。"""
    while isinstance(vars(m).get("PRIOR"), types.ModuleType):
        m = vars(m)["PRIOR"]
    return m


ROOT = _root(PRIOR)
_V0100_PANORAMA_PATH = ROOT.panorama_path
_V0100_ENGINE_SPEC = dict(ROOT.ENGINE_SPEC)


def __getattr__(name):
    return getattr(PRIOR, name)


# ---------------------------------------------------------------- ① 鎖版雜湊照 LF 比
def sha_pair(b: bytes) -> tuple[str, str]:
    """(原始位元組雜湊, CRLF→LF 後的雜湊)。"""
    return hashlib.sha256(b).hexdigest(), hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()


def panorama_path() -> tuple[Path | None, str]:
    try:
        tok = json.loads(ROOT.LOCK.read_text(encoding="utf-8"))["token"]
    except (OSError, ValueError, KeyError) as e:
        return None, f"鎖冊讀不到:{e}"
    p = ROOT.REPO / tok["path"]
    if not p.is_file():
        return None, f"鎖版全景不在:{tok['path']}"
    raw, lf = sha_pair(p.read_bytes())
    want = tok.get("sha256")
    if want and want not in (raw, lf):
        return None, f"鎖版全景雜湊不符(鎖 {want[:12]} ≠ 檔 LF {lf[:12]});換版只經 via-vcgc tools activate"
    return p, tok.get("version", "")


ROOT.panorama_path = panorama_path                     # v0100 內所有呼叫(engines · scan · card …)都走這一支
ROOT.ENGINE_SPEC.setdefault("VCGC", {"root": "supportive modules/registry", "rx": re.compile(r"^CGC_(ENG|MDL)\d{2,4}_"),
                                     "need_net": False, "family": "vcgc", "cmd": "via-vcgc run"})
_V0100_GATE = ROOT.gate


def gate(row: dict, sub: str) -> dict:
    """VCGC 的 run 只認全名(<stem>_v*.py 解析),不認引擎號:VCGC 列的短令改用家族全名(PR #844 Codex P2)。VDF / VRN 照 v0100。"""
    g = _V0100_GATE(row, sub)
    if sub.upper() == "VCGC" and g.get("family"):
        fam, eid = g["family"], g.get("eid", "")
        ln = g.setdefault("launch", {})
        for k in ("short", "selftest"):
            if isinstance(ln.get(k), str) and ln[k].startswith("via-vcgc run " + eid):
                ln[k] = "via-vcgc run " + fam + ln[k][len("via-vcgc run " + eid):]
        ln["vcgc"] = ["run", fam]
    return g


ROOT.gate = gate                                       # v0100 list_gates 與 v0101 備料卡(PRIOR.gate)都走這一支

# ---------------------------------------------------------------- ② matrix
LAMP_HEX = {"GREEN": "#16a34a", "YELLOW": "#f59e0b", "RED": "#dc2626", "NA": "#9ca3af", "GRAY": "#9ca3af"}
LAMP_ZH = {"GREEN": "綠", "YELLOW": "黃", "RED": "紅", "NA": "灰", "GRAY": "灰"}
ORDER = {"RED": 0, "YELLOW": 1, "GREEN": 2, "NA": 3, "GRAY": 3}
SYS_ALL = ("VDF", "VRN", "VCGC")


def layout_for(width: int) -> dict:
    """依終端寬度選版面:欄組 · 每格清單上限。"""
    if width >= 170:
        return {"mode": "wide", "cols": ["燈", "引擎", "版", "輸入", "環境 / 同意閘", "SSOT 冊", "輸出", "工具", "啟動"], "k": 4}
    if width >= 110:
        return {"mode": "medium", "cols": ["燈", "引擎", "輸入 · 環境", "SSOT 冊", "輸出 · 工具", "啟動"], "k": 3}
    return {"mode": "narrow", "cols": ["燈 · 引擎", "輸入 · 參數 · 輸出"], "k": 2}


def _cap(items: list, k: int) -> str:
    items = [str(x) for x in items if str(x).strip()]
    if not items:
        return "—"
    return "、".join(items[:k]) + (f" +{len(items) - k}" if len(items) > k else "")


def facts(c: dict) -> dict:
    """一張 prep 卡 → 矩陣用的幾個欄(全取自卡,不重掃)。"""
    p, o, t = c.get("params") or {}, c.get("outputs") or {}, c.get("tools") or {}
    cli = p.get("cli") or {}
    flags = []
    for a in cli.get("args") or []:
        n = (a.get("names") or ["?"])[0]
        flags.append(n + ("*" if a.get("required") else ""))
    flags += [f for f in p.get("flags") or [] if f not in flags and f not in ("--selftest", "--self-test")]
    verbs = list(p.get("verbs") or []) + [s if isinstance(s, str) else s.get("name", "?") for s in cli.get("subparsers") or []]
    books = [b.get("book", "?") + ("" if b.get("state") == "OK" else "(" + str(b.get("state")) + ")") for b in (c.get("ssot") or {}).get("books") or []]
    outs = list(o.get("sql_tables") or []) + list(o.get("header_tables") or []) + list(o.get("files") or [])
    outs += [str(w) for w in o.get("universe_writes") or []]
    tools = [f"{x.get('family')}:{x.get('pinned') or '—'}" for x in t.get("locked_tools") or []] + list(t.get("pdf_ocr_packages") or [])
    return {"lamp": c.get("lamp") or "NA", "eid": c.get("eid", "?"), "family": c.get("family", "?"), "version": c.get("version", "—"),
            "code": c.get("code") or "未編號", "flags": flags, "verbs": verbs, "env": list(p.get("env") or []),
            "consent": list(p.get("consent") or []), "books": books, "outs": outs, "dyn": int(o.get("dynamic") or 0),
            "tools": tools, "short": (c.get("launch") or {}).get("short") or "—"}


def summarize(sub: str, cards: list, shown: int) -> dict:
    fs = [facts(c) for c in cards]
    lamps = {k: sum(1 for f in fs if f["lamp"] == k) for k in ("GREEN", "YELLOW", "RED")}
    lamps["NA"] = len(fs) - sum(lamps.values())          # 程式庫(沒有 __main__)與其他態都算灰,四燈加起來 = 引擎數
    return {"sys": sub, "engines": len(fs), "lamps": lamps, "with_input": sum(1 for f in fs if f["flags"] or f["verbs"]),
            "with_books": sum(1 for f in fs if f["books"]), "with_outputs": sum(1 for f in fs if f["outs"] or f["dyn"]),
            "consent": sum(1 for f in fs if f["consent"]), "tools": sum(1 for f in fs if f["tools"]),
            "should": len(fs), "listed": shown, "skipped": len(fs) - shown}


def load_cards(sub: str, cached: bool, reports: Path | None = None, prep=None) -> tuple[list, str]:
    """回 (卡, 來源說明)。--cached 讀上一輪落檔;否則現掃(prep_v0102,照前版寫 VIA_Reports/tooling/)。"""
    reports = reports or (ROOT.VIA / "VIA_Reports" / "tooling")
    f = reports / f"ENGINE_PARAMS_{sub}_latest.json"
    if cached and f.is_file():
        d = json.loads(f.read_text(encoding="utf-8"))
        return list(d.get("cards") or []), f"快取 {f.name} · {d.get('at', '?')}"
    d = (prep or PRIOR.prep_v0102)(sub, write=True)
    return list(d.get("cards") or []), f"現掃 · {d.get('at', '?')}"


def _lamp_txt(lamp: str):
    from rich.text import Text
    return Text("● " + LAMP_ZH.get(lamp, lamp), style=LAMP_HEX.get(lamp, "#9ca3af"))


def render(docs: dict, console=None, width: int | None = None, summary_only: bool = False) -> dict:
    """docs = {系統: {"cards": [...], "src": 說明, "filtered": [...]}}。回 {系統: 摘要}。"""
    from rich import box
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text
    con = console if console is not None else (Console(width=width) if width else Console())
    w = width or con.size.width
    lay = layout_for(w)
    sums = {s: summarize(s, d["cards"], len(d["filtered"])) for s, d in docs.items()}
    head = Table(title=f"VIA 系統 × 輸入 · 參數 · 輸出 · 模組 總表 · {TAG} · 版面 {lay['mode']}({w} 欄)", box=box.SIMPLE_HEAVY,
                 title_style="bold", expand=True, show_lines=False)
    for c, j in (("系統", "left"), ("引擎", "right"), ("綠", "right"), ("黃", "right"), ("紅", "right"), ("灰", "right"), ("有輸入", "right"),
                 ("用 SSOT 冊", "right"), ("有輸出", "right"), ("同意閘", "right"), ("掛鎖版工具", "right"), ("應列 · 已列 · 略過", "right"),
                 ("來源", "left")):
        head.add_column(c, justify=j, overflow="fold")
    for s, m in sums.items():
        L = m["lamps"]
        head.add_row(s, str(m["engines"]), Text(str(L["GREEN"]), style=LAMP_HEX["GREEN"]), Text(str(L["YELLOW"]), style=LAMP_HEX["YELLOW"]),
                     Text(str(L["RED"]), style=LAMP_HEX["RED"]), Text(str(L["NA"]), style=LAMP_HEX["NA"]), str(m["with_input"]), str(m["with_books"]), str(m["with_outputs"]),
                     str(m["consent"]), str(m["tools"]), f"{m['should']} · {m['listed']} · {m['skipped']}", docs[s]["src"])
    con.print(head)
    if summary_only:
        return sums
    k = lay["k"]
    for s, d in docs.items():
        rows = sorted((facts(c) for c in d["filtered"]), key=lambda f: (ORDER.get(f["lamp"], 9), f["eid"]))
        t = Table(box=box.MINIMAL_HEAVY_HEAD, expand=True, show_lines=lay["mode"] == "narrow", header_style="bold",
                  title=f"{s} · {len(rows)} 支(紅 → 黃 → 綠;* = 必填旗標)", title_justify="left")
        for c in lay["cols"]:
            t.add_column(c, overflow="fold", no_wrap=c in ("燈", "版"), ratio=None if c in ("燈", "版") else 1)
        for f in rows:
            inp = _cap(f["verbs"] + f["flags"], k)
            env = _cap(f["env"], k) + (" · 同意閘 " + "、".join(f["consent"]) if f["consent"] else "")
            outs = _cap(f["outs"], k) + (f" · 動態 {f['dyn']}" if f["dyn"] else "")
            name = f"{f['eid']} {f['family'].split('_', 2)[-1]}"
            if lay["mode"] == "wide":
                t.add_row(_lamp_txt(f["lamp"]), name, f["version"], inp, env, _cap(f["books"], k), outs, _cap(f["tools"], k), f["short"])
            elif lay["mode"] == "medium":
                t.add_row(_lamp_txt(f["lamp"]), f"{name} {f['version']}", f"{inp}\n環境 {env}", _cap(f["books"], k),
                          f"{outs}\n工具 {_cap(f['tools'], k)}", f["short"])
            else:
                left = Text.assemble(_lamp_txt(f["lamp"]), " ", f"{name} {f['version']}")
                t.add_row(left, f"輸入 {inp}\n環境 {env}\n冊 {_cap(f['books'], k)}\n輸出 {outs}\n工具 {_cap(f['tools'], k)}\n啟動 {f['short']}")
        con.print(Panel(t, border_style="#dbd9d3", padding=(0, 0)) if lay["mode"] != "narrow" else t)
    return sums


def _opt(a: list, name: str, default=None):
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


def matrix_main(args: list, subs: list | None = None, console=None, prep=None, reports: Path | None = None) -> int:
    subs = subs or [s.strip().upper() for s in (_opt(args, "--sys") or ",".join(SYS_ALL)).split(",") if s.strip()]
    bad = [s for s in subs if s not in ROOT.ENGINE_SPEC]
    if bad:
        print(f"[{TAG}] 不認得的系統 {bad};可用 {list(ROOT.ENGINE_SPEC)}")
        return 2
    lamps = {x.strip().upper() for x in (_opt(args, "--lamp") or "").split(",") if x.strip()}
    grep = (_opt(args, "--grep") or "").lower()
    width = int(_opt(args, "--width")) if _opt(args, "--width") else None
    docs = {}
    for s in subs:
        try:
            cards, src = load_cards(s, "--cached" in args, reports=reports, prep=prep)
        except Exception as e:  # noqa: BLE001 — 照實印、該系統 rc 1,不冒充空表是綠
            print(f"[{TAG}] {s} 讀不到引擎卡:{type(e).__name__}: {e}")
            docs[s] = {"cards": [], "src": f"讀不到({type(e).__name__})", "filtered": [], "error": True}
            continue
        keep = [c for c in cards if (not lamps or (c.get("lamp") or "NA") in lamps)
                and (not grep or grep in json.dumps(c, ensure_ascii=False, default=str).lower())]
        docs[s] = {"cards": cards, "src": src, "filtered": keep}
    if "--json" not in args and importlib.util.find_spec("rich") is None:
        print(f"[{TAG}] 這個 python 沒裝 rich({sys.executable})· 先用 --json 看同一份資料;要表格就照 via-install 把 rich 裝進這個境")
        return 1
    if "--json" in args:
        out = {s: {"summary": summarize(s, d["cards"], len(d["filtered"])), "src": d["src"],
                   "rows": [facts(c) for c in d["filtered"]]} for s, d in docs.items()}
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        render(docs, console=console, width=width, summary_only="--summary" in args)
    return 1 if any(d.get("error") for d in docs.values()) else 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--selftest"]:
        return selftest()
    if argv[:1] == ["matrix"]:
        if os.environ.get("VIA_FROM_VCGC") != "YES":
            print(json.dumps({"via": "vcgc", "engine": TAG, "state": "DENY", "why": "only via-vcgc(VIA_FROM_VCGC=YES)"}, ensure_ascii=False))
            return 2
        return matrix_main(argv[1:])
    return PRIOR.main(argv)


# ---------------------------------------------------------------- 自測
def _fake_card(eid, lamp, **kw):
    c = {"sub": "VDF", "eid": eid, "family": f"VDF_{eid}_Demo{eid}", "version": "v0101", "code": "VIA-VDF-" + eid, "lamp": lamp,
         "params": {"cli": {"args": [{"names": ["--home"], "required": True}, {"names": ["--days"]}], "subparsers": []},
                    "verbs": ["run"], "flags": ["--selftest", "--dry"], "env": ["VIA_NET_CONSENT"], "consent": ["VIA_NET_CONSENT"]},
         "ssot": {"books": [{"book": "VDF_FetchGroups_SSOT", "state": "OK"}, {"book": "VDF_Gone", "state": "ABSENT"}]},
         "outputs": {"sql_tables": ["daily_price"], "files": ["vdf_hub.duckdb"], "dynamic": 1, "header_tables": [], "universe_writes": []},
         "tools": {"locked_tools": [{"family": "frame", "pinned": "v0100"}], "pdf_ocr_packages": []},
         "launch": {"short": "via-vdfeng " + eid}}
    c.update(kw)
    return c


def selftest() -> int:
    import tempfile
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc6 = PRIOR.selftest()                           # v0106(含它的直接前版 v0105 ①–⑩)
    out6 = buf.getvalue()
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)

    print(f"=== {TAG} · 薄尾自測(裁定甲:本版 + 直接前版 v0106)===", flush=True)
    fails6 = [ln.strip()[:160] for ln in out6.splitlines() if "[FAIL]" in ln]
    chk("① 直接前版 v0106 自測過", rc6 == 0 and not fails6, fails6[:3] or out6[-300:])
    keep_repo, keep_lock = ROOT.REPO, ROOT.LOCK
    with tempfile.TemporaryDirectory(prefix="mdl253_107_") as td:
        t = Path(td)
        body = b"print('panorama')\nx = 1\n"
        lf_sha = hashlib.sha256(body).hexdigest()
        tool = t / "tool.py"
        lock = t / "lock.json"
        lock.write_text(json.dumps({"token": {"path": "tool.py", "sha256": lf_sha, "version": "v9999"}}), encoding="utf-8")
        try:
            ROOT.REPO, ROOT.LOCK = t, lock
            tool.write_bytes(body)
            r_lf = panorama_path()
            tool.write_bytes(body.replace(b"\n", b"\r\n"))
            r_crlf = ROOT.panorama_path()
            tool.write_bytes(body + b"y = 2\n")
            r_bad = ROOT.panorama_path()
        finally:
            ROOT.REPO, ROOT.LOCK = keep_repo, keep_lock
        chk("② 鎖版雜湊:LF 檔過 · 同內容 CRLF 檔也過(Windows 簽出)· 內容真的改了照擋並印 LF 雜湊",
            r_lf[0] == tool and r_crlf[0] == tool and r_crlf[1] == "v9999" and r_bad[0] is None and "不符" in r_bad[1]
            and hashlib.sha256(body + b"y = 2\n").hexdigest()[:12] in r_bad[1], (r_lf, r_crlf, r_bad))
        chk("③ v0100 本體的 panorama_path 已換成本版(engines · scan · card 都走它)· 真樹鎖冊照樣解得到",
            ROOT.panorama_path is panorama_path and panorama_path()[0] is not None, panorama_path())
        chk("④ ENGINE_SPEC 多了 VCGC(supportive modules/registry 的 CGC_MDL*)· VDF / VRN 原樣",
            "VCGC" in ROOT.ENGINE_SPEC and ROOT.ENGINE_SPEC["VCGC"]["rx"].match("CGC_MDL149_Console_v0205.py")
            and all(ROOT.ENGINE_SPEC[k] is _V0100_ENGINE_SPEC[k] for k in ("VDF", "VRN")))
        cards = [_fake_card("ENG001", "GREEN"), _fake_card("ENG002", "RED"), _fake_card("ENG003", "YELLOW", params={"cli": {}}),
                 _fake_card("MDL004", "YELLOW")]
        f = facts(cards[0])
        chk("⑤ 卡 → 欄:必填旗標標 * · --selftest 不列 · 子令 · 同意閘 · ABSENT 冊照標 · 輸出 = 表 + 檔 · 工具帶鎖版號",
            f["flags"] == ["--home*", "--days", "--dry"] and f["verbs"] == ["run"] and f["consent"] == ["VIA_NET_CONSENT"]
            and "VDF_Gone(ABSENT)" in f["books"] and f["outs"] == ["daily_price", "vdf_hub.duckdb"] and f["tools"] == ["frame:v0100"], f)
        chk("⑥ 版面依寬度自動選:200 → wide 九欄 · 130 → medium 六欄 · 80 → narrow 兩欄;清單上限 4 / 3 / 2,超過收成 +N",
            [layout_for(w)["mode"] for w in (200, 130, 80)] == ["wide", "medium", "narrow"]
            and [len(layout_for(w)["cols"]) for w in (200, 130, 80)] == [9, 6, 2] and _cap(list("abcde"), 2) == "a、b +3" and _cap([], 3) == "—")
        from rich.console import Console
        outs = {}
        for w in (200, 130, 80):
            c = Console(record=True, width=w, file=io.StringIO(), color_system="truecolor")
            render({"VDF": {"cards": cards, "src": "fixture", "filtered": cards}}, console=c)
            outs[w] = c.export_text()
        lines_ok = all(max(len(x) for x in outs[w].splitlines()) <= w for w in outs)
        red_first = outs[200].find("ENG002") < outs[200].find("ENG003") < outs[200].find("ENG001")
        chk("⑦ Rich 實畫三種寬度:每行都不超過終端寬度(自動摺行)· 紅 → 黃 → 綠 排序 · 總表三數 4 · 4 · 0 · 寬版有「啟動」欄",
            lines_ok and red_first and "4 · 4 · 0" in outs[200] and "啟動" in outs[200] and "輸入 ·" in outs[80], {w: outs[w][:200] for w in outs})
        rep = t / "reports"
        rep.mkdir()
        (rep / "ENGINE_PARAMS_VDF_latest.json").write_text(json.dumps({"at": "2026-12-02 00:00:00", "cards": cards}), encoding="utf-8")
        calls = []
        so = io.StringIO()
        with contextlib.redirect_stdout(so):
            rc_c = matrix_main(["--sys", "VDF", "--cached", "--lamp", "RED,YELLOW", "--json"], reports=rep,
                               prep=lambda s, write=True: calls.append(s) or {"cards": []})
        j = json.loads(so.getvalue())
        chk("⑧ --cached 讀上一輪落檔不重掃 · --lamp 只留紅黃(應列 4 · 已列 3 · 略過 1)· --json 可機讀",
            rc_c == 0 and not calls and j["VDF"]["summary"]["listed"] == 3 and j["VDF"]["summary"]["skipped"] == 1
            and "快取" in j["VDF"]["src"], (rc_c, calls, so.getvalue()[:300]))
        so = io.StringIO()
        with contextlib.redirect_stdout(so):
            rc_e = matrix_main(["--sys", "VDF", "--summary"], reports=rep, console=Console(file=io.StringIO(), width=120),
                               prep=lambda s, write=True: (_ for _ in ()).throw(RuntimeError("鎖版全景雜湊不符")))
            rc_x = matrix_main(["--sys", "XYZ"], reports=rep)
        chk("⑨ 讀不到引擎卡 → 照實印原因、rc 1(不冒充空表是綠)· 不認得的系統 rc 2",
            rc_e == 1 and "鎖版全景雜湊不符" in so.getvalue() and rc_x == 2, (rc_e, rc_x, so.getvalue()[-200:]))
        so = io.StringIO()
        keep_fs = importlib.util.find_spec
        try:
            importlib.util.find_spec = lambda name, *a, **k: None if name == "rich" else keep_fs(name, *a, **k)
            with contextlib.redirect_stdout(so):
                rc_r = matrix_main(["--sys", "VDF", "--cached"], reports=rep)
                rc_j = matrix_main(["--sys", "VDF", "--cached", "--json"], reports=rep)
        finally:
            importlib.util.find_spec = keep_fs
        chk("⑩ 這個境沒裝 rich:表格照實 rc 1 並指 --json 退路(不自己裝)· --json 照樣出", rc_r == 1 and rc_j == 0
            and "沒裝 rich" in so.getvalue(), (rc_r, rc_j, so.getvalue()[:200]))
        keep_g = _V0100_GATE
        stub = lambda row, sub: {"sub": sub, "eid": row["eid"], "family": row["family"],
                                 "launch": {"vcgc": ["run", "--family", "x", row["family"]], "short": f"{'via-vcgc run' if sub == 'VCGC' else 'via-vdfeng'} {row['eid']} status",
                                            "selftest": f"{'via-vcgc run' if sub == 'VCGC' else 'via-vdfeng'} {row['eid']} --selftest"}}
        globals()["_V0100_GATE"] = stub
        try:
            gv = ROOT.gate({"eid": "MDL149", "family": "CGC_MDL149_VeritasCentralGovernanceConsole"}, "VCGC")
            gd = ROOT.gate({"eid": "ENG055", "family": "VDF_ENG055_Demo"}, "VDF")
        finally:
            globals()["_V0100_GATE"] = keep_g
        chk("⑩c VCGC 列短令用家族全名(VCGC run 只解 <stem>_v*.py):via-vcgc run CGC_MDL149_… status / --selftest · VDF 列照舊用引擎號",
            gv["launch"]["short"] == "via-vcgc run CGC_MDL149_VeritasCentralGovernanceConsole status"
            and gv["launch"]["selftest"] == "via-vcgc run CGC_MDL149_VeritasCentralGovernanceConsole --selftest"
            and gv["launch"]["vcgc"] == ["run", "CGC_MDL149_VeritasCentralGovernanceConsole"]
            and gd["launch"]["short"] == "via-vdfeng ENG055 status" and ROOT.gate is gate, (gv["launch"], gd["launch"]))
        chk("⑩b 本版沒有覆寫管理器的 engine 動詞(VDF 的 engine matrix 是 VDF 自己的引擎矩陣)", "engine_main" not in vars(sys.modules[__name__]))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me_mod = sys.modules.get(__name__)
    chk("⑪ 前版 v0106 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me_mod, k) for k in pub), len(pub))
    text = Path(__file__).read_text(encoding="utf-8")
    body_src = text.split("# ---------------------------------------------------------------- 自測", 1)[0]
    chk("⑫ 加速器橋在第 3 行且執行時載到 · 不碰 TA-Lib · 不出網 · 不設同意閘",
        text.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+(talib|requests|urllib|httpx)", text, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body_src))
    good = all(ok)
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · 直接前版 v0106 {'PASS' if rc6 == 0 else 'rc ' + str(rc6)} · 合計 {'PASS' if good else 'FAIL'}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
