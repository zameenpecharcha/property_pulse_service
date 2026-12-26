"""Idempotent seed data for categories, Hyderabad geography, and official sources."""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.db import is_sqlite, pulse_table
from app.localities import HYDERABAD_LOCALITIES, NEARBY, slugify
from app.utils import json_dumps, new_id, utcnow

CATEGORIES = [
    ("Government & Land Updates", "government-land", "HMDA, DTCP, RERA, land acquisition, zoning, and municipal policy.", "account_balance", 1),
    ("Infrastructure & Development", "infrastructure", "Metro, roads, ORR/RRR, airports, railways, and civic infrastructure.", "commute", 2),
    ("Locality Spotlight", "locality-spotlight", "Area development, amenities, connectivity, and locality profiles.", "location_city", 3),
    ("Market Watch", "market-watch", "Official registration statistics and sourced market reports.", "query_stats", 4),
    ("New Project Launches", "project-launches", "Builder announcements and public ZPC projects. Promotional content is labelled.", "apartment", 5),
    ("Community Buzz", "community-buzz", "Useful discussions from the existing ZPC social feed.", "forum", 6),
]


def _now(engine: Engine):
    return utcnow().isoformat() if is_sqlite(engine) else utcnow()


def _sources(category_ids: dict[str, str]) -> list[dict]:
    return [
        {
            "source_name": "HMDA",
            "source_url": "https://www.hmda.gov.in/",
            "source_type": "RSS",
            "category_id": category_ids["government-land"],
            "is_enabled": True,
            "fetch_interval_minutes": 180,
            "terms_url": "https://www.hmda.gov.in/",
            "license_information": "Official HMDA WordPress RSS. Store title, excerpt, date, and original URL only.",
            "configuration": {
                "adapter": "rss",
                "feed_url": "https://www.hmda.gov.in/feed/",
                "auto_publish": True,
                "trusted_official": True,
                "allow_images": False,
                "source_label": "OFFICIAL_GOVERNMENT",
                "notes": "RSS verified 2026-12-25. Feed existed but contained no items.",
            },
        },
        {
            "source_name": "Telangana RERA",
            "source_url": "https://rera.telangana.gov.in/",
            "source_type": "MANUAL",
            "category_id": category_ids["government-land"],
            "is_enabled": False,
            "fetch_interval_minutes": 360,
            "terms_url": "https://rera.telangana.gov.in/",
            "license_information": "No official RSS or public API. Use manual entry or an approved listing connector after admin test. Do not use third-party scrapers.",
            "configuration": {
                "adapter": "manual",
                "registry_url": "https://rera.telangana.gov.in/SearchRegistryInfo",
                "auto_publish": False,
                "trusted_official": True,
                "source_label": "OFFICIAL_GOVERNMENT",
            },
        },
        {
            "source_name": "Hyderabad Metro Rail",
            "source_url": "https://hmrl.co.in/",
            "source_type": "RSS",
            "category_id": category_ids["infrastructure"],
            "is_enabled": True,
            "fetch_interval_minutes": 180,
            "terms_url": "https://hmrl.co.in/",
            "license_information": "Official HMRL WordPress RSS. Store title, excerpt, date, and original URL only.",
            "configuration": {
                "adapter": "rss",
                "feed_url": "https://hmrl.co.in/feed/",
                "auto_publish": True,
                "trusted_official": True,
                "allow_images": False,
                "source_label": "OFFICIAL_GOVERNMENT",
            },
        },
        {
            "source_name": "Hyderabad District",
            "source_url": "https://hyderabad.telangana.gov.in/whats-new/whats-new/",
            "source_type": "MANUAL",
            "category_id": category_ids["government-land"],
            "is_enabled": True,
            "fetch_interval_minutes": 360,
            "terms_url": "https://hyderabad.telangana.gov.in/",
            "license_information": "Official district notices. RSS URL advertised by the page returned HTTP 500 on 2026-12-25. Conservative listing fetch stores title, excerpt, date, and original URL only.",
            "configuration": {
                "adapter": "official_listing",
                "listing_url": "https://hyderabad.telangana.gov.in/whats-new/whats-new/",
                "parser": "s3waas_press_release",
                "auto_publish": True,
                "trusted_official": True,
                "allow_images": False,
                "source_label": "OFFICIAL_GOVERNMENT",
                "relevance_keywords": ["land", "acquisition", "layout", "road", "metro", "property", "rera", "hmda"],
            },
        },
        {
            "source_name": "Telangana Open Data",
            "source_url": "https://data.telangana.gov.in/",
            "source_type": "OPEN_DATA",
            "category_id": category_ids["market-watch"],
            "is_enabled": False,
            "fetch_interval_minutes": 1440,
            "terms_url": "https://it.telangana.gov.in/initiatives/open-data/",
            "license_information": "Telangana Open Data Policy 2016. Confirm dataset licence and IDs before enabling.",
            "configuration": {
                "adapter": "open_data",
                "catalog_url": "https://data.telangana.gov.in/api/1/metastore/schemas/dataset/items",
                "dataset_ids": [],
                "auto_publish": False,
                "source_label": "OFFICIAL_GOVERNMENT",
            },
        },
        {
            "source_name": "Telangana Registration and Stamps",
            "source_url": "https://registration.telangana.gov.in/",
            "source_type": "MANUAL",
            "category_id": category_ids["market-watch"],
            "is_enabled": False,
            "fetch_interval_minutes": 1440,
            "terms_url": "https://registration.telangana.gov.in/",
            "license_information": "Official department site. No RSS. Market values and registration counts must be entered or fetched only after terms review. Guidance values are not transaction prices.",
            "configuration": {
                "adapter": "manual",
                "auto_publish": False,
                "trusted_official": True,
                "source_label": "OFFICIAL_GOVERNMENT",
            },
        },
        {
            "source_name": "Telangana eProcurement",
            "source_url": "https://eprocurement.telangana.gov.in/",
            "source_type": "MANUAL",
            "category_id": category_ids["infrastructure"],
            "is_enabled": False,
            "fetch_interval_minutes": 720,
            "terms_url": "https://eprocurement.telangana.gov.in/",
            "license_information": "Tender portal. No public RSS/API confirmed. Manual official notices only.",
            "configuration": {
                "adapter": "manual",
                "auto_publish": False,
                "source_label": "OFFICIAL_GOVERNMENT",
            },
        },
        {
            "source_name": "GHMC",
            "source_url": "https://www.ghmc.gov.in/",
            "source_type": "MANUAL",
            "category_id": category_ids["government-land"],
            "is_enabled": False,
            "fetch_interval_minutes": 360,
            "terms_url": "https://www.ghmc.gov.in/",
            "license_information": "Announcements page exists. RSS not confirmed. Enable listing adapter only after admin test.",
            "configuration": {
                "adapter": "official_listing",
                "listing_url": "https://www.ghmc.gov.in/Announcementslist.aspx",
                "parser": "generic_links",
                "auto_publish": False,
                "trusted_official": True,
                "source_label": "OFFICIAL_GOVERNMENT",
            },
        },
        {
            "source_name": "DTCP Telangana",
            "source_url": "https://dtcp.telangana.gov.in/",
            "source_type": "MANUAL",
            "category_id": category_ids["government-land"],
            "is_enabled": False,
            "fetch_interval_minutes": 720,
            "terms_url": "https://dtcp.telangana.gov.in/",
            "license_information": "Site timed out during 2026-12-25 inspection. Keep manual until endpoint is verified.",
            "configuration": {
                "adapter": "manual",
                "auto_publish": False,
                "source_label": "OFFICIAL_GOVERNMENT",
            },
        },
        {
            "source_name": "ZPC Community",
            "source_url": "https://zpc.co.in/",
            "source_type": "INTERNAL",
            "category_id": category_ids["community-buzz"],
            "is_enabled": True,
            "fetch_interval_minutes": 60,
            "license_information": "Reads existing post.posts. Does not create a second social system.",
            "configuration": {
                "adapter": "internal_community",
                "auto_publish": True,
                "trusted_internal": True,
                "source_label": "ZPC_COMMUNITY",
            },
        },
        {
            "source_name": "ZPC Builder Projects",
            "source_url": "https://zpc.co.in/",
            "source_type": "INTERNAL",
            "category_id": category_ids["project-launches"],
            "is_enabled": True,
            "fetch_interval_minutes": 180,
            "license_information": "Reads public builder.projects. Builder submissions are promotional.",
            "configuration": {
                "adapter": "internal_projects",
                "auto_publish": True,
                "trusted_internal": True,
                "source_label": "BUILDER_SUBMITTED",
                "promotional": True,
            },
        },
        {
            "source_name": "Licensed News API",
            "source_url": "https://example.invalid/licensed-news",
            "source_type": "LICENSED_NEWS",
            "category_id": category_ids["locality-spotlight"],
            "is_enabled": False,
            "fetch_interval_minutes": 180,
            "license_information": "Disabled until a licensed provider and API key are configured. Unlicensed news is never auto-published.",
            "configuration": {
                "adapter": "licensed_news",
                "api_key_env": "LICENSED_NEWS_API_KEY",
                "auto_publish": False,
                "source_label": "VERIFIED_PUBLISHER",
            },
        },
    ]


def seed_all(engine: Engine) -> None:
    now = _now(engine)
    cat_table = pulse_table(engine, "categories")
    src_table = pulse_table(engine, "sources")
    region_table = pulse_table(engine, "regions")
    loc_table = pulse_table(engine, "localities")

    with engine.begin() as conn:
        existing = {
            row["slug"]: row["id"]
            for row in conn.execute(text(f"SELECT id, slug FROM {cat_table}")).mappings()
        }
        for name, slug, description, icon, order in CATEGORIES:
            if slug in existing:
                continue
            cat_id = new_id()
            conn.execute(
                text(
                    f"""
                    INSERT INTO {cat_table}
                    (id, name, slug, description, icon, is_active, display_order, created_at, updated_at)
                    VALUES (:id, :name, :slug, :description, :icon, :is_active, :display_order, :created_at, :updated_at)
                    """
                ),
                {
                    "id": cat_id,
                    "name": name,
                    "slug": slug,
                    "description": description,
                    "icon": icon,
                    "is_active": True if not is_sqlite(engine) else 1,
                    "display_order": order,
                    "created_at": now,
                    "updated_at": now,
                },
            )
            existing[slug] = cat_id

        region = conn.execute(
            text(f"SELECT id FROM {region_table} WHERE city = :city AND state = :state"),
            {"city": "Hyderabad", "state": "Telangana"},
        ).mappings().first()
        if not region:
            region_id = new_id()
            conn.execute(
                text(
                    f"""
                    INSERT INTO {region_table}
                    (id, city, state, country, is_active, display_order, created_at, updated_at)
                    VALUES (:id, :city, :state, :country, :is_active, 1, :created_at, :updated_at)
                    """
                ),
                {
                    "id": region_id,
                    "city": "Hyderabad",
                    "state": "Telangana",
                    "country": "India",
                    "is_active": True if not is_sqlite(engine) else 1,
                    "created_at": now,
                    "updated_at": now,
                },
            )
        else:
            region_id = region["id"]

        existing_localities = {
            row["slug"]
            for row in conn.execute(
                text(f"SELECT slug FROM {loc_table} WHERE region_id = :region_id"),
                {"region_id": region_id},
            ).mappings()
        }
        for name in HYDERABAD_LOCALITIES:
            slug = slugify(name)
            if slug in existing_localities:
                continue
            conn.execute(
                text(
                    f"""
                    INSERT INTO {loc_table}
                    (id, region_id, name, slug, nearby_slugs, is_active, created_at, updated_at)
                    VALUES (:id, :region_id, :name, :slug, :nearby_slugs, :is_active, :created_at, :updated_at)
                    """
                ),
                {
                    "id": new_id(),
                    "region_id": region_id,
                    "name": name,
                    "slug": slug,
                    "nearby_slugs": json_dumps(NEARBY.get(slug, [])),
                    "is_active": True if not is_sqlite(engine) else 1,
                    "created_at": now,
                    "updated_at": now,
                },
            )

        existing_sources = {
            row["source_name"]: row["id"]
            for row in conn.execute(text(f"SELECT id, source_name FROM {src_table}")).mappings()
        }
        for source in _sources(existing):
            if source["source_name"] in existing_sources:
                conn.execute(
                    text(
                        f"""
                        UPDATE {src_table}
                        SET source_url = :source_url,
                            source_type = :source_type,
                            category_id = :category_id,
                            fetch_interval_minutes = :fetch_interval_minutes,
                            configuration = :configuration,
                            terms_url = :terms_url,
                            license_information = :license_information,
                            is_enabled = :is_enabled,
                            updated_at = :updated_at
                        WHERE id = :id
                        """
                    ),
                    {
                        "id": existing_sources[source["source_name"]],
                        "source_url": source["source_url"],
                        "source_type": source["source_type"],
                        "category_id": source["category_id"],
                        "fetch_interval_minutes": source["fetch_interval_minutes"],
                        "configuration": json_dumps(source["configuration"]),
                        "terms_url": source.get("terms_url"),
                        "license_information": source.get("license_information"),
                        "is_enabled": source["is_enabled"] if not is_sqlite(engine) else int(source["is_enabled"]),
                        "updated_at": now,
                    },
                )
                continue
            conn.execute(
                text(
                    f"""
                    INSERT INTO {src_table}
                    (id, source_name, source_url, source_type, category_id, city, state, country,
                     fetch_interval_minutes, configuration, terms_url, license_information, is_enabled,
                     created_at, updated_at)
                    VALUES
                    (:id, :source_name, :source_url, :source_type, :category_id, :city, :state, :country,
                     :fetch_interval_minutes, :configuration, :terms_url, :license_information, :is_enabled,
                     :created_at, :updated_at)
                    """
                ),
                {
                    "id": new_id(),
                    "source_name": source["source_name"],
                    "source_url": source["source_url"],
                    "source_type": source["source_type"],
                    "category_id": source["category_id"],
                    "city": "Hyderabad",
                    "state": "Telangana",
                    "country": "India",
                    "fetch_interval_minutes": source["fetch_interval_minutes"],
                    "configuration": json_dumps(source["configuration"]),
                    "terms_url": source.get("terms_url"),
                    "license_information": source.get("license_information"),
                    "is_enabled": source["is_enabled"] if not is_sqlite(engine) else int(source["is_enabled"]),
                    "created_at": now,
                    "updated_at": now,
                },
            )
