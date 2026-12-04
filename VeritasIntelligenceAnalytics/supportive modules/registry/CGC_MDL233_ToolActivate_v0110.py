#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL233_ToolActivate v0110 — 薄尾(v0109 一字不動):省 Token 步的 MDL158 本體解析,同一次查詢內每支前版只解析一次

來源:操作員 2026-12-05 上傳 VIA_VCGC_Startup_Fix_20261205(容器 A/B:token --json 七組中位數 1,689.31 → 678.61 ms;ast.parse 101 → 14)。
做法:CGC_MDL226_StepMatrix 經 act._body_of(pano) 找 MDL158 本體;本版對「正常的 MDL158 家族」用 lru_cache 讓每支前版只讀一次、
  解析一次,判法沿用前版的 BASE._is_forwarding_tail / _forwards_all / BASE._has_engine_version;
  其他家族、明指本體(with_name)、壞 UTF-8 / 語法錯、查詢中目錄或檔案變動(dev · ino · 大小 · mtime · ctime)→ 一律交回前版原解析器。
本倉版與上傳候選的差別只有一處:加速器改用標準 graceful 橋(上傳版 import 失敗會丟例外;系統獨立律要求載不到也照跑)。
零網路 · 不碰 TA-Lib · 不寫檔。自測:python <本檔> --selftest(與前版原解析器逐版比對 + 前版自測)。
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
import importlib.util
import re
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(globals().get("_PROBE_REGISTRY", Path(__file__).resolve().parent))
FAMILY = "CGC_MDL233_ToolActivate"
TOKEN_FAMILY = "CGC_MDL158_VIAPanoramaAuditRepair"
VERSION_RX = re.compile(r"_v(\d+)$")
BODY_LINK = re.compile(r"""with_name\(\s*['"]([A-Za-z]+\.py)['"]""")
MAX_FAST_FILES = 128


def _version(path):
    match = VERSION_RX.search(path.stem)
    return int(match[1]) if match else -1


def _load_prior():
    older = [p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _version(p) < _version(Path(__file__))]
    prior = max(older, key=_version)
    spec = importlib.util.spec_from_file_location(FAMILY + "_prior_for_" + Path(__file__).stem, prior)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_PRIOR = _load_prior()
ENGINE = Path(__file__).stem


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(_PRIOR, name)


def _stamp(path):
    st = path.stat()
    return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns


# [AST-ANCHOR: ACCELERATOR_RUNTIME_HOOK]
def token_body(path, prior):
    """Conservative fast path for a regular MDL158 family. All other cases use the native resolver."""
    path = Path(path)
    if path.stem.rpartition("_v")[0] != TOKEN_FAMILY or path.suffix != ".py":
        return prior._body_of(path)
    try:
        folder_state = _stamp(path.parent)
        version = _version(path)
        candidates = sorted(
            (p for p in path.parent.glob(TOKEN_FAMILY + "_v*.py") if 0 <= _version(p) <= version),
            key=_version, reverse=True,
        )
        if not candidates or candidates[0] != path or len(candidates) > MAX_FAST_FILES:
            return prior._body_of(path)
        if len({_version(p) for p in candidates}) != len(candidates):
            return prior._body_of(path)
        stamps = {}

        @lru_cache(maxsize=MAX_FAST_FILES)
        def facts(p):
            if p.is_symlink() or not p.is_file():
                raise ValueError("non-regular predecessor")
            stamps[p] = _stamp(p)
            src = p.read_text(encoding="utf-8")
            # Delegate explicit external-body resolution and its filesystem dependencies.
            if BODY_LINK.search(src):
                raise ValueError("explicit body link")
            tree = ast.parse(src)
            return (prior.BASE._is_forwarding_tail(tree),
                    prior._forwards_all(tree), prior.BASE._has_engine_version(tree))

        i = 0
        while i < len(candidates):
            has_getattr, forwards, _ = facts(candidates[i])
            if has_getattr:
                body = next((j for j in range(i + 1, len(candidates)) if facts(candidates[j])[2]), None)
                if body is not None:
                    i = body
                    continue
            if not forwards or i + 1 == len(candidates):
                break
            i += 1
        if _stamp(path.parent) == folder_state and all(_stamp(p) == stamp for p, stamp in stamps.items()):
            return candidates[i]
    except (OSError, ValueError, SyntaxError, RecursionError):
        pass
    return prior._body_of(path)


def _body_of(path):
    return token_body(path, _PRIOR)


def main(argv=None):
    return _PRIOR.main(argv)


def selftest():
    current = _PRIOR.pinned("token")
    if current is None or _body_of(current) != _PRIOR._body_of(current):
        sys.stderr.write("FAIL: token body does not match the native resolver\n")
        return 1
    for p in sorted(HERE.glob(TOKEN_FAMILY + "_v*.py")):         # 每一支現存版本都要與原解析器同答
        if _body_of(p) != _PRIOR._body_of(p):
            sys.stderr.write("FAIL: native resolver parity " + p.name + "\n")
            return 1
    if VIA_ACCEL is None:
        sys.stderr.write("FAIL: accelerator bridge did not load at runtime\n")
        return 1
    return _PRIOR.selftest()


if __name__ == "__main__":
    raise SystemExit(selftest() if "--selftest" in sys.argv else main())
