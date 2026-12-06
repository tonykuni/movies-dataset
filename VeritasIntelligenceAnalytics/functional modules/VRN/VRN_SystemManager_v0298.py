#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_SystemManager v0298 — 薄尾(v0297 以前一字不動):extract 列標對照提速,結果與前版逐位相同

實錄(2026-12-06 容器 extract,v0297,13 份真 PDF,3 道平行):整條指令 33.5s,逐檔秒數加總 54s;4 道反而 35.6s(加總 73s,4 核搶滿)。
  對最慢那份(中信債券 ETF 周報)開 cProfile:v0127 _std_label 一檔呼叫 re.search 115 萬次,re._compile 占一半以上時間——
  每個列標對每個英文別名現組一條正則字串,別名數 > re 模組快取(512),快取一路被擠掉,同一條正則反覆重新編譯。
本版(只在 extract 與擷取子行程期間換鏈上的 _std_label,跑完還原;前版檔一個字都不改):
  ① 每個英文別名的正則只編一次(以小寫別名為鍵);先做子字串比對(正則命中的必要條件),有子字串才跑正則。
     走訪順序、最長別名優先、同長先到先贏、中文子字串比對、_clean_cell 前處理全照前版 → 輸出逐位相同。
  ② 別名表每次呼叫照樣走訪(不快取列標結果);同一份別名表(同一個 list 物件、長度沒變)只預處理一次。
  ③ 平行改成「誰閒誰拿下一檔」:v0271 開工前依檔案大小把檔分死給各行程,實錄最慢那道 12s 時其他道早已閒著。
     本版每個行程拿同一條佇列(上次逐檔秒數由慢到快;沒歷史的用大小 × 已知檔的秒數/位元組中位數估),逐檔用原子建檔搶號,
     搶到才擷取 → 一檔只做一次。彙整照前版依檔名順序走原 extract(帳 · 計數 · 燈號 · 輸出不變)。
  ④ 平行子行程:v0297 已把 v0271 / v0276 的子行程改用 v0297 起跑;本版再把 v0271 / v0276 / v0297 改成用本檔起跑,① ③ 在平行與序跑都生效。
不改的:別名字典 · 表分類(v0297 規則照用)· 算術檢查 · 期間表頭判法 · 文件狀態判法 · 輸出格式。零網路 · 不碰 TA-Lib · 不讀寫同意閘。
自測:python <本檔> --selftest(只在行程內驗;讀倉內別名冊,不讀本機擷取結果)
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

import contextlib
import importlib.util
import io
import random
import re
import sys
import time
import types
from pathlib import Path

VERSION = "v0298"
FAMILY = "VRN_SystemManager"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent
LABEL_FN = "_std_label"
WORKER_VERB = "_extract_worker"                                   # = v0271 WORKER_VERB


def _vnum(p) -> int:
    """Version number of a family file (-1 when the stem has no _vNNNN)."""
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0297
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _self():
    """This module, whether run as a script, imported by name, or loaded by spec without registering."""
    return sys.modules.get(__name__) or types.SimpleNamespace(**globals())


def chain_modules() -> list:
    """This module followed by the prior chain (head first)."""
    return [_self()] + PRIOR.chain_modules()


# ────────────────── ① 別名正則只編一次 · 子字串先篩 ──────────────────
_RX: dict = {}                                                     # 小寫別名 → 編好的整字正則(同前版字串)
_PREP: list = []                                                   # [(別名表物件, 長度, 預處理結果)];最多留 4 份


def _rx(a_low: str):
    r = _RX.get(a_low)
    if r is None:
        r = _RX[a_low] = re.compile(r"(?<![a-z])" + re.escape(a_low) + r"(?![a-z])")
    return r


def _prepared(lex) -> list:
    """Per lexicon object: [(cat, std, [(alias, len, is_ascii, alias_lower, regex|None)])] in the prior's iteration order."""
    for obj, n, prep in _PREP:
        if obj is lex and n == len(lex):
            return prep
    prep = []
    for cat, std, aliases in lex:
        row = []
        for a in aliases:
            asc = a.isascii()
            a_low = a.lower()
            row.append((a, len(a), asc, a_low, _rx(a_low) if asc else None))
        prep.append((cat, std, row))
    _PREP.insert(0, (lex, len(lex), prep))                          # 握住物件 → id 不會被別的表重用
    del _PREP[4:]
    return prep


def fast_label(owner):
    """Same contract as the prior _std_label on `owner` (v0127): (cat, std) of the longest matching alias, first wins on ties."""
    def _std_label(label: str, lex: list):
        t = owner._clean_cell(label)
        low = t.lower()
        best = ("", "", 0)
        for cat, std, row in _prepared(lex):
            for a, n, asc, a_low, rx in row:
                hit = (asc and a_low in low and rx.search(low)) or (not asc and a in t)
                if hit and n > best[2]:
                    best = (cat, std, n)
        return best[0], best[1]
    _std_label._vrn_v0298 = True
    _std_label._vrn_owner = owner
    return _std_label


def label_owners() -> list:
    """Every loaded module that defines _std_label itself (v0127 and any copy)."""
    seen, out = set(), []
    for m in list(sys.modules.values()):
        d = getattr(m, "__dict__", None)
        f = d.get(LABEL_FN) if isinstance(d, dict) else None
        if callable(f) and not getattr(f, "_vrn_v0298", False) and getattr(f, "__module__", None) == d.get("__name__") \
                and callable(d.get("_clean_cell")) and id(m) not in seen:
            seen.add(id(m))
            out.append(m)
    return out


def _by_file(name: str):
    for m in list(sys.modules.values()):
        if Path(getattr(m, "__file__", "") or "").name == name:
            return m
    return None


# ────────────────── ③ 平行改成「誰閒誰拿下一檔」· 依上次逐檔秒數排先後 ──────────────────
def expected_order(files: list, last: dict) -> list:
    """Slowest first: last run's secs per file name; files without history get size × median(secs/byte) (or size order if no history)."""
    def size(p):
        try:
            return Path(p).stat().st_size
        except OSError:
            return 0
    hist = {}
    for p in files:
        r = last.get(Path(p).name) or {}
        try:
            s = float(r.get("secs"))
        except (TypeError, ValueError):
            continue
        if s >= 0:
            hist[p] = s
    rates = sorted(hist[p] / size(p) for p in hist if size(p) > 0)
    rate = rates[len(rates) // 2] if rates else 0.0
    est = {p: hist.get(p, size(p) * rate if rate else float(size(p))) for p in files}   # 全沒歷史 → 純看大小(同 v0271)
    return sorted(files, key=lambda p: (-est[p], str(p)))


def pull_plan(par):
    """Replace v0271.plan: every worker gets the same slowest-first list and claims files one by one (see pull_worker)."""
    def plan(files: list, w: int) -> list:
        try:
            last = par.ledger_last(par.p27()._out_root())
        except Exception:  # noqa: BLE001 — 讀不到帳 = 沒歷史,照大小排(不擋擷取)
            last = {}
        order = expected_order(list(files), last)
        known = sum(1 for p in order if Path(p).name in last)
        print("[加速] 動態取檔:%d 個行程共用一條佇列(誰閒誰拿下一檔)· 先後依上次逐檔秒數(有歷史 %d / %d 檔)"
              % (max(1, w), known, len(order)), flush=True)
        return [list(order) for _ in range(max(1, w))]
    plan._vrn_v0298 = True
    return plan


def claim(claims: Path, f: str) -> bool:
    """Atomic first-come claim of one file (O_CREAT|O_EXCL; works on Windows and POSIX)."""
    import hashlib
    import os
    name = hashlib.sha1(str(f).encode("utf-8", "surrogatepass")).hexdigest()
    try:
        fd = os.open(str(claims / name), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    os.close(fd)
    return True


def pull_worker(par):
    """Replace v0271.worker: same body (install chain · extract_one · one JSON line per file), but skip files another worker claimed."""
    def worker(job_path: str) -> int:
        import json
        import os
        job = json.loads(Path(job_path).read_text(encoding="utf-8"))
        os.environ.setdefault("VIA_FROM_VCGC", "YES")
        par.PRIOR.install()
        P = par.p27()
        avail = P._engines()
        engines = tuple(job.get("engines") or ("pdfplumber", "camelot", "tabula"))
        claims = Path(job_path).parent / "claims"
        claims.mkdir(exist_ok=True)
        with open(job["out"], "a", encoding="utf-8") as fh:
            for f in job["files"]:
                if not claim(claims, f):
                    continue
                p = Path(f)
                try:
                    rec = P.extract_one(p, P._out_root(), engines, avail)
                except Exception as exc:  # noqa: BLE001 — 一檔壞不擋整批,同前版照實記 ERROR
                    rec = {"file": p.name, "sha8": "", "status": "ERROR", "why": "%s:%s" % (type(exc).__name__, str(exc)[:120]),
                           "pages": 0, "tables": 0, "secs": 0}
                fh.write(json.dumps({"path": f, "rec": rec}, ensure_ascii=False, default=str) + "\n")
                fh.flush()
        return 0
    worker._vrn_v0298 = True
    return worker


@contextlib.contextmanager
def patched():
    """v0297 ① ② first, then swap _std_label on every defining module and route workers to this file; always restore."""
    with PRIOR.patched() as info:
        swapped = []
        for own in label_owners():
            swapped.append((own, vars(own)[LABEL_FN]))
            setattr(own, LABEL_FN, fast_label(own))
        par = _by_file(FAMILY + "_v0271.py")
        prior_sp = vars(par).get("subprocess") if par is not None else None
        mine = None
        if prior_sp is not None:
            olds = [HERE / (FAMILY + o) for o in ("_v0271.py", "_v0276.py", "_v0297.py")]
            mine = PRIOR._WorkerVia(prior_sp, olds, Path(__file__))      # 先改成本檔,再交給 v0297 那層(本檔不在它的名單上,原樣過)
            par.subprocess = mine
        sched = []
        if par is not None:
            for n, mk in (("plan", pull_plan), ("worker", pull_worker)):
                f0 = vars(par).get(n)
                if callable(f0) and not getattr(f0, "_vrn_v0298", False):
                    sched.append((n, f0))
                    setattr(par, n, mk(par))
        try:
            yield dict(info, label_owners=[Path(getattr(m, "__file__", "") or "").name for m, _ in swapped],
                       workers_via=Path(__file__).name if mine is not None else info.get("workers_via"),
                       scheduler=[n for n, _ in sched])
        finally:
            for own, orig in swapped:
                setattr(own, LABEL_FN, orig)
            if mine is not None:
                par.subprocess = prior_sp
            for n, f0 in sched:
                setattr(par, n, f0)


# ── 鏈頭換成本版(同 v0296 / v0297:函式本體是 v0287 / v0290,全域表換成本版的)──
P287 = PRIOR.P287
_G = dict(vars(P287))
_G.update(TAG=TAG, __file__=__file__, __name__=__name__, PRIOR_PATH=PRIOR_PATH, chain_modules=chain_modules)
for _n in ("chain_report", "verb_table", "cmd_version", "health_extra", "cmd_health", "cmd_help", "cmd_verbs"):
    _f = vars(P287)[_n]
    _G[_n] = types.FunctionType(_f.__code__, _G, _n, _f.__defaults__, _f.__closure__)
    globals()[_n] = _G[_n]
_P290 = PRIOR._P290
_GH = dict(vars(_P290))
_GH.update(_HELP0=_G["cmd_help"])
cmd_help = types.FunctionType(_P290.cmd_help.__code__, _GH, "cmd_help")
_G["cmd_help"] = cmd_help


def main(argv=None) -> int:
    """version / health / verbs / help on this head; extract and its workers run with v0297 ① ② and ① ③ here; every other verb goes to v0297."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if not args or args[:1] == ["help"]:
        return cmd_help()
    if args[:1] == ["version"] and "--legacy" not in args:
        return cmd_version(args[1:])
    if args[:1] == ["health"] and "--legacy" not in args:
        return cmd_health(args[1:])
    if args[:1] == ["verbs"]:
        return cmd_verbs(args[1:])
    if args[:1] == [WORKER_VERB]:
        with patched():
            w = _by_file(FAMILY + "_v0276.py")                       # 子行程原本就是用 v0276 起跑的:照原樣交給它
            return int((w.main if w is not None else PRIOR.PRIOR.main)(args) or 0)
    if args[:1] == ["extract"]:
        with patched():
            return PRIOR.PRIOR.main(args)
    return PRIOR.main(args)


def _real_lexicon():
    with contextlib.suppress(Exception):
        PRIOR.p27()
    owners = label_owners()
    if not owners:
        return None, None
    own = owners[0]
    return own, own._FIN_STD + own._load_vrn_lexicon()


def selftest() -> int:
    """In-process only. Fast _std_label equals the prior on real lexicon (fixed + seeded labels) · faster · swap/restore · workers routed here."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), str(note)))

    chk("① 加速器執行時載到", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0297", TAG.endswith("v0298") and PRIOR_PATH.stem.endswith("v0297"), PRIOR_PATH.name)
    own, lex = _real_lexicon()
    chk("③ 鏈上有前版的 _std_label 可換(v0127)· 別名表讀得到", own is not None and lex and Path(own.__file__).name == FAMILY + "_v0127.py",
        getattr(own, "__file__", None))
    if own is not None and lex:
        base, new = vars(own)[LABEL_FN], fast_label(own)
        ascii_n = sum(1 for _, _, al in lex for a in al if a.isascii())
        chk("④ 重現根因:英文別名數 > re 快取(512)→ 前版每次呼叫都重編", ascii_n > getattr(re, "_MAXCACHE", 512), ascii_n)
        fixed = ["Revenue", "Revenues (US$ in mn)", "Gross profit", "Gross margin", "毛利率", "營業毛利", "營業收入淨額", "Net income attributable",
                 "Selling, general & administrative", "EPS (NT$)", "eps", "Free cashflow", "Net operating cashflow", "資料來源:CMoney",
                 "", "   ", "(千元)", "Revenue growth (YoY)", "ROE (%)", "Total assets", "Cash & equivalents", "OPM", "opm%", "PE(x)",
                 "Operating income margin", "Non-revenue item", "revenue-based", "prerevenue", "Income statement (NT$ mn)",
                 "• 本基金…可降低利率波動風險,適合作為穩健型資金停泊與現金管理工具", "Ｒｅｖｅｎｕｅ", "營收 Revenue 毛利"]
        diff = [(s, base(s, lex), new(s, lex)) for s in fixed if base(s, lex) != new(s, lex)]
        chk("⑤ 固定列標 %d 條:本版與前版逐條相同(英文整字 · 中文子字串 · 最長優先 · 空白 · 全形)" % len(fixed), not diff, diff[:3])
        aliases = [a for _, _, al in lex for a in al]
        rnd = random.Random(20261206)
        glue = ["", " ", "-", "/", "(", ")", "、", "：", "%", "x", "s", "1", "Total ", "淨"]
        labels = []
        for _ in range(3000):
            k = rnd.randint(1, 3)
            labels.append("".join(rnd.choice(glue) + rnd.choice(aliases) + rnd.choice(glue) for _ in range(k)))
        t0 = time.perf_counter()
        b = [base(s, lex) for s in labels]
        tb = time.perf_counter() - t0
        t0 = time.perf_counter()
        f = [new(s, lex) for s in labels]
        tf = time.perf_counter() - t0
        bad = [(labels[i], b[i], f[i]) for i in range(len(labels)) if b[i] != f[i]]
        hits = sum(1 for x in b if x[1])
        chk("⑥ 亂數組合列標 3000 條(種子固定):本版與前版逐條相同 · 有命中 %d 條" % hits, not bad and hits > 1000, bad[:3])
        chk("⑦ 本版比前版快(%.2fs → %.2fs,%.0f 倍)" % (tb, tf, tb / tf if tf > 0 else 0), tf * 3 < tb, (tb, tf))
        other = [("IS", "revenue", ["Revenue", "營收"])]
        chk("⑧ 換一份別名表(新物件)會重新預處理,不沿用舊表", new("Revenue", other) == ("IS", "revenue") and new("營收", other) == base("營收", other))
    else:
        for n in ("④", "⑤", "⑥", "⑦", "⑧"):
            chk(n + " 前版 _std_label 不在", False)
    owners = label_owners()
    origs = {id(m): vars(m)[LABEL_FN] for m in owners}
    par = _by_file(FAMILY + "_v0271.py")
    sp0 = vars(par).get("subprocess") if par is not None else None
    with patched() as info:
        during = bool(owners) and all(getattr(vars(m)[LABEL_FN], "_vrn_v0298", False) for m in owners)
        classify_on = bool(info.get("classify_owners"))
        via = vars(par).get("subprocess") if par is not None else None
        me = str(Path(__file__).resolve())
        rw_ok = via is not None and all(
            via.rewrite(["py", str(HERE / (FAMILY + o)), WORKER_VERB, "j.json"]) == ["py", me, WORKER_VERB, "j.json"]
            for o in ("_v0271.py", "_v0276.py", "_v0297.py")) and via.rewrite(["py", "x.py", WORKER_VERB, "j"]) == ["py", "x.py", WORKER_VERB, "j"] \
            and via.rewrite(["git", "status"]) == ["git", "status"]
    chk("⑨ 執行期間換上(v0297 的表分類規則同時在)· 結束後還原", during and classify_on and all(vars(m)[LABEL_FN] is origs[id(m)] for m in owners),
        info.get("label_owners"))
    chk("⑩ 子行程 v0271 / v0276 / v0297 → 本檔;其他命令原樣 · 結束後還原 subprocess", rw_ok and (vars(par).get("subprocess") is sp0 if par else False),
        info.get("workers_via"))
    plan0, worker0 = (vars(par).get("plan"), vars(par).get("worker")) if par is not None else (None, None)
    with patched() as info2:
        swapped = par is not None and getattr(vars(par).get("plan"), "_vrn_v0298", False) and getattr(vars(par).get("worker"), "_vrn_v0298", False)
    chk("⑪ 執行期間 v0271 的 plan / worker 換成佇列版 · 結束後還原", swapped and vars(par).get("plan") is plan0 and vars(par).get("worker") is worker0,
        info2.get("scheduler"))
    import json
    import tempfile
    with tempfile.TemporaryDirectory(prefix="vrn_v0298_st_") as td:
        td = Path(td)
        fs = []
        for nm, kb in (("a.pdf", 40), ("b.pdf", 10), ("c.pdf", 20), ("d.pdf", 5)):
            (td / nm).write_bytes(b"x" * kb * 1024)
            fs.append(str(td / nm))
        a, b, c, d = fs
        o1 = expected_order(fs, {"b.pdf": {"secs": 9.0}, "c.pdf": {"secs": 1.0}})   # 中位數 = (9/10k, 1/20k) → 0.45/k 位元組 → a 估 18s · d 估 2.25s
        o2 = expected_order(fs, {})
        chk("⑫ 先後:有歷史照上次秒數 · 沒歷史用大小 × 中位速率估 · 全沒歷史照大小(同 v0271)",
            o1 == [a, b, d, c] and o2 == [a, c, b, d], ([Path(x).name for x in o1], [Path(x).name for x in o2]))
        cl = td / "claims"
        cl.mkdir()
        chk("⑬ 搶號:同一檔第二次搶不到", claim(cl, a) and not claim(cl, a) and claim(cl, b))
        done = []
        fakeP = types.SimpleNamespace(_engines=lambda: {}, _out_root=lambda: td,
                                      extract_one=lambda p, *_a: (done.append(p.name), {"file": p.name, "status": "READ", "secs": 0})[1])
        fakepar = types.SimpleNamespace(PRIOR=types.SimpleNamespace(install=lambda: None), p27=lambda: fakeP)
        wk = pull_worker(fakepar)
        for i in range(3):                                           # 三個「行程」吃同一條佇列(a、b 已被搶走)
            job = td / ("job%d.json" % i)
            job.write_text(json.dumps({"files": fs, "engines": [], "out": str(td / ("out%d.jsonl" % i))}), encoding="utf-8")
            wk(str(job))
        lines = [json.loads(ln) for i in range(3) for ln in (td / ("out%d.jsonl" % i)).read_text(encoding="utf-8").splitlines() if ln.strip()]
        chk("⑭ 三個行程共用佇列:每檔只做一次 · 別人搶走的不做 · 一行一檔照前版格式",
            sorted(done) == ["c.pdf", "d.pdf"] and sorted(x["path"] for x in lines) == sorted([c, d]) and all("rec" in x for x in lines),
            (done, [x["path"] for x in lines]))
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
        rc = main(["version"])
    chk("⑮ version 報本版", rc == 0 and VERSION in out.getvalue(), out.getvalue().splitlines()[0][:80] if out.getvalue() else rc)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑯ 不碰 TA-Lib · 無網路匯入", not re.search(r"^\s*(import|from)\s+(talib|requests|httpx|aiohttp|urllib)", src, re.M))
    with contextlib.redirect_stdout(io.StringIO()) as pout, contextlib.redirect_stderr(io.StringIO()):
        prc = PRIOR.selftest()
    fails = [ln for ln in pout.getvalue().splitlines() if "[FAIL]" in ln]
    newer = [ln for ln in fails if "磁碟上" in ln or "自測" in ln or "報本版" in ln or "實跑尾版" in ln]
    chk("⑰ 直接前版 v0297 自測(裁定甲;只容許「磁碟上有更新版」類失敗)", prc == 0 or (fails and len(newer) == len(fails)),
        "PASS" if prc == 0 else fails)
    ok = all(c for _, c, _ in rows)
    for n, c, note in rows:
        print(f"  [{'PASS' if c else 'FAIL'}] {n}{(' · ' + note) if note else ''}")
    print(f"[{TAG}] selftest {'PASS' if ok else 'FAIL'} · {sum(c for _, c, _ in rows)}/{len(rows)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
