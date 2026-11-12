"""Tests for POST /analyze and GET /result/{job_id}."""

import socket
from datetime import datetime, timezone

from starlette.testclient import TestClient

from app.crawler.crawler import CrawlStatus, PageSnapshot
from app.jobs import JobStore
from app.main import create_app
from app.pipeline import PipelineSteps
from app.schemas import CheckResult, NormalizedReport, Report


def _fake_public(host, port, family=0, type_=0, proto=0, flags=0):
    return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]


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


def _full_steps() -> PipelineSteps:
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


def test_post_analyze_returns_202(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    client = TestClient(create_app(steps=_full_steps()))
    resp = client.post("/analyze", json={"url": "https://example.com"})
    assert resp.status_code == 202
    assert "job_id" in resp.json()


def test_get_result_done(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    client = TestClient(create_app(steps=_full_steps()))
    resp = client.post("/analyze", json={"url": "https://example.com"})
    job_id = resp.json()["job_id"]
    result = client.get(f"/result/{job_id}")
    assert result.status_code == 200
    body = result.json()
    assert body["status"]["status"] == "done"
    assert body["report"] is not None


def test_get_result_failed(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    steps = PipelineSteps(
        crawl=lambda url, sd: [_ok_snapshot(url)],
        scan=lambda snaps: (_ for _ in ()).throw(ValueError("bad")),
    )
    client = TestClient(create_app(steps=steps))
    resp = client.post("/analyze", json={"url": "https://example.com"})
    job_id = resp.json()["job_id"]
    result = client.get(f"/result/{job_id}")
    assert result.status_code == 200
    body = result.json()
    assert body["status"]["status"] == "failed"
    assert body["status"]["error"]


def test_get_result_unknown():
    client = TestClient(create_app())
    resp = client.get("/result/nonexistent")
    assert resp.status_code == 404


def test_invalid_body():
    client = TestClient(create_app())
    resp = client.post("/analyze", json={"url": "not a url"})
    assert resp.status_code == 422


def test_private_ip_400():
    client = TestClient(create_app())
    resp = client.post("/analyze", json={"url": "http://127.0.0.1"})
    assert resp.status_code == 400


def test_link_local_400():
    client = TestClient(create_app())
    resp = client.post("/analyze", json={"url": "http://169.254.169.254"})
    assert resp.status_code == 400


def test_job_cap_429():
    """Pre-create 3 unfinished jobs, then POST -> 429."""
    store = JobStore()
    for _ in range(3):
        store.create()
    client = TestClient(create_app(steps=_full_steps(), store=store))
    resp = client.post("/analyze", json={"url": "http://93.184.216.34"})
    assert resp.status_code == 429
