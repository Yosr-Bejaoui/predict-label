"""Tests for the pipeline module."""

from datetime import datetime, timezone

from app import pipeline as pipeline_module
from app.crawler.crawler import CrawlStatus, PageSnapshot
from app.jobs import JobStore
from app.pipeline import PipelineSteps, build_raw_deterministic, run_job
from app.schemas import CheckResult, NormalizedReport, Report


def _ok_snapshot(url: str = "https://example.com") -> PageSnapshot:
    return PageSnapshot(
        url=url,
        dom="<html></html>",
        screenshot_path="/tmp/s.png",
        a11y_tree=[],
        load_time_ms=100,
        status=CrawlStatus.SUCCESS,
        final_url=url,
    )


def _failed_snapshot(error: str = "Timed out") -> PageSnapshot:
    return PageSnapshot(
        url="https://example.com",
        dom="",
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=0,
        status=CrawlStatus.CRAWL_FAILED,
        final_url="https://example.com",
        error=error,
    )


def _fake_report() -> Report:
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
    return Report(normalized=normalized, language="en", report_text="All good.")


def _full_steps() -> PipelineSteps:
    """Pipeline steps that succeed end to end."""
    return PipelineSteps(
        crawl=lambda url, screenshots_dir: [_ok_snapshot(url)],
        scan=lambda snaps: {"raw_deterministic": {}, "agent_findings": []},
        normalize=lambda url, snaps, scan: NormalizedReport(
            url=url,
            scanned_at=datetime.now(timezone.utc),
            pages_scanned=len(snaps),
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
        ),
        write_report=lambda norm, lang: Report(
            normalized=norm, language=lang, report_text="Done."
        ),
    )


# ── success path ──────────────────────────────────────────────


def test_success_path():
    store = JobStore()
    job_id = store.create()
    steps = _full_steps()
    run_job(job_id, "https://example.com", "en", store, steps)
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "done"
    assert result.report is not None


# ── each step raising ─────────────────────────────────────────


def test_scan_value_error():
    store = JobStore()
    job_id = store.create()
    steps = PipelineSteps(
        crawl=lambda url, sd: [_ok_snapshot(url)],
        scan=lambda snaps: (_ for _ in ()).throw(ValueError("bad input")),
    )
    run_job(job_id, "https://example.com", "en", store, steps)
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "failed"
    assert "ValueError" in result.status.error


def test_default_pipeline_runs_all_stages(monkeypatch, tmp_path):
    calls = []

    def fake_deterministic(snapshot, *, is_homepage):
        calls.append((snapshot.url, is_homepage))
        return {
            "axe": {
                "status": "ok",
                "raw": {
                    "violations": [
                        {
                            "id": "image-alt",
                            "nodes": [{"target": ["img"]}],
                            "help": "Images must have alternate text",
                        },
                    ],
                    "incomplete": [],
                    "passes": [],
                    "inapplicable": [],
                },
            },
            "lighthouse": {"status": "error", "raw": None},
            "wave": {"status": "skipped", "raw": None},
        }

    monkeypatch.setattr(
        pipeline_module,
        "run_deterministic_scanners",
        fake_deterministic,
    )
    monkeypatch.setattr(pipeline_module, "run_agent_scanners", lambda snapshots: [])
    monkeypatch.setenv("REPORT_CACHE_DIR", str(tmp_path / "reports"))
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    store = JobStore()
    job_id = store.create()
    steps = PipelineSteps(
        crawl=lambda url, sd: [
            _ok_snapshot(url),
            _ok_snapshot("https://example.com/about"),
        ],
    )
    run_job(job_id, "https://example.com", "en", store, steps)
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "done"
    assert result.report is not None
    assert result.report.normalized.pages_scanned == 2
    alt_text = next(
        check for check in result.report.normalized.checks if check.check_id == "alt_text"
    )
    assert alt_text.status == "fail"
    assert calls == [
        ("https://example.com", True),
        ("https://example.com/about", False),
    ]


def test_normalize_raises():
    store = JobStore()
    job_id = store.create()
    steps = PipelineSteps(
        crawl=lambda url, sd: [_ok_snapshot(url)],
        scan=lambda snaps: {},
        normalize=lambda u, s, o: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    run_job(job_id, "https://example.com", "en", store, steps)
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "failed"
    assert "RuntimeError" in result.status.error


def test_write_report_raises():
    store = JobStore()
    job_id = store.create()
    norm = NormalizedReport(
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
    steps = PipelineSteps(
        crawl=lambda url, sd: [_ok_snapshot(url)],
        scan=lambda snaps: {},
        normalize=lambda u, s, o: norm,
        write_report=lambda n, lang: (_ for _ in ()).throw(TypeError("oops")),
    )
    run_job(job_id, "https://example.com", "en", store, steps)
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "failed"
    assert "TypeError" in result.status.error


def test_secret_not_leaked():
    """RuntimeError message with a secret must not appear in stored error."""
    store = JobStore()
    job_id = store.create()
    steps = PipelineSteps(
        crawl=lambda url, sd: [_ok_snapshot(url)],
        scan=lambda snaps: (_ for _ in ()).throw(
            RuntimeError("key=SECRET123 leaked")
        ),
    )
    run_job(job_id, "https://example.com", "en", store, steps)
    result = store.get(job_id)
    assert result is not None
    assert "SECRET123" not in result.status.error
    assert "Traceback" not in result.status.error


# ── crawl failures ────────────────────────────────────────────


def test_crawl_failed_homepage():
    store = JobStore()
    job_id = store.create()
    steps = PipelineSteps(
        crawl=lambda url, sd: [_failed_snapshot("Connection refused")],
    )
    run_job(job_id, "https://example.com", "en", store, steps)
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "failed"
    assert "Connection refused" in result.status.error


def test_empty_crawl():
    store = JobStore()
    job_id = store.create()
    steps = PipelineSteps(crawl=lambda url, sd: [])
    run_job(job_id, "https://example.com", "en", store, steps)
    result = store.get(job_id)
    assert result is not None
    assert result.status.status == "failed"


def test_failed_inner_pages_filtered():
    """Only non-CRAWL_FAILED snapshots are passed to scan."""
    received = []

    def capture_scan(snaps):
        received.extend(snaps)
        return {}

    store = JobStore()
    job_id = store.create()
    steps = PipelineSteps(
        crawl=lambda url, sd: [
            _ok_snapshot("https://example.com"),
            _failed_snapshot("inner fail"),
            _ok_snapshot("https://example.com/about"),
        ],
        scan=capture_scan,
        normalize=lambda u, s, o: NormalizedReport(
            url=u,
            scanned_at=datetime.now(timezone.utc),
            pages_scanned=len(s),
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
        ),
        write_report=lambda n, lang: Report(
            normalized=n, language=lang, report_text="ok"
        ),
    )
    run_job(job_id, "https://example.com", "en", store, steps)
    assert len(received) == 2
    assert all(s.status == CrawlStatus.SUCCESS for s in received)


def test_run_job_unknown_id_does_not_raise():
    """run_job should swallow errors even if the job_id doesn't exist."""
    store = JobStore()
    steps = _full_steps()
    run_job("nonexistent", "https://example.com", "en", store, steps)


# ── build_raw_deterministic ───────────────────────────────────


def test_build_raw_deterministic_basic():
    results = {
        "https://a.com": {
            "axe": {"status": "ok", "raw": {"violations": []}},
            "wave": {"status": "error", "raw": None},
        },
        "https://b.com": {
            "axe": {"status": "ok", "raw": {"violations": [1]}},
            "lighthouse": {"status": "ok", "raw": {"score": 90}},
        },
    }
    out = build_raw_deterministic(results)
    assert "axe" in out
    assert "lighthouse" in out
    assert "wave" not in out
    assert out["axe"]["https://a.com"] == {"violations": []}
    assert out["axe"]["https://b.com"] == {"violations": [1]}
    assert out["lighthouse"]["https://b.com"] == {"score": 90}


def test_build_raw_deterministic_empty():
    assert build_raw_deterministic({}) == {}


def test_build_raw_deterministic_no_ok():
    results = {
        "https://a.com": {
            "axe": {"status": "error", "raw": None},
        },
    }
    assert build_raw_deterministic(results) == {}
