#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VDF_ENG064_HistoryBackfill v0114 — 薄尾(v0113 以前一字不動):yfinance 歷史回補的速度參數改讀 VDF 參數冊(VDF-REQ081)

操作員 2026-12-04「yfinance fred 最快化最佳化 · 參數 json 統一管理」。
本體 v0112 的速度參數寫死在檔裡:BATCH 40 · PAUSE_S 0.35 · 批內平行工 HIST_WORKERS(env 預設 4)· 子批 HIST_SUB(env 預設 10)
→ 一批 40 檔只拆成 4 份平行。容器實測 yahoo_chart(逐檔 + pause)6 份平行比 3 份再快一倍、敗數不變(VDF-REQ081 證據)。
本版只做一件事:擷取動詞(run · --gap-mode fetch)起跑前讀 VDF 參數冊尾版 engine_speed.e064
(batch · workers · sub · pause_s),跑的期間寫進本體,跑完還原;冊沒有這段或值不合 = 一個請求都不發、rc 3(fail closed)。
只讀的動詞(--status · --rebuild-ckpt · --gap-mode plan)不需要速度參數,照前版跑。
同站名額(VDF_MDL012 v0114 host_lanes · yahoo 2)管同時幾支引擎;本版管一支引擎裡幾份平行。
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
_STEM = "VDF_ENG064_HistoryBackfill"
TAG = f"{_STEM} v{Path(__file__).stem.rsplit('_v', 1)[-1]}"
SPEED_KEY = "e064"
PARAMS_GLOB = "VDF_Unified_Params_v*.json"
KNOBS = {"batch": "BATCH", "workers": "HIST_WORKERS", "sub": "HIST_SUB", "pause_s": "PAUSE_S"}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)              # v0113
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _body():
    """沿前版鏈找本體:四個速度名稱都在自己模組裡的那一支(v0112)。"""
    seen, m = set(), PRIOR
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        if all(k in vars(m) for k in KNOBS.values()):
            return m
        m = vars(m).get("PRIOR")
    raise RuntimeError("前版鏈找不到本體(BATCH · HIST_WORKERS · HIST_SUB · PAUSE_S)")


BODY = _body()
_ORIG = {v: getattr(BODY, v) for v in KNOBS.values()}


def load_speed(folder=VDF_DIR):
    """VDF 參數冊尾版 engine_speed.e064 → (dict | None, 冊名 | None, 理由)。值不合 = None(不猜)。"""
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
    ints = all(isinstance(sec.get(k), int) and sec.get(k) >= 1 for k in ("batch", "workers", "sub"))
    ps = sec.get("pause_s")
    if not (ints and isinstance(ps, (int, float)) and ps >= 0):
        return None, p.name, f"engine_speed.{SPEED_KEY} 值不合(batch / workers / sub 正整數 · pause_s ≥ 0):{sec}"
    return {"batch": sec["batch"], "workers": sec["workers"], "sub": sec["sub"], "pause_s": float(ps)}, p.name, "ok"


def fetches(args: list) -> bool:
    """會出網的動詞:run · --gap-mode fetch。只讀動詞不需要速度參數。"""
    if "--status" in args or "--rebuild-ckpt" in args:
        return False
    if "--gap-mode" in args:
        i = args.index("--gap-mode")
        return i + 1 < len(args) and args[i + 1] == "fetch"
    return bool(args) and args[0] == "run"


def apply(sp: dict) -> None:
    for k, v in KNOBS.items():
        setattr(BODY, v, sp[k])


def restore() -> None:
    for v, x in _ORIG.items():
        setattr(BODY, v, x)


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args:
        return selftest()
    if not fetches(args):
        return PRIOR.main()
    sp, book, why = load_speed()
    if sp is None:
        print(f"[歷史回補] FAIL · {why} → 一個請求都不發(fail closed;參數冊 engine_speed.{SPEED_KEY})", flush=True)
        return 3
    apply(sp)
    print(f"[歷史回補] 速度參數 {book} engine_speed.{SPEED_KEY}:每批 {sp['batch']} 檔 · 子批 {sp['sub']} · 平行 {sp['workers']} 工 · 每檔間隔 {sp['pause_s']}s", flush=True)
    try:
        return PRIOR.main()
    finally:
        restore()


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {str(note)[:240]}" if note and not cond else ""), flush=True)

    rc_prior = PRIOR.selftest()
    print(f"=== {TAG} · 薄尾自測(速度參數讀 VDF 參數冊 engine_speed;零網路)===", flush=True)
    chk("① 直接前版 v0113 自測照過", rc_prior == 0, f"rc {rc_prior}")
    chk("② 加速器真的載到(VIA_ACCEL is not None)· 網路工具橋在位", VIA_ACCEL is not None and VIA_NET_TOOL_PATH is not None)
    chk("③ 本體是 v0112(四個速度名稱都在)", Path(BODY.__file__).stem.endswith("_v0112"), Path(BODY.__file__).name)
    chk("④ 出網動詞判定:run / --gap-mode fetch 要冊;--status · --rebuild-ckpt · --gap-mode plan · 空不要",
        fetches(["run"]) and fetches(["--gap-mode", "fetch", "--start", "x"]) and not fetches(["--status"])
        and not fetches(["--rebuild-ckpt"]) and not fetches(["--gap-mode", "plan"]) and not fetches([]))
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        sp0, _, _ = load_speed(d)
        (d / "VDF_Unified_Params_v0001.json").write_text(json.dumps({"fetch": {}}), encoding="utf-8")
        sp1, _, why1 = load_speed(d)
        (d / "VDF_Unified_Params_v0002.json").write_text(json.dumps({"engine_speed": {SPEED_KEY: {"batch": 60, "workers": 6, "sub": 0, "pause_s": 0.3}}}), encoding="utf-8")
        sp2, _, _ = load_speed(d)
        (d / "VDF_Unified_Params_v0003.json").write_text(json.dumps({"engine_speed": {SPEED_KEY: {"batch": 60, "workers": 6, "sub": 10, "pause_s": 0.3}}}), encoding="utf-8")
        sp3, b3, _ = load_speed(d)
    chk("⑤ 讀冊:沒冊 / 沒段 / 值不合 = None(不猜);尾版有段 = 照冊值",
        sp0 is None and sp1 is None and "engine_speed" in why1 and sp2 is None
        and sp3 == {"batch": 60, "workers": 6, "sub": 10, "pause_s": 0.3} and b3.endswith("v0003.json"), (sp1, sp2, sp3))
    calls, seen = [], {}
    keep_ls, keep_main = globals()["load_speed"], PRIOR.main
    try:
        globals()["load_speed"] = lambda folder=VDF_DIR: (None, None, "測:冊缺")
        PRIOR.main = lambda: calls.append(1) or 0
        rc3 = main(["run"])
        rc_ro = main(["--status"])
        globals()["load_speed"] = lambda folder=VDF_DIR: ({"batch": 66, "workers": 5, "sub": 11, "pause_s": 0.2}, "測冊", "ok")
        PRIOR.main = lambda: seen.update({v: getattr(BODY, v) for v in KNOBS.values()}) or 0
        rc0 = main(["run"])
    finally:
        globals()["load_speed"], PRIOR.main = keep_ls, keep_main
    chk("⑥ 冊缺:run → rc 3、前版 main 沒叫(零請求);--status 照前版跑", rc3 == 3 and rc_ro == 0 and calls == [1], (rc3, rc_ro, calls))
    chk("⑦ 冊在:跑時本體四個值是冊值;跑完還原原件",
        rc0 == 0 and seen == {"BATCH": 66, "HIST_WORKERS": 5, "HIST_SUB": 11, "PAUSE_S": 0.2}
        and all(getattr(BODY, v) == x for v, x in _ORIG.items()), seen)
    sp, book, why = load_speed()
    chk("⑧ 倉內參數冊尾版有 engine_speed.e064 且值合;平行份數 = min(workers, batch / sub) > 本體原值 4",
        sp is not None and min(sp["workers"], -(-sp["batch"] // sp["sub"])) > 4, (book, why, sp))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑨ 前版 v0113 公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    src = Path(__file__).read_text(encoding="utf-8")
    body_src = src.split('"""', 2)[-1]
    chk("⑩ 檔面:第 3 行加速器標記 · glob 取前版 · 零 TA-Lib · 不設同意閘 · 速度值不寫死在本檔",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and "HERE.glob(_STEM" in src
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and not re.search(r"^(BATCH|PAUSE_S|HIST_WORKERS|HIST_SUB)\s*=", body_src, re.M) and "C:\\Users\\" + "tonyk" not in src)
    print(f"[selftest] {TAG} {sum(ok)}/{len(ok)} {'PASS' if all(ok) else 'FAIL'} · 直接前版 v0113 {'PASS' if rc_prior == 0 else 'rc ' + str(rc_prior)}", flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
