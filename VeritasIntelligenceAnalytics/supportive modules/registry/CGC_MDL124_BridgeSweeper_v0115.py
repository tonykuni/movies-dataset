#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""CGC_MDL124_BridgeSweeper v0115 — 薄尾(v0114 以前一字不動):清冊鎖 SHA 的原件經同夾 runner 進場 = 加速器生效(同一把尺)

實錄(2026-12-04,容器 · CGC_SystemManager v0129 launch 的 accel 道):VCGC 黃「只有標記 2」=
  supportive modules/VCGC_TokenSavingToolkit/v0311/VIA_PanoramaFusion_SuperEngine_v0311.py 與 v0312/…_v0312.py。
  兩支是外來發布包原件,位元組由同夾 VIA_Release_Manifest_v####.json 逐檔鎖 SHA-256(VCGC-REQ310 / 315:注橋會打破清冊);
  同夾 runner(VIA_PanoramaFusionV0311_AccelRunner 尾版 · V0312 尾版)第 3 行標記 + 語法樹真的匯入 VIA_SuperAccel_Module,
  再以 load_engine() 在同一個行程 exec_module 原件 → 執行時加速器確實載到。via_bridge_sweeper v0108 與 HealthMatrix v0117
  早就照「清冊 SHA 相同 + 同夾 runner 治理」判網路橋,本家族卻仍判 MARKER_ONLY,而且 --apply 會往原件注橋、打破清冊。
本版(只改判法,不改任何檔):
  ① classify 包一層:前版判 MARKER_ONLY / MISSING 的檔,若 —— 同夾有 VIA_Release_Manifest_*.json 列了它且 sha256 相同(LF 正規化)
     · 同夾 *AccelRunner_v*.py 尾版的語法樹匯入可接受的加速器模組且執行時載得到 · 尾版文字點名該清冊 · ENGINE_GLOB 對得上這個檔名
     · runner 家族有 load_engine(exec_module 同行程載原件)
     · 沒有繞過 runner 的入口:同夾 .ps1 / .psm1 / .cmd / .bat 不點名原件、原件也不把自己(ENGINE_FILE)接在 python 後面產生指令
       (PR #869 Codex P1:只有 runner 在、啟動路徑仍直起原件 = 執行時沒載到加速器,不能算生效)
     —— 全過才改判 EFFECTIVE,note 寫「經 runner … 同行程載入」;任一條不過照前版,note 點名是哪個入口繞過。
     實樹(2026-12-04):v0311 有 VIA_PanoramaFusion_Start_v0311.ps1 直起原件、v0312 原件 ui 指令範本直起自己 → 兩支照前版 MARKER_ONLY;
     要轉生效得把這兩條入口改經 runner(改 .ps1 不在授權內 · 原件清冊鎖 SHA 不改 → 待操作員)。
  ② --apply 守門:清冊列名且 SHA 相同的檔一律不注(結果 MANIFEST_LOCKED · 理由照寫);其餘照前版。
  ③ 分母不變(不是豁免,不縮範圍);網路判法不變(那是 via_bridge_sweeper / HealthMatrix 的事)。
零網路 · 零 TA-Lib · 不 import 他系統 · 原件與前版一字不動。用法同 v0114 | --selftest
"""
from __future__ import annotations
# ===== [VIA:ACCEL-BRIDGE:v0111] SuperAccel 加速器橋(從 TEMP 跑時改由工作目錄 / VIA_REPO 找倉;graceful) =====
try:
    import os as _sa_os
    import sys as _sa_sys
    from pathlib import Path as _sa_Path
    _sa_hit = None
    _sa_roots = [_sa_Path(__file__).resolve(), _sa_Path.cwd().resolve()]
    if _sa_os.environ.get("VIA_REPO"):
        _sa_roots.append(_sa_Path(_sa_os.environ["VIA_REPO"]).resolve())
    for _sa_r in _sa_roots:
        for _sa_q in (_sa_r, *_sa_r.parents):
            for _sa_c in (_sa_q / "supportive modules", _sa_q / "VeritasIntelligenceAnalytics" / "supportive modules"):
                if (_sa_c / "VIA_SuperAccel_Module.py").exists():
                    _sa_hit = _sa_c
                    break
            if _sa_hit:
                break
        if _sa_hit:
            break
    if _sa_hit and str(_sa_hit) not in _sa_sys.path:
        _sa_sys.path.insert(0, str(_sa_hit))
    import VIA_SuperAccel_Module as VIA_ACCEL  # noqa: N816
except Exception:  # noqa: BLE001
    VIA_ACCEL = None  # graceful:加速器缺席零影響(自測會把它記成紅)
# ===== [VIA:ACCEL-BRIDGE:END] =====

import ast
import fnmatch
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "CGC_MDL124_BridgeSweeper"
VERSION = "v0115"
MANIFEST_GLOB = "VIA_Release_Manifest_*.json"
RUNNER_GLOB = "*AccelRunner_v*.py"


def _vnum_v0115(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum_v0115(p) < _vnum_v0115(__file__)), key=_vnum_v0115)
_spec = importlib.util.spec_from_file_location(STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
for _n, _v in vars(PRIOR).items():
    if not _n.startswith("__") and _n not in globals():
        globals()[_n] = _v


def _chain() -> list:
    out, m, seen = [], PRIOR, set()
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        out.append(m)
        m = vars(m).get("PRIOR")
    return out


def _owner(name: str):
    """鏈上真正定義 `name` 的那一層(v0114 會把前版全域抄進自己,不能只看 vars)。"""
    for m in _chain():
        f = vars(m).get(name)
        if callable(f) and getattr(f, "__module__", None) == m.__name__:
            return m
    raise LookupError(name)


CLS_HOME = _owner("classify")                       # v0112:v0113 effective 叫的是 PRIOR.classify = 這一層
_CLASSIFY_PREV = CLS_HOME.classify
_BODY_REF = PRIOR._BODY                             # 前版 apply 叫的是 _BODY["inject"](同一個 dict)
_INJECT_PREV = _BODY_REF["inject"]


def sha_lf(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def manifest_lock(p: Path) -> Path | None:
    """同夾發布清冊列了這個檔、sha256 一樣(LF 正規化或原位元組)→ 回清冊路徑;否則 None。"""
    p = Path(p)
    try:
        raw = p.read_bytes()
    except OSError:
        return None
    shas = {hashlib.sha256(raw).hexdigest(), hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest()}
    for mf in sorted(p.parent.glob(MANIFEST_GLOB)):
        try:
            d = json.loads(mf.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for f in d.get("files") or []:
            if isinstance(f, dict) and f.get("name") == p.name and str(f.get("sha256") or "").lower() in shas:
                return mf
    return None


def _const_str(tree: ast.AST, name: str) -> str:
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            if isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                return node.value.value
    return ""


def governing_runner(p: Path, probe: dict) -> tuple:
    """(runner 路徑, 清冊路徑) 或 (None, 原因)。全部條件見檔頭 ①。"""
    p = Path(p)
    mf = manifest_lock(p)
    if mf is None:
        return None, "不在同夾發布清冊或 SHA 不同"
    runners = sorted(p.parent.glob(RUNNER_GLOB), key=_vnum_v0115)
    if not runners:
        return None, "清冊鎖 SHA,但同夾沒有 runner"
    tail = runners[-1]
    try:
        src = tail.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src)
    except (OSError, SyntaxError) as exc:
        return None, "runner 讀不到 / 語法錯 " + type(exc).__name__
    mods, err = CLS_HOME.accel_imports(src)
    ok = [m for m in sorted(mods or ()) if probe.get(m, "ok" if CLS_HOME.ACCEPT_RE.match(m) else "沒測") == "ok"]
    if err or not ok:
        return None, "runner %s 沒有載得到的加速器匯入" % tail.name
    if mf.name not in src:
        return None, "runner %s 沒點名清冊 %s" % (tail.name, mf.name)
    glob_ = _const_str(tree, "ENGINE_GLOB")
    if not glob_ or not fnmatch.fnmatch(p.name, glob_):
        return None, "runner %s 的 ENGINE_GLOB 對不上這個檔" % tail.name
    fam = re.sub(r"_v\d{4}$", "", tail.stem)
    loads = False
    for r in p.parent.glob(fam + "_v*.py"):
        try:
            t = ast.parse(r.read_text(encoding="utf-8", errors="replace"))
        except (OSError, SyntaxError):
            continue
        for fn in ast.walk(t):
            if isinstance(fn, ast.FunctionDef) and fn.name == "load_engine" and "exec_module" in ast.unparse(fn):
                loads = True
    if not loads:
        return None, "runner 家族沒有同行程載原件的 load_engine"
    return tail, mf


SELF_LAUNCH_RE = re.compile(r"""\[\s*['"]python[0-9.]*['"][^\]]*\bENGINE_FILE\b""")


def bypass_paths(p: Path) -> list:
    """還在直接起原件、不經 runner 的入口(有一個就不算生效)。
    同夾 .ps1 / .psm1 / .cmd / .bat 文字點名原件檔名;或原件自己把 ENGINE_FILE = 自己 接在 python 後面產生指令。"""
    hits = []
    for pat in ("*.ps1", "*.psm1", "*.cmd", "*.bat"):
        for f in sorted(p.parent.glob(pat)):
            try:
                if p.name in f.read_text(encoding="utf-8", errors="replace"):
                    hits.append(f.name)
            except OSError as exc:
                hits.append("%s(讀不到:%s)" % (f.name, type(exc).__name__))
    try:
        src = p.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src)
    except (OSError, SyntaxError) as exc:
        return hits + ["原件讀不到 / 語法錯 " + type(exc).__name__]
    if _const_str(tree, "ENGINE_FILE") == p.name and SELF_LAUNCH_RE.search(src):
        hits.append(p.name + " 自己產生的指令(python … ENGINE_FILE)")
    return hits


def classify(p: Path, probe: dict) -> tuple:
    st, note = _CLASSIFY_PREV(p, probe)
    if st not in ("MARKER_ONLY", "MISSING"):
        return st, note
    run, why = governing_runner(p, probe)
    if run is None:
        return st, note
    bad = bypass_paths(p)
    if bad:
        return st, "runner %s 在,但仍有入口直接起原件、不經 runner:%s" % (run.name, " · ".join(bad)[:200])
    return "EFFECTIVE", "經 runner %s 同行程載入(清冊 %s 鎖 SHA 的原件,不注橋;沒有繞過 runner 的入口)" % (run.name, why.name)


def inject(rel, kind="accel", *a, **kw):
    via = Path(_BODY_REF.get("VIA") or HERE.parents[1])
    mf = manifest_lock(via / rel)
    if mf is not None:
        return {"state": "MANIFEST_LOCKED", "why": "同夾發布清冊 %s 鎖 SHA;注橋會打破清冊(VCGC-REQ310 / 315)" % mf.name}
    return _INJECT_PREV(rel, kind, *a, **kw)


CLS_HOME.classify = classify
_BODY_REF["inject"] = inject


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def selftest() -> int:
    ok = []

    def chk(n, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("PASS" if cond else "FAIL", n, (" · " + str(note)[:240]) if note else ""), flush=True)

    print("=== %s %s · 自測(暫存夾造檔 · 零網路)===" % (STEM, VERSION), flush=True)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("① 加速器執行時載到(VIA_ACCEL is not None)· 第 3 行標記", VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE:"))
    chk("② classify 換在真正定義它的那層(v0112)· inject 換在共用 _BODY", Path(CLS_HOME.__file__).stem == STEM + "_v0112"
        and CLS_HOME.classify is classify and _BODY_REF["inject"] is inject, Path(CLS_HOME.__file__).stem)
    probe = {"VIA_SuperAccel_Module": "ok"}
    sup = HERE.parent
    with tempfile.TemporaryDirectory(prefix="mdl124_v0115_") as td:
        t = Path(td)
        (t / "VIA_SuperAccel_Module.py").write_text("X = 1\n", encoding="utf-8")
        kit = t / "kit"
        kit.mkdir()
        eng = kit / "Eng_SuperEngine_v0311.py"
        eng.write_bytes(b"#!/usr/bin/env python3\r\n# -*- coding: utf-8 -*-\r\n# [VIA:ACCEL-BRIDGE:v0311]\r\nimport os\r\n")
        (kit / "VIA_Release_Manifest_v0311.json").write_text(json.dumps(
            {"files": [{"name": eng.name, "sha256": sha_lf(eng)}]}), encoding="utf-8")
        runner_src = ("# a\n# b\n# [VIA:ACCEL-BRIDGE:v0111]\nimport sys\nsys.path.insert(0, %r)\nimport VIA_SuperAccel_Module as VIA_ACCEL\n"
                      "import importlib.util\nMANIFEST = 'VIA_Release_Manifest_v0311.json'\nENGINE_GLOB = 'Eng_SuperEngine_v*.py'\n"
                      "def load_engine(p):\n    s = importlib.util.spec_from_file_location('e', p)\n    m = importlib.util.module_from_spec(s)\n"
                      "    s.loader.exec_module(m)\n    return m\n") % str(t)
        (kit / "Eng_AccelRunner_v0101.py").write_text(runner_src, encoding="utf-8")
        before = _CLASSIFY_PREV(eng, probe)[0]
        st, note = classify(eng, probe)
        chk("③ 清冊鎖 SHA(CRLF 原件 · LF 正規化相同)+ 同夾 runner 有載得到的加速器 · 點名清冊 · ENGINE_GLOB 對上 · 同行程 load_engine → EFFECTIVE",
            before == "MARKER_ONLY" and st == "EFFECTIVE" and "經 runner" in note, (before, st, note))
        r = inject(str(eng), "accel")
        chk("④ --apply 守門:清冊鎖 SHA 的檔不注 → MANIFEST_LOCKED · 原件位元組沒變",
            r.get("state") == "MANIFEST_LOCKED" and eng.read_bytes().startswith(b"#!/usr/bin/env python3\r\n"), r)
        (kit / "Eng_AccelRunner_v0101.py").write_text(runner_src.replace("import VIA_SuperAccel_Module as VIA_ACCEL\n", ""), encoding="utf-8")
        chk("⑤ runner 沒有加速器匯入 → 照前版 MARKER_ONLY(不放水)", classify(eng, probe)[0] == "MARKER_ONLY")
        (kit / "Eng_AccelRunner_v0101.py").write_text(runner_src.replace("    s.loader.exec_module(m)\n", "    pass\n"), encoding="utf-8")
        chk("⑥ runner 沒有同行程 exec_module → 照前版 MARKER_ONLY", classify(eng, probe)[0] == "MARKER_ONLY")
        (kit / "Eng_AccelRunner_v0101.py").write_text(runner_src.replace("Eng_SuperEngine_v*.py", "Other_v*.py"), encoding="utf-8")
        chk("⑦ ENGINE_GLOB 對不上 → 照前版", classify(eng, probe)[0] == "MARKER_ONLY")
        (kit / "Eng_AccelRunner_v0101.py").write_text(runner_src, encoding="utf-8")
        eng.write_bytes(eng.read_bytes() + b"# changed\n")
        chk("⑧ 原件被改(SHA 對不上)→ 照前版 MARKER_ONLY · 也不擋注橋(交前版判)",
            classify(eng, probe)[0] == "MARKER_ONLY" and manifest_lock(eng) is None)
        bare = t / "bare_v0100.py"
        bare.write_text("# a\n# b\n# [VIA:ACCEL-BRIDGE:v0111]\nX = 1\n", encoding="utf-8")
        chk("⑨ 清冊外的一般檔 → 照前版 MARKER_ONLY", classify(bare, probe)[0] == "MARKER_ONLY")
        # ⑭ 繞過 runner 的入口:同夾 .ps1 直起原件 / 原件自己產生 python … ENGINE_FILE 指令 → 不算生效
        eng.write_bytes(b"#!/usr/bin/env python3\r\n# -*- coding: utf-8 -*-\r\n# [VIA:ACCEL-BRIDGE:v0311]\r\nimport os\r\n")
        st0 = classify(eng, probe)[0]
        (kit / "Start.ps1").write_text('& python -X utf8 (Join-Path $PSScriptRoot "%s") @args\n' % eng.name, encoding="utf-8")
        st1, n1 = classify(eng, probe)
        (kit / "Start.ps1").unlink()
        self_src = eng.read_bytes() + b"ENGINE_FILE = \"Eng_SuperEngine_v0311.py\"\nprefix = ['python', '-X', 'utf8', ENGINE_FILE]\n"
        eng.write_bytes(self_src)
        (kit / "VIA_Release_Manifest_v0311.json").write_text(json.dumps({"files": [{"name": eng.name, "sha256": sha_lf(eng)}]}), encoding="utf-8")
        st2, n2 = classify(eng, probe)
        chk("⑭ 繞過 runner:沒入口時 EFFECTIVE;同夾 .ps1 直起原件 → MARKER_ONLY 並點名 .ps1;原件自產 python … ENGINE_FILE → MARKER_ONLY",
            st0 == "EFFECTIVE" and st1 == "MARKER_ONLY" and "Start.ps1" in n1 and st2 == "MARKER_ONLY" and "ENGINE_FILE" in n2, (st0, st1, st2))
    real_probe = CLS_HOME.runtime_probe(sup)
    kits = [sup / "VCGC_TokenSavingToolkit" / v / ("VIA_PanoramaFusion_SuperEngine_%s.py" % v) for v in ("v0311", "v0312")]
    got = [classify(k, real_probe) for k in kits if k.is_file()]
    chk("⑩ 實樹:v0311 / v0312 原件仍有直起入口(Start_v0311.ps1 · v0312 ui 指令範本)→ 照實 MARKER_ONLY 並點名 · 原件一字不動",
        len(got) == 2 and all(s == "MARKER_ONLY" and "不經 runner" in n for s, n in got), [(s, n[-60:]) for s, n in got])
    cp = subprocess.run([sys.executable, "-B", str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=1800, cwd=str(HERE))
    chk("⑪ 直接前版 %s 自測單獨跑過" % PRIOR_PATH.name, cp.returncode == 0, (cp.stdout or "")[-200:])
    me = sys.modules.get(__name__)
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    chk("⑫ 前版公開名稱本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    try:
        ast.parse(src)
        compile(src, __file__, "exec")
        good = True
    except SyntaxError:
        good = False
    chk("⑬ ast.parse + compile 過", good)
    n = sum(ok)
    print("[計] %s %s 自測 %d/%d · %s" % (STEM, VERSION, n, len(ok), "PASS" if n == len(ok) else "FAIL"), flush=True)
    return 0 if n == len(ok) else 1


def main() -> int:
    a = sys.argv[1:]
    if a == ["--selftest"]:
        return selftest()
    return PRIOR.main()


if __name__ == "__main__":
    raise SystemExit(main())
