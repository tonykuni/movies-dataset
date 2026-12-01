#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_StartupEngine v0203 — 薄尾(v0202 以前一字不動):啟動後跳出「三個連結」的 U/I(VCGC · VDF · VRN 三系統入口頁)

操作員 2026-12-01:「啟動後跳出三個連結的 u/i」。
現況(唯讀清點):三個系統各自的同步台都會產出自己的入口頁 —— VCGC = VIA_Reports/vcgc/VCGC_UI_Hub_latest.html ·
VDF = VIA_Reports/vdf/manager/VDF_UI_Hub_latest.html · VRN = VIA_Reports/vrn2/manager/VRN_UI_Hub_latest.html,
各附自己的收據 SYNC_latest.json(燈 · 時間 · 摘要);但沒有一頁把三個入口擺在一起,boot 跑完也不開任何頁。
本版只做一件:
  ① links:寫 BOOT_LINKS_latest.html(boot 收據同一夾)—— 恰好三張卡,一系統一張:入口頁連結 · 該系統自報的同步燈 / 時間 / 摘要
     (只讀它們自己的 SYNC_latest.json;超過 24 小時標「過期」;頁或收據不在 = 灰並寫出「到該系統跑 synchronizer」),
     頁頂一行本輪 boot 總燈。顏色 · 字體只取 VIA_UI_Template_SSOT 尾版的鎖定值(視覺鎖定,不自編色碼)。
  ② boot:照 v0202 跑完三道,接著寫三連結頁並在瀏覽器打開(Windows 或有桌面才開;--no-open / VCGC_NO_OPEN=1 不開;
     容器只印路徑)。boot 的 rc 照前版,開頁失敗不改 rc。
系統獨立:VCGC 只連到 VDF / VRN 自己產的頁、只讀它們自報的收據,不替它們重產頁、不跑它們的動詞。
零網路 · 不碰 TA-Lib · 不設同意閘。用法:python <本檔> links [--no-open] | boot [--no-open] | --selftest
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import ast
import html
import importlib.util
import json
import os
import re
import sys
import tempfile
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

VERSION = "v0203"
STEM = "VCGC_StartupEngine"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0202
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


V0200 = PRIOR.V0200
VIA = PRIOR.VIA
PAGE_NAME = "BOOT_LINKS_latest.html"
STALE_H = 24
#: 三系統各自的入口頁與自報收據(VIA 根之下的相對路徑;各系統自己的同步台產出,VCGC 只讀)
SYSTEMS = (
    ("VCGC", "VIA_Reports/vcgc/VCGC_UI_Hub_latest.html", "VIA_Reports/vcgc/SYNC_latest.json", "CGC_SystemManager synchronizer"),
    ("VDF", "VIA_Reports/vdf/manager/VDF_UI_Hub_latest.html", "VIA_Reports/vdf/manager/SYNC_latest.json", "VDF_SystemManager synchronizer"),
    ("VRN", "VIA_Reports/vrn2/manager/VRN_UI_Hub_latest.html", "VIA_Reports/vrn2/manager/SYNC_latest.json", "VRN_SystemManager synchronizer"),
)
LAMP_ZH = {"GREEN": "綠", "YELLOW": "黃", "RED": "紅", "GRAY": "灰"}


def ui_tokens(reg: Path | None = None) -> tuple:
    """VIA_UI_Template_SSOT 尾版的 tokens 與各系統色(視覺鎖定;找不到 = ({}, {}),頁改用文字燈)。"""
    reg = reg or (VIA / "supportive modules" / "registry")
    hits = [p for p in reg.glob("VIA_UI_Template_SSOT_v*.json") if _vnum(p) >= 0]
    if not hits:
        return {}, {}
    d = json.loads(max(hits, key=_vnum).read_text(encoding="utf-8"))
    return dict(d.get("tokens") or {}), dict(d.get("systems") or {})


def _age_h(ts: str, now: datetime) -> float | None:
    try:
        t = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return (now - t).total_seconds() / 3600.0


def system_cards(via: Path = VIA, now: datetime | None = None) -> list:
    """三張卡:頁在不在 · 自報燈 · 時間 · 摘要 · 過期(只讀各系統自己的收據)。"""
    now = now or datetime.now(timezone.utc)
    out = []
    for name, page, receipt, how in SYSTEMS:
        p, r = via / page, via / receipt
        card = {"system": name, "page": str(p), "page_exists": p.is_file(), "receipt": str(r), "how": how,
                "lamp": "GRAY", "at": "", "summary": "", "age_h": None, "stale": False}
        if r.is_file():
            try:
                d = json.loads(r.read_text(encoding="utf-8"))
                card.update(lamp=str(d.get("lamp") or "GRAY").upper(), at=str(d.get("at") or d.get("ts") or ""),
                            summary=str(d.get("summary") or "")[:200])
            except (ValueError, OSError) as exc:
                card["summary"] = f"收據讀不出:{type(exc).__name__}"
        card["age_h"] = _age_h(card["at"], now) if card["at"] else None
        card["stale"] = card["age_h"] is not None and card["age_h"] > STALE_H
        if not card["page_exists"]:
            card["lamp"] = "GRAY"
        out.append(card)
    return out


def _rel(target: Path, page_dir: Path) -> str:
    """同一顆磁碟 = 相對路徑;Windows 跨磁碟(VCGC_STARTUP_WORK 指到別的槽)relpath 會丟 ValueError → 改用絕對 file:// URI(PR 830 Codex P2)。"""
    try:
        return quote(os.path.relpath(target, page_dir).replace(os.sep, "/"))
    except ValueError:
        return Path(target).resolve().as_uri()


def render(cards: list, page_dir: Path, boot: dict | None = None, tokens: tuple | None = None) -> str:
    tk, systems = tokens if tokens is not None else ui_tokens()
    lamp_css = {k: tk.get("lamp-" + k.lower(), "") for k in ("GREEN", "YELLOW", "RED", "GRAY")}
    root = "".join(f"--{k}:{v};" for k, v in tk.items() if re.fullmatch(r"[a-z0-9-]+", k) and isinstance(v, str))
    rows = []
    for c in cards:
        sysk = systems.get(c["system"], {})
        brand = str(sysk.get("brand") or "").strip('"') or c["system"]
        brand_zh = str(sysk.get("brand-zh") or "").strip('"')
        lamp = c["lamp"] if c["lamp"] in lamp_css else "GRAY"
        note = []
        if not c["page_exists"]:
            note.append(f"入口頁還沒產:到 {c['system']} 跑 {c['how']}")
        if c["stale"]:
            note.append(f"過期:{c['age_h']:.0f} 小時前(> {STALE_H} 小時)")
        link = (f"<a class=\"go\" href=\"{_rel(Path(c['page']), page_dir)}\">開啟 {html.escape(c['system'])} 入口頁</a>"
                if c["page_exists"] else "<span class=\"go off\">入口頁不在</span>")
        rows.append(
            f"<section class=\"card\"><div class=\"top\"><span class=\"dot\" style=\"background:{lamp_css[lamp] or 'transparent'}\"></span>"
            f"<b>{html.escape(c['system'])}</b> <span class=\"lamp\">{LAMP_ZH.get(lamp, lamp)}燈</span></div>"
            f"<div class=\"brand\">{html.escape(brand)}</div><div class=\"zh\">{html.escape(brand_zh)}</div>"
            f"<div class=\"meta\">同步 {html.escape(c['at'] or '—')} · {html.escape(c['summary'] or '沒有自報收據')}</div>"
            + "".join(f"<div class=\"warn\">{html.escape(n)}</div>" for n in note) + f"{link}</section>")
    b = boot or {}
    head = (f"本輪 boot {html.escape(str(b.get('status') or '—'))} · {html.escape(str(b.get('summary') or ''))} · "
            f"{html.escape(str(b.get('where') or ''))}") if b else "三系統入口(燈與時間取各系統自報的同步收據,VCGC 只讀)"
    css = (f":root{{{root}}}body{{margin:0;background:var(--bg);color:var(--txt);font-family:var(--font);font-size:var(--fs);line-height:var(--lh)}}"
           "main{max-width:980px;margin:0 auto;padding:16px}h1{font-size:var(--fs-title);font-weight:var(--w-bold);margin:0 0 4px}"
           ".sub{color:var(--dim);font-size:var(--fs-note);margin-bottom:12px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}"
           ".card{background:var(--panel);border:1px solid var(--line);border-radius:var(--radius);padding:12px}"
           ".top{font-size:var(--fs-h)}.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;border:1px solid var(--line)}"
           ".lamp{color:var(--dim);font-size:var(--fs-note)}.brand{color:var(--sys);font-weight:var(--w-bold);margin-top:6px;overflow-wrap:anywhere}"
           ".zh{color:var(--dim)}.meta{color:var(--dim);font-size:var(--fs-note);margin:6px 0;overflow-wrap:anywhere}"
           ".warn{font-size:var(--fs-note);color:var(--txt);background:var(--chip);border:1px solid var(--line);border-radius:var(--radius);padding:2px 6px;margin:4px 0}"
           ".go{display:inline-block;margin-top:6px;padding:4px 10px;border:1px solid var(--acc);border-radius:var(--radius);color:var(--acc);text-decoration:none;font-weight:var(--w-bold)}"
           ".go.off{border-color:var(--line);color:var(--dim);font-weight:var(--w-normal)}")
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    return (f"<!doctype html><html lang=\"zh-Hant\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            f"<title>VIA 三系統入口</title><style>{css}</style></head><body><main><h1>VIA 三系統入口</h1>"
            f"<div class=\"sub\">{head} · 產出 {stamp} UTC · {html.escape(TAG)}</div><div class=\"grid\">{''.join(rows)}</div></main></body></html>")


def write_links(boot: dict | None = None, out_dir: Path | None = None, via: Path = VIA) -> Path:
    out_dir = Path(out_dir or V0200.work_dir())
    out_dir.mkdir(parents=True, exist_ok=True)
    page = out_dir / PAGE_NAME
    tmp = out_dir / (PAGE_NAME + f".{os.getpid()}.tmp")
    tmp.write_text(render(system_cards(via), out_dir, boot), encoding="utf-8")
    os.replace(tmp, page)                                          # 原子換檔
    return page


def can_open(args: list) -> bool:
    if "--no-open" in args or os.environ.get("VCGC_NO_OPEN") == "1":
        return False
    return os.name == "nt" or bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) or sys.platform == "darwin"


def open_page(page: Path, args: list) -> str:
    if not can_open(args):
        return "沒開(容器 / 無桌面 / --no-open)"
    try:
        return "已開" if webbrowser.open(page.resolve().as_uri()) else "瀏覽器沒有回應"
    except Exception as exc:  # noqa: BLE001  開頁失敗不改 boot 的 rc,照實印
        return f"開頁失敗:{type(exc).__name__}"


def links(args: list) -> int:
    boot = None
    rec = V0200.work_dir() / "boot_status.json"
    if rec.is_file():
        try:
            boot = json.loads(rec.read_text(encoding="utf-8"))
        except ValueError:
            boot = None
    page = write_links(boot)
    cards = system_cards()
    print("[links] " + " · ".join(f"{c['system']} {LAMP_ZH.get(c['lamp'], c['lamp'])}" + ("(過期)" if c["stale"] else "")
                                  + ("" if c["page_exists"] else "(頁不在)") for c in cards), flush=True)
    print(f"[links] 三連結頁 {page} · {open_page(page, args)}", flush=True)
    return 0 if all(c["page_exists"] for c in cards) else 2


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["selftest"], ["test"], ["--selftest"]):
        rows = selftest()
        failed = [r for r in rows if not r["ok"]]
        mine = [r for r in rows if r["name"].startswith(VERSION + " ")]
        for row in rows:
            if row in mine or not row["ok"]:
                print(f"[{'PASS' if row['ok'] else 'FAIL'}] {row['name']} — {row['detail']}", flush=True)
        print(f"[計] {TAG} 本版 {sum(r['ok'] for r in mine)}/{len(mine)} · 前版 {PRIOR_PATH.stem} {sum(r['ok'] for r in rows if r not in mine)}/{len(rows) - len(mine)}", flush=True)
        print(f"{len(rows) - len(failed)}/{len(rows)}", flush=True)
        return 1 if failed else 0
    if a[:1] == ["links"]:
        return links(a[1:])
    if a[:1] == ["boot"]:
        rc = PRIOR.main(a)
        try:
            links(a[1:])
        except Exception as exc:  # noqa: BLE001  三連結頁寫不出不改 boot 的 rc,照實印
            print(f"[links] 三連結頁沒寫出:{type(exc).__name__}: {str(exc)[:160]}", flush=True)
        return rc
    if a[:1] in (["help"], []):
        print(f"{TAG} 新動詞:links(三系統入口頁;boot 跑完自動寫並打開)", flush=True)
    return PRIOR.main(a)


def selftest() -> list:
    rows = list(PRIOR.selftest())

    def row(name, ok, detail=""):
        rows.append({"name": f"{VERSION} {name}", "ok": bool(ok), "detail": str(detail)[:240]})

    with tempfile.TemporaryDirectory() as td:
        via = Path(td) / "VIA"
        now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
        for name, page, receipt, _ in SYSTEMS:
            if name == "VRN":
                continue                                          # VRN 什麼都沒有 → 灰
            (via / page).parent.mkdir(parents=True, exist_ok=True)
            (via / page).write_text("<html></html>", encoding="utf-8")
            at = "2026-12-01T10:00:00Z" if name == "VCGC" else "2026-11-28T10:00:00Z"
            (via / receipt).write_text(json.dumps({"lamp": "GREEN" if name == "VCGC" else "YELLOW", "at": at, "summary": f"{name} 摘要"}), encoding="utf-8")
        cards = {c["system"]: c for c in system_cards(via, now)}
        row("T1 恰好三張卡(VCGC · VDF · VRN)· 燈與時間取各系統自報收據 · 超過 24 小時標過期 · 頁不在 = 灰並寫出去哪裡產",
            list(cards) == ["VCGC", "VDF", "VRN"] and cards["VCGC"]["lamp"] == "GREEN" and not cards["VCGC"]["stale"]
            and cards["VDF"]["lamp"] == "YELLOW" and cards["VDF"]["stale"] and cards["VRN"]["lamp"] == "GRAY" and not cards["VRN"]["page_exists"],
            {k: (v["lamp"], v["stale"], v["page_exists"]) for k, v in cards.items()})
        out = Path(td) / "out"
        tk = ({"bg": "#f5f4f0", "txt": "#1e1d1a", "lamp-green": "#16a34a", "lamp-yellow": "#f59e0b", "lamp-red": "#dc2626", "lamp-gray": "#9ca3af"},
              {"VCGC": {"brand": "\"VERITAS CENTRAL GOVERNANCE\""}})
        out.mkdir()
        page_html = render(list(cards.values()), out, {"status": "DEGRADED", "summary": "L1=OK", "where": "容器"}, tk)
        hrefs = re.findall(r'href="([^"]+)"', page_html)
        row("T2 頁上恰好兩個可點的入口(存在的兩系統)、連結是相對路徑且指到真的檔 · 不在的那個寫「入口頁不在」· 顏色只取模板鎖定值 · boot 總燈在頁頂",
            len(hrefs) == 2 and all((out / Path(h.replace("%20", " "))).resolve().is_file() for h in hrefs) and "入口頁不在" in page_html
            and "#16a34a" in page_html and "#f59e0b" in page_html and "DEGRADED" in page_html
            and not (set(re.findall(r"#[0-9a-fA-F]{6}", page_html)) - {v for v in tk[0].values()}),
            hrefs)
        real_relpath = os.path.relpath
        try:
            def _cross_drive(*a, **k):
                raise ValueError("path is on mount 'D:', start on mount 'C:'")
            os.path.relpath = _cross_drive
            cross = render(list(cards.values()), out, None, tk)
        finally:
            os.path.relpath = real_relpath
        xh = re.findall(r'href="([^"]+)"', cross)
        row("T2b Windows 跨磁碟(relpath 丟 ValueError)時連結改用絕對 file:// URI、頁照樣產出(PR 830 Codex P2)",
            len(xh) == 2 and all(h.startswith("file://") for h in xh), xh)
        p = write_links({"status": "ONLINE", "summary": "x"}, out, via)
        row("T3 write_links 原子換檔寫出 BOOT_LINKS_latest.html(不留暫存)", p.name == PAGE_NAME and p.is_file()
            and not list(out.glob("*.tmp")), [x.name for x in out.iterdir()])
        old = os.environ.get("VCGC_NO_OPEN")
        os.environ["VCGC_NO_OPEN"] = "1"
        try:
            no1, no2 = can_open([]), can_open(["--no-open"])
        finally:
            if old is None:
                os.environ.pop("VCGC_NO_OPEN", None)
            else:
                os.environ["VCGC_NO_OPEN"] = old
        row("T4 --no-open 或 VCGC_NO_OPEN=1 不開頁", not no1 and not no2)
        calls = []
        real_main, real_links = PRIOR.main, globals()["links"]
        try:
            PRIOR.main = lambda a: calls.append(("prior", list(a))) or 2
            globals()["links"] = lambda a: calls.append(("links", list(a))) or 0
            rc = main(["boot", "--no-open"])
        finally:
            PRIOR.main, globals()["links"] = real_main, real_links
        row("T5 boot 先照前版跑完三道、再寫三連結頁;rc 照前版(開頁不改 rc)", calls == [("prior", ["boot", "--no-open"]), ("links", ["--no-open"])] and rc == 2, calls)
    real = ui_tokens()
    row("T6 讀得到 VIA_UI_Template_SSOT 尾版的鎖定 tokens 與 VCGC / VDF / VRN 系統色", real[0].get("lamp-green") and {"VCGC", "VDF", "VRN"} <= set(real[1]),
        sorted(real[1]))
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    body = src.split("def selftest", 1)[0]
    consts = [n.value for n in ast.walk(ast.parse(body)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    row("T7 尾版保有前版公開名稱(TAILAPI)· 前版靠 glob(不釘檔名)", all(getattr(sys.modules[__name__], n, None) is not None for n in names)
        and not any(re.search(r"_v\d{4}\.py", c) for c in consts), f"{len(names)} 支")
    row("T8 第 3 行標記 · 加速器真匯入且載到(VIA_ACCEL is not None)· 零網路匯入 · 不用 TA-Lib · 不設同意閘 · 不替別的系統設入口旗標",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib", "httpx"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src)
        and not re.search(r"environ(?:\[[\"']VIA_FROM_(VDFSM|VRN)[\"']\]\s*=|\.setdefault\([\"']VIA_FROM_(VDFSM|VRN))", body))
    return rows


if __name__ == "__main__":
    sys.exit(main())
