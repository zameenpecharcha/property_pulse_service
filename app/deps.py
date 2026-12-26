"""FastAPI dependencies."""
from __future__ import annotations

from functools import lru_cache

from fastapi import Request

from app.auth import optional_user, require_admin, require_builder, require_login
from app.db import get_engine
from app.repository import PulseRepository
from app.settings import Settings, load_settings


@lru_cache(maxsize=1)
def settings() -> Settings:
    return load_settings()


def repo() -> PulseRepository:
    return PulseRepository(get_engine(settings()))


def current_user(request: Request):
    return optional_user(request, settings(), get_engine(settings()))


def login_user(request: Request):
    return require_login(request, settings(), get_engine(settings()))


def admin_user(request: Request):
    return require_admin(request, settings(), get_engine(settings()))


def builder_user(request: Request):
    return require_builder(request, settings(), get_engine(settings()))
