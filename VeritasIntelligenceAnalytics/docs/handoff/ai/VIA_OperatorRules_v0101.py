#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_OperatorRules v0101 — 薄尾(v0100 一字不動):install-record 找得到完整備份寫的 MANIFEST

PR #812 Codex P2(合併後依政策乙另開 PR 修):VIA_DailyBackup v0104 full 把 MANIFEST 寫在「備份根/_manifests」
  (備份根預設 %LOCALAPPDATA%\\VIA\\_via_backups,非 Windows ~/_via_backups),v0100 的 install-record 只看倉內
  docs/handoff/backup,也沒有 CLI 參數可改 → 照既有 full 備份流程做完也永遠「缺安裝之後的每日備份」。
本版:install-record 的備份夾改成「候選夾裡最新 MANIFEST 所在的那一個」:
  --backup-dir <夾>(可給多次)→ VIA_BACKUP_ROOT/_manifests → DailyBackup 預設備份根/_manifests → 倉內 docs/handoff/backup。
  其餘(安裝之後的 LKGC 看該境 good_at · 完成時間 · 裝後指紋 · 失敗只寫教訓帳)全照 v0100。其他動詞照 v0100。
用法:照 v0100;install-record 另收 --backup-dir <夾> · --selftest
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
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
FAMILY = "VIA_OperatorRules"
TAG = "VIA_OperatorRules v0101"
VERBS = ("ladder", "graph", "install-check", "install-record", "batch", "--selftest")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0101", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0100
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def default_backup_root(env=None) -> Path:
    """同 VIA_DailyBackup v0104 default_out:%LOCALAPPDATA%\\VIA\\_via_backups;非 Windows ~/_via_backups。"""
    env = os.environ if env is None else env
    la = env.get("LOCALAPPDATA")
    return Path(la) / "VIA" / "_via_backups" if la else Path.home() / "_via_backups"


def backup_candidates(extra=(), env=None) -> list:
    env = os.environ if env is None else env
    c = [Path(x) for x in extra]
    if env.get("VIA_BACKUP_ROOT"):
        c.append(Path(env["VIA_BACKUP_ROOT"]) / "_manifests")
    c += [default_backup_root(env) / "_manifests", PRIOR.BACKUP_DIR]
    out = []
    for p in c:
        if p not in out:
            out.append(p)
    return out


def pick_backup_dir(cands: list) -> Path:
    """候選夾裡最新一份 BACKUP_MANIFEST_<時戳>.json 所在的夾;都沒有 → 第一個候選(照報缺)。"""
    best, best_at = None, None
    for d in cands:
        if not Path(d).is_dir():
            continue
        for p in Path(d).glob("BACKUP_MANIFEST_2*.json"):
            t = PRIOR._ts(p.stem.replace("BACKUP_MANIFEST_", ""))
            if t and (best_at is None or t > best_at):
                best, best_at = Path(d), t
    return best or Path(cands[0])


def _opts(a: list, name: str) -> list:
    return [a[i + 1] for i, x in enumerate(a) if x == name and i + 1 < len(a)]


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["install-record"]:
        rest = a[1:]
        env, rc = PRIOR._opt(rest, "--env"), PRIOR._opt(rest, "--rc")
        if not env or rc is None:
            print("用法:install-record --env 名 --plan 檔 --rc N --finished <UTC> --after 指紋 [--before 指紋] [--backup-dir 夾 …]")
            return 2
        bdir = pick_backup_dir(backup_candidates(_opts(rest, "--backup-dir")))
        r = PRIOR.install_record(env, PRIOR._opt(rest, "--plan", ""), int(rc), PRIOR._opt(rest, "--before", ""),
                                 PRIOR._opt(rest, "--after", ""), finished=PRIOR._opt(rest, "--finished"), backup_dir=bdir)
        r["backup_dir"] = str(bdir)
        PRIOR._say(r)
        return 0 if r["done"] else (2 if r["lamp"] == "YELLOW" else 1)
    return PRIOR.main(a)


def selftest() -> int:
    import ast
    import subprocess
    import tempfile
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:240]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存夾夾具 · 零網路 · 不寫真帳)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        la = t / "la"
        env = {"LOCALAPPDATA": str(la)}
        c = backup_candidates([str(t / "x")], env)
        chk("② 候選夾:--backup-dir → VIA_BACKUP_ROOT/_manifests → DailyBackup 預設備份根/_manifests → 倉內 docs/handoff/backup",
            c[0] == t / "x" and c[1] == la / "VIA" / "_via_backups" / "_manifests" and c[-1] == PRIOR.BACKUP_DIR
            and backup_candidates([], {"VIA_BACKUP_ROOT": str(t / "r"), "LOCALAPPDATA": str(la)})[0] == t / "r" / "_manifests", c)
        repo_bk, full_bk = t / "repo_bk", la / "VIA" / "_via_backups" / "_manifests"
        repo_bk.mkdir(parents=True)
        full_bk.mkdir(parents=True)
        (repo_bk / "BACKUP_MANIFEST_20261130_010101Z.json").write_text("{}", encoding="utf-8")
        (full_bk / "BACKUP_MANIFEST_20261130_100500Z.json").write_text("{}", encoding="utf-8")
        picked = pick_backup_dir([full_bk, repo_bk])
        none = pick_backup_dir([t / "nope", repo_bk / "zz"])
        chk("③ 取最新 MANIFEST 所在夾(full 備份寫在備份根 _manifests 的那份)· 都沒有 → 第一個候選", picked == full_bk and none == t / "nope", (picked, none))
        out = t / "eg"
        out.mkdir()
        (out / "LKGC_latest.json").write_text(json.dumps({"ts": "20261129_180011_1805", "eligible": False,
                                                          "envs": {"via_x": {"good_at": "20261130_100000_0001"}}}), encoding="utf-8")
        kw = dict(lock_path=t / "lock.jsonl", lessons_path=t / "les.jsonl", out=out, git_head="h")
        r_old = PRIOR.install_record("via_x", "p", 0, after="fp", finished="2026-11-30T09:00:00", backup_dir=repo_bk, **kw)
        r_new = PRIOR.install_record("via_x", "p", 0, after="fp", finished="2026-11-30T09:00:00", backup_dir=picked, **kw)
        chk("④ Codex P2 情境:只看倉內夾 → 缺備份(v0100 行為);改看最新 MANIFEST 所在的 full 備份根 → 完成",
            not r_old["done"] and r_new["done"], (r_old["missing"], r_new["missing"]))
    env2 = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1")
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env2, timeout=900)
    src = HERE.read_text(encoding="utf-8")
    names = {x.name for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Import) for x in n.names} | \
            {n.module for n in ast.walk(ast.parse(src)) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑤ 直接前版 v0100 自測 rc 0 · 第 3 行標記 · 語法樹真匯入加速器 · 不出網",
        r.returncode == 0 and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names), r.stdout[-300:])
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
