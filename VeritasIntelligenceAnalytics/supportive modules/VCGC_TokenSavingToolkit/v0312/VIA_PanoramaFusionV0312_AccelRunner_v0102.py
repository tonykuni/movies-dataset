#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VIA_PanoramaFusionV0312_AccelRunner v0102 — 前版 v0101(先載加速器 · 頁面換鎖定視覺 · 再交原件 main) 的薄尾:另經語法樹導入鎖冊上的網路工具,執行時真的載到再交原件

為什麼(操作員 2026-12-01「用VCGC工具主動去推送解決問題加快完成三系統成功啟動」· 容器三系統啟動實錄):
  VCGC 健康矩陣(CGC_MDL274_HealthMatrix)把本夾原件 VIA_PanoramaFusion_SuperEngine_v0312.py 判紅「出網無網橋」——
  原件真的會連外(urllib.request 讀 GitHub 上的工具清單;本機 http.server 桌面頁),但它的位元組由 VIA_Release_Manifest_v0312.json
  鎖了 SHA-256,不能插橋。CLAUDE.md:「有對外擷取的引擎,另經語法樹導入鎖冊上的網路工具」「覆蓋率以生效計:標記在 + 執行時載得到」。
本版(前版與原件一位元都不動):
  · 頂上加標準網路工具橋([VIA:NET-BRIDGE:v0100] → supportive modules/network 的 via_net_unified 尾版;惰性載入 = import 時零網路)。
  · run / main 交原件之前先 load_net():網路工具真的載進這個行程(VIA_NET 不是 None)才往下;載不到照實在 stderr 印 NET_TOOL=ABSENT,
    原件照跑(系統獨立:不因工具缺席擋住原件)。
  · 本檔治理的清冊 = MANIFEST(VIA_Release_Manifest_v0312.json);清冊上的檔都經本 runner 進場。
  · 不代設同意閘(VIA_NET_CONSENT / VIA_SCRAPE_CONSENT 由操作員開);零 TA-Lib;不 import VDF / VRN。
  python VIA_PanoramaFusionV0312_AccelRunner_v0102.py <原件的參數…>
  python VIA_PanoramaFusionV0312_AccelRunner_v0102.py --runner-selftest      # 本檔自測(零網路 · 只寫暫存夾 · 不開瀏覽器)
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


import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAMILY = "VIA_PanoramaFusionV0312_AccelRunner"
VERSION = "v0102"
MANIFEST = HERE / "VIA_Release_Manifest_v0312.json"            # 本 runner 治理的清冊(清冊上的檔都經本 runner 進場)
ENGINE_GLOB = "VIA_PanoramaFusion_SuperEngine_v*.py"


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(Path(__file__))), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + VERSION, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


VIA_NET = None


def load_net():
    """鎖冊網路工具真的載進本行程;載不到 → None,stderr 照實印一行(原件照跑)。"""
    global VIA_NET
    if VIA_NET is None:
        VIA_NET = _via_net()
        if VIA_NET is None:
            print("[%s %s] NET_TOOL=ABSENT · 網路工具載不到(supportive modules/network/via_net_unified_v*.py)" % (FAMILY, VERSION), file=sys.stderr)
    return VIA_NET


def run(argv, engine=None) -> int:
    load_net()
    return PRIOR.run(argv, engine)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--runner-selftest"]:
        return runner_selftest()
    return run(a)


def _sha_lf(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def _manifest_sha(name: str) -> str:
    try:
        d = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return "讀不到清冊:%s" % type(exc).__name__
    for f in d.get("files") or []:
        if isinstance(f, dict) and f.get("name") == name:
            return str(f.get("sha256") or "")
    return ""


def runner_selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s %s 自測(零網路)===" % (FAMILY, VERSION), flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    net = load_net()
    chk("① 加速器 · 網路工具橋在且執行時載到(VIA_ACCEL / VIA_NET 都不是 None)· 零 TA-Lib · 不設同意閘 · 不含本機路徑",
        VIA_ACCEL is not None and VIA_NET_TOOL_PATH is not None and net is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE")
        and "[VIA:NET-BRIDGE:v0100]" in src and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M) and "C:\\Users\\" + "tonyk" not in src,
        (VIA_ACCEL is not None, VIA_NET_TOOL_PATH, net is not None))
    eng = sorted(HERE.glob(ENGINE_GLOB), key=_vnum)
    chk("② 原件一位元都沒動:SHA-256(LF)= 清冊 %s 記的值" % MANIFEST.name, bool(eng) and _manifest_sha(eng[-1].name) == _sha_lf(eng[-1]),
        (eng[-1].name if eng else "沒有原件"))
    seen = []
    real = PRIOR.run
    PRIOR.run = lambda argv, engine=None: seen.append((list(argv), VIA_NET is not None)) or 0
    try:
        rc = run(["--probe"])
    finally:
        PRIOR.run = real
    chk("③ run 先載網路工具再交前版(參數原樣、rc 原樣)", rc == 0 and seen == [(["--probe"], True)] and PRIOR.run is real, seen)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("④ 前版 %s 的公開名稱從本版都拿得到(TAILAPI)" % PRIOR_PATH.name, bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    pr = subprocess.run([sys.executable, str(PRIOR_PATH), "--runner-selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=900)
    chk("⑤ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, pr.returncode == 0, pr.stdout[-300:] + pr.stderr[-200:])
    good = all(ok)
    print("[計] %s %s 自測 %d/%d %s" % (FAMILY, VERSION, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
