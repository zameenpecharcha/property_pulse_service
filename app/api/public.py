"""Public Property Pulse feed APIs."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from app.deps import repo, settings
from app.services.pulse import PulseQueryService

router = APIRouter(tags=["property-pulse"])

ALLOWED_SORTS = {"published_at_desc", "published_at_asc", "relevance"}


def _query() -> PulseQueryService:
    return PulseQueryService(repo(), settings())


@router.get("/api/v1/property-pulse")
def list_pulse(
    category: Optional[str] = None,
    city: Optional[str] = None,
    locality: Optional[str] = None,
    featured: Optional[bool] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    sort: str = Query("published_at_desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
):
    if sort not in ALLOWED_SORTS:
        raise HTTPException(status_code=400, detail="sort must be published_at_desc, published_at_asc, or relevance")
    return _query().list_feed(
        category=category,
        city=city,
        locality=locality,
        featured=featured,
        date_from=date_from,
        date_to=date_to,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/api/v1/property-pulse/{item_id}")
def get_item(item_id: str):
    detail = _query().get_detail(item_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Property Pulse item not found")
    return detail
