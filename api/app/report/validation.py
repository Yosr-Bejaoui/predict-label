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


EN_POSITIVE_CLAIMS = (
    r"\bis compliant\b",
    r"\bis accessible\b",
    r"\bfully accessible\b",
    r"\bmeets wcag\b",
    r"\bconforms to\b",
)
FR_POSITIVE_CLAIMS = (
    r"\best conforme\b",
    r"\best accessible\b",
    r"\bentièrement accessible\b",
    r"\brépond aux\b",
)
AR_POSITIVE_CLAIMS = (
    "".join(chr(code) for code in (0x0645, 0x0645, 0x062A, 0x062B, 0x0644)),
    "".join(chr(code) for code in (0x0645, 0x062A, 0x0648, 0x0627, 0x0641, 0x0642)),
    "".join(chr(code) for code in (0x064A, 0x062A, 0x0648, 0x0627, 0x0641, 0x0642, 0x20, 0x0645, 0x0639)),
    "".join(chr(code) for code in (0x0645, 0x0637, 0x0627, 0x0628, 0x0642)),
)

EN_NEGATION_MARKERS = (
    " not ", " cannot ", " can't ", " no ", " neither ", " unable ",
    "does not", "should not",
)
FR_NEGATION_MARKERS = (
    " ne ", " pas ", " ne peut", " non ", " aucun ", "aucune ",
    " impossible ", "ne garantit",
)
AR_NEGATION_MARKERS = (
    "".join(chr(code) for code in (0x0644, 0x0627)),
    "".join(chr(code) for code in (0x0644, 0x0645)),
    "".join(chr(code) for code in (0x063A, 0x064A, 0x0631)),
    "".join(chr(code) for code in (0x0644, 0x064A, 0x0633)),
    "".join(chr(code) for code in (0x0644, 0x0627, 0x20, 0x064A, 0x0645, 0x0643, 0x0646)),
    "".join(chr(code) for code in (0x0644, 0x0627, 0x20, 0x064A, 0x0639, 0x0646, 0x064A)),
)


def _sentences(text: str) -> list[str]:
    return [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?。؟])\s+|\n+", text)
        if sentence.strip()
    ]


def _has_negation(sentence: str, language_markers: tuple[str, ...]) -> bool:
    padded = f" {sentence.lower()} "
    if any(marker in padded if marker.startswith(" ") else marker in padded
           for marker in language_markers):
        return True
    return bool(re.search(r"\bne\b.*\bpas\b", padded, flags=re.IGNORECASE))


def _has_arabic_negation(sentence: str) -> bool:
    padded = f" {sentence} "
    word_markers = tuple(
        "".join(chr(code) for code in codes)
        for codes in (
            (0x0644, 0x0627),
            (0x0644, 0x0645),
            (0x063A, 0x064A, 0x0631),
            (0x0644, 0x064A, 0x0633),
        )
    )
    if any(re.search(rf"(?:^|\s){re.escape(marker)}(?:$|\s)", padded)
           for marker in word_markers):
        return True
    phrases = tuple(
        "".join(chr(code) for code in codes)
        for codes in (
            (0x0644, 0x0627, 0x20, 0x064A, 0x0645, 0x0643, 0x0646),
            (0x0644, 0x0627, 0x20, 0x064A, 0x0639, 0x0646, 0x064A),
        )
    )
    return any(marker in sentence for marker in phrases)


def _positive_compliance_claims(text: str) -> list[str]:
    violations: list[str] = []
    for sentence in _sentences(text):
        lowered = sentence.lower()
        matches_en = any(re.search(pattern, lowered) for pattern in EN_POSITIVE_CLAIMS)
        matches_fr = any(re.search(pattern, lowered) for pattern in FR_POSITIVE_CLAIMS)
        if matches_en and not _has_negation(sentence, EN_NEGATION_MARKERS):
            violations.append(sentence)
        elif matches_fr and not _has_negation(sentence, FR_NEGATION_MARKERS):
            violations.append(sentence)
        elif any(marker in sentence for marker in AR_POSITIVE_CLAIMS) and not _has_arabic_negation(sentence):
            violations.append(sentence)
    return violations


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

    claims = _positive_compliance_claims(report)
    if claims:
        problems.append("forbidden compliance claim: " + " | ".join(claims))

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