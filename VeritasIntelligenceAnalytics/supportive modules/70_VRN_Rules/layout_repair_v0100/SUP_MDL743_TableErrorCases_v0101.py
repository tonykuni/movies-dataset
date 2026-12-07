#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""表格 25 種常見擷取錯誤。每種至少兩個修法。不改舊的 LayoutTables。

v0101(PR 899 Codex P2 兩項;v0100 一字不動):
- 數字列少一欄:先記每列原本的長度,再補空格;shift_right 照原長度往右推(只推第一格有值的列;第一格本來就是空標籤的不推)。
- 尾端負號選 keep_text:把原文放回去,不再變成負數。

預設：左上角空的填 ITEM。數字去掉空格後轉成數。文字 TRIM。
原文留在 raw，不刪來源資料，只在修復結果裡搬家。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0100] SuperAccel 加速器橋(批102 全樹導入令;graceful 零行為變更) =====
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
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import copy
import json
import re
import unicodedata

VERSION = "v0101"
ENGINE = "SUP_MDL743_TableErrorCases"
ITEM = "ITEM"
PLACEHOLDERS = {"-", "—", "–", "－", "--", "N/A", "NA", "n.a.", "不適用", "…", "..."}
UNIT_WORDS = ("新台幣", "新臺幣", "仟元", "千元", "百萬", "單位", "％", "%")


def trim_text(value) -> str:
    """文字 TRIM：全形轉半形、去零寬、中文中間不留空、頭尾去掉。"""
    if value is None:
        return ""
    text = unicodedata.normalize("NFKC", str(value))
    text = text.replace("\u00a0", " ").replace("\u3000", " ")
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    return text.strip()


def _raw(value) -> str:
    return "" if value is None else str(value)


def _blank(value) -> bool:
    return trim_text(value) == ""


def _width(rows) -> int:
    return max((len(row) for row in rows), default=0)


def _pad(rows):
    width = _width(rows)
    return [[_raw(cell) for cell in row] + [""] * (width - len(row)) for row in rows], width


def _compact_number_text(value) -> str:
    return re.sub(r"\s+", "", trim_text(value))


def read_number(value):
    """數字化。不是數字就回 None。空格先拿掉。"""
    compact = _compact_number_text(value)
    if not compact or compact in PLACEHOLDERS:
        return None
    trailing = re.fullmatch(r"(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?-$", compact)
    if trailing:
        number = float(trailing.group(1).replace(",", "") + (trailing.group(2) or ""))
        whole = int(number) if number.is_integer() else number
        return {"number": -whole, "unit": "", "footnote": "", "currency": ""}
    footnote = ""
    match = re.fullmatch(r"([\(（])?([+\-−])?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?([\)）])?([%％])?([*＊※])?$", compact)
    if match is None:
        ocr = compact
        if re.fullmatch(r"[0-9lLoO,.\-+()（）%％*＊※]+", ocr) and re.search(r"[lLoO]", ocr):
            ocr = ocr.replace("l", "1").replace("L", "1").replace("o", "0").replace("O", "0")
            match = re.fullmatch(r"([\(（])?([+\-−])?(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?([\)）])?([%％])?([*＊※])?$", ocr)
            if match is None:
                return None
        else:
            currency = re.fullmatch(r"(?:NT\$|US\$|HK\$|RMB|USD|TWD|\$|＄|¥|￥)?(\(?[+\-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?\)?[%％]?[*＊※]?)", compact)
            if currency is None:
                return None
            kind = read_number(currency.group(1))
            if kind is None:
                return None
            kind["currency"] = re.match(r"(NT\$|US\$|HK\$|RMB|USD|TWD|\$|＄|¥|￥)", compact).group(1)
            return kind
    sign = -1 if match.group(1) or match.group(2) in {"-", "−"} or match.group(5) else 1
    if match.group(2) == "+":
        sign = 1
    digits = (match.group(3) or "").replace(",", "") + (match.group(4) or "")
    if not digits:
        return None
    number = float(digits) * sign
    if match.group(7):
        footnote = match.group(7)
    unit = "%" if match.group(6) else ""
    whole = int(number) if number.is_integer() else number
    return {"number": whole, "unit": unit, "footnote": footnote, "currency": ""}


def _is_caption(row) -> bool:
    text = trim_text(" ".join(_raw(cell) for cell in row))
    return bool(re.match(r"^表\s*\d+\s*[:：]", text))


def _is_source(row) -> bool:
    text = trim_text(" ".join(_raw(cell) for cell in row))
    return text.startswith("資料來源") or text.startswith("來源：") or text.startswith("來源:")


def _is_unit_row(row) -> bool:
    cells = [trim_text(cell) for cell in row if not _blank(cell)]
    if not cells:
        return False
    return all(any(word in cell for word in UNIT_WORDS) for cell in cells)


def _numbers_only_row(row) -> bool:
    seen = False
    for cell in row:
        if _blank(cell):
            continue
        seen = True
        if read_number(cell) is None:
            return False
    return seen


def identify(rows) -> list:
    """只辨識，不改表格。"""
    grid, width = _pad(rows)
    found = []

    def hit(case_id, evidence):
        found.append({"id": case_id, "evidence": evidence})

    if grid and _blank(grid[0][0]):
        hit("TL_EMPTY", "左上角是空的")
    if any(len(row) != width for row in rows):
        hit("RAGGED", "列長不一")
    if any(all(_blank(cell) for cell in row) for row in grid):
        hit("BLANK_ROW", "有整列空白")
    if width and any(all(_blank(grid[r][c]) for r in range(len(grid))) for c in range(width)):
        hit("BLANK_COL", "有整欄空白")
    if any(re.search(r"\d\s+\d", _raw(cell)) for row in grid for cell in row):
        hit("INNER_SPACE_NUMBER", "數字中間有空格")
    if any(re.search(r"[０-９，％]", _raw(cell)) for row in grid for cell in row):
        hit("FULLWIDTH_NUMBER", "全形數字")
    if any(re.search(r"\d,\d{3}", trim_text(cell)) for row in grid for cell in row):
        hit("THOUSANDS", "千分位逗號")
    if any(re.search(r"[\(（]\s*[\d,]+\s*[\)）]", _raw(cell)) for row in grid for cell in row):
        hit("PAREN_NEGATIVE", "括號負數")
    if any(re.search(r"\d\s*[-−－]$", trim_text(cell)) for row in grid for cell in row):
        hit("TRAIL_MINUS", "數字尾端負號")
    if any(re.search(r"\d\s*[%％]", _raw(cell)) for row in grid for cell in row):
        hit("PERCENT", "百分號")
    if any(re.search(r"NT\$|US\$|HK\$|＄|¥|￥", _raw(cell)) for row in grid for cell in row):
        hit("CURRENCY", "幣別符號")
    if any(trim_text(cell) in PLACEHOLDERS for row in grid for cell in row):
        hit("PLACEHOLDER", "破折號或缺值記號")
    if any(re.fullmatch(r"[0-9lLoO,.\s\-+()（）%％]+", _raw(cell).strip()) and re.search(r"[lLoO]", _raw(cell)) for row in grid for cell in row if _raw(cell).strip()):
        hit("OCR_DIGIT", "數字裡混進 l 或 O")
    if any(re.search(r"\d\s*[*＊※]", _raw(cell)) for row in grid for cell in row):
        hit("FOOTNOTE_MARK", "數字後面有註記")
    if any(_raw(cell) != "" and _blank(cell) for row in grid for cell in row):
        hit("WHITE_ONLY", "看起來有字，TRIM 後是空的")
    if any("\n" in _raw(cell) or "\r" in _raw(cell) for row in grid for cell in row):
        hit("BREAK_IN_CELL", "儲存格裡有換行")
    if any(re.search(r"[\u4e00-\u9fff]\s+[\u4e00-\u9fff]", _raw(cell)) for row in grid for cell in row):
        hit("CJK_GAP", "中文之間有空格")
    if any(_is_caption(row) for row in grid):
        hit("CAPTION_ROW", "表號與說明被放進表格")
    if any(_is_source(row) for row in grid):
        hit("SOURCE_ROW", "資料來源被放進表格")
    if len(grid) > 2:
        head = [trim_text(cell) for cell in grid[0]]
        if any(r > 1 and [trim_text(cell) for cell in grid[r]] == head for r in range(2, len(grid))):
            hit("REPEAT_HEADER", "表中又出現一次表頭")
    if len(grid) > 1 and _is_unit_row(grid[1]):
        hit("UNIT_HEADER", "第二列是單位，不是資料")
    for index in range(len(grid) - 1):
        left = grid[index]
        right = grid[index + 1]
        if trim_text(left[0]) and all(_blank(cell) for cell in left[1:]) and _blank(right[0]) and any(read_number(cell) for cell in right[1:]):
            hit("WRAPPED_LABEL", "科目標題折到下一列")
            break
    seen = set()
    for index, row in enumerate(grid[1:], start=1):
        key = tuple(trim_text(cell) for cell in row)
        if key in seen and any(key):
            hit("DUP_ROW", f"第 {index + 1} 列和上面重複")
            break
        seen.add(key)
    if any(len(row) < width and _numbers_only_row(row) for row in rows):
        hit("SHIFTED_VALUES", "數字列少一欄")
    if any(re.search(r"[\u4e00-\u9fff]\d", re.sub(r"\s+", "", trim_text(cell))) for row in grid for cell in row):
        hit("STUCK_NUMBER", "文字和數字黏在一起")
    return found


def _fill(grid, text):
    if grid and _blank(grid[0][0]):
        grid[0][0] = text
    return grid


def _drop_rows(grid, pred, ctx, bucket):
    kept = []
    for row in grid:
        if pred(row):
            ctx[bucket].append([trim_text(cell) for cell in row])
        else:
            kept.append(row)
    return kept or grid


def _canonicalize(grid, ctx, choices):
    percent_mode = choices.get("PERCENT", "number_keep_unit")
    placeholder_mode = choices.get("PLACEHOLDER", "to_none")
    ocr_mode = choices.get("OCR_DIGIT", "fix_ocr")
    out = []
    for row in grid:
        new_row = []
        marks = []
        for cell in row:
            text = cell if ocr_mode == "fix_ocr" else _raw(cell)
            parsed = read_number(text)
            if parsed is None:
                shown = trim_text(cell)
                if shown in PLACEHOLDERS:
                    new_row.append(0 if placeholder_mode == "to_zero" else None)
                    marks.append("")
                else:
                    new_row.append(shown)
                    marks.append("")
                continue
            number = parsed["number"]
            if parsed["unit"] == "%" and percent_mode == "divide_100":
                number = number / 100
                parsed["unit"] = ""
            new_row.append(number)
            mark = " ".join(part for part in (parsed["currency"], parsed["unit"], parsed["footnote"]) if part)
            marks.append(mark)
        out.append(new_row)
        ctx["marks"].append(marks)
    return out


def repair(rows, choices=None):
    """辨識 25 種，套用指定修法。没指定的用預設。"""
    choices = dict(choices or {})
    detected = identify(rows)
    detected_ids = {item["id"] for item in detected}
    grid, _width = _pad(rows)
    # 補空格前每列原本有幾格(用列物件的 id 對回;數字列少一欄要靠它往右推)。
    orig_len = {id(row): len(src) for row, src in zip(grid, rows)}
    ctx = {"caption": [], "sources": [], "dropped_rows": [], "dropped_cols": [], "marks": [], "applied": []}

    def use(case_id, default):
        if case_id not in detected_ids and case_id != "TL_EMPTY":
            return None
        if case_id == "TL_EMPTY" and case_id not in detected_ids:
            return None
        choice = choices.get(case_id, default)
        ctx["applied"].append({"id": case_id, "solution": choice})
        return choice

    # 結構先處理，數值最後才轉。
    choice = use("CAPTION_ROW", "lift_caption")
    if choice == "lift_caption":
        grid = _drop_rows(grid, _is_caption, ctx, "caption")
    choice = use("SOURCE_ROW", "lift_source")
    if choice == "lift_source":
        grid = _drop_rows(grid, _is_source, ctx, "sources")
    choice = use("BLANK_ROW", "drop_row")
    if choice == "drop_row":
        grid = _drop_rows(grid, lambda row: all(_blank(cell) for cell in row), ctx, "dropped_rows")
    choice = use("REPEAT_HEADER", "drop_repeat")
    if choice == "drop_repeat" and grid:
        head = [trim_text(cell) for cell in grid[0]]
        kept = [grid[0]]
        for row in grid[1:]:
            if [trim_text(cell) for cell in row] == head:
                ctx["dropped_rows"].append([trim_text(cell) for cell in row])
            else:
                kept.append(row)
        grid = kept
    choice = use("DUP_ROW", "drop_dup")
    if choice == "drop_dup" and grid:
        kept = [grid[0]]
        seen = set()
        for row in grid[1:]:
            key = tuple(trim_text(cell) for cell in row)
            if key in seen:
                ctx["dropped_rows"].append(list(key))
            else:
                seen.add(key)
                kept.append(row)
        grid = kept
    choice = use("WRAPPED_LABEL", "join_label_down")
    if choice == "join_label_down":
        joined = []
        index = 0
        while index < len(grid):
            row = grid[index]
            nxt = grid[index + 1] if index + 1 < len(grid) else None
            if nxt and trim_text(row[0]) and all(_blank(cell) for cell in row[1:]) and _blank(nxt[0]) and any(read_number(cell) for cell in nxt[1:]):
                old_len = orig_len.get(id(nxt), len(nxt))
                nxt = list(nxt)
                orig_len[id(nxt)] = old_len
                nxt[0] = trim_text(row[0])
                joined.append(nxt)
                index += 2
            else:
                joined.append(row)
                index += 1
        grid = joined
    choice = use("SHIFTED_VALUES", "shift_right")
    if choice == "shift_right" and grid:
        width = max(len(row) for row in grid)
        fixed = []
        for row in grid:
            size = orig_len.get(id(row), len(row))
            # 只推「科目欄被數字佔走」的列:第一格本來就有、而且是空的 → 標籤位還在,不推(PR 900 Codex P2)。
            if size < width and size and not _blank(row[0]) and _numbers_only_row(row[:size]):
                fixed.append([""] * (width - size) + row[:size])
            else:
                fixed.append(row)
        grid = fixed
    choice = use("BLANK_COL", "drop_col")
    if choice == "drop_col" and grid:
        width = max(len(row) for row in grid)
        drop = [c for c in range(width) if all(_blank(grid[r][c]) for r in range(len(grid)))]
        # 不要把整張表刪光。至少留一欄。
        if drop and len(drop) < width:
            ctx["dropped_cols"] = drop
            grid = [[cell for c, cell in enumerate(row) if c not in drop] for row in grid]
    choice = use("UNIT_HEADER", "fold_into_header")
    if choice == "fold_into_header" and len(grid) > 1 and _is_unit_row(grid[1]):
        unit = " ".join(trim_text(cell) for cell in grid[1] if not _blank(cell))
        ctx["unit"] = unit
        grid = [grid[0]] + grid[2:]
    choice = use("STUCK_NUMBER", "split_stuck")
    if choice == "split_stuck":
        for row in grid:
            for index, cell in enumerate(row):
                match = re.fullmatch(r"([\u4e00-\u9fff]+)(\d[\d,]*)$", re.sub(r"\s+", "", trim_text(cell)))
                if match and index + 1 < len(row) and _blank(row[index + 1]):
                    row[index] = match.group(1)
                    row[index + 1] = match.group(2)
                elif match and index == 0 and all(_blank(other) for other in row[1:]):
                    row[index] = match.group(1)
                    if len(row) == 1:
                        row.append(match.group(2))
                    else:
                        row[1] = match.group(2)

    # 這些修法的差異在最後數字化那一步，這裡先記下來。
    for case_id, default in (
        ("INNER_SPACE_NUMBER", "strip_and_parse"),
        ("FULLWIDTH_NUMBER", "nfkc_parse"),
        ("THOUSANDS", "drop_commas"),
        ("PAREN_NEGATIVE", "to_negative"),
        ("TRAIL_MINUS", "to_negative"),
        ("PERCENT", "number_keep_unit"),
        ("CURRENCY", "strip_symbol"),
        ("PLACEHOLDER", "to_none"),
        ("OCR_DIGIT", "fix_ocr"),
        ("FOOTNOTE_MARK", "strip_mark"),
        ("WHITE_ONLY", "to_empty"),
        ("BREAK_IN_CELL", "join_lines"),
        ("CJK_GAP", "close_gap"),
        ("RAGGED", "pad_right"),
    ):
        use(case_id, default)

    if choices.get("INNER_SPACE_NUMBER") == "keep_text":
        pass
    grid, _width = _pad(grid)
    choice = use("TL_EMPTY", "fill_item")
    if choice == "fill_item":
        _fill(grid, ITEM)
    elif choice == "fill_subject":
        _fill(grid, "科目")
    elif choice == "fill_project":
        _fill(grid, "項目")
    # keep_empty 什麼都不填。

    # keep_text 的案子：該類儲存格不要數字化。
    keep_text_kinds = set()
    for case_id, token in (
        ("INNER_SPACE_NUMBER", "space"),
        ("FULLWIDTH_NUMBER", "fullwidth"),
        ("THOUSANDS", "comma"),
        ("PAREN_NEGATIVE", "paren"),
        ("TRAIL_MINUS", "trail"),
        ("CURRENCY", "currency"),
        ("OCR_DIGIT", "ocr"),
        ("PERCENT", "percent"),
    ):
        if choices.get(case_id) == "keep_text":
            keep_text_kinds.add(token)

    repaired = _canonicalize(grid, ctx, choices)
    if keep_text_kinds:
        source, _width = _pad(grid)
        for r, row in enumerate(source):
            for c, cell in enumerate(row):
                raw = _raw(cell)
                if "space" in keep_text_kinds and re.search(r"\d\s+\d", raw):
                    repaired[r][c] = trim_text(raw)
                if "fullwidth" in keep_text_kinds and re.search(r"[０-９]", raw):
                    repaired[r][c] = trim_text(raw)
                if "comma" in keep_text_kinds and re.search(r"\d,\d{3}", trim_text(raw)):
                    repaired[r][c] = trim_text(raw)
                if "paren" in keep_text_kinds and re.search(r"[\(（]\s*[\d,]", raw):
                    repaired[r][c] = trim_text(raw)
                if "trail" in keep_text_kinds and re.search(r"\d-$", _compact_number_text(raw)):
                    repaired[r][c] = trim_text(raw)
                if "currency" in keep_text_kinds and re.search(r"NT\$|＄|¥", raw):
                    repaired[r][c] = trim_text(raw)
                if "ocr" in keep_text_kinds and re.search(r"[lLoO]", raw):
                    repaired[r][c] = trim_text(raw)
    catalog = []
    detected_map = {item["id"]: item["evidence"] for item in detected}
    for case in CASES:
        catalog.append({
            "id": case["id"],
            "name": case["name"],
            "hit": case["id"] in detected_map,
            "evidence": detected_map.get(case["id"], ""),
            "default": case["default"],
            "solutions": list(case["solutions"]),
            "applied": next((item["solution"] for item in ctx["applied"] if item["id"] == case["id"]), ""),
        })
    return {
        "engine": ENGINE,
        "version": VERSION,
        "raw": copy.deepcopy(rows),
        "grid": repaired,
        "marks": ctx["marks"],
        "caption": ctx["caption"],
        "sources": ctx["sources"],
        "dropped_rows": ctx["dropped_rows"],
        "dropped_cols": ctx["dropped_cols"],
        "unit": ctx.get("unit", ""),
        "cases": catalog,
        "hit_count": sum(item["hit"] for item in catalog),
    }


CASES = (
    {"id": "TL_EMPTY", "name": "左上角空", "default": "fill_item", "solutions": ("fill_item", "fill_subject", "fill_project", "keep_empty")},
    {"id": "RAGGED", "name": "列長不一", "default": "pad_right", "solutions": ("pad_right", "drop_short")},
    {"id": "BLANK_ROW", "name": "整列空白", "default": "drop_row", "solutions": ("drop_row", "keep_row")},
    {"id": "BLANK_COL", "name": "整欄空白", "default": "drop_col", "solutions": ("drop_col", "keep_col")},
    {"id": "INNER_SPACE_NUMBER", "name": "數字中間有空格", "default": "strip_and_parse", "solutions": ("strip_and_parse", "keep_text")},
    {"id": "FULLWIDTH_NUMBER", "name": "全形數字", "default": "nfkc_parse", "solutions": ("nfkc_parse", "keep_text")},
    {"id": "THOUSANDS", "name": "千分位", "default": "drop_commas", "solutions": ("drop_commas", "keep_text")},
    {"id": "PAREN_NEGATIVE", "name": "括號負數", "default": "to_negative", "solutions": ("to_negative", "keep_text")},
    {"id": "TRAIL_MINUS", "name": "尾端負號", "default": "to_negative", "solutions": ("to_negative", "keep_text")},
    {"id": "PERCENT", "name": "百分號", "default": "number_keep_unit", "solutions": ("number_keep_unit", "divide_100")},
    {"id": "CURRENCY", "name": "幣別符號", "default": "strip_symbol", "solutions": ("strip_symbol", "keep_text")},
    {"id": "PLACEHOLDER", "name": "缺值記號", "default": "to_none", "solutions": ("to_none", "to_zero")},
    {"id": "OCR_DIGIT", "name": "數字誤認字", "default": "fix_ocr", "solutions": ("fix_ocr", "keep_text")},
    {"id": "FOOTNOTE_MARK", "name": "數字後註記", "default": "strip_mark", "solutions": ("strip_mark", "keep_text")},
    {"id": "WHITE_ONLY", "name": "只有空白", "default": "to_empty", "solutions": ("to_empty", "keep_raw")},
    {"id": "BREAK_IN_CELL", "name": "格內換行", "default": "join_lines", "solutions": ("join_lines", "keep_break")},
    {"id": "CJK_GAP", "name": "中文中間空格", "default": "close_gap", "solutions": ("close_gap", "keep_gap")},
    {"id": "CAPTION_ROW", "name": "表號說明列", "default": "lift_caption", "solutions": ("lift_caption", "keep_row")},
    {"id": "SOURCE_ROW", "name": "表下資料來源", "default": "lift_source", "solutions": ("lift_source", "keep_row")},
    {"id": "REPEAT_HEADER", "name": "重複表頭", "default": "drop_repeat", "solutions": ("drop_repeat", "keep_repeat")},
    {"id": "UNIT_HEADER", "name": "單位列", "default": "fold_into_header", "solutions": ("fold_into_header", "keep_row")},
    {"id": "WRAPPED_LABEL", "name": "科目折行", "default": "join_label_down", "solutions": ("join_label_down", "keep_rows")},
    {"id": "DUP_ROW", "name": "完全重複列", "default": "drop_dup", "solutions": ("drop_dup", "keep_dup")},
    {"id": "SHIFTED_VALUES", "name": "數字列少一欄", "default": "shift_right", "solutions": ("shift_right", "pad_only")},
    {"id": "STUCK_NUMBER", "name": "文字黏數字", "default": "split_stuck", "solutions": ("split_stuck", "keep_cell")},
)


def _fixtures():
    return {
        "TL_EMPTY": [["", "2024"], ["營收", "1"]],
        "RAGGED": [["科目", "2024", "2025"], ["營收", "1"]],
        "BLANK_ROW": [["科目", "2024"], ["", ""], ["營收", "1"]],
        "BLANK_COL": [["科目", "", "2024"], ["營收", "", "1"]],
        "INNER_SPACE_NUMBER": [["科目", "2024"], ["營收", "1 250"]],
        "FULLWIDTH_NUMBER": [["科目", "2024"], ["營收", "１，２５０"]],
        "THOUSANDS": [["科目", "2024"], ["營收", "1,250"]],
        "PAREN_NEGATIVE": [["科目", "2024"], ["營收", "(120)"]],
        "TRAIL_MINUS": [["科目", "2024"], ["營收", "120-"]],
        "PERCENT": [["科目", "2024"], ["毛利率", "12 %"]],
        "CURRENCY": [["科目", "2024"], ["營收", "NT$80"]],
        "PLACEHOLDER": [["科目", "2024"], ["營收", "—"]],
        "OCR_DIGIT": [["科目", "2024"], ["營收", "l20"]],
        "FOOTNOTE_MARK": [["科目", "2024"], ["營收", "120*"]],
        "WHITE_ONLY": [["科目", "2024"], ["營收", " \u3000"]],
        "BREAK_IN_CELL": [["科目", "2024"], ["現金\n流量", "1"]],
        "CJK_GAP": [["科目", "2024"], ["營 收", "1"]],
        "CAPTION_ROW": [["表1：損益說明", ""], ["科目", "2024"], ["營收", "1"]],
        "SOURCE_ROW": [["科目", "2024"], ["營收", "1"], ["資料來源：公開資訊觀測站", ""]],
        "REPEAT_HEADER": [["科目", "2024"], ["營收", "1"], ["科目", "2024"]],
        "UNIT_HEADER": [["科目", "2024"], ["新台幣仟元", "%"], ["營收", "1"]],
        "WRAPPED_LABEL": [["科目", "2024"], ["流動資產", ""], ["", "100"]],
        "DUP_ROW": [["科目", "2024"], ["營收", "1"], ["營收", "1"]],
        "SHIFTED_VALUES": [["科目", "2024", "2025"], ["1", "2"]],
        "STUCK_NUMBER": [["科目", "2024"], ["合計1,250", ""]],
    }


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + note) if note else ''}")

    print(f"=== {ENGINE} {VERSION} ===")
    chk("① 正好 25 種，每種至少兩個修法", len(CASES) == 25 and all(len(case["solutions"]) >= 2 for case in CASES))
    ids = [case["id"] for case in CASES]
    chk("② 編號不重複", len(ids) == len(set(ids)))
    fixtures = _fixtures()
    missed = []
    for case in CASES:
        found = {item["id"] for item in identify(fixtures[case["id"]])}
        if case["id"] not in found:
            missed.append(case["id"])
    chk("③ 25 個樣例都認得出自己", not missed, ",".join(missed))
    sample = [
        ["", " 2024 ", "2025"],
        ["營 收", "1 250", "（１２０）"],
        ["現金\n流量", "NT$ 80", "12 %"],
        ["尾號", "120-", "l20"],
        ["合計1,250", "", "—"],
    ]
    result = repair(sample)
    grid = result["grid"]
    chk("④ 左上角補 ITEM", grid[0][0] == ITEM)
    chk("⑤ 數字沒有空格，1 250 變成 1250", grid[1][1] == 1250 and grid[1][2] == -120)
    chk("⑥ 文字 TRIM，營 收變成營收，換行接上", grid[1][0] == "營收" and grid[2][0] == "現金流量")
    chk("⑦ 幣別、百分號、OCR、尾端負號、缺值都處理", grid[2][1] == 80 and grid[2][2] == 12 and grid[3][1] == -120 and grid[3][2] == 120 and grid[4][2] is None)
    kept = repair(sample, {"TL_EMPTY": "fill_subject", "PLACEHOLDER": "to_zero"})
    chk("⑧ 另一個修法真的會換結果", kept["grid"][0][0] == "科目" and kept["grid"][4][2] == 0)
    percent = repair([["科目", "比率"], ["毛利率", "12 %"]], {"PERCENT": "divide_100"})
    chk("⑨ 百分號可以改成比值", percent["grid"][1][1] == 0.12)
    trail = repair([["item", "value"], ["a", "10-"], ["b", "２０－"]], {"TRAIL_MINUS": "keep_text"})
    chk("⑩ 尾端負號選 keep_text 留原文", trail["grid"][1][1] == "10-" and trail["grid"][2][1] == "20-", str(trail["grid"][1:]))
    trail_default = repair([["item", "value"], ["a", "10-"]])
    chk("⑪ 尾端負號預設仍轉負數", trail_default["grid"][1][1] == -10)
    shifted = repair([["item", "2025", "2026"], ["10", "20"]])
    chk("⑫ 數字列少一欄往右推", shifted["grid"][1] == ["", 10, 20], str(shifted["grid"][1]))
    pad_only = repair([["item", "2025", "2026"], ["10", "20"]], {"SHIFTED_VALUES": "pad_only"})
    chk("⑬ pad_only 只補右邊", pad_only["grid"][1] == [10, 20, ""], str(pad_only["grid"][1]))
    full = repair([["item", "2025", "2026"], ["營收", "10", "20"], ["30", "40", ""]])
    chk("⑭ 原本就滿寬的列不推", full["grid"][2] == [30, 40, ""], str(full["grid"][2]))
    blank_label = repair([["item", "2025", "2026"], ["Revenue", "1", "2"], ["", "10"]])
    chk("⑮ 短列第一格本來就是空標籤 → 不推,10 留在 2025", blank_label["grid"][2] == ["", 10, ""], str(blank_label["grid"][2]))
    print(f"  [計] {VERSION} {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}")
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in {"--selftest", "selftest"}:
        return selftest()
    if args[0] == "repair" and len(args) >= 2:
        rows = json.loads(args[1])
        print(json.dumps(repair(rows), ensure_ascii=False, indent=1, default=str))
        return 0
    print(json.dumps({"engine": ENGINE, "state": "DENY", "why": "selftest | repair <json>"}, ensure_ascii=False))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
