"""Tests for config and health endpoint."""

import logging

from starlette.testclient import TestClient

from app.config import (
    find_project_root,
    get_analyze_rate_limit,
    get_cors_origins,
    get_max_active_jobs,
)
from app.main import create_app


# ── config tests ───────────────────────────────────────────────


def test_cors_origins_default():
    assert get_cors_origins() == ["http://localhost:5173"]


def test_cors_origins_custom(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "http://a.com, http://b.com")
    assert get_cors_origins() == ["http://a.com", "http://b.com"]


def test_analyze_rate_limit_default():
    assert get_analyze_rate_limit() == "5/minute"


def test_analyze_rate_limit_custom(monkeypatch):
    monkeypatch.setenv("ANALYZE_RATE_LIMIT", "10/hour")
    assert get_analyze_rate_limit() == "10/hour"


def test_max_active_jobs_default():
    assert get_max_active_jobs() == 3


def test_max_active_jobs_custom(monkeypatch):
    monkeypatch.setenv("MAX_ACTIVE_JOBS", "7")
    assert get_max_active_jobs() == 7


def test_max_active_jobs_negative(monkeypatch, caplog):
    monkeypatch.setenv("MAX_ACTIVE_JOBS", "-1")
    with caplog.at_level(logging.WARNING):
        assert get_max_active_jobs() == 3
    assert "not a positive int" in caplog.text


def test_max_active_jobs_garbage(monkeypatch, caplog):
    monkeypatch.setenv("MAX_ACTIVE_JOBS", "abc")
    with caplog.at_level(logging.WARNING):
        assert get_max_active_jobs() == 3
    assert "not a positive int" in caplog.text


def test_find_project_root_from_packaged_layout(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "checklist.csv").write_text("common_check_id\n", encoding="utf-8")

    assert find_project_root(tmp_path / "app" / "config.py") == tmp_path


# ── health endpoint ───────────────────────────────────────────


def test_health():
    client = TestClient(create_app())
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}

