#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_Panorama v0106 — 凍結原件算 HOLD:C 段的覆蓋率改讀交接冊 frozen_sources(薄尾;前版 v0105 → v0104 → v0103 → v0102 → v0101 → 本體 v0100)

操作員 2026-12-03(主機 Panorama 頁 C · ACCEL 620/621 紅):「保守作法依你建議」。
實況:唯一沒掛加速器橋的檔是 VRN 凍結原件 functional modules/VRN/nonstock_v0310/engine/VIA_NON_STOCK_SUMMARIZER_ENGINE_v0310.py。
CLAUDE.md(REQ266 例外 · 裁定 ⑮ A · #742):交接冊 frozen_sources 的凍結原件不注橋;#728 注了橋、破了凍結,已還原。
本體 v0100 的 HOLD 只認 <檔><frozen_suffix>(.freeze.lock.json)與 Celeritas 唯讀名冊,不讀交接冊的 frozen_sources → 把凍結原件算成「缺橋」。
本版只補這一件:
  · 凍結集合 = 本體的唯讀名冊 ∪ 交接冊 docs/handoff/HANDOFF_latest.json 的 frozen_sources(掃描根是 VIA 根或倉根都找得到)。
  · 只有位元組還是凍結雜湊的才算 HOLD(sha256 前 40 字 = 本體 src.sha256 的寫法);被改過的照舊算缺 → 照紅(改了凍結原件本來就該看到)。
  · HOLD 不是綠:照本體規則記在 hold 欄、不進 have。
不動 VRN 的檔、不改交接冊、不改 profile;其餘動詞全照前版。
用法同前版:python <本檔> scan <目標> [--out 夾] … · python <本檔> --selftest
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
import hashlib
import importlib.util
import os
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
# 釘名前版(同家族 v0101–v0105 的寫法):元件冊 registry-sync 靠釘名認出前版鏈仍在用;改 glob 會把 v0100–v0105 的 153 個定義誤退役。
PRIOR_NAME = "VIA_Panorama_v0105.py"
_spec = importlib.util.spec_from_file_location("VIA_Panorama_v0105", HERE / PRIOR_NAME)
V105 = importlib.util.module_from_spec(_spec)
sys.modules["VIA_Panorama_v0105"] = V105
_spec.loader.exec_module(V105)
V104, BASE = V105.V104, V105.BASE
V101 = V105.V101
PRIOR = V105
globals().update({k: v for k, v in vars(V105).items() if not k.startswith("_") and k not in ("main", "selftest", "VERSION", "ENGINE", "HERE", "PRIOR", "PRIOR_NAME")})


def __getattr__(name: str):
    """PEP 562:本版沒有的名稱轉給前版 v0105(再往下 v0104 → … → 本體 v0100)。"""
    try:
        return getattr(V105, name)
    except AttributeError:
        raise AttributeError(f"{__name__} 與前版都沒有 {name}") from None


VERSION = "v0106"
ENGINE = Path(__file__).stem
HANDOFF_RELS = ("docs/handoff/HANDOFF_latest.json", "VeritasIntelligenceAnalytics/docs/handoff/HANDOFF_latest.json")
_BASE_READONLY = BASE.readonly_files  # 本體原函式(包一層,不改它)


def file_sha(src, rel: str) -> str:
    """與本體 LocalSource.sha256 同算法(前 TEXT_MAX 位元組 · sha256 前 40 字)。來源不給雜湊(GitHubSource.sha256 恆回空)
    就先 prefetch 該檔再算;取不到 = 空(不算 HOLD,照舊算缺)。"""
    h = src.sha256(rel)
    if h or not (hasattr(src, "prefetch") and hasattr(src, "root")):
        return h
    try:
        src.prefetch([rel])
        return hashlib.sha256((Path(src.root) / rel).read_bytes()[:BASE.TEXT_MAX]).hexdigest()[:40]
    except (OSError, subprocess.SubprocessError):
        return ""


def handoff_frozen(src) -> set:
    """交接冊 frozen_sources 裡位元組仍等於凍結雜湊的檔(相對掃描根)。讀不到交接冊 = 空集合(不假裝有)。"""
    got = set()
    for hrel in HANDOFF_RELS:
        if not src.exists(hrel):
            continue
        prefix = hrel[: -len("docs/handoff/HANDOFF_latest.json")]
        try:
            fs = json.loads(src.read(hrel) or "{}").get("frozen_sources") or {}
        except ValueError as e:
            BASE.note(f"交接冊壞:{hrel} {e}")
            continue
        items = fs.items() if isinstance(fs, dict) else ((x, "") for x in fs)
        for rel, sha in items:
            rr = prefix + str(rel)
            if src.exists(rr) and sha and file_sha(src, rr) == str(sha)[:40]:
                got.add(rr)
        break
    return got


def readonly_files(src, prof: dict) -> set:
    """本體唯讀名冊 ∪ 交接冊凍結原件(只在用到唯讀規則的 profile 生效:有 frozen_suffixes 或 readonly_rosters)。"""
    got = _BASE_READONLY(src, prof)
    if prof.get("frozen_suffixes") or prof.get("readonly_rosters"):
        got |= handoff_frozen(src)
    return got


def autostart(target, opts: dict) -> int:
    """同 v0105,但背景 watch 子行程起的是本版檔(v0105 用自己的 __file__ 組 argv;子行程不會繼承本行程的接線)。"""
    g = vars(V105)
    old = g["__file__"]
    g["__file__"] = str(Path(__file__).resolve())
    try:
        return _AUTOSTART_V105(target, opts)
    finally:
        g["__file__"] = old


_AUTOSTART_V105 = V105.autostart


def _wire() -> None:
    BASE.readonly_files = readonly_files  # 本體 scan() 以模組全域名稱取用
    V105.autostart = autostart            # v0105 main 以模組全域名稱取用 → 背景 watch 起本版
    V105.ENGINE = V104.ENGINE = ENGINE    # 前版動詞印的名字 = 實際執行的本版


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a and a[0] in ("--selftest", "selftest"):
        return selftest()
    _wire()
    return V105.main(a)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  {'PASS' if cond else 'FAIL'} {name}{(' · ' + note) if note else ''}")

    prc = V105.selftest()  # 前版鏈全自測先跑(交接案 monitor / via_panorama 的標記在前版輸出裡);在接線前跑,前版印自己的名字
    chk("⓪ 前版 v0105 整條鏈自測 PASS", prc == 0, f"rc {prc}")
    src_txt = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器橋在第 3 行且執行時載到(VIA_ACCEL is not None)",
        src_txt.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and VIA_ACCEL is not None)
    chk("② 前版鏈載得起來 · 本體有 readonly_files / scan / LocalSource",
        all(hasattr(BASE, n) for n in ("readonly_files", "scan", "LocalSource")) and V105.VERSION == "v0105")
    prof = {"frozen_suffixes": [".freeze.lock.json"], "readonly_rosters": []}
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        (root / "docs/handoff").mkdir(parents=True)
        files = {"a_frozen.py": b"x = 1\n", "b_plain.py": b"y = 2\n", "c_changed.py": b"z = 3\n", "d_crlf.py": b"w = 4\r\n"}
        for n, b in files.items():
            (root / n).write_bytes(b)
        fs = {n: hashlib.sha256(files[n]).hexdigest() for n in ("a_frozen.py", "c_changed.py", "d_crlf.py")}
        fs["gone.py"] = "0" * 64
        (root / "docs/handoff/HANDOFF_latest.json").write_text(json.dumps({"frozen_sources": fs}), encoding="utf-8")
        (root / "c_changed.py").write_bytes(b"z = 3  # changed\n")
        src = BASE.LocalSource(root, use_git=False)
        got = readonly_files(src, prof)
        chk("③ 凍結且位元組沒變 = HOLD(含 CRLF 原件)", {"a_frozen.py", "d_crlf.py"} <= got)
        chk("④ 沒列凍結 / 被改過 / 不存在的都不算 HOLD", not ({"b_plain.py", "c_changed.py", "gone.py"} & got))
        chk("⑤ generic profile(沒有唯讀規則)不套用", readonly_files(src, {}) == _BASE_READONLY(src, {}))
        sub = root / "repo"
        (sub / "VeritasIntelligenceAnalytics/docs/handoff").mkdir(parents=True)
        (sub / "VeritasIntelligenceAnalytics/a_frozen.py").write_bytes(files["a_frozen.py"])
        (sub / "VeritasIntelligenceAnalytics/docs/handoff/HANDOFF_latest.json").write_text(
            json.dumps({"frozen_sources": {"a_frozen.py": fs["a_frozen.py"]}}), encoding="utf-8")
        got2 = readonly_files(BASE.LocalSource(sub, use_git=False), prof)
        chk("⑥ 掃描根 = 倉根時路徑帶 VeritasIntelligenceAnalytics/ 前綴", got2 == {"VeritasIntelligenceAnalytics/a_frozen.py"})
        (root / "docs/handoff/HANDOFF_latest.json").write_text("{壞", encoding="utf-8")
        chk("⑦ 交接冊壞 = 空集合、不丟例外", handoff_frozen(BASE.LocalSource(root, use_git=False)) == set())
        gh = root / "gh"
        (gh / "docs/handoff").mkdir(parents=True)
        (gh / "a_frozen.py").write_bytes(files["a_frozen.py"])
        (gh / "docs/handoff/HANDOFF_latest.json").write_text(json.dumps({"frozen_sources": {"a_frozen.py": fs["a_frozen.py"]}}), encoding="utf-8")

        class _GH:  # 同 GitHubSource 的介面:sha256 恆回空,檔要先 prefetch
            def __init__(self):
                self.root, self.got = gh, []

            def exists(self, rel):
                return (gh / rel).exists()

            def read(self, rel):
                return (gh / rel).read_text(encoding="utf-8")

            def sha256(self, rel):
                return ""

            def prefetch(self, rels):
                self.got += list(rels)
        g = _GH()
        chk("⑦b 來源不給雜湊(GitHubSource)→ 先 prefetch 再算;凍結且未變 = HOLD", handoff_frozen(g) == {"a_frozen.py"} and "a_frozen.py" in g.got)
        seen = {}

        class _P:
            pid = 4242

            def __init__(self, argv, **kw):
                seen["argv"] = argv
        saved = (V105.subprocess.Popen, V104.watcher_pid, V101.resolve_out, V104.touch, V105._via_root)
        try:
            V105.subprocess.Popen, V104.watcher_pid = _P, (lambda out: None)
            V101.resolve_out, V104.touch, V105._via_root = (lambda t, o: root), (lambda out, v: {"verb": v}), (lambda x: None)
            with open(os.devnull, "w", encoding="utf-8") as dn, contextlib.redirect_stdout(dn):
                autostart(None, {"from": "selftest"})
        finally:
            V105.subprocess.Popen, V104.watcher_pid, V101.resolve_out, V104.touch, V105._via_root = saved
        chk("⑦c autostart 的背景 watch 起的是本版檔(不是 v0105)· 前版 __file__ 還原",
            Path(seen.get("argv", ["", ""])[1]).name == Path(__file__).name and Path(vars(V105)["__file__"]).name == PRIOR_NAME, str(seen.get("argv", [""])[1:3]))
    _wire()
    chk("⑧ 接線後本體 scan 取到的是本版 readonly_files · v0105 main 取到的是本版 autostart", BASE.readonly_files is readonly_files and V105.autostart is autostart)
    via = HERE.parent.parent
    if (via / HANDOFF_RELS[0]).exists():
        real = handoff_frozen(BASE.LocalSource(via, use_git=False))
        chk("⑨ 本倉:VRN 凍結原件 NON_STOCK_SUMMARIZER v0310 算 HOLD",
            "functional modules/VRN/nonstock_v0310/engine/VIA_NON_STOCK_SUMMARIZER_ENGINE_v0310.py" in real, f"凍結且位元組未變 {len(real)} 檔")
    else:
        print("  SKIP ⑨ 本倉交接冊不在(灰,不算綠)")
    n, p = len(ok), sum(ok)
    print(f"[計] VIA_Panorama v0106 自測 {p}/{n} {'PASS' if p == n else 'FAIL'}")
    return 0 if p == n else 1


if __name__ == "__main__":
    sys.exit(main())
