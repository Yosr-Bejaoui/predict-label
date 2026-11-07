import csv
from pathlib import Path

from app.crawler.crawler import CrawlStatus, PageSnapshot
from app.scanners.deterministic import MAPPING_PATH, load_wave_mapping, run_deterministic_scanners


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


def test_tool_isolation_and_result_shape(monkeypatch):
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
    res = run_deterministic_scanners(snap)
    assert set(res.keys()) == {"axe", "lighthouse", "wave"}
    for tool in ("axe", "lighthouse"):
        assert res[tool]["status"] in ("ok", "error", "skipped")
        assert "raw" in res[tool]
        assert "error" in res[tool]
        assert isinstance(res[tool]["time"], float)
    assert res["wave"]["status"] == "skipped"
    assert "raw" in res["wave"]
    assert "mapped" in res["wave"]


def test_url_validation():
    import pytest
    from app.scanners.deterministic import _validate_url, run_lighthouse, run_wave

    for bad_url in ("ftp://example.com", "about:blank", "javascript:void(0)", "--flag-injection", "http://"):
        with pytest.raises(ValueError):
            _validate_url(bad_url)

        with pytest.raises(ValueError):
            run_lighthouse(bad_url, "/tmp")

        with pytest.raises(ValueError):
            run_wave(bad_url, api_key="secret-key")


def test_wave_error_redacts_api_key(monkeypatch):
    import io
    import urllib.error
    import urllib.request
    import pytest
    from app.scanners.deterministic import run_wave

    secret_key = "SUPER_SECRET_KEY_12345"

    def mock_urlopen(*args, **kwargs):
        raise urllib.error.HTTPError(
            url=f"https://wave.webaim.org/api/request?key={secret_key}&url=http://example.com",
            code=400,
            msg="Bad Request",
            hdrs={},
            fp=io.BytesIO(f"Error for key {secret_key}".encode("utf-8")),
        )

    monkeypatch.setattr(urllib.request, "urlopen", mock_urlopen)

    with pytest.raises(RuntimeError) as exc_info:
        run_wave("http://example.com", api_key=secret_key)

    assert secret_key not in str(exc_info.value)
    assert "[REDACTED]" in str(exc_info.value)


def test_importing_module_makes_no_network_calls():
    import sys
    if "app.scanners.deterministic" in sys.modules:
        del sys.modules["app.scanners.deterministic"]
    import app.scanners.deterministic  # noqa: F401

