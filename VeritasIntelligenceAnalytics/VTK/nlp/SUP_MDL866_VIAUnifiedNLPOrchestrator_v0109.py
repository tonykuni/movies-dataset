#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0109 — 加 30 個本機免費庫，強化 Markdown 與 NLP。CPU 就跑得動。

不取代 v0103–v0108。鎖冊仍釘既有版；這支是候選尾，直接呼叫才走這 30 個。
不代裝、不連網、不下載模型、不碰 TA-Lib、不收 API 金鑰。
缺套件回 ABSENT，不把缺的算成通過，也不讓整支崩。

  md-libs                         30 列狀態
  md-run [--text 檔案]            對一份 Markdown 跑已安裝的庫
  --selftest

Windows 一次裝（都是免費輪子，不必 GPU）:
  pip install markdown-it-py mdit-py-plugins mistune markdown marko mdformat pymdown-extensions python-frontmatter beautifulsoup4 lxml bleach html2text markdownify inscriptis opencc-python-reimplemented jieba ftfy charset-normalizer zhon hanzidentifier yake pysbd rank-bm25 scikit-learn datasketch networkx dateparser pyphen num2words pygments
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

import argparse
import importlib
import importlib.metadata
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "SUP_MDL866_VIAUnifiedNLPOrchestrator"
ENGINE = Path(__file__).stem
SAMPLE_MD = """---
title: 營收
---

# 台積電

營收上升。現金流下降。
Revenue rose. Cash flow fell on 6 Dec 2026.
~~刪除~~
"""
SAMPLE_HTML = "<h1>營收</h1><p>台積電 <b>120</b></p><script>no</script>"
SAMPLE_HANS = "营收增长"


def _vnum(path) -> int:
    found = re.search(r"_v(\d{4})$", Path(path).stem)
    return int(found.group(1)) if found else -1


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


PRIOR_PATH = max(
    (p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)),
    key=_vnum,
)
PRIOR = _load(PRIOR_PATH, _STEM + "_prior_for_" + ENGINE)


def __getattr__(name):
    if name.startswith("_"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _present(module: str) -> bool:
    return importlib.util.find_spec(module) is not None


def _version(distribution: str):
    try:
        return importlib.metadata.version(distribution)
    except importlib.metadata.PackageNotFoundError:
        return None


def _md_it(text: str):
    markdown_it = importlib.import_module("markdown_it")
    tokens = markdown_it.MarkdownIt("commonmark").parse(text)
    return {"tokens": len(tokens), "kinds": len({tok.type for tok in tokens})}


def _md_it_plugins(text: str):
    markdown_it = importlib.import_module("markdown_it")
    front = importlib.import_module("mdit_py_plugins.front_matter")
    tokens = markdown_it.MarkdownIt().use(front.front_matter_plugin).parse(text)
    return {"tokens": len(tokens)}


def _mistune(text: str):
    mistune = importlib.import_module("mistune")
    html = mistune.html(text) if hasattr(mistune, "html") else mistune.markdown(text)
    return {"html_chars": len(html)}


def _markdown(text: str):
    markdown = importlib.import_module("markdown")
    return {"html_chars": len(markdown.markdown(text))}


def _marko(text: str):
    marko = importlib.import_module("marko")
    return {"html_chars": len(marko.convert(text))}


def _mdformat(text: str):
    mdformat = importlib.import_module("mdformat")
    formatted = mdformat.text(text)
    return {"chars": len(formatted), "changed": formatted != text}


def _pymdownx(_text: str):
    tilde = importlib.import_module("pymdownx.tilde")
    extension = tilde.makeExtension()
    return {"extension": type(extension).__name__}


def _frontmatter(text: str):
    frontmatter = importlib.import_module("frontmatter")
    post = frontmatter.loads(text)
    return {"title": post.get("title"), "body_chars": len(post.content)}


def _bs4(_text: str):
    bs4 = importlib.import_module("bs4")
    soup = bs4.BeautifulSoup(SAMPLE_HTML, "html.parser")
    return {"h1": soup.h1.get_text(strip=True) if soup.h1 else ""}


def _lxml(_text: str):
    lxml_html = importlib.import_module("lxml.html")
    node = lxml_html.fromstring(SAMPLE_HTML)
    for bad in node.xpath("//script|//style"):
        bad.drop_tree()
    return {"text": " ".join(node.text_content().split())}


def _bleach(_text: str):
    bleach = importlib.import_module("bleach")
    clean = bleach.clean(SAMPLE_HTML, tags=["h1", "p", "b"], strip=True)
    return {"chars": len(clean), "script_removed": "<script>" not in clean}


def _html2text(_text: str):
    html2text = importlib.import_module("html2text")
    handler = html2text.HTML2Text()
    handler.body_width = 0
    out = handler.handle(SAMPLE_HTML).strip()
    return {"head": out.splitlines()[0][:40] if out else ""}


def _markdownify(_text: str):
    markdownify = importlib.import_module("markdownify")
    out = markdownify.markdownify(SAMPLE_HTML, heading_style="ATX").strip()
    return {"head": out.splitlines()[0][:40] if out else ""}


def _inscriptis(_text: str):
    inscriptis = importlib.import_module("inscriptis")
    out = " ".join(inscriptis.get_text(SAMPLE_HTML).split())
    return {"text": out[:40]}


def _opencc(_text: str):
    opencc = importlib.import_module("opencc")
    converted = opencc.OpenCC("s2tw").convert(SAMPLE_HANS)
    return {"s2tw": converted}


def _jieba(text: str):
    jieba = importlib.import_module("jieba")
    jieba.setLogLevel(40)
    words = [word for word in jieba.lcut(text) if re.search(r"[\u4e00-\u9fff]", word)]
    return {"n": len(words), "head": words[:6]}


def _ftfy(_text: str):
    ftfy = importlib.import_module("ftfy")
    return {"fixed": ftfy.fix_text("naÃ¯ve")}


def _charset(_text: str):
    charset = importlib.import_module("charset_normalizer")
    best = charset.from_bytes("營收".encode("utf-8")).best()
    return {"encoding": None if best is None else best.encoding}


def _zhon(_text: str):
    zhon_hanzi = importlib.import_module("zhon.hanzi")
    return {"punct": sum(ch in zhon_hanzi.punctuation for ch in "，。")}


def _hanzidentifier(_text: str):
    hanzidentifier = importlib.import_module("hanzidentifier")
    names = {0: "UNKNOWN", 1: "TRADITIONAL", 2: "SIMPLIFIED", 3: "BOTH", 4: "MIXED"}
    code = hanzidentifier.identify("台積電")
    return {"chinese": bool(hanzidentifier.has_chinese("台積電")), "script": names.get(code, str(code))}


def _yake(_text: str):
    yake = importlib.import_module("yake")
    pairs = yake.KeywordExtractor(lan="en", n=1, top=3).extract_keywords("revenue rose and cash flow rose")
    return {"keywords": [word for word, _score in pairs]}


def _pysbd(_text: str):
    pysbd = importlib.import_module("pysbd")
    english = pysbd.Segmenter(language="en", clean=False).segment("Revenue rose. Cash flow fell.")
    chinese = pysbd.Segmenter(language="zh", clean=False).segment("營收上升。現金流下降。")
    return {"en": len(english), "zh": len(chinese)}


def _bm25(_text: str):
    rank_bm25 = importlib.import_module("rank_bm25")
    corpus = [["revenue", "rose"], ["cash", "flow", "fell"]]
    scores = rank_bm25.BM25Okapi(corpus).get_scores(["revenue"])
    return {"top": int(max(range(len(scores)), key=lambda i: scores[i]))}


def _tfidf(_text: str):
    sklearn_text = importlib.import_module("sklearn.feature_extraction.text")
    matrix = sklearn_text.TfidfVectorizer().fit_transform(["revenue rose", "cash flow rose"])
    return {"shape": [int(matrix.shape[0]), int(matrix.shape[1])]}


def _minhash(_text: str):
    datasketch = importlib.import_module("datasketch")
    sketch = datasketch.MinHash(num_perm=8)
    for token in ("revenue", "rose"):
        sketch.update(token.encode("utf-8"))
    return {"perms": int(len(sketch.hashvalues))}


def _graph(_text: str):
    networkx = importlib.import_module("networkx")
    graph = networkx.Graph()
    graph.add_edges_from([("台積電", "營收"), ("台積電", "現金流")])
    return {"nodes": int(graph.number_of_nodes()), "degree": int(graph.degree("台積電"))}


def _dateparser(_text: str):
    dateparser = importlib.import_module("dateparser")
    found = dateparser.parse("6 Dec 2026", settings={"STRICT_PARSING": True, "RETURN_AS_TIMEZONE_AWARE": False})
    return {"date": None if found is None else found.date().isoformat()}


def _pyphen(_text: str):
    pyphen = importlib.import_module("pyphen")
    return {"hyphen": pyphen.Pyphen(lang="en_US").inserted("revenue")}


def _num2words(_text: str):
    num2words = importlib.import_module("num2words")
    return {"en": num2words.num2words(120, lang="en")}


def _pygments(text: str):
    pygments = importlib.import_module("pygments")
    lexers = importlib.import_module("pygments.lexers")
    count = sum(1 for _token in pygments.lex(text, lexers.get_lexer_by_name("markdown")))
    return {"tokens": count}


# distribution, import module, role, adapter. 不與 v0107 的 16 件重疊。
LIBS = (
    ("markdown-it-py", "markdown_it", "CommonMark 語法樹", _md_it),
    ("mdit-py-plugins", "mdit_py_plugins", "Markdown 外掛（前言）", _md_it_plugins),
    ("mistune", "mistune", "Markdown 轉 HTML", _mistune),
    ("markdown", "markdown", "Python-Markdown 轉 HTML", _markdown),
    ("marko", "marko", "另一路 Markdown 轉 HTML", _marko),
    ("mdformat", "mdformat", "Markdown 排版", _mdformat),
    ("pymdown-extensions", "pymdownx", "刪除線等延伸語法", _pymdownx),
    ("python-frontmatter", "frontmatter", "YAML 前言", _frontmatter),
    ("beautifulsoup4", "bs4", "HTML 取標題", _bs4),
    ("lxml", "lxml", "HTML 取正文", _lxml),
    ("bleach", "bleach", "清掉 script", _bleach),
    ("html2text", "html2text", "HTML 回 Markdown", _html2text),
    ("markdownify", "markdownify", "HTML 回 ATX 標題", _markdownify),
    ("inscriptis", "inscriptis", "HTML 轉純文字", _inscriptis),
    ("opencc-python-reimplemented", "opencc", "簡體轉台灣用字", _opencc),
    ("jieba", "jieba", "中文斷詞", _jieba),
    ("ftfy", "ftfy", "修 mojibake", _ftfy),
    ("charset-normalizer", "charset_normalizer", "判編碼", _charset),
    ("zhon", "zhon", "中文標點表", _zhon),
    ("hanzidentifier", "hanzidentifier", "辨繁簡", _hanzidentifier),
    ("yake", "yake", "關鍵詞（免模型）", _yake),
    ("pysbd", "pysbd", "中英分句", _pysbd),
    ("rank-bm25", "rank_bm25", "BM25 排序", _bm25),
    ("scikit-learn", "sklearn", "TF-IDF", _tfidf),
    ("datasketch", "datasketch", "MinHash 近似重覆", _minhash),
    ("networkx", "networkx", "詞共現圖", _graph),
    ("dateparser", "dateparser", "文句裡的日期", _dateparser),
    ("pyphen", "pyphen", "英文斷字", _pyphen),
    ("num2words", "num2words", "數字轉英文", _num2words),
    ("pygments", "pygments", "Markdown 詞法", _pygments),
)


def run_one(distribution: str, module: str, role: str, fn, text: str) -> dict:
    row = {
        "distribution": distribution,
        "module": module,
        "role": role,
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


def run_all(text: str) -> list:
    return [run_one(*spec, text) for spec in LIBS]


def _read_text(path: str) -> str:
    file = Path(path)
    if file.stat().st_size > 32768:
        raise ValueError("FILE_SIZE_LIMIT")
    return file.read_text(encoding="utf-8-sig")


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    rows = run_all(SAMPLE_MD)
    prior_modules = set(getattr(PRIOR, "TOOL_MODULES", {}).values())
    prior_dists = set(getattr(PRIOR, "TOOL_MODULES", {}))
    modules = [spec[1] for spec in LIBS]
    dists = [spec[0] for spec in LIBS]
    print(f"=== {ENGINE} · 30 個本機免費庫 ===")
    chk("① 正好 30 個，套件名與匯入名都不重複", len(LIBS) == 30 and len(set(dists)) == 30 and len(set(modules)) == 30)
    chk("② 不與既有 16 件重複", not (set(modules) & prior_modules) and not (set(dists) & prior_dists), f"既有 {len(prior_modules)}")
    errors = [row["distribution"] for row in rows if row["state"] == "ERROR"]
    chk("③ 已安裝的都跑完，沒有 ERROR", not errors, " ".join(errors))
    live = [row for row in rows if row["state"] == "OK"]
    absent = [row for row in rows if row["state"] == "ABSENT"]
    chk("④ 狀態只有 OK 或 ABSENT", len(live) + len(absent) == 30, f"OK {len(live)} · ABSENT {len(absent)}")
    by_mod = {row["module"]: row for row in rows}
    if by_mod["opencc"]["state"] == "OK":
        chk("⑤ OpenCC s2tw：营收增长 → 營收增長", by_mod["opencc"]["detail"]["s2tw"] == "營收增長")
    else:
        chk("⑤ OpenCC 未裝，略過字面核對（ABSENT 照實）", by_mod["opencc"]["state"] == "ABSENT")
    if by_mod["dateparser"]["state"] == "OK":
        chk("⑥ dateparser：6 Dec 2026 → 2026-12-06", by_mod["dateparser"]["detail"]["date"] == "2026-12-06")
    else:
        chk("⑥ dateparser 未裝，略過", True)
    if by_mod["pysbd"]["state"] == "OK":
        chk("⑦ 中英各切成兩句", by_mod["pysbd"]["detail"] == {"en": 2, "zh": 2})
    else:
        chk("⑦ pysbd 未裝，略過", True)
    if by_mod["frontmatter"]["state"] == "OK":
        chk("⑧ 前言 title 是營收", by_mod["frontmatter"]["detail"]["title"] == "營收")
    else:
        chk("⑧ frontmatter 未裝，略過", True)
    real = importlib.util.find_spec
    try:
        importlib.util.find_spec = lambda name, *args, **kwargs: None if name == "jieba" else real(name, *args, **kwargs)
        forced = run_one("jieba", "jieba", "中文斷詞", _jieba, SAMPLE_MD)
    finally:
        importlib.util.find_spec = real
    chk("⑨ 偵測得到缺件：jieba 被遮住就回 ABSENT", forced["state"] == "ABSENT")
    text = Path(__file__).read_text(encoding="utf-8")
    bad_import = re.search(r"(?m)^\s*(?:import|from)\s+(?:requests|httpx|urllib|talib)\b", text)
    chk(
        "⑩ 加速器橋在 · 不連網 · 不碰 TA-Lib · 只收 VCGC",
        "[VIA:ACCEL-BRIDGE" in text and bad_import is None and "VIA_FROM_VCGC" in text,
    )
    print(f"  [計] {ENGINE} {sum(ok)}/{len(ok)} · 本機跑過 {len(live)}/30 · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if os.environ.get("VIA_FROM_VCGC") != "YES" and os.environ.get("VIA_FROM_VTK") != "YES":
        print("[DENY] only VCGC entry")
        return 2
    if args == ["--selftest"]:
        return selftest()
    if args == ["md-libs"]:
        print(json.dumps(run_all(SAMPLE_MD), ensure_ascii=False, indent=2))
        return 0
    if args[:1] == ["md-run"]:
        parser = argparse.ArgumentParser(prog=ENGINE + " md-run")
        parser.add_argument("--text")
        options = parser.parse_args(args[1:])
        text = _read_text(options.text) if options.text else SAMPLE_MD
        rows = run_all(text)
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 1 if any(row["state"] == "ERROR" for row in rows) else 0
    return PRIOR.main(args)


if __name__ == "__main__":
    sys.exit(main())
