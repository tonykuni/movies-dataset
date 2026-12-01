#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF SystemManager v0214 — 薄尾(v0213 以前一字不動):每個動作開頭的橋覆蓋掃描改成「內容雜湊快取」—— 快 · 不再噴 SyntaxWarning

桌機 2026-12-01 實錄:`VDF_SystemManager parquet align / sync / status` 每一支開頭都印三行
  <unknown>:11: SyntaxWarning: invalid escape sequence '\V'(VDF_MDL011_AkshareFetcher_v0100)
  <unknown>:635: SyntaxWarning: invalid escape sequence '\]'(VDF_MDL013_ActivateVDF_v0101)
  <unknown>:6: SyntaxWarning: invalid escape sequence '\o'(VDF_SystemManager_v0155)
容器量測(cProfile):任何動詞進來,v0184 main → em_auto → v0185 em_register → decorate → bridge_scan 對 538 支 VDF 檔逐支
ast.parse + ast.walk(約 4.7 秒;parquet status 直叫資料平面 1.2 秒、經管理器 5.8 秒)。三行警告就是這一步解析那三支舊檔
(文件字串裡的 Windows 路徑;已發布、凍結,不改原檔)。
本版只換 bridge_scan 一個名字(前版鏈上所有指到它的地方一起換):
  · 結果照 v0185 原函式算,以「檔案內容 SHA-256 + 掃描器指紋(v0185 檔的雜湊)」為鍵存快取;內容一變就重算,結果逐欄相同。
  · 快取檔在本機 LOCALAPPDATA(沒有就系統 TEMP)\VIA_cache\vdf_bridge_scan.json(env VIA_VDF_SCAN_CACHE 可改);
    只存雜湊與掃描結果(布林 · 版號 · 網路庫名),不存原始碼、不存路徑、不入倉、不入湖。
    寫入用唯一暫存檔名 + 原子換檔(多道同時跑也不會寫壞);只留本輪用到的鍵。
  · 真的要解析的時候(快取沒命中)才 ast.parse,並只在那一步把「invalid escape sequence」這一類 SyntaxWarning 靜音;
    三支舊檔的寫法照實列在 ESCAPE_NOTED,不改檔。
  · VIA_VDF_SCAN_CACHE=off → 照 v0213 每次重掃(對照用)。
其餘動詞原樣轉交 v0213。不碰 TA-Lib · 不設同意閘 · 不改別的系統的檔。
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

# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(VDF 全導入令;惰性載入=import 時零網路、零行為變更) =====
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
except Exception:  # noqa: BLE001
    VIA_NET_TOOL_PATH = None
# ===== [VIA:NET-BRIDGE:END] =====

import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


import atexit
import gc
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

VERSION = "v0214"
STEM = "VDF_SystemManager"
TAG = f"VDF_SystemManager {VERSION}"
HERE = Path(__file__).resolve().parent
ESCAPE_NOTED = ("VDF_MDL011_AkshareFetcher_v0100.py:11 '\\V'", "VDF_MDL013_ActivateVDF_v0101.py:635 '\\]'",
                "VDF_SystemManager_v0155.py:6 '\\o'")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
with warnings.catch_warnings():
    warnings.filterwarnings("ignore", category=SyntaxWarning, message="invalid escape sequence")
    _spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_{VERSION}", PRIOR_PATH)
    PRIOR = importlib.util.module_from_spec(_spec)                 # v0213
    sys.modules[_spec.name] = PRIOR
    _spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


_ORIG_SCAN = PRIOR.bridge_scan                                     # v0185 原函式(經前版鏈 TAILAPI 取,不寫死檔名)
_SCANNER_ID = hashlib.sha256(Path(_ORIG_SCAN.__code__.co_filename).read_bytes()).hexdigest()[:16]


def cache_path() -> Path | None:
    v = os.environ.get("VIA_VDF_SCAN_CACHE", "")
    if v.lower() == "off":
        return None
    if v:
        return Path(v)
    return Path(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()) / "VIA_cache" / "vdf_bridge_scan.json"


_CACHE = {"path": None, "data": None, "used": {}, "hits": 0, "misses": 0, "dirty": False}


def _load():
    if _CACHE["data"] is not None:
        return _CACHE["data"]
    p = cache_path()
    _CACHE["path"], _CACHE["data"] = p, {}
    if p is not None and p.is_file():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if d.get("scanner") == _SCANNER_ID and isinstance(d.get("items"), dict):
                _CACHE["data"] = d["items"]
        except (OSError, ValueError) as exc:                       # 壞檔 / 讀不到:照實記,這輪從空快取重算(結果不受影響)
            _CACHE["load_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:120])
    return _CACHE["data"]


def _copy(r: dict) -> dict:
    return {k: (list(v) if isinstance(v, list) else v) for k, v in r.items()}


def bridge_scan(text: str) -> dict:
    """同 v0185 bridge_scan(結果逐欄相同);以內容雜湊快取。"""
    data = _load()
    if _CACHE["path"] is None:
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=SyntaxWarning, message="invalid escape sequence")
            return _ORIG_SCAN(text)
    key = hashlib.sha256(text.encode("utf-8", "surrogatepass")).hexdigest()
    hit = data.get(key)
    if hit is not None:
        _CACHE["hits"] += 1
        _CACHE["used"][key] = hit
        return _copy(hit)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=SyntaxWarning, message="invalid escape sequence")
        r = _ORIG_SCAN(text)
    _CACHE["misses"] += 1
    _CACHE["dirty"] = True
    data[key] = _CACHE["used"][key] = _copy(r)
    return r


def save() -> str | None:
    """只存本輪用到的鍵;唯一暫存檔名 + 原子換檔。回錯誤字串或 None。"""
    p = _CACHE["path"]
    if p is None or not (_CACHE["dirty"] or set(_CACHE["used"]) != set(_CACHE["data"] or {})) or not _CACHE["used"]:
        return None
    tmp = None
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(prefix=p.name + ".", suffix=".tmp", dir=str(p.parent))
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"scanner": _SCANNER_ID, "items": _CACHE["used"]}, fh, ensure_ascii=False)
        os.replace(tmp, p)
        _CACHE["dirty"] = False
        return None
    except OSError as exc:
        if tmp:
            Path(tmp).unlink(missing_ok=True)
        return "%s: %s" % (type(exc).__name__, exc)


def _swap_everywhere(old, new) -> int:
    n = 0
    for ref in gc.get_referrers(old):
        if isinstance(ref, dict) and "__name__" in ref and ref is not globals():
            for k, v in list(ref.items()):
                if v is old:
                    ref[k] = new
                    n += 1
    return n


PATCHED = _swap_everywhere(_ORIG_SCAN, bridge_scan)
atexit.register(save)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(a)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存快取;不讀本機快取)===" % TAG, flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器 · 網路工具橋在且執行時載到 · 零 TA-Lib · 不設同意閘 · 不含本機路徑", VIA_ACCEL is not None and VIA_NET_TOOL_PATH is not None
        and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M) and "C:\\Users\\" + "tonyk" not in src)
    chk("② 前版鏈上指到 v0185 bridge_scan 的地方都換成快取版(TAILAPI 取到的也是)· 本檔留著原函式", PATCHED >= 1
        and PRIOR.bridge_scan is bridge_scan and _ORIG_SCAN.__globals__.get("bridge_scan") is bridge_scan
        and _ORIG_SCAN is not bridge_scan and _ORIG_SCAN.__name__ == "bridge_scan", PATCHED)
    saved = dict(_CACHE)
    old_env = os.environ.get("VIA_VDF_SCAN_CACHE")
    with tempfile.TemporaryDirectory(prefix="vdf214_") as td:
        os.environ["VIA_VDF_SCAN_CACHE"] = str(Path(td) / "c.json")
        try:
            _CACHE.update(path=None, data=None, used={}, hits=0, misses=0, dirty=False)
            names = [n.split(":")[0] for n in ESCAPE_NOTED]
            files = [HERE / n for n in names if (HERE / n).is_file()] + sorted(HERE.glob("VDF_MDL0*.py"))[:30]
            texts = [f.read_text(encoding="utf-8", errors="replace") for f in files]
            with warnings.catch_warnings(record=True) as w:
                warnings.simplefilter("always")
                first = [bridge_scan(t) for t in texts]
            syn = [x for x in w if issubclass(x.category, SyntaxWarning)]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                ref = [_ORIG_SCAN(t) for t in texts]
            chk("③ 沒命中:結果與 v0185 原函式逐欄相同(%d 支,含三支舊檔)" % len(texts), first == ref and _CACHE["misses"] == len(set(
                hashlib.sha256(t.encode("utf-8", "surrogatepass")).hexdigest() for t in texts)))
            chk("④ 解析三支舊檔時不再噴 invalid escape sequence 的 SyntaxWarning", len(names) == 3 and not syn, [str(x.message) for x in syn][:3])
            e = save()
            body = json.loads((Path(td) / "c.json").read_text(encoding="utf-8"))
            leak = any(str(f) in json.dumps(body) or "import " in json.dumps(body) for f in files[:5])
            chk("⑤ 快取寫成功:只有雜湊鍵與掃描結果(沒有原始碼 · 沒有路徑)· 唯一暫存檔已換名", e is None and body.get("scanner") == _SCANNER_ID
                and len(body["items"]) == _CACHE["misses"] and not leak and not list(Path(td).glob("*.tmp")), e)
            _CACHE.update(path=None, data=None, used={}, hits=0, misses=0, dirty=False)
            second = [bridge_scan(t) for t in texts]
            chk("⑥ 新行程讀快取:全部命中 · 結果相同 · 回傳的是副本(改它不污染快取)", second == ref and _CACHE["misses"] == 0
                and _CACHE["hits"] == len(texts) and (second[0].get("net_libs").append("x") or bridge_scan(texts[0]) == ref[0]))
            changed = texts[0] + "\nimport socket\n"
            r = bridge_scan(changed)
            chk("⑦ 內容一變就重算(雜湊不同 → 不用舊結果)", _CACHE["misses"] == 1 and r == _ORIG_SCAN(changed))
            os.environ["VIA_VDF_SCAN_CACHE"] = "off"
            _CACHE.update(path=None, data=None, used={}, hits=0, misses=0, dirty=False)
            chk("⑧ VIA_VDF_SCAN_CACHE=off → 不讀不寫快取,照原函式算", bridge_scan(texts[1]) == ref[1] and cache_path() is None and save() is None)
        finally:
            if old_env is None:
                os.environ.pop("VIA_VDF_SCAN_CACHE", None)
            else:
                os.environ["VIA_VDF_SCAN_CACHE"] = old_env
            _CACHE.clear()
            _CACHE.update(saved)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑨ 前版 v0213 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    pr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                        timeout=1800, env=dict(os.environ, PYTHONWARNINGS="ignore::SyntaxWarning"))
    last = [ln for ln in pr.stdout.splitlines() if ln.startswith("[計]")]
    chk("⑩ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, pr.returncode == 0, (last[-1:] or pr.stdout[-300:]))
    good = all(ok)
    print("[計] %s 自測 %d/%d %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
