"""Utility functions: Turkish text normalization, rounding, dates, and LAN IP discovery."""

from __future__ import annotations

import re
import socket
from datetime import date, datetime, timezone
from typing import Iterable

_TR_MAP = str.maketrans(
    {
        "ç": "c",
        "Ç": "c",
        "ğ": "g",
        "Ğ": "g",
        "ı": "i",
        "İ": "i",
        "I": "i",
        "ö": "o",
        "Ö": "o",
        "ş": "s",
        "Ş": "s",
        "ü": "u",
        "Ü": "u",
        "â": "a",
        "Â": "a",
        "î": "i",
        "Î": "i",
        "û": "u",
        "Û": "u",
    }
)


def normalize_tr(text: str | None) -> str:
    """Normalize Turkish characters and lowercase for resilient search matching."""
    if not text:
        return ""
    translated = text.translate(_TR_MAP).lower()
    translated = re.sub(r"[^a-z0-9\s%]+", " ", translated)
    return re.sub(r"\s+", " ", translated).strip()


def tokenize_tr(text: str | None) -> list[str]:
    """Return normalized search tokens from Turkish text."""
    norm = normalize_tr(text)
    if not norm:
        return []
    return [tok for tok in norm.split(" ") if tok]


def matches_tr_query(haystack_parts: Iterable[str | None], query: str) -> bool:
    """Return True if all tokens in query appear in combined normalized haystack."""
    tokens = tokenize_tr(query)
    if not tokens:
        return True
    haystack = " ".join(normalize_tr(part) for part in haystack_parts if part)
    return all(tok in haystack for tok in tokens)


def today_iso() -> str:
    """Current local date in YYYY-MM-DD."""
    return date.today().isoformat()


def now_iso() -> str:
    """Current UTC ISO timestamp."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def r1(val: float | int | None) -> float:
    """Round numeric value to 1 decimal place."""
    if val is None:
        return 0.0
    return round(float(val), 1)


def r2(val: float | int | None) -> float:
    """Round numeric value to 2 decimal places."""
    if val is None:
        return 0.0
    return round(float(val), 2)


def get_local_network_urls(port: int = 8080) -> list[str]:
    """Discover non-loopback IPv4 LAN URLs for iPhone/PWA access."""
    urls: list[str] = []
    seen: set[str] = set()

    # Primary route IP detection (no packets sent)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            primary_ip = s.getsockname()[0]
            if primary_ip and not primary_ip.startswith("127."):
                seen.add(primary_ip)
                urls.append(f"http://{primary_ip}:{port}")
        finally:
            s.close()
    except OSError:
        pass

    # Fallback hostname addresses
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if ip and not ip.startswith("127.") and not ip.startswith("169.254.") and ip not in seen:
                seen.add(ip)
                urls.append(f"http://{ip}:{port}")
    except OSError:
        pass

    if not urls:
        urls.append(f"http://127.0.0.1:{port}")
    return urls
