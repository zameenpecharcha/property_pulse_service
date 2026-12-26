from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

TEST_DB = Path(__file__).resolve().parent / "pulse_test.db"

os.environ["PROPERTY_PULSE_STORE"] = "sqlite"
os.environ["PROPERTY_PULSE_SQLITE_PATH"] = str(TEST_DB)
os.environ["PROPERTY_PULSE_AUTO_MIGRATE"] = "true"
os.environ["PROPERTY_PULSE_SCHEDULER_ENABLED"] = "false"
os.environ["PROPERTY_PULSE_ADMIN_TOKENS"] = "test-admin-token"
os.environ["PROPERTY_PULSE_ENV"] = "test"
os.environ["PROPERTY_PULSE_LLM_API_KEY"] = ""
os.environ["OPENAI_API_KEY"] = ""


@pytest.fixture(scope="session", autouse=True)
def _clean_db():
    if TEST_DB.exists():
        TEST_DB.unlink()
    yield
    if TEST_DB.exists():
        TEST_DB.unlink()


@pytest.fixture()
def client():
    from app.db import get_engine, reset_engine
    from app.deps import settings
    from app.main import app
    from app.seed import seed_all

    settings.cache_clear()
    reset_engine()
    if TEST_DB.exists():
        TEST_DB.unlink()
    with TestClient(app) as test_client:
        engine = get_engine(settings())
        seed_all(engine)
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT OR REPLACE INTO users (id, role, first_name, last_name, is_active) VALUES "
                    "('11111111-1111-1111-1111-111111111111', 'ADMIN', 'Ada', 'Admin', 1),"
                    "('22222222-2222-2222-2222-222222222222', 'BUILDER', 'Bea', 'Builder', 1),"
                    "('33333333-3333-3333-3333-333333333333', 'USER', 'Uma', 'User', 1)"
                )
            )
            conn.execute(
                text(
                    """
                    INSERT OR REPLACE INTO posts
                    (id, user_id, title, content, post_type, visibility, status, like_count, comment_count, view_count, is_anonymous, created_at)
                    VALUES
                    ('44444444-4444-4444-4444-444444444444', '33333333-3333-3333-3333-333333333333',
                     'Kokapet road widening discussion', 'Has anyone seen the Kokapet layout road work start?',
                     'DISCUSSION', 'PUBLIC', 'PUBLISHED', 12, 5, 80, 0, '2026-12-20T10:00:00+00:00')
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT OR REPLACE INTO organizations (id, organization_name, verification_status)
                    VALUES ('55555555-5555-5555-5555-555555555555', 'Example Infra', 'VERIFIED')
                    """
                )
            )
            conn.execute(
                text(
                    """
                    INSERT OR REPLACE INTO projects
                    (id, organization_id, project_name, project_status, rera_number, verification_status, visibility_status, updated_at)
                    VALUES
                    ('66666666-6666-6666-6666-666666666666', '55555555-5555-5555-5555-555555555555',
                     'Kokapet Residences', 'UNDER_CONSTRUCTION', 'P02400001234', 'PENDING', 'PUBLIC', '2026-12-21T10:00:00+00:00')
                    """
                )
            )
        yield test_client
    reset_engine()
    settings.cache_clear()


@pytest.fixture()
def admin_headers():
    return {"Authorization": "Bearer test-admin-token"}
