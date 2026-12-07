#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VCGC 三引擎單一區域 v0101。各 8 個本地免費套件。v0100 不改。

跟同資料夾的 v0100 一起拿走。不連網、不代裝。
"""
from __future__ import annotations

import importlib
import importlib.metadata
import importlib.util
import re
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSION = "v0101"
ENGINE = "VCGC_ThreeEngines"


def _load_base():
    path = HERE / "VCGC_ThreeEngines_v0100.py"
    spec = importlib.util.spec_from_file_location("vcgc_three_v0100", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BASE = _load_base()
POS = ("上升", "增長", "成長", "買進", "rose", "growth")
NEG = ("下降", "下跌", "減少", "賣出", "fell", "decline")
WORDS = ("台積電", "營收", "現金流", "科目")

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
    base = BASE.markdown_run(text)
    base["needed"] = _needed(MARKDOWN8, "markdown", text)
    base["upgrade"] = VERSION
    return base


def nlp_run(text: str) -> dict:
    base = BASE.nlp_run(text)
    base["needed"] = _needed(NLP8, "nlp", text)
    base["upgrade"] = VERSION
    return base


def layout_run(text: str) -> dict:
    base = BASE.layout_run(text)
    base["needed"] = _needed(LAYOUT8, "layout", text)
    base["upgrade"] = VERSION
    return base


def three(text: str) -> dict:
    return {
        "region": ENGINE,
        "version": VERSION,
        "markdown": markdown_run(text),
        "nlp": nlp_run(text),
        "layout": layout_run(text),
        "source_chars": len(text),
        "source_sha256": BASE.three(text)["source_sha256"],
    }


def selftest() -> int:
    sample = BASE.SAMPLE
    md, nl, lay = markdown_run(sample), nlp_run(sample), layout_run(sample)
    rows = md["needed"] + nl["needed"] + lay["needed"]
    ok = (
        md["headings"] == ["# 台積電"] and md["tables"] == 1
        and nl["polarity"] == "mixed"
        and lay["inside"]
        and (len(md["needed"]), len(nl["needed"]), len(lay["needed"])) == (8, 8, 8)
        and all(row["state"] == "OK" for row in rows)
        and three(sample)["source_chars"] == len(sample)
    )
    print(("PASS " if ok else "FAIL ") + f"{ENGINE} {VERSION} {sum(r['state']=='OK' for r in rows)}/24")
    return 0 if ok else 1


def _text_from(argv):
    if "--text" in argv:
        path = Path(argv[argv.index("--text") + 1])
        if path.stat().st_size > 32768:
            raise ValueError("FILE_SIZE_LIMIT")
        return path.read_text(encoding="utf-8-sig")
    if len(argv) >= 2 and not argv[1].startswith("-"):
        return argv[1]
    return BASE.SAMPLE


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"--selftest", "selftest"}:
        return selftest()
    if os.environ.get("VIA_FROM_VCGC") != "YES":
        print(json.dumps({"region": ENGINE, "state": "DENY", "why": "only via-vcgc"}, ensure_ascii=False))
        return 2
    if args[0] not in {"markdown", "nlp", "layout", "three"}:
        print(json.dumps({"region": ENGINE, "state": "DENY", "why": "markdown | nlp | layout | three"}, ensure_ascii=False))
        return 2
    try:
        text = _text_from(args)
    except (IndexError, OSError, ValueError) as exc:
        print(json.dumps({"state": "DENY", "why": str(exc)}, ensure_ascii=False))
        return 2
    fn = {"markdown": markdown_run, "nlp": nlp_run, "layout": layout_run, "three": three}[args[0]]
    result = fn(text)
    print(json.dumps(result, ensure_ascii=False, indent=1, default=str))
    rows = result["markdown"]["needed"] + result["nlp"]["needed"] + result["layout"]["needed"] if args[0] == "three" else result["needed"]
    return 1 if any(row["state"] == "ERROR" for row in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
