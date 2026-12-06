#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL183_CeleritasPolicyGate v0111 — 薄尾(v0100–v0110 一字不動):「尾版冊有沒有活呼叫」改成一次建索引,判法不變

實錄(2026-12-06,主機 `VIA_DailyBackup full` 的 G2_doctor 911 秒):容器裡逐支量,doctor 7 支外掛只有 envmgr 慢(117 秒),
envmgr 8 個委派只有 CGC_MDL230 probe 慢(95 秒);剖析器指到本家族 v0103 的 `live_callers_v0103`:
  每問一個檔名,就把 registry 夾每一本尾版 SSOT 冊重讀、重 json.loads、整棵走一遍,每個鍵再對 20 個敘述鍵前綴逐一比;
  一輪 scan 問 6 次 → 2527 次 json.loads · 3794 萬次遞迴 · 7 億次前綴比對。主機冊多、PS 缺章名單長,線性放大。
本版:
  ① 同一行程對同一個 registry 夾只讀一次冊(以「冊名 · 大小 · 修改時間」當鍵,冊有變就重建),
     每本冊先把非敘述欄位的字串接成一條文字;問檔名時先在這條文字裡找子字串,沒有就整本跳過(regex 命中必含子字串,結果不變)。
  ② 真要走的那幾本才照 v0103 原樣走樹(同一個 regex · 同一組敘述鍵 · 同一個路徑寫法 · 同一個 retired_entries 規則),
     敘述鍵比對改用 str.startswith(tuple)(同義)。
  ③ 換掉 v0103 層的 `live_callers_v0103` 與 v0106 層綁死的 `_LIVE_CALLERS`(v0106 在載入時就把函式抓走了,只換 v0103 不夠)。
不改:判燈 · 名冊 · 債帳 · 實樹記憶(v0109)· 對帳(v0110)。只收 VCGC 呼叫。零網路。只讀。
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

import importlib.util
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL183_CeleritasPolicyGate"


def _vnum(p: Path) -> int:
    m = re.search(r"_v(\d+)$", p.stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location("cgc_mdl183_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V0101 = PRIOR.V0101
VERSION = "v" + Path(__file__).stem.rsplit("_v", 1)[-1]
scan = PRIOR.scan                      # v0110 的 scan(v0109 實樹記憶 · v0110 對帳)照用


def __getattr__(name):
    return getattr(PRIOR, name)


def _layers() -> list:
    return [PRIOR] + [m for m in PRIOR._layers() if m is not PRIOR]


def _layer(ver: str):
    for m in _layers():
        if Path(getattr(m, "__file__", "")).stem.endswith("_" + ver):
            return m
    return None


L0103 = _layer("v0103")
L0106 = _layer("v0106")
_ORIG_LIVE = L0103.live_callers_v0103 if L0103 is not None else None   # 自測拿來比對的原版尺
_PROSE = tuple(L0103._PROSE_KEYS) if L0103 is not None else ()
STATS = {"index_builds": 0, "books_walked": 0, "books_skipped": 0}
_INDEX: dict = {}


def _flatten(o, out: list) -> None:
    """非敘述欄位的字串全收(敘述鍵整枝不收,同 v0103 的走法)。"""
    stack = [o]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            for k, v in x.items():
                if not str(k).lower().startswith(_PROSE):
                    stack.append(v)
        elif isinstance(x, list):
            stack.extend(x)
        elif isinstance(x, str):
            out.append(x)


def book_index(reg: Path) -> list:
    """[(冊名, 冊物件, 非敘述文字)];冊名 · 大小 · 修改時間沒變就沿用。讀不了的冊照 v0103 略過。"""
    books = L0103._tail_books_v0103(reg)
    key = (str(reg),)
    sig = []
    for p in books:
        try:
            st = p.stat()
            sig.append((p.name, st.st_size, st.st_mtime_ns))
        except OSError:
            sig.append((p.name, -1, -1))
    sig = tuple(sig)
    hit = _INDEX.get(key)
    if hit and hit[0] == sig:
        return hit[1]
    rows = []
    for p in books:
        try:
            book = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        parts: list = []
        _flatten(book, parts)
        rows.append((p.name, book, "\x00".join(parts)))
    _INDEX[key] = (sig, rows)
    STATS["index_builds"] += 1
    return rows


def live_callers(name: str, root: Path) -> list:
    """同 v0103 `live_callers_v0103`(同 regex · 同敘述鍵 · 同路徑寫法 · 同退役規則);冊只讀一次、沒子字串的冊不走。"""
    rx = re.compile(r"(?<![\w.*-])" + re.escape(name) + r"(?![\w*])")
    reg = Path(root) / "supportive modules" / "registry"
    hits: list = []
    if not reg.is_dir():
        return hits

    def walk(o, path, book):
        if isinstance(o, dict):
            for k, v in o.items():
                if not str(k).lower().startswith(_PROSE):
                    walk(v, f"{path}.{k}", book)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]", book)
        elif isinstance(o, str) and rx.search(o):
            hits.append(f"{book}:{path}")

    for bname, book, text in book_index(reg):
        if isinstance(book, dict) and name in (book.get("retired_entries") or []):
            continue
        if name not in text:
            STATS["books_skipped"] += 1
            continue
        STATS["books_walked"] += 1
        walk(book, "", bname)
    return hits


def _install_v0111() -> None:
    if L0103 is not None:
        L0103.live_callers_v0103 = live_callers     # v0103 scan 走模組層名稱
    if L0106 is not None and hasattr(L0106, "_LIVE_CALLERS"):
        L0106._LIVE_CALLERS = live_callers          # v0106 載入時已抓走原函式,另外換


_install_v0111()


def report() -> int:
    return PRIOR.report()


def _fixture(reg: Path) -> None:
    reg.mkdir(parents=True)
    (reg / "A_Book_v0100.json").write_text(json.dumps({"old": "Foo.ps1"}), encoding="utf-8")
    (reg / "A_Book_v0101.json").write_text(json.dumps({
        "entries": [{"file": "Foo.ps1", "note": "Foo.ps1 只在敘述"}, {"path": "dir/Foo.ps1"}, {"file": "Foo.ps1.bak"},
                    {"file": "XFoo.ps1"}, {"why": {"deep": "Foo.ps1"}}, ["Foo.ps1", 3, None]],
        "Note_Field": "Foo.ps1"}), encoding="utf-8")
    (reg / "B_Retired.json").write_text(json.dumps({"retired_entries": ["Foo.ps1"], "file": "Foo.ps1"}), encoding="utf-8")
    (reg / "C_Other_v0002.json").write_text(json.dumps({"x": {"y": ["Bar.ps1", "中文 Foo.ps1 參照"]}}), encoding="utf-8")
    (reg / "D_Bad.json").write_text("{not json", encoding="utf-8")
    (reg / "E_List.json").write_text(json.dumps([{"file": "Bar.ps1"}, "Foo.ps1"]), encoding="utf-8")


def selftest() -> int:
    rc = PRIOR.selftest()                  # v0110 自測(再照整條前版鏈;本版的快尺已經裝上)
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' (' + str(note) + ')') if note else ''}")

    print(f"=== {STEM} {VERSION} 薄尾加檢(活呼叫索引 · 結果與 v0103 同)===")
    chk("57 換掉 v0103 層 live_callers_v0103 與 v0106 層 _LIVE_CALLERS",
        L0103 is not None and L0103.live_callers_v0103 is live_callers
        and (L0106 is None or getattr(L0106, "_LIVE_CALLERS", live_callers) is live_callers))
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        reg = root / "supportive modules" / "registry"
        _fixture(reg)
        names = ["Foo.ps1", "Bar.ps1", "Nope.ps1", "Foo"]
        same = {n: (_ORIG_LIVE(n, root), live_callers(n, root)) for n in names}
        bad = {n: v for n, v in same.items() if v[0] != v[1]}
        chk("58 夾具:四個檔名的結果逐字等於 v0103 原尺(敘述鍵 · 退役 · 邊界 · 清單路徑 · 壞冊)", not bad and bool(same["Foo.ps1"][0]),
            f"Foo {len(same['Foo.ps1'][1])} 處 · 不同 {list(bad)}")
        b0 = STATS["index_builds"]
        live_callers("Foo.ps1", root)
        chk("59 冊沒變 → 不重建索引", STATS["index_builds"] == b0)
        p = reg / "C_Other_v0002.json"
        p.write_text(json.dumps({"x": ["Foo.ps1"]}), encoding="utf-8")
        os.utime(p, ns=(time.time_ns(), time.time_ns() + 5_000_000_000))
        got, want = live_callers("Foo.ps1", root), _ORIG_LIVE("Foo.ps1", root)
        chk("60 冊改了 → 重建,結果跟著變且仍等於原尺", STATS["index_builds"] == b0 + 1 and got == want
            and any(h.startswith("C_Other_v0002.json:") for h in got), f"{len(got)} 處")
    real = V0101.VIA
    probe = "VIA_ToolVersion_Lock_v0100.json"
    t0 = time.time()
    want = _ORIG_LIVE(probe, real)
    t_orig = time.time() - t0
    _INDEX.clear()
    t0 = time.time()
    got = live_callers(probe, real)
    t_new = time.time() - t0
    t0 = time.time()
    again = live_callers("CGC_MDL183_NoSuchCaller_v9999.ps1", real)
    t_next = time.time() - t0
    chk("61 實樹:結果逐字等於 v0103 原尺", got == want and bool(want), f"{len(got)} 處")
    chk("62 實樹:第二次起沿用索引、明顯比原尺快", not again and t_next < max(0.5, t_orig / 5),
        f"原尺 {t_orig:.1f}s · 首次(含建索引){t_new:.1f}s · 之後 {t_next:.2f}s")
    chk("63 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ok = rc == 0 and all(results)
    print(f"  [計] {STEM} {VERSION} 本版 {sum(results)}/{len(results)} · 前版 {'PASS' if rc == 0 else 'FAIL'} · 合計 {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    print(f"=== Celeritas 產出契約閘 {VERSION}(薄尾 · 實樹記憶 · 債帳 × 名冊對帳 · 活呼叫索引 · 執法 L102)===")
    return report()


if __name__ == "__main__":
    raise SystemExit(main())
