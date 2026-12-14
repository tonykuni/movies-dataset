#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL274_HealthMatrix v0119 — 薄尾(v0118 以前一字不動):三系統入口頁在「主機分家」也看得到 VDF / VRN 自報的 U/I

操作員 2026-12-12 20:16:「檢視 vcgc / vrn vdf 有無有效串連所有單元 … 也準備好串聯 html u/i」(VCGC-REQ388)。
缺口:portal 只讀 <根>/VIA_Reports/{vdf,vrn}/<SUB>_UI_MANIFEST.json;主機分家(00_Shared · 01_VCGC · 02_VDF · 03_VRN)時
  VDF / VRN 的清單寫在 ../02_VDF/VIA_Reports/vdf · ../03_VRN/VIA_Reports/vrn → 入口頁永遠灰,iframe 也指錯地方。
本版只補這件:
  ① portal 前:旁邊 02_VDF / 03_VRN 有自報清單,就在 VCGC 自己的 VIA_Reports/<sub>/ 放一份「鏡像」(標 _mirror_of · 只讀對方、
     只寫 VCGC 自己的報告夾);同一棵樹(倉內)自己的清單是正本,不蓋。
  ② portal 後:入口頁裡鏡像那幾格的 iframe 改指旁邊系統自己的頁(相對路徑 ../../02_VDF/VIA_Reports/vdf/…)。
  沒有自報清單的系統照舊灰(裁定 ⑬:沒有那個動詞 = 灰,VCGC 不代補 —— 例如 VRN-2 管理器目前沒有寫 VRN_UI_MANIFEST 的 ui 動詞)。
其餘動詞全照前版。零網路 · 不碰 TA-Lib · 不寫 VDF / VRN 的任何檔。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(graceful;執行時載得到才算) =====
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
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL274_HealthMatrix"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})\.py$", str(p))
    return int(m.group(1)) if m else -1


_SELF_N = _vnum(__file__)
PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v[0-9][0-9][0-9][0-9].py") if _vnum(p) < _SELF_N), key=_vnum)
_spec = importlib.util.spec_from_file_location("cgc_mdl274_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
VERSION = "v%04d" % _SELF_N
SIBS = (("VDF", "02_VDF", "vdf"), ("VRN", "03_VRN", "vrn"))       # 分家夾名照 VIA_SystemSplitCopy / ZipIntegrate 的 sibling_dirs


def __getattr__(name: str):
    """薄尾轉接:本版沒蓋的公開名稱照前版(TAILAPI)。"""
    return getattr(PRIOR, name)


def _jread(p: Path):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def _write_atomic(p: Path, text: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".mdl274_", dir=str(p.parent))
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, p)


def find_manifest(sib_root: Path, sub: str, low: str) -> Path | None:
    """旁邊系統自報清單在哪:先照倉的排法 VIA_Reports/<low>/;主機那一代管理器可能放在 VIA_Reports 底下別的夾
    或子系統夾自己的 VIA_Reports(如 VRN_Modules/VIA_Reports)→ 只在 VIA_Reports 樹裡找(不掃資料夾),取最新。"""
    name = f"{sub}_UI_MANIFEST.json"
    first = sib_root / "VIA_Reports" / low / name
    if first.is_file():
        return first
    hits = []
    for base in [sib_root / "VIA_Reports"] + [d / "VIA_Reports" for d in (sib_root.iterdir() if sib_root.is_dir() else []) if d.is_dir()]:
        if base.is_dir():
            hits += [q for q in base.rglob(name) if q.is_file() and "_retired" not in q.parts and "_rotated" not in q.parts]
    return max(hits, key=lambda q: q.stat().st_mtime) if hits else None


def mirror_siblings(root: Path) -> list:
    """旁邊 02_VDF / 03_VRN 的自報 U/I 清單 → VCGC 自己報告夾的鏡像。回 [{sub, prefix, entry, src}]。"""
    out = []
    for sub, folder, low in SIBS:
        sib = find_manifest(root.parent / folder, sub, low)
        own = root / "VIA_Reports" / low / f"{sub}_UI_MANIFEST.json"
        if sib is None:
            continue
        cur = _jread(own) if own.is_file() else None
        if cur is not None and not cur.get("_mirror_of"):
            continue                                       # 同一棵樹:自己那份才是正本,不蓋
        m = _jread(sib)
        if not isinstance(m, dict) or not m.get("entry"):
            continue
        prefix = "../../" + sib.parent.relative_to(root.parent).as_posix() + "/"   # 相對 01_VCGC/VIA_Reports/ 的入口頁
        m = dict(m, _mirror_of=str(sib), _sibling_prefix=prefix, _mirrored_by=f"{STEM} {VERSION}")
        _write_atomic(own, json.dumps(m, ensure_ascii=False, indent=1))
        out.append({"sub": sub, "low": low, "prefix": prefix, "entry": m["entry"], "src": str(sib)})
    return out


def repoint(page: Path, mirrors: list) -> int:
    """入口頁裡鏡像那幾格的 iframe 改指旁邊系統自己的頁。回改了幾處。"""
    if not mirrors or not page.is_file():
        return 0
    txt = page.read_text(encoding="utf-8")
    n = 0
    for m in mirrors:
        low = m.get("low") or m["prefix"].rstrip("/").split("/")[-1]        # 入口頁裡的 src 是 VCGC 自己鏡像夾(vdf / vrn)下的路徑
        for q in ("'", '"'):
            old = f"src={q}{low}/{m['entry']}{q}"
            if old in txt:
                txt = txt.replace(old, f"src={q}{m['prefix']}{m['entry']}{q}")
                n += 1
    if n:
        _write_atomic(page, txt)
    return n


def main(argv=None) -> int:
    if os.environ.get("VIA_FROM_VCGC") != "YES":
        print("[VCGC] 拒絕。只能經 via-vcgc。")
        return 2
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a[:2]:
        return selftest()
    if a[:1] == ["portal"]:
        root = Path(PRIOR._paths()["root"])
        mirrors = mirror_siblings(root)
        rc = PRIOR.main(a)
        n = repoint(root / "VIA_Reports" / "VIA_UI_latest.html", mirrors)
        if mirrors:
            print(f"[分家] {VERSION} · 旁邊系統自報清單鏡像 " + " · ".join(f"{m['sub']}←{m['prefix']}" for m in mirrors)
                  + f" · 入口頁改指 {n} 處(只讀對方 · 只寫 VCGC 自己的報告夾)", flush=True)
        return rc
    return PRIOR.main(a)


def selftest() -> int:
    ok = fail = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok, fail = ok + bool(cond), fail + (not cond)
        print(f"  {'✓' if cond else '✗'} {name}" + ("" if cond else f" · {str(note)[:200]}"))

    with tempfile.TemporaryDirectory(prefix="mdl274_v0119_") as td:
        home = Path(td)
        root = home / "01_VCGC"
        (root / "VIA_Reports").mkdir(parents=True)
        vdf = home / "02_VDF" / "VIA_Reports" / "vdf"
        vdf.mkdir(parents=True)
        (vdf / "VDF_UI_MANIFEST.json").write_text(json.dumps({"sub": "VDF", "entry": "VDF_UI_latest.html", "lamp": "GREEN", "tabs": []}), encoding="utf-8")
        ms = mirror_siblings(root)
        own = _jread(root / "VIA_Reports" / "vdf" / "VDF_UI_MANIFEST.json")
        chk("分家:旁邊 02_VDF 有自報清單 → VCGC 自己報告夾出鏡像(標 _mirror_of);VRN 沒有就不造", len(ms) == 1
            and own and own.get("_mirror_of") and own["lamp"] == "GREEN"
            and not (root / "VIA_Reports" / "vrn" / "VRN_UI_MANIFEST.json").exists(), ms)
        page = root / "VIA_Reports" / "VIA_UI_latest.html"
        page.write_text("<iframe src='vdf/VDF_UI_latest.html'></iframe><iframe src='vrn/x.html'></iframe>", encoding="utf-8")
        n = repoint(page, ms)
        t = page.read_text(encoding="utf-8")
        chk("入口頁:VDF 那格改指 ../../02_VDF/VIA_Reports/vdf/…;其餘不動", n == 1
            and "src='../../02_VDF/VIA_Reports/vdf/VDF_UI_latest.html'" in t and "src='vrn/x.html'" in t, t)
        (vdf / "VDF_UI_MANIFEST.json").write_text(json.dumps({"sub": "VDF", "entry": "VDF_UI_latest.html", "lamp": "YELLOW"}), encoding="utf-8")
        mirror_siblings(root)
        chk("重跑:鏡像跟著對方更新(燈 YELLOW)", _jread(root / "VIA_Reports" / "vdf" / "VDF_UI_MANIFEST.json")["lamp"] == "YELLOW")
        real = home / "repo"
        (real / "VIA_Reports" / "vdf").mkdir(parents=True)
        (real / "VIA_Reports" / "vdf" / "VDF_UI_MANIFEST.json").write_text(json.dumps({"sub": "VDF", "entry": "A.html", "lamp": "GREEN"}), encoding="utf-8")
        chk("同一棵樹:自己那份清單是正本,不蓋(倉內版面)", mirror_siblings(real) == []
            and _jread(real / "VIA_Reports" / "vdf" / "VDF_UI_MANIFEST.json")["entry"] == "A.html")
        alt = home / "03_VRN" / "VRN_Modules" / "VIA_Reports" / "vrn2" / "ui"
        alt.mkdir(parents=True)
        (alt / "VRN_UI_MANIFEST.json").write_text(json.dumps({"sub": "VRN", "entry": "VRN_UI_latest.html", "lamp": "GREEN"}), encoding="utf-8")
        ms2 = {m["sub"]: m for m in mirror_siblings(root)}
        chk("主機那一代管理器把清單放在別的夾(03_VRN/VRN_Modules/VIA_Reports/vrn2/ui)也找得到;iframe 前綴照實際位置",
            "VRN" in ms2 and ms2["VRN"]["prefix"] == "../../03_VRN/VRN_Modules/VIA_Reports/vrn2/ui/", ms2)
        page.write_text("<iframe src='vrn/VRN_UI_latest.html'></iframe>", encoding="utf-8")
        chk("入口頁:VRN 那格照實際位置改指", repoint(page, [ms2["VRN"]]) == 1
            and "../../03_VRN/VRN_Modules/VIA_Reports/vrn2/ui/VRN_UI_latest.html" in page.read_text(encoding="utf-8"))
        chk("沒有旁邊系統:什麼都不做", mirror_siblings(home / "alone" / "01_VCGC") == [] and repoint(home / "none.html", ms) == 0)
    chk("前版鏈載得起來(TAILAPI 轉接 portal / _paths)", callable(getattr(PRIOR, "portal", None)) and callable(getattr(PRIOR, "_paths", None)))
    chk("加速器橋:執行時載得到(容器沒有 SuperAccel = 灰,不算)", VIA_ACCEL is not None
        or not any((p / "supportive modules" / "VIA_SuperAccel_Module.py").exists() for p in HERE.parents))
    print(f"[{STEM} {VERSION}] selftest {'PASS' if not fail else 'FAIL'} {ok}/{ok + fail}")
    return 0 if not fail else 1


if __name__ == "__main__":
    sys.exit(main())
