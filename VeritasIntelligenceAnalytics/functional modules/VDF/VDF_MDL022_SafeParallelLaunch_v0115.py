#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
r"""VDF_MDL022_SafeParallelLaunch v0115 — 薄尾(v0100–v0114 一字不動):工作圖加「⓪e 站名額表」,擷取等它過才起

操作員 2026-12-04「依照你建議速度優化完整性 · 參數 json 統一管理 · 掛上原本排程優化引擎來進行優化」。
擷取入口 VDF_MDL012_FetchGroups v0114 起,同一個站(twse_www · tpex · yahoo · fred …)同時只放參數冊
VDF_Unified_Params 尾版 host_lanes 寫的名額;冊裡沒有 host_lanes = 擷取子行程一支都不起(fail closed)。
本版把這件事掛進排程引擎的工作圖(v0101 build_jobs,經 v0102 的包裝照舊):
  ⓪e hosts = MDL012 尾版 `hosts` 動詞(只讀參數冊、不連外):rc 0 全對應 · rc 2 有引擎沒對應(走 1 名額共用道,軟黃)·
       rc 3 冊沒有 host_lanes(硬紅)→ 擷取 ① 不起(Supervisor 的 needs 擋)。
  ① fetch 的 needs 從 ["gate"] 變 ["gate", "hosts"];沒有擷取(--skip-fetch / 沒有 ActivateVDF)就不加 ⓪e。
其餘工作、道數、監工、收尾照前版。自測照裁定甲:本版 + 直接前版 v0114。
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
# ===== [VIA:NET-BRIDGE:v0100] 統包網路工具橋(批115 VDF 全導入令;graceful 零行為變更) =====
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
except Exception:
    VIA_NET_TOOL_PATH = None


def _via_net():
    """統包唯一網路工具惰性載入(法遵雙閘 VIA_NET_CONSENT);缺席回 None(誠實)"""
    if VIA_NET_TOOL_PATH is None:
        return None
    try:
        import importlib.util as _nb_ilu
        _nb_spec = _nb_ilu.spec_from_file_location("VIA_NET_UNIFIED", VIA_NET_TOOL_PATH)
        _nb_mod = _nb_ilu.module_from_spec(_nb_spec)
        _nb_spec.loader.exec_module(_nb_mod)
        return _nb_mod
    except Exception:
        return None
# ===== [VIA:NET-BRIDGE:END] =====

import contextlib
import importlib.util
import io
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STEM = "VDF_MDL022_SafeParallelLaunch"
VERSION = "v0115"
TAG = f"{STEM} {VERSION}"
HOSTS_JOB = "hosts"
HOSTS_TITLE = "⓪e 站名額表(參數冊 host_lanes · 同站同時只放名額 · 冊不在 = 擷取不起)"
HOSTS_SOFT = (2,)
HOSTS_TIMEOUT = 300


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(str(p)).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(f"{STEM}_prior_for_{VERSION}", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)              # v0114
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def _base():
    """沿前版鏈(PRIOR / B)找到工作圖本體:有 build_jobs 與 Supervisor、自己沒有包裝表 _ORIG 的那一支(v0101)。"""
    seen, m = set(), PRIOR
    while m is not None and id(m) not in seen:
        seen.add(id(m))
        v = vars(m)
        if callable(v.get("build_jobs")) and "Supervisor" in v and "_ORIG" not in v:
            return m
        m = v.get("PRIOR") or v.get("B")
    raise RuntimeError("前版鏈找不到工作圖本體(build_jobs + Supervisor)")


B = _base()


def add_hosts_job(jobs: list, t: dict, py: str) -> list:
    """有擷取 ① 才加 ⓪e;① 的 needs 補上 hosts。已加過就不重加(冪等)。"""
    fetch = [j for j in jobs if j.get("id") == "fetch"]
    if not fetch or not t.get("fetchgroups"):
        return jobs
    if not any(j.get("id") == HOSTS_JOB for j in jobs):
        at = jobs.index(fetch[0])
        jobs.insert(at, {"id": HOSTS_JOB, "title": HOSTS_TITLE, "cmd": [py, "-B", str(t["fetchgroups"]), "hosts"],
                         "needs": [], "soft": HOSTS_SOFT, "timeout": HOSTS_TIMEOUT})
    for j in fetch:
        if HOSTS_JOB not in j["needs"]:
            j["needs"] = list(j["needs"]) + [HOSTS_JOB]
    return jobs


def _wrap(orig):
    def build_jobs(t: dict, a: dict, py: str = sys.executable) -> list:
        return add_hosts_job(orig(t, a, py), t, py)
    build_jobs._via_v0115_orig = orig
    return build_jobs


def install() -> bool:
    """把工作圖本體的 build_jobs 包一層(v0102 的 install 會把這層當原件再包,順序不變)。冪等。"""
    cur = vars(B)["build_jobs"]
    if getattr(cur, "_via_v0115_orig", None) is not None:
        return False
    B.build_jobs = _wrap(cur)
    return True


def uninstall() -> None:
    cur = vars(B)["build_jobs"]
    orig = getattr(cur, "_via_v0115_orig", None)
    if orig is not None:
        B.build_jobs = orig


install()


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if args[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(args)


def selftest() -> int:
    buf = io.StringIO()
    uninstall()                                  # 前版自測看的是前版的工作圖(⓪ 段 4 支)
    try:
        with contextlib.redirect_stdout(buf):
            rc_prior = PRIOR.selftest()
    finally:
        install()
    lines = buf.getvalue().splitlines()
    for ln in lines:
        print(ln, flush=True)
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(f"  [{'OK' if cond else 'NG'}] {name}" + (f" · {str(note)[:300]}" if note and not cond else ""), flush=True)

    print(f"=== {TAG} · 薄尾自測(裁定甲:本版 + 直接前版 v0114)===", flush=True)
    ng = [ln.strip()[:160] for ln in lines if "[NG]" in ln or "[FAIL]" in ln]
    chk("① 直接前版 v0114 的自測全過", rc_prior == 0 and not ng, (rc_prior, ng[:3]))
    fake_t = {k: Path(f"/x/{k}.py") for k in ("manager", "eng239", "eng240", "fetchgroups", "activate", "macro")}
    a = {"start": "2018-01-01", "slots": 4, "timeout": 10, "skip_fetch": False, "data_home_resolved": None}
    jb = B.build_jobs(fake_t, dict(a), "py")
    by = {j["id"]: j for j in jb}
    chk("② 工作圖有 ⓪e:MDL012 尾版 hosts 動詞 · 無相依 · 軟 rc 2 · 排在 ① 前",
        HOSTS_JOB in by and by[HOSTS_JOB]["cmd"] == ["py", "-B", "/x/fetchgroups.py", "hosts"] and by[HOSTS_JOB]["needs"] == []
        and tuple(by[HOSTS_JOB]["soft"]) == HOSTS_SOFT and [j["id"] for j in jb].index(HOSTS_JOB) < [j["id"] for j in jb].index("fetch"), jb[:6])
    chk("③ ① 擷取等橋閘與 ⓪e 兩個(needs = gate + hosts);收尾四支照舊等 ①",
        by.get("fetch", {}).get("needs") == ["gate", HOSTS_JOB] and all(by[k].get("after") == ["fetch"] for k in ("sync", "datamatrix", "macro", "closeout")),
        {k: (by[k].get("needs"), by[k].get("after")) for k in by})
    jb2 = B.build_jobs(fake_t, dict(a, skip_fetch=True), "py")
    chk("④ 沒有擷取(--skip-fetch)→ 不加 ⓪e", not any(j["id"] == HOSTS_JOB for j in jb2) and not any(j["id"] == "fetch" for j in jb2))
    again = add_hosts_job(jb, fake_t, "py")
    chk("⑤ 冪等:再加一次 ⓪e 不重複、needs 不重複 · install 第二次不再包",
        sum(1 for j in again if j["id"] == HOSTS_JOB) == 1 and by["fetch"]["needs"].count(HOSTS_JOB) == 1 and install() is False)
    v0102 = next((m for m in (sys.modules.get(n) for n in list(sys.modules)) if m is not None and vars(m).get("B") is B and "_ORIG" in vars(m)), None)
    wrapped = []
    if v0102 is not None:
        v0102.install()
        try:
            jr = [j for j in B.build_jobs(fake_t, dict(a, refill_apply=True), "py") if j["id"] in ("fetch", HOSTS_JOB)]
            wrapped = [j["id"] for j in jr]
            fcmd = next((j["cmd"] for j in jr if j["id"] == "fetch"), [])
        finally:
            v0102.uninstall()
    chk("⑥ 跟 v0102 的包裝疊得起來:--refill-apply 照帶 · ⓪e 照在 · 還原後仍是本版這層",
        v0102 is not None and set(wrapped) == {"fetch", HOSTS_JOB} and fcmd[-1:] == ["--refill-apply"]
        and getattr(vars(B)["build_jobs"], "_via_v0115_orig", None) is not None, wrapped)
    fg = B.tails().get("fetchgroups")
    pr = subprocess.run([sys.executable, "-B", str(fg), "hosts"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=HOSTS_TIMEOUT) if fg else None
    chk("⑦ 倉內實跑 ⓪e(MDL012 尾版 hosts · 只讀參數冊):rc 0 引擎全有站對應",
        pr is not None and pr.returncode == 0,
        (fg and Path(str(fg)).name, pr and pr.returncode, pr and (pr.stdout or pr.stderr)[-200:]))
    pub = [k for k, v in vars(PRIOR).items() if not k.startswith("_") and callable(v)]
    me = sys.modules.get(__name__)
    chk("⑧ 前版 v0114 的公開名稱從本版都拿得到(TAILAPI)", bool(pub) and all(hasattr(me, k) for k in pub), len(pub))
    src = Path(__file__).read_text(encoding="utf-8")
    chk("⑨ 加速器 · 網路工具橋在且載到 · 零 TA-Lib · 不設同意閘 · 不含本機路徑", VIA_ACCEL is not None and VIA_NET_TOOL_PATH is not None
        and src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE") and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M) and "C:\\Users\\" + "tonyk" not in src)
    good = all(ok)
    print(f"[selftest] {TAG} {sum(ok)}/{len(ok)} {'PASS' if good else 'FAIL'} · 直接前版 v0114 {'PASS' if rc_prior == 0 else 'rc ' + str(rc_prior)}", flush=True)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
