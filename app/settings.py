"""Environment-backed settings. Secrets never live in source configuration JSON."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

SERVICE_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(SERVICE_ROOT / ".env", override=False)


def _env(name: str, default: Optional[str] = None) -> Optional[str]:
    value = os.getenv(name, default)
    if value is None:
        return None
    return value.strip().strip('"').strip("'")


def _env_bool(name: str, default: bool = False) -> bool:
    raw = _env(name)
    if raw is None:
        return default
    return raw.lower() in ("1", "true", "yes", "on")


def _env_int(name: str, default: int) -> int:
    raw = _env(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = _env(name)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    env: str = "local"
    store: str = "postgres"
    auto_migrate: bool = True
    scheduler_enabled: bool = True
    scheduler_tick_seconds: int = 60
    db_user: Optional[str] = None
    db_password: Optional[str] = None
    db_host: Optional[str] = None
    db_port: str = "5432"
    db_name: Optional[str] = None
    db_sslmode: str = ""
    sqlite_path: str = ""
    jwt_public_key_path: str = "config/public.pem"
    admin_tokens: tuple[str, ...] = ()
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: Optional[str] = None
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 30.0
    http_timeout_seconds: float = 20.0
    http_retries: int = 3
    http_user_agent: str = "ZPC-PropertyPulse/1.0"
    max_items_per_fetch: int = 25
    public_base_url: str = "https://zpc.co.in"
    licensed_news_api_key: Optional[str] = None
    licensed_news_api_base_url: Optional[str] = None
    default_city: str = "Hyderabad"
    default_state: str = "Telangana"
    default_country: str = "India"


def load_settings() -> Settings:
    tokens = tuple(
        t.strip()
        for t in (_env("PROPERTY_PULSE_ADMIN_TOKENS") or "").split(",")
        if t.strip()
    )
    sqlite_path = _env("PROPERTY_PULSE_SQLITE_PATH") or str(SERVICE_ROOT / "property_pulse_test.db")
    return Settings(
        env=_env("PROPERTY_PULSE_ENV") or "local",
        store=(_env("PROPERTY_PULSE_STORE") or "postgres").lower(),
        auto_migrate=_env_bool("PROPERTY_PULSE_AUTO_MIGRATE", True),
        scheduler_enabled=_env_bool("PROPERTY_PULSE_SCHEDULER_ENABLED", True),
        scheduler_tick_seconds=max(15, _env_int("PROPERTY_PULSE_SCHEDULER_TICK_SECONDS", 60)),
        db_user=_env("DB_USER") or _env("POSTGRES_USER"),
        db_password=_env("DB_PASSWORD") or _env("POSTGRES_PASSWORD"),
        db_host=_env("DB_HOST") or _env("POSTGRES_HOST"),
        db_port=_env("DB_PORT") or _env("POSTGRES_PORT") or "5432",
        db_name=_env("DB_NAME") or _env("POSTGRES_DB") or "zpc",
        db_sslmode=_env("DB_SSLMODE") or _env("POSTGRES_SSLMODE") or "",
        sqlite_path=sqlite_path,
        jwt_public_key_path=_env("JWT_PUBLIC_KEY_PATH") or str(SERVICE_ROOT / "config" / "public.pem"),
        admin_tokens=tokens,
        llm_base_url=(_env("PROPERTY_PULSE_LLM_BASE_URL") or "https://api.openai.com/v1").rstrip("/"),
        llm_api_key=_env("PROPERTY_PULSE_LLM_API_KEY") or _env("OPENAI_API_KEY") or _env("ZPC_AI_LLM_API_KEY"),
        llm_model=_env("PROPERTY_PULSE_LLM_MODEL") or "gpt-4o-mini",
        llm_timeout_seconds=max(5.0, _env_float("PROPERTY_PULSE_LLM_TIMEOUT_SECONDS", 30.0)),
        http_timeout_seconds=max(5.0, _env_float("PROPERTY_PULSE_HTTP_TIMEOUT_SECONDS", 20.0)),
        http_retries=max(1, _env_int("PROPERTY_PULSE_HTTP_RETRIES", 3)),
        http_user_agent=_env("PROPERTY_PULSE_HTTP_USER_AGENT") or "ZPC-PropertyPulse/1.0",
        public_base_url=(_env("ZPC_PUBLIC_BASE_URL") or "https://zpc.co.in").rstrip("/"),
        max_items_per_fetch=max(1, _env_int("PROPERTY_PULSE_MAX_ITEMS_PER_FETCH", 25)),
        licensed_news_api_key=_env("LICENSED_NEWS_API_KEY"),
        licensed_news_api_base_url=_env("LICENSED_NEWS_API_BASE_URL"),
    )
