#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL233_ToolActivate v0113 — 薄尾(v0112 以前一字不動):啟用檢查看得懂「合併載入」的引擎鏈

操作員 2026-12-06:「兩個加速器整合為一 · 舊名稱新版本整合為一個大引擎 · 加速器功能只增不減」。
VeritasCeleritas v1145 是兩支合一的引擎:模組層 `for k, v in vars(X).items(): globals()[k] = v` 把
v1144(加速器本體)與 AegisNexus v1653(網路工具)的名字全收進來。前版轉接鏈只認 `__getattr__` 轉接與
同族頂層 ENGINE_VERSION,走到 v1145 就停,於是 v1141 的 346 個公開名稱 · 75 張參數表全被當成「少了」(實際一個沒少)。

本版只改量法,不放寬尺:
  1. 轉接鏈多認一種:模組層有「vars(X).items() 寫進 globals()」迴圈的檔,沿它在同一夾用字面檔名載入的
     四位版號檔(例 VeritasCeleritas_v1144.py · VeritasAegisNexus_v1653.py)往下;別族的先排、同族本體排最後
     (鏈末 = 同族本體,必備 API 照它量)。
  2. 參數表合併照引擎自己的規則:同族由舊到新蓋;別族(合併進來的網路工具)只補同族沒有的鍵(兩邊都有留加速器那一個)。
  3. 版本識別字串(__version__ · __codename__ · __module_id__ · ENGINE_VERSION · SUPER_VERSION · VERSION)
     換版本來就該不同:不算「參數衝突」;但它們不見了照樣算「少」。
其餘檢查照前版原樣(夾 · 四位版號 · AST · 零 TA-Lib · 加速器橋 · 匯入層不開子行程 · 必備 API · 冊上已登錄 · 席位恰一列)。
只有 VCGC 能啟用;零網路;不碰 TA-Lib;不讀寫同意閘。用法同前版:tools activate <家> <檔> [--apply] · --selftest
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
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_MDL233_ToolActivate"
ENGINE = Path(__file__).stem
MERGE_FILE = re.compile(r"^[A-Za-z]+_v\d{4}\.py$")
VERSION_KEYS = re.compile(r"^(?:[\w.]*\.)?(?:__version__|__codename__|__module_id__|ENGINE_VERSION|SUPER_VERSION|VERSION)$")


def _vnum_v0113(path: Path) -> int:
    m = re.search(r"_v(\d+)$", Path(path).stem)
    return int(m.group(1)) if m else -1


PRIOR = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum_v0113(p) < _vnum_v0113(Path(__file__))), key=_vnum_v0113)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR)
_PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _PRIOR
_spec.loader.exec_module(_PRIOR)
BASE = _PRIOR.BASE
FAMILIES = BASE.FAMILIES


def _chain_module():
    """前版鏈上定義 forward_chain 的那一支(v0108);checks 在它的全域找 forward_chain / param_tables_chain。"""
    mod, seen = _PRIOR, set()
    while mod is not None and id(mod) not in seen:
        seen.add(id(mod))
        if "forward_chain" in vars(mod) and "param_tables_chain" in vars(mod):
            return mod
        mod = vars(mod).get("_PRIOR")
    raise ImportError("前版鏈上找不到 forward_chain(v0108)")


CHAIN = _chain_module()
_ORIG_FORWARD = CHAIN.forward_chain
_ORIG_PARAM_DIFF = BASE.param_diff


def _is_globals_merge(node: ast.AST) -> bool:
    """模組層 for 迴圈:迭代 vars(X).items(),迴圈裡把值寫進 globals()(或指向 globals() 的名字)。"""
    if not isinstance(node, ast.For):
        return False
    it = node.iter
    if not (isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) and it.func.attr == "items"
            and isinstance(it.func.value, ast.Call) and getattr(it.func.value.func, "id", "") == "vars"):
        return False
    for sub in ast.walk(node):
        if isinstance(sub, ast.Assign):
            for t in sub.targets:
                if isinstance(t, ast.Subscript):
                    v = t.value
                    if (isinstance(v, ast.Call) and getattr(v.func, "id", "") == "globals") or isinstance(v, ast.Name):
                        return True
    return False


def merged_loads(path: Path) -> list:
    """合併載入的檔:同夾、四位版號、字面檔名;別族在前、同族在後。沒有 globals 合併迴圈 = []。"""
    try:
        tree = ast.parse(Path(path).read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError):
        return []
    if not any(_is_globals_merge(n) for n in tree.body):
        return []
    stem = Path(path).stem.rsplit("_v", 1)[0]
    names = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and MERGE_FILE.match(n.value):
            cand = Path(path).with_name(n.value)
            if cand.is_file() and cand.resolve() != Path(path).resolve() and cand not in names:
                names.append(cand)
    return sorted(names, key=lambda p: (p.stem.rsplit("_v", 1)[0] == stem, -_vnum_v0113(p)))


def forward_chain(path: Path) -> list:
    chain = list(_ORIG_FORWARD(path))
    if not chain:
        return chain
    seen = {p.resolve() for p in chain}
    stem = Path(path).stem.rsplit("_v", 1)[0]
    queue = [chain[-1]]
    while queue:
        cur = queue.pop(0)
        for q in merged_loads(cur):
            for r in _ORIG_FORWARD(q) or [q]:
                if r.resolve() in seen:
                    continue
                seen.add(r.resolve())
                chain.append(r)
                queue.append(r)
    same = [p for p in chain if p.stem.rsplit("_v", 1)[0] == stem]
    other = [p for p in chain if p.stem.rsplit("_v", 1)[0] != stem]
    if other and same and same[-1] != chain[-1]:            # 鏈末留同族本體
        chain = [p for p in same[:-1]] + other + [same[-1]]
    return chain


def param_tables_chain(path: Path) -> dict:
    stem = Path(path).stem.rsplit("_v", 1)[0]
    chain = [q for q in forward_chain(path) if CHAIN._read_tree(q) is not None]
    out = {}
    same = [q for q in chain if q.stem.rsplit("_v", 1)[0] == stem]
    for q in reversed(same):                                   # 同族由舊到新蓋
        out.update(BASE.param_tables(q))
    for q in chain:                                            # 別族只補同族沒有的鍵
        if q.stem.rsplit("_v", 1)[0] != stem:
            for k, v in BASE.param_tables(q).items():
                out.setdefault(k, v)
    return out


def api_chain(path: Path) -> set:
    names = set()
    for p in forward_chain(path):
        tree = CHAIN._read_tree(p)
        if tree is not None:
            names |= BASE._public(tree)
    return names


def body_of_chain(path: Path) -> Path:
    chain = forward_chain(path)
    return chain[-1] if chain else CHAIN._ORIG_BODY_OF(path)


def param_diff(old, new, path: str = "") -> tuple:
    lost, conflict = _ORIG_PARAM_DIFF(old, new, path)
    return lost, [c for c in conflict if not (VERSION_KEYS.match(c) and isinstance(old, str))]


CHAIN.forward_chain = forward_chain
CHAIN.param_tables_chain = param_tables_chain
CHAIN.api_chain = api_chain
CHAIN.body_of_chain = body_of_chain
BASE._body_of = body_of_chain
BASE.param_diff = param_diff


def __getattr__(name: str):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(_PRIOR, name)


def main(argv=None) -> int:
    return _PRIOR.main(argv)


def selftest() -> int:
    rc = _PRIOR.selftest()
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    print(f"=== {ENGINE} · 薄尾自測(合併載入的引擎鏈)===")
    chk("62 直接前版自測過(甲 裁定:只驗自己與直接前版)", rc == 0, f"{PRIOR.name} rc {rc}")
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        (d / "FamA_v0100.py").write_text("ENGINE_VERSION = '1'\nTABLE = {'a': 1, 'b': 2}\n__version__ = '1.0'\n"
                                         "def alpha():\n    return 1\n", encoding="utf-8")
        (d / "NetB_v0200.py").write_text("ENGINE_VERSION = '9'\nTABLE = {'z': 0}\nNET = ('x',)\n"
                                         "def beta():\n    return 2\n", encoding="utf-8")
        (d / "FamA_v0101.py").write_text(
            "import importlib.util\nfrom pathlib import Path\n_HERE = Path(__file__).parent\n"
            "def _load(p, n):\n    s = importlib.util.spec_from_file_location(n, p)\n    m = importlib.util.module_from_spec(s)\n"
            "    s.loader.exec_module(m)\n    return m\n"
            "_A = _load(_HERE / 'FamA_v0100.py', 'a')\n_B = _load(_HERE / 'NetB_v0200.py', 'b')\n_g = globals()\n"
            "for _n, _v in vars(_A).items():\n    _g[_n] = _v\n"
            "for _n, _v in vars(_B).items():\n    if _n not in _g:\n        _g[_n] = _v\n", encoding="utf-8")
        (d / "FamA_v0102.py").write_text("_A = None\ndef __getattr__(name):\n    return getattr(_A, name)\n", encoding="utf-8")
        ch = [p.name for p in forward_chain(d / "FamA_v0101.py")]
        chk("63 合併載入沿字面檔名往下 · 別族在前、同族本體在鏈末", ch == ["FamA_v0101.py", "NetB_v0200.py", "FamA_v0100.py"], ch)
        names = api_chain(d / "FamA_v0101.py")
        chk("64 兩支的公開名稱都量到", {"alpha", "beta", "NET"} <= names, sorted(names)[:8])
        tabs = param_tables_chain(d / "FamA_v0101.py")
        chk("65 同鍵留同族那一個(別族只補沒有的鍵)", tabs.get("TABLE") == {"a": 1, "b": 2} and tabs.get("NET") == ("x",), tabs.get("TABLE"))
        plain = d / "FamA_v0103.py"
        plain.write_text("ENGINE_VERSION = '3'\nX = 1\n", encoding="utf-8")
        chk("66 沒有 globals 合併迴圈的檔不往下走", merged_loads(plain) == [] and merged_loads(d / "FamA_v0102.py") == [])
        lost, conf = param_diff({"__version__": "1.0", "K": "a"}["__version__"], "2.0", "__version__")
        lost2, conf2 = param_diff("a", "b", "K")
        chk("67 版本字串換值不算衝突;一般字串換值照算衝突", conf == [] and conf2 == ["K"], f"{conf} · {conf2}")
        lost3, _ = param_diff({"__version__": "1"}, {}, "")
        chk("68 版本鍵不見了照算少", lost3 == ["['__version__']"], lost3)
    cand = BASE.HERE.parent / "VeritasCeleritas_v1148.py" if hasattr(BASE, "HERE") else None
    if cand is not None and cand.is_file():
        res = BASE.checks("accelerator", cand.name)
        api = [c for c in res if str(c.get("check", "")).startswith(("必備 API", "公開名稱", "參數只增"))]
        bad = [c["check"][:12] + ":" + str(c["detail"])[:60] for c in api if not c["ok"]]
        chk("69 一支大引擎 v1148:必備 API · 公開名稱 · 參數表三檢過(只增不減)", api and not bad, "; ".join(bad))
    else:
        chk("69 v1148 不在 → 照實失敗(不冒充)", False)
    chk("70 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ok = all(results)
    print(f"[{'PASS' if ok else 'FAIL'}] {ENGINE} selftest · {sum(results)}/{len(results)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(selftest() if "--selftest" in sys.argv else main())
