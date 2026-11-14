"""Tests for Step 1: DB skeleton, URL conversion, and lazy import."""

from app.config import get_database_url, get_job_store_backend
from app.db.session import normalize_database_url, reset_engine


def test_normalize_database_url():
    # standard postgresql://
    assert normalize_database_url("postgresql://user:pass@host:5432/db") == (
        "postgresql+psycopg://user:pass@host:5432/db"
    )
    # legacy postgres://
    assert normalize_database_url("postgres://user:pass@host:5432/db") == (
        "postgresql+psycopg://user:pass@host:5432/db"
    )
    # already has psycopg driver
    assert normalize_database_url("postgresql+psycopg://user:pass@host:5432/db") == (
        "postgresql+psycopg://user:pass@host:5432/db"
    )
    # empty or None
    assert normalize_database_url("") == ""


def test_config_getters_default():
    assert get_job_store_backend() == "memory"
    assert "postgresql://" in get_database_url()


def test_config_getters_custom(monkeypatch):
    monkeypatch.setenv("JOB_STORE", "postgres")
    monkeypatch.setenv("DATABASE_URL", "postgresql://custom:5432/test")
    assert get_job_store_backend() == "postgres"
    assert get_database_url() == "postgresql://custom:5432/test"


def test_import_does_not_open_connection(monkeypatch):
    """Importing app.db and app.main must not instantiate the engine or connect."""
    reset_engine()

    # If an engine was created or connected at import time, pointing DATABASE_URL
    # to an invalid non-existent port/host would fail or create global engine.
    monkeypatch.setenv("DATABASE_URL", "postgresql://invalid-host:9999/does_not_exist")

    # Ensure app.db and app.main are imported without error
    import app.db
    import app.main

    # Also verify the lazy engine remains None
    assert app.db.session._engine is None
