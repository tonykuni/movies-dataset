#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL240_EnvManager v0102 — 薄尾:自測判讀只算尾版自己那一段;前版內嵌自測的舊釘死行交給尾版自己裁定。

2026-12-06 實錄(操作員「備份全部」→ VIA_DailyBackup v0106 full,容器):G2 doctor 紅在 envmgr ② 加速器載入。
SUP_MDL737_SuperAccelModule 尾版 v0111 自測先原樣內嵌跑 v0110 的自測(印出 v0110 那一行舊釘死
「[FAIL] network tool version is the locked one (1.65.2 on the 1.65.1 body)」),再用鎖冊重驗同一件事,
最後自己的 [計] 7/7 PASS、rc 0。v0100 的 parse_selftest 只要整段輸出有一行 [FAIL] 就判紅,
把尾版已經裁定過的前版行也算進去 → 假紅 → Fail-Closed 擋下整個備份。

本尾版只換判讀(其餘全照前版):
- 輸出以 [計] 行切段;最後一個 [計] 行是尾版自己的總計,它前面那一段才是尾版自己的檢查。
- rc 0、最後一段沒有 [FAIL]、最後的 [計] 行不含 FAIL(或寫 FAIL 0)= 綠;註記「前版內嵌 FAIL n 行由尾版裁定」。
- 其他情形(rc 非 0 · 沒有 [計] 行 · 尾版自己那段有 [FAIL] · 總計寫 FAIL)一律照 v0100 原判(紅 / NODATA)。
自測另一處:v0100 自測的假 PS 端寫死 celeritas_version "v1141",鎖冊換到別版後那一格永遠紅;
本版照前版自測原樣跑,只接受那一行,並用鎖冊的版號重做同一個總判。
零網路 · 不用 TA-Lib · 只查不裝。只收 VCGC 呼叫(VIA_FROM_VCGC=YES)的規矩照前版。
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

_STEM = "CGC_MDL240_EnvManager"

import contextlib
import importlib.util
import io
import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TALLY_RX = re.compile(r"\[計\]")
FAIL_RX = re.compile(r"\s*\[FAIL\]")
STALE_PRIOR_PREFIX = "總判:全綠 = GREEN(八支正主都有委派"


def _vnum(path) -> int:
    m = re.search(r"_v(\d+)$", Path(path).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
ENGINE_TAG = f"{_STEM} v{Path(__file__).stem.rsplit('_v', 1)[-1]}"


def __getattr__(name):
    return getattr(PRIOR, name)


def _chain(mod):
    """This tail's prior, its prior, … down to the body (each is a loaded module object)."""
    seen = []
    while mod is not None and mod not in seen:
        seen.append(mod)
        mod = mod.__dict__.get("PRIOR")
    return seen


_BODY = next(m for m in _chain(PRIOR) if "parse_selftest" in m.__dict__)
_PARSE0 = _BODY.parse_selftest


def parse_selftest(rc, out: str) -> tuple:
    """Like v0100, but only the tail's own block counts: lines after the second-to-last [計] line up to the last one."""
    lines = (out or "").splitlines()
    tallies = [i for i, x in enumerate(lines) if TALLY_RX.search(x)]
    if rc == 0 and tallies:
        last = tallies[-1]
        start = tallies[-2] + 1 if len(tallies) > 1 else 0
        own_fails = [x for x in lines[start:last] if FAIL_RX.match(x)]
        total = lines[last]
        total_ok = "FAIL" not in total or re.search(r"FAIL\s*0\b", total)
        if not total_ok:
            return "RED", ("總計寫 FAIL:" + total.strip())[:160]
        if not own_fails:
            nested = [x for x in lines[:start] if FAIL_RX.match(x)]
            note = total.strip()[:120]
            if nested:
                note = (note + f" · 前版內嵌 FAIL {len(nested)} 行由尾版裁定")[:160]
            return "GREEN", note
    return _PARSE0(rc, out)


for _m in _chain(PRIOR):                    # 本體 check() 以模組全域名呼叫 parse_selftest → 走本版
    if "parse_selftest" in _m.__dict__:
        _m.parse_selftest = parse_selftest


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a:
        return selftest()
    return PRIOR.main(argv)


def _lock_accel_version() -> str:
    for d in [HERE] + list(HERE.parents):
        p = d / "VIA_ToolVersion_Lock_v0100.json"
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))["accelerator"]["version"]
        p = d / "supportive modules" / "registry" / "VIA_ToolVersion_Lock_v0100.json"
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))["accelerator"]["version"]
    return ""


def _overall_with(celeritas_version: str) -> str:
    """v0100 自測的「總判全綠」那一格,只把假 PS 端的版號換成給定值,其餘假資料一字不改。"""
    out233 = ('{"tools":[{"family":"accelerator","pinned":"v1141","sha_ok":true,"waiting":[]},'
              '{"family":"network","pinned":"v1652","sha_ok":true,"waiting":["x"]}],"next":"none"}')

    def fake(argv, timeout=0):
        name = Path(str(argv[0])).name
        if name.startswith("CGC_MDL233"):
            return {"rc": 0, "out": out233, "secs": 0.1}
        if name.startswith("CGC_MDL137"):
            return {"rc": 0, "out": json.dumps({"families": {"vdf": {"verdict": "GREEN", "python": {"state": "OK"}}}}), "secs": 0.1}
        if name.startswith("CGC_MDL135"):
            return {"rc": 0, "out": "[工具冊] {'OK': 8}", "secs": 0.1}
        if name.startswith("CGC_MDL230"):
            return {"rc": 0, "out": "總判 GREEN", "secs": 0.1}
        return {"rc": 0, "out": "  [OK] x\n  [計] 3/3", "secs": 0.1}

    with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(io.StringIO()):
        clean = Path(td) / "chain.json"
        clean.write_text(json.dumps({"stages": [{"name": "x", "detail": "[計] 3/3"}]}), encoding="utf-8")
        rep = _BODY.check(runner=fake, which=lambda e: "/bin/" + e,
                          ps_side={"ps_version": "7.4", "celeritas_version": celeritas_version, "celeritas_applied": True,
                                   "invoke_viapython": True, "celeritas_scoped": True}, chains=(("VRN", clean),))
    return rep.get("verdict")


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        prior_rc = PRIOR.selftest()
    prior_out = buf.getvalue()
    print(prior_out.rstrip())
    print(f"=== {ENGINE_TAG} · 薄尾自測(自測判讀只算尾版自己那一段)===")
    nested = ("  [OK] a\n  [FAIL] network tool version is the locked one (1.65.2 on the 1.65.1 body)\n"
              "  [計] SUP_MDL737_SuperAccelModule_v0110 6/7 FAIL\n  [OK] b\n  [計] SUP_MDL737_SuperAccelModule_v0111 7/7 PASS")
    st, note = parse_selftest(0, nested)
    chk("① 前版內嵌 FAIL、尾版自己那段全過、總計 PASS、rc 0 = 綠(2026-12-06 假紅實錄)", st == "GREEN" and "前版內嵌 FAIL 1" in note, note)
    chk("② 尾版自己那段有 [FAIL] = 紅(rc 0 也紅)",
        parse_selftest(0, "  [計] prior 1/1 PASS\n  [FAIL] own\n  [計] tail 1/2")[0] == "RED")
    chk("③ 總計寫 FAIL = 紅;寫 FAIL 0 = 綠", parse_selftest(0, "  [OK] x\n  [計] tail 6/7 FAIL")[0] == "RED"
        and parse_selftest(0, "  [OK] x\n  [計] 13 檢 OK 13 · FAIL 0")[0] == "GREEN")
    chk("④ rc 非 0 / 沒有 [計] 行 = 照 v0100 原判", parse_selftest(1, "  [OK] x\n  [計] 1/1")[0] == "RED"
        and parse_selftest(0, "  [OK] x\n  [FAIL] y\n")[0] == "RED"
        and parse_selftest(1, "缺件 paddleocr(ModuleNotFoundError)")[0] == "NODATA")
    chk("⑤ 本體 check() 走本版判讀(換到定義 parse_selftest 的本體模組)", _BODY.parse_selftest is parse_selftest
        and all(m.parse_selftest is parse_selftest for m in _chain(PRIOR) if "parse_selftest" in m.__dict__))
    pf = [x.strip() for x in prior_out.splitlines() if FAIL_RX.match(x)]
    stale_only = prior_rc == 0 or (len(pf) == 1 and pf[0].startswith("[FAIL] " + STALE_PRIOR_PREFIX))
    chk("⑥ 前版自測全過,或只差 v0100 寫死的 celeritas v1141 那一格", stale_only, f"prior rc {prior_rc} · FAIL {len(pf)}")
    lv = _lock_accel_version()
    chk("⑦ 同一個總判改用鎖冊版號 = GREEN(鎖冊讀得到)", bool(lv) and _overall_with(lv) == "GREEN", lv or "鎖冊沒讀到")
    chk("⑧ 版號不一仍紅(PS 端版號 ≠ 鎖冊)", _overall_with("v0000") == "RED")
    chk("⑨ 加速器執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑩ 第 3 行加速器橋標記 · 不碰 TA-Lib · 不寫工具檔名", src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M) and ("VeritasCeleritas" + "_v1") not in src)
    good = all(ok)
    print(f"  [計] {ENGINE_TAG} 薄尾 {sum(ok)}/{len(ok)} · 前版 {'PASS' if prior_rc == 0 else 'stale-only'} · 合計 {'PASS' if good else 'FAIL'}")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
