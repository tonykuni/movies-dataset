#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VIA_PanoramaFusionV0312_AccelRunner v0100 — VIA_PanoramaFusion_SuperEngine_v*.py 的加速器入口(原件一位元都不動)

2026-11-29 全樹加速器稽核(語法樹 + 執行時載入):v0312/VIA_PanoramaFusion_SuperEngine_v0312.py(PR #800) 只有 [VIA:ACCEL-BRIDGE] 標記,語法樹裡沒有匯入
VIA_SuperAccel_Module(只有標記 = 假加速,CLAUDE.md REQ266)。
為什麼不直接在原件裡插橋:原件的位元組由 VIA_Release_Manifest_v0312.json 記了 SHA-256,
  改原件會讓發布清冊對不上(同 VRN2_NonStockCoreRunner_v0100 的作法)。
本檔:先載入共用加速器(標準橋),再在同一個行程裡載入原件,把參數原樣交給它的 main(argv)。動詞 · 參數 · 輸出 · 結束碼全照原件。
  python VIA_PanoramaFusionV0312_AccelRunner_v0100.py <原件的參數…>
  python VIA_PanoramaFusionV0312_AccelRunner_v0100.py --runner-selftest      # 本檔自測(零網路 · 不寫倉 · 不開瀏覽器)
不改原件、不改測試、不改清冊;不 import VDF / VRN;零 TA-Lib。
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
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

FAMILY = "VIA_PanoramaFusionV0312_AccelRunner"
VERSION = "v0100"
TAG = FAMILY + " " + VERSION
HERE = Path(__file__).resolve().parent
ENGINE_GLOB = "VIA_PanoramaFusion_SuperEngine_v*.py"
MANIFEST = HERE / "VIA_Release_Manifest_v0312.json"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})\.py$", str(p))
    return int(m.group(1)) if m else -1


def engine_path() -> Path:
    hits = sorted(HERE.glob(ENGINE_GLOB), key=_vnum)
    if not hits:
        raise FileNotFoundError(ENGINE_GLOB)
    return hits[-1]


def sha_lf(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def manifest_sha(name: str) -> str:
    try:
        d = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    for f in d.get("files") or []:
        if isinstance(f, dict) and f.get("name") == name:
            return str(f.get("sha256") or "")
    return ""


def load_engine():
    p = engine_path()
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[p.stem] = mod
    spec.loader.exec_module(mod)
    return mod


def runner_selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:200]) if note and not cond else ""), flush=True)

    chk("① 加速器執行時真的載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    p = engine_path()
    want, got = manifest_sha(p.name), sha_lf(p)
    chk("② 原件 " + p.name + " 一位元都沒動(SHA-256 = 發布清冊)", bool(want) and want == got, (want[:12], got[:12]))
    eng = load_engine()
    chk("③ 原件在帶橋的行程裡載入(VIA_SuperAccel_Module 已在 sys.modules)· 有 main(argv)",
        "VIA_SuperAccel_Module" in sys.modules and callable(getattr(eng, "main", None)))
    seen = []
    orig = eng.main
    eng.main = lambda argv=None: seen.append(list(argv or [])) or 7
    try:
        rc = run(["--probe-arg", "x y"], engine=eng)
    finally:
        eng.main = orig
    chk("④ 參數原樣交給原件 main · 結束碼照原件", rc == 7 and seen == [["--probe-arg", "x y"]], (rc, seen))
    src = Path(__file__).read_text(encoding="utf-8")
    names = {a.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for a in n.names}
    chk("⑤ 第 3 行標記 · 語法樹真的匯入 VIA_SuperAccel_Module · 本檔不出網",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "socket", "urllib.request", "http.client"} & names))
    good = all(ok)
    print("[計] " + TAG + " 本版 %d/%d · %s" % (sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


def run(argv, engine=None) -> int:
    eng = engine or load_engine()
    rc = eng.main(list(argv))
    return rc if isinstance(rc, int) else 0


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--runner-selftest"]:
        return runner_selftest()
    return run(a)


if __name__ == "__main__":
    raise SystemExit(main())
