#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""SUP_MDL866 v0112 — 薄尾(v0111 以前一字不動):NLP · LAYOUT · MARKDOWN 的 FNC-LIB 以語法樹模塊化,收進同一支入口

操作員 2026-11-29:「之前上傳所有 NLP 整合為一 · LAYOUT 整合為一 · MARKDOWN 整合為一」「用 VCGC 節省 TOKEN 工具將 FNC-LIB 模塊化
AST 安全整合化」「授權自動完成 NLP LAYOUT MARKDOWN 整合」。
v0110 已把三個中樞接到同一支入口(nlp_hub → SUP_MDL744 · layout_hub → SUP_MDL743 · markdown_hub → SUP_MDL745);本版補的是
「底下各族各自有哪些功能、誰重複、該叫哪一支」這一層,三樣都是「加」,前版動詞與行為一字不動:

  fnc-lib [--json] [--out 夾]
      三個領域(NLP · LAYOUT · MARKDOWN)共用支援範圍內每一族的有效 API:FNC(公開函式 / 類別 · 參數)· LIB(匯入根名)·
      是否薄尾轉接(PRIOR / __getattr__)。薄尾族沿轉接鏈往前版收沒被蓋掉的公開名稱(標 via 版本),走到本體為止。跨族:SIMILAR(同名 FNC 出現在兩族以上)· IDENTICAL(函式本體語法樹相同 →
      退役候選,不刪)。每檔只 ast.parse 一次,不執行被讀的檔。三數:應掃 · 已掃 · 略過(對不上 = 紅)。
      其他系統自有的族(VRN_* · VAP · WorkOps …)只列名與版數(只讀,不讀內容、不整合;系統獨立)。
      輸出:fnc_lib.json · fnc_lib.md(預設 VIA_Reports/nlp/fnc_lib,不入倉)。
  resolve <名稱>
      某個 FNC 由哪幾族提供;本體(canonical)取該領域的中樞(NLP=SUP_MDL744 · LAYOUT=SUP_MDL743 · MARKDOWN=SUP_MDL745 ·
      入口=SUP_MDL866),中樞沒有就取版數最多的那一族。只回位置,不執行。
  fnc(名稱) → callable | None(Python API)
      一個名字取三個中樞與入口的功能:入口前版鏈 → nlp_hub() → layout_hub() → markdown_hub();用到才載(前版已做單次載入)。
      取不到回 None 並在 fnc_why() 留原因,不冒充。

邊界:只看 VCGC / SUP 共用支援;VRN / VAP 等系統的族不改、不載(L120 / L123 系統獨立)。零網路;零 TA-Lib;不設同意閘;
不 exec 語法樹;不改任何被掃的檔。工具鎖冊的 nlp 釘選不由本檔改(換版經 VCGC tools activate)。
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
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
_STEM = "SUP_MDL866_VIAUnifiedNLPOrchestrator"
VERSION = "v0112"

VERBS = ("--brief", "-Brief", "status", "text", "pipeline", "pdf", "l1-status", "reconstruct", "unified", "scan",
         "semantic", "intake", "hub-status", "normalize", "html", "md-blocks", "gle-status", "fnc-lib", "resolve", "--selftest")

DOMAINS = (("MARKDOWN", re.compile(r"(?i)markdown|mdstruct")),
           ("LAYOUT", re.compile(r"(?i)layout|praddle")),
           ("NLP", re.compile(r"(?i)nlp|lexicon|synonym|tokeniz|semantic")))
HUBS = {"NLP": "SUP_MDL744_NLPApplicationHub", "LAYOUT": "SUP_MDL743_GenericLayoutHub",
        "MARKDOWN": "SUP_MDL745_MarkdownStructureHub", "ENTRY": _STEM}
SKIP_DIRS = {"references", "intake", "tests", "__pycache__", "_superseded", "VIA_RetiredEngines", "_quarantine",
             "_quarantine_pip_vendor", "VIA_Reports", "_inbox_to_classify", "ui_support"}
SHARED_PREFIX = ("SUP_", "CGC_", "via_", "NLP_")
_FAM_RX = re.compile(r"^(?P<fam>.+?)_v(?P<v>\d{3,4})$")
ENTRY_NAMES = {"main", "selftest", "check", "cli", "run"}   # 每支模組照慣例都有的入口,不算重複功能


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.glob(_STEM + "_v*.py") if 0 <= _vnum(p) < _vnum(__file__)), key=_vnum)
_spec = importlib.util.spec_from_file_location(_STEM + "_prior_for_" + Path(__file__).stem, PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)


def __getattr__(name):  # 尾版律 TAILAPI:前版公開名稱經本檔轉接
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def _via_root(start: Path | None = None) -> Path:
    p = (start or HERE).resolve()
    while p.parent != p:
        if (p / "supportive modules").is_dir():
            return p
        p = p.parent
    return HERE.parent.parent


def _domain(name: str) -> str | None:
    for d, rx in DOMAINS:
        if rx.search(name):
            return d
    return None


def _family(stem: str) -> tuple[str, int]:
    m = _FAM_RX.match(stem)
    return (m.group("fam"), int(m.group("v"))) if m else (stem, -1)


def _members(root: Path) -> tuple[dict, dict, dict]:
    """三個領域的族 → 版本清單。shared = VCGC / SUP 共用支援(檔名前綴判歸屬);other = 其他系統自有(只列名);
    copies = 共用族放在 supportive modules 以外的複本(只計數,不算版數、不當他系統)。"""
    shared, other, copies = defaultdict(list), defaultdict(list), defaultdict(list)
    for p in root.rglob("*.py"):
        rel = p.relative_to(root)
        if set(rel.parts[:-1]) & SKIP_DIRS or " (" in p.name or "_sha" in p.stem:
            continue
        d = _domain(p.name)
        if not d:
            continue
        fam, v = _family(p.stem)
        if p.name.startswith(SHARED_PREFIX):
            (shared if rel.parts[0] == "supportive modules" else copies)[(d, fam)].append((v, p))
        else:
            other[(d, fam)].append((v, p))
    for book in (shared, other):
        for k in book:
            book[k].sort(key=lambda t: t[0])
    return shared, other, copies


def _sig(fn) -> str:
    a = fn.args
    names = [x.arg for x in a.posonlyargs + a.args] + ([f"*{a.vararg.arg}"] if a.vararg else []) \
        + [x.arg for x in a.kwonlyargs] + ([f"**{a.kwarg.arg}"] if a.kwarg else [])
    return "(" + ", ".join(names) + ")"


def _body_hash(node) -> str:
    body = list(node.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]                                    # docstring 不算本體
    dump = "".join(ast.dump(b, annotate_fields=False, include_attributes=False) for b in body)
    return hashlib.sha256((_sig(node) + dump).encode("utf-8")).hexdigest()[:16] if body else ""


def _card(p: Path) -> dict:
    """單檔:只 parse 一次,樹交給下面三個訪問(FNC · LIB · 轉接)。"""
    try:
        tree = ast.parse(p.read_text(encoding="utf-8-sig", errors="replace"))
    except (SyntaxError, ValueError) as e:
        return {"error": f"{type(e).__name__}: {e}"[:160]}
    fnc, libs, forwards = [], set(), False
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if n.name == "__getattr__":
                forwards = True
            elif not n.name.startswith("_"):
                fnc.append({"name": n.name, "kind": "def", "sig": _sig(n), "line": n.lineno, "body": _body_hash(n)})
        elif isinstance(n, ast.ClassDef) and not n.name.startswith("_"):
            fnc.append({"name": n.name, "kind": "class", "sig": "", "line": n.lineno, "body": ""})
        elif isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ("PRIOR", "V0110", "_PRIOR") for t in n.targets):
            forwards = True
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            libs.update(a.name.split(".")[0] for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
            libs.add(n.module.split(".")[0])
    libs.discard("__future__")
    return {"fnc": fnc, "lib": sorted(libs), "thin_tail": forwards}


def _effective(vers: list) -> dict:
    """薄尾族的有效 API:由尾版往前版走,前版的公開名稱沒被新版蓋掉的照收(標 via 版本);走到不是薄尾的本體就停。
    每檔仍只 parse 一次;LIB 取聯集;任何一版語法錯 → 整族照實略過。"""
    seen, fnc, libs, thin_tail = set(), [], set(), False
    for i, (v, p) in enumerate(reversed(vers)):
        c = _card(p)
        if "error" in c:
            return c
        if i == 0:
            thin_tail = c["thin_tail"]
        for x in c["fnc"]:
            if x["name"] not in seen:
                seen.add(x["name"])
                fnc.append({**x, "via": p.name} if i else x)
        libs.update(c["lib"])
        if not c["thin_tail"]:
            break
    return {"fnc": fnc, "lib": sorted(libs), "thin_tail": thin_tail}


def fnc_lib(root: Path | None = None) -> dict:
    root = _via_root() if root is None else Path(root)
    shared, other, copies = _members(root)
    fams, skipped = [], []
    for (d, fam), vers in sorted(shared.items()):
        v, tail = vers[-1]
        c = _effective(vers)
        if "error" in c:
            skipped.append({"family": fam, "file": tail.name, "why": c["error"]})
            continue
        fams.append({"domain": d, "family": fam, "versions": len(vers), "tail": str(tail.relative_to(root)).replace("\\", "/"),
                     "hub": fam in HUBS.values(), **c})
    by_name, by_body = defaultdict(list), defaultdict(list)
    for f in fams:
        for x in f["fnc"]:
            if x["name"] in ENTRY_NAMES:
                continue
            by_name[x["name"]].append(f["family"])
            if x["body"]:
                by_body[x["body"]].append((f["family"], x["name"]))
    similar = {n: sorted(set(v)) for n, v in by_name.items() if len(set(v)) > 1}
    identical = [sorted(set(v)) for v in by_body.values() if len({fam for fam, _ in v}) > 1]
    others = [{"domain": d, "family": fam, "versions": len(vers), "system": fam.split("_")[0] if "_" in fam else "other"}
              for (d, fam), vers in sorted(other.items())]
    entry_dups = sum(1 for f in fams for x in f["fnc"] if x["name"] in ENTRY_NAMES)
    expected = len(shared)
    lamp = "GREEN" if expected == len(fams) + len(skipped) and not skipped else ("YELLOW" if expected == len(fams) + len(skipped) else "RED")
    per = {d: sum(1 for f in fams if f["domain"] == d) for d, _ in DOMAINS}
    return {"lamp": lamp, "expected": expected, "scanned": len(fams), "skipped": skipped, "per_domain": per,
            "families": fams, "similar": similar, "identical": identical, "other_systems": others, "entry_names": entry_dups,
            "copies_elsewhere": {fam: len(v) for (_d, fam), v in sorted(copies.items())},
            "fnc_total": sum(len(f["fnc"]) for f in fams), "lib_total": len({lb for f in fams for lb in f["lib"]})}


def resolve(name: str, res: dict | None = None) -> dict:
    res = res or fnc_lib()
    hits = [f for f in res["families"] if any(x["name"] == name for x in f["fnc"])]
    if not hits:
        return {"name": name, "found": False, "providers": []}
    hubs = [f for f in hits if f["hub"]]
    canon = (hubs or sorted(hits, key=lambda f: -f["versions"]))[0]
    return {"name": name, "found": True, "canonical": {"family": canon["family"], "tail": canon["tail"], "domain": canon["domain"]},
            "providers": [{"family": f["family"], "tail": f["tail"], "domain": f["domain"]} for f in hits]}


_FNC_WHY = {"last": ""}


def fnc_why() -> str:
    return _FNC_WHY["last"]


def fnc(name: str):
    """一個名字取入口與三個中樞的功能;取不到回 None(原因在 fnc_why())。"""
    _FNC_WHY["last"] = ""
    if name.startswith("_"):
        _FNC_WHY["last"] = "私有名稱不外借"
        return None
    obj = getattr(PRIOR, name, None)
    if callable(obj):
        return obj
    for hub in ("nlp_hub", "layout_hub", "markdown_hub"):
        getter = getattr(PRIOR, hub, None)
        try:
            mod = getter() if callable(getter) else None
        except Exception as e:  # noqa: BLE001  中樞缺席照實留因
            _FNC_WHY["last"] += f"{hub} 載不到:{type(e).__name__};"
            continue
        obj = getattr(mod, name, None) if mod is not None else None
        if callable(obj):
            return obj
    _FNC_WHY["last"] = _FNC_WHY["last"] or f"入口與三個中樞都沒有 {name}"
    return None


def _md(res: dict) -> str:
    out = [f"# NLP · LAYOUT · MARKDOWN FNC-LIB({VERSION})", "",
           f"燈 {res['lamp']} · 應掃 {res['expected']} · 已掃 {res['scanned']} · 略過 {len(res['skipped'])} · FNC {res['fnc_total']} · LIB {res['lib_total']}", "",
           "| 領域 | 族 | 版數 | 尾版 | 中樞 | 薄尾 | FNC | LIB |", "|---|---|---|---|---|---|---|---|"]
    for f in res["families"]:
        out.append(f"| {f['domain']} | {f['family']} | {f['versions']} | {Path(f['tail']).name} | {'是' if f['hub'] else ''} | "
                   f"{'是' if f['thin_tail'] else ''} | {len(f['fnc'])} | {', '.join(f['lib'][:8])} |")
    out += ["", "## SIMILAR(同名 FNC 在兩族以上)", ""] + [f"- `{n}`:{' · '.join(v)}" for n, v in sorted(res["similar"].items())]
    out += ["", "## IDENTICAL(本體相同 → 退役候選,不刪)", ""] + [f"- " + " = ".join(f"{a}.{b}" for a, b in g) for g in res["identical"]]
    out += ["", f"慣例入口({' · '.join(sorted(ENTRY_NAMES))})共 {res['entry_names']} 個,不算重複。"]
    out += ["", "## 其他系統自有(只列名 · 不整合)", ""] + [f"- {o['domain']} · {o['system']} · {o['family']} · {o['versions']} 版" for o in res["other_systems"]]
    out += ["", "## 共用族放在 supportive modules 以外的複本(只計數)", ""] + [f"- {k} · {n} 份" for k, n in res["copies_elsewhere"].items()]
    return "\n".join(out) + "\n"


def _cmd_fnc_lib(a: list) -> int:
    res = fnc_lib()
    out = Path(a[a.index("--out") + 1]) if "--out" in a and a.index("--out") + 1 < len(a) else _via_root() / "VIA_Reports" / "nlp" / "fnc_lib"
    out.mkdir(parents=True, exist_ok=True)
    (out / "fnc_lib.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "fnc_lib.md").write_text(_md(res), encoding="utf-8")
    if "--json" in a:
        print(json.dumps({k: v for k, v in res.items() if k != "families"}, ensure_ascii=False, indent=1))
    else:
        print(f"[{_STEM} {VERSION}] fnc-lib {res['lamp']} · 應掃 {res['expected']} · 已掃 {res['scanned']} · 略過 {len(res['skipped'])}"
              f" · {' · '.join(f'{d} {n} 族' for d, n in res['per_domain'].items())} · FNC {res['fnc_total']} · LIB {res['lib_total']}"
              f" · SIMILAR {len(res['similar'])} · IDENTICAL {len(res['identical'])} · 其他系統 {len(res['other_systems'])} 族(只列名)"
              f" · 他處複本 {sum(res['copies_elsewhere'].values())} 份")
        for n, v in sorted(res["similar"].items()):
            print(f"  SIMILAR   {n}:{' · '.join(v)}")
        for g in res["identical"]:
            print("  IDENTICAL " + " = ".join(f"{a}.{b}" for a, b in g))
        for f in res["families"]:
            print(f"  {f['domain']:<9}{f['family'][:52]:<53}{f['versions']:>3} 版 · FNC {len(f['fnc']):>3} · LIB {len(f['lib']):>2}"
                  f"{' · 中樞' if f['hub'] else ''}{' · 薄尾' if f['thin_tail'] else ''}")
        for s in res["skipped"]:
            print(f"  略過 {s['family']} · {s['why']}")
        print(f"  清單:{out / 'fnc_lib.md'} · {out / 'fnc_lib.json'}")
    return {"GREEN": 0, "YELLOW": 2}.get(res["lamp"], 1)


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["fnc-lib"]:
        return _cmd_fnc_lib(a[1:])
    if a[:1] == ["resolve"]:
        if len(a) < 2:
            print(f"[{_STEM} {VERSION}] 用法:resolve <名稱>")
            return 2
        r = resolve(a[1])
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return 0 if r["found"] else 1
    return PRIOR.main(a)


def _fixture(root: Path) -> None:
    sup = root / "supportive modules" / "70_VRN_Rules"
    sup.mkdir(parents=True)
    (root / "supportive modules" / "references" / "intake").mkdir(parents=True)
    (root / "functional modules" / "VRN").mkdir(parents=True)
    body = "def normalize(s):\n    '''doc'''\n    return s.strip()\n"
    (sup / "SUP_MDL744_NLPApplicationHub_v0100.py").write_text("import json\nimport re\n" + body + "class Hub:\n    pass\n", encoding="utf-8")
    (sup / "SUP_MDL744_NLPApplicationHub_v0101.py").write_text(
        "import importlib.util\nPRIOR = None\ndef __getattr__(n):\n    raise AttributeError(n)\n" + body, encoding="utf-8")
    (sup / "SUP_MDL900_TestLexicon_v0100.py").write_text("from collections import Counter\n" + body.replace("'''doc'''", "'''other doc'''"), encoding="utf-8")
    (sup / "SUP_MDL901_TestLayoutKit_v0100.py").write_text("import os\ndef blocks(t):\n    return [t]\ndef normalize(x):\n    return x\n", encoding="utf-8")
    (sup / "SUP_MDL902_TestMarkdownKit_v0100.py").write_text("def md_blocks(t):\n    return t.split('\\n\\n')\n", encoding="utf-8")
    (sup / "SUP_MDL903_TestNLPBroken_v0100.py").write_text("def x(:\n", encoding="utf-8")
    (sup / "SUP_MDL904_TestNLPCopy_v0100 (1).py").write_text(body, encoding="utf-8")
    (root / "supportive modules" / "references" / "intake" / "SUP_MDL905_IntakeNLP_v0100.py").write_text(body, encoding="utf-8")
    (root / "functional modules" / "VRN" / "VRN_ENG999_TestNLPBridge_v0100.py").write_text("def secret():\n    return 1\n", encoding="utf-8")
    (root / "functional modules" / "VRN" / "SUP_MDL744_NLPApplicationHub_v0099.py").write_text(body, encoding="utf-8")
    for n in ("SUP_MDL901_TestLayoutKit_v0100.py", "SUP_MDL902_TestMarkdownKit_v0100.py"):
        with (sup / n).open("a", encoding="utf-8") as fh:
            fh.write("def main():\n    return 0\n")


def selftest() -> int:
    ok = bad = 0

    def chk(name, cond, note=""):
        nonlocal ok, bad
        ok += bool(cond)
        bad += not cond
        print(f"  [{'OK' if cond else 'FAIL'}] {name} {note}", flush=True)

    chk("① 加速器橋執行時生效(VIA_ACCEL is not None)", VIA_ACCEL is not None)
    src = Path(__file__).read_text(encoding="utf-8")
    chk("② 檔面明寫動詞表(含 \"--brief\" · fnc-lib · resolve)", '"--brief"' in src and {"fnc-lib", "resolve"} <= set(VERBS))
    chk("③ 前版是 v0111 以前的尾版(glob 取前版)", _vnum(PRIOR_PATH) < _vnum(__file__) and PRIOR_PATH.name.startswith(_STEM))
    chk("④ 前版公開名稱經本檔轉接(只增不減)",
        all(callable(getattr(sys.modules[__name__], n, None)) for n in ("nlp_hub", "layout_hub", "markdown_hub", "normalize", "html_text", "hub_status")))
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        _fixture(root)
        r = fnc_lib(root)
        fam = {f["family"]: f for f in r["families"]}
        chk("⑤ 三領域分類(NLP 2 · LAYOUT 1 · MARKDOWN 1)· 語法錯的照實略過",
            r["per_domain"] == {"MARKDOWN": 1, "LAYOUT": 1, "NLP": 2} and [s["family"] for s in r["skipped"]] == ["SUP_MDL903_TestNLPBroken"], r["per_domain"])
        chk("⑥ 三數對得上(應掃 = 已掃 + 略過)· 有略過 → 黃不綠", r["expected"] == r["scanned"] + len(r["skipped"]) and r["lamp"] == "YELLOW", r["lamp"])
        chk("⑦ 取尾版 · 薄尾標記 · 中樞標記", fam["SUP_MDL744_NLPApplicationHub"]["versions"] == 2 and fam["SUP_MDL744_NLPApplicationHub"]["thin_tail"]
            and fam["SUP_MDL744_NLPApplicationHub"]["hub"] and not fam["SUP_MDL900_TestLexicon"]["hub"])
        h744 = {x["name"]: x for x in fam["SUP_MDL744_NLPApplicationHub"]["fnc"]}
        chk("⑦b 薄尾族收前版轉接出去的公開名稱(Hub 由 v0100 來 · normalize 由尾版蓋掉不重複)· LIB 取聯集",
            h744.get("Hub", {}).get("via") == "SUP_MDL744_NLPApplicationHub_v0100.py" and "via" not in h744["normalize"]
            and list(h744).count("normalize") == 1 and resolve("Hub", r)["found"], sorted(h744))
        chk("⑧ LIB 只收真正的 import 根名(不含 __future__)", fam["SUP_MDL900_TestLexicon"]["lib"] == ["collections"]
            and fam["SUP_MDL744_NLPApplicationHub"]["lib"] == ["importlib", "json", "re"])
        chk("⑨ SIMILAR:同名 normalize 三族", r["similar"].get("normalize") == ["SUP_MDL744_NLPApplicationHub", "SUP_MDL900_TestLexicon", "SUP_MDL901_TestLayoutKit"])
        chk("⑩ IDENTICAL:docstring 不同、本體相同 → 同組;本體不同不入組",
            r["identical"] == [[("SUP_MDL744_NLPApplicationHub", "normalize"), ("SUP_MDL900_TestLexicon", "normalize")]], r["identical"])
        chk("⑪ 收容夾 · (1) 副本不算族;他系統只列名", "SUP_MDL905_IntakeNLP" not in fam and "SUP_MDL904_TestNLPCopy" not in str(r)
            and [o["family"] for o in r["other_systems"]] == ["VRN_ENG999_TestNLPBridge"] and r["other_systems"][0]["system"] == "VRN"
            and "secret" not in json.dumps(r))
        chk("⑪b 共用族放在別處的複本只計數,不當他系統、不算版數;慣例入口 main 不算 SIMILAR / IDENTICAL",
            r["copies_elsewhere"] == {"SUP_MDL744_NLPApplicationHub": 1} and fam["SUP_MDL744_NLPApplicationHub"]["versions"] == 2
            and "main" not in r["similar"] and r["entry_names"] == 2, r["copies_elsewhere"])
        rv = resolve("normalize", r)
        chk("⑫ resolve 本體取中樞;查不到回 found=False", rv["canonical"]["family"] == "SUP_MDL744_NLPApplicationHub" and len(rv["providers"]) == 3
            and not resolve("nope", r)["found"])
        md = _md(r)
        chk("⑬ md 清單帶三數與三段", "應掃 5 · 已掃 4 · 略過 1" in md and "## IDENTICAL" in md and "## 其他系統自有" in md)
    f = fnc("normalize")
    chk("⑭ fnc():入口取得 normalize 可呼叫;私有名稱不外借", callable(f) and fnc("_x") is None and fnc_why() == "私有名稱不外借")
    chk("⑮ fnc():查不到回 None 並留原因(不冒充)", fnc("no_such_function_zz") is None and "no_such_function_zz" in fnc_why(), fnc_why()[:80])
    rc = PRIOR.selftest()
    chk("⑯ 前版 v0111 自測照過", rc == 0, f"rc={rc}")
    chk("⑰ 檔面:第 3 行加速器標記 · 零 TA-Lib · 不設同意閘 · 不 exec 語法樹",
        src.splitlines()[2].startswith("# [VIA:ACCEL-BRIDGE")
        and not re.search(r"^\s*(import|from)\s+talib", src, re.M)
        and not re.search(r"^\s*os\.environ\[[\"']VIA_(NET|SCRAPE)_CONSENT[\"']\]\s*=", src, re.M)
        and not re.search(r"\bexec\s*\(\s*compile", src))
    print(f"  [計] {_STEM} {VERSION} 自測 OK {ok} · FAIL {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
