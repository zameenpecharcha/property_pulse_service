from pathlib import Path

from app.adapters.official_listing import parse_s3waas_press_release
from app.adapters.rss import parse_feed
from app.services.ai_processor import PulseAiProcessor
from app.services.duplicates import find_duplicate
from app.settings import Settings
from app.utils import content_hash

FIXTURES = Path(__file__).parent / "fixtures"


def test_rss_adapter_parses_items_and_duplicate_urls():
    items = parse_feed((FIXTURES / "sample_rss.xml").read_text(encoding="utf-8"))
    assert len(items) == 2
    assert items[0].title.startswith("HMRL JMD")
    assert items[0].url.endswith("corridor-works/")
    assert items[0].published_at is not None


def test_official_listing_parser_reads_publication_date():
    html = (FIXTURES / "hyderabad_listing_sample.html").read_text(encoding="utf-8")
    items = parse_s3waas_press_release(html, "https://hyderabad.telangana.gov.in/whats-new/whats-new/")
    assert len(items) == 1
    assert "Land Acquisition" in items[0].title
    assert items[0].published_at is not None
    assert items[0].url.endswith("/notice/land-acquisition-thokatta/")


def test_duplicate_detection_by_url_and_title():
    existing = [
        {
            "id": "1",
            "original_url": "https://hmrl.co.in/hmrl-jmd-inspects-old-city-metro-corridor-works",
            "original_title": "HMRL JMD Inspects Old City Metro Corridor Works",
            "content_hash": content_hash("HMRL JMD Inspects Old City Metro Corridor Works", "Inspection", "https://hmrl.co.in/hmrl-jmd-inspects-old-city-metro-corridor-works"),
        }
    ]
    found = find_duplicate(
        original_url="https://hmrl.co.in/hmrl-jmd-inspects-old-city-metro-corridor-works/",
        title="HMRL JMD Inspects Old City Metro Corridor Works",
        summary="Inspection",
        existing=existing,
    )
    assert found is not None


def test_heuristic_ai_does_not_invent_prices():
    processor = PulseAiProcessor(Settings(llm_api_key=None))
    result = processor.process(
        {
            "original_title": "HMDA layout notification for Kokapet",
            "original_summary": "HMDA issued a layout planning notice for Kokapet.",
            "original_url": "https://www.hmda.gov.in/example",
            "publisher_name": "HMDA",
            "city": "Hyderabad",
        },
        default_category="government-land",
    )
    blob = f"{result['summary']} {result['why_it_matters']}".lower()
    assert "kokapet" in [x.lower() for x in result["localities"]]
    assert "guaranteed" not in blob
    assert "%" not in blob
    assert "price" not in blob
