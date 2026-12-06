#!/usr/bin/env python3
"""PC super accelerator: preserve v1145/v1144/Aegis v1653, add audited routes."""
from __future__ import annotations

SUPER_VERSION = "1.19.0"
LEGACY_FILE = "VeritasCeleritas_v1145.py"
RUNTIME_FILE = "via_accel_pc_v0100.py"

import importlib.util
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
_PC_STATUS = PC.configure()
# During bootstrap the old optional support bridge would load the old pin,
# which would recursively load the same two bodies again. Temporarily block
# only that optional import; restore the caller's module state in all cases.
_MISSING_SUPPORT = object()
_saved_support = sys.modules.get("VIA_SuperAccel_Module", _MISSING_SUPPORT)
sys.modules["VIA_SuperAccel_Module"] = None
try:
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
