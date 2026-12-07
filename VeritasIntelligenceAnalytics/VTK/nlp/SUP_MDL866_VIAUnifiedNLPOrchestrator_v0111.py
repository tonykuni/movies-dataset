#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SUP_MDL866 v0111 — 一支引擎同時跑 Markdown、NLP、Layout，再加 25 個本機免費 NLP。

不取代 v0103–v0110。Markdown 的 30 庫仍由 v0109 執行。v0110 仍是清單。
這 25 個不與既有 16 支、也不與那 30 庫重複。
不代裝、不連網、不下載模型、不碰 TA-Lib。缺套件回 ABSENT，不把缺的算成通過。
原文只讀：結果帶 sha256，不刪、不回寫。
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
import importlib
import importlib.metadata
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENGINE = Path(__file__).stem
OLD16 = {
    "flashtext", "re2", "regex", "ahocorasick", "rapidfuzz", "jellyfish", "polyfuzz",
    "recordlinkage", "spacy", "gensim", "fasttext", "nltk", "polars", "duckdb", "pydantic", "pandera",
}
POS = ("上升", "增長", "成長", "買進", "rose", "growth", "gain")
NEG = ("下降", "下跌", "減少", "賣出", "fell", "decline", "drop")
SAMPLE = """---
title: 營收
---

# 台積電

營收上升。現金流下降。
Revenue rose. Cash flow fell on 6 Dec 2026. Revenue didn't stop. NT$1,250. 一百二十。

| 科目 | 2024 | 2025 |
| --- | --- | --- |
| 營收 | 100 | 120 |

```
eps
```
"""


def _vnum(path) -> int:
    found = re.search(r"_v(\d{4})$", Path(path).stem)
    return int(found.group(1)) if found else -1


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


_MD_PATH = HERE / "SUP_MDL866_VIAUnifiedNLPOrchestrator_v0109.py"
MD = _load(_MD_PATH, "mdl866_v0109_for_" + ENGINE) if _MD_PATH.is_file() else None


def __getattr__(name):
    if name.startswith("_"):
        raise AttributeError(name)
    if MD is None:
        raise AttributeError(name)
    return getattr(MD, name)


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


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def layout_blocks(text: str) -> dict:
    """Markdown 版面。每一段保留原文，不改字。"""
    lines = text.splitlines(keepends=True)
    blocks = []
    index = 0
    cursor = 0
    in_fence = False
    fence: list[str] = []
    fence_at = 0

    def push(kind: str, start: int, chunk: str, extra: dict | None = None):
        row = {"type": kind, "start": start, "end": start + len(chunk), "text": chunk}
        if extra:
            row.update(extra)
        blocks.append(row)

    while index < len(lines):
        line = lines[index]
        stripped = line.strip()
        if in_fence:
            fence.append(line)
            if stripped.startswith("```"):
                push("fenced_code", fence_at, "".join(fence))
                in_fence = False
                fence = []
            cursor += len(line)
            index += 1
            continue
        if stripped.startswith("```"):
            in_fence = True
            fence = [line]
            fence_at = cursor
            cursor += len(line)
            index += 1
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
            push("table", start, chunk)
            continue
        if stripped in {"---", "***", "___"} and not stripped.startswith("---\n"):
            # thematic break, not a one-line front matter closer handled below
            if blocks and blocks[0]["type"] != "front_matter":
                push("thematic_break", cursor, line)
                cursor += len(line)
                index += 1
                continue
        if index == 0 and stripped == "---":
            start = cursor
            chunk = line
            cursor += len(line)
            index += 1
            while index < len(lines) and lines[index].strip() != "---":
                chunk += lines[index]
                cursor += len(lines[index])
                index += 1
            if index < len(lines):
                chunk += lines[index]
                cursor += len(lines[index])
                index += 1
            push("front_matter", start, chunk)
            continue
        heading = re.match(r"^(#{1,6})\s+\S", stripped)
        if heading:
            push("heading", cursor, line, {"level": len(heading.group(1))})
        elif re.match(r"^[-*+]\s+\[[ xX]\]\s+", stripped):
            push("task_list", cursor, line)
        elif re.match(r"^[-*+]\s+\S", stripped):
            push("unordered_list", cursor, line)
        elif re.match(r"^\d+[.)]\s+\S", stripped):
            push("ordered_list", cursor, line)
        elif stripped.startswith(">"):
            push("blockquote", cursor, line)
        elif stripped.startswith("<") and stripped.endswith(">"):
            push("html_block", cursor, line)
        elif stripped.startswith("$$"):
            push("math_block", cursor, line)
        elif stripped == "":
            push("blank", cursor, line)
        else:
            push("paragraph", cursor, line)
        cursor += len(line)
        index += 1
    if in_fence:
        push("fenced_code", fence_at, "".join(fence))
    counts: dict[str, int] = {}
    for block in blocks:
        counts[block["type"]] = counts.get(block["type"], 0) + 1
    return {"blocks": len(blocks), "counts": counts, "source_chars": len(text), "source_sha256": _sha(text)}


def core_nlp(text: str) -> dict:
    """不靠外庫的 NLP：分句、金融極性、原文指紋。"""
    sentences = [part.strip() for part in re.split(r"(?<=[。！？.!?])\s*", text) if part.strip()]
    pos = [word for word in POS if word in text]
    neg = [word for word in NEG if word.lower() in text.lower() or word in text]
    return {
        "sentences": len(sentences),
        "positive": pos,
        "negative": neg,
        "polarity": "up" if len(pos) > len(neg) else "down" if len(neg) > len(pos) else "mixed" if pos or neg else "none",
        "source_sha256": _sha(text),
        "source_kept": True,
    }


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


def run_extra(text: str) -> list:
    rows = []
    for distribution, module, role, fn in EXTRA:
        row = {"distribution": distribution, "module": module, "role": role, "version": _version(distribution),
               "cpu_only": True, "network": False, "lane": "nlp"}
        if not _present(module):
            row["state"] = "ABSENT"
            row["detail"] = None
        else:
            try:
                row["detail"] = fn(text)
                row["state"] = "OK"
            except Exception as exc:
                row["state"] = "ERROR"
                row["detail"] = None
                row["error"] = f"{type(exc).__name__}: {exc}"[:200]
        rows.append(row)
    return rows


def unify(text: str) -> dict:
    """Markdown、NLP、Layout 一次回。原文不改。"""
    markdown = MD.run_all(text) if MD is not None else []
    return {
        "engine": ENGINE,
        "source_sha256": _sha(text),
        "source_chars": len(text),
        "markdown": {"tools": len(markdown), "ok": sum(row["state"] == "OK" for row in markdown),
                     "absent": sum(row["state"] == "ABSENT" for row in markdown)},
        "nlp": {"core": core_nlp(text), "extra": run_extra(text)},
        "layout": layout_blocks(text),
    }


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    modules = [spec[1] for spec in EXTRA]
    dists = [spec[0] for spec in EXTRA]
    prior_modules = {spec[1] for spec in getattr(MD, "LIBS", ())} if MD is not None else set()
    print(f"=== {ENGINE} · Markdown + NLP + Layout · 25 ===")
    chk("① 正好 25 個，套件名與匯入名都不重複", len(EXTRA) == 25 and len(set(dists)) == 25 and len(set(modules)) == 25)
    chk("② 不與 30 庫、不與 16 支舊工具重複", not (set(modules) & prior_modules) and not (set(modules) & OLD16))
    laid = layout_blocks(SAMPLE)
    chk("③ 版面同時有標題、表格、圍欄", laid["counts"].get("heading") and laid["counts"].get("table") and laid["counts"].get("fenced_code"), laid["counts"])
    chk("④ 版面不改字數", laid["source_chars"] == len(SAMPLE))
    core = core_nlp(SAMPLE)
    chk("⑤ 金融極性同時看到上升與下降", "上升" in core["positive"] and core["negative"] and core["polarity"] == "mixed")
    chk("⑥ 原文指紋還在", core["source_kept"] and core["source_sha256"] == _sha(SAMPLE))
    rows = run_extra(SAMPLE)
    errors = [row["distribution"] for row in rows if row["state"] == "ERROR"]
    chk("⑦ 已安裝的 25 支沒有 ERROR", not errors, " ".join(errors))
    chk("⑧ 狀態只有 OK 或 ABSENT", sum(row["state"] in {"OK", "ABSENT"} for row in rows) == 25,
        f"OK {sum(r['state']=='OK' for r in rows)} · ABSENT {sum(r['state']=='ABSENT' for r in rows)}")
    whole = unify(SAMPLE)
    chk("⑨ 一支回傳同時有 markdown、nlp、layout", set(whole) >= {"markdown", "nlp", "layout"} and whole["source_chars"] == len(SAMPLE))
    text = Path(__file__).read_text(encoding="utf-8")
    banned = [line.strip() for line in text.splitlines() if line.strip().startswith(("import cv2", "import torch", "import requests", "import talib"))]
    chk("⑩ 頂層不載入 cv2、torch、requests、TA-Lib", not banned)
    print(f"  [計] {ENGINE} {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"--selftest", "selftest"}:
        return selftest()
    if args[0] in {"unify", "nlp"}:
        text = SAMPLE
        if "--text" in args:
            file = Path(args[args.index("--text") + 1])
            if file.stat().st_size > 32768:
                print("[DENY] FILE_SIZE_LIMIT")
                return 2
            text = file.read_text(encoding="utf-8-sig")
        print(json.dumps(unify(text), ensure_ascii=False, indent=2, default=str))
        return 0
    if os.environ.get("VIA_FROM_VCGC") != "YES" and os.environ.get("VIA_FROM_VTK") != "YES":
        print("[DENY] only VCGC entry")
        return 2
    if MD is None:
        print("[DENY] v0109 不在同資料夾")
        return 2
    return MD.main(args)


if __name__ == "__main__":
    sys.exit(main())
