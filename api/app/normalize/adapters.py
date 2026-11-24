import csv
import logging
import re
from pathlib import Path

from pydantic import ValidationError

from app.schemas import Finding, Status

log = logging.getLogger(__name__)

Mapping = dict[str, dict[str, list[str]]]  # check_id -> {"axe": [...], "lighthouse": [...], "wave": [...]}

_SOURCE_MAX = 160


def _cut(text: str, limit: int = _SOURCE_MAX) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _split_cell(cell: str | None) -> list[str]:
    """Split on ';' or ','; drop blanks, the 'none' placeholder and duplicates."""
    out: list[str] = []
    for part in re.split(r"[;,]", cell or ""):
        part = part.strip()
        if part and part.lower() != "none" and part not in out:
            out.append(part)
    return out


def load_mapping(path: Path) -> Mapping:
    """Read data/mapping_table_1.csv (columns: common_check_id, axe_rule_id,
    lighthouse_audit_id, wave_code)."""
    mapping: Mapping = {}
    with Path(path).open(newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            check_id = (row.get("common_check_id") or "").strip()
            if not check_id:
                continue
            if check_id in mapping:
                raise ValueError(f"Duplicate common_check_id in mapping: {check_id}")
            mapping[check_id] = {
                "axe": _split_cell(row.get("axe_rule_id")),
                "lighthouse": _split_cell(row.get("lighthouse_audit_id")),
                "wave": _split_cell(row.get("wave_code")),
            }
    return mapping


# ---- shared helpers (axe / lighthouse) ----

AXE_SOURCE = "axe-core"
LIGHTHOUSE_SOURCE = "lighthouse"


def build_reverse_index(mapping: Mapping, tool: str) -> dict[str, list[str]]:
    """raw tool id -> [check_id, ...] for one tool ("axe", "lighthouse" or "wave")."""
    index: dict[str, list[str]] = {}
    for check_id, entry in mapping.items():
        for raw_id in entry.get(tool, []):
            index.setdefault(raw_id, []).append(check_id)
    return index


def evidence_with_page(page_url: str, text: str) -> str:
    """Every evidence starts with '[page_url] ' (contract section 1)."""
    return f"[{page_url}] {text}"


def build_findings(
    index: dict[str, list[str]],
    raw_id: str,
    source: str,
    status: Status,
    page_url: str,
    detail: str | None = None,
) -> list[Finding]:
    """One Finding per check_id mapped to raw_id. Unknown ids give []."""
    check_ids = index.get(raw_id)
    if not check_ids:
        log.debug("%s: raw id %r not in mapping, ignored", source, raw_id)
        return []
    detail_text = detail if detail is not None else raw_id
    evidence = evidence_with_page(page_url, _cut(detail_text))
    return [
        Finding(check_id=check_id, source=source, status=status, evidence=evidence)
        for check_id in check_ids
    ]


# ---- axe ----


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
    if not isinstance(raw, dict):
        log.debug("axe-core: raw is not a dict, ignored")
        return []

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


# ---- lighthouse ----


def _lighthouse_fail_detail(audit_id: str, audit: dict) -> str:
    title = (audit.get("title") or "").strip()
    detail = f"{audit_id}: {title}".rstrip(": ").strip()
    details = audit.get("details")
    if isinstance(details, dict) and "items" in details:
        detail += f"; {len(details.get('items') or [])} item(s)"
    return detail


def _lighthouse_error_detail(audit_id: str, audit: dict) -> str:
    message = (audit.get("errorMessage") or "").strip()
    if message:
        return f"{audit_id}: {message}"
    return f"{audit_id}: Lighthouse could not run this audit"


def adapt_lighthouse(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]:
    if not isinstance(raw, dict):
        log.debug("lighthouse: raw is not a dict, ignored")
        return []

    index = build_reverse_index(mapping, "lighthouse")
    findings: list[Finding] = []

    audits = raw.get("audits")
    if not isinstance(audits, dict):
        return []

    for audit_id, audit in audits.items():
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
            findings += build_findings(
                index, audit_id, LIGHTHOUSE_SOURCE, "not-applicable", page_url
            )
        elif mode == "error":
            findings += build_findings(
                index, audit_id, LIGHTHOUSE_SOURCE, "needs-review", page_url,
                _lighthouse_error_detail(audit_id, audit),
            )
        # "manual", "informative" and unknown modes are ignored

    return findings


# ---- WAVE ----

_WAVE_SOURCE = "wave"
_WAVE_CATEGORIES = {"error": "fail", "contrast": "fail", "alert": "needs-review"}


def _wave_index(mapping: Mapping) -> dict[str, list[str]]:
    """wave_code -> [check_id, ...] (inverse of the mapping, stable order)."""
    index: dict[str, list[str]] = {}
    for check_id, tools in mapping.items():
        for wave_id in tools.get("wave", []):
            index.setdefault(wave_id, []).append(check_id)
    return index


def _wave_items(category: dict | None) -> list[dict]:
    """WAVE API returns items as {id: {...}}; a list of {id: ...} is tolerated too."""
    items = (category or {}).get("items") or {}
    if isinstance(items, dict):
        return [{"id": k, **v} for k, v in items.items() if isinstance(v, dict)]
    return [i for i in items if isinstance(i, dict) and i.get("id")]


def adapt_wave(raw: dict, page_url: str, mapping: Mapping) -> list[Finding]:
    # Phase 4 gives raw=None when the scanner was skipped or errored.
    if not isinstance(raw, dict) or not (raw.get("status") or {}).get("success", False):
        return []

    index = _wave_index(mapping)
    categories = raw.get("categories") or {}
    findings: list[Finding] = []

    for category, status in _WAVE_CATEGORIES.items():
        for item in _wave_items(categories.get(category)):
            wave_id = item["id"]
            check_ids = index.get(wave_id)
            if not check_ids:
                log.debug("WAVE id %s not in mapping", wave_id)
                continue
            count = item.get("count", 1)
            if not count:  # 0 instances = no issue (Phase 4 also skips zero counts)
                continue
            description = str(item.get("description", "")).strip()
            detail = f"{wave_id}: {count} instance(s). {description}".strip()
            evidence = evidence_with_page(page_url, _cut(detail))
            for check_id in check_ids:
                try:
                    findings.append(
                        Finding(check_id=check_id, source=_WAVE_SOURCE,
                                status=status, evidence=evidence)
                    )
                except ValidationError:
                    log.warning("Invalid check_id %r in mapping (WAVE id %s)", check_id, wave_id)
    return findings
# ---- end WAVE ----