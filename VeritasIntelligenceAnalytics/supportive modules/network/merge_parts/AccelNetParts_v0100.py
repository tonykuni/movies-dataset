#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# [VIA:ACCEL-BRIDGE:v0111]
# 原 VTK/network/VeritasAegisNexus_v1655.py 的 supportive 複本:改名成 VeritasCeleritas v1149 專用件,不進 VeritasAegisNexus
# 網路家族(舊載入器與元件冊都取家族最新版號,同名會繞過鎖冊的 v1653)。網路功能不改。
"""VeritasAegisNexus v1655 — 把沒寫進功能的工具寫進去。

底是 v1653 本體，不改它。這 20 個以前只在登記表或 _NET20 名單裡。
已有同名函式的不覆蓋。不開瀏覽器、不送請求、不查外部 DNS。
套件不在就走標準庫，並標明 backend。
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

import importlib.util
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent


def _load(path: Path, name: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _find_body() -> Path | None:
    found = [
        _HERE / "VeritasAegisNexus_v1653.py",
        _HERE.parent / "VeritasAegisNexus_v1653.py",       # supportive 一側:本檔放 network/merge_parts/,本體在上一層
        _HERE.parent / "accelerator" / "VeritasAegisNexus_v1653.py",
    ]
    cursor = _HERE
    while cursor.parent != cursor:
        found.append(cursor / "accelerator" / "VeritasAegisNexus_v1653.py")
        cursor = cursor.parent
    for path in found:
        if not path.is_file() or path.stat().st_size < 100_000:
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        if "def net_decode" in text and "ENGINE_VERSION = \"1.67.0\"" in text:
            return path
    return None


_BODY_PATH = _find_body()
_BODY = _load(_BODY_PATH, "VeritasAegisNexus_v1653_body") if _BODY_PATH is not None else None
if _BODY is not None:
    for _name, _value in vars(_BODY).items():
        if _name.startswith("__") and _name not in ("__version__", "__all__"):
            continue
        globals()[_name] = _value


def _mod(name: str):
    if importlib.util.find_spec(name) is None:
        return None
    return importlib.import_module(name)


_GAP = (
    ("hyperlink", "net_hyperlink"),
    ("xmltodict", "net_xmldict"),
    ("cssselect", "net_css_xpath"),
    ("soupsieve", "net_soup"),
    ("dns", "net_dns_name"),
    ("socks", "net_socks_scheme"),
    ("aiolimiter", "net_limit"),
    ("async_timeout", "net_async_timeout"),
    ("yarl", "net_yarl"),
    ("truststore", "net_trust"),
    ("hstspreload", "net_hsts"),
    ("tenacity", "net_tenacity"),
    ("ratelimit", "net_ratelimit"),
    ("cachetools", "net_cache"),
    ("aiohttp_retry", "net_retry_policy"),
    ("undetected_chromedriver", "net_browser_ready"),
    ("bs4", "net_bs4"),
    ("lxml", "net_lxml"),
    ("parsel", "net_parsel"),
    ("selectolax", "net_selectolax"),
)


def net_hyperlink(url: str = "https://openapi.twse.com.tw/v1/a") -> dict:
    mod = _mod("hyperlink")
    if mod is not None:
        parsed = mod.URL.from_text(url)
        return {"value": parsed.host, "backend": "hyperlink"}
    import urllib.parse
    return {"value": urllib.parse.urlparse(url).hostname, "backend": "stdlib"}


def net_xmldict(xml: str = "<a><b>1</b></a>") -> dict:
    mod = _mod("xmltodict")
    if mod is not None:
        return {"value": mod.parse(xml), "backend": "xmltodict"}
    import xml.etree.ElementTree as etree
    root = etree.fromstring(xml)
    return {"value": {root.tag: {child.tag: child.text for child in list(root)}}, "backend": "stdlib"}


def net_css_xpath(selector: str = "h1") -> dict:
    mod = _mod("cssselect")
    if mod is None:
        return {"value": None, "backend": "ABSENT"}
    return {"value": mod.GenericTranslator().css_to_xpath(selector), "backend": "cssselect"}


def net_soup(html: str = "<h1>台積電</h1>", selector: str = "h1") -> dict:
    soup_mod = _mod("soupsieve")
    bs4 = _mod("bs4")
    if soup_mod is None or bs4 is None:
        return {"value": None, "backend": "ABSENT"}
    tree = bs4.BeautifulSoup(html, "html.parser")
    node = soup_mod.select_one(selector, tree)
    return {"value": node.get_text(strip=True) if node is not None else "", "backend": "soupsieve"}


def net_dns_name(host: str = "openapi.twse.com.tw") -> dict:
    mod = _mod("dns")
    if mod is not None:
        return {"value": str(mod.name.from_text(host)), "backend": "dns"}
    ok = host.replace(".", "").replace("-", "").isalnum() and " " not in host
    return {"value": host if ok else "", "backend": "stdlib"}


def net_socks_scheme(proxy: str = "socks5://127.0.0.1:1080") -> dict:
    mod = _mod("socks")
    if mod is not None:
        kind = getattr(mod, "PROXY_TYPE_SOCKS5", None)
        return {"value": proxy.split(":", 1)[0], "socks5": kind, "backend": "socks"}
    import urllib.parse
    return {"value": urllib.parse.urlparse(proxy).scheme, "backend": "stdlib"}


def net_limit() -> dict:
    mod = _mod("aiolimiter")
    if mod is None:
        return {"value": 5, "backend": "stdlib"}
    limiter = mod.AsyncLimiter(5, 1)
    return {"value": getattr(limiter, "max_rate", 5), "backend": "aiolimiter"}


def net_async_timeout() -> dict:
    mod = _mod("async_timeout")
    if mod is None:
        return {"value": "ok", "backend": "stdlib"}
    import asyncio

    async def _run():
        async with mod.timeout(1):
            return "ok"

    return {"value": asyncio.run(_run()), "backend": "async_timeout"}


def net_yarl(url: str = "https://openapi.twse.com.tw/v1/") -> dict:
    mod = _mod("yarl")
    if mod is None:
        import urllib.parse
        return {"value": urllib.parse.urlparse(url).path, "backend": "stdlib"}
    return {"value": mod.URL(url).path, "backend": "yarl"}


def net_trust() -> dict:
    mod = _mod("truststore")
    if mod is None:
        import ssl
        return {"value": bool(ssl.create_default_context()), "backend": "stdlib"}
    # 不呼叫 inject_into_ssl，避免改掉整個行程的憑證行為。
    return {"value": callable(getattr(mod, "SSLContext", None)), "backend": "truststore"}


def net_hsts(host: str = "github.com") -> dict:
    mod = _mod("hstspreload")
    if mod is not None:
        checker = getattr(mod, "in_hsts_preload", None) or getattr(mod, "include_subdomains", None)
        if callable(checker):
            return {"value": bool(checker(host)), "backend": "hstspreload"}
    local = {"github.com", "google.com"}
    return {"value": host in local, "backend": "stdlib"}


def net_tenacity() -> dict:
    mod = _mod("tenacity")
    if mod is None:
        return {"value": "ok", "tries": 1, "backend": "stdlib"}
    seen = {"n": 0}

    @mod.retry(stop=mod.stop_after_attempt(2), wait=mod.wait_none(), reraise=True)
    def _once():
        seen["n"] += 1
        if seen["n"] < 2:
            raise RuntimeError("again")
        return "ok"

    return {"value": _once(), "tries": seen["n"], "backend": "tenacity"}


def net_ratelimit() -> dict:
    mod = _mod("ratelimit")
    if mod is None:
        return {"value": 1, "backend": "stdlib"}

    @mod.limits(calls=1, period=60)
    def _once():
        return 1

    return {"value": _once(), "backend": "ratelimit"}


def net_cache() -> dict:
    mod = _mod("cachetools")
    if mod is None:
        import functools

        @functools.lru_cache(maxsize=4)
        def _add(n):
            return n + 1

        return {"value": _add(1), "backend": "stdlib"}
    cache = mod.LRUCache(maxsize=4)
    cache["n"] = 1
    return {"value": cache["n"], "backend": "cachetools"}


def net_retry_policy() -> dict:
    mod = _mod("aiohttp_retry")
    if mod is None:
        return {"value": 2, "backend": "stdlib"}
    policy = mod.ExponentialRetry(attempts=2)
    return {"value": getattr(policy, "attempts", 2), "backend": "aiohttp_retry"}


def net_browser_ready() -> dict:
    """只確認類別在不在。不啟動 Chrome。"""
    mod = _mod("undetected_chromedriver")
    if mod is None:
        return {"value": False, "launch": False, "backend": "ABSENT"}
    return {"value": callable(getattr(mod, "Chrome", None)), "launch": False, "backend": "undetected_chromedriver"}


def net_bs4(html: str = "<h1>台積電</h1>") -> dict:
    mod = _mod("bs4")
    if mod is None:
        return {"value": None, "backend": "ABSENT"}
    node = mod.BeautifulSoup(html, "html.parser").find("h1")
    return {"value": node.get_text(strip=True) if node is not None else "", "backend": "bs4"}


def net_lxml(html: str = "<h1>台積電</h1>") -> dict:
    mod = _mod("lxml")
    if mod is None:
        return {"value": None, "backend": "ABSENT"}
    html_mod = importlib.import_module("lxml.html")
    return {"value": html_mod.fromstring(html).text_content().strip(), "backend": "lxml"}


def net_parsel(html: str = "<h1>台積電</h1>") -> dict:
    mod = _mod("parsel")
    if mod is None:
        return {"value": None, "backend": "ABSENT"}
    return {"value": mod.Selector(text=html).css("h1::text").get(), "backend": "parsel"}


def net_selectolax(html: str = "<h1>台積電</h1>") -> dict:
    mod = _mod("selectolax")
    if mod is None:
        return {"value": None, "backend": "ABSENT"}
    lexbor = importlib.import_module("selectolax.lexbor")
    node = lexbor.LexborHTMLParser(html).css_first("h1")
    return {"value": node.text(strip=True) if node is not None else "", "backend": "selectolax"}


def gap_report() -> dict:
    """20 個缺口。同名已存在的不算新寫。"""
    written = []
    skipped = []
    for _module, name in _GAP:
        fn = globals().get(name)
        code = getattr(fn, "__code__", None)
        own = code is not None and str(code.co_filename).endswith(Path(__file__).name)
        if callable(fn) and own:
            written.append(name)
        else:
            skipped.append(name)
    return {"written": written, "skipped_existing": skipped, "n": len(_GAP)}


def selftest() -> int:
    ok = []

    def chk(name, cond, note=""):
        ok.append(bool(cond))
        print(("OK " if cond else "FAIL ") + name + ((" · " + str(note)) if note else ""))

    report = gap_report()
    chk("body loaded", _BODY is not None and ENGINE_VERSION == "1.67.0")
    chk("twenty gaps written, none skipped", len(report["written"]) == 20 and not report["skipped_existing"], len(report["written"]))
    chk("old net_decode kept", callable(net_decode) and net_decode("台股".encode("utf-8"))[0] == "台股")
    samples = {
        "net_hyperlink": net_hyperlink(),
        "net_xmldict": net_xmldict(),
        "net_css_xpath": net_css_xpath(),
        "net_soup": net_soup(),
        "net_dns_name": net_dns_name(),
        "net_socks_scheme": net_socks_scheme(),
        "net_limit": net_limit(),
        "net_async_timeout": net_async_timeout(),
        "net_yarl": net_yarl(),
        "net_trust": net_trust(),
        "net_hsts": net_hsts(),
        "net_tenacity": net_tenacity(),
        "net_ratelimit": net_ratelimit(),
        "net_cache": net_cache(),
        "net_retry_policy": net_retry_policy(),
        "net_browser_ready": net_browser_ready(),
        "net_bs4": net_bs4(),
        "net_lxml": net_lxml(),
        "net_parsel": net_parsel(),
        "net_selectolax": net_selectolax(),
    }
    bad = [name for name, row in samples.items() if not isinstance(row, dict) or "backend" not in row]
    chk("every new tool returns a backend", not bad, " ".join(bad))
    expect = {
        "net_css_xpath": "cssselect",
        "net_soup": "soupsieve",
        "net_async_timeout": "async_timeout",
        "net_yarl": "yarl",
        "net_tenacity": "tenacity",
        "net_bs4": "bs4",
        "net_lxml": "lxml",
        "net_selectolax": "selectolax",
    }
    missed = [name for name, backend in expect.items() if samples[name]["backend"] != backend]
    chk("installed tools really ran", not missed, " ".join(missed))
    chk("retry actually ran twice", samples["net_tenacity"].get("tries") == 2)
    chk("parser text kept", samples["net_bs4"]["value"] == "台積電" and samples["net_lxml"]["value"] == "台積電")
    chk("browser was not launched", samples["net_browser_ready"]["launch"] is False)
    print(f"{sum(ok)}/{len(ok)}")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
