
from app.report.report_cache import cache_get, cache_key, cache_set


def test_cache_key():
    data = {"rules": [{"id": "1.4.3"}]}

    key1 = cache_key(data, "fr", "model-A")
    key2 = cache_key(data, "fr", "model-A")
    key3 = cache_key(data, "en", "model-A")

    assert key1 == key2
    assert key1 != key3


def test_save_and_get_cached_report(tmp_path, monkeypatch):
    monkeypatch.setenv("REPORT_CACHE_DIR", str(tmp_path))
    key = "test123"
    report = "# Rapport de conformité"

    cache_set(key, report)

    result = cache_get(key)

    assert result == report


def test_cache_miss():
    result = cache_get("unknown_key")

    assert result is None
