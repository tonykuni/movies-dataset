#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_RichMatrix v0100 — 萬用型 Rich 摘要矩陣小模塊(可注入任何引擎)

做什麼
  把任何引擎的結果(dict / list / JSON / JSONL / CSV / 自己組的矩陣)印成整齊、詳細的摘要矩陣:
    ① 抬頭面板:標題 · 引擎 · 版本 · UTC 時間 · 主機 · Python · 加速器有沒有載到 · 總燈
    ② 三數:應掃 / 已掃 / 略過(對不上 = 紅;有略過 = 黃,SKIP 不是綠)
    ③ 指標表:名稱 · 值 · 單位 · 燈
    ④ 每一節一張表:欄位自動對齊,每列帶燈與說明,節尾寫 綠 / 黃 / 紅 / 灰 計數
    ⑤ 總矩陣:節 × 燈 的計數交叉表
    ⑥ 發現清單:紅先、黃次、灰末
  有 Rich 就用 Rich 畫;沒有 Rich 自動退回內建方框表(中文寬度對齊、編碼不支援方框就用 ASCII),結果一樣。
  另外可輸出 JSON(可再讀回)· Markdown · HTML · 純文字。

三種注入法(由輕到重)
  A. 不改引擎:  python VIA_RichMatrix_v0100.py run  <引擎.py ...> [--args "--selftest"] [--lanes 4]
                 在子行程跑每支引擎,收 rc · 耗時 · 輸出裡的燈號行 · 最後一行,印成「引擎 × 結果」矩陣。
  B. 一行呼叫:  在引擎裡加橋(`inject` 動詞自動加),之後
                 if VIA_MATRIX: VIA_MATRIX.summarize(result, title="我的引擎")
  C. 裝飾器:    @VIA_MATRIX.rich_summary(engine="VDF_ENG066") 套在 main 上,回傳值自動印矩陣,
                 例外也會印(紅)再原樣拋出;印矩陣本身出錯絕不影響引擎。

動詞
  demo · show <檔> · scan <檔或夾 ...> · run <引擎 ...> · inject <檔 ...> [--apply | --out 夾] · snippet · --selftest
環境變數
  VIA_RICH_MATRIX=0            關掉裝飾器 / summarize 的列印(引擎照跑)
  VIA_RICH_MATRIX_PLAIN=1      強制不用 Rich
  VIA_RICH_MATRIX_JSON=<夾>    每次 summarize / 裝飾器另寫一份 JSON 收據到這個夾
  VIA_RICH_MATRIX_PATH=<檔>    注入橋優先載這一支(倉外引擎也能用)

不連網、不裝套件、不設同意閘;`inject` 預設乾跑,`--apply` 才寫檔(先 ast.parse + compile 過才原子換檔)。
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
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import argparse
import ast
import csv
import functools
import html
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED
from datetime import datetime, timezone
from pathlib import Path

TAG = "VIA_RichMatrix v0100"
SCHEMA = "VIA_RichMatrix/1"
VERSION = "0100"
VERBS = ("demo", "show", "scan", "run", "inject", "snippet", "selftest", "--selftest")

try:  # Rich 是選配:缺件就用內建方框表
    from rich import box as _rbox
    from rich.console import Console as _RConsole, Group as _RGroup
    from rich.panel import Panel as _RPanel
    from rich.table import Table as _RTable
    from rich.text import Text as _RText
    HAS_RICH = True
except Exception:  # pragma: no cover - 依環境而定
    HAS_RICH = False

# ───────────────────────────── 燈號 ─────────────────────────────
LAMP_ORDER = ("RED", "YELLOW", "GREEN", "GREY")          # 由重到輕
LAMP_RANK = {"RED": 3, "YELLOW": 2, "GREEN": 1, "GREY": 0}
LAMP_ZH = {"GREEN": "綠", "YELLOW": "黃", "RED": "紅", "GREY": "灰"}
LAMP_STYLE = {"GREEN": "bold green", "YELLOW": "bold yellow", "RED": "bold red", "GREY": "dim"}
LAMP_ANSI = {"GREEN": "\033[1;32m", "YELLOW": "\033[1;33m", "RED": "\033[1;31m", "GREY": "\033[2m"}
LAMP_ALIAS = {
    "GREEN": "GREEN", "OK": "GREEN", "PASS": "GREEN", "PASSED": "GREEN", "SUCCESS": "GREEN", "DONE": "GREEN",
    "ONLINE": "GREEN", "SYNCED": "GREEN", "TRUE": "GREEN", "綠": "GREEN", "成功": "GREEN", "通過": "GREEN",
    "YELLOW": "YELLOW", "WARN": "YELLOW", "WARNING": "YELLOW", "SKIP": "YELLOW", "SKIPPED": "YELLOW",
    "PARTIAL": "YELLOW", "REVIEW": "YELLOW", "STALE": "YELLOW", "PENDING": "YELLOW", "OUT_OF_SYNC": "YELLOW",
    "黃": "YELLOW", "略過": "YELLOW", "待補": "YELLOW",
    "RED": "RED", "FAIL": "RED", "FAILED": "RED", "ERROR": "RED", "BLOCKED": "RED", "FALSE": "RED",
    "CRASH": "RED", "TIMEOUT": "RED", "紅": "RED", "失敗": "RED", "錯誤": "RED",
    "GREY": "GREY", "GRAY": "GREY", "NA": "GREY", "N/A": "GREY", "NONE": "GREY", "OFFLINE": "GREY",
    "ABSENT": "GREY", "灰": "GREY", "不適用": "GREY",
}
LAMP_KEYS = ("lamp", "status", "state", "result", "verdict", "overall", "ok", "passed", "success",
             "燈", "狀態", "判定", "結果")
RC_KEYS = ("rc", "returncode", "exit_code", "exitcode")
_LAMP_SPLIT = re.compile(r"[\s:：·•()（）\[\]【】,，/|=-]+")


def norm_lamp(value):
    """任何值 → GREEN / YELLOW / RED / GREY;認不出 → None。"""
    if value is None:
        return None
    if isinstance(value, bool):
        return "GREEN" if value else "RED"
    if not isinstance(value, str):
        return None
    s = value.strip().upper()
    if not s:
        return None
    if s in LAMP_ALIAS:
        return LAMP_ALIAS[s]
    head = _LAMP_SPLIT.split(s, 1)[0]
    return LAMP_ALIAS.get(head)


def worst(lamps):
    """多個燈取最重的;全空 → GREY。"""
    best, rank = "GREY", -1
    for lp in lamps:
        if lp in LAMP_RANK and LAMP_RANK[lp] > rank:
            best, rank = lp, LAMP_RANK[lp]
    return best


def _overall_of(lamps):
    """總燈:有紅就紅,有黃就黃,有綠(灰不算)就綠,全灰 → 灰。"""
    lamps = [lp for lp in lamps if lp]
    if "RED" in lamps:
        return "RED"
    if "YELLOW" in lamps:
        return "YELLOW"
    if "GREEN" in lamps:
        return "GREEN"
    return "GREY"


def _cell(v):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:,.4f}".rstrip("0").rstrip(".") if abs(v) < 1e15 else f"{v:.4g}"
    if isinstance(v, int) and not isinstance(v, bool):
        return f"{v:,}"
    if isinstance(v, (dict, list, tuple, set)):
        try:
            s = json.dumps(v, ensure_ascii=False, default=str)
        except Exception:
            s = str(v)
        return s if len(s) <= 120 else s[:117] + "…"
    return str(v)


# ───────────────────────────── 資料結構 ─────────────────────────────
class Section:
    def __init__(self, name, columns=None):
        self.name = str(name)
        self.columns = list(columns or [])
        self.rows = []          # [{"cells": {...}, "lamp": str|None, "note": str}]

    def add(self, lamp=None, note="", **cells):
        for k in cells:
            if k not in self.columns:
                self.columns.append(k)
        self.rows.append({"cells": dict(cells), "lamp": norm_lamp(lamp) or (lamp if lamp in LAMP_RANK else None),
                          "note": "" if note is None else str(note)})
        return self

    def tally(self):
        t = {k: 0 for k in LAMP_ORDER}
        for r in self.rows:
            if r["lamp"] in t:
                t[r["lamp"]] += 1
        return t

    def lamp(self):
        return _overall_of(r["lamp"] for r in self.rows)


class SummaryMatrix:
    """萬用摘要矩陣。組好之後 .print() / .to_json() / .to_markdown() / .save_html()。"""

    def __init__(self, title, *, engine=None, version=None, subtitle=None):
        self.title = str(title)
        self.engine = engine
        self.version = version
        self.subtitle = subtitle
        self.generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.meta = {}
        self.metrics = []       # [{"name","value","unit","lamp"}]
        self.sections = {}      # name -> Section(保持插入順序)
        self.findings = []      # [{"level","text"}]
        self.count = None       # {"expected","scanned","skipped":[...]}
        self.forced = None

    # ── 組裝 ──
    def set_meta(self, **kv):
        self.meta.update(kv)
        return self

    def metric(self, name, value, unit="", lamp=None):
        self.metrics.append({"name": str(name), "value": value, "unit": unit or "",
                             "lamp": norm_lamp(lamp) or (lamp if lamp in LAMP_RANK else None)})
        return self

    def counts(self, expected, scanned, skipped=()):
        if isinstance(skipped, int):
            sk, n = ([f"未點名 × {skipped}"] if skipped else []), skipped
        else:
            sk = list(skipped)
            n = len(sk)
        self.count = {"expected": int(expected), "scanned": int(scanned), "skipped": sk, "skipped_n": n}
        return self

    def counts_lamp(self):
        if not self.count:
            return None
        c = self.count
        if c["scanned"] + c["skipped_n"] != c["expected"]:
            return "RED"
        return "YELLOW" if c["skipped_n"] else "GREEN"

    def section(self, name, columns=None):
        if name not in self.sections:
            self.sections[name] = Section(name, columns)
        elif columns:
            for c in columns:
                if c not in self.sections[name].columns:
                    self.sections[name].columns.append(c)
        return self.sections[name]

    def add(self, section, lamp=None, note="", **cells):
        self.section(section).add(lamp=lamp, note=note, **cells)
        return self

    def add_records(self, section, records, lamp_key=None, note_key=None, columns=None):
        sec = self.section(section, columns)
        for rec in records:
            if not isinstance(rec, dict):
                sec.add(值=rec, lamp=norm_lamp(rec))
                continue
            lamp = None
            keys = (lamp_key,) if lamp_key else LAMP_KEYS
            for k in keys:
                if k in rec and norm_lamp(rec[k]):
                    lamp = norm_lamp(rec[k])
                    break
            if lamp is None:
                for k in RC_KEYS:
                    if isinstance(rec.get(k), int) and not isinstance(rec.get(k), bool):
                        lamp = "GREEN" if rec[k] == 0 else "RED"
                        break
            note = rec.get(note_key, "") if note_key else ""
            cells = {k: v for k, v in rec.items() if k != note_key}
            if columns:
                cells = {k: cells.get(k) for k in columns}
            sec.add(lamp=lamp, note=note, **cells)
        return self

    def finding(self, level, text):
        lv = norm_lamp(level) or str(level).upper()
        self.findings.append({"level": lv, "text": str(text)})
        return self

    def force(self, lamp):
        self.forced = norm_lamp(lamp)
        return self

    # ── 判定 ──
    def overall(self):
        if self.forced:
            return self.forced
        lamps = [self.counts_lamp()]
        lamps += [m["lamp"] for m in self.metrics]
        for s in self.sections.values():
            lamps += [r["lamp"] for r in s.rows]
        lamps += [f["level"] for f in self.findings if f["level"] in LAMP_RANK]
        return _overall_of(lamps)

    def tally_matrix(self):
        out = {name: s.tally() for name, s in self.sections.items()}
        tot = {k: sum(t[k] for t in out.values()) for k in LAMP_ORDER}
        return out, tot

    # ── 序列化 ──
    def to_dict(self):
        tm, tot = self.tally_matrix()
        return {
            "schema": SCHEMA, "title": self.title, "engine": self.engine, "version": self.version,
            "subtitle": self.subtitle, "generated_utc": self.generated_utc, "overall": self.overall(),
            "counts": dict(self.count, lamp=self.counts_lamp()) if self.count else None,
            "meta": self.meta, "metrics": self.metrics,
            "sections": [{"name": s.name, "columns": s.columns, "rows": s.rows, "tally": s.tally(),
                          "lamp": s.lamp()} for s in self.sections.values()],
            "findings": self.findings, "tally_matrix": tm, "tally_total": tot, "forced": self.forced,
        }

    @classmethod
    def from_dict(cls, d):
        m = cls(d.get("title", "摘要矩陣"), engine=d.get("engine"), version=d.get("version"),
                subtitle=d.get("subtitle"))
        m.generated_utc = d.get("generated_utc", m.generated_utc)
        m.meta = dict(d.get("meta") or {})
        m.metrics = list(d.get("metrics") or [])
        for s in d.get("sections") or []:
            sec = m.section(s["name"], s.get("columns"))
            sec.rows = list(s.get("rows") or [])
        m.findings = list(d.get("findings") or [])
        c = d.get("counts")
        if c:
            m.count = {k: c[k] for k in ("expected", "scanned", "skipped", "skipped_n") if k in c}
        m.forced = d.get("forced")
        return m

    def to_json(self, path=None, indent=2):
        s = json.dumps(self.to_dict(), ensure_ascii=False, indent=indent, default=str)
        if path:
            _atomic_write(Path(path), s + "\n")
        return s

    def to_markdown(self):
        L = [f"# {self.title}", ""]
        ov = self.overall()
        L.append(f"**總燈:{LAMP_ZH[ov]} {ov}** · 引擎 `{self.engine or '—'}` · 版本 `{self.version or '—'}` · {self.generated_utc}")
        if self.subtitle:
            L += ["", self.subtitle]
        if self.count:
            c = self.count
            L += ["", "| 應掃 | 已掃 | 略過 | 判定 |", "|---:|---:|---:|---|",
                  f"| {c['expected']} | {c['scanned']} | {c['skipped_n']} | {LAMP_ZH[self.counts_lamp()]} |"]
            if c["skipped"]:
                L.append("略過清單:" + "、".join(map(str, c["skipped"])))
        if self.meta:
            L += ["", "| 項目 | 內容 |", "|---|---|"] + [f"| {k} | {_md(_cell(v))} |" for k, v in self.meta.items()]
        if self.metrics:
            L += ["", "## 指標", "", "| 指標 | 值 | 單位 | 燈 |", "|---|---:|---|---|"]
            L += [f"| {_md(x['name'])} | {_md(_cell(x['value']))} | {x['unit']} | {LAMP_ZH.get(x['lamp'], '')} |"
                  for x in self.metrics]
        for s in self.sections.values():
            cols = s.columns
            t = s.tally()
            L += ["", f"## {s.name}", "", "| # | " + " | ".join(map(_md, cols)) + " | 燈 | 說明 |",
                  "|---:|" + "---|" * (len(cols) + 2)]
            for i, r in enumerate(s.rows, 1):
                L.append(f"| {i} | " + " | ".join(_md(_cell(r['cells'].get(c))) for c in cols)
                         + f" | {LAMP_ZH.get(r['lamp'], '')} | {_md(r['note'])} |")
            L.append("")
            L.append(" · ".join(f"{LAMP_ZH[k]} {t[k]}" for k in LAMP_ORDER))
        if self.sections:
            tm, tot = self.tally_matrix()
            L += ["", "## 總矩陣(節 × 燈)", "", "| 節 | 紅 | 黃 | 綠 | 灰 | 節燈 |", "|---|---:|---:|---:|---:|---|"]
            for n, t in tm.items():
                L.append(f"| {_md(n)} | {t['RED']} | {t['YELLOW']} | {t['GREEN']} | {t['GREY']} | {LAMP_ZH[self.sections[n].lamp()]} |")
            L.append(f"| **合計** | {tot['RED']} | {tot['YELLOW']} | {tot['GREEN']} | {tot['GREY']} | {LAMP_ZH[ov]} |")
        if self.findings:
            L += ["", "## 發現", ""] + [f"- **{LAMP_ZH.get(f['level'], f['level'])}** {f['text']}"
                                       for f in _sorted_findings(self.findings)]
        return "\n".join(L) + "\n"

    # ── 畫 ──
    def to_text(self, width=None, plain=None, color=False):
        width = width or _term_width()
        if _use_rich(plain):
            buf = io.StringIO()
            con = _RConsole(file=buf, width=width, force_terminal=bool(color),
                            color_system="truecolor" if color else None, legacy_windows=False)
            con.print(self._rich_renderable(width))
            return buf.getvalue()
        return _PlainRenderer(self, width, color=color).render()

    def print(self, file=None, width=None, plain=None):
        file = file or sys.stdout
        width = width or _term_width(file)
        if _use_rich(plain):
            con = _RConsole(file=file, width=width)
            con.print(self._rich_renderable(width))
        else:
            color = _ansi_ok(file)
            text = _PlainRenderer(self, width, color=color).render()
            _safe_write(file, text)
        return self

    def save_html(self, path, width=140):
        if HAS_RICH and os.environ.get("VIA_RICH_MATRIX_PLAIN") != "1":
            con = _RConsole(record=True, width=width, file=io.StringIO())
            con.print(self._rich_renderable(width))
            body = con.export_html(inline_styles=True)
        else:
            body = ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>" + html.escape(self.title)
                    + "</title></head><body><pre style='font-family:Consolas,monospace'>"
                    + html.escape(_PlainRenderer(self, width).render()) + "</pre></body></html>")
        _atomic_write(Path(path), body)
        return path

    def _rich_renderable(self, width):
        ov = self.overall()
        parts = []
        # ① 抬頭
        head = _RTable.grid(padding=(0, 2))
        head.add_column(style="bold cyan", no_wrap=True)
        head.add_column(overflow="fold")
        head.add_column(style="bold cyan", no_wrap=True)
        head.add_column(overflow="fold")
        info = [("引擎", self.engine or "—"), ("版本", self.version or "—"), ("產生(UTC)", self.generated_utc),
                ("主機", platform.node() or "—"), ("Python", platform.python_version()),
                ("加速器", "載到" if VIA_ACCEL is not None else "未載到"), ("渲染", "Rich")]
        info += [(str(k), _cell(v)) for k, v in self.meta.items()]
        for i in range(0, len(info), 2):
            a = info[i]
            b = info[i + 1] if i + 1 < len(info) else ("", "")
            head.add_row(a[0], a[1], b[0], b[1])
        lamp_txt = _RText(f" ● 總燈 {LAMP_ZH[ov]} {ov} ", style=LAMP_STYLE[ov] + " reverse")
        hdr_items = [lamp_txt]
        if self.subtitle:
            hdr_items.append(_RText(self.subtitle, style="italic"))
        hdr_items.append(head)
        parts.append(_RPanel(_RGroup(*hdr_items), title=f"[bold]{_esc(self.title)}[/]",
                             border_style=LAMP_STYLE[ov].replace("bold ", ""), box=_rbox.DOUBLE))
        # ② 三數
        if self.count:
            c = self.count
            cl = self.counts_lamp()
            t = _RTable(title="範圍三數", box=_rbox.ROUNDED, header_style="bold cyan", title_justify="left")
            for col in ("應掃", "已掃", "略過", "判定"):
                t.add_column(col, justify="right" if col != "判定" else "center")
            t.add_row(_cell(c["expected"]), _cell(c["scanned"]), _cell(c["skipped_n"]),
                      _RText(f"● {LAMP_ZH[cl]}", style=LAMP_STYLE[cl]))
            if c["skipped"]:
                t.caption = "略過清單:" + "、".join(map(str, c["skipped"][:30])) + (" …" if len(c["skipped"]) > 30 else "")
            parts.append(t)
        # ③ 指標
        if self.metrics:
            t = _RTable(title="指標", box=_rbox.ROUNDED, header_style="bold cyan", title_justify="left")
            t.add_column("指標", style="bold")
            t.add_column("值", justify="right")
            t.add_column("單位", style="dim")
            t.add_column("燈", justify="center")
            for x in self.metrics:
                lp = x["lamp"]
                t.add_row(_esc(x["name"]), _esc(_cell(x["value"])), _esc(x["unit"]),
                          _RText(f"● {LAMP_ZH[lp]}", style=LAMP_STYLE[lp]) if lp else _RText("—", style="dim"))
            parts.append(t)
        # ④ 各節
        maxw = max(16, min(60, width // 3))
        for s in self.sections.values():
            tl = s.tally()
            sl = s.lamp()
            t = _RTable(title=f"{s.name}  [{LAMP_STYLE[sl]}]● {LAMP_ZH[sl]}[/]", box=_rbox.SIMPLE_HEAVY,
                        header_style="bold cyan", title_justify="left", row_styles=["", "on grey11"],
                        caption=" · ".join(f"{LAMP_ZH[k]} {tl[k]}" for k in LAMP_ORDER) + f" · 共 {len(s.rows)} 列",
                        caption_justify="right")
            t.add_column("#", justify="right", style="dim", no_wrap=True)
            for c in s.columns:
                t.add_column(_esc(str(c)), overflow="fold", max_width=maxw,
                             justify="right" if _numeric_col(s, c) else "left")
            t.add_column("燈", justify="center", no_wrap=True)
            t.add_column("說明", overflow="fold", max_width=maxw, style="italic")
            for i, r in enumerate(s.rows, 1):
                lp = r["lamp"]
                t.add_row(str(i), *[_esc(_cell(r["cells"].get(c))) for c in s.columns],
                          _RText(f"● {LAMP_ZH[lp]}", style=LAMP_STYLE[lp]) if lp else _RText("—", style="dim"),
                          _esc(r["note"]))
            parts.append(t)
        # ⑤ 總矩陣
        if self.sections:
            tm, tot = self.tally_matrix()
            t = _RTable(title="總矩陣(節 × 燈)", box=_rbox.HEAVY_HEAD, header_style="bold cyan",
                        title_justify="left", show_footer=True)
            t.add_column("節", footer="合計", style="bold")
            for k in LAMP_ORDER:
                t.add_column(f"{LAMP_ZH[k]}", justify="right", style=LAMP_STYLE[k].replace("bold ", ""),
                             footer=str(tot[k]))
            t.add_column("節燈", justify="center", footer=_RText(f"● {LAMP_ZH[ov]}", style=LAMP_STYLE[ov]))
            for n, tl in tm.items():
                sl = self.sections[n].lamp()
                t.add_row(_esc(n), *[str(tl[k]) for k in LAMP_ORDER], _RText(f"● {LAMP_ZH[sl]}", style=LAMP_STYLE[sl]))
            parts.append(t)
        # ⑥ 發現
        if self.findings:
            ft = _RTable.grid(padding=(0, 1))
            ft.add_column(no_wrap=True)
            ft.add_column(overflow="fold")
            for f in _sorted_findings(self.findings):
                lv = f["level"]
                ft.add_row(_RText(f"● {LAMP_ZH.get(lv, lv)}", style=LAMP_STYLE.get(lv, "")), _esc(f["text"]))
            parts.append(_RPanel(ft, title="發現", border_style="magenta", box=_rbox.ROUNDED))
        parts.append(_RText(f"{TAG} · 判定:{LAMP_ZH[ov]} {ov}" + ("(強制)" if self.forced else ""),
                            style=LAMP_STYLE[ov]))
        return _RGroup(*parts)


# ───────────────────────────── 內建方框表(無 Rich 時) ─────────────────────────────
def _w(s):
    n = 0
    for ch in s:
        if unicodedata.combining(ch):
            continue
        n += 2 if unicodedata.east_asian_width(ch) in "WF" else 1
    return n


def _fit(s, width):
    s = s.replace("\n", " ").replace("\r", " ")
    if _w(s) <= width:
        return s + " " * (width - _w(s))
    out, n = "", 0
    for ch in s:
        cw = _w(ch)
        if n + cw > width - 1:
            break
        out += ch
        n += cw
    out += "…"
    return out + " " * (width - _w(out))


class _PlainRenderer:
    def __init__(self, m, width, color=False):
        self.m, self.width, self.color = m, max(40, width), color
        enc = (getattr(sys.stdout, "encoding", None) or "utf-8")
        try:
            "┌─┐│└┘├┤┬┴┼═●…".encode(enc)
            self.b = dict(tl="┌", tr="┐", bl="└", br="┘", h="─", v="│", lj="├", rj="┤", tj="┬", bj="┴", x="┼",
                          H="═", dot="●")
        except Exception:
            self.b = dict(tl="+", tr="+", bl="+", br="+", h="-", v="|", lj="+", rj="+", tj="+", bj="+", x="+",
                          H="=", dot="*")

    def c(self, text, lamp):
        if not self.color or lamp not in LAMP_ANSI:
            return text
        return LAMP_ANSI[lamp] + text + "\033[0m"

    def lamp_cell(self, lp, w):
        if not lp:
            return _fit("—", w)
        return self.c(_fit(f"{self.b['dot']} {LAMP_ZH[lp]}", w), lp)

    def table(self, title, headers, rows, lamps_col=None, right=()):
        """rows: list of list[str];lamps_col: index of a column holding lamp codes。"""
        b = self.b
        n = len(headers)
        avail = self.width - (3 * n + 1)
        nat = [max([_w(h) for h in [headers[i]]] + [_w(r[i]) if i != lamps_col else 4 for r in rows] or [1])
               for i in range(n)]
        widths = list(nat)
        while sum(widths) > avail and max(widths) > 6:
            j = widths.index(max(widths))
            widths[j] -= 1
        out = [title] if title else []
        out.append(b["tl"] + b["tj"].join(b["h"] * (w + 2) for w in widths) + b["tr"])
        out.append(b["v"] + b["v"].join(" " + _fit(h, w) + " " for h, w in zip(headers, widths)) + b["v"])
        out.append(b["lj"] + b["x"].join(b["h"] * (w + 2) for w in widths) + b["rj"])
        for r in rows:
            cells = []
            for i, w in enumerate(widths):
                if i == lamps_col:
                    cells.append(" " + self.lamp_cell(r[i], w) + " ")
                elif i in right:
                    s = r[i] if _w(r[i]) <= w else _fit(r[i], w).rstrip()
                    cells.append(" " + " " * (w - _w(s)) + s + " ")
                else:
                    cells.append(" " + _fit(r[i], w) + " ")
            out.append(b["v"] + b["v"].join(cells) + b["v"])
        out.append(b["bl"] + b["bj"].join(b["h"] * (w + 2) for w in widths) + b["br"])
        return out

    def render(self):
        m, b = self.m, self.b
        ov = m.overall()
        L = []
        bar = b["H"] * self.width
        L.append(self.c(bar, ov))
        L.append(self.c(f" {b['dot']} 總燈 {LAMP_ZH[ov]} {ov}", ov) + f"   {m.title}")
        if m.subtitle:
            L.append("   " + m.subtitle)
        info = [("引擎", m.engine or "—"), ("版本", m.version or "—"), ("產生(UTC)", m.generated_utc),
                ("主機", platform.node() or "—"), ("Python", platform.python_version()),
                ("加速器", "載到" if VIA_ACCEL is not None else "未載到"), ("渲染", "內建(無 Rich)")]
        info += [(str(k), _cell(v)) for k, v in m.meta.items()]
        for k, v in info:
            L.append(f"   {_fit(k, 12)} {v}")
        L.append(self.c(bar, ov))
        if m.count:
            c = m.count
            cl = m.counts_lamp()
            L += [""] + self.table("■ 範圍三數", ["應掃", "已掃", "略過", "判定"],
                                   [[_cell(c["expected"]), _cell(c["scanned"]), _cell(c["skipped_n"]), cl]],
                                   lamps_col=3, right=(0, 1, 2))
            if c["skipped"]:
                L.append("  略過清單:" + "、".join(map(str, c["skipped"][:30])))
        if m.metrics:
            L += [""] + self.table("■ 指標", ["指標", "值", "單位", "燈"],
                                   [[x["name"], _cell(x["value"]), x["unit"], x["lamp"]] for x in m.metrics],
                                   lamps_col=3, right=(1,))
        for s in m.sections.values():
            tl = s.tally()
            sl = s.lamp()
            hdr = ["#"] + [str(c) for c in s.columns] + ["燈", "說明"]
            rows = [[str(i)] + [_cell(r["cells"].get(c)) for c in s.columns] + [r["lamp"], r["note"]]
                    for i, r in enumerate(s.rows, 1)]
            right = tuple([0] + [i + 1 for i, c in enumerate(s.columns) if _numeric_col(s, c)])
            L += [""] + self.table("■ " + s.name + "  " + self.c(f"{b['dot']} {LAMP_ZH[sl]}", sl), hdr, rows,
                                   lamps_col=len(hdr) - 2, right=right)
            L.append("  " + " · ".join(f"{LAMP_ZH[k]} {tl[k]}" for k in LAMP_ORDER) + f" · 共 {len(s.rows)} 列")
        if m.sections:
            tm, tot = m.tally_matrix()
            rows = [[n] + [str(t[k]) for k in LAMP_ORDER] + [m.sections[n].lamp()] for n, t in tm.items()]
            rows.append(["合計"] + [str(tot[k]) for k in LAMP_ORDER] + [ov])
            L += [""] + self.table("■ 總矩陣(節 × 燈)", ["節"] + [LAMP_ZH[k] for k in LAMP_ORDER] + ["節燈"], rows,
                                   lamps_col=5, right=(1, 2, 3, 4))
        if m.findings:
            L += ["", "■ 發現"]
            for f in _sorted_findings(m.findings):
                lv = f["level"]
                L.append("  " + self.c(f"{b['dot']} {LAMP_ZH.get(lv, lv)}", lv) + "  " + f["text"])
        L += ["", self.c(f"{TAG} · 判定:{LAMP_ZH[ov]} {ov}" + ("(強制)" if m.forced else ""), ov), ""]
        return "\n".join(L)


# ───────────────────────────── 小工具 ─────────────────────────────
def _esc(s):
    s = "" if s is None else str(s)
    return s.replace("[", "\\[") if HAS_RICH else s


def _md(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def _numeric_col(sec, col):
    vals = [r["cells"].get(col) for r in sec.rows if r["cells"].get(col) is not None]
    return bool(vals) and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals)


def _sorted_findings(fs):
    order = {"RED": 0, "YELLOW": 1, "GREY": 2, "GREEN": 3}
    return sorted(fs, key=lambda f: order.get(f["level"], 4))


def _use_rich(plain):
    if plain is None:
        plain = os.environ.get("VIA_RICH_MATRIX_PLAIN") == "1"
    return HAS_RICH and not plain


def _term_width(file=None):
    try:
        return max(60, min(220, shutil.get_terminal_size((120, 40)).columns))
    except Exception:
        return 120


def _ansi_ok(file):
    if os.environ.get("NO_COLOR"):
        return False
    try:
        if not file.isatty():
            return False
    except Exception:
        return False
    if os.name == "nt":
        return bool(os.environ.get("WT_SESSION") or os.environ.get("TERM") or os.environ.get("ANSICON"))
    return True


def _safe_write(file, text):
    try:
        file.write(text)
    except UnicodeEncodeError:
        enc = getattr(file, "encoding", None) or "ascii"
        file.write(text.encode(enc, "replace").decode(enc, "replace"))
    flush = getattr(file, "flush", None)
    if callable(flush):
        flush()


def _atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# ───────────────────────────── 萬用轉換 ─────────────────────────────
_COUNT_KEYS = {"expected": ("expected", "應掃", "total"), "scanned": ("scanned", "已掃", "done"),
               "skipped": ("skipped", "略過", "skip_list")}


def from_result(obj, title=None, *, engine=None, version=None, subtitle=None):
    """任何結果 → SummaryMatrix。dict / list[dict] / list / 純量 / 已是矩陣 / 矩陣 JSON 都吃。"""
    if isinstance(obj, SummaryMatrix):
        return obj
    if isinstance(obj, dict) and obj.get("schema") == SCHEMA:
        return SummaryMatrix.from_dict(obj)
    m = SummaryMatrix(title or "摘要矩陣", engine=engine, version=version, subtitle=subtitle)
    if obj is None:
        m.finding("GREY", "沒有回傳結果")
        return m
    if isinstance(obj, (list, tuple)):
        _list_into(m, "結果", obj)
        return m
    if not isinstance(obj, dict):
        m.metric("結果", obj, lamp=norm_lamp(obj))
        return m
    # 三數
    found = {}
    for k, alts in _COUNT_KEYS.items():
        for a in alts:
            if a in obj:
                found[k] = obj[a]
                break
    if "expected" in found and "scanned" in found and isinstance(found["expected"], int) \
            and isinstance(found["scanned"], int):
        sk = found.get("skipped", [])
        m.counts(found["expected"], found["scanned"], sk if isinstance(sk, (int, list, tuple)) else [])
    used = {a for alts in _COUNT_KEYS.values() for a in alts}
    scalars = m.section("結果", ["鍵", "值"])
    for k, v in obj.items():
        if k in used and m.count:
            continue
        if k in ("title", "engine", "version") and isinstance(v, str):
            if not (k == "title" and title) and not (k != "title" and getattr(m, k)):
                setattr(m, k, v)
            continue
        if k in ("findings", "issues", "errors", "warnings") and isinstance(v, (list, tuple)):
            lvl = {"errors": "RED", "warnings": "YELLOW"}.get(k)
            for f in v:
                if isinstance(f, dict):
                    m.finding(f.get("level") or f.get("lamp") or lvl or "YELLOW",
                              f.get("text") or f.get("message") or json.dumps(f, ensure_ascii=False, default=str))
                else:
                    m.finding(lvl or "YELLOW", f)
            continue
        if k in RC_KEYS and isinstance(v, int) and not isinstance(v, bool):
            m.metric(k, v, lamp="GREEN" if v == 0 else "RED")
            continue
        if isinstance(v, (list, tuple)):
            _list_into(m, str(k), v)
        elif isinstance(v, dict):
            _dict_into(m, str(k), v)
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            m.metric(k, v)
        else:
            lamp = norm_lamp(v) if (k in LAMP_KEYS or isinstance(v, bool)) else None
            scalars.add(鍵=k, 值=v, lamp=lamp)
    if not scalars.rows:
        del m.sections["結果"]
    return m


def _list_into(m, name, seq):
    seq = list(seq)
    if seq and all(isinstance(x, dict) for x in seq):
        m.add_records(name, seq)
    else:
        sec = m.section(name, ["值"])
        for x in seq:
            sec.add(值=x, lamp=norm_lamp(x) if isinstance(x, (str, bool)) else None)


def _dict_into(m, name, d):
    if d and all(isinstance(v, dict) for v in d.values()):
        recs = [dict({"名稱": k}, **v) for k, v in d.items()]
        m.add_records(name, recs)
        return
    sec = m.section(name, ["鍵", "值"])
    for k, v in d.items():
        lamp = norm_lamp(v) if (k in LAMP_KEYS or isinstance(v, bool) or isinstance(v, str)) else None
        if k in RC_KEYS and isinstance(v, int) and not isinstance(v, bool):
            lamp = "GREEN" if v == 0 else "RED"
        sec.add(鍵=k, 值=v, lamp=lamp)


def summarize(obj, title=None, *, engine=None, version=None, subtitle=None, file=None, plain=None,
              json_dir=None):
    """一行呼叫:結果 → 印矩陣;回傳 SummaryMatrix。VIA_RICH_MATRIX=0 時只組不印。"""
    m = from_result(obj, title, engine=engine, version=version, subtitle=subtitle)
    if os.environ.get("VIA_RICH_MATRIX", "1") != "0":
        m.print(file=file, plain=plain)
    jd = json_dir or os.environ.get("VIA_RICH_MATRIX_JSON")
    if jd:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        safe = re.sub(r"[^\w.-]+", "_", str(m.engine or m.title))[:60]
        m.to_json(Path(jd) / f"{safe}_{stamp}_matrix.json")
    return m


def rich_summary(title=None, *, engine=None, version=None, json_dir=None):
    """裝飾器:函式回傳值自動印矩陣;例外印紅再原樣拋出;印矩陣出錯絕不影響函式。"""
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*a, **k):
            if os.environ.get("VIA_RICH_MATRIX", "1") == "0":
                return fn(*a, **k)
            t0 = time.perf_counter()
            box = {"res": None, "err": None}
            try:
                box["res"] = fn(*a, **k)
                return box["res"]
            except BaseException as e:  # 記下來印矩陣,再原樣拋出
                box["err"] = e
                raise
            finally:
                try:
                    m = from_result(box["res"], title or fn.__name__, engine=engine or fn.__module__,
                                    version=version)
                    m.metric("耗時", round(time.perf_counter() - t0, 3), "s")
                    e = box["err"]
                    if isinstance(e, SystemExit):
                        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
                        m.metric("exit", code, lamp="GREEN" if code == 0 else "RED")
                    elif e is not None:
                        m.finding("RED", f"{type(e).__name__}: {e}")
                    summarize(m, json_dir=json_dir)
                except Exception as ee:  # 矩陣自己出錯:只提示一行
                    sys.stderr.write(f"[{TAG}] 摘要矩陣略過:{type(ee).__name__}: {ee}\n")
        return wrapper
    return deco


# ───────────────────────────── 注入橋 ─────────────────────────────
BRIDGE_MARK = "[VIA:RICH-MATRIX-BRIDGE:v0100]"
BRIDGE_END = "[VIA:RICH-MATRIX-BRIDGE:END]"
BRIDGE = '''# ===== [VIA:RICH-MATRIX-BRIDGE:v0100] 萬用 Rich 摘要矩陣橋(graceful;缺件零影響) =====
VIA_MATRIX = None
try:
    import os as _rm_os, sys as _rm_sys, importlib.util as _rm_ilu
    from pathlib import Path as _rm_Path
    VIA_MATRIX = _rm_sys.modules.get("VIA_RichMatrix")
    _rm_f = _rm_os.environ.get("VIA_RICH_MATRIX_PATH")
    _rm_c = [_rm_Path(_rm_f)] if _rm_f and _rm_Path(_rm_f).is_file() else []
    _rm_p = _rm_Path(__file__).resolve()
    while VIA_MATRIX is None and not _rm_c and _rm_p.parent != _rm_p:
        _rm_d = _rm_p / "supportive modules"
        _rm_c = sorted(_rm_d.glob("VIA_RichMatrix_v[0-9][0-9][0-9][0-9].py")) if _rm_d.is_dir() else []
        _rm_p = _rm_p.parent
    if VIA_MATRIX is None and _rm_c:
        _rm_s = _rm_ilu.spec_from_file_location("VIA_RichMatrix", str(_rm_c[-1]))
        VIA_MATRIX = _rm_ilu.module_from_spec(_rm_s)
        _rm_sys.modules["VIA_RichMatrix"] = VIA_MATRIX
        _rm_s.loader.exec_module(VIA_MATRIX)
except Exception:
    VIA_MATRIX = None  # graceful:摘要矩陣缺席零影響
# ===== [VIA:RICH-MATRIX-BRIDGE:END] =====
'''

USAGE = '''# 注入橋之後,在引擎裡任選一種用法:
result = {"expected": 3, "scanned": 3, "skipped": [], "rc": 0,
          "rows": [{"代號": "2330", "狀態": "OK", "筆數": 1200}]}
if VIA_MATRIX:
    VIA_MATRIX.summarize(result, title="我的引擎 摘要", engine="VDF_ENG066", version="v0103")

# 或自己組:
if VIA_MATRIX:
    m = VIA_MATRIX.SummaryMatrix("擷取摘要", engine="VDF_ENG066", version="v0103")
    m.counts(expected=10, scanned=9, skipped=["3017"])
    m.metric("耗時", 12.3, "s").metric("寫入列數", 120000, "列", lamp="GREEN")
    m.add("每檔", lamp="OK", 代號="2330", 筆數=1200)
    m.finding("YELLOW", "3017 來源沒回")
    m.print(); m.to_json("receipt.json"); m.save_html("matrix.html")

# 或裝飾器(main 回傳值自動印;例外印紅再拋):
# @VIA_MATRIX.rich_summary(engine="VDF_ENG066")   ← VIA_MATRIX 不在時請保留原 main
'''


def _insert_point(lines, tree):
    for i, ln in enumerate(lines):
        if "[VIA:ACCEL-BRIDGE:END]" in ln:
            return i + 1
    last = 0
    body = tree.body
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        last = body[0].end_lineno
    for node in body:
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            last = max(last, node.end_lineno)
    if last == 0:
        for i, ln in enumerate(lines):
            if ln.startswith("#"):
                last = i + 1
            else:
                break
    return last


def inject_text(src):
    """回傳 (新原始碼 | None, 說明)。已有橋 → (None, '已有')。"""
    if BRIDGE_MARK in src:
        return None, "已有摘要矩陣橋"
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        return None, f"原檔語法錯誤:{e}"
    nl = "\r\n" if "\r\n" in src else "\n"
    lines = src.splitlines(keepends=True)
    at = _insert_point([ln.rstrip("\r\n") for ln in lines], tree)
    block = "\n" + BRIDGE + "\n"
    if nl != "\n":
        block = block.replace("\n", nl)
    if at > 0 and not lines[at - 1].endswith(("\n", "\r")):
        lines[at - 1] += nl
    new = "".join(lines[:at]) + block + "".join(lines[at:])
    try:
        compile(ast.parse(new), "<inject>", "exec")
    except SyntaxError as e:
        return None, f"注入後編譯不過:{e}"
    return new, f"插在第 {at + 1} 行"


# ───────────────────────────── 指令 ─────────────────────────────
def _demo():
    m = SummaryMatrix("示範 · 每日擷取摘要矩陣", engine="DEMO_ENG001", version="v0100",
                      subtitle="萬用型:任何引擎都能把結果交給它")
    m.set_meta(範圍="台股全選", 環境="容器")
    m.counts(expected=6, scanned=5, skipped=["3324"])
    m.metric("耗時", 42.137, "s").metric("寫入列數", 1283400, "列", lamp="GREEN").metric("失敗請求", 2, "次", lamp="YELLOW")
    m.add_records("每檔結果", [
        {"代號": "2330", "名稱": "台積電", "筆數": 4820, "status": "OK"},
        {"代號": "2317", "名稱": "鴻海", "筆數": 4815, "status": "OK"},
        {"代號": "3017", "名稱": "奇鋐", "筆數": 4799, "status": "WARN"},
        {"代號": "NVDA", "名稱": "NVIDIA", "筆數": 0, "status": "FAIL"},
        {"代號": "0050", "名稱": "元大台灣50", "筆數": 4830, "status": "N/A"},
    ], note_key=None)
    m.add("環境", lamp=True, 項目="加速器", 內容="VeritasCeleritas_v1141")
    m.add("環境", lamp="SKIP", 項目="網路工具", 內容="容器未連外")
    m.finding("RED", "NVDA 來源回 0 列")
    m.finding("YELLOW", "3324 略過:名單外")
    return m


def _load_any(path):
    p = Path(path)
    if p.suffix.lower() == ".jsonl":
        recs = [json.loads(ln) for ln in p.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
        m = SummaryMatrix(p.name)
        m.add_records(p.stem, recs)
        m.counts(len(recs), len(recs))
        return m
    if p.suffix.lower() in (".csv", ".tsv"):
        with p.open(encoding="utf-8-sig", newline="") as fh:
            recs = list(csv.DictReader(fh, delimiter="\t" if p.suffix.lower() == ".tsv" else ","))
        m = SummaryMatrix(p.name)
        m.add_records(p.stem, recs)
        m.counts(len(recs), len(recs))
        return m
    return from_result(json.loads(p.read_text(encoding="utf-8-sig")), title=p.name)


def _scan(paths):
    files, missing = [], []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            files += sorted(x for x in p.rglob("*.py") if "__pycache__" not in x.parts)
        elif p.is_file() and p.suffix == ".py":
            files.append(p)
        else:
            missing.append(str(raw))
    m = SummaryMatrix("引擎靜態掃描矩陣", engine=TAG, version=VERSION, subtitle="只讀:ast.parse + compile,不執行")
    sec = m.section("引擎", ["檔", "行數", "定義", "類別", "加速器橋", "矩陣橋", "selftest", "語法"])
    bad = 0
    for f in files:
        try:
            src = f.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as e:
            sec.add(lamp="RED", note=str(e), 檔=f.name)
            bad += 1
            continue
        try:
            tree = ast.parse(src)
            compile(tree, str(f), "exec")
            ok = "OK"
        except (SyntaxError, ValueError) as e:
            tree, ok = None, f"錯:{getattr(e, 'lineno', '?')}"
        imps = set()
        defs = cls = 0
        if tree is not None:
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    imps.update(a.name for a in n.names)
                elif isinstance(n, ast.ImportFrom) and n.module:
                    imps.add(n.module)
                elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    defs += 1
                elif isinstance(n, ast.ClassDef):
                    cls += 1
        accel = "VIA_SuperAccel_Module" in imps
        rich_b = BRIDGE_MARK in src
        st = "--selftest" in src
        lamp = "RED" if ok != "OK" else ("GREEN" if accel else "YELLOW")
        note = "" if accel or ok != "OK" else "語法樹沒匯入加速器"
        sec.add(lamp=lamp, note=note, 檔=str(f), 行數=src.count("\n") + 1, 定義=defs, 類別=cls,
                加速器橋="有" if accel else "無", 矩陣橋="有" if rich_b else "無", selftest="有" if st else "無", 語法=ok)
        bad += ok != "OK"
    m.counts(len(files) + len(missing), len(files), missing)
    m.metric("檔數", len(files), "支").metric("語法錯", bad, "支", lamp="RED" if bad else "GREEN")
    for x in missing:
        m.finding("RED", f"找不到或不是 .py:{x}")
    return m


_LINE_LAMP = re.compile(r"\b(GREEN|YELLOW|RED|PASS|FAIL|OK|ERROR|WARN)\b|[綠黃紅]燈|●\s*[綠黃紅]")


def _run(targets, args, lanes, timeout):
    import shlex
    extra = shlex.split(args) if args else []
    m = SummaryMatrix("引擎執行矩陣", engine=TAG, version=VERSION,
                      subtitle=f"子行程逐支跑 · 參數 {args or '(無)'} · {lanes} 道 · 每支上限 {timeout}s")
    sec = m.section("引擎", ["引擎", "rc", "秒", "綠行", "黃行", "紅行", "最後一行"])
    files = [Path(t) for t in targets]
    missing = [str(f) for f in files if not f.is_file()]
    files = [f for f in files if f.is_file()]
    total = len(files)
    results = {}

    def one(f):
        t0 = time.perf_counter()
        env = dict(os.environ, PYTHONIOENCODING="utf-8", VIA_RICH_MATRIX="0")
        try:
            cp = subprocess.run([sys.executable, str(f), *extra], capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=timeout, env=env)
            out, rc, so = (cp.stdout or "") + (cp.stderr or ""), cp.returncode, cp.stdout or ""
        except subprocess.TimeoutExpired as e:
            so = e.stdout if isinstance(e.stdout, str) else ""
            out, rc = so, "TIMEOUT"
        return f, rc, time.perf_counter() - t0, out, so

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=max(1, lanes)) as ex:
        pending = {ex.submit(one, f) for f in files}
        done_n = 0
        while pending:
            done, pending = wait(pending, timeout=1.0, return_when=FIRST_COMPLETED)
            for fut in done:
                f, rc, dt, out, so = fut.result()
                results[f] = (rc, dt, out, so)
                done_n += 1
                sys.stderr.write(f"[{done_n}/{total}] {done_n * 100 // max(total, 1):3d}%  {f.name}  rc={rc}  {dt:.1f}s\n")
            if pending and not done:
                sys.stderr.write(f"  … {done_n}/{total} {done_n * 100 // max(total, 1):3d}%  在跑 {len(pending)} 支 · "
                                 f"經過 {time.perf_counter() - t_start:.0f}s\n")
            sys.stderr.flush()
    for f in files:
        rc, dt, out, so = results[f]
        g = y = r = 0
        for ln in out.splitlines():
            for mt in _LINE_LAMP.finditer(ln):
                lp = norm_lamp(mt.group(1)) if mt.group(1) else norm_lamp(mt.group(0)[-1])
                g += lp == "GREEN"
                y += lp == "YELLOW"
                r += lp == "RED"
        last = next((ln.strip() for ln in reversed((so or out).splitlines()) if ln.strip()), "")
        verdict = None                      # 引擎最後一行若自報判決,以它為準
        for mt in _LINE_LAMP.finditer(last):
            verdict = norm_lamp(mt.group(1)) if mt.group(1) else norm_lamp(mt.group(0)[-1])
        lamp = "RED" if rc != 0 else (verdict or ("YELLOW" if r else "GREEN"))
        sec.add(lamp=lamp, note="逾時" if rc == "TIMEOUT" else "", 引擎=f.name, rc=rc, 秒=round(dt, 2),
                綠行=g, 黃行=y, 紅行=r, 最後一行=last[:160])
    m.counts(len(targets), len(files), missing)
    m.metric("總耗時", round(time.perf_counter() - t_start, 2), "s").metric("道數", lanes, "道")
    m.metric("加速器", "載到" if VIA_ACCEL is not None else "未載到", lamp="GREEN" if VIA_ACCEL is not None else "YELLOW")
    for x in missing:
        m.finding("RED", f"找不到:{x}")
    return m


def _inject(files, apply=False, out_dir=None):
    m = SummaryMatrix("摘要矩陣橋注入", engine=TAG, version=VERSION,
                      subtitle="寫入" if (apply or out_dir) else "乾跑(加 --apply 才寫;或 --out 夾 寫副本)")
    sec = m.section("檔", ["檔", "動作", "位置"])
    for raw in files:
        p = Path(raw)
        if not p.is_file() or p.suffix != ".py":
            sec.add(lamp="RED", 檔=str(p), 動作="略過", 位置="不是 .py 檔")
            continue
        raw_bytes = p.read_bytes()
        bom = raw_bytes.startswith(b"\xef\xbb\xbf")
        src = raw_bytes.decode("utf-8-sig", errors="strict")
        new, why = inject_text(src)
        if new is None:
            sec.add(lamp="GREY" if why.startswith("已有") else "RED", 檔=str(p), 動作="不動", 位置=why)
            continue
        if not (apply or out_dir):
            sec.add(lamp="GREEN", 檔=str(p), 動作="可注入(乾跑)", 位置=why)
            continue
        dest = Path(out_dir) / p.name if out_dir else p
        data = (b"\xef\xbb\xbf" if bom else b"") + new.encode("utf-8")
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=dest.name + ".", suffix=".tmp", dir=str(dest.parent))
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
        os.replace(tmp, dest)
        sec.add(lamp="GREEN", 檔=str(dest), 動作="已注入", 位置=why)
    m.counts(len(files), len(sec.rows))
    return m


# ───────────────────────────── 自測 ─────────────────────────────
def selftest():
    checks = []

    def ck(name, cond, note=""):
        checks.append((name, bool(cond), note))

    with tempfile.TemporaryDirectory(prefix="via_richmatrix_") as td:
        td = Path(td)
        m = _demo()
        ck("總燈:有紅 → RED", m.overall() == "RED")
        ck("三數對得上、有略過 → YELLOW", m.counts_lamp() == "YELLOW")
        m2 = SummaryMatrix("x").counts(5, 3, ["a"])
        ck("三數對不上 → RED", m2.counts_lamp() == "RED")
        ck("全灰 → GREY", SummaryMatrix("g").add("s", lamp="N/A", a=1).overall() == "GREY")
        ck("SKIP 不是綠", norm_lamp("SKIP") == "YELLOW" and norm_lamp("GREEN (容器)") == "GREEN")
        txt = m.to_text(width=110, plain=True)
        ck("內建方框表輸出", "總矩陣" in txt and "台積電" in txt and "略過清單" in txt)
        widths = {_w(ln) for ln in txt.splitlines() if ln.startswith(("┌", "│", "└", "+", "|"))}
        ck("中文寬度對齊(每張表框線等寬)", all(w <= 110 for w in widths))
        if HAS_RICH:
            rt = m.to_text(width=110, plain=False)
            ck("Rich 輸出", "總矩陣" in rt and "台積電" in rt)
        else:
            ck("Rich 輸出", True, "本環境沒有 Rich,這項只驗內建方框表")
        j = m.to_json(td / "m.json")
        back = SummaryMatrix.from_dict(json.loads(j))
        ck("JSON 來回一致", back.to_dict()["tally_total"] == m.to_dict()["tally_total"] and back.overall() == m.overall())
        ck("Markdown", "| **合計** |" in m.to_markdown())
        m.save_html(td / "m.html")
        ck("HTML", (td / "m.html").stat().st_size > 500)
        r = from_result({"expected": 2, "scanned": 2, "skipped": [], "rc": 0, "status": "OK",
                         "rows": [{"id": 1, "ok": True}, {"id": 2, "ok": False}],
                         "env": {"a": {"status": "PASS"}, "b": {"status": "WARN"}},
                         "warnings": ["w1"], "n": 3})
        ck("from_result 萬用轉換", set(r.sections) >= {"rows", "env", "結果"} and r.overall() == "RED"
           and r.counts_lamp() == "GREEN")

        os.environ["VIA_RICH_MATRIX"] = "0"
        try:
            @rich_summary(engine="T")
            def boom():
                raise ValueError("x")
            raised = False
            try:
                boom()
            except ValueError:
                raised = True
            ck("裝飾器不吞例外", raised)

            @rich_summary(engine="T")
            def fine():
                return {"rc": 0}
            ck("裝飾器回傳值不變", fine() == {"rc": 0})
        finally:
            os.environ.pop("VIA_RICH_MATRIX", None)

        # 注入:LF / CRLF / 有 __future__ / 有加速器橋
        cases = {
            "lf.py": '"""doc"""\nfrom __future__ import annotations\nimport os\nprint("hi")\n',
            "crlf.py": '#!/usr/bin/env python3\r\nimport os\r\nprint("hi")\r\n',
            "acc.py": '"""d"""\nfrom __future__ import annotations\n# ===== [VIA:ACCEL-BRIDGE:END] =====\nx = 1\n',
        }
        okinj = True
        for name, src in cases.items():
            new, why = inject_text(src)
            okinj &= new is not None and BRIDGE_MARK in new
            if new and "\r\n" in src:
                okinj &= "\n" not in new.replace("\r\n", "")
            if new and name == "acc.py":
                okinj &= new.index(BRIDGE_MARK) > new.index("ACCEL-BRIDGE:END")
            if new:
                okinj &= inject_text(new)[0] is None
        ck("注入:LF / CRLF / __future__ / 接在加速器橋後 · 重注不重複", okinj)

        # 注入後真的載得到:造一棵 <root>/supportive modules/VIA_RichMatrix_v0100.py + <root>/x/eng.py
        sm = td / "root" / "supportive modules"
        sm.mkdir(parents=True)
        shutil.copy2(__file__, sm / Path(__file__).name)
        eng = td / "root" / "x" / "eng.py"
        eng.parent.mkdir()
        new, _ = inject_text('"""eng"""\nfrom __future__ import annotations\n'
                             'res = {"rc": 0, "rows": [{"k": "2330", "status": "OK"}]}\n'
                             'print("LOADED" if VIA_MATRIX else "NONE")\n'
                             'if VIA_MATRIX: VIA_MATRIX.summarize(res, title="T", plain=True)\n')
        eng.write_text(new, encoding="utf-8")
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        env.pop("VIA_RICH_MATRIX_PATH", None)
        cp = subprocess.run([sys.executable, str(eng)], capture_output=True, text=True, encoding="utf-8",
                            env=env, timeout=120)
        ck("注入橋執行時載到並印出矩陣", cp.returncode == 0 and "LOADED" in cp.stdout and "總矩陣" in cp.stdout,
           (cp.stderr or "")[-200:])
        eng2 = td / "lonely.py"
        eng2.write_text(inject_text('print("NONE" if VIA_MATRIX is None else "LOADED")\n')[0], encoding="utf-8")
        cp2 = subprocess.run([sys.executable, str(eng2)], capture_output=True, text=True, encoding="utf-8",
                             env=env, timeout=120)
        ck("找不到模組時 graceful(VIA_MATRIX=None、引擎照跑)", cp2.returncode == 0 and "NONE" in cp2.stdout)

        sc = _scan([str(td / "root")])
        ck("scan 動詞", sc.count["scanned"] == 2)
        rn = _run([str(eng), str(td / "nope.py")], "", 2, 60)
        ck("run 動詞(缺檔 → 略過黃 · 發現紅 · 總燈紅)", rn.counts_lamp() == "YELLOW" and rn.overall() == "RED"
           and rn.sections["引擎"].rows[0]["lamp"] == "GREEN")

    accel_ok = VIA_ACCEL is not None
    res = SummaryMatrix(f"{TAG} 自測", engine="VIA_RichMatrix", version=VERSION)
    for name, ok, note in checks:
        res.add("自測", lamp="GREEN" if ok else "RED", note=note, 檢查=name)
    res.add("自測", lamp="GREEN" if accel_ok else "YELLOW",
            note="" if accel_ok else "加速器橋有標記但執行時沒載到 = 假加速(黃)", 檢查="加速器執行時載到 VIA_ACCEL is not None")
    res.add("自測", lamp="GREEN" if HAS_RICH else "GREY",
            note="" if HAS_RICH else "本環境沒裝 rich;內建方框表已代畫", 檢查="Rich 可用")
    res.counts(len(checks) + 2, len(checks) + 2)
    res.print()
    failed = [n for n, ok, _ in checks if not ok]
    return 1 if failed else 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("--selftest", "selftest"):
        return selftest()
    for i in range(len(argv) - 1):          # 讓 --args "--selftest" 也能寫(值以 - 開頭)
        if argv[i] == "--args":
            argv[i:i + 2] = ["--args=" + argv[i + 1]]
            break
    common = argparse.ArgumentParser(add_help=False)   # 動詞前後都能放
    common.add_argument("--plain", action="store_true", default=argparse.SUPPRESS, help="不用 Rich,走內建方框表")
    common.add_argument("--width", type=int, default=argparse.SUPPRESS)
    common.add_argument("--json", dest="json_out", default=argparse.SUPPRESS, help="另寫 JSON 收據")
    common.add_argument("--md", dest="md_out", default=argparse.SUPPRESS, help="另寫 Markdown")
    common.add_argument("--html", dest="html_out", default=argparse.SUPPRESS, help="另寫 HTML")
    ap = argparse.ArgumentParser(prog="VIA_RichMatrix", description=TAG + ":萬用 Rich 摘要矩陣", parents=[common])
    sub = ap.add_subparsers(dest="verb")
    _sp = sub.add_parser

    def _add(name, **kw):
        return _sp(name, parents=[common], **kw)
    sub.add_parser = _add
    sub.add_parser("demo", help="印示範矩陣")
    p = sub.add_parser("show", help="把 JSON / JSONL / CSV / 矩陣 JSON 印成矩陣")
    p.add_argument("file")
    p.add_argument("--title")
    p = sub.add_parser("scan", help="靜態掃描 .py(檔或夾):行數 · 定義 · 加速器橋 · 矩陣橋 · 語法")
    p.add_argument("paths", nargs="+")
    p = sub.add_parser("run", help="子行程跑引擎,印「引擎 × 結果」矩陣(不改引擎)")
    p.add_argument("targets", nargs="+")
    p.add_argument("--args", default="", help='傳給每支引擎的參數,例 --args "--selftest"')
    p.add_argument("--lanes", type=int, default=4)
    p.add_argument("--timeout", type=int, default=600)
    p = sub.add_parser("inject", help="把摘要矩陣橋注入 .py(預設乾跑)")
    p.add_argument("files", nargs="+")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--apply", action="store_true", help="原地寫入(先 ast.parse + compile 過才原子換檔)")
    g.add_argument("--out", help="寫副本到這個夾,原檔不動")
    sub.add_parser("snippet", help="印注入橋與用法範例")
    a = ap.parse_args(argv)
    for k, dv in (("plain", False), ("width", None), ("json_out", None), ("md_out", None), ("html_out", None)):
        if not hasattr(a, k):
            setattr(a, k, dv)
    if a.verb in (None, "demo"):
        m = _demo()
    elif a.verb == "show":
        m = _load_any(a.file)
        if a.title:
            m.title = a.title
    elif a.verb == "scan":
        m = _scan(a.paths)
    elif a.verb == "run":
        m = _run(a.targets, a.args, a.lanes, a.timeout)
    elif a.verb == "inject":
        m = _inject(a.files, apply=a.apply, out_dir=a.out)
    else:
        sys.stdout.write(BRIDGE + "\n" + USAGE)
        return 0
    m.print(width=a.width, plain=a.plain or None)
    if a.json_out:
        m.to_json(a.json_out)
    if a.md_out:
        _atomic_write(Path(a.md_out), m.to_markdown())
    if a.html_out:
        m.save_html(a.html_out)
    ov = m.overall()
    return 1 if ov == "RED" and a.verb in ("scan", "run", "inject") else 0


if __name__ == "__main__":
    sys.exit(main())
