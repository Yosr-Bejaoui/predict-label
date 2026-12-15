import pytest

from app import llm
from scripts.check_real_report import generate_and_check_report, run_checks
from scripts.run_real_check import generate_and_validate_report
from scripts.sample_report import SAMPLE_RULE_NAMES, sample_report

VALID_REPORT = """# Accessibility Audit Report

## 1. Overview
This is an automated scan.
## 2. Executive summary
Some items need human review.
## 3. Results at a glance
Counts cover required rules.
## 4. Critical failures (Level A)
- 1.1.1
## 5. Failures (Level AA)
- 1.4.3
## 6. Items needing human review
- 2.1.2 requires a human review.
## 7. Not checked and not applicable
- 1.3.2 was not checked.
## 8. Optional rules (Level AAA)
- 1.4.6
## 9. Recommended next steps
Review failures and complete manual checks.
"""


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("REPORT_CACHE_DIR", str(tmp_path / "cache"))


@pytest.fixture
def fake_llm(monkeypatch):
    calls = []

    def complete_text(system, user, temperature=0.2):
        calls.append((system, user, temperature))
        return VALID_REPORT

    monkeypatch.setattr(llm, "complete_text", complete_text)
    return calls


def test_check_real_report_helper_uses_fake_llm(fake_llm):
    normalized = sample_report()

    report, problems = generate_and_check_report(
        normalized, SAMPLE_RULE_NAMES, "en"
    )

    assert report == VALID_REPORT.strip()
    assert problems == []
    assert len(fake_llm) == 1


def test_check_real_report_checks_required_and_optional_rows():
    normalized = sample_report()
    data = {
        "url": normalized.url,
        "required_checks": [
            {
                "check_id": "alt_text",
                "wcag_criterion": "1.1.1",
                "status": "fail",
                "confidence": 0.95,
            },
        ],
        "optional_checks": [
            {
                "check_id": "sign_language",
                "wcag_criterion": "1.2.6",
                "status": "fail",
                "confidence": 0.8,
            },
        ],
    }

    problems = run_checks("A report without criteria.", data, normalized)

    assert any("1.1.1" in problem for problem in problems)
    assert any("1.2.6" in problem for problem in problems)


def test_run_real_check_helper_uses_fake_llm(fake_llm):
    report, problems, data = generate_and_validate_report(
        sample_report(), SAMPLE_RULE_NAMES, "en"
    )

    assert report == VALID_REPORT.strip()
    assert problems == []
    assert len(data["required_checks"]) == 6
    assert len(data["optional_checks"]) == 2
    assert len(fake_llm) == 1
