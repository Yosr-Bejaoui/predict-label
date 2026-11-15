from __future__ import annotations

import csv
import logging
import re
from pathlib import Path

from app.schemas import Finding, Status

logger = logging.getLogger(__name__)
Mapping = dict[str, dict[str, list[str]]]  # check_id -> {"axe": [...], "lighthouse": [...], "wave": [...]}
TOOLS = ("axe", "lighthouse", "wave")
ID_COLUMN = "common_check_id"
TOOL_COLUMNS = {
    "axe": "axe_rule_id",
    "lighthouse": "lighthouse_audit_id",
    "wave": "wave_code",
}
AXE_SOURCE = "axe-core"
LIGHTHOUSE_SOURCE = "lighthouse"


# Placeholders used in mapping_table_1.csv to say "no rule for this tool"
EMPTY_MARKERS = {"none"}


def _split_cell(cell: str | None) -> list[str]:
    if not cell:
        return []
    parts = (part.strip() for part in re.split(r"[;,]", cell))
    return [p for p in parts if p and p.lower() not in EMPTY_MARKERS]

def load_mapping(path: Path) -> Mapping:
    mapping: Mapping = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        header = [name.strip() for name in (reader.fieldnames or [])]
        missing = [c for c in (ID_COLUMN, *TOOL_COLUMNS.values()) if c not in header]
        if missing:
            raise ValueError(f"{path}: missing column(s) {missing}; header is {header}")

        for row in reader:
            row = {(k or "").strip(): v for k, v in row.items()}
            check_id = (row.get(ID_COLUMN) or "").strip()
            if not check_id:
                continue
            entry = mapping.setdefault(check_id, {tool: [] for tool in TOOLS})
            for tool, column in TOOL_COLUMNS.items():
                for raw_id in _split_cell(row.get(column)):
                    if raw_id not in entry[tool]:  # no duplicates if check_id repeats
                        entry[tool].append(raw_id)

    logger.debug("Loaded mapping for %d checks from %s", len(mapping), path)
    return mapping



def build_reverse_index(mapping: Mapping, tool: str) -> dict[str, list[str]]:
    index: dict[str, list[str]] = {}
    for check_id, entry in mapping.items():
        for raw_id in entry.get(tool, []):
            index.setdefault(raw_id, []).append(check_id)
    return index


def evidence_with_page(page_url: str, text: str) -> str:

    """Every evidence starts with '[page_url] ' (contract section 1)."""
    return f"[{page_url}] {text}"


def build_findings(index: dict[str, list[str]], raw_id: str,
    source: str, status: Status, page_url: str, detail: str | None = None, ) -> list[Finding]:

    check_ids = index.get(raw_id)
    if not check_ids:
        logger.debug("%s: raw id %r not in mapping, ignored", source, raw_id)
        return []
    evidence = evidence_with_page(page_url, detail if detail is not None else raw_id)
    return [
        Finding(check_id=check_id, source=source, status=status, evidence=evidence)
        for check_id in check_ids
    ]


def _format_target(target) -> str:
    if isinstance(target, (list, tuple)):
        return " ".join(_format_target(part) for part in target)
    return str(target)


def _axe_fail_detail(item: dict) -> str:
    rule_id = item.get("id", "")
    nodes = item.get("nodes") or []
    help_text = (item.get("help") or "").strip()
    if nodes:
        first = _format_target(nodes[0].get("target", ""))
        detail = f"{rule_id}: {len(nodes)} element(s), e.g. {first}."
    else:
        detail = f"{rule_id}: 0 element(s)."
    return f"{detail} {help_text}".strip()


def adapt_axe(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]:
    index = build_reverse_index(mapping, "axe")
    findings: list[Finding] = []

    for item in raw.get("violations") or []:
        findings += build_findings(
            index, item.get("id", ""), AXE_SOURCE, "fail", page_url, _axe_fail_detail(item)
        )

    for item in raw.get("incomplete") or []:
        help_text = (item.get("help") or "").strip()
        detail = f"axe could not decide {item.get('id', '')}: {help_text}".rstrip(": ").strip()
        findings += build_findings(
            index, item.get("id", ""), AXE_SOURCE, "needs-review", page_url, detail
        )

    for item in raw.get("passes") or []:
        findings += build_findings(index, item.get("id", ""), AXE_SOURCE, "pass", page_url)

    for item in raw.get("inapplicable") or []:
        findings += build_findings(
            index, item.get("id", ""), AXE_SOURCE, "not-applicable", page_url
        )

    return findings


def _lighthouse_fail_detail(audit_id: str, audit: dict) -> str:
    title = (audit.get("title") or "").strip()
    detail = f"{audit_id}: {title}".rstrip(": ").strip()
    details = audit.get("details")
    if isinstance(details, dict) and "items" in details:
        detail += f"; {len(details.get('items') or [])} item(s)"
    return detail


def _lighthouse_error_detail(audit_id: str, audit: dict) -> str:
    message = (audit.get("errorMessage") or "").strip()
    return f"{audit_id}: {message}" if message else f"{audit_id}: Lighthouse could not run this audit"


def adapt_lighthouse(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]:
    index = build_reverse_index(mapping, "lighthouse")
    findings: list[Finding] = []

    for audit_id, audit in (raw.get("audits") or {}).items():
        if not isinstance(audit, dict):
            continue
        mode = audit.get("scoreDisplayMode")

        if mode in ("binary", "numeric"):
            score = audit.get("score")
            if score is None:
                continue  # no score: nothing to conclude
            if score >= 1:
                findings += build_findings(index, audit_id, LIGHTHOUSE_SOURCE, "pass", page_url)
            else:
                findings += build_findings(
                    index, audit_id, LIGHTHOUSE_SOURCE, "fail", page_url,
                    _lighthouse_fail_detail(audit_id, audit),
                )
        elif mode == "notApplicable":
            findings += build_findings(index, audit_id, LIGHTHOUSE_SOURCE, "not-applicable", page_url)
        elif mode == "error":
            findings += build_findings(
                index, audit_id, LIGHTHOUSE_SOURCE, "needs-review", page_url,
                _lighthouse_error_detail(audit_id, audit),
            )

    return findings