"""Internal adapters read existing ZPC tables. They do not create duplicate social data."""
from __future__ import annotations

from typing import List

from app.adapters.base import RawItem, SourceAdapter, SourceStatus


class InternalCommunityAdapter(SourceAdapter):
    adapter_key = "internal_community"

    def fetch_updates(self) -> List[RawItem]:
        return []

    def get_source_status(self) -> SourceStatus:
        return SourceStatus(ok=True, message="Community Buzz reads post.posts at query time")


class InternalProjectsAdapter(SourceAdapter):
    adapter_key = "internal_projects"

    def fetch_updates(self) -> List[RawItem]:
        return []

    def get_source_status(self) -> SourceStatus:
        return SourceStatus(ok=True, message="Project launches read builder.projects at query time")


class BuilderSubmissionAdapter(SourceAdapter):
    adapter_key = "builder_submission"

    def fetch_updates(self) -> List[RawItem]:
        return []

    def get_source_status(self) -> SourceStatus:
        return SourceStatus(ok=True, message="Builder submissions arrive through the builder API")
