"""Tests for PostgresJobStore."""

import threading
from datetime import datetime, timezone
import pytest
from sqlalchemy.orm import sessionmaker

from app.db.store import PostgresJobStore
from app.jobs import JobStore
from app.main import create_app
from app.schemas import CheckResult, NormalizedReport, Report
from tests.db_test_utils import clean_tables, get_test_db_engine


def _fake_report() -> Report:
    """Build a minimal valid Report for testing."""
    normalized = NormalizedReport(
        url="https://example.com",
        scanned_at=datetime.now(timezone.utc),
        pages_scanned=1,
        checks=[
            CheckResult(
                check_id="alt_text",
                wcag_criterion="1.1.1",
                level="A",
                scope="required",
                status="pass",
                confidence=1.0,
            ),
        ],
    )
    return Report(
        normalized=normalized,
        language="en",
        report_text="All good.",
    )


def test_create_app_store_switch(monkeypatch):
    """create_app uses JobStore when memory, PostgresJobStore when postgres."""
    monkeypatch.setenv("JOB_STORE", "memory")
    app_mem = create_app()
    assert isinstance(app_mem.state.store, JobStore)

    monkeypatch.setenv("JOB_STORE", "postgres")
    app_pg = create_app()
    assert isinstance(app_pg.state.store, PostgresJobStore)


@pytest.fixture
def pg_store():
    engine = get_test_db_engine()
    clean_tables(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    store = PostgresJobStore(session_factory=factory)
    yield store
    clean_tables(engine)


def test_create_and_get(pg_store):
    job_id = pg_store.create()
    result = pg_store.get(job_id)
    assert result is not None
    assert result.status.status == "queued"
    assert result.report is None


def test_unknown_id_returns_none(pg_store):
    assert pg_store.get("nonexistent") is None


def test_update_status_unknown_raises(pg_store):
    with pytest.raises(KeyError):
        pg_store.update_status("nonexistent", "crawling")


def test_set_error_unknown_raises(pg_store):
    with pytest.raises(KeyError):
        pg_store.set_error("nonexistent", "oops")


def test_set_report_unknown_raises(pg_store):
    with pytest.raises(KeyError):
        pg_store.set_report("nonexistent", _fake_report())


def test_full_success_flow(pg_store):
    job_id = pg_store.create()
    pg_store.update_status(job_id, "crawling")
    pg_store.update_status(job_id, "scanning")
    pg_store.update_status(job_id, "generating_report")
    report = _fake_report()
    pg_store.set_report(job_id, report)

    result = pg_store.get(job_id)
    assert result is not None
    assert result.status.status == "done"
    assert result.report is not None
    assert result.report.language == report.language
    assert result.report.report_text == report.report_text
    assert result.report.normalized.url == report.normalized.url
    assert len(result.report.normalized.checks) == 1
    assert result.report.normalized.checks[0].check_id == "alt_text"


def test_failed_has_error(pg_store):
    job_id = pg_store.create()
    pg_store.set_error(job_id, "Something broke")
    result = pg_store.get(job_id)
    assert result is not None
    assert result.status.status == "failed"
    assert result.status.error == "Something broke"
    assert result.report is None


def test_blank_error_becomes_unknown(pg_store):
    job_id = pg_store.create()
    pg_store.set_error(job_id, "   ")
    result = pg_store.get(job_id)
    assert result is not None
    assert result.status.error == "Unknown error"


def test_done_ignores_update(pg_store):
    job_id = pg_store.create()
    pg_store.set_report(job_id, _fake_report())
    pg_store.update_status(job_id, "crawling")
    pg_store.set_error(job_id, "too late")
    result = pg_store.get(job_id)
    assert result is not None
    assert result.status.status == "done"


def test_failed_ignores_update(pg_store):
    job_id = pg_store.create()
    pg_store.set_error(job_id, "oops")
    pg_store.update_status(job_id, "scanning")
    pg_store.set_report(job_id, _fake_report())
    result = pg_store.get(job_id)
    assert result is not None
    assert result.status.status == "failed"


def test_try_create_respects_cap(pg_store):
    ids = []
    for _ in range(5):
        jid = pg_store.try_create(3)
        if jid:
            ids.append(jid)
    assert len(ids) == 3


def test_try_create_thread_safety():
    engine = get_test_db_engine()
    clean_tables(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    results: list[str | None] = [None] * 10
    barrier = threading.Barrier(10)

    def worker(idx: int) -> None:
        barrier.wait()
        store = PostgresJobStore(session_factory=factory)
        results[idx] = store.try_create(3)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    clean_tables(engine)
    created = [r for r in results if r is not None]
    assert len(created) == 3


def test_persistence_across_store_restarts():
    engine = get_test_db_engine()
    clean_tables(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    store1 = PostgresJobStore(session_factory=factory)
    job_id = store1.create()
    store1.update_status(job_id, "crawling")
    report = _fake_report()
    store1.set_report(job_id, report)

    # New store instance on same database simulates restart
    store2 = PostgresJobStore(session_factory=factory)
    result = store2.get(job_id)

    assert result is not None
    assert result.status.status == "done"
    assert result.report is not None
    assert result.report.language == "en"
    assert result.report.report_text == "All good."
    assert result.report.normalized.url == "https://example.com"

    clean_tables(engine)
