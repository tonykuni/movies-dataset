#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_SystemManager v0291 — 薄尾(v0290 以前一字不動):衝突哨兵不再把「收容夾」與「轉接殼」算成同名不同內容

實錄(2026-12-01 容器,VRN-REQ032):conflict / closeout / status 的 sentinel 一直亮 YELLOW,細項 4 列全是誤判 ——
  ① 3 列在 functional modules/VRN/_quarantine_pip_vendor/(pip 內附件的收容夾,夾內有 README_QUARANTINE.md;不是 VRN 的現役程式)
  ② 1 列是 nonstock_v0310/reuse/vrn2/VRN_MDL003_TableRestorer.py:它是轉接殼,用 importlib.spec_from_file_location 載入
     正本 functional modules/VRN/VRN_MDL003_TableRestorer.py 再原名轉出(Zero-Hydra,不是分身)。
v0269 的哨兵只比檔名與 sha256,所以這兩種都被算成「同名不同內容」。黃燈一直在,真的分身出現時反而看不出來。
本版只做一件:換掉 v0269 模組上的 v74_conflict(行程內的整條前版鏈都走它:conflict · closeout · status · page · mcp 的 vrn_conflict),
同名不同內容改成 ——
  · 路徑上有「_quarantine」開頭的夾 = 收容夾,跟 references / intake / _superseded 一樣不掃;
  · 兩支同名檔裡有一支是另一支的轉接殼(語法樹裡有 spec_from_file_location 呼叫,而且有一個字串常數正好是對方的檔名)= 不算衝突,
    列進 same_name_adapter 照實給看;
  · 其餘照 v0269:0-byte 佔位 · 寫死絕對路徑 · 真的同名不同內容 → YELLOW;github / boundary 兩道原樣。
version / health / verbs / help 照 v0290 的做法把鏈頭換成本版(v0287 的函式原樣重綁);其餘動詞一律交給 v0290。
零網路 · 不碰 TA-Lib · 不讀寫同意閘 · 不替別的系統設入口旗標。自測:python <本檔> --selftest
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import ast
import hashlib
import importlib.util
import re
import sys
import types
from pathlib import Path

VERSION = "v0291"
FAMILY = "VRN_SystemManager"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0290
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _defines(m, name: str) -> bool:
    f = vars(m).get(name)
    return getattr(f, "__globals__", None) is vars(m)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def chain_modules() -> list:
    return [sys.modules[__name__]] + PRIOR.chain_modules()


# ── 鏈頭換成本版(同 v0290 的做法:函式本體是 v0287 / v0290,全域表換成本版的)──
P287 = next(m for m in PRIOR.chain_modules() if _defines(m, "cmd_health") and _defines(m, "health_extra"))
P269 = next(m for m in PRIOR.chain_modules() if _defines(m, "v74_conflict"))
_G = dict(vars(P287))
_G.update(TAG=TAG, __file__=__file__, __name__=__name__, PRIOR_PATH=PRIOR_PATH, chain_modules=chain_modules)
for _n in ("chain_report", "verb_table", "cmd_version", "health_extra", "cmd_health", "cmd_help", "cmd_verbs"):
    _f = vars(P287)[_n]
    _G[_n] = types.FunctionType(_f.__code__, _G, _n, _f.__defaults__, _f.__closure__)
    globals()[_n] = _G[_n]
_GH = dict(vars(PRIOR))                                         # v0290 的 help(清掉舊表頭)改看本版的 v0287 help
_GH.update(_HELP0=_G["cmd_help"])
cmd_help = types.FunctionType(PRIOR.cmd_help.__code__, _GH, "cmd_help")
_G["cmd_help"] = cmd_help                                       # verbs / health 的 help 涵蓋檢查也看清理後的 help


# ── 衝突哨兵:收容夾不掃 · 轉接殼不算同名不同內容 ──
SKIP_PARTS = ("references", "intake", "_superseded", "output_hub", "__pycache__", "retired")   # = v0269


def is_quarantine(rel: Path) -> bool:
    return any(x.startswith("_quarantine") for x in rel.parts[:-1])


def is_adapter_of(path: Path, other_name: str) -> bool:
    """path 是 other_name 的轉接殼:語法樹裡有 spec_from_file_location 呼叫,而且有字串常數正好是 other_name。"""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return False
    loads = any(isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", None)) == "spec_from_file_location"
                for n in ast.walk(tree))
    names = any(isinstance(n, ast.Constant) and n.value == other_name for n in ast.walk(tree))
    return loads and names


def scan_same_name(d: Path, root: Path) -> tuple:
    """回 (真的同名不同內容, 轉接殼對, 0-byte, 收容夾檔數);掃法同 v0269,只多兩條排除。"""
    groups, zero, quarantined = {}, [], 0
    for q in sorted(d.rglob("*.py")):
        rel = q.relative_to(d)
        if any(x in q.parts for x in SKIP_PARTS) or any(re.fullmatch(r"\d{8}", x) for x in q.parts):
            continue
        if is_quarantine(rel):
            quarantined += 1
            continue
        if q.stat().st_size == 0:
            zero.append(str(q.relative_to(root)))
            continue
        groups.setdefault(q.name, []).append((q, hashlib.sha256(q.read_bytes()).hexdigest()))
    dup, adapters = [], []
    for name, items in groups.items():
        if len({h for _, h in items}) == 1:
            continue
        shells = [q for q, _ in items if is_adapter_of(q, name)]      # 轉接殼先拿出來照實列;其餘(非轉接殼)彼此照樣比
        real = [(q, h) for q, h in items if q not in shells]
        adapters += [f"{name}:{q.relative_to(root)}(轉接殼)" for q in shells]
        if real:
            first, h0 = real[0]
            dup += [f"{name}:{first.relative_to(root)} ≠ {q.relative_to(root)}" for q, h in real[1:] if h != h0]
    return dup, adapters, zero, quarantined


_V269_CONFLICT = P269.v74_conflict


def v74_conflict(root: Path) -> dict:
    r = _V269_CONFLICT(root)                                     # github · boundary · 寫死路徑 照 v0269
    s = dict(r["detail"]["sentinel"])
    dup, adapters, zero, quarantined = scan_same_name(P269.v73_dir(root), root)
    abspath_n = s.get("abs_path_n", len(s.get("abs_path") or []))
    s.update(lamp="YELLOW" if (abspath_n or zero or dup) else "GREEN", same_name_diff=dup[:10], same_name_diff_n=len(dup),
             same_name_adapter=adapters[:10], quarantine_skipped=quarantined, zero_byte=zero[:10],
             rule=f"{TAG}:_quarantine* 夾不掃 · 轉接殼(spec_from_file_location + 對方檔名)不算同名不同內容")
    parts = dict(r["detail"], sentinel=s)
    return {"lamp": P269.v73_worst(v["lamp"] for v in parts.values()), **{k: v["lamp"] for k, v in parts.items()}, "detail": parts}


P269.v74_conflict = v74_conflict                                # 行程內整條鏈(conflict · closeout · status · page · mcp)都走本版


def main(argv=None) -> int:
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
    return PRIOR.main(args)


def selftest() -> int:
    import contextlib
    import io
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print(f"=== {TAG} 自測(零網路 · 暫存夾造資料)===", flush=True)
    # v0290 的自測假設自己是磁碟上最新那一版:測它時給它看「到 v0290 為止」的版名(同 v0290 測 v0289 的作法),測完換回。
    p286 = P287.PRIOR
    real_cr = p286.chain_report
    with tempfile.TemporaryDirectory(prefix="via_vrn291_fam_") as fam:
        for p in HERE.glob(FAMILY + "_v*.py"):
            if 0 <= _vnum(p) <= _vnum(PRIOR_PATH):
                (Path(fam) / p.name).write_text("", encoding="utf-8")
        p286.chain_report = lambda mods=None, family_dir=None: real_cr(mods, fam if family_dir is None else family_dir)
        try:
            rc0, out0 = P287._capture(PRIOR.selftest)
        finally:
            p286.chain_report = real_cr
    chk("① 直接前版 v0290 自測過(整條前版鏈原封不動)", rc0 == 0, out0[-240:])

    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        d = root / "functional modules" / "VRN"
        (d / "_quarantine_x").mkdir(parents=True)
        (d / "_quarantine_x" / "table.py").write_text("x = 2\n", encoding="utf-8")
        (d / "table.py").write_text("x = 1\n", encoding="utf-8")
        (d / "reuse").mkdir()
        (d / "Canon.py").write_text("class A:\n    pass\n", encoding="utf-8")
        (d / "reuse" / "Canon.py").write_text(
            "import importlib.util\nfrom pathlib import Path\nC = Path(__file__).parents[1] / 'Canon.py'\n"
            "s = importlib.util.spec_from_file_location('c', C)\n", encoding="utf-8")
        (d / "Twin.py").write_text("y = 1\n", encoding="utf-8")
        (d / "sub").mkdir()
        (d / "sub" / "Twin.py").write_text("y = 2  # 真分身\n", encoding="utf-8")
        (d / "Copy.py").write_text("import importlib.util\nz = 1\n", encoding="utf-8")
        (d / "sub" / "Copy.py").write_text("import importlib.util\nz = 2  # 提到 Copy.py 但沒載入\n", encoding="utf-8")
        (d / "Empty.py").write_text("", encoding="utf-8")
        dup, adapters, zero, quarantined = scan_same_name(d, root)
        chk("② 收容夾(_quarantine*)不掃:table.py 不算衝突", quarantined == 1 and not any(x.startswith("table.py") for x in dup), dup)
        chk("③ 轉接殼(spec_from_file_location + 對方檔名)不算衝突、照實列 same_name_adapter",
            [x.split(":")[0] for x in adapters] == ["Canon.py"] and not any(x.startswith("Canon.py") for x in dup), adapters)
        chk("④ 真的同名不同內容照樣抓到(Twin.py · Copy.py:沒載入就不是轉接殼)· 0-byte 照樣抓到",
            sorted(x.split(":")[0] for x in dup) == ["Copy.py", "Twin.py"] and len(zero) == 1, (dup, zero))
        d3 = root / "g3"                                       # PR 828 Codex P2:排第一的是轉接殼時,其餘兩支真分身仍要抓到
        for sub, body in (("a_adapter", "import importlib.util\nfrom pathlib import Path\nC = Path(__file__).parents[1] / 'b_canonical' / 'Canon.py'\ns = importlib.util.spec_from_file_location('c', C)\n"),
                          ("b_canonical", "value = 1\n"), ("c_conflicting_copy", "value = 2\n")):
            (d3 / sub).mkdir(parents=True)
            (d3 / sub / "Canon.py").write_text(body, encoding="utf-8")
        dup3, ad3, _, _ = scan_same_name(d3, root)
        chk("④b 轉接殼排在第一也不豁免整組:b_canonical ≠ c_conflicting_copy 照樣抓到、轉接殼照實列",
            len(dup3) == 1 and "b_canonical" in dup3[0] and "c_conflicting_copy" in dup3[0] and len(ad3) == 1 and "a_adapter" in ad3[0], (dup3, ad3))

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        cmd_version([])
    out = buf.getvalue()
    chk("⑤ 鏈頭是本版:version 第一行是 v0291 · 鏈模組第一個是本檔 · 行程內 v74_conflict 已換成本版",
        "v0291" in out.splitlines()[0] and chain_modules()[0] is sys.modules[__name__] and P269.v74_conflict is v74_conflict,
        out.splitlines()[0] if out else "")
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    chk("⑥ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in names), f"{len(names)} 支")
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    consts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    chk("⑦ 第 3 行標記 · 加速器真匯入且載到(VIA_ACCEL is not None)· 零網路 · 不用 TA-Lib · 不設同意閘 · 前版靠 glob(不釘檔名)",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src)
        and not any(re.search(r"_v\d{4}\.py", c) for c in consts))
    body = src.split("def selftest", 1)[0]
    peer = [k for k in ("VIA_FROM_VCGC", "VIA_FROM_VDFSM") if re.search(r"environ(?:\[[\"']%s[\"']\]\s*=|\.setdefault\([\"']%s)" % (k, k), body)]
    chk("⑧ 系統獨立:不替別的系統設入口旗標(同 v0290 ⑩)", not peer, peer)
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
