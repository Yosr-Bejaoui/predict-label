from typing import Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, HttpUrl, model_validator

SCHEMA_VERSION = "1.0.0"

Status = Literal["pass", "fail", "needs-review", "not-applicable", "not-checked"]
Level = Literal["A", "AA", "AAA"]
Scope = Literal["required", "optional"]
Language = Literal["en", "fr", "ar"]


class AnalyzeRequest(BaseModel):
    """Request payload to initiate a new website accessibility analysis."""

    model_config = ConfigDict(extra="forbid")

    url: HttpUrl = Field(
        ...,
        description="Target website URL to crawl and analyze.",
    )
    language: Language = Field(
        default="en",
        description="Preferred language for the accessibility evaluation report.",
    )


class JobStatus(BaseModel):
    """Status tracking information for an asynchronous accessibility scan job."""

    model_config = ConfigDict(extra="forbid")

    job_id: str = Field(
        ...,
        description="Unique identifier assigned to the scan job.",
    )
    status: Literal["queued", "crawling", "scanning", "generating_report", "done", "failed"] = (
        Field(
            ...,
            description="Current execution lifecycle state of the job.",
        )
    )
    created_at: AwareDatetime = Field(
        ...,
        description="UTC timezone-aware timestamp when the job was initially created.",
    )
    error: str | None = Field(
        default=None,
        description="Error details if the job encountered a failure, otherwise None.",
    )

    @model_validator(mode="after")
    def validate_failed_error(self) -> Self:
        if self.status == "failed":
            if not self.error or not self.error.strip():
                raise ValueError("Error must be non-empty when status is 'failed'.")
        return self


class Finding(BaseModel):
    """A single source verdict on an accessibility check before voting aggregation."""

    model_config = ConfigDict(extra="forbid")

    check_id: str = Field(
        ...,
        pattern=r"^[a-z0-9]+(_[a-z0-9]+)*$",
        description="Check identifier in snake_case format.",
    )
    source: str = Field(
        ...,
        description="Scanner or agent that produced this finding (e.g. axe-core).",
    )
    status: Status = Field(
        ...,
        description="Accessibility verdict status from this source.",
    )
    evidence: str = Field(
        default="",
        description="Supporting evidence or failure details from the source.",
    )

    @model_validator(mode="after")
    def validate_evidence(self) -> Self:
        if self.status in ("fail", "needs-review"):
            if not self.evidence or not self.evidence.strip():
                raise ValueError(
                    f"Evidence cannot be empty when status is '{self.status}'."
                )
        return self


class CheckResult(BaseModel):
    """The consolidated final verdict for an accessibility check rule."""

    model_config = ConfigDict(extra="forbid")

    check_id: str = Field(
        ...,
        pattern=r"^[a-z0-9]+(_[a-z0-9]+)*$",
        description="Check identifier in snake_case format.",
    )
    wcag_criterion: str = Field(
        ...,
        pattern=r"^[1-4]\.\d{1,2}\.\d{1,2}$",
        description="WCAG success criterion identifier (e.g., 1.1.1, 1.4.10).",
    )
    level: Level = Field(
        ...,
        description="WCAG conformance level (A, AA, or AAA).",
    )
    scope: Scope = Field(
        ...,
        description="Compliance scope: required for legal compliance or optional.",
    )
    status: Status = Field(
        ...,
        description="Final consensus verdict status for this check rule.",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score for the verdict between 0.0 and 1.0 inclusive.",
    )
    evidence: str = Field(
        default="",
        description="Consolidated evidence or failure explanation for the check verdict.",
    )
    sources: list[str] = Field(
        default_factory=list,
        description="List of tools or agents that contributed to this check verdict.",
    )

    @model_validator(mode="after")
    def validate_evidence(self) -> Self:
        if self.status in ("fail", "needs-review"):
            if not self.evidence or not self.evidence.strip():
                raise ValueError(
                    f"Evidence cannot be empty when status is '{self.status}'."
                )
        return self


class NormalizedReport(BaseModel):
    """Aggregated accessibility scan report containing normalized check results."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = Field(
        default=SCHEMA_VERSION,
        description="Schema contract version identifier.",
    )
    url: str = Field(
        ...,
        description="Target web page URL that was scanned.",
    )
    scanned_at: AwareDatetime = Field(
        ...,
        description="UTC timezone-aware timestamp when the scan was executed.",
    )
    pages_scanned: int = Field(
        ...,
        ge=0,
        description="Total number of web pages crawled and scanned.",
    )
    checks: list[CheckResult] = Field(
        ...,
        description="List of finalized check results.",
    )

    @model_validator(mode="after")
    def validate_unique_check_ids(self) -> Self:
        seen = set()
        for check in self.checks:
            if check.check_id in seen:
                raise ValueError(
                    f"Duplicate check_id '{check.check_id}' found in checks."
                )
            seen.add(check.check_id)
        return self

    def summary(self) -> dict[str, int]:
        """Count check statuses for required scope checks only."""
        counts: dict[str, int] = {
            "pass": 0,
            "fail": 0,
            "needs-review": 0,
            "not-applicable": 0,
            "not-checked": 0,
        }
        for check in self.checks:
            if check.scope == "required":
                counts[check.status] += 1
        return counts


class Report(BaseModel):
    """Complete accessibility evaluation report formatted for display or export."""

    model_config = ConfigDict(extra="forbid")

    normalized: NormalizedReport = Field(
        ...,
        description="Normalized scan data and check results.",
    )
    language: Language = Field(
        ...,
        description="Language code of the report content.",
    )
    report_text: str = Field(
        ...,
        description="Full text or markdown content of the generated report.",
    )
    pdf_url: str | None = Field(
        default=None,
        description="Optional URL pointing to an exported PDF copy of this report.",
    )


class JobResult(BaseModel):
    """Result payload returned by GET /result/{job_id}."""

    model_config = ConfigDict(extra="forbid")

    status: JobStatus = Field(
        ...,
        description="Current status and metadata of the analysis job.",
    )
    report: Report | None = Field(
        default=None,
        description="Generated report if the job completed successfully, else None.",
    )

    @model_validator(mode="after")
    def validate_report_status_consistency(self) -> Self:
        if self.status.status == "done":
            if self.report is None:
                raise ValueError("Report must not be None when status is 'done'.")
        else:
            if self.report is not None:
                raise ValueError(
                    f"Report must be None when status is '{self.status.status}'."
                )
        return self
