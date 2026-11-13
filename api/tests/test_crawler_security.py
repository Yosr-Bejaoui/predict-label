# Security tests: the crawler must not reach private or internal addresses.

import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.crawler.crawler import CrawlStatus, crawl

hits = []  # paths received by the test server

import app.crawler.crawler as crawler_module

@pytest.fixture(autouse=True)
def allow_local_addresses(monkeypatch):
    monkeypatch.setattr(crawler_module, "is_public_url", lambda url: True)
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        hits.append(self.path)
        body = b"<html><body>SECRET</body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def port():
    hits.clear()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()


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


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/",  # cloud metadata
        "http://192.168.1.1/",  # local network
        "http://10.0.0.1/",  # private network
        "http://172.16.0.1/",  # private network
        "http://[::1]/",  # IPv6 localhost
        "http://0.0.0.0/",
    ],
)
def test_private_addresses_are_blocked(url):
    snaps = crawl(url)
    assert snaps[0].status == CrawlStatus.CRAWL_FAILED
    assert "blocked" in snaps[0].error.lower()
    assert snaps[0].load_time_ms < 2000  # refused at once, no timeout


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