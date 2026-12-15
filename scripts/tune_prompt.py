"""Hand-tuning helper for the Phase 6 prompt. NOT part of the app.

Run from the repo root (so relative imports work):

 python scripts/tune_prompt.py --lang en --size mini --dry-run
 python scripts/tune_prompt.py --lang en --size mini
 python scripts/tune_prompt.py --lang fr --size mini
 python scripts/tune_prompt.py --lang ar --size mini
 python scripts/tune_prompt.py --lang fr --size full --save-sample

Quota savers:
- "mini" = 5 checks instead of 8 (shorter prompt, shorter answer).
- One call = one attempt: llm retries are turned off (use --retries to allow).
- Model fallbacks are turned off, so a failing call cannot hit other models.
- --dry-run builds the prompt and shows its size, with zero calls.
- --lang all is refused for "full" unless you pass --yes.
Reports are written to .cache/tuning/ (git-ignored), never committed.
"""

from __future__ import annotations

import argparse
import copy
import os
import re
import sys
from pathlib import Path

MINI_IDS = {"alt_text", "color_contrast", "keyboard_trap", "page_title", "contrast_enhanced"}
TUNING_DIR = Path(".cache/tuning")
SAMPLES_DIR = Path("docs/report_samples")

# Arabic-Indic and Persian digits -> Western digits.
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "0123456789" * 2)
CRITERION_RE = re.compile(r"(?<![\d.])[1-4]\.\d{1,2}\.\d{1,2}(?![\d.])")


def make_data(size: str) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
    from app.report.report_data import build_data
    from app.schemas import NormalizedReport
    from scripts.sample_report import SAMPLE_DICT, SAMPLE_RULE_NAMES

    d = copy.deepcopy(SAMPLE_DICT)
    if size == "mini":
        d["checks"] = [c for c in d["checks"] if c["check_id"] in MINI_IDS]
        d["pages_scanned"] = 1
    return build_data(NormalizedReport.model_validate(d), SAMPLE_RULE_NAMES)


def check_report(text: str, data: dict, lang: str) -> list[str]:
    """Cheap automatic checks. They do NOT replace reading the report."""
    from app.report.report_data import allowed_criteria

    problems: list[str] = []
    norm = text.translate(_DIGITS)

    if norm.lstrip().startswith("```"):
        problems.append("output is wrapped in a code fence")
    if len(re.findall(r"^#(?!#)\s", norm, re.MULTILINE)) != 1:
        problems.append("expected exactly one '# ' title line")

    h2 = re.findall(r"^##(?!#)\s*(\d)", norm, re.MULTILINE)
    if len(re.findall(r"^##(?!#)", norm, re.MULTILINE)) != 9:
        problems.append("expected exactly nine '## ' headings")
    if [int(n) for n in h2] != list(range(1, 10)):
        problems.append(f"headings are not numbered 1..9 in order (got {h2})")

    found = set(CRITERION_RE.findall(norm))
    invented = found - allowed_criteria(data)
    if invented:
        problems.append(f"criteria not in DATA (invented): {sorted(invented)}")

    must_appear = {
        c["wcag_criterion"]
        for c in data["required_checks"]
        if c["status"] in ("fail", "needs-review")
    }
    missing = must_appear - found
    if missing:
        problems.append(f"fail/needs-review criteria missing from report: {sorted(missing)}")

    if lang == "ar":
        letters = re.findall(r"[A-Za-z\u0600-\u06FF]", text)
        arabic = re.findall(r"[\u0600-\u06FF]", text)
        if letters and len(arabic) / len(letters) < 0.5:
            problems.append("less than half of the letters are Arabic")
    return problems


def run_one(lang: str, size: str, args: argparse.Namespace) -> bool:
    from app import llm
    from app.report.prompts import PROMPT_VERSION, build_system_prompt, build_user_message

    data = make_data(size)
    system = build_system_prompt(lang)
    user = build_user_message(data)
    print(f"\n=== {lang} / {size} / prompt v{PROMPT_VERSION} ===")
    print(
        f"system: {len(system)} chars, user: {len(user)} chars (~{(len(system) + len(user)) // 4} tokens in)"
    )
    if args.dry_run:
        print("dry run: no call made")
        return True

    try:
        text = llm.complete_text(system, user, temperature=args.temperature)
    except llm.LLMError as e:
        print(f"LLM ERROR: {e}")
        return False

    TUNING_DIR.mkdir(parents=True, exist_ok=True)
    out = TUNING_DIR / f"v{PROMPT_VERSION}_{lang}_{size}.md"
    out.write_text(text, encoding="utf-8")
    print(f"saved: {out}\n")
    print(text)

    problems = check_report(text, data, lang)
    print("\n--- automatic checks ---")
    if problems:
        for p in problems:
            print(f"FAIL: {p}")
    else:
        print("OK (now read it yourself: counts, tone, statuses, translation)")

    if args.save_sample and size == "full" and not problems:
        SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
        target = SAMPLES_DIR / f"sample_{lang}.md"
        target.write_text(text, encoding="utf-8")
        print(f"sample saved for native review: {target}")
    return not problems


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "api"))
    try:
        from dotenv import load_dotenv

        load_dotenv(root / ".env")
    except ImportError:
        pass
    from app import llm

    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--lang", choices=["en", "fr", "ar", "all"], required=True)
    ap.add_argument("--size", choices=["mini", "full"], default="mini")
    ap.add_argument("--temperature", type=float, default=0.1)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--retries", action="store_true", help="keep llm.py retries and fallback models"
    )
    ap.add_argument(
        "--save-sample", action="store_true", help="full size only: write docs/report_samples/"
    )
    ap.add_argument("--yes", action="store_true", help="allow --lang all with --size full")
    args = ap.parse_args()

    if args.lang == "all" and args.size == "full" and not args.dry_run and not args.yes:
        print("Refusing: 'all' + 'full' = 3 large calls. Add --yes if you really want it.")
        return 2

    if not args.retries:
        llm.RETRY_DELAYS = ()  # one attempt per call
        os.environ["LLM_FALLBACK_MODELS"] = ""  # main model only

    langs = ["en", "fr", "ar"] if args.lang == "all" else [args.lang]
    results = [run_one(lang, args.size, args) for lang in langs]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
