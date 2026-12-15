import csv
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = REPO_ROOT / "data" / "checklist.csv"
JSON_PATH = REPO_ROOT / "frontend" / "src" / "data" / "rules.json"


def generate_rules() -> list[dict[str, str]]:
    with CSV_PATH.open("r", encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))

    rules = [
        {
            "check_id": row["common_check_id"],
            "wcag_id": row["wcag_id"],
            "name": row["wcag_name"],
            "level": row["level"],
            "principle": row["principle"],
        }
        for row in rows
    ]

    JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    JSON_PATH.write_text(
        json.dumps(rules, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return rules


if __name__ == "__main__":
    rules = generate_rules()
    print(f"Wrote {len(rules)} rules to {JSON_PATH}")