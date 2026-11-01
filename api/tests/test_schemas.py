from datetime import datetime, timezone
import pytest
from pydantic import HttpUrl, ValidationError

from app.schemas import (
    SCHEMA_VERSION,
    AnalyzeRequest,
    CheckResult,
    Finding,
    JobResult,
    JobStatus,
    NormalizedReport,
    Report,
)


def make_valid_analyze_request() -> AnalyzeRequest:
    return AnalyzeRequest(url=HttpUrl("https://example.com/home"), language="en")


def make_valid_job_status() -> JobStatus:
    return JobStatus(
        job_id="job_12345",
        status="scanning",
        created_at=datetime.now(timezone.utc),
        error=None,
    )


def make_valid_finding() -> Finding:
    return Finding(
        check_id="alt_text",
        source="axe-core",
        status="pass",
        evidence="",
    )


def make_valid_check_result(
    check_id: str = "alt_text",
    wcag_criterion: str = "1.1.1",
    level: str = "A",
    scope: str = "required",
    status: str = "pass",
    confidence: float = 0.95,
    evidence: str = "",
) -> CheckResult:
    return CheckResult(
        check_id=check_id,
        wcag_criterion=wcag_criterion,
        level=level,  # type: ignore[arg-type]
        scope=scope,  # type: ignore[arg-type]
        status=status,  # type: ignore[arg-type]
        confidence=confidence,
        evidence=evidence,
        sources=["axe-core", "lighthouse"],
    )


def make_valid_normalized_report() -> NormalizedReport:
    check = make_valid_check_result()
    return NormalizedReport(
        schema_version=SCHEMA_VERSION,
        url="https://example.com/home",
        scanned_at=datetime.now(timezone.utc),
        pages_scanned=3,
        checks=[check],
    )


def make_valid_report() -> Report:
    return Report(
        normalized=make_valid_normalized_report(),
        language="en",
        report_text="# Accessibility Report\n\nAll required checks passed.",
        pdf_url="https://example.com/reports/job_12345.pdf",
    )


def make_valid_job_result() -> JobResult:
    done_status = JobStatus(
        job_id="job_12345",
        status="done",
        created_at=datetime.now(timezone.utc),
        error=None,
    )
    return JobResult(
        status=done_status,
        report=make_valid_report(),
    )


def test_valid_example_per_model() -> None:
    """Verify that a valid instance of every model can be constructed."""
    req = make_valid_analyze_request()
    assert str(req.url) == "https://example.com/home"

    status = make_valid_job_status()
    assert status.status == "scanning"

    finding = make_valid_finding()
    assert finding.check_id == "alt_text"

    check = make_valid_check_result()
    assert check.wcag_criterion == "1.1.1"

    norm_report = make_valid_normalized_report()
    assert norm_report.schema_version == SCHEMA_VERSION

    report = make_valid_report()
    assert report.language == "en"

    job_result = make_valid_job_result()
    assert job_result.report is not None


def test_invalid_status_fails() -> None:
    """Verify that unsupported status values raise ValidationError."""
    with pytest.raises(ValidationError):
        Finding(
            check_id="alt_text",
            source="axe-core",
            status="invalid-status",  # type: ignore[arg-type]
            evidence="Something",
        )

    with pytest.raises(ValidationError):
        CheckResult(
            check_id="alt_text",
            wcag_criterion="1.1.1",
            level="A",
            scope="required",
            status="unrecognized",  # type: ignore[arg-type]
            confidence=0.9,
            evidence="Something",
        )


def test_confidence_bounds() -> None:
    """Verify confidence must be between 0.0 and 1.0 inclusive."""
    with pytest.raises(ValidationError):
        CheckResult(
            check_id="alt_text",
            wcag_criterion="1.1.1",
            level="A",
            scope="required",
            status="pass",
            confidence=1.5,
        )

    with pytest.raises(ValidationError):
        CheckResult(
            check_id="alt_text",
            wcag_criterion="1.1.1",
            level="A",
            scope="required",
            status="pass",
            confidence=-0.1,
        )

    c0 = CheckResult(
        check_id="alt_text",
        wcag_criterion="1.1.1",
        level="A",
        scope="required",
        status="pass",
        confidence=0.0,
    )
    assert c0.confidence == 0.0

    c1 = CheckResult(
        check_id="alt_text",
        wcag_criterion="1.1.1",
        level="A",
        scope="required",
        status="pass",
        confidence=1.0,
    )
    assert c1.confidence == 1.0


def test_fail_without_evidence_fails() -> None:
    """Verify fail or needs-review status requires non-empty evidence."""
    # Finding
    with pytest.raises(ValidationError, match="Evidence cannot be empty"):
        Finding(check_id="alt_text", source="axe-core", status="fail", evidence="")

    with pytest.raises(ValidationError, match="Evidence cannot be empty"):
        Finding(check_id="alt_text", source="axe-core", status="fail", evidence="   ")

    with pytest.raises(ValidationError, match="Evidence cannot be empty"):
        Finding(check_id="alt_text", source="axe-core", status="needs-review", evidence="")

    # CheckResult
    with pytest.raises(ValidationError, match="Evidence cannot be empty"):
        CheckResult(
            check_id="alt_text",
            wcag_criterion="1.1.1",
            level="A",
            scope="required",
            status="fail",
            confidence=0.9,
            evidence="",
        )

    with pytest.raises(ValidationError, match="Evidence cannot be empty"):
        CheckResult(
            check_id="alt_text",
            wcag_criterion="1.1.1",
            level="A",
            scope="required",
            status="needs-review",
            confidence=0.5,
            evidence="   ",
        )


def test_pass_without_evidence_is_fine() -> None:
    """Verify pass, not-applicable, and not-checked do not require evidence."""
    f_pass = Finding(check_id="alt_text", source="axe-core", status="pass")
    assert f_pass.evidence == ""

    f_na = Finding(check_id="video_captions", source="axe-core", status="not-applicable")
    assert f_na.evidence == ""

    f_nc = Finding(check_id="custom_rule", source="manual", status="not-checked")
    assert f_nc.evidence == ""

    cr_pass = CheckResult(
        check_id="alt_text",
        wcag_criterion="1.1.1",
        level="A",
        scope="required",
        status="pass",
        confidence=0.9,
    )
    assert cr_pass.evidence == ""


def test_wcag_criterion_validation() -> None:
    """Verify wcag_criterion allows '1.4.10' and rejects '1.1'."""
    cr_valid = CheckResult(
        check_id="reflow",
        wcag_criterion="1.4.10",
        level="AA",
        scope="required",
        status="pass",
        confidence=0.8,
    )
    assert cr_valid.wcag_criterion == "1.4.10"

    with pytest.raises(ValidationError):
        CheckResult(
            check_id="reflow",
            wcag_criterion="1.1",
            level="AA",
            scope="required",
            status="pass",
            confidence=0.8,
        )

    with pytest.raises(ValidationError):
        CheckResult(
            check_id="reflow",
            wcag_criterion="5.1.1",
            level="AA",
            scope="required",
            status="pass",
            confidence=0.8,
        )


def test_check_id_validation() -> None:
    """Verify check_id rejects non-snake_case formats like 'AltText'."""
    with pytest.raises(ValidationError):
        Finding(check_id="AltText", source="axe-core", status="pass")

    with pytest.raises(ValidationError):
        CheckResult(
            check_id="AltText",
            wcag_criterion="1.1.1",
            level="A",
            scope="required",
            status="pass",
            confidence=1.0,
        )

    with pytest.raises(ValidationError):
        Finding(check_id="alt-text", source="axe-core", status="pass")


def test_extra_field_rejected() -> None:
    """Verify all models forbid extra fields."""
    with pytest.raises(ValidationError):
        AnalyzeRequest(
            url=HttpUrl("https://example.com"),
            extra_param="unexpected",  # type: ignore[call-arg]
        )

    with pytest.raises(ValidationError):
        Finding(
            check_id="alt_text",
            source="axe-core",
            status="pass",
            unknown_prop="disallowed",  # type: ignore[call-arg]
        )


def test_analyze_request_rejects_non_url() -> None:
    """Verify AnalyzeRequest rejects invalid URLs."""
    with pytest.raises(ValidationError):
        AnalyzeRequest(url="not a url")  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        AnalyzeRequest(url="ftp://invalid-scheme.com")  # type: ignore[arg-type]


def test_summary_counts_only_required_and_has_all_five_keys() -> None:
    """Verify summary() counts required checks only and returns all 5 status keys."""
    checks = [
        # Required checks
        CheckResult(
            check_id="c_pass",
            wcag_criterion="1.1.1",
            level="A",
            scope="required",
            status="pass",
            confidence=1.0,
        ),
        CheckResult(
            check_id="c_fail",
            wcag_criterion="1.2.1",
            level="A",
            scope="required",
            status="fail",
            confidence=0.9,
            evidence="Missing captions.",
        ),
        CheckResult(
            check_id="c_review",
            wcag_criterion="1.3.1",
            level="A",
            scope="required",
            status="needs-review",
            confidence=0.5,
            evidence="Inconsistent heading hierarchy.",
        ),
        # Optional checks (should NOT be counted by summary)
        CheckResult(
            check_id="c_opt_pass",
            wcag_criterion="1.4.6",
            level="AAA",
            scope="optional",
            status="pass",
            confidence=1.0,
        ),
        CheckResult(
            check_id="c_opt_fail",
            wcag_criterion="2.2.3",
            level="AAA",
            scope="optional",
            status="fail",
            confidence=0.8,
            evidence="Timing not adjustable.",
        ),
    ]

    report = NormalizedReport(
        schema_version=SCHEMA_VERSION,
        url="https://example.com",
        scanned_at=datetime.now(timezone.utc),
        pages_scanned=1,
        checks=checks,
    )

    summary = report.summary()
    assert set(summary.keys()) == {
        "pass",
        "fail",
        "needs-review",
        "not-applicable",
        "not-checked",
    }
    assert summary["pass"] == 1
    assert summary["fail"] == 1
    assert summary["needs-review"] == 1
    assert summary["not-applicable"] == 0
    assert summary["not-checked"] == 0


def test_json_round_trip() -> None:
    """Verify serialization to JSON and deserialization returns an equal object."""
    instances = [
        make_valid_analyze_request(),
        make_valid_job_status(),
        make_valid_finding(),
        make_valid_check_result(),
        make_valid_normalized_report(),
        make_valid_report(),
        make_valid_job_result(),
    ]

    for obj in instances:
        json_data = obj.model_dump_json()
        restored = type(obj).model_validate_json(json_data)
        assert restored == obj


def test_naive_datetime_rejected() -> None:
    """Verify timezone-naive datetime is rejected by AwareDatetime fields."""
    naive_dt = datetime(2026, 11, 1, 12, 0, 0)
    aware_dt = datetime.now(timezone.utc)

    # JobStatus.created_at
    with pytest.raises(ValidationError, match="timezone"):
        JobStatus(
            job_id="job_naive",
            status="queued",
            created_at=naive_dt,
        )

    valid_status = JobStatus(
        job_id="job_aware",
        status="queued",
        created_at=aware_dt,
    )
    assert valid_status.created_at.tzinfo is not None

    # NormalizedReport.scanned_at
    with pytest.raises(ValidationError, match="timezone"):
        NormalizedReport(
            schema_version=SCHEMA_VERSION,
            url="https://example.com",
            scanned_at=naive_dt,
            pages_scanned=1,
            checks=[make_valid_check_result()],
        )

    valid_report = NormalizedReport(
        schema_version=SCHEMA_VERSION,
        url="https://example.com",
        scanned_at=aware_dt,
        pages_scanned=1,
        checks=[make_valid_check_result()],
    )
    assert valid_report.scanned_at.tzinfo is not None


def test_normalized_report_duplicate_check_id_rejected() -> None:
    """Verify NormalizedReport rejects checks containing duplicate check_id values."""
    check1 = make_valid_check_result(check_id="alt_text", wcag_criterion="1.1.1")
    check2 = make_valid_check_result(
        check_id="alt_text",
        wcag_criterion="1.2.1",
        evidence="Duplicate check_id test",
        status="fail",
    )

    with pytest.raises(ValidationError, match="Duplicate check_id 'alt_text'"):
        NormalizedReport(
            schema_version=SCHEMA_VERSION,
            url="https://example.com",
            scanned_at=datetime.now(timezone.utc),
            pages_scanned=1,
            checks=[check1, check2],
        )


def test_job_status_failed_error_validation() -> None:
    """Verify JobStatus requires non-empty error when status == 'failed'."""
    now = datetime.now(timezone.utc)

    # Failed without error must raise ValidationError
    with pytest.raises(ValidationError, match="Error must be non-empty"):
        JobStatus(job_id="job_fail", status="failed", created_at=now, error=None)

    with pytest.raises(ValidationError, match="Error must be non-empty"):
        JobStatus(job_id="job_fail", status="failed", created_at=now, error="")

    with pytest.raises(ValidationError, match="Error must be non-empty"):
        JobStatus(job_id="job_fail", status="failed", created_at=now, error="   ")

    # Failed with valid error succeeds
    failed_status = JobStatus(
        job_id="job_fail", status="failed", created_at=now, error="Crawler crashed"
    )
    assert failed_status.error == "Crawler crashed"

    # Other statuses do not require error
    for st in ("queued", "crawling", "scanning", "generating_report", "done"):
        js = JobStatus(
            job_id="job_test",
            status=st,  # type: ignore[arg-type]
            created_at=now,
            error=None,
        )
        assert js.status == st
        assert js.error is None


def test_job_result_report_consistency() -> None:
    """Verify JobResult report field rules based on status.status."""
    now = datetime.now(timezone.utc)
    report = make_valid_report()

    # status == 'done': report must NOT be None
    done_status = JobStatus(job_id="job_done", status="done", created_at=now)
    with pytest.raises(ValidationError, match="Report must not be None when status is 'done'"):
        JobResult(status=done_status, report=None)

    valid_done_result = JobResult(status=done_status, report=report)
    assert valid_done_result.report is not None

    # status != 'done': report MUST be None
    non_done_statuses = ["queued", "crawling", "scanning", "generating_report"]
    for st in non_done_statuses:
        status_obj = JobStatus(
            job_id="job_progress",
            status=st,  # type: ignore[arg-type]
            created_at=now,
        )
        with pytest.raises(ValidationError, match="Report must be None"):
            JobResult(status=status_obj, report=report)

        # None report is valid for non-done
        valid_progress = JobResult(status=status_obj, report=None)
        assert valid_progress.report is None

    # failed status with report must also fail
    failed_status = JobStatus(
        job_id="job_failed", status="failed", created_at=now, error="Network error"
    )
    with pytest.raises(ValidationError, match="Report must be None when status is 'failed'"):
        JobResult(status=failed_status, report=report)

    valid_failed_result = JobResult(status=failed_status, report=None)
    assert valid_failed_result.report is None
