"""PostgreSQL-backed JobStore implementation."""

import uuid
from datetime import datetime, timezone
from typing import Callable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.db.models import JobModel, ResultModel
from app.db.session import get_session_factory
from app.schemas import JobResult, JobStatus, Report

_TERMINAL = frozenset(("done", "failed"))
_ADVISORY_LOCK_KEY = 84729104  # Fixed 64-bit integer for Postgres advisory xact lock


class PostgresJobStore:
    """PostgreSQL-backed store with atomic transaction-level concurrency control."""

    def __init__(
        self,
        session_factory: Optional[Callable[[], Session]] = None,
    ) -> None:
        self._session_factory_override = session_factory

    def _get_session(self) -> Session:
        if self._session_factory_override is not None:
            return self._session_factory_override()
        return get_session_factory()()

    # ── creation ──────────────────────────────────────────────

    def create(self, url: Optional[str] = None) -> str:
        """Create a new queued job and return its id."""
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc)
        with self._get_session() as session:
            with session.begin():
                job = JobModel(
                    id=job_id,
                    url=url,
                    status="queued",
                    created_at=now,
                    finished_at=None,
                    error=None,
                )
                session.add(job)
        return job_id

    def try_create(self, max_active: int, url: Optional[str] = None) -> Optional[str]:
        """Create a job only if the active count is below *max_active*.

        Uses pg_advisory_xact_lock to ensure atomic check-and-insert
        within a single transaction.
        """
        job_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc)
        with self._get_session() as session:
            with session.begin():
                # Acquire transaction-scoped advisory lock
                session.execute(
                    text("SELECT pg_advisory_xact_lock(:key)"),
                    {"key": _ADVISORY_LOCK_KEY},
                )

                stmt = text(
                    "SELECT count(*) FROM jobs WHERE status NOT IN ('done', 'failed')"
                )
                active = session.scalar(stmt) or 0
                if active >= max_active:
                    return None

                job = JobModel(
                    id=job_id,
                    url=url,
                    status="queued",
                    created_at=now,
                    finished_at=None,
                    error=None,
                )
                session.add(job)
        return job_id

    # ── reads ─────────────────────────────────────────────────

    def get(self, job_id: str) -> Optional[JobResult]:
        """Return a JobResult for *job_id*, or None if unknown."""
        with self._get_session() as session:
            job = session.get(JobModel, job_id)
            if job is None:
                return None

            # Ensure timezone-aware datetime for Pydantic AwareDatetime
            created_at = job.created_at
            if created_at.tzinfo is None:
                created_at = created_at.replace(tzinfo=timezone.utc)

            status = JobStatus(
                job_id=job.id,
                status=job.status,  # type: ignore[arg-type]
                created_at=created_at,
                error=job.error,
            )

            report: Optional[Report] = None
            if job.result is not None and job.result.report_json:
                report = Report.model_validate(job.result.report_json)

            return JobResult(status=status, report=report)

    # ── mutations ─────────────────────────────────────────────

    def update_status(self, job_id: str, status: str) -> None:
        """Set a non-terminal status (crawling / scanning / generating_report)."""
        with self._get_session() as session:
            with session.begin():
                job = session.get(JobModel, job_id)
                if job is None:
                    raise KeyError(job_id)
                if job.status in _TERMINAL:
                    return
                job.status = status

    def set_report(self, job_id: str, report: Report) -> None:
        """Mark the job as done and attach the report."""
        now = datetime.now(timezone.utc)
        report_dict = report.model_dump(mode="json")
        normalized_dict = (
            report.normalized.model_dump(mode="json")
            if report.normalized
            else None
        )
        report_text = report.report_text if report.report_text else None

        with self._get_session() as session:
            with session.begin():
                job = session.get(JobModel, job_id)
                if job is None:
                    raise KeyError(job_id)
                if job.status in _TERMINAL:
                    return

                job.status = "done"
                job.finished_at = now

                # Upsert / set result record
                result = ResultModel(
                    job_id=job_id,
                    report_json=report_dict,
                    normalized_json=normalized_dict,
                    report_text=report_text,
                    pdf_path=None,
                    input_hash=None,
                )
                session.merge(result)

    def set_error(self, job_id: str, message: str) -> None:
        """Mark the job as failed with an error message."""
        now = datetime.now(timezone.utc)
        error = message.strip() if message and message.strip() else "Unknown error"
        with self._get_session() as session:
            with session.begin():
                job = session.get(JobModel, job_id)
                if job is None:
                    raise KeyError(job_id)
                if job.status in _TERMINAL:
                    return

                job.status = "failed"
                job.error = error
                job.finished_at = now
