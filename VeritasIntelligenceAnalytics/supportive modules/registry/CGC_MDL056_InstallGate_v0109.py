#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""CGC_MDL056_InstallGate v0109 — 薄尾(v0108 以前一字不動):特殊環境件也能經 VCGC 規劃、裝進它自己的境(VCGC-REQ362)

2026-12-06 容器實錄(操作員令「導入 twstock 用 VCGC 下載」):
  via-install --plan-check twstock → v0105 route() 照 Baseline families.data_fetch 把 twstock 分到 via_vdf_312(不進 base,對),
  但計畫是空的、只印「NEXT(特殊環境):via-envgov plan → apply」;而 via-envgov(CGC_MDL135)的家族組只收 base 已裝的件
  (_pins_for_bundle 照 base 版本釘),base 沒裝過的新件不會進它的計畫 → 新件沒有任何 VCGC 路可以裝。
本版(只補這個缺口,base 那段照前版):
  ① --plan-check:route() 分出的特殊件,在同意閘開著時用三鏡像零安裝解析(--no-deps · 只收 wheel · 照目標境的 Python 版),
     取官方共識版釘版;目標境在本機 → 讀它已裝的件,逐條比 requires_dist:缺的件一起解析釘版、已裝但版本不合 = 紅(不改它境既有件)。
     目標境不在 → 黃,NEXT 印 via-envgov apply --approve(建境仍由操作員的手,裁定 8),建好再重跑 --plan-check。
     結果寫進同一份 PLANCHECK_latest.json 的 special_plan(base 的 plan 欄不動)。
  ② --from-plan:base 有計畫才照前版裝;special_plan 逐境以 `uv pip install --python <境> --no-deps <釘版…>`
     (沒有 uv 才用該境自己的 pip)裝,裝完重讀該境版本對帳,記 LibRegistry 帳(mode=install_from_plan_special)。
     目標境不在 / 計畫過期 / 別台機器 / 同意閘沒開 → 零安裝 rc 3。
  ③ 不建境、不刪境、不改 base;同意閘只認執行行程自己的環境變數(本檔不寫)。本檔不出網:解析與安裝都在 pip / uv 子行程。
動詞照前版:--plan-check <件…> | --from-plan | --selftest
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
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

try:
    from packaging.requirements import Requirement
    from packaging.version import InvalidVersion, Version
except ImportError:  # pragma: no cover  pip 內附同一份
    from pip._vendor.packaging.requirements import Requirement
    from pip._vendor.packaging.version import InvalidVersion, Version

HERE = Path(__file__).resolve()
FAMILY = "CGC_MDL056_InstallGate"
TAG = "CGC_MDL056_InstallGate v0109"
VERBS = ("--plan-check", "--from-plan", "--selftest")          # 動詞照前版;本版沒有新增
ENVGOV_FAMILY = "CGC_MDL135_EnvGovernance"
DEP_ROUNDS = 3
_LAMP_RANK = {"GREEN": 0, "YELLOW": 1, "GRAY": 2, "RED": 3}


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0109", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)                 # v0108
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
V0105 = PRIOR.BASE_HOME                                        # main / plan_check / from_plan / print_plan 的本體模組
_PRINT0 = V0105.print_plan


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


# ---------- 目標境 ----------
_ENVGOV = {}


def _envgov():
    """VCGC 自己的環境治理尾版(discover_roots · env_python);載不到 → None(只影響找境,不崩)。"""
    if "m" not in _ENVGOV:
        _ENVGOV["m"] = None
        hits = [p for p in HERE.parent.glob(ENVGOV_FAMILY + "_v*.py") if _vnum(p) >= 0]
        if hits:
            p = max(hits, key=_vnum)
            try:
                sp = importlib.util.spec_from_file_location(p.stem + "_for_mdl056_v0109", p)
                m = importlib.util.module_from_spec(sp)
                sys.modules[sp.name] = m
                sp.loader.exec_module(m)
                _ENVGOV["m"] = m
            except Exception:  # noqa: BLE001
                _ENVGOV["m"] = None
    return _ENVGOV["m"]


def _family_spec(fam: str) -> dict:
    try:
        return (json.loads(Path(V0105.BASELINE).read_text(encoding="utf-8")).get("families") or {}).get(fam) or {}
    except (OSError, ValueError):
        return {}


def find_env(names: list) -> tuple:
    """依序找第一個在本機的境 → (境名, 境路徑, python 路徑);都不在 → (第一個名, None, None)。"""
    eg = _envgov()
    if eg is not None:
        roots, envpy = eg.discover_roots([]), eg.env_python
    else:
        roots = [Path(r) for r in os.environ.get("VIA_ENV_ROOTS", "").split(os.pathsep) if r.strip()] + [Path.home() / "envs"]

        def envpy(e):
            return next((e / s for s in ("Scripts/python.exe", "bin/python", "bin/python3") if (e / s).exists()), None)
    for n in [x for x in names if x]:
        for r in roots:
            e = Path(r) / n
            py = envpy(e) if e.is_dir() else None
            if py is not None:
                return n, str(e), str(py)
    return (names[0] if names else ""), None, None


_PROBE = r"""import sys, os, json, platform, importlib.metadata as m
d, rq = {}, {}
for x in m.distributions():
    n = (x.metadata["Name"] or "").strip()
    if n and n not in d:
        d[n] = x.version
        rq[n] = list(x.requires or [])
def fmt(i):
    v = "%d.%d.%d" % (i.major, i.minor, i.micro)
    return v + (i.releaselevel[0] + str(i.serial) if i.releaselevel != "final" else "")
mk = {"implementation_name": sys.implementation.name, "implementation_version": fmt(sys.implementation.version),
      "os_name": os.name, "platform_machine": platform.machine(), "platform_release": platform.release(),
      "platform_system": platform.system(), "platform_version": platform.version(),
      "python_full_version": platform.python_version(), "platform_python_implementation": platform.python_implementation(),
      "python_version": ".".join(platform.python_version_tuple()[:2]), "sys_platform": sys.platform}
print(json.dumps({"python": "%d.%d.%d" % sys.version_info[:3], "dists": d, "requires": rq, "markers": mk}))"""


def probe_env(envpy: str) -> dict:
    """該境的 Python 版與已裝件(子行程 -I 只讀;不 import 被裝的件)。"""
    r = subprocess.run([envpy, "-I", "-c", _PROBE], capture_output=True, text=True, timeout=120, stdin=subprocess.DEVNULL)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "").strip()[-200:])
    got = json.loads(r.stdout.strip().splitlines()[-1])
    got["dists"] = {V0105.canon(k): v for k, v in got["dists"].items()}
    got["requires"] = {V0105.canon(k): v for k, v in (got.get("requires") or {}).items()}
    return got


# ---------- 解析(零安裝) ----------
def special_argv(pkgs: list, url: str, report: Path, pyver: str, target: str) -> list:
    """照目標境的 Python 版解析:--no-deps(相依由本版對該境逐條比)· 只收 wheel · --target 暫存夾(不碰本行程的 site)。"""
    return [sys.executable, "-m", "pip", "install", "--dry-run", "--quiet", "--disable-pip-version-check", "--no-input",
            "--report", str(report), "--index-url", url, "--timeout", "20", "--retries", "1", "--no-deps",
            "--only-binary=:all:", "--python-version", pyver, "--target", target, *pkgs]


def _resolve_for(pkgs: list, pyver: str, run, ms: list | None = None) -> list:
    """借 v0105 的三鏡像解析(_all_mirrors / resolve),只把 pip 指令換成照目標境版本的那一支;結束後還原。"""
    keep = V0105.resolve_argv
    td = tempfile.mkdtemp(prefix="via_plancheck_target_")
    V0105.resolve_argv = lambda p, url, rep: special_argv(p, url, rep, pyver, td)
    try:
        if ms is None:
            return V0105._all_mirrors(pkgs, V0105.mirrors(), run)
        return [V0105.resolve(pkgs, lab, url, run=run) for lab, url in ms]
    finally:
        V0105.resolve_argv = keep
        shutil.rmtree(td, ignore_errors=True)


def _marker_env(pyfull: str, probed: dict | None = None) -> dict:
    """目標境的 PEP 508 標記環境:探到就用該境自報的整份(不混本行程的 implementation_version 等);
    沒探到(境不在)就照基準冊版號補 python_* 與 implementation_version,其餘鍵才落回本機。"""
    env = {"python_version": ".".join(pyfull.split(".")[:2]), "python_full_version": pyfull, "implementation_version": pyfull}
    env.update({k: str(v) for k, v in (probed or {}).items()})
    return env


def _reqs(requires: list, menv: dict, extras=()) -> list:
    """requires_dist → [(名, 規格字串, Requirement)];照目標境的標記環境判條目(不合的略過);extra 條目只留被要求的 extras(請求本身或上層 `名[extra]`)。"""
    out = []
    env = dict(menv, extra="")
    want = ("",) + tuple(sorted(extras or ()))
    for s in requires or []:
        try:
            q = Requirement(s)
        except Exception:  # noqa: BLE001
            continue
        if q.marker is not None and not any(q.marker.evaluate(dict(env, extra=x)) for x in want):
            continue
        out.append((V0105.canon(q.name), str(q.specifier), q))
    return out


def _ok(q, ver: str) -> bool:
    try:
        return q.specifier.contains(Version(ver), prereleases=True)
    except InvalidVersion:
        return False


def plan_special(special: list, run=None, probe=None, finder=None, say=print) -> dict:
    """特殊件逐境規劃 → {lamp, why, envs:[…]}。不安裝、不建境;同意閘沒開 → GRAY 零網路。"""
    probe = probe or probe_env
    finder = finder or find_env
    # 同一個目標境的請求(不論來自哪個家族或 override)一起解析、一起驗:
    # 分開規劃會讓彼此衝突的兩份計畫各自 GREEN,後裝的那份把前一份的相依降版。
    groups = {}
    for x in special:
        g = groups.setdefault(x["env"], {"fams": [], "pkgs": []})
        if x["family"] not in g["fams"]:
            g["fams"].append(x["family"])
        g["pkgs"].append(x["pkg"])
    envs, lamps, why = [], [], []
    for env, g in groups.items():
        pkgs, specs = g["pkgs"], [_family_spec(f) for f in g["fams"] if f != "override"]
        fam = "+".join(g["fams"])
        fs = {"python": next((s["python"] for s in specs if s.get("python")), ""),
              "alt_envs": [a for s in specs for a in (s.get("alt_envs") or [])]}
        name, path, py = finder([env] + list(dict.fromkeys(fs["alt_envs"])))
        e = {"env": name, "family": fam, "env_path": path, "env_python": py, "request": pkgs, "python": fs.get("python", ""),
             "pins": [], "requested_pins": [], "already": [], "deps_ok": [], "deps_conflict": [], "deps_unchecked": [],
             "mirrors": [], "ref": None, "lamp": "GRAY", "why": []}
        envs.append(e)
        dists, probed_markers, installed_reqs = {}, None, {}
        if py:
            try:
                pr = probe(py)
                e["python"], dists, probed_markers = pr["python"], pr["dists"], pr.get("markers")
                installed_reqs = {V0105.canon(k): v for k, v in (pr.get("requires") or {}).items()}
            except Exception as ex:  # noqa: BLE001
                e.update(lamp="RED", why=["讀不到目標境 %s 的已裝件:%s" % (name, str(ex)[:120])])
                lamps.append("RED")
                continue
        pyfull = e["python"] or "3.12"
        menv = _marker_env(pyfull, probed_markers)
        pyver = ".".join(pyfull.split(".")[:2])
        if not V0105._consent():
            e["mirrors"] = [{"label": l, "url": u, "state": "NOT_RUN", "secs": 0} for l, u in V0105.mirrors()]
            e["why"] = ["網路同意閘沒開(VIA_NET_CONSENT)→ 三鏡像都沒解(零網路 · 零安裝);經 VCGC 中樞 via-install 跑"]
            lamps.append("GRAY")
            continue
        say("[plan-check] 特殊件 %s → %s(Python %s)· 三鏡像零安裝解析" % (" ".join(pkgs), name, pyver))
        res = _resolve_for(pkgs, pyfull, run)  # 照探到的完整版號(3.13.7),兩段會被 pip 當成 .0
        c = V0105.consensus(res)
        e["mirrors"] = [{k: r[k] for k in ("label", "url", "state", "secs", "tail")} | {"count": len(r["plan"])} for r in res]
        if c["ref"] is None:
            e.update(lamp="RED" if c["reached"] else "GRAY", why=["三鏡像都沒解出(%s)" % ("套件解不出" if c["reached"] else "都連不到")])
            lamps.append(e["lamp"])
            continue
        ref = c["ref"]
        e["ref"] = {"label": ref["label"], "url": ref["url"]}
        plan, meta = dict(ref["plan"]), dict(ref["meta"])
        extras, hard = {}, []                                         # 名 → 被要求的 extras(請求 `httpx[socks]` · 相依邊 `名[extra]`)
        for p in pkgs:
            try:
                q0 = Requirement(p)
            except Exception:  # noqa: BLE001 — 解不出的請求名照前版交給解析器去報
                continue
            extras.setdefault(V0105.canon(q0.name), set()).update(q0.extras)
        for _ in range(DEP_ROUNDS):
            grew = True
            while grew:                                               # extras 收斂(上層邊帶進的 extra 可能又帶出新的邊)
                grew = False
                for n in sorted(plan):
                    for dn, _s, q in _reqs(meta[n]["requires"], menv, extras.get(n)):
                        if set(q.extras) - extras.get(dn, set()):
                            extras.setdefault(dn, set()).update(q.extras)
                            grew = True
            add = {}  # 缺的相依 → 所有要它的上層規格(帶進補解析,不只帶名字)
            for n in sorted(plan):
                for dn, spec, q in _reqs(meta[n]["requires"], menv, extras.get(n)):
                    if not py or dn in plan:
                        continue
                    if dn not in dists:
                        add.setdefault(dn, set()).update(s for s in spec.split(",") if s)
                    elif extras.get(dn):                              # 境裡已有、但要它的 extra:釘在已裝版拿 metadata,才比得到 extra 的相依
                        add.setdefault(dn, set()).add("==" + dists[dn])
            if not add:
                break
            ask = [dn + ",".join(sorted(add[dn])) for dn in sorted(add)]
            r2 = _resolve_for(ask, pyfull, run, ms=[(ref["label"], ref["url"])])[0]
            if r2["state"] != "RESOLVED":
                hard.append("相依 %s 在 %s 解不出" % (" ".join(ask), ref["label"]))
                break
            plan.update(r2["plan"])
            meta.update(r2["meta"])
        # 定案前逐條比計畫裡每一件的每一條相依(含最後一層補進來、迴圈沒再看的那些);沒落地的 → 不批(fail closed)
        e["deps_conflict"] = list(hard)
        for n in sorted(plan):
            for dn, spec, q in _reqs(meta[n]["requires"], menv, extras.get(n)):
                if dn in plan:
                    if not _ok(q, plan[dn]):
                        e["deps_conflict"].append("%s 要 %s%s,計畫是 %s" % (n, dn, spec, plan[dn]))
                elif not py:
                    e["deps_unchecked"].append("%s%s(%s 要)" % (dn, spec, n))
                elif dn in dists:
                    (e["deps_ok"] if _ok(q, dists[dn]) else e["deps_conflict"]).append(
                        "%s%s(%s 要)· 該境 %s" % (dn, spec, n, dists[dn]))
                else:
                    e["deps_conflict"].append("%s%s(%s 要)沒落地:超過 %d 層或解不出 → 計畫不批" % (dn, spec, n, DEP_ROUNDS))
        # 反向:該境已裝、不在計畫裡的件,它的相依會不會被這次換版弄壞(現在合、裝後不合 → 不批)
        for inst in sorted(installed_reqs):
            if inst in plan:
                continue
            for dn, spec, q in _reqs(installed_reqs[inst], menv):
                if dn in plan and dists.get(dn) != plan[dn] and not _ok(q, plan[dn]) and (dn not in dists or _ok(q, dists[dn])):
                    e["deps_conflict"].append("該境已裝 %s %s 要 %s%s,計畫會換成 %s → 會弄壞它" % (inst, dists.get(inst, ""), dn, spec, plan[dn]))
        e["requested_pins"] = ["%s==%s" % (n, plan[n]) for n in sorted(ref["plan"])]
        e["already"] = sorted("%s==%s" % (n, v) for n, v in plan.items() if dists.get(n) == v)
        e["pins"] = sorted("%s==%s" % (n, v) for n, v in plan.items() if dists.get(n) != v)
        e["deps_ok"], e["deps_unchecked"] = sorted(set(e["deps_ok"])), sorted(set(e["deps_unchecked"]))
        notes = []
        if c["lag"]:
            notes.append("鏡像不同步 %d 個(照 %s)" % (len(c["lag"]), ref["label"]))
        if e["deps_conflict"]:
            e["lamp"] = "RED"
            notes.insert(0, "會動到 %s 既有件或相依不合 %d 條 → 不裝(交 via-envgov 處理該境)" % (name, len(e["deps_conflict"])))
        elif not py:
            e["lamp"] = "YELLOW"
            notes.insert(0, "目標境 %s 不在本機 → 操作員先 via-envgov apply --approve 建境,再重跑 --plan-check" % name)
        elif not e["pins"]:
            e["lamp"] = "GREEN"
            notes.insert(0, "%s 已裝好同版(不用動)" % name)
        else:
            e["lamp"] = "YELLOW" if notes else "GREEN"
            notes.insert(0, "單獨裝進 %s:%d 件釘版 · 相依已比對 %d 條" % (name, len(e["pins"]), len(e["deps_ok"])))
        e["why"] = notes
        lamps.append(e["lamp"])
        why.append("%s:%s" % (name, notes[0]))
    lamp = max(lamps, key=lambda x: _LAMP_RANK[x]) if lamps else "GREEN"
    return {"lamp": lamp, "why": why or [x for e in envs for x in e["why"]][:3], "envs": envs, "engine": TAG}


def plan_check(pkgs: list, run=None, env: dict | None = None, say=print, probe=None, finder=None) -> dict:
    base_req, special = V0105.route(pkgs)
    rep = PRIOR.plan_check(pkgs, run=run, env=env, say=say)
    rep["engine"] = TAG
    if not special:
        return rep
    sp = plan_special(special, run=run, probe=probe, finder=finder, say=say)
    rep["special_plan"] = sp
    if not base_req:                                            # 只有特殊件:總燈 = 特殊段的燈
        rep["lamp"], rep["why"] = sp["lamp"], list(sp["why"])
    else:
        rep["lamp"] = max((rep["lamp"], sp["lamp"]), key=lambda x: _LAMP_RANK[x])
        rep["why"] = list(rep["why"]) + ["特殊件:" + w for w in sp["why"]]
    return rep


def print_plan(rep: dict, say=print) -> None:
    _PRINT0(rep, say=say)
    sp = rep.get("special_plan")
    if not sp:
        return
    for e in sp["envs"]:
        say("   [特殊境 %s · %s · Python %s] %s · %s" % (e["env"], e["lamp"], e["python"] or "?", "本機有" if e["env_python"] else "不在本機",
                                                     " · ".join(e["why"][:2])))
        for m in e["mirrors"]:
            say("      鏡像 %-14s %-11s %5.1fs · 解出 %s 件" % (m["label"], m["state"], m.get("secs", 0), m.get("count", 0)))
        for k, lab in (("pins", "要裝(釘版)"), ("already", "已裝同版"), ("deps_ok", "相依已滿足"), ("deps_conflict", "✗ 相依不合"),
                       ("deps_unchecked", "相依未比(境不在)")):
            if e[k]:
                say("      %s %d:%s" % (lab, len(e[k]), " · ".join(e[k][:8])))
    todo = [e for e in sp["envs"] if e["pins"] and e["lamp"] in ("GREEN", "YELLOW") and e["env_python"]]
    miss = [e["env"] for e in sp["envs"] if not e["env_python"]]
    if todo:
        say("NEXT(特殊境):via-install --from-plan(照 special_plan 逐境裝:%s)" % " · ".join(e["env"] for e in todo))
    if miss:
        say("NEXT(特殊境):via-envgov apply --approve(先建 %s;建境由操作員的手)→ 再 via-install --plan-check" % " · ".join(miss))


# ---------- 照計畫裝 ----------
def _read_plan(now: float | None = None) -> tuple:
    p = V0105.out_dir() / "PLANCHECK_latest.json"
    try:
        rep = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "沒有 PLANCHECK_latest.json → 先跑 --plan-check"
    if rep.get("machine") != V0105.PRIOR.machine_hash():
        return None, "計畫是別台機器做的 → 本機重跑 --plan-check"
    age = (now or time.time()) - datetime.fromisoformat(rep["ts"]).timestamp()
    if age > V0105.PLAN_MAX_AGE:
        return None, "計畫已過 %d 小時 → 重跑 --plan-check" % (age // 3600)
    return rep, ""


def special_install_argv(envpy: str, pins: list, url: str) -> list:
    uv = shutil.which("uv")
    if uv:
        return [uv, "pip", "install", "--python", envpy, "--no-deps", "--index-url", url, *pins]
    return [envpy, "-m", "pip", "install", "--no-deps", "--disable-pip-version-check", "--no-input", "--index-url", url, *pins]


def _run_install(argv: list) -> tuple:
    r = subprocess.run(argv, capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL)
    return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()


def from_plan(installer=None, say=print, sp_installer=None, probe=None, env_ok=None) -> int:
    rep, why = _read_plan()
    sp = (rep or {}).get("special_plan")
    rc_base = 0
    if rep is None or rep.get("plan") or not sp:
        rc_base = PRIOR.from_plan(installer=installer, say=say)    # base 段照前版(含它自己的拒絕理由)
        if not sp:
            return rc_base
    probe = probe or probe_env
    sp_installer = sp_installer or _run_install
    env_ok = env_ok or (lambda py: Path(py).exists())
    if not V0105._consent():
        say("[from-plan] 網路同意閘沒開 → 特殊境零安裝(經 VCGC 中樞 via-install 跑)")
        return 3
    rcs = [rc_base]
    for e in sp["envs"]:
        if e["lamp"] not in ("GREEN", "YELLOW"):                   # 先看燈:解不出的境 pins 也是空的,不能當成「不用裝」
            say("[from-plan] 特殊境 %s 燈 %s → 不裝(%s)" % (e["env"], e["lamp"], " · ".join(e["why"][:1])))
            rcs.append(3)
            continue
        if not e["pins"]:
            say("[from-plan] 特殊境 %s:沒有要裝的(%s)" % (e["env"], " · ".join(e["why"][:1])))
            continue
        if not e["env_python"] or not env_ok(e["env_python"]):
            say("[from-plan] 特殊境 %s 不在本機 → 零安裝;操作員先 via-envgov apply --approve,再 via-install --plan-check" % e["env"])
            rcs.append(3)
            continue
        argv = special_install_argv(e["env_python"], e["pins"], e["ref"]["url"])
        say("[from-plan] 特殊境 %s:計畫已在 --plan-check 檢測無誤 → 直接裝 %d 件(釘版 · --no-deps · %s · 索引 %s)"
            % (e["env"], len(e["pins"]), Path(argv[0]).name, e["ref"]["label"]))
        t0 = time.time()
        rc, tail = sp_installer(argv)
        after = {}
        try:
            after = probe(e["env_python"])["dists"]
        except Exception as ex:  # noqa: BLE001
            tail = (tail or "") + "\n對帳讀境失敗:%s" % ex
        miss = [p for p in e["pins"] if after.get(V0105.canon(p.split("==")[0])) != p.split("==")[1]]
        ok = rc == 0 and not miss
        say("[from-plan] 特殊境 %s 安裝 rc %s · %.1fs · 對帳 %s" % (e["env"], rc, time.time() - t0,
                                                            "全到位" if not miss else "缺 " + " ".join(miss)))
        reg = {"schema": "VIA.LibRegistry.v1", "ledger": []}
        try:
            reg = json.loads(V0105.PRIOR.LIBREG.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        reg.setdefault("ledger", []).append({
            "ts": datetime.now().strftime("%Y%m%d_%H%M%S"), "machine": V0105.PRIOR.machine_hash(), "mode": "install_from_plan_special",
            "env": e["env"], "packages": {p.split("==")[0]: p.split("==")[1] for p in e["requested_pins"]}, "plan": e["pins"],
            "index": e["ref"]["label"], "rc": rc, "verified": ok, "missing": miss, "plan_ts": rep["ts"], "plan_lamp": e["lamp"],
            "provenance": TAG})
        V0105.PRIOR.LIBREG.write_text(json.dumps(reg, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        rcs.append(0 if ok else 1)
    return max(rcs)


V0105.plan_check = plan_check                                  # v0105 main 叫它模組裡的 plan_check / from_plan / print_plan
V0105.from_plan = from_plan
V0105.print_plan = print_plan


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    return PRIOR.main(a)


# ---------- 自測 ----------
def _fake_run(index: dict, calls: list, honor_spec: bool = True):
    """假 pip:照 --report 路徑寫一份解析結果(零網路)。index = {名: (版, requires_dist)}。
    honor_spec=False 模擬不看規格的解析器(只照名字給版),用來驗定案前的逐條相依比對。"""
    def run(argv, **_kw):
        calls.append(list(argv))
        rep = Path(argv[argv.index("--report") + 1])
        pk = [x for x in argv[argv.index("--target") + 2:]] if "--target" in argv else []
        items = []
        for p in pk:
            q = Requirement(p)
            n = V0105.canon(q.name)
            if n not in index or (honor_spec and not _ok(q, index[n][0])):
                R = type("R", (), {"returncode": 1, "stdout": "", "stderr": "ERROR: No matching distribution found for " + p})
                return R()
            v, req = index[n]
            items.append({"metadata": {"name": n, "version": v, "requires_dist": req}, "requested": True,
                          "download_info": {"url": "https://x/%s-%s-py3-none-any.whl" % (n, v)}})
        rep.write_text(json.dumps({"install": items}), encoding="utf-8")
        return type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})()
    return run


def selftest() -> int:
    import ast
    import platform
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print("  [%s] %s%s" % ("OK" if cond else "FAIL", name, (" · " + str(note)[:260]) if note and not cond else ""), flush=True)

    quiet = lambda *_a, **_k: None  # noqa: E731
    print("=== %s 自測(只讀真冊 · 暫存夾夾具 · 假 pip / 假境 · 零安裝 · 零網路)===" % TAG, flush=True)
    chk("① 加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    base, special = V0105.route(["twstock", "yfinance", "tabulate"])
    sp_env = {x["pkg"]: x["env"] for x in special}
    chk("② 真基準冊:twstock 分到 data_fetch 家族境(via_vdf_312),不進 base",
        sp_env.get("twstock") == "via_vdf_312" and "twstock" not in base, (base, special))
    chk("③ main 走本版:v0105 模組的 plan_check / from_plan / print_plan 已換成本版",
        V0105.plan_check is plan_check and V0105.from_plan is from_plan and V0105.print_plan is print_plan)
    IDX = {"twstock": ("1.5.1", ["requests>=2.33.0", "lxml", "pytest; extra == \"test\"", "tomli; python_version < \"3.11\""]),
           "lxml": ("6.1.3", []), "requests": ("2.34.2", ["idna>=2.5"])}
    ENVPY = "/fake/envs/via_vdf_312/bin/python"
    fake_find = lambda names: (names[0], "/fake/envs/" + names[0], ENVPY)  # noqa: E731
    no_env = lambda names: (names[0], None, None)  # noqa: E731

    def probe_of(d):
        return lambda _py: {"python": "3.13.7", "dists": dict(d)}
    keep_consent = V0105._TEST.get("consent", None)
    try:
        V0105._TEST["consent"] = True
        calls = []
        sp = plan_special([{"pkg": "twstock", "family": "data_fetch", "env": "via_vdf_312"}], run=_fake_run(IDX, calls),
                          probe=probe_of({"requests": "2.34.2", "lxml": "6.1.3"}), finder=fake_find, say=quiet)
        e = sp["envs"][0]
        argv0 = calls[0] if calls else []
        chk("④ 境在 · 相依都滿足 → GREEN · 只裝 twstock==1.5.1 · 三鏡像各解一次 · 照該境完整版號 Python 3.13.7 · --no-deps · 只收 wheel · extra / 舊 Python 條目略過",
            sp["lamp"] == "GREEN" and e["pins"] == ["twstock==1.5.1"] and len(calls) == 3 and argv0[argv0.index("--python-version") + 1] == "3.13.7"
            and "--no-deps" in argv0 and "--only-binary=:all:" in argv0 and len(e["deps_ok"]) == 2 and not e["deps_conflict"],
            (sp["lamp"], e["pins"], e["deps_ok"], e["deps_conflict"], len(calls)))
        calls = []
        sp = plan_special([{"pkg": "twstock", "family": "data_fetch", "env": "via_vdf_312"}], run=_fake_run(IDX, calls),
                          probe=probe_of({"requests": "2.31.0", "lxml": "6.1.3"}), finder=fake_find, say=quiet)
        chk("⑤ 該境既有 requests 2.31.0 不合 >=2.33.0 → RED(不改它境既有件)", sp["lamp"] == "RED" and sp["envs"][0]["deps_conflict"],
            (sp["lamp"], sp["envs"][0]["deps_conflict"]))
        calls = []
        sp = plan_special([{"pkg": "twstock", "family": "data_fetch", "env": "via_vdf_312"}], run=_fake_run(IDX, calls),
                          probe=probe_of({"requests": "2.34.2", "idna": "3.10"}), finder=fake_find, say=quiet)
        chk("⑥ 該境缺 lxml → 只在參考鏡像補解析並釘版一起裝(twstock + lxml)",
            sp["lamp"] == "GREEN" and sp["envs"][0]["pins"] == ["lxml==6.1.3", "twstock==1.5.1"] and len(calls) == 4,
            (sp["envs"][0]["pins"], len(calls)))
        calls = []
        sp = plan_special([{"pkg": "twstock", "family": "data_fetch", "env": "via_vdf_312"}], run=_fake_run(IDX, calls),
                          probe=probe_of({}), finder=no_env, say=quiet)
        e = sp["envs"][0]
        chk("⑦ 目標境不在 → YELLOW · 照基準冊的 Python 3.12 解析 · 相依列「未比」· 理由點名 via-envgov apply --approve",
            sp["lamp"] == "YELLOW" and calls and calls[0][calls[0].index("--python-version") + 1] == "3.12" and e["deps_unchecked"]
            and "via-envgov apply --approve" in e["why"][0], (sp["lamp"], e["why"], e["deps_unchecked"]))
        IDX2 = {"twstock": ("1.5.1", ["dep<2"]), "dep": ("2.0", [])}
        res = []
        for hs in (True, False):
            calls = []
            sp = plan_special([{"pkg": "twstock", "family": "data_fetch", "env": "via_vdf_312"}], run=_fake_run(IDX2, calls, hs),
                              probe=probe_of({}), finder=fake_find, say=quiet)
            res.append((sp["lamp"], sp["envs"][0]["deps_conflict"], calls[-1][-1] if calls else ""))
        chk("⑰ twstock 要 dep<2、只有 dep 2.0:補解析帶規格(dep<2)→ RED;解析器不看規格給了 2.0 → 定案前逐條比也抓到 → RED",
            res[0][0] == "RED" and res[0][2] == "dep<2" and res[1][0] == "RED"
            and any("twstock 要 dep<2,計畫是 2.0" in x for x in res[1][1]), res)
        chain = lambda k: {"twstock": ("1.5.1", ["a1"]), **{"a%d" % i: ("1.0", ["a%d" % (i + 1)] if i < k else []) for i in range(1, k + 1)}}  # noqa: E731
        res = []
        for k in (DEP_ROUNDS, DEP_ROUNDS + 1):
            sp = plan_special([{"pkg": "twstock", "family": "data_fetch", "env": "via_vdf_312"}], run=_fake_run(chain(k), []),
                              probe=probe_of({}), finder=fake_find, say=quiet)
            res.append((sp["lamp"], sp["envs"][0]["pins"], sp["envs"][0]["deps_conflict"]))
        chk("⑱ 相依鏈 %d 層 → GREEN 全釘;%d 層(超過補解析層數)→ RED 點名沒落地那一件,不批" % (DEP_ROUNDS, DEP_ROUNDS + 1),
            res[0][0] == "GREEN" and len(res[0][1]) == DEP_ROUNDS + 1 and not res[0][2]
            and res[1][0] == "RED" and any(x.startswith("a%d" % (DEP_ROUNDS + 1)) and "沒落地" in x for x in res[1][2]), res)
        IDX3 = {"httpx": ("0.28.1", ["idna", "socksio==1.*; extra == \"socks\""]), "socksio": ("1.0.0", []), "idna": ("3.10", []),
                "app": ("1.0", ["lib[fast]>=1"]), "lib": ("1.2", ["speedup; extra == \"fast\""]), "speedup": ("0.3", [])}
        res = []
        for pkg, have in (("httpx[socks]", {"idna": "3.10"}), ("httpx", {"idna": "3.10"}), ("app", {}), ("app", {"lib": "1.2"})):
            sp = plan_special([{"pkg": pkg, "family": "override", "env": "via_mix_http_M"}], run=_fake_run(IDX3, []),
                              probe=probe_of(have), finder=fake_find, say=quiet)
            res.append((sp["lamp"], sp["envs"][0]["pins"], sp["envs"][0]["already"], sp["envs"][0]["deps_conflict"]))
        chk("⑲ 要求的 extras 照算:httpx[socks] 帶出 socksio(httpx 不帶就沒有)· 相依邊 lib[fast] 帶出 speedup · 境裡已有 lib 也照比它的 extra 相依",
            res[0][:2] == ("GREEN", ["httpx==0.28.1", "socksio==1.0.0"]) and res[1][:2] == ("GREEN", ["httpx==0.28.1"])
            and res[2][:2] == ("GREEN", ["app==1.0", "lib==1.2", "speedup==0.3"])
            and res[3][0] == "GREEN" and res[3][1] == ["app==1.0", "speedup==0.3"] and res[3][2] == ["lib==1.2"], res)
        IDX4 = {"pm4py": ("2.7.0", ["graphviz>=0.13"]), "graphviz": ("0.21", [])}
        res = []
        for gv in ("graphviz==0.10", "graphviz>=0.13"):
            sp = plan_special([{"pkg": "pm4py", "family": "override", "env": "vmt_pm"},
                               {"pkg": gv, "family": "process_mining", "env": "vmt_pm"}],
                              run=_fake_run(IDX4, []), probe=probe_of({}), finder=fake_find, say=quiet)
            res.append((sp["lamp"], len(sp["envs"]), sp["envs"][0]["request"], sp["envs"][0]["pins"]))
        chk("㉑ 同一個目標境的 override 與家族請求合成一份計畫一起解:pm4py(要 graphviz>=0.13)+ graphviz==0.10 → 一份 · RED 不批;相容時一份 GREEN",
            res[0][:3] == ("RED", 1, ["pm4py", "graphviz==0.10"])
            and res[1] == ("GREEN", 1, ["pm4py", "graphviz>=0.13"], ["graphviz==0.21", "pm4py==2.7.0"]), res)
        IDX5 = {"pkgx": ("1.0", ["compat-dep; implementation_version < \"3.13\"", "newdep; implementation_version >= \"3.13\""]),
                "compat-dep": ("2.0", []), "newdep": ("1.1", [])}
        mk312 = {"implementation_name": "cpython", "implementation_version": "3.12.7", "python_version": "3.12",
                 "python_full_version": "3.12.7", "sys_platform": "win32", "platform_system": "Windows", "os_name": "nt"}
        res = []
        for prb, fnd in ((lambda _py: {"python": "3.12.7", "dists": {}, "markers": mk312}, fake_find), (probe_of({}), no_env)):
            sp = plan_special([{"pkg": "pkgx", "family": "override", "env": "via_mix_http_M"}], run=_fake_run(IDX5, []),
                              probe=prb, finder=fnd, say=quiet)
            res.append((sp["envs"][0]["pins"], [str(x) for x in sp["envs"][0]["deps_unchecked"] + sp["envs"][0]["deps_ok"]]))
        real = json.loads(subprocess.run([sys.executable, "-I", "-c", _PROBE], capture_output=True, text=True, timeout=120).stdout.strip().splitlines()[-1])["markers"]
        chk("㉒ 相依條件照目標境的標記環境判:境是 CPython 3.12.7 → 帶 compat-dep、不帶 newdep(本行程是 %s 也一樣);境不在 → 照基準冊 3.12;探測腳本回整份標記環境" % sys.version.split()[0],
            res[0][0] == ["compat-dep==2.0", "pkgx==1.0"] and any("compat-dep" in x for x in res[1][1]) and not any("newdep" in x for x in res[1][1])
            and real.get("implementation_version") and real.get("python_full_version") == platform.python_version(), (res, real))
        inst = lambda _py: {"python": "3.13.7", "dists": {"pm4py": "2.7.0", "graphviz": "0.21"},  # noqa: E731
                            "requires": {"pm4py": ["graphviz>=0.13", "olddep; python_version < \"3.8\""]}}
        res = []
        for idx, req in (({"graphviz": ("0.10", [])}, "graphviz==0.10"), ({"graphviz": ("0.22", [])}, "graphviz>=0.13")):
            sp = plan_special([{"pkg": req, "family": "process_mining", "env": "vmt_pm"}], run=_fake_run(idx, []),
                              probe=inst, finder=fake_find, say=quiet)
            res.append((sp["lamp"], sp["envs"][0]["pins"], sp["envs"][0]["deps_conflict"]))
        chk("㉓ 反向相依:境裡已裝 pm4py(要 graphviz>=0.13)· 單獨要求 graphviz==0.10 → RED 點名會弄壞 pm4py;升到 0.22 仍合 → GREEN",
            res[0][0] == "RED" and any("pm4py" in x and "graphviz" in x for x in res[0][2])
            and res[1][:2] == ("GREEN", ["graphviz==0.22"]) and not res[1][2], res)
        V0105._TEST["consent"] = False
        calls = []
        sp = plan_special([{"pkg": "twstock", "family": "data_fetch", "env": "via_vdf_312"}], run=_fake_run(IDX, calls),
                          probe=probe_of({}), finder=fake_find, say=quiet)
        chk("⑧ 同意閘沒開 → GRAY · 零網路(假 pip 一次都沒被叫)", sp["lamp"] == "GRAY" and not calls, (sp["lamp"], len(calls)))
        with tempfile.TemporaryDirectory() as td:
            keep_root, keep_lr = os.environ.get("VIA_ROOT"), V0105.PRIOR.LIBREG
            os.environ["VIA_ROOT"] = td
            V0105.PRIOR.LIBREG = Path(td) / "libreg.json"
            try:
                V0105._TEST["consent"] = True
                rep = plan_check(["twstock"], run=_fake_run(IDX, []), say=quiet,
                                 probe=probe_of({"requests": "2.34.2", "lxml": "6.1.3"}), finder=fake_find)
                V0105.write_plan(rep)
                inst, base_calls = [], []
                after = {"requests": "2.34.2", "lxml": "6.1.3", "twstock": "1.5.1"}
                rc = from_plan(installer=lambda a: (base_calls.append(a), (0, ""))[1], say=quiet,
                               sp_installer=lambda a: (inst.append(a), (0, "ok"))[1], probe=probe_of(after), env_ok=lambda _p: True)
                led = json.loads(V0105.PRIOR.LIBREG.read_text(encoding="utf-8"))["ledger"][-1]
                a0 = inst[0] if inst else []
                chk("⑨ 只有特殊件的計畫:總燈 = 特殊段 · from-plan 不走 base 安裝 · 對目標境 --python <境> --no-deps twstock==1.5.1 · 對帳全到位 rc 0 · 記帳",
                    rep["lamp"] == "GREEN" and rep["plan"] == [] and rc == 0 and not base_calls and len(inst) == 1
                    and ENVPY in a0 and "--no-deps" in a0 and a0[-1] == "twstock==1.5.1"
                    and led["mode"] == "install_from_plan_special" and led["verified"] and led["env"] == "via_vdf_312",
                    (rep["lamp"], rc, base_calls, inst, led))
                inst = []
                rc = from_plan(installer=lambda a: (0, ""), say=quiet, sp_installer=lambda a: (inst.append(a), (0, ""))[1],
                               probe=probe_of({"requests": "2.34.2"}), env_ok=lambda _p: True)
                chk("⑩ 安裝器回 0 但對帳沒看到 twstock → rc 1(不當成功)", rc == 1, rc)
                V0105._TEST["consent"] = False
                inst = []
                rc = from_plan(installer=lambda a: (0, ""), say=quiet, sp_installer=lambda a: (inst.append(a), (0, ""))[1],
                               probe=probe_of(after), env_ok=lambda _p: True)
                chk("⑪ 同意閘沒開 → rc 3 零安裝", rc == 3 and not inst, (rc, inst))
                V0105._TEST["consent"] = True
                rep = plan_check(["twstock"], run=_fake_run(IDX, []), say=quiet, probe=probe_of({}), finder=no_env)
                V0105.write_plan(rep)
                inst = []
                rc = from_plan(installer=lambda a: (0, ""), say=quiet, sp_installer=lambda a: (inst.append(a), (0, ""))[1],
                               probe=probe_of(after), env_ok=lambda _p: True)
                chk("⑫ 目標境不在 → from-plan rc 3 零安裝(不建境)", rc == 3 and not inst, (rc, inst))
                rep = json.loads((V0105.out_dir() / "PLANCHECK_latest.json").read_text(encoding="utf-8"))
                rep["machine"] = "elsewhere"
                (V0105.out_dir() / "PLANCHECK_latest.json").write_text(json.dumps(rep), encoding="utf-8")
                inst = []
                rc = from_plan(installer=lambda a: (0, ""), say=quiet, sp_installer=lambda a: (inst.append(a), (0, ""))[1],
                               probe=probe_of(after), env_ok=lambda _p: True)
                chk("⑬ 別台機器的計畫 → 拒絕零安裝", rc != 0 and not inst, (rc, inst))
                V0105._TEST["consent"] = True
                rep = plan_check(["twstock"], run=_fake_run({}, []), say=quiet, probe=probe_of({}), finder=fake_find)
                V0105.write_plan(rep)
                inst = []
                rc = from_plan(installer=lambda a: (0, ""), say=quiet, sp_installer=lambda a: (inst.append(a), (0, ""))[1],
                               probe=probe_of({}), env_ok=lambda _p: True)
                chk("⑳ 三鏡像都解不出(RED · pins 空)→ from-plan rc 3 不當成「不用裝」· 零安裝",
                    rep["special_plan"]["envs"][0]["lamp"] == "RED" and not rep["special_plan"]["envs"][0]["pins"] and rc == 3 and not inst,
                    (rep["special_plan"]["envs"][0]["lamp"], rc, inst))
            finally:
                V0105.PRIOR.LIBREG = keep_lr
                if keep_root is None:
                    os.environ.pop("VIA_ROOT", None)
                else:
                    os.environ["VIA_ROOT"] = keep_root
    finally:
        if keep_consent is None:
            V0105._TEST.pop("consent", None)
        else:
            V0105._TEST["consent"] = keep_consent
    chk("⑭ 自測後還原:v0105 的 resolve_argv 是原本那支 · 同意閘判讀回到環境變數",
        V0105.resolve_argv.__module__ == V0105.__name__ and "consent" not in V0105._TEST)
    env = dict(os.environ, VIA_FROM_VCGC="YES", PYTHONUTF8="1")
    env.pop("VIA_NET_CONSENT", None)
    r = subprocess.run([sys.executable, str(PRIOR_PATH), "--selftest"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=900)
    chk("⑮ 直接前版 v0108 自測(乾淨子行程 · 不帶同意閘)rc 0", r.returncode == 0, r.stdout[-300:])
    src = HERE.read_text(encoding="utf-8")
    tree = ast.parse(src)
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names} | \
            {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    chk("⑯ 第 3 行標記 · 語法樹真匯入加速器 · 本檔不出網(不匯入 urllib / requests / socket)· 不寫同意閘",
        src.splitlines()[2] == "# [VIA:ACCEL-BRIDGE:v0111]" and "VIA_SuperAccel_Module" in names
        and not ({"requests", "urllib.request", "http.client", "socket"} & names)
        and "environ[\"VIA_NET_CONSENT\"] =" not in src, sorted(names))
    print("[計] %s 本版 %d/%d · %s" % (TAG, sum(ok), len(ok), "PASS" if all(ok) else "FAIL"), flush=True)
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
