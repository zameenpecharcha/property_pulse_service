"""AI classification and summaries with a conservative heuristic fallback."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional

import httpx

from app.localities import extract_localities
from app.settings import Settings
from app.utils import clamp_excerpt, strip_html

SYSTEM_PROMPT = """You classify official real-estate updates for ZPC Property Pulse.
Return JSON only with keys:
category_slug, headline, published_at, city, localities, publisher, summary, why_it_matters,
announcement_type, relevance_score, unsupported_claims.
Rules:
- Never invent government approvals, completion, prices, or appreciation.
- Never change the original meaning.
- Keep dates, amounts, locations, and project status exactly as sourced.
- If a fact is missing, leave it empty and add a note in unsupported_claims.
- summary must be 2 sentences max and must not copy a full article.
- why_it_matters must be buyer-relevant and must not promise returns.
"""

CATEGORY_KEYWORDS = {
    "government-land": ["hmda", "dtcp", "rera", "land acquisition", "layout", "zoning", "master plan", "g.o.", "notification", "auction"],
    "infrastructure": ["metro", "highway", "flyover", "orr", "rrr", "airport", "railway", "corridor", "road widening"],
    "locality-spotlight": ["locality", "school", "hospital", "amenity", "connectivity", "ward"],
    "market-watch": ["registration", "stamp", "market value", "guidance value", "rental"],
    "project-launches": ["launch", "rera registered", "possession", "township", "new project"],
    "community-buzz": ["discussion", "review", "buyers ask"],
}

FORBIDDEN_CLAIM_RE = re.compile(
    r"\b(guaranteed appreciation|will double|assured returns|definitely approved|already completed)\b",
    re.IGNORECASE,
)


def _heuristic(item: Dict[str, Any], default_category: Optional[str]) -> Dict[str, Any]:
    text = f"{item.get('original_title') or item.get('title') or ''} {item.get('original_summary') or ''}"
    lowered = text.lower()
    locked = default_category in {"community-buzz", "project-launches"}
    category = default_category or "government-land"
    if not locked:
        best = 0
        for slug, words in CATEGORY_KEYWORDS.items():
            score = sum(1 for word in words if word in lowered)
            if score > best:
                best = score
                category = slug
    localities = extract_localities(text)
    claims = []
    if FORBIDDEN_CLAIM_RE.search(text):
        claims.append("Source text contains a claim that must be reviewed before publication.")
    if not item.get("original_url"):
        claims.append("Original source URL is missing.")
    if not item.get("published_at"):
        claims.append("Original publication date is missing.")
    summary = clamp_excerpt(item.get("original_summary") or item.get("original_title") or "", 280)
    why = {
        "government-land": "This official land or planning update may affect permissions, layouts, or due diligence in the mentioned area.",
        "infrastructure": "Infrastructure progress can change commute times and access for nearby residential and commercial areas.",
        "locality-spotlight": "Local amenity or connectivity changes can affect day-to-day living in this locality.",
        "market-watch": "Use only the cited official figures. Guidance values are not the same as transaction prices.",
        "project-launches": "Treat builder announcements as promotional until RERA and project documents are independently checked.",
        "community-buzz": "This is a community discussion, not an official announcement.",
    }.get(category, "Read the original source before making a property decision.")
    return {
        "category_slug": category,
        "headline": strip_html(item.get("original_title") or item.get("title") or "")[:240],
        "published_at": item.get("published_at"),
        "city": item.get("city") or "Hyderabad",
        "localities": localities,
        "publisher": item.get("publisher_name"),
        "summary": summary,
        "why_it_matters": why,
        "announcement_type": category,
        "relevance_score": 0.55 + (0.1 if localities else 0) + (0.1 if item.get("original_url") else 0),
        "unsupported_claims": claims,
        "processor": "heuristic",
    }


def _extract_json(text: str) -> Dict[str, Any]:
    raw = (text or "").strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", raw, re.IGNORECASE)
    if fence:
        raw = fence.group(1).strip()
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    start, end = raw.find("{"), raw.rfind("}")
    if start >= 0 and end > start:
        data = json.loads(raw[start : end + 1])
        if isinstance(data, dict):
            return data
    raise ValueError("LLM response was not valid JSON")


class PulseAiProcessor:
    def __init__(self, settings: Settings):
        self.settings = settings

    def process(self, item: Dict[str, Any], default_category: Optional[str] = None) -> Dict[str, Any]:
        fallback = _heuristic(item, default_category)
        if not self.settings.llm_api_key:
            return fallback
        try:
            result = self._call_llm(item)
        except Exception:
            fallback["unsupported_claims"] = list(fallback.get("unsupported_claims") or []) + [
                "LLM processing failed; heuristic summary used."
            ]
            return fallback
        merged = {**fallback, **{k: v for k, v in result.items() if v not in (None, "", [])}}
        if default_category in {"community-buzz", "project-launches"}:
            merged["category_slug"] = default_category
        merged["processor"] = "llm"
        if FORBIDDEN_CLAIM_RE.search(f"{merged.get('summary')} {merged.get('why_it_matters')}"):
            merged["summary"] = fallback["summary"]
            merged["why_it_matters"] = fallback["why_it_matters"]
            merged["unsupported_claims"] = list(merged.get("unsupported_claims") or []) + [
                "AI output contained a prohibited claim and was replaced with a source excerpt."
            ]
        merged["headline"] = fallback["headline"] if not merged.get("headline") else merged["headline"]
        return merged

    def _call_llm(self, item: Dict[str, Any]) -> Dict[str, Any]:
        body = {
            "model": self.settings.llm_model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "title": item.get("original_title") or item.get("title"),
                            "summary": clamp_excerpt(item.get("original_summary") or "", 800),
                            "url": item.get("original_url"),
                            "publisher": item.get("publisher_name"),
                            "published_at": str(item.get("published_at") or ""),
                            "city": item.get("city"),
                            "state": item.get("state"),
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
        }
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        with httpx.Client(timeout=self.settings.llm_timeout_seconds) as client:
            response = client.post(f"{self.settings.llm_base_url}/chat/completions", headers=headers, json=body)
        if response.status_code >= 400:
            raise RuntimeError(f"LLM request failed with status {response.status_code}")
        content = response.json()["choices"][0]["message"]["content"]
        return _extract_json(content)
