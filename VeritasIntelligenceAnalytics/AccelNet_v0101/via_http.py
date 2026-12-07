"""One-shot HTTP transports. A request never follows a redirect or changes identity."""

from __future__ import annotations
import asyncio
from contextlib import closing, contextmanager
from email.message import Message
import http.client
import io
from types import SimpleNamespace
from urllib.parse import urlsplit


async def aio_get(url: str, headers: dict, timeout: float, limit: int):
    """Read one conditional response under a total deadline and decoded-byte budget."""
    import aiohttp

    if aiohttp.__version__ != "3.14.3":
        raise RuntimeError("external transport requires aiohttp==3.14.3")
    async with aiohttp.ClientSession(
        timeout=aiohttp.ClientTimeout(total=timeout),
        trust_env=False,
        cookie_jar=aiohttp.DummyCookieJar(),
    ) as session:
        async with session.get(url, headers=headers, allow_redirects=False) as res:
            body = bytearray()
            if res.status == 200:
                async for chunk in res.content.iter_chunked(32768):
                    if len(body) + len(chunk) > limit:
                        raise ValueError("body exceeds budget")
                    body.extend(chunk)
            h = Message()
            for k, v in res.headers.items():
                h[k] = v
            return SimpleNamespace(
                status=res.status,
                headers=h,
                getheader=h.get,
                read=io.BytesIO(body).read,
            )


@contextmanager
def response(url: str, headers: dict, timeout: float, limit: int, transport: str):
    """Use the selected transport exactly once, keeping stdlib restricted to local HTTP tests."""
    if transport not in ("auto", "aiohttp"):
        raise ValueError("invalid transport")
    u = urlsplit(url)
    if transport == "aiohttp" or u.scheme == "https":
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            pass
        else:
            raise RuntimeError("use adaptive_probe_async from an active event loop")
        yield asyncio.run(aio_get(url, headers, timeout, limit))
    elif transport == "auto":
        with closing(
            http.client.HTTPConnection(u.hostname, u.port, timeout=timeout)
        ) as conn:
            conn.request(
                "GET",
                (u.path or "/") + ("?" + u.query if u.query else ""),
                headers=headers,
            )
            yield conn.getresponse()
    else:
        raise ValueError("invalid transport")
