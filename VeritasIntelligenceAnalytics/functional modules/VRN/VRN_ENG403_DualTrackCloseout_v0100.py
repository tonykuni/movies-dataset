#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VRN_ENG403 DualTrackCloseout v0100 — STOCK / NON-STOCK 雙軌收尾驗收(一鍵 · 結構化 JSON 燈)(VRN-REQ042)

緣由:操作員 2026-12-04 貼「VRN 雙軌報表收尾」稿並令「用 VCGC TOKEN-SAVING 工具去完成以上功能新增 … VRN CLOSE UP」。
本引擎不新擷取、不改輸出、不改頁;只把 VRN 既有引擎的自報彙成五列矩陣(照稿的列名):
  STOCK REPORT · NON-STOCK REPORT · VRN_ENG402_FinAlignCheck · AST/Prefix/Env Guard · VCGC_HostCloseout
判法全在規則冊 functional modules/VRN/registry/VRN_DualTrack_Rules_v<尾版>.json(VCGC-REQ339:參數 JSON 化、引擎 py 化);
規則冊不在 = fail closed(rc 3、零寫入),不退回任何寫死的值。
  雙軌資料 = VRN_ENG049_ContentReconcile 最新一輪 matrix_*.json 的 stock / nonstock 兩表(只讀)。
  燈欄 NODATA / 空 = 未量,不是綠(「SKIP 不是綠」);缺漏欄有申報的空值算已申報,沒申報的空格 = 未核對(黃)。
  台股列(YFINANCE 後綴 .TW / .TWO):TICKER 合冊上正則 · BLOOMBERG 以 ' TT' 結尾且不含 Equity · 三欄前四碼一致。
  非個股:個股欄不得出現(路由)· 必填欄空格 · 亂碼字元。
  頁首:品牌字 / VRN 標題 / 印章只取鎖定樣板 VIA_UI_Template_SSOT 尾版的值;只檢查有沒有,不改頁(視覺鎖定)。
  量化參數(無風險利率 · 流動性比率 · 滾動視窗):中央參數冊沒有對應鍵 = 灰(沒有冊就不猜、不補)。
  環境:VRN 尾版 .py 語法樹看匯入;torch 等 = 紅;cv2 只列(裁定 13);GEMINI.md 未採用 = NOT_ADOPTED(不建、不計燈)。
  VCGC_HostCloseout 是 VCGC 的主機一鍵收尾:只讀貼回落檔的 summary.json(規則冊 sources.hostcloseout_summary);
  沒貼回或不是主機跑的 = 灰(只讀,不代跑)。
總燈取最差;有灰就不是綠;容器(非 Windows)最高 YELLOW 並加註 PENDING_OWNER_REGISTRY_EXPORT。
收據只放計數、欄名、列序號——不放代號、檔名、數值(資料邊界)。
  VIA_Reports/vrn2/dualtrack/VRN2_DualTrack_latest.json(原子寫)· VRN2_DualTrack_Rounds.jsonl(只增)
  綠燈(只可能在主機)才另寫成功帳 functional modules/VRN/registry/VRN_DualTrack_Success_v0100.jsonl(只增)。
rc:0 綠 · 1 紅 · 2 黃 · 3 缺件。零網路 · 不碰 TA-Lib · 不讀寫同意閘 · 不寫別的系統的冊。
用法:python VRN_ENG403_DualTrackCloseout_v0100.py run [--json] [--matrix <matrix_*.json>] | --selftest
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
try:
    import os as _sa_os
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_hit = None
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.append(_sa_Path(_sa_os.environ["VIA_REPO"]).resolve())
    for _sa_r in _sa_roots:
        for _sa_q in (_sa_r, *_sa_r.parents):
            for _sa_c in (_sa_q / "supportive modules", _sa_q / "VeritasIntelligenceAnalytics" / "supportive modules"):
                if (_sa_c / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit:
                break
        if _sa_hit:
            break
    if _sa_hit and str(_sa_hit) not in _sa_sys.path:
        _sa_sys.path.insert(0, str(_sa_hit))
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測會把它記成失敗)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import ast
import base64
import datetime as _dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path

VERSION = "v" + re.search(r"_v(\d{4})$", Path(__file__).stem).group(1)
STEM = "VRN_ENG403_DualTrackCloseout"
TAG = f"{STEM} {VERSION}"
HERE = Path(__file__).resolve().parent
RULES_GLOB = "VRN_DualTrack_Rules_v*.json"
RANK = {"GREEN": 0, "GRAY": 1, "YELLOW": 2, "RED": 3}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


def via_root(start: Path = HERE) -> Path | None:
    for q in (start, *start.parents):
        if (q / "supportive modules").is_dir() and (q / "functional modules").is_dir():
            return q
    return None


def newest(folder: Path, glob: str):
    fs = [p for p in folder.glob(glob) if _vnum(p) >= 0]
    return max(fs, key=_vnum) if fs else None


def latest_by_name(via: Path, glob: str):
    fs = sorted(via.glob(glob))
    return fs[-1] if fs else None


def worst(lamps) -> str:
    lamps = [x for x in lamps if x]
    return max(lamps, key=lambda x: RANK.get(x, 2)) if lamps else "GRAY"


def load_rules(via: Path):
    p = newest(via / "functional modules" / "VRN" / "registry", RULES_GLOB)
    if p is None:
        return None, None
    return json.loads(p.read_text(encoding="utf-8")), p


def _get(d, dotted: str):
    for k in dotted.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _chk(cid: str, lamp: str, what: str, **counts) -> dict:
    return {"id": cid, "lamp": lamp, "what": what, **counts}


# ---------- 雙軌 ----------
def _lamp_tally(rows: list, R: dict) -> dict:
    lv, col = R["lamp_values"], R["lamp_col"]
    t = {"green": 0, "yellow": 0, "red": 0, "unmeasured": 0, "other": 0}
    for r in rows:
        v = str(r.get(col) or "").strip().upper()
        k = next((k for k in ("green", "yellow", "red", "unmeasured") if v in [x.upper() for x in lv[k]]), "other")
        t[k] += 1
    return t


def _tally_check(cid: str, rows: list, R: dict) -> dict:
    t = _lamp_tally(rows, R)
    if not rows:
        return _chk(cid, "GRAY", "雙軌輸出表沒有列(本輪沒有這一軌的報告)", rows=0, **t)
    lamp = "RED" if t["red"] else ("YELLOW" if (t["yellow"] or t["unmeasured"] or t["other"]) else "GREEN")
    return _chk(cid, lamp, "逐列燈號(NODATA / 空 = 未量,不是綠)", rows=len(rows), **t)


def _nil_check(cid: str, rows: list, req_cols: list, R: dict) -> dict:
    nulls = {str(x) for x in R["null_markers"]}
    unmeasured = {x.upper() for x in R["lamp_values"]["unmeasured"]}
    declared = undeclared = 0
    cols_hit: dict = {}
    for r in rows:
        whole = str(r.get(R["lamp_col"]) or "").strip().upper() in unmeasured
        gaps = str(r.get(R["gap_col"]) or "")
        for c in req_cols:
            v = r.get(c)
            if v is None or str(v).strip() in nulls:
                if whole or c in gaps:
                    declared += 1
                else:
                    undeclared += 1
                    cols_hit[c] = cols_hit.get(c, 0) + 1
    lamp = "GREEN" if rows and undeclared == 0 else ("GRAY" if not rows else "YELLOW")
    return _chk(cid, lamp, "空值核對:必填欄空格要在缺漏欄申報(或整列未量)", declared=declared, undeclared=undeclared,
                undeclared_cols=dict(sorted(cols_hit.items(), key=lambda kv: -kv[1])[:8]))


def track_stock(rows: list, R: dict) -> list:
    S = R["stock"]
    out = [_tally_check("S-lamps", rows, R), _nil_check("S-nil", rows, S["required_cols"], R)]
    rx = re.compile(S["tw_ticker_regex"])
    tw = bad_tk = bad_bbg = bad_prefix = 0
    bad_rows: list = []
    for i, r in enumerate(rows):
        yf = str(r.get(S["yf_col"]) or "").strip()
        if not any(yf.upper().endswith(s.upper()) for s in S["tw_market_suffixes"]):
            continue
        tw += 1
        tk = str(r.get(S["ticker_col"]) or "").strip()
        bbg = str(r.get(S["bbg_col"]) or "").strip()
        e1 = not rx.fullmatch(tk)
        e2 = (not bbg.endswith(S["bloomberg_suffix"])) or any(f in bbg for f in S["bloomberg_forbidden"])
        heads = {re.split(r"[ .]", str(r.get(c) or "").strip())[0][:4] for c in S["same_prefix_cols"]}
        e3 = len(heads) != 1
        bad_tk += e1
        bad_bbg += e2
        bad_prefix += e3
        if e1 or e2 or e3:
            bad_rows.append(i)
    if not tw:
        out.append(_chk("S-ticker", "GRAY", "代碼不變量:本輪沒有台股列", tw_rows=0))
    else:
        out.append(_chk("S-ticker", "RED" if bad_rows else "GREEN", "台股四碼首位非 0 · Bloomberg 只 ' TT' 不加 Equity · 三欄前四碼一致",
                        tw_rows=tw, bad_ticker=bad_tk, bad_bloomberg=bad_bbg, bad_prefix=bad_prefix, bad_row_index=bad_rows[:20]))
    return out


def track_nonstock(rows: list, R: dict) -> list:
    N = R["nonstock"]
    out = [_tally_check("N-lamps", rows, R), _nil_check("N-nil", rows, N["required_cols"], R)]
    cols = set().union(*(r.keys() for r in rows)) if rows else set()
    leak = sorted(c for c in N["forbidden_cols"] if c in cols)
    out.append(_chk("N-route", "RED" if leak else ("GREEN" if rows else "GRAY"), "非個股不誤觸個股欄(代碼 · 目標價 · 評等)", leaked_cols=leak))
    garble = sum(1 for r in rows for v in r.values() if any(g in str(v) for g in N["garble_chars"]))
    out.append(_chk("N-struct", "RED" if garble else ("GREEN" if rows else "GRAY"), "零亂碼(替換字元)", garbled_cells=garble))
    return out


# ---------- 共通 ----------
def check_header(via: Path, R: dict) -> dict:
    H = R["header"]
    tpl = newest(via / "supportive modules" / "registry", Path(R["sources"]["ui_template_glob"]).name)
    if tpl is None:
        return _chk("C-header", "GRAY", "鎖定樣板不在,無從比對", template=None)
    t = json.loads(tpl.read_text(encoding="utf-8"))
    brand, title, seal = _get(t, H["brand_token"]), _get(t, H["title_token"]), _get(t, H["seal_asset"])
    if H.get("strip_css_quotes"):
        brand, title = (str(x).strip().strip("\"'") if x else x for x in (brand, title))
    seal_file = (via / seal) if seal else None
    seal_present = bool(seal_file and seal_file.is_file())
    modes = set(H["seal_match"])
    seal_name = Path(str(seal)).name if seal else None
    seal_b64 = base64.b64encode(seal_file.read_bytes()).decode("ascii") if seal_present and "data_uri_base64" in modes else None

    def has_seal(s: str) -> bool:
        # 只認鎖定的那一支印章:引用它的檔名,或內嵌它位元組的 base64;隨便一個 <img> 不算(PR #870 Codex P1)
        if not seal_present:
            return False
        if "file_name" in modes and seal_name and seal_name in s:
            return True
        return bool(seal_b64) and seal_b64 in re.sub(r"\s+", "", s)

    pages, missing = [], []
    if not seal_present:
        missing.append(f"{seal_name or '(樣板沒寫印章檔)'}:印章檔不在")
    for rel in R["sources"]["header_pages"]:
        p = via / rel
        if not p.is_file():
            missing.append(f"{Path(rel).name}:頁不在")
            continue
        s = p.read_text(encoding="utf-8", errors="ignore")
        miss = [n for n, ok in (("品牌字", brand and brand in s), ("VRN 標題", title and title in s), ("印章", has_seal(s))) if not ok]
        pages.append(Path(rel).name)
        missing += [f"{Path(rel).name}:{m}" for m in miss]
    lamp = "GRAY" if not pages else ("YELLOW" if missing else "GREEN")
    return _chk("C-header", lamp, "頁首三列 + 印章(值取鎖定樣板;印章只認鎖定檔;只查不改)", template=tpl.name, pages=pages, missing=missing,
                seal_asset_present=seal_present)


def check_registration(via: Path, R: dict) -> dict:
    p = via / R["sources"]["engine_matrix"]
    if not p.is_file():
        return _chk("C-register", "GRAY", "VRN 引擎矩陣不在(先跑 VRN_SystemManager engine-matrix)")
    rows = json.loads(p.read_text(encoding="utf-8")).get("rows") or {}
    rows = rows.values() if isinstance(rows, dict) else rows
    want = [R["sources"]["matrix_engine"], R["sources"]["finalign_engine"]]
    found = {w: [r for r in rows if isinstance(r, dict) and r.get("tail") and str(r.get("family", "")) == w] for w in want}
    miss = [w for w, rs in found.items() if not rs]
    eff = tuple(str(x).upper() for x in R["accel_effective_prefixes"])
    off = [w for w, rs in found.items() if rs and not str(rs[0].get("accel") or "").strip().upper().startswith(eff)]
    lamp = "YELLOW" if (miss or off) else "GREEN"
    return _chk("C-register", lamp, "產出引擎在 VRN 引擎矩陣是尾版且加速器生效", missing=miss, accel_not_on=off,
                tails={w: (rs[0].get("version") if rs else None) for w, rs in found.items()})


def check_quant(via: Path, R: dict) -> dict:
    book = newest(via / "supportive modules" / "registry", Path(R["sources"]["params_book_glob"]).name)
    if book is None:
        return _chk("S-quant", "GRAY", "中央參數冊不在", book=None)
    text = book.read_text(encoding="utf-8").lower()
    rows = [{"id": q["id"], "found": any(k.lower() in text for k in q["keys_any"])} for q in R["stock"]["quant_rules"]]
    gone = [r["id"] for r in rows if not r["found"]]
    return _chk("S-quant", "GRAY" if gone else "GREEN", "量化參數不變量(冊沒有對應鍵 = 灰,不猜、不補)", book=book.name,
                missing_rules=gone, present=[r["id"] for r in rows if r["found"]])


def check_env(via: Path, R: dict) -> dict:
    E = R["env"]
    code = via / R["sources"]["vrn_code_dir"]
    fams: dict = {}
    for p in code.glob(R["sources"]["vrn_tail_glob"]):
        m = re.match(r"(.*)_v(\d{4})$", p.stem)
        if m and (m.group(1) not in fams or _vnum(p) > _vnum(fams[m.group(1)])):
            fams[m.group(1)] = p
    bad, listed, ast_err = [], [], []
    for fam, p in sorted(fams.items()):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="ignore"))
        except SyntaxError:
            ast_err.append(p.name)
            continue
        mods = {(a.name if isinstance(n, ast.Import) else (n.module or "")).split(".")[0]
                for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names}
        if mods & set(E["forbidden_imports"]):
            bad.append(p.name)
        if mods & set(E["listed_imports"]):
            listed.append(p.name)
    cov = via / R["sources"]["accel_cover_peer"]
    vrn_cov = None
    if cov.is_file():
        s = (json.loads(cov.read_text(encoding="utf-8")).get("systems") or {}).get("VRN") or {}
        vrn_cov = {"py": s.get("py"), "effective": s.get("effective")}
    prefix = {k: ("NOT_ADOPTED" if not v else ("GREEN" if (via.parent / k).is_file() else "YELLOW")) for k, v in E["prefix_books"].items()}
    cov_ok = bool(vrn_cov and vrn_cov["py"] and vrn_cov["py"] == vrn_cov["effective"])
    lamp = "RED" if (bad or ast_err) else worst(["GREEN" if cov_ok else "YELLOW", *(x for x in prefix.values() if x != "NOT_ADOPTED")])
    return _chk("C-env", lamp, "AST 可剖析 · 零違禁匯入 · 加速器生效覆蓋(讀 VCGC 覆蓋收據)· 前綴冊", tails=len(fams), ast_errors=ast_err,
                forbidden=bad, listed=listed, listed_note=E["listed_note"], accel=vrn_cov, prefix_books=prefix, prefix_note=E["prefix_note"])


def check_finalign(via: Path, R: dict) -> dict:
    p = via / R["sources"]["finalign"]
    if not p.is_file():
        return _chk("F-align", "GRAY", "ENG402 收據不在(本輪沒跑帳表勾稽)")
    d = json.loads(p.read_text(encoding="utf-8"))
    lamp = str(d.get("lamp") or "GRAY").upper()
    mp = d.get("mapping") if isinstance(d.get("mapping"), dict) else {}
    return _chk("F-align", lamp if lamp in RANK else "YELLOW", "三表勾稽(ENG402 自報燈)", engine_version=d.get("version") or d.get("engine"),
                mapping={k: mp.get(k) for k in ("rows", "mapped", "rate", "unmapped_distinct") if k in mp})   # 只計數(科目名不進收據)


def check_hostcloseout(via: Path, R: dict) -> dict:
    """VCGC 的主機一鍵收尾:只讀貼回落檔的 summary.json;主機跑的才算,其餘灰(VRN 不代跑)。"""
    p = via / R["sources"]["hostcloseout_summary"]
    if not p.is_file():
        return _chk("H-close", "GRAY", "VCGC_HostCloseout 的主機結果還沒貼回落檔(主機上由操作員跑)", summary=None)
    d = json.loads(p.read_text(encoding="utf-8"))
    where, lamp = str(d.get("where") or ""), str(d.get("lamp") or "").upper()
    if where != "主機":
        return _chk("H-close", "GRAY", "貼回的結果不是主機跑的(where=%s)" % (where or "?"), tool=d.get("tool"))
    return _chk("H-close", lamp if lamp in RANK else "YELLOW", "VCGC_HostCloseout 主機結果(只讀)", tool=d.get("tool"), stamp=d.get("stamp"))


# ---------- 合成 ----------
def evaluate(via: Path, R: dict, matrix: Path | None, host: bool) -> dict:
    src = matrix or latest_by_name(via, R["sources"]["matrix_glob"])
    m = json.loads(src.read_text(encoding="utf-8")) if src and src.is_file() else None
    stock = (m or {}).get("stock") or []
    nonstock = (m or {}).get("nonstock") or []
    common = [check_registration(via, R), check_header(via, R)]
    s_checks = (track_stock(stock, R) + [check_quant(via, R)]) if m else [_chk("S-src", "GRAY", "雙軌輸出表不在(先跑 VRN_ENG049)")]
    n_checks = track_nonstock(nonstock, R) if m else [_chk("N-src", "GRAY", "雙軌輸出表不在(先跑 VRN_ENG049)")]
    env = check_env(via, R)
    rows = [
        {"row": "STOCK REPORT", "checks": s_checks + common},
        {"row": "NON-STOCK REPORT", "checks": n_checks + common},
        {"row": "VRN_ENG402_FinAlignCheck", "checks": [check_finalign(via, R)]},
        {"row": "AST/Prefix/Env Guard", "checks": [env]},
        {"row": "VCGC_HostCloseout", "checks": [check_hostcloseout(via, R)]},
    ]
    for r in rows:
        r["lamp"] = worst(c["lamp"] for c in r["checks"])
        r["gaps"] = [f"{c['id']}:{c['what']}" for c in r["checks"] if c["lamp"] != "GREEN"]
    raw = worst(r["lamp"] for r in rows)
    lamp = "YELLOW" if raw == "GRAY" else raw
    tag = None
    if not host and lamp == "GREEN":
        lamp = R["container"]["cap"]
    if not host:
        tag = R["container"]["tag"]
    should = sum(len(r["checks"]) for r in rows)
    gray = sum(1 for r in rows for c in r["checks"] if c["lamp"] == "GRAY")
    return {"system": "VRN", "verb": "dualtrack", "engine": TAG, "version": VERSION,
            "utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "host": "主機" if host else "容器", "lamp": lamp, "raw_lamp": raw, "tag": tag,
            "rc": {"GREEN": 0, "YELLOW": 2, "RED": 1}.get(lamp, 2),
            "counts": {"should": should, "measured": should - gray, "skipped": gray,
                       "skipped_list": [c["id"] for r in rows for c in r["checks"] if c["lamp"] == "GRAY"]},
            "matrix_source": {"file": src.name if src else None, "stock_rows": len(stock), "nonstock_rows": len(nonstock)},
            "rows": rows}


def _atomic(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.sdd_tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def _append(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def run(argv: list, via: Path | None = None, host: bool | None = None, out: Path | None = None) -> int:
    via = via or via_root()
    if via is None:
        print(f"[{TAG}] 找不到 VIA 根(要有 supportive modules 與 functional modules);零寫入", flush=True)
        return 3
    R, rp = load_rules(via)
    if R is None:
        print(f"[{TAG}] RED · 規則冊 {RULES_GLOB} 不在 → fail closed(不猜、不退回寫死的值);零寫入", flush=True)
        return 3
    matrix = None
    if "--matrix" in argv:
        i = argv.index("--matrix")
        matrix = Path(argv[i + 1]) if i + 1 < len(argv) else None
        if matrix is None or not matrix.is_file():
            print(f"[{TAG}] --matrix 要接一個存在的 matrix_*.json;零寫入", flush=True)
            return 3
    host = (os.name == "nt") if host is None else host
    rec = evaluate(via, R, matrix, host)
    rec["rules"] = rp.name
    od = out or via / "VIA_Reports" / "vrn2" / "dualtrack"
    _atomic(od / "VRN2_DualTrack_latest.json", rec)
    _append(od / "VRN2_DualTrack_Rounds.jsonl", {k: rec[k] for k in ("utc", "version", "host", "lamp", "raw_lamp", "rc", "counts", "rules")})
    if rec["lamp"] == "GREEN":
        _append(rp.parent / "VRN_DualTrack_Success_v0100.jsonl", {"utc": rec["utc"], "engine": TAG, "rules": rp.name, "host": rec["host"],
                                                                   "methods": [m["id"] for m in R.get("methods", [])], "counts": rec["counts"],
                                                                   "rows": {r["row"]: r["lamp"] for r in rec["rows"]}})
    if "--json" in argv:
        print(json.dumps(rec, ensure_ascii=False, indent=1))
    else:
        c = rec["counts"]
        print(f"[{TAG}] {rec['lamp']}{(' · ' + rec['tag']) if rec['tag'] else ''} · {rec['host']} · 檢查 應 {c['should']} · 已量 {c['measured']} · 略過 {c['skipped']}")
        for r in rec["rows"]:
            print(f"  {r['lamp']:<6} {r['row']:<26} {'; '.join(r['gaps'])[:160] or '—'}")
        print(f"  收據 {od / 'VRN2_DualTrack_latest.json'}")
    return rec["rc"]


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if argv[:1] == ["run"]:
        return run(argv[1:])
    print(f"用法:python {Path(__file__).name} run [--json] [--matrix <matrix_*.json>] | --selftest", flush=True)
    return 0 if not argv else 2


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'PASS' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:220]) if note else ''}", flush=True)

    import contextlib
    import io
    print(f"=== {TAG} · 自測(只寫暫存夾 · 零網路)===", flush=True)
    src_me = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器執行時載到(VIA_ACCEL is not None)· 第 3 行標記", VIA_ACCEL is not None and src_me.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:"))
    real_rules = newest(HERE / "registry", RULES_GLOB)
    chk("② 規則冊尾版在本系統自己的夾", real_rules is not None and real_rules.parent == HERE / "registry", real_rules and real_rules.name)
    with tempfile.TemporaryDirectory(prefix="eng403_") as td:
        via = Path(td) / "VeritasIntelligenceAnalytics"
        for d in ("supportive modules/registry", "functional modules/VRN/registry", "VIA_Reports/vrn_reconcile_runs",
                  "VIA_Reports/vrn2", "VIA_Reports/vrn/engine_matrix", "VIA_Reports/vcgc/accel_cover", "supportive modules/ui_support"):
            (via / d).mkdir(parents=True, exist_ok=True)
        with contextlib.redirect_stdout(io.StringIO()):
            rc0 = run([], via=via, host=False, out=via / "o0")
        chk("③ 規則冊不在 → rc 3 · 零寫入(fail closed)", rc0 == 3 and not (via / "o0").exists())
        R = json.loads(real_rules.read_text(encoding="utf-8"))
        (via / "functional modules/VRN/registry/VRN_DualTrack_Rules_v0100.json").write_text(json.dumps(R, ensure_ascii=False), encoding="utf-8")

        def srow(tk, yf, bbg, lamp="GREEN", gaps="", **kw):
            r = {c: "x" for c in R["stock"]["required_cols"]}
            r.update({"TICKER": tk, "YFINANCE TICKER": yf, "BLOOMBERG TICKER": bbg, "燈": lamp, "缺漏": gaps, "FILENAME": "SECRET_FILE_A.pdf"}, **kw)
            return r

        def nrow(**kw):
            r = {c: "y" for c in R["nonstock"]["required_cols"]}
            r.update({"燈": "GREEN", "缺漏": "", "FILENAME": "SECRET_FILE_B.pdf"}, **kw)
            return r

        good_stock = [srow("2330", "2330.TW", "2330 TT"), srow("8299", "8299.TWO", "8299 TT"), srow("NVDA", "NVDA", "NVDA US")]
        good_matrix = {"stock": good_stock, "nonstock": [nrow(), nrow()]}
        mp = via / "VIA_Reports/vrn_reconcile_runs/matrix_20260101_000000.json"
        mp.write_text(json.dumps(good_matrix, ensure_ascii=False), encoding="utf-8")
        (via / "VIA_Reports/vrn2/VRN2_FinAlign_latest.json").write_text(json.dumps({"lamp": "GREEN", "version": "v0104"}), encoding="utf-8")
        (via / "VIA_Reports/vrn/engine_matrix/VRN_EngineMatrix_latest.json").write_text(json.dumps({"rows": {
            "a": {"family": "VRN_ENG049_ContentReconcile", "tail": True, "accel": "生效 VeritasCeleritas_v1141 · 標 v0111", "version": "v0106"},
            "b": {"family": "VRN_ENG402_FinAlignCheck", "tail": True, "accel": "生效 VeritasCeleritas_v1141 · 標 v0100", "version": "v0104"}}}),
            encoding="utf-8")
        (via / "VIA_Reports/vcgc/accel_cover/ACCEL_COVER_latest.json").write_text(json.dumps({"systems": {"VRN": {"py": 3, "effective": 3}}}), encoding="utf-8")
        (via / "supportive modules/registry/VIA_UI_Template_SSOT_v0104.json").write_text(json.dumps({
            "tokens": {"brand": "\"VERITAS INTELLIGENCE ANALYTICS\""}, "systems": {"VRN": {"title": "VeritasReportNova"}},
            "assets": {"seal": {"file": "supportive modules/ui_support/VIA_UI_Seal_v0100.png"}}}), encoding="utf-8")
        (via / "supportive modules/ui_support/VIA_UI_Seal_v0100.png").write_bytes(b"\x89PNG")
        (via / "VIA_Reports/vrn2/VRN2_Workbench_latest.html").write_text(
            "<header>VERITAS INTELLIGENCE ANALYTICS VeritasReportNova <img src='VIA_UI_Seal_v0100.png'></header>", encoding="utf-8")
        (via / "supportive modules/registry/VIA_Central_Params_SSOT_v0101.json").write_text(json.dumps({
            "risk_free": "TW10Y", "liquidity_ratio": "f", "rolling_window": 60}), encoding="utf-8")
        (via.parent / "CLAUDE.md").write_text("x", encoding="utf-8")
        (via / "functional modules/VRN/VRN_ENG001_Ok_v0100.py").write_text("import json\n", encoding="utf-8")
        (via / "functional modules/VRN/VRN_ENG002_Cv_v0100.py").write_text("import cv2\n", encoding="utf-8")
        hc = via / R["sources"]["hostcloseout_summary"]
        hc.parent.mkdir(parents=True, exist_ok=True)
        hc.write_text(json.dumps({"tool": "VCGC_HostCloseout_v0100", "where": "容器", "lamp": "GREEN"}), encoding="utf-8")
        chk("④a HostCloseout 貼回的是容器結果 → 灰(不算主機實跑)", check_hostcloseout(via, R)["lamp"] == "GRAY")
        hc.write_text(json.dumps({"tool": "VCGC_HostCloseout_v0100", "where": "主機", "lamp": "GREEN"}), encoding="utf-8")
        rec_c = evaluate(via, R, None, host=False)
        rec_h = evaluate(via, R, None, host=True)
        chk("④ 全綠夾具:主機 GREEN · 容器最高 YELLOW + PENDING_OWNER_REGISTRY_EXPORT · 原燈 GREEN 留底 · 五列照稿",
            rec_h["lamp"] == "GREEN" and rec_c["lamp"] == "YELLOW" and rec_c["tag"] == "PENDING_OWNER_REGISTRY_EXPORT" and rec_c["raw_lamp"] == "GREEN"
            and [r["row"] for r in rec_h["rows"]] == R["rows_order"][:4] + ["VCGC_HostCloseout"],
            f"{rec_h['lamp']} {rec_c['lamp']} {[r['lamp'] for r in rec_h['rows']]}")
        em = via / "VIA_Reports/vrn/engine_matrix/VRN_EngineMatrix_latest.json"
        keep = em.read_text(encoding="utf-8")
        bad = json.loads(keep)
        bad["rows"]["b"]["accel"] = "只有標記 · 載不到"
        em.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
        reg = check_registration(via, R)
        em.write_text(keep, encoding="utf-8")
        chk("④b 引擎矩陣 accel 不是「生效」開頭 = 黃並點名(只有標記不算)", reg["lamp"] == "YELLOW" and reg["accel_not_on"] == ["VRN_ENG402_FinAlignCheck"], reg)
        env = rec_h["rows"][3]["checks"][0]
        chk("⑤ 環境:cv2 只列不紅(裁定 13)· GEMINI.md 未採用 = 灰不算紅", env["lamp"] == "GREEN" and env["listed"] == ["VRN_ENG002_Cv_v0100.py"]
            and env["prefix_books"]["GEMINI.md"] == "NOT_ADOPTED", env["prefix_books"])
        bad = [srow("0050", "0050.TW", "0050 TT"), srow("2330", "2330.TW", "2330 TT Equity"), srow("2330", "2330.TW", "2303 TT"),
               srow("2317", "2317.TW", "2317 TT", lamp="NODATA", gaps="本輪 VRN-2 輸出冊沒有這份", RATING="—"),
               srow("2454", "2454.TW", "2454 TT", lamp="YELLOW", gaps="缺 RATING", RATING="—"),
               srow("2412", "2412.TW", "2412 TT", NAME="—")]
        s = {c["id"]: c for c in track_stock(bad, R)}
        chk("⑥ 代碼不變量:0 開頭 · Equity · 前四碼不一 各抓到 · 列序號不帶代號", s["S-ticker"]["lamp"] == "RED" and s["S-ticker"]["bad_ticker"] == 1
            and s["S-ticker"]["bad_bloomberg"] == 1 and s["S-ticker"]["bad_prefix"] == 1 and s["S-ticker"]["bad_row_index"] == [0, 1, 2], s["S-ticker"])
        chk("⑦ 燈號計數:NODATA = 未量(不是綠)· 黃照計", s["S-lamps"]["unmeasured"] == 1 and s["S-lamps"]["yellow"] == 1 and s["S-lamps"]["lamp"] == "YELLOW")
        chk("⑧ 空值:整列未量 / 缺漏有申報 = 已申報 · 沒申報 = 未核對黃並點欄名", s["S-nil"]["declared"] == 2 and s["S-nil"]["undeclared"] == 1
            and s["S-nil"]["undeclared_cols"] == {"NAME": 1} and s["S-nil"]["lamp"] == "YELLOW", s["S-nil"])
        n = {c["id"]: c for c in track_nonstock([nrow(TICKER="2330"), nrow(SUBJECT="ab�c")], R)}
        chk("⑨ 非個股:個股欄外溢 = 紅並點欄名 · 亂碼計數", n["N-route"]["lamp"] == "RED" and n["N-route"]["leaked_cols"] == ["TICKER"]
            and n["N-struct"]["garbled_cells"] == 1)
        (via / "VIA_Reports/vrn2/VRN2_Workbench_latest.html").write_text("<header>VERITAS INTELLIGENCE ANALYTICS</header>", encoding="utf-8")
        h = check_header(via, R)
        chk("⑩ 頁首:值取鎖定樣板 · 缺標題與印章 = 黃並點名(不改頁)", h["lamp"] == "YELLOW" and h["missing"] == ["VRN2_Workbench_latest.html:VRN 標題", "VRN2_Workbench_latest.html:印章"], h["missing"])
        wb = via / "VIA_Reports/vrn2/VRN2_Workbench_latest.html"
        sealf = via / "supportive modules/ui_support/VIA_UI_Seal_v0100.png"
        head = "<header>VERITAS INTELLIGENCE ANALYTICS VeritasReportNova "
        wb.write_text(head + "<img src='other_logo.png'></header>", encoding="utf-8")
        h_other = check_header(via, R)
        wb.write_text(head + "<img src='data:image/png;base64," + base64.b64encode(sealf.read_bytes()).decode() + "'></header>", encoding="utf-8")
        h_embed = check_header(via, R)
        keep_seal = sealf.read_bytes()
        sealf.unlink()
        h_gone = check_header(via, R)
        sealf.write_bytes(keep_seal)
        chk("⑩b 印章只認鎖定檔:無關 <img> = 黃 · 內嵌鎖定檔 base64 = 綠 · 印章檔不在 = 黃(PR #870 Codex P1)",
            h_other["lamp"] == "YELLOW" and h_other["missing"] == ["VRN2_Workbench_latest.html:印章"]
            and h_embed["lamp"] == "GREEN" and h_gone["lamp"] == "YELLOW" and h_gone["seal_asset_present"] is False
            and "VIA_UI_Seal_v0100.png:印章檔不在" in h_gone["missing"], (h_other["missing"], h_embed["missing"], h_gone["missing"]))
        (via / "supportive modules/registry/VIA_Central_Params_SSOT_v0102.json").write_text(json.dumps({"other": 1}), encoding="utf-8")
        q = check_quant(via, R)
        chk("⑪ 量化參數:尾版冊沒有鍵 = 灰並點名(不猜、不補)", q["lamp"] == "GRAY" and q["missing_rules"] == ["risk_free_tw10y", "liquidity_ratio", "rolling_window"])
        (via / "functional modules/VRN/VRN_ENG003_Gpu_v0100.py").write_text("import torch\n", encoding="utf-8")
        chk("⑫ 違禁匯入(torch)= 紅", check_env(via, R)["lamp"] == "RED")
        (via / "functional modules/VRN/VRN_ENG003_Gpu_v0100.py").unlink()
        mp.write_text(json.dumps({"stock": bad, "nonstock": [nrow()]}, ensure_ascii=False), encoding="utf-8")
        out = via / "o1"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = run(["--json"], via=via, host=True, out=out)
        rec = json.loads((out / "VRN2_DualTrack_latest.json").read_text(encoding="utf-8"))
        blob = json.dumps(rec, ensure_ascii=False)
        chk("⑬ run:總燈取最差(紅)· rc 1 · 三數對得上 · --json 可剖析", rc == 1 and rec["lamp"] == "RED" and json.loads(buf.getvalue())["lamp"] == "RED"
            and rec["counts"]["should"] == rec["counts"]["measured"] + rec["counts"]["skipped"], rec["counts"])
        chk("⑭ 資料邊界:收據沒有代號 · 檔名 · 數值(只計數 · 欄名 · 列序號)",
            not any(x in blob for x in ("SECRET_FILE", "2330", "0050", "2454", "8299")), [x for x in ("SECRET_FILE", "2330", "0050") if x in blob])
        chk("⑮ 原子寫 · 輪帳只增 · 紅燈不寫成功帳 · 不留暫存", len((out / "VRN2_DualTrack_Rounds.jsonl").read_text(encoding="utf-8").splitlines()) == 1
            and not (via / "functional modules/VRN/registry/VRN_DualTrack_Success_v0100.jsonl").exists() and not list(out.glob("*.sdd_tmp")))
        mp.write_text(json.dumps(good_matrix, ensure_ascii=False), encoding="utf-8")
        (via / "VIA_Reports/vrn2/VRN2_Workbench_latest.html").write_text(
            "<header>VERITAS INTELLIGENCE ANALYTICS VeritasReportNova <img src='../ui_support/VIA_UI_Seal_v0100.png'></header>", encoding="utf-8")
        (via / "supportive modules/registry/VIA_Central_Params_SSOT_v0102.json").unlink()
        with contextlib.redirect_stdout(io.StringIO()):
            rc_g = run([], via=via, host=True, out=via / "o2")
            rc_c = run([], via=via, host=False, out=via / "o3")
        succ = via / "functional modules/VRN/registry/VRN_DualTrack_Success_v0100.jsonl"
        chk("⑯ 主機全綠 rc 0 寫成功帳一列 · 容器 rc 2 不寫", rc_g == 0 and rc_c == 2 and succ.is_file() and len(succ.read_text(encoding="utf-8").splitlines()) == 1)
        with contextlib.redirect_stdout(io.StringIO()):
            rc_m = run(["--matrix", str(via / "nope.json")], via=via, host=True, out=via / "o4")
        chk("⑰ --matrix 指錯 → rc 3 · 零寫入", rc_m == 3 and not (via / "o4").exists())
    tree = ast.parse(src_me)
    compile(src_me, __file__, "exec")
    net = sorted({(a.name if isinstance(nd, ast.Import) else (nd.module or "")).split(".")[0]
                  for nd in ast.walk(tree) if isinstance(nd, (ast.Import, ast.ImportFrom)) for a in nd.names}
                 & {"socket", "requests", "urllib", "httpx", "aiohttp", "http", "talib"})
    chk("⑱ ast.parse + compile 過 · 零網路 / TA-Lib 匯入", not net, net)
    good = all(ok)
    print(f"[{TAG}] 自測 {sum(ok)}/{len(ok)} · {'PASS' if good else 'FAIL'}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
