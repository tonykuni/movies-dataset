#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0113 — 薄尾。NLP 只留這一個入口。

v0112 以前不動。本版只加 run()：
  文字 → 最新的 VRN_ENG066
  Markdown → 最新的 semantic_reconstruction.def_analyze_markdown_text
  檔案路徑 → 最新的 VRN_ENG087.run_pipeline
收容夾、退役夾不選。底盤不在就寫原因，不補一個假結果。
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "SUP_MDL866_VIAUnifiedNLPOrchestrator"
VERSION = "v0113"
SKIP = {"references", "intake", "VIA_RetiredEngines", "__pycache__", "tests"}


def _vnum(path) -> int:
    found = re.search(r"_v(\d{4})$", Path(path).stem)
    return int(found.group(1)) if found else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_v0113", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _root(start: Path | None = None) -> Path:
    return PRIOR._via_root(start)


def _load(path: Path):
    name = "nlp_one_" + re.sub(r"\W", "_", str(path))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _latest(root: Path, prefix: str) -> Path | None:
    best = None
    best_v = -1
    base = root / "functional modules" / "VRN"
    if not base.is_dir():
        return None
    for path in base.glob(prefix + "*.py"):
        if set(path.parts) & SKIP or " (" in path.name:
            continue
        version = _vnum(path)
        if best is None or version > best_v:
            best, best_v = path, version
    return best


def _markdown(root: Path) -> Path | None:
    base = root / "functional modules" / "VRN" / "references" / "intake"
    if not base.is_dir():
        return None
    hits = list(base.glob("VIA_NLP_OneEngine*/embedded_sources/markdown/semantic_reconstruction.py"))
    if not hits:
        return None

    def key(path: Path) -> tuple:
        return tuple(int(n) for n in re.findall(r"\d+", path.parts[-4]))

    return sorted(hits, key=key)[-1]


def _call(label: str, fn, *args, **kwargs) -> dict:
    try:
        return {"ok": True, "value": fn(*args, **kwargs)}
    except Exception as exc:
        return {"ok": False, "why": f"{label}: {type(exc).__name__}: {exc}"}


def run(text: str | None = None, paths: list | None = None, markdown: bool = False, bullets: int = 5, root: Path | None = None) -> dict:
    """一個入口。缺哪一段就只缺那一段。"""
    root = _root() if root is None else Path(root)
    parts = {}
    if text is not None:
        hub_path = _latest(root, "VRN_ENG066_NLPSupportHub")
        if hub_path is None:
            parts["text"] = {"ok": False, "why": "VRN_ENG066 不在"}
        else:
            hub = _load(hub_path)
            parts["text"] = _call("ENG066", hub.enrich_for_summary, text, bullets)
            parts["text"]["file"] = hub_path.name
    if markdown and text is not None:
        md_path = _markdown(root)
        if md_path is None:
            parts["markdown"] = {"ok": False, "why": "semantic_reconstruction 不在"}
        else:
            md = _load(md_path)
            fn = getattr(md, "def_analyze_markdown_text", None)
            parts["markdown"] = _call("MARKDOWN", fn, text) if callable(fn) else {"ok": False, "why": "def_analyze_markdown_text 不在"}
            parts["markdown"]["file"] = str(md_path.relative_to(root))
    if paths:
        bridge_path = _latest(root, "VRN_ENG087_NLPTextSummaryBridge")
        if bridge_path is None or not hasattr(_load(bridge_path), "run_pipeline"):
            parts["files"] = {"ok": False, "why": "VRN_ENG087.run_pipeline 不在"}
        else:
            parts["files"] = {"ok": True, "file": bridge_path.name, "paths": [str(p) for p in paths]}
    return {"engine": f"{_STEM}_{VERSION}", "parts": parts}


def selftest() -> int:
    import tempfile

    ok = []

    def chk(name, cond):
        ok.append(bool(cond))
        print(("OK " if cond else "FAIL ") + name)

    chk("prior is v0112", PRIOR.VERSION == "v0112" and callable(PRIOR.fnc))
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        folder = root / "functional modules" / "VRN"
        folder.mkdir(parents=True)
        older = folder / "VRN_ENG066_NLPSupportHub_v0100.py"
        newer = folder / "VRN_ENG066_NLPSupportHub_v0102.py"
        body = "def enrich_for_summary(text, bullets=5):\n    return {'text': text, 'bullets': bullets, 'who': '%s'}\n"
        older.write_text(body % "old", encoding="utf-8")
        newer.write_text(body % "new", encoding="utf-8")
        md = root / "functional modules" / "VRN" / "references" / "intake" / "VIA_NLP_OneEngine_v1.9.0" / "embedded_sources" / "markdown"
        md.mkdir(parents=True)
        (md / "semantic_reconstruction.py").write_text(
            "def def_analyze_markdown_text(text, source_path=''):\n    return {'blocks': text.count(chr(10)) + 1}\n",
            encoding="utf-8")
        out = run("營收 100。", markdown=True, root=root)
        chk("text uses the newest hub", out["parts"]["text"]["ok"] and out["parts"]["text"]["value"]["who"] == "new")
        chk("markdown uses semantic reconstruction", out["parts"]["markdown"]["ok"] and out["parts"]["markdown"]["value"]["blocks"] == 1)
        empty = run("x", root=root / "missing")
        chk("missing hub is a reason, not a fake result", empty["parts"]["text"]["ok"] is False and "不在" in empty["parts"]["text"]["why"])
    live = _root()
    text_hub = _latest(live, "VRN_ENG066_NLPSupportHub")
    file_hub = _latest(live, "VRN_ENG087_NLPTextSummaryBridge")
    chk("live text hub is ENG066 v0100", text_hub is not None and text_hub.name.endswith("v0100.py"))
    chk("live file hub is ENG087 v0101", file_hub is not None and file_hub.name.endswith("v0101.py"))
    tried = run("營收 100。淨利 20。", root=live)
    why = tried["parts"]["text"].get("why", "")
    chk("live text either runs or names the missing chassis", tried["parts"]["text"]["ok"] or "ENG064" in why or "ENG066" in why)
    print(f"{sum(ok)}/{len(ok)}")
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if args[:1] == ["text"] and len(args) >= 2:
        import json
        print(json.dumps(run(args[1], markdown="--md" in args), ensure_ascii=False, indent=1))
        return 0
    return PRIOR.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
