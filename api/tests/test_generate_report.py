import pytest

from api.app import llm  # adapt: wherever llm.py lives
from api.app.report.generate import TEMPERATURE, generate_report
from api.app.report.report_data import allowed_criteria, build_data
from api.app.report.sample_report import (
    SAMPLE_RULE_NAMES,
    injection_report,
    sample_report,
)

FAKE_REPORT = "# Title\n\n## 1. Overview\nText"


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
    valid_criterion = next(iter(allowed_criteria(data)))

    responses = [
        "The criterion 9.9.9 is failing.",
        f"The criterion {valid_criterion} is failing."
    ]

    recorded_calls = []

    def fake_complete_text(system, user, temperature=0.2):
        recorded_calls.append(user)
        return responses.pop(0)

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)

    result = generate_report(
        sample_report(),
        SAMPLE_RULE_NAMES,
        "en"
    )

    assert valid_criterion in result
    assert len(recorded_calls) == 2


def test_second_invalid_report_returns_fallback(monkeypatch):
    recorded_calls = []

    def fake_complete_text(system, user, temperature=0.2):
        recorded_calls.append(user)
        return "The criterion 9.9.9 is failing."

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)

    result = generate_report(
        sample_report(),
        SAMPLE_RULE_NAMES,
        "en"
    )

    assert len(recorded_calls) == 2
    assert "fallback" in result.lower()
    assert "could not be generated" in result.lower()
def test_fallback_when_second_attempt_is_invalid(monkeypatch):
    def fake_complete_text(system, user, temperature=0.2):
        return "The criterion 9.9.9 is failing."

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)

    result = generate_report(
        sample_report(),
        SAMPLE_RULE_NAMES,
        "en"
    )

    assert "fallback" in result.lower()
    assert "could not be generated" in result.lower()


def test_fallback_when_llm_fails(monkeypatch):
    def fake_complete_text(system, user, temperature=0.2):
        raise llm.LLMError("LLM unavailable")

    monkeypatch.setattr(llm, "complete_text", fake_complete_text)

    result = generate_report(
        sample_report(),
        SAMPLE_RULE_NAMES,
        "fr"
    )

    assert "fallback" in result.lower()
    assert "could not be generated" in result.lower()