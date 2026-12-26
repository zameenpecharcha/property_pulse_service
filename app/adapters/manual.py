"""Manual official announcements. Fetch returns nothing; admins create items."""
from __future__ import annotations

from typing import List

from app.adapters.base import RawItem, SourceAdapter, SourceStatus


class ManualAdapter(SourceAdapter):
    adapter_key = "manual"

    def fetch_updates(self) -> List[RawItem]:
        return []

    def get_source_status(self) -> SourceStatus:
        return SourceStatus(ok=True, message="Manual source; use admin item create", items_preview=0)
