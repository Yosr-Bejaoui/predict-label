
from app.report.validation import validate_report, validate_rule_numbers


def sample_data():
    return {
        "required_checks": [
            {"wcag_criterion": "1.4.3"},
            {"wcag_criterion": "2.1.1"},
        ],
        "optional_checks": [
            {"wcag_criterion": "1.2.1"},
        ],
    }


def test_existing_criterion_is_valid():
    data = sample_data()

    report = "Le critère 1.4.3 présente un problème."

    assert validate_rule_numbers(report, data) is True


def test_invented_criterion_is_rejected():
    data = sample_data()

    report = "Le critère 9.9.9 présente un problème."

    assert validate_rule_numbers(report, data) is False


def test_optional_criterion_is_valid():
    data = sample_data()

    report = "Le critère 1.2.1 est vérifié."

    assert validate_rule_numbers(report, data) is True


def test_multiple_criteria_with_one_invented():
    data = sample_data()

    report = """
    Le critère 1.4.3 présente un problème.
    Le critère 2.1.1 est valide.
    Le critère 9.9.9 est inventé.
    """

    assert validate_rule_numbers(report, data) is False


def test_report_without_criteria_is_valid():
    data = sample_data()

    report = "Le site présente plusieurs problèmes."

    assert validate_rule_numbers(report, data) is True


def test_validate_report_checks_sections_failures_human_and_unchecked():
    data = {
        "required_checks": [
            {"wcag_criterion": "1.1.1", "status": "fail"},
            {"wcag_criterion": "2.1.2", "status": "needs-review"},
            {"wcag_criterion": "1.3.2", "status": "not-checked"},
        ],
        "optional_checks": [],
    }
    report = "\n".join(
        [f"## {number}. Section" for number in range(1, 10)]
        + ["1.1.1", "2.1.2", "a human must review", "1.3.2 is not checked"]
    )
    assert validate_report(report, data) == []


def test_validate_report_rejects_compliance_claim_in_english_french_and_arabic():
    data = {"required_checks": [], "optional_checks": []}
    for claim in (
        "This site is compliant",
        "Ce site est conforme",
    ):
        report = "\n".join(
            [f"## {number}. Section" for number in range(1, 10)]
            + [claim]
        )
        assert any("compliance claim" in problem for problem in validate_report(report, data))

    from app.report.validation import _positive_compliance_claims

    arabic_sentence = "".join(
        chr(code)
        for code in (
            0x0627, 0x0644, 0x0645, 0x0648, 0x0642, 0x0639, 0x20,
            0x0645, 0x062A, 0x0648, 0x0627, 0x0641, 0x0642, 0x20,
            0x062A, 0x0645, 0x0627, 0x0645,
        )
    )
    assert _positive_compliance_claims(arabic_sentence) == [arabic_sentence]


def test_positive_compliance_sentence_check_accepts_negated_and_conditional():
    data = {"required_checks": [], "optional_checks": []}
    accepted = (
        "لا يمكن اعتبار الموقع ممتثلاً بشكل كامل بناءً على هذا الفحص وحده",
        "This scan cannot confirm that the site is compliant",
        "Le site présente des non-conformités avérées",
        "Il faut confirmer leur conformité réelle",
    )
    for sentence in accepted:
        report = "\n".join(
            [f"## {number}. Section" for number in range(1, 10)]
            + [sentence]
        )
        assert not any(
            "compliance claim" in problem
            for problem in validate_report(report, data)
        )


def test_positive_compliance_sentence_check_rejects_positive_claims():
    data = {"required_checks": [], "optional_checks": []}
    for sentence in (
        "The site is fully accessible",
        "Le site est conforme au WCAG",
    ):
        report = "\n".join(
            [f"## {number}. Section" for number in range(1, 10)]
            + [sentence]
        )
        assert any(
            "compliance claim" in problem
            for problem in validate_report(report, data)
        )

    from app.report.validation import _positive_compliance_claims

    arabic_sentence = "".join(
        chr(code)
        for code in (
            0x0627, 0x0644, 0x0645, 0x0648, 0x0642, 0x0639, 0x20,
            0x0645, 0x0645, 0x062A, 0x062B, 0x0644, 0x20,
            0x0644, 0x0645, 0x0639, 0x0627, 0x064A, 0x064A, 0x0631,
            0x20, 0x0627, 0x0644, 0x0648, 0x0635, 0x0648, 0x0644,
        )
    )
    assert _positive_compliance_claims(arabic_sentence) == [arabic_sentence]


def test_validate_report_rejects_missing_fail_and_needs_review():
    data = {
        "required_checks": [
            {"wcag_criterion": "1.1.1", "status": "fail"},
            {"wcag_criterion": "2.1.2", "status": "needs-review"},
        ],
        "optional_checks": [],
    }
    report = "\n".join([f"## {number}. Section" for number in range(1, 10)])
    problems = validate_report(report, data)
    assert any("fail/needs-review" in problem for problem in problems)
