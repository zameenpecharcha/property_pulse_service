"""JWT and role checks aligned with existing ZPC services."""
from __future__ import annotations

import hmac
from pathlib import Path
from typing import Optional

import jwt
from fastapi import HTTPException, Request
from sqlalchemy import text
from sqlalchemy.engine import Engine

from app.db import ext_table, is_sqlite
from app.settings import SERVICE_ROOT, Settings


def _public_key(settings: Settings) -> Optional[str]:
    path = Path(settings.jwt_public_key_path)
    if not path.is_absolute():
        path = SERVICE_ROOT / path
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        fallback = SERVICE_ROOT.parent / "api_gateway" / "config" / "public.pem"
        try:
            return fallback.read_text(encoding="utf-8")
        except OSError:
            return None


def bearer_token_from_request(request: Request) -> Optional[str]:
    auth = request.headers.get("Authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    alt = (request.headers.get("X-Admin-Token") or "").strip()
    return alt or None


def decode_access_token(token: str, settings: Settings) -> dict:
    public_key = _public_key(settings)
    if not public_key:
        raise HTTPException(status_code=503, detail="JWT public key not configured")
    try:
        payload = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            audience="graphql-api",
            issuer="ZPC",
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc
    if str(payload.get("token_use") or "").strip().lower() == "refresh":
        raise HTTPException(status_code=401, detail="Expected access token")
    return payload


def user_id_from_payload(payload: dict) -> str:
    return str(payload.get("sub") or payload.get("user_id") or "").strip()


def lookup_user_role(engine: Engine, user_id: str) -> str:
    if not user_id:
        return ""
    table = "users" if is_sqlite(engine) else '"user".users'
    sql = text(f"SELECT role FROM {table} WHERE id = :id")
    try:
        with engine.connect() as conn:
            row = conn.execute(sql, {"id": user_id}).mappings().first()
        return str((row or {}).get("role") or "").strip().upper()
    except Exception:
        return ""


def optional_user(request: Request, settings: Settings, engine: Engine) -> Optional[dict]:
    token = bearer_token_from_request(request)
    if not token:
        return None
    if token in settings.admin_tokens:
        return {"id": "admin-token-user", "role": "ADMIN"}
    try:
        payload = decode_access_token(token, settings)
    except HTTPException:
        return None
    user_id = user_id_from_payload(payload)
    if not user_id:
        return None
    role = str(payload.get("role") or "").strip().upper()
    db_role = lookup_user_role(engine, user_id)
    return {"id": user_id, "role": db_role or role}


def require_login(request: Request, settings: Settings, engine: Engine) -> dict:
    user = optional_user(request, settings, engine)
    if not user:
        raise HTTPException(status_code=401, detail="Login required")
    return user


def require_admin(request: Request, settings: Settings, engine: Engine) -> dict:
    token = bearer_token_from_request(request)
    if token and token in settings.admin_tokens:
        return {"id": "admin-token-user", "role": "ADMIN"}
    user = require_login(request, settings, engine)
    role = lookup_user_role(engine, user["id"]) or user.get("role") or ""
    if str(role).upper() != "ADMIN":
        raise HTTPException(status_code=403, detail="Admin access required")
    user["role"] = "ADMIN"
    return user


def require_builder(request: Request, settings: Settings, engine: Engine) -> dict:
    user = require_login(request, settings, engine)
    role = lookup_user_role(engine, user["id"]) or user.get("role") or ""
    if str(role).upper() not in {"BUILDER", "ADMIN"}:
        raise HTTPException(status_code=403, detail="Builder access required")
    user["role"] = str(role).upper()
    return user


def require_internal_token(request: Request) -> None:
    import os

    expected = (os.getenv("INTERNAL_SERVICE_TOKEN") or "").strip()
    provided = (
        request.headers.get("X-Internal-Service-Token")
        or request.headers.get("X-Service-Token")
        or ""
    ).strip()
    if not expected:
        raise HTTPException(status_code=503, detail="INTERNAL_SERVICE_TOKEN is not configured")
    if not provided or not hmac.compare_digest(provided, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing internal service token")
