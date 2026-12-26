"""Read models for the two public Property Pulse APIs."""
from __future__ import annotations

from typing import Optional

from app.repository import PulseRepository
from app.settings import Settings


def serialize_item(item: dict) -> dict:
    return {
        "id": item.get("id"),
        "slug": item.get("slug"),
        "category": {
            "id": item.get("category_id"),
            "slug": item.get("category_slug"),
            "name": item.get("category_name"),
            "icon": item.get("category_icon"),
        },
        "title": item.get("title"),
        "summary": item.get("ai_summary") or item.get("original_summary"),
        "why_it_matters": item.get("ai_insight"),
        "image_url": item.get("image_url"),
        "city": item.get("city"),
        "state": item.get("state"),
        "localities": item.get("localities") or [],
        "publisher_name": item.get("publisher_name"),
        "published_at": str(item.get("published_at") or "") or None,
        "original_url": item.get("original_url"),
        "original_title": item.get("original_title"),
        "verification_status": item.get("verification_status"),
        "source_label": item.get("source_label"),
        "source_label_text": {
            "OFFICIAL_GOVERNMENT": "Official Government Source",
            "VERIFIED_PUBLISHER": "Verified Publisher",
            "BUILDER_SUBMITTED": "Builder Submitted",
            "ZPC_COMMUNITY": "ZPC Community",
        }.get(item.get("source_label") or "", item.get("source_label")),
        "is_promotional": bool(item.get("is_promotional")),
        "is_featured": bool(item.get("is_featured")),
        "relevance_score": float(item.get("relevance_score") or 0),
        "read_more_label": "Read Full Update",
    }


class PulseQueryService:
    def __init__(self, repo: PulseRepository, settings: Settings):
        self.repo = repo
        self.settings = settings

    def list_feed(
        self,
        *,
        category: Optional[str] = None,
        city: Optional[str] = None,
        locality: Optional[str] = None,
        featured: Optional[bool] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        sort: str = "published_at_desc",
        page: int = 1,
        page_size: int = 20,
    ) -> dict:
        page = max(1, page)
        page_size = min(50, max(1, page_size))
        items, total = self.repo.query_items(
            published_only=True,
            category_slug=category,
            city=city,
            locality=locality,
            featured=featured,
            date_from=date_from,
            date_to=date_to,
            sort=sort,
            limit=page_size,
            offset=(page - 1) * page_size,
        )
        return {
            "title": "ZPC PROPERTY PULSE",
            "subtitle": "What's happening in real estate around you?",
            "items": [serialize_item(item) for item in items],
            "page": page,
            "page_size": page_size,
            "total": total,
            "sort": sort,
            "empty": total == 0,
        }

    def get_detail(self, item_id: str) -> Optional[dict]:
        item = self.repo.get_item(item_id)
        if not item or item.get("content_status") != "PUBLISHED":
            return None
        category = self.repo.category_by_id(item.get("category_id") or "") or {}
        item["category_slug"] = category.get("slug")
        item["category_name"] = category.get("name")
        item["category_icon"] = category.get("icon")
        payload = serialize_item(item)
        payload.update(
            {
                "original_summary": item.get("original_summary"),
                "why_it_matters": item.get("ai_insight"),
                "last_verified_at": str(item.get("last_verified_at") or "") or None,
            }
        )
        return payload
