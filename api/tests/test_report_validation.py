
from api.app.report.validation import validate_rule_numbers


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
