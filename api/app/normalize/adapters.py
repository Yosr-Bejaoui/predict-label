"""Raw tool output -> Finding objects (Phase 5).

adapt_axe and adapt_lighthouse (owner B) go next to the WAVE section below.
Keep a single _cut and a single load_mapping in this file.
"""
import csv
import logging
import re
from pathlib import Path

from pydantic import ValidationError

from app.schemas import Finding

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
            evidence = _cut(
                f"[{page_url}] {wave_id}: {count} instance(s). {description}"
            ).strip()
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