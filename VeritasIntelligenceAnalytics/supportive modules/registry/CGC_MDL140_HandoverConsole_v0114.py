#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL140_HandoverConsole v0114 — 薄尾(v0100–v0113 一字不動):交接檢查加速(結果一字不變)

操作員 2026-11-29:「速度要更快」。遙測(VCGC-REQ299)量到 VCGC launch 最慢的是 test --quick 的 V-handoff-check(60s),
  它幾乎全耗在本引擎 check;cProfile(容器 · 113s 剖析版):
  ① v0113 Tree.tail(fam) / Tree.locate(stem) 每次都把整棵 ~2.5 萬支 .py 的清單逐支做 Path(f).stem + 正則
     (一次 check 叫 ~800 次 → ~420 萬個 Path 物件,約 70s)
  ② v0101 / v0105 的 sha(path) 同一支檔被重算 ~7 萬次(約 15s)
本版:
  ① Tree 第一次用時建索引(家族 → 最大版號;stem → 檔;家族 → 帶 _vNNNN 的檔),之後查表;回傳的清單順序照原本的檔案順序。
     判法與 v0113 完全相同:tail = stem 恰為「家族_v四碼」的最大版號;locate = stem 相等或恰為「stem_v四碼」。
  ② sha 加行程內快取:鍵 = (絕對路徑, 修改時間 ns, 大小);檔有寫過 → 鍵變了就重算(證據檔 · 日誌照樣重算)。
自測:同一棵真樹上,新舊 tail / locate 對上百個家族與 stem 逐一相等;快取 sha = 原 sha;check 的輸出 JSON 與 v0113 一字不差;前版自測照過。
動詞照前版(check · checkpoint · test · daily · --selftest);不改任何冊。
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
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "CGC_MDL140_HandoverConsole"
ENGINE = Path(__file__).stem
VERSION = "v0114"
VERBS = ("check", "checkpoint", "test", "daily", "--selftest")     # 動詞照前版;本版沒有新增
_VER4 = re.compile(r"^(.*)_v(\d{4})$")


def _vnum(path) -> int:
    m = re.search(r"_v(\d+)$", Path(path).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + ENGINE, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
VIA = PRIOR.VIA
POLICY = PRIOR.POLICY


def __getattr__(name: str):
    return getattr(PRIOR, name)


def _chain() -> list:
    out, m = [], PRIOR
    while m is not None and m not in out:
        out.append(m)
        m = vars(m).get("PRIOR")
    return out


TREE_HOME = next(m for m in _chain() if isinstance(vars(m).get("Tree"), type))            # v0113
SHA_HOME = next(m for m in _chain() if "BASE" in vars(m) and "TEXT_SUFFIXES_V0105" in vars(m))   # v0105
BASE = SHA_HOME.BASE                                                                        # v0101:sha 的模組屬性
Tree = TREE_HOME.Tree
_ORIG = {"tail": Tree.tail, "locate": Tree.locate, "sha": BASE.sha}


def _index(self):
    idx = getattr(self, "_via_idx", None)
    if idx is None or idx[0] is not self._files:
        files = self.files()
        pos, by_stem, by_base, top = {}, {}, {}, {}
        for i, f in enumerate(files):
            pos[f] = i
            st = Path(f).stem
            by_stem.setdefault(st, []).append(f)
            m = _VER4.match(st)
            if m:
                by_base.setdefault(m.group(1), []).append(f)
                v = int(m.group(2))
                if v > top.get(m.group(1), -1):
                    top[m.group(1)] = v
        idx = (self._files, pos, by_stem, by_base, top)
        self._via_idx = idx
    return idx


def tail(self, fam: str):
    """= v0113 Tree.tail:stem 恰為 fam_vNNNN 的最大版號;沒有 → None。"""
    return _index(self)[4].get(fam)


def locate(self, stem: str) -> list:
    """= v0113 Tree.locate:stem 相等或恰為 stem_vNNNN 的檔,照原本的檔案順序。"""
    _, pos, by_stem, by_base, _ = _index(self)
    hits = by_stem.get(stem, []) + by_base.get(stem, [])
    return sorted(set(hits), key=pos.__getitem__)


_SHA_CACHE: dict = {}


def sha(path):
    """= v0105 sha(CRLF→LF 後雜湊);行程內依 (路徑, mtime_ns, 大小) 快取,檔一改就重算。"""
    try:
        p = Path(path)
        st = p.stat()
        key = (str(p.resolve()), st.st_mtime_ns, st.st_size)
    except OSError:
        return _ORIG["sha"](path)
    hit = _SHA_CACHE.get(key)
    if hit is None:
        hit = _ORIG["sha"](path)
        _SHA_CACHE[key] = hit
    return hit


def install():
    Tree.tail = tail
    Tree.locate = locate
    BASE.sha = sha


def uninstall():
    Tree.tail = _ORIG["tail"]
    Tree.locate = _ORIG["locate"]
    BASE.sha = _ORIG["sha"]


install()


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["--selftest"]:
        if os.environ.get("VIA_FROM_VCGC") != "YES":
            print("[DENY] VCGC entry required")
            return 2
        return selftest()
    return PRIOR.main(argv)


def selftest() -> int:
    import subprocess
    import tempfile
    import time
    n = {"ok": 0, "bad": 0}

    def chk(name, cond, note=""):
        n["ok" if cond else "bad"] += 1
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print(f"[計] {ENGINE} 自測開始(真樹只讀 · 暫存檔 · 不改任何冊 · 零網路)", flush=True)
    chk("① 加速器載入(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    chk("② 掛在 v0113 的 Tree 與 v0101 的 sha 上", Tree.tail is tail and Tree.locate is locate and BASE.sha is sha
        and Path(TREE_HOME.__file__).stem.endswith("v0113") and Path(SHA_HOME.__file__).stem.endswith("v0105"),
        (Path(TREE_HOME.__file__).name, Path(SHA_HOME.__file__).name))
    tree = Tree(VIA)
    files = tree.files()
    fams = sorted({_VER4.match(Path(f).stem).group(1) for f in files if _VER4.match(Path(f).stem)})
    stems = sorted({Path(f).stem for f in files})
    sample_f = fams[:: max(1, len(fams) // 150)] + ["CGC_MDL140_HandoverConsole", "VDF_SystemManager", "NoSuch_Family_X"]
    sample_s = stems[:: max(1, len(stems) // 150)] + ["CGC_MDL140_HandoverConsole", "NoSuch_Stem_X"]
    t0 = time.perf_counter()
    old_t = [_ORIG["tail"](tree, f) for f in sample_f]
    old_l = [_ORIG["locate"](tree, s) for s in sample_s]
    t_old = time.perf_counter() - t0
    t0 = time.perf_counter()
    new_t = [tail(tree, f) for f in sample_f]
    new_l = [locate(tree, s) for s in sample_s]
    t_new = time.perf_counter() - t0
    chk("③ 真樹 %d 支 .py:%d 個家族 tail · %d 個 stem locate 新舊逐一相等(含順序 · 不存在的回 None / [])"
        % (len(files), len(sample_f), len(sample_s)), old_t == new_t and old_l == new_l and new_t[-1] is None and new_l[-1] == [])
    chk("④ 查表比逐支掃快(舊 %.2fs → 新 %.3fs)" % (t_old, t_new), t_new < t_old)
    with tempfile.TemporaryDirectory() as td:
        a = Path(td) / "a.json"
        a.write_bytes(b'{"x": 1}\r\n')
        s1 = sha(a)
        same = sha(a) == s1 == _ORIG["sha"](a)
        time.sleep(0.01)
        a.write_bytes(b'{"x": 2}\n')
        s2 = sha(a)
        chk("⑤ 快取 sha = 原 sha(CRLF 照樣正規化)· 檔一改就重算(不吃舊值)", same and s2 == _ORIG["sha"](a) and s2 != s1)
    env = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1")
    t0 = time.perf_counter()
    ro = subprocess.run([sys.executable, str(PRIOR_PATH), "check"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                        env=env, timeout=900, cwd=str(HERE))
    t_prev = time.perf_counter() - t0
    t0 = time.perf_counter()
    rn = subprocess.run([sys.executable, str(Path(__file__).resolve()), "check"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", env=env, timeout=900, cwd=str(HERE))
    t_me = time.perf_counter() - t0

    def body(r):   # 去掉每次都會變的背景監控行
        return [ln for ln in r.stdout.splitlines() if not ln.startswith("[監控]")]
    chk("⑥ 真樹 check:輸出(燈 · 每一列)與 v0113 一字不差 · 結束碼相同(v0113 %.1fs → 本版 %.1fs)" % (t_prev, t_me),
        body(ro) == body(rn) and ro.returncode == rn.returncode, [x for x in zip(body(ro), body(rn)) if x[0] != x[1]][:2])
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=env, timeout=900)
    tail_line = [ln for ln in r.stdout.splitlines() if "[計]" in ln][-1:] or [""]
    chk("⑦ 直接前版自測(乾淨子行程)rc 0 · " + tail_line[0][:60], r.returncode == 0, r.stdout[-300:])
    good = n["bad"] == 0
    print(f"[計] {ENGINE} 本版 {n['ok']}/{n['ok'] + n['bad']} · {'PASS' if good else 'FAIL'}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
