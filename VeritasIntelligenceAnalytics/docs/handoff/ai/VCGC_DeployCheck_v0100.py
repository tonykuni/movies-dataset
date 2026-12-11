#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VCGC_DeployCheck v0100 — 下載件(檔 · 夾 · zip · GitHub 倉的本機複本)有沒有部署進 01_VCGC:逐件四色燈 + 缺件清單。

操作員 2026-12-11:列出 Downloads · C:\\新增資料夾 的一批檔 / 夾 / zip 與 GitHub tonykuni/panorama-scan(main cba1a66),
「用 vcgc token-saving tools and mcp to all to check whether all of them are deploy into
 …\\VeritasIntelligenceAnalytics\\01_VCGC」。
缺口(CLAUDE.md §1 ⑤):最接近的現有工具 VIA_DownloadsSync v0101 只比「倉的 git 索引」、不比一般資料夾、不看夾來源 → 本檔補上。

比對法(只讀 · 零網路 · 不改任何來源或目標):
  · 目標夾每個檔算內容鍵(文字檔先去 BOM、CRLF → LF 再 sha256;二進位原樣);目標裡的 zip 連成員一起算。
  · 單檔:內容鍵在目標 = 綠;同名不同內容 / 目標有較新版號 = 黃;目標只有較舊版號或完全沒有 = 紅。
  · zip / 夾:整包內容鍵在目標 = 綠;否則逐成員比:全在 = 綠 · 部分在 = 黃(列缺的)· 全不在 = 紅。
  · 來源路徑不在 = 灰(路徑錯、已刪或還沒下載)。超過 50 MB 的檔只比檔名 + 大小(標「大檔」)。
輸出:paste 包(≤ 60 行,末行 NEXT:)· JSON · 一頁 HTML 矩陣(燈在第一欄;色與字取視覺鎖 VisualSpecLock 尾版、燈取 VIA_UI_FormatLock 尾版)。
進度:每件在 stderr 印 `[PROGRESS:NN%] <說明>`(12-08 PS 進度條範本)。

用法:
  python VCGC_DeployCheck_v0100.py run [--target <01_VCGC 夾>] --src <檔|夾|zip> [--src …] [--list <清單檔>] [--repo <movies-dataset>] [--out <夾>] [--open]
  python VCGC_DeployCheck_v0100.py --selftest
  --list:一行一條或同一行多條 "…"(直接貼操作員訊息裡帶引號的路徑也行);http(s) 網址記灰,請先 clone 再用 --src 給夾。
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
import hashlib
import html
import importlib.util
import json
import os
import re
import sys
import time
import zipfile
from pathlib import Path

TAG = "[VCGC_DeployCheck v0100]"
VERSION = "v0100"
BIG = 50 * 1024 * 1024
MAX_ZIP_MEMBERS = 20000
SKIP_DIRS = {".git", "__pycache__", "node_modules", "__macosx", ".venv", "venv", ".mypy_cache", ".pytest_cache"}
SKIP_FILES = {".ds_store", "thumbs.db", "desktop.ini"}
TEXT_EXT = {".py", ".ps1", ".psm1", ".psd1", ".json", ".jsonl", ".md", ".txt", ".yml", ".yaml", ".toml", ".ini", ".cfg",
            ".html", ".htm", ".css", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".sql", ".csv", ".cmd", ".bat", ".sh", ".xml", ".svg"}
VER_RX = re.compile(r"^(?P<fam>.+?)[-_]v(?P<ver>\d{4})(?P<ext>(?:\.[A-Za-z0-9]+)+)$", re.I)
COPY_RX = re.compile(r"\s*\(\d+\)(?=\.[^.]+$|$)")      # 「名 (1).zip」→「名.zip」
RANK = {"RED": 3, "YELLOW": 2, "GRAY": 1, "GREEN": 0}
LABEL = {"GREEN": "已部署", "YELLOW": "部分 / 版本不同", "RED": "沒部署", "GRAY": "來源不在 / 略過"}


def progress(pct: int, msg: str) -> None:
    print(f"[PROGRESS:{pct:d}%] {msg}", file=sys.stderr, flush=True)


# ---------------------------------------------------------------- 內容鍵
def content_key(name: str, data: bytes) -> str:
    if Path(name).suffix.lower() in TEXT_EXT and b"\0" not in data[:8192]:
        if data.startswith(b"\xef\xbb\xbf"):
            data = data[3:]
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def skip_part(part: str) -> bool:
    return part.lower() in SKIP_DIRS


def iter_files(root: Path, errors: list | None = None):
    """errors:給一個 list 就把走不進去的子夾(權限等)記進去;不給就照舊(呼叫端要自己決定怎麼算)。"""
    def onerror(e: OSError):
        if errors is not None:
            errors.append(f"{Path(getattr(e, 'filename', '') or '?')}({type(e).__name__})")
    for dp, dns, fns in os.walk(root, onerror=onerror):
        dns[:] = sorted(d for d in dns if not skip_part(d))
        for fn in sorted(fns):
            if fn.lower() not in SKIP_FILES:
                yield Path(dp) / fn


def zip_members(path: Path, truncated: list | None = None):
    """(成員名, 大小, 讀取函式);只讀、不解壓到磁碟。超過上限時把「只列了前 N 個」記進 truncated。"""
    with zipfile.ZipFile(path) as z:
        n = 0
        for info in z.infolist():
            parts = info.filename.replace("\\", "/").split("/")
            if info.is_dir() or any(skip_part(p) for p in parts[:-1]) or parts[-1].lower() in SKIP_FILES:
                continue
            n += 1
            if n > MAX_ZIP_MEMBERS:
                if truncated is not None:
                    truncated.append(f"{path.name} 成員超過 {MAX_ZIP_MEMBERS},只索引前 {MAX_ZIP_MEMBERS} 個(其後的成員沒驗)")
                break
            yield info.filename, info.file_size, (lambda i=info: z.read(i))


# ---------------------------------------------------------------- 目標索引
def build_index(target: Path) -> dict:
    keys, names, fams, sizes = {}, {}, {}, {}
    unreadable = []
    files = 0

    def add(rel: str, name: str, size: int, read):
        nonlocal files
        files += 1
        names.setdefault(name.lower(), []).append(rel)
        sizes.setdefault((name.lower(), size), rel)
        m = VER_RX.match(name)
        if m:
            k = (m.group("fam").lower(), m.group("ext").lower())
            v = int(m.group("ver"))
            if v > fams.get(k, (0, ""))[0]:
                fams[k] = (v, rel)
        if size <= BIG:
            try:
                keys.setdefault(content_key(name, read()), rel)
            except (OSError, zipfile.BadZipFile, RuntimeError) as e:
                unreadable.append(f"{rel}({type(e).__name__})")   # 只留檔名 / 大小索引;照實列在報告

    walk_err: list = []
    for p in iter_files(target, walk_err):
        rel = p.relative_to(target).as_posix()
        try:
            size = p.stat().st_size
        except OSError as e:
            unreadable.append(f"{rel}({type(e).__name__})")
            continue
        add(rel, p.name, size, p.read_bytes)
        if p.suffix.lower() == ".zip" and size <= BIG:
            try:
                for mname, msize, read in zip_members(p, unreadable):     # Codex #909:目標 zip 截斷照實列,總燈不給全綠
                    add(f"{rel}!/{mname}", Path(mname).name, msize, read)
            except (zipfile.BadZipFile, OSError, RuntimeError) as e:
                unreadable.append(f"{rel} 成員({type(e).__name__})")   # 壞 zip:整檔鍵已記,成員照實列
    unreadable += [f"走不進去的夾 {x}" for x in walk_err]          # Codex #909:目標夾走不進去也照實列
    return {"keys": keys, "names": names, "fams": fams, "sizes": sizes, "files": files, "unreadable": unreadable}


# ---------------------------------------------------------------- 單件判定
def judge_file(name: str, size: int, read, idx: dict) -> dict:
    clean = COPY_RX.sub("", name)
    if size > BIG:
        hit = idx["sizes"].get((clean.lower(), size)) or idx["sizes"].get((name.lower(), size))
        return {"lamp": "GREEN" if hit else "RED", "why": "大檔:檔名 + 大小相同" if hit else "大檔:目標沒有同名同大小", "at": hit}
    key = content_key(name, read())
    if key in idx["keys"]:
        return {"lamp": "GREEN", "why": "內容相同", "at": idx["keys"][key]}
    same = idx["names"].get(clean.lower()) or idx["names"].get(name.lower())
    if same:
        return {"lamp": "YELLOW", "why": "同名不同內容", "at": same[0]}
    m = VER_RX.match(clean)
    if m:
        k = (m.group("fam").lower(), m.group("ext").lower())
        if k in idx["fams"]:
            tv, at = idx["fams"][k]
            v = int(m.group("ver"))
            if tv > v:
                return {"lamp": "YELLOW", "why": f"本件 v{v:04d} 沒部署;目標有較新 v{tv:04d}", "at": at}
            return {"lamp": "RED", "why": f"本件 v{v:04d} 沒部署;目標只到 v{tv:04d}", "at": at}
    return {"lamp": "RED", "why": "目標沒有", "at": None}


def judge_many(members: list, idx: dict, total: int | None = None) -> dict:
    """members = [(相對名, 大小, read)];total = 實際成員數(超過上限只比前 MAX_ZIP_MEMBERS 個時給,燈最多黃)。"""
    hit, part, miss = 0, [], []
    for rel, size, read in members:
        try:
            r = judge_file(Path(rel).name, size, read, idx)
        except (OSError, RuntimeError, zipfile.BadZipFile) as e:   # Codex #909:讀不到的成員算缺,不中斷整批
            miss.append(f"讀不到 {rel}({type(e).__name__})")
            continue
        if r["lamp"] == "GREEN":
            hit += 1
        elif r["lamp"] == "YELLOW":
            part.append(f"{rel}({r['why']})")
        else:
            miss.append(rel)
    n = len(members)
    lamp = "GRAY" if n == 0 else ("GREEN" if hit == n else ("RED" if hit == 0 and not part else "YELLOW"))
    out = {"lamp": lamp, "have": hit, "need": n, "diff": part, "missing": miss}
    if total is not None and total > n:                          # Codex #909:截斷時不給全綠
        out.update(need=total, truncated=f"只比了前 {n} 個,共 {total} 個成員")
        if lamp == "GREEN":
            out["lamp"] = "YELLOW"
    return out


def check_source(src: str, idx: dict) -> dict:
    """單件判燈;讀不到(權限 · 鎖檔 · 壞 zip)記成黃的「讀不到」列,不中斷整批(Codex #909)。"""
    try:
        return _check_source(src, idx)
    except (OSError, RuntimeError, zipfile.BadZipFile) as e:
        return {"src": src, "name": Path(src.rstrip("/\\")).name or src, "kind": "?", "lamp": "YELLOW",
                "why": f"讀不到({type(e).__name__}),沒驗", "have": 0, "need": 1, "missing": [f"讀不到 {src}"]}


def _check_source(src: str, idx: dict) -> dict:
    row = {"src": src, "name": Path(src.rstrip("/\\")).name or src}
    if re.match(r"(?i)^https?://", src):
        return dict(row, kind="url", lamp="GRAY", why="網址:先 clone 到本機,再用 --src 給那個夾")
    p = Path(src)
    if not p.exists():
        return dict(row, kind="?", lamp="GRAY", why="來源不在(路徑錯、已刪或還沒下載)")
    if p.is_dir():
        mem, unread, walk_err = [], [], []
        for f in iter_files(p, walk_err):
            try:
                mem.append((f.relative_to(p).as_posix(), f.stat().st_size, f.read_bytes))
            except OSError as e:
                unread.append(f"{f.relative_to(p).as_posix()}({type(e).__name__})")
        r = judge_many(mem, idx)
        unread += [f"整個子夾 {x}" for x in walk_err]               # Codex #909:走不進去的子夾不能當成已部署
        if unread:                                   # 讀不到的來源檔不當成已部署:算缺、燈至少黃
            r["missing"] = r["missing"] + [f"讀不到 {x}" for x in unread]
            r["need"] += len(unread)
            r["lamp"] = "RED" if r["have"] == 0 else ("YELLOW" if r["lamp"] == "GREEN" else r["lamp"])
        why = {"GREEN": f"夾內 {r['need']} 檔都在", "YELLOW": f"夾內 {r['have']}/{r['need']} 在",
               "RED": f"夾內 {r['need']} 檔都不在", "GRAY": "空夾"}[r["lamp"]]
        return dict(row, kind="dir", why=why, **r)
    size = p.stat().st_size
    if p.suffix.lower() == ".zip":
        whole = judge_file(p.name, size, p.read_bytes, idx)
        if whole["lamp"] == "GREEN":
            return dict(row, kind="zip", lamp="GREEN", why="整包在(" + whole["why"] + ")", at=whole["at"], have=1, need=1)
        try:
            with zipfile.ZipFile(p) as z:   # 成員逐一讀、逐一比,不一次全載進記憶體
                mem, total_m = [], 0
                for info in z.infolist():
                    parts = info.filename.replace("\\", "/").split("/")
                    if info.is_dir() or any(skip_part(x) for x in parts[:-1]) or parts[-1].lower() in SKIP_FILES:
                        continue
                    total_m += 1
                    if len(mem) < MAX_ZIP_MEMBERS:
                        mem.append((info.filename, info.file_size, (lambda i=info: z.read(i))))
                r = judge_many(mem, idx, total=total_m)
        except (zipfile.BadZipFile, OSError, RuntimeError) as e:
            return dict(row, kind="zip", lamp="YELLOW", why=f"zip 打不開({type(e).__name__});整包也不在目標")
        why = {"GREEN": f"整包不在,但 {r['need']} 個成員都已展開在目標",
               "YELLOW": f"成員 {r['have']}/{r['need']} 在" + (f"({r['truncated']})" if r.get("truncated") else ""),
               "RED": f"整包與 {r['need']} 個成員都不在", "GRAY": "空 zip"}[r["lamp"]]
        return dict(row, kind="zip", why=why, **r)
    r = judge_file(p.name, size, p.read_bytes, idx)
    return dict(row, kind="file", have=int(r["lamp"] == "GREEN"), need=1, **r)


# ---------------------------------------------------------------- 清單解析
def parse_list(text: str) -> list:
    out = []
    for line in text.splitlines():
        q = re.findall(r'"([^"]+)"', line)
        if q:
            out += q
            rest = re.sub(r'"[^"]*"', " ", line)
            out += re.findall(r"https?://\S+", rest)
        elif line.strip() and not line.strip().startswith("#"):
            out.append(line.strip())
    seen, uniq = set(), []
    for s in out:
        s = s.strip()
        if s and s not in seen:
            seen.add(s)
            uniq.append(s)
    return uniq


# ---------------------------------------------------------------- 視覺(取鎖,不寫死)
def find_repo(hint) -> Path | None:
    cands = [Path(hint)] if hint else []
    p = Path(__file__).resolve()
    cands += list(p.parents)
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    cands.append(home / "OneDrive" / "Documents" / "movies-dataset")
    for c in cands:
        if (c / "VeritasIntelligenceAnalytics" / "docs" / "handoff" / "ai").is_dir():
            return c
    return None


def _vnum(p: Path) -> int:
    m = re.search(r"_v(\d{4})", p.stem)
    return int(m.group(1)) if m else -1


def theme(repo: Path | None) -> tuple:
    css, src = "", "未接鎖(找不到倉;只用瀏覽器預設)"
    lamp_css = ""
    if not repo:
        return css, lamp_css, src
    via = repo / "VeritasIntelligenceAnalytics"
    tails = sorted((via / "docs" / "handoff" / "ai").glob("VIA_VisualSpecLock_v*.py"), key=_vnum)
    if tails:
        try:
            spec = importlib.util.spec_from_file_location("VIA_VisualSpecLock_for_DeployCheck", tails[-1])
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            t = m.theme_vars() or {}
            pick = lambda *ks: next((t[k] for k in ks if t.get(k) and "var(" not in t[k]), None)  # noqa: E731
            sem = {"--s-bg": pick("--bg"), "--s-panel": pick("--white", "--paper"), "--s-ink": pick("--ink"),
                   "--s-title": pick("--title", "--ink"), "--s-mute": pick("--muted"), "--s-line": pick("--line"),
                   "--s-row": pick("--row", "--graybg"), "--s-sans": pick("--sans", "--vl-font-cjk"), "--s-mono": pick("--mono", "--vl-font-mono"),
                   # 字級也只取鎖(Codex #909 P1):不在頁面自訂 px
                   "--s-fs": pick("--vl-size-base"), "--s-fs-title": pick("--vl-size-title"), "--s-fs-primary": pick("--vl-size-primary"),
                   "--s-fs-label": pick("--vl-size-label"), "--s-fs-num": pick("--vl-size-numeric"), "--s-fs-status": pick("--vl-size-status")}
            css = ":root{" + ";".join(f"{k}:{v}" for k, v in sem.items() if v) + "}"
            src = f"視覺鎖 {tails[-1].name}"
        except Exception as e:  # noqa: BLE001
            src = f"未接鎖({type(e).__name__})"
    books = sorted((via / "supportive modules" / "registry").glob("VIA_UI_FormatLock_v*.json"), key=_vnum)
    if books:
        try:
            lamp_css = json.loads(books[-1].read_text(encoding="utf-8")).get("lamp_css", "")
            src += f" · 燈 {books[-1].name}"
        except (OSError, ValueError) as e:
            src += f" · 燈鎖讀不到({type(e).__name__})"
    return css, lamp_css, src


def render_html(rep: dict, repo: Path | None) -> str:
    css, lamp_css, src = theme(repo)
    e = html.escape
    c = rep["counts"]
    chips = "".join(f'<span class="chip"><span class="lamp {k}"></span>{LABEL[k]} <b>{c.get(k, 0)}</b></span>' for k in ("GREEN", "YELLOW", "RED", "GRAY"))
    tu = rep.get("target_unreadable") or []
    warn = ("" if not tu else f'<details open><summary><span class="lamp YELLOW"></span> 目標沒掃完整 {len(tu)} 項'
            '(讀不到 · 走不進去 · zip 截斷)→ 總燈最多黃</summary><div class="ls">'
            + "<br>".join(e(x) for x in tu[:200]) + ("<br>…" if len(tu) > 200 else "") + "</div></details>")   # Codex #909
    rows = []
    for r in sorted(rep["rows"], key=lambda r: -RANK[r["lamp"]]):   # 紅 → 黃 → 灰 → 綠
        extra = []
        if r.get("at"):
            extra.append(f'<div class="at">目標:{e(r["at"])}</div>')
        for k, lab in (("missing", "缺"), ("diff", "不同")):
            lst = r.get(k) or []
            if lst:
                extra.append(f'<details><summary>{lab} {len(lst)}</summary><div class="ls">' +
                             "<br>".join(e(x) for x in lst[:200]) + ("<br>…" if len(lst) > 200 else "") + "</div></details>")
        hn = f'{r.get("have", "")}/{r.get("need", "")}' if r.get("need") else "—"
        rows.append(f'<tr><td class="l"><span class="lamp {r["lamp"]}" title="{LABEL[r["lamp"]]}"></span></td>'
                    f'<td class="nm">{e(r["name"])}<div class="src">{e(r["src"])}</div></td><td>{e(r["kind"])}</td>'
                    f'<td>{e(r["why"])}{"".join(extra)}</td><td class="n">{hn}</td></tr>')
    return f"""<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>VCGC 部署檢查</title><style>{css}{lamp_css}
body{{margin:0;padding:14px 16px;background:var(--s-bg);color:var(--s-ink);font-size:var(--s-fs);line-height:1.45;font-family:var(--s-sans)}}
h1{{font-size:var(--s-fs-title);margin:0 0 2px;color:var(--s-title)}}.meta{{color:var(--s-mute);font-size:var(--s-fs-label);margin-bottom:8px;overflow-wrap:anywhere}}
.chips{{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 10px}}.chip{{background:var(--s-panel);border:1px solid var(--s-line);border-radius:999px;padding:2px 9px;font-size:var(--s-fs-label)}}
.tw{{overflow-x:auto;background:var(--s-panel);border:1px solid var(--s-line);border-radius:6px}}
table{{border-collapse:collapse;width:100%;font-size:var(--s-fs)}}th{{text-align:left;font-size:var(--s-fs-label);color:var(--s-mute);padding:6px 8px;border-bottom:1px solid var(--s-line);white-space:nowrap}}
td{{padding:5px 8px;border-bottom:1px solid var(--s-line);vertical-align:top;overflow-wrap:anywhere}}tr:nth-child(even) td{{background:var(--s-row)}}
td.l{{width:18px;text-align:center}}td.nm{{font-weight:600;min-width:160px;font-size:var(--s-fs-primary)}}td.n{{font-family:var(--s-mono);font-size:var(--s-fs-num);white-space:nowrap}}
.src,.at{{font-family:var(--s-mono);font-size:var(--s-fs-label);line-height:1.35;color:var(--s-mute);font-weight:400}}details summary{{cursor:pointer;color:var(--s-mute);font-size:var(--s-fs-label)}}.ls{{font-family:var(--s-mono);font-size:var(--s-fs-label);line-height:1.4;max-height:220px;overflow:auto}}
</style></head><body><h1>VCGC 部署檢查 · 有沒有進 01_VCGC</h1>
<div class="meta">目標 {e(rep["target"])} · 目標檔 {rep["target_files"]}(含 zip 成員)· {e(rep["at"])} · {e(src)} · {e(TAG)}</div>
<div class="chips"><span class="chip"><span class="lamp {rep["lamp"]}"></span>總燈 <b>{LABEL[rep["lamp"]] if rep["lamp"] != "YELLOW" or not rep.get("target_unreadable") else "目標沒掃完整"}</b></span>{chips}<span class="chip">來源 <b>{len(rep["rows"])}</b></span></div>
{warn}
<div class="tw"><table><thead><tr><th>燈</th><th>來源</th><th>類型</th><th>判定</th><th>在 / 應有</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
</body></html>"""


def paste_pack(rep: dict) -> str:
    c = rep["counts"]
    out = [f"{TAG} {rep['lamp']} · 目標 {rep['target']} · 目標檔 {rep['target_files']} · 來源 {len(rep['rows'])}"
           f"(應查 {len(rep['rows'])} · 已查 {len(rep['rows']) - c.get('GRAY', 0)} · 略過 {c.get('GRAY', 0)})"]
    if rep.get("target_unreadable"):
        out.append(f"[YELLOW] 目標有 {len(rep['target_unreadable'])} 檔讀不到(只比檔名 / 大小):{'; '.join(rep['target_unreadable'][:3])}")
    body = []
    for r in sorted(rep["rows"], key=lambda r: -RANK[r["lamp"]]):
        hn = f" · {r['have']}/{r['need']}" if r.get("need") else ""
        body.append(f"[{r['lamp']}] {r['name']} · {r['kind']} · {r['why']}{hn}")
        body += [f"    缺 {x}" for x in (r.get("missing") or [])[:3]]
    room = 60 - len(out) - 1                       # 末行 NEXT 先留位(Codex #909:截斷不能吃掉 NEXT)
    if len(body) > room:
        body = body[:room - 1] + ["    …(其餘見 HTML / JSON)"]
    out += body
    nxt = "全部已部署" if rep["lamp"] == "GREEN" else "紅 / 黃的那幾件要部署進 01_VCGC(或確認目標有較新版就好);灰 = 來源路徑不在"
    out.append(f"NEXT: {nxt}")
    return "\n".join(out)


# ---------------------------------------------------------------- 執行
def run(target: Path, srcs: list, out: Path | None, repo: Path | None, open_after: bool) -> int:
    if not target.is_dir():
        print(f"{TAG} RED 目標夾不在:{target}")
        return 2
    if not srcs:
        print(f"{TAG} RED 沒有來源(--src 或 --list)")
        return 2
    t0 = time.time()
    progress(2, f"索引目標 {target}")
    idx = build_index(target)
    rows = []
    for i, s in enumerate(srcs, 1):
        progress(5 + int(90 * i / len(srcs)), f"{i}/{len(srcs)} {Path(s).name or s}")
        rows.append(check_source(s, idx))
    counts = {k: sum(1 for r in rows if r["lamp"] == k) for k in RANK}
    lamp = max((r["lamp"] for r in rows), key=lambda k: RANK[k]) if rows else "GRAY"
    if idx["unreadable"] and RANK[lamp] < RANK["YELLOW"]:
        lamp = "YELLOW"                                  # 目標有讀不到的檔:不給全綠
    rep = {"schema": "vcgc.deploy_check/1", "engine": TAG, "at": time.strftime("%Y-%m-%d %H:%M:%S %z"),
           "target": str(target), "target_files": idx["files"], "target_unreadable": idx["unreadable"], "lamp": lamp, "counts": counts,
           "seconds": round(time.time() - t0, 1), "accel": VIA_ACCEL is not None, "rows": rows}
    out = out or ((repo / "VeritasIntelligenceAnalytics" / "VIA_Reports" / "vcgc" / "deploy_check") if repo
                  else Path(os.environ.get("TEMP") or "/tmp") / "VCGC_DeployCheck")
    out.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    jp, hp, pp = out / f"deploy_check_{stamp}.json", out / "deploy_check_latest.html", out / "deploy_check_latest_paste.md"
    jp.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    hp.write_text(render_html(rep, repo), encoding="utf-8")
    pack = paste_pack(rep)
    pp.write_text(pack + "\n", encoding="utf-8")
    progress(100, "完成")
    print(pack)
    print(f"  頁面 {hp}\n  清單 {jp}\n  耗時 {rep['seconds']}s · 加速器 {'載到' if rep['accel'] else '沒載到'}")
    if open_after:
        try:
            os.startfile(str(hp))  # type: ignore[attr-defined]  # Windows
        except (AttributeError, OSError) as e:
            print(f"  (沒自動開頁:{type(e).__name__};用上面的路徑開)")
    return 0 if lamp == "GREEN" else 1


# ---------------------------------------------------------------- 自測(全在暫存夾造資料)
def selftest() -> int:
    import contextlib
    import io
    import tempfile
    ok = fail = 0

    def chk(n, cond, note=""):
        nonlocal ok, fail
        ok, fail = ok + bool(cond), fail + (not cond)
        print(f"  [{'OK' if cond else 'NG'}] {n}{(' · ' + str(note)) if note and not cond else ''}")

    with tempfile.TemporaryDirectory() as td:
        T, S = Path(td) / "01_VCGC", Path(td) / "Downloads"
        (T / "tools").mkdir(parents=True)
        S.mkdir()
        (T / "tools" / "A_Tool_v0101.py").write_bytes(b"print('a')\r\n")          # 目標 CRLF
        (S / "A_Tool_v0101.py").write_bytes(b"\xef\xbb\xbfprint('a')\n")           # 來源 BOM + LF → 同內容
        (S / "A_Tool_v0100.py").write_bytes(b"print('old')\n")                     # 目標有較新
        (S / "B_New_v0102.py").write_bytes(b"b\n")
        (T / "tools" / "B_New_v0101.py").write_bytes(b"b-old\n")                   # 目標只到較舊
        (S / "same_name.md").write_text("x", encoding="utf-8")
        (T / "same_name.md").write_text("y", encoding="utf-8")
        (S / "nothing.md").write_text("z", encoding="utf-8")
        (S / "pkg (1).zip").write_bytes(b"")
        with zipfile.ZipFile(S / "pkg (1).zip", "w") as z:
            z.writestr("pkg/A_Tool_v0101.py", "print('a')\n")
            z.writestr("pkg/missing.py", "m\n")
            z.writestr("__MACOSX/pkg/._x", "junk")
        with zipfile.ZipFile(S / "all_in.zip", "w") as z:
            z.writestr("x/A_Tool_v0101.py", "print('a')\n")
        (S / "dir").mkdir()
        (S / "dir" / "A_Tool_v0101.py").write_text("print('a')\n", encoding="utf-8")
        (S / "dir" / ".git").mkdir()
        (S / "dir" / ".git" / "HEAD").write_text("ref", encoding="utf-8")
        with zipfile.ZipFile(T / "bundle.zip", "w") as z:                          # 目標裡的 zip 成員也算
            z.writestr("in/zipped_only.py", "zz\n")
        (S / "zipped_only.py").write_text("zz\n", encoding="utf-8")
        idx = build_index(T)
        C = lambda n: check_source(str(S / n), idx)  # noqa: E731
        chk("BOM + CRLF 正規化後同內容 = 綠", C("A_Tool_v0101.py")["lamp"] == "GREEN")
        r = C("A_Tool_v0100.py")
        chk("目標有較新版 = 黃", r["lamp"] == "YELLOW" and "v0101" in r["why"], r)
        r = C("B_New_v0102.py")
        chk("目標只到較舊版 = 紅", r["lamp"] == "RED" and "v0101" in r["why"], r)
        chk("同名不同內容 = 黃", C("same_name.md")["lamp"] == "YELLOW")
        chk("完全沒有 = 紅", C("nothing.md")["lamp"] == "RED")
        r = C("pkg (1).zip")
        chk("zip 成員部分在 = 黃 · 1/2 · 列缺 · 不數 __MACOSX", r["lamp"] == "YELLOW" and (r["have"], r["need"]) == (1, 2)
            and r["missing"] == ["pkg/missing.py"], r)
        chk("zip 成員全在 = 綠", C("all_in.zip")["lamp"] == "GREEN")
        r = C("dir")
        chk("夾全在 = 綠 · 不數 .git", r["lamp"] == "GREEN" and r["need"] == 1, r)
        chk("目標 zip 成員也算已部署", C("zipped_only.py")["lamp"] == "GREEN")
        chk("來源不在 = 灰", check_source(str(S / "nope.zip"), idx)["lamp"] == "GRAY")
        chk("網址 = 灰", check_source("https://github.com/tonykuni/panorama-scan", idx)["lamp"] == "GRAY")
        lst = parse_list('"C:\\a b\\x.py"\n"C:\\y.zip""C:\\新增資料夾\\z"https://github.com/o/r  main\n# 註解\nD:\\plain.md\n"C:\\a b\\x.py"')
        chk("清單:黏在一起的引號路徑 · 網址 · 去重", lst == ["C:\\a b\\x.py", "C:\\y.zip", "C:\\新增資料夾\\z",
                                                           "https://github.com/o/r", "D:\\plain.md"], lst)
        out = Path(td) / "out"
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = run(T, [str(S / "A_Tool_v0101.py"), str(S / "nothing.md")], out, None, False)
        txt = buf.getvalue()
        chk("run:有紅 → rc 1 · paste 包末行 NEXT", rc == 1 and txt.strip().splitlines()[-4].startswith("NEXT:"), txt[-300:])
        h = (out / "deploy_check_latest.html").read_text(encoding="utf-8")
        css = h.split("<style>")[1].split("</style>")[0]
        chk("頁面不自訂字級 px(字級全取鎖)(Codex #909 P1)", not re.search(r"font(-size)?:\s*[\d.]+px", css), re.findall(r"font[^;]*px", css)[:3])
        chk("HTML:燈在第一欄 · 有紅燈列", '<th>燈</th>' in h.split("<tbody>")[0] and 'lamp RED' in h)
        before = sorted(p.name for p in S.rglob("*"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            run(T, [str(S)], out, None, False)
        chk("來源一字不動(只讀)", sorted(p.name for p in S.rglob("*")) == before)
        chk("目標不存在 → rc 2", run(Path(td) / "no", ["x"], out, None, False) == 2)
        global MAX_ZIP_MEMBERS
        keep = MAX_ZIP_MEMBERS
        MAX_ZIP_MEMBERS = 1                                   # Codex #909:超過上限 → 不得全綠
        try:
            with zipfile.ZipFile(S / "trunc.zip", "w") as z:
                z.writestr("a/A_Tool_v0101.py", "print('a')\n")
                z.writestr("a/late_missing.py", "late\n")
            r = C("trunc.zip")
        finally:
            MAX_ZIP_MEMBERS = keep
        chk("zip 成員超過上限:前段全在也只給黃、need 用實際總數", r["lamp"] == "YELLOW" and r["need"] == 2 and r.get("truncated"), r)

        dd = S / "dir_locked"
        (dd / "ok").mkdir(parents=True)
        (dd / "ok" / "A_Tool_v0101.py").write_text("print('a')\n", encoding="utf-8")
        real_walk = os.walk

        def fake_walk(top, onerror=None, **kw):                  # 容器是 root,chmod 擋不住;用假 walk 模擬權限錯
            for t in real_walk(top, onerror=onerror, **kw):
                yield t
            if onerror and Path(top) == dd:
                onerror(PermissionError(13, "denied", str(dd / "secret")))
        os.walk = fake_walk
        try:
            r = C("dir_locked")
        finally:
            os.walk = real_walk
        chk("夾裡有走不進去的子夾:不給全綠、列進缺(Codex #909)", r["lamp"] == "YELLOW" and any("整個子夾" in x for x in r["missing"]), r)

        real_rb = Path.read_bytes

        def rb(self):
            if self.name == "locked_alone.py":
                raise PermissionError("denied")
            return real_rb(self)
        (S / "locked_alone.py").write_text("x\n", encoding="utf-8")
        Path.read_bytes = rb
        try:
            r = C("locked_alone.py")
            out2 = Path(td) / "out2"
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc2 = run(T, [str(S / "locked_alone.py"), str(S / "A_Tool_v0101.py")], out2, None, False)
        finally:
            Path.read_bytes = real_rb
        chk("單檔讀不到:黃 · 讀不到 · 其他來源照跑、報告照寫(Codex #909)",
            r["lamp"] == "YELLOW" and "讀不到" in r["why"] and (out2 / "deploy_check_latest.html").exists() and rc2 == 1, r)
        keep2 = MAX_ZIP_MEMBERS
        MAX_ZIP_MEMBERS = 1
        try:
            T2 = Path(td) / "T2"
            T2.mkdir()
            with zipfile.ZipFile(T2 / "big.zip", "w") as z:
                z.writestr("a/one.py", "1\n")
                z.writestr("a/two.py", "2\n")
            idx2 = build_index(T2)
        finally:
            MAX_ZIP_MEMBERS = keep2
        chk("目標 zip 超過上限:照實列進讀不到(總燈不給全綠)(Codex #909)", any("只索引前" in x for x in idx2["unreadable"]), idx2["unreadable"])
        fake = {"lamp": "YELLOW", "target": "T", "target_files": 1, "target_unreadable": ["big.zip 成員超過 1,只索引前 1 個"], "at": "x",
                "counts": {"GREEN": 1, "YELLOW": 0, "RED": 0, "GRAY": 0},
                "rows": [{"src": "s", "name": "s", "kind": "file", "lamp": "GREEN", "why": "內容相同", "have": 1, "need": 1}]}
        hh = render_html(fake, None)
        chk("HTML 顯示總燈與目標沒掃完整(Codex #909)", 'lamp YELLOW' in hh and "目標沒掃完整" in hh and "只索引前" in hh)
        many = dict(fake, lamp="RED", target_unreadable=[], rows=[{"src": f"s{i}", "name": f"s{i}", "kind": "dir", "lamp": "RED", "why": "都不在",
                    "have": 0, "need": 3, "missing": ["a", "b", "c"] if i != 7 else ["a", "b"]} for i in range(29)])
        pk = paste_pack(many).splitlines()
        chk("paste 包 ≤ 60 行且末行一定是 NEXT(Codex #909)", len(pk) <= 60 and pk[-1].startswith("NEXT:") and "其餘見" in pk[-2], (len(pk), pk[-2:]))

        def boom():
            raise PermissionError("denied")
        r = judge_many([("ok/A_Tool_v0101.py", 12, lambda: b"print('a')\n"), ("locked.py", 5, boom)], idx)
        chk("來源檔讀不到:算缺、不中斷(Codex #909)", r["lamp"] == "YELLOW" and any("讀不到 locked.py" in x for x in r["missing"]), r)
    chk("加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    print(f"{TAG} selftest {ok}/{ok + fail} {'PASS' if not fail else 'FAIL'}")
    return 0 if not fail else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--selftest"]:
        return selftest()
    ap = argparse.ArgumentParser(prog="VCGC_DeployCheck", description="下載件有沒有部署進 01_VCGC(只讀)")
    ap.add_argument("verb", choices=("run",))
    ap.add_argument("--target")
    ap.add_argument("--src", action="append", default=[])
    ap.add_argument("--list")
    ap.add_argument("--repo")
    ap.add_argument("--out")
    ap.add_argument("--open", action="store_true")
    a = ap.parse_args(argv)
    home = Path(os.environ.get("USERPROFILE") or Path.home())
    target = Path(a.target) if a.target else home / "OneDrive" / "Documents" / "VeritasIntelligenceAnalytics" / "01_VCGC"
    srcs = list(a.src)
    if a.list:
        srcs += parse_list(Path(a.list).read_text(encoding="utf-8-sig"))
    srcs = list(dict.fromkeys(s.strip().strip('"') for s in srcs if s.strip()))
    return run(target, srcs, Path(a.out) if a.out else None, find_repo(a.repo), a.open)


if __name__ == "__main__":
    sys.exit(main())
