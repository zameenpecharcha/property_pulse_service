"""Generic official JSON API adapter."""
from __future__ import annotations

import json
from typing import Any, List

from app.adapters.base import RawItem, SourceAdapter, SourceStatus
from app.http_client import FetchError, fetch_text
from app.utils import parse_datetime


def _dig(payload: Any, path: str) -> Any:
    current = payload
    for part in [p for p in path.split(".") if p]:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


class OfficialApiAdapter(SourceAdapter):
    adapter_key = "api"

    def fetch_updates(self) -> List[RawItem]:
        endpoint = self.configuration.get("endpoint") or self.source.get("source_url")
        payload = json.loads(fetch_text(endpoint, self.settings, accept="application/json"))
        rows = payload if isinstance(payload, list) else _dig(payload, self.configuration.get("items_path") or "items")
        if not isinstance(rows, list):
            return []
        mapping = self.configuration.get("field_map") or {}
        items: List[RawItem] = []
        for row in rows[: self.settings.max_items_per_fetch]:
            if not isinstance(row, dict):
                continue
            title = str(row.get(mapping.get("title") or "title") or "").strip()
            if not title:
                continue
            items.append(
                RawItem(
                    title=title,
                    url=row.get(mapping.get("url") or "url"),
                    summary=str(row.get(mapping.get("summary") or "summary") or ""),
                    published_at=parse_datetime(row.get(mapping.get("published_at") or "published_at")),
                    author=row.get(mapping.get("author") or "author"),
                )
            )
        return items

    def get_source_status(self) -> SourceStatus:
        endpoint = self.configuration.get("endpoint") or self.source.get("source_url")
        try:
            fetch_text(endpoint, self.settings, accept="application/json")
            return SourceStatus(ok=True, message="API reachable")
        except (FetchError, json.JSONDecodeError) as exc:
            return SourceStatus(ok=False, message=str(exc))
