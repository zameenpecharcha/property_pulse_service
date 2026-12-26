"""Map source configuration to an adapter instance."""
from __future__ import annotations

from typing import Any, Dict

from app.adapters.api import OfficialApiAdapter
from app.adapters.base import SourceAdapter
from app.adapters.internal import (
    BuilderSubmissionAdapter,
    InternalCommunityAdapter,
    InternalProjectsAdapter,
)
from app.adapters.licensed_news import LicensedNewsAdapter
from app.adapters.manual import ManualAdapter
from app.adapters.official_listing import OfficialListingAdapter
from app.adapters.open_data import OpenDataAdapter
from app.adapters.rss import RssAdapter

ADAPTERS = {
    "rss": RssAdapter,
    "api": OfficialApiAdapter,
    "open_data": OpenDataAdapter,
    "manual": ManualAdapter,
    "licensed_news": LicensedNewsAdapter,
    "official_listing": OfficialListingAdapter,
    "internal_community": InternalCommunityAdapter,
    "internal_projects": InternalProjectsAdapter,
    "builder_submission": BuilderSubmissionAdapter,
}

TYPE_DEFAULTS = {
    "RSS": "rss",
    "API": "api",
    "OPEN_DATA": "open_data",
    "MANUAL": "manual",
    "LICENSED_NEWS": "licensed_news",
    "INTERNAL": "manual",
}


def build_adapter(source: Dict[str, Any], settings: Any) -> SourceAdapter:
    configuration = source.get("configuration") or {}
    key = configuration.get("adapter") or TYPE_DEFAULTS.get(source.get("source_type") or "", "manual")
    cls = ADAPTERS.get(key)
    if cls is None:
        raise ValueError(f"Unknown adapter: {key}")
    return cls(source, settings)
