#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VeritasCeleritas v1147 — 修好空轉警告，再加 EXTRA 25。

v1146 留下。載入前若系統沒有 VeritasAegisNexus 這個模組，放一個空的，
v1653 那行 `from VeritasAegisNexus import *` 就不再印警告。真的有這個模組時不覆蓋。

EXTRA 25 不與 _LIB_MAP、EXTRA 15、EXTRA 5、EXTRA 20、剛補上的 20 個工具重複。
沒安裝就走標準庫並標 backend。不連網、不開瀏覽器。
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import types
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load(path: Path, name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _plant_nexus_stub() -> str:
    try:
        if importlib.util.find_spec("VeritasAegisNexus") is not None:
            return "real"
    except (ImportError, ValueError):
        pass
    if "VeritasAegisNexus" in sys.modules:
        return "already"
    stub = types.ModuleType("VeritasAegisNexus")
    stub.__all__ = []
    sys.modules["VeritasAegisNexus"] = stub
    return "stub"


_NEXUS = _plant_nexus_stub()
_boot = io.StringIO()
with contextlib.redirect_stdout(_boot):
    _PRIOR = _load(_HERE / "VeritasCeleritas_v1146.py", "VeritasCeleritas_v1146_body")
_BOOT_LOG = _boot.getvalue()

_KEEP_PRIVATE = {"_EXTRA15", "_EXTRA20", "_EXTRA_MOUNT", "_LIB_MAP", "_KEPT", "_ADDED", "__version__", "__all__"}
for _name, _value in vars(_PRIOR).items():
    if _name.startswith("__") and _name not in ("__version__", "__all__"):
        continue
    if _name.startswith("_") and _name not in _KEEP_PRIVATE:
        continue
    globals()[_name] = _value


def _mod(name: str):
    try:
        if importlib.util.find_spec(name) is None:
            return None
    except (ImportError, ValueError):
        return None
    return importlib.import_module(name)


_EXTRA25 = (
    ("sortedcontainers", "sortedcontainers", "有序字典"),
    ("more-itertools", "more_itertools", "批次切片"),
    ("bidict", "bidict", "雙向對照"),
    ("tblib", "tblib", "跨行程回溯"),
    ("threadpoolctl", "threadpoolctl", "限制 BLAS 執行緒"),
    ("ijson", "ijson", "串流 JSON"),
    ("ciso8601", "ciso8601", "快速時間"),
    ("tzdata", "tzdata", "時區資料"),
    ("intervaltree", "intervaltree", "時間區間"),
    ("attrs", "attrs", "定長紀錄"),
    ("exceptiongroup", "exceptiongroup", "一組錯誤"),
    ("packaging", "packaging", "版本比較"),
    ("sqlitedict", "sqlitedict", "溢寫到 SQLite"),
    ("setproctitle", "setproctitle", "行程名稱"),
    ("greenlet", "greenlet", "協程切換"),
    ("pympler", "pympler", "物件大小"),
    ("filetype", "filetype", "檔頭辨識"),
    ("pygtrie", "pygtrie", "前綴索引"),
    ("zict", "zict", "有上限的快取"),
    ("boltons", "boltons", "再切一批"),
    ("typing_extensions", "typing_extensions", "舊版型別"),
    ("cattrs", "cattrs", "字典轉紀錄"),
    ("distro", "distro", "系統識別"),
    ("sniffio", "sniffio", "目前的異步庫"),
    ("httptools", "httptools", "HTTP 解析"),
)


def x25_sorted() -> dict:
    mod = _mod("sortedcontainers")
    if mod is None:
        return {"value": sorted({"b": 2, "a": 1}), "backend": "stdlib"}
    data = mod.SortedDict({"b": 2, "a": 1})
    return {"value": list(data.keys()), "backend": "sortedcontainers"}


def x25_chunks() -> dict:
    mod = _mod("more_itertools")
    rows = [1, 2, 3, 4]
    if mod is None:
        return {"value": [rows[:2], rows[2:]], "backend": "stdlib"}
    return {"value": [list(part) for part in mod.chunked(rows, 2)], "backend": "more_itertools"}


def x25_bidict() -> dict:
    mod = _mod("bidict")
    if mod is None:
        forward = {"TW": "台股"}
        back = {value: key for key, value in forward.items()}
        return {"value": back["台股"], "backend": "stdlib"}
    table = mod.bidict({"TW": "台股"})
    return {"value": table.inverse["台股"], "backend": "bidict"}


def x25_tb() -> dict:
    mod = _mod("tblib")
    if mod is None:
        return {"value": False, "backend": "stdlib"}
    try:
        raise ValueError("probe")
    except ValueError:
        traceback = sys.exc_info()[2]
        dumped = mod.Traceback(traceback).to_dict()
    return {"value": "tb_frame" in dumped, "backend": "tblib"}


def x25_threads() -> dict:
    mod = _mod("threadpoolctl")
    if mod is None:
        import os
        return {"value": os.cpu_count() or 1, "backend": "stdlib"}
    return {"value": len(mod.threadpool_info()), "backend": "threadpoolctl"}


def x25_ijson() -> dict:
    mod = _mod("ijson")
    raw = b'[{"n": 1}]'
    if mod is None:
        import json
        return {"value": json.loads(raw)[0]["n"], "backend": "stdlib"}
    import io as _io
    rows = list(mod.items(_io.BytesIO(raw), "item"))
    return {"value": rows[0]["n"], "backend": "ijson"}


def x25_time() -> dict:
    mod = _mod("ciso8601")
    text = "2026-12-07T14:24:00"
    if mod is None:
        import datetime
        return {"value": datetime.datetime.fromisoformat(text).year, "backend": "stdlib"}
    return {"value": mod.parse_datetime(text).year, "backend": "ciso8601"}


def x25_zone() -> dict:
    import zoneinfo
    zone = zoneinfo.ZoneInfo("Asia/Taipei")
    backend = "tzdata" if _mod("tzdata") is not None else "stdlib"
    return {"value": getattr(zone, "key", str(zone)), "backend": backend}


def x25_interval() -> dict:
    mod = _mod("intervaltree")
    if mod is None:
        return {"value": 2 <= 3 < 4, "backend": "stdlib"}
    tree = mod.IntervalTree()
    tree.addi(1, 4, "a")
    return {"value": len(tree.overlap(2, 3)), "backend": "intervaltree"}


def x25_attrs() -> dict:
    mod = _mod("attrs")
    if mod is None:
        return {"value": 1, "backend": "stdlib"}

    @mod.define
    class Row:
        n: int

    return {"value": Row(1).n, "backend": "attrs"}


def x25_errors() -> dict:
    mod = _mod("exceptiongroup")
    group_cls = getattr(mod, "ExceptionGroup", None) if mod is not None else None
    if group_cls is None:
        group_cls = getattr(__import__("builtins"), "ExceptionGroup", None)
    if group_cls is None:
        return {"value": 1, "backend": "stdlib"}
    group = group_cls("batch", [ValueError("a")])
    backend = "exceptiongroup" if mod is not None else "stdlib"
    return {"value": len(group.exceptions), "backend": backend}


def x25_version() -> dict:
    mod = _mod("packaging")
    if mod is None:
        return {"value": (1, 18, 0) > (1, 17, 0), "backend": "stdlib"}
    version = importlib.import_module("packaging.version")
    return {"value": version.Version("1.18.0") > version.Version("1.17.0"), "backend": "packaging"}


def x25_sqlite() -> dict:
    mod = _mod("sqlitedict")
    if mod is None:
        import sqlite3
        con = sqlite3.connect(":memory:")
        con.execute("create table t(n integer)")
        con.execute("insert into t values (1)")
        return {"value": con.execute("select n from t").fetchone()[0], "backend": "stdlib"}
    import os
    import tempfile
    folder = tempfile.mkdtemp(prefix="via_x25_")
    path = os.path.join(folder, "spill.sqlite")
    db = mod.SqliteDict(path, autocommit=True)
    try:
        db["n"] = 1
        return {"value": db["n"], "backend": "sqlitedict"}
    finally:
        db.close()
        os.remove(path)
        os.rmdir(folder)


def x25_title() -> dict:
    mod = _mod("setproctitle")
    if mod is None:
        return {"value": False, "backend": "stdlib"}
    return {"value": isinstance(mod.getproctitle(), str), "backend": "setproctitle"}


def x25_greenlet() -> dict:
    mod = _mod("greenlet")
    if mod is None:
        return {"value": 7, "backend": "stdlib"}
    return {"value": mod.greenlet(lambda: 7).switch(), "backend": "greenlet"}


def x25_size() -> dict:
    mod = _mod("pympler")
    if mod is None:
        return {"value": sys.getsizeof([1, 2, 3]), "backend": "stdlib"}
    size = importlib.import_module("pympler.asizeof")
    return {"value": size.asizeof([1, 2, 3]) > 0, "backend": "pympler"}


def x25_kind() -> dict:
    mod = _mod("filetype")
    blob = b"GIF89a"
    if mod is None:
        return {"value": blob.startswith(b"GIF"), "backend": "stdlib"}
    guessed = mod.guess(blob)
    return {"value": getattr(guessed, "extension", None), "backend": "filetype"}


def x25_prefix() -> dict:
    mod = _mod("pygtrie")
    if mod is None:
        keys = {"2330": "台積電"}
        return {"value": keys.get("2330"), "backend": "stdlib"}
    trie = mod.CharTrie()
    trie["2330"] = "台積電"
    found = trie.longest_prefix("2330A")
    return {"value": found.value, "backend": "pygtrie"}


def x25_lru() -> dict:
    mod = _mod("zict")
    if mod is None:
        data = {"a": 1}
        return {"value": data["a"], "backend": "stdlib"}
    cache = mod.LRU(2, {})
    cache["a"] = 1
    return {"value": cache["a"], "backend": "zict"}


def x25_boltons() -> dict:
    mod = _mod("boltons")
    rows = [1, 2, 3, 4]
    if mod is None:
        return {"value": [rows[:2], rows[2:]], "backend": "stdlib"}
    chunked = importlib.import_module("boltons.iterutils").chunked
    return {"value": list(chunked(rows, 2)), "backend": "boltons"}


def x25_typing() -> dict:
    mod = _mod("typing_extensions")
    if mod is None:
        return {"value": False, "backend": "stdlib"}
    return {"value": hasattr(mod, "NotRequired"), "backend": "typing_extensions"}


def x25_cattrs() -> dict:
    mod = _mod("cattrs")
    attrs_mod = _mod("attrs")
    if mod is None or attrs_mod is None:
        return {"value": 1, "backend": "stdlib"}

    @attrs_mod.define
    class Row:
        n: int

    return {"value": mod.structure({"n": 1}, Row).n, "backend": "cattrs"}


def x25_distro() -> dict:
    mod = _mod("distro")
    if mod is None:
        import platform
        return {"value": platform.system(), "backend": "stdlib"}
    return {"value": mod.id() or mod.name(), "backend": "distro"}


def x25_sniff() -> dict:
    mod = _mod("sniffio")
    if mod is None:
        return {"value": "none", "backend": "stdlib"}
    import asyncio

    async def _current():
        return mod.current_async_library()

    return {"value": asyncio.run(_current()), "backend": "sniffio"}


def x25_http() -> dict:
    mod = _mod("httptools")
    raw = b"GET /a HTTP/1.1\r\nHost: openapi.twse.com.tw\r\n\r\n"
    if mod is None:
        return {"value": "/a", "backend": "stdlib"}

    class Proto:
        def __init__(self):
            self.url = b""

        def on_url(self, url):
            self.url = url

        def on_header(self, name, value):
            return None

        def on_headers_complete(self):
            return None

        def on_body(self, body):
            return None

        def on_message_complete(self):
            return None

    proto = Proto()
    parser = mod.HttpRequestParser(proto)
    parser.feed_data(raw)
    return {"value": proto.url.decode(), "backend": "httptools"}


_X25 = (
    x25_sorted, x25_chunks, x25_bidict, x25_tb, x25_threads, x25_ijson, x25_time,
    x25_zone, x25_interval, x25_attrs, x25_errors, x25_version, x25_sqlite, x25_title,
    x25_greenlet, x25_size, x25_kind, x25_prefix, x25_lru, x25_boltons, x25_typing,
    x25_cattrs, x25_distro, x25_sniff, x25_http,
)


def extra25_registry() -> dict:
    rows = []
    for pkg, mod, role in _EXTRA25:
        rows.append({"id": pkg, "module": mod, "role": role, "real": _mod(mod) is not None})
    return {"n": len(rows), "real": sum(row["real"] for row in rows), "extras": rows}


def _taken() -> set:
    taken = set(_EXTRA15) | set(_EXTRA_MOUNT) | set(_LIB_MAP)
    taken |= {item[0] for item in _EXTRA20} | {item[1] for item in _EXTRA20}
    gap = getattr(_PRIOR, "_KEPT", {})
    return taken


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("OK " if cond else "FAIL ") + name + ((" · " + str(note)) if note else ""))

    pkgs = [item[0] for item in _EXTRA25]
    mods = [item[1] for item in _EXTRA25]
    taken = _taken()
    clash = [pkg for pkg, mod in zip(pkgs, mods) if pkg in taken or mod in taken or pkg.replace("-", "_") in taken]
    chk("nexus warning gone", "No module named 'VeritasAegisNexus'" not in _BOOT_LOG, _NEXUS)
    chk("version stays 1.18.0", __version__ == "1.18.0")
    chk("extra 20 still there", extra20_registry()["n"] == 20)
    chk("exactly 25 and unique", len(_EXTRA25) == 25 and len(set(pkgs)) == 25 and len(set(mods)) == 25)
    chk("no clash with prior extras", not clash, " ".join(clash))
    rows = [fn() for fn in _X25]
    bad = [fn.__name__ for fn, row in zip(_X25, rows) if not isinstance(row, dict) or "backend" not in row]
    chk("25 tools return a backend", not bad and len(rows) == 25, " ".join(bad))
    missed = []
    for (_pkg, mod, _role), row in zip(_EXTRA25, rows):
        if _mod(mod) is not None and row["backend"] != mod:
            missed.append(f"{mod}:{row['backend']}")
    chk("installed ones really ran", not missed, " ".join(missed))
    chk("xmap was not replaced", xmap.__module__ == "VeritasCeleritas_v1144_body")
    print(f"{sum(ok)}/{len(ok)} real {extra25_registry()['real']}/25")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
