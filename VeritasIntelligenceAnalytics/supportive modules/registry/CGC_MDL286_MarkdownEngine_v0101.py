#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CGC_MDL286 v0101 — VCGC 工具：markdown 引擎升級。派到 SUP_MDL866 尾版。已安裝的工具出現 ERROR 就不會回 0。"""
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
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VIA = HERE.parent.parent
RULES = VIA / "supportive modules" / "70_VRN_Rules"
FACE = "markdown"
TOOL = "CGC_MDL286_MarkdownEngine_v0101"


def _vnum(path: Path) -> int:
    found = re.search(r"_v(\d{4})$", path.stem)
    return int(found.group(1)) if found else -1


def tail() -> Path | None:
    hits = [path for path in RULES.glob("SUP_MDL866_VIAUnifiedNLPOrchestrator_v*.py")]
    return max(hits, key=_vnum) if hits else None


def _load(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem + "_for_" + TOOL, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def main(argv=None) -> int:
    if os.environ.get("VIA_FROM_VCGC") != "YES":
        print(json.dumps({"via": "vcgc", "tool": TOOL, "state": "DENY", "why": "only via-vcgc"}, ensure_ascii=False))
        return 2
    path = tail()
    module = _load(path) if path is not None else None
    if module is None or not hasattr(module, "markdown_run"):
        print(json.dumps({"via": "vcgc", "tool": TOOL, "state": "ABSENT", "why": "SUP_MDL866 markdown_run"}, ensure_ascii=False))
        return 2
    args = list(sys.argv[1:] if argv is None else argv)
    text = module.SAMPLE
    if args[:1] == ["--text"] and len(args) > 1:
        file = Path(args[1])
        if file.stat().st_size > 32768:
            print(json.dumps({"state": "DENY", "why": "FILE_SIZE_LIMIT"}, ensure_ascii=False))
            return 2
        text = file.read_text(encoding="utf-8-sig")
    result = module.markdown_run(text)
    result["via"] = "vcgc"
    result["tool"] = TOOL
    result["file"] = path.name
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
    tools = result.get("tools") or []
    return 1 if any(row.get("state") == "ERROR" for row in tools) else 0


def selftest() -> int:
    os.environ["VIA_FROM_VCGC"] = "YES"
    path = tail()
    if path is None:
        print("FAIL no engine tail")
        return 1
    module = _load(path)
    result = module.markdown_run(module.SAMPLE)
    ok = result["tables"] == 1 and result.get("upgrade") == "v0116" and not any(t["state"]=="ERROR" for t in result["tools"])
    print(("PASS " if ok else "FAIL ") + TOOL + " · " + str(result.get("upgrade")))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(selftest() if "--selftest" in sys.argv else main())
