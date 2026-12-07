#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VeritasCeleritas v1149 — 唯一加速器 · 兩條線併成一支(VTK 那條併回 supportive;功能只增不減)

操作員 2026-12-07:「同一功能新舊整併為一側」「無誤工具只增不減但去重」「AST 導入最新加速器」「裡面有個加速器看一起合併」。

兩條線同版號不同內容,在本檔合成一支:
  supportive 線:v1144 → v1145(+ AegisNexus v1653)→ v1146 → v1147(PC 有界)→ v1148(唯一大引擎,鎖冊現役)
  VTK 線(2026-12-07 0881c8df4 · 3ec13f4bb):v1144 → v1146'(+ AegisNexus v1655:補寫 20 個網路功能)
                                            → v1147'(空轉警告修好 + EXTRA 25 個本機免費件)
本檔 = v1148 一字不動當底,再加 VTK 線多出來的三樣:
  1. 載入前先放空的 VeritasAegisNexus 模組(系統真有就不蓋),v1653 那行 `from VeritasAegisNexus import *`
     不再印「No module named」;開機訊息照樣轉到 stderr,不吞。
  2. AegisNexus v1655 的 20 個網路功能(net_hyperlink … net_selectolax · gap_report);兩邊同名時留加速器那一個。
     複本在 network/merge_parts/AccelNetParts_v0100.py(不叫 VeritasAegisNexus,免得舊載入器 / 元件冊把它當網路家族尾版)。
  3. EXTRA 25(sortedcontainers … httptools):原文照抄 VTK v1147',不跟 _LIB_MAP · EXTRA 15 / 5 / 20 重複;
     沒裝就走標準庫並標 backend。不連網、不開瀏覽器。
VTK 夾裡的檔一字不動(VTK 自己的冊與夾)。前版 v1148 以下一字不動。

  python3 VeritasCeleritas_v1149.py --selftest
  python3 VeritasCeleritas_v1149.py merge [--json]       # 兩條線合併狀態
  python3 VeritasCeleritas_v1149.py report|plan [...]    # 轉給 v1148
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

import contextlib
import importlib
import importlib.util
import io
import json
import sys
import types
from pathlib import Path

VERSION = "v1149"
BIG_ENGINE_VERSION = "1.22.0"
_HERE = Path(__file__).resolve().parent
_ME = int(VERSION[1:])
PRIOR_PATH = max((p for p in _HERE.glob("VeritasCeleritas_v[0-9][0-9][0-9][0-9].py") if int(p.stem[-4:]) < _ME),
                 key=lambda p: int(p.stem[-4:]))
_NET_DIR = _HERE / "network" / "merge_parts"       # VTK 線 AegisNexus v1655 的複本,改名 AccelNetParts(不進網路家族:
                                                   # 舊載入器與元件冊都取 VeritasAegisNexus 最新版號,同名會繞過鎖冊的 v1653)
_NETS = sorted(_NET_DIR.glob("AccelNetParts_v[0-9][0-9][0-9][0-9].py"), key=lambda p: int(p.stem[-4:]))
NET_FILE = _NETS[-1].name if _NETS else "AccelNetParts_v0100.py"


def _load(path: Path, name: str):
    existing = sys.modules.get(name)
    if existing is not None:
        if Path(existing.__file__).resolve() != path.resolve():
            raise ImportError("conflicting module identity: " + name)
        return existing
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    try:
        spec.loader.exec_module(mod)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return mod


def _plant_nexus_stub() -> str:
    """系統沒有 VeritasAegisNexus 這個模組時放一個空的;真的有就不蓋(VTK v1147' 原法)。"""
    try:
        found = importlib.util.find_spec("VeritasAegisNexus") is not None
    except (ImportError, ValueError):
        found = False                                 # 找不到 = 沒有真的模組,往下放空的
    if found:
        return "real"
    if "VeritasAegisNexus" in sys.modules:
        return "already"
    stub = types.ModuleType("VeritasAegisNexus")
    stub.__all__ = []
    sys.modules["VeritasAegisNexus"] = stub
    return "stub"


_NEXUS = _plant_nexus_stub()
_boot_out, _boot_err = io.StringIO(), io.StringIO()
with contextlib.redirect_stdout(_boot_out), contextlib.redirect_stderr(_boot_err):
    _PRIOR = _load(PRIOR_PATH, PRIOR_PATH.stem + "_tail")
_BOOT_LOG = _boot_out.getvalue() + _boot_err.getvalue()
if _BOOT_LOG.strip():
    sys.stderr.write(_BOOT_LOG)                       # 前版開機訊息照樣給 stderr:stdout 只留給呼叫端

for _key, _value in vars(_PRIOR).items():
    if not _key.startswith("__") and _key not in globals():
        globals()[_key] = _value


def __getattr__(name):
    """v1148 以前每一個名字(含私名、經它的 __getattr__ 轉的)都從這裡拿得到:只增不減。"""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(_PRIOR, name)


_LIB_MAP = getattr(_PRIOR, "_LIB_MAP")            # 載入器與控管叫的名字(工具啟用閘用語法樹找它,要明寫在頂層)
for _key in ("_EXTRA15", "_EXTRA20", "_EXTRA_MOUNT", "xmap", "accel_map", "extra20_registry"):
    if _key not in globals():                      # 本檔函式直接用到的名字:裸名不經 __getattr__,這裡先綁好
        globals()[_key] = getattr(_PRIOR, _key)


def _has(name: str) -> bool:
    if name in globals():
        return True
    try:
        getattr(_PRIOR, name)
        return True
    except AttributeError:
        return False


# ── 2. AegisNexus v1655 的網路功能(兩邊同名留加速器那一個)────────────────────────
_NET_PATH = _NET_DIR / NET_FILE
_NET = None
NET_ERROR = ""
_ADDED_NET: list = []
_KEPT_NET: dict = {}
if _NET_PATH.is_file():
    try:
        _NET = _load(_NET_PATH, _NET_PATH.stem + "_body")
    except Exception as _exc:  # noqa: BLE001 - 照實記下,merge_status 與自測會亮出來
        NET_ERROR = f"{type(_exc).__name__}: {_exc}"
else:
    NET_ERROR = "找不到 " + _NET_PATH.as_posix()
if _NET is not None:
    for _name, _value in vars(_NET).items():
        if _name.startswith("_") or _name in ("selftest", "main"):
            continue
        if _has(_name):
            _KEPT_NET[_name] = _name
            continue
        globals()[_name] = _value
        _ADDED_NET.append(_name)


# ── 3. EXTRA 25(原文照抄 VTK v1147')────────────────────────────────────────────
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


__version__ = BIG_ENGINE_VERSION
SUPER_VERSION = BIG_ENGINE_VERSION
PRIOR_VERSION = getattr(_PRIOR, "BIG_ENGINE_VERSION", "")


def merge_status() -> dict:
    """兩條線合併狀態:每一項照實,沒載到就寫沒載到。"""
    reg = extra25_registry()
    return {"version": VERSION, "engine": BIG_ENGINE_VERSION, "prior": PRIOR_PATH.name, "prior_engine": PRIOR_VERSION,
            "nexus": _NEXUS, "nexus_warning": "No module named 'VeritasAegisNexus'" in _BOOT_LOG,
            "network": NET_FILE if _NET is not None else None, "network_error": NET_ERROR,
            "network_added": sorted(_ADDED_NET), "network_kept": sorted(_KEPT_NET),
            "extra25": {"n": reg["n"], "real": reg["real"]},
            "accel_bridge": VIA_ACCEL is not None}


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}" + (f" · {note}" if note != "" else ""))

    print(f"=== VeritasCeleritas {VERSION} 自測 ===")
    with contextlib.redirect_stdout(io.StringIO()) as _o:
        prior_rc = _PRIOR.selftest()
    chk("⓪ 前版 v1148 自測全過(底一字不動)", prior_rc == 0, (_o.getvalue().strip().splitlines() or [""])[-1][:80])
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 空轉警告不再出現(No module named 'VeritasAegisNexus')",
        "No module named 'VeritasAegisNexus'" not in _BOOT_LOG, _NEXUS)
    net_names = [n for n in getattr(_NET, "__dict__", {}) if n.startswith("net_") or n == "gap_report"]
    missing_net = [n for n in net_names if not _has(n)]
    chk("③ AegisNexus v1655 載到,寫進去的網路功能都拿得到", _NET is not None and len(net_names) >= 21 and not missing_net,
        NET_ERROR or f"{len(net_names)} 個 · 新增 {len(_ADDED_NET)} · 同名留加速器 {len(_KEPT_NET)}")
    kept_bad = [n for n in _KEPT_NET if n in vars(_NET) and globals().get(n, getattr(_PRIOR, n, None)) is vars(_NET)[n]
                and getattr(_PRIOR, n, None) is not vars(_NET)[n]]
    chk("④ 同名時留加速器那一個(沒被網路工具蓋掉)", not kept_bad, " ".join(kept_bad))
    pkgs, mods = [i[0] for i in _EXTRA25], [i[1] for i in _EXTRA25]
    taken = _taken()
    clash = [p for p, m in zip(pkgs, mods) if p in taken or m in taken or p.replace("-", "_") in taken]
    chk("⑤ EXTRA 25 剛好 25 個、不重複、不跟前面的件撞名", len(_EXTRA25) == 25 and len(set(pkgs)) == 25
        and len(set(mods)) == 25 and not clash, " ".join(clash))
    rows = [fn() for fn in _X25]
    bad = [fn.__name__ for fn, row in zip(_X25, rows) if not isinstance(row, dict) or "backend" not in row]
    chk("⑥ 25 個功能都回 backend", not bad and len(rows) == 25, " ".join(bad))
    missed = [f"{m}:{row['backend']}" for (_p, m, _r), row in zip(_EXTRA25, rows) if _mod(m) is not None and row["backend"] != m]
    chk("⑦ 有裝的真的走到那個件", not missed, " ".join(missed))
    chk("⑧ xmap · accel_map · extra20_registry 仍是前版那一個", xmap is getattr(_PRIOR, "xmap")
        and accel_map is getattr(_PRIOR, "accel_map") and extra20_registry()["n"] == 20)
    gone = [n for n in dir(_PRIOR) if not n.startswith("__") and not _has(n)]
    chk("⑨ 前版每個名字都還在(只增不減)", not gone, " ".join(gone[:5]))
    chk("⑩ 版本 1.22.0 · merge 狀態可序列化", __version__ == "1.22.0" and json.dumps(merge_status(), ensure_ascii=False))
    print(f"[計] VeritasCeleritas {VERSION} {sum(ok)}/{len(ok)} · EXTRA25 real {extra25_registry()['real']}/25")
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["merge"]:
        st = merge_status()
        if "--json" in a:
            print(json.dumps(st, ensure_ascii=False, indent=1))
        else:
            print(f"[VeritasCeleritas {VERSION}] 底 {st['prior']} · 網路 {st['network']} 新增 {len(st['network_added'])} · "
                  f"同名留加速器 {len(st['network_kept'])} · EXTRA25 real {st['extra25']['real']}/25 · nexus {st['nexus']}")
        return 0 if st["network"] and not st["nexus_warning"] else 1
    return _PRIOR.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
