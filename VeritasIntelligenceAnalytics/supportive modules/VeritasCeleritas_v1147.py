#!/usr/bin/env python3
"""PC super accelerator: preserve v1145/v1144/Aegis v1653, add audited routes."""
from __future__ import annotations

SUPER_VERSION = "1.20.0"
LEGACY_FILE = "VeritasCeleritas_v1145.py"
RUNTIME_FILE = "via_accel_pc_v0100.py"

import importlib.util
import os
import sys
from pathlib import Path


def _load_pc_file(filename: str, name: str):
    path = Path(__file__).with_name(filename)
    existing = sys.modules.get(name)
    if existing is not None:
        if Path(existing.__file__).resolve() != path.resolve():
            raise ImportError("conflicting module identity: " + name)
        return existing
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    sys.modules[name] = result
    try:
        spec.loader.exec_module(result)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return result


PC = _load_pc_file(RUNTIME_FILE, "via_accel_pc_v0100")
AST_ADAPTER = _load_pc_file("via_pc_ast_v0100.py", "via_pc_ast_v0100")
LEGACY_BODY_SHA256 = "97996fa31e6d593ca7c3a9b3eb772c81c67802128018112a234b7d65fbe53607"


def _bounded_env(mode=None, *, also_set_vrn_flags=True):
    PC.configure()
    return {key: os.environ[key] for key in PC.THREAD_KEYS}


def _bounded_init(mode=None, silent=True):
    state = PC.configure()
    return {**state, "status": "initialized", "threads_cross": state["threads"],
            "loop_backend": "none", "env_vars": len(PC.THREAD_KEYS)}


def _load_bounded_legacy():
    name = "VeritasCeleritas_v1144_body"
    existing = sys.modules.get(name)
    if existing is not None:
        if not getattr(existing, "_VDF_PC_AST", {}).get("bounded_bootstrap"):
            raise ImportError("legacy accelerator already loaded without PC bounds; use a fresh process")
        return existing
    path = Path(__file__).with_name("VeritasCeleritas_v1144.py")
    spec = importlib.util.spec_from_file_location(name, path)
    body = importlib.util.module_from_spec(spec)
    sys.modules[name] = body
    replacements = {
        "thread_budget": "def thread_budget(mode=None, use_physical=True):\n    return _VDF_PC_BOUNDED_INIT().get('threads')\n",
        "thread_budget_cross": "def thread_budget_cross(mode=None):\n    return _VDF_PC_BOUNDED_INIT().get('threads')\n",
        "apply_thread_limits": "def apply_thread_limits(n):\n    return _VDF_PC_APPLY_LIMIT(n)\n",
        "apply_vrn_vds_max_accel": "def apply_vrn_vds_max_accel(mode=None, *, also_set_vrn_flags=True):\n    return _VDF_PC_BOUNDED_ENV(mode, also_set_vrn_flags=also_set_vrn_flags)\n",
        "cross_init": "def cross_init(mode=None, silent=False):\n    global _CROSS_INIT_DONE\n    _CROSS_INIT_DONE = True\n    return _VDF_PC_BOUNDED_INIT(mode, silent)\n",
    }
    try:
        AST_ADAPTER.execute_source(body, LEGACY_BODY_SHA256, paths=False, bodies=replacements,
                                   injected={"_VDF_PC_BOUNDED_ENV": _bounded_env, "_VDF_PC_BOUNDED_INIT": _bounded_init, "_VDF_PC_APPLY_LIMIT": PC.configure})
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return body



_PC_STATUS = PC.configure()
# During bootstrap the old optional support bridge would load the old pin,
# which would recursively load the same two bodies again. Temporarily block
# only that optional import; restore the caller's module state in all cases.
_MISSING_SUPPORT = object()
_saved_support = sys.modules.get("VIA_SuperAccel_Module", _MISSING_SUPPORT)
sys.modules["VIA_SuperAccel_Module"] = None
try:
    _BOUNDED_BODY = _load_bounded_legacy()
    LEGACY = _load_pc_file(LEGACY_FILE, "VeritasCeleritas_v1145_pc_prior")
finally:
    if _saved_support is _MISSING_SUPPORT:
        sys.modules.pop("VIA_SuperAccel_Module", None)
    else:
        sys.modules["VIA_SuperAccel_Module"] = _saved_support
NETWORK = LEGACY._NET
for _key, _value in vars(LEGACY).items():
    if not _key.startswith("_") and _key not in globals():
        globals()[_key] = _value
__version__ = SUPER_VERSION
ENGINE_VERSION = NETWORK.ENGINE_VERSION


def __getattr__(name):
    return getattr(LEGACY, name)


def cross_init(mode=None, silent=True) -> dict:
    """PC startup avoids legacy affinity/priority changes and eager ML imports."""
    _PC_STATUS.update(PC.configure())
    return dict(_PC_STATUS)


def cross_status() -> dict:
    return {**_PC_STATUS, "body": Path(__file__).name, "network_body": Path(NETWORK.__file__).name,
            "network_version": ENGINE_VERSION, "evidence": PC.evidence()}


def thread_budget(mode=None, *, use_physical=True):
    return PC.configure()["threads"]


def thread_budget_cross(mode=None):
    return PC.configure()["threads"]


def apply_thread_limits(n):
    return PC.configure(n)["threads"]


def set_thread_limit(n):
    return PC.configure(n)["threads"]


def recommend_threads(mode="balanced"):
    return PC.configure()["threads"]


def apply_vrn_vds_max_accel(mode=None, *, also_set_vrn_flags=True):
    return _bounded_env(mode, also_set_vrn_flags=also_set_vrn_flags)


def library_report(probe=False) -> dict:
    return PC.library_status(probe=probe)


def get_available_libs() -> dict:
    """Backward-compatible booleans: only verified imports are True."""
    return {r["module"]: r["state"] == "IMPORT_OK" for r in library_report()["rows"]}


def count_available_libs() -> int:
    return sum(get_available_libs().values())


def get_missing_libs() -> list:
    return [r["module"] for r in library_report()["rows"] if r["state"] in ("MISSING", "IMPORT_ERROR")]


def get_unprobed_libs() -> list:
    return [r["module"] for r in library_report()["rows"] if r["state"] == "UNPROBED"]


def capability_report() -> dict:
    """Verified imports; use library_report for missing/unprobed/platform states."""
    return get_available_libs()


def celeritas():
    cross_init()
    return sys.modules[__name__]


def accel_map(func, items, **kwargs):
    return PC.parallel_map(func, items, **kwargs)


def xmap(func, items, **kwargs):
    return PC.parallel_map(func, items, **kwargs)


def http_json(url, **kwargs):
    return PC.http_json(url, **kwargs)


def library_call(name, attribute, *args, **kwargs):
    return PC.library_call(name, attribute, *args, **kwargs)


def selftest() -> int:
    checks = {"initialized": cross_status()["initialized"],
              "super_version": __version__ == SUPER_VERSION,
              "network_1653": Path(NETWORK.__file__).name == "VeritasAegisNexus_v1653.py" and ENGINE_VERSION == "1.67.0",
              "order_and_duplicates": accel_map(lambda x: x + 1, [1, 1, 3]) == [2, 2, 4],
              "legacy_public_names": all(hasattr(sys.modules[__name__], k) for k in vars(LEGACY) if not k.startswith("_")),
              "no_talib": "talib" not in sys.modules}
    print(checks)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
