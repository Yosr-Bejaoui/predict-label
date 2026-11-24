"""Phase 6: generate the localized Markdown audit report.

NormalizedReport -> DATA -> cache lookup -> prompt -> LLM -> cache write -> Markdown.
Later tasks plug into it without changing its signature:
  - number check + one retry          (wraps _generate_once)
  - English fallback, never raise     (wraps the whole generation step)
When the number check lands, cache_set() moves AFTER the check, so that only
validated reports are cached.
"""

from __future__ import annotations

from .. import llm  # adapt: wherever llm.py lives
from ..schemas import NormalizedReport, Report
from .prompts import SUPPORTED_LANGUAGES, build_system_prompt, build_user_message
from .report_cache import cache_get, cache_key, cache_set
from .report_data import build_data
from .validation import ReportValidationError, validate_report

# Low temperature: the report must stick to DATA, not be creative.
TEMPERATURE = 0.1


def _generate_once(data: dict, language: str) -> str:
    """One LLM call, no cache, no checks. Raises llm.LLMError on LLM failure."""
    system = build_system_prompt(language)
    user = build_user_message(data)
    return llm.complete_text(system, user, temperature=TEMPERATURE).strip()


def generate_report(
    normalized: NormalizedReport,
    rule_names: dict[str, str],
    language: str = "en",
) -> str:
    """
    Generate a Markdown report with cache, validation and fallback.
    """

    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"unsupported language: {language!r}")

    data = build_data(normalized, rule_names)

    # 1. Cache lookup
    key = cache_key(data, language)
    cached = cache_get(key)

    if cached is not None:
        problems = validate_report(cached, data)
        if not problems:
            return cached

    try:
        # 2. First LLM attempt
        text = _generate_once(data, language)

        problems = validate_report(text, data)
        if not problems:
            cache_set(key, text)
            return text

        # 3. Retry once if invented criteria are detected
        retry_instruction = (
            "\n\nIMPORTANT: Your previous report contained invented WCAG "
            "criteria. Generate the report again using ONLY the exact "
            "wcag_criterion values present in DATA. "
            "Never invent or modify a criterion number."
        )

        system = build_system_prompt(language)
        user = build_user_message(data) + retry_instruction

        text = llm.complete_text(system, user, temperature=TEMPERATURE).strip()

        # 4. Validate the second attempt
        problems = validate_report(text, data)
        if not problems:
            cache_set(key, text)
            return text

        raise ReportValidationError(
            "Generated report failed validation after retry: " + "; ".join(problems)
        )

    except llm.LLMError:
        # LLM unavailable: return a safe English fallback
        return _fallback_report()


def build_report(
    normalized: NormalizedReport,
    rule_names: dict[str, str],
    language: str = "en",
    *,
    pdf_url: str | None = None,
) -> Report:
    """Build the schema-level Report object for the pipeline."""
    report_text = generate_report(normalized, rule_names, language)
    return Report(
        normalized=normalized,
        language=language,
        report_text=report_text,
        pdf_url=pdf_url,
    )


def _fallback_report() -> str:
    """Return a safe English report when LLM generation fails."""
    return """# Accessibility Audit Report

## 1. Overview

The audit report could not be generated automatically.

## 2. Audit Results

The audit data was collected successfully, but the report
generation service is currently unavailable or returned
invalid WCAG criteria.

## 3. Recommendations

Please review the collected audit results and try generating
the report again later.

## 4. Conclusion

This is a fallback report. It does not replace the detailed
accessibility audit results.
"""
