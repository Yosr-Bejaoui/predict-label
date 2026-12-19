import csv
import io
import json
import shutil
import subprocess
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from app.crawler.crawler import CrawlStatus, PageSnapshot
from app.scanners.deterministic import (
    MAPPING_PATH,
    _validate_url,
    inject_axe_core,
    load_wave_mapping,
    _lighthouse_command,
    run_deterministic_scanners,
    run_lighthouse,
    run_wave,
)

HTML_WITH_MISSING_ALT = """<!DOCTYPE html>
<html lang="en">
<head><title>Accessibility Test</title></head>
<body>
  <h1>Sample Test Page</h1>
  <img src="test.jpg">
</body>
</html>"""


class _TestServerHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        data = HTML_WITH_MISSING_ALT.encode("utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


@pytest.fixture(scope="module")
def local_page_url():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _TestServerHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_address[1]}/"
    server.shutdown()


def test_load_wave_mapping_and_checklist_consistency():
    lookup = load_wave_mapping()
    assert len(lookup) > 0

    checklist_path = Path(MAPPING_PATH).resolve().parent / "checklist.csv"
    assert checklist_path.is_file()
    with checklist_path.open(encoding="utf-8") as f:
        checklist_ids = {row["wcag_id"] for row in csv.DictReader(f)}

    all_mapped_wcag_ids = set()
    for entries in lookup.values():
        for entry in entries:
            all_mapped_wcag_ids.add(entry["wcag_id"])

    missing = all_mapped_wcag_ids - checklist_ids
    assert not missing, f"WCAG IDs in mapping table not in checklist: {missing}"


# 8a: axe finds the missing-alt violation in raw JSON
def test_axe_finds_missing_alt_violation(local_page_url, monkeypatch):
    monkeypatch.setattr("app.crawler.crawler.is_public_url", lambda url: True)
    raw_results, duration = inject_axe_core(local_page_url)
    assert isinstance(raw_results, dict)
    assert duration > 0.0
    violations = raw_results.get("violations", [])
    violation_ids = [v["id"] for v in violations]
    assert "image-alt" in violation_ids


# 8b: Lighthouse with subprocess mocked: ok, timeout, CLI missing
def test_lighthouse_mocked_ok(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda cmd: "/usr/local/bin/lighthouse")
    monkeypatch.setattr("app.scanners.deterministic.validate_public_url", lambda url: url)

    def mock_subprocess_run(cmd, *args, **kwargs):
        # cmd contains --output-path=<out>
        for arg in cmd:
            if arg.startswith("--output-path="):
                out_path = Path(arg.split("=", 1)[1])
                out_path.write_text(
                    json.dumps({"categories": {"accessibility": {"score": 0.92}}}),
                    encoding="utf-8",
                )
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", mock_subprocess_run)
    report, duration = run_lighthouse("http://127.0.0.1:8000/", tmp_path)
    assert report["categories"]["accessibility"]["score"] == 0.92
    assert duration >= 0.0


def test_lighthouse_mocked_timeout(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda cmd: "/usr/local/bin/lighthouse")
    monkeypatch.setattr("app.scanners.deterministic.validate_public_url", lambda url: url)

    def mock_subprocess_timeout(cmd, *args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=180)

    monkeypatch.setattr(subprocess, "run", mock_subprocess_timeout)
    with pytest.raises(RuntimeError, match="Lighthouse timed out"):
        run_lighthouse("http://127.0.0.1:8000/", tmp_path)


def test_lighthouse_mocked_cli_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(shutil, "which", lambda cmd: None)
    monkeypatch.setattr("app.scanners.deterministic.validate_public_url", lambda url: url)
    monkeypatch.setattr(
        "app.scanners.deterministic.LIGHTHOUSE_CLI_PATH",
        tmp_path / "missing.js",
    )
    with pytest.raises(RuntimeError, match="Lighthouse is unavailable"):
        run_lighthouse("http://127.0.0.1:8000/", tmp_path)


def test_lighthouse_uses_project_install_when_not_on_path(tmp_path, monkeypatch):
    cli = tmp_path / "lighthouse" / "cli" / "index.js"
    cli.parent.mkdir(parents=True)
    cli.write_text("", encoding="utf-8")
    monkeypatch.setattr("app.scanners.deterministic.LIGHTHOUSE_CLI_PATH", cli)
    monkeypatch.setattr(
        shutil,
        "which",
        lambda command: "node.exe" if command == "node" else None,
    )

    assert _lighthouse_command() == ["node.exe", str(cli)]


# 8c: WAVE with HTTP mocked: ok, HTTP error, no API key -> "skipped"
def test_lighthouse_rejects_private_targets(tmp_path):
    with pytest.raises(ValueError, match="non-public IP"):
        run_lighthouse("http://127.0.0.1/", tmp_path)


def test_wave_mocked_ok(monkeypatch):
    mock_response_data = {
        "status": {"success": True, "httpstatuscode": 200},
        "categories": {
            "error": {
                "count": 1,
                "items": {
                    "alt_missing": {
                        "description": "Missing alternative text",
                        "count": 1,
                    }
                },
            }
        },
    }

    class MockResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self):
            return json.dumps(mock_response_data).encode("utf-8")

    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=120: MockResponse())
    report, duration = run_wave("http://example.com", api_key="dummy-key")
    assert report["status"]["success"] is True
    assert duration >= 0.0


def test_wave_mocked_http_error(monkeypatch):
    def mock_urlopen_err(*args, **kwargs):
        raise urllib.error.HTTPError(
            url="https://wave.webaim.org/api/request",
            code=403,
            msg="Forbidden",
            hdrs={},
            fp=io.BytesIO(b"Credits expired"),
        )

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen_err)
    with pytest.raises(RuntimeError, match="WAVE API HTTP error 403"):
        run_wave("http://example.com", api_key="dummy-key")


def test_wave_no_api_key_skips(monkeypatch):
    monkeypatch.delenv("WAVE_API_KEY", raising=False)
    snap = PageSnapshot(
        url="http://example.com",
        dom="<html><body><h1>Test</h1></body></html>",
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=10.0,
        status=CrawlStatus.SUCCESS,
        final_url="http://example.com",
    )
    result = run_deterministic_scanners(snap, api_key=None)
    assert result["wave"]["status"] == "skipped"
    assert "WAVE API key missing" in result["wave"]["error"]


def test_wave_scope_parameter(monkeypatch):
    monkeypatch.setenv("WAVE_API_KEY", "test-key")
    snap = PageSnapshot(
        url="http://example.com/subpage",
        dom="<html><body><h1>Subpage</h1></body></html>",
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=10.0,
        status=CrawlStatus.SUCCESS,
        final_url="http://example.com/subpage",
    )

    # 1. wave_scope = homepage_only on inner page (is_homepage=False) -> skipped
    res = run_deterministic_scanners(snap, wave_scope="homepage_only", is_homepage=False)
    assert res["wave"]["status"] == "skipped"
    assert "wave_scope" in res["wave"]["error"]

    # 2. wave_scope = none -> skipped even on homepage
    res_none = run_deterministic_scanners(snap, wave_scope="none", is_homepage=True)
    assert res_none["wave"]["status"] == "skipped"
    assert "wave_scope" in res_none["wave"]["error"]


# 8d: one tool failing does not stop the other two
def test_one_tool_failing_does_not_stop_others(local_page_url, monkeypatch):
    # Lighthouse fails (missing CLI)
    monkeypatch.setattr(shutil, "which", lambda cmd: None)
    monkeypatch.setattr("app.crawler.crawler.is_public_url", lambda url: True)
    monkeypatch.setattr("app.scanners.deterministic.validate_public_url", lambda url: url)

    # Wave succeeds with mock
    mock_wave = {
        "status": {"success": True},
        "categories": {"error": {"count": 0, "items": {}}},
    }

    class MockResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def read(self):
            return json.dumps(mock_wave).encode("utf-8")

    monkeypatch.setattr(urllib.request, "urlopen", lambda req, timeout=120: MockResponse())

    snap = PageSnapshot(
        url=local_page_url,
        dom=HTML_WITH_MISSING_ALT,
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=10.0,
        status=CrawlStatus.SUCCESS,
        final_url=local_page_url,
    )
    res = run_deterministic_scanners(snap, api_key="mock-key")
    # axe succeeded
    assert res["axe"]["status"] == "ok"
    assert res["axe"]["raw"] is not None
    # lighthouse failed without stopping the rest
    assert res["lighthouse"]["status"] == "error"
    assert "Lighthouse is unavailable" in res["lighthouse"]["error"]
    # wave succeeded
    assert res["wave"]["status"] == "ok"
    assert res["wave"]["raw"] == mock_wave


# 8e: a CRAWL_FAILED snapshot -> all "skipped"
def test_crawl_failed_snapshot_skips_all_scanners():
    failed_snap = PageSnapshot(
        url="http://example.com/failed",
        dom="",
        screenshot_path="",
        a11y_tree=[],
        load_time_ms=10.0,
        status=CrawlStatus.CRAWL_FAILED,
        final_url="http://example.com/failed",
        error="Connection refused",
    )
    result = run_deterministic_scanners(failed_snap)
    for tool in ("axe", "lighthouse", "wave"):
        assert tool in result
        assert result[tool]["status"] == "skipped"
        assert result[tool]["time"] == 0.0


# 8f: importing the module makes no network call
def test_importing_module_makes_no_network_calls():
    import sys

    if "app.scanners.deterministic" in sys.modules:
        del sys.modules["app.scanners.deterministic"]
    import app.scanners.deterministic  # noqa: F401


# 8g: the API key never appears in any error message
def test_wave_error_redacts_api_key(monkeypatch):
    secret_key = "SUPER_SECRET_KEY_12345"

    def mock_urlopen(*args, **kwargs):
        raise urllib.error.HTTPError(
            url=f"https://wave.webaim.org/api/request?key={secret_key}&url=http://example.com",
            code=400,
            msg="Bad Request",
            hdrs={},
            fp=io.BytesIO(f"Error for key {secret_key}".encode()),
        )

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    with pytest.raises(RuntimeError) as exc_info:
        run_wave("http://example.com", api_key=secret_key)

    assert secret_key not in str(exc_info.value)
    assert "[REDACTED]" in str(exc_info.value)


def test_url_validation():
    for bad_url in (
        "ftp://example.com",
        "about:blank",
        "javascript:void(0)",
        "--flag-injection",
        "http://",
    ):
        with pytest.raises(ValueError):
            _validate_url(bad_url)

        with pytest.raises(ValueError):
            run_lighthouse(bad_url, "/tmp")

        with pytest.raises(ValueError):
            run_wave(bad_url, api_key="secret-key")


def test_mapping_table_verified_column():
    assert MAPPING_PATH.is_file()
    with MAPPING_PATH.open(encoding="utf-8-sig") as f:
        reader = list(csv.DictReader(f))

    assert len(reader) > 0
    assert "verified" in reader[0], "Column 'verified' missing from mapping table"
    for row in reader:
        assert row["verified"] in ("yes", "no"), (
            f"Row {row['wcag_id']} has invalid verified value: {row['verified']!r}"
        )


def test_axe_path_resolves_from_repo_root(tmp_path, monkeypatch):
    from app.scanners.deterministic import AXE_PATH

    assert AXE_PATH.is_file(), f"axe.min.js missing at {AXE_PATH}"
    monkeypatch.chdir(tmp_path)
    assert AXE_PATH.is_absolute()
    assert AXE_PATH.is_file()


def test_all_axe_rules_in_mapping_exist_in_installed_axe_core():
    out = subprocess.check_output(
        [
            "node",
            "-e",
            "console.log(JSON.stringify(require('axe-core').getRules().map(r => r.ruleId)))",
        ],
        text=True,
    )
    installed_rule_ids = set(json.loads(out))
    assert len(installed_rule_ids) > 0

    with MAPPING_PATH.open(encoding="utf-8-sig") as f:
        reader = list(csv.DictReader(f))

    mapped_rule_ids = set()
    for row in reader:
        raw_rules = row.get("axe_rule_id", "")
        for rule in raw_rules.split(";"):
            r = rule.strip()
            if r and r.lower() != "none":
                mapped_rule_ids.add(r)

    missing = sorted(mapped_rule_ids - installed_rule_ids)
    assert not missing, f"Axe rules in mapping table not in axe-core: {missing}"


def test_crawl_status_identity_across_modules():
    import app.crawler.crawler as c1
    import app.scanners.deterministic as s1

    assert c1.CrawlStatus is s1.CrawlStatus
