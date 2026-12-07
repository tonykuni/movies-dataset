#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0115 — NLP 改接去重後的加速器 v1146。

v0113 不動。v1146 已把 20 個補上的工具併進去，撞名的留下加速器原版。
加速器要跟 v1144、v1653 放在一起，v1655 放在同資料夾或 network。
"""
from __future__ import annotations

# ===== [VIA:ACCEL-BRIDGE:v0100] SuperAccel 加速器橋（缺席不影響） =====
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
    VIA_ACCEL = None

import importlib.util
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = Path(__file__).stem
ACCEL_NAME = "VeritasCeleritas_v1146.py"
ACCEL_VERSION = "1.18.0"


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_PRIOR = HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0113.py"
PRIOR = _load(_PRIOR, "mdl866_v0113_for_" + ENGINE) if _PRIOR.is_file() else None


def _find_accel() -> Path | None:
    found = [HERE / ACCEL_NAME, HERE.parent / "accelerator" / ACCEL_NAME]
    cursor = HERE
    while cursor.parent != cursor:
        found.append(cursor / "VTK" / "accelerator" / ACCEL_NAME)
        found.append(cursor / "accelerator" / ACCEL_NAME)
        cursor = cursor.parent
    for path in found:
        if path.is_file() and (path.parent / "VeritasCeleritas_v1144.py").is_file() and (path.parent / "VeritasAegisNexus_v1653.py").is_file():
            return path
    return None


_ACCEL_PATH = _find_accel()
VeritasCeleritas = _load(_ACCEL_PATH, "VeritasCeleritas_v1146") if _ACCEL_PATH is not None else None
if VeritasCeleritas is not None:
    VIA_ACCEL = VeritasCeleritas


def __getattr__(name):
    if name.startswith("_") or PRIOR is None:
        raise AttributeError(name)
    return getattr(PRIOR, name)


def accel_status() -> dict:
    if VeritasCeleritas is None:
        return {"state": "ABSENT", "engine": "VeritasCeleritas_v1146", "version": None, "path": None}
    return {
        "state": "OK",
        "engine": "VeritasCeleritas_v1146",
        "version": getattr(VeritasCeleritas, "__version__", None),
        "path": str(_ACCEL_PATH),
        "kept": len(getattr(VeritasCeleritas, "_KEPT", {})),
        "added": len(getattr(VeritasCeleritas, "_ADDED", [])),
        "gap_tool": callable(getattr(VeritasCeleritas, "net_bs4", None)),
    }


def unify(text: str) -> dict:
    body = PRIOR.unify(text)
    body["engine"] = ENGINE
    body["accelerator"] = accel_status()
    return body


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    print(f"=== {ENGINE} · 加速器 v1146 ===")
    status = accel_status()
    chk("① 去重後的加速器已接上", status["state"] == "OK" and status["version"] == ACCEL_VERSION, status)
    parsed = VeritasCeleritas.net_bs4() if VeritasCeleritas is not None else {}
    chk("② 新寫的解析工具在加速器上", parsed.get("value") == "台積電" and parsed.get("backend") == "bs4")
    chk("③ 撞名沒有覆蓋加速器", VeritasCeleritas.xmap.__module__ == "VeritasCeleritas_v1144_body")
    prior = PRIOR.selftest() if PRIOR is not None else 1
    chk("④ 底下 NLP 大引擎仍過", prior == 0)
    print(f"  [計] {ENGINE} {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if PRIOR is None:
        print("[DENY] v0113 不在同資料夾")
        return 2
    if not args or args[0] in {"--selftest", "selftest"}:
        return selftest()
    if args[0] in {"accel", "accelerator"}:
        import json
        print(json.dumps(accel_status(), ensure_ascii=False, indent=2))
        return 0 if accel_status()["state"] == "OK" else 1
    if args[0] in {"unify", "nlp"}:
        import json
        try:
            text = PRIOR._read_text(args)
        except ValueError as exc:
            print(f"[DENY] {exc}")
            return 2
        result = unify(text)
        if "--brief" in args:
            result = {"engine": ENGINE, "accelerator": result["accelerator"], "census": result["census"],
                      "source_chars": result["source_chars"]}
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        return 0
    if os.environ.get("VIA_FROM_VCGC") != "YES" and os.environ.get("VIA_FROM_VTK") != "YES":
        print("[DENY] only VCGC entry")
        return 2
    return PRIOR.main(args)


if __name__ == "__main__":
    sys.exit(main())
