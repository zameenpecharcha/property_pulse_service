from pathlib import Path

from app.db import get_engine
from app.deps import settings
from app.repository import PulseRepository
from app.services.ingestion import IngestionService
from app.services.publication import decide_publication

FIXTURES = Path(__file__).parent / "fixtures"


def _repo():
    return PulseRepository(get_engine(settings()))


def _ingest():
    return IngestionService(_repo(), settings())


def test_health_and_empty_feed(client):
    health = client.get("/health")
    assert health.status_code == 200
    feed = client.get("/api/v1/property-pulse")
    assert feed.status_code == 200
    body = feed.json()
    assert body["title"] == "ZPC PROPERTY PULSE"
    assert "items" in body
    assert client.get("/api/v1/admin/property-pulse/sources").status_code == 404
    assert client.get("/api/v1/property-pulse/categories").status_code == 404
    assert client.get("/api/v1/property-pulse/community-buzz").status_code == 404


def test_rss_ingestion_publishes_trusted_official_items(client, monkeypatch):
    xml = (FIXTURES / "sample_rss.xml").read_text(encoding="utf-8")
    monkeypatch.setattr("app.adapters.rss.fetch_text", lambda *args, **kwargs: xml)
    hmrl = next(source for source in _repo().list_sources() if source["source_name"] == "Hyderabad Metro Rail")
    first = _ingest().sync_source(hmrl["id"], force=True)
    assert first["items_created"] == 1
    assert first["duplicates_skipped"] == 1
    assert first["items_published"] == 1
    second = _ingest().sync_source(hmrl["id"], force=True)
    assert second["items_created"] == 0
    feed = client.get("/api/v1/property-pulse?category=infrastructure")
    assert feed.status_code == 200
    assert feed.json()["total"] >= 1
    item = feed.json()["items"][0]
    assert item["original_url"]
    assert item["publisher_name"]
    detail = client.get(f"/api/v1/property-pulse/{item['id']}")
    assert detail.status_code == 200
    assert detail.json()["original_url"] == item["original_url"]


def test_feed_filters_pagination_and_sort(client):
    repo = _repo()
    category = repo.category_by_slug("locality-spotlight")
    for index in range(3):
        repo.insert_item(
            {
                "category_id": category["id"],
                "title": f"Tellapur civic update {index} with enough title",
                "slug": f"tellapur-civic-update-{index}",
                "original_url": f"https://www.ghmc.gov.in/example-{index}",
                "original_title": f"Tellapur civic update {index} with enough title",
                "original_summary": "Official civic update for Tellapur.",
                "ai_summary": "Official civic update for Tellapur.",
                "publisher_name": "GHMC",
                "published_at": f"2026-12-2{index}T10:00:00+00:00",
                "city": "Hyderabad",
                "state": "Telangana",
                "localities": ["Tellapur"],
                "content_status": "PUBLISHED",
                "verification_status": "SOURCE_VERIFIED",
                "source_label": "OFFICIAL_GOVERNMENT",
            }
        )
    page = client.get("/api/v1/property-pulse?locality=Tellapur&page=1&page_size=2&sort=published_at_asc")
    assert page.status_code == 200
    body = page.json()
    assert len(body["items"]) == 2
    assert body["total"] == 3
    city = client.get("/api/v1/property-pulse?city=Hyderabad&category=locality-spotlight")
    assert city.json()["total"] == 3
    featured = client.get("/api/v1/property-pulse?featured=true")
    assert featured.status_code == 200
    dated = client.get("/api/v1/property-pulse?date_from=2026-12-21&date_to=2026-12-22")
    assert dated.json()["total"] >= 1


def test_community_and_projects_use_the_same_feed(client):
    community = next(source for source in _repo().list_sources() if source["source_name"] == "ZPC Community")
    projects = next(source for source in _repo().list_sources() if source["source_name"] == "ZPC Builder Projects")
    community_result = _ingest().sync_source(community["id"], force=True)
    project_result = _ingest().sync_source(projects["id"], force=True)
    assert community_result["items_created"] >= 1
    assert project_result["items_created"] >= 1
    buzz = client.get("/api/v1/property-pulse?category=community-buzz")
    launches = client.get("/api/v1/property-pulse?category=project-launches")
    assert buzz.json()["total"] >= 1
    assert buzz.json()["items"][0]["source_label"] == "ZPC_COMMUNITY"
    assert launches.json()["total"] >= 1
    assert launches.json()["items"][0]["is_promotional"] is True
    assert launches.json()["items"][0]["source_label"] == "BUILDER_SUBMITTED"


def test_untrusted_or_incomplete_items_are_not_published():
    source = {
        "source_type": "RSS",
        "configuration": {"trusted_official": False, "auto_publish": True},
    }
    decision = decide_publication(
        source=source,
        original_url="https://example.com/story",
        publisher_name="Unknown",
        published_at="2026-12-20",
        headline="Metro update",
        original_title="Metro update",
        summary="Official metro update.",
        original_summary="Official metro update.",
        unsupported_claims=[],
        is_promotional=False,
        source_label="VERIFIED_PUBLISHER",
    )
    assert decision["content_status"] != "PUBLISHED"
    missing = decide_publication(
        source={"source_type": "RSS", "configuration": {"trusted_official": True, "auto_publish": True}},
        original_url=None,
        publisher_name="HMRL",
        published_at="2026-12-20",
        headline="Metro update",
        original_title="Metro update",
        summary="Official metro update.",
        original_summary="Official metro update.",
        unsupported_claims=[],
        is_promotional=False,
        source_label="OFFICIAL_GOVERNMENT",
    )
    assert missing["content_status"] != "PUBLISHED"
