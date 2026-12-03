#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""via_bridge_sweeper v0108 — v0107 薄尾(v0103 … v0107 一字不動):清冊鎖 SHA 的原件,網路橋看治理它的 runner(同 HealthMatrix v0117 判法)

緣由(2026-12-03 handoff check,交接案 C-bridge-sweeper-v0107 紅 · 工作項 VCGC-REQ333 BLOCKED):v0107 ⑤ 真樹「網路 56/58」=
  supportive modules/VCGC_TokenSavingToolkit/v0311/VIA_PanoramaFusion_SuperEngine_v0311.py · v0312/VIA_PanoramaFusion_SuperEngine_v0312.py。
這兩支是外來發布包的原件,位元組由同夾 VIA_Release_Manifest_v####.json 鎖了 SHA-256(注橋 = 打破清冊);
它們不是只連本機(http_json 在 public_health_url 用 local_only=False),所以不能列豁免。
治理方式早已定案(VCGC-REQ315,commit e93155098):同夾 AccelRunner 尾版經語法樹導入鎖冊網路工具、執行時載到才交原件;
CGC_MDL274_HealthMatrix v0117 已照這個判法放行 —— 只有清掃器還不認 → 同一支檔兩把尺(v0107 修過加速器的同一類問題)。
本版:audit 算完後,對 net_miss 每一支再看一次,判法直接借 HealthMatrix 尾版的 locked_by / governing_runner(不另寫一套):
  ① 同夾清冊列了這個檔名,且 SHA-256 跟現在的檔一樣(原件沒被動過);
  ② 同夾 runner 尾版點名那本清冊、經它跑的就是這個檔、有標準 [VIA:NET-BRIDGE]、語法樹接得上,另開子行程載起來網路工具真的載到。
  兩條都過 → 移到 net_have(分母不變,不是豁免),另列 net_via_runner(檔 · runner · 清冊)。任一條不過 → 照 v0107 留在 net_miss。
  HealthMatrix 載不到 → 什麼都不放行(照 v0107 算,不假綠)。加速器判法不動。
掛在定義那一層(v0103 的模組層 audit)。裁定甲:本版自測驗本版與直接前版 v0107。不連網 · 自測不寫倉內任何檔 · 不碰 TA-Lib。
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

import hashlib
import importlib.util
import re
import sys
import tempfile
from pathlib import Path

VERSION = "v0108"
STEM = "via_bridge_sweeper"
HERE = Path(__file__).resolve().parent
VIA = HERE.parent.parent
HM_STEM = "CGC_MDL274_HealthMatrix"
PRIOR_SHA256 = "6ec44c12ea282b7e56aeba419f70a77b0acd725e55c4768c99f2d811581c48aa"   # v0107 發布時的位元組(main 1e7ad891e)


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V0103 = PRIOR.V0103                               # 模組層 audit 住在這一層
_AUDIT_V0107 = V0103.audit                        # v0107 的包裝(EXEMPT_ROSTER 另計數)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _load_hm(folder: Path = HERE):
    """HealthMatrix 尾版(同系統 VCGC 的模組;只借 locked_by / governing_runner)。載不到 = None(照 v0107 算,不放行)。"""
    hits = [p for p in folder.glob(HM_STEM + "_v*.py") if _vnum(p) >= 0]
    if not hits:
        return None
    p = max(hits, key=_vnum)
    try:
        s = importlib.util.spec_from_file_location(HM_STEM + "_for_" + Path(__file__).stem, p)
        m = importlib.util.module_from_spec(s)
        sys.modules[s.name] = m
        s.loader.exec_module(m)
        if callable(getattr(m, "locked_by", None)) and callable(getattr(m, "governing_runner", None)):
            return m
    except Exception:  # noqa: BLE001 — 載不到就不放行(照 v0107)
        return None
    return None


HM = _load_hm()


def runner_covered(path: Path, hm=None):
    """清冊鎖 SHA 的原件經同夾 runner 的網橋 → (runner, 清冊);否則 None。判法 = HealthMatrix 尾版。"""
    hm = HM if hm is None else hm
    if hm is None or not Path(path).is_file():
        return None
    mf = hm.locked_by(Path(path))
    if not mf:
        return None
    runner = hm.governing_runner(Path(path).parent, mf, Path(path).name)
    return (runner, mf) if runner else None


def audit(root=None) -> dict:
    a = _AUDIT_V0107(root) if root is not None else _AUDIT_V0107()
    base = Path(root) if root is not None else VIA
    via = []
    for rp in list(a.get("net_miss") or []):
        got = runner_covered(base / rp)
        if got:
            a["net_miss"].remove(rp)
            a["net_have"] += 1
            via.append({"file": rp, "runner": got[0], "manifest": got[1]})
    a["net_via_runner"] = via
    return a


V0103.audit = audit


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)) if note else ""), flush=True)

    print(f"=== {STEM} {VERSION} 薄尾自測(裁定甲:本版 + 直接前版 v0107)===", flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    tail, ruler = PRIOR._ruler()
    psrc = PRIOR_PATH.read_text(encoding="utf-8")
    chk("① 本版與前版 v0107 都有標準加速器橋塊(正尺 %s)" % tail.stem,
        ruler.ACCEL_START in src and ruler.ACCEL_END in src and ruler.ACCEL_START in psrc and ruler.ACCEL_END in psrc)
    have = hashlib.sha256(PRIOR_PATH.read_bytes()).hexdigest()
    chk("② 前版 v0107 一字不動(SHA = 發布時記的)", PRIOR_PATH.stem.endswith("v0107") and have == PRIOR_SHA256, have[:12])
    rows = {r["file"]: r["state"] for r in ruler.scan(HERE.relative_to(VIA).as_posix(), "accel")}
    me = Path(__file__).resolve().relative_to(VIA).as_posix()
    rel7 = PRIOR_PATH.relative_to(VIA).as_posix()
    chk("③ 正尺掃描:本版 = 已掛(HAS)· 前版 v0107 = 版史(不算缺)", rows.get(me) == "HAS" and rows.get(rel7) == "EXCLUDED", (rows.get(me), rows.get(rel7)))
    hm_ok = HM is not None
    with tempfile.TemporaryDirectory(prefix="sweeper108_") as td:
        home = Path(td) / "supportive modules"
        if hm_ok:
            eng = "# [VIA:ACCEL-BRIDGE:v0111]\nimport urllib.request\n\n\ndef go():\n    return urllib.request.urlopen('https://example.com/x')\n"
            good = ("# [VIA:ACCEL-BRIDGE:v0111]\n# ===== [VIA:NET-BRIDGE:v0100] =====\nimport importlib.util\nfrom pathlib import Path\n"
                    "ENGINE_GLOB = 'Vendor_Engine_v*.py'\nVIA_ACCEL = object()\nMANIFEST = 'VIA_Release_Manifest_v0100.json'\n"
                    "VIA_NET_TOOL_PATH = str(sorted((Path(__file__).resolve().parents[1] / 'network').glob('via_net_unified_v*.py'))[-1])\n\n\n"
                    "def _via_net():\n    s = importlib.util.spec_from_file_location('n', VIA_NET_TOOL_PATH)\n    m = importlib.util.module_from_spec(s)\n"
                    "    s.loader.exec_module(m)\n    return m\n\n\ndef load_net():\n    return _via_net()\n\n\n"
                    "def run(argv, engine=None):\n    load_net()\n    return 0\n")
            HM._pkg(home, "ok_pkg", eng, good)
            HM._pkg(home, "tampered", eng, good, tamper=True)
            HM._pkg(home, "no_bridge", eng, good.replace("[VIA:NET-BRIDGE:v0100]", "no bridge"))
            HM._pkg(home, "no_runner", eng, None)
            HM._pkg(home, "none_net", eng, good.replace("def load_net():\n    return _via_net()", "def load_net():\n    return None"))
            HM._pkg(home, "other_file", eng, good.replace("Vendor_Engine_v*.py", "Other_Engine_v*.py"))
            (home / "network").mkdir()
            (home / "network" / "via_net_unified_v9999.py").write_text("OK = True\n", encoding="utf-8")
            f = lambda d: runner_covered(home / d / "Vendor_Engine_v0100.py")   # noqa: E731
            got = {d: f(d) for d in ("ok_pkg", "tampered", "no_bridge", "no_runner", "none_net", "other_file")}
        else:
            got = {}
        chk("④ 清冊鎖 SHA + runner 有網橋且載得到 → 放行(寫 runner 與清冊);原件被改過 · runner 沒網橋 · 沒 runner · load_net 回 None · runner 跑別支 → 不放行",
            hm_ok and got.get("ok_pkg") == ("Vendor_AccelRunner_v0100.py", "VIA_Release_Manifest_v0100.json")
            and all(got.get(k) is None for k in ("tampered", "no_bridge", "no_runner", "none_net", "other_file")),
            {k: v for k, v in got.items()} if not hm_ok or got.get("ok_pkg") is None else "HealthMatrix 判法借用")
        chk("④b HealthMatrix 載不到 / 檔不在 → 不放行(照 v0107 算,不假綠)",
            runner_covered(home / "nope.py") is None and _load_hm(Path(td)) is None)
    a = V0103.audit()
    chk("⑤ 真樹活樹:加速缺 0 · 網路缺 0 · 分母不變(經 runner 的另列,不是豁免)",
        not a["accel_miss"] and not a["net_miss"] and a["net_have"] == a["net_need"] and len(a.get("net_via_runner") or []) >= 1,
        "加速 %d/%d · 網路 %d/%d · 經 runner %s · 加速缺 %s · 網路缺 %s" % (a["accel_have"], a["active"], a["net_have"], a["net_need"],
                                                     [r["file"].split("/")[-1] for r in a.get("net_via_runner") or []], a["accel_miss"][:3], a["net_miss"][:3]))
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
