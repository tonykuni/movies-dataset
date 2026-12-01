#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_ENG397_PluginHub v0102 — 薄尾(v0101 以前一字不動):讀單頁參數的插件逐頁跑 · 計畫積木保留完整結果(VRN-REQ034)

來源:PR 828(已合併,政策乙:沒有 P1 · CI 全綠就合併,Codex 的 P2 另開 PR)最後一輪 Codex 兩則 P2,實查都成立:
  ① 舊 OCR 插件(VRN_OCRPlugins 的 ocr.text_recognition · ocr.chart_restore)讀的是 config['page'](一次一頁),
     v0101 在邊界切頁後只叫一次 → 選 2-3 頁只辨識到第 2 頁、第 3 頁默默漏掉,還標 EXTRACTED_UNVERIFIED。
  ② 計畫積木(run_brick)把結果縮成 _summary 計數、工作夾用完即刪 → 知識物件 ko['runtime'] 拿不到全文 · 表 · 中繼值 · 產物檔。
本版(v0101 模組上的 call_plugin / run_brick 兩個名字換成本版;single · dual · auto_register 在 v0101 裡照全域名叫,自動走本版):
  ① 讀單頁參數的插件(語法樹看插件本體有沒有 config.get('page') / config['page'];不靠名單)遇到多頁選取:
     原檔逐頁叫(config={'page': p}),合併 text · elements · tables · images · artifacts,metadata 每頁一份放 metadata['pages'];
     任一頁抽到就 EXTRACTED_UNVERIFIED,並列出 page_runs(每頁的狀態);全沒抽到就照第一個非成功的狀態。
  ② 計畫積木保留完整結果(ko['runtime'][積木][task] = 插件原樣結果 + summary),工作夾落在 OUT/runtime/<積木>_<時戳>/<task>(不刪)。
其餘照 v0101。零網路 · 不裝件 · 不設同意閘 · 不用 TA-Lib。用法同 v0101;自測:python <本檔> --selftest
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
import importlib.util
import inspect
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import weakref
from datetime import datetime, timezone
from pathlib import Path

VERSION = "v0102"
FAMILY = "VRN_ENG397_PluginHub"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0101
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


OUT = PRIOR.OUT
RUNTIME_ROOT = {"dir": None}                                     # 計畫積木結果落點(None = OUT/runtime;自測可指暫存夾)
_V0101_CALL = PRIOR.call_plugin
_READS_PAGE = weakref.WeakKeyDictionary()                       # 以函式物件當鍵:函式被回收,判定跟著消失(不會被重用的 id 撿到;PR 829 Codex P2)


def reads_page_param(d: dict) -> bool:
    """插件本體(去掉 guarded 包裝)語法樹裡有 config.get('page') 或 config['page'] = 一次只吃一頁的插件。"""
    if str(d.get("source", "")).startswith(PRIOR.PAGE_AWARE_SOURCES):
        return False                                          # 自己會照 config['pages'] 切頁的家族
    fn = getattr(d.get("call"), "__wrapped__", d.get("call"))
    try:
        if fn in _READS_PAGE:
            return _READS_PAGE[fn]
    except TypeError:                                         # 不能弱參照的可呼叫物:不快取,每次照語法樹判
        pass
    hit = False
    try:
        params = list(inspect.signature(fn).parameters)
        cfg_name = params[3] if len(params) > 3 else "config"   # 插件契約 call(task, pdf, work, config, …) 的第 4 個參數
        tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
        is_cfg = lambda v: isinstance(v, ast.Name) and v.id == cfg_name  # noqa: E731
        for n in ast.walk(tree):
            if (isinstance(n, ast.Call) and getattr(n.func, "attr", None) == "get" and is_cfg(getattr(n.func, "value", None))
                    and n.args and isinstance(n.args[0], ast.Constant) and n.args[0].value == "page"):
                hit = True
            elif isinstance(n, ast.Subscript) and is_cfg(n.value) and isinstance(n.slice, ast.Constant) and n.slice.value == "page":
                hit = True
    except (OSError, TypeError, ValueError, SyntaxError):
        hit = False
    try:
        _READS_PAGE[fn] = hit
    except TypeError:
        pass
    return hit


def call_plugin(pid: str, d: dict, task: str, pdf, work, config: dict | None = None) -> dict:
    cfg = dict(config or {})
    pages = [int(p) for p in cfg.get("pages") or []]
    if len(pages) > 1 and reads_page_param(d):                  # ① 一次一頁的插件:原檔逐頁叫、合併
        base = {k: v for k, v in cfg.items() if k != "pages"}
        runs, merged = [], {"plugin_id": pid, "task": task, "text": "", "elements": [], "tables": [], "images": [],
                            "artifacts": [], "warnings": [], "metadata": {"pages": {}}}
        for p in pages:
            wd = Path(work) / f"p{p:04d}"
            r = _V0101_CALL(pid, d, task, pdf, wd, base | {"page": p})
            runs.append({"page": p, "state": r.get("state"), "error": r.get("error")})
            if r.get("text"):
                merged["text"] += (("\n" if merged["text"] else "") + r["text"])
            for k in ("elements", "tables", "images", "artifacts", "warnings"):
                merged[k] += list(r.get(k) or [])
            merged["metadata"]["pages"][str(p)] = r.get("metadata") or {}
            for k in ("tool", "version", "ocr_used", "central_id"):
                merged.setdefault(k, r.get(k))
        ok = [x for x in runs if x["state"] == "EXTRACTED_UNVERIFIED"]
        first_bad = next((x for x in runs if x["state"] != "EXTRACTED_UNVERIFIED"), {})
        merged.update(state="EXTRACTED_UNVERIFIED" if ok else (first_bad.get("state") or "EMPTY"),
                      light="YELLOW" if ok or first_bad.get("state") in ("UNAVAILABLE", "EMPTY") else "RED",
                      page_runs=runs, work_dir=str(work), source=str(pdf))
        if not ok:
            merged["error"] = first_bad.get("error")
        return merged
    return _V0101_CALL(pid, d, task, pdf, work, config)


def run_brick(pid: str, d: dict, path, ko: dict) -> dict:
    """② 計畫積木:插件原樣結果 + summary 都留在 ko['runtime'];工作夾落在 OUT/runtime(不刪)。"""
    cfg = {"pages": list((ko or {}).get("pages") or [])} if (ko or {}).get("pages") else None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    root = Path(RUNTIME_ROOT["dir"] or Path(OUT) / "runtime") / f"{pid.replace('.', '_')}_{stamp}"
    out = {}
    for t in PRIOR.stage_tasks(pid, d, ko):
        r = call_plugin(pid, d, t, path, root / t, cfg)
        out[t] = dict(r) | {"summary": PRIOR._summary(r)}
    return out


PRIOR.call_plugin = call_plugin                                  # v0101 的 single / run_brick 照全域名叫 → 走本版
PRIOR.run_brick = run_brick                                      # v0101 的 auto_register 積木照全域名叫 → 走本版


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(args)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print(f"=== {TAG} 自測(零網路 · 暫存夾造插件檔 / PDF)===", flush=True)
    r0 = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], cwd=tempfile.gettempdir(), capture_output=True, text=True,
                        encoding="utf-8", errors="replace", env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    tail = [ln for ln in r0.stdout.splitlines() if "[計]" in ln]
    chk("① 直接前版 v0101 自測過(乾淨子行程,不受本版換名影響)", r0.returncode == 0 and tail and "PASS" in tail[-1], (r0.stdout + r0.stderr)[-240:])
    if tail and "SKIP" in tail[-1]:
        print("  [SKIP] 前版自測裡的「再前版自測」要 fitz,本機缺(主機複驗;照前版標黃)", flush=True)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        fx = td / "functional modules" / "VRN"
        fx.mkdir(parents=True)
        (fx / "VRN_PageOcrPlugins_v0100.py").write_text(
            "from pathlib import Path\nPLUGINS = {}\n"
            "def one_page(task, pdf, work, config=None, run_cli=None):\n"
            "    config = config or {}\n"
            "    p = int(config.get('page', 1))\n"
            "    Path(work).mkdir(parents=True, exist_ok=True)\n"
            "    art = Path(work) / f'p{p}.png'\n"
            "    art.write_bytes(b'x')\n"
            "    return {'plugin_id': 'o.page', 'state': 'EXTRACTED_UNVERIFIED', 'light': 'YELLOW', 'text': f'PAGE{p}',\n"
            "            'artifacts': [str(art)], 'metadata': {'page': p}}\n"
            "def whole(task, pdf, work, config=None, run_cli=None):\n"
            "    return {'plugin_id': 'o.whole', 'state': 'EXTRACTED_UNVERIFIED', 'light': 'YELLOW', 'text': 'WHOLE', 'metadata': {'cfg': config}}\n"
            "PLUGINS['o.page'] = {'plugin_id': 'o.page', 'tasks': ('ocr_text',), 'categories': ('OCR',), 'call': one_page, 'description': 'p'}\n"
            "PLUGINS['o.whole'] = {'plugin_id': 'o.whole', 'tasks': ('text',), 'categories': ('TEXT',), 'call': whole, 'description': 'w'}\n"
            "def get_plugins():\n    return PLUGINS\n", encoding="utf-8")
        P = PRIOR.plugins(fx)
        tbl = {"call": lambda task, pdf, work, cfg, run_cli=None: [t.get("page") for t in cfg.get("tables", [])], "source": "X"}
        flips = []
        for _ in range(30):                                    # 反覆重載插件檔:判定不能被舊函式的(可能重用的)id 汙染
            Pn = PRIOR.plugins(fx)
            flips.append((reads_page_param(Pn["o.page"]), reads_page_param(Pn["o.whole"])))
        chk("② 語法樹認得「一次一頁」的插件(讀 config.get('page'))· 不讀的不算 · 讀別的物件的 page 欄(表格 dict)不算 · 反覆重載 30 次判定不變(快取以函式物件為鍵)",
            reads_page_param(P["o.page"]) and not reads_page_param(P["o.whole"]) and not reads_page_param(tbl)
            and set(flips) == {(True, False)} and isinstance(_READS_PAGE, weakref.WeakKeyDictionary), set(flips))
        three = td / "three.pdf"
        try:
            from pypdf import PdfWriter
            w = PdfWriter()
            for _ in range(3):
                w.add_blank_page(width=200, height=200)
            with three.open("wb") as fh:
                w.write(fh)
            r = PRIOR.single("o.page", three, "ocr_text", {"pages": [2, 3]}, folder=fx, out_root=td / "out")
            ok_p = r["text"] == "PAGE2\nPAGE3" and [x["page"] for x in r["page_runs"]] == [2, 3] and r["state"] == "EXTRACTED_UNVERIFIED" \
                and len(r["artifacts"]) == 2 and all(Path(a).is_file() for a in r["artifacts"]) and set(r["metadata"]["pages"]) == {"2", "3"}
        except ImportError:
            r, ok_p = {"error": "pypdf 缺"}, False
        chk("③ 一次一頁的插件選 2-3 頁:原檔逐頁叫、兩頁都辨識到並合併(不再默默漏頁;PR 828 Codex P2)", ok_p, {k: r.get(k) for k in ("text", "page_runs", "error")})
        RUNTIME_ROOT["dir"] = td / "rt"
        try:
            PRIOR.RUNTIME.clear()
            PRIOR.auto_register(fx)
            rb = PRIOR.RUNTIME["plugin.o.page"]["fn"](three, {"plan": "none", "pages": [1, 3]})
            rw = PRIOR.RUNTIME["plugin.o.whole"]["fn"](three, {"plan": "none"})
        finally:
            RUNTIME_ROOT["dir"] = None
            PRIOR.RUNTIME.clear()
        full = rb.get("ocr_text") or {}
        chk("④ 計畫積木保留完整結果(全文 · 產物 · 中繼值 + summary)· 工作夾不刪(PR 828 Codex P2)",
            full.get("text") == "PAGE1\nPAGE3" and full.get("summary", {}).get("chars") == len("PAGE1\nPAGE3")
            and all(Path(a).is_file() for a in full.get("artifacts", [])) and len(full.get("artifacts", [])) == 2
            and str(td / "rt") in full["artifacts"][0] and rw.get("text", {}).get("text") == "WHOLE", (list(rb), full.get("text"), rw))
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    body = src.split("def selftest", 1)[0]
    consts = [n.value for n in ast.walk(ast.parse(body)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    chk("⑤ 尾版保有前版公開名稱(TAILAPI)· 前版靠 glob(不釘檔名)· v0101 的兩個名字已換成本版",
        all(getattr(sys.modules[__name__], n, None) is not None for n in names) and not any(re.search(r"_v\d{4}\.py", c) for c in consts)
        and PRIOR.call_plugin is call_plugin and PRIOR.run_brick is run_brick, f"{len(names)} 支")
    chk("⑥ 第 3 行標記 · 加速器真匯入且載到(VIA_ACCEL is not None)· 零網路匯入 · 不用 TA-Lib · 不設同意閘 · 不替別的系統設入口旗標",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib", "httpx"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src)
        and not re.search(r"environ(?:\[[\"']VIA_FROM_(VCGC|VDFSM)[\"']\]\s*=|\.setdefault\([\"']VIA_FROM_)", body))
    print(f"  [計] {TAG} 本版 PASS · {sum(ok)}/{len(ok)}" if all(ok) else f"  [計] {TAG} 本版 FAIL · {sum(ok)}/{len(ok)}", flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
