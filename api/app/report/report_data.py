"""build_data: turn a NormalizedReport into the DATA dict sent to the LLM.

DATA is the ONLY thing the LLM sees, so it contains only allowed fields:
- counts come from NormalizedReport.summary() (required rules only)
- evidence and confidence are included only for fail and needs-review
- rule names come from checklist.csv (passed in as rule_names)
- schema_version, sources and other internals are never included
  (schema_version "1.0.0" also looks like a WCAG criterion, which would
  confuse the number check)

DATA is JSON-serializable and deterministic (stable order), so it can be
hashed for the cache key.
"""

from __future__ import annotations

from ..schemas import NormalizedReport  # adapt to your package layout

DETAIL_STATUSES = frozenset({"fail", "needs-review"})

TOP_FIELDS = frozenset(
    {"url", "scanned_at", "pages_scanned", "counts", "required_checks", "optional_checks"}
)
CHECK_FIELDS = frozenset({"check_id", "rule_name", "wcag_criterion", "level", "status"})
DETAIL_FIELDS = frozenset({"evidence", "confidence"})


def _criterion_key(check) -> tuple[int, ...]:
    return tuple(int(part) for part in check.wcag_criterion.split("."))


def _item(check, rule_names: dict[str, str]) -> dict:
    item = {
        "check_id": check.check_id,
        # A missing name must not crash the report: fall back to the id.
        "rule_name": rule_names.get(check.check_id, check.check_id),
        "wcag_criterion": check.wcag_criterion,
        "level": check.level,
        "status": check.status,
    }
    if check.status in DETAIL_STATUSES:
        item["evidence"] = check.evidence.strip()
        item["confidence"] = round(check.confidence, 2)
    return item


def build_data(normalized: NormalizedReport, rule_names: dict[str, str]) -> dict:
    ordered = sorted(normalized.checks, key=lambda c: (_criterion_key(c), c.check_id))
    return {
        "url": normalized.url,
        "scanned_at": normalized.scanned_at.isoformat(),
        "pages_scanned": normalized.pages_scanned,
        "counts": dict(normalized.summary()),
        "required_checks": [_item(c, rule_names) for c in ordered if c.scope == "required"],
        "optional_checks": [_item(c, rule_names) for c in ordered if c.scope == "optional"],
    }


def allowed_criteria(data: dict) -> set[str]:
    """Every WCAG criterion present in DATA (required and optional).

    Used by the number check: a criterion in the report that is not in
    this set was invented by the LLM."""
    return {
        c["wcag_criterion"] for c in (*data["required_checks"], *data["optional_checks"])
    }