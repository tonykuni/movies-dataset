#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""CGC_MDL274_HealthMatrix v0117 — 薄尾(v0116 以前一字不動):清冊鎖 SHA 的原件,出網橋看治理它的 runner

容器 2026-12-01 三系統啟動實錄:入口頁 VCGC 燈 RED,紅的只有三列「出網無網橋」——
  VCGC_TokenSavingToolkit/v0311/VIA_PanoramaFusion_SuperEngine_v0311.py · v0312/VIA_PanoramaFusion_SuperEngine_v0312.py · v0312/test_desktop_v0312.py。
  三支都是外來發布包的原件,位元組由同夾 VIA_Release_Manifest_v####.json 鎖了 SHA-256(改一個位元就破鎖),不能插橋;
  治理方式是同夾的 AccelRunner 薄尾(加速器 · 鎖定視覺)—— 2026-12-01 起 v0311 runner v0101 · v0312 runner v0102 也經語法樹導入
  鎖冊網路工具、執行時載到才交原件(各自自測 5/5)。
本版只換 sm_health 一個名字(前版鏈上指到它的地方一起換):前版算完後,對「紅 · 出網無網橋 · AST 好」的列再看一次 ——
  ① 同夾有 VIA_Release_Manifest_v*.json 列了這個檔名,且 SHA-256(原樣或 LF)跟現在的檔一模一樣(原件沒被動過);
  ② 同夾有 runner 尾版:文字裡點名那本清冊,而且有 [VIA:NET-BRIDGE:v####] 標準網路工具橋。
  兩條都過 → net_ok,備註「清冊鎖原件 · 經 <runner> 網橋」,燈照前版同一套規則重算(沒號 / 沒登 / 版號洞照樣黃);
  任一條不過 → 照前版紅(原件被改過、runner 沒橋、沒進清冊都不放行)。子系統燈與 HEALTH_latest.json 照新列重算重寫。
其餘動詞(ui · portal · matrix · …)原樣轉交 v0116。不碰 TA-Lib · 不出網 · 不改別的系統的檔。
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
except Exception:
    VIA_ACCEL = None  # graceful:加速器缺席零影響
# ===== [VIA:ACCEL-BRIDGE:END] =====

import gc
import hashlib
import importlib.util
import json
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ME = Path(__file__).resolve()
_STEM = "CGC_MDL274_HealthMatrix"
TAG = "CGC_MDL274_HealthMatrix v0117"
NET_BRIDGE_RX = re.compile(r"\[VIA:NET-BRIDGE:v\d{4}\]")


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(ME)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_v0117", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name: str):
    """薄尾轉接:本版沒蓋的公開名稱照前版(TAILAPI)。"""
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


_ORIG_HEALTH = PRIOR.sm_health


def _shas(p: Path) -> set:
    b = p.read_bytes()
    return {hashlib.sha256(b).hexdigest(), hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()}


def locked_by(tail: Path) -> str | None:
    """同夾清冊列了這個檔名,且 SHA-256 跟現在的檔一樣 → 清冊檔名;否則 None。"""
    try:
        now = _shas(tail)
    except OSError:
        return None
    for mf in sorted(tail.parent.glob("VIA_Release_Manifest_v*.json")):
        try:
            files = json.loads(mf.read_text(encoding="utf-8")).get("files") or []
        except (OSError, ValueError):
            continue
        for f in files:
            if isinstance(f, dict) and f.get("name") == tail.name and str(f.get("sha256") or "").lower() in now:
                return mf.name
    return None


def governing_runner(d: Path, manifest: str) -> str | None:
    """同夾 runner 尾版:點名這本清冊而且有標準網路工具橋 → runner 檔名;否則 None。"""
    fams = {}
    for p in d.glob("*.py"):
        fam = re.sub(r"_v\d{2,4}[A-Za-z0-9]*$", "", p.stem)
        if _vnum(p) >= 0 and (fam not in fams or _vnum(p) > _vnum(fams[fam])):
            fams[fam] = p
    for fam, p in sorted(fams.items()):
        if "Runner" not in fam:
            continue
        try:
            txt = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if manifest in txt and NET_BRIDGE_RX.search(txt):
            return p.name
    return None


def _relamp(r: dict) -> str:
    sem = [x for x in str(r.get("semantic") or "").split(";") if x and "已記帳" not in x]
    if not r.get("ast_ok") or not r.get("net_ok"):
        return "RED"
    return "YELLOW" if (not r.get("accel") or not r.get("number") or not r.get("registered") or sem) else "GREEN"


def sm_health(sub, home, root, out_dir, now, required_libs=(), net_required=False):
    h = _ORIG_HEALTH(sub, home, root, out_dir, now, required_libs, net_required)
    changed = 0
    for r in h.get("files") or []:
        if r.get("lamp") != "RED" or r.get("net_note") != "無網橋" or not r.get("ast_ok"):
            continue
        tail = Path(home) / str(r.get("dir") or "") / str(r.get("tail") or "")
        mf = locked_by(tail)
        runner = governing_runner(tail.parent, mf) if mf else None
        if not runner:
            continue
        r.update(net_ok=True, net_note="清冊鎖原件 · 經 %s 網橋(%s)" % (runner, mf))
        r["lamp"] = _relamp(r)
        changed += 1
    if not changed:
        return h
    rows = h.get("files") or []
    s = h.setdefault("summary", {})
    s.update(red=sum(1 for r in rows if r["lamp"] == "RED"), yellow=sum(1 for r in rows if r["lamp"] == "YELLOW"),
             green=sum(1 for r in rows if r["lamp"] == "GREEN"), net_bad=sum(1 for r in rows if not r.get("net_ok")), vendored_ok=changed)
    h["lamp"] = "RED" if (s["red"] or s.get("libs_missing")) else ("YELLOW" if (s["yellow"] or not h.get("fn_matrix") or not h.get("table_header")) else "GREEN")
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    (Path(out_dir) / "HEALTH_latest.json").write_text(json.dumps(h, ensure_ascii=False, indent=1), encoding="utf-8")
    return h


def _swap_everywhere(old, new) -> int:
    n = 0
    for ref in gc.get_referrers(old):
        if isinstance(ref, dict) and "__name__" in ref and ref is not globals():
            for k, v in list(ref.items()):
                if v is old:
                    ref[k] = new
                    n += 1
    return n


PATCHED = _swap_everywhere(_ORIG_HEALTH, sm_health)


def main(argv=None) -> int:
    if os.environ.get("VIA_FROM_VCGC") != "YES":
        print("[VCGC] 拒絕。只能經 via-vcgc。")
        return 2
    a = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in a[:2]:
        return selftest()
    return PRIOR.main(a)


def _pkg(base: Path, name: str, orig_src: str, runner_src: str | None, tamper: bool = False) -> None:
    d = base / name
    d.mkdir(parents=True)
    o = d / "Vendor_Engine_v0100.py"
    o.write_text(orig_src, encoding="utf-8")
    sha = hashlib.sha256(o.read_bytes()).hexdigest()
    (d / "VIA_Release_Manifest_v0100.json").write_text(json.dumps({"files": [{"name": o.name, "sha256": sha}]}), encoding="utf-8")
    if tamper:
        o.write_text(orig_src + "\n# changed\n", encoding="utf-8")
    if runner_src is not None:
        (d / "Vendor_AccelRunner_v0100.py").write_text(runner_src, encoding="utf-8")


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  [OK] " if cond else "  [FAIL] ") + name + ((" · " + str(note)[:300]) if note and not cond else ""), flush=True)

    print("=== %s 自測(暫存樹;不讀本機狀態)===" % TAG, flush=True)
    src = ME.read_text(encoding="utf-8")
    chk("① 加速器橋在且執行時載到 · 零 TA-Lib · 不設同意閘 · 不含本機路徑", VIA_ACCEL is not None and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M) and "C:\\Users\\" + "tonyk" not in src)
    chk("② 前版鏈上指到 sm_health 的地方都換成本版(TAILAPI 取到的也是)· 本檔留著原函式", PATCHED >= 1 and PRIOR.sm_health is sm_health
        and _ORIG_HEALTH is not sm_health, PATCHED)
    eng = "# [VIA:ACCEL-BRIDGE:v0111]\nimport urllib.request\n\n\ndef go():\n    return urllib.request.urlopen\n"
    good_runner = "# [VIA:ACCEL-BRIDGE:v0111]\n# ===== [VIA:NET-BRIDGE:v0100] =====\nMANIFEST = 'VIA_Release_Manifest_v0100.json'\n"
    with tempfile.TemporaryDirectory(prefix="hm117_") as td:
        root = Path(td)
        home = root / "supportive modules"
        _pkg(home, "ok_pkg", eng, good_runner)
        _pkg(home, "tampered", eng, good_runner, tamper=True)
        _pkg(home, "no_bridge", eng, good_runner.replace("[VIA:NET-BRIDGE:v0100]", "no bridge"))
        _pkg(home, "no_runner", eng, None)
        h = sm_health("VCGC", home, root, root / "out", "2026-12-01T00:00:00")
        by = {r["dir"]: r for r in h["files"] if r["family"] == "Vendor_Engine"}
        chk("③ 清冊鎖 SHA + runner 有網橋 → 不再紅(net_ok · 備註寫 runner 與清冊)", by["ok_pkg"]["lamp"] != "RED" and by["ok_pkg"]["net_ok"]
            and "Vendor_AccelRunner_v0100.py" in by["ok_pkg"]["net_note"], by["ok_pkg"])
        chk("④ 原件被改過(SHA 對不上)· runner 沒網橋 · 沒有 runner → 照前版紅", all(by[k]["lamp"] == "RED" and by[k]["net_note"] == "無網橋"
            for k in ("tampered", "no_bridge", "no_runner")), {k: (by[k]["lamp"], by[k]["net_note"]) for k in by})
        disk = json.loads((root / "out" / "HEALTH_latest.json").read_text(encoding="utf-8"))
        chk("⑤ 子系統燈與計數照新列重算,HEALTH_latest.json 同步重寫", disk["summary"]["red"] == 3 == h["summary"]["red"]
            and disk["summary"].get("vendored_ok") == 1 and disk["lamp"] == h["lamp"] == "RED", (h["summary"], h["lamp"]))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑥ 前版 v0116 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    import subprocess
    pr = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                        timeout=900, env=dict(os.environ, VIA_FROM_VCGC="YES"))
    chk("⑦ 直接前版 %s 自測單獨跑過(裁定甲)" % PRIOR_PATH.name, pr.returncode == 0, pr.stdout[-300:])
    good = all(ok)
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if good else "FAIL"), flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
