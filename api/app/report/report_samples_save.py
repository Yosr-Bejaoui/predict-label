"""Generate and save the three sample reports (EN, FR, AR) in docs/report_samples.

Retries when the LLM is overloaded (HTTP 503) and never saves the fallback
report as a sample.
"""

from __future__ import annotations

import time
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[3]
load_dotenv(ROOT_DIR / ".env")

from api.app.report.generate import _fallback_report, generate_report  # noqa: E402
from api.app.report.sample_report import SAMPLE_RULE_NAMES, sample_report  # noqa: E402

OUTPUT_DIR = ROOT_DIR / "docs" / "report_samples"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LANGUAGES = {
    "en": "report_en.md",
    "fr": "report_fr.md",
    "ar": "report_ar.md",
}

MAX_ATTEMPTS = 5
BASE_WAIT_SECONDS = 15


def generate_with_retry(language: str) -> str:
    """Call generate_report until it returns something other than the fallback."""
    fallback = _fallback_report()

    for attempt in range(1, MAX_ATTEMPTS + 1):
        report = generate_report(
            sample_report(),
            SAMPLE_RULE_NAMES,
            language=language,
        )

        if report != fallback:
            return report

        if attempt < MAX_ATTEMPTS:
            wait = BASE_WAIT_SECONDS * attempt
            print(
                f"  Fallback received (attempt {attempt}/{MAX_ATTEMPTS}), "
                f"waiting {wait}s..."
            )
            time.sleep(wait)

    raise RuntimeError(
        f"Still the fallback after {MAX_ATTEMPTS} attempts for language "
        f"{language!r}. Cannot save it as a sample."
    )


def main() -> None:
    for language, filename in LANGUAGES.items():
        print(f"Generating report: {language.upper()}")
        report = generate_with_retry(language)

        output_path = OUTPUT_DIR / filename
        output_path.write_text(report, encoding="utf-8")
        print(f"Saved: {output_path}")


if __name__ == "__main__":
    main()