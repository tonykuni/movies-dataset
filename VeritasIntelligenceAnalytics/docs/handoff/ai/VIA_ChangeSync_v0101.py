#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_ChangeSync v0101 — 薄尾(v0100 一字不動):apply 的編號步照系統邊界分流,不再把別的系統的冊送進 VCGC 編號

實錄(2026-11-29,PR #791):apply 遇到 number_stp(VDF 工作流冊新步),把 VIA_Workflow_VDF_SSOT 尾版塞進
`CGC_MDL237_NumberingSystem --apply --scope`,被 VCGC 衝突閘的子系統邊界擋下(rc 1 · 編號沒完成),要手動改走 --peer-workflows
(LL-20261129-07,重工 R10)。本版只換 apply 的編號步:
  ① 程式檔(.py / .ps1 / .psm1)不分系統照舊進 --scope(VCGC 中央編號本來就替各系統的程式檔發 VIA-<系統>-* 號)
  ② VCGC / SUP 自己的冊照舊進 --scope
  ③ VDF / VRN / VAP 的工作流冊新步 → 另跑一次 `--apply --peer-workflows`(操作員 2026-11-19 裁定:VCGC 對他系統工作流冊只發號、不改冊)
  ④ 他系統自己的正本冊(VDF / VRN … 底下的 .json / .jsonl)不送 VCGC 編號 → 只點名「由該系統自己發號」(例 VDF_SSOTSync sync),不代跑
其餘全照 v0100(plan · check · record · link · --selftest;registry-sync · 圖 · record 步驟不變)。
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
import ast
import importlib.util
import json
import re
import sys
from pathlib import Path

STEM = "VIA_ChangeSync"
HERE = Path(__file__).resolve()
VERSION = "v" + HERE.stem.rsplit("_v", 1)[-1]
TAG = f"{STEM} {VERSION}"
OWN_BOOK_SYSTEMS = {"VCGC", "SUP", "OTHER"}          # 這些系統的冊由 VCGC 中央編號直接發
PEER_SYSTEMS = {"VDF", "VRN", "VAP", "VQG"}           # 這些系統的冊只發號不改冊(工作流)或由它們自己發號(正本)
PROGRAM_EXT = (".py", ".ps1", ".psm1")
SELF_ISSUER = {"VDF": "VDF_SSOTSync_v<尾版>.py sync(VDF 自發號)", "VRN": "VRN_SystemManager <尾版> 的發號動詞(VRN 自發號)",
               "VAP": "VAP 自己的發號動詞", "VQG": "VQG 自己的發號動詞"}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_" + HERE.stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
VIA = PRIOR.VIA
_ORIG = {"apply": PRIOR.apply, "TAG": PRIOR.TAG}


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def peer_supported(via: Path) -> set:
    """--peer-workflows 實際收哪些系統:讀編號引擎自己的 PEER_BOOKS(語法樹,不匯入;同一把尺,不另抄清單)。
    PR #792 Codex P2:v0123 只收 VDF / VRN 冊族;VAP 送去會回 rc 0 卻一步也沒編。讀不到 = 空集合(全部當不支援,不假綠)。"""
    reg = via / "supportive modules" / "registry"
    for p in sorted(reg.glob("CGC_MDL237_NumberingSystem_v*.py"), key=_vnum, reverse=True):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8"))
        except (OSError, SyntaxError):
            continue
        for n in tree.body:
            if isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "PEER_BOOKS" for t in n.targets):
                try:
                    stems = ast.literal_eval(n.value)
                except ValueError:
                    return set()
                return {m.group(1) for st in stems for m in [re.match(r"VIA_Workflow_([A-Z0-9]+)_SSOT$", st)] if m}
    return set()


def plan_numbering(r: dict, bk: dict, via: Path, supported: set | None = None) -> dict:
    """純規劃(不跑子行程):回 {scope: [VCGC 可直接編號的檔], peer: [系統…](要跑 --peer-workflows),
    self_issue: [(系統, 檔)], unsupported: [(系統, 步)](同儕發號不收的系統 → 點名,不假綠)}。"""
    supported = peer_supported(via) if supported is None else supported
    need = {f["need"] for f in r["findings"] if f["lamp"] in ("YELLOW", "RED")}
    scope, peer, self_issue, unsupported = [], set(), [], []

    def add(rel):
        if rel and rel not in scope:
            scope.append(rel)
    for f in r["findings"]:
        if f["lamp"] not in ("YELLOW", "RED"):
            continue
        if f["need"] == "number":
            rel = f["target"]
            sysn = PRIOR.system_of(rel, bk)
            if rel.lower().endswith(PROGRAM_EXT) or sysn in OWN_BOOK_SYSTEMS:
                add(rel)
            else:
                self_issue.append((sysn, rel))
        elif f["need"] == "number_stp":
            sysn = f.get("system") or "OTHER"
            if sysn in PEER_SYSTEMS and sysn in supported:
                peer.add(sysn)
            elif sysn in PEER_SYSTEMS:
                unsupported.append((sysn, f["target"]))
            else:
                wb = ((bk.get("systems") or {}).get(sysn) or {}).get("workflow_book")
                p = PRIOR.tail(via, wb) if wb else None
                add(p.relative_to(via).as_posix() if p else None)
    books = bk.get("books") or {}
    if "number_req" in need and books.get("requirements"):
        p = PRIOR.tail(via, books["requirements"])
        add(p.relative_to(via).as_posix() if p else None)
    return {"scope": scope, "peer": sorted(peer), "self_issue": self_issue, "unsupported": unsupported}


def apply(via: Path = VIA, base: str = "origin/main", graph: bool = False) -> int:
    r = PRIOR.run_check(via, base)
    bk = PRIOR.book(via)
    need = {f["need"] for f in r["findings"] if f["lamp"] in ("YELLOW", "RED")}
    worst = 0
    if "component" in need:                                                   # registry-sync:照 v0100
        d = PRIOR.dup_keys(via, bk)
        rc, out = PRIOR._run_console(via, "registry-sync")
        m = re.search(r"撞號 (\d+) 筆", out)
        clash = int(m.group(1)) if m else -1
        if d or clash != 0:
            print(f"[{TAG}] [RED] registry-sync 不套用:元件冊重複 key {d} · 乾跑撞號 {clash}(要 0 / 0;先查來源,不讓它改發號)")
            return 1
        rc, out = PRIOR._run_console(via, "registry-sync", "--apply")
        print(f"[{TAG}] registry-sync --apply rc {rc} · " + next((ln.strip() for ln in out.splitlines() if "元件自動編號冊" in ln), "")[:160])
        worst = PRIOR._worse(worst, 0 if rc in (0, 2) else 1)
    if need & {"number", "number_req", "number_stp"}:
        ctx = r["ctx"]
        pl = plan_numbering(r, bk, via)
        committed = [f for f in pl["scope"] if PRIOR.git(ctx["repo"], "ls-files", "--error-unmatch", ctx["prefix"] + f).strip()
                     and not PRIOR.git(ctx["repo"], "status", "--porcelain", "--", ctx["prefix"] + f).strip()]
        if committed:
            rc, out = PRIOR._run_console(via, "run", "CGC_MDL237_NumberingSystem", "--apply", "--scope", *committed)
            print(f"[{TAG}] 編號 {len(committed)} 支 rc {rc} · " + next((ln.strip() for ln in out.splitlines() if "編號只增稽核" in ln), "")[:160])
            if rc not in (0, 2):
                print(f"[{TAG}] [RED] 編號子行程 rc {rc}:編號沒完成")
                worst = 1
        if len(committed) < len(pl["scope"]):
            print(f"[{TAG}] [YELLOW] {len(pl['scope']) - len(committed)} 支還沒提交 → 先提交再編號(CGC_MDL237 規則)")
        if pl["peer"]:                                                        # 他系統工作流冊:只發號、不改冊
            rc, out = PRIOR._run_console(via, "run", "CGC_MDL237_NumberingSystem", "--apply", "--peer-workflows")
            line = next((ln.strip() for ln in out.splitlines() if "同儕工作流" in ln and "雜湊" in ln), "")
            print(f"[{TAG}] 同儕工作流編號({' · '.join(pl['peer'])})rc {rc} · {line[:160]}")
            if rc not in (0, 2):
                print(f"[{TAG}] [RED] 同儕工作流編號 rc {rc}:沒完成")
                worst = 1
        for sysn, step in pl["unsupported"]:                                  # 同儕發號不收的系統:點名、亮黃(不假綠)
            print(f"[{TAG}] [YELLOW] {sysn} 工作流新步 {step}:--peer-workflows 只收 {' / '.join(sorted(peer_supported(via))) or '(讀不到)'} 冊族"
                  f" → 擴大範圍要操作員裁定;VCGC 不代寫 {sysn} 的冊")
            worst = PRIOR._worse(worst, 2)
        for sysn, rel in pl["self_issue"]:                                    # 他系統正本:不代發
            print(f"[{TAG}] 由 {sysn} 自己發號(VCGC 不代發 · 邊界):{rel} → {SELF_ISSUER.get(sysn, sysn + ' 自己的發號動詞')}")
    for f in r["findings"]:                                                   # 圖:照 v0100
        if f["need"] == "graph":
            if graph:
                rc = PRIOR._build_graph(via, f["target"])
                print(f"[{TAG}] 建圖 {f['target']} rc {rc}")
                if rc != 0:
                    print(f"[{TAG}] [RED] 建圖 {f['target']} 沒完成(rc {rc}{' · 找不到 Hub' if rc == 3 else ''})")
                    worst = PRIOR._worse(worst, 1)
            else:
                print(f"[{TAG}] [圖] {f['target']}:{f['fix']}(apply --graph 才自動建)")
    left = [f for f in PRIOR.run_check(via, base)["findings"] if f["lamp"] in ("YELLOW", "RED")]
    auto = {"component", "number", "number_req", "number_stp"}
    for f in left:
        if f["need"] in auto:
            print(f"[{TAG}] [YELLOW] 自動項沒補上:{f['need']} · {f['target']} → {f['fix']}")
            worst = PRIOR._worse(worst, 2)
        else:
            print(f"[{TAG}] 要寫內容(不代寫):{f['need']} · {f['target']} → {f['fix']}")
    print(f"[{TAG}] record " + json.dumps(PRIOR.record(via, base), ensure_ascii=False))
    return worst


def install():
    PRIOR.apply = apply
    PRIOR.TAG = TAG


def uninstall():
    PRIOR.apply = _ORIG["apply"]
    PRIOR.TAG = _ORIG["TAG"]


install()


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'FAIL'}] {name}{(' · ' + str(note)[:300]) if note and not cond else ''}", flush=True)
    uninstall()
    try:
        rc0 = PRIOR.selftest()                                               # 裁定甲:前版照它自己的判法跑
    finally:
        install()
    print(f"=== {TAG} 薄尾自測(編號步照系統邊界分流;純規劃夾具 · 零網路)===", flush=True)
    chk("⓪ 前版 v0100 自測照過", rc0 == 0)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    bk = {"systems": {"VCGC": {"roots": ["supportive modules/registry/CGC_*", "docs/handoff/ai/*"], "workflow_book": "supportive modules/registry/VIA_Workflow_VCGC_SSOT_v*.json"},
                      "VDF": {"roots": ["functional modules/VDF/*"], "workflow_book": "supportive modules/registry/VIA_Workflow_VDF_SSOT_v*.json"},
                      "VRN": {"roots": ["functional modules/VRN/*"], "workflow_book": "supportive modules/registry/VIA_Workflow_VRN_SSOT_v*.json"}},
          "books": {}}
    Y = "YELLOW"
    r = {"findings": [
        {"lamp": Y, "need": "number", "target": "functional modules/VDF/engine/VDF_ENG999_X_v0101.py"},
        {"lamp": Y, "need": "number", "target": "supportive modules/registry/CGC_MDL999_Y_v0101.py"},
        {"lamp": Y, "need": "number", "target": "functional modules/VDF/registry/VDF_SSOT_Register_v0999.json"},
        {"lamp": Y, "need": "number_stp", "target": "VDF-WKF099-STP001", "system": "VDF"},
        {"lamp": Y, "need": "number_stp", "target": "VRN-WKF099-STP001", "system": "VRN"},
        {"lamp": "INFO", "need": "number", "target": "functional modules/VRN/x.json"}]}
    pl = plan_numbering(r, bk, VIA, supported={"VDF", "VRN"})
    chk("② 程式檔不分系統進 --scope(VDF 引擎 · VCGC 模組)", pl["scope"][:2] == ["functional modules/VDF/engine/VDF_ENG999_X_v0101.py", "supportive modules/registry/CGC_MDL999_Y_v0101.py"], pl)
    chk("③ VDF / VRN 工作流新步 → --peer-workflows;他系統工作流冊不進 --scope",
        pl["peer"] == ["VDF", "VRN"] and not any("Workflow_VDF" in s or "Workflow_VRN" in s for s in pl["scope"]), pl)
    chk("④ VDF 自己的正本冊 → 點名由 VDF 自己發號,不進 --scope", pl["self_issue"] == [("VDF", "functional modules/VDF/registry/VDF_SSOT_Register_v0999.json")]
        and not any(s.endswith(".json") and "functional modules/VDF" in s for s in pl["scope"]), pl)
    chk("⑤ 只算黃 / 紅(INFO 不進編號)", not any("functional modules/VRN/x.json" in str(x) for x in pl["scope"] + [s for _, s in pl["self_issue"]]))
    vap = plan_numbering({"findings": [{"lamp": Y, "need": "number_stp", "target": "VAP-WKF099-STP001", "system": "VAP"}]}, bk, VIA, supported={"VDF", "VRN"})
    chk("⑤b VAP 工作流新步:同儕發號不收 → unsupported 點名(不進 peer、不進 scope)",
        vap["peer"] == [] and vap["unsupported"] == [("VAP", "VAP-WKF099-STP001")] and vap["scope"] == [], vap)
    real = peer_supported(VIA)
    chk("⑤c 從編號引擎讀 PEER_BOOKS(同一把尺):目前收 VDF · VRN", real == {"VDF", "VRN"}, real)
    vc = plan_numbering({"findings": [{"lamp": Y, "need": "number_stp", "target": "VCGC-WKF099-STP001", "system": "VCGC"}]}, bk, VIA)
    chk("⑥ VCGC 自己的工作流新步照舊進 --scope(尾版工作流冊)", len(vc["scope"]) == 1 and "VIA_Workflow_VCGC_SSOT_v" in vc["scope"][0] and not vc["peer"], vc)
    chk("⑦ v0100 模組已換上本版 apply(main 走本版)", PRIOR.apply is apply and PRIOR.TAG == TAG)
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    chk("⑧ 本版沒有 eval / exec、不 import 別的系統;第 3 行是加速器橋標記",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]"
        and not any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"eval", "exec"} for n in ast.walk(tree))
        and not any(isinstance(n, (ast.Import, ast.ImportFrom)) and any(x in ast.unparse(n) for x in ("VDF_", "VRN", "VQG_", "VAP_", "talib")) for n in ast.walk(tree)))
    pub = [n for n in vars(PRIOR) if not n.startswith("_") and callable(getattr(PRIOR, n)) and getattr(getattr(PRIOR, n), "__module__", "") == PRIOR.__name__]
    chk("⑨ 尾版保有前版公開名稱(TAILAPI)", all(getattr(sys.modules[__name__], n, None) is not None for n in pub), f"{len(pub)} 支")
    print(f"  [計] {TAG} 本版 {sum(ok)}/{len(ok)} · 前版 {'PASS' if rc0 == 0 else 'FAIL'} · 合計 {'PASS' if all(ok) else 'FAIL'}", flush=True)
    return 0 if all(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    install()
    return PRIOR.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
