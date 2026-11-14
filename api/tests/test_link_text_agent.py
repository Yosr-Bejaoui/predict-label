from types import SimpleNamespace

import pytest

from app.crawler.crawler import CrawlStatus
from app.scanners.link_text_agent import run_llm_text_check

PAGE_URL = "https://example.test/page"


def snapshot(html: str, status: CrawlStatus = CrawlStatus.SUCCESS):
    return SimpleNamespace(url=PAGE_URL, dom=html, status=status)


def llm_result(status: str):
    def fake_llm(_system: str, _user: str) -> str:
        return (
            '{"results": [{"id": 1, "status": "'
            + status
            + '", "reason": "test"}]}'
        )

    return fake_llm


@pytest.mark.parametrize("status", ["pass", "fail", "unsure"])
def test_link_findings_prefix_page_evidence(status):
    findings = run_llm_text_check(
        [snapshot('<a href="/support">Contact support</a>')],
        llm=llm_result(status),
    )
    link_finding = findings[0]
    assert link_finding.evidence.startswith(f"[{PAGE_URL}] ")


def test_not_applicable_finding_prefixes_page_evidence():
    findings = run_llm_text_check([snapshot("<p>No links or images.</p>")], llm=llm_result("pass"))
    assert all(finding.evidence.startswith(f"[{PAGE_URL}] ") for finding in findings)


def test_not_checked_finding_prefixes_page_evidence():
    def unavailable_llm(_system: str, _user: str) -> str:
        raise RuntimeError("LLM unavailable")

    findings = run_llm_text_check(
        [snapshot('<a href="/support">Contact support</a>')],
        llm=unavailable_llm,
    )
    assert all(finding.evidence.startswith(f"[{PAGE_URL}] ") for finding in findings)


def test_not_checked_failed_crawl_uses_snapshot_url():
    findings = run_llm_text_check(
        [snapshot("", status=CrawlStatus.CRAWL_FAILED)],
    )
    assert all(finding.evidence.startswith(f"[{PAGE_URL}] ") for finding in findings)
