#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""CGC_MDL280_VCGCAgentOSHub v0102 — v0101 薄尾(v0100 / v0101 一字不動):VRN 圖的來源夾跟著 VRN 管理器走。

實錄(2026-11-30 收尾):v0100 GRAPHIFY_SYSTEMS 把 VRN 釘在 functional modules/VRN2;本倉沒有這個夾
(VRN_SystemManager 94 版全在 functional modules/VRN)→ via-graph build --sys VRN 回「來源夾不在」= RED,
每日備份 G1 跟著紅。圖不是壞的,是路徑過期。
本版:VRN 的來源夾 = 下列第一個存在的夾:functional modules/VRN2(主機若另有 VRN2 夾照用)→ functional modules/VRN
(VRN 管理器所在)。都不在才照 v0100 回 RED(「來源夾不在」)。其餘系統的夾、排除規則、動詞全部照 v0100。
因為 CommandHub(v0117 起)讀的是 MDL280 尾版的 GRAPHIFY_SYSTEMS,本版在載入時就換好 v0100 的表,建圖的人與看表的人看到同一份。
邊界同 v0100:零網路 · 不用 TA-Lib · 不寫同意閘 · Agent OS 一律子行程 · 不改 VRN 的任何檔(只讀它在哪)。
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(graceful;執行時載得到才算) =====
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
import importlib.util
import re
import subprocess
import sys
import tempfile
from pathlib import Path

VERSION = "v0102"
_STEM = "CGC_MDL280_VCGCAgentOSHub"
TAG = _STEM + " " + VERSION
HERE = Path(__file__).resolve().parent
VRN_CANDIDATES = ("functional modules/VRN2", "functional modules/VRN")   # 主機另有 VRN2 夾優先;本倉 VRN 管理器在 VRN


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0101
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V100 = PRIOR.PRIOR                                            # v0100:GRAPHIFY_SYSTEMS · graphify_run · main 住這


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def vrn_root(via: Path = None) -> str:
    """VRN 圖的來源夾(相對 VIA 根):第一個存在的候選;都不在回第一個(讓 v0100 照實回 RED)。"""
    base = Path(via) if via else V100.VIA
    for rel in VRN_CANDIDATES:
        if (base / rel).is_dir():
            return rel
    return VRN_CANDIDATES[0]


def graphify_systems(via: Path = None) -> dict:
    g = dict(V100.GRAPHIFY_SYSTEMS)
    g["VRN"] = vrn_root(via)
    return g


GRAPHIFY_SYSTEMS = graphify_systems()                          # CommandHub v0117+ 讀尾版的這個名字
GRAPHIFY_EXCLUDES = list(V100.GRAPHIFY_EXCLUDES)


def _install() -> None:
    V100.GRAPHIFY_SYSTEMS = GRAPHIFY_SYSTEMS                   # v0100 graphify_run / main 查的是自己模組的全域
    PRIOR.TAG = TAG


_install()


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測 ===" % TAG, flush=True)
    cp = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=900)
    chk("① 前版 v0101 自測全過", cp.returncode == 0, (cp.stdout or cp.stderr)[-200:])
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        a = vrn_root(t)                                        # 兩個都不在
        (t / "functional modules" / "VRN").mkdir(parents=True)
        b = vrn_root(t)                                        # 只有 VRN
        (t / "functional modules" / "VRN2").mkdir(parents=True)
        c = vrn_root(t)                                        # 兩個都在 → VRN2 優先
    chk("② 來源夾挑選:都不在 → VRN2(v0100 照實回 RED)· 只有 VRN → VRN · 兩個都在 → VRN2",
        (a, b, c) == ("functional modules/VRN2", "functional modules/VRN", "functional modules/VRN2"), (a, b, c))
    want = vrn_root()
    chk("③ 載入即換好 v0100 的表(建圖與看表同一份)· 本倉 VRN 指到存在的夾",
        V100.GRAPHIFY_SYSTEMS is GRAPHIFY_SYSTEMS and GRAPHIFY_SYSTEMS["VRN"] == want and (V100.VIA / want).is_dir(), want)
    orig = next(ast.literal_eval(n.value) for n in ast.parse(Path(V100.__file__).read_text(encoding="utf-8")).body
                if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "GRAPHIFY_SYSTEMS" for t in n.targets))
    chk("④ 其他系統的夾與排除規則一字不動(對 v0100 原檔的字面值)",
        all(GRAPHIFY_SYSTEMS[k] == v for k, v in orig.items() if k != "VRN") and set(orig) == set(GRAPHIFY_SYSTEMS)
        and GRAPHIFY_EXCLUDES == list(V100.GRAPHIFY_EXCLUDES) and set(GRAPHIFY_SYSTEMS) == {"VRN", "VRN_Shared", "VDF", "VCGC", "VQG", "AOS"})
    with tempfile.TemporaryDirectory() as td:
        keep = V100.VIA
        try:
            V100.VIA = Path(td)                                 # 空樹:VRN 來源夾不在 → 照 v0100 回 RED,不假綠
            V100.GRAPHIFY_SYSTEMS = graphify_systems(Path(td))
            r = V100.graphify_run("VRN", None, Path(td) / "o")
        finally:
            V100.VIA = keep
            _install()
    chk("⑤ 真的沒有夾仍照實:ABSENT(沒裝 graphify)或 RED「來源夾不在」", r.get("lamp") in ("ABSENT", "RED")
        and (r["lamp"] == "ABSENT" or "來源夾不在" in r.get("why", "")), r)
    names = [n for n in dir(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n, None))]
    chk("⑥ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in names), "%d 支" % len(names))
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑦ 第 3 行標記 · 加速器真匯入且載到 · 零網路 · 不用 TA-Lib · 不寫同意閘",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket", "talib"} & imps)
        and not re.search(r"environ\[[\"']VIA_(NET|SCRAPE)_CONSENT", src), "accel=%s" % (VIA_ACCEL is not None))
    n = sum(ok)
    print("[%s] %s selftest · %d/%d" % ("PASS" if n == len(ok) else "FAIL", TAG, n, len(ok)), flush=True)
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("--selftest", "selftest"):
        return selftest()
    _install()
    return V100.main(args)


if __name__ == "__main__":
    sys.exit(main())
