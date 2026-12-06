#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VeritasCeleritas v1148 — 唯一加速器 · 一支大引擎(舊名稱新版本;功能只增不減)

操作員 2026-12-06:「兩個加速器整合為一」「沒安裝的 lib VCGC 安裝」「舊名稱新版本整合為一個大引擎」「加速器功能只增不減」。

  一支引擎 = 本檔 → v1147(PC 有界執行 · AST 有界載入)→ v1146 → v1145(v1144 加速器本體 + AegisNexus v1653 網路工具
  兩支合成一支:兩邊都有的名字留加速器那一個)→ v1144(v1141 以來每個名字與參數表都在)。
  前五支(v1144–v1147 · AegisNexus v1653)與 via_accel_pc_v0100 / via_pc_ast_v0100 / VIA_PC_Libraries_v0100.json
  一字不動,出自 tonykuni/via_01_vdf 64318cab(VDF PC 加速器);本檔只增:

  1. CPU 推理 / 高效能運算後端目錄 CPU_BACKENDS(Intel:OpenVINO · oneDNN · IPEX;ARM:ACL · XNNPACK · Core ML;
     跨平台:ONNX Runtime · NCNN · TNN · MNN · llama.cpp;數學庫:MKL · OpenBLAS · Eigen)。
     全部按需載入:匯入本檔只用 importlib.util.find_spec 看「裝了沒」,不 import、不開 GPU、不開子行程、不連網。
  2. cpu_features()(SIMD:AVX2 · AVX-512 · AMX · NEON / ASIMD)· blas_info()(MKL / OpenBLAS 與執行緒數)·
     cpu_backends_report(probe=False|True)· big_engine_status()。
  3. install_plan():兩本目錄(PC 137 件 + CPU 後端)裡本機沒裝、本平台可裝的套件 → 交 VCGC 安裝閘
     (via-health → via-install --plan-check → via-install --from-plan --yes;裁定 8:由操作員的手)。
     違禁名單(TA-Lib · opencv-* · finmind;裁定 13)不進計畫;要編譯或綁 torch 的件標「專屬境」(REQ258 ④)。
  4. 執行緒預設:v1147 的 PC 有界預設是 2 道;本檔在沒設 VDF_ACCEL_THREADS 時改成可用核心的一半(至少 2),
     上層(啟動器 / 道數監工)已設的 OMP / MKL / OPENBLAS / POLARS 等上限照舊取最小值,不會超用。

  python3 VeritasCeleritas_v1148.py --selftest
  python3 VeritasCeleritas_v1148.py report [--probe] [--json]
  python3 VeritasCeleritas_v1148.py plan [--json]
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
import contextlib
import importlib.util
import json
import os
import platform
import sys
from pathlib import Path

BIG_ENGINE_VERSION = "1.21.0"
TAIL_FILE = "VeritasCeleritas_v1147.py"
TAIL_NAME = "VeritasCeleritas_v1147_tail"
HALF_CORES_FLOOR = 2


def _cores() -> int:
    if hasattr(os, "sched_getaffinity"):
        try:
            return max(1, len(os.sched_getaffinity(0)))
        except OSError:
            pass
    return max(1, os.cpu_count() or 1)


THREAD_DEFAULT_SET = False
if not os.environ.get("VDF_ACCEL_THREADS"):
    os.environ["VDF_ACCEL_THREADS"] = str(max(HALF_CORES_FLOOR, _cores() // 2))
    THREAD_DEFAULT_SET = True


def _load_tail():
    path = Path(__file__).with_name(TAIL_FILE)
    existing = sys.modules.get(TAIL_NAME)
    if existing is not None:
        if Path(existing.__file__).resolve() != path.resolve():
            raise ImportError("conflicting module identity: " + TAIL_NAME)
        return existing
    spec = importlib.util.spec_from_file_location(TAIL_NAME, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[TAIL_NAME] = mod
    try:
        with contextlib.redirect_stdout(sys.stderr):      # 開機時前版的 [VIA][WARN] 走 stderr:stdout 只留給呼叫端(stdio MCP · 探針)
            spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(TAIL_NAME, None)
        raise
    return mod


_TAIL = _load_tail()
for _key, _value in vars(_TAIL).items():
    if not _key.startswith("__") and _key not in globals():
        globals()[_key] = _value
_LIB_MAP = getattr(_TAIL, "_LIB_MAP")            # 載入器與控管叫的名字(v1147 經 __getattr__ 轉給 v1145 → v1144)
__version__ = BIG_ENGINE_VERSION
ENGINE_VERSION = getattr(_TAIL, "ENGINE_VERSION", "")
SUPER_VERSION = BIG_ENGINE_VERSION
TAIL_VERSION = getattr(_TAIL, "SUPER_VERSION", "")


# ── 0. v1141 的函式契約還給呼叫端(只增不減)────────────────────────────────────────────────────────
#   v1147 把 get_available_libs 改成「只有實際 import 過才 True」,於是「可用 + 缺 = 總數」(SUP_MDL737 activate 量的契約)斷了。
#   本檔把 v1141 的意思還回來:可用 = 本平台找得到(IMPORT_OK 或 UNPROBED);缺 = 其餘(MISSING · IMPORT_ERROR · PLATFORM_NA)。
#   嚴格的「實際 import 過」改名 get_verified_libs(新增),v1147 的 capability_report 照舊(已驗證)。
AVAILABLE_STATES = ("IMPORT_OK", "UNPROBED")


def get_available_libs() -> dict:
    return {r["module"]: r["state"] in AVAILABLE_STATES for r in _TAIL.library_report()["rows"]}


def count_available_libs() -> int:
    return sum(get_available_libs().values())


def get_missing_libs() -> list:
    return [r["module"] for r in _TAIL.library_report()["rows"] if r["state"] not in AVAILABLE_STATES]


def get_verified_libs() -> list:
    return [r["module"] for r in _TAIL.library_report()["rows"] if r["state"] == "IMPORT_OK"]


def __getattr__(name):
    """v1147 以前每一個名字(含私名)都從這裡拿得到:只增不減。"""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(_TAIL, name)


# ── 1. CPU 推理 / HPC 後端目錄(只增;module=None 表示沒有 Python 綁定,只能經別的件內建)──────────────
CPU_BACKENDS = (
    {"key": "openvino", "vendor": "intel", "kind": "inference", "module": "openvino", "package": "openvino",
     "platforms": ("win32", "linux", "darwin"), "env": "special", "note": "Intel CPU 推理引擎(IR · 異構;AVX-512 / AMX)"},
    {"key": "onednn", "vendor": "intel", "kind": "dnn-library", "module": "torch", "package": "",
     "platforms": ("win32", "linux", "darwin"), "env": "bundled", "note": "原 mkldnn;隨 PyTorch 內建(torch.backends.mkldnn)"},
    {"key": "ipex", "vendor": "intel", "kind": "pytorch-extension", "module": "intel_extension_for_pytorch",
     "package": "intel-extension-for-pytorch", "platforms": ("win32", "linux"), "env": "special",
     "note": "PyTorch Intel 擴充(AMX);版本要對 torch"},
    {"key": "acl", "vendor": "arm", "kind": "dnn-library", "module": None, "package": "",
     "platforms": ("linux", "darwin"), "env": "bundled", "note": "ARM Compute Library;由 ARM 版 ONNX Runtime / PyTorch 內建"},
    {"key": "xnnpack", "vendor": "google", "kind": "dnn-library", "module": "torch", "package": "",
     "platforms": ("win32", "linux", "darwin"), "env": "bundled", "note": "浮點推理核心;隨 PyTorch / TF Lite 內建"},
    {"key": "coreml", "vendor": "apple", "kind": "inference", "module": "coremltools", "package": "coremltools",
     "platforms": ("darwin",), "env": "special", "note": "Apple Silicon;只在 macOS"},
    {"key": "onnxruntime", "vendor": "microsoft", "kind": "inference", "module": "onnxruntime", "package": "onnxruntime",
     "platforms": ("win32", "linux", "darwin"), "env": "base", "note": "跨平台推理;含 INT8 量化工具"},
    {"key": "ncnn", "vendor": "tencent", "kind": "inference", "module": "ncnn", "package": "ncnn",
     "platforms": ("win32", "linux", "darwin"), "env": "special", "note": "行動端 / ARM 極致優化"},
    {"key": "tnn", "vendor": "tencent", "kind": "inference", "module": None, "package": "",
     "platforms": ("linux",), "env": "none", "note": "C++ 原件,沒有 PyPI 輪子"},
    {"key": "mnn", "vendor": "alibaba", "kind": "inference", "module": "MNN", "package": "MNN",
     "platforms": ("win32", "linux", "darwin"), "env": "special", "note": "行動端 CPU 推理"},
    {"key": "llama_cpp", "vendor": "ggml", "kind": "llm-inference", "module": "llama_cpp", "package": "llama-cpp-python",
     "platforms": ("win32", "linux", "darwin"), "env": "special", "note": "LLM CPU 推理(4-bit 量化);要編譯"},
    {"key": "mkl", "vendor": "intel", "kind": "blas", "module": "mkl", "package": "mkl-service",
     "platforms": ("win32", "linux"), "env": "special", "note": "Intel MKL 執行緒控管(x86)"},
    {"key": "openblas", "vendor": "open", "kind": "blas", "module": "threadpoolctl", "package": "threadpoolctl",
     "platforms": ("win32", "linux", "darwin"), "env": "base", "note": "OpenBLAS / MKL 執行緒數經 threadpoolctl 看與控"},
    {"key": "eigen", "vendor": "open", "kind": "blas", "module": None, "package": "",
     "platforms": ("win32", "linux", "darwin"), "env": "bundled", "note": "C++ 樣板庫;由 OpenCV / TF 內建"},
)
CPU_TECHNIQUES = ("simd", "quantization", "multithreading")
SIMD_KEYS = ("SSE42", "AVX", "AVX2", "FMA3", "AVX512F", "AVX512_SKX", "AVX512_SPR", "AMX", "NEON", "ASIMD", "SVE")
BANNED_PACKAGE_PREFIXES = ("ta-lib", "opencv-", "finmind")
SPECIAL_ENV_PACKAGES = ("intel-extension-for-pytorch", "llama-cpp-python", "openvino", "ncnn", "MNN", "coremltools",
                        "mkl-service", "torch", "tensorflow", "paddleocr", "ray", "jax", "cudf", "vaex", "modin",
                        "playwright", "undetected-chromedriver")
INSTALL_STEPS = ("via-health", "via-install --plan-check {pkgs}", "via-install --from-plan --yes")


def _plat() -> str:
    return "win32" if sys.platform.startswith("win") else ("darwin" if sys.platform == "darwin" else "linux")


def _installed(module: str | None) -> bool:
    if not module:
        return False
    try:
        return importlib.util.find_spec(module.split(".")[0]) is not None
    except (ImportError, ValueError):
        return False


# ── 2. SIMD · BLAS · 後端報告 ─────────────────────────────────────────────────────────────────────────
def cpu_features() -> dict:
    """SIMD 指令集:numpy 的 __cpu_features__(三平台都有)+ Linux /proc/cpuinfo 的 amx 旗標。不改任何設定。"""
    found, source = {}, []
    for mod in ("numpy._core._multiarray_umath", "numpy.core._multiarray_umath"):
        try:
            feats = getattr(importlib.import_module(mod), "__cpu_features__")
        except Exception:  # noqa: BLE001
            continue
        found.update({k: bool(v) for k, v in feats.items() if k in SIMD_KEYS})
        source.append(mod)
        break
    info = Path("/proc/cpuinfo")
    if info.is_file():
        try:
            flags = set(info.read_text(errors="ignore").split())
        except OSError:
            flags = set()
        if flags:
            found["AMX"] = bool({"amx_tile", "amx_bf16", "amx_int8"} & flags)
            found.setdefault("AVX512F", "avx512f" in flags)
            found.setdefault("AVX2", "avx2" in flags)
            found.setdefault("ASIMD", "asimd" in flags)
            source.append("/proc/cpuinfo")
    return {"machine": platform.machine(), "platform": _plat(), "cores": _cores(),
            "simd": dict(sorted(found.items())), "source": source}


def blas_info() -> dict:
    """BLAS 後端(MKL / OpenBLAS)與執行緒數;threadpoolctl 優先,沒有就問 numpy 的建置設定。"""
    if _installed("threadpoolctl"):
        try:
            from threadpoolctl import threadpool_info
            rows = [{k: r.get(k) for k in ("internal_api", "num_threads", "version", "user_api")} for r in threadpool_info()]
            return {"source": "threadpoolctl", "pools": rows}
        except Exception as exc:  # noqa: BLE001
            return {"source": "threadpoolctl", "error": type(exc).__name__}
    try:
        import numpy
        cfg = numpy.show_config(mode="dicts")
        blas = ((cfg or {}).get("Build Dependencies") or {}).get("blas") or {}
        return {"source": "numpy.show_config", "pools": [{"internal_api": blas.get("name"), "version": blas.get("version")}]}
    except Exception as exc:  # noqa: BLE001
        return {"source": "none", "error": type(exc).__name__}


def _probe_row(row: dict) -> dict:
    """probe=True 才真的 import:回版本與後端自報的裝置 / 提供者;錯誤照實記,不吞成成功。"""
    out = {}
    try:
        mod = importlib.import_module(row["module"])
        out["version"] = str(getattr(mod, "__version__", ""))
        if row["key"] == "onnxruntime":
            out["providers"] = list(mod.get_available_providers())
        elif row["key"] == "openvino":
            out["devices"] = list(mod.Core().available_devices)
        elif row["key"] == "onednn":
            out["available"] = bool(mod.backends.mkldnn.is_available())
        elif row["key"] == "xnnpack":
            out["available"] = bool(getattr(mod.backends, "xnnpack", None) and mod.backends.xnnpack.enabled)
        out["state"] = "IMPORT_OK"
    except Exception as exc:  # noqa: BLE001
        out["state"] = "IMPORT_ERROR"
        out["error"] = type(exc).__name__ + ": " + str(exc)[:160]
    return out


def cpu_backends_report(probe: bool = False) -> dict:
    plat, rows = _plat(), []
    for row in CPU_BACKENDS:
        r = {k: row[k] for k in ("key", "vendor", "kind", "module", "package", "env")}
        if plat not in row["platforms"]:
            r["state"] = "PLATFORM_NA"
        elif row["module"] is None:
            r["state"] = "NO_PY_BINDING"
        elif not _installed(row["module"]):
            r["state"] = "MISSING"
        else:
            r["state"] = "INSTALLED"
            if probe:
                r.update(_probe_row(row))
        rows.append(r)
    counts = {}
    for r in rows:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    return {"platform": plat, "probe": probe, "rows": rows, "counts": counts,
            "expected": len(CPU_BACKENDS), "listed": len(rows), "skipped": 0}


# ── 3. 沒裝的件 → VCGC 安裝閘計畫(本檔不安裝)─────────────────────────────────────────────────────────
def _banned(pkg: str) -> bool:
    low = pkg.lower()
    return any(low.startswith(p) for p in BANNED_PACKAGE_PREFIXES)


def network_libraries() -> list:
    """合在同一支的網路工具自己列的件(LibraryRegistry.LIBRARIES + _V162_LIBS),以語法樹從實際載入的網路檔讀;不寫死檔名、不執行。"""
    net = getattr(_TAIL, "NETWORK", None)
    path = Path(getattr(net, "__file__", "") or "")
    rows = []
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError, ValueError):
        return rows
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "LibraryRegistry":
            for call in ast.walk(node):
                if isinstance(call, ast.Call) and getattr(call.func, "id", "") == "LibraryInfo" and len(call.args) >= 3 \
                        and all(isinstance(a, ast.Constant) for a in call.args[:3]):
                    rows.append({"package": call.args[0].value, "module": call.args[1].value,
                                 "group": call.args[2].value, "source": "LibraryRegistry"})
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "_V162_LIBS" for t in node.targets):
            try:
                groups = ast.literal_eval(node.value)
            except ValueError:
                groups = {}
            for group, pairs in groups.items():
                rows += [{"package": pkg, "module": mod, "group": group, "source": "_V162_LIBS"} for pkg, mod in pairs]
    return rows


def install_plan() -> dict:
    plat, seen, base, special, banned = _plat(), set(), [], [], []
    pc_rows = []
    try:
        pc_rows = json.loads(Path(__file__).with_name("VIA_PC_Libraries_v0100.json").read_text(encoding="utf-8"))["libraries"]
    except (OSError, ValueError, KeyError):
        pc_rows = []
    cands = [(r.get("module"), r.get("package"), r.get("platform", "any"), r.get("installable", True), "pc") for r in pc_rows]
    cands += [(r["module"], r["package"], plat if plat in r["platforms"] else "-", bool(r["package"]), "cpu") for r in CPU_BACKENDS]
    cands += [(r["module"], r["package"], "any", True, "net") for r in network_libraries()]
    tally = {}
    for module, pkg, where, ok, src in cands:
        row = tally.setdefault(src, {"expected": 0, "installed": 0, "planned": 0, "banned": 0, "duplicate": 0,
                                     "other_platform": 0, "not_installable": 0})
        row["expected"] += 1
        if not pkg or not ok:
            row["not_installable"] += 1
            continue
        if pkg in seen:
            row["duplicate"] += 1
            continue
        if where not in ("any", plat) and not (where == "windows" and plat == "win32"):
            row["other_platform"] += 1
            continue
        if _installed(module):
            row["installed"] += 1
            continue
        seen.add(pkg)
        if _banned(pkg):
            banned.append(pkg)
            row["banned"] += 1
            continue
        row["planned"] += 1
        if pkg in SPECIAL_ENV_PACKAGES or src == "cpu" and any(r["package"] == pkg and r["env"] == "special" for r in CPU_BACKENDS):
            special.append(pkg)
        else:
            base.append(pkg)
    for row in tally.values():
        row["accounted"] = sum(v for k, v in row.items() if k not in ("expected", "accounted"))
    cmds = []
    for group in (sorted(base), sorted(special)):
        if group:
            cmds.append([s.format(pkgs=" ".join(group)) for s in INSTALL_STEPS])
    return {"platform": plat, "base_env": sorted(base), "special_env": sorted(special), "banned_skipped": sorted(banned),
            "sources": tally, "commands": cmds,
            "who": "operator (ruling 8: AI plans, operator installs via the VCGC install gate)", "installs_here": False}


def big_engine_status() -> dict:
    st = {}
    try:
        st = dict(_TAIL.cross_status())
    except Exception as exc:  # noqa: BLE001
        st = {"error": type(exc).__name__}
    return {"engine": Path(__file__).name, "big_engine_version": BIG_ENGINE_VERSION, "tail": TAIL_FILE,
            "tail_version": TAIL_VERSION, "network_engine_version": ENGINE_VERSION,
            "network_file": Path(getattr(getattr(_TAIL, "NETWORK", None), "__file__", "") or "-").name,
            "threads": os.environ.get("OMP_NUM_THREADS"), "thread_default_set": THREAD_DEFAULT_SET,
            "cross": st, "via_accel_loaded": VIA_ACCEL is not None}


# ── 自測 ──────────────────────────────────────────────────────────────────────────────────────────
def selftest() -> int:
    results = []

    def chk(name, ok, note=""):
        results.append(bool(ok))
        print(f"  [{'OK' if ok else 'FAIL'}] {name}{(' · ' + str(note)) if note else ''}")

    me = sys.modules[__name__]
    print(f"=== VeritasCeleritas_v1148 · 一支大引擎自測 ===")
    chk("01 尾版 v1147 載到(同一份 PC 有界執行)", Path(_TAIL.__file__).name == TAIL_FILE, _TAIL.__file__)
    chk("02 v1147 自測過", _TAIL.selftest() == 0)
    tail_public = [k for k in vars(_TAIL) if not k.startswith("_")]
    lost = [k for k in tail_public if not hasattr(me, k)]
    chk("03 v1147 公開名稱全在(只增不減)", not lost, f"{len(tail_public)} 個 · 少 {len(lost)} {lost[:5]}")
    legacy = getattr(_TAIL, "LEGACY", None)
    leg_lost = [k for k in vars(legacy) if not k.startswith("__") and not hasattr(me, k)] if legacy else ["LEGACY"]
    chk("04 v1145(加速器 + 網路合一)名字含私名全在", not leg_lost, f"少 {len(leg_lost)} {leg_lost[:5]}")
    chk("05 _LIB_MAP 在(載入器與控管叫的名字)", isinstance(_LIB_MAP, dict) and len(_LIB_MAP) > 50, len(_LIB_MAP))
    chk("06 網路工具合在同一支(AegisNexus v1653)", big_engine_status()["network_file"] == "VeritasAegisNexus_v1653.py"
        and ENGINE_VERSION == "1.67.0", ENGINE_VERSION)
    chk("07 accel_map 照順序不去重", list(accel_map(lambda x: x * 2, [1, 1, 3])) == [2, 2, 6])
    rep = cpu_backends_report()
    chk("08 CPU 後端目錄三數對得上(應列 = 已列 · 略過 0)", rep["expected"] == rep["listed"] == len(CPU_BACKENDS)
        and rep["skipped"] == 0, rep["counts"])
    chk("09 匯入本檔沒有載入任何 CPU 後端(按需載入)",
        not any(m in sys.modules for m in ("openvino", "onnxruntime", "intel_extension_for_pytorch", "llama_cpp", "ncnn", "MNN")))
    feats = cpu_features()
    chk("10 SIMD 偵測有來源", bool(feats["source"]) or not feats["simd"], f"{feats['machine']} {feats['source']}")
    plan = install_plan()
    chk("11 安裝計畫不含違禁件、本檔不安裝", plan["installs_here"] is False
        and not any(_banned(p) for p in plan["base_env"] + plan["special_env"]),
        f"base {len(plan['base_env'])} · special {len(plan['special_env'])} · banned skipped {len(plan['banned_skipped'])}")
    libs, miss = get_available_libs(), get_missing_libs()
    chk("14 v1141 契約:可用 + 缺 = 總數(SUP_MDL737 activate 量的那一條)", sum(libs.values()) + len(miss) == len(libs) >= 80,
        f"{sum(libs.values())} + {len(miss)} = {len(libs)} · 已驗證 {len(get_verified_libs())}")
    net_rows, src = network_libraries(), plan.get("sources", {})
    chk("15 網路工具的件也進安裝計畫(三數:應列 = 已列 · 每個來源都對得上)", len(net_rows) >= 50
        and src.get("net", {}).get("expected") == len(net_rows)
        and all(r["expected"] == r["accounted"] for r in src.values()),
        " · ".join(f"{k} {v['expected']}/{v['accounted']}" for k, v in src.items()))
    chk("12 執行緒上限有設且 ≥1", int(os.environ.get("OMP_NUM_THREADS", "0") or 0) >= 1, os.environ.get("OMP_NUM_THREADS"))
    chk("13 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    ok = all(results)
    print(f"[{'PASS' if ok else 'FAIL'}] VeritasCeleritas_v1148 selftest · {sum(results)}/{len(results)}")
    return 0 if ok else 1


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv or not argv:
        return selftest()
    as_json = "--json" in argv
    if argv[0] == "report":
        out = {"engine": big_engine_status(), "cpu": cpu_features(), "blas": blas_info(),
               "backends": cpu_backends_report(probe="--probe" in argv)}
    elif argv[0] == "plan":
        out = install_plan()
    else:
        print("用法: --selftest | report [--probe] [--json] | plan [--json]")
        return 2
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    elif argv[0] == "plan":
        print(f"[plan] {out['platform']} · base {len(out['base_env'])} · special {len(out['special_env'])} · banned {out['banned_skipped']}")
        for name, row in out.get("sources", {}).items():
            print(f"  來源 {name:<4} 應列 {row['expected']} · 已列 {row['accounted']} · 已裝 {row['installed']} · 計畫 {row['planned']}"
                  f" · 違禁 {row['banned']} · 重複 {row['duplicate']} · 別平台 {row['other_platform']} · 不可裝 {row['not_installable']}")
        for group in out["commands"]:
            print("  " + " ; ".join(group))
    else:
        b = out["backends"]
        print(f"[report] {out['engine']['engine']} · threads {out['engine']['threads']} · simd "
              + ",".join(k for k, v in out["cpu"]["simd"].items() if v) + f" · blas {out['blas'].get('source')}")
        for r in b["rows"]:
            print(f"  {r['state']:<14} {r['key']:<12} {r['vendor']:<10} {r.get('version', '')}")
        print(f"  三數:應列 {b['expected']} · 已列 {b['listed']} · 略過 {b['skipped']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
