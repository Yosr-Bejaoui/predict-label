"""Tests for the in-memory JobStore."""

import threading
from datetime import datetime, timezone

import pytest

from app.jobs import JobStore
from app.schemas import (
    CheckResult,
    NormalizedReport,
    Report,
)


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


# ── basic flow ────────────────────────────────────────────────


def test_create_and_get():
    store = JobStore()
    job_id = store.create()
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "queued"
    assert result.report is None


def test_unknown_id_returns_none():
    store = JobStore()
    assert store.get("nonexistent") is None


def test_update_status_unknown_raises():
    store = JobStore()
    with pytest.raises(KeyError):
        store.update_status("nonexistent", "crawling")


def test_set_error_unknown_raises():
    store = JobStore()
    with pytest.raises(KeyError):
        store.set_error("nonexistent", "oops")


def test_set_report_unknown_raises():
    store = JobStore()
    with pytest.raises(KeyError):
        store.set_report("nonexistent", _fake_report())


def test_full_success_flow():
    store = JobStore()
    job_id = store.create()
    store.update_status(job_id, "crawling")
    store.update_status(job_id, "scanning")
    store.update_status(job_id, "generating_report")
    store.set_report(job_id, _fake_report())

    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "done"
    assert result.report is not None


def test_failed_has_error():
    store = JobStore()
    job_id = store.create()
    store.set_error(job_id, "Something broke")
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "failed"
    assert result.status.error == "Something broke"
    assert result.report is None


def test_blank_error_becomes_unknown():
    store = JobStore()
    job_id = store.create()
    store.set_error(job_id, "   ")
    result = store.get(job_id)
    assert result is not None
    assert result.status.error == "Unknown error"


# ── terminal states don't change ──────────────────────────────


def test_done_ignores_update():
    store = JobStore()
    job_id = store.create()
    store.set_report(job_id, _fake_report())
    store.update_status(job_id, "crawling")  # ignored
    store.set_error(job_id, "too late")      # ignored
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "done"


def test_failed_ignores_update():
    store = JobStore()
    job_id = store.create()
    store.set_error(job_id, "oops")
    store.update_status(job_id, "scanning")  # ignored
    store.set_report(job_id, _fake_report()) # ignored
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "failed"


# ── try_create concurrency ────────────────────────────────────


def test_try_create_respects_cap():
    store = JobStore()
    ids = []
    for _ in range(5):
        jid = store.try_create(3)
        if jid:
            ids.append(jid)
    assert len(ids) == 3


def test_try_create_thread_safety():
    store = JobStore()
    results: list[str | None] = [None] * 10
    barrier = threading.Barrier(10)

    def worker(idx: int) -> None:
        barrier.wait()
        results[idx] = store.try_create(3)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    created = [r for r in results if r is not None]
    assert len(created) == 3
