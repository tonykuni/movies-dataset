#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""CGC_MDL149_VeritasCentralGovernanceConsole v0205 — 薄尾(v0204 一字不動):VCGC 讀 VRN 邏輯庫 / 因子庫改讀 VRN 自報收據

實錄(2026-12-02,主控台 status;操作員貼回的審查頁 A1):
  邏輯庫 BROKEN AttributeError:module 'vrn_manager_prior_for_v0270' has no attribute 'read'
  因子庫 BROKEN(同一個錯)。根因不在 VCGC:VRN_SystemManager v0267–v0269 重起本體(PRIOR = None、沒有 __getattr__),
  v0262 以前的 read() 從 v0267 起不在 VRN 的公開名稱裡;v0142 起 VCGC 的 logic() / factors() 一律呼叫 VRN 尾版 .read(),
  所以拿到 AttributeError,印成 VCGC 自己的紅。CLAUDE.md:互相只讀監控 = 看對方自報的燈與收據,不呼叫、不代修。
本版(只換 v0142 那一層的 _via_vrnsys;logic() / factors() / status / onepage / page 的形狀照舊):
  ① VRN 尾版仍有可呼叫的 read() → 照 v0142 原路(一字不動)。
  ② 沒有 → 讀 VRN 自報收據:邏輯庫 = <VIA_LOGIC_DIR 或 VIA_Reports/vrn/extraction_logic>/LOGIC_latest.json(VRN_ENG082 寫的摘要;件數 · 判準 ·
     壞後端數),收據不在 = NODATA;因子庫 VRN 沒有自報收據 = NODATA。兩者都在 why 寫明「VRN_SystemManager 尾版沒有 read()
     (v0267 起沒轉接),交 VRN」—— 是 VRN 的待辦,VCGC 不改 VRN 的檔、不 import VRN 的引擎。
零網路 · 零 TA-Lib · 不設同意閘。
用法照舊:VIA_FROM_VCGC=YES python CGC_MDL149_VeritasCentralGovernanceConsole_v0205.py <動詞…> · --selftest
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
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL149_VeritasCentralGovernanceConsole"
VERSION = "v0205"
TAG = STEM + " " + VERSION
VIA = HERE.parent.parent
LOGIC_RECEIPT = Path("VIA_Reports") / "vrn" / "extraction_logic" / "LOGIC_latest.json"
LOGIC_NAME = "LOGIC_latest.json"
VRN_NOTE = "VRN_SystemManager 尾版沒有 read()(v0267 起沒轉接);改讀 VRN 自報收據 · 交 VRN"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)              # v0204
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


OWNER = PRIOR.logic.__globals__                   # logic() / factors() 所在那一層(v0142)的全域
_PREV_VIA_VRNSYS = OWNER["_via_vrnsys"]


def _has_read(m) -> bool:
    try:
        return callable(getattr(m, "read"))
    except Exception:  # noqa: BLE001 — VRN 尾版的 __getattr__ 鏈斷在哪一層都算「沒有」
        return False


def logic_receipt(via=None) -> Path:
    """收據位置照產生端 VRN_ENG082 logic_dir():VIA_LOGIC_DIR 有值就用它,否則 <VIA>/VIA_Reports/vrn/extraction_logic。
    只讀環境變數與路徑,不 import VRN。via 明給(自測暫存樹)時一律用 via 底下的預設位置。"""
    if via is None:
        env = os.environ.get("VIA_LOGIC_DIR", "").strip()
        return Path(env) / LOGIC_NAME if env else VIA / LOGIC_RECEIPT
    return Path(via) / LOGIC_RECEIPT


def from_receipt(domain: str, via=None, note: str = VRN_NOTE) -> dict:
    """VRN 自報收據 → v0142 logic() / factors() 的回傳形狀。只讀檔,不 import VRN。"""
    if domain == "logic":
        p = logic_receipt(via)
        if not p.is_file():
            return {"state": "NODATA", "why": "VRN 自報收據不在(%s)· %s" % (p.as_posix(), note), "via": "receipt"}
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            return {"state": "RED", "why": "VRN 自報收據讀不了(%s)· %s" % (type(e).__name__, note), "via": "receipt"}
        files = d.get("files") or {}
        backends = d.get("backends") or {}
        verdicts = {}                                 # 同 v0100 讀法:逐件 files[*].verdict 計數(VRN_ENG082 record() 的形狀)
        for r in files.values():
            v = r.get("verdict") if isinstance(r, dict) else None
            verdicts[v] = verdicts.get(v, 0) + 1
        broken = sorted(n for n, b in backends.items() if isinstance(b, dict) and b.get("state") == "BROKEN")
        return {"state": "GREEN" if not broken else "YELLOW", "files": len(files), "verdicts": verdicts, "broken": broken,
                "backends": {k: (v.get("state") if isinstance(v, dict) else v) for k, v in backends.items()},
                "why": note, "via": "receipt " + p.as_posix()}
    return {"state": "NODATA", "why": "VRN 沒有自報的%s收據 · %s" % ("因子庫" if domain == "factor" else domain, note), "via": "receipt"}


def via_vrnsys(domain: str) -> dict:
    m = OWNER["_vrnsys"]()
    if m is not None and _has_read(m):
        return _PREV_VIA_VRNSYS(domain)
    if m is None:
        return _PREV_VIA_VRNSYS(domain)              # VRN 管理器根本不在:照 v0142 的 ABSENT
    return from_receipt(domain)


OWNER["_via_vrnsys"] = via_vrnsys


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--selftest"]:
        return selftest()
    return PRIOR.main(a)


def selftest() -> int:
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存收據;不讀本機狀態)===" % TAG, flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    body = src.split("def selftest", 1)[0]
    chk("① 加速器橋在第 3 行且執行時載到 · 零 TA-Lib · 不設同意閘 · 不 import VRN / VDF",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and VIA_ACCEL is not None
        and not re.search(r"^\s*(import|from)\s+talib", body, re.M)
        and not re.search(r"os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", body)
        and not re.search(r"^\s*(import|from)\s+(VDF|VRN|VQG|VAP)", body, re.M))
    chk("② 只換 v0142 那一層的 _via_vrnsys;logic / factors 還是原本那兩支(形狀不變)",
        OWNER["_via_vrnsys"] is via_vrnsys and PRIOR.logic.__globals__ is OWNER and PRIOR.factors.__globals__ is OWNER)
    with tempfile.TemporaryDirectory(prefix="con205_") as td:
        via = Path(td)
        r0 = from_receipt("logic", via)
        (via / LOGIC_RECEIPT).parent.mkdir(parents=True)
        (via / LOGIC_RECEIPT).write_text(json.dumps({        # VRN_ENG082 record() / mark_backend() 寫出的形狀
            "files": {"s1": {"verdict": "SUCCESS"}, "s2": {"verdict": "SUCCESS"}, "s3": {"verdict": "REVIEW"}},
            "backends": {"pdfplumber": {"state": "OK"}, "fitz": {"state": "BROKEN"}},
            "stats": {"SUCCESS": 2, "REVIEW": 1}}), encoding="utf-8")
        r1 = from_receipt("logic", via)
        (via / LOGIC_RECEIPT).write_text("{壞", encoding="utf-8")
        r2 = from_receipt("logic", via)
    chk("③ 收據不在 = NODATA(寫明收據路徑與 VRN 待辦)· 收據在 = 件 3 · 判準由 files[*].verdict 計 · 壞後端 [fitz] → 黃 · 收據壞 = 紅",
        r0["state"] == "NODATA" and "LOGIC_latest.json" in r0["why"] and "交 VRN" in r0["why"]
        and (r1["state"], r1["files"], r1["broken"], r1["verdicts"]) == ("YELLOW", 3, ["fitz"], {"SUCCESS": 2, "REVIEW": 1})
        and r2["state"] == "RED", (r0, r1, r2))
    chk("④ 因子庫沒有自報收據 = NODATA(不冒充綠、不印成 VCGC 的 BROKEN)", from_receipt("factor")["state"] == "NODATA")
    with tempfile.TemporaryDirectory(prefix="con205_env_") as td:
        saved_env = os.environ.get("VIA_LOGIC_DIR")
        os.environ["VIA_LOGIC_DIR"] = td
        try:
            (Path(td) / LOGIC_NAME).write_text(json.dumps({"files": {"x": {"verdict": "SUCCESS"}}, "backends": {}, "stats": {"SUCCESS": 1}}), encoding="utf-8")
            r3 = from_receipt("logic")
        finally:
            if saved_env is None:
                os.environ.pop("VIA_LOGIC_DIR", None)
            else:
                os.environ["VIA_LOGIC_DIR"] = saved_env
    chk("④b 收據位置照產生端:VIA_LOGIC_DIR 有值就讀那裡(同 VRN_ENG082 logic_dir())",
        (r3["state"], r3["files"], r3["verdicts"]) == ("GREEN", 1, {"SUCCESS": 1}) and td in r3["via"], r3)

    class _NoRead:
        def __getattr__(self, n):
            raise AttributeError("module 'vrn_manager_prior_for_v0270' has no attribute %r" % n)

    class _HasRead:
        @staticmethod
        def read(domain):
            return {"state": "GREEN", "via": "fake", "domain": domain}
    saved = OWNER["_vrnsys"]
    try:
        OWNER["_vrnsys"] = lambda: _NoRead()
        a = PRIOR.logic()
        OWNER["_vrnsys"] = lambda: _HasRead()
        b = PRIOR.factors()
    finally:
        OWNER["_vrnsys"] = saved
    chk("⑤ VRN 尾版沒有 read() → 改讀收據(不是 BROKEN);有 read() → 照 v0142 原路呼叫",
        not str(a.get("state", "")).startswith("BROKEN") and a.get("via", "").startswith("receipt") and b == {"state": "GREEN", "via": "fake", "domain": "factor"},
        (a, b))
    real_l, real_f = PRIOR.logic(), PRIOR.factors()
    chk("⑥ 真倉:邏輯庫 / 因子庫都不再是 BROKEN(VRN 尾版沒有 read() 時走收據)",
        not str(real_l.get("state", "")).startswith("BROKEN") and not str(real_f.get("state", "")).startswith("BROKEN"), (real_l, real_f))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑦ 前版 v0204 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=1800, cwd=str(HERE))
    chk("⑧ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-300:])
    n = sum(ok)
    print("[計] %s 自測 %d/%d · %s" % (TAG, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
