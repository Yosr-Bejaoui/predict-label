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


def validate_rule_numbers(report: str, data: dict) -> bool:
    """Return True if every criterion mentioned in the report exists in DATA."""
    found = set(CRITERION_PATTERN.findall(report))
    allowed = allowed_criteria(data)
    invented = found - allowed
    return len(invented) == 0