"""Background ingestion. User feed requests never call this."""
from __future__ import annotations

from typing import Any, Dict, List

from app.adapters.base import RawItem
from app.adapters.registry import build_adapter
from app.localities import extract_localities
from app.repository import PulseRepository
from app.services.ai_processor import PulseAiProcessor
from app.services.duplicates import find_duplicate
from app.services.publication import decide_publication
from app.settings import Settings
from app.utils import canonicalize_url, content_hash, parse_datetime, slugify, utcnow


class IngestionService:
    def __init__(self, repo: PulseRepository, settings: Settings):
        self.repo = repo
        self.settings = settings
        self.ai = PulseAiProcessor(settings)

    def _internal_items(self, source: Dict[str, Any]) -> List[RawItem]:
        adapter_key = (source.get("configuration") or {}).get("adapter")
        items: List[RawItem] = []
        if adapter_key == "internal_community":
            posts = self.repo.community_posts(
                locality=None,
                city=source.get("city") or self.settings.default_city,
                limit=self.settings.max_items_per_fetch,
                offset=0,
            )
            for post in posts:
                title = (post.get("title") or post.get("content") or "").strip()
                if len(title) < 8:
                    continue
                items.append(
                    RawItem(
                        title=title[:240],
                        url=f"{self.settings.public_base_url}/posts/{post['id']}",
                        summary=(post.get("content") or "")[:420],
                        published_at=parse_datetime(post.get("created_at")),
                        author="ZPC Community",
                        extra={
                            "related_post_id": post.get("id"),
                            "localities": extract_localities(
                                f"{post.get('title') or ''} {post.get('content') or ''} {post.get('area') or ''} {post.get('sublocality') or ''}"
                            ),
                        },
                    )
                )
        elif adapter_key == "internal_projects":
            projects = self.repo.public_projects(
                locality=None,
                city=source.get("city") or self.settings.default_city,
                limit=self.settings.max_items_per_fetch,
            )
            for project in projects:
                title = f"{project.get('project_name')} by {project.get('organization_name')}"
                summary = project.get("description") or (
                    f"Public ZPC project listing for {project.get('project_name')}. "
                    "This is builder-provided information, not independent news."
                )
                items.append(
                    RawItem(
                        title=title,
                        url=f"{self.settings.public_base_url}/projects/{project['id']}",
                        summary=summary[:420],
                        published_at=parse_datetime(project.get("launch_date") or project.get("updated_at")),
                        author=project.get("organization_name"),
                        extra={
                            "related_project_id": project.get("id"),
                            "rera_number": project.get("rera_number"),
                            "localities": extract_localities(
                                f"{project.get('project_name') or ''} {project.get('area') or ''} {project.get('sublocality') or ''}"
                            ),
                        },
                    )
                )
        return items

    def sync_source(self, source_id: str, *, force: bool = False) -> Dict[str, Any]:
        source = self.repo.get_source(source_id)
        if not source:
            raise ValueError("Source not found")
        if not source.get("is_enabled") and not force:
            return {"status": "SKIPPED", "reason": "Source is disabled"}

        log_id = self.repo.insert_log(source_id)
        created = 0
        published = 0
        duplicates = 0
        errors = 0
        found = 0
        error_message = None
        try:
            adapter = build_adapter(source, self.settings)
            adapter_key = (source.get("configuration") or {}).get("adapter")
            if adapter_key in {"internal_community", "internal_projects"}:
                raw_items = self._internal_items(source)
            else:
                raw_items = adapter.fetch_updates()
            found = len(raw_items)
            existing = self.repo.list_recent_items_for_dedupe()
            default_category = None
            if source.get("category_id"):
                category = self.repo.category_by_id(source["category_id"])
                default_category = (category or {}).get("slug")
            for raw in raw_items:
                try:
                    normalized = adapter.normalize_item(raw)
                    if adapter_key in {"internal_community", "internal_projects"}:
                        normalized.original_url = raw.url
                        normalized.publisher_name = raw.author or source.get("source_name")
                    problem = adapter.validate_item(normalized)
                    if problem:
                        errors += 1
                        continue
                    duplicate = find_duplicate(
                        original_url=normalized.original_url,
                        title=normalized.original_title,
                        summary=normalized.original_summary,
                        existing=existing,
                    )
                    if duplicate:
                        duplicates += 1
                        continue
                    processed = self.ai.process(
                        {
                            "title": normalized.title,
                            "original_title": normalized.original_title,
                            "original_summary": normalized.original_summary,
                            "original_url": normalized.original_url,
                            "publisher_name": normalized.publisher_name,
                            "published_at": normalized.published_at,
                            "city": normalized.city,
                            "state": normalized.state,
                        },
                        default_category=default_category,
                    )
                    if raw.extra.get("localities"):
                        processed["localities"] = raw.extra["localities"]
                    category = self.repo.category_by_slug(processed.get("category_slug") or default_category or "")
                    config = source.get("configuration") or {}
                    source_label = config.get("source_label") or "OFFICIAL_GOVERNMENT"
                    is_promotional = bool(config.get("promotional") or source_label == "BUILDER_SUBMITTED")
                    headline = processed.get("headline") or normalized.title
                    summary = processed.get("summary") or normalized.original_summary
                    decision = decide_publication(
                        source=source,
                        original_url=normalized.original_url,
                        publisher_name=normalized.publisher_name,
                        published_at=normalized.published_at,
                        headline=headline,
                        original_title=normalized.original_title,
                        summary=summary,
                        original_summary=normalized.original_summary,
                        unsupported_claims=processed.get("unsupported_claims") or [],
                        is_promotional=is_promotional,
                        source_label=source_label,
                    )
                    canon = canonicalize_url(normalized.original_url)
                    item = self.repo.insert_item(
                        {
                            "category_id": (category or {}).get("id") or source.get("category_id"),
                            "source_id": source["id"],
                            "title": headline,
                            "slug": slugify(headline),
                            "original_url": canon,
                            "original_title": normalized.original_title,
                            "original_summary": normalized.original_summary,
                            "ai_summary": summary,
                            "ai_insight": processed.get("why_it_matters"),
                            "image_url": normalized.image_url,
                            "publisher_name": processed.get("publisher") or normalized.publisher_name,
                            "author_name": normalized.author_name,
                            "published_at": normalized.published_at,
                            "city": processed.get("city") or normalized.city,
                            "state": normalized.state,
                            "country": normalized.country,
                            "localities": processed.get("localities") or [],
                            "relevance_score": processed.get("relevance_score") or 0,
                            "verification_status": decision["verification_status"],
                            "content_status": decision["content_status"],
                            "content_type": "PROMOTIONAL" if is_promotional else "NEWS",
                            "language": normalized.language,
                            "source_label": source_label,
                            "is_promotional": is_promotional,
                            "content_hash": content_hash(normalized.original_title, normalized.original_summary, canon or ""),
                            "related_post_id": raw.extra.get("related_post_id"),
                            "related_project_id": raw.extra.get("related_project_id"),
                            "announcement_type": processed.get("announcement_type"),
                            "unsupported_claims": (processed.get("unsupported_claims") or []) + decision["failures"],
                        }
                    )
                    existing.append(item)
                    created += 1
                    if decision["content_status"] == "PUBLISHED":
                        published += 1
                except Exception:
                    errors += 1
            status = "SUCCESS" if errors == 0 else ("PARTIAL" if created or duplicates else "FAILED")
            self.repo.mark_source_fetch(source_id, success=errors == 0, error=None if errors == 0 else f"{errors} item errors")
        except Exception as exc:
            status = "FAILED"
            error_message = str(exc)
            self.repo.mark_source_fetch(source_id, success=False, error=error_message)
        self.repo.finish_log(
            log_id,
            status=status,
            items_found=found,
            items_created=created,
            duplicates_skipped=duplicates,
            errors=errors,
            error_message=error_message,
        )
        return {
            "status": status,
            "items_found": found,
            "items_created": created,
            "items_published": published,
            "duplicates_skipped": duplicates,
            "errors": errors,
            "error_message": error_message,
            "log_id": log_id,
            "synced_at": utcnow().isoformat(),
        }

    def publish_eligible_pending(self) -> Dict[str, Any]:
        published = 0
        held = 0
        for item in self.repo.list_pending_items():
            source = self.repo.get_source(item.get("source_id") or "") or {
                "source_type": item.get("source_type"),
                "configuration": item.get("source_configuration") or {},
            }
            decision = decide_publication(
                source=source,
                original_url=item.get("original_url"),
                publisher_name=item.get("publisher_name"),
                published_at=item.get("published_at"),
                headline=item.get("title") or "",
                original_title=item.get("original_title") or item.get("title") or "",
                summary=item.get("ai_summary") or "",
                original_summary=item.get("original_summary") or "",
                unsupported_claims=[
                    claim
                    for claim in (item.get("unsupported_claims") or [])
                    if "not configured" not in str(claim).lower()
                ],
                is_promotional=bool(item.get("is_promotional")),
                source_label=item.get("source_label") or "",
            )
            if decision["content_status"] == "PUBLISHED":
                self.repo.update_item(
                    str(item["id"]),
                    {
                        "content_status": "PUBLISHED",
                        "verification_status": decision["verification_status"],
                    },
                )
                published += 1
            else:
                held += 1
        return {"published": published, "held": held}

    def sync_due_sources(self) -> Dict[str, Any]:
        results = []
        now = utcnow()
        for source in self.repo.list_sources():
            if not source.get("is_enabled"):
                continue
            adapter_key = (source.get("configuration") or {}).get("adapter")
            if adapter_key in {"manual", "builder_submission"}:
                continue
            last = source.get("last_fetched_at")
            interval = int(source.get("fetch_interval_minutes") or 180)
            due = True
            if last:
                parsed = parse_datetime(last)
                if parsed:
                    due = (now - parsed).total_seconds() >= interval * 60
            if due:
                results.append({"source_id": source["id"], "source_name": source["source_name"], **self.sync_source(source["id"])})
        pending = self.publish_eligible_pending()
        return {"ran": len(results), "results": results, "pending_publication": pending}

    def validate_source(self, source_id: str) -> Dict[str, Any]:
        source = self.repo.get_source(source_id)
        if not source:
            raise ValueError("Source not found")
        adapter = build_adapter(source, self.settings)
        status = adapter.get_source_status()
        return {
            "ok": status.ok,
            "message": status.message,
            "items_preview": status.items_preview,
            "details": status.details,
        }
