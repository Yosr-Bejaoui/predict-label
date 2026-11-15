import csv
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from app.scanners.keyboard import CHECK_ID, SOURCE, run_keyboard_test, tab_walk
from app.schemas import Finding
from .scanner_pages import (CLEAN, IFRAME, MODAL, NO_FOCUSABLE, ONE_LINK, TRAP,
                            UNREACHABLE_URL, make_snapshot, write_page)

CHECKLIST = Path(__file__).resolve().parents[2] / "data" / "checklist.csv"


def run_on(tmp_path, html, name="page.html"):
    url = write_page(tmp_path, name, html)
    return run_keyboard_test([make_snapshot(url)])[0]


def checklist_ids():
    with CHECKLIST.open(newline="", encoding="utf-8") as f:
        return {row["common_check_id"] for row in csv.DictReader(f)}


@pytest.mark.parametrize("html, expected", [
    (CLEAN, "pass"),
    (TRAP, "fail"),
    (MODAL, "needs-review"),
    (IFRAME, "needs-review"),
    (NO_FOCUSABLE, "not-checked"),
    (ONE_LINK, "pass"),
])
def test_status(tmp_path, html, expected):
    finding = run_on(tmp_path, html)
    assert finding.status == expected, finding.evidence


def test_fail_has_evidence_with_url_prefix(tmp_path):
    url = write_page(tmp_path, "trap.html", TRAP)
    finding = run_keyboard_test([make_snapshot(url)])[0]
    assert finding.status == "fail"
    assert finding.evidence
    assert all(line.startswith(f"[{url}] ") for line in finding.evidence.splitlines())


def test_fail_evidence_names_selector_and_step_number(tmp_path):
    finding = run_on(tmp_path, TRAP)
    assert "press" in finding.evidence or "cycles" in finding.evidence or "returns" in finding.evidence
    assert any(ch.isdigit() for ch in finding.evidence)


def test_iframe_evidence_mentions_iframe(tmp_path):
    finding = run_on(tmp_path, IFRAME)
    assert finding.status == "needs-review"
    assert "iframe" in finding.evidence


def test_pass_may_have_empty_evidence(tmp_path):
    finding = run_on(tmp_path, CLEAN)
    assert finding.status == "pass"
    assert finding.evidence == ""


def test_failed_snapshot_is_skipped(tmp_path):
    url = write_page(tmp_path, "clean.html", CLEAN)
    assert run_keyboard_test([make_snapshot(url, failed=True)]) == []


def test_unreachable_url_does_not_raise():
    findings = run_keyboard_test([make_snapshot(UNREACHABLE_URL)])
    assert len(findings) == 1
    assert findings[0].status == "not-checked"
    assert findings[0].evidence.startswith(f"[{UNREACHABLE_URL}] ")


def test_unreachable_evidence_has_no_raw_exception_text():
    evidence = run_keyboard_test([make_snapshot(UNREACHABLE_URL)])[0].evidence
    assert "net::" not in evidence
    assert "ERR_" not in evidence
    assert "Traceback" not in evidence


def test_several_snapshots_one_finding_each(tmp_path):
    snapshots = [
        make_snapshot(write_page(tmp_path, "clean.html", CLEAN)),
        make_snapshot(write_page(tmp_path, "trap.html", TRAP)),
        make_snapshot(write_page(tmp_path, "failed.html", CLEAN), failed=True),
        make_snapshot(write_page(tmp_path, "modal.html", MODAL)),
    ]
    findings = run_keyboard_test(snapshots)
    assert [f.status for f in findings] == ["pass", "fail", "needs-review"]


def test_tab_walk_returns_steps_and_count(tmp_path):
    url = write_page(tmp_path, "clean.html", CLEAN)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto(url)
            steps, n = tab_walk(page, "forward")
            back_steps, back_n = tab_walk(page, "backward")
        finally:
            browser.close()
    assert n == 4
    assert back_n == 4
    assert 1 <= len(steps) <= n + 10
    assert steps[0] is not None and steps[0]["selector"]
    assert isinstance(back_steps, list)


def test_finding_contract(tmp_path):
    finding = run_on(tmp_path, CLEAN)
    assert isinstance(finding, Finding)
    assert finding.source == SOURCE
    assert finding.check_id == CHECK_ID


def test_finding_passes_schema_roundtrip(tmp_path):
    finding = run_on(tmp_path, TRAP)
    assert Finding.model_validate(finding.model_dump()) == finding


def test_check_id_exists_in_checklist():
    assert CHECK_ID in checklist_ids()