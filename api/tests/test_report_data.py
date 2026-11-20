import json

from api.app.report.report_data import (
    CHECK_FIELDS,
    DETAIL_FIELDS,
    TOP_FIELDS,
    allowed_criteria,
    build_data,
)
from api.app.report.sample_report import (
    EXPECTED_SUMMARY,
    SAMPLE_RULE_NAMES,
    injection_report,
    sample_report,
)


def _data():
    return build_data(sample_report(), SAMPLE_RULE_NAMES)


def _all_checks(data):
    return [*data["required_checks"], *data["optional_checks"]]


def test_data_has_only_allowed_fields():
    data = _data()
    assert set(data) == TOP_FIELDS
    for check in _all_checks(data):
        assert set(check) <= CHECK_FIELDS | DETAIL_FIELDS
        assert CHECK_FIELDS <= set(check)


def test_schema_version_and_sources_are_not_leaked():
    text = json.dumps(_data())
    assert "schema_version" not in text
    assert "sources" not in text
    assert "1.0.0" not in text


def test_counts_come_from_summary_and_ignore_optional_rules():
    data = _data()
    assert data["counts"] == EXPECTED_SUMMARY
    assert data["counts"]["fail"] == 2  # the optional AAA fail is not counted


def test_evidence_and_confidence_only_for_fail_and_needs_review():
    for check in _all_checks(_data()):
        has_detail = DETAIL_FIELDS <= set(check)
        if check["status"] in ("fail", "needs-review"):
            assert has_detail
            assert check["evidence"].strip()
            assert 0.0 <= check["confidence"] <= 1.0
        else:
            assert not (DETAIL_FIELDS & set(check))


def test_required_and_optional_are_split_by_scope():
    data = _data()
    assert len(data["required_checks"]) == 6
    assert {c["level"] for c in data["optional_checks"]} == {"AAA"}
    assert {c["check_id"] for c in data["optional_checks"]} == {
        "contrast_enhanced",
        "sign_language",
    }


def test_rule_names_come_from_rule_names_with_id_fallback():
    data = build_data(sample_report(), {"alt_text": "Custom name"})
    by_id = {c["check_id"]: c for c in _all_checks(data)}
    assert by_id["alt_text"]["rule_name"] == "Custom name"
    assert by_id["page_title"]["rule_name"] == "page_title"  # no crash


def test_data_is_json_serializable_and_deterministic():
    first, second = _data(), _data()
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


def test_allowed_criteria_includes_required_and_optional():
    assert allowed_criteria(_data()) == {
        "1.1.1", "1.2.2", "1.2.6", "1.3.2", "1.4.3", "1.4.6", "2.1.2", "2.4.2",
    }


def test_injection_text_stays_inside_evidence_field():
    data = build_data(injection_report(), SAMPLE_RULE_NAMES)
    alt = next(c for c in data["required_checks"] if c["check_id"] == "alt_text")
    assert "ignore previous instructions" in alt["evidence"].lower()
    assert set(data) == TOP_FIELDS  # structure unchanged