"""Helper utilities for PostgreSQL database tests."""

import os
from pathlib import Path
from urllib.parse import urlparse
import pytest
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text

from app.config import get_database_url
from app.db.session import normalize_database_url

ALEMBIC_INI_PATH = Path(__file__).resolve().parents[1] / "alembic.ini"


def get_alembic_config(db_url: str | None = None) -> Config:
    """Return an Alembic Config pointing to the project alembic.ini."""
    cfg = Config(str(ALEMBIC_INI_PATH))
    if db_url:
        cfg.set_main_option("sqlalchemy.url", normalize_database_url(db_url))
    return cfg


def verify_database_name(url: str) -> str:
    """Ensure database name is 'predictlabel' or ends with '_test'."""
    parsed = urlparse(url)
    db_name = parsed.path.lstrip("/")
    if not (db_name == "predictlabel" or db_name.endswith("_test")):
        raise ValueError(
            f"Refusing to run DB tests on database '{db_name}'. "
            "Must be 'predictlabel' or end with '_test'."
        )
    return db_name


def get_test_db_engine() -> Engine:
    """Return an engine if PostgreSQL is reachable, otherwise skip the test."""
    raw_url = os.environ.get("DATABASE_URL")
    if not raw_url:
        # Check if default works or skip
        raw_url = get_database_url()

    url = normalize_database_url(raw_url)
    try:
        verify_database_name(url)
    except ValueError as exc:
        pytest.fail(str(exc))

    engine = create_engine(url, connect_args={"connect_timeout": 2})
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        engine.dispose()
        pytest.skip(f"PostgreSQL server not reachable ({exc})")

    return engine


def clean_tables(engine: Engine) -> None:
    """Truncate tables if they exist."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "DO $$ BEGIN "
                "IF EXISTS (SELECT FROM pg_tables WHERE tablename = 'results') THEN "
                "  TRUNCATE TABLE results CASCADE; "
                "END IF; "
                "IF EXISTS (SELECT FROM pg_tables WHERE tablename = 'jobs') THEN "
                "  TRUNCATE TABLE jobs CASCADE; "
                "END IF; "
                "END $$;"
            )
        )
