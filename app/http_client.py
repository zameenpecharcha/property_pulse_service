"""Polite HTTP helper with timeout, retries, size limits, and robots.txt checks."""
from __future__ import annotations

import time
from typing import Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from app.settings import Settings


class FetchError(RuntimeError):
    pass


def fetch_text(url: str, settings: Settings, *, accept: Optional[str] = None) -> str:
    headers = {"User-Agent": settings.http_user_agent}
    if accept:
        headers["Accept"] = accept
    attempts = max(1, getattr(settings, "http_retries", 3))
    last_error: Optional[Exception] = None
    for attempt in range(1, attempts + 1):
        try:
            with httpx.Client(timeout=settings.http_timeout_seconds, follow_redirects=True, headers=headers) as client:
                response = client.get(url)
            if response.status_code >= 500 or response.status_code == 429:
                raise FetchError(f"HTTP {response.status_code} fetching {url}")
            if response.status_code >= 400:
                raise FetchError(f"HTTP {response.status_code} fetching {url}")
            if len(response.content) > 2_000_000:
                raise FetchError(f"Response too large from {url}")
            return response.text
        except (httpx.TimeoutException, httpx.HTTPError, FetchError) as exc:
            last_error = exc
            retryable = isinstance(exc, (httpx.TimeoutException, httpx.HTTPError)) or "HTTP 5" in str(exc) or "HTTP 429" in str(exc)
            if not retryable or attempt >= attempts:
                if isinstance(exc, FetchError):
                    raise
                raise FetchError(f"HTTP error fetching {url}: {exc}") from exc
            time.sleep(min(4.0, 0.4 * (2 ** (attempt - 1))))
    raise FetchError(f"HTTP error fetching {url}: {last_error}")


def robots_allows(url: str, settings: Settings) -> bool:
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return False
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = RobotFileParser()
    try:
        body = fetch_text(robots_url, settings)
    except FetchError:
        return True
    parser.parse(body.splitlines())
    return parser.can_fetch(settings.http_user_agent, url)
