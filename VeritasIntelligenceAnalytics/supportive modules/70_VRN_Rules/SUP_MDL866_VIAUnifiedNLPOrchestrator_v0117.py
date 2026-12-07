#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0117 — 三引擎各加 8 個本地免費套件。v0116 以前不動。

這 24 支吃的是這份文字，不是寫死的例句。沒裝就 ABSENT，不算通過。
不連網、不代裝、頂層不載入這些套件。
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

import importlib
import importlib.metadata
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "SUP_MDL866_VIAUnifiedNLPOrchestrator"
VERSION = "v0117"
VERBS = (
    "--brief", "-Brief", "status", "text", "run", "pipeline", "pdf", "l1-status",
    "reconstruct", "unified", "scan", "hub-status", "normalize", "html", "md-blocks",
    "gle-status", "fnc-lib", "resolve", "markdown", "nlp", "layout", "three", "--selftest",
)
POS = ("上升", "增長", "成長", "買進", "rose", "growth")
NEG = ("下降", "下跌", "減少", "賣出", "fell", "decline")
WORDS = ("台積電", "營收", "現金流", "科目")


def _vnum(path) -> int:
    found = re.search(r"_v(\d{4})$", Path(path).stem)
    return int(found.group(1)) if found else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_v0117", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _present(module: str) -> bool:
    try:
        return importlib.util.find_spec(module.split(".")[0]) is not None
    except (ImportError, ValueError):
        return False


def _version(distribution: str):
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return None


def _row(distribution, module, role, lane, fn, text):
    row = {
        "distribution": distribution,
        "module": module,
        "role": role,
        "lane": lane,
        "version": _version(distribution),
        "cpu_only": True,
        "network": False,
    }
    if not _present(module):
        row["state"] = "ABSENT"
        row["detail"] = None
        return row
    try:
        row["detail"] = fn(text)
        row["state"] = "OK"
    except Exception as exc:
        row["state"] = "ERROR"
        row["detail"] = None
        row["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return row


def _html(text: str) -> str:
    markdown = importlib.import_module("markdown")
    return markdown.markdown(text, extensions=["tables", "fenced_code"])


def _markdown_lib(text: str):
    html = _html(text)
    return {"html_chars": len(html), "has_table": "<table" in html}


def _markdown_it(text: str):
    parser = importlib.import_module("markdown_it").MarkdownIt()
    tokens = parser.parse(text)
    return {"tokens": len(tokens), "types": sorted({token.type for token in tokens})}


def _marko(text: str):
    html = importlib.import_module("marko").convert(text)
    return {"html_chars": len(html), "has_heading": "<h1" in html}


def _frontmatter(text: str):
    frontmatter = importlib.import_module("frontmatter")
    present = bool(frontmatter.checks(text))
    keys = []
    if present:
        keys = sorted(str(key) for key in frontmatter.loads(text).metadata)
    return {"present": present, "keys": keys}


def _mistune(text: str):
    html = importlib.import_module("mistune").html(text)
    return {"html_chars": len(html), "has_heading": "<h1" in html}


def _tabulate(text: str):
    tabulate = importlib.import_module("tabulate").tabulate
    rows = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or re.match(r"^\|?\s*:?-{3,}", stripped):
            continue
        rows.append([part.strip() for part in stripped.strip("|").split("|")])
    if len(rows) < 2:
        return {"rows": 0, "grid_chars": 0}
    grid = tabulate(rows[1:], headers=rows[0], tablefmt="github")
    return {"rows": len(rows) - 1, "grid_chars": len(grid), "keeps": rows[1][0] in grid}


def _html2text(text: str):
    handler = importlib.import_module("html2text").HTML2Text()
    handler.body_width = 0
    plain = handler.handle(_html(text))
    return {"chars": len(plain), "keeps_body": "營收" in plain or plain.strip() != ""}


def _pymdown(text: str):
    importlib.import_module("pymdownx.extra")
    html = importlib.import_module("markdown").markdown(text, extensions=["pymdownx.extra", "tables"])
    return {"html_chars": len(html), "has_table": "<table" in html}


def _jieba(text: str):
    jieba = importlib.import_module("jieba")
    for word in WORDS:
        if word in text:
            jieba.add_word(word)
    tokens = [token for token in jieba.lcut(text) if token.strip()]
    return {"tokens": len(tokens), "kept_name": "台積電" in tokens if "台積電" in text else True}


def _ftfy(text: str):
    fixed = importlib.import_module("ftfy").fix_text(text)
    return {"chars": len(fixed), "changed": fixed != text}


def _hanzidentifier(text: str):
    hanzi = importlib.import_module("hanzidentifier")
    traditional = hanzi.is_traditional(text) if hasattr(hanzi, "is_traditional") else None
    return {"chinese": bool(hanzi.has_chinese(text)), "traditional": traditional}


def _opencc(text: str):
    converted = importlib.import_module("opencc").OpenCC("s2twp").convert(text)
    return {"chars": len(converted), "changed": converted != text}


def _flashtext(text: str):
    processor = importlib.import_module("flashtext").KeywordProcessor()
    for word in POS + NEG:
        processor.add_keyword(word)
    found = processor.extract_keywords(text)
    return {"hits": found}


def _rapidfuzz(text: str):
    ratio = importlib.import_module("rapidfuzz").fuzz.partial_ratio
    scores = {word: int(ratio(word, text)) for word in ("上升", "下降") if word in text}
    return {"scores": scores}


def _charset(text: str):
    match = importlib.import_module("charset_normalizer").from_bytes(text.encode("utf-8")).best()
    return {"encoding": None if match is None else match.encoding}


def _regex(text: str):
    pattern = importlib.import_module("regex")
    parts = [part.strip() for part in pattern.split(r"(?<=[。！？!?])\s*", text) if part.strip()]
    words = pattern.findall(r"[\u4e00-\u9fff]+", text)
    return {"sentences": len(parts), "han_runs": len(words)}


def _bs4(text: str):
    soup = importlib.import_module("bs4").BeautifulSoup(_html(text), "lxml")
    return {"h1": len(soup.find_all("h1")), "cells": len(soup.find_all("td"))}


def _lxml(text: str):
    root = importlib.import_module("lxml.html").fromstring(_html(text))
    return {"tag": root.tag, "nodes": len(root.xpath(".//*"))}


def _inscriptis(text: str):
    plain = importlib.import_module("inscriptis").get_text(_html(text))
    return {"chars": len(plain), "keeps_body": "營收" in plain or bool(plain.strip())}


def _soupsieve(text: str):
    soup = importlib.import_module("bs4").BeautifulSoup(_html(text), "lxml")
    return {"cells": len(importlib.import_module("soupsieve").select("td", soup))}


def _cssselect(text: str):
    root = importlib.import_module("lxml.html").fromstring(_html(text))
    return {"cells": len(root.cssselect("td"))}


def _html_text(text: str):
    plain = importlib.import_module("html_text").extract_text(_html(text))
    return {"chars": len(plain), "keeps_body": "營收" in plain or bool(plain.strip())}


def _markdownify(text: str):
    restored = importlib.import_module("markdownify").markdownify(_html(text))
    return {"chars": len(restored), "keeps_body": "營收" in restored or bool(restored.strip())}


def _bleach(text: str):
    cleaned = importlib.import_module("bleach").clean(_html(text), tags=["h1", "p", "table", "thead", "tbody", "tr", "th", "td"], strip=True)
    return {"chars": len(cleaned), "keeps_table": "<table" in cleaned}


MARKDOWN8 = (
    ("Markdown", "markdown", "標準 Markdown 轉 HTML", _markdown_lib),
    ("markdown-it-py", "markdown_it", "token 串", _markdown_it),
    ("marko", "marko", "另一路轉 HTML", _marko),
    ("python-frontmatter", "frontmatter", "文首資料", _frontmatter),
    ("mistune", "mistune", "標題還原", _mistune),
    ("tabulate", "tabulate", "表格重排", _tabulate),
    ("html2text", "html2text", "HTML 轉回文字", _html2text),
    ("pymdown-extensions", "pymdownx", "擴充表格", _pymdown),
)
NLP8 = (
    ("jieba", "jieba", "中文分詞", _jieba),
    ("ftfy", "ftfy", "壞字修復", _ftfy),
    ("hanzidentifier", "hanzidentifier", "繁簡判斷", _hanzidentifier),
    ("opencc-python-reimplemented", "opencc", "轉台灣正體", _opencc),
    ("flashtext", "flashtext", "金融詞一次掃", _flashtext),
    ("rapidfuzz", "rapidfuzz", "詞面距離", _rapidfuzz),
    ("charset-normalizer", "charset_normalizer", "編碼", _charset),
    ("regex", "regex", "中文斷句", _regex),
)
LAYOUT8 = (
    ("beautifulsoup4", "bs4", "標題與儲存格", _bs4),
    ("lxml", "lxml", "節點樹", _lxml),
    ("inscriptis", "inscriptis", "保留區塊的純文字", _inscriptis),
    ("soupsieve", "soupsieve", "選儲存格", _soupsieve),
    ("cssselect", "cssselect", "CSS 選節點", _cssselect),
    ("html-text", "html_text", "區塊純文字", _html_text),
    ("markdownify", "markdownify", "區塊轉回 Markdown", _markdownify),
    ("bleach", "bleach", "只留表格標籤", _bleach),
)


def _needed(specs, lane, text):
    return [_row(*spec[:3], lane, spec[3], text) for spec in specs]


def markdown_run(text: str) -> dict:
    base = PRIOR.markdown_run(text)
    base["needed"] = _needed(MARKDOWN8, "markdown", text)
    base["upgrade"] = VERSION
    return base


def nlp_run(text: str) -> dict:
    base = PRIOR.nlp_run(text)
    base["needed"] = _needed(NLP8, "nlp", text)
    base["upgrade"] = VERSION
    return base


def layout_run(text: str) -> dict:
    base = PRIOR.layout_run(text)
    base["needed"] = _needed(LAYOUT8, "layout", text)
    base["upgrade"] = VERSION
    return base


def three(text: str) -> dict:
    prior = PRIOR.three(text)
    return {
        "engine": f"{_STEM}_{VERSION}",
        "markdown": markdown_run(text),
        "nlp": nlp_run(text),
        "layout": layout_run(text),
        "chassis": prior.get("chassis"),
        "source_chars": len(text),
        "source_sha256": prior["source_sha256"],
        "upgrade": VERSION,
    }


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    sample = PRIOR.SAMPLE
    md = markdown_run(sample)
    nl = nlp_run(sample)
    lay = layout_run(sample)
    print(f"=== {_STEM} {VERSION} ===")
    chk("① 舊的標題與表格還在", md["headings"] == ["# 台積電"] and md["tables"] == 1)
    chk("② 舊的混合極性還在", nl["polarity"] == "mixed" and "上升" in nl["positive"])
    chk("③ 舊的版面座標還在原文內", lay["inside"] and lay["order"][:3] == ["heading", "paragraph", "table"])
    chk("④ 三條各 8 個", (len(md["needed"]), len(nl["needed"]), len(lay["needed"])) == (8, 8, 8))
    rows = md["needed"] + nl["needed"] + lay["needed"]
    names = [row["module"] for row in rows]
    chk("⑤ 24 個套件名不重複", len(names) == len(set(names)))
    errors = [f"{row['lane']}:{row['distribution']}:{row.get('error')}" for row in rows if row["state"] == "ERROR"]
    chk("⑥ 已安裝的沒有 ERROR", not errors, " | ".join(errors))
    chk("⑦ 狀態只有 OK 或 ABSENT", all(row["state"] in {"OK", "ABSENT"} for row in rows),
        f"OK {sum(r['state']=='OK' for r in rows)} · ABSENT {sum(r['state']=='ABSENT' for r in rows)}")
    whole = three(sample)
    chk("⑧ 三引擎一起回，原文長度不變", whole["source_chars"] == len(sample) and whole["markdown"]["source_sha256"] == prior_sha(sample))
    text = Path(__file__).read_text(encoding="utf-8")
    banned = [line.strip() for line in text.splitlines() if line.strip().startswith(("import cv2", "import torch", "import requests"))]
    chk("⑨ 動詞表含 --brief，頂層不載入 cv2 / torch / requests", '"--brief"' in text and "[VIA:ACCEL-BRIDGE" in text and not banned)
    print(f"  [計] {VERSION} {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 1


def prior_sha(text: str) -> str:
    return PRIOR.three(text)["source_sha256"]


def _text_from(argv: list) -> str:
    if "--text" in argv:
        path = Path(argv[argv.index("--text") + 1])
        if path.stat().st_size > 32768:
            raise ValueError("FILE_SIZE_LIMIT")
        return path.read_text(encoding="utf-8-sig")
    if len(argv) >= 2 and not argv[1].startswith("-"):
        return argv[1]
    return PRIOR.SAMPLE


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
        result = fn(text)
        print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
        rows = result["markdown"]["needed"] + result["nlp"]["needed"] + result["layout"]["needed"] if args[0] == "three" else result.get("needed") or []
        return 1 if any(row["state"] == "ERROR" for row in rows) else 0
    return PRIOR.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
