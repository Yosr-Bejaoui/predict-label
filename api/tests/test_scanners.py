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
