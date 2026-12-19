"""Integration tests – full round-trips through the API."""

import socket
from datetime import datetime, timezone

from starlette.testclient import TestClient

from app.crawler.crawler import CrawlStatus, PageSnapshot
from app.jobs import JobStore
from app.main import create_app
from app.pipeline import PipelineSteps
from app.schemas import CheckResult, NormalizedReport, Report


# ── helpers ───────────────────────────────────────────────────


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


class TrackingStore(JobStore):
    """JobStore subclass that records every status assigned."""

    def __init__(self):
        super().__init__()
        self.transitions: dict[str, list[str]] = {}

    def create(self) -> str:
        job_id = super().create()
        self.transitions[job_id] = ["queued"]
        return job_id

    def try_create(self, max_active: int, url: str | None = None) -> str | None:
        job_id = super().try_create(max_active, url)
        if job_id is not None:
            self.transitions[job_id] = ["queued"]
        return job_id

    def update_status(self, job_id: str, status: str) -> None:
        super().update_status(job_id, status)
        self.transitions.setdefault(job_id, []).append(status)

    def set_report(self, job_id: str, report: Report) -> None:
        super().set_report(job_id, report)
        self.transitions.setdefault(job_id, []).append("done")

    def set_error(self, job_id: str, message: str) -> None:
        super().set_error(job_id, message)
        self.transitions.setdefault(job_id, []).append("failed")


# ── tests ─────────────────────────────────────────────────────


def test_post_returns_202_with_job_id(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    client = TestClient(create_app(steps=_full_steps()))
    resp = client.post("/analyze", json={"url": "https://example.com"})
    assert resp.status_code == 202
    assert "job_id" in resp.json()


def test_full_report_round_trip(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    client = TestClient(create_app(steps=_full_steps()))
    post = client.post("/analyze", json={"url": "https://example.com"})
    job_id = post.json()["job_id"]
    result = client.get(f"/result/{job_id}")
    assert result.status_code == 200
    body = result.json()
    assert body["status"]["status"] == "done"
    assert body["report"]["normalized"]["checks"][0]["check_id"] == "alt_text"


def test_failed_job_shows_error(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    steps = PipelineSteps(
        crawl=lambda url, sd: [_ok_snapshot(url)],
        scan=lambda snaps: (_ for _ in ()).throw(ValueError("bad data")),
    )
    client = TestClient(create_app(steps=steps))
    post = client.post("/analyze", json={"url": "https://example.com"})
    job_id = post.json()["job_id"]
    result = client.get(f"/result/{job_id}")
    assert result.status_code == 200
    body = result.json()
    assert body["status"]["status"] == "failed"
    assert body["status"]["error"]
    assert body["report"] is None


def test_unknown_job_404():
    client = TestClient(create_app())
    resp = client.get("/result/nonexistent-id")
    assert resp.status_code == 404


def test_invalid_body_422():
    client = TestClient(create_app())
    resp = client.post("/analyze", json={"url": "not a url"})
    assert resp.status_code == 422


def test_private_ip_400_loopback():
    client = TestClient(create_app())
    resp = client.post("/analyze", json={"url": "http://127.0.0.1"})
    assert resp.status_code == 400


def test_private_ip_400_link_local():
    client = TestClient(create_app())
    resp = client.post("/analyze", json={"url": "http://169.254.169.254"})
    assert resp.status_code == 400


def test_status_transition_order(monkeypatch):
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    store = TrackingStore()
    client = TestClient(create_app(steps=_full_steps(), store=store))
    post = client.post("/analyze", json={"url": "https://example.com"})
    job_id = post.json()["job_id"]
    assert store.transitions[job_id] == [
        "queued", "crawling", "scanning", "generating_report", "done",
    ]


def test_rate_limit_6th_request_429(monkeypatch):
    """The 6th POST within a minute should return 429."""
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    client = TestClient(create_app(steps=_full_steps()))
    codes = []
    for _ in range(6):
        resp = client.post("/analyze", json={"url": "https://example.com"})
        codes.append(resp.status_code)
    assert codes[:5] == [202] * 5
    assert codes[5] == 429


def test_job_cap_429_pre_created():
    """Pre-create 3 unfinished jobs -> next POST returns 429."""
    store = JobStore()
    for _ in range(3):
        store.create()
    client = TestClient(create_app(steps=_full_steps(), store=store))
    resp = client.post("/analyze", json={"url": "http://93.184.216.34"})
    assert resp.status_code == 429
