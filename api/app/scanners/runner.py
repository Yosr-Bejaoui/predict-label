"""Run all agent scanners and merge their findings."""

import importlib
import logging
from collections.abc import Callable

from app.crawler.crawler import PageSnapshot
from app.schemas import Finding

logger = logging.getLogger(__name__)
Scanner = Callable[[list[PageSnapshot]], list[Finding]]

_DEFAULT_SCANNERS = [
    ("app.scanners.keyboard", "run_keyboard_test"),
    ("app.scanners.focus_order", "run_focus_order_test"),
    ("app.scanners.nav_consistency", "run_nav_consistency_test"),
    ("app.scanners.link_text_agent", "run_llm_text_check"),
]


def _default_scanners() -> list[tuple[str, Scanner]]:
    scanners = []
    for module_name, func_name in _DEFAULT_SCANNERS:
        try:
            module = importlib.import_module(module_name)
            scanners.append((func_name, getattr(module, func_name)))
        except (ImportError, AttributeError):
            logger.warning("Scanner %s.%s not available, skipped", module_name, func_name)
    return scanners


def run_agent_scanners(
    snapshots: list[PageSnapshot],
    scanners: list[tuple[str, Scanner]] | None = None,
) -> list[Finding]:
    if scanners is None:
        scanners = _default_scanners()

    findings: list[Finding] = []
    for name, scanner in scanners:
        try:
            result = scanner(snapshots)
        except Exception:
            logger.exception("Scanner %s crashed", name)
            continue
        for item in result or []:
            if isinstance(item, Finding):
                findings.append(item)
            else:
                logger.warning("Scanner %s returned a non-Finding item, ignored", name)
    return findings