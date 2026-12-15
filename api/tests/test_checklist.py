import csv
import json
import re
from pathlib import Path


def get_checklist_rows() -> list[dict[str, str]]:
    """Read data/checklist.csv relative to the repo root with newline=''."""
    # Ensure relative path from repo root works whether pytest runs from repo root or api/
    repo_root = Path(__file__).resolve().parent.parent.parent
    csv_path = repo_root / "data" / "checklist.csv"
    with open(csv_path, encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def test_generated_rules_contain_all_78_check_ids() -> None:
    """Verify generated rule metadata contains every checklist check ID."""
    repo_root = Path(__file__).resolve().parent.parent.parent
    rules_path = repo_root / "frontend" / "src" / "data" / "rules.json"
    rules = json.loads(rules_path.read_text(encoding="utf-8"))
    checklist_ids = {
        row["common_check_id"]
        for row in get_checklist_rows()
    }
    generated_ids = {rule["check_id"] for rule in rules}

    assert len(generated_ids) == 78
    assert generated_ids == checklist_ids


def test_checklist_row_count() -> None:
    """Verify data/checklist.csv contains exactly 78 rows."""
    rows = get_checklist_rows()
    assert len(rows) == 78


def test_checklist_levels_distribution() -> None:
    """Verify distribution of levels: 30 A, 20 AA, 28 AAA."""
    rows = get_checklist_rows()
    a_count = sum(1 for r in rows if r["level"] == "A")
    aa_count = sum(1 for r in rows if r["level"] == "AA")
    aaa_count = sum(1 for r in rows if r["level"] == "AAA")

    assert a_count == 30
    assert aa_count == 20
    assert aaa_count == 28


def test_checklist_wcag_id_unique_and_pattern() -> None:
    """Verify wcag_id values are unique and match ^[1-4]\\.\\d{1,2}\\.\\d{1,2}$."""
    rows = get_checklist_rows()
    wcag_ids = [r["wcag_id"] for r in rows]

    assert len(set(wcag_ids)) == len(wcag_ids), "wcag_id values must be unique"

    wcag_pattern = re.compile(r"^[1-4]\.\d{1,2}\.\d{1,2}$")
    for wid in wcag_ids:
        assert wcag_pattern.match(wid), f"wcag_id '{wid}' does not match pattern"


def test_checklist_common_check_id_unique_and_snake_case() -> None:
    """Verify common_check_id values are unique and snake_case."""
    rows = get_checklist_rows()
    common_ids = [r["common_check_id"] for r in rows]

    assert len(set(common_ids)) == len(common_ids), "common_check_id values must be unique"

    snake_pattern = re.compile(r"^[a-z0-9]+(_[a-z0-9]+)*$")
    for cid in common_ids:
        assert snake_pattern.match(cid), f"common_check_id '{cid}' is not valid snake_case"


def test_checklist_coverage_guess_values() -> None:
    """Verify coverage_guess is one of: deterministic, agent, manual-only."""
    rows = get_checklist_rows()
    allowed_coverage = {"deterministic", "agent", "manual-only"}
    for r in rows:
        assert r["coverage_guess"] in allowed_coverage, (
            f"Row {r['wcag_id']} has unexpected coverage_guess '{r['coverage_guess']}'"
        )


def test_checklist_scope_matches_level() -> None:
    """Verify scope == 'required' exactly when level is A or AA."""
    rows = get_checklist_rows()
    for r in rows:
        is_required = r["scope"] == "required"
        is_a_or_aa = r["level"] in ("A", "AA")
        assert is_required == is_a_or_aa, (
            f"Row {r['wcag_id']}: scope '{r['scope']}' inconsistent with level '{r['level']}'"
        )


def test_checklist_principle_matches_wcag_first_digit() -> None:
    """Verify principle matches the first digit of wcag_id."""
    principle_map = {
        "1": "Perceivable",
        "2": "Operable",
        "3": "Understandable",
        "4": "Robust",
    }
    rows = get_checklist_rows()
    for r in rows:
        first_digit = r["wcag_id"][0]
        expected_principle = principle_map[first_digit]
        assert r["principle"] == expected_principle, (
            f"Row {r['wcag_id']}: principle '{r['principle']}' expected '{expected_principle}'"
        )

