#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_ZipIntegrate v0100 — 把 Downloads 裡交付的 zip 安全落進 01_VCGC,再用 VCGC 省 Token 工具做全景檢視 + 剩下的驗收。

操作員 2026-12-11 23:08:GATEMAP_latest.html · VIA_VCGC_ENG01_v0100 (4)(5).zip · VIA_VCGC_Diagram_20261211 (4)(5).zip ·
VIA_Panorama_Engines_20261211 (3).zip「整合進 vcgc(01_VCGC),用 vcgc token-saving tools to do panorama review and the remaining」(VCGC-REQ384)。
缺口:SplitCopy 只從倉部署;EngineIntake 只讀不寫;沒有「下載 zip → 01_VCGC → 全景檢視」的動詞 → 本檔。
規則正本 = 冊 `supportive modules/registry/VCGC_ZipIntegrate_SSOT` 尾版(來源夾 · 各包對映 · 寫入政策 · 檢視步驟)。

整合(每一包取 Downloads 裡最新的那一個;(4)(5) 這種重複下載只用最新,其餘記「被取代」):
  NEW 補上 · SAME 不動 · UPDATED 舊檔先搬 _retired/intake_<時間>/(以搬代刪)再換新(本輪交付件)·
  CONFLICT 不覆寫,收件放 VIA_Reports/vcgc/integrate/conflicts/<時間>/ 待裁(倉內複本 vs 主機上可能較新的改動)·
  FOREIGN VRN / VDF / VAP 的檔 VCGC 不代寫(L123)· REFUSED 成員路徑跳出 01_VCGC(zip-slip)= 紅。
  FILLED 工具鎖冊要的檔 01_VCGC 沒有 → 從旁邊 00_Shared 補(舊版分家把共用件留在那)· MISSING 兩邊都沒有 = 紅。
  VDF / VRN 狀態:只讀它們自己寫的 *_latest.json 收據(不執行它們的管理器、不寫它們的夾);過期 = 黃 · 沒有 = 灰。
  寫入:暫存檔 → os.replace(原子換檔);plan 動詞只算不寫。
檢視(冊 review 欄,逐步子行程,各有逾時):token 工具 tools · scan · delta · hydra(只掃整合進來的 .py,乾跑)·
  EngineIntake 清點 · ENG01 check / verify / vcgc · 繪圖引擎 check / build · 整合進來的 .py 全編譯。
  每步的燈:有 JSON 戰報就讀它的燈;否則取輸出第一個燈字(總結列;冊可改 worst = 逐列清單取最差);都沒有就看結束碼(0 綠 · 2 黃 · 其他紅)。
輸出:VIA_Reports/vcgc/integrate/INTEGRATE_latest.{json,html} + paste 包(≤ 60 行,末行 NEXT:);頁面視覺照圖表視覺鎖冊(有繪圖引擎就借它的 css · header)。
  STALE 同一路徑整合包(最新交付,先落)已帶不同內容 → 這包是舊交付,不寫(Downloads 裡 (4)(5) 可能早於最後幾輪修正)。
動詞:plan · run [--open] · review [--open] · --selftest   (--via <01_VCGC> · --src <夾>… 可覆寫;預設自己找:冊 via_candidates)
零網路 · 不碰 TA-Lib · 不讀寫同意閘 · 不裝任何東西。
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import argparse
import ast
import hashlib
import html
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import webbrowser
import zipfile
from collections import Counter
from pathlib import Path

TAG = "VCGC_ZipIntegrate v0100"
HERE = Path(__file__).resolve().parent
LAMPS = ("GREEN", "YELLOW", "RED", "GRAY")
RANK = {"GRAY": 0, "GREEN": 1, "YELLOW": 2, "RED": 3}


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


def tail(via: Path, pattern: str) -> Path | None:
    c = sorted(via.glob(pattern), key=lambda p: (_ver(p), p.name))
    return c[-1] if c else None


SIB_SKIP = {"_retired", "VIA_RetiredEngines", "references", "intake", "__pycache__", ".git", "graphify-out", "VIA_Reports"}


def sibling_tail(via: Path, rel: str) -> Path | None:
    """旁邊系統的管理器:先照冊給的路徑找;主機分家後夾的排法不同(例 03_VRN 把管理器放在根或 VRN_Modules)
    → 在那個系統夾裡照檔名往下找,跳過退役 / 參考 / 收件 / 報告夾,取版號最高的。"""
    hit = tail(via.parent, rel)
    if hit is not None:
        return hit
    root = via.parent / Path(rel).parts[0]
    if not root.is_dir():
        return None
    c = [q for q in root.rglob(Path(rel).name) if q.is_file() and not (SIB_SKIP & set(q.relative_to(root).parts[:-1]))]
    return max(c, key=lambda q: (_ver(q), q.name)) if c else None


def locate_via() -> Path:
    """01_VCGC 在哪:冊 via_candidates(OneDrive 文件 → 文件)先;都沒有才用本檔往上找(本檔已在 01_VCGC 裡的情況)。"""
    try:
        for c in load_rules(find_via()).get("via_candidates", []):
            p = Path(os.path.expanduser(c))
            if (p / "supportive modules").is_dir():
                return p
    except FileNotFoundError:
        pass
    return find_via()


def load_rules(via: Path) -> dict:
    """冊:執行中這支工具旁邊那本優先(整合包帶的最新;同版號也取它),01_VCGC 裡的較新版號才用它 —— 免得先讀到上一輪留下的舊冊。"""
    pat = "supportive modules/registry/VCGC_ZipIntegrate_SSOT_v*.json"
    own, there = tail(find_via(), pat), tail(via, pat)
    p = own if (own is not None and (there is None or _ver(own) >= _ver(there))) else there
    if p is None:
        raise FileNotFoundError("找不到 VCGC_ZipIntegrate_SSOT_v*.json")
    d = json.loads(p.read_text(encoding="utf-8"))
    d["_path"] = p.name
    return d


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def src_dirs(rules: dict, override: list | None) -> list:
    raw = override or rules.get("src_dirs", [])
    return [Path(os.path.expanduser(x)) for x in raw if Path(os.path.expanduser(x)).is_dir()]


def clean_name(name: str) -> str:
    """瀏覽器重複下載加的「 (1)」拿掉:X_v0101 (1).py → X_v0101.py。"""
    return re.sub(r" \(\d+\)(?=\.[^.]+$)", "", name)


def pick(rules: dict, dirs: list) -> list:
    """每一包:所有來源夾裡符合 glob 的,取修改時間最新的那個;其餘記被取代。all=true 的包(版號鏈)每個檔名各取最新一個。"""
    out = []
    for pk in rules["packages"]:
        found = sorted({p.resolve() for d in dirs for p in d.glob(pk["glob"]) if p.is_file()}, key=lambda p: (p.stat().st_mtime, p.name))
        if pk.get("all") and found:
            by = {}
            for p in found:
                by.setdefault(clean_name(p.name), []).append(p)
            for name, ps in sorted(by.items()):
                out.append({"pkg": dict(pk, key=f"{pk['key']}:{name}"), "chosen": ps[-1], "superseded": [str(p) for p in ps[:-1]]})
            continue
        out.append({"pkg": pk, "chosen": found[-1] if found else None, "superseded": [str(p) for p in found[:-1]]})
    return out


CLASS_GLOB = "supportive modules/registry/VCGC_DeliveryClass_SSOT_v*.json"


def load_classes(via: Path) -> dict | None:
    """交付件分類法冊(VCGC-REQ389):執行中這支工具旁邊那本優先,01_VCGC 裡較新版號才用它;都沒有 = 不分類(照舊只認 packages)。"""
    own, there = tail(find_via(), CLASS_GLOB), tail(via, CLASS_GLOB)
    p = own if (own is not None and (there is None or _ver(own) >= _ver(there))) else there
    if p is None:
        return None
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except ValueError:
        return None
    d["_path"] = p.name
    return d


def _zip_profile(path: Path, data_suffix: list) -> tuple:
    """(有沒有 .py, 資料檔占比);讀不到回 (None, 0)。只看成員名,不解壓。"""
    try:
        with zipfile.ZipFile(path) as zf:
            names = [n for n in zf.namelist() if not n.endswith("/")]
    except (zipfile.BadZipFile, OSError):
        return None, 0.0
    if not names:
        return False, 0.0
    data = sum(1 for n in names if Path(n).suffix.lower() in data_suffix)
    return any(n.endswith(".py") for n in names), data / len(names)


def classify_downloads(book: dict, dirs: list, claimed: set) -> list:
    """冊 packages 沒認領的 VIA 交付件 → 照分類法冊依序分類,回與 pick() 同形的清單(pkg 是當場組的)。
    stage = 落到收件區(VIA_Reports/vcgc/received/…);refuse = 只列(資料 / 別系統 / 太大);list = 分不出類,只列。"""
    sc = book.get("scope", {})
    rx = re.compile(sc.get("name_regex", "(?i)^via[_-]"))
    cutoff = time.time() - float(sc.get("window_days", 14)) * 86400
    dsuf = [x.lower() for x in book.get("data_suffix", [])]
    files = sorted({p.resolve() for d in dirs for p in d.iterdir()
                    if p.is_file() and rx.search(p.name) and p.resolve() not in claimed and p.stat().st_mtime >= cutoff},
                   key=lambda p: (p.stat().st_mtime, p.name))
    groups = {}
    for p in files:
        groups.setdefault(clean_name(p.name), []).append(p)
    out = []
    for name, ps in sorted(groups.items()):
        chosen, suf = ps[-1], Path(name).suffix.lower()
        stem = re.sub(r"\W+", "_", Path(name).stem).strip("_")
        has_py, dshare = _zip_profile(chosen, dsuf) if suf == ".zip" else (suf == ".py", 1.0 if suf in dsuf else 0.0)
        if has_py:
            dshare = 0.0                                  # 有程式的包算引擎(包裡的資料檔照 skip_member_regex 不收);只有名字像快取才當資料
        base = {"zh": "", "policy": "replace_with_backup", "superseded_note": True}
        pkg = None
        for c in book.get("classes", []):
            if c["key"] == "foreign" and re.search(c["name_regex"], name):
                owner = re.match(c["name_regex"], name).group(1).upper()
                pkg = dict(base, refuse="FOREIGN", owner=owner, why=f"{owner} 的交付件:{c['why']}")
            elif c["key"] == "data" and (re.search(c["name_regex"], name) or suf in dsuf or dshare >= c.get("data_share", 0.5)):
                pkg = dict(base, refuse="DATA", owner=c.get("owner", "VDF"), why=c["why"])
            elif chosen.stat().st_size > int(sc.get("max_bytes", 1 << 30)):
                pkg = dict(base, refuse="TOO_BIG", owner="操作員", why=f"單檔超過 {int(sc['max_bytes']) >> 20} MB:不收,請改用整合包或指名路徑")
            elif c["key"] == "engine" and suf in c.get("suffix", []) and has_py:
                pkg = dict(base, root_map={"": c["dest"].format(stem=stem)}, skip_member_regex=c.get("skip_member_regex", []), intake=True, why=c["why"])
            elif c["key"] in ("tool", "doc", "evidence") and suf in c.get("suffix", []):
                pkg = dict(base, kind="file", dest=c["dest"], intake=bool(c.get("intake")), why=c["why"])
            elif c["key"] == "other":
                pkg = dict(base, refuse="LISTED", owner="—", why=c["why"])
            if pkg is not None:
                pkg.update(key=f"class:{c['key']}:{name}", zh=f"分類法 · {c['zh']}", cls=c["key"])
                break
        if pkg is None:
            pkg = dict(base, key=f"class:other:{name}", zh="分類法 · 其他", refuse="LISTED", owner="—", why="冊上沒有 other 類:只列")
        out.append({"pkg": pkg, "chosen": chosen, "superseded": [str(p) for p in ps[:-1]]})
    return out


def map_member(name: str, root_map: dict) -> str | None:
    for pre in sorted(root_map, key=len, reverse=True):
        if name.startswith(pre):
            return root_map[pre] + name[len(pre):]
    return None


def _safe(via: Path, rel: str) -> Path | None:
    dest = (via / rel).resolve()
    return dest if dest.is_relative_to(via.resolve()) and ".." not in Path(rel).parts else None


def _write_atomic(dest: Path, data: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".intake_", dir=str(dest.parent))
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.replace(tmp, dest)


def system_of(rel: str, member: str, listed: str, rules: dict) -> str:
    """別系統判定不靠包內清單:冊 foreign_paths 的路徑規則先判(每包都套);清單說是別系統也算。fail closed。"""
    for name, pats in rules.get("foreign_paths", {}).items():
        if any(re.search(px, rel) or re.search(px, member) for px in pats):
            return name
    return listed if listed in rules.get("foreign_paths", {}) else (listed or "")


def integrate(rules: dict, via: Path, dirs: list, apply: bool, ts: str) -> dict:
    via = via.resolve()
    skip = [re.compile(x) for x in rules.get("skip_member_regex", [])]
    backup = via / rules["backup_dir"].format(ts=ts)
    conflict = via / rules["conflict_dir"].format(ts=ts)
    rows, pkgs, latest = [], [], {}
    picks = sorted(pick(rules, dirs), key=lambda x: not x["pkg"].get("precedence"))   # 整合包(最新交付)先落
    book = load_classes(via)
    if book:                                              # 交付件分類法(VCGC-REQ389):冊 packages 沒認領的 VIA 交付件
        claimed = {Path(x["chosen"]).resolve() for x in picks if x["chosen"]} | {Path(s).resolve() for x in picks for s in x["superseded"]}
        picks += classify_downloads(book, dirs, claimed)
    for i, pk in enumerate(picks):
        p = pk["pkg"]
        progress(5 + 30 * i / max(1, len(picks)), f"ACC20_DEPLOY 整合 {p['key']}")
        info = {"key": p["key"], "zh": p["zh"], "policy": p["policy"], "chosen": str(pk["chosen"]) if pk["chosen"] else None,
                "superseded": pk["superseded"], "counts": Counter()}
        pkgs.append(info)
        if pk["chosen"] is None:
            info["lamp"] = "GRAY"
            info["why"] = f"Downloads 裡沒有 {p['glob']}"
            continue
        if p.get("refuse"):                               # 分類法:資料 / 別系統 / 太大 / 分不出類 → 只列,不寫
            st = {"DATA": "DATA", "FOREIGN": "FOREIGN", "TOO_BIG": "TOO_BIG"}.get(p["refuse"], "LISTED")
            info.update(lamp="YELLOW" if st in ("DATA", "TOO_BIG") else "GRAY", why=f"交 {p.get('owner')}:{p['why']}", refused=True, cls=p.get("cls"))
            info["counts"] = {st: 1}
            rows.append({"pkg": p["key"], "member": pk["chosen"].name, "rel": None, "status": st, "lamp": info["lamp"], "why": info["why"]})
            continue
        if p.get("cls"):
            info.update(cls=p["cls"], intake=bool(p.get("intake")), why=p.get("why"))
        items = []
        if p.get("kind") == "file":
            items.append((pk["chosen"].name, p["dest"] + clean_name(pk["chosen"].name), pk["chosen"].read_bytes(), ""))
        else:
            try:
                zf = zipfile.ZipFile(pk["chosen"])
            except zipfile.BadZipFile as ex:
                info.update(lamp="RED", why=f"zip 讀不到:{ex}")
                continue
            systems = {}
            if p.get("manifest") and p["manifest"] in zf.namelist():
                man = json.loads(zf.read(p["manifest"]))
                systems = {r["path"]: r.get("system", "") for r in man.get("files", [])}
            for zi in zf.infolist():
                if zi.is_dir() or any(rx.search(zi.filename) for rx in skip) \
                        or any(re.search(x, zi.filename) for x in p.get("skip_member_regex", [])):
                    continue
                if p.get("manifest") and zi.filename == p["manifest"]:
                    items.append((zi.filename, p.get("manifest_dest", zi.filename), zf.read(zi), "VCGC"))
                    continue
                rel = map_member(zi.filename, p["root_map"])
                if rel is None:
                    rows.append({"pkg": p["key"], "member": zi.filename, "rel": None, "status": "SKIPPED", "lamp": "GRAY", "why": "對映表沒有這個前綴"})
                    info["counts"]["SKIPPED"] += 1
                    continue
                items.append((zi.filename, rel, zf.read(zi), systems.get(zi.filename, "")))
        for member, rel, data, system in items:
            row = {"pkg": p["key"], "member": member, "rel": rel, "sha256": sha(data)}
            system = system_of(rel, member, system, rules)
            dest = _safe(via, rel)
            if dest is None:
                row.update(status="REFUSED", lamp="RED", why="路徑跳出 01_VCGC(zip-slip),拒寫")
            elif rel in latest and latest[rel] != row["sha256"]:
                row.update(status="STALE", lamp="GRAY", why="比整合包帶的最新版舊:不寫(免得倒回舊版)")
            elif system in rules.get("foreign_paths", {}):
                row.update(status="FOREIGN", lamp="GRAY", why=f"{system} 的檔:VCGC 不代寫,交 {system} 自己的 SystemManager")
            elif not dest.exists():
                row.update(status="NEW", lamp="GREEN", why="補上")
                if apply:
                    _write_atomic(dest, data)
            elif sha(dest.read_bytes()) == row["sha256"]:
                row.update(status="SAME", lamp="GREEN", why="內容相同,不動")
            elif p["policy"] == "replace_with_backup":
                bk = backup / rel
                row.update(status="UPDATED", lamp="GREEN", why=f"舊檔搬 {bk.relative_to(via).as_posix()} 後換新", backup=bk.relative_to(via).as_posix())
                if apply:
                    bk.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(dest), str(bk))
                    _write_atomic(dest, data)
            else:
                cf = conflict / rel
                row.update(status="CONFLICT", lamp="YELLOW", why=f"01_VCGC 已有不同內容:不覆寫,收件放 {cf.relative_to(via).as_posix()} 待裁",
                           staged=cf.relative_to(via).as_posix())
                if apply:
                    _write_atomic(cf, data)
            if p.get("precedence") and dest is not None:
                latest[rel] = row["sha256"]
            info["counts"][row["status"]] += 1
            rows.append(row)
        c = info["counts"]
        info["lamp"] = "RED" if c["REFUSED"] else ("YELLOW" if c["CONFLICT"] else "GREEN")
        info["counts"] = dict(c)
    return {"packages": pkgs, "rows": rows, "backup_dir": backup.relative_to(via).as_posix(), "conflict_dir": conflict.relative_to(via).as_posix()}


def _fill_root(base: str, via: Path, bundle: Path) -> Path:
    """補件來源夾:一般是 01_VCGC 旁邊的夾;「@bundle:X」= 執行中這支工具所在的整合包裡的 X(包帶來的工具副本)。"""
    return bundle / base[len("@bundle:"):] if base.startswith("@bundle:") else via.parent / base


def stage_fill(zips: list, tmp: Path) -> int:
    """這次選中的壓縮檔裡帶的 _fill/(鎖冊工具副本)攤到 tmp/_fill/,給 shared_fill 當「@bundle:_fill」來源;
    從已安裝的 01_VCGC 入口執行時也找得到(不必先手動解壓)。同一路徑先選中的包贏(整合包排在最前)。回攤了幾個檔。"""
    n = 0
    for z in zips:
        if z.suffix.lower() != ".zip" or not z.is_file():
            continue
        try:
            with zipfile.ZipFile(z) as zf:
                for m in zf.namelist():
                    if not m.startswith("_fill/") or m.endswith("/"):
                        continue
                    d = _safe(tmp, m)
                    if d is None or d.exists():
                        continue
                    d.parent.mkdir(parents=True, exist_ok=True)
                    d.write_bytes(zf.read(m))
                    n += 1
        except (zipfile.BadZipFile, OSError):
            continue
    return n


def shared_fill(rules: dict, via: Path, apply: bool, bundle: Path | None = None) -> list:
    """工具鎖冊要的檔(01_VCGC/…)在 01_VCGC 裡沒有 → 依序從旁邊 00_Shared 等夾、最後從整合包帶來的 _fill 同路徑補(含同家族前版鏈);只補不蓋;都沒有 = 紅。"""
    sf = rules.get("shared_fill") or {}
    bundle = find_via(HERE) if bundle is None else bundle
    lock = via / sf.get("lock", "")
    if not sf or not lock.is_file():
        return []
    try:
        book = json.loads(lock.read_text(encoding="utf-8"))
    except ValueError:
        return [{"pkg": "sharedfill", "member": sf["lock"], "rel": sf["lock"], "status": "MISSING", "lamp": "RED", "why": "工具鎖冊讀不到(JSON 壞)"}]
    rows, pre = [], sf.get("prefix", "01_VCGC/")
    want = [(key, v["path"][len(pre):]) for key, v in book.items()
            if isinstance(v, dict) and isinstance(v.get("path"), str) and v["path"].startswith(pre)]
    want += [(f"{key}+", rel) for key, rels in (sf.get("companions") or {}).items() for rel in rels]   # 鎖冊工具載入時要的旁檔
    for key, rel in want:
        dest = _safe(via, rel)
        if dest is None or (dest.exists() and not sf.get("chain")):
            continue
        bases = [(base, _fill_root(base, via, bundle)) for base in sf.get("from", [])]
        has_tail = [base for base, r in bases if (r / rel).is_file()]
        if not has_tail and dest.exists():
            continue                              # 尾版在、來源都沒有:前版鏈補不了也不算缺(尾版自己載入時會報)
        if not has_tail:
            rows.append({"pkg": "sharedfill", "member": key, "rel": rel, "status": "MISSING", "lamp": "RED",
                         "why": f"鎖冊 {key} 要的檔 01_VCGC 沒有,旁邊 {' / '.join(sf.get('from', []))} 也沒有:要從倉重新分家(SplitCopy)"})
            continue
        stem, suf = Path(rel).stem, Path(rel).suffix
        fam = re.sub(r"_v\d{4}$", "", stem)
        want_names = {Path(rel).name}
        if sf.get("chain"):                       # 家族成員逐一找:每一支從排在最前、有它的來源補(來源可以不同夾)
            for base, r in bases:
                d = (r / rel).parent
                if d.is_dir():
                    want_names |= {q.name for q in d.glob(f"{fam}_v*{suf}") if re.fullmatch(re.escape(fam) + r"_v\d{4}", q.stem)}
        for name in sorted(want_names):
            grel = (Path(rel).parent / name).as_posix()
            gdest = via / grel
            if gdest.exists():
                continue
            hit = next(((base, r / grel) for base, r in bases if (r / grel).is_file()), None)
            if hit is None:
                continue
            g = hit[1]
            rows.append({"pkg": "sharedfill", "member": key, "rel": grel, "sha256": sha(g.read_bytes()), "status": "FILLED", "lamp": "GREEN",
                         "why": f"鎖冊 {key} 要的檔:從 {hit[0]}/{grel} 補進來(只補不蓋)"})
            if apply:
                _write_atomic(gdest, g.read_bytes())
    return rows


def monitor_step(rules: dict, via: Path, system: str) -> dict:
    """別系統自報狀態:只讀它自己寫的 *_latest.json(不執行它的 SystemManager、不寫它的夾);過期 = 黃;沒有 = 灰。"""
    mc = rules.get("monitor") or {}
    sysc = (mc.get("systems") or {}).get(system, {})
    found = []
    for base in mc.get("bases", [""]):
        for d in sysc.get("dirs", []):
            root = via.parent / base / d
            if root.is_dir():
                found += [p for p in root.rglob("*_latest.json") if len(p.relative_to(root).parts) <= 3]
    note = (mc.get("operator_notes") or {}).get(system)
    rows = []
    for p in sorted(set(found), key=lambda x: x.stat().st_mtime, reverse=True)[:8]:
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (ValueError, OSError, UnicodeDecodeError):
            continue
        lamp = next((data.get(k) for k in mc.get("lamp_keys", ["lamp"]) if isinstance(data, dict) and data.get(k) in LAMPS), None)
        if lamp:
            age = (time.time() - p.stat().st_mtime) / 3600
            rows.append({"file": p.relative_to(via.parent).as_posix(), "lamp": lamp, "age_h": round(age, 1)})
    if not rows:
        return {"lamp": "GRAY", "summary": f"{system} 沒有自報收據(還沒跑它自己的 monitor / 收尾)" + (f" · {note}" if note else ""), "receipts": []}
    head = rows[0]
    lamp = head["lamp"]
    if head["age_h"] > mc.get("stale_hours", 48) and lamp != "RED":
        lamp = "YELLOW"
    return {"lamp": lamp, "summary": f"{system} 自報 {head['lamp']} · {Path(head['file']).name} · {head['age_h']} 小時前"
                                    + (" · 過期" if head["age_h"] > mc.get("stale_hours", 48) else "") + (f" · {note}" if note else ""),
            "receipts": rows, "bad": [f"{r['lamp']} {r['file']}" for r in rows if r["lamp"] in ("RED", "YELLOW")][:4]}


# ---------------------------------------------------------------- 檢視
def token_tool(via: Path) -> Path | None:
    lock = via / "supportive modules" / "registry" / "VIA_ToolVersion_Lock_v0100.json"
    if lock.is_file():
        try:
            rel = json.loads(lock.read_text(encoding="utf-8"))["token"]["path"]
            for cand in (via.parent / rel, via / Path(*Path(rel).parts[1:])):
                if cand.is_file():
                    return cand
        except (ValueError, KeyError, TypeError) as ex:
            print(f"[{TAG}] 鎖冊讀不到 token 路徑({type(ex).__name__}),改取 CGC_MDL158 尾版", file=sys.stderr)
    return tail(via, "supportive modules/registry/CGC_MDL158_VIAPanoramaAuditRepair_v*.py")


def _get(d: dict, dotted: str):
    for k in dotted.split("."):
        d = d.get(k) if isinstance(d, dict) else None
    return d


def text_lamp(text: str, mode: str = "first") -> str | None:
    """輸出裡的燈字:first = 第一個(各工具第一列是總結燈)· worst = 最差(輸出是逐列燈清單)。"""
    hit = re.findall(r"\b(GREEN|YELLOW|RED)\b", text or "")
    if not hit:
        return None
    return hit[0] if mode == "first" else max(hit, key=lambda x: RANK[x])


def compile_check(via: Path, files: list) -> dict:
    bad = []
    for rel in files:
        try:
            src = (via / rel).read_text(encoding="utf-8-sig")
            compile(ast.parse(src), rel, "exec")
        except (OSError, SyntaxError, ValueError, UnicodeDecodeError) as ex:
            bad.append(f"{rel}: {type(ex).__name__}: {str(ex)[:120]}")
    return {"lamp": "RED" if bad else ("GREEN" if files else "GRAY"), "summary": f"{len(files) - len(bad)}/{len(files)} 編譯過", "bad": bad[:20]}


def review_zips(zips: list, rx: list, tmp: Path) -> list:
    """檢視用的壓縮檔:有成員符合 rx(冊 review_skip_member_regex,如整合包帶來的 _fill/ 工具副本)就在 tmp 出一份去掉那些成員的同名副本;沒有就用原檔。"""
    if not rx:
        return list(zips)
    outz = []
    for z in zips:
        z = Path(z)
        try:
            with zipfile.ZipFile(z) as zf:
                names = zf.namelist()
                drop = [n for n in names if any(re.search(r, n) for r in rx)]
                if not drop:
                    outz.append(z)
                    continue
                d = tmp / f"{len(outz):02d}"
                d.mkdir(parents=True, exist_ok=True)
                with zipfile.ZipFile(d / z.name, "w", zipfile.ZIP_DEFLATED) as wz:
                    for n in names:
                        if n not in drop:
                            wz.writestr(zf.getinfo(n), zf.read(n))
                outz.append(d / z.name)
        except (zipfile.BadZipFile, OSError):
            outz.append(z)
    return outz


def review(rules: dict, via: Path, zips: list, integrated_py: list, out: Path) -> list:
    with tempfile.TemporaryDirectory(prefix="vcgc_rvz_") as td:
        return _review(rules, via, review_zips(zips, rules.get("review_skip_member_regex", []), Path(td)), integrated_py, out)


def _review(rules: dict, via: Path, zips: list, integrated_py: list, out: Path, span: tuple = (40, 40)) -> list:
    """span = (起點 %, 寬度 %):檢視 40–80、收尾 80–98,進度條一路往前不倒退。"""
    res = []
    tok = token_tool(via)
    steps = rules.get("review", [])
    for i, st in enumerate(steps):
        progress(span[0] + span[1] * i / max(1, len(steps)), f"ACC07_PANORAMA {st['key']}")
        row = {"key": st["key"], "zh": st["zh"], **({"owner": st["owner"]} if st.get("owner") else {})}
        if st.get("builtin") == "compile":
            row.update(compile_check(via, integrated_py))
            res.append(row)
            continue
        if st.get("builtin") == "monitor":
            row.update(monitor_step(rules, via, st["system"]))
            res.append(row)
            continue
        if "@zips" in st["args"] and not zips:
            row.update(lamp="GRAY", summary="下載夾沒有這次的來源件(已清掉或還沒下載):這一步不跑")
            res.append(row)
            continue
        sib = st["tool"].startswith("../")                # 旁邊系統自己的管理器(../03_VRN/… · ../02_VDF/…):只叫它的動詞,它寫它自己的收據
        tool = tok if st["tool"] == "@token" else (sibling_tail(via, st["tool"][3:]) if sib else tail(via, st["tool"]))
        if tool is None:
            row.update(lamp="GRAY", summary=f"{'旁邊' if sib else '01_VCGC 裡'}沒有 {st['tool']}(這一步未跑)")
            res.append(row)
            continue
        args = []
        for a in st["args"]:
            if a == "@zips":
                args += [str(z) for z in zips]
            elif a == "@integrated_py":
                args += [str(via / f) for f in integrated_py]
            else:
                args.append(a.replace("@via", str(via)).replace("@out", str(out)))
        if st["key"] == "hydra" and not integrated_py:
            row.update(lamp="GRAY", summary="這次沒有整合進來的 .py,hydra 不跑")
            res.append(row)
            continue
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", **st.get("env", {}))   # 檢視不在 01_VCGC 留 __pycache__
        t0 = time.time()
        try:
            cp = subprocess.run([sys.executable, "-W", "ignore", str(tool), *args], capture_output=True, text=True,
                                timeout=st.get("timeout", 600), env=env, cwd=str((via / st["cwd"]).resolve() if st.get("cwd") else via))
            rc, text = cp.returncode, (cp.stdout or "") + "\n" + (cp.stderr or "")
        except subprocess.TimeoutExpired:
            rc, text = None, f"逾時 {st.get('timeout', 600)}s"
        lamp, jdata = None, None
        if st.get("lamp_json"):
            jp = Path(st["lamp_json"].replace("@out", str(out)))
            jp = jp if jp.is_absolute() else via / jp
            if jp.is_file() and jp.stat().st_mtime >= t0 - 1:          # 只認這一步剛寫的戰報,不拿上一輪的
                try:
                    jdata = json.loads(jp.read_text(encoding="utf-8"))
                    lamp = _get(jdata, st.get("lamp_key", "lamp"))
                except ValueError:
                    jdata = None
        lamp = lamp if lamp in LAMPS else (None if st.get("lamp_mode") == "rc"          # rc:燈只看結束碼(輸出裡的燈字是別人的燈,如入口頁三格)
                                           else text_lamp(text, st.get("lamp_mode", rules.get("lamp_mode_default", "first"))))
        if lamp is None:
            lamp = "RED" if rc is None else (st.get("rc_lamp") or rules.get("rc_lamp", {})).get(str(rc), "RED")
        if rc not in (0, 2) and lamp == "GREEN":
            lamp = "YELLOW"                       # 燈字說綠但結束碼不對 → 不認綠
        m = re.search(st["summary_regex"], text) if st.get("summary_regex") else None
        sj = _get(jdata, st["summary_key"]) if (jdata is not None and st.get("summary_key")) else None
        lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.startswith("[PROGRESS") and not ln.startswith("@@PROGRESS")]
        row.update(lamp=lamp, rc=rc, secs=round(time.time() - t0, 1), tool=tool.name,
                   summary=(m.group(0) if m else (f"{st['summary_key']}: {json.dumps(sj, ensure_ascii=False)[:150]}" if sj is not None
                                                      else (lines[0][:160] if lines else ""))),
                   tail=[ln[:200] for ln in lines[-8:]],
                   reds=[ln[:200] for ln in lines if re.search(r"\bRED\b|✗|Traceback|Error|錯", ln)][:12])
        if st.get("foreign_red_demote") and lamp == "RED":
            _foreign_demote(row, lines, via, st["foreign_red_demote"])
        res.append(row)
    return res


def _foreign_demote(row: dict, lines: list, via: Path, fd: dict) -> None:
    """工具註冊燈:紅的列全是鎖冊上「別系統夾」的工具(例 praddle 在 03_VRN)→ VCGC 這邊註冊是全的,降黃並寫明交哪個系統部署。
    只要有一列紅是 01_VCGC 自己的工具,照紅。"""
    try:
        book = json.loads((via / fd.get("lock", "supportive modules/registry/VIA_ToolVersion_Lock_v0100.json")).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    own = fd.get("own_prefix", "01_VCGC/")
    where = {k: v["path"].split("/")[0] for k, v in book.items() if isinstance(v, dict) and isinstance(v.get("path"), str) and not v["path"].startswith(own)}
    red_keys = [m.group(1) for ln in lines for m in [re.match(r"RED\s+([A-Za-z0-9_]+)\s", ln)] if m]
    if red_keys and all(k in where for k in red_keys):
        row["lamp"] = "YELLOW"
        row["owner_gap"] = {k: where[k] for k in red_keys}
        row["reds"] = [f"VCGC 自己的工具註冊全齊;紅的 {len(red_keys)} 支在別系統夾:"
                       + " · ".join(f"{k} → {where[k]}(由該系統自己部署,VCGC 不寫)" for k in red_keys)] + row.get("reds", [])


# ---------------------------------------------------------------- 頁面 · paste 包
def _lock_page(via: Path):
    """借繪圖引擎讀圖表視覺鎖冊(含雜湊驗證)。回 (模組, 鎖冊, None);借不到 / 驗不過回 (None, None, (燈, 原因)) —— 不退任何非鎖冊樣式。"""
    eng = tail(via, "docs/handoff/ai/VCGC_DiagramEngine_v*.py")
    if eng is None:
        return None, None, ("YELLOW", "01_VCGC 裡沒有繪圖引擎(讀不到圖表視覺鎖冊):報告頁不出,JSON 與 paste 包照寫")
    keep = sys.dont_write_bytecode
    sys.dont_write_bytecode = True                         # 借引擎不留 __pycache__ 在 01_VCGC(plan 要真的不寫)
    try:
        spec = importlib.util.spec_from_file_location("_vcgc_diagram_engine", eng)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        lock = mod.load_lock(via / "supportive modules" / "registry")
    except FileNotFoundError as ex:
        return None, None, ("YELLOW", f"圖表視覺鎖冊不在({ex}):報告頁不出")
    except Exception as ex:  # noqa: BLE001 — 引擎載不起來 = 讀不到鎖冊,頁面不出(照實記原因)
        return None, None, ("YELLOW", f"繪圖引擎載不起來({type(ex).__name__}: {ex}):報告頁不出")
    finally:
        sys.dont_write_bytecode = keep
    if not lock.get("_ok"):
        return None, None, ("RED", f"圖表視覺鎖冊 {lock.get('_path')} 雜湊不符(被改過):報告頁不出")
    return mod, lock, None


def render(res: dict, via: Path) -> str | None:
    """報告頁:樣式 · HEADER 全取鎖冊;鎖冊讀不到 / 驗不過就不出頁(res['page_block'] 記燈與原因)。"""
    esc = html.escape
    mod, lock, block = _lock_page(via)
    if block:
        res["page_block"] = {"lamp": block[0], "why": block[1]}
        return None
    note = f"01_VCGC 整合 + 全景檢視 · {res['at']} · 冊 {res['rules']}"
    style, head = mod.css(lock), mod.header(lock, "VCGC 整合 · 全景檢視", note)
    fonts = f"<link rel='stylesheet' href='{lock['tokens']['fonts']['google_css']}'>"

    def lamp(x):
        return f"<i class='lamp L-{esc(x or 'GRAY')}'></i>"
    pk = "".join(f"<tr><td>{lamp(p.get('lamp'))}</td><td>{esc(p['zh'])}</td><td class='note'>{esc(Path(p['chosen']).name if p['chosen'] else '—')}</td>"
                 f"<td>{esc(' · '.join(f'{k} {v}' for k, v in sorted(p['counts'].items())) or p.get('why', ''))}</td>"
                 f"<td class='note'>{esc(', '.join(Path(s).name for s in p['superseded']) or '—')}</td></tr>" for p in res["integrate"]["packages"])
    def _det(r):                                          # 紅 / 黃的原因行也上頁(只貼頁面也看得到 FAIL 是哪一項)
        d = [x for x in (r.get("reds") or r.get("bad") or []) if x.strip(" ↳RED")][:(7 if r["lamp"] == "RED" else 2)] if r["lamp"] in ("RED", "YELLOW") else []
        return "".join(f"<br><span class='note'>↳ {esc(x[:200])}</span>" for x in d)
    rv = "".join(f"<tr><td>{lamp(r['lamp'])}</td><td>{esc(r['zh'])}</td><td>{esc(r.get('summary', ''))}{_det(r)}</td>"
                 f"<td class='note'>{esc(str(r.get('rc', '')))}{' · ' + str(r['secs']) + 's' if r.get('secs') is not None else ''}</td></tr>" for r in res["review"])
    attn = [r for r in res["integrate"]["rows"] if r["status"] in ("CONFLICT", "REFUSED", "FOREIGN", "UPDATED", "STALE", "FILLED", "MISSING")]
    at = "".join(f"<tr><td>{lamp(r['lamp'])}</td><td>{esc(r['status'])}</td><td class='note'>{esc(r['rel'] or r['member'])}</td><td>{esc(r['why'])}</td></tr>" for r in attn[:300])
    rem = "".join(f"<tr><td>{lamp(x['lamp'])}</td><td>{esc(x['item'])}</td><td>{esc(x['why'])}</td></tr>" for x in res["remaining"])
    sec = lambda t, cols, body: (f"<section class='panel'><h2>{t}</h2><div class='scroll'><table><thead><tr>" + "".join(f"<th>{c}</th>" for c in cols)  # noqa: E731
                                 + f"</tr></thead><tbody>{body or '<tr><td colspan=9 class=note>—</td></tr>'}</tbody></table></div></section>")
    return ("<!doctype html><html lang='zh-Hant'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>VCGC 整合檢視</title>{fonts}<style>{style}</style></head><body><div class='wrap'>{head}"
            + sec(f"整合 {lamp(res['integrate_lamp'])}", ["燈", "包", "用的檔", "結果", "被取代的重複下載"], pk)
            + sec(f"全景檢視 {lamp(res['review_lamp'])}", ["燈", "步驟", "摘要", "rc · 秒"], rv)
            + sec("要看的檔(換新 · 衝突 · 別系統 · 拒寫)", ["燈", "狀態", "路徑", "說明"], at)
            + sec("剩下的", ["燈", "項目", "說明"], rem)
            + "</div></body></html>")


def paste_pack(res: dict) -> list:
    """≤ 60 行:紅的檢視列 + 細節排最前(不會被截掉),再來包與其餘檢視;分類法的包收成一行總數,只逐行列有變動 / 不收的。"""
    head = [f"[{TAG}] {res['lamp']} · 整合 {res['integrate_lamp']} · 檢視 {res['review_lamp']} · 01_VCGC = {res['via']}"]

    def rv_lines(r):
        out = [f"  {r['lamp']:6} 檢 {r['key']:13} {r.get('summary', '')[:110]}"]
        if r["lamp"] in ("RED", "YELLOW"):
            for ln in [x for x in (r.get("reds") or r.get("bad") or []) if x.strip(" ↳RED")][:(7 if r["lamp"] == "RED" else 2)]:
                out.append(f"           ↳ {ln[:140]}")
        return out
    reds = [ln for r in res["review"] if r["lamp"] == "RED" for ln in rv_lines(r)]
    pk_lines, cls = [], Counter()
    for p in res["integrate"]["packages"]:
        if p.get("cls"):
            for k, v in p["counts"].items():
                cls[k] += v if k == "SAME" else 1
            if not (set(p["counts"]) <= {"SAME", "LISTED"}):
                pk_lines.append(f"  {p.get('lamp', 'GRAY'):6} 包 {p['key'][:60]} · " + " · ".join(f"{k} {v}" for k, v in sorted(p['counts'].items())))
            continue
        pk_lines.append(f"  {p.get('lamp', 'GRAY'):6} 包 {p['key']:10} {Path(p['chosen']).name if p['chosen'] else '—'} · "
                        + (" · ".join(f"{k} {v}" for k, v in sorted(p['counts'].items())) or p.get("why", "")))
    if cls:
        n = sum(1 for p in res["integrate"]["packages"] if p.get("cls"))
        pk_lines.insert(0, f"  {'GREEN':6} 包 分類法 {n} 件 · " + " · ".join(f"{k} {v}" for k, v in sorted(cls.items()))
                        + " · 收件區 VIA_Reports/vcgc/received(SAME 的不再清點)")
    rest = [ln for r in res["review"] if r["lamp"] != "RED" for ln in rv_lines(r)]
    L = head + reds + pk_lines[:18] + rest
    for r in [r for r in res["integrate"]["rows"] if r["status"] in ("CONFLICT", "REFUSED", "MISSING")][:10]:
        L.append(f"  {r['lamp']:6} {r['status']:8} {r['rel'] or r['member']}")
    if res.get("page"):
        L.append(f"  [頁] {res['page']}")
    else:
        pb = res.get("page_block") or {}
        L.append(f"  {pb.get('lamp', 'YELLOW'):6} 不出頁:{pb.get('why', '')}")
    nxt = ("紅那幾行貼回 AI" if res["lamp"] == "RED" else
           "黃 = 衝突待裁 / 後端沒裝 / 有改良候選;這幾行貼回 AI,我看哪些要處理" if res["lamp"] == "YELLOW" else "全綠;剩下的(編號 · PR 合併 · 補裝)見頁面")
    return L[:59] + [f"NEXT: {nxt}"]


# ---------------------------------------------------------------- 收尾:備份 · Graphify · 交接卡(--finish)
def backup_step(rules: dict, via: Path, integ: dict, rv: list, ts: str) -> dict:
    """01_VCGC 本地快照(冊 backup):本機非 OneDrive 夾 · 先寫 .sdd_tmp 驗過再換名 · 只留 keep 份,舊的搬進 _rotated(以搬代刪)。
    Fail-Closed:冊 block_on 列的檢視步驟紅 / 整合有 REFUSED 就不備份(零寫入)。"""
    bc = rules.get("backup") or {}
    row = {"key": "backup", "zh": bc.get("zh", "01_VCGC 本地備份")}
    root = Path(os.path.expanduser(bc.get("root", "~/_via_backups/VCGC"))).resolve()
    if re.search(bc.get("refuse_root_regex", r"(?i)onedrive"), str(root)) or root.is_relative_to(via.parent.resolve()):
        return dict(row, lamp="RED", summary=f"備份根 {root} 在 OneDrive 或 VIA 夾內 → 拒絕,零寫入(冊 backup.root 改到本機非 OneDrive 的夾)")
    block = [r["key"] for r in rv if r["key"] in bc.get("block_on", []) and r["lamp"] == "RED"]
    block += sorted({f"整合 {r['status']}" for r in integ["rows"] if r["status"] in bc.get("block_on_status", [])})
    if block:
        return dict(row, lamp="RED", summary=f"Fail-Closed:{' · '.join(block)} 紅 → 不備份(零寫入)")
    rx = [re.compile(x) for x in bc.get("exclude_regex", [])]
    cap = int(bc.get("max_file_mb", 50)) * 1024 * 1024
    root.mkdir(parents=True, exist_ok=True)
    name = f"{bc.get('prefix', 'VCGC')}_{ts}"
    tmp, dest = root / f"{name}.zip.sdd_tmp", root / f"{name}.zip"
    files, big, total = [], [], 0
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for p in sorted(via.rglob("*")):
                rel = p.relative_to(via).as_posix()
                if not p.is_file() or any(r.search(rel) for r in rx):
                    continue
                sz = p.stat().st_size
                if sz > cap:
                    big.append(rel)
                    continue
                b = p.read_bytes()
                zf.writestr(rel, b)
                files.append({"rel": rel, "bytes": sz, "sha256": sha(b)})
                total += sz
        with zipfile.ZipFile(tmp) as zf:
            bad = zf.testzip()
        if not files or bad is not None:
            tmp.unlink(missing_ok=True)
            return dict(row, lamp="RED", summary=f"備份壓縮檔驗不過({'空的' if not files else '壞的成員 ' + str(bad)})→ 已丟暫存,零寫入")
        os.replace(tmp, dest)
    except OSError as e:
        tmp.unlink(missing_ok=True)
        return dict(row, lamp="RED", summary=f"備份寫入失敗:{e}")
    zsha = sha(dest.read_bytes())
    (root / f"{name}.json").write_text(json.dumps({"tool": TAG, "at": ts, "via": str(via), "zip": dest.name, "zip_sha256": zsha, "count": len(files),
                                                  "bytes": total, "skipped_big": big, "files": files}, ensure_ascii=False, indent=1), encoding="utf-8")
    keep, moved = int(bc.get("keep", 5)), 0
    snaps = sorted(root.glob(f"{bc.get('prefix', 'VCGC')}_*.zip"))
    for old in snaps[:-keep] if len(snaps) > keep else []:
        (root / "_rotated").mkdir(exist_ok=True)
        for q in (old, old.with_suffix(".json")):
            if q.exists():
                os.replace(q, root / "_rotated" / q.name)
        moved += 1
    lamp = "YELLOW" if big else "GREEN"
    return dict(row, lamp=lamp, summary=f"備份 {len(files)} 檔 · {total / 1e6:.1f} MB → {dest} · sha {zsha[:12]} · 留 {min(len(snaps), keep)} 份"
                + (f" · 舊的 {moved} 份搬進 _rotated" if moved else "") + (f" · 超過 {cap // 1048576} MB 沒帶 {len(big)} 檔" if big else ""),
                reds=[f"沒帶(太大){b}" for b in big[:7]])


def handoff_card(res: dict, out: Path, ts: str) -> dict:
    """跨 AI 交接卡(全冊第六章 6.1 第四組格式):整體健康度 · 最新基準點 · 已閉環 · 未閉環 · 明日第一動;寫最新 + 時戳一份(只增)。"""
    rv = [r for r in res["review"] if r["key"] != "handoff"]
    bundle = next((p for p in res["integrate"]["packages"] if p.get("precedence") or p["key"] == "bundle"), None)
    done = [f"{r['zh']}:{r.get('summary', '')[:60]}" for r in rv if r["lamp"] == "GREEN"][:3]
    # 未閉環 = 檢視紅黃 + 整合擋下來的(MISSING · REFUSED · CONFLICT)+ 剩下清單的紅黃(報告頁 · 衝突待裁 …;灰的靜態項另列)
    todo = [(r["lamp"], r["zh"], r.get("summary", "")) for r in rv if r["lamp"] in ("RED", "YELLOW")]
    todo += [("RED" if x["status"] != "CONFLICT" else "YELLOW", f"整合 {x['status']} {x.get('rel') or x.get('member')}", x.get("why", ""))
             for x in res["integrate"].get("rows", []) if x["status"] in ("MISSING", "REFUSED", "CONFLICT")]
    todo += [(x["lamp"], x["item"], x["why"]) for x in res.get("remaining", [])
             if x["lamp"] in ("RED", "YELLOW") and not x["item"].startswith("檢視 ") and not x["item"].startswith("衝突待裁 ")]
    later = [x for x in res.get("remaining", []) if x["lamp"] not in ("RED", "YELLOW")]
    first = next((t for t in todo if t[0] == "RED"), todo[0] if todo else None)
    L = [f"# VCGC 交接卡 · {res['at']}", "",
         f"- [整體健康度] {res['lamp']}(整合 {res['integrate_lamp']} · 檢視 {res['review_lamp']})",
         f"- [最新基準點] {TAG} · 整合包 {Path(bundle['chosen']).name if bundle and bundle.get('chosen') else '—'} · 01_VCGC {res['via']}",
         "- [今日已閉環]"] + [f"  - {d}" for d in done or ["(無綠項)"]] + ["- [未閉環]"]
    L += [f"  - {lp} {zh}:{why[:100]}" for lp, zh, why in todo] or ["  - (無)"]
    L += ["- [延後 · 操作員的手]"] + [f"  - {x['lamp']} {x['item']}:{x['why'][:100]}" for x in later] if later else []
    L += [f"- [明日第一動] {('先看「' + first[1] + '」:' + first[2][:80]) if first else '全綠;下一包照同一行跑'}"]
    txt = "\n".join(L) + "\n"
    (out / "HANDOFF_VCGC_latest.md").write_text(txt, encoding="utf-8")
    (out / f"HANDOFF_VCGC_{ts}.md").write_text(txt, encoding="utf-8")
    return {"key": "handoff", "zh": "交接卡(跨 AI 標準)", "lamp": "GREEN", "summary": f"{out / 'HANDOFF_VCGC_latest.md'} · 未閉環 {len(todo)} 項"}


# ---------------------------------------------------------------- main
def run(verb: str, via: Path, src: list | None, rules: dict | None = None, out: Path | None = None, finish: bool = False) -> dict:
    via = via.resolve()
    rules = rules or load_rules(via)
    out = out or via / rules["out_dir"]
    if verb != "plan":                                    # plan 乾跑:不寫任何檔(連報告夾都不建,上一輪的證據不動)
        out.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    dirs = src_dirs(rules, src)
    integ = integrate(rules, via, dirs, apply=(verb == "run"), ts=ts)
    with tempfile.TemporaryDirectory(prefix="vcgc_fill_") as td:
        staged = stage_fill([Path(p["chosen"]) for p in integ["packages"] if p.get("chosen")], Path(td))
        fill = shared_fill(rules, via, apply=(verb == "run"), bundle=Path(td) if staged else None)
    if fill:
        c = Counter(r["status"] for r in fill)
        integ["packages"].append({"key": "sharedfill", "zh": "工具鎖冊要的共用件(從 00_Shared 補)", "policy": "add_only", "chosen": None,
                                  "superseded": [], "counts": dict(c), "lamp": "RED" if c["MISSING"] else "GREEN"})
        integ["rows"] += fill
    py = sorted({r["rel"] for r in integ["rows"] if r.get("rel") and r["rel"].endswith(".py") and r["status"] in ("NEW", "SAME", "UPDATED", "FILLED")
                 and not r["rel"].startswith("VIA_Reports/")})        # 收件區的外來件不算 VCGC 編譯燈,交清點引擎判
    zips = [Path(p["chosen"]) for p in integ["packages"] if p["chosen"] and not p.get("refused")
            and not (p.get("cls") and set(p.get("counts", {})) <= {"SAME"})              # 分類法收過、內容沒變的不再清點(主機一輪 12 分鐘)
            and Path(p["chosen"]).suffix.lower() in (".zip", ".py")]   # 清點:zip + 外部交付 .py(分類法 stage 的引擎 / 程式也進清點)
    rv = review(rules, via, zips, py, out) if verb in ("run", "review") else []
    if finish and verb == "run":                          # 收尾:Graphify 紀錄 → 本地備份(Fail-Closed)→ 交接卡(最後寫,要看全部燈)
        progress(80, "ACC20_DEPLOY 收尾 SSOT · Graphify · 備份")
        rv += _review(dict(rules, review=rules.get("finish", [])), via, [], py, out, (80, 18))
        progress(98, "ACC20_DEPLOY 本地備份 · 交接卡")
        rv.append(backup_step(rules, via, integ, rv, ts))
    il = max((p.get("lamp", "GRAY") for p in integ["packages"]), key=lambda x: RANK[x], default="GRAY")
    vl = max((r["lamp"] for r in rv if not r.get("owner")), key=lambda x: RANK[x], default="GRAY")   # 別系統自己的燈照列,不算進 VCGC 的總燈
    remaining = list(rules.get("remaining_static", []))
    remaining += [{"lamp": "YELLOW", "item": f"衝突待裁 {r['rel']}", "why": r["why"]} for r in integ["rows"] if r["status"] == "CONFLICT"][:50]
    remaining += [{"lamp": r["lamp"], "item": f"檢視 {r['zh']}", "why": r.get("summary", "")} for r in rv if r["lamp"] in ("RED", "YELLOW")]
    res = {"tool": TAG, "verb": verb, "at": time.strftime("%Y-%m-%d %H:%M:%S"), "via": str(via), "rules": rules.get("_path", ""),
           "src_dirs": [str(d) for d in dirs], "integrate": integ, "integrated_py": py, "review": rv, "remaining": remaining,
           "integrate_lamp": il, "review_lamp": vl, "lamp": max(il, vl, key=lambda x: RANK[x])}
    if verb == "plan":
        res["page"], res["page_block"] = None, {"lamp": "GRAY", "why": "plan 乾跑:不寫任何檔(上一輪的頁 · JSON · paste 不動)"}
        return res
    page = out / "INTEGRATE_latest.html"
    body = render(res, via)
    if body is None:
        res["page"] = None
        if page.exists():                                   # 上一輪的頁不留在「最新」位置,免得被當成這一輪
            os.replace(page, out / "INTEGRATE_previous_unverified.html")
        pb = res["page_block"]
        res["lamp"] = max(res["lamp"], pb["lamp"], key=lambda x: RANK[x])
        res["remaining"].append({"lamp": pb["lamp"], "item": "報告頁", "why": pb["why"]})
    if finish and verb == "run":                          # 交接卡最後寫:頁面能不能出、總燈都定了才寫(頁出不來也要進未閉環)
        res["review"].append(handoff_card(res, out, ts))
        body = render(res, via) if body is not None else None
    if body is not None:
        res["page"] = str(page)
        page.write_text(body, encoding="utf-8")
    (out / "INTEGRATE_latest.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    pp = paste_pack(res)
    (out / "INTEGRATE_paste.txt").write_text("\n".join(pp) + "\n", encoding="utf-8")
    progress(100, "ACC20_DEPLOY 完成")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=TAG)
    ap.add_argument("verb", nargs="?", choices=["plan", "run", "review"], default="plan")
    ap.add_argument("--via", help="01_VCGC 根(預設:本檔往上找有 supportive modules 的那層)")
    ap.add_argument("--src", nargs="*", help="來源夾(預設:冊 src_dirs,即 Downloads)")
    ap.add_argument("--open", action="store_true")
    ap.add_argument("--finish", action="store_true", help="run 之後收尾:Graphify 紀錄 · 01_VCGC 本地備份(Fail-Closed)· 交接卡")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    via = Path(a.via) if a.via else locate_via()
    res = run(a.verb, via, a.src, finish=a.finish)
    print("\n".join(paste_pack(res)))
    if a.open and res.get("page"):
        webbrowser.open(Path(res["page"]).resolve().as_uri())
    return 1 if res["lamp"] == "RED" else 0


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  ← {note}"))

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        via, dl = t / "01_VCGC", t / "Downloads"
        (via / "supportive modules" / "registry" / "VIA_VCGC_NLP").mkdir(parents=True)
        dl.mkdir()
        rules = json.loads(json.dumps(load_rules(find_via())))
        rules["review"] = [{"key": "compile", "zh": "編譯", "builtin": "compile"}]
        here = find_via()
        for pat in ("docs/handoff/ai/VCGC_DiagramEngine_v*.py", "supportive modules/registry/VCGC_ChartVisualLock_SSOT_v*.json",
                    "supportive modules/registry/VCGC_DiagramEngine_SSOT_v*.json"):
            sp = tail(here, pat)
            (via / sp.relative_to(here)).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(sp, via / sp.relative_to(here))

        def mkzip(name, members, mtime):
            p = dl / name
            with zipfile.ZipFile(p, "w") as z:
                for k, v in members.items():
                    z.writestr(k, v)
            os.utime(p, (mtime, mtime))
            return p
        old = via / "supportive modules" / "registry" / "VIA_VCGC_NLP" / "M.py"
        old.write_text("OLD = 1\n", encoding="utf-8")
        mkzip("VIA_VCGC_ENG01_v0100 (4).zip", {"VIA_VCGC_NLP/M.py": "V4 = 1\n"}, 1000)
        mkzip("VIA_VCGC_ENG01_v0100 (5).zip", {"VIA_VCGC_NLP/M.py": "V5 = 1\n", "VIA_VCGC_NLP/N.py": "N = 1\n",
                                                "VIA_VCGC_NLP/__pycache__/x.pyc": "junk"}, 2000)
        mkzip("VIA_VCGC_Diagram_20261211 (5).zip", {"docs/handoff/ai/D_v0100.py": "D = 1\n", "../evil.py": "x = 1\n"}, 2000)
        pano_existing = via / "supportive modules" / "P.py"
        pano_existing.write_text("HOST = 1\n", encoding="utf-8")
        man = {"files": [{"path": "supportive modules/P.py", "system": "共用"}, {"path": "functional modules/VRN/x.py", "system": "VRN"},
                         {"path": "supportive modules/Q.py", "system": "VCGC"}]}
        mkzip("VIA_Panorama_Engines_20261211 (3).zip", {"supportive modules/P.py": "REPO = 1\n", "functional modules/VRN/x.py": "v = 1\n",
                                                         "supportive modules/Q.py": "q = (\n", "VIA_Panorama_Engines_MANIFEST.json": json.dumps(man)}, 2000)
        (dl / "GATEMAP_latest.html").write_text("<html></html>", encoding="utf-8")
        (dl / "VIA_HTML_UI_SpecSync_v0100.py").write_text("A = 1\n", encoding="utf-8")
        (dl / "VIA_HTML_UI_SpecSync_v0101 (1).py").write_text("B = 2\n", encoding="utf-8")
        (dl / "README_zh_TW.md").write_text("# 說明\n", encoding="utf-8")
        (dl / "deployment_evidence (1).json").write_text("{}", encoding="utf-8")
        mkzip("VIA_VCGC_Integrate_20261211.zip", {"supportive modules/registry/VIA_VCGC_NLP/M.py": "V6 = 1\n"}, 500)

        before = sorted(p.relative_to(t).as_posix() for p in t.rglob("*") if p.is_file())
        r0 = run("plan", via, [str(dl)], rules)
        after = sorted(p.relative_to(t).as_posix() for p in t.rglob("*") if p.is_file() and "VIA_Reports" not in p.parts)
        chk("plan 只算不寫(01_VCGC 與 Downloads 原封不動,只多報告)", before == after and old.read_text() == "OLD = 1\n", (len(before), len(after)))
        e = next(p for p in r0["integrate"]["packages"] if p["key"] == "eng01")
        chk("重複下載 (4)(5) 取最新的 (5),(4) 記被取代", e["chosen"].endswith("(5).zip") and e["superseded"][0].endswith("(4).zip"), e)

        r1 = run("run", via, [str(dl)], rules)
        rows = {(r["pkg"], r["rel"] or r["member"]): r for r in r1["integrate"]["rows"]}
        bk = list(via.glob("_retired/intake_*/supportive modules/registry/VIA_VCGC_NLP/M.py"))
        chk("整合包(最新交付)先落、優先:同一路徑舊包 (5) 記 STALE 不寫,M.py 是最新版",
            old.read_text() == "V6 = 1\n" and rows[("eng01", "supportive modules/registry/VIA_VCGC_NLP/M.py")]["status"] == "STALE",
            rows.get(("eng01", "supportive modules/registry/VIA_VCGC_NLP/M.py")))
        chk("交付件:舊檔搬 _retired 後換新(以搬代刪)· 新檔補上 · __pycache__ 略過",
            old.read_text() == "V6 = 1\n" and len(bk) == 1 and bk[0].read_text() == "OLD = 1\n"
            and (via / "supportive modules/registry/VIA_VCGC_NLP/N.py").is_file() and not any(via.rglob("*.pyc")), [str(b) for b in bk])
        chk("zip-slip(../evil.py)拒寫 = 紅,沒寫出 01_VCGC", rows[("diagram", "../evil.py")]["status"] == "REFUSED"
            and not (t / "evil.py").exists() and r1["integrate_lamp"] == "RED", rows.get(("diagram", "../evil.py")))
        chk("Panorama 包:01_VCGC 已有不同內容 → 不覆寫,收件放 conflicts 待裁(黃)",
            pano_existing.read_text() == "HOST = 1\n" and rows[("panorama", "supportive modules/P.py")]["status"] == "CONFLICT"
            and any(via.glob("VIA_Reports/vcgc/integrate/conflicts/*/supportive modules/P.py")), rows.get(("panorama", "supportive modules/P.py")))
        chk("VRN 的檔不代寫(FOREIGN · 灰)· manifest 放報告夾", rows[("panorama", "functional modules/VRN/x.py")]["status"] == "FOREIGN"
            and not (via / "functional modules/VRN/x.py").exists() and (via / "VIA_Reports/vcgc/integrate/VIA_Panorama_Engines_MANIFEST.json").is_file())
        chk("GATEMAP 頁放 received 夾", (via / "VIA_Reports/vcgc/received/GATEMAP_latest.html").is_file())
        chk("外部交付單檔:版號鏈每個都收(v0100 · v0101)、「 (1)」拿掉 · README / 部署證據放專屬夾",
            (via / "docs/handoff/ai/VIA_HTML_UI_SpecSync_v0100.py").is_file() and (via / "docs/handoff/ai/VIA_HTML_UI_SpecSync_v0101.py").read_text() == "B = 2\n"
            and (via / "docs/handoff/ai/VIA_HTML_UI_SpecSync/README_zh_TW.md").is_file()
            and (via / "docs/handoff/ai/VIA_HTML_UI_SpecSync/deployment_evidence.json").is_file())
        cr = next(r for r in r1["review"] if r["key"] == "compile")
        chk("整合進來的 .py 全編譯:壞的那支(Q.py)判紅並點名", cr["lamp"] == "RED" and any("Q.py" in b for b in cr["bad"]), cr)
        pp = (via / "VIA_Reports/vcgc/integrate/INTEGRATE_paste.txt").read_text(encoding="utf-8").splitlines()
        chk("paste 包 ≤ 60 行、末行 NEXT:、頁面與 JSON 都在", len(pp) <= 60 and pp[-1].startswith("NEXT:")
            and (via / "VIA_Reports/vcgc/integrate/INTEGRATE_latest.html").is_file(), pp[-1])
        dl2 = t / "Downloads2"
        dl2.mkdir()
        with zipfile.ZipFile(dl2 / "VIA_Panorama_Engines_20261212.zip", "w") as z:           # 沒有清單的包
            z.writestr("functional modules/VRN/Example.py", "x = 1\n")
            z.writestr("supportive modules/network/Invoke-VDF-Thing.ps1", "#\n")
            z.writestr("functional modules/VQG/VQG_AllInOne_v0112.py", "q = 1\n")
        r_nm = run("run", via, [str(dl2)], rules)
        st_nm = {r["rel"]: r["status"] for r in r_nm["integrate"]["rows"]}
        chk("包裡沒清單:VRN / VDF 的檔照路徑判 FOREIGN,不寫(邊界不靠清單)",
            st_nm.get("functional modules/VRN/Example.py") == "FOREIGN" and st_nm.get("supportive modules/network/Invoke-VDF-Thing.ps1") == "FOREIGN"
            and st_nm.get("functional modules/VQG/VQG_AllInOne_v0112.py") == "FOREIGN"
            and not (via / "functional modules/VRN/Example.py").exists() and not (via / "functional modules/VQG").exists(), st_nm)
        lk = tail(via, "supportive modules/registry/VCGC_ChartVisualLock_SSOT_v*.json")
        good = lk.read_bytes()
        d = json.loads(good)
        d["tokens"]["colors"]["seal"] = "#ff0000"
        lk.write_text(json.dumps(d), encoding="utf-8")
        r_bad = run("review", via, [str(dl)], rules)
        lk.write_bytes(good)
        eng = tail(via, "docs/handoff/ai/VCGC_DiagramEngine_v*.py")
        eng.rename(eng.with_suffix(".off"))
        r_noeng = run("review", via, [str(dl)], rules)
        rf = dict(rules, finish=[], backup=dict(rules["backup"], root=str(t / "bkf")))
        r_fin = run("run", via, [str(dl)], rf, finish=True)
        eng.with_suffix(".off").rename(eng)
        hf = (via / "VIA_Reports/vcgc/integrate/HANDOFF_VCGC_latest.md").read_text(encoding="utf-8")
        chk("交接卡在頁面驗過之後才寫:頁出不來 → 卡上總燈跟最終 JSON 一致,且「報告頁」列在未閉環",
            r_fin["page"] is None and f"[整體健康度] {r_fin['lamp']}" in hf and "報告頁" in hf and r_fin["lamp"] != "GREEN", hf[:300])
        chk("鎖冊被改 → 不出頁 + 紅;繪圖引擎不在 → 不出頁 + 黃;都不用非鎖冊樣式,舊頁移出最新位置",
            r_bad["page"] is None and r_bad["page_block"]["lamp"] == "RED" and r_bad["lamp"] == "RED"
            and r_noeng["page"] is None and r_noeng["page_block"]["lamp"] == "YELLOW"
            and not (via / "VIA_Reports/vcgc/integrate/INTEGRATE_latest.html").exists(), (r_bad.get("page_block"), r_noeng.get("page_block")))
        rp_ = via / "supportive modules/registry/VCGC_ZipIntegrate_SSOT_v0100.json"
        keep_r = rp_.read_bytes() if rp_.exists() else None
        rp_.parent.mkdir(parents=True, exist_ok=True)
        rp_.write_text(json.dumps({"book": "old", "packages": [], "review": []}), encoding="utf-8")
        lr = load_rules(via)
        if keep_r is None:
            rp_.unlink()
        else:
            rp_.write_bytes(keep_r)
        chk("冊:執行中工具旁邊那本優先(01_VCGC 同版號的舊冊不搶先)", lr.get("book") != "old" and "shared_fill" in lr, lr.get("book"))
        r2 = run("run", via, [str(dl)], rules)
        e2 = next(p for p in r2["integrate"]["packages"] if p["key"] == "eng01")
        chk("重跑:已整合的全 SAME / STALE,不再搬、不再換", e2["counts"] == {"STALE": 1, "SAME": 1} and len(list(via.glob("_retired/intake_*/**/M.py"))) == 1, e2["counts"])
        od = via / rules["out_dir"]
        snap = {q.name: q.read_bytes() for q in od.iterdir() if q.is_file()}
        r3 = run("plan", via, [str(dl)], rules)
        chk("plan 乾跑:上一輪的頁 · JSON · paste 一字不動,也不多寫檔", r3["verb"] == "plan" and r3["page"] is None
            and {q.name: q.read_bytes() for q in od.iterdir() if q.is_file()} == snap, sorted(snap))

        lockp = via / "supportive modules/registry/VIA_ToolVersion_Lock_v0100.json"
        lockp.write_text(json.dumps({"accelerator": {"path": "01_VCGC/supportive modules/Acc_v0102.py"},
                                     "ghost": {"path": "01_VCGC/supportive modules/Ghost_v0100.py"},
                                     "vrn": {"path": "03_VRN/functional modules/VRN/X_v0100.py"}}), encoding="utf-8")
        for v_ in ("0100", "0101", "0102"):
            (t / "00_Shared/supportive modules").mkdir(parents=True, exist_ok=True)
            (t / f"00_Shared/supportive modules/Acc_v{v_}.py").write_text(f"V = '{v_}'\n", encoding="utf-8")
        fl = shared_fill(rules, via, apply=True)
        st_fl = {r["rel"]: r["status"] for r in fl}
        chk("共用件補:鎖冊要的 Acc_v0102 從 00_Shared 補進來(含前版鏈 v0100/v0101)· 兩邊都沒有的 Ghost = 紅 · 03_VRN 的不碰",
            st_fl.get("supportive modules/Acc_v0102.py") == "FILLED" and st_fl.get("supportive modules/Acc_v0100.py") == "FILLED"
            and (via / "supportive modules/Acc_v0101.py").is_file() and st_fl.get("supportive modules/Ghost_v0100.py") == "MISSING"
            and not any("X_v0100" in k for k in st_fl) and shared_fill(rules, via, apply=True) == [r for r in fl if r["status"] == "MISSING"], st_fl)
        zb = t / "zb/VIA_VCGC_Integrate_x.zip"
        zb.parent.mkdir()
        with zipfile.ZipFile(zb, "w") as zf:
            zf.writestr("docs/a.py", "A = 1\n")
            zf.writestr("_fill/supportive modules/N_v0100.py", "N = 1\n")
        rz = review_zips([zb], ["^_fill/"], t / "rvz")
        chk("檢視用壓縮檔:去掉 _fill/ 成員(同名副本),原檔不動",
            rz[0].name == zb.name and zipfile.ZipFile(rz[0]).namelist() == ["docs/a.py"] and len(zipfile.ZipFile(zb).namelist()) == 2, rz)
        (t / "00_Shared/supportive modules/Pc_v0100.py").write_text("P = 1\n", encoding="utf-8")
        fc = shared_fill(dict(rules, shared_fill=dict(rules["shared_fill"], companions={"accelerator": ["supportive modules/Pc_v0100.py"]})), via, apply=True)
        chk("共用件補:鎖冊工具的旁檔(冊 companions)一併補", [(r["member"], r["rel"], r["status"]) for r in fc if r["status"] == "FILLED"]
            == [("accelerator+", "supportive modules/Pc_v0100.py", "FILLED")], fc)
        sysd = t / "03_VRN/functional modules/VRN"
        sysd.mkdir(parents=True)
        (sysd / "VRN_SystemManager_v0100.py").write_text("import os\nprint('[VRN] monitor GREEN · cwd=' + os.path.basename(os.getcwd()))\n", encoding="utf-8")
        rvs = review({"review": [{"key": "vrn_monitor", "zh": "VRN monitor", "tool": "../03_VRN/functional modules/VRN/VRN_SystemManager_v*.py",
                                  "args": ["monitor"], "cwd": "../03_VRN"},
                                 {"key": "vdf_health", "zh": "VDF health", "tool": "../02_VDF/functional modules/VDF/VDF_SystemManager_v*.py", "args": ["health"]}]},
                     via, [], [], t)
        (sysd / "VRN_SystemManager_v0101.py").write_text("raise SystemExit('[VRN] monitor RED')\n", encoding="utf-8")
        rvo = review({"review": [{"key": "vrn_monitor", "zh": "VRN monitor", "owner": "VRN", "tool": "../03_VRN/functional modules/VRN/VRN_SystemManager_v*.py",
                                  "args": ["monitor"], "cwd": "../03_VRN"}]}, via, [], [], t)
        (sysd / "VRN_SystemManager_v0101.py").unlink()
        live = load_rules(find_via())
        chk("冊:別系統的步驟(叫它的管理器 · 讀它的收據)都標 owner,不算進 VCGC 總燈",
            all(st.get("owner") for st in live["review"] if st.get("builtin") == "monitor" or str(st.get("tool", "")).startswith("../")),
            [st["key"] for st in live["review"] if (st.get("builtin") == "monitor" or str(st.get("tool", "")).startswith("../")) and not st.get("owner")])
        (via / "supportive modules/registry").mkdir(parents=True, exist_ok=True)
        (via / "supportive modules/registry/VIA_ToolVersion_Lock_v0100.json").write_text(json.dumps(
            {"praddle": {"path": "03_VRN/functional modules/VRN/P_v0100.py"}, "token": {"path": "01_VCGC/supportive modules/registry/T_v0100.py"}}), encoding="utf-8")
        r_fd = {"key": "tools", "lamp": "RED", "reds": []}
        _foreign_demote(r_fd, ["[工具註冊清單] RED", "RED    praddle     P_v0100.py · 缺"], via, {})
        r_own = {"key": "tools", "lamp": "RED", "reds": []}
        _foreign_demote(r_own, ["RED    praddle     P_v0100.py", "RED    token     T_v0100.py"], via, {})
        chk("工具註冊燈:紅的只有別系統夾的工具 → 降黃並寫明交 03_VRN;有一支是 VCGC 自己的 → 照紅",
            r_fd["lamp"] == "YELLOW" and "03_VRN" in r_fd["reds"][0] and r_own["lamp"] == "RED", [r_fd, r_own])
        flat = t / "03_VRN/VRN_Modules"
        flat.mkdir(parents=True)
        (flat / "VRN_SystemManager_v0299.py").write_text("print('[VRN] monitor GREEN · flat')\n", encoding="utf-8")
        (t / "03_VRN/_retired").mkdir()
        (t / "03_VRN/_retired/VRN_SystemManager_v0999.py").write_text("raise SystemExit(9)\n", encoding="utf-8")
        shutil.rmtree(t / "03_VRN/functional modules")
        st_flat = sibling_tail(via, "03_VRN/functional modules/VRN/VRN_SystemManager_v*.py")
        chk("旁邊系統的管理器:主機夾排法不同 → 在 03_VRN 裡照檔名找(跳過 _retired),取最高版",
            st_flat is not None and st_flat.name == "VRN_SystemManager_v0299.py", st_flat)
        chk("別系統自己的燈帶 owner(照列;run 的 VCGC 總燈不算它)", rvo[0]["lamp"] == "RED" and rvo[0]["owner"] == "VRN", rvo)
        chk("旁邊系統的管理器:叫 03_VRN 自己的 monitor(在它自己的夾跑)· 02_VDF 不在 → 灰、不跑",
            rvs[0]["lamp"] == "GREEN" and "cwd=03_VRN" in rvs[0]["summary"] and rvs[1]["lamp"] == "GRAY" and "旁邊沒有" in rvs[1]["summary"], rvs)
        rv0 = review({"review": [{"key": "intake", "zh": "進件", "tool": "@token", "args": ["run", "--src", "@zips"]}]}, via, [], [], t)
        chk("檢視:沒有下載件 → 要 @zips 的步驟灰、不跑(不塞 --)", rv0[0]["lamp"] == "GRAY" and "來源件" in rv0[0]["summary"], rv0)
        zf_ = t / "zf/VIA_VCGC_Integrate_y.zip"
        zf_.parent.mkdir()
        with zipfile.ZipFile(zf_, "w") as zf:
            zf.writestr("_fill/supportive modules/Q_v0100.py", "Q = 1\n")
            zf.writestr("_fill/../evil.py", "x\n")
            zf.writestr("docs/b.py", "B = 1\n")
        ns = stage_fill([zf_], t / "stg")
        chk("選中的整合包裡的 _fill/ 攤出來給補件用(已安裝入口也找得到);跳出夾的成員不攤",
            ns == 1 and (t / "stg/_fill/supportive modules/Q_v0100.py").is_file() and not (t / "evil.py").exists(), ns)
        bv = t / "bkv/01_VCGC"
        (bv / "docs").mkdir(parents=True)
        (bv / "docs/a.py").write_text("A = 1\n", encoding="utf-8")
        (bv / "VIA_Reports").mkdir()
        (bv / "VIA_Reports/r.json").write_text("{}", encoding="utf-8")
        rb = dict(rules, backup=dict(rules["backup"], root=str(t / "bkroot"), keep=2))
        bk = [backup_step(rb, bv, {"rows": []}, [], f"2026010{i}_000000") for i in range(1, 4)]
        zs = sorted((t / "bkroot").glob("VCGC_*.zip"))
        chk("備份:本機夾 · 不帶 VIA_Reports · 留 2 份,第 3 份起舊的搬進 _rotated(不刪)",
            all(x["lamp"] == "GREEN" for x in bk) and len(zs) == 2 and zipfile.ZipFile(zs[-1]).namelist() == ["docs/a.py"]
            and len(list((t / "bkroot/_rotated").glob("*.zip"))) == 1 and not list((t / "bkroot").glob("*.sdd_tmp")), [x["summary"] for x in bk])
        b_red = backup_step(rb, bv, {"rows": []}, [{"key": "compile", "lamp": "RED"}], "20260109_000000")
        b_od = backup_step(dict(rules, backup=dict(rules["backup"], root=str(t / "OneDrive/x"))), bv, {"rows": []}, [], "20260110_000000")
        chk("備份 Fail-Closed:編譯紅 → 不備份;備份根在 OneDrive → 拒絕(都零寫入)",
            b_red["lamp"] == "RED" and b_od["lamp"] == "RED" and len(sorted((t / "bkroot").glob("VCGC_*.zip"))) == 2 and not (t / "OneDrive").exists(),
            [b_red["summary"], b_od["summary"]])
        hres = {"at": "x", "lamp": "RED", "integrate_lamp": "GREEN", "review_lamp": "RED", "via": str(bv), "remaining": [{"lamp": "GRAY", "item": "編號", "why": "延後"}],
                "integrate": {"packages": [{"key": "bundle", "chosen": "/d/VIA_VCGC_Integrate_x.zip"}]},
                "review": [{"key": "compile", "zh": "編譯", "lamp": "GREEN", "summary": "3/3"}, {"key": "tools", "zh": "工具", "lamp": "RED", "summary": "praddle 缺"}]}
        hres2 = dict(hres, lamp="YELLOW", review=[{"key": "compile", "zh": "編譯", "lamp": "GREEN", "summary": "3/3"}], remaining=[],
                     integrate={"packages": [], "rows": [{"status": "CONFLICT", "rel": "docs/x.py", "why": "內容不同,收件待裁"}]})
        hc2 = handoff_card(hres2, t, "20260102_000000")
        ht2 = (t / "HANDOFF_VCGC_latest.md").read_text(encoding="utf-8")
        chk("交接卡:只有整合衝突(檢視全綠)→ 未閉環算進去、明日第一動指向衝突,不寫「全綠」",
            "未閉環 1 項" in hc2["summary"] and "整合 CONFLICT docs/x.py" in ht2 and "全綠" not in ht2 and "[明日第一動] 先看「整合 CONFLICT" in ht2, ht2)
        hc = handoff_card(hres, t, "20260101_000000")
        ht = (t / "HANDOFF_VCGC_latest.md").read_text(encoding="utf-8")
        chk("交接卡:健康度 · 基準點 · 已閉環 · 未閉環 · 明日第一動(先看紅的);最新 + 時戳各一份",
            hc["lamp"] == "GREEN" and "[整體健康度] RED" in ht and "VIA_VCGC_Integrate_x.zip" in ht and "praddle" in ht
            and "[明日第一動] 先看「工具」" in ht and (t / "HANDOFF_VCGC_20260101_000000.md").is_file(), ht)
        bf = t / "bundle/_fill/supportive modules"
        bf.mkdir(parents=True)
        for v_ in ("0100", "0101"):
            (bf / f"Ghost_v{v_}.py").write_text(f"G = '{v_}'\n", encoding="utf-8")
        lockp.write_text(json.dumps({"ghost": {"path": "01_VCGC/supportive modules/Ghost_v0101.py"}}), encoding="utf-8")
        r_b = dict(rules, shared_fill=dict(rules["shared_fill"], companions={}, **{"from": ["00_Shared", "@bundle:_fill"]}))
        fb = shared_fill(r_b, via, apply=True, bundle=t / "bundle")
        (via / "supportive modules/Ghost_v0100.py").unlink()
        fp = shared_fill(r_b, via, apply=True, bundle=t / "bundle")
        chk("共用件補:尾版已在、前版缺 → 照樣補前版(尾版不蓋)",
            [(r["rel"], r["status"]) for r in fp] == [("supportive modules/Ghost_v0100.py", "FILLED")]
            and (via / "supportive modules/Ghost_v0101.py").read_text(encoding="utf-8") == "G = '0101'\n", fp)
        (t / "00_Shared/supportive modules/Ghost_v0101.py").write_text("G = 'shared'\n", encoding="utf-8")
        (via / "supportive modules/Ghost_v0100.py").unlink()
        (via / "supportive modules/Ghost_v0101.py").unlink()
        fx = shared_fill(r_b, via, apply=True, bundle=t / "bundle")
        chk("共用件補:尾版在 00_Shared、前版只在 _fill → 尾版取 00_Shared、前版取 _fill(逐支跨來源找)",
            sorted((r["rel"], r["why"].split("從 ")[1].split("/")[0]) for r in fx) == [("supportive modules/Ghost_v0100.py", "@bundle:_fill"),
                                                                                      ("supportive modules/Ghost_v0101.py", "00_Shared")], fx)
        (t / "00_Shared/supportive modules/Ghost_v0101.py").unlink()
        chk("共用件補:旁邊夾都沒有 → 從整合包帶來的 _fill 補(含前版鏈);重跑不再補",
            sorted((r["rel"], r["status"]) for r in fb) == [("supportive modules/Ghost_v0100.py", "FILLED"), ("supportive modules/Ghost_v0101.py", "FILLED")]
            and "@bundle:_fill/" in fb[0]["why"] and shared_fill(r_b, via, apply=True, bundle=t / "bundle") == [], fb)
        rp = t / "02_VDF/VIA_Reports/vdf/manager"
        rp.mkdir(parents=True)
        (rp / "VDF_CLOSEOUT_latest.json").write_text(json.dumps({"lamp": "GREEN"}), encoding="utf-8")
        old_r = t / "03_VRN/VIA_Reports/vrn/monitor"
        old_r.mkdir(parents=True)
        (old_r / "VRN_MONITOR_latest.json").write_text(json.dumps({"lamp": "GREEN"}), encoding="utf-8")
        os.utime(old_r / "VRN_MONITOR_latest.json", (time.time() - 72 * 3600, time.time() - 72 * 3600))
        mv, mr = monitor_step(rules, via, "VDF"), monitor_step(rules, via, "VRN")
        (old_r / "VRN_MONITOR_latest.json").unlink()
        mn = monitor_step(rules, via, "VRN")
        chk("VDF / VRN 自報狀態:讀收據的燈(VDF 綠)· 超過 48 小時 → 黃 · 沒收據 → 灰(只讀,不執行別系統)",
            mv["lamp"] == "GREEN" and "收尾" in mv["summary"] and mr["lamp"] == "YELLOW" and mn["lamp"] == "GRAY", (mv, mr, mn))
        steps = [{"key": "fake", "zh": "假步驟", "tool": "docs/handoff/ai/Fake_v*.py", "args": []}]
        (via / "docs/handoff/ai").mkdir(parents=True, exist_ok=True)
        (via / "docs/handoff/ai/Fake_v0100.py").write_text("print('[假] YELLOW 有一項沒裝')\nprint('  說明:全在用 GREEN,否則 RED')\n", encoding="utf-8")
        rv = review(dict(rules, review=steps), via, [], [], t / "o")
        rw = review(dict(rules, review=[dict(steps[0], lamp_mode="worst")]), via, [], [], t / "o")
        chk("檢視步驟的燈:first 取總結列(說明文字裡的燈字不算)· worst 取最差 · 工具不在 → 灰",
            rv[0]["lamp"] == "YELLOW" and rw[0]["lamp"] == "RED"
            and review(dict(rules, review=[dict(steps[0], tool="nope_v*.py")]), via, [], [], t / "o")[0]["lamp"] == "GRAY", (rv, rw))
    with tempfile.TemporaryDirectory() as td:                 # 交付件分類法(VCGC-REQ389)
        t = Path(td)
        via, dl = t / "01_VCGC", t / "Downloads"
        via.mkdir()
        dl.mkdir()
        book = load_classes(find_via())
        now = time.time()

        def put(name, data, age_days=0.0):
            p = dl / name
            if isinstance(data, dict):
                with zipfile.ZipFile(p, "w") as z:
                    for k, v in data.items():
                        z.writestr(k, v)
            else:
                p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
            os.utime(p, (now - age_days * 86400, now - age_days * 86400))
        put("VIA_SuperTest_v0101 (1).zip", {"eng/runner.py": "x = 1\n", "eng/data/px.parquet": "PAR", "eng/data/py.parquet": "PAR", "eng/__pycache__/a.pyc": "j"})
        put("VIA_Lake_Read_v0100.py", "OLD = 1\n", 0.5)
        put("VIA_Lake_Read_v0100 (1).py", "NEW = 1\n", 0.1)
        put("VIA_Daily_Partial_Cache_20261209.zip", {"a.parquet": "1", "b.parquet": "2"})
        put("VIA_Linkage_20261212.md", "# 報告\n")
        put("VDF_Thing_v0100.py", "v = 1\n")
        put("VIA_Old_v0100.py", "o = 1\n", 30)
        put("bank_statement.pdf", "%PDF private")
        put("VIA_Blob.bin", "??")
        rules = {"packages": [], "backup_dir": "_retired/intake_{ts}", "conflict_dir": "VIA_Reports/vcgc/integrate/conflicts/{ts}"}
        integ = integrate(rules, via, [dl], apply=True, ts="T")
        pk = {p["key"]: p for p in integ["packages"]}
        got = set(pk)
        chk("分類法:只看 VIA 家族、近 14 天;私人檔 / 太舊的不碰(不列)",
            not any("bank_statement" in k or "VIA_Old" in k for k in got) and book is not None, sorted(got))
        chk("引擎包:解到收件區(每包一夾)· 包裡資料檔與 __pycache__ 不收 · 不進程式夾",
            (via / "VIA_Reports/vcgc/received/engines/VIA_SuperTest_v0101/eng/runner.py").is_file()
            and not list(via.rglob("*.parquet")) and not list(via.rglob("*.pyc"))
            and not (via / "supportive modules").exists(), sorted(str(p.relative_to(via)) for p in via.rglob("*") if p.is_file()))
        lk = pk.get("class:tool:VIA_Lake_Read_v0100.py", {})
        chk("單支程式:重複下載 (1) 取最新、舊的記被取代;落 received/tools",
            (via / "VIA_Reports/vcgc/received/tools/VIA_Lake_Read_v0100.py").read_text(encoding="utf-8") == "NEW = 1\n"
            and len(lk.get("superseded", [])) == 1, lk)
        chk("資料 / 快取:不收(DATA,交 VDF);別系統的檔:不收(FOREIGN,交 VDF);分不出類:只列",
            pk["class:data:VIA_Daily_Partial_Cache_20261209.zip"]["counts"] == {"DATA": 1}
            and "VDF" in pk["class:data:VIA_Daily_Partial_Cache_20261209.zip"]["why"]
            and pk["class:foreign:VDF_Thing_v0100.py"]["counts"] == {"FOREIGN": 1}
            and pk["class:other:VIA_Blob.bin"]["counts"] == {"LISTED": 1}
            and not (via / "VIA_Reports/vcgc/received/tools/VDF_Thing_v0100.py").exists(), {k: v.get("counts") for k, v in pk.items()})
        chk("報告文件:落 received/docs", (via / "VIA_Reports/vcgc/received/docs/VIA_Linkage_20261212.md").is_file())
        again = integrate(rules, via, [dl], apply=True, ts="T2")
        chk("重跑:全 SAME,不重寫", all(set(p["counts"]) <= {"SAME", "DATA", "FOREIGN", "LISTED"} for p in again["packages"]),
            {p["key"]: p["counts"] for p in again["packages"]})
    fake = {"lamp": "RED", "integrate_lamp": "YELLOW", "review_lamp": "RED", "via": "V", "page": "p",
            "integrate": {"rows": [], "packages": [{"key": "bundle", "chosen": "b.zip", "counts": {"SAME": 3}, "lamp": "GREEN"}]
                          + [{"key": f"class:tool:T{i}.py", "cls": "tool", "chosen": f"T{i}.py", "counts": {"SAME": 1}, "lamp": "GREEN"} for i in range(60)]
                          + [{"key": "class:data:C.zip", "cls": "data", "chosen": "C.zip", "counts": {"DATA": 1}, "lamp": "YELLOW"}]},
            "review": [{"key": f"ok{i}", "lamp": "GREEN", "summary": "fine"} for i in range(20)]
            + [{"key": "vrn_twin", "lamp": "RED", "summary": "Traceback", "reds": ["PermissionError: x"]}]}
    pp = paste_pack(fake)
    chk("paste 包:分類法 60 件收成一行 · 紅的檢視列排在最前不會被截 · ≤ 60 行",
        len(pp) <= 60 and any("vrn_twin" in x for x in pp[:4]) and any("PermissionError" in x for x in pp[:5])
        and sum("class:tool" in x for x in pp) == 0 and any("分類法 61 件" in x for x in pp) and any("class:data:C.zip" in x for x in pp), pp[:8])
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    n = sum(ok)
    print("%s selftest %d/%d %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"))
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
