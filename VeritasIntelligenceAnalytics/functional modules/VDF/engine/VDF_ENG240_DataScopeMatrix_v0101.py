#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG240_DataScopeMatrix v0101 — 薄尾(v0100 一字不動):輸出項目參數「分類別 × 分引擎」矩陣 · 輸出 DataFrame 依矩陣顯示 · 資料異動全景

操作員 2026-11-29:「全景式檢視任何資料進行異動 · 將 VDF 輸出項目參數分類別分引擎矩陣顯示 · 將輸出 DATAFRAME 依照矩陣顯示」。
新動詞(其餘照 v0100:run · --selftest):
  outputs  [--home 夾] [--json]        VDF 資料平面冊的每個輸出(MDL020 尾版 book_outputs)排成矩陣:
           類別 = 資料平面冊自己標的族群(G-PRICE · G-CHIP …)· 引擎 = 冊上的 writers(另列表頭冊的 owner,兩冊不一致照實標)
           · 參數 = 表頭冊(VIA_Output_Header_SSOT 尾版,只讀)的欄名 · 型別 · 鍵 · 必填 · min_rows。
           找得到資料家才實測(唯讀 DESCRIBE + 列數,判法沿用 VDF_SystemManager 的 measure / judge —— 同一把尺);
           庫照 VDF 資料家律往下找(庫散在子夾也找得到)。只寫 schema 與計數,不寫任何資料值。
           → VIA_Reports/vdf/datamatrix/VDF_OutputMatrix_latest.json · .csv · .html(+ 帶時間的快照)
  frames   [--home 夾] [--limit 20]    依同一張矩陣的順序,把每個輸出的前 N 列畫成本機 HTML(欄序照表頭冊;缺的欄標出來)。
           資料值只寫進本機頁 VIA_Reports/vdf/datamatrix/VDF_OutputFrames_latest.html(VIA_Reports 不進 git);
           主控台只印每張的列 × 欄,不印任何值(資料邊界:市場資料不離開本機)。
  panorama [--home 夾] [--fetch-home 夾] [--lake 夾] [--start 日]
           資料異動全景:跑一次 v0100 的範圍矩陣(全部表)+ 輸出矩陣 → 存帶時間的快照 → 自動跟上一份快照比:
           每張表的列數 · 起訖日 · 燈 有沒有變 · 新出現 / 不見的表 · 輸出表的欄位增減 / 型別變。
           任何改資料的動作(修補 · 擷取 · 遷移)前後各跑一次,第二次印的就是這次異動的全景。
           → VDF_DataChange_latest.json · .html;三數(應比 / 已比 / 略過)對不上 = 紅。
只讀(不寫庫、不刪資料、不出網)。不 import 別的系統。
用法:py VDF_ENG240_DataScopeMatrix_v0101.py outputs | frames | panorama | run | --selftest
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
# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(批115 VDF 全導入令;graceful 零行為變更) =====
VIA_NET_TOOL_PATH = None
try:
    from pathlib import Path as _nb_Path
    _nb_p = _nb_Path(__file__).resolve()
    while _nb_p.parent != _nb_p:
        _nb_dir = _nb_p / "supportive modules" / "network"
        if _nb_dir.exists():
            _nb_hits = sorted(_nb_dir.glob("via_net_unified_v*.py"))
            if _nb_hits:
                VIA_NET_TOOL_PATH = str(_nb_hits[-1])
            break
        _nb_p = _nb_p.parent
except Exception:  # noqa: BLE001
    VIA_NET_TOOL_PATH = None
# ===== [VIA:NET-BRIDGE:END] =====
# 本引擎只讀本機檔,不出網;網路橋照全樹令備著(graceful 未用)

import ast
import csv
import html
import importlib.util
import json
import os
import re
import shutil
import sys
import tempfile
import time
from pathlib import Path

STEM = "VDF_ENG240_DataScopeMatrix"
HERE = Path(__file__).resolve()
VERSION = "v" + HERE.stem.rsplit("_v", 1)[-1]
TAG = f"{STEM} {VERSION}"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + HERE.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
VIA = PRIOR.VIA
VDF = PRIOR.VDF
LAMP_ORDER = {"RED": 3, "YELLOW": 2, "NODATA": 2, "GRAY": 1, "GREEN": 0}


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _worst(lamps) -> str:
    lamps = [x for x in lamps if x]
    return max(lamps, key=lambda x: LAMP_ORDER.get(x, 1)) if lamps else "GRAY"


# ───────── VDF 自己的尺:管理器(表頭冊 · 資料平面冊 · measure / judge)─────────
_MGR = {}


def manager():
    """VDF_SystemManager 尾版(同系統);只拿它的唯讀函式,判法與 `outputs` 動詞同一把尺。"""
    if "m" not in _MGR:
        p = max(VDF.glob("VDF_SystemManager_v*.py"), key=_vnum)
        s = importlib.util.spec_from_file_location(p.stem + "_for_" + HERE.stem, p)
        m = importlib.util.module_from_spec(s)
        sys.modules[s.name] = m
        s.loader.exec_module(m)
        _MGR["m"] = m
    return _MGR["m"]


def books(root: Path | None = None) -> dict:
    """輸出清單(MDL020 book_outputs)+ 表頭冊。讀不到照實回空,不猜。"""
    root = VIA if root is None else root
    m = manager()
    tables, book_name = m.header_book(root)
    try:
        dp = m.dataplane(root)
        outs = list(dp.book_outputs())
        resolver = dp.P.resolve_home
    except Exception as e:  # noqa: BLE001 — 資料平面冊載不起來:照實
        outs, resolver = [], None
        book_name += f" · 資料平面冊讀不了:{type(e).__name__}"
    return {"outputs": outs, "tables": tables, "book": book_name, "resolve_home": resolver}


def resolve_home(arg, resolver) -> tuple:
    if arg:
        p = Path(arg)
        return (p, "--home 指定") if p.is_dir() else (None, f"--home {arg} 不在")
    if resolver is None:
        return None, "資料平面冊載不起來"
    try:
        h, why = resolver(None)
    except Exception as e:  # noqa: BLE001
        return None, f"資料家判法失敗:{type(e).__name__}"
    return (h, "VDF 資料家冊") if h is not None else (None, why)


def locate(o: dict, home: Path) -> Path | None:
    """庫 / 檔的實際位置:直接用 VDF_SystemManager 的正典 locate(MDL020 find_dbs · mega 優先 · 略過備份 / 自測 / 暫存),
    跟管理器 outputs 同一份庫(PR #791 Codex P2:不用範圍掃描那套「output_hub + 最大檔」的選法)。"""
    name = o.get("db") or o.get("file")
    if not name:
        return None
    return manager().locate(home, name)


def spec_cols(hit) -> list:
    return list((hit[1] if hit else {}).get("columns") or [])


def build_matrix(home_arg=None, root: Path | None = None, bk: dict | None = None) -> dict:
    bk = books(root) if bk is None else bk
    m = manager()
    idx = m.header_index(bk["tables"]) if bk["tables"] else {}
    home, why = resolve_home(home_arg, bk["resolve_home"])
    rows, skipped = [], []
    for o in bk["outputs"]:
        hit = m.match(o, idx) if idx else None
        spec = hit[1] if hit else {}
        owner = spec.get("owner")
        writers = list(o.get("writers") or [])
        cols = spec_cols(hit)
        r = {"id": o.get("id"), "category": o.get("group") or "—", "db": o.get("db"), "table": o.get("table") or o.get("file"),
             "file": o.get("file"), "writers": writers, "owner": owner, "header": hit[0] if hit else None,
             "params": [{"name": c.get("name"), "dtype": c.get("dtype"), "key": bool(c.get("key")), "required": bool(c.get("required"))} for c in cols],
             "min_rows": spec.get("min_rows"), "contract": "GREEN" if hit else ("YELLOW" if idx else "GRAY")}
        notes = []
        if not writers:
            notes.append("資料平面冊沒寫輸出引擎")
        if owner and writers and not any(str(owner).startswith(w) for w in writers):
            notes.append(f"兩冊不一致:writers {'/'.join(writers)} ≠ 表頭冊 owner {owner}")
        if home is None:
            r.update(measure="GRAY", why=why)
        else:
            path = locate(o, home)
            if path is None:
                r.update(measure="YELLOW", why=f"{o.get('db') or o.get('file')} 在資料家底下找不到(未擷取)")
            else:
                mm = m.measure(o, home)                    # 管理器自己再照同一個 locate 找庫,量到的就是 path 那份
                r["path"] = str(path)
                if mm.get("exists") is True:
                    r["rows"] = mm["rows"]
                    r["actual"] = [{"name": n, "dtype": t, "raw": raw} for n, t, raw in mm["columns"]]
                    if hit:
                        r["measure"], r["problems"] = m.judge(spec, mm)
                    else:
                        r["measure"], r["problems"] = "YELLOW", ["表頭冊沒有這張表"]
                    have = {a["name"] for a in r["actual"]}
                    r["extra_cols"] = [a["name"] for a in r["actual"] if a["name"] not in {p["name"] for p in r["params"]}]
                    r["missing_cols"] = [p["name"] for p in r["params"] if p["name"] not in have]
                else:
                    r.update(measure="YELLOW" if mm.get("exists") is False else "RED", why=mm.get("why"))
        r["notes"] = notes
        r["lamp"] = _worst([r["contract"], r["measure"]])
        rows.append(r)
    cats = {}
    for r in rows:
        c = cats.setdefault(r["category"], {"category": r["category"], "outputs": 0, "params": 0, "lamps": []})
        c["outputs"] += 1
        c["params"] += len(r["params"])
        c["lamps"].append(r["lamp"])
    for c in cats.values():
        c["lamp"] = _worst(c.pop("lamps"))
    engines = sorted({w for r in rows for w in r["writers"]} | ({"(冊上沒寫)"} if any(not r["writers"] for r in rows) else set()))
    pivot = {e: {c: [r["id"] for r in rows if r["category"] == c and (e in r["writers"] or (e == "(冊上沒寫)" and not r["writers"]))]
                 for c in cats} for e in engines}
    return {"tool": TAG, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "book": bk["book"],
            "home": str(home) if home else None, "home_why": why, "expected": len(bk["outputs"]), "listed": len(rows),
            "skipped": skipped, "lamp": _worst(r["lamp"] for r in rows) if rows else "GRAY",
            "categories": sorted(cats.values(), key=lambda c: c["category"]), "engines": engines, "pivot": pivot, "rows": rows}


# ───────── 頁面(色票照 VCGC 鎖站 kit,沿用 v0100 的 tokens)─────────
def _css(t: dict) -> str:
    return (f":root{{--bg:{t['bg']};--panel:{t['panel']};--fg:{t['fg']};--muted:{t['muted']};--accent:{t['accent']};--line:{t['line']};--row:{t['row']}}}"
            "body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 'Microsoft JhengHei','Segoe UI',sans-serif}"
            "main{max-width:1500px;margin:0 auto;padding-block:20px;padding-left:max(16px,env(safe-area-inset-left,0px));padding-right:max(16px,env(safe-area-inset-right,0px))}"
            "h1{color:var(--accent);font-size:22px;margin:0 0 4px}h2{color:var(--accent);font-size:16px;margin:22px 0 8px}"
            ".sub{color:var(--muted);font-size:12px}.scroll{overflow-x:auto;background:var(--panel);border:1px solid var(--line);border-radius:8px}"
            "table{border-collapse:collapse;width:100%;font-size:12.5px}th,td{padding:5px 8px;border-bottom:1px solid var(--line);text-align:left;white-space:nowrap}"
            "th{background:var(--row);color:var(--accent);position:sticky;top:0}tbody tr:nth-child(even){background:var(--row)}"
            "td.note{white-space:normal;color:var(--muted);min-width:220px}.chip{display:inline-block;border-radius:10px;padding:0 8px;font-size:11px;font-weight:600}"
            "details{margin:8px 0}summary{cursor:pointer;padding:6px 0;color:var(--accent);font-weight:600}.k{font-weight:700}.miss{color:var(--muted);text-decoration:line-through}")


def _chip(t, lamp):
    lampc = {"GREEN": ("g_bg", "green"), "YELLOW": ("y_bg", "yellow"), "RED": ("r_bg", "red"), "NODATA": ("row", "muted"), "GRAY": ("row", "muted")}
    bgk, fgk = lampc.get(lamp, ("row", "muted"))
    return f'<span class="chip" style="background:{t[bgk]};color:{t[fgk]}">{html.escape(str(lamp))}</span>'


def matrix_page(res: dict, path: Path) -> Path:
    t, e = PRIOR.tokens(), html.escape
    cats = "".join(f"<tr><td>{_chip(t, c['lamp'])}</td><td>{e(c['category'])}</td><td>{c['outputs']}</td><td>{c['params']}</td></tr>" for c in res["categories"])
    head = "".join(f"<th>{e(c['category'])}</th>" for c in res["categories"])
    piv = "".join(f"<tr><td>{e(en)}</td>" + "".join(f"<td>{e(' · '.join(res['pivot'][en][c['category']]))}</td>" for c in res["categories"]) + "</tr>"
                  for en in res["engines"])
    det = []
    for c in res["categories"]:
        body = []
        for r in (x for x in res["rows"] if x["category"] == c["category"]):
            ps = " ".join(f"<span class='{'k' if p['key'] else ''}{' miss' if p['name'] in (r.get('missing_cols') or []) else ''}'>"
                          f"{e(p['name'])}{'*' if p['required'] else ''}:{e(str(p['dtype']))}</span>" for p in r["params"]) or "—"
            extra = " ".join(e(x) for x in r.get("extra_cols") or [])
            body.append(f"<tr><td>{_chip(t, r['lamp'])}</td><td>{e(str(r['id']))}</td><td>{e(str(r['table']))}</td><td>{e(str(r.get('db') or r.get('file') or ''))}</td>"
                        f"<td>{e(' / '.join(r['writers']) or '—')}</td><td>{e(str(r.get('owner') or '—'))}</td><td>{len(r['params'])}</td>"
                        f"<td>{PRIOR._n(r.get('rows'))}</td><td>{_chip(t, r['contract'])} {_chip(t, r['measure'])}</td>"
                        f"<td class='note'>{ps}{('<br>實際多出:' + extra) if extra else ''}</td>"
                        f"<td class='note'>{e(' · '.join((r.get('problems') or []) + r['notes'] + ([r['why']] if r.get('why') else [])))}</td></tr>")
        det.append(f"<details open><summary>{_chip(t, c['lamp'])} {e(c['category'])} · {c['outputs']} 個輸出 · {c['params']} 個參數</summary><div class='scroll'><table>"
                   "<thead><tr><th>燈</th><th>號</th><th>表</th><th>庫 / 檔</th><th>引擎(資料平面冊)</th><th>owner(表頭冊)</th><th>參數</th><th>列數</th>"
                   f"<th>契約 · 實測</th><th>參數(粗體 = 鍵 · * = 必填 · 刪除線 = 庫裡沒有)</th><th>說明</th></tr></thead><tbody>{''.join(body)}</tbody></table></div></details>")
    doc = (f"<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
           f"<title>VDF 輸出參數矩陣</title><style>{_css(t)}</style></head><body><main>"
           f"<h1>VDF 輸出參數矩陣 {_chip(t, res['lamp'])}</h1><div class='sub'>{e(TAG)} · {e(res['at'])} · 表頭冊 {e(res['book'])} · 資料家 {e(str(res['home'] or res['home_why']))}"
           f" · 應列 {res['expected']} · 已列 {res['listed']} · 略過 {len(res['skipped'])} · 色票 {e(t['_source'])}</div>"
           "<p class='sub'>只有 schema 與計數(欄名 · 型別 · 鍵 · 列數),沒有任何資料值。資料值在本機的 VDF_OutputFrames_latest.html。</p>"
           f"<h2>① 類別彙總</h2><div class='scroll'><table><thead><tr><th>燈</th><th>類別</th><th>輸出</th><th>參數</th></tr></thead><tbody>{cats}</tbody></table></div>"
           f"<h2>② 引擎 × 類別</h2><div class='scroll'><table><thead><tr><th>引擎</th>{head}</tr></thead><tbody>{piv}</tbody></table></div>"
           "<h2>③ 逐輸出參數(依類別)</h2>" + "".join(det) + "</main></body></html>")
    path.write_text(doc, encoding="utf-8")
    return path


def write_matrix(res: dict, out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    for name in (f"VDF_OutputMatrix_{_uniq(res['at'])}.json", "VDF_OutputMatrix_latest.json"):
        (out / name).write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    with (out / "VDF_OutputMatrix_latest.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["lamp", "category", "id", "table", "db", "writers", "owner", "param", "dtype", "key", "required", "in_db", "rows", "contract", "measure"])
        for r in res["rows"]:
            missing = set(r.get("missing_cols") or [])
            for p in r["params"] or [{"name": "", "dtype": "", "key": False, "required": False}]:
                w.writerow([r["lamp"], r["category"], r["id"], r["table"], r.get("db") or r.get("file"), "/".join(r["writers"]), r.get("owner") or "",
                            p["name"], p["dtype"], p["key"], p["required"], "" if "actual" not in r else p["name"] not in missing,
                            r.get("rows", ""), r["contract"], r["measure"]])
    return {"json": out / "VDF_OutputMatrix_latest.json", "csv": out / "VDF_OutputMatrix_latest.csv",
            "html": matrix_page(res, out / "VDF_OutputMatrix_latest.html")}


# ───────── DataFrame 依矩陣顯示(值只進本機頁)─────────
def frames(res: dict, out: Path, limit: int = 20) -> dict:
    import duckdb
    t, e = PRIOR.tokens(), html.escape
    shapes, parts = [], []
    for c in res["categories"]:
        sec = []
        for r in (x for x in res["rows"] if x["category"] == c["category"]):
            path = r.get("path")
            if not path or r.get("rows") is None:                  # 沒找到庫 / 庫在但表還沒擷取:照矩陣判灰,不去讀
                why = r.get("why") or "; ".join(r.get("problems") or []) or "沒有實測"
                shapes.append({"id": r["id"], "state": "GRAY", "why": why})
                sec.append(f"<h3>{e(str(r['id']))} {e(str(r['table']))} · {_chip(t, 'GRAY')} {e(why)}</h3>")
                continue
            try:
                con = duckdb.connect(path, read_only=True) if r.get("db") else duckdb.connect()
                try:
                    src = PRIOR._q(r["table"]) if r.get("db") else f"read_parquet({PRIOR._lit(path)})"
                    cur = con.execute(f"SELECT * FROM {src} LIMIT {int(limit)}")
                    names = [d[0] for d in cur.description]
                    data = cur.fetchall()
                finally:
                    con.close()
            except Exception as exc:  # noqa: BLE001 — 讀不了照實記
                shapes.append({"id": r["id"], "state": "RED", "why": f"{type(exc).__name__}: {' '.join(str(exc).split())[:120]}"})
                sec.append(f"<h3>{e(str(r['id']))} {e(str(r['table']))} · {_chip(t, 'RED')} 讀不了</h3>")
                continue
            order = [p["name"] for p in r["params"] if p["name"] in names] + [n for n in names if n not in {p["name"] for p in r["params"]}]
            miss = [p["name"] for p in r["params"] if p["name"] not in names]
            pos = {n: i for i, n in enumerate(names)}
            hd = "".join(f"<th>{e(n)}</th>" for n in order) + "".join(f"<th class='miss'>{e(n)}</th>" for n in miss)
            bd = "".join("<tr>" + "".join(f"<td>{e('' if row[pos[n]] is None else str(row[pos[n]]))}</td>" for n in order)
                         + "".join("<td class='miss'>—</td>" for _ in miss) + "</tr>" for row in data)
            shapes.append({"id": r["id"], "state": "OK", "rows_shown": len(data), "cols": len(names), "missing": len(miss)})
            sec.append(f"<h3>{e(str(r['id']))} {e(str(r['table']))} · 前 {len(data)} 列 · {len(names)} 欄{(' · 缺 ' + str(len(miss)) + ' 欄') if miss else ''}</h3>"
                       f"<div class='scroll'><table><thead><tr>{hd}</tr></thead><tbody>{bd}</tbody></table></div>")
        parts.append(f"<h2>{_chip(t, c['lamp'])} {e(c['category'])}</h2>" + "".join(sec))
    doc = (f"<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
           f"<title>VDF 輸出資料框</title><style>{_css(t)}h3{{font-size:14px;margin:14px 0 6px}}</style></head><body><main>"
           f"<h1>VDF 輸出資料框(依參數矩陣)</h1><div class='sub'>{e(TAG)} · {e(res['at'])} · 每張前 {int(limit)} 列 · 本機頁,不上傳</div>"
           + "".join(parts) + "</main></body></html>")
    out.mkdir(parents=True, exist_ok=True)
    page = out / "VDF_OutputFrames_latest.html"
    page.write_text(doc, encoding="utf-8")
    return {"page": page, "shapes": shapes}


# ───────── 資料異動全景 ─────────
def _scope_key(r: dict) -> str:
    return f"{r.get('source')}|{r.get('db')}|{r.get('table')}"


def diff(prev: dict | None, cur: dict) -> dict:
    """prev / cur = {"scope": v0100 scan 的 rows, "outputs": 輸出矩陣 rows}。只比計數與 schema。"""
    if not prev:
        return {"base": None, "expected": 0, "compared": 0, "skipped": [], "changes": [], "lamp": "GRAY", "why": "第一份快照,沒有可比的前一份"}
    a = {_scope_key(r): r for r in prev.get("scope") or []}
    b = {_scope_key(r): r for r in cur.get("scope") or []}
    changes = []
    for k in sorted(set(a) | set(b)):
        x, y = a.get(k), b.get(k)
        if x is None:
            changes.append({"what": "新表", "key": k, "rows": y.get("rows")})
        elif y is None:
            changes.append({"what": "不見", "key": k, "rows": x.get("rows")})
        else:
            d = {f: (x.get(f), y.get(f)) for f in ("rows", "min_date", "max_date", "lamp") if x.get(f) != y.get(f)}
            if d:
                changes.append({"what": "變動", "key": k, **{f: {"前": v[0], "後": v[1]} for f, v in d.items()}})
    oa = {r["id"]: r for r in prev.get("outputs") or []}
    ob = {r["id"]: r for r in cur.get("outputs") or []}
    for i in sorted(set(oa) - set(ob)):                     # 輸出本身也比:多了 / 少了 / 列數 / 量測狀態(不只靠範圍表)
        changes.append({"what": "輸出不見", "key": f"{i} {oa[i].get('table')}", "rows": oa[i].get("rows")})
    for r in cur.get("outputs") or []:
        o = oa.get(r["id"])
        if not o:
            changes.append({"what": "新輸出", "key": f"{r['id']} {r.get('table')}", "rows": r.get("rows")})
            continue
        d = {f: {"前": o.get(f), "後": r.get(f)} for f in ("rows", "measure", "lamp") if o.get(f) != r.get(f)}
        if d:
            changes.append({"what": "輸出變動", "key": f"{r['id']} {r.get('table')}", **d})
        ca = {c["name"]: c.get("raw") or c["dtype"] for c in o.get("actual") or []}   # 比原始 DuckDB 型別(INTEGER→BIGINT · DECIMAL 精度也算變)
        cb = {c["name"]: c.get("raw") or c["dtype"] for c in r.get("actual") or []}
        if ca and cb and ca != cb:
            changes.append({"what": "欄位", "key": f"{r['id']} {r['table']}", "加": sorted(set(cb) - set(ca)), "減": sorted(set(ca) - set(cb)),
                            "型別": {n: [ca[n], cb[n]] for n in set(ca) & set(cb) if ca[n] != cb[n]}})
    exp = len(set(a) | set(b)) + len(set(oa) | set(ob))
    comp = len(set(a) & set(b)) + len(set(a) ^ set(b)) + len(set(oa) & set(ob)) + len(set(oa) ^ set(ob))
    return {"base": prev.get("at"), "expected": exp, "compared": comp, "skipped": [], "changes": changes,
            "lamp": "RED" if comp != exp else ("YELLOW" if changes else "GREEN")}


def _uniq(at: str) -> str:
    """快照檔名:UTC 秒 + 奈秒序號(同一秒多次也不互蓋;字串排序 = 時間順序)(PR #791 Codex P2)。"""
    return at.replace("-", "").replace(":", "") + f"_{time.time_ns():020d}"


def _snapshots(out: Path) -> list:
    return sorted(out.glob("VDF_DataChange_snap_*.json"))


def panorama(home_arg=None, fetch_home=None, lake=None, start=None, out: Path | None = None, scope: dict | None = None,
             matrix: dict | None = None) -> dict:
    out = PRIOR.out_dir() if out is None else out
    out.mkdir(parents=True, exist_ok=True)
    if scope is None:
        scope = PRIOR.scan(Path(fetch_home or PRIOR.default_home()), Path(lake or (VIA / "VIA_Reports" / "vdf_lake")), start or PRIOR.DEFAULT_START)
        PRIOR.write_all(scope, out, True)
    matrix = build_matrix(home_arg) if matrix is None else matrix
    at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    cur = {"at": at, "scope": [{k: r.get(k) for k in ("source", "db", "table", "rows", "min_date", "max_date", "lamp", "category")} for r in scope.get("rows") or []],
           "outputs": [{k: r.get(k) for k in ("id", "table", "actual", "rows", "lamp", "measure")} for r in matrix["rows"]]}
    snaps = _snapshots(out)
    prev = json.loads(snaps[-1].read_text(encoding="utf-8")) if snaps else None
    d = diff(prev, cur)
    (out / f"VDF_DataChange_snap_{_uniq(at)}.json").write_text(json.dumps(cur, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    res = {"tool": TAG, "at": at, **d}
    (out / "VDF_DataChange_latest.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    t, e = PRIOR.tokens(), html.escape
    body = "".join(f"<tr><td>{e(c['what'])}</td><td>{e(c['key'])}</td><td class='note'>{e(json.dumps({k: v for k, v in c.items() if k not in ('what', 'key')}, ensure_ascii=False))}</td></tr>"
                   for c in d["changes"]) or "<tr><td colspan=3>沒有變動</td></tr>"
    (out / "VDF_DataChange_latest.html").write_text(
        f"<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>VDF 資料異動全景</title><style>{_css(t)}</style></head><body><main><h1>VDF 資料異動全景 {_chip(t, d['lamp'])}</h1>"
        f"<div class='sub'>{e(TAG)} · 前 {e(str(d['base']))} → 後 {e(at)} · 應比 {d['expected']} · 已比 {d['compared']} · 略過 {len(d['skipped'])} · 只有計數與 schema</div>"
        f"<div class='scroll'><table><thead><tr><th>類</th><th>表</th><th>前 → 後</th></tr></thead><tbody>{body}</tbody></table></div></main></body></html>", encoding="utf-8")
    res["matrix"], res["scope_lamp"] = matrix, scope.get("lamp")
    return res


# ───────── 指令 ─────────
def _opt(args, name, default=None):
    return args[args.index(name) + 1] if name in args and args.index(name) + 1 < len(args) else default


def _print_matrix(res: dict) -> None:
    print(f"[{TAG}] outputs {res['lamp']} · 表頭冊 {res['book']} · 應列 {res['expected']} · 已列 {res['listed']} · 略過 {len(res['skipped'])}"
          f" · 資料家 {res['home'] or res['home_why']}", flush=True)
    for c in res["categories"]:
        print(f"  {c['lamp']:<7}{c['category']:<12}輸出 {c['outputs']:>2} · 參數 {c['params']:>3}", flush=True)
        for r in (x for x in res["rows"] if x["category"] == c["category"]):
            extra = " · ".join((r.get("problems") or []) + r["notes"] + ([r["why"]] if r.get("why") else []))
            print(f"    {r['lamp']:<7}{r['id']:<7}{str(r['table'])[:28]:<29}引擎 {'/'.join(r['writers']) or '—':<24}參數 {len(r['params']):>2}"
                  f" · 列 {PRIOR._n(r.get('rows')):>10}{(' · ' + extra[:120]) if extra else ''}", flush=True)


def cmd(args: list) -> int:
    verb = args[0]
    if verb == "outputs":
        res = build_matrix(_opt(args, "--home"))
        files = write_matrix(res, Path(_opt(args, "--out") or PRIOR.out_dir()))
        if "--json" in args:
            print(json.dumps({k: v for k, v in res.items() if k != "rows"}, ensure_ascii=False, indent=1, default=str))
        else:
            _print_matrix(res)
            for k, p in files.items():
                print(f"  {k}: {p}", flush=True)
        return {"GREEN": 0, "RED": 1}.get(res["lamp"], 2)
    if verb == "frames":
        res = build_matrix(_opt(args, "--home"))
        fr = frames(res, Path(_opt(args, "--out") or PRIOR.out_dir()), int(_opt(args, "--limit", 20)))
        ok = sum(1 for s in fr["shapes"] if s["state"] == "OK")
        print(f"[{TAG}] frames · 應畫 {len(res['rows'])} · 已畫 {ok} · 略過 {len(res['rows']) - ok}(只印列 × 欄,值只在本機頁)", flush=True)
        for s in fr["shapes"]:
            print(f"  {s['id']:<7}{s['state']:<5}" + (f"{s['rows_shown']} 列 × {s['cols']} 欄{(' · 缺 ' + str(s['missing']) + ' 欄') if s['missing'] else ''}"
                                                   if s["state"] == "OK" else s.get("why", "")), flush=True)
        print(f"  page: {fr['page']}", flush=True)
        return 0 if ok == len(res["rows"]) else 2
    if verb == "panorama":
        res = panorama(_opt(args, "--home"), _opt(args, "--fetch-home"), _opt(args, "--lake"), _opt(args, "--start"),
                       Path(_opt(args, "--out")) if _opt(args, "--out") else None)
        print(f"[{TAG}] panorama {res['lamp']} · 前 {res['base']} → 後 {res['at']} · 應比 {res['expected']} · 已比 {res['compared']} · 略過 {len(res['skipped'])}"
              f" · 變動 {len(res['changes'])} · 範圍矩陣 {res['scope_lamp']} · 輸出矩陣 {res['matrix']['lamp']}", flush=True)
        for c in res["changes"][:40]:
            print(f"  {c['what']:<4}{c['key'][:70]:<71}{json.dumps({k: v for k, v in c.items() if k not in ('what', 'key')}, ensure_ascii=False)[:160]}", flush=True)
        if res.get("why"):
            print(f"  {res['why']}", flush=True)
        return {"GREEN": 0, "GRAY": 0, "RED": 1}.get(res["lamp"], 2)
    return PRIOR.main(args)


# ───────── 自測(暫存夾造資料;不吃本機狀態)─────────
def selftest() -> int:
    import duckdb
    rc0 = PRIOR.selftest()
    ok = []

    def ck(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)
    print(f"=== {TAG} 薄尾自測(輸出矩陣 · 資料框 · 異動全景;暫存夾具)===", flush=True)
    ck("⓪ 前版 v0100 自測照過", rc0 == 0)
    ck("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    td = Path(tempfile.mkdtemp(prefix="vdf240_v0101_"))
    try:
        home = td / "vdf_database"
        (home / "output_hub" / "mega").mkdir(parents=True)
        db = home / "output_hub" / "mega" / "fx_market.duckdb"
        con = duckdb.connect(str(db))
        con.execute("CREATE TABLE px(date DATE, ticker VARCHAR, close DOUBLE)")
        con.execute("INSERT INTO px VALUES ('2024-01-02','2330',600.0),('2024-01-03','2330',601.0)")
        con.execute("CREATE TABLE chip(date DATE, ticker VARCHAR)")
        con.close()
        tables = {"px": {"owner": "VDF_ENG900_Fx", "source": {"kind": "duckdb", "path": "x/fx_market.duckdb", "table": "px"},
                         "columns": [{"name": "date", "dtype": "date", "key": True, "required": True}, {"name": "ticker", "dtype": "str", "key": True, "required": True},
                                     {"name": "close", "dtype": "float", "required": True}, {"name": "volume", "dtype": "int"}], "min_rows": 1},
                  "chip": {"owner": "VDF_ENG901", "source": {"kind": "duckdb", "path": "x/fx_market.duckdb", "table": "chip"},
                           "columns": [{"name": "date", "dtype": "date", "key": True, "required": True}, {"name": "net", "dtype": "int", "required": True}]}}
        outs = [{"id": "OUT-A", "db": "fx_market.duckdb", "table": "px", "group": "G-PRICE", "writers": ["VDF_ENG900"]},
                {"id": "OUT-B", "db": "fx_market.duckdb", "table": "chip", "group": "G-CHIP", "writers": []},
                {"id": "OUT-C", "db": "nope.duckdb", "table": "zz", "group": "G-CHIP", "writers": ["VDF_ENG902"]},
                {"id": "OUT-D", "db": "fx_market.duckdb", "table": "not_yet", "group": "G-CHIP", "writers": ["VDF_ENG903"]}]
        bk = {"outputs": outs, "tables": tables, "book": "fixture", "resolve_home": None}
        mx = build_matrix(str(home), bk=bk)
        by = {r["id"]: r for r in mx["rows"]}
        ck("② 類別 × 引擎:兩類 · 引擎含 (冊上沒寫);應列 4 = 已列 4",
           [c["category"] for c in mx["categories"]] == ["G-CHIP", "G-PRICE"] and "(冊上沒寫)" in mx["engines"] and mx["expected"] == mx["listed"] == 4
           and mx["pivot"]["VDF_ENG900"]["G-PRICE"] == ["OUT-A"], mx["pivot"])
        ck("③ 庫在子夾(output_hub/mega)也找得到;判法同管理器:缺必填 net = 紅 · 缺非必填 volume = 黃",
           by["OUT-A"]["measure"] == "YELLOW" and by["OUT-A"]["missing_cols"] == ["volume"] and by["OUT-B"]["measure"] == "RED"
           and by["OUT-C"]["measure"] == "YELLOW" and "找不到" in by["OUT-C"]["why"], {k: (v["measure"], v.get("problems"), v.get("why")) for k, v in by.items()})
        ck("④ 兩冊不一致照實標:writers 空 → 『沒寫輸出引擎』",
           "資料平面冊沒寫輸出引擎" in by["OUT-B"]["notes"] and not by["OUT-A"]["notes"], by["OUT-B"]["notes"])
        legacy = home / "output_hub" / "old"
        legacy.mkdir(parents=True)
        con = duckdb.connect(str(legacy / "fx_market.duckdb"))
        con.execute("CREATE TABLE px(date DATE, ticker VARCHAR, close DOUBLE, volume BIGINT, pad VARCHAR)")
        con.executemany("INSERT INTO px VALUES (?,?,?,?,?)", [("2020-01-01", "x", 1.0, 1, "p" * 500)] * 400)
        con.close()
        mx_l = build_matrix(str(home), bk=bk)
        pa = {r["id"]: r for r in mx_l["rows"]}["OUT-A"]
        chk_mega = pa.get("path") == str(db) and pa.get("rows") == 2
        shutil.rmtree(legacy)
        ck("③b 子夾另有更大的舊副本 → 仍選 mega 那份(同管理器正典 locate)", chk_mega, (pa.get("path"), pa.get("rows")))
        no_home = build_matrix(str(td / "missing"), bk=bk)
        ck("⑤ 沒有資料家 → 實測 GRAY(不假綠)", all(r["measure"] == "GRAY" for r in no_home["rows"]) and no_home["lamp"] != "GREEN")
        out = td / "out"
        files = write_matrix(mx, out)
        js = files["json"].read_text(encoding="utf-8")
        csv_txt = files["csv"].read_text(encoding="utf-8-sig")
        ck("⑥ 矩陣檔(json · csv · html)只寫 schema 與計數,不含資料值", files["html"].is_file() and "600.0" not in js and "2330" not in js
           and "600.0" not in csv_txt)
        rows_c = list(csv.DictReader(csv_txt.splitlines()))
        ck("⑥b 沒量到(找不到庫 / 表)的輸出 in_db 留空,不假稱欄位在庫裡;量到的照實 True / False",
           {r["in_db"] for r in rows_c if r["id"] in ("OUT-C", "OUT-D")} == {""} and
           {(r["param"], r["in_db"]) for r in rows_c if r["id"] == "OUT-A"} == {("date", "True"), ("ticker", "True"), ("close", "True"), ("volume", "False")},
           [(r["id"], r["param"], r["in_db"]) for r in rows_c])
        fr = frames(mx, out, 5)
        pg = fr["page"].read_text(encoding="utf-8")
        st = {s["id"]: s for s in fr["shapes"]}
        ck("⑦ 資料框依矩陣畫:欄序照表頭冊(date → ticker → close)· 缺的欄標刪除線 · 值只在本機頁",
           st["OUT-A"]["state"] == "OK" and st["OUT-A"]["rows_shown"] == 2 and st["OUT-A"]["missing"] == 1 and "600.0" in pg
           and pg.index(">date<") < pg.index(">ticker<") < pg.index(">close<") and "class='miss'>volume" in pg and st["OUT-C"]["state"] == "GRAY", st)
        ck("⑦b 庫在、表還沒擷取 → 資料框判灰(未擷取),不當成讀壞的紅", st["OUT-D"]["state"] == "GRAY" and "未擷取" in st["OUT-D"]["why"]
           and by["OUT-D"]["measure"] == "YELLOW", st["OUT-D"])
        scope1 = {"lamp": "GREEN", "rows": [{"source": "duckdb", "db": "fx_market.duckdb", "table": "px", "rows": 2, "min_date": "2024-01-02", "max_date": "2024-01-03", "lamp": "GREEN"},
                                            {"source": "duckdb", "db": "fx_market.duckdb", "table": "old", "rows": 5, "lamp": "GREEN"}]}
        p1 = panorama(str(home), out=out, scope=scope1, matrix=mx)
        con = duckdb.connect(str(db))
        con.execute("INSERT INTO px VALUES ('2024-01-04','2330',602.0)")
        con.execute("ALTER TABLE px ADD COLUMN volume BIGINT")
        con.close()
        mx2 = build_matrix(str(home), bk=bk)
        scope2 = {"lamp": "GREEN", "rows": [{"source": "duckdb", "db": "fx_market.duckdb", "table": "px", "rows": 3, "min_date": "2024-01-02", "max_date": "2024-01-04", "lamp": "GREEN"},
                                            {"source": "duckdb", "db": "fx_market.duckdb", "table": "new", "rows": 1, "lamp": "GREEN"}]}
        p2 = panorama(str(home), out=out, scope=scope2, matrix=mx2)
        kinds = sorted(c["what"] for c in p2["changes"] if not c["what"].startswith("輸出"))
        okinds = [c for c in p2["changes"] if c["what"] == "輸出變動" and c["key"].startswith("OUT-A")]
        ck("⑧ 異動全景:第一份 GRAY(沒有前一份);第二份抓到 變動(列數 · 迄日)· 新表 · 不見 · 欄位加 volume;三數對得上",
           p1["lamp"] == "GRAY" and p2["base"] == p1["at"] and kinds == ["不見", "新表", "欄位", "變動"] and p2["expected"] == p2["compared"] == 3 + 4
           and okinds and okinds[0]["rows"] == {"前": 2, "後": 3}
           and any(c["what"] == "欄位" and c["加"] == ["volume"] for c in p2["changes"]) and (out / "VDF_DataChange_latest.html").is_file(), p2["changes"])
        con = duckdb.connect(str(db))
        con.execute("ALTER TABLE px ALTER volume TYPE INTEGER")
        con.close()
        p_typ = panorama(str(home), out=out, scope=scope2, matrix=build_matrix(str(home), bk=bk))
        same = {"lamp": "GREEN", "rows": []}
        q1 = panorama(str(td / "elsewhere"), out=td / "out2", scope=same, matrix={"lamp": "GREEN", "rows": [
            {"id": "OUT-A", "table": "px", "actual": [{"name": "x", "dtype": "int", "raw": "BIGINT"}], "rows": 1, "lamp": "GREEN", "measure": "GREEN"},
            {"id": "OUT-Z", "table": "gone", "actual": None, "rows": None, "lamp": "YELLOW", "measure": "YELLOW"}]})
        q2 = panorama(str(td / "elsewhere"), out=td / "out2", scope=same, matrix={"lamp": "GREEN", "rows": [
            {"id": "OUT-A", "table": "px", "actual": [{"name": "x", "dtype": "int", "raw": "BIGINT"}], "rows": 99, "lamp": "GREEN", "measure": "GREEN"},
            {"id": "OUT-N", "table": "new", "actual": None, "rows": 5, "lamp": "GREEN", "measure": "GREEN"}]})
        snaps = sorted((td / "out2").glob("VDF_DataChange_snap_*.json"))
        ck("⑧c 範圍表沒變、只有輸出變:列數 1 → 99 · 新輸出 · 輸出不見 都抓得到(不假綠);同一秒兩份快照都留著",
           q1["lamp"] == "GRAY" and q2["lamp"] == "YELLOW" and sorted(c["what"] for c in q2["changes"]) == ["新輸出", "輸出不見", "輸出變動"]
           and len(snaps) == 2 and q2["expected"] == q2["compared"] == 3, (q2["changes"], [x.name for x in snaps]))
        ck("⑧b 只改型別(BIGINT → INTEGER;正規化後都是 int)也抓得到:比原始型別",
           p_typ["base"] == p2["at"] and [c["what"] for c in p_typ["changes"]] == ["欄位"] and "volume" in p_typ["changes"][0]["型別"], p_typ["changes"])
    finally:
        shutil.rmtree(td, ignore_errors=True)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    ck("⑨ 本版沒有 eval / exec、不 import 別的系統;第 3 行是加速器橋標記",
       src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
       and not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"eval", "exec"} for n in ast.walk(tree))
       and not any(isinstance(n, (ast.Import, ast.ImportFrom)) and any(x in ast.unparse(n) for x in ("CGC_", "VRN", "VQG_", "VAP_", "talib")) for n in ast.walk(tree)))
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    ck("⑩ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in pub), f"{len(pub)} 支")
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · 前版 {'PASS' if rc0 == 0 else 'FAIL'} · 合計 {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if args[:1] in (["outputs"], ["frames"], ["panorama"]):
        return cmd(args)
    if not args or args[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    return PRIOR.main(args)


if __name__ == "__main__":
    raise SystemExit(main())
