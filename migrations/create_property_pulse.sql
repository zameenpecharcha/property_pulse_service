-- =============================================================================
-- ZPC Property Pulse
-- Additive, re-runnable. Does not drop or alter existing ZPC tables.
-- Cross-schema IDs (user, location, post, project) are logical UUIDs.
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE SCHEMA IF NOT EXISTS property_pulse;

-- -----------------------------------------------------------------------------
-- Geography (configurable; seeded for Hyderabad / Telangana)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.regions (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    city                VARCHAR(100)    NOT NULL,
    state               VARCHAR(100)    NOT NULL,
    country             VARCHAR(100)    NOT NULL DEFAULT 'India',
    is_active           BOOLEAN         NOT NULL DEFAULT TRUE,
    display_order       INTEGER         NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT regions_city_state_unique UNIQUE (city, state, country)
);

CREATE TABLE IF NOT EXISTS property_pulse.localities (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    region_id           UUID            NOT NULL,
    name                VARCHAR(150)    NOT NULL,
    slug                VARCHAR(150)    NOT NULL,
    nearby_slugs        JSONB           NOT NULL DEFAULT '[]'::jsonb,
    is_active           BOOLEAN         NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_localities_region
        FOREIGN KEY (region_id) REFERENCES property_pulse.regions (id) ON DELETE CASCADE,
    CONSTRAINT localities_region_slug_unique UNIQUE (region_id, slug)
);

CREATE INDEX IF NOT EXISTS idx_pulse_localities_name ON property_pulse.localities (name);

-- -----------------------------------------------------------------------------
-- Categories
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.categories (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    name                VARCHAR(150)    NOT NULL,
    slug                VARCHAR(150)    NOT NULL,
    description         TEXT,
    icon                VARCHAR(80),
    is_active           BOOLEAN         NOT NULL DEFAULT TRUE,
    display_order       INTEGER         NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT categories_slug_unique UNIQUE (slug)
);

-- -----------------------------------------------------------------------------
-- Sources
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.sources (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    source_name             VARCHAR(255)    NOT NULL,
    source_url              VARCHAR(1000)   NOT NULL,
    source_type             VARCHAR(30)     NOT NULL,
    category_id             UUID,
    city                    VARCHAR(100),
    state                   VARCHAR(100),
    country                 VARCHAR(100)    NOT NULL DEFAULT 'India',
    fetch_interval_minutes  INTEGER         NOT NULL DEFAULT 180,
    last_fetched_at         TIMESTAMPTZ,
    last_success_at         TIMESTAMPTZ,
    last_error              TEXT,
    configuration           JSONB           NOT NULL DEFAULT '{}'::jsonb,
    terms_url               VARCHAR(1000),
    license_information     TEXT,
    is_enabled              BOOLEAN         NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_sources_category
        FOREIGN KEY (category_id) REFERENCES property_pulse.categories (id) ON DELETE SET NULL,
    CONSTRAINT sources_type_valid
        CHECK (source_type IN ('RSS', 'API', 'OPEN_DATA', 'MANUAL', 'LICENSED_NEWS', 'INTERNAL')),
    CONSTRAINT sources_interval_positive CHECK (fetch_interval_minutes > 0)
);

CREATE INDEX IF NOT EXISTS idx_pulse_sources_enabled ON property_pulse.sources (is_enabled)
    WHERE is_enabled = TRUE;

-- -----------------------------------------------------------------------------
-- Items
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.items (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    category_id             UUID,
    source_id               UUID,
    title                   VARCHAR(500)    NOT NULL,
    slug                    VARCHAR(550)    NOT NULL,
    original_url            VARCHAR(1500),
    original_title          VARCHAR(500),
    original_summary        TEXT,
    ai_summary              TEXT,
    ai_insight              TEXT,
    image_url               VARCHAR(1500),
    publisher_name          VARCHAR(255),
    author_name             VARCHAR(255),
    published_at            TIMESTAMPTZ,
    fetched_at              TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_verified_at        TIMESTAMPTZ,
    city                    VARCHAR(100),
    state                   VARCHAR(100),
    country                 VARCHAR(100)    NOT NULL DEFAULT 'India',
    localities              JSONB           NOT NULL DEFAULT '[]'::jsonb,
    relevance_score         NUMERIC(6, 3)   NOT NULL DEFAULT 0,
    verification_status     VARCHAR(30)     NOT NULL DEFAULT 'UNVERIFIED',
    content_status          VARCHAR(30)     NOT NULL DEFAULT 'PENDING_REVIEW',
    is_featured             BOOLEAN         NOT NULL DEFAULT FALSE,
    content_type            VARCHAR(40)     NOT NULL DEFAULT 'NEWS',
    language                VARCHAR(16)     NOT NULL DEFAULT 'en',
    source_label            VARCHAR(40)     NOT NULL DEFAULT 'VERIFIED_PUBLISHER',
    is_promotional          BOOLEAN         NOT NULL DEFAULT FALSE,
    content_hash            VARCHAR(64),
    related_post_id         UUID,
    related_project_id      UUID,
    announcement_type       VARCHAR(80),
    unsupported_claims      JSONB           NOT NULL DEFAULT '[]'::jsonb,
    duplicate_of_id         UUID,
    submitted_by            UUID,
    approved_by             UUID,
    approved_at             TIMESTAMPTZ,
    published_by            UUID,
    zpc_published_at        TIMESTAMPTZ,
    rejection_reason        TEXT,
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_items_category
        FOREIGN KEY (category_id) REFERENCES property_pulse.categories (id) ON DELETE SET NULL,
    CONSTRAINT fk_items_source
        FOREIGN KEY (source_id) REFERENCES property_pulse.sources (id) ON DELETE SET NULL,
    CONSTRAINT items_slug_unique UNIQUE (slug),
    CONSTRAINT items_verification_valid
        CHECK (verification_status IN ('UNVERIFIED', 'SOURCE_VERIFIED', 'EDITOR_APPROVED', 'REJECTED')),
    CONSTRAINT items_content_status_valid
        CHECK (content_status IN ('DRAFT', 'PENDING_REVIEW', 'PUBLISHED', 'ARCHIVED', 'REJECTED')),
    CONSTRAINT items_source_label_valid
        CHECK (source_label IN (
            'OFFICIAL_GOVERNMENT', 'VERIFIED_PUBLISHER', 'BUILDER_SUBMITTED', 'ZPC_COMMUNITY'
        ))
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_pulse_items_original_url
    ON property_pulse.items (original_url)
    WHERE original_url IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS idx_pulse_items_content_hash
    ON property_pulse.items (content_hash)
    WHERE content_hash IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_pulse_items_status_published
    ON property_pulse.items (content_status, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_pulse_items_category
    ON property_pulse.items (category_id, content_status);
CREATE INDEX IF NOT EXISTS idx_pulse_items_city_state
    ON property_pulse.items (city, state);
CREATE INDEX IF NOT EXISTS idx_pulse_items_featured
    ON property_pulse.items (is_featured)
    WHERE is_featured = TRUE AND content_status = 'PUBLISHED';

-- -----------------------------------------------------------------------------
-- Item locations
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.item_locations (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    pulse_item_id       UUID            NOT NULL,
    location_id         UUID,
    locality_name       VARCHAR(150),
    city                VARCHAR(100),
    state               VARCHAR(100),
    relevance_type      VARCHAR(30)     NOT NULL DEFAULT 'MENTIONED',
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_item_locations_item
        FOREIGN KEY (pulse_item_id) REFERENCES property_pulse.items (id) ON DELETE CASCADE,
    CONSTRAINT item_locations_relevance_valid
        CHECK (relevance_type IN ('PRIMARY', 'NEARBY', 'MENTIONED', 'CITY', 'STATE'))
);

CREATE INDEX IF NOT EXISTS idx_pulse_item_locations_item
    ON property_pulse.item_locations (pulse_item_id);
CREATE INDEX IF NOT EXISTS idx_pulse_item_locations_locality
    ON property_pulse.item_locations (locality_name);

-- -----------------------------------------------------------------------------
-- Ingestion logs
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.ingestion_logs (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id           UUID,
    started_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at        TIMESTAMPTZ,
    status              VARCHAR(30)     NOT NULL DEFAULT 'RUNNING',
    items_found         INTEGER         NOT NULL DEFAULT 0,
    items_created       INTEGER         NOT NULL DEFAULT 0,
    duplicates_skipped  INTEGER         NOT NULL DEFAULT 0,
    errors              INTEGER         NOT NULL DEFAULT 0,
    error_message       TEXT,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ingestion_logs_source
        FOREIGN KEY (source_id) REFERENCES property_pulse.sources (id) ON DELETE SET NULL,
    CONSTRAINT ingestion_logs_status_valid
        CHECK (status IN ('RUNNING', 'SUCCESS', 'PARTIAL', 'FAILED', 'SKIPPED'))
);

CREATE INDEX IF NOT EXISTS idx_pulse_ingestion_logs_source
    ON property_pulse.ingestion_logs (source_id, started_at DESC);

-- -----------------------------------------------------------------------------
-- User preferences
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.user_preferences (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                 UUID            NOT NULL,
    preferred_city          VARCHAR(100),
    preferred_state         VARCHAR(100),
    preferred_localities    JSONB           NOT NULL DEFAULT '[]'::jsonb,
    followed_categories     JSONB           NOT NULL DEFAULT '[]'::jsonb,
    notifications_enabled   BOOLEAN         NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pulse_user_preferences_user_unique UNIQUE (user_id)
);

-- -----------------------------------------------------------------------------
-- Pulse-item engagement (posts keep post.post_likes / views / shares)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.item_engagement (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    pulse_item_id       UUID            NOT NULL,
    user_id             UUID            NOT NULL,
    action_type         VARCHAR(20)     NOT NULL,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_item_engagement_item
        FOREIGN KEY (pulse_item_id) REFERENCES property_pulse.items (id) ON DELETE CASCADE,
    CONSTRAINT item_engagement_action_valid
        CHECK (action_type IN ('VIEW', 'SAVE', 'SHARE')),
    CONSTRAINT item_engagement_unique UNIQUE (pulse_item_id, user_id, action_type)
);

CREATE INDEX IF NOT EXISTS idx_pulse_engagement_user
    ON property_pulse.item_engagement (user_id, action_type);

-- -----------------------------------------------------------------------------
-- Market statistics — only official / licensed figures
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.market_stats (
    id                      UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    source_id               UUID,
    source_name             VARCHAR(255)    NOT NULL,
    source_url              VARCHAR(1500),
    metric                  VARCHAR(150)    NOT NULL,
    metric_kind             VARCHAR(40)     NOT NULL DEFAULT 'OFFICIAL_STATISTIC',
    value_numeric           NUMERIC(18, 4),
    value_text              VARCHAR(255),
    unit                    VARCHAR(50),
    geography               VARCHAR(150)    NOT NULL,
    city                    VARCHAR(100),
    state                   VARCHAR(100),
    locality                VARCHAR(150),
    reporting_period_start  DATE,
    reporting_period_end    DATE,
    methodology             TEXT            NOT NULL,
    data_as_of              DATE            NOT NULL,
    notes                   TEXT,
    content_status          VARCHAR(30)     NOT NULL DEFAULT 'PUBLISHED',
    created_at              TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at              TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_market_stats_source
        FOREIGN KEY (source_id) REFERENCES property_pulse.sources (id) ON DELETE SET NULL,
    CONSTRAINT market_stats_kind_valid
        CHECK (metric_kind IN (
            'GOVERNMENT_GUIDANCE_VALUE', 'TRANSACTION_STATISTIC',
            'OFFICIAL_STATISTIC', 'LICENSED_RESEARCH'
        )),
    CONSTRAINT market_stats_status_valid
        CHECK (content_status IN ('DRAFT', 'PENDING_REVIEW', 'PUBLISHED', 'ARCHIVED', 'REJECTED'))
);

CREATE INDEX IF NOT EXISTS idx_pulse_market_stats_geo
    ON property_pulse.market_stats (city, locality, data_as_of DESC);

-- -----------------------------------------------------------------------------
-- Audit trail
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS property_pulse.audit_events (
    id                  UUID            PRIMARY KEY DEFAULT gen_random_uuid(),
    pulse_item_id       UUID,
    actor_user_id       UUID,
    action              VARCHAR(40)     NOT NULL,
    details             JSONB           NOT NULL DEFAULT '{}'::jsonb,
    created_at          TIMESTAMPTZ     NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_pulse_audit_item
    ON property_pulse.audit_events (pulse_item_id, created_at DESC);
