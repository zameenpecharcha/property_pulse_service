"""Licensed news adapter. Refuses to run without a configured license key."""
from __future__ import annotations

from typing import List

from app.adapters.api import OfficialApiAdapter
from app.adapters.base import RawItem, SourceAdapter, SourceStatus


class LicensedNewsAdapter(OfficialApiAdapter):
    adapter_key = "licensed_news"

    def fetch_updates(self) -> List[RawItem]:
        if not self.settings.licensed_news_api_key or not self.settings.licensed_news_api_base_url:
            return []
        self.configuration = {
            **self.configuration,
            "endpoint": self.configuration.get("endpoint") or self.settings.licensed_news_api_base_url,
        }
        return super().fetch_updates()

    def get_source_status(self) -> SourceStatus:
        if not self.settings.licensed_news_api_key:
            return SourceStatus(ok=False, message="LICENSED_NEWS_API_KEY is not configured")
        return super().get_source_status()
