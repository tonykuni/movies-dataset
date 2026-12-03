#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VRN_SystemManager v0292 — 薄尾(v0291 以前一字不動):備份的 SHA256SUMS 用 zip 內的正斜線名字,closeout 不再在 Windows 炸 KeyError

實錄(2026-12-03 主機 · VRN_MDL260 v0103 run --source):closeout rc 1 · RED
  KeyError: "There is no item named 'functional modules\\\\VRN\\\\config.template.json' in the archive"
  位置 v0269 v73_backup:寫的時候 rel = str(p.relative_to(root)) → Windows 得到反斜線;zipfile 存成員名時會把 os.sep 換成 "/",
  可是 SHA256SUMS 那一行留著反斜線。驗的時候(check_only)拿 SHA256SUMS 的名字去 z.read() → 找不到 → KeyError。
本版只做一件:換掉 v0269 模組上的 v73_backup(行程內整條前版鏈 backup · closeout · status 都走它):
  ① 寫:SHA256SUMS 與成員名一律 p.relative_to(root).as_posix()
  ② 驗:SHA256SUMS 讀到的名字先把 "\\" 換成 "/" 再 z.read → 先前已寫的舊備份(反斜線)照樣驗得過,不必重做
  其餘照 v0269 原樣(收哪些檔 · 檔名 · MANIFEST · 燈)。函式的全域仍是 v0269 模組的(v73_out · v73_dir · sm_engines …)。
version / health / verbs / help 照 v0291 的做法把鏈頭換成本版;其餘動詞一律交給 v0291。
零網路 · 不碰 TA-Lib · 不讀寫同意閘 · 不替別的系統設入口旗標。自測:python <本檔> --selftest(只在暫存夾造資料)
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
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測記一檢)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import types
import zipfile
from pathlib import Path

VERSION = "v0292"
FAMILY = "VRN_SystemManager"
TAG = f"{FAMILY} {VERSION}"
HERE = Path(__file__).resolve().parent


def _vnum(p) -> int:
    """Version number of a family file (-1 when the stem has no _vNNNN)."""
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                   # v0291
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _defines(m, name: str) -> bool:
    """True when module m itself defines function `name` (not re-exported)."""
    f = vars(m).get(name)
    return getattr(f, "__globals__", None) is vars(m)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def chain_modules() -> list:
    """This module followed by the prior chain (head first)."""
    return [sys.modules[__name__]] + PRIOR.chain_modules()


# ── 鏈頭換成本版(同 v0291 的做法:函式本體是 v0287 / v0290,全域表換成本版的)──
P287 = next(m for m in PRIOR.chain_modules() if _defines(m, "cmd_health") and _defines(m, "health_extra"))
P269 = next(m for m in PRIOR.chain_modules() if _defines(m, "v73_backup"))
_G = dict(vars(P287))
_G.update(TAG=TAG, __file__=__file__, __name__=__name__, PRIOR_PATH=PRIOR_PATH, chain_modules=chain_modules)
for _n in ("chain_report", "verb_table", "cmd_version", "health_extra", "cmd_health", "cmd_help", "cmd_verbs"):
    _f = vars(P287)[_n]
    _G[_n] = types.FunctionType(_f.__code__, _G, _n, _f.__defaults__, _f.__closure__)
    globals()[_n] = _G[_n]
_P290 = PRIOR.PRIOR                                              # v0291 的前版 = v0290(v0291 的 help 就是綁它)
_GH = dict(vars(_P290))                                          # v0290 的 help(清掉舊表頭)改看本版的 v0287 help
_GH.update(_HELP0=_G["cmd_help"])
cmd_help = types.FunctionType(_P290.cmd_help.__code__, _GH, "cmd_help")
_G["cmd_help"] = cmd_help


# ── 備份:SHA256SUMS 名字 = zip 成員名(正斜線)· 舊備份的反斜線名照樣驗 ──
def _v73_backup(root: Path, check_only: bool = False) -> dict:
    """v0269 v73_backup with zip-safe names; runs on v0269's globals (v73_out · v73_dir · sm_engines · SM_HERE …)."""
    out = v73_out(root, "backup")  # noqa: F821 — resolved in v0269's globals
    if check_only:
        zips = sorted(out.glob("VRN_Backup_*.zip"))
        if not zips:
            return {"lamp": "YELLOW", "why": "還沒有備份(先跑 backup)"}
        bad = []
        with _zipfile.ZipFile(zips[-1]) as z:  # noqa: F821
            sums = dict(ln.split("  ", 1)[::-1] for ln in z.read("SHA256SUMS").decode().splitlines() if "  " in ln)
            members = set(z.namelist())
            for name, h in sums.items():
                arc = name.replace("\\", "/")
                if arc not in members or hashlib.sha256(z.read(arc)).hexdigest() != h:
                    bad.append(arc)
        return {"lamp": "RED" if bad else "GREEN", "zip": zips[-1].name, "files": len(sums), "bad": bad}
    d = v73_dir(root)  # noqa: F821
    files = [p for p in (d / "ssot").glob("*.json")] + [p for p in d.glob("*.json")] + [SM_HERE]  # noqa: F821
    files += [root / f["tail"] for f in sm_engines(root).values() if (root / f["tail"]).is_file()]  # noqa: F821
    files = sorted(set(files))
    zp = out / f"VRN_Backup_{v73_stamp()}.zip"  # noqa: F821
    lines = []
    with _zipfile.ZipFile(zp, "w", _zipfile.ZIP_DEFLATED) as z:  # noqa: F821
        for p in files:
            rel = p.relative_to(root).as_posix() if p.is_relative_to(root) else "_manager/" + p.name
            b = p.read_bytes()
            z.writestr(rel, b)
            lines.append(f"{hashlib.sha256(b).hexdigest()}  {rel}")
        z.writestr("SHA256SUMS", "\n".join(lines) + "\n")
        z.writestr("MANIFEST.json", json.dumps({"system": "VRN", "at": sm_utc(), "manager": SM_TAG, "files": len(files)}, ensure_ascii=False))  # noqa: F821
    return {"lamp": "GREEN", "zip": str(zp.relative_to(root)), "files": len(files), "bytes": zp.stat().st_size}


_V269_BACKUP = P269.v73_backup
v73_backup = types.FunctionType(_v73_backup.__code__, vars(P269), "v73_backup", _v73_backup.__defaults__)
P269.v73_backup = v73_backup                                     # 行程內整條鏈(backup · closeout · status)都走本版


def main(argv=None) -> int:
    """version / health / verbs / help on this head; every other verb goes to v0291."""
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if not args or args[:1] == ["help"]:
        return cmd_help()
    if args[:1] == ["version"] and "--legacy" not in args:
        return cmd_version(args[1:])
    if args[:1] == ["health"] and "--legacy" not in args:
        return cmd_health(args[1:])
    if args[:1] == ["verbs"]:
        return cmd_verbs(args[1:])
    return PRIOR.main(args)


def selftest() -> int:
    """Temp-dir only. Proves the old check fails on a backslash SHA256SUMS and the new one passes; round-trip backup → check."""
    rows = []

    def chk(name, cond, note=""):
        rows.append((name, bool(cond), note))

    chk("① 加速器執行時載到", VIA_ACCEL is not None)
    chk("② 鏈頭 = 本版 · 前版 = v0291", TAG.endswith("v0292") and PRIOR_PATH.stem.endswith("v0291"), PRIOR_PATH.name)
    chk("③ v0269 模組上的 v73_backup 已換成本版", P269.v73_backup is v73_backup and v73_backup.__globals__ is vars(P269))
    with tempfile.TemporaryDirectory() as td:
        root = Path(td) / "root"
        out = root / "VIA_Reports" / "vrn2" / "manager" / "backup"   # = v73_out(root, "backup") 的實際位置
        d = root / "functional modules" / "VRN"
        (d / "ssot").mkdir(parents=True)
        out.mkdir(parents=True)
        (d / "config.template.json").write_text('{"a": 1}', encoding="utf-8")
        (d / "ssot" / "x.json").write_text('{"b": 2}', encoding="utf-8")
        mgr = root / "mgr.py"
        mgr.write_text("# m\n", encoding="utf-8")
        stub = dict(vars(P269))
        stub.update(v73_out=lambda r, *s: out, v73_dir=lambda r: d, sm_engines=lambda r: {}, SM_HERE=mgr,
                    v73_stamp=lambda: "20261203_000000", sm_utc=lambda: "t", SM_TAG="stub")
        fixed = types.FunctionType(_v73_backup.__code__, stub, "v73_backup", _v73_backup.__defaults__)
        legacy = types.FunctionType(_V269_BACKUP.__code__, stub, "v73_backup", _V269_BACKUP.__defaults__)
        w = fixed(root)
        chk("④ backup 寫出", w["lamp"] == "GREEN" and w["files"] == 3, str(w.get("files")))
        with zipfile.ZipFile(out / "VRN_Backup_20261203_000000.zip") as z:
            sums = z.read("SHA256SUMS").decode()
        chk("⑤ SHA256SUMS 全是正斜線", "\\" not in sums and "functional modules/VRN/config.template.json" in sums)
        chk("⑥ check 綠", fixed(root, check_only=True)["lamp"] == "GREEN")
        zp = out / "VRN_Backup_20261203_000000.zip"
        with zipfile.ZipFile(zp) as z:                          # 造一份 Windows 舊版寫法的備份:成員正斜線、SHA256SUMS 反斜線
            items = {n: z.read(n) for n in z.namelist()}
        items["SHA256SUMS"] = items["SHA256SUMS"].decode().replace("functional modules/VRN/", "functional modules\\VRN\\").encode()
        zp.unlink()
        with zipfile.ZipFile(zp, "w") as z:
            for n, b in items.items():
                z.writestr(n, b)
        try:
            legacy(root, check_only=True)
            old_fails = False
        except KeyError:
            old_fails = True
        chk("⑦ 舊版遇反斜線 SHA256SUMS 會 KeyError(重現主機紅)", old_fails)
        chk("⑧ 本版照樣驗得過舊備份", fixed(root, check_only=True)["lamp"] == "GREEN")
        (d / "config.template.json").write_text('{"a": 9}', encoding="utf-8")
        items = {}
        with zipfile.ZipFile(zp) as z:
            items = {n: z.read(n) for n in z.namelist()}
        items["functional modules/VRN/config.template.json"] = b"tampered"
        zp.unlink()
        with zipfile.ZipFile(zp, "w") as z:
            for n, b in items.items():
                z.writestr(n, b)
        r = fixed(root, check_only=True)
        chk("⑨ 內容被改 → 紅並點名", r["lamp"] == "RED" and "functional modules/VRN/config.template.json" in r["bad"])
    ok = all(c for _, c, _ in rows)
    for n, c, note in rows:
        print(f"  [{'PASS' if c else 'FAIL'}] {n}{(' · ' + note) if note else ''}")
    print(f"[{TAG}] selftest {'PASS' if ok else 'FAIL'} · {sum(c for _, c, _ in rows)}/{len(rows)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
