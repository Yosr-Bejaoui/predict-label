"""Run report generation on a REAL NormalizedReport and look for invented findings.

Usage (from the repo root):
    python -m api.app.report.check_real_report path/to/normalized_report.json fr

To get that JSON from Phase 5, after normalize(...):
    Path("real_report.json").write_text(report.model_dump_json(indent=2), encoding="utf-8")
"""

from __future__ import annotations

import csv
import json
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
    path = ROOT_DIR / "checklist.csv"  # adapt the path
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {
            r["common_check_id"]: r.get("rule_name", r["common_check_id"])
            for r in csv.DictReader(f)
        }


def run_checks(report_md: str, data: dict, normalized: NormalizedReport) -> list[str]:
    problems: list[str] = []
    all_checks: list[dict] = data.get("checks", [])
    lowered = report_md.lower()
    data_text = json.dumps(data, ensure_ascii=False, default=str)

    # 1. Invented URLs
    for url in set(URL_PATTERN.findall(report_md)):
        if url.rstrip(".,;") not in data_text:
            problems.append(f"Invented URL: {url}")

    # 2. Tools that were not actually used
    used_tools = {t for t in KNOWN_TOOLS if t in data_text.lower()}
    for tool in KNOWN_TOOLS:
        if tool in lowered and tool not in used_tools:
            problems.append(f"Mentions a tool that was not run: {tool}")

    # 3. Forbidden compliance claims
    for claim in FORBIDDEN_CLAIMS:
        if claim in lowered:
            problems.append(f"Forbidden claim: {claim!r}")

    # 3b. Criteria cited that are not in the data
    allowed = allowed_criteria(data)
    for crit in set(CRITERION_PATTERN.findall(report_md)):
        if crit not in allowed:
            problems.append(f"Criterion not in the data: {crit}")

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
            problems.append(f"Invented percentage: {raw}%")

    return problems


def main() -> None:
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)

    json_path = Path(sys.argv[1])
    lang = sys.argv[2] if len(sys.argv) > 2 else "en"

    normalized = NormalizedReport.model_validate_json(json_path.read_text(encoding="utf-8"))
    data = build_data(normalized)

    try:
        report_md = generate_report(normalized, lang)
    except Exception as exc:  # LLM overloaded (503...) -> fallback
        print(f"LLM failed ({exc}); using the fallback report.")
        report_md = _fallback_report(data, lang)

    # 6. Arabic digits only allowed in Arabic reports
    problems = run_checks(report_md, data, normalized)
    if lang != "ar" and ARABIC_DIGITS.search(report_md):
        problems.append("Arabic digits found in a non-Arabic report")

    print(report_md)
    print("\n" + "=" * 60)
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems:
            print(f" - {p}")
        sys.exit(1)
    print("No invented findings detected.")


if __name__ == "__main__":
    main()
