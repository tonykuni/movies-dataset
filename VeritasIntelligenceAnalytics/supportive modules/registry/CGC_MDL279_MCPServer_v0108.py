#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL279_MCPServer v0108 — 薄尾(v0107 一字不動):加 `vrn_v0104_status`(VRN v0104 候選包唯讀狀態卡)

操作員 2026-11-30:「MCP 用唯讀狀態卡接 v0104」(PR #814 · claude-deliveries/VRN_StartupMonitor_<日>_v<版>)。
VCGC 對 VRN 只做唯讀監控(看對方自報的收據,不代修)。本版第 19 個工具:
  vrn_v0104_status {}
    · 找倉根 claude-deliveries/VRN_StartupMonitor_*_v*/ 版號最高的那包;讀它自報的 Startup_Summary.json + Delivery_Manifest.json,
      只回白名單欄位(執行 / 業務 / 治理三態 · 效能摘要 · 測試次數 · 待驗清單 · 部署狀態);
    · 自己算 source ZIP 的 sha256 跟 manifest 宣告的比 → 對不上 = RED(包被動過)。
    · 燈:三態都 PASS + sha 對 = GREEN;sha 對但有 REVIEW / BLOCKED = YELLOW;sha 不對或執行沒過 = RED;包不在(#814 未合併)= GRAY。
    · 不解壓 ZIP、不執行包裡任何程式、零寫入 · 零網路 · 不 import VRN 模組;不回任何路徑以外的檔案內容。
其餘 18 個工具照 v0107。用法同前:--serve [--root] · --client-config [--root] · --selftest。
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

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

NAME = "CGC_MDL279_MCPServer"
VERSION = "v0108"
HERE = Path(__file__).resolve().parent
TOOL = "vrn_v0104_status"
PKG_GLOB = "VRN_StartupMonitor_*_v*"
SUMMARY_KEYS = ("schema", "scope", "at_taipei", "execution_result", "business_result", "governance_result", "benchmark_input",
                "baseline_wall_s", "best_wall_s", "observed_wall_reduction_pct", "baseline_peak_rss_mib", "best_peak_rss_mib",
                "final_outputs_identical", "pending_regions", "three_round_unittest_executions", "pytest", "daemon_or_scheduled_task_installed")
MANIFEST_KEYS = ("schema", "state", "source_archive", "sha256", "bytes", "internal_code_files_unchanged", "active_system_files_changed",
                 "main_modified", "tests", "remaining")


def _vnum(p) -> int:
    m = re.search(r"_v(\d+)$", Path(p).stem)
    return int(m.group(1)) if m else -1


_PRIOR_FILE = max((p for p in HERE.glob(NAME + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
if _PRIOR_FILE.stem in sys.modules:
    PRIOR = sys.modules[_PRIOR_FILE.stem]
else:
    _spec = importlib.util.spec_from_file_location(_PRIOR_FILE.stem, _PRIOR_FILE)
    PRIOR = importlib.util.module_from_spec(_spec)
    sys.modules[_PRIOR_FILE.stem] = PRIOR
    _spec.loader.exec_module(PRIOR)
P0 = PRIOR.P0
_ORIG_CALL = P0.Server.call
_ORIG_SPECS = P0.tool_specs


def find_package(repo: Path):
    root = Path(repo) / "claude-deliveries"
    hits = [p for p in root.glob(PKG_GLOB) if p.is_dir() and _vnum(p) >= 0] if root.is_dir() else []
    return max(hits, key=lambda p: (_vnum(p), p.name)) if hits else None


def status_card(repo: Path) -> dict:
    """候選包自報的收據 → 白名單欄位 + 自算 sha256 比對 → 四態燈。"""
    pkg = find_package(repo)
    if pkg is None:
        return {"lamp": "GRAY", "status": "PACKAGE_ABSENT", "why": "倉根沒有 claude-deliveries/" + PKG_GLOB + "(PR #814 未合併?)"}
    try:
        summ = json.loads((pkg / "Startup_Summary.json").read_text(encoding="utf-8"))
        man = json.loads((pkg / "Delivery_Manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {"lamp": "RED", "status": "RECEIPT_UNREADABLE", "package": pkg.name, "why": type(e).__name__}
    z = pkg / str(man.get("source_archive", ""))
    got = None
    if z.is_file() and z.parent == pkg:
        h = hashlib.sha256()
        with z.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        got = h.hexdigest()
    sha_ok = got is not None and got == man.get("sha256")
    tri = [summ.get("execution_result"), summ.get("business_result"), summ.get("governance_result")]
    if not sha_ok or tri[0] != "PASS":
        lamp = "RED"
    elif all(x == "PASS" for x in tri):
        lamp = "GREEN"
    else:
        lamp = "YELLOW"
    return {"lamp": lamp, "status": "PACKAGE_PRESENT", "package": pkg.name, "version": "v%04d" % _vnum(pkg),
            "sha256_ok": sha_ok, "sha256_computed": got, "summary": {k: summ.get(k) for k in SUMMARY_KEYS if k in summ},
            "manifest": {k: man.get(k) for k in MANIFEST_KEYS if k in man},
            "deployment": (summ.get("public_delivery") or {}).get("deployment"), "read_only": True}


def _text(card: dict) -> str:
    if card["status"] != "PACKAGE_PRESENT":
        return "[%s] VRN v0104 · %s · %s" % (card["lamp"], card["status"], card.get("why", ""))
    s, m = card["summary"], card["manifest"]
    return ("[%s] %s · sha256 %s · 執行 %s · 業務 %s · 治理 %s · %s → %s 秒(-%.1f%%)· 測試 %s 次 · pytest %s · 待驗:%s · 部署 %s"
            % (card["lamp"], card["package"], "對" if card["sha256_ok"] else "不對", s.get("execution_result"), s.get("business_result"),
               s.get("governance_result"), round(s.get("baseline_wall_s") or 0, 2), round(s.get("best_wall_s") or 0, 2),
               s.get("observed_wall_reduction_pct") or 0, s.get("three_round_unittest_executions"), s.get("pytest"),
               " · ".join(m.get("remaining") or []), card.get("deployment")))


def call(self, name: str, args: dict) -> dict:
    if name == TOOL:
        card = status_card(Path(self.via).parent)
        return {"content": [{"type": "text", "text": _text(card)}], "isError": card["lamp"] == "RED", "structuredContent": card}
    return _ORIG_CALL(self, name, args)


def tool_specs() -> list:
    specs = _ORIG_SPECS()
    if not any(t.get("name") == TOOL for t in specs):
        specs.append({"name": TOOL,
                      "description": "VRN v0104 啟動監控候選包(claude-deliveries/VRN_StartupMonitor_*)的唯讀狀態卡:執行 / 業務 / 治理三態 · 效能摘要 · "
                                     "測試次數 · 待驗清單 · 自算 ZIP sha256 對 manifest。不解壓、不執行、不寫入(v0108)",
                      "inputSchema": {"type": "object", "additionalProperties": False, "properties": {}}})
    return specs


P0.Server.call = call
P0.tool_specs = tool_specs
P0.VERSION = VERSION


def client_config(via: Path) -> dict:
    cfg = PRIOR.client_config(via)
    text = json.dumps(cfg, ensure_ascii=False).replace(_PRIOR_FILE.name, Path(__file__).name)
    return json.loads(text)


def selftest() -> int:
    import ast
    import os
    import subprocess
    import tempfile
    import zipfile
    ok = []

    def chk(n, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", n, (" · " + str(note)[:240]) if note and not cond else ""), file=sys.stderr, flush=True)

    print("=== %s %s 自測(暫存夾夾具 · 零網路 · 不寫倉)===" % (NAME, VERSION), file=sys.stderr, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    with tempfile.TemporaryDirectory() as td:
        repo = Path(td)
        chk("② 包不在 → GRAY PACKAGE_ABSENT(#814 未合併時)", status_card(repo)["lamp"] == "GRAY")
        pkg = repo / "claude-deliveries" / "VRN_StartupMonitor_20261130_v0104"
        pkg.mkdir(parents=True)
        zp = pkg / "pkg_source.zip"
        with zipfile.ZipFile(zp, "w") as zf:
            zf.writestr("x.py", "print(1)\n")
        sha = hashlib.sha256(zp.read_bytes()).hexdigest()
        (pkg / "Delivery_Manifest.json").write_text(json.dumps({"schema": "VRN.GitHubDelivery.v1", "state": "DRAFT_CANDIDATE", "source_archive": zp.name,
                                                                "sha256": sha, "remaining": ["7 extraction REVIEW regions"]}), encoding="utf-8")
        (pkg / "Startup_Summary.json").write_text(json.dumps({"execution_result": "PASS", "business_result": "REVIEW", "governance_result": "BLOCKED",
                                                              "baseline_wall_s": 32.9, "best_wall_s": 24.3, "observed_wall_reduction_pct": 26.1,
                                                              "pytest": "MISSING_NOT_PASSED",
                                                              "previous_release": {"source_root": "[executor]/secret/path"},
                                                              "public_delivery": {"deployment": "STANDALONE_CANDIDATE_NOT_ACTIVE_SYSTEM_REPLACEMENT"}}), encoding="utf-8")
        c = status_card(repo)
        blob = json.dumps(c, ensure_ascii=False)
        chk("③ 有包:sha256 自算對 · 執行 PASS 業務 REVIEW 治理 BLOCKED → YELLOW · 只回白名單欄位(source_root 不外流)",
            c["lamp"] == "YELLOW" and c["sha256_ok"] and c["summary"]["business_result"] == "REVIEW" and "secret" not in blob
            and c["deployment"].startswith("STANDALONE"), c)
        (pkg / "VRN_StartupMonitor_20261130_v0105").mkdir()
        newer = repo / "claude-deliveries" / "VRN_StartupMonitor_20261201_v0105"
        newer.mkdir()
        chk("④ 多包取版號最高", find_package(repo) == newer)
        newer.rmdir()
        with zipfile.ZipFile(zp, "a") as zf:
            zf.writestr("evil.py", "x\n")
        c2 = status_card(repo)
        chk("⑤ ZIP 被動過(sha 對不上)→ RED · isError", c2["lamp"] == "RED" and c2["sha256_ok"] is False, c2)
        srv = P0.Server.__new__(P0.Server)
        srv.via = repo / "VeritasIntelligenceAnalytics"
        r = call(srv, TOOL, {})
        names = [t["name"] for t in tool_specs()]
        chk("⑥ MCP 工具表有 vrn_v0104_status · 呼叫走本版 · 前版工具都還在(vcgc_read_card)",
            TOOL in names and "vcgc_read_card" in names and r["structuredContent"]["lamp"] == "RED" and r["isError"], names[-3:])
    env = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1")
    rr = subprocess.run([sys.executable, str(_PRIOR_FILE), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", env=env, timeout=900)
    src = Path(__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    imps = {x.name for n in ast.walk(tree) if isinstance(n, ast.Import) for x in n.names} | \
           {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    prints = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "print"
              and not any(k.arg == "file" for k in n.keywords)]
    chk("⑦ 直接前版 v0107 自測 rc 0 · 第 3 行標記 · 語法樹真匯入加速器 · 不出網 · 不匯入 VRN 模組 · stdout 只給協定(print 一律 stderr)",
        rr.returncode == 0 and src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in imps
        and not ({"requests", "urllib.request", "http.client", "socket"} & imps) and not any((m or "").startswith("VRN") for m in imps)
        and not prints, (rr.returncode, len(prints), rr.stdout[-200:] + rr.stderr[-200:]))
    sys.stdout.write("[計] %s %s 本版 %d/%d · %s\n" % (NAME, VERSION, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"))
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in args or (args and args[0] in ("selftest", "test")):
        return selftest()
    if "--client-config" in args:
        root = args[args.index("--root") + 1] if "--root" in args else None
        via = Path(root).resolve() if root else P0.VIA_DEFAULT
        if (via / "VeritasIntelligenceAnalytics").is_dir():
            via = via / "VeritasIntelligenceAnalytics"
        sys.stdout.write(json.dumps(client_config(via), ensure_ascii=False, indent=2) + "\n")
        return 0
    return P0.main(args)


def __getattr__(name):
    return getattr(PRIOR, name)


if __name__ == "__main__":
    raise SystemExit(main())
