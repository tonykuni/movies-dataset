"""Selected compute and decoding functions from the SHA-bound upstream sources."""

from __future__ import annotations

import re

from typing import Any, Dict, Iterable, List


def safe_get_dict(d: Dict, *keys, default=None) -> Any:
    """VIS-SA-FNC-000034 · DOMAIN:UTIL · T01 Lazy-Eval safe nested get"""
    cur = d
    for k in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k, default)
        if cur is default:
            return default
    return cur


def ensure_positive(value, default: int = 1):
    """VIS-SA-FNC-000037 · DOMAIN:UTIL"""
    try:
        return value if value > 0 else default
    except Exception:
        return default


def safe_hasattr(obj, name):
    """Safe hasattr"""
    if obj is None:
        return False
    try:
        return hasattr(obj, name)
    except:
        return False


def chunk_list(items: List[Any], chunk_size: int) -> List[List[Any]]:
    if chunk_size <= 0:
        chunk_size = 1
    return [items[i : i + chunk_size] for i in range(0, len(items), chunk_size)]


def dedupe_preserve_order(items: Iterable[Any]) -> List[Any]:
    seen: set = set()
    out: List[Any] = []
    for item in items:
        key = repr(item)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out


MOJIBAKE_CODECS = (
    "ptcp154",
    "cp1251",
    "cp1256",
    "cp1252",
    "latin-1",
    "koi8_r",
    "cp866",
    "cp1253",
    "cp1254",
    "cp1255",
    "cp1257",
    "mac_roman",
)

_CJK = re.compile(r"[㐀-鿿豈-﫿]")


def unmojibake_str(s):
    """單一字串:原本沒有中日韓字、照某個單位元組字集編回位元組後是合法 UTF-8 且出現中日韓字 → 回 (正字, 字集);否則 (原字, None)。"""
    if not isinstance(s, str) or not s or _CJK.search(s) or s.isascii():
        return s, None
    for enc in MOJIBAKE_CODECS:
        try:
            fixed = s.encode(enc).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        if _CJK.search(fixed):
            return fixed, enc
    return s, None


def unmojibake_deep(obj, hits=None):
    """JSON 結構逐字串反解;hits 記 {字集: 次數}。"""
    hits = {} if hits is None else hits
    if isinstance(obj, str):
        fixed, enc = unmojibake_str(obj)
        if enc:
            hits[enc] = hits.get(enc, 0) + 1
        return fixed
    if isinstance(obj, list):
        return [unmojibake_deep(x, hits) for x in obj]
    if isinstance(obj, dict):
        return {
            unmojibake_deep(k, hits): unmojibake_deep(v, hits) for k, v in obj.items()
        }
    return obj


import collections
import statistics
import threading


def safe_getattr(obj, *attrs, default=None) -> Any:
    """VIS-SA-FNC-000035 · DOMAIN:UTIL"""
    cur = obj
    for a in attrs:
        try:
            cur = getattr(cur, a)
        except AttributeError:
            return default
    return cur


def ensure_type(value, t, default=None):
    """VIS-SA-FNC-000036 · DOMAIN:UTIL"""
    return value if isinstance(value, t) else default


def ensure_nonempty(value, default=None):
    """VIS-SA-FNC-000038 · DOMAIN:UTIL"""
    try:
        return value if len(value) > 0 else default
    except Exception:
        return default


class LRUCache:
    """VIS-SA-CLS-000009 · DOMAIN:UTIL · M03/M37"""

    def __init__(self, maxsize: int = 1024):
        self._d: collections.OrderedDict = collections.OrderedDict()
        self._n = maxsize
        self._lock = threading.RLock()
        self._hits = self._misses = 0

    def get(self, key, default=None):
        with self._lock:
            if key in self._d:
                self._d.move_to_end(key)
                self._hits += 1
                return self._d[key]
            self._misses += 1
            return default

    def set(self, key, value):
        with self._lock:
            self._d[key] = value
            self._d.move_to_end(key)
            while len(self._d) > self._n:
                self._d.popitem(last=False)

    def delete(self, key):
        with self._lock:
            self._d.pop(key, None)

    def clear(self):
        with self._lock:
            self._d.clear()

    def stats(self) -> Dict:
        return {
            "size": len(self._d),
            "hits": self._hits,
            "misses": self._misses,
            "maxsize": self._n,
        }


class KPITracker:
    """VIS-SA-CLS-000013 · DOMAIN:UTIL"""

    def __init__(self):
        self._data: Dict[str, List[float]] = collections.defaultdict(list)
        self._lock = threading.Lock()

    def record(self, name: str, value: float):
        with self._lock:
            self._data[name].append(value)

    def get_stats(self, name: str) -> Dict:
        with self._lock:
            vals = list(self._data.get(name, []))
        if not vals:
            return {}
        return {
            "count": len(vals),
            "mean": statistics.mean(vals),
            "min": min(vals),
            "max": max(vals),
            "stdev": statistics.stdev(vals) if len(vals) > 1 else 0.0,
        }

    def summary(self) -> Dict:
        return {k: self.get_stats(k) for k in self._data}

    def clear(self):
        self._data.clear()
