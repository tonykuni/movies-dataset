#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
"""VIA_ReworkGuard v0109 — 薄尾(v0108 以前一字不動):R11「*KEY* = 長常數」不再把小寫蛇形標籤當金鑰。

VCGC-REQ382 誤判:NLP OneEngine 主幹搬到 VIA_VCGC_NLP 時,`tokenizer_used = "unicode_rules_not_linguistic_ws"`
(變數名含 token、值是四個以上小寫英文字用底線接起來的說明標籤)被當成金鑰 → R11 紅。同 v0103 的前例(VIA 版號檔名本體不算):
  looks_secret 再排除「全小寫英文字 + 底線、至少三段」的標籤;其餘照舊 —— ghp_ / sk- / AKIA / xox 樣式照樣紅,
  *KEY* = 32 位十六進位、混合英數長常數照樣紅;值不印。
注意:CI 的 rework-guard 跑 base(main)上的守門檔,本版要合併進 main 後 CI 才會用到。
用法同前版:python VIA_ReworkGuard_v0109.py check [--fetch-prs] | report | causes | hook … | --selftest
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
import ast
import importlib.util
import re
import sys
from pathlib import Path

VERSION = "v0109"
HERE = Path(__file__).resolve()
FAMILY = "VIA_ReworkGuard"
TAG = "VIA_ReworkGuard " + VERSION


def _vnum(p) -> int:
    m = re.search(r"_v(\d{4})$", Path(p).stem)
    return int(m.group(1)) if m else -1


PRIOR_PATH = max((p for p in HERE.parent.glob(FAMILY + "_v*.py") if 0 <= _vnum(p) < _vnum(HERE)), key=_vnum)
_spec = importlib.util.spec_from_file_location(PRIOR_PATH.stem + "_for_v0109", PRIOR_PATH)
PRIOR = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = PRIOR
_spec.loader.exec_module(PRIOR)
BASE = PRIOR.BASE
VERSIONED_STEM = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*_v\d{4}")
SNAKE_LABEL = re.compile(r"[a-z]+(?:_[a-z]+){2,}")


def looks_secret(value: str) -> bool:
    """同 v0103(24 字以上、英數 _ -、不是全大寫、不是 VIA 版號檔名本體),再排除小寫蛇形標籤(至少三段純小寫英文字)。"""
    return (bool(re.fullmatch(r"[A-Za-z0-9_\-]{24,}", value)) and not value.isupper()
            and not VERSIONED_STEM.fullmatch(value) and not SNAKE_LABEL.fullmatch(value))


def d_secret(repo, files) -> list:
    out = []
    for p in files:
        src = BASE.read(repo, p)
        if not src:
            continue
        hit = next((rx.pattern[:12] for rx in BASE.SECRET_RX if rx.search(src)), None)
        if not hit and p.endswith(".py"):
            for n in ast.walk(BASE._parse(src) or ast.Module(body=[], type_ignores=[])):
                if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                    names = [t.id if isinstance(t, ast.Name) else getattr(t, "attr", "") for t in n.targets]
                    if any(BASE.SECRET_NAME.search(x or "") for x in names) and looks_secret(n.value.value):
                        hit = "*KEY* = 長常數"
                        break
        if hit:
            out.append(("RED", "R11", f"`{p}` 含疑似金鑰({hit};值不印)→ 遮罩 <REDACTED:…> 並作廢重發"))
    return out


def run_check(*a, **kw) -> dict:
    r = PRIOR.run_check(*a, **kw)
    r["tool"] = TAG
    return r


def _install():
    PRIOR._install()
    BASE.d_secret = d_secret
    BASE.run_check = run_check
    BASE.TAG = TAG
    for c in BASE.CAUSES:
        c["cmd"] = c["cmd"].replace(PRIOR_PATH.name, HERE.name)


def _uninstall():
    for c in BASE.CAUSES:                              # 指令字串換回前版檔名,前版鏈自測才對得上
        c["cmd"] = c["cmd"].replace(HERE.name, PRIOR_PATH.name)
    PRIOR._install()


_install()


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return getattr(PRIOR, name)


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond else f"  ← {note}"))

    print(f"=== {TAG} · 薄尾自測(R11 小寫蛇形標籤不算金鑰)===")
    _uninstall()                                       # 前版自測量前版那套(同 ToolActivate v0115 前例)
    try:
        rc = PRIOR.selftest()
    finally:
        _install()
    chk("前版自測過", rc == 0, f"rc {rc}")
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        files = {
            "label.py": "tokenizer_used = 'unicode_rules_not_linguistic_ws'\n",
            "fred.py": "FRED_API_KEY = 'abcdef0123456789abcdef0123456789'\n",
            "mixed.py": "ACCESS_TOKEN = 'aB3dE5fG7hJ9kL1mN3pQ5rS7tU9'\n",
            "lowerkey.py": "api_key = 'abcdefghijklmnopqrstuvwxyzabcd'\n",
            "two.py": "secret_hint = 'abcdefghijklm_nopqrstuvwxyz'\n",
            "gh.py": "x = 'ghp_" + "A" * 36 + "'\n",
        }
        for k, v in files.items():
            (t / k).write_text(v, encoding="utf-8")
        hits = {k: bool(d_secret(t, [k])) for k in files}
    chk("小寫蛇形標籤(至少三段)不算 → tokenizer_used 不紅", not hits["label.py"], hits)
    chk("32 位十六進位 · 混合英數 · 無底線小寫長串 · 兩段蛇形 · ghp_ → 照樣紅",
        hits["fred.py"] and hits["mixed.py"] and hits["lowerkey.py"] and hits["two.py"] and hits["gh.py"], hits)
    chk("BASE.d_secret 換成本版", BASE.d_secret is d_secret)
    acc_file = next((q / "supportive modules" / "VIA_SuperAccel_Module.py" for q in Path(__file__).resolve().parents
                     if (q / "supportive modules" / "VIA_SuperAccel_Module.py").exists()), None)
    if acc_file is None:                 # 同 v0108:CI 把守門抽到暫存夾跑,樹上沒有加速器 → 灰,不算數
        print("  [GRAY] 加速器橋:這棵樹上沒有 VIA_SuperAccel_Module.py(CI 暫存夾)→ 載入檢查未跑", flush=True)
    else:
        chk("加速器橋執行時載到(VIA_ACCEL is not None)", VIA_ACCEL is not None, str(acc_file))
    n = sum(ok)
    print(f"[{'PASS' if n == len(ok) else 'FAIL'}] {TAG} selftest · {n}/{len(ok)}")
    return 0 if n == len(ok) else 1


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a[:1] in (["--selftest"], ["selftest"]):
        return selftest()
    if a[:1] == ["hook"]:
        return PRIOR.main(a)
    if "--hook" in a:                                  # 同 v0108:hook 模式旗標
        a.remove("--hook")
        import os
        os.environ[PRIOR.HOOK_ENV] = "1"
    _install()                                         # 不叫 PRIOR.main(它會把 d_secret 換回前版)
    return BASE.main(a)


if __name__ == "__main__":
    raise SystemExit(main())
