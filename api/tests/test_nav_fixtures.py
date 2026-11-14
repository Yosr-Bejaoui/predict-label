from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from app.crawler.crawler import CrawlStatus, PageSnapshot, extract_navigation
from app.scanners.nav_consistency import run_nav_consistency_test

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def page():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        yield browser.new_page()
        browser.close()


def snapshot(page, name):
    url = (FIXTURES / name).resolve().as_uri()
    page.goto(url)
    return PageSnapshot(
        url=url,
        dom=page.content(),
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=0.0,
        status=CrawlStatus.SUCCESS,
        final_url=url,
        nav_structure=extract_navigation(page),
    )


def test_same_menus_pass(page):
    a = snapshot(page, "nav_page_a.html")
    b = snapshot(page, "nav_page_b_clean.html")
    assert run_nav_consistency_test([a, b])[0].status == "pass"


def test_different_menus_fail(page):
    a = snapshot(page, "nav_page_a.html")
    b = snapshot(page, "nav_page_b_different.html")
    finding = run_nav_consistency_test([a, b])[0]
    assert finding.status == "fail"
    assert "different order" in finding.evidence
    assert '"About" -> "Who we are"' in finding.evidence
    assert '"Services"' in finding.evidence


def test_malformed_navigation_hrefs_are_skipped(page):
    page.set_content(
        """
        <nav>
          <a href="http://[bad">broken</a>
          <a href="http://">invalid host</a>
          <a href="javascript:void(0)">script</a>
          <a href="">empty</a>
          <a href="/valid">Valid</a>
        </nav>
        """
    )
    navigation = extract_navigation(page)
    serialized = str(navigation)
    assert "broken" not in serialized
    assert "invalid host" not in serialized
    assert "script" not in serialized
    assert "empty" not in serialized
    assert "Valid" in serialized


def test_nested_navigation_containers_are_discovered_once(page):
    snapshot_path = (FIXTURES / "nav_nested.html").resolve().as_uri()
    page.goto(snapshot_path)
    navigation = extract_navigation(page)

    assert len(navigation) == 2
    serialized = str(navigation)
    assert serialized.count("/home") == 1
    assert serialized.count("/help") == 1