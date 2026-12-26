"""Source adapter contract. New websites plug in here without changing ingestion."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional


@dataclass
class RawItem:
    title: str
    url: Optional[str] = None
    summary: str = ""
    published_at: Optional[datetime] = None
    author: Optional[str] = None
    image_url: Optional[str] = None
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class NormalizedItem:
    title: str
    original_title: str
    original_url: Optional[str]
    original_summary: str
    published_at: Optional[datetime]
    publisher_name: str
    author_name: Optional[str]
    image_url: Optional[str]
    city: Optional[str]
    state: Optional[str]
    country: str
    language: str = "en"
    extra: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SourceStatus:
    ok: bool
    message: str
    items_preview: int = 0
    details: Dict[str, Any] = field(default_factory=dict)


class SourceAdapter(ABC):
    adapter_key: str = "base"

    def __init__(self, source: Dict[str, Any], settings: Any):
        self.source = source
        self.settings = settings
        self.configuration = source.get("configuration") or {}

    @abstractmethod
    def fetch_updates(self) -> List[RawItem]:
        raise NotImplementedError

    def normalize_item(self, item: RawItem) -> NormalizedItem:
        return NormalizedItem(
            title=item.title.strip(),
            original_title=item.title.strip(),
            original_url=item.url,
            original_summary=item.summary or "",
            published_at=item.published_at,
            publisher_name=self.source.get("source_name") or "Unknown",
            author_name=item.author,
            image_url=item.image_url if self.configuration.get("allow_images") else None,
            city=self.source.get("city"),
            state=self.source.get("state"),
            country=self.source.get("country") or "India",
            extra=item.extra,
        )

    def validate_item(self, item: NormalizedItem) -> Optional[str]:
        if not item.title or len(item.title) < 8:
            return "Title is missing or too short"
        if not item.original_url and self.source.get("source_type") not in {"MANUAL", "INTERNAL"}:
            return "Original URL is required"
        return None

    def extract_metadata(self, item: NormalizedItem) -> Dict[str, Any]:
        return {
            "publisher_name": item.publisher_name,
            "published_at": item.published_at.isoformat() if item.published_at else None,
            "original_url": item.original_url,
            "city": item.city,
            "state": item.state,
        }

    def get_source_status(self) -> SourceStatus:
        try:
            items = self.fetch_updates()
            return SourceStatus(ok=True, message="Fetch succeeded", items_preview=len(items))
        except Exception as exc:
            return SourceStatus(ok=False, message=str(exc))
