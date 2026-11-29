#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VIA_PanoramaFusionV0312_AccelRunner v0101 — v0100 的薄尾:同樣先載加速器再交原件 main,另把原件的頁面換成鎖定視覺

為什麼有這版(PR #803 Codex P1 · 2026-11-29):原件 VIA_PanoramaFusion_SuperEngine_v0312.py 的桌面頁 · 下載報告 · scan 的 matrix.html
  用自己寫死的顏色與字體(深色 #101828 · 14px system-ui;scan 頁 #f5f5ef · 12px system-ui),不是 VIA_UI_Template_SSOT 尾版的鎖定 token。
  CLAUDE.md:「HTML U/I 已視覺鎖定:顏色、字體、版面只取 VIA_UI_FormatLock / VIA_UI_Template_SSOT / 各系統 VisualSpec 的鎖定尾版」。
原件仍一位元都不動(SHA-256 由 VIA_Release_Manifest_v0312.json 鎖著);本版只在同一個行程裡、載入原件之後換掉它的三處樣式:
  ① UI_LOCKED_CSS(桌面頁與下載報告共用)→ :root 放冊裡的 token 值,規則只寫 var(--token)
  ② UI_HTML_TEMPLATE 的 <style> 裡另外寫死的五個顏色與 12px → var(--token)
  ③ scan() 寫出的 matrix.html → 寫完後把 <style> 換成鎖定樣式(原子換檔,用原件自己的 atomic)
  冊不在或讀不到 → 不上色(var() 沒有值 = 瀏覽器預設),stderr 照實印 UI_TOKENS=ABSENT;不自己編色碼。
  python VIA_PanoramaFusionV0312_AccelRunner_v0101.py <原件的參數…>
  python VIA_PanoramaFusionV0312_AccelRunner_v0101.py --runner-selftest      # 本檔自測(零網路 · 只寫暫存夾 · 不開瀏覽器)
前版 v0100 不改(經 PRIOR 鏈載入,公開名稱經 __getattr__ 轉接);不改原件、不改測試、不改清冊;不 import VDF / VRN;零 TA-Lib。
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

import ast
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

FAMILY = "VIA_PanoramaFusionV0312_AccelRunner"
VERSION = "v0101"
TAG = FAMILY + " " + VERSION
HERE = Path(__file__).resolve().parent
PRIOR_GLOB = FAMILY + "_v*.py"
ENGINE_GLOB = "VIA_PanoramaFusion_SuperEngine_v*.py"   # 與 v0100 相同(工具矩陣靠這行認出本檔載的原件)
REGISTRY = HERE.parents[1] / "registry"
UI_BOOK_GLOB = "VIA_UI_Template_SSOT_v*.json"
# 本頁用到的鎖定 token 名稱(值一律讀冊;本檔不放任何顏色 / 字體值)
UI_TOKEN_NAMES = ("bg", "panel", "line", "txt", "dim", "acc", "head", "head-txt", "zebra", "font", "fs", "fs-title",
                  "fs-h", "lh", "radius", "pad", "lamp-green", "lamp-yellow")
_SAFE_TOKEN = re.compile(r"[#\w\s\",.()%\-]{1,200}")
# 原件 UI_HTML_TEMPLATE <style> 裡另外寫死的顏色 → 鎖定 token(角色對應:輸入框底 = panel · 字 = txt · 框線 = line · 連結 = acc)
TEMPLATE_COLOR_MAP = (("#20334d", "var(--panel)"), ("#e6edf7", "var(--txt)"), ("#55708c", "var(--line)"),
                      ("#34445d", "var(--line)"), ("#8ce5b4", "var(--acc)"))
# 版面(邊距 · 寬度 · 排法)照原件;顏色 · 字體 · 字級 · 邊角只寫 var(--token)
BASE_RULES = ("body{font:var(--fs)/var(--lh) var(--font);background:var(--bg);color:var(--txt);margin:24px}"
              "h1{font-size:var(--fs-title)}h2{font-size:var(--fs-h);margin-top:26px}"
              "table{border-collapse:collapse;width:100%;margin:12px 0;background:var(--panel)}"
              "td,th{border:1px solid var(--line);padding:var(--pad);text-align:left;vertical-align:top}"
              "th{background:var(--head);color:var(--head-txt);position:sticky;top:0}tbody tr:nth-child(even) td{background:var(--zebra)}"
              "input{padding:10px;width:min(600px,90%);background:var(--panel);color:var(--txt);border:1px solid var(--line);border-radius:var(--radius)}"
              ".badge{color:var(--lamp-green)}.pending{color:var(--lamp-yellow)}small{color:var(--dim)}")
SCAN_RULES = ("body{font:var(--fs)/var(--lh) var(--font);background:var(--bg);color:var(--txt)}"
              "td,th{padding:var(--pad);border-bottom:1px solid var(--line)}table{width:100%;border-collapse:collapse}")
_STYLE_RX = re.compile(r"<style>.*?</style>", re.S)
_HEX_RX = re.compile(r"#[0-9a-fA-F]{3,8}\b")


def _prior_path() -> Path:
    """前版 = 同夾同家族、版號比自己小的最大那支(不寫死檔名;換版不斷鏈)。"""
    me = int(VERSION[1:])
    best, bv = None, -1
    for q in HERE.glob(PRIOR_GLOB):
        m = re.search(r"_v(\d{4})\.py$", q.name)
        v = int(m.group(1)) if m else -1
        if bv < v < me:
            best, bv = q, v
    if best is None:
        raise FileNotFoundError(PRIOR_GLOB + " < " + VERSION)
    return best


def _load_prior():
    p = _prior_path()
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PRIOR = _load_prior()


def __getattr__(name):  # 前版公開名稱轉接(engine_path · sha_lf · manifest_sha …)
    return getattr(PRIOR, name)


def load_ui_tokens(registry=None):
    """讀 VIA_UI_Template_SSOT 尾版的 tokens → (只取本頁用到的 token, 冊名)。冊不在或讀不到 → ({}, None)。"""
    folder = Path(registry) if registry else REGISTRY

    def vnum(q):
        m = re.search(r"_v(\d+)\.json$", q.name)
        return int(m.group(1)) if m else -1
    try:
        book = max(folder.glob(UI_BOOK_GLOB), key=vnum)
        tokens = json.loads(book.read_text(encoding="utf-8")).get("tokens") or {}
    except (ValueError, OSError):
        return {}, None
    picked = {k: str(tokens[k]) for k in UI_TOKEN_NAMES if isinstance(tokens.get(k), str) and _SAFE_TOKEN.fullmatch(str(tokens[k]))}
    return picked, book.name


def root_css(tokens) -> str:
    return ":root{" + ";".join(f"--{k}:{v}" for k, v in tokens.items()) + "}" if tokens else ""


def relock_template(tpl: str) -> str:
    """只改 <style> 區塊:寫死的顏色換 var(--token)、12px 換 var(--fs);<style> 外(結構 · 腳本)一字不動。"""
    def fix(m):
        s = m.group(0)
        for old, new in TEMPLATE_COLOR_MAP:
            s = s.replace(old, new)
        return s.replace("font-size:12px", "font-size:var(--fs)")
    return _STYLE_RX.sub(fix, tpl, count=1)


def relock_page(path, root: str, atomic=None) -> bool:
    """scan 寫出的 matrix.html:第一個 <style> 換成鎖定樣式。檔不在 / 沒有 <style> → False(不動)。"""
    p = Path(path)
    if not p.is_file():
        return False
    text = p.read_text(encoding="utf-8")
    new, n = _STYLE_RX.subn(lambda _m: "<style>" + root + SCAN_RULES + "</style>", text, count=1)
    if not n:
        return False
    if atomic:
        atomic(p, new.encode("utf-8"))
    else:
        p.write_text(new, encoding="utf-8")
    return True


def apply_ui_lock(eng, registry=None) -> dict:
    """在已載入的原件模組上換掉三處樣式(只改行程內的屬性,原件檔不動)→ 收據。"""
    tokens, book = load_ui_tokens(registry)
    root = root_css(tokens)
    if not tokens:
        print("[" + TAG + "] UI_TOKENS=ABSENT(" + str(REGISTRY / UI_BOOK_GLOB) + " 讀不到)· 頁面不上色", file=sys.stderr, flush=True)
    eng.UI_LOCKED_CSS = root + BASE_RULES
    if isinstance(getattr(eng, "UI_HTML_TEMPLATE", None), str):
        eng.UI_HTML_TEMPLATE = relock_template(eng.UI_HTML_TEMPLATE)
    if isinstance(getattr(eng, "UI_REPORT_TEMPLATE", None), str):
        eng.UI_REPORT_TEMPLATE = relock_template(eng.UI_REPORT_TEMPLATE)
    orig_scan = getattr(eng, "scan", None)
    if callable(orig_scan) and not getattr(orig_scan, "_via_ui_locked", False):
        def scan(*a, **k):
            res = orig_scan(*a, **k)
            if isinstance(res, dict) and res.get("html"):
                relock_page(res["html"], root, getattr(eng, "atomic", None))
            return res
        scan._via_ui_locked = True
        scan.__wrapped__ = orig_scan
        eng.scan = scan
    return {"book": book, "tokens": len(tokens), "state": "LOCKED" if tokens else "ABSENT"}


def load_engine(registry=None):
    eng = PRIOR.load_engine()
    eng.VIA_UI_LOCK = apply_ui_lock(eng, registry)
    return eng


def run(argv, engine=None) -> int:
    return PRIOR.run(argv, engine=engine or load_engine())


def _styles(html: str) -> str:
    return "".join(m.group(0) for m in _STYLE_RX.finditer(html))


def _hex_outside_root(css: str) -> list:
    return _HEX_RX.findall(re.sub(r":root\{[^}]*\}", "", css))


def runner_selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    chk("① 加速器執行時真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    p = PRIOR.engine_path()
    want = PRIOR.manifest_sha(p.name)
    chk("② 原件 " + p.name + " 一位元都沒動(SHA-256 = 發布清冊)", bool(want) and want == PRIOR.sha_lf(p), want[:12])
    tokens, book = load_ui_tokens()
    eng = load_engine()
    chk("③ 讀到鎖定冊 · 桌面頁 / 下載報告的樣式只有 :root 帶值、規則全是 var(--token)",
        bool(tokens) and eng.VIA_UI_LOCK["state"] == "LOCKED" and "--bg:" + tokens.get("bg", "?") in eng.UI_LOCKED_CSS
        and not _hex_outside_root(eng.UI_LOCKED_CSS) and "system-ui;" not in eng.UI_LOCKED_CSS.split("}", 1)[-1],
        (book, eng.VIA_UI_LOCK, _hex_outside_root(eng.UI_LOCKED_CSS)))
    page = eng.UI_HTML_TEMPLATE.replace("__LOCKED_CSS__", eng.UI_LOCKED_CSS)
    report = eng.ui_report({"acceptance": "x", "rows": []}) if callable(getattr(eng, "ui_report", None)) else ""
    bad = _hex_outside_root(_styles(page)) + _hex_outside_root(_styles(report))
    chk("④ 實際送出的桌面頁與下載報告:<style> 裡沒有寫死的色碼(#101828 · #20334d …)· <style> 外一字不動",
        not bad and "#101828" not in page + report and bool(report)
        and _STYLE_RX.sub("", eng.UI_HTML_TEMPLATE) == _STYLE_RX.sub("", PRIOR.load_engine().UI_HTML_TEMPLATE), bad)
    with tempfile.TemporaryDirectory(prefix="via_pf312r_") as td:
        h = Path(td) / "matrix.html"
        h.write_text("<!doctype html><style>body{font:12px system-ui;background:#f5f5ef;color:#203840}</style><table></table>",
                     encoding="utf-8")
        calls = []
        fake = type("E", (), {})()
        fake.UI_LOCKED_CSS, fake.UI_HTML_TEMPLATE, fake.UI_REPORT_TEMPLATE = "x", "<style>a{color:#20334d}</style>", "<style></style>"
        fake.scan = lambda cfg, offline=False: calls.append((cfg, offline)) or {"html": str(h), "status": "S"}
        rec = apply_ui_lock(fake)
        res = fake.scan({"k": 1}, offline=True)
        out = h.read_text(encoding="utf-8")
        chk("⑤ scan 照原件跑(參數 · 回傳原樣)· 寫出的 matrix.html 換成鎖定樣式 · 結構不動",
            calls == [({"k": 1}, True)] and res["status"] == "S" and "#f5f5ef" not in out and "var(--bg)" in out
            and out.endswith("<table></table>") and fake.UI_HTML_TEMPLATE == "<style>a{color:var(--panel)}</style>"
            and rec["state"] == "LOCKED", (calls, out[:160]))
        apply_ui_lock(fake)
        chk("⑥ 重複套用不疊包(scan 只包一層)", fake.scan.__wrapped__ is not None and not getattr(fake.scan.__wrapped__, "_via_ui_locked", False))
        empty = Path(td) / "noreg"
        empty.mkdir()
        t2, b2 = load_ui_tokens(empty)
        chk("⑦ 冊讀不到 → 不上色(沒有 :root、不自己編色碼)· 照實標 ABSENT",
            t2 == {} and b2 is None and root_css(t2) == "" and not _HEX_RX.findall(BASE_RULES + SCAN_RULES))
    chk("⑧ 換樣式後原件檔仍一位元都沒動", want == PRIOR.sha_lf(p))
    src = Path(__file__).read_text(encoding="utf-8")
    names = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names}
    chk("⑨ 第 3 行標記 · 語法樹真的匯入 VIA_SuperAccel_Module · 本檔不出網",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "socket", "urllib.request", "http.client"} & names))
    good = all(ok)
    print("[計] " + TAG + " 本版 %d/%d · %s" % (sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--runner-selftest"]:
        return runner_selftest()
    return run(a)


if __name__ == "__main__":
    raise SystemExit(main())
