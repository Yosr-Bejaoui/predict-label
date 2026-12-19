"""Pipeline steps and job runner."""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import CHECKLIST_PATH, MAPPING_PATH, SCREENSHOTS_ROOT
from app.crawler.crawler import CrawlStatus, PageSnapshot, crawl
from app.jobs import JobStore
from app.normalize.adapters import load_mapping
from app.normalize.normalize import load_checklist, normalize
from app.report.generate import build_report
from app.scanners.deterministic import run_deterministic_scanners
from app.scanners.runner import run_agent_scanners
from app.schemas import NormalizedReport, Report

logger = logging.getLogger(__name__)


def _default_crawl(url: str, screenshots_dir: Path) -> list[PageSnapshot]:
    return crawl(url, screenshots_dir=screenshots_dir)


def _default_scan(snapshots: list[PageSnapshot]) -> dict[str, Any]:
    results_by_page = {
        snapshot.url: run_deterministic_scanners(
            snapshot,
            is_homepage=index == 0,
        )
        for index, snapshot in enumerate(snapshots)
    }
    return {
        "raw_deterministic": build_raw_deterministic(results_by_page),
        "agent_findings": run_agent_scanners(snapshots),
    }


def _default_normalize(
    url: str, snapshots: list[PageSnapshot], scan_output: dict[str, Any],
) -> NormalizedReport:
    return normalize(
        url=url,
        scanned_at=datetime.now(timezone.utc),
        pages_scanned=len(snapshots),
        raw_deterministic=scan_output["raw_deterministic"],
        agent_findings=scan_output["agent_findings"],
        checklist=load_checklist(CHECKLIST_PATH),
        mapping=load_mapping(MAPPING_PATH),
    )


def _default_write_report(normalized: NormalizedReport, language: str) -> Report:
    checklist = load_checklist(CHECKLIST_PATH)
    rule_names = {
        row["common_check_id"]: row["wcag_name"]
        for row in checklist
    }
    return build_report(normalized, rule_names, language)


@dataclass
class PipelineSteps:
    """The four callables that make up the analysis pipeline."""

    crawl: Any = field(default_factory=lambda: _default_crawl)
    scan: Any = field(default_factory=lambda: _default_scan)
    normalize: Any = field(default_factory=lambda: _default_normalize)
    write_report: Any = field(default_factory=lambda: _default_write_report)


def build_raw_deterministic(
    results_by_page: dict[str, dict],
) -> dict[str, dict[str, object]]:
    """Turn per-page results into per-tool results.

    Input:  {page_url: {tool: {status, raw, ...}}}
    Output: {tool: {page_url: raw}}

    Only entries with status == "ok" and raw not None are kept.
    """
    by_tool: dict[str, dict[str, object]] = {}
    for page_url, tools in results_by_page.items():
        for tool, entry in tools.items():
            if entry.get("status") == "ok" and entry.get("raw") is not None:
                by_tool.setdefault(tool, {})[page_url] = entry["raw"]
    return by_tool


def run_job(
    job_id: str,
    url: str,
    language: str,
    store: JobStore,
    steps: PipelineSteps,
) -> None:
    """Execute the full pipeline.  Never raises."""
    try:
        # ── crawl ─────────────────────────────────────────────
        store.update_status(job_id, "crawling")
        screenshots_dir = SCREENSHOTS_ROOT / job_id
        snapshots = steps.crawl(url, screenshots_dir)

        # Check for failed / empty crawl
        if not snapshots or snapshots[0].status == CrawlStatus.CRAWL_FAILED:
            error_msg = "Crawl failed"
            if snapshots:
                raw = snapshots[0].error or "Crawl failed"
                first_line = raw.split("\n", 1)[0][:300]
                error_msg = first_line
            store.set_error(job_id, error_msg)
            return

        # Filter out failed inner pages
        kept = [s for s in snapshots if s.status != CrawlStatus.CRAWL_FAILED]

        # ── scan ──────────────────────────────────────────────
        store.update_status(job_id, "scanning")
        try:
            scan_output = steps.scan(kept)
        except NotImplementedError as exc:
            store.set_error(job_id, str(exc))
            return
        except Exception as exc:
            logger.exception("Scan failed for job %s", job_id)
            store.set_error(
                job_id, f"Step 'scan' failed ({type(exc).__name__})"
            )
            return

        # ── normalize ─────────────────────────────────────────
        store.update_status(job_id, "generating_report")
        try:
            normalized = steps.normalize(url, kept, scan_output)
        except NotImplementedError as exc:
            store.set_error(job_id, str(exc))
            return
        except Exception as exc:
            logger.exception("Normalize failed for job %s", job_id)
            store.set_error(
                job_id, f"Step 'normalize' failed ({type(exc).__name__})"
            )
            return

        # ── write report ──────────────────────────────────────
        try:
            report = steps.write_report(normalized, language)
        except NotImplementedError as exc:
            store.set_error(job_id, str(exc))
            return
        except Exception as exc:
            logger.exception("write_report failed for job %s", job_id)
            store.set_error(
                job_id, f"Step 'write_report' failed ({type(exc).__name__})"
            )
            return

        store.set_report(job_id, report)

    except Exception as exc:
        logger.exception("Unexpected error in run_job for %s", job_id)
        try:
            store.set_error(
                job_id, f"Step 'crawl' failed ({type(exc).__name__})"
            )
        except Exception:
            logger.exception("set_error itself failed for job %s", job_id)
