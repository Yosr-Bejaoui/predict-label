from datetime import datetime, timezone

from app.normalize import normalize as normalize_module
from app.normalize.normalize import normalize
from app.schemas import Finding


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
