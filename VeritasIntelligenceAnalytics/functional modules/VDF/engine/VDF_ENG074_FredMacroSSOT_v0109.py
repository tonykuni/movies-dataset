#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG074_FredMacroSSOT v0109 — 薄尾(v0108 以前一字不動):FRED 平行工數與每分鐘節流改讀 VDF 參數冊(VDF-REQ081)

操作員 2026-12-04「yfinance fred 最快化最佳化 · 參數 json 統一管理」。
本體 v0103 的 run 把速度寫在預設值裡:--workers 4 · --rpm 100(令牌桶,跨工人共享)。FRED 官方上限每把鑰每分鐘 120 次,
擷取冊 e074 列沒帶這兩個旗標 → 一直跑預設。本版只做一件事:run 動詞起跑前讀 VDF 參數冊尾版 engine_speed.e074
(workers · rpm);命令列沒給的旗標才補(操作員在命令列給的照用),值不合或 rpm 超過冊上 rpm_cap = None;
冊沒有這段 = 一個請求都不發、rc 3(fail closed)。status · lamps · help · retired 不需要速度參數,照前版跑。
自測零網路;不設同意閘;不用 TA-Lib。用法同前。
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
except Exception:
    VIA_NET_TOOL_PATH = None


def _via_net():
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT);缺席回 None(誠實)"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        _nb_spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        _nb_mod = _nb_ilu.module_from_spec(_nb_spec)
        _nb_spec.loader.exec_module(_nb_mod)
        return _nb_mod
    except Exception:
        return None
# ===== [VIA:NET-BRIDGE:END] =====


import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
VDF_DIR = HERE.parent
STEM = "VDF_ENG074_FredMacroSSOT"
TAG = f"{STEM} v{Path(__file__).stem.rsplit('_v', 1)[-1]}"
SPEED_KEY = "e074"
PARAMS_GLOB = "VDF_Unified_Params_v*.json"
FLAGS = {"workers": "--workers", "rpm": "--rpm"}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)              # v0108
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def load_speed(folder=VDF_DIR):
    """VDF 參數冊尾版 engine_speed.e074 → (dict | None, 冊名 | None, 理由)。rpm 不得超過 rpm_cap。"""
    books = sorted(Path(folder).glob(PARAMS_GLOB), key=_vnum)
    if not books:
        return None, None, "找不到 VDF 參數冊"
    p = books[-1]
    try:
        sec = (json.loads(p.read_text(encoding="utf-8")).get("engine_speed") or {}).get(SPEED_KEY)
    except Exception as exc:
        return None, p.name, f"參數冊讀不出:{str(exc)[:80]}"
    if not isinstance(sec, dict):
        return None, p.name, f"參數冊 {p.name} 沒有 engine_speed.{SPEED_KEY}"
    w, rpm, cap = sec.get("workers"), sec.get("rpm"), sec.get("rpm_cap")
    if not all(isinstance(x, int) and x >= 1 for x in (w, rpm, cap)) or rpm > cap:
        return None, p.name, f"engine_speed.{SPEED_KEY} 值不合(workers / rpm / rpm_cap 正整數 · rpm ≤ rpm_cap):{sec}"
    return {"workers": w, "rpm": rpm}, p.name, "ok"


def verb_of(args: list) -> str:
    body, _ = PRIOR.body_module()
    pv = getattr(body, "parse_verb", None)
    return pv(list(args))[0] if callable(pv) else "run"


def with_flags(args: list, sp: dict) -> list:
    """命令列沒給的 --workers / --rpm 才補冊值;給了的照用。"""
    out = list(args)
    for k, flag in FLAGS.items():
        if flag not in out:
            out += [flag, str(sp[k])]
    return out


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        return selftest()
    if args[:1] == ["retired"] or verb_of(args) != "run":
        return PRIOR.main()
    sp, book, why = load_speed()
    if sp is None:
        print(f"[FRED] FAIL · {why} → 一個請求都不發(fail closed;參數冊 engine_speed.{SPEED_KEY})", flush=True)
        return 3
    new = with_flags(args, sp)
    print(f"[FRED] 速度參數 {book} engine_speed.{SPEED_KEY}:平行 {new[new.index('--workers') + 1]} 工 · 節流 {new[new.index('--rpm') + 1]}/min", flush=True)
    keep = sys.argv
    sys.argv = [keep[0] if keep else __file__] + new
    try:
        return PRIOR.main()
    finally:
        sys.argv = keep


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {str(note)[:240]}" if note and not cond else ""), flush=True)

    rc_prior = PRIOR.selftest()
    print(f"=== {TAG} · 薄尾自測(FRED 速度參數讀 VDF 參數冊 engine_speed;零網路)===", flush=True)
    chk("① 直接前版 v0108 自測照過", rc_prior == 0, f"rc {rc_prior}")
    chk("② 加速器真的載到(VIA_ACCEL is not None)· 網路工具橋在位", VIA_ACCEL is not None and VIA_NET_TOOL_PATH is not None)
    chk("③ 動詞判定:空 / --since … = run;status · lamps · help 不是 run",
        verb_of([]) == "run" and verb_of(["--since", "2020-01-01"]) == "run" and verb_of(["status"]) == "status"
        and verb_of(["lamps"]) == "lamps" and verb_of(["help"]) == "help")
    sp = {"workers": 4, "rpm": 110}
    chk("④ 補旗標:沒給補冊值;命令列給了的照用(不覆蓋)",
        with_flags([], sp) == ["--workers", "4", "--rpm", "110"]
        and with_flags(["--rpm", "60"], sp) == ["--rpm", "60", "--workers", "4"])
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        sp0, _, _ = load_speed(d)
        (d / "VDF_Unified_Params_v0001.json").write_text(json.dumps({"fetch": {}}), encoding="utf-8")
        sp1, _, why1 = load_speed(d)
        (d / "VDF_Unified_Params_v0002.json").write_text(json.dumps({"engine_speed": {SPEED_KEY: {"workers": 4, "rpm": 130, "rpm_cap": 120}}}), encoding="utf-8")
        sp2, _, why2 = load_speed(d)
        (d / "VDF_Unified_Params_v0003.json").write_text(json.dumps({"engine_speed": {SPEED_KEY: {"workers": 4, "rpm": 110, "rpm_cap": 120}}}), encoding="utf-8")
        sp3, b3, _ = load_speed(d)
    chk("⑤ 讀冊:沒冊 / 沒段 = None;rpm 超過 rpm_cap = None(不猜、不自己壓);尾版有段 = 照冊值",
        sp0 is None and sp1 is None and "engine_speed" in why1 and sp2 is None and "rpm_cap" in why2
        and sp3 == {"workers": 4, "rpm": 110} and b3.endswith("v0003.json"), (sp1, sp2, sp3))
    calls, seen = [], {}
    keep_ls, keep_main, keep_argv = globals()["load_speed"], PRIOR.main, sys.argv
    try:
        globals()["load_speed"] = lambda folder=VDF_DIR: (None, None, "測:冊缺")
        PRIOR.main = lambda: calls.append(list(sys.argv[1:])) or 0
        rc3 = main([])
        rc_st = main(["status"])
        globals()["load_speed"] = lambda folder=VDF_DIR: ({"workers": 5, "rpm": 111}, "測冊", "ok")
        PRIOR.main = lambda: seen.update(argv=list(sys.argv[1:])) or 0
        rc0 = main(["--since", "2024-01-01"])
        argv_after = sys.argv
    finally:
        globals()["load_speed"], PRIOR.main, sys.argv = keep_ls, keep_main, keep_argv
    chk("⑥ 冊缺:run → rc 3、前版 main 沒叫(零請求);status 照前版跑", rc3 == 3 and rc_st == 0 and len(calls) == 1, (rc3, rc_st, calls))
    chk("⑦ 冊在:前版 main 看到的 argv 帶冊值旗標;跑完 sys.argv 還原",
        rc0 == 0 and seen.get("argv") == ["--since", "2024-01-01", "--workers", "5", "--rpm", "111"] and argv_after is keep_argv, seen)
    sp, book, why = load_speed()
    chk("⑧ 倉內參數冊尾版有 engine_speed.e074 且 rpm ≤ rpm_cap(FRED 每鑰每分鐘 120)", sp is not None, (book, why))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑨ 前版 v0108 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑩ 檔面:第 3 行加速器標記 · glob 取前版 · 零 TA-Lib · 不設同意閘 · 不含本機路徑",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and "HERE.glob(STEM" in src
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M) and "C:\\Users\\" + "tonyk" not in src)
    print(f"[selftest] {TAG} {sum(ok)}/{len(ok)} {'PASS' if all(ok) else 'FAIL'} · 直接前版 v0108 {'PASS' if rc_prior == 0 else 'rc ' + str(rc_prior)}", flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
