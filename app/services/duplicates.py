"""Duplicate detection by canonical URL, content hash, and similar titles."""
from __future__ import annotations

from typing import Iterable, Optional

from app.utils import canonicalize_url, content_hash, normalize_text


def title_similarity(left: str, right: str) -> float:
    a = set(normalize_text(left).split())
    b = set(normalize_text(right).split())
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def find_duplicate(
    *,
    original_url: Optional[str],
    title: str,
    summary: str,
    existing: Iterable[dict],
) -> Optional[dict]:
    canon = canonicalize_url(original_url)
    hashed = content_hash(title, summary, canon or "")
    for row in existing:
        if canon and canonicalize_url(row.get("original_url")) == canon:
            return row
        if row.get("content_hash") and row.get("content_hash") == hashed:
            return row
        if title_similarity(title, row.get("original_title") or row.get("title") or "") >= 0.86:
            return row
    return None
