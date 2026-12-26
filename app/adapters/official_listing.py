"""Conservative official listing adapter. One page, no login, no CAPTCHA bypass."""
from __future__ import annotations

import html as html_lib
import re
from typing import List
from urllib.parse import urljoin

from app.adapters.base import RawItem, SourceAdapter, SourceStatus
from app.http_client import FetchError, fetch_text, robots_allows
from app.utils import parse_datetime, strip_html

PRESS_BLOCK_RE = re.compile(
    r'<div class="pressRelese">(?P<body>.*?)</div>\s*</div>',
    re.IGNORECASE | re.DOTALL,
)
TITLE_RE = re.compile(r'<h2[^>]*class="heading4"[^>]*>(?P<title>.*?)</h2>', re.IGNORECASE | re.DOTALL)
DATE_RE = re.compile(r"Published on:\s*</strong>\s*(?P<date>[0-9/.-]+)", re.IGNORECASE)
LINK_RE = re.compile(r'<a[^>]+href="(?P<href>[^"]+)"[^>]*class="btn btn-gov"', re.IGNORECASE)
PARA_RE = re.compile(r"<p>(?P<p>.*?)</p>", re.IGNORECASE | re.DOTALL)
GENERIC_LINK_RE = re.compile(r'<a[^>]+href="(?P<href>https?://[^"]+)"[^>]*>(?P<title>.*?)</a>', re.IGNORECASE | re.DOTALL)


def parse_s3waas_press_release(html: str, base_url: str) -> List[RawItem]:
    items: List[RawItem] = []
    for match in PRESS_BLOCK_RE.finditer(html):
        body = match.group("body")
        title_match = TITLE_RE.search(body)
        if not title_match:
            continue
        title = strip_html(html_lib.unescape(title_match.group("title")))
        date_match = DATE_RE.search(body)
        link_match = LINK_RE.search(body)
        para_match = PARA_RE.search(body)
        url = urljoin(base_url, link_match.group("href")) if link_match else None
        summary = strip_html(para_match.group("p")) if para_match else ""
        published = parse_datetime(date_match.group("date")) if date_match else None
        if title:
            items.append(RawItem(title=title, url=url, summary=summary, published_at=published))
    return items


def parse_generic_links(html: str, base_url: str) -> List[RawItem]:
    items: List[RawItem] = []
    seen = set()
    for match in GENERIC_LINK_RE.finditer(html):
        title = strip_html(html_lib.unescape(match.group("title")))
        href = urljoin(base_url, match.group("href"))
        if len(title) < 18 or href in seen:
            continue
        if any(skip in href.lower() for skip in ("facebook.", "twitter.", "javascript:", "mailto:")):
            continue
        seen.add(href)
        items.append(RawItem(title=title, url=href, summary=""))
        if len(items) >= 25:
            break
    return items


class OfficialListingAdapter(SourceAdapter):
    adapter_key = "official_listing"

    def fetch_updates(self) -> List[RawItem]:
        listing_url = self.configuration.get("listing_url") or self.source.get("source_url")
        if self.configuration.get("respect_robots", True) and not robots_allows(listing_url, self.settings):
            raise FetchError(f"robots.txt disallows {listing_url}")
        html = fetch_text(listing_url, self.settings, accept="text/html")
        parser = self.configuration.get("parser") or "generic_links"
        if parser == "s3waas_press_release":
            items = parse_s3waas_press_release(html, listing_url)
        else:
            items = parse_generic_links(html, listing_url)
        keywords = [k.lower() for k in self.configuration.get("relevance_keywords") or []]
        if keywords:
            filtered = [
                item
                for item in items
                if any(keyword in f"{item.title} {item.summary}".lower() for keyword in keywords)
            ]
            items = filtered or items
        return items[: self.settings.max_items_per_fetch]

    def get_source_status(self) -> SourceStatus:
        listing_url = self.configuration.get("listing_url") or self.source.get("source_url")
        try:
            allowed = robots_allows(listing_url, self.settings)
            items = self.fetch_updates() if allowed else []
            return SourceStatus(
                ok=allowed,
                message="Listing reachable" if allowed else "Blocked by robots.txt",
                items_preview=len(items),
                details={"listing_url": listing_url, "robots_allowed": allowed},
            )
        except Exception as exc:
            return SourceStatus(ok=False, message=str(exc), details={"listing_url": listing_url})
