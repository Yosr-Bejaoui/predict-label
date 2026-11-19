import pytest

from app.normalize.voting import vote
from app.schemas import Finding


def finding(source: str, status: str, evidence: str = "details") -> Finding:
    return Finding(
        check_id="alt_text",
        source=source,
        status=status,  # type: ignore[arg-type]
        evidence=evidence,
    )


@pytest.mark.parametrize(
    ("findings", "coverage", "status", "confidence"),
    [
        ([], "deterministic", "not-checked", 0.00),
        ([finding("axe-core", "not-applicable")], "deterministic", "not-applicable", 0.90),
        (
            [finding("axe-core", "fail", "axe"), finding("wave", "fail", "wave")],
            "deterministic",
            "fail",
            0.90,
        ),
        (
            [finding("axe-core", "fail", "axe"), finding("lighthouse", "fail", "lh")],
            "deterministic",
            "fail",
            0.70,
        ),
        (
            [finding("axe-core", "fail", "axe"), finding("keyboard_test", "pass")],
            "deterministic",
            "needs-review",
            0.50,
        ),
        (
            [finding("axe-core", "needs-review", "uncertain")],
            "deterministic",
            "needs-review",
            0.50,
        ),
        ([finding("axe-core", "pass")], "manual-only", "needs-review", 0.40),
        ([finding("axe-core", "pass")], "agent", "needs-review", 0.40),
        (
            [finding("axe-core", "pass"), finding("keyboard_test", "pass")],
            "agent",
            "pass",
            0.90,
        ),
        ([finding("axe-core", "pass")], "deterministic", "pass", 0.80),
        (
            [finding("axe-core", "pass"), finding("axe-core", "fail", "page 2")],
            "deterministic",
            "fail",
            0.70,
        ),
        (
            [finding("axe-core", "pass"), finding("wave", "not-applicable")],
            "deterministic",
            "pass",
            0.80,
        ),
        (
            [finding("axe-core", "not-checked"), finding("wave", "fail", "wave")],
            "deterministic",
            "fail",
            0.70,
        ),
    ],
)
def test_golden_cases(findings, coverage, status, confidence):
    result = vote("alt_text", findings, coverage)
    assert result.status == status
    assert result.confidence == confidence


def test_disagreement_evidence_and_sources():
    result = vote(
        "alt_text",
        [finding("axe-core", "fail", "missing alt"), finding("keyboard_test", "pass")],
        "deterministic",
    )
    assert "disagree" in result.evidence
    assert result.sources == ["axe-core", "keyboard_test"]


def test_evidence_is_trimmed_per_source_and_in_total():
    result = vote(
        "alt_text",
        [
            finding("axe-core", "fail", "x" * 300),
            finding("wave", "fail", "y" * 300),
        ],
        "deterministic",
    )
    assert len(result.evidence) <= 600
    assert "..." in result.evidence


@pytest.mark.parametrize(
    ("status", "source"),
    [
        ("fail", "axe-core"),
        ("needs-review", "axe-core"),
    ],
)
def test_empty_fail_or_review_evidence_uses_fallback(status, source):
    empty = Finding.model_construct(
        check_id="alt_text",
        source=source,
        status=status,
        evidence="",
    )
    result = vote("alt_text", [empty], "deterministic")
    assert result.status == status
    assert result.evidence == "No details provided by axe-core."
