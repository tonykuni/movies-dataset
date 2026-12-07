#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0115 — 三個引擎的功能寫在這一支。v0114 以前不動。

Markdown、NLP、Layout 各自有函式，不靠底盤在不在。
底盤找得到就附在 chassis，找不到只寫原因，不拿空結果充數。
不連網、不代裝、不改原文。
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

import hashlib
import importlib.util
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "SUP_MDL866_VIAUnifiedNLPOrchestrator"
VERSION = "v0115"
VERBS = (
    "--brief", "-Brief", "status", "text", "run", "pipeline", "pdf", "l1-status",
    "reconstruct", "unified", "scan", "hub-status", "normalize", "html", "md-blocks",
    "gle-status", "fnc-lib", "resolve", "markdown", "nlp", "layout", "three", "--selftest",
)
POS = ("上升", "增長", "成長", "買進", "rose", "growth")
NEG = ("下降", "下跌", "減少", "賣出", "fell", "decline")
SAMPLE = "# 台積電\n\n營收上升。現金流下降。\n\n| 科目 | 值 |\n| --- | --- |\n| 營收 | 120 |\n"


def _vnum(path) -> int:
    found = re.search(r"_v(\d{4})$", Path(path).stem)
    return int(found.group(1)) if found else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_v0115", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _blocks(text: str) -> list[dict]:
    rows = []
    cursor = 0
    lines = text.splitlines(keepends=True)
    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if stripped.startswith("```"):
            start = cursor
            chunk = line
            cursor += len(line)
            index += 1
            while index < len(lines) and not lines[index].strip().startswith("```"):
                chunk += lines[index]
                cursor += len(lines[index])
                index += 1
            if index < len(lines):
                chunk += lines[index]
                cursor += len(lines[index])
                index += 1
            rows.append({"type": "fenced_code", "start": start, "end": start + len(chunk), "text": chunk})
            continue
        if stripped.startswith("|") and index + 1 < len(lines) and re.match(r"^\s*\|?\s*:?-{3,}", lines[index + 1]):
            start = cursor
            chunk = line + lines[index + 1]
            cursor += len(line) + len(lines[index + 1])
            index += 2
            while index < len(lines) and lines[index].strip().startswith("|"):
                chunk += lines[index]
                cursor += len(lines[index])
                index += 1
            cells = []
            for raw in chunk.splitlines():
                if re.match(r"^\s*\|?\s*:?-{3,}", raw):
                    continue
                cells.append([part.strip() for part in raw.strip().strip("|").split("|")])
            rows.append({"type": "table", "start": start, "end": start + len(chunk), "text": chunk, "rows": cells})
            continue
        kind = "paragraph"
        level = 0
        if re.match(r"^#{1,6}\s+\S", stripped):
            kind = "heading"
            level = len(stripped.split(" ", 1)[0])
        elif re.match(r"^[-*+]\s+\S", stripped):
            kind = "unordered_list"
        elif re.match(r"^\d+[.)]\s+\S", stripped):
            kind = "ordered_list"
        elif stripped.startswith(">"):
            kind = "blockquote"
        elif stripped == "":
            kind = "blank"
        row = {"type": kind, "start": cursor, "end": cursor + len(line), "text": line}
        if level:
            row["level"] = level
        rows.append(row)
        cursor += len(line)
        index += 1
    return rows


def markdown_run(text: str) -> dict:
    """Markdown：標題、表格、清單、圍欄。原文不改。"""
    blocks = _blocks(text)
    tables = [block for block in blocks if block["type"] == "table"]
    headings = [block["text"].strip() for block in blocks if block["type"] == "heading"]
    return {
        "engine": "markdown",
        "blocks": len(blocks),
        "headings": headings,
        "tables": len(tables),
        "table_rows": [block["rows"] for block in tables],
        "counts": _counts(blocks),
        "source_chars": len(text),
        "source_sha256": _sha(text),
    }


def nlp_run(text: str) -> dict:
    """NLP：正規化、分句、金融極性。原文不改。"""
    normal = unicodedata.normalize("NFKC", text)
    sentences = [part.strip() for part in re.split(r"(?<=[。！？.!?])\s*", normal) if part.strip()]
    positive = [word for word in POS if word in normal]
    negative = [word for word in NEG if word in normal or word.lower() in normal.lower()]
    if len(positive) > len(negative):
        polarity = "up"
    elif len(negative) > len(positive):
        polarity = "down"
    elif positive or negative:
        polarity = "mixed"
    else:
        polarity = "none"
    return {
        "engine": "nlp",
        "sentences": len(sentences),
        "positive": positive,
        "negative": negative,
        "polarity": polarity,
        "normalized_changed": normal != text,
        "source_chars": len(text),
        "source_sha256": _sha(text),
    }


def layout_run(text: str) -> dict:
    """Layout：閱讀順序就是區塊順序，每段有起迄。"""
    blocks = _blocks(text)
    regions = []
    for order, block in enumerate(blocks, start=1):
        if block["type"] == "blank":
            continue
        regions.append({
            "order": order,
            "type": block["type"],
            "start": block["start"],
            "end": block["end"],
            "chars": block["end"] - block["start"],
        })
    covered = sum(item["chars"] for item in regions)
    return {
        "engine": "layout",
        "regions": len(regions),
        "order": [item["type"] for item in regions],
        "covered_chars": covered,
        "inside": all(0 <= item["start"] <= item["end"] <= len(text) for item in regions),
        "source_chars": len(text),
        "source_sha256": _sha(text),
    }


def _counts(blocks: list[dict]) -> dict:
    counts: dict[str, int] = {}
    for block in blocks:
        counts[block["type"]] = counts.get(block["type"], 0) + 1
    return counts


def _chassis(text: str) -> dict:
    run = getattr(PRIOR, "run", None)
    if not callable(run):
        return {"ok": False, "why": "前版沒有 run"}
    try:
        return run(text, markdown=True)
    except Exception as exc:
        return {"ok": False, "why": f"{type(exc).__name__}: {exc}"[:200]}


def three(text: str) -> dict:
    """三個引擎一次跑。功能是這支自己算的。"""
    return {
        "engine": f"{_STEM}_{VERSION}",
        "markdown": markdown_run(text),
        "nlp": nlp_run(text),
        "layout": layout_run(text),
        "chassis": _chassis(text),
        "source_chars": len(text),
        "source_sha256": _sha(text),
    }


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + note) if note else ''}")

    md = markdown_run(SAMPLE)
    nl = nlp_run(SAMPLE)
    lay = layout_run(SAMPLE)
    all3 = three(SAMPLE)
    print(f"=== {_STEM} {VERSION} · 三引擎 ===")
    chk("① Markdown 看到標題與表格", md["headings"] == ["# 台積電"] and md["tables"] == 1 and md["table_rows"][0][1] == ["營收", "120"])
    chk("② NLP 極性是混合", "上升" in nl["positive"] and "下降" in nl["negative"] and nl["polarity"] == "mixed")
    chk("③ 全形數字會正規化", nlp_run("ＡＢＣ１２３")["normalized_changed"])
    chk("④ Layout 順序是標題、段落、表格，且座標在原文內", lay["order"][:3] == ["heading", "paragraph", "table"] and lay["inside"])
    chk("⑤ 三支一起回，原文長度不變", set(all3) >= {"markdown", "nlp", "layout"} and all3["source_chars"] == len(SAMPLE))
    chk("⑥ 底盤欄在，但不拿它冒充這三支的結果", "chassis" in all3 and all3["markdown"]["source_sha256"] == _sha(SAMPLE))
    text = Path(__file__).read_text(encoding="utf-8")
    chk("⑦ 動詞表含 --brief，橋在，頂層不載入 cv2 / torch / requests",
        '"--brief"' in text and "[VIA:ACCEL-BRIDGE" in text
        and not any(line.strip().startswith(("import cv2", "import torch", "import requests")) for line in text.splitlines()))
    print(f"  [計] {VERSION} {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 1


def _text_from(argv: list) -> str:
    if "--text" in argv:
        path = Path(argv[argv.index("--text") + 1])
        if path.stat().st_size > 32768:
            raise ValueError("FILE_SIZE_LIMIT")
        return path.read_text(encoding="utf-8-sig")
    if len(argv) >= 2 and not argv[1].startswith("-"):
        return argv[1]
    return SAMPLE


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if args[:1] in (["markdown"], ["nlp"], ["layout"], ["three"]):
        try:
            text = _text_from(args)
        except (IndexError, OSError, ValueError) as exc:
            print(json.dumps({"state": "DENY", "why": str(exc)}, ensure_ascii=False))
            return 2
        fn = {"markdown": markdown_run, "nlp": nlp_run, "layout": layout_run, "three": three}[args[0]]
        print(json.dumps(fn(text), ensure_ascii=False, indent=1))
        return 0
    return PRIOR.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
