#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_StartupEngine v0203 — 薄尾(v0202 以前一字不動):啟動後跳出「三個連結」的 U/I = VCGC 既有入口頁(三系統)

操作員 2026-12-01:「啟動後跳出三個連結的 u/i」。
唯讀清點:VCGC 早就有這一頁 —— CGC_MDL274_HealthMatrix 尾版的 portal 動詞(v0107 起「一個 U/I 連三個 SystemManager」):
讀 VCGC · VDF · VRN 各自自報的 <SUB>_UI_MANIFEST.json,寫 VIA_Reports/VIA_UI_latest.html(上列三系統燈與切換,各接自己的 U/I),
v0115 / v0116 起照 VIA_UI_Template_SSOT 鎖定尾版補套頁首 · 字型 · 版面(視覺鎖定)。缺的只是「boot 跑完自動叫它、跳出來」。
本版只做這一件(不另畫頁、不另訂版面;PR 830 Codex P1:自繪版面違反 AGENTS.md「顏色字體版面只取鎖定尾版」→ 改用既有入口頁):
  ① links:用 VCGC 自己的動作 —— HealthMatrix 尾版 portal(子行程)產出 / 更新入口頁,讀回它的 [計] 行:
     三系統燈 · 哪幾個系統還沒跑自己的 ui(未跑的照實點名,不假造)· 頁有沒有打開。
     開頁交給 portal 自己(Windows 會開;--no-open 或 VCGC_NO_OPEN=1 → 傳 VIA_NO_OPEN=1 不開);
     非 Windows 有桌面而 portal 沒開時才由本檔補開一次(不重複開)。
  ② boot:照 v0202 跑完三道,接著做 ①;boot 的 rc 照前版,入口頁失敗不改 rc。
系統獨立:VCGC 只跑自己的 portal;VDF / VRN 的頁與清單由它們自己的 manager 產(portal 只讀)。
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
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path

VERSION = "v0203"
STEM = "VCGC_StartupEngine"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve().parent
PORTAL_FAMILY = "CGC_MDL274_HealthMatrix"
PORTAL_LINE = re.compile(r"\[計\] vcgc portal · (?P<html>.+?) · (?P<subs>(?:\w+=\w+ ?)+) · 未跑 ui:(?P<missing>[^·]+?) · 已開 (?P<opened>True|False)")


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


def portal_tail(folder: Path = HERE) -> Path | None:
    hits = [p for p in folder.glob(PORTAL_FAMILY + "_v*.py") if _vnum(p) >= 0]
    return max(hits, key=_vnum) if hits else None


def want_open(args: list) -> bool:
    return "--no-open" not in args and os.environ.get("VCGC_NO_OPEN") != "1"


def run_portal(args: list, tail: Path | None = None, env_extra: dict | None = None, timeout: int = 600) -> dict:
    """叫 VCGC 自己的 portal(子行程)產出 / 更新三系統入口頁;讀回 [計] 行。"""
    tail = tail or portal_tail()
    if tail is None:
        return {"ok": False, "why": f"{PORTAL_FAMILY} 尾版不在"}
    env = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONIOENCODING="utf-8")   # VCGC 自己的入口旗標(本系統動作)
    if not want_open(args):
        env["VIA_NO_OPEN"] = "1"
    env.update(env_extra or {})
    try:
        r = subprocess.run([sys.executable, str(tail), "portal"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "why": f"portal 逾時 {timeout}s"}
    m = PORTAL_LINE.search(r.stdout or "")
    if r.returncode != 0 or not m:
        return {"ok": False, "why": f"portal rc {r.returncode} · {(r.stdout + r.stderr)[-200:]}"}
    subs = dict(kv.split("=", 1) for kv in m.group("subs").split())
    missing = [] if m.group("missing").strip() == "無" else [s for s in m.group("missing").split(",") if s]
    return {"ok": True, "html": m.group("html"), "subs": subs, "missing": missing, "opened": m.group("opened") == "True", "tail": tail.name}


def links(args: list, tail: Path | None = None, env_extra: dict | None = None) -> int:
    r = run_portal(args, tail, env_extra)
    if not r["ok"]:
        print(f"[links] 三系統入口頁沒產出:{r['why']}", flush=True)
        return 2
    opened = r["opened"]
    if not opened and want_open(args) and os.name != "nt" and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") or sys.platform == "darwin"):
        try:
            opened = bool(webbrowser.open(Path(r["html"]).resolve().as_uri()))
        except Exception:  # noqa: BLE001  開頁失敗不改結果,照實印
            opened = False
    print("[links] 三系統入口(" + r["tail"] + " portal · 鎖定模板):" + " · ".join(f"{k} {v}" for k, v in r["subs"].items())
          + (f" · 還沒跑自己的 ui:{','.join(r['missing'])}(到該系統啟動器跑 ui)" if r["missing"] else ""), flush=True)
    print(f"[links] 入口頁 {r['html']} · {'已開' if opened else '沒開(容器 / 無桌面 / --no-open)'}", flush=True)
    return 0 if not r["missing"] else 2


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
        except Exception as exc:  # noqa: BLE001  入口頁失敗不改 boot 的 rc,照實印
            print(f"[links] 三系統入口頁沒產出:{type(exc).__name__}: {str(exc)[:160]}", flush=True)
        return rc
    if a[:1] in (["help"], []):
        print(f"{TAG} 新動詞:links(叫 VCGC 自己的 portal 產出三系統入口頁;boot 跑完自動做)", flush=True)
    return PRIOR.main(a)


def selftest() -> list:
    rows = list(PRIOR.selftest())

    def row(name, ok, detail=""):
        rows.append({"name": f"{VERSION} {name}", "ok": bool(ok), "detail": str(detail)[:240]})

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        fake = td / (PORTAL_FAMILY + "_v0999.py")
        fake.write_text(
            "import os, sys\nfrom pathlib import Path\n"
            "out = Path(os.environ['FAKE_OUT']) / 'VIA_UI_latest.html'\nout.write_text('<html></html>', encoding='utf-8')\n"
            "open(os.environ['FAKE_OUT'] + '/env.txt', 'w').write(os.environ.get('VIA_NO_OPEN', '') + '|' + os.environ.get('VIA_FROM_VCGC', '') + '|' + ' '.join(sys.argv[1:]))\n"
            "miss = os.environ.get('FAKE_MISSING', '無')\n"
            "print('[計] vcgc portal · %s · VCGC=GREEN VDF=YELLOW VRN=GRAY · 未跑 ui:%s · 已開 False' % (out, miss))\n", encoding="utf-8")
        r1 = run_portal(["--no-open"], fake, {"FAKE_OUT": str(td)})
        env1 = (td / "env.txt").read_text(encoding="utf-8")
        row("T1 叫 VCGC 自己的 portal(子行程)產出入口頁 · 讀回三系統燈 · --no-open → VIA_NO_OPEN=1 · 帶 VCGC 自己的入口旗標",
            r1["ok"] and r1["subs"] == {"VCGC": "GREEN", "VDF": "YELLOW", "VRN": "GRAY"} and r1["missing"] == []
            and Path(r1["html"]).is_file() and env1 == "1|YES|portal", (r1, env1))
        r2 = run_portal([], fake, {"FAKE_OUT": str(td), "FAKE_MISSING": "VDF,VRN"})
        env2 = (td / "env.txt").read_text(encoding="utf-8")
        row("T2 沒說不開就交 portal 自己開(不設 VIA_NO_OPEN)· 還沒跑 ui 的系統照實點名", r2["ok"] and r2["missing"] == ["VDF", "VRN"]
            and env2.startswith("|YES|"), (r2, env2))
        bad = td / (PORTAL_FAMILY + "_v0998.py")
        bad.write_text("import sys\nprint('boom')\nsys.exit(3)\n", encoding="utf-8")
        r3 = run_portal(["--no-open"], bad)
        rc3 = links(["--no-open"], bad)
        row("T3 portal 壞掉(rc ≠ 0 或沒有 [計] 行)= 照實回報沒產出、rc 2,不假造頁", not r3["ok"] and "rc 3" in r3["why"] and rc3 == 2, r3)
        calls = []
        real_main, real_links = PRIOR.main, globals()["links"]
        try:
            PRIOR.main = lambda a: calls.append(("prior", list(a))) or 2
            globals()["links"] = lambda a: calls.append(("links", list(a))) or 0
            rc = main(["boot", "--no-open"])
        finally:
            PRIOR.main, globals()["links"] = real_main, real_links
        row("T4 boot 先照前版跑完三道、再叫入口頁;rc 照前版", calls == [("prior", ["boot", "--no-open"]), ("links", ["--no-open"])] and rc == 2, calls)
    tail = portal_tail()
    src_t = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in HERE.glob(PORTAL_FAMILY + "_v*.py"))   # 薄尾鏈:動詞在前版
    row("T5 真的 HealthMatrix 尾版在、鏈上有 portal 動詞、印的 [計] 行格式本檔讀得懂(不另畫頁)",
        tail is not None and 'a[:1] == ["portal"]' in src_t and "[計] vcgc portal · %s · %s · 未跑 ui:%s · 已開 %s" in src_t, tail)
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    body = src.split("def selftest", 1)[0]
    consts = [n.value for n in ast.walk(ast.parse(body)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    row("T6 尾版保有前版公開名稱(TAILAPI)· 前版與 portal 都靠 glob(不釘檔名)· 本檔不自繪頁(沒有 <style> / <body> / doctype)",
        all(getattr(sys.modules[__name__], n, None) is not None for n in names) and not any(re.search(r"_v\d{4}\.py", c) for c in consts)
        and "<style" not in body and "<body" not in body and "<!doctype" not in body.lower(), f"{len(names)} 支")
    row("T7 第 3 行標記 · 加速器真匯入且載到(VIA_ACCEL is not None)· 零網路匯入 · 不用 TA-Lib · 不設同意閘 · 不替別的系統設入口旗標",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib", "httpx"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src)
        and not re.search(r"VIA_FROM_(VDFSM|VRN)", body))
    return rows


if __name__ == "__main__":
    sys.exit(main())
