import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from app.normalize import normalize as normalize_module
from app.normalize.adapters import load_mapping
from app.normalize.normalize import normalize
from app.schemas import Finding


REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "api" / "tests" / "fixtures" / "raw"
CHECKLIST_PATH = REPO_ROOT / "data" / "checklist.csv"
MAPPING_PATH = REPO_ROOT / "data" / "mapping_table_1.csv"


CHECKLIST = [
    {
        "common_check_id": "first_check",
        "wcag_id": "1.1.1",
        "level": "A",
        "scope": "required",
        "coverage_guess": "deterministic",
    },
    {
        "common_check_id": "second_check",
        "wcag_id": "1.2.1",
        "level": "AA",
        "scope": "required",
        "coverage_guess": "agent",
    },
]


def test_normalize_builds_one_ordered_result_per_check(monkeypatch):
    calls = []

    def stub_vote(check_id, findings, coverage):
        calls.append((check_id, findings, coverage))
        return type(
            "Vote",
            (),
            {
                "status": "not-checked",
                "confidence": 0.0,
                "evidence": "",
                "sources": [],
            },
        )()

    monkeypatch.setattr(normalize_module, "vote", stub_vote)
    report = normalize(
        "https://example.com",
        datetime.now(timezone.utc),
        2,
        {},
        [
            Finding(
                check_id="unknown_check",
                source="keyboard_test",
                status="pass",
            )
        ],
        CHECKLIST,
        {},
    )

    assert [check.check_id for check in report.checks] == [
        "first_check",
        "second_check",
    ]
    assert len(calls) == len(CHECKLIST)
    assert all(not findings for _, findings, _ in calls)
    assert report.summary() == {
        "pass": 0,
        "fail": 0,
        "needs-review": 0,
        "not-applicable": 0,
        "not-checked": 2,
    }


def test_normalize_adapts_each_page_and_round_trips_json():
    checklist = [CHECKLIST[0]]
    report = normalize(
        "https://example.com",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        1,
        {
            "wave": {
                "https://example.com": {
                    "status": {"success": True},
                    "categories": {
                        "error": {
                            "items": {
                                "alt_missing": {
                                    "count": 1,
                                    "description": "Missing alt",
                                }
                            }
                        }
                    },
                }
            }
        },
        [],
        checklist,
        {"first_check": {"axe": [], "lighthouse": [], "wave": ["alt_missing"]}},
    )

    restored = type(report).model_validate_json(report.model_dump_json())
    assert restored == report
    assert report.checks[0].status == "fail"
    assert report.checks[0].sources == ["wave"]


def test_real_data_adapters_normalize_in_checklist_order():
    with CHECKLIST_PATH.open(newline="", encoding="utf-8-sig") as file:
        checklist = list(csv.DictReader(file))
    mapping = load_mapping(MAPPING_PATH)
    sample_url = "http://localhost:8765/a11y_sample.html"
    axe_raw = json.loads((RAW_DIR / "axe_sample.json").read_text(encoding="utf-8"))
    lighthouse_raw = json.loads(
        (RAW_DIR / "lighthouse_sample.json").read_text(encoding="utf-8")
    )

    report = normalize(
        "https://example.com",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
        1,
        {
            "axe": {sample_url: axe_raw},
            "lighthouse": {sample_url: lighthouse_raw},
        },
        [],
        checklist,
        mapping,
    )

    ids = [check.check_id for check in report.checks]
    assert len(report.checks) == 78
    assert len(set(ids)) == 78
    assert ids == [row["common_check_id"] for row in checklist]
    restored = type(report).model_validate_json(report.model_dump_json())
    assert restored == report
    expected_summary = {
        "pass": 0,
        "fail": 0,
        "needs-review": 0,
        "not-applicable": 0,
        "not-checked": 0,
    }
    for check in report.checks:
        if check.scope == "required":
            expected_summary[check.status] += 1
    assert report.summary() == expected_summary
