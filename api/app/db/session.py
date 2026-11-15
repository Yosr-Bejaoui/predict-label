"""Database session management and engine creation."""

import re
from typing import Any
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_database_url

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def normalize_database_url(url: str) -> str:
    """Ensure PostgreSQL URL uses the psycopg (v3) driver."""
    if not url:
        return url
    if url.startswith("postgresql+psycopg://"):
        return url
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    # If generic postgresql without driver
    return re.sub(r"^postgresql(\+[a-zA-Z0-9_]+)?://", "postgresql+psycopg://", url)


def get_engine(**kwargs: Any) -> Engine:
    """Return the global SQLAlchemy Engine, initializing it lazily if needed."""
    global _engine
    if _engine is None:
        raw_url = get_database_url()
        driver_url = normalize_database_url(raw_url)
        _engine = create_engine(driver_url, **kwargs)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the global sessionmaker, initializing it lazily if needed."""
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_engine(), expire_on_commit=False)
    return _session_factory


def reset_engine() -> None:
    """Dispose current engine and reset lazy globals (primarily for tests)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
