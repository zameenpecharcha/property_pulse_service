"""SQLite schema used by unit tests. Production uses PostgreSQL migrations."""
from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.engine import Engine

STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS categories (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        slug TEXT NOT NULL UNIQUE,
        description TEXT,
        icon TEXT,
        is_active INTEGER NOT NULL DEFAULT 1,
        display_order INTEGER NOT NULL DEFAULT 0,
        created_at TEXT,
        updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sources (
        id TEXT PRIMARY KEY,
        source_name TEXT NOT NULL,
        source_url TEXT NOT NULL,
        source_type TEXT NOT NULL,
        category_id TEXT,
        city TEXT,
        state TEXT,
        country TEXT NOT NULL DEFAULT 'India',
        fetch_interval_minutes INTEGER NOT NULL DEFAULT 180,
        last_fetched_at TEXT,
        last_success_at TEXT,
        last_error TEXT,
        configuration TEXT NOT NULL DEFAULT '{}',
        terms_url TEXT,
        license_information TEXT,
        is_enabled INTEGER NOT NULL DEFAULT 0,
        created_at TEXT,
        updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS items (
        id TEXT PRIMARY KEY,
        category_id TEXT,
        source_id TEXT,
        title TEXT NOT NULL,
        slug TEXT NOT NULL UNIQUE,
        original_url TEXT UNIQUE,
        original_title TEXT,
        original_summary TEXT,
        ai_summary TEXT,
        ai_insight TEXT,
        image_url TEXT,
        publisher_name TEXT,
        author_name TEXT,
        published_at TEXT,
        fetched_at TEXT,
        last_verified_at TEXT,
        city TEXT,
        state TEXT,
        country TEXT NOT NULL DEFAULT 'India',
        localities TEXT NOT NULL DEFAULT '[]',
        relevance_score REAL NOT NULL DEFAULT 0,
        verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
        content_status TEXT NOT NULL DEFAULT 'PENDING_REVIEW',
        is_featured INTEGER NOT NULL DEFAULT 0,
        content_type TEXT NOT NULL DEFAULT 'NEWS',
        language TEXT NOT NULL DEFAULT 'en',
        source_label TEXT NOT NULL DEFAULT 'VERIFIED_PUBLISHER',
        is_promotional INTEGER NOT NULL DEFAULT 0,
        content_hash TEXT UNIQUE,
        related_post_id TEXT,
        related_project_id TEXT,
        announcement_type TEXT,
        unsupported_claims TEXT NOT NULL DEFAULT '[]',
        duplicate_of_id TEXT,
        submitted_by TEXT,
        approved_by TEXT,
        approved_at TEXT,
        published_by TEXT,
        zpc_published_at TEXT,
        rejection_reason TEXT,
        created_at TEXT,
        updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS item_locations (
        id TEXT PRIMARY KEY,
        pulse_item_id TEXT NOT NULL,
        location_id TEXT,
        locality_name TEXT,
        city TEXT,
        state TEXT,
        relevance_type TEXT NOT NULL DEFAULT 'MENTIONED',
        created_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ingestion_logs (
        id TEXT PRIMARY KEY,
        source_id TEXT,
        started_at TEXT,
        completed_at TEXT,
        status TEXT NOT NULL DEFAULT 'RUNNING',
        items_found INTEGER NOT NULL DEFAULT 0,
        items_created INTEGER NOT NULL DEFAULT 0,
        duplicates_skipped INTEGER NOT NULL DEFAULT 0,
        errors INTEGER NOT NULL DEFAULT 0,
        error_message TEXT,
        created_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_preferences (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL UNIQUE,
        preferred_city TEXT,
        preferred_state TEXT,
        preferred_localities TEXT NOT NULL DEFAULT '[]',
        followed_categories TEXT NOT NULL DEFAULT '[]',
        notifications_enabled INTEGER NOT NULL DEFAULT 0,
        created_at TEXT,
        updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS item_engagement (
        id TEXT PRIMARY KEY,
        pulse_item_id TEXT NOT NULL,
        user_id TEXT NOT NULL,
        action_type TEXT NOT NULL,
        created_at TEXT,
        UNIQUE (pulse_item_id, user_id, action_type)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS market_stats (
        id TEXT PRIMARY KEY,
        source_id TEXT,
        source_name TEXT NOT NULL,
        source_url TEXT,
        metric TEXT NOT NULL,
        metric_kind TEXT NOT NULL DEFAULT 'OFFICIAL_STATISTIC',
        value_numeric REAL,
        value_text TEXT,
        unit TEXT,
        geography TEXT NOT NULL,
        city TEXT,
        state TEXT,
        locality TEXT,
        reporting_period_start TEXT,
        reporting_period_end TEXT,
        methodology TEXT NOT NULL,
        data_as_of TEXT NOT NULL,
        notes TEXT,
        content_status TEXT NOT NULL DEFAULT 'PUBLISHED',
        created_at TEXT,
        updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS audit_events (
        id TEXT PRIMARY KEY,
        pulse_item_id TEXT,
        actor_user_id TEXT,
        action TEXT NOT NULL,
        details TEXT NOT NULL DEFAULT '{}',
        created_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS regions (
        id TEXT PRIMARY KEY,
        city TEXT NOT NULL,
        state TEXT NOT NULL,
        country TEXT NOT NULL DEFAULT 'India',
        is_active INTEGER NOT NULL DEFAULT 1,
        display_order INTEGER NOT NULL DEFAULT 0,
        created_at TEXT,
        updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS localities (
        id TEXT PRIMARY KEY,
        region_id TEXT NOT NULL,
        name TEXT NOT NULL,
        slug TEXT NOT NULL,
        nearby_slugs TEXT NOT NULL DEFAULT '[]',
        is_active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT,
        updated_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        role TEXT NOT NULL DEFAULT 'USER',
        location_id TEXT,
        first_name TEXT,
        last_name TEXT,
        is_active INTEGER NOT NULL DEFAULT 1
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS user_zpc_preferences (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        preferred_city TEXT,
        preferred_locality TEXT,
        is_primary INTEGER NOT NULL DEFAULT 1,
        is_active INTEGER NOT NULL DEFAULT 1
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS locations (
        id TEXT PRIMARY KEY,
        city TEXT,
        state TEXT,
        area TEXT,
        sublocality TEXT,
        country TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS posts (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL,
        title TEXT,
        content TEXT,
        post_type TEXT,
        visibility TEXT NOT NULL DEFAULT 'PUBLIC',
        status TEXT NOT NULL DEFAULT 'PUBLISHED',
        like_count INTEGER NOT NULL DEFAULT 0,
        comment_count INTEGER NOT NULL DEFAULT 0,
        share_count INTEGER NOT NULL DEFAULT 0,
        view_count INTEGER NOT NULL DEFAULT 0,
        location_id TEXT,
        is_anonymous INTEGER NOT NULL DEFAULT 0,
        deleted_at TEXT,
        created_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS organizations (
        id TEXT PRIMARY KEY,
        organization_name TEXT NOT NULL,
        verification_status TEXT,
        deleted_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY,
        organization_id TEXT NOT NULL,
        project_name TEXT NOT NULL,
        project_slug TEXT,
        description TEXT,
        project_status TEXT,
        location_id TEXT,
        rera_number TEXT,
        launch_date TEXT,
        verification_status TEXT,
        visibility_status TEXT NOT NULL DEFAULT 'PUBLIC',
        deleted_at TEXT,
        updated_at TEXT
    )
    """,
]


def create_sqlite_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        for statement in STATEMENTS:
            conn.execute(text(statement))
