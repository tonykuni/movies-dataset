"""Freshness and cooldown policy shared by the VDF fetcher and JSON probe."""

from __future__ import annotations

from datetime import timezone
from email.utils import parsedate_to_datetime
import re
from urllib.parse import parse_qsl, urlsplit

MAX_FRESH_SECONDS = 1800
DEFAULT_RETRY_SECONDS = 30
MAX_DELTA_SECONDS = 253402300799
SENSITIVE_KEYS = frozenset(
    {
        "token",
        "api_key",
        "apikey",
        "key",
        "password",
        "secret",
        "signature",
        "sig",
        "access_token",
        "x-amz-credential",
        "x-amz-signature",
        "x-goog-signature",
    }
)
# Values can be quoted and may contain commas, e.g. no-cache="field1,field2".
DIRECTIVE = re.compile(r'(?:[^,"]|"(?:[^"\\]|\\.)*")+')


def sensitive_url(url: str) -> bool:
    """Return whether the query identifies an authenticated or signed response."""
    return any(
        k.lower() in SENSITIVE_KEYS
        for k, _ in parse_qsl(urlsplit(url).query, keep_blank_values=True)
    )


def directives(headers) -> dict[str, list[str]]:
    """Collect every occurrence, including RFC list fields split over several headers."""
    result: dict[str, list[str]] = {}
    for line in headers.get_all("Cache-Control", []):
        for token in DIRECTIVE.findall(line):
            name, _, value = token.strip().partition("=")
            result.setdefault(name.strip().lower(), []).append(value.strip())
    return result


def may_store(headers, rules: dict) -> bool:
    """Keep only unconditional, non-personal response variants."""
    return (
        not ({"no-store", "private"} & rules.keys())
        and "Set-Cookie" not in headers
        and "Vary" not in headers
    )


def http_time(value: str) -> float | None:
    try:
        parsed = parsedate_to_datetime(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.timestamp()
    except (ValueError, TypeError, OverflowError, OSError):
        return None


def seconds(value: str) -> int | None:
    """Parse delta-seconds without permitting negative or unbounded integers."""
    if not value.isascii() or not value.isdecimal():
        return None
    digits = value.lstrip("0") or "0"
    return (
        MAX_DELTA_SECONDS if len(digits) > 12 else min(int(digits), MAX_DELTA_SECONDS)
    )


def fresh_until(
    headers, rules: dict, started: float, received: float, default: int = 0
) -> float:
    """Conservatively bound the usable lifetime by origin freshness and response age."""
    if "no-cache" in rules or "no-store" in rules or "private" in rules:
        return 0
    dates = headers.get_all("Date", [])
    date = http_time(dates[0]) if dates else received
    if date is None or len(dates) > 1:
        return 0
    ages = headers.get_all("Age", [])
    age = seconds(ages[0].strip()) if ages else 0
    if age is None or len(ages) > 1:
        return 0
    if "max-age" in rules:
        values = rules["max-age"]
        if len(values) != 1:
            return 0
        literal = values[0]
        if literal.startswith('"') and literal.endswith('"'):
            literal = literal[1:-1]
        lifetime = seconds(literal)
        if lifetime is None:
            return 0
    elif "Expires" in headers:
        expires = headers.get_all("Expires")
        end = http_time(expires[0]) if len(expires) == 1 else None
        if end is None:
            return 0
        lifetime = max(0, end - date)
    else:
        lifetime = default
    if received < started:
        return 0
    current_age = max(0, received - date, age + (received - started))
    return received + max(0, min(MAX_FRESH_SECONDS, lifetime - current_age))


def retry_seconds(headers, now: float) -> float:
    """Honor a delta or absolute HTTP date with a conservative malformed-header fallback."""
    values = headers.get_all("Retry-After", [])
    if len(values) != 1:
        return DEFAULT_RETRY_SECONDS
    text = values[0].strip()
    delay = seconds(text)
    if delay is None:
        until = http_time(text)
        delay = DEFAULT_RETRY_SECONDS if until is None else until - now
    return max(1, delay)
