"""Validation of the WCAG criterion numbers found in a generated report."""

from __future__ import annotations

import re

from .report_data import allowed_criteria

# WCAG criterion numbers have exactly 3 parts: 1.4.3, 2.4.11, 3.3.7 ...
# This ignores contrast ratios like "2.8:1" or "4.5:1" (only 2 parts),
# and still works when the number ends a sentence ("... see 1.4.3.").
CRITERION_PATTERN = re.compile(
    r"(?<![\d.])\d\.\d{1,2}\.\d{1,2}(?!\d|\.\d)"
)


class ReportValidationError(ValueError):
    """The generated report did not satisfy the report contract."""


def validate_rule_numbers(report: str, data: dict) -> bool:
    """Return True if every criterion mentioned in the report exists in DATA."""
    found = set(CRITERION_PATTERN.findall(report))
    allowed = allowed_criteria(data)
    invented = found - allowed
    return len(invented) == 0


COMPLIANCE_CLAIMS = (
    "is compliant",
    "is fully compliant",
    "fully accessible",
    "conforms to",
    "est conforme",
    "non-conformités avérées",
    "conformité réelle",
    "est entièrement conforme",
    "entièrement accessible",
    "متوافق تمام",
    "متطابق تمام",
    "ممتثل تمام",
    "الموقع متوافق",
    "الموقع ملتزم",
    "الموقع متطابق",
    "لا يمكن اعتبار الموقع ممتثلاً بشكل كامل",
)


def validate_report(report: str, data: dict) -> list[str]:
    """Return all report-contract violations found in generated text."""
    problems: list[str] = []
    lowered = report.lower()

    found = set(CRITERION_PATTERN.findall(report))
    allowed = allowed_criteria(data)
    invented = sorted(found - allowed)
    if invented:
        problems.append(f"criteria not present in DATA: {', '.join(invented)}")

    must_appear = {
        c["wcag_criterion"]
        for c in data.get("required_checks", [])
        if c["status"] in ("fail", "needs-review")
    }
    missing = sorted(must_appear - found)
    if missing:
        problems.append(
            "fail/needs-review criteria missing from report: " + ", ".join(missing)
        )

    headings = re.findall(r"^##(?!#)\s*(\d+)\b.*$", report, flags=re.MULTILINE)
    if len(headings) != 9 or [int(number) for number in headings] != list(range(1, 10)):
        problems.append("report must contain exactly nine numbered sections 1 through 9")

    claims = [phrase for phrase in COMPLIANCE_CLAIMS if phrase in lowered]
    if claims:
        problems.append("forbidden compliance claim: " + ", ".join(claims))

    required = data.get("required_checks", [])
    has_needs_review = any(c["status"] == "needs-review" for c in required)
    if has_needs_review:
        human_phrases = (
            "human",
            "person",
            "révision humaine",
            "revue humaine",
            "beshri",
            "بشري",
            "يدوي",
        )
        if not any(phrase in lowered for phrase in human_phrases):
            problems.append("needs-review rows must say a human or person must review them")

    has_not_checked = any(c["status"] == "not-checked" for c in required)
    if has_not_checked:
        unchecked_phrases = (
            "not checked",
            "not-checked",
            "unchecked",
            "not covered",
            "non vérifié",
            "non vérifiés",
            "لم يتم فحص",
            "لم تتم مراجع",
        )
        if not any(phrase in lowered for phrase in unchecked_phrases):
            problems.append("not-checked rows must say those rules were not checked")

    return problems