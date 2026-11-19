"""Adapters for deterministic scanner output."""

import csv
import logging
import re
from pathlib import Path

from app.schemas import Finding

logger = logging.getLogger(__name__)

Mapping = dict[str, dict[str, list[str]]]
_MAX_EVIDENCE = 160


def _split_cell(value: str | None) -> list[str]:
    if not value or value.strip().lower() == "none":
        return []
    return [part.strip() for part in re.split(r"[;,]", value) if part.strip()]


def load_mapping(path: Path) -> Mapping:
    """Load scanner identifiers grouped by checklist check ID."""
    mapping: Mapping = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        for row in csv.DictReader(file):
            check_id = (row.get("common_check_id") or "").strip()
            if not check_id:
                continue
            mapping[check_id] = {
                "axe": _split_cell(row.get("axe_rule_id")),
                "lighthouse": _split_cell(row.get("lighthouse_audit_id")),
                "wave": _split_cell(row.get("wave_code")),
            }
    return mapping


def _mapped_checks(mapping: Mapping, tool: str, raw_id: str) -> list[str]:
    checks = []
    for check_id, tool_mapping in mapping.items():
        if not re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", check_id):
            logger.warning("Ignoring invalid mapped check_id %s", check_id)
            continue
        if raw_id in tool_mapping.get(tool, []):
            checks.append(check_id)
    if not checks:
        logger.debug("Ignoring unmapped %s identifier %s", tool, raw_id)
    return checks


def _with_page(evidence: str, page_url: str) -> str:
    value = f"[{page_url}] {evidence}"
    if len(value) <= _MAX_EVIDENCE:
        return value
    return value[: _MAX_EVIDENCE - 3] + "..."


def adapt_axe(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]:
    """Adapt an axe-core results object into findings."""
    if not isinstance(raw, dict):
        return []
    findings: list[Finding] = []
    for category, status, template in (
        ("violations", "fail", "{id}: {count} element(s), e.g. {target}. {help}"),
        ("incomplete", "needs-review", "axe could not decide {id}: {help}"),
        ("passes", "pass", ""),
        ("inapplicable", "not-applicable", ""),
    ):
        for item in raw.get(category, []) or []:
            raw_id = item.get("id")
            if not raw_id:
                continue
            target = ""
            nodes = item.get("nodes", []) or []
            if nodes:
                target_value = nodes[0].get("target", "")
                target = ", ".join(map(str, target_value)) if isinstance(target_value, list) else str(target_value)
            evidence = template.format(
                id=raw_id,
                count=len(nodes),
                target=target,
                help=item.get("help", ""),
            )
            for check_id in _mapped_checks(mapping, "axe", raw_id):
                findings.append(
                    Finding(
                        check_id=check_id,
                        source="axe-core",
                        status=status,
                        evidence=_with_page(evidence, page_url) if evidence else "",
                    )
                )
    return findings


def adapt_lighthouse(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]:
    """Adapt a Lighthouse report into findings."""
    if not isinstance(raw, dict):
        return []
    findings: list[Finding] = []
    for raw_id, audit in (raw.get("audits", {}) or {}).items():
        if not isinstance(audit, dict):
            continue
        mode = audit.get("scoreDisplayMode")
        if mode in {"manual", "informative"}:
            continue
        if audit.get("notApplicable"):
            status, evidence = "not-applicable", ""
        elif audit.get("error"):
            status = "needs-review"
            evidence = f"{raw_id}: {audit.get('error')}"
        elif mode in {"binary", "numeric"}:
            score = audit.get("score")
            if score == 1:
                status, evidence = "pass", ""
            elif isinstance(score, (int, float)):
                details = audit.get("details") or {}
                items = details.get("items") if isinstance(details, dict) else None
                count = len(items) if isinstance(items, list) else 0
                status = "fail"
                evidence = f"{raw_id}: {audit.get('title', '')}; {count} item(s)"
            else:
                continue
        else:
            continue
        for check_id in _mapped_checks(mapping, "lighthouse", raw_id):
            findings.append(
                Finding(
                    check_id=check_id,
                    source="lighthouse",
                    status=status,
                    evidence=_with_page(evidence, page_url) if evidence else "",
                )
            )
    return findings


def adapt_wave(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]:
    """Adapt a WAVE API response into findings."""
    if not isinstance(raw, dict) or not (raw.get("status") or {}).get("success", False):
        return []
    findings: list[Finding] = []
    categories = raw.get("categories") or {}
    for category, status in (("error", "fail"), ("contrast", "fail"), ("alert", "needs-review")):
        items = (categories.get(category) or {}).get("items") or {}
        iterable = (
            ((raw_id, item) for raw_id, item in items.items())
            if isinstance(items, dict)
            else ((None, item) for item in items)
        )
        for key, item in iterable:
            if not isinstance(item, dict):
                continue
            raw_id = item.get("id") or key
            count = item.get("count", 0)
            if not raw_id or not isinstance(count, (int, float)) or count <= 0:
                continue
            evidence = f"{raw_id}: {count} instance(s). {item.get('description', '')}"
            for check_id in _mapped_checks(mapping, "wave", raw_id):
                findings.append(
                    Finding(
                        check_id=check_id,
                        source="wave",
                        status=status,
                        evidence=_with_page(evidence, page_url),
                    )
                )
    return findings
