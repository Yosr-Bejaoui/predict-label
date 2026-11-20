
from api.app.report.cache import (
    cache_key,
    get_cached_report,
    save_cached_report
)


def test_cache_key():
    data = {"rules": [{"id": "1.4.3"}]}

    key1 = cache_key(data, "fr", "v1", "model-A")
    key2 = cache_key(data, "fr", "v1", "model-A")
    key3 = cache_key(data, "en", "v1", "model-A")

    assert key1 == key2
    assert key1 != key3


def test_save_and_get_cached_report():
    key = "test123"
    report = "# Rapport de conformité"

    save_cached_report(key, report)

    result = get_cached_report(key)

    assert result == report


def test_cache_miss():
    result = get_cached_report("unknown_key")

    assert result is None
