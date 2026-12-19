"""Application configuration and environment settings."""

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)


def find_project_root(module_file: Path) -> Path:
    """Find the directory containing the packaged application data."""
    for parent in module_file.resolve().parents:
        if (parent / "data" / "checklist.csv").is_file():
            return parent
    raise FileNotFoundError(
        f"Could not find data/checklist.csv above {module_file}"
    )


REPO_ROOT = find_project_root(Path(__file__))
CHECKLIST_PATH = REPO_ROOT / "data" / "checklist.csv"
MAPPING_PATH = REPO_ROOT / "data" / "mapping_table_1.csv"
SCREENSHOTS_ROOT = REPO_ROOT / "output" / "screenshots"


def get_cors_origins() -> list[str]:
    """Return allowed CORS origins from env, comma-separated."""
    raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173")
    return [o.strip() for o in raw.split(",") if o.strip()]


def get_analyze_rate_limit() -> str:
    """Return the rate-limit string for POST /analyze."""
    return os.environ.get("ANALYZE_RATE_LIMIT", "5/minute")


def get_max_active_jobs() -> int:
    """Return max concurrent active jobs (default 3)."""
    raw = os.environ.get("MAX_ACTIVE_JOBS", "3")
    try:
        val = int(raw)
        if val <= 0:
            raise ValueError
    except (ValueError, TypeError):
        logger.warning("MAX_ACTIVE_JOBS=%r is not a positive int, using default 3", raw)
        return 3
    return val


def get_job_store_backend() -> str:
    """Return the job store backend type ('memory' or 'postgres')."""
    return os.environ.get("JOB_STORE", "memory").strip().lower()


def get_database_url() -> str:
    """Return the raw database URL from environment."""
    return os.environ.get(
        "DATABASE_URL",
        "postgresql://predictlabel:predictlabel@localhost:5432/predictlabel",
    )
