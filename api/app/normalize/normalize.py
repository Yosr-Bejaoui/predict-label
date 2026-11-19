"""Assembly of deterministic and agent findings into the normalized report."""

import csv
import logging
from pathlib import Path

from pydantic import AwareDatetime

from app.normalize.adapters import (
    Mapping,
    adapt_axe,
    adapt_lighthouse,
    adapt_wave,
)
from app.normalize.voting import vote
from app.schemas import CheckResult, Finding, NormalizedReport

logger = logging.getLogger(__name__)


def load_checklist(path: Path) -> list[dict]:
    """Load checklist rows without changing their file order."""
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def normalize(
    url: str,
    scanned_at: AwareDatetime,
    pages_scanned: int,
    raw_deterministic: dict,
    agent_findings: list[Finding],
    checklist: list[dict],
    mapping: Mapping,
) -> NormalizedReport:
    """Build one voted result for every checklist row.

    All inputs are supplied by the caller so this function remains pure and
    deterministic apart from the configured voting function.
    """
    adapted: list[Finding] = []
    adapters = {
        "axe": adapt_axe,
        "lighthouse": adapt_lighthouse,
        "wave": adapt_wave,
    }
    for tool, pages in raw_deterministic.items():
        adapter = adapters.get(tool)
        if adapter is None or not isinstance(pages, dict):
            continue
        for page_url, raw in pages.items():
            adapted.extend(adapter(raw, page_url, mapping))
    adapted.extend(agent_findings)

    checklist_ids = {row["common_check_id"] for row in checklist}
    findings_by_check: dict[str, list[Finding]] = {}
    for finding in adapted:
        if finding.check_id not in checklist_ids:
            logger.warning("Dropping finding with unknown check_id %s", finding.check_id)
            continue
        findings_by_check.setdefault(finding.check_id, []).append(finding)

    checks: list[CheckResult] = []
    for row in checklist:
        check_id = row["common_check_id"]
        result = vote(
            check_id,
            findings_by_check.get(check_id, []),
            row["coverage_guess"],
        )
        checks.append(
            CheckResult(
                check_id=check_id,
                wcag_criterion=row["wcag_id"],
                level=row["level"],
                scope=row["scope"],
                status=result.status,
                confidence=result.confidence,
                evidence=result.evidence,
                sources=result.sources,
            )
        )

    return NormalizedReport(
        url=url,
        scanned_at=scanned_at,
        pages_scanned=pages_scanned,
        checks=checks,
    )
