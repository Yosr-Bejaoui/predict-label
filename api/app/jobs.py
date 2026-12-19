"""Thread-safe in-memory job store."""

import threading
import uuid
from datetime import datetime, timezone

from app.schemas import JobResult, JobStatus, Report

_TERMINAL = frozenset(("done", "failed"))


class JobStore:
    """Dictionary-backed store with a lock for thread safety."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}

    # ── creation ──────────────────────────────────────────────

    def create(self) -> str:
        """Create a new queued job and return its id."""
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc)
        with self._lock:
            self._jobs[job_id] = {
                "job_id": job_id,
                "url": None,
                "status": "queued",
                "created_at": now,
                "error": None,
                "report": None,
            }
        return job_id

    def try_create(self, max_active: int, url: str | None = None) -> str | None:
        """Create a job only if the active count is below *max_active*.

        Active = not in a terminal state (done / failed).
        The check and create happen under the same lock hold so two
        concurrent requests cannot both sneak past the cap.
        """
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc)
        with self._lock:
            active = sum(
                1 for j in self._jobs.values() if j["status"] not in _TERMINAL
            )
            if active >= max_active:
                return None
            self._jobs[job_id] = {
                "job_id": job_id,
                "url": url,
                "status": "queued",
                "created_at": now,
                "error": None,
                "report": None,
            }
        return job_id

    # ── reads ─────────────────────────────────────────────────

    def get(self, job_id: str) -> JobResult | None:
        """Return a ``JobResult`` for *job_id*, or ``None`` if unknown."""
        with self._lock:
            data = self._jobs.get(job_id)
        if data is None:
            return None
        status = JobStatus(
            job_id=data["job_id"],
            status=data["status"],
            created_at=data["created_at"],
            error=data["error"],
        )
        return JobResult(status=status, report=data["report"])

    # ── mutations ─────────────────────────────────────────────

    def update_status(self, job_id: str, status: str) -> None:
        """Set a non-terminal status (crawling / scanning / generating_report)."""
        with self._lock:
            data = self._jobs.get(job_id)
            if data is None:
                raise KeyError(job_id)
            if data["status"] in _TERMINAL:
                return
            data["status"] = status

    def set_report(self, job_id: str, report: Report) -> None:
        """Mark the job as done and attach the report."""
        with self._lock:
            data = self._jobs.get(job_id)
            if data is None:
                raise KeyError(job_id)
            if data["status"] in _TERMINAL:
                return
            data["status"] = "done"
            data["report"] = report

    def set_error(self, job_id: str, message: str) -> None:
        """Mark the job as failed with an error message."""
        with self._lock:
            data = self._jobs.get(job_id)
            if data is None:
                raise KeyError(job_id)
            if data["status"] in _TERMINAL:
                return
            error = message.strip() if message and message.strip() else "Unknown error"
            data["status"] = "failed"
            data["error"] = error
