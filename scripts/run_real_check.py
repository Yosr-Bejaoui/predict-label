"""One-shot real scan and report check dev script."""

from __future__ import annotations

import logging
import re
import shutil
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING
from urllib.parse import urlparse

if TYPE_CHECKING:
    from app.schemas import NormalizedReport


def generate_and_validate_report(
    normalized: NormalizedReport,
    rule_names: dict[str, str],
    language: str,
) -> tuple[str, list[str], dict]:
    from app.report.generate import generate_report
    from app.report.report_data import build_data
    from app.report.validation import validate_report

    data = build_data(normalized, rule_names)
    report_md = generate_report(normalized, rule_names, language=language)
    return report_md, validate_report(report_md, data), data


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "api"))

    from app.normalize import adapters
    from app.normalize.normalize import load_checklist, normalize
    from app.report.generate import _fallback_report
    from app.report.report_data import allowed_criteria
    from app.report.validation import CRITERION_PATTERN
    from app.scanners.deterministic import load_env, run_deterministic_scanners

    load_env()
    logging.basicConfig(level=logging.INFO, format="  [%(levelname)s] %(message)s")

    original_which = shutil.which

    def which_win(cmd: str, *args: object, **kwargs: object) -> str | None:
        if cmd == "lighthouse":
            return original_which("lighthouse.cmd") or original_which(cmd, *args, **kwargs)
        return original_which(cmd, *args, **kwargs)

    shutil.which = which_win

    args = [arg for arg in sys.argv[1:] if not arg.startswith("--")]
    strict = "--strict" in sys.argv
    use_agents = "--no-agents" not in sys.argv
    url = args[0] if args else "https://example.com"
    language = args[1] if len(args) > 1 else "en"

    print(f"[1/5] Scan de {url} (1-2 min)...")
    snapshot = SimpleNamespace(url=url, status="ok")
    results = run_deterministic_scanners(snapshot)
    raw_deterministic: dict[str, dict[str, object]] = {}
    for tool, result in results.items():
        print(
            f"  {tool}: {result['status']}"
            + (f" - {result['error']}" if result["error"] else "")
        )
        if result["status"] == "ok":
            raw_deterministic[tool] = {url: result["raw"]}
    if not raw_deterministic:
        print("Aucun scanner n'a reussi.")
        return 1

    failed = [
        tool
        for tool in ("axe", "lighthouse", "wave")
        if results.get(tool, {}).get("status") != "ok"
    ]
    if failed:
        print(f"ATTENTION : scanners en echec : {', '.join(failed)}")
        if strict:
            print("Mode --strict : arret car un scanner a echoue.")
            return 1

    agent_findings: list[object] = []
    pages_scanned = 1
    if use_agents:
        from app.crawler.crawler import CrawlStatus, crawl
        from app.scanners.runner import run_agent_scanners

        print("[2/5] Crawl + agents...")
        all_snaps = crawl(url, max_internal_links=2)
        snapshots = [snap for snap in all_snaps if snap.status == CrawlStatus.SUCCESS]
        if not snapshots:
            print("Crawl en echec : aucune page exploitable.")
            return 1
        agent_findings = run_agent_scanners(snapshots)
        pages_scanned = len(snapshots)
    else:
        print("[2/5] Crawl + agents ignores (--no-agents).")

    print("[3/5] Normalisation...")
    mapping = adapters.load_mapping(root / "data" / "mapping_table_1.csv")
    checklist = load_checklist(root / "data" / "checklist.csv")
    normalized = normalize(
        url=url,
        scanned_at=datetime.now(UTC),
        pages_scanned=pages_scanned,
        raw_deterministic=raw_deterministic,
        agent_findings=agent_findings,
        checklist=checklist,
        mapping=mapping,
    )
    (root / "real_report.json").write_text(
        normalized.model_dump_json(indent=2), encoding="utf-8"
    )

    rule_names = {
        row["common_check_id"]: row.get("rule_name")
        or row.get("wcag_name")
        or row["common_check_id"]
        for row in checklist
    }
    report_md = ""
    report_problems: list[str] = []
    data: dict = {}
    for attempt in range(1, 5):
        report_md, report_problems, data = generate_and_validate_report(
            normalized, rule_names, language
        )
        section_count = len(re.findall(r"^## ", report_md, flags=re.MULTILINE))
        fallback = _fallback_report(normalized, rule_names, language)
        if report_md != fallback and not report_problems and section_count == 9:
            break
        time.sleep(30 * attempt)
    else:
        print("LLM indisponible apres plusieurs essais.")
        return 1

    host = urlparse(url).netloc.replace(":", "_")
    out = root / "docs" / "report_samples" / f"real_{host}_{language}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report_md, encoding="utf-8")

    problems = report_problems
    for criterion in sorted(set(CRITERION_PATTERN.findall(report_md)) - allowed_criteria(data)):
        problems.append(f"Critere invente : {criterion}")
    if re.search(r"[٠-٩۰-۹]", report_md):
        problems.append("Chiffres arabes-indiens trouves")
    section_count = len(re.findall(r"^## ", report_md, flags=re.MULTILINE))
    if section_count != 9:
        problems.append(f"9 sections attendues, {section_count} trouvees")

    if problems:
        print("\n".join(problems))
        return 1
    print(f"Saved {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
