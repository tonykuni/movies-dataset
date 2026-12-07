#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0113 — NLP 大引擎一個入口。

舊檔不刪。這支把已經接上的四段收成一次呼叫：
  L1 舊 16（v0107）· Markdown 30（v0109）· NLP 25（v0111）· Markdown 15 + Layout 15（v0112）
無參數先印清單：有沒有安裝、功能有沒有寫。沒安裝的排在上面。
unify 一次跑完。其餘動詞仍交給下一支，一路往下。
不代裝、不連網、不下載模型、不碰 TA-Lib。原文只讀。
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
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = Path(__file__).stem


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_PRIOR = HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0112.py"
PRIOR = _load(_PRIOR, "mdl866_v0112_for_" + ENGINE) if _PRIOR.is_file() else None


def __getattr__(name):
    if name.startswith("_") or PRIOR is None:
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _installed(module: str) -> str:
    top = module.split(".")[0]
    try:
        return "YES" if importlib.util.find_spec(top) is not None else "NO"
    except (ImportError, ValueError):
        return "NO"


def _chain():
    if PRIOR is None:
        return None
    v111 = getattr(PRIOR, "PRIOR", None)
    v109 = getattr(v111, "MD", None) if v111 is not None else None
    v108 = getattr(v109, "PRIOR", None) if v109 is not None else None
    v107 = getattr(v108, "PRIOR", None) if v108 is not None else None
    return {"v0112": PRIOR, "v0111": v111, "v0109": v109, "v0107": v107}


def inventory() -> list:
    """四段合成一張清單。功能欄看這段有沒有可呼叫的函式。"""
    chain = _chain()
    rows = []
    if not chain or chain["v0107"] is None:
        return rows
    for distribution, module in chain["v0107"].TOOL_MODULES.items():
        rows.append({"lane": "l1", "distribution": distribution, "module": module,
                     "installed": _installed(module), "function": "WRITTEN"})
    for distribution, module, _role, fn in chain["v0109"].LIBS:
        rows.append({"lane": "markdown", "distribution": distribution, "module": module,
                     "installed": _installed(module), "function": "WRITTEN" if callable(fn) else "MISSING"})
    for distribution, module, _role, fn in chain["v0111"].EXTRA:
        rows.append({"lane": "nlp", "distribution": distribution, "module": module,
                     "installed": _installed(module), "function": "WRITTEN" if callable(fn) else "MISSING"})
    for distribution, module, _role, fn in chain["v0112"].MARKDOWN15:
        rows.append({"lane": "markdown+", "distribution": distribution, "module": module,
                     "installed": _installed(module), "function": "WRITTEN" if callable(fn) else "MISSING"})
    for distribution, module, _role, fn in chain["v0112"].LAYOUT15:
        rows.append({"lane": "layout", "distribution": distribution, "module": module,
                     "installed": _installed(module), "function": "WRITTEN" if callable(fn) else "MISSING"})
    return rows


def census() -> dict:
    rows = inventory()
    rows.sort(key=lambda row: (row["function"] == "WRITTEN", row["installed"] == "YES", row["lane"], row["distribution"]))
    missing_fn = [row["distribution"] for row in rows if row["function"] != "WRITTEN"]
    absent = [row["distribution"] for row in rows if row["installed"] != "YES"]
    print(f"清單 {len(rows)} · {ENGINE}")
    print(f"安裝 YES {sum(row['installed']=='YES' for row in rows)} · NO {len(absent)}")
    print(f"功能 WRITTEN {sum(row['function']=='WRITTEN' for row in rows)} · MISSING {len(missing_fn)}")
    print("沒寫功能的在最上面，其次是沒安裝的。")
    print(f"{'功能':<8} {'安裝':<5} {'段':<10} 名稱")
    for row in rows:
        print(f"{row['function']:<8} {row['installed']:<5} {row['lane']:<10} {row['distribution']}")
    return {"tools": len(rows), "installed": sum(row["installed"] == "YES" for row in rows),
            "absent": len(absent), "function_missing": missing_fn}


def unify(text: str) -> dict:
    if PRIOR is None:
        raise FileNotFoundError("v0112 不在同資料夾")
    body = PRIOR.unify(text)
    summary = census_quiet()
    return {
        "engine": ENGINE,
        "census": summary,
        "source_sha256": body.get("source_sha256"),
        "source_chars": body.get("source_chars"),
        "markdown": body.get("markdown"),
        "markdown_extra": body.get("markdown_extra"),
        "nlp": body.get("nlp"),
        "layout": body.get("layout"),
        "layout_extra": body.get("layout_extra"),
    }


def census_quiet() -> dict:
    rows = inventory()
    return {
        "tools": len(rows),
        "installed": sum(row["installed"] == "YES" for row in rows),
        "absent": sum(row["installed"] != "YES" for row in rows),
        "function_missing": [row["distribution"] for row in rows if row["function"] != "WRITTEN"],
        "lanes": {
            "l1": sum(row["lane"] == "l1" for row in rows),
            "markdown": sum(row["lane"] == "markdown" for row in rows),
            "nlp": sum(row["lane"] == "nlp" for row in rows),
            "markdown+": sum(row["lane"] == "markdown+" for row in rows),
            "layout": sum(row["lane"] == "layout" for row in rows),
        },
    }


def _errors(result: dict) -> list:
    found = []
    extra = result.get("nlp", {}).get("extra") or []
    for row in list(result.get("markdown_extra") or []) + list(result.get("layout_extra") or []) + list(extra):
        if isinstance(row, dict) and row.get("state") == "ERROR":
            found.append(f"{row.get('lane')}:{row.get('distribution')}:{row.get('error')}")
    return found


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    rows = inventory()
    modules = [row["module"] for row in rows]
    print(f"=== {ENGINE} · 一個入口 ===")
    chk("① 四段合成 101 個，匯入名不重複", len(rows) == 101 and len(set(modules)) == 101, len(rows))
    chk("② 功能都寫了", not any(row["function"] != "WRITTEN" for row in rows))
    chk("③ 五段數量是 16 / 30 / 25 / 15 / 15",
        census_quiet()["lanes"] == {"l1": 16, "markdown": 30, "nlp": 25, "markdown+": 15, "layout": 15})
    sample = PRIOR.PRIOR.SAMPLE
    whole = unify(sample)
    chk("④ 一次回傳含清單、markdown、nlp、layout",
        {"census", "markdown", "markdown_extra", "nlp", "layout", "layout_extra"} <= set(whole))
    chk("⑤ 原文長度沒被改", whole.get("source_chars") == len(sample))
    errors = _errors(whole)
    chk("⑥ 已安裝的工具沒有 ERROR", not errors, " | ".join(errors[:4]))
    text = Path(__file__).read_text(encoding="utf-8")
    chk("⑦ 加速器橋在，頂層不載入 cv2 / torch / requests / TA-Lib",
        "[VIA:ACCEL-BRIDGE" in text and not any(line.strip().startswith(("import cv2", "import torch", "import requests", "import talib")) for line in text.splitlines()))
    print(f"  [計] {ENGINE} {sum(ok)}/{len(ok)} · 安裝 {census_quiet()['installed']}/101 · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 1


def _read_text(args: list) -> str:
    if "--text" not in args:
        return PRIOR.PRIOR.SAMPLE
    file = Path(args[args.index("--text") + 1])
    if file.stat().st_size > 32768:
        raise ValueError("FILE_SIZE_LIMIT")
    return file.read_text(encoding="utf-8-sig")


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if PRIOR is None:
        print("[DENY] v0112 不在同資料夾")
        return 2
    if not args or args[0] in {"census", "清單"}:
        census()
        return 0
    if args[0] in {"--selftest", "selftest"}:
        return selftest()
    if args[0] in {"unify", "nlp"}:
        try:
            text = _read_text(args)
        except ValueError as exc:
            print(f"[DENY] {exc}")
            return 2
        result = unify(text)
        if "--brief" in args:
            result = {"engine": result["engine"], "census": result["census"], "source_chars": result["source_chars"],
                      "layout": result["layout"].get("counts"), "nlp_core": result["nlp"].get("core", {}).get("polarity")}
        print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
        return 0
    if os.environ.get("VIA_FROM_VCGC") != "YES" and os.environ.get("VIA_FROM_VTK") != "YES":
        print("[DENY] only VCGC entry")
        return 2
    return PRIOR.main(args)


if __name__ == "__main__":
    sys.exit(main())
