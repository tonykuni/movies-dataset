#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""via_bridge_sweeper v0107 — v0106 薄尾(v0103 … v0106 一字不動):Celeritas 名冊豁免的檔算 EXEMPT_ROSTER(不注橋 · 照計數)

緣由(2026-12-03 handoff check,交接案 C-bridge-sweeper-v0106 紅):v0106 ⑤ 真樹「加速缺 3」=
  supportive modules/VCGC_TokenSavingToolkit/v0311/test_panorama_fusion_v0311.py · test_guarded_v0311.py · test_v0311_workflow.py。
這幾支是發布包一檔一 SHA 釘住的測試(VCGC-REQ298),已列在加速器名冊 CGC_MDL156_VIAAcceleratorControl 尾版的 _ACCEL_EXEMPT,
Celeritas 產出契約閘(CGC_MDL183)也照這本名冊豁免;清掃器卻不讀名冊 → 同一支檔兩把尺,而且 --apply 會把橋注進發布包、打破清冊 SHA。
本版:只收名冊 _ACCEL_EXEMPT 裡「單一檔」的鍵(以 .py 結尾,名冊理由本身寫「只此一支,不放寬成夾」),路徑全等 → EXEMPT_ROSTER;
  名冊裡的夾 / 字樣前綴(docs/handoff/ai/ · /tests/ · functional modules/VQG/ …)是 MDL156 注橋器自己的範圍,本版不收
  (全收會讓覆蓋分母少 233 支 = 縮範圍)。名冊用 AST 讀字面值,不執行名冊模組;讀不到名冊 = 空(照舊算活檔,不假裝豁免)。其餘照 v0106(intake · 凍結 · 四類收容夾 · 活檔)。
  audit 的計數表沒有 EXEMPT_ROSTER 這一格 → 同 v0104 的作法走 SKIP 路徑、另計數。
  掛在定義那一層(v0103 的模組層 classify / audit)。裁定甲:本版自測驗本版與直接前版 v0106。
不連網 · 自測不寫任何檔 · 不碰 TA-Lib。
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

import ast
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

VERSION = "v0107"
STEM = "via_bridge_sweeper"
HERE = Path(__file__).resolve().parent
VIA = HERE.parent.parent
ROSTER_STEM = "CGC_MDL156_VIAAcceleratorControl"
ROSTER_NAME = "_ACCEL_EXEMPT"
CASE_RECEIPT = VIA / "docs" / "handoff" / "evidence" / "C-bridge-sweeper-v0106.json"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V0103 = PRIOR.V0103                               # 模組層 classify / audit 住在這一層
_CLASSIFY_V0106 = PRIOR.classify
_AUDIT_V0104 = V0103.audit                        # v0104 的包裝(EXEMPT_FROZEN → SKIP 另計數)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def roster_path(folder: Path = HERE):
    hits = [p for p in folder.glob(ROSTER_STEM + "_v*.py") if _vnum(p) >= 0]
    return max(hits, key=_vnum) if hits else None


def roster_keys(path=None) -> tuple:
    """名冊 _ACCEL_EXEMPT 裡單一檔的鍵(.py 結尾;模組頂層每一個字面值指派都收;AST 讀,不執行)。讀不到 = ()。"""
    p = path or roster_path()
    if p is None or not Path(p).is_file():
        return ()
    try:
        tree = ast.parse(Path(p).read_text(encoding="utf-8", errors="ignore"))
    except (OSError, SyntaxError, ValueError):
        return ()
    keys = []
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == ROSTER_NAME for t in n.targets):
            try:
                keys += [str(k).strip("/") for k, _w in ast.literal_eval(n.value) if str(k).endswith(".py")]
            except (ValueError, TypeError):
                continue
    return tuple(dict.fromkeys(keys))


ROSTER = roster_keys()


def classify(rp: str) -> str:
    c = _CLASSIFY_V0106(rp)
    if c == "ACTIVE":
        if str(rp).replace("\\", "/").strip("/") in ROSTER:
            return "EXEMPT_ROSTER"
    return c


def audit(root=None) -> dict:
    _orig = V0103.classify
    seen = {"n": 0}

    def _cls(rp):
        c = _orig(rp)
        if c == "EXEMPT_ROSTER":
            seen["n"] += 1
            return "SKIP"                         # v0103 計數表沒有這一格 → 走 SKIP,另計數(同 v0104 EXEMPT_FROZEN)
        return c
    V0103.classify = _cls
    try:
        a = _AUDIT_V0104(root) if root is not None else _AUDIT_V0104()
    finally:
        V0103.classify = _orig
    a.setdefault("exempt", {})["EXEMPT_ROSTER"] = seen["n"]
    return a


V0103.classify = classify
PRIOR.V0104.classify = classify
V0103.audit = audit


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)) if note else ""), flush=True)

    print(f"=== {STEM} {VERSION} 薄尾自測(裁定甲:本版 + 直接前版 v0106)===", flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    tail, ruler = PRIOR._ruler()
    psrc = PRIOR_PATH.read_text(encoding="utf-8")
    chk("① 本版與前版 v0106 都有標準加速器橋塊(正尺 %s)" % tail.stem,
        ruler.ACCEL_START in src and ruler.ACCEL_END in src and ruler.ACCEL_START in psrc and ruler.ACCEL_END in psrc)
    rel6 = PRIOR_PATH.relative_to(VIA).as_posix()
    try:
        want = str((json.loads(CASE_RECEIPT.read_text(encoding="utf-8")).get("dependencies") or {}).get(rel6) or "")
    except (OSError, ValueError):
        want = ""
    have = hashlib.sha256(PRIOR_PATH.read_bytes()).hexdigest()
    chk("② 前版 v0106 一字不動(SHA = 交接收據 C-bridge-sweeper-v0106 記的)", bool(want) and have == want, have[:12])
    rows = {r["file"]: r["state"] for r in ruler.scan(HERE.relative_to(VIA).as_posix(), "accel")}
    me = Path(__file__).resolve().relative_to(VIA).as_posix()
    chk("③ 正尺掃描:本版 = 已掛(HAS)· 前版 v0106 = 版史(不算缺)", rows.get(me) == "HAS" and rows.get(rel6) == "EXCLUDED", (rows.get(me), rows.get(rel6)))
    hit = "supportive modules/VCGC_TokenSavingToolkit/v0311/test_guarded_v0311.py"
    cases = {hit: "EXEMPT_ROSTER",
             "supportive modules/VCGC_TokenSavingToolkit/v0311/VIA_Other_v0311.py": "ACTIVE",
             "supportive modules/VCGC_TokenSavingToolkit/v0399/test_guarded_v0311.py": "ACTIVE",
             "x/supportive modules/VCGC_TokenSavingToolkit/v0311/test_guarded_v0311.py.bak.py": "ACTIVE",
             "functional modules/VAP/intake/VAP_Core_SSOT_Bootstrap_v1/check_vap_core.py": "EXEMPT_INTAKE",
             "functional modules/VDF/engine/VDF_ENG054_TWDailyBackfill_v0110.py": "ACTIVE"}
    got = {k: classify(k) for k in cases}
    chk("④ 名冊單檔鍵全等 → EXEMPT_ROSTER;同夾其他檔 · 別夾同名檔 · 前後多字的路徑照算活檔(只此一支,不放寬成夾);intake 照 v0106", hit in ROSTER and got == cases,
        {k.split("/")[-1]: v for k, v in got.items() if v != cases[k]} or "名冊鍵 %d" % len(ROSTER))
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        fake = Path(td) / (ROSTER_STEM + "_v0999.py")
        fake.write_text(ROSTER_NAME + " = (('a/b.py', 'w'), ('docs/handoff/ai/', 'w'), ('/tests/', 'w'))\n" + ROSTER_NAME + " = tuple(x for x in ())\nX = 1\n", encoding="utf-8")
        bad = Path(td) / "broken.py"
        bad.write_text("def (:\n", encoding="utf-8")
        chk("④b 名冊 AST 讀:只收字面值的單檔鍵(夾 / 字樣前綴不收)· 非字面值略過 · 壞檔 / 不在 = 空(不假裝豁免)",
            roster_keys(fake) == ("a/b.py",) and roster_keys(bad) == () and roster_keys(Path(td) / "nope.py") == () and roster_path(Path(td)) == fake)
    a = V0103.audit()
    chk("⑤ 真樹活樹:加速缺 0 · 網路缺 0(名冊單檔豁免另列計數;網路判法不變)", not a["accel_miss"] and not a["net_miss"] and 1 <= a["exempt"].get("EXEMPT_ROSTER", 0) <= len(ROSTER),
        "加速 %d/%d · 網路 %d/%d · 豁免 %s · 加速缺 %s · 網路缺 %s" % (a["accel_have"], a["active"], a["net_have"], a["net_need"], a["exempt"], a["accel_miss"][:3], a["net_miss"][:3]))
    chk("⑥ 加速器橋執行時載到 · 不碰 TA-Lib", VIA_ACCEL is not None and not re.search(r"^\s*(import|from)\s+talib", src, re.M))
    n = sum(ok)
    print("[%s] %s %s selftest · 本版 %d/%d" % ("PASS" if n == len(ok) else "FAIL", STEM, VERSION, n, len(ok)), flush=True)
    return 0 if n == len(ok) else 1


def main() -> int:
    if "--selftest" in sys.argv[1:]:
        return selftest()
    return PRIOR.main()


if __name__ == "__main__":
    sys.exit(main())
