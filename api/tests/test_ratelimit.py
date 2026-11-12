"""Tests for rate limiting on POST /analyze."""

import socket

from starlette.testclient import TestClient

from app.main import create_app
from app.pipeline import PipelineSteps
from app.crawler.crawler import CrawlStatus, PageSnapshot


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


def _steps():
    return PipelineSteps(
        crawl=lambda url, sd: [_ok_snapshot(url)],
        scan=lambda snaps: (_ for _ in ()).throw(
            NotImplementedError("scan not wired yet")
        ),
    )


def test_rate_limit_429(monkeypatch):
    """The 6th POST within a minute returns 429 (default limit is 5/minute)."""
    monkeypatch.setattr(socket, "getaddrinfo", _fake_public)
    client = TestClient(create_app(steps=_steps()))

    codes = []
    for _ in range(6):
        resp = client.post("/analyze", json={"url": "https://example.com"})
        codes.append(resp.status_code)

    assert codes[:5] == [202, 202, 202, 202, 202]
    assert codes[5] == 429
