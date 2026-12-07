#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VRN_ENG406 OcrGraphic v0101 — 把 v0100 點名的圖工具真正跑起來。

路由仍用 v0100。抽圖走 PyMuPDF、pdfplumber、pikepdf、Poppler，並呼叫舊插件 image_extract。
逐點數值仍標 NEEDS_HEAVY。
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ENGINE = "VRN_ENG406_OcrGraphic"
VERSION = "v0101"
HERE = Path(__file__).resolve().parent


def _load(filename: str, key: str):
    spec = importlib.util.spec_from_file_location(key, HERE / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


PRIOR = _load("VRN_ENG406_OcrGraphic_v0100.py", "vrn_eng406_v0100")
RUN = _load("VRN_ENG407_OcrRun_v0100.py", "vrn_eng407_ocrrun_graphic")


def route(probe: dict) -> dict:
    return PRIOR.route(probe)


def run(path: str | Path, page: int = 1, probe: dict | None = None) -> dict:
    given = RUN.measure(path, page) if Path(path).is_file() else {"chars": 0, "scan": True, "figures": True, "allow_heavy": False}
    if probe:
        given.update(probe)
    decision = PRIOR.route(given)
    decision["_lanes"] = [{"name": name, "env": env} for name, _impl, env in PRIOR.LANES[decision["intensity"]]]
    result = RUN.execute("graphic", path, page, given, decision)
    result["engine"] = ENGINE
    result["version"] = VERSION
    result["needs_heavy"] = True
    return result


def selftest() -> int:
    base = PRIOR.selftest()
    ok = run("/no/such.pdf")["state"] == "ERROR"
    print("PASS 缺檔仍回 ERROR" if ok else "FAIL 缺檔")
    return 1 if base or not ok else 0


if __name__ == "__main__":
    raise SystemExit(selftest())
