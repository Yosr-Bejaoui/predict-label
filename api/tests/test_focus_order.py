import csv
from pathlib import Path

import pytest

from app.scanners.focus_order import CHECK_ID, SOURCE, run_focus_order_test
from app.schemas import Finding
from .scanner_pages import (CLEAN, FIXED_SKIPPED, FLEX_REVERSE, JUMP_UP,
                            MANY_REVERSED, NO_FOCUSABLE, ONE_LINK, RTL_OK,
                            RTL_REVERSED, TABINDEX, UNREACHABLE_URL, make_snapshot,
                            write_page)

CHECKLIST = Path(__file__).resolve().parents[2] / "data" / "checklist.csv"


def run_on(tmp_path, html, name="page.html"):
    url = write_page(tmp_path, name, html)
    return run_focus_order_test([make_snapshot(url)])[0]


def checklist_ids():
    with CHECKLIST.open(newline="", encoding="utf-8") as f:
        return {row["common_check_id"] for row in csv.DictReader(f)}


@pytest.mark.parametrize("html, expected", [
    (CLEAN, "pass"),
    (TABINDEX, "needs-review"),
    (FLEX_REVERSE, "needs-review"),
    (JUMP_UP, "needs-review"),
    (FIXED_SKIPPED, "pass"),
    (RTL_OK, "pass"),
    (RTL_REVERSED, "needs-review"),
    (ONE_LINK, "not-applicable"),
    (NO_FOCUSABLE, "not-applicable"),
])
def test_status(tmp_path, html, expected):
    finding = run_on(tmp_path, html)
    assert finding.status == expected, finding.evidence


def test_tabindex_evidence_mentions_tabindex_and_url_prefix(tmp_path):
    url = write_page(tmp_path, "tabindex.html", TABINDEX)
    finding = run_focus_order_test([make_snapshot(url)])[0]
    assert finding.status == "needs-review"
    assert finding.evidence
    assert all(line.startswith(f"[{url}] ") for line in finding.evidence.splitlines())
    assert "tabindex" in finding.evidence


def test_visual_issue_evidence_has_url_prefix(tmp_path):
    url = write_page(tmp_path, "flex_reverse.html", FLEX_REVERSE)
    finding = run_focus_order_test([make_snapshot(url)])[0]
    assert finding.status == "needs-review"
    assert finding.evidence
    assert all(line.startswith(f"[{url}] ") for line in finding.evidence.splitlines())


def test_not_applicable_has_empty_evidence(tmp_path):
    finding = run_on(tmp_path, ONE_LINK)
    assert finding.status == "not-applicable"
    assert finding.evidence == ""


def test_pass_has_empty_evidence(tmp_path):
    finding = run_on(tmp_path, CLEAN)
    assert finding.status == "pass"
    assert finding.evidence == ""


def test_issue_lines_are_capped(tmp_path):
    finding = run_on(tmp_path, MANY_REVERSED)
    assert finding.status == "needs-review"
    assert len(finding.evidence.splitlines()) == 5


def test_failed_snapshot_is_skipped(tmp_path):
    url = write_page(tmp_path, "clean.html", CLEAN)
    assert run_focus_order_test([make_snapshot(url, failed=True)]) == []


def test_unreachable_url_does_not_raise():
    findings = run_focus_order_test([make_snapshot(UNREACHABLE_URL)])
    assert len(findings) == 1
    assert findings[0].status == "not-checked"
    assert findings[0].evidence.startswith(f"[{UNREACHABLE_URL}] ")


def test_unreachable_evidence_has_no_raw_exception_text():
    evidence = run_focus_order_test([make_snapshot(UNREACHABLE_URL)])[0].evidence
    assert "net::" not in evidence
    assert "ERR_" not in evidence
    assert "Traceback" not in evidence


def test_several_snapshots_one_finding_each(tmp_path):
    snapshots = [
        make_snapshot(write_page(tmp_path, "clean.html", CLEAN)),
        make_snapshot(write_page(tmp_path, "tabindex.html", TABINDEX)),
        make_snapshot(write_page(tmp_path, "failed.html", CLEAN), failed=True),
        make_snapshot(write_page(tmp_path, "flex_reverse.html", FLEX_REVERSE)),
    ]
    findings = run_focus_order_test(snapshots)
    assert [f.status for f in findings] == ["pass", "needs-review", "needs-review"]


def test_finding_contract(tmp_path):
    finding = run_on(tmp_path, CLEAN)
    assert isinstance(finding, Finding)
    assert finding.source == SOURCE
    assert finding.check_id == CHECK_ID


def test_finding_passes_schema_roundtrip(tmp_path):
    finding = run_on(tmp_path, TABINDEX)
    assert Finding.model_validate(finding.model_dump()) == finding


def test_check_id_exists_in_checklist():
    assert CHECK_ID in checklist_ids()