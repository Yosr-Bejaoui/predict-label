"""File cache for generated reports.

key = sha256 of (DATA, language, prompt version, model)
Each report is stored as <key>.md in a git-ignored folder (<repo>/.cache/reports
by default, or REPORT_CACHE_DIR if set, which tests use).
There is intentionally no expiry: changing DATA, language, prompt version or
model produces a different key.

The cache is an optimisation, never a dependency: any disk problem is logged
and treated as a miss, so it can never break report generation.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from pathlib import Path

from .. import llm  # adapt: wherever llm.py lives
from .prompts import PROMPT_VERSION

logger = logging.getLogger(__name__)


def current_model() -> str:
    """The model llm.py will call first (same rule as llm._models())."""
    return os.environ.get("LLM_MODEL", llm.DEFAULT_MODEL)


def cache_dir() -> Path:
    override = os.environ.get("REPORT_CACHE_DIR")
    if override:
        return Path(override)
    # this file is <repo>/api/app/report/report_cache.py -> parents[3] is <repo>
    return Path(__file__).resolve().parents[3] / ".cache" / "reports"


def cache_key(data: dict, language: str, model: str | None = None) -> str:
    payload = json.dumps(
        {
            "data": data,
            "language": language,
            "prompt_version": PROMPT_VERSION,
            "model": model or current_model(),
        },
        sort_keys=True,  # same content -> same key, whatever the dict order
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cache_get(key: str) -> str | None:
    """Return the cached report, or None on a miss (or any read problem)."""
    path = cache_dir() / f"{key}.md"
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except OSError as e:
        logger.warning("report cache read failed: %s", e)
        return None
    return text if text.strip() else None


def cache_set(key: str, text: str) -> None:
    """Store a report. Never raises: a failed write is only logged."""
    try:
        folder = cache_dir()
        folder.mkdir(parents=True, exist_ok=True)
        tmp = folder / f"{key}.md.tmp"
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, folder / f"{key}.md")  # atomic: no half-written file
    except OSError as e:
        logger.warning("report cache write failed: %s", e)