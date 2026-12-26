"""Database engine and schema helpers."""
from __future__ import annotations

import socket
from pathlib import Path
from typing import Optional
from urllib.parse import quote_plus

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.settings import SERVICE_ROOT, Settings

_engine: Optional[Engine] = None
_SessionLocal: Optional[sessionmaker] = None


def _ipv4_hostaddr(hostname: str) -> Optional[str]:
    if not hostname:
        return None
    try:
        socket.inet_pton(socket.AF_INET, hostname)
        return hostname
    except OSError:
        pass
    try:
        infos = socket.getaddrinfo(hostname, None, socket.AF_INET, socket.SOCK_STREAM)
        if infos:
            return infos[0][4][0]
    except OSError:
        return None
    return None


def is_sqlite(engine: Engine) -> bool:
    return engine.dialect.name == "sqlite"


def pulse_table(engine: Engine, name: str) -> str:
    return name if is_sqlite(engine) else f"property_pulse.{name}"


def ext_table(engine: Engine, schema: str, name: str) -> str:
    return name if is_sqlite(engine) else f'{schema}.{name}' if schema != "user" else f'"user".{name}'


def get_engine(settings: Settings) -> Engine:
    global _engine, _SessionLocal
    if _engine is not None:
        return _engine

    if settings.store == "sqlite":
        path = Path(settings.sqlite_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(
            f"sqlite:///{path.as_posix()}",
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(_engine, "connect")
        def _fk_on(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    else:
        if not all([settings.db_user, settings.db_password, settings.db_host, settings.db_name]):
            raise RuntimeError("Missing DB config. Set DB_USER, DB_PASSWORD, DB_HOST, DB_NAME")
        database_url = (
            "postgresql+psycopg2://"
            f"{quote_plus(settings.db_user)}:{quote_plus(settings.db_password)}"
            f"@{settings.db_host}:{settings.db_port}/{settings.db_name}"
        )
        connect_args = {}
        if settings.db_sslmode:
            connect_args["sslmode"] = settings.db_sslmode
        hostaddr = _ipv4_hostaddr(settings.db_host)
        if hostaddr:
            connect_args["hostaddr"] = hostaddr
        _engine = create_engine(
            database_url,
            connect_args=connect_args,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            pool_timeout=30,
            pool_recycle=240,
        )

    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False)
    return _engine


def reset_engine() -> None:
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


def session_factory(settings: Settings) -> sessionmaker:
    get_engine(settings)
    assert _SessionLocal is not None
    return _SessionLocal


def get_session(settings: Settings) -> Session:
    return session_factory(settings)()


def apply_sql_file(engine: Engine, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    raw = engine.raw_connection()
    try:
        cursor = raw.cursor()
        cursor.execute(sql)
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()


def migrate(engine: Engine, settings: Settings) -> None:
    if is_sqlite(engine):
        from app.sqlite_schema import create_sqlite_schema

        create_sqlite_schema(engine)
        return
    apply_sql_file(engine, SERVICE_ROOT / "migrations" / "create_property_pulse.sql")
