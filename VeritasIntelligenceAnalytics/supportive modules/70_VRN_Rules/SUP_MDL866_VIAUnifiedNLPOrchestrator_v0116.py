#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0116 — 三引擎升級。v0115 的結果保留，每條再跑已寫好的本機工具。

Markdown 15、NLP 25、Layout 15。缺套件回 ABSENT，不把缺的算成通過，也不連網、不代裝。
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
VERSION = "v0116"
VERBS = (
    "--brief", "-Brief", "status", "text", "run", "pipeline", "pdf", "l1-status",
    "reconstruct", "unified", "scan", "hub-status", "normalize", "html", "md-blocks",
    "gle-status", "fnc-lib", "resolve", "markdown", "nlp", "layout", "three", "--selftest",
)


def _vnum(path) -> int:
    found = re.search(r"_v(\d{4})$", Path(path).stem)
    return int(found.group(1)) if found else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_v0116", PRIOR_PATH)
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


HTML = "<html><head><title>營收</title></head><body><h1>營收</h1><p>台積電 120</p><time datetime=\"2026-12-06\">6 Dec 2026</time></body></html>"

def _langid(text: str):
    langid = importlib.import_module("langid")
    lang, score = langid.classify("Revenue rose. Cash flow fell.")
    return {"lang": lang, "score": round(float(score), 3)}


def _unidecode(text: str):
    unidecode = importlib.import_module("unidecode")
    folded = unidecode.unidecode("台積電")
    return {"folded": folded, "chars": len(folded)}


def _syntok(text: str):
    segmenter = importlib.import_module("syntok.segmenter")
    paragraphs = list(segmenter.analyze(text))
    sentences = sum(len(list(paragraph)) for paragraph in paragraphs)
    return {"paragraphs": len(paragraphs), "sentences": sentences}


def _segtok(text: str):
    segmenter = importlib.import_module("segtok.segmenter")
    sentences = segmenter.split_multi(text)
    return {"sentences": len([row for row in sentences if row.strip()])}


def _wordfreq(text: str):
    wordfreq = importlib.import_module("wordfreq")
    return {"revenue_zipf": wordfreq.zipf_frequency("revenue", "en")}


def _contractions(text: str):
    contractions = importlib.import_module("contractions")
    fixed = contractions.fix("Revenue didn't stop.")
    return {"fixed": fixed, "expanded": "did not" in fixed}


def _emoji(text: str):
    emoji = importlib.import_module("emoji")
    sample = text + " 📈"
    count = emoji.emoji_count(sample) if hasattr(emoji, "emoji_count") else len(emoji.emoji_list(sample))
    return {"count": int(count)}


def _textstat(text: str):
    textstat = importlib.import_module("textstat")
    return {"lexicon": int(textstat.lexicon_count(text, removepunct=True))}


def _sumy(text: str):
    PlaintextParser = importlib.import_module("sumy.parsers.plaintext").PlaintextParser
    LuhnSummarizer = importlib.import_module("sumy.summarizers.luhn").LuhnSummarizer

    class _Tok:
        def to_sentences(self, value):
            return [part.strip() for part in re.split(r"(?<=[.!?。])\s+", value) if part.strip()]

        def to_words(self, sentence):
            return re.findall(r"[A-Za-z0-9\u4e00-\u9fff]+", sentence)

    summary = LuhnSummarizer()(PlaintextParser.from_string(text, _Tok()).document, 1)
    return {"sentences": len(list(summary))}


def _snownlp(text: str):
    SnowNLP = importlib.import_module("snownlp").SnowNLP
    score = float(SnowNLP("营收增长").sentiments)
    return {"sentiment": round(score, 4)}


def _vader(text: str):
    analyzer = importlib.import_module("vaderSentiment.vaderSentiment").SentimentIntensityAnalyzer
    scores = analyzer().polarity_scores("Revenue rose")
    return {"compound": scores["compound"]}


def _cn2an(text: str):
    cn2an = importlib.import_module("cn2an")
    value = cn2an.cn2an("一百二十")
    return {"value": value}


def _pypinyin(text: str):
    lazy = importlib.import_module("pypinyin").lazy_pinyin
    return {"pinyin": "".join(lazy("台積電"))}


def _zhconv(text: str):
    zhconv = importlib.import_module("zhconv")
    return {"zh_tw": zhconv.convert("营收增长", "zh-tw")}


def _pangu(text: str):
    pangu = importlib.import_module("pangu")
    spaced = pangu.spacing_text("hello世界") if hasattr(pangu, "spacing_text") else pangu.space_text("hello世界")
    return {"spaced": spaced, "has_space": " " in spaced}


def _textdistance(text: str):
    textdistance = importlib.import_module("textdistance")
    return {"levenshtein": int(textdistance.levenshtein.distance("營收", "营收"))}


def _symspell(text: str):
    symspellpy = importlib.import_module("symspellpy")
    spell = symspellpy.SymSpell(max_dictionary_edit_distance=2)
    spell.create_dictionary_entry("revenue", 100)
    hits = spell.lookup("revenu", symspellpy.Verbosity.CLOSEST, max_edit_distance=1)
    return {"top": hits[0].term if hits else ""}


def _whoosh(text: str):
    fields = importlib.import_module("whoosh.fields")
    store_mod = importlib.import_module("whoosh.filedb.filestore")
    query = importlib.import_module("whoosh.query")
    storage = store_mod.RamStorage()
    index = storage.create_index(fields.Schema(body=fields.TEXT(stored=True)))
    writer = index.writer()
    writer.add_document(body=text)
    writer.commit()
    with index.searcher() as searcher:
        hits = searcher.search(query.Term("body", "revenue"))
        return {"hits": len(hits)}


def _phones(text: str):
    phonenumbers = importlib.import_module("phonenumbers")
    found = list(phonenumbers.PhoneNumberMatcher("電話 0912-345-678", "TW"))
    return {"matches": len(found)}


def _datefinder(text: str):
    datefinder = importlib.import_module("datefinder")
    found = list(datefinder.find_dates("on 6 Dec 2026", strict=True))
    return {"dates": len(found)}


def _price(text: str):
    Price = importlib.import_module("price_parser").Price
    price = Price.fromstring("NT$1,250")
    return {"amount": price.amount_float, "currency": price.currency}


def _quantulum(text: str):
    parser = importlib.import_module("quantulum3.parser")
    quants = parser.parse("120 million")
    return {"quants": len(quants)}


def _inflect(text: str):
    inflect = importlib.import_module("inflect")
    engine = inflect.engine()
    return {"plural": engine.plural("report")}


def _lexical(text: str):
    LexicalRichness = importlib.import_module("lexicalrichness").LexicalRichness
    richness = LexicalRichness("Revenue rose. Cash flow fell. Revenue rose again.")
    return {"ttr": round(float(richness.ttr), 4)}


def _rake(text: str):
    Rake = importlib.import_module("multi_rake").Rake
    phrases = Rake(min_chars=3, max_words=3, min_freq=1).apply("Revenue rose. Cash flow fell.")
    return {"phrases": len(phrases)}


EXTRA = (
    ("langid", "langid", "語種", _langid),
    ("Unidecode", "unidecode", "拉丁轉寫", _unidecode),
    ("syntok", "syntok", "段落分句", _syntok),
    ("segtok", "segtok", "規則分句", _segtok),
    ("wordfreq", "wordfreq", "詞頻 Zipf", _wordfreq),
    ("contractions", "contractions", "英文縮寫展開", _contractions),
    ("emoji", "emoji", "表情計數", _emoji),
    ("textstat", "textstat", "可讀性詞數", _textstat),
    ("sumy", "sumy", "抽取式摘要", _sumy),
    ("snownlp", "snownlp", "中文極性", _snownlp),
    ("vaderSentiment", "vaderSentiment", "英文極性", _vader),
    ("cn2an", "cn2an", "中文數字", _cn2an),
    ("pypinyin", "pypinyin", "注音拼音", _pypinyin),
    ("zhconv", "zhconv", "簡轉台灣用字", _zhconv),
    ("pangu", "pangu", "中英空格", _pangu),
    ("textdistance", "textdistance", "編輯距離", _textdistance),
    ("symspellpy", "symspellpy", "拼字候選", _symspell),
    ("Whoosh", "whoosh", "本機檢索", _whoosh),
    ("phonenumbers", "phonenumbers", "電話號碼", _phones),
    ("datefinder", "datefinder", "句中日期", _datefinder),
    ("price-parser", "price_parser", "金額", _price),
    ("quantulum3", "quantulum3", "數量單位", _quantulum),
    ("inflect", "inflect", "英文單複數", _inflect),
    ("lexicalrichness", "lexicalrichness", "詞彙豐富度", _lexical),
    ("multi-rake", "multi_rake", "關鍵詞", _rake),
)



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



def _tools(specs, lane, text):
    return [_row(*spec[:3], lane, spec[3], text) for spec in specs]


def markdown_run(text: str) -> dict:
    base = PRIOR.markdown_run(text)
    base["tools"] = _tools(MARKDOWN15, "markdown", text)
    base["upgrade"] = VERSION
    return base


def nlp_run(text: str) -> dict:
    base = PRIOR.nlp_run(text)
    base["tools"] = _tools(EXTRA, "nlp", text)
    base["upgrade"] = VERSION
    return base


def layout_run(text: str) -> dict:
    base = PRIOR.layout_run(text)
    base["tools"] = _tools(LAYOUT15, "layout", text)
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
    chk("① 升級仍保住標題與表格", md["headings"] == ["# 台積電"] and md["tables"] == 1)
    chk("② 升級仍保住混合極性", nl["polarity"] == "mixed" and "上升" in nl["positive"])
    chk("③ Layout 座標仍在原文內", lay["inside"] and lay["order"][:3] == ["heading", "paragraph", "table"])
    chk("④ 三條工具數是 15 / 25 / 15", (len(md["tools"]), len(nl["tools"]), len(lay["tools"])) == (15, 25, 15))
    rows = md["tools"] + nl["tools"] + lay["tools"]
    errors = [f"{row['lane']}:{row['distribution']}:{row.get('error')}" for row in rows if row["state"] == "ERROR"]
    chk("⑤ 已安裝的沒有 ERROR", not errors, " | ".join(errors))
    chk("⑥ 狀態只有 OK 或 ABSENT", all(row["state"] in {"OK", "ABSENT"} for row in rows),
        f"OK {sum(r['state']=='OK' for r in rows)} · ABSENT {sum(r['state']=='ABSENT' for r in rows)}")
    whole = three(sample)
    chk("⑦ 三引擎一起回，原文長度不變", whole["source_chars"] == len(sample) and whole["upgrade"] == VERSION)
    text = Path(__file__).read_text(encoding="utf-8")
    banned = [line.strip() for line in text.splitlines() if line.strip().startswith(("import cv2", "import torch", "import requests"))]
    chk("⑧ 動詞表含 --brief，頂層不載入 cv2 / torch / requests", '"--brief"' in text and not banned)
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
        if args[0] == "three":
            rows = result["markdown"]["tools"] + result["nlp"]["tools"] + result["layout"]["tools"]
        else:
            rows = result.get("tools") or []
        return 1 if any(row["state"] == "ERROR" for row in rows) else 0
    return PRIOR.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
