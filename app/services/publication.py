"""Publication eligibility for automated release. No admin review queue."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.services.duplicates import title_similarity

BLOCKING_CLAIM_MARKERS = (
    "unverifiable",
    "missing",
    "prohibited claim",
    "must be reviewed",
    "changes the original meaning",
)


def meaning_preserved(original_title: str, headline: str, original_summary: str, summary: str) -> bool:
    title_ok = title_similarity(original_title or "", headline or original_title or "") >= 0.35
    if not original_summary:
        return title_ok
    summary_ok = title_similarity(original_summary, summary or original_summary) >= 0.18
    return title_ok and summary_ok


def eligibility_failures(
    *,
    source: Dict[str, Any],
    original_url: Optional[str],
    publisher_name: Optional[str],
    published_at: Any,
    headline: str,
    original_title: str,
    summary: str,
    original_summary: str,
    unsupported_claims: List[str],
    is_promotional: bool,
    source_label: str,
) -> List[str]:
    failures: List[str] = []
    config = source.get("configuration") or {}
    if not original_url:
        failures.append("Original source URL is missing.")
    if not publisher_name:
        failures.append("Publisher is missing.")
    if not published_at:
        failures.append("Original publication date is missing.")
    if not meaning_preserved(original_title, headline, original_summary, summary):
        failures.append("AI-generated content changes the original meaning.")
    for claim in unsupported_claims or []:
        lowered = str(claim).lower()
        if any(marker in lowered for marker in BLOCKING_CLAIM_MARKERS):
            failures.append(str(claim))
    if is_promotional and source_label != "BUILDER_SUBMITTED":
        failures.append("Promotional content must be labelled as builder-submitted.")
    if source_label == "BUILDER_SUBMITTED" and not is_promotional:
        failures.append("Builder content cannot be published as independent news.")
    if source.get("source_type") == "LICENSED_NEWS" and not config.get("licensed"):
        failures.append("Unlicensed news cannot be published.")
    trusted = bool(config.get("trusted_official") or config.get("trusted_internal"))
    if not trusted:
        failures.append("Source is not configured as trusted.")
    if not config.get("auto_publish"):
        failures.append("Source is not configured for automatic publication.")
    return failures


def decide_publication(**kwargs: Any) -> Dict[str, Any]:
    failures = eligibility_failures(**kwargs)
    if failures:
        return {
            "content_status": "PENDING_REVIEW",
            "verification_status": "UNVERIFIED",
            "failures": failures,
        }
    trusted_official = bool((kwargs["source"].get("configuration") or {}).get("trusted_official"))
    return {
        "content_status": "PUBLISHED",
        "verification_status": "SOURCE_VERIFIED" if trusted_official else "EDITOR_APPROVED",
        "failures": [],
    }
