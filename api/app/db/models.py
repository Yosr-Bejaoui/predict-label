"""SQLAlchemy models for jobs and results."""

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative base class for database models."""


class JobModel(Base):
    """Storage model for a scan job record."""

    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    result: Mapped[Optional["ResultModel"]] = relationship(
        "ResultModel",
        back_populates="job",
        cascade="all, delete-orphan",
        uselist=False,
    )


class ResultModel(Base):
    """Storage model for an accessibility analysis result."""

    __tablename__ = "results"

    job_id: Mapped[str] = mapped_column(
        String,
        ForeignKey("jobs.id", ondelete="CASCADE"),
        primary_key=True,
    )
    report_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    normalized_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    report_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pdf_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    input_hash: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    job: Mapped["JobModel"] = relationship(
        "JobModel",
        back_populates="result",
    )
