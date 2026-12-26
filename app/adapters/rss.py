"""RSS / Atom adapter."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import List

from app.adapters.base import RawItem, SourceAdapter, SourceStatus
from app.http_client import FetchError, fetch_text
from app.utils import parse_datetime, strip_html

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "dc": "http://purl.org/dc/elements/1.1/",
}


def _text(node: ET.Element | None) -> str:
    if node is None or node.text is None:
        return ""
    return node.text.strip()


def parse_feed(xml_text: str) -> List[RawItem]:
    root = ET.fromstring(xml_text)
    items: List[RawItem] = []
    channel_items = root.findall("./channel/item")
    if channel_items:
        for node in channel_items:
            title = strip_html(_text(node.find("title")))
            link = _text(node.find("link")) or _text(node.find("guid"))
            summary = strip_html(
                _text(node.find("description")) or _text(node.find("content:encoded", NS))
            )
            published = parse_datetime(_text(node.find("pubDate")) or _text(node.find("dc:date", NS)))
            author = _text(node.find("dc:creator", NS)) or None
            if title:
                items.append(RawItem(title=title, url=link or None, summary=summary, published_at=published, author=author))
        return items

    for node in root.findall("atom:entry", NS):
        title = strip_html(_text(node.find("atom:title", NS)))
        link_node = node.find("atom:link", NS)
        link = link_node.get("href") if link_node is not None else _text(node.find("atom:id", NS))
        summary = strip_html(_text(node.find("atom:summary", NS)) or _text(node.find("atom:content", NS)))
        published = parse_datetime(_text(node.find("atom:updated", NS)) or _text(node.find("atom:published", NS)))
        if title:
            items.append(RawItem(title=title, url=link or None, summary=summary, published_at=published))
    return items


class RssAdapter(SourceAdapter):
    adapter_key = "rss"

    def fetch_updates(self) -> List[RawItem]:
        feed_url = self.configuration.get("feed_url") or self.source.get("source_url")
        xml_text = fetch_text(feed_url, self.settings, accept="application/rss+xml, application/atom+xml, application/xml, text/xml")
        items = parse_feed(xml_text)
        return items[: self.settings.max_items_per_fetch]

    def get_source_status(self) -> SourceStatus:
        feed_url = self.configuration.get("feed_url") or self.source.get("source_url")
        try:
            xml_text = fetch_text(feed_url, self.settings, accept="application/rss+xml, application/xml, text/xml")
            items = parse_feed(xml_text)
            return SourceStatus(
                ok=True,
                message="RSS reachable",
                items_preview=len(items),
                details={"feed_url": feed_url, "empty_feed": len(items) == 0},
            )
        except (FetchError, ET.ParseError) as exc:
            return SourceStatus(ok=False, message=str(exc), details={"feed_url": feed_url})
