#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_SystemManager v0297 — 薄尾(v0296 以前一字不動):extract 表分類不讓「沒數字的說明句」投票

實錄(2026-12-06 容器 extract,v0296,13 份真 PDF):REVIEW 2 份,其中【中信｜債券ETF周報】FIN 19 表全有「無期間表頭」,
  逐表看 19 表裡 18 表沒有任何一列有數字:頁面說明文字與資料來源列被當成財報列標
  (「• 本基金…現金管理工具」→ cash → BS · 「資料來源…報酬使用還原配息之淨值」→ equity → BS · 「重點事件…殖利率」→ VAL)。
  根因:v0127 _classify_table 拿每一列的 cat 投票,不管那列有沒有數字;_std_label 對中文是子字串比對,一段長句總會碰到某個別名。
本版(只在 extract 與擷取子行程期間換鏈上的 _classify_table,跑完還原;前版檔一個字都不改):
  ① 沒有數字、而且列標是說明句的列不投票(列照留、label_std 照留,只是不算進分類);分母仍是全部列,信心照前版算法。
     說明句 = 帶項目符號(• ● ▪ ■ ◆)· 「資料來源 / Source」· 中文全形句讀(，。；！？)其一;半形逗號不算(英文列標常有 "Selling, general")。
     沒數字但列標短的列照舊投票:只有列標的表要靠分類成 FIN 才會跟旁邊的數字表合併(v0270 複合表),不能拿掉。
     (容器第 2 輪實錄:先試「沒數字一律不投」,慧洋 2637 的 IS 6 表因此不再合併 → READ 9 → 6,已回滾成本規則。)
  ② v0271 的平行子行程由 v0276 改成用 v0276 起跑;本版再把它換成用本檔起跑,① 在平行與序跑都生效。
不改的:列標字典 · 算術檢查 · 期間表頭判法 · 文件狀態判法 · 輸出格式。零網路 · 不碰 TA-Lib · 不讀寫同意閘。
自測:python <本檔> --selftest(只在行程內驗)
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
import re
import sys
import types
from pathlib import Path

VERSION = "v0297"
FAMILY = "VRN_SystemManager"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent
CLASSIFY_FN = "_classify_table"
WORKER_VERB = "_extract_worker"                                   # = v0271 WORKER_VERB


def _vnum(p) -> int:
    """Version number of a family file (-1 when the stem has no _vNNNN)."""
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0296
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


# ────────────────── ① 只讓有數字的列投票 ──────────────────
_PROSE = re.compile(r"[•●▪■◆]|資料來源|(?i:\bsource\s*:)|[，。；！？]")


def is_prose(row) -> bool:
    """A row with no numbers whose label reads as a sentence or a source note (not a short account label)."""
    return isinstance(row, dict) and not row.get("values") and bool(_PROSE.search(str(row.get("label_raw") or "")))


def valued_only(orig):
    """Wrap a prior _classify_table: prose rows without values keep their place (denominator) but lose their vote."""
    if getattr(orig, "_vrn_v0297", False):
        return orig

    def _classify_table(rows_std: list) -> tuple:
        rows = [dict(r, cat="") if is_prose(r) else r for r in (rows_std or [])]
        return orig(rows)
    _classify_table._vrn_v0297 = True
    _classify_table._vrn_orig = orig
    return _classify_table


def classify_owners() -> list:
    """Every loaded module that defines _classify_table itself (v0127 and any copy)."""
    seen, out = set(), []
    for m in list(sys.modules.values()):
        d = getattr(m, "__dict__", None)
        f = d.get(CLASSIFY_FN) if isinstance(d, dict) else None
        if callable(f) and not getattr(f, "_vrn_v0297", False) and getattr(f, "__module__", None) == d.get("__name__") and id(m) not in seen:
            seen.add(id(m))
            out.append(m)
    return out


# ────────────────── ② 擷取子行程走本檔 ──────────────────
class _WorkerVia:
    """Only rewrites `<py> <v0271 | v0276> _extract_worker <job>` to start this file; every other call goes to subprocess as is."""

    def __init__(self, real, olds, new: Path):
        self._real, self._olds, self._new = real, {Path(o).resolve() for o in olds}, Path(new).resolve()

    def __getattr__(self, name):
        return getattr(self._real, name)

    def rewrite(self, cmd):
        if isinstance(cmd, (list, tuple)) and len(cmd) >= 3 and cmd[2] == WORKER_VERB:
            try:
                hit = Path(str(cmd[1])).resolve() in self._olds
            except OSError:
                hit = False
            if hit:
                return [cmd[0], str(self._new)] + list(cmd[2:])
        return cmd

    def Popen(self, cmd, *a, **k):  # noqa: N802
        return self._real.Popen(self.rewrite(cmd), *a, **k)


def _by_file(name: str):
    for m in list(sys.modules.values()):
        if Path(getattr(m, "__file__", "") or "").name == name:
            return m
    return None


@contextlib.contextmanager
def patched():
    """extract / worker: swap _classify_table on every defining module and route workers to this file; always restore."""
    with contextlib.suppress(Exception):
        PRIOR.p27()                                                  # 擷取本體那條鏈先載好(同 v0276)
    swapped = []
    for own in classify_owners():
        swapped.append((own, vars(own)[CLASSIFY_FN]))
        setattr(own, CLASSIFY_FN, valued_only(vars(own)[CLASSIFY_FN]))
    par = _by_file(FAMILY + "_v0271.py")
    real_sp = vars(par).get("subprocess") if par is not None else None
    if real_sp is not None and not isinstance(real_sp, _WorkerVia):
        par.subprocess = _WorkerVia(real_sp, [HERE / (FAMILY + "_v0271.py"), HERE / (FAMILY + "_v0276.py")], Path(__file__))
    else:
        real_sp = None
    try:
        yield {"classify_owners": [Path(getattr(m, "__file__", "") or "").name for m, _ in swapped],
               "workers_via": Path(__file__).name if real_sp is not None else None}
    finally:
        for own, orig in swapped:
            setattr(own, CLASSIFY_FN, orig)
        if real_sp is not None:
            par.subprocess = real_sp


# ── 鏈頭換成本版(同 v0296:函式本體是 v0287 / v0290,全域表換成本版的)──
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
    """version / health / verbs / help on this head; extract and its workers run with ① ②; every other verb goes to v0296."""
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
            return int((w.main if w is not None else PRIOR.main)(args) or 0)
    if args[:1] == ["extract"]:
        with patched():
            return PRIOR.main(args)
    return PRIOR.main(args)


def selftest() -> int:
    """In-process only. Prose rows lose their vote · valued rows classify as before · patch swaps and restores · workers routed here."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), str(note)))

    chk("① 加速器執行時載到", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0296", TAG.endswith("v0297") and PRIOR_PATH.stem.endswith("v0296"), PRIOR_PATH.name)
    with contextlib.suppress(Exception):
        PRIOR.p27()
    owners = classify_owners()
    names = sorted({Path(getattr(m, "__file__", "") or "").name for m in owners})
    chk("③ 鏈上有前版的 _classify_table 可換(v0127)", FAMILY + "_v0127.py" in names, names)
    base = vars(owners[0])[CLASSIFY_FN] if owners else None
    new = valued_only(base) if base else None
    if base:
        prose = [{"label_raw": "焦點ETF介紹 00864B", "cat": "", "values": {}},
                 {"label_raw": "• 本基金…可降低利率波動風險,適合作為穩健型資金停泊與現金管理工具", "cat": "BS", "values": {}},
                 {"label_raw": "資料來源:CMoney, 2026/9/14。", "cat": "", "values": {}}]
        chk("④ 重現:前版把沒數字的說明句投成 BS", base(prose)[0] == "BS", base(prose))
        chk("⑤ 本版:說明句不投票 → OTHER / 0.0", new(prose) == ("OTHER", 0.0), new(prose))
        src_row = [{"label_raw": "7 資料來源:CMoney,2026/9/11,註:報酬使用還原配息之淨值計算。", "cat": "BS", "values": {}},
                   {"label_raw": "重點事件 未來展望 • 本週市場焦點將", "cat": "VAL", "values": {}}]
        chk("⑤b 資料來源列 · 項目符號列不投票", new(src_row) == ("OTHER", 0.0), new(src_row))
        labels = [{"label_raw": "營業收入", "cat": "IS", "values": {}}, {"label_raw": "營業毛利", "cat": "IS", "values": {}},
                  {"label_raw": "Revenues (US$ in mn)", "cat": "IS", "values": {}}]
        eng = [{"label_raw": "Selling, general & administrative", "cat": "IS", "values": {}}]
        chk("⑤d 英文列標帶半形逗號不算說明句", new(eng) == base(eng) and new(eng)[0] == "IS", new(eng))
        chk("⑤c 只有列標的表(短列標、沒數字)照前版投票 → 合併複合表的路不斷", new(labels) == base(labels) and new(labels)[0] == "IS", new(labels))
        fin = [{"cat": "IS", "values": {"2024": 1.0}, "periods_est": False}, {"cat": "IS", "values": {"2024": 2.0}, "periods_est": False},
               {"cat": "BS", "values": {}, "periods_est": False}, {"cat": "", "values": {"2024": 3.0}, "periods_est": False}]
        chk("⑥ 有數字的表照前版分類,信心分母仍是全部列", new(fin) == ("IS", 0.5) and base(fin)[0] == "IS", (base(fin), new(fin)))
        fc = [{"cat": "IS", "values": {"2025F": 1.0}, "periods_est": True}]
        chk("⑦ 預估表照前版轉 FORECAST", new(fc) == base(fc) and new(fc)[0] == "FORECAST", new(fc))
        chk("⑧ 不改呼叫端的列(沒數字的列 cat 照留)", prose[1]["cat"] == "BS")
        chk("⑨ 重複包不會疊兩層", valued_only(new) is new)
    else:
        for n in ("④", "⑤", "⑥", "⑦", "⑧", "⑨"):
            chk(n + " 前版 _classify_table 不在", False)
    origs = {id(m): vars(m)[CLASSIFY_FN] for m in owners}
    par = _by_file(FAMILY + "_v0271.py")
    sp0 = vars(par).get("subprocess") if par is not None else None
    with patched() as info:
        during = bool(owners) and all(getattr(vars(m)[CLASSIFY_FN], "_vrn_v0297", False) for m in owners)
        via = vars(par).get("subprocess") if par is not None else None
        rw_ok = isinstance(via, _WorkerVia) and all(
            via.rewrite(["py", str(HERE / (FAMILY + o)), WORKER_VERB, "j.json"]) == ["py", str(Path(__file__).resolve()), WORKER_VERB, "j.json"]
            for o in ("_v0271.py", "_v0276.py")) and via.rewrite(["py", "x.py", WORKER_VERB, "j"]) == ["py", "x.py", WORKER_VERB, "j"] \
            and via.rewrite(["git", "status"]) == ["git", "status"]
    chk("⑩ 執行期間換上 · 結束後還原", during and all(vars(m)[CLASSIFY_FN] is origs[id(m)] for m in owners), info.get("classify_owners"))
    chk("⑪ 子行程 v0271 / v0276 → 本檔;其他命令原樣 · 結束後還原 subprocess", rw_ok and (vars(par).get("subprocess") is sp0 if par else False),
        info.get("workers_via"))
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = main(["version"])
    chk("⑫ version 報本版", rc == 0 and VERSION in out.getvalue(), out.getvalue().splitlines()[0][:80] if out.getvalue() else rc)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑬ 不碰 TA-Lib · 無網路匯入", not re.search(r"^\s*(import|from)\s+(talib|requests|httpx|aiohttp|urllib)", src, re.M))
    with contextlib.redirect_stdout(io.StringIO()) as pout, contextlib.redirect_stderr(io.StringIO()):
        prc = PRIOR.selftest()
    fails = [ln for ln in pout.getvalue().splitlines() if "[FAIL]" in ln]
    newer = [ln for ln in fails if "磁碟上" in ln or "自測" in ln or "報本版" in ln or "實跑尾版" in ln]
    chk("⑭ 直接前版 v0296 自測(裁定甲;只容許「磁碟上有更新版」類失敗)", prc == 0 or (fails and len(newer) == len(fails)),
        "PASS" if prc == 0 else fails)
    ok = all(c for _, c, _ in rows)
    for n, c, note in rows:
        print(f"  [{'PASS' if c else 'FAIL'}] {n}{(' · ' + note) if note else ''}")
    print(f"[{TAG}] selftest {'PASS' if ok else 'FAIL'} · {sum(c for _, c, _ in rows)}/{len(rows)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
