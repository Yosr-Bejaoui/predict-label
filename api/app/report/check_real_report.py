"""Run report generation on a REAL NormalizedReport and look for invented findings.

Usage (from the repo root):
    python -m api.app.report.check_real_report path/to/normalized_report.json fr

To get that JSON from Phase 5, after normalize(...):
    Path("real_report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[3]
load_dotenv(ROOT_DIR / ".env")

from api.app.report.generate import _fallback_report, generate_report
from api.app.report.report_data import allowed_criteria, build_data
from api.app.report.validation import CRITERION_PATTERN
from api.app.schemas import NormalizedReport

URL_PATTERN = re.compile(r"https?://[^\s)>\]\"']+")
PERCENT_PATTERN = re.compile(r"(\d+(?:[.,]\d+)?)\s*[%٪]")
ARABIC_DIGITS = re.compile(r"[٠-٩۰-۹]")
KNOWN_TOOLS = ("axe-core", "lighthouse", "wave", "pa11y", "tenon", "sortsite")
FORBIDDEN_CLAIMS = (
    "is compliant",
    "is accessible",
    "fully accessible",
    "conforms to",
    "est conforme",
    "est accessible",
    "entièrement accessible",
)


def load_rule_names() -> dict[str, str]:
    """Adapt: read rule names from your checklist.csv (check_id -> rule name)."""
    import csv

    path = ROOT_DIR / "checklist.csv"  # adapt the path
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {
            r["common_check_id"]: r.get("rule_name", r["common_check_id"])
            for r in csv.DictReader(f)
        }


def run_checks(report_md: str, data: dict, normalized: NormalizedReport) -> list[str]:
    problems: list[str] = []
    all_checks = data["required_checks"] + data["optional_checks"]

    # 1. Invented criteria
    allowed = allowed_criteria(data)
    for c in sorted(set(CRITERION_PATTERN.findall(report_md)) - allowed):
        problems.append(f"Invented criterion: {c}")

    # 2. Arabic-Indic digits (criteria must use 0-9)
    if ARABIC_DIGITS.search(report_md):
        problems.append("Arabic-Indic digits found (rule 2 asks for 0-9)")

    # 3. Exactly nine sections
    headings = re.findall(r"^## ", report_md, flags=re.MULTILINE)
    if len(headings) != 9:
        problems.append(f"Expected 9 sections, found {len(headings)}")

    # 4. Every failed / needs-review criterion must be mentioned
    for c in all_checks:
        if c["status"] in ("fail", "needs-review") and c["wcag_criterion"] not in report_md:
            problems.append(
                f"Missing {c['status']} criterion: {c['wcag_criterion']} ({c['check_id']})"
            )

    # 5. Invented percentages
    ok_percents = {round(c["confidence"] * 100) for c in all_checks if "confidence" in c}
    for raw in PERCENT_PATTERN.findall(report_md):
        value = round(float(raw.replace(",", ".")))
        if value not in ok_percents:
            problems.append(f"Percentage not in DATA: {raw}%")

    # 6. Invented URLs
    known_text = data["url"] + " ".join(c.get("evidence", "") for c in all_checks)
    for u in URL_PATTERN.findall(report_md):
        if u.rstrip(".,") not in known_text:
            problems.append(f"URL not in DATA: {u}")

    # 7. Tools that never appear in sources
    used_tools = {s for c in normalized.checks for s in c.sources}
    for tool in KNOWN_TOOLS:
        if tool in report_md.lower() and tool not in used_tools:
            problems.append(f"Tool mentioned but not in sources: {tool}")

    # 8. Forbidden compliance claims
    for phrase in FORBIDDEN_CLAIMS:
        if phrase in report_md.lower():
            problems.append(f"Forbidden claim: '{phrase}'")

    # 9. Counts shown in the table
    for status, n in data["counts"].items():
        if str(n) not in report_md:
            problems.append(f"Count for {status} ({n}) not found in report")

    return problems


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    json_path = Path(sys.argv[1])
    language = sys.argv[2] if len(sys.argv) > 2 else "en"

    normalized = NormalizedReport.model_validate_json(json_path.read_text(encoding="utf-8"))
    rule_names = load_rule_names()
    data = build_data(normalized, rule_names)

    report_md = generate_report(normalized, rule_names, language=language)
    if report_md == _fallback_report():
        sys.exit("Got the fallback report (LLM down or invalid). Try again later.")

    out = ROOT_DIR / "docs" / "report_samples" / f"real_{language}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report_md, encoding="utf-8")
    print(f"Saved: {out}\n")

    problems = run_checks(report_md, data, normalized)
    if problems:
        print(f"{len(problems)} problem(s) found:")
        for p in problems:
            print(f"  - {p}")
        sys.exit(1)
    print("No invented finding detected by the automatic checks.")


if __name__ == "__main__":
    main()
