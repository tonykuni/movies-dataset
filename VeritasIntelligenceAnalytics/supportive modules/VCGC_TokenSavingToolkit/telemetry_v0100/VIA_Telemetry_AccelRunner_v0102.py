#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VIA_Telemetry_AccelRunner v0102 — v0101 的薄尾:原件改用「發布清冊的 SHA-256」認,不再取版號最大那支

為什麼有這版(PR #816):v0100 / v0101 的 engine_path() 取 VIA_Telemetry_AutoTuner_Engine_v*.py 版號最大那支。
  遙測引擎出了 v0101(bottleneck 動詞)後,runner 就改載 v0101 —— 但 runner 的契約是「載入發布的原件(SHA-256 由
  VIA_Telemetry_Release_Manifest_v0100.json 鎖著)再換三個名字」:自測 ② 原件 SHA 對不上、⑪ 原件 72 項測試打錯對象。
  → 本版的 engine_path():同夾 ENGINE_GLOB 裡,SHA-256(LF)等於清冊 engine_sha256 的那支;一支都對不上 = 原件被動過,
    丟 FileNotFoundError("ORIGINAL_ENGINE_NOT_FOUND")(Fail-Closed,不悄悄改載別的版)。之後再出引擎新版也換不掉 runner 的原件。
其餘(程序群組收乾淨 · 租約退避重排 · 三個換名)全照 v0101;v0100 / v0101 一字不動。
  python VIA_Telemetry_AccelRunner_v0102.py <原件的參數…>
  python VIA_Telemetry_AccelRunner_v0102.py --runner-selftest      # v0101 的 11 項 + 本版 3 項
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

import importlib.util
import json
import re
import sys
from pathlib import Path

FAMILY = "VIA_Telemetry_AccelRunner"
VERSION = "v0102"
TAG = FAMILY + " " + VERSION
HERE = Path(__file__).resolve().parent
ENGINE_GLOB = "VIA_Telemetry_AutoTuner_Engine_v*.py"   # 與前版相同(工具矩陣靠這行認出本檔載的原件)


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


_PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_PRIOR_PATH.stem, _PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0101
_spec.loader.exec_module(PRIOR)
V100 = PRIOR.PRIOR                                            # v0100:engine_path · load_engine · sha_lf · MANIFEST 住這


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def engine_sha_pinned() -> str:
    try:
        return str(json.loads(V100.MANIFEST.read_text(encoding="utf-8")).get("engine_sha256") or "")
    except (OSError, ValueError):
        return ""


def engine_path() -> Path:
    """同夾 ENGINE_GLOB 裡 SHA-256(LF)= 清冊 engine_sha256 的那支;沒有 = 原件被動過 → Fail-Closed。"""
    want = engine_sha_pinned()
    if want:
        for p in sorted(HERE.glob(ENGINE_GLOB), key=_vnum):
            if V100.sha_lf(p) == want:
                return p
    raise FileNotFoundError("ORIGINAL_ENGINE_NOT_FOUND:" + (want[:12] or "manifest unreadable"))


def _install() -> None:
    V100.engine_path = engine_path                             # v0100 load_engine 與 v0101 自測都經 v0100 模組的 engine_path
    PRIOR.TAG = TAG


def runner_selftest() -> int:
    import ast
    _install()
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(v0101 的 11 項 + 本版 3 項)===" % TAG, flush=True)
    rc_prior = PRIOR.runner_selftest()
    chk("① 前版 v0101 runner_selftest 全過(原件 SHA = 清冊 · 72 項原件測試打換過名字的原件)", rc_prior == 0, rc_prior)
    newest = max(HERE.glob(ENGINE_GLOB), key=_vnum)
    p = engine_path()
    chk("② 同夾有更新的引擎版(%s)也照清冊 SHA 載原件 %s" % (newest.name, p.name),
        V100.sha_lf(p) == engine_sha_pinned() and (newest == p or _vnum(newest) > _vnum(p) or len(list(HERE.glob(ENGINE_GLOB))) == 1), p.name)
    keep = V100.MANIFEST
    try:
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            fake = Path(td) / "m.json"
            fake.write_text(json.dumps({"engine_sha256": "0" * 64}), encoding="utf-8")
            V100.MANIFEST = fake
            try:
                engine_path()
                closed = False
            except FileNotFoundError as e:
                closed = str(e).startswith("ORIGINAL_ENGINE_NOT_FOUND")
    finally:
        V100.MANIFEST = keep
    src = Path(__file__).read_text(encoding="utf-8")
    names = {x.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for x in n.names} | \
            {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom) and n.module}
    chk("③ 清冊 SHA 對不上任何一支 → ORIGINAL_ENGINE_NOT_FOUND(不悄悄改載別版)· 第 3 行標記 · 加速器真匯入且載到 · 不出網",
        closed and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names and VIA_ACCEL is not None
        and not ({"requests", "urllib.request", "http.client", "socket"} & names), closed)
    good = all(ok)
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] == ["--runner-selftest"]:
        return runner_selftest()
    _install()
    return PRIOR.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
