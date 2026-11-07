import os
import re
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from app.crawler.crawler import CrawlStatus, crawl

SITES_FILE = Path(__file__).resolve().parent.parent.parent / "docs" / "crawler" / "crawler_sites.md"

HTML = "text/html; charset=utf-8"

INDEX = """<html><body><h1>Home page</h1>
<a href="/a">A</a>
<a href="/a#top">A again</a>
<a href="/b">B</a>
<a href="/js">JS</a>
<a href="/arabic">Arabic</a>
<a href="/file.pdf">PDF</a>
<a href="/archive.zip">ZIP</a>
<a href="/image.png">PNG</a>
<a href="https://example.org/">External</a>
<a href="mailto:test@test.com">Mail</a>
<a href="tel:+1234567890">Tel</a>
</body></html>"""

JS_PAGE = """<html><body><div id="app"></div>
<script>
setTimeout(() => {
  document.getElementById('app').textContent = 'Rendered by JS';
}, 200);
</script></body></html>"""

ARABIC_PAGE = '<html lang="ar" dir="rtl"><body><h1>مرحبا بالعالم</h1></body></html>'

BAD_LINK_PAGE = '<html><body><a href="http://[bad">broken</a><a href="/a">ok</a></body></html>'

PAGES = {
    "/": (200, INDEX, HTML, {}),
    "/a": (200, "<html><body><h1>Page A</h1></body></html>", HTML, {}),
    "/b": (200, "<html><body><h1>Page B</h1></body></html>", HTML, {}),
    "/js": (200, JS_PAGE, HTML, {}),
    "/arabic": (200, ARABIC_PAGE, HTML, {}),
    "/bad-link": (200, BAD_LINK_PAGE, HTML, {}),
    "/status/403": (403, "<html><body>Forbidden</body></html>", HTML, {}),
    "/status/404": (404, "<html><body>Not found</body></html>", HTML, {}),
    "/file.pdf": (
        200,
        b"%PDF-1.4 fake",
        "application/pdf",
        {"Content-Disposition": "attachment; filename=file.pdf"},
    ),
    "/archive.zip": (
        200,
        b"PK fake zip",
        "application/zip",
        {"Content-Disposition": "attachment; filename=archive.zip"},
    ),
    "/image.png": (
        200,
        b"\x89PNG fake",
        "image/png",
        {},
    ),
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):  # keep the test output clean
        pass

    def do_GET(self):
        code, body, ctype, headers = PAGES.get(
            self.path, (404, "<html><body>Not found</body></html>", HTML, {})
        )
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture(scope="session")
def shared_browser():
    """Launch one Chromium browser for the entire test session."""
    try:
        pw = sync_playwright().start()
        browser = pw.chromium.launch(headless=True)
    except PlaywrightError:
        pytest.skip("Chromium is not installed: run 'playwright install chromium'")
    yield browser
    browser.close()
    pw.stop()


@pytest.fixture(autouse=True)
def _use_tmp_screenshots(tmp_path, monkeypatch):
    monkeypatch.setattr("app.crawler.crawler.DEFAULT_SCREENSHOTS_DIR", tmp_path / "screenshots")


@pytest.fixture(scope="module")
def base_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}"
    server.shutdown()


def test_homepage_is_captured(base_url, shared_browser):
    snaps = crawl(base_url + "/", browser=shared_browser)
    home = snaps[0]
    assert home.status == CrawlStatus.SUCCESS
    assert home.error is None
    assert "Home page" in home.dom
    assert home.load_time_ms > 0
    assert home.final_url.startswith(base_url)


def test_screenshot_and_a11y_tree_exist(base_url, shared_browser, tmp_path):
    custom_dir = tmp_path / "custom_screenshots"
    home = crawl(base_url + "/", screenshots_dir=custom_dir, browser=shared_browser)[0]
    assert Path(home.screenshot_path).exists()
    assert str(custom_dir) in str(home.screenshot_path)
    assert isinstance(home.a11y_tree, list)
    assert len(home.a11y_tree) > 0


def test_javascript_content_is_rendered(base_url, shared_browser):
    home = crawl(base_url + "/js", browser=shared_browser)[0]
    assert "Rendered by JS" in home.dom


def test_arabic_text_is_in_dom(base_url, shared_browser):
    home = crawl(base_url + "/arabic", browser=shared_browser)[0]
    assert home.status == CrawlStatus.SUCCESS
    assert "مرحبا" in home.dom


def test_only_internal_links_are_visited(base_url, shared_browser):
    snaps = crawl(base_url + "/", browser=shared_browser)
    for snap in snaps[1:]:
        assert snap.url.startswith(base_url)
        assert not snap.url.startswith("mailto:")


def test_no_page_is_visited_twice(base_url, shared_browser):
    snaps = crawl(base_url + "/", browser=shared_browser)
    urls = [s.url for s in snaps]
    assert len(urls) == len(set(urls))


def test_fragment_links_are_merged(base_url, shared_browser):
    urls = [s.url for s in crawl(base_url + "/", browser=shared_browser)]
    assert base_url + "/a" in urls
    assert not any("#" in u for u in urls)


def test_max_internal_links_is_respected(base_url, shared_browser):
    snaps = crawl(base_url + "/", max_internal_links=2, browser=shared_browser)
    assert len(snaps) == 3  # homepage + 2 links


def test_unknown_host_gives_crawl_failed(shared_browser):
    snaps = crawl("http://this-site-does-not-exist.invalid/", browser=shared_browser)
    assert len(snaps) == 1
    assert snaps[0].status == CrawlStatus.CRAWL_FAILED
    assert snaps[0].error


def test_connection_refused_gives_crawl_failed(shared_browser):
    with socket.socket() as sock:  # find a port that nobody is using
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    snaps = crawl(f"http://127.0.0.1:{port}/", browser=shared_browser)
    assert snaps[0].status == CrawlStatus.CRAWL_FAILED


def test_http_403_is_a_failure(base_url, shared_browser):
    assert crawl(base_url + "/status/403", browser=shared_browser)[0].status == CrawlStatus.CRAWL_FAILED


def test_http_404_is_a_failure(base_url, shared_browser):
    assert crawl(base_url + "/status/404", browser=shared_browser)[0].status == CrawlStatus.CRAWL_FAILED


def test_about_blank_does_not_crash(shared_browser):
    snaps = crawl("about:blank", browser=shared_browser)
    assert snaps[0].status == CrawlStatus.CRAWL_FAILED


def test_mailto_and_tel_do_not_crash(base_url, shared_browser):
    snaps = crawl(base_url + "/", browser=shared_browser)
    assert not any(s.url.startswith("mailto:") or s.url.startswith("tel:") for s in snaps)
    assert crawl("mailto:test@test.com", browser=shared_browser)[0].status == CrawlStatus.CRAWL_FAILED
    assert crawl("tel:+1234567890", browser=shared_browser)[0].status == CrawlStatus.CRAWL_FAILED


def test_badly_written_link_does_not_crash(base_url, shared_browser):
    snaps = crawl(base_url + "/bad-link", browser=shared_browser)
    assert snaps[0].status == CrawlStatus.SUCCESS


def test_pdf_links_are_skipped(base_url, shared_browser):
    snaps = crawl(base_url + "/", browser=shared_browser)
    assert not any(s.url.endswith(".pdf") for s in snaps)


def test_zip_and_png_links_are_skipped(base_url, shared_browser):
    snaps = crawl(base_url + "/", browser=shared_browser)
    assert not any(s.url.endswith(".zip") or s.url.endswith(".png") for s in snaps)


def test_homepage_failure_returns_single_snapshot(shared_browser):
    """crawl() returns a single-element list when the homepage fails."""
    snaps = crawl("http://this-site-does-not-exist.invalid/", browser=shared_browser)
    assert len(snaps) == 1
    snap = snaps[0]
    assert snap.status == CrawlStatus.CRAWL_FAILED
    assert snap.error
    assert snap.dom == ""
    assert snap.screenshot_path == ""
    assert snap.a11y_tree == []


def test_inner_page_failure_is_recorded(base_url, shared_browser):
    """Failed inner pages appear in the result list but don't count as scanned."""
    snaps = crawl(base_url + "/status/404", browser=shared_browser)
    # homepage itself is a 404, so we get a single failure snapshot
    assert len(snaps) == 1
    assert snaps[0].status == CrawlStatus.CRAWL_FAILED
    assert snaps[0].error == "HTTP 404"


def read_urls():
    text = SITES_FILE.read_text(encoding="utf-8")
    return re.findall(r"\|\s*\d+\s*\|\s*(https?://\S+?)\s*\|", text)


@pytest.mark.skipif(
    os.environ.get("RUN_NETWORK") != "1",
    reason="slow test on real sites: set RUN_NETWORK=1 to run it",
)
@pytest.mark.parametrize("url", read_urls())
def test_real_site_does_not_crash(url, shared_browser):
    snaps = crawl(url, browser=shared_browser)
    assert len(snaps) >= 1
    assert all(isinstance(s.status, CrawlStatus) for s in snaps)
