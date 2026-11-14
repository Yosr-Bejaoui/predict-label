"""Tests for Alembic migrations: upgrade head and downgrade base."""

import pytest
from alembic import command
from sqlalchemy import inspect

from app.config import get_database_url
from tests.db_test_utils import (
    get_alembic_config,
    get_test_db_engine,
    verify_database_name,
)


def test_migrations_upgrade_and_downgrade():
    engine = get_test_db_engine()
    raw_url = get_database_url()
    verify_database_name(raw_url)
    cfg = get_alembic_config(raw_url)

    # 1. Downgrade to base first in case tables already exist
    try:
        command.downgrade(cfg, "base")
    except Exception:
        pass

    # 2. Run upgrade head
    command.upgrade(cfg, "head")

    # Verify tables and columns exist
    insp = inspect(engine)
    tables = insp.get_table_names()
    assert "jobs" in tables
    assert "results" in tables

    jobs_cols = {c["name"] for c in insp.get_columns("jobs")}
    assert {"id", "url", "status", "created_at", "finished_at", "error"}.issubset(jobs_cols)

    results_cols = {c["name"] for c in insp.get_columns("results")}
    assert {
        "job_id",
        "report_json",
        "normalized_json",
        "report_text",
        "pdf_path",
        "input_hash",
    }.issubset(results_cols)

    # 3. Run downgrade base
    command.downgrade(cfg, "base")

    insp = inspect(engine)
    tables_after = insp.get_table_names()
    assert "results" not in tables_after
    assert "jobs" not in tables_after

    # Re-upgrade head to leave DB ready
    command.upgrade(cfg, "head")


def test_refuse_wrong_database_name():
    with pytest.raises(ValueError, match="Refusing to run DB tests"):
        verify_database_name("postgresql://user:pass@localhost:5432/production_db")
