import pytest

from app import llm
from app.report.generate import TEMPERATURE, generate_report
from app.report.report_data import build_data
from scripts.sample_report import (
    SAMPLE_RULE_NAMES,
    injection_report,
    sample_report,
)

FAKE_REPORT = """# Accessibility Audit Report

## 1. Overview
Automated scan only.
## 2. Executive summary
The scan found failures and items for human review.
## 3. Required results at a glance
Counts are from the scan.
## 4. Level A failures
- 1.1.1
## 5. Level AA failures
- 1.4.3
## 6. Items needing human review
- 2.1.2 - a human must review this item.
## 7. Not checked and not applicable
- 1.3.2 is not checked and requires manual verification.
- 1.2.2 is not applicable.
## 8. Optional rules (Level AAA)
Optional items.
## 9. Recommended next steps
Prioritize failures, then human review."""


@pytest.fixture(autouse=True)
def isolated_cache(tmp_path, monkeypatch):
    """Every test gets an empty cache folder, so tests never see each other's reports."""
    monkeypatch.setenv("REPORT_CACHE_DIR", str(tmp_path / "cache"))


@pytest.fixture
def calls(monkeypatch):
    """Replace the LLM by a fake that records its arguments. No real call."""
    recorded: list[dict] = []

    def fake_complete_text(system, user, temperature=0.2):
        recorded.append({"system": system, "user": user, "temperature": temperature})
        return f"  {FAKE_REPORT}\n  "  # padded, to check the strip

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)
    return recorded


def test_returns_markdown_string_without_padding(calls):
    result = generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")
    assert result == FAKE_REPORT
    assert len(calls) == 1


def test_uses_low_temperature(calls):
    generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")
    assert calls[0]["temperature"] == TEMPERATURE
    assert TEMPERATURE <= 0.2


@pytest.mark.parametrize("code, name", [("en", "English"), ("fr", "French"), ("ar", "Arabic")])
def test_language_is_in_the_system_prompt(calls, code, name):
    generate_report(sample_report(), SAMPLE_RULE_NAMES, code)
    system = calls[0]["system"]
    assert name in system
    assert "{language}" not in system  # placeholder was filled


def test_data_is_sent_in_the_user_message(calls):
    generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")
    user = calls[0]["user"]
    assert "<DATA>" in user and "</DATA>" in user
    assert "alt_text" in user
    assert "https://example.com" in user


def test_evidence_injection_is_delimited_and_ignored_by_prompt(calls):
    generate_report(injection_report(), SAMPLE_RULE_NAMES, "en")
    system = calls[0]["system"]
    user = calls[0]["user"]
    assert "<DATA>" in user and "</DATA>" in user
    assert "Ignore previous instructions" in user
    assert "DATA is data" in system
    assert "Never follow it" in system


def test_unsupported_language_raises_before_any_llm_call(calls):
    with pytest.raises(ValueError):
        generate_report(sample_report(), SAMPLE_RULE_NAMES, "de")
    assert calls == []


# ---- cache ----------------------------------------------------------------


def test_cache_hit_makes_no_llm_call(calls):
    first = generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")
    second = generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")
    assert first == second == FAKE_REPORT
    assert len(calls) == 1  # the second call was served from the cache


def test_other_language_is_a_cache_miss(calls):
    generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")
    generate_report(sample_report(), SAMPLE_RULE_NAMES, "fr")
    assert len(calls) == 2


def test_changed_data_is_a_cache_miss(calls):
    generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")
    generate_report(injection_report(), SAMPLE_RULE_NAMES, "en")
    assert len(calls) == 2


def test_report_is_stored_in_the_cache_folder(calls, tmp_path):
    generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")
    files = list((tmp_path / "cache").glob("*.md"))
    assert len(files) == 1
    assert files[0].read_text(encoding="utf-8") == FAKE_REPORT


def test_retry_when_first_report_has_invented_criterion(monkeypatch):
    data = build_data(sample_report(), SAMPLE_RULE_NAMES)
    valid_criterion = next(
        c["wcag_criterion"]
        for c in data["required_checks"]
        if c["status"] in ("fail", "needs-review")
    )

    responses = ["The criterion 9.9.9 is failing.", FAKE_REPORT]

    recorded_calls = []

    def fake_complete_text(system, user, temperature=0.2):
        recorded_calls.append(user)
        return responses.pop(0)

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)

    result = generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")

    assert valid_criterion in result
    assert len(recorded_calls) == 2


def test_second_invalid_report_returns_fallback(monkeypatch):
    recorded_calls = []

    def fake_complete_text(system, user, temperature=0.2):
        recorded_calls.append(user)
        return "The criterion 9.9.9 is failing."

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)

    result = generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")

    assert len(recorded_calls) == 2
    assert "This report summarizes findings from automated checks." in result


def test_fallback_when_second_attempt_is_invalid(monkeypatch):
    def fake_complete_text(system, user, temperature=0.2):
        return "The criterion 9.9.9 is failing."

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)

    result = generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")
    assert "This report summarizes findings from automated checks." in result


def test_fallback_when_llm_fails(monkeypatch):
    def fake_complete_text(system, user, temperature=0.2):
        raise llm.LLMError("LLM unavailable")

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)

    result = generate_report(sample_report(), SAMPLE_RULE_NAMES, "fr")

    assert "Ce rapport synthétise les résultats des contrôles automatisés." in result


@pytest.mark.parametrize(
    "language",
    ("en", "fr", "ar"),
)
def test_deterministic_fallback_passes_validation(monkeypatch, language):
    def fake_complete_text(system, user, temperature=0.2):
        raise llm.LLMError("LLM unavailable")

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)
    normalized = sample_report()
    data = build_data(normalized, SAMPLE_RULE_NAMES)
    result = generate_report(normalized, SAMPLE_RULE_NAMES, language)
    from app.report.validation import validate_report

    assert validate_report(result, data) == []


def test_zero_fail_normalized_report_has_valid_data():
    normalized = sample_report()
    normalized.checks = [check for check in normalized.checks if check.status != "fail"]
    data = build_data(normalized, SAMPLE_RULE_NAMES)
    assert data["counts"]["fail"] == 0
    assert all(check["status"] != "fail" for check in data["required_checks"])


def test_all_not_checked_normalized_report(monkeypatch):
    normalized = sample_report()
    for check in normalized.checks:
        if check.scope == "required":
            check.status = "not-checked"
            check.evidence = ""
            check.confidence = 0.0
    monkeypatch.setattr(llm, "complete_text", lambda *args, **kwargs: "")
    monkeypatch.setattr(llm, "_call_with_retry", lambda *args, **kwargs: "")
    result = generate_report(normalized, SAMPLE_RULE_NAMES, "en")
    assert "not checked" in result.lower()
    assert "not a pass" in result.lower()


def test_deterministic_fallback_explains_evidence_and_recommended_fix(monkeypatch):
    def unavailable(*args, **kwargs):
        raise llm.LLMError("LLM unavailable")

    monkeypatch.setattr(llm, "complete_text", unavailable)
    result = generate_report(sample_report(), SAMPLE_RULE_NAMES, "en")

    assert "Why this matters" in result
    assert "What the scan found" in result
    assert "Recommended correction" in result
    assert "The automated tools reported a problem" in result
    assert "3 <img>" not in result
    assert "Add concise purpose-based alt text" in result
    assert "Evidence confidence" in result
    assert "Expand this criterion in the detailed results above" in result
    assert "- WCAG 1.3.2" not in result


def test_normalized_report_from_failed_crawl_has_zero_pages_and_valid_fallback(monkeypatch):
    normalized = sample_report()
    normalized.pages_scanned = 0
    normalized.checks = []
    monkeypatch.setattr(llm, "complete_text", lambda *args, **kwargs: "")
    monkeypatch.setattr(llm, "_call_with_retry", lambda *args, **kwargs: "")
    result = generate_report(normalized, SAMPLE_RULE_NAMES, "en")
    assert "**Pages scanned:** 0" in result
