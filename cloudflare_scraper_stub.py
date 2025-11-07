"""Lightweight stand-in for the external ``cloudscraper`` package.

The real library performs the necessary JavaScript challenge solving that
Cloudflare sometimes enforces.  This module mirrors just enough of the API to
allow the scraper script to run inside environments where installing external
packages or making outbound HTTPS requests might be restricted.  The
``CloudScraper`` class simply issues a standard HTTP request using
``urllib``.  When the site is shielded by Cloudflare the request may fail,
which is handled upstream by falling back to cached markup.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass
class _Response:
    url: str
    text: str
    status_code: int

    def raise_for_status(self) -> None:
        if not (200 <= self.status_code < 300):
            raise HTTPError(self.url, self.status_code, "HTTP error", hdrs=None, fp=None)


class CloudScraper:
    """Minimal HTTP client mimicking the interface of the real library."""

    def __init__(self, headers: Dict[str, str] | None = None) -> None:
        self.headers = headers or {}

    def get(self, url: str, timeout: int = 30) -> _Response:
        request = Request(url, headers={"User-Agent": "Mozilla/5.0", **self.headers})
        try:
            with urlopen(request, timeout=timeout) as resp:
                charset = resp.headers.get_content_charset() or "utf-8"
                body = resp.read().decode(charset, errors="replace")
                status = getattr(resp, "status", 200)
        except HTTPError as exc:
            raise exc
        except URLError as exc:  # pragma: no cover - network restricted environments
            raise exc
        else:
            return _Response(url=url, text=body, status_code=status)


def create_scraper(browser: Dict[str, Any] | None = None) -> CloudScraper:
    """Return a :class:`CloudScraper` instance.

    The ``browser`` argument is ignored but kept for API compatibility with the
    real package.
    """

    return CloudScraper()
