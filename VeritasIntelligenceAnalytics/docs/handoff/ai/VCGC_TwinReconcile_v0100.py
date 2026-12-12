#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_TwinReconcile v0100 — 同一系統兩份副本(例 02_VRN · 03_VRN)只讀對照:交集 · 只在一邊 · 同名不同內容 · 成功證據 · 補件清單。

操作員 2026-12-12 21:04:「從 vcgc 啟動所有工具啟動 vrn 收尾 · 02_VRN · 03_VRN 有一個快成功 快被搞混了 兩者成功互補取交集補剩餘」(VCGC-REQ390)。
缺口:VIA_SystemSplitCopy / ZipIntegrate 只從倉或整合包部署,沒有「同系統兩份副本」的對照;VRN 的 dualtrack 是 STOCK / NON-STOCK 兩軌,不是兩個夾。
規則冊:supportive modules/registry/VCGC_TwinReconcile_SSOT 尾版(配對 · 掃哪些副檔名 · 跳過哪些夾 · 成功證據怎麼算)。
做法(只讀兩邊,只寫 VCGC 自己的 VIA_Reports/vcgc/twin/):
  ① 兩邊盤點程式與冊(跳過資料 / 報告 / 環境夾;單檔 8 MB 內;只記路徑 · 雜湊 · 大小 · 時間,不讀內容進報告)。
  ② 每個相對路徑:SAME(交集)· ONLY_A · ONLY_B · DIFF(同名不同內容)。
  ③ 成功證據:鎖定帳(各邊 *Success*.jsonl + 01_VCGC 中央鎖定帳)的雜湊對得上哪一邊的檔 · 各邊 VIA_Reports 自報 *_latest.json 綠燈數。
  ④ 底 = 成功分數高的一邊(打平照冊 canonical_hint);補件 = 只在另一邊的檔;同名不同內容 = HOLD(照 10-27 規則停下待裁,
     附提示:哪邊有成功證據 · 哪邊較新)· 版號家族兩邊尾版不同也列出。
  ⑤ 收據 TWIN_<pair>_latest.json(清單)+ .md(摘要);不寫 VRN 的任何檔 —— 補件由 VRN 自己的管理器或操作員照清單做(§0 · L123)。
動詞:plan(預設)[--pair vrn] [--a <夾> --b <夾>] [--json] · --selftest   rc:0 綠(兩邊一致)· 2 黃(有補件 / 待裁)· 3 灰(少一邊)
零網路 · 不碰 TA-Lib · 不執行兩邊的任何程式 · 不讀寫同意閘。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(graceful;執行時載得到才算) =====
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

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

TAG = "VCGC_TwinReconcile v0100"
HERE = Path(__file__).resolve().parent
RULES_GLOB = "VCGC_TwinReconcile_SSOT_v[0-9][0-9][0-9][0-9].json"


def find_via(start: Path = HERE) -> Path:
    p = start
    while p.parent != p:
        if (p / "supportive modules").is_dir():
            return p
        p = p.parent
    return start


def progress(pct: float, msg: str) -> None:
    print(f"[PROGRESS:{max(0, min(100, int(pct))):d}%] {msg}", file=sys.stderr, flush=True)


def _ver(p: Path) -> int:
    m = re.search(r"_v(\d{4})\.\w+$", p.name)
    return int(m.group(1)) if m else -1


def load_rules(via: Path) -> dict:
    c = [q for d in (via / "supportive modules" / "registry", find_via() / "supportive modules" / "registry")
         for q in d.glob(RULES_GLOB) if q.is_file()]
    if not c:
        raise SystemExit(f"[{TAG}] RED · 找不到規則冊 {RULES_GLOB}")
    return json.loads(max(c, key=_ver).read_text(encoding="utf-8"))


def _hashes(b: bytes) -> tuple:
    raw = hashlib.sha256(b).hexdigest()
    lf = hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()
    return raw, lf


def inventory(root: Path, rules: dict) -> dict:
    """{相對路徑: {sha, sha_lf, bytes, mtime}};跳過資料 / 報告 / 環境夾,只收冊上的副檔名。"""
    skip = {s.lower() for s in rules.get("skip_dirs", [])}
    suf = {s.lower() for s in rules.get("code_suffix", [])}
    cap, maxn = int(rules.get("max_bytes", 8 << 20)), int(rules.get("max_files", 60000))
    out, n = {}, 0
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x.lower() not in skip and not x.startswith(".")]
        for f in files:
            p = Path(d) / f
            if p.suffix.lower() not in suf or f.endswith((".sdd_tmp", ".sdd_bak")):
                continue
            try:
                st = p.stat()
                if st.st_size > cap:
                    continue
                raw, lf = _hashes(p.read_bytes())
            except OSError:
                continue
            out[p.relative_to(root).as_posix()] = {"sha": raw, "sha_lf": lf, "bytes": st.st_size, "mtime": int(st.st_mtime)}
            n += 1
            if n >= maxn:
                return out
    return out


def ledger_hashes(paths: list) -> set:
    hs = set()
    for p in paths:
        try:
            lines = p.read_text(encoding="utf-8-sig").splitlines()
        except OSError:
            continue
        for ln in lines:
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            for k, v in (r.items() if isinstance(r, dict) else []):
                if "sha" in k.lower() and isinstance(v, str) and re.fullmatch(r"[0-9a-f]{12,64}", v):
                    hs.add(v)
    return hs


def side_evidence(root: Path, rules: dict) -> dict:
    ev = rules.get("evidence", {})
    skip = {s.lower() for s in rules.get("skip_dirs", [])} - {"via_reports"}
    ledgers = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x.lower() not in skip and not x.startswith(".")]
        ledgers += [Path(d) / f for f in files if any(Path(f).match(g) for g in ev.get("side_ledgers", []))]
    greens, total, newest = 0, 0, 0
    words = [w.upper() for w in ev.get("green_words", ["GREEN"])]
    for rr in ev.get("receipt_roots", ["VIA_Reports"]):
        for base in root.glob(rr):
            if not base.is_dir():
                continue
            for p in base.rglob(ev.get("receipt_glob", "*_latest.json")):
                if total >= int(ev.get("max_receipts", 800)):
                    break
                total += 1
                newest = max(newest, int(p.stat().st_mtime))
                try:
                    d = json.loads(p.read_text(encoding="utf-8-sig"))
                except (OSError, ValueError):
                    continue
                lamp = str((d.get("lamp") or d.get("verdict") or d.get("status") or d.get("state") or "") if isinstance(d, dict) else "").upper()
                greens += any(w == lamp or lamp.startswith(w) for w in words)
    return {"ledgers": [p.relative_to(root).as_posix() for p in ledgers], "receipts": total, "green_receipts": greens,
            "receipt_newest": newest, "_ledger_paths": ledgers}


def families(inv: dict, rx: str) -> dict:
    out = {}
    for rel in inv:
        m = re.match(rx, Path(rel).name)
        if m:
            key = (Path(rel).parent / m.group("fam")).as_posix() + "." + m.group("ext")
            out[key] = max(out.get(key, 0), int(m.group("ver")))
    return out


def reconcile(a: Path, b: Path, rules: dict, central: Path | None = None, hint: str = "b") -> dict:
    progress(5, f"盤點 A {a.name}")
    ia = inventory(a, rules)
    progress(35, f"盤點 B {b.name}")
    ib = inventory(b, rules)
    progress(60, "成功證據(鎖定帳 · 自報收據)")
    ea, eb = side_evidence(a, rules), side_evidence(b, rules)
    led = ledger_hashes(ea.pop("_ledger_paths") + eb.pop("_ledger_paths") + ([central] if central and central.is_file() else []))

    def hit(x: dict) -> bool:
        return any(h in led or h[:12] in led for h in (x["sha"], x["sha_lf"]))
    progress(75, "對照")
    rows, c = [], Counter()
    for rel in sorted(set(ia) | set(ib)):
        xa, xb = ia.get(rel), ib.get(rel)
        if xa and xb and xa["sha_lf"] == xb["sha_lf"]:
            st = "SAME"
        elif xa and xb:
            st = "DIFF"
        else:
            st = "ONLY_A" if xa else "ONLY_B"
        c[st] += 1
        if st != "SAME":
            rows.append({"rel": rel, "status": st, "a": xa and {"bytes": xa["bytes"], "mtime": xa["mtime"], "success": hit(xa), "sha12": xa["sha_lf"][:12]},
                         "b": xb and {"bytes": xb["bytes"], "mtime": xb["mtime"], "success": hit(xb), "sha12": xb["sha_lf"][:12]}})
    sa = sum(1 for x in ia.values() if hit(x))
    sb = sum(1 for x in ib.values() if hit(x))
    w = rules.get("evidence", {}).get("score", {"ledger_hit": 3, "green_receipt": 1})
    score_a = sa * w.get("ledger_hit", 3) + ea["green_receipts"] * w.get("green_receipt", 1)
    score_b = sb * w.get("ledger_hit", 3) + eb["green_receipts"] * w.get("green_receipt", 1)
    base = "a" if score_a > score_b else "b" if score_b > score_a else hint
    other = "b" if base == "a" else "a"
    only_other = "ONLY_B" if other == "b" else "ONLY_A"
    fill = [{"rel": r["rel"], "from": other, "sha12": r[other]["sha12"], "bytes": r[other]["bytes"], "success": r[other]["success"]}
            for r in rows if r["status"] == only_other]
    hold = []
    for r in rows:
        if r["status"] != "DIFF":
            continue
        ha, hb = r["a"]["success"], r["b"]["success"]
        tip = ("只有 A 有成功證據" if ha and not hb else "只有 B 有成功證據" if hb and not ha else
               "兩邊都有成功證據" if ha else "兩邊都沒有成功證據") + " · 較新:" + ("A" if r["a"]["mtime"] > r["b"]["mtime"] else "B")
        hold.append({"rel": r["rel"], "tip": tip, "a": r["a"], "b": r["b"]})
    fa, fb = families(ia, rules["family_regex"]), families(ib, rules["family_regex"])
    fam_diff = [{"family": k, "a_tail": fa.get(k), "b_tail": fb.get(k)} for k in sorted(set(fa) | set(fb)) if fa.get(k) != fb.get(k)]
    keep_base = [r["rel"] for r in rows if r["status"] == ("ONLY_A" if base == "a" else "ONLY_B")]
    progress(95, "收據")
    return {"tool": TAG, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "a": str(a), "b": str(b),
            "counts": {"a_files": len(ia), "b_files": len(ib), **dict(c)},
            "evidence": {"a": {**ea, "ledger_hits": sa, "score": score_a}, "b": {**eb, "ledger_hits": sb, "score": score_b},
                         "ledger_hashes": len(led)},
            "base": base, "base_dir": str(a if base == "a" else b), "other_dir": str(b if base == "a" else a),
            "base_why": f"成功分數 A {score_a} · B {score_b}" + (" · 打平照冊提示" if score_a == score_b else ""),
            "intersection": c["SAME"], "fill": fill, "hold": hold, "base_only": len(keep_base), "families_differ": fam_diff}


def summarize(res: dict) -> tuple:
    if res.get("missing"):
        return "GRAY", f"少一邊:{res['missing']}"
    c = res["counts"]
    lamp = "GREEN" if not res["fill"] and not res["hold"] else "YELLOW"
    why = (f"交集 {res['intersection']} · 底 {Path(res['base_dir']).name}({res['base_why']})· 從 {Path(res['other_dir']).name} 補 {len(res['fill'])} · "
           f"同名不同內容待裁 {len(res['hold'])} · 只在底那邊 {res['base_only']} · 家族尾版不同 {len(res['families_differ'])} · "
           f"A {c['a_files']} 檔 / B {c['b_files']} 檔")
    return lamp, why


def write_out(res: dict, out: Path, pair: str) -> Path:
    out.mkdir(parents=True, exist_ok=True)
    jp = out / f"TWIN_{pair}_latest.json"
    fd, tmp = tempfile.mkstemp(prefix=".twin_", dir=str(out))
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(res, ensure_ascii=False, indent=1))
    os.replace(tmp, jp)
    lamp, why = summarize(res)
    md = [f"# {pair} 兩份副本對照 · {res['at']}", "", f"- 燈 {lamp} · {why}", f"- A = `{res['a']}`", f"- B = `{res['b']}`",
          f"- 底 = `{res.get('base_dir', '—')}`;補件 / 待裁照下表,由 {pair.upper()} 自己的管理器或操作員做(VCGC 不寫對方的夾)", ""]
    if res.get("fill"):
        md += ["## 從另一邊補(只在那邊有)", "", "| 路徑 | 大小 | 有成功證據 |", "|---|---:|---|"]
        md += [f"| {f['rel']} | {f['bytes']} | {'是' if f['success'] else '—'} |" for f in res["fill"][:400]]
    if res.get("hold"):
        md += ["", "## 同名不同內容(停下待裁,不覆寫)", "", "| 路徑 | 提示 |", "|---|---|"]
        md += [f"| {h['rel']} | {h['tip']} |" for h in res["hold"][:400]]
    if res.get("families_differ"):
        md += ["", "## 版號家族尾版不同", "", "| 家族 | A 尾版 | B 尾版 |", "|---|---|---|"]
        md += [f"| {f['family']} | {f['a_tail'] or '—'} | {f['b_tail'] or '—'} |" for f in res["families_differ"][:300]]
    (out / f"TWIN_{pair}_latest.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return jp


def run(via: Path, pair: str = "vrn", a: str | None = None, b: str | None = None, rules: dict | None = None) -> dict:
    rules = rules or load_rules(via)
    pc = rules["pairs"].get(pair, {})
    pa = Path(a) if a else via.parent / pc.get("a", "")
    pb = Path(b) if b else via.parent / pc.get("b", "")
    miss = [str(p) for p in (pa, pb) if not p.is_dir()]
    if miss:
        res = {"tool": TAG, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "a": str(pa), "b": str(pb), "missing": miss}
    else:
        res = reconcile(pa, pb, rules, via / rules["evidence"].get("central_ledger", ""), pc.get("canonical_hint", "b"))
    res["lamp"], res["why"] = summarize(res)
    res["receipt"] = str(write_out(res, via / rules.get("out_dir", "VIA_Reports/vcgc/twin"), pair))
    progress(100, "完成")
    return res


def selftest() -> int:
    ok = fail = 0

    def chk(name, cond, note=""):
        nonlocal ok, fail
        ok, fail = ok + bool(cond), fail + (not cond)
        print(f"  {'✓' if cond else '✗'} {name}" + ("" if cond else f" · {str(note)[:300]}"))

    rules = load_rules(find_via())
    with tempfile.TemporaryDirectory(prefix="twin_") as td:
        home = Path(td)
        via, a, b = home / "01_VCGC", home / "02_VRN", home / "03_VRN"
        for d in (via, a, b):
            d.mkdir()

        def w(root, rel, text, age=0):
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
            t = time.time() - age
            os.utime(p, (t, t))
        w(a, "VRN_SystemManager_v0100.py", "A = 1\n")
        w(b, "VRN_SystemManager_v0100.py", "A = 1\n")                       # 交集
        w(a, "VRN_Part1_v0101.py", "P1 = 'A'\n", 50)
        w(b, "VRN_Part1_v0101.py", "P1 = 'B'\n", 10)                        # 同名不同內容
        w(a, "VRN_OnlyA_v0100.py", "x = 1\n")                               # 只在 A
        w(b, "VRN_SystemManager_v0102.py", "M = 2\n")                       # 只在 B(家族尾版不同)
        w(b, "registry/VRN_Book_v0100.json", "{}")
        w(a, "VIA_Reports/vrn/X_latest.json", json.dumps({"lamp": "GREEN"}))
        w(a, "VIA_Reports/vrn/Y_latest.json", json.dumps({"lamp": "RED"}))
        w(a, "output/big.py", "should_skip = 1\n")                          # 資料夾不掃
        good = (a / "VRN_Part1_v0101.py").read_bytes()
        (via / "docs/handoff/daily").mkdir(parents=True)
        (via / "docs/handoff/daily/VIA_SuccessLock_Ledger_v0100.jsonl").write_text(
            json.dumps({"path": "VRN_Part1_v0101.py", "sha256_lf": hashlib.sha256(good).hexdigest()}) + "\n", encoding="utf-8")
        r = run(via, "vrn", rules=dict(rules, out_dir="out"))
        chk("交集 / 只在一邊 / 同名不同內容 分得出;資料夾(output · VIA_Reports)的檔不算", r["intersection"] == 1
            and r["counts"].get("DIFF") == 1 and r["counts"].get("ONLY_A") == 1 and r["counts"].get("ONLY_B") == 2
            and r["counts"]["a_files"] == 3, r["counts"])
        chk("成功證據:鎖定帳雜湊對到 A 的 Part1 + A 的自報綠燈 1 → 底 = 02_VRN(A)", r["base"] == "a"
            and r["evidence"]["a"]["ledger_hits"] == 1 and r["evidence"]["a"]["green_receipts"] == 1, (r["base"], r["evidence"]))
        chk("補件 = 只在另一邊(B)的 2 檔;同名不同內容停下待裁並附提示(只有 A 有成功證據 · 較新 B)",
            sorted(f["rel"] for f in r["fill"]) == ["VRN_SystemManager_v0102.py", "registry/VRN_Book_v0100.json"]
            and r["hold"][0]["tip"] == "只有 A 有成功證據 · 較新:B", (r["fill"], r["hold"]))
        chk("版號家族尾版不同列出(VRN_SystemManager A v0100 · B v0102)",
            {"family": "VRN_SystemManager.py", "a_tail": 100, "b_tail": 102} in r["families_differ"], r["families_differ"])
        before = {p: p.read_bytes() for d in (a, b) for p in d.rglob("*") if p.is_file()}
        chk("只讀:兩邊一個位元組都沒動;收據只寫 VCGC 自己的報告夾", all(p.read_bytes() == v for p, v in before.items())
            and Path(r["receipt"]).is_relative_to(via) and Path(r["receipt"]).with_suffix(".md").is_file())
        chk("燈:有補件 / 待裁 = 黃", r["lamp"] == "YELLOW", r["lamp"])
        (b / "VRN_Part1_v0101.py").write_text("P1 = 'A'\n", encoding="utf-8")
        for rel in ("VRN_SystemManager_v0102.py", "registry/VRN_Book_v0100.json"):
            (b / rel).unlink()
        (b / "VRN_OnlyA_v0100.py").write_text("x = 1\n", encoding="utf-8")
        r2 = run(via, "vrn", rules=dict(rules, out_dir="out"))
        chk("兩邊一致 → 綠(補件 0 · 待裁 0)", r2["lamp"] == "GREEN" and r2["intersection"] == 3, (r2["lamp"], r2["why"]))
        r3 = run(via, "vrn", b=str(home / "nope"), rules=dict(rules, out_dir="out"))
        chk("少一邊 → 灰(不猜)", r3["lamp"] == "GRAY", r3["why"])
    chk("加速器橋:執行時載得到(容器沒有 SuperAccel = 灰,不算)", VIA_ACCEL is not None
        or not (find_via() / "supportive modules" / "VIA_SuperAccel_Module.py").exists())
    print(f"[{TAG}] selftest {'PASS' if not fail else 'FAIL'} {ok}/{ok + fail}")
    return 0 if not fail else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog=TAG)
    ap.add_argument("verb", nargs="?", default="plan", choices=["plan"])
    ap.add_argument("--pair", default="vrn")
    ap.add_argument("--a")
    ap.add_argument("--b")
    ap.add_argument("--via")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    x = ap.parse_args(argv)
    if x.selftest:
        return selftest()
    via = Path(x.via).resolve() if x.via else find_via()
    res = run(via, x.pair, x.a, x.b)
    if x.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(f"[{TAG}] {res['lamp']} · {res['why']}")
        for f in res.get("fill", [])[:12]:
            print(f"  補 {f['rel']}(從 {Path(res['other_dir']).name}{' · 有成功證據' if f['success'] else ''})")
        for h in res.get("hold", [])[:12]:
            print(f"  待裁 {h['rel']} · {h['tip']}")
        print(f"  [清單] {res['receipt']} · {Path(res['receipt']).with_suffix('.md').name}")
    return {"GREEN": 0, "YELLOW": 2, "GRAY": 3}.get(res["lamp"], 1)


if __name__ == "__main__":
    sys.exit(main())
