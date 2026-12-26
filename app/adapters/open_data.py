"""Telangana / CKAN-DKAN open data adapter. Disabled until dataset IDs are configured."""
from __future__ import annotations

import json
from typing import List

from app.adapters.base import RawItem, SourceAdapter, SourceStatus
from app.http_client import FetchError, fetch_text
from app.utils import parse_datetime


class OpenDataAdapter(SourceAdapter):
    adapter_key = "open_data"

    def fetch_updates(self) -> List[RawItem]:
        dataset_ids = self.configuration.get("dataset_ids") or []
        if not dataset_ids:
            return []
        items: List[RawItem] = []
        for dataset_id in dataset_ids[: self.settings.max_items_per_fetch]:
            url = f"https://data.telangana.gov.in/api/1/metastore/schemas/dataset/items/{dataset_id}"
            payload = json.loads(fetch_text(url, self.settings, accept="application/json"))
            title = str(payload.get("title") or payload.get("name") or "").strip()
            if not title:
                continue
            items.append(
                RawItem(
                    title=title,
                    url=f"https://data.telangana.gov.in/dataset/{dataset_id}",
                    summary=str(payload.get("description") or "")[:420],
                    published_at=parse_datetime(payload.get("modified") or payload.get("issued")),
                    extra={"dataset_id": dataset_id, "license": payload.get("license")},
                )
            )
        return items

    def get_source_status(self) -> SourceStatus:
        catalog = self.configuration.get("catalog_url") or self.source.get("source_url")
        try:
            fetch_text(catalog, self.settings, accept="application/json")
            dataset_ids = self.configuration.get("dataset_ids") or []
            return SourceStatus(
                ok=True,
                message="Open data endpoint reachable" if dataset_ids else "Reachable, but no dataset_ids configured",
                items_preview=len(dataset_ids),
            )
        except (FetchError, json.JSONDecodeError) as exc:
            return SourceStatus(ok=False, message=str(exc))
