"""Persistence helpers for Property Pulse and read-only ZPC tables."""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.db import is_sqlite, pulse_table
from app.utils import iso, json_dumps, json_loads, new_id, utcnow


def _bool(engine: Engine, value: Any) -> Any:
    if is_sqlite(engine):
        return 1 if value else 0
    return bool(value)


def _as_bool(value: Any) -> bool:
    return bool(value) and value != "0"


def _row(engine: Engine, row: Optional[dict]) -> Optional[dict]:
    if not row:
        return None
    data = dict(row)
    for key in ("configuration", "localities", "unsupported_claims", "preferred_localities", "followed_categories", "nearby_slugs", "details"):
        if key in data:
            data[key] = json_loads(data[key], [] if key != "configuration" and key != "details" else {})
    for key in ("is_active", "is_enabled", "is_featured", "is_promotional", "notifications_enabled"):
        if key in data:
            data[key] = _as_bool(data[key])
    return data


class PulseRepository:
    def __init__(self, engine: Engine):
        self.engine = engine

    def t(self, name: str) -> str:
        return pulse_table(self.engine, name)

    def users_table(self) -> str:
        return "users" if is_sqlite(self.engine) else '"user".users'

    def zpc_prefs_table(self) -> str:
        return "user_zpc_preferences" if is_sqlite(self.engine) else '"user".user_preferences'

    def locations_table(self) -> str:
        return "locations" if is_sqlite(self.engine) else "api_gateway.locations"

    def posts_table(self) -> str:
        return "posts" if is_sqlite(self.engine) else "post.posts"

    def projects_table(self) -> str:
        return "projects" if is_sqlite(self.engine) else "builder.projects"

    def orgs_table(self) -> str:
        return "organizations" if is_sqlite(self.engine) else "builder.organizations"

    def list_categories(self, active_only: bool = True) -> List[dict]:
        sql = f"SELECT * FROM {self.t('categories')}"
        if active_only:
            sql += " WHERE is_active = :active"
        sql += " ORDER BY display_order, name"
        with self.engine.connect() as conn:
            rows = conn.execute(text(sql), {"active": _bool(self.engine, True)}).mappings().all()
        return [_row(self.engine, dict(r)) for r in rows]

    def category_by_slug(self, slug: str) -> Optional[dict]:
        with self.engine.connect() as conn:
            row = conn.execute(
                text(f"SELECT * FROM {self.t('categories')} WHERE slug = :slug"),
                {"slug": slug},
            ).mappings().first()
        return _row(self.engine, dict(row) if row else None)

    def category_by_id(self, category_id: str) -> Optional[dict]:
        with self.engine.connect() as conn:
            row = conn.execute(
                text(f"SELECT * FROM {self.t('categories')} WHERE id = :id"),
                {"id": category_id},
            ).mappings().first()
        return _row(self.engine, dict(row) if row else None)

    def list_sources(self) -> List[dict]:
        with self.engine.connect() as conn:
            rows = conn.execute(text(f"SELECT * FROM {self.t('sources')} ORDER BY source_name")).mappings().all()
        return [_row(self.engine, dict(r)) for r in rows]

    def get_source(self, source_id: str) -> Optional[dict]:
        with self.engine.connect() as conn:
            row = conn.execute(
                text(f"SELECT * FROM {self.t('sources')} WHERE id = :id"),
                {"id": source_id},
            ).mappings().first()
        return _row(self.engine, dict(row) if row else None)

    def upsert_source(self, payload: dict, source_id: Optional[str] = None) -> dict:
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        table = self.t("sources")
        if source_id:
            fields = []
            params = {"id": source_id, "updated_at": now}
            for key in (
                "source_name", "source_url", "source_type", "category_id", "city", "state", "country",
                "fetch_interval_minutes", "configuration", "terms_url", "license_information", "is_enabled",
            ):
                if key in payload:
                    fields.append(f"{key} = :{key}")
                    value = payload[key]
                    if key == "configuration":
                        value = json_dumps(value)
                    if key == "is_enabled":
                        value = _bool(self.engine, value)
                    params[key] = value
            fields.append("updated_at = :updated_at")
            with self.engine.begin() as conn:
                conn.execute(text(f"UPDATE {table} SET {', '.join(fields)} WHERE id = :id"), params)
            return self.get_source(source_id) or {}
        new_source_id = new_id()
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    f"""
                    INSERT INTO {table}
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
                    "id": new_source_id,
                    "source_name": payload["source_name"],
                    "source_url": payload["source_url"],
                    "source_type": payload["source_type"],
                    "category_id": payload.get("category_id"),
                    "city": payload.get("city") or "Hyderabad",
                    "state": payload.get("state") or "Telangana",
                    "country": payload.get("country") or "India",
                    "fetch_interval_minutes": int(payload.get("fetch_interval_minutes") or 180),
                    "configuration": json_dumps(payload.get("configuration") or {}),
                    "terms_url": payload.get("terms_url"),
                    "license_information": payload.get("license_information"),
                    "is_enabled": _bool(self.engine, payload.get("is_enabled", False)),
                    "created_at": now,
                    "updated_at": now,
                },
            )
        return self.get_source(new_source_id) or {}

    def mark_source_fetch(self, source_id: str, *, success: bool, error: Optional[str] = None) -> None:
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    f"""
                    UPDATE {self.t('sources')}
                    SET last_fetched_at = :now,
                        last_success_at = CASE WHEN :success THEN :now ELSE last_success_at END,
                        last_error = :error,
                        updated_at = :now
                    WHERE id = :id
                    """
                ),
                {"now": now, "success": success, "error": error, "id": source_id},
            )

    def list_recent_items_for_dedupe(self, limit: int = 400) -> List[dict]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT id, title, original_title, original_url, content_hash
                    FROM {self.t('items')}
                    ORDER BY created_at DESC
                    LIMIT :limit
                    """
                ),
                {"limit": limit},
            ).mappings().all()
        return [dict(r) for r in rows]

    def insert_item(self, payload: dict) -> dict:
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        item_id = payload.get("id") or new_id()
        slug = payload["slug"]
        with self.engine.begin() as conn:
            existing_slug = conn.execute(
                text(f"SELECT id FROM {self.t('items')} WHERE slug = :slug"),
                {"slug": slug},
            ).first()
            if existing_slug:
                slug = f"{slug}-{item_id[:8]}"
            conn.execute(
                text(
                    f"""
                    INSERT INTO {self.t('items')}
                    (id, category_id, source_id, title, slug, original_url, original_title, original_summary,
                     ai_summary, ai_insight, image_url, publisher_name, author_name, published_at, fetched_at,
                     last_verified_at, city, state, country, localities, relevance_score, verification_status,
                     content_status, is_featured, content_type, language, source_label, is_promotional,
                     content_hash, related_post_id, related_project_id, announcement_type, unsupported_claims,
                     submitted_by, created_at, updated_at)
                    VALUES
                    (:id, :category_id, :source_id, :title, :slug, :original_url, :original_title, :original_summary,
                     :ai_summary, :ai_insight, :image_url, :publisher_name, :author_name, :published_at, :fetched_at,
                     :last_verified_at, :city, :state, :country, :localities, :relevance_score, :verification_status,
                     :content_status, :is_featured, :content_type, :language, :source_label, :is_promotional,
                     :content_hash, :related_post_id, :related_project_id, :announcement_type, :unsupported_claims,
                     :submitted_by, :created_at, :updated_at)
                    """
                ),
                {
                    "id": item_id,
                    "category_id": payload.get("category_id"),
                    "source_id": payload.get("source_id"),
                    "title": payload["title"],
                    "slug": slug,
                    "original_url": payload.get("original_url"),
                    "original_title": payload.get("original_title"),
                    "original_summary": payload.get("original_summary"),
                    "ai_summary": payload.get("ai_summary"),
                    "ai_insight": payload.get("ai_insight"),
                    "image_url": payload.get("image_url"),
                    "publisher_name": payload.get("publisher_name"),
                    "author_name": payload.get("author_name"),
                    "published_at": iso(payload.get("published_at")) if is_sqlite(self.engine) else payload.get("published_at"),
                    "fetched_at": now,
                    "last_verified_at": now,
                    "city": payload.get("city"),
                    "state": payload.get("state"),
                    "country": payload.get("country") or "India",
                    "localities": json_dumps(payload.get("localities") or []),
                    "relevance_score": float(payload.get("relevance_score") or 0),
                    "verification_status": payload.get("verification_status") or "UNVERIFIED",
                    "content_status": payload.get("content_status") or "PENDING_REVIEW",
                    "is_featured": _bool(self.engine, payload.get("is_featured", False)),
                    "content_type": payload.get("content_type") or "NEWS",
                    "language": payload.get("language") or "en",
                    "source_label": payload.get("source_label") or "VERIFIED_PUBLISHER",
                    "is_promotional": _bool(self.engine, payload.get("is_promotional", False)),
                    "content_hash": payload.get("content_hash"),
                    "related_post_id": payload.get("related_post_id"),
                    "related_project_id": payload.get("related_project_id"),
                    "announcement_type": payload.get("announcement_type"),
                    "unsupported_claims": json_dumps(payload.get("unsupported_claims") or []),
                    "submitted_by": payload.get("submitted_by"),
                    "created_at": now,
                    "updated_at": now,
                },
            )
            for locality in payload.get("localities") or []:
                conn.execute(
                    text(
                        f"""
                        INSERT INTO {self.t('item_locations')}
                        (id, pulse_item_id, locality_name, city, state, relevance_type, created_at)
                        VALUES (:id, :pulse_item_id, :locality_name, :city, :state, :relevance_type, :created_at)
                        """
                    ),
                    {
                        "id": new_id(),
                        "pulse_item_id": item_id,
                        "locality_name": locality,
                        "city": payload.get("city"),
                        "state": payload.get("state"),
                        "relevance_type": "PRIMARY",
                        "created_at": now,
                    },
                )
        return self.get_item(item_id) or {}

    def get_item(self, item_id: str) -> Optional[dict]:
        lookup = str(item_id)
        with self.engine.connect() as conn:
            row = conn.execute(
                text(f"SELECT * FROM {self.t('items')} WHERE CAST(id AS TEXT) = :id OR slug = :id"),
                {"id": lookup},
            ).mappings().first()
        return _row(self.engine, dict(row) if row else None)

    def update_item(self, item_id: str, payload: dict) -> Optional[dict]:
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        allowed = {
            "title", "ai_summary", "ai_insight", "category_id", "city", "state", "localities",
            "content_status", "verification_status", "is_featured", "rejection_reason",
            "approved_by", "approved_at", "published_by", "zpc_published_at", "image_url",
        }
        fields = []
        params: Dict[str, Any] = {"id": str(item_id), "updated_at": now}
        for key, value in payload.items():
            if key not in allowed:
                continue
            fields.append(f"{key} = :{key}")
            if key == "localities":
                value = json_dumps(value)
            if key == "is_featured":
                value = _bool(self.engine, value)
            params[key] = value
        if not fields:
            return self.get_item(item_id)
        fields.append("updated_at = :updated_at")
        with self.engine.begin() as conn:
            conn.execute(text(f"UPDATE {self.t('items')} SET {', '.join(fields)} WHERE CAST(id AS TEXT) = :id"), params)
        return self.get_item(item_id)

    def query_items(
        self,
        *,
        published_only: bool = True,
        category_slug: Optional[str] = None,
        city: Optional[str] = None,
        state: Optional[str] = None,
        locality: Optional[str] = None,
        featured: Optional[bool] = None,
        status: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        sort: str = "published_at_desc",
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[List[dict], int]:
        where = ["1=1"]
        params: Dict[str, Any] = {"limit": limit, "offset": offset}
        if published_only:
            where.append("i.content_status = 'PUBLISHED'")
        if status:
            where.append("i.content_status = :status")
            params["status"] = status
        if category_slug:
            where.append("c.slug = :category_slug")
            params["category_slug"] = category_slug
        if city:
            where.append("LOWER(i.city) = LOWER(:city)")
            params["city"] = city
        if state:
            where.append("LOWER(i.state) = LOWER(:state)")
            params["state"] = state
        if locality:
            where.append("LOWER(CAST(i.localities AS TEXT)) LIKE LOWER(:locality)")
            params["locality"] = f"%{locality}%"
        if featured is True:
            where.append("i.is_featured = :featured")
            params["featured"] = _bool(self.engine, True)
        if date_from:
            where.append("i.published_at >= :date_from")
            params["date_from"] = date_from
        if date_to:
            where.append("i.published_at <= :date_to")
            params["date_to"] = date_to
        where_sql = " AND ".join(where)
        items_sql = f"""
            SELECT i.*, c.slug AS category_slug, c.name AS category_name, c.icon AS category_icon
            FROM {self.t('items')} i
            LEFT JOIN {self.t('categories')} c ON c.id = i.category_id
            WHERE {where_sql}
            ORDER BY {self._order_sql(sort)}
            LIMIT :limit OFFSET :offset
        """
        count_sql = f"""
            SELECT COUNT(*) AS n
            FROM {self.t('items')} i
            LEFT JOIN {self.t('categories')} c ON c.id = i.category_id
            WHERE {where_sql}
        """
        with self.engine.connect() as conn:
            total = conn.execute(text(count_sql), params).scalar() or 0
            rows = conn.execute(text(items_sql), params).mappings().all()
        return [_row(self.engine, dict(r)) for r in rows], int(total)

    def _order_sql(self, sort: str) -> str:
        mapping = {
            "published_at_asc": "i.published_at ASC, i.created_at ASC",
            "relevance": "i.relevance_score DESC, i.published_at DESC",
            "published_at_desc": "i.is_featured DESC, i.published_at DESC, i.created_at DESC",
        }
        return mapping.get(sort or "published_at_desc", mapping["published_at_desc"])

    def list_pending_items(self, limit: int = 200) -> List[dict]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT i.*, s.configuration AS source_configuration, s.source_type, s.source_name
                    FROM {self.t('items')} i
                    LEFT JOIN {self.t('sources')} s ON s.id = i.source_id
                    WHERE i.content_status = 'PENDING_REVIEW'
                    ORDER BY i.created_at ASC
                    LIMIT :limit
                    """
                ),
                {"limit": limit},
            ).mappings().all()
        items = []
        for row in rows:
            data = _row(self.engine, dict(row)) or {}
            data["source_configuration"] = json_loads(data.get("source_configuration"), {})
            items.append(data)
        return items

    def insert_log(self, source_id: Optional[str]) -> str:
        log_id = new_id()
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    f"""
                    INSERT INTO {self.t('ingestion_logs')}
                    (id, source_id, started_at, status, created_at)
                    VALUES (:id, :source_id, :started_at, 'RUNNING', :created_at)
                    """
                ),
                {"id": log_id, "source_id": source_id, "started_at": now, "created_at": now},
            )
        return log_id

    def finish_log(self, log_id: str, **fields: Any) -> None:
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    f"""
                    UPDATE {self.t('ingestion_logs')}
                    SET completed_at = :completed_at,
                        status = :status,
                        items_found = :items_found,
                        items_created = :items_created,
                        duplicates_skipped = :duplicates_skipped,
                        errors = :errors,
                        error_message = :error_message
                    WHERE id = :id
                    """
                ),
                {
                    "id": log_id,
                    "completed_at": now,
                    "status": fields.get("status") or "SUCCESS",
                    "items_found": int(fields.get("items_found") or 0),
                    "items_created": int(fields.get("items_created") or 0),
                    "duplicates_skipped": int(fields.get("duplicates_skipped") or 0),
                    "errors": int(fields.get("errors") or 0),
                    "error_message": fields.get("error_message"),
                },
            )

    def list_logs(self, limit: int = 50, offset: int = 0) -> List[dict]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT l.*, s.source_name
                    FROM {self.t('ingestion_logs')} l
                    LEFT JOIN {self.t('sources')} s ON s.id = l.source_id
                    ORDER BY l.started_at DESC
                    LIMIT :limit OFFSET :offset
                    """
                ),
                {"limit": limit, "offset": offset},
            ).mappings().all()
        return [dict(r) for r in rows]

    def get_preferences(self, user_id: str) -> Optional[dict]:
        with self.engine.connect() as conn:
            row = conn.execute(
                text(f"SELECT * FROM {self.t('user_preferences')} WHERE user_id = :user_id"),
                {"user_id": user_id},
            ).mappings().first()
        return _row(self.engine, dict(row) if row else None)

    def save_preferences(self, user_id: str, payload: dict) -> dict:
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        existing = self.get_preferences(user_id)
        with self.engine.begin() as conn:
            if existing:
                conn.execute(
                    text(
                        f"""
                        UPDATE {self.t('user_preferences')}
                        SET preferred_city = :preferred_city,
                            preferred_state = :preferred_state,
                            preferred_localities = :preferred_localities,
                            followed_categories = :followed_categories,
                            notifications_enabled = :notifications_enabled,
                            updated_at = :updated_at
                        WHERE user_id = :user_id
                        """
                    ),
                    {
                        "user_id": user_id,
                        "preferred_city": payload.get("preferred_city"),
                        "preferred_state": payload.get("preferred_state"),
                        "preferred_localities": json_dumps(payload.get("preferred_localities") or []),
                        "followed_categories": json_dumps(payload.get("followed_categories") or []),
                        "notifications_enabled": _bool(self.engine, payload.get("notifications_enabled", False)),
                        "updated_at": now,
                    },
                )
            else:
                conn.execute(
                    text(
                        f"""
                        INSERT INTO {self.t('user_preferences')}
                        (id, user_id, preferred_city, preferred_state, preferred_localities,
                         followed_categories, notifications_enabled, created_at, updated_at)
                        VALUES
                        (:id, :user_id, :preferred_city, :preferred_state, :preferred_localities,
                         :followed_categories, :notifications_enabled, :created_at, :updated_at)
                        """
                    ),
                    {
                        "id": new_id(),
                        "user_id": user_id,
                        "preferred_city": payload.get("preferred_city"),
                        "preferred_state": payload.get("preferred_state"),
                        "preferred_localities": json_dumps(payload.get("preferred_localities") or []),
                        "followed_categories": json_dumps(payload.get("followed_categories") or []),
                        "notifications_enabled": _bool(self.engine, payload.get("notifications_enabled", False)),
                        "created_at": now,
                        "updated_at": now,
                    },
                )
        return self.get_preferences(user_id) or {}

    def fallback_user_location(self, user_id: str) -> dict:
        result = {"city": None, "state": None, "locality": None}
        try:
            with self.engine.connect() as conn:
                pref = conn.execute(
                    text(
                        f"""
                        SELECT preferred_city, preferred_locality
                        FROM {self.zpc_prefs_table()}
                        WHERE user_id = :user_id AND is_active = :active
                        ORDER BY is_primary DESC
                        LIMIT 1
                        """
                    ),
                    {"user_id": user_id, "active": _bool(self.engine, True)},
                ).mappings().first()
                if pref:
                    result["city"] = pref.get("preferred_city")
                    result["locality"] = pref.get("preferred_locality")
                user = conn.execute(
                    text(f"SELECT location_id FROM {self.users_table()} WHERE id = :id"),
                    {"id": user_id},
                ).mappings().first()
                if user and user.get("location_id"):
                    loc = conn.execute(
                        text(
                            f"""
                            SELECT city, state, area, sublocality
                            FROM {self.locations_table()}
                            WHERE id = :id
                            """
                        ),
                        {"id": user["location_id"]},
                    ).mappings().first()
                    if loc:
                        result["city"] = result["city"] or loc.get("city")
                        result["state"] = loc.get("state")
                        result["locality"] = result["locality"] or loc.get("area") or loc.get("sublocality")
        except Exception:
            return result
        return result

    def record_engagement(self, item_id: str, user_id: str, action_type: str) -> None:
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        try:
            with self.engine.begin() as conn:
                conn.execute(
                    text(
                        f"""
                        INSERT INTO {self.t('item_engagement')}
                        (id, pulse_item_id, user_id, action_type, created_at)
                        VALUES (:id, :pulse_item_id, :user_id, :action_type, :created_at)
                        """
                    ),
                    {
                        "id": new_id(),
                        "pulse_item_id": item_id,
                        "user_id": user_id,
                        "action_type": action_type,
                        "created_at": now,
                    },
                )
        except Exception:
            return

    def saved_item_ids(self, user_id: str) -> List[str]:
        with self.engine.connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT pulse_item_id FROM {self.t('item_engagement')}
                    WHERE user_id = :user_id AND action_type = 'SAVE'
                    """
                ),
                {"user_id": user_id},
            ).all()
        return [r[0] for r in rows]

    def audit(self, item_id: Optional[str], actor_id: Optional[str], action: str, details: Optional[dict] = None) -> None:
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    f"""
                    INSERT INTO {self.t('audit_events')}
                    (id, pulse_item_id, actor_user_id, action, details, created_at)
                    VALUES (:id, :pulse_item_id, :actor_user_id, :action, :details, :created_at)
                    """
                ),
                {
                    "id": new_id(),
                    "pulse_item_id": item_id,
                    "actor_user_id": actor_id,
                    "action": action,
                    "details": json_dumps(details or {}),
                    "created_at": now,
                },
            )

    def list_market_stats(self, city: Optional[str] = None, locality: Optional[str] = None) -> List[dict]:
        where = ["content_status = 'PUBLISHED'"]
        params: Dict[str, Any] = {}
        if city:
            where.append("LOWER(city) = LOWER(:city)")
            params["city"] = city
        if locality:
            where.append("LOWER(locality) = LOWER(:locality)")
            params["locality"] = locality
        with self.engine.connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT * FROM {self.t('market_stats')}
                    WHERE {' AND '.join(where)}
                    ORDER BY data_as_of DESC
                    """
                ),
                params,
            ).mappings().all()
        return [dict(r) for r in rows]

    def insert_market_stat(self, payload: dict) -> dict:
        stat_id = new_id()
        now = utcnow().isoformat() if is_sqlite(self.engine) else utcnow()
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    f"""
                    INSERT INTO {self.t('market_stats')}
                    (id, source_id, source_name, source_url, metric, metric_kind, value_numeric, value_text,
                     unit, geography, city, state, locality, reporting_period_start, reporting_period_end,
                     methodology, data_as_of, notes, content_status, created_at, updated_at)
                    VALUES
                    (:id, :source_id, :source_name, :source_url, :metric, :metric_kind, :value_numeric, :value_text,
                     :unit, :geography, :city, :state, :locality, :reporting_period_start, :reporting_period_end,
                     :methodology, :data_as_of, :notes, :content_status, :created_at, :updated_at)
                    """
                ),
                {
                    "id": stat_id,
                    "source_id": payload.get("source_id"),
                    "source_name": payload["source_name"],
                    "source_url": payload.get("source_url"),
                    "metric": payload["metric"],
                    "metric_kind": payload.get("metric_kind") or "OFFICIAL_STATISTIC",
                    "value_numeric": payload.get("value_numeric"),
                    "value_text": payload.get("value_text"),
                    "unit": payload.get("unit"),
                    "geography": payload["geography"],
                    "city": payload.get("city"),
                    "state": payload.get("state"),
                    "locality": payload.get("locality"),
                    "reporting_period_start": payload.get("reporting_period_start"),
                    "reporting_period_end": payload.get("reporting_period_end"),
                    "methodology": payload["methodology"],
                    "data_as_of": payload["data_as_of"],
                    "notes": payload.get("notes"),
                    "content_status": payload.get("content_status") or "PUBLISHED",
                    "created_at": now,
                    "updated_at": now,
                },
            )
        with self.engine.connect() as conn:
            row = conn.execute(
                text(f"SELECT * FROM {self.t('market_stats')} WHERE id = :id"),
                {"id": stat_id},
            ).mappings().first()
        return dict(row) if row else {}

    def community_posts(self, *, locality: Optional[str], city: Optional[str], limit: int, offset: int) -> List[dict]:
        posts = self.posts_table()
        locations = self.locations_table()
        users = self.users_table()
        params: Dict[str, Any] = {"limit": limit, "offset": offset}
        location_filter = ""
        if locality:
            location_filter = " AND (LOWER(COALESCE(l.area, '')) LIKE LOWER(:locality) OR LOWER(COALESCE(l.sublocality, '')) LIKE LOWER(:locality) OR LOWER(COALESCE(p.title, '')) LIKE LOWER(:locality) OR LOWER(COALESCE(p.content, '')) LIKE LOWER(:locality))"
            params["locality"] = f"%{locality}%"
        elif city:
            location_filter = " AND (l.city IS NULL OR LOWER(l.city) = LOWER(:city) OR LOWER(COALESCE(p.content, '')) LIKE LOWER(:city))"
            params["city"] = city
        sql = f"""
            SELECT p.id, p.user_id, p.title, p.content, p.post_type, p.like_count, p.comment_count,
                   p.share_count, p.view_count, p.created_at, p.is_anonymous,
                   l.city, l.state, l.area, l.sublocality,
                   u.first_name, u.last_name
            FROM {posts} p
            LEFT JOIN {locations} l ON l.id = p.location_id
            LEFT JOIN {users} u ON u.id = p.user_id
            WHERE p.deleted_at IS NULL
              AND p.status = 'PUBLISHED'
              AND p.visibility = 'PUBLIC'
              {location_filter}
            ORDER BY (COALESCE(p.like_count,0) * 3 + COALESCE(p.comment_count,0) * 4 + COALESCE(p.view_count,0) * 0.05) DESC,
                     p.created_at DESC
            LIMIT :limit OFFSET :offset
        """
        try:
            with self.engine.connect() as conn:
                rows = conn.execute(text(sql), params).mappings().all()
            return [dict(r) for r in rows]
        except Exception:
            return []

    def public_projects(self, *, locality: Optional[str], city: Optional[str], limit: int = 10) -> List[dict]:
        projects = self.projects_table()
        orgs = self.orgs_table()
        locations = self.locations_table()
        params: Dict[str, Any] = {"limit": limit}
        location_filter = ""
        if locality:
            location_filter = " AND (LOWER(COALESCE(l.area,'')) LIKE LOWER(:locality) OR LOWER(COALESCE(l.sublocality,'')) LIKE LOWER(:locality) OR LOWER(pr.project_name) LIKE LOWER(:locality))"
            params["locality"] = f"%{locality}%"
        elif city:
            location_filter = " AND (l.city IS NULL OR LOWER(l.city) = LOWER(:city))"
            params["city"] = city
        sql = f"""
            SELECT pr.id, pr.project_name, pr.project_slug, pr.description, pr.project_status, pr.rera_number,
                   pr.launch_date, pr.updated_at, pr.verification_status, pr.visibility_status, o.organization_name,
                   l.city, l.state, l.area, l.sublocality
            FROM {projects} pr
            JOIN {orgs} o ON o.id = pr.organization_id
            LEFT JOIN {locations} l ON l.id = pr.location_id
            WHERE pr.deleted_at IS NULL
              AND pr.visibility_status = 'PUBLIC'
              {location_filter}
            ORDER BY pr.updated_at DESC
            LIMIT :limit
        """
        try:
            with self.engine.connect() as conn:
                rows = conn.execute(text(sql), params).mappings().all()
            return [dict(r) for r in rows]
        except Exception:
            return []
