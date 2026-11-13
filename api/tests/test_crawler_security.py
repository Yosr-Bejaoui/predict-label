# Security tests: the crawler must not reach private or internal addresses.

import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import app.crawler.crawler as crawler_module
from app.crawler.crawler import CrawlStatus, crawl, is_public_url

hits = []  # paths received by the "secret" test server


class QuietHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # keep the test output clean
        pass


class SecretHandler(QuietHandler):
    def do_GET(self):
        hits.append(self.path)
        body = b"<html><body>SECRET</body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def make_redirect_handler(target):
    class RedirectHandler(QuietHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", target)
            self.send_header("Content-Length", "0")
            self.end_headers()

    return RedirectHandler


def start_server(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


@pytest.fixture
def port():
    """A local server that records every visit in `hits`."""
    hits.clear()
    server = start_server(SecretHandler)
    yield server.server_address[1]
    server.shutdown()


# ------------------------------------------------- is_public_url (no browser)


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/",
        "http://[::1]/",
        "http://0.0.0.0/",
        "http://169.254.169.254/",  # cloud metadata
        "http://192.168.1.1/",
        "http://10.0.0.1/",
        "http://172.16.0.1/",
        "http://100.64.0.1/",  # carrier-grade NAT
        "http://[::ffff:127.0.0.1]/",  # IPv4 hidden inside IPv6
        "http://2130706433/",  # 127.0.0.1 written as one number
        "file:///C:/Windows/win.ini",
        "about:blank",
        "ftp://example.org/",
        "http:///no-host",
    ],
)
def test_is_public_url_refuses(url):
    assert is_public_url(url) is False


@pytest.mark.parametrize(
    "url",
    ["http://8.8.8.8/", "https://1.1.1.1/", "http://[2606:4700:4700::1111]/"],
)
def test_is_public_url_accepts_public_addresses(url):
    assert is_public_url(url) is True


# ------------------------------------------------------ crawl (real browser)

browser_test = pytest.mark.usefixtures("require_chromium")


@browser_test
@pytest.mark.parametrize(
    "host",
    [
        "127.0.0.1",
        "localhost",
        "2130706433",  # 127.0.0.1 written as one number
        "0x7f000001",  # 127.0.0.1 written in hexadecimal
        "127.1",  # short form
    ],
)
def test_local_server_is_blocked(port, host):
    snaps = crawl(f"http://{host}:{port}/")
    assert snaps[0].status == CrawlStatus.CRAWL_FAILED
    assert "SECRET" not in snaps[0].dom
    assert hits == []  # the server received NOTHING


@browser_test
@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/",  # cloud metadata
        "http://192.168.1.1/",  # local network
        "http://10.0.0.1/",  # private network
        "http://172.16.0.1/",  # private network
        "http://[::1]/",  # IPv6 localhost
        "http://[::ffff:127.0.0.1]/",  # IPv4 hidden inside IPv6
        "http://0.0.0.0/",
    ],
)
def test_private_addresses_are_blocked(url):
    snaps = crawl(url)
    assert snaps[0].status == CrawlStatus.CRAWL_FAILED
    assert "blocked" in snaps[0].error.lower()
    assert snaps[0].load_time_ms < 2000  # refused at once, no timeout


@browser_test
@pytest.mark.parametrize(
    "url",
    ["file:///C:/Windows/win.ini", "about:blank", "ftp://example.org/"],
)
def test_non_http_schemes_are_refused(url):
    snaps = crawl(url)
    assert snaps[0].status == CrawlStatus.CRAWL_FAILED
    assert snaps[0].error


@browser_test
def test_redirect_to_private_address_is_blocked(port, monkeypatch):
    """A "public" site must not be able to send the crawler to a private address."""
    redirector = start_server(make_redirect_handler(f"http://127.0.0.1:{port}/"))
    redirector_port = redirector.server_address[1]
    # Pretend that only the redirector is a public site. The SECRET server stays private.
    monkeypatch.setattr(crawler_module, "is_public_url", lambda url: f":{redirector_port}/" in url)
    try:
        snaps = crawl(f"http://127.0.0.1:{redirector_port}/")
    finally:
        redirector.shutdown()
    assert snaps[0].status == CrawlStatus.CRAWL_FAILED
    assert "SECRET" not in snaps[0].dom
    assert hits == []  # the SECRET server received NOTHING


# ----------------------------------------------------- public sites (internet)


@browser_test
@pytest.mark.skipif(
    os.environ.get("RUN_NETWORK") != "1",
    reason="needs internet: set RUN_NETWORK=1",
)
@pytest.mark.parametrize(
    "url",
    ["https://books.toscrape.com", "https://www.gov.uk", "https://ar.wikipedia.org"],
)
def test_public_sites_still_work(url):
    assert crawl(url)[0].status == CrawlStatus.SUCCESS
