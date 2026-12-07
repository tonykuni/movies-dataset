#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0112 — Markdown、Layout 各加 15 個本機免費工具。

不取代 v0111。NLP 的 25 支仍由 v0111 跑。這 30 支不與舊 16、不與 30 庫、不與那 25 支重複。
不代裝、不連網、不下載模型。缺套件回 ABSENT。原文只讀。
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
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = Path(__file__).stem
HTML = "<html><head><title>營收</title></head><body><h1>營收</h1><p>台積電 120</p><time datetime=\"2026-12-06\">6 Dec 2026</time></body></html>"
OLD16 = {
    "flashtext", "re2", "regex", "ahocorasick", "rapidfuzz", "jellyfish", "polyfuzz",
    "recordlinkage", "spacy", "gensim", "fasttext", "nltk", "polars", "duckdb", "pydantic", "pandera",
}


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_PRIOR = HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0111.py"
PRIOR = _load(_PRIOR, "mdl866_v0111_for_" + ENGINE) if _PRIOR.is_file() else None


def __getattr__(name):
    if name.startswith("_") or PRIOR is None:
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
    row = {"distribution": distribution, "module": module, "role": role, "lane": lane,
           "version": _version(distribution), "cpu_only": True, "network": False}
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


def _mistletoe(text):
    mistletoe = importlib.import_module("mistletoe")
    doc = mistletoe.Document(text)
    return {"blocks": len(doc.children)}


def _markdown2(text):
    markdown2 = importlib.import_module("markdown2")
    html = markdown2.markdown(text, extras=["tables", "fenced-code-blocks"])
    return {"html_chars": len(html)}


def _commonmark(text):
    commonmark = importlib.import_module("commonmark")
    parser = commonmark.Parser()
    renderer = commonmark.HtmlRenderer()
    return {"html_chars": len(renderer.render(parser.parse(text)))}


def _cmarkgfm(text):
    cmarkgfm = importlib.import_module("cmarkgfm")
    render = getattr(cmarkgfm, "github_flavored_markdown_to_html", None) or cmarkgfm.markdown_to_html
    return {"html_chars": len(render(text))}


def _linkify(text):
    LinkifyIt = importlib.import_module("linkify_it").LinkifyIt
    found = LinkifyIt().match("see https://example.com/report") or []
    return {"links": len(found)}


def _mdurl(text):
    mdurl = importlib.import_module("mdurl")
    parsed = mdurl.parse("https://example.com/a")
    host = getattr(parsed, "hostname", None) or getattr(parsed, "host", None) or parsed.get("hostname")
    return {"host": host}


def _rich_md(text):
    Markdown = importlib.import_module("rich.markdown").Markdown
    Console = importlib.import_module("rich.console").Console
    from io import StringIO
    console = Console(file=StringIO(), record=True, width=72, force_terminal=False)
    console.print(Markdown("# 台積電\n\n營收上升。"))
    return {"lines": len([line for line in console.export_text().splitlines() if line.strip()])}


def _smartypants(text):
    smartypants = importlib.import_module("smartypants")
    source = 'He said "revenue".'
    out = smartypants.smartypants(source)
    return {"changed": out != source, "chars": len(out)}


def _typogrify(text):
    filters = importlib.import_module("typogrify.filters")
    out = filters.typogrify("Revenue rose...")
    return {"chars": len(out)}


def _latex2mathml(text):
    converter = importlib.import_module("latex2mathml.converter")
    mathml = converter.convert("x^2")
    return {"chars": len(mathml)}


def _pylatexenc(text):
    latex2text = importlib.import_module("pylatexenc.latex2text")
    plain = latex2text.LatexNodes2Text().latex_to_text(r"\textbf{revenue}")
    return {"text": plain.strip()}


def _mdformat_gfm(text):
    importlib.import_module("mdformat_gfm")
    mdformat = importlib.import_module("mdformat")
    formatted = mdformat.text("# 台積電\n\n| 科目 | 值 |\n| --- | --- |\n| 營收 | 120 |\n")
    return {"chars": len(formatted), "keeps_table": "|" in formatted}


def _mdformat_tables(text):
    importlib.import_module("mdformat_tables")
    mdformat = importlib.import_module("mdformat")
    formatted = mdformat.text("| 科目 | 值 |\n| --- | --- |\n| 營收 | 120 |\n")
    return {"chars": len(formatted), "keeps_table": "|" in formatted}


def _slugify(text):
    slugify = importlib.import_module("slugify").slugify
    return {"slug": slugify("台積電 Revenue 2026")}


def _md2gemini(text):
    md2gemini = importlib.import_module("md2gemini").md2gemini
    gemini = md2gemini("# 台積電\n\n營收上升。")
    return {"chars": len(gemini)}


MARKDOWN15 = (
    ("mistletoe", "mistletoe", "Markdown AST", _mistletoe),
    ("markdown2", "markdown2", "另一路轉 HTML", _markdown2),
    ("commonmark", "commonmark", "CommonMark HTML", _commonmark),
    ("cmarkgfm", "cmarkgfm", "GitHub 風味", _cmarkgfm),
    ("linkify-it-py", "linkify_it", "裸網址", _linkify),
    ("mdurl", "mdurl", "Markdown 網址", _mdurl),
    ("rich", "rich", "終端機排版", _rich_md),
    ("smartypants", "smartypants", "引號排版", _smartypants),
    ("typogrify", "typogrify", "英文排字", _typogrify),
    ("latex2mathml", "latex2mathml", "公式轉 MathML", _latex2mathml),
    ("pylatexenc", "pylatexenc", "公式轉純文字", _pylatexenc),
    ("mdformat-gfm", "mdformat_gfm", "GFM 排版", _mdformat_gfm),
    ("mdformat-tables", "mdformat_tables", "表格排版", _mdformat_tables),
    ("python-slugify", "slugify", "標題代號", _slugify),
    ("md2gemini", "md2gemini", "轉 Gemini 文字", _md2gemini),
)


def _wcwidth(text):
    wcwidth = importlib.import_module("wcwidth")
    return {"width": wcwidth.wcswidth("台積電")}


def _bidi(text):
    algorithm = importlib.import_module("bidi.algorithm")
    shown = algorithm.get_display("Revenue 營收")
    return {"chars": len(shown)}


def _docutils(text):
    core = importlib.import_module("docutils.core")
    parts = core.publish_parts("營收\n====\n\n台積電\n", writer_name="html5")
    body = parts.get("html_body") or parts.get("body") or ""
    return {"html_chars": len(body)}


def _readability(text):
    Document = importlib.import_module("readability").Document
    title = Document(HTML).short_title()
    return {"title": title}


def _trafilatura(text):
    trafilatura = importlib.import_module("trafilatura")
    extracted = trafilatura.extract(HTML) or ""
    return {"chars": len(extracted)}


def _justext(text):
    justext = importlib.import_module("justext")
    paragraphs = justext.justext(HTML.encode("utf-8"), justext.get_stoplist("English"))
    return {"paragraphs": len(paragraphs)}


def _boilerpy(text):
    extractors = importlib.import_module("boilerpy3.extractors")
    content = extractors.ArticleExtractor().get_content(HTML)
    return {"chars": len(content)}


def _selectolax(text):
    HTMLParser = importlib.import_module("selectolax.lexbor").LexborHTMLParser
    tree = HTMLParser(HTML)
    node = tree.css_first("h1")
    return {"h1": node.text() if node is not None else ""}


def _html5lib(text):
    html5lib = importlib.import_module("html5lib")
    document = html5lib.parse(HTML)
    tags = [element.tag.split("}")[-1] for element in document.iter() if getattr(element, "tag", None)]
    return {"has_h1": "h1" in tags}


def _parsel(text):
    Selector = importlib.import_module("parsel").Selector
    return {"h1": Selector(text=HTML).css("h1::text").get()}


def _gazpacho(text):
    Soup = importlib.import_module("gazpacho").Soup
    node = Soup(HTML).find("h1")
    return {"h1": getattr(node, "text", "")}


def _extruct(text):
    extruct = importlib.import_module("extruct")
    data = extruct.extract(HTML, base_url="https://example.com", syntaxes=["json-ld", "microdata", "opengraph"])
    return {"syntaxes": len(data)}


def _htmldate(text):
    htmldate = importlib.import_module("htmldate")
    return {"date": htmldate.find_date(HTML)}


def _pyquery(text):
    PyQuery = importlib.import_module("pyquery").PyQuery
    return {"h1": PyQuery(HTML)("h1").text()}


def _w3lib(text):
    html = importlib.import_module("w3lib.html")
    plain = html.remove_tags(HTML)
    return {"has_title": "營收" in plain}


LAYOUT15 = (
    ("wcwidth", "wcwidth", "字寬", _wcwidth),
    ("python-bidi", "bidi", "雙向文字", _bidi),
    ("docutils", "docutils", "章節樹", _docutils),
    ("readability-lxml", "readability", "主文區", _readability),
    ("trafilatura", "trafilatura", "正文區", _trafilatura),
    ("justext", "justext", "段落區", _justext),
    ("boilerpy3", "boilerpy3", "去樣板", _boilerpy),
    ("selectolax", "selectolax", "HTML 區塊", _selectolax),
    ("html5lib", "html5lib", "HTML5 樹", _html5lib),
    ("parsel", "parsel", "區塊選擇", _parsel),
    ("gazpacho", "gazpacho", "標籤區", _gazpacho),
    ("extruct", "extruct", "結構化區塊", _extruct),
    ("htmldate", "htmldate", "頁內日期", _htmldate),
    ("pyquery", "pyquery", "區塊查詢", _pyquery),
    ("w3lib", "w3lib", "去掉標籤", _w3lib),
)


def run_group(specs, lane, text):
    return [_row(*spec[:3], lane, spec[3], text) for spec in specs]


def unify(text: str) -> dict:
    base = PRIOR.unify(text) if PRIOR is not None else {"markdown": {}, "nlp": {}, "layout": {}}
    base["engine"] = ENGINE
    base["markdown_extra"] = run_group(MARKDOWN15, "markdown", text)
    base["layout_extra"] = run_group(LAYOUT15, "layout", text)
    return base


def _taken_modules():
    taken = set(OLD16)
    if PRIOR is not None:
        taken |= {spec[1] for spec in getattr(PRIOR, "EXTRA", ())}
        md = getattr(PRIOR, "MD", None)
        if md is not None:
            taken |= {spec[1] for spec in getattr(md, "LIBS", ())}
    return taken


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    md_mods = [spec[1] for spec in MARKDOWN15]
    lay_mods = [spec[1] for spec in LAYOUT15]
    taken = _taken_modules()
    sample = PRIOR.SAMPLE if PRIOR is not None else "# 台積電\n\n營收上升。\n"
    print(f"=== {ENGINE} · Markdown 15 · Layout 15 ===")
    chk("① Markdown 正好 15 個且不重複", len(MARKDOWN15) == 15 and len(set(md_mods)) == 15)
    chk("② Layout 正好 15 個且不重複", len(LAYOUT15) == 15 and len(set(lay_mods)) == 15)
    chk("③ 兩邊彼此不重複，也不撞舊工具", not (set(md_mods) & set(lay_mods)) and not ((set(md_mods) | set(lay_mods)) & taken))
    rows = run_group(MARKDOWN15, "markdown", sample) + run_group(LAYOUT15, "layout", sample)
    errors = [f"{row['lane']}:{row['distribution']}:{row.get('error')}" for row in rows if row["state"] == "ERROR"]
    chk("④ 已安裝的沒有 ERROR", not errors, " | ".join(errors))
    chk("⑤ 狀態只有 OK 或 ABSENT", all(row["state"] in {"OK", "ABSENT"} for row in rows),
        f"OK {sum(r['state']=='OK' for r in rows)} · ABSENT {sum(r['state']=='ABSENT' for r in rows)}")
    whole = unify(sample)
    chk("⑥ 一支同時有 markdown、nlp、layout 與兩邊新增", {"markdown", "nlp", "layout", "markdown_extra", "layout_extra"} <= set(whole))
    chk("⑦ 原文長度沒被改寫", whole.get("source_chars") == len(sample))
    text = Path(__file__).read_text(encoding="utf-8")
    banned = [line.strip() for line in text.splitlines() if line.strip().startswith(("import cv2", "import torch", "import requests"))]
    chk("⑧ 頂層不載入 cv2、torch、requests", not banned)
    print(f"  [計] {ENGINE} {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"--selftest", "selftest"}:
        return selftest()
    if args[0] in {"unify", "nlp"}:
        text = PRIOR.SAMPLE if PRIOR is not None else ""
        if "--text" in args:
            file = Path(args[args.index("--text") + 1])
            if file.stat().st_size > 32768:
                print("[DENY] FILE_SIZE_LIMIT")
                return 2
            text = file.read_text(encoding="utf-8-sig")
        result = unify(text)
        brief = {
            "engine": result["engine"],
            "source_chars": result.get("source_chars"),
            "markdown_extra": [(row["distribution"], row["state"]) for row in result["markdown_extra"]],
            "layout_extra": [(row["distribution"], row["state"]) for row in result["layout_extra"]],
        }
        print(json.dumps(brief if "--brief" in args else result, ensure_ascii=False, indent=2, default=str))
        return 0
    if os.environ.get("VIA_FROM_VCGC") != "YES" and os.environ.get("VIA_FROM_VTK") != "YES":
        print("[DENY] only VCGC entry")
        return 2
    if PRIOR is None:
        print("[DENY] v0111 不在同資料夾")
        return 2
    return PRIOR.main(args)


if __name__ == "__main__":
    sys.exit(main())
