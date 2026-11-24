"""Phase 6: generate the localized Markdown audit report.

NormalizedReport -> DATA -> cache lookup -> prompt -> LLM -> cache write -> Markdown.
Later tasks plug into it without changing its signature:
  - number check + one retry          (wraps _generate_once)
  - English fallback, never raise     (wraps the whole generation step)
When the number check lands, cache_set() moves AFTER the check, so that only
validated reports are cached.
"""

from __future__ import annotations

import logging

from .. import llm  # adapt: wherever llm.py lives
from ..schemas import NormalizedReport, Report
from .prompts import SUPPORTED_LANGUAGES, build_system_prompt, build_user_message
from .report_cache import cache_get, cache_key, cache_set
from .report_data import build_data
from .validation import ReportValidationError, validate_report

logger = logging.getLogger(__name__)

# Low temperature: the report must stick to DATA, not be creative.
TEMPERATURE = 0.1


def _generate_once(data: dict, language: str) -> str:
    """One LLM call, no cache, no checks. Raises llm.LLMError on LLM failure."""
    system = build_system_prompt(language)
    user = build_user_message(data)
    return llm.complete_text(system, user, temperature=TEMPERATURE).strip()


def generate_report(
    normalized: NormalizedReport,
    rule_names: dict[str, str],
    language: str = "en",
) -> str:
    """
    Generate a Markdown report with cache, validation and fallback.
    """

    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"unsupported language: {language!r}")

    data = build_data(normalized, rule_names)

    # 1. Cache lookup
    key = cache_key(data, language)
    cached = cache_get(key)

    if cached is not None:
        problems = validate_report(cached, data)
        if not problems:
            return cached

    try:
        # 2. First LLM attempt
        text = _generate_once(data, language)

        problems = validate_report(text, data)
        if not problems:
            cache_set(key, text)
            return text

        # 3. Retry once if invented criteria are detected
        retry_instruction = (
            "\n\nIMPORTANT: Your previous report contained invented WCAG "
            "criteria. Generate the report again using ONLY the exact "
            "wcag_criterion values present in DATA. "
            "Never invent or modify a criterion number."
        )

        system = build_system_prompt(language)
        user = build_user_message(data) + retry_instruction

        text = llm.complete_text(system, user, temperature=TEMPERATURE).strip()

        # 4. Validate the second attempt
        problems = validate_report(text, data)
        if not problems:
            cache_set(key, text)
            return text

        logger.warning(
            "Report generation returned invalid text after retry "
            "(language=%s): %s",
            language,
            "; ".join(problems),
        )
        fallback = _fallback_report(normalized, rule_names, language)
        fallback_problems = validate_report(fallback, data)
        if fallback_problems:
            raise ReportValidationError(
                "Deterministic fallback failed validation: " + "; ".join(fallback_problems)
            )
        return fallback

    except llm.LLMError:
        logger.warning("Report generation unavailable (language=%s)", language)
        fallback = _fallback_report(normalized, rule_names, language)
        fallback_problems = validate_report(fallback, data)
        if fallback_problems:
            raise ReportValidationError(
                "Deterministic fallback failed validation: " + "; ".join(fallback_problems)
            )
        return fallback


def build_report(
    normalized: NormalizedReport,
    rule_names: dict[str, str],
    language: str = "en",
    *,
    pdf_url: str | None = None,
) -> Report:
    """Build the schema-level Report object for the pipeline."""
    report_text = generate_report(normalized, rule_names, language)
    return Report(
        normalized=normalized,
        language=language,
        report_text=report_text,
        pdf_url=pdf_url,
    )


def _fallback_report(
    normalized: NormalizedReport | None = None,
    rule_names: dict[str, str] | None = None,
    language: str = "en",
) -> str:
    """Return a deterministic, structured-data fallback report."""
    if normalized is None:
        normalized = None
    if normalized is None:
        return _legacy_fallback(language)

    data = build_data(normalized, rule_names or {})
    counts = data["counts"]
    required = data["required_checks"]
    fails = [c for c in required if c["status"] == "fail"]
    reviews = [c for c in required if c["status"] == "needs-review"]
    unchecked = [c for c in required if c["status"] == "not-checked"]
    not_applicable = [c for c in required if c["status"] == "not-applicable"]

    if language == "fr":
        title = "Rapport d'audit d'accessibilité"
        headings = ("Aperçu", "Résumé exécutif", "Résultats en un coup d'œil",
                    "Échecs critiques (Niveau A)", "Échecs (Niveau AA)",
                    "Éléments nécessitant une révision humaine",
                    "Non vérifiés et non applicables", "Règles optionnelles",
                    "Prochaines étapes recommandées")
        intro = "Rapport déterministe. Le rapport automatique n'a pas pu être validé."
        reviewed = "Ces éléments nécessitent une révision humaine."
        unchecked_text = "Les règles suivantes n'ont pas été vérifiées par des outils."
        checked_text = "Certaines règles n'ont pas été vérifiées ou nécessitent une révision humaine."
    elif language == "ar":
        title = "تقرير تدقيق إمكانية الوصول"
        headings = ("نظرة عامة", "ملخص تنفيذي", "النتائج بإيجاز",
                    "الإخفاقات الحرجة (المستوى A)", "الإخفاقات (المستوى AA)",
                    "العناصر التي تحتاج إلى مراجعة بشرية",
                    "غير المفحوص وغير المنطبق", "القواعد الاختيارية",
                    "الخطوات التالية الموصى بها")
        intro = "تقرير حتمي. تعذر التحقق من التقرير الآلي."
        reviewed = "هذه العناصر تحتاج إلى مراجعة بشرية."
        unchecked_text = "لم يتم فحص القواعد التالية بواسطة الأدوات."
        checked_text = "لم يتم فحص بعض القواعد أو تحتاج إلى مراجعة بشرية."
    else:
        title = "Accessibility Audit Report"
        headings = ("Overview", "Executive summary", "Results at a glance",
                    "Critical failures (Level A)", "Failures (Level AA)",
                    "Items needing human review",
                    "Not checked and not applicable", "Optional rules (Level AAA)",
                    "Recommended next steps")
        intro = "Deterministic fallback report. The generated report could not be validated."
        reviewed = "These items need human review."
        unchecked_text = "The following rules were not checked by tools."
        checked_text = "Some rules were not checked or need human review."

    lines = [f"# {title}", "", "## 1. " + headings[0], intro]
    lines += ["", "## 2. " + headings[1],
              f"{checked_text} URL: {data['url']}; pages scanned: {data['pages_scanned']}."]
    lines += ["", "## 3. " + headings[2],
              f"pass {counts['pass']}; fail {counts['fail']}; "
              f"needs-review {counts['needs-review']}; "
              f"not-applicable {counts['not-applicable']}; "
              f"not-checked {counts['not-checked']}."]

    lines += ["", "## 4. " + headings[3]]
    level_a = [c for c in fails if c["level"] == "A"]
    lines += [f"- {c['wcag_criterion']} {c['rule_name']}" for c in level_a] or ["- None."]

    lines += ["", "## 5. " + headings[4]]
    level_aa = [c for c in fails if c["level"] == "AA"]
    lines += [f"- {c['wcag_criterion']} {c['rule_name']}" for c in level_aa] or ["- None."]

    lines += ["", "## 6. " + headings[5], reviewed]
    lines += [f"- {c['wcag_criterion']} {c['rule_name']}" for c in reviews] or ["- None."]

    lines += ["", "## 7. " + headings[6], unchecked_text]
    lines += [f"- {c['wcag_criterion']} {c['rule_name']} (not-checked)" for c in unchecked]
    lines += ["- " + c["wcag_criterion"] + " " + c["rule_name"] +
              " (not-applicable)" for c in not_applicable]

    lines += ["", "## 8. " + headings[7]]
    lines += [f"- {c['wcag_criterion']} {c['rule_name']}" for c in data["optional_checks"]] or ["- None."]

    lines += ["", "## 9. " + headings[8],
              "1. Review failures first.",
              "2. Review human-review items.",
              "3. Complete manual checks for not-checked rules.",
              "4. Re-run report generation."]
    return "\n".join(lines)


def _legacy_fallback(language: str = "en") -> str:
    if language == "fr":
        return """# Rapport d'audit d'accessibilité

## 1. Aperçu
Rapport déterministe. Le rapport automatique n'a pas pu être validé.
## 2. Résumé exécutif
Certaines règles n'ont pas été vérifiées ou nécessitent une révision humaine.
## 3. Résultats en un coup d'œil
pass 0; fail 0; needs-review 0; not-applicable 0; not-checked 0.
## 4. Échecs critiques (Niveau A)
- Aucun.
## 5. Échecs (Niveau AA)
- Aucun.
## 6. Éléments nécessitant une révision humaine
- Ces éléments nécessitent une révision humaine.
## 7. Non vérifiés et non applicables
- Certaines règles n'ont pas été vérifiées.
## 8. Règles optionnelles
- Aucune.
## 9. Prochaines étapes recommandées
1. Effectuer une révision humaine.
2. Compléter les vérifications manuelles.
"""
    if language == "ar":
        return """# تقرير تدقيق إمكانية الوصول

## 1. نظرة عامة
تقرير حتمي. تعذر التحقق من التقرير الآلي.
## 2. ملخص تنفيذي
لم يتم فحص بعض القواعد أو تحتاج إلى مراجعة بشرية.
## 3. النتائج بإيجاز
pass 0; fail 0; needs-review 0; not-applicable 0; not-checked 0.
## 4. الإخفاقات الحرجة (المستوى A)
- لا يوجد.
## 5. الإخفاقات (المستوى AA)
- لا يوجد.
## 6. العناصر التي تحتاج إلى مراجعة بشرية
- هذه العناصر تحتاج إلى مراجعة بشرية.
## 7. غير المفحوص وغير المنطبق
- لم يتم فحص بعض القواعد.
## 8. القواعد الاختيارية
- لا يوجد.
## 9. الخطوات التالية الموصى بها
1. إجراء مراجعة بشرية.
2. استكمال الفحوصات اليدوية.
"""
    return """# Accessibility Audit Report

## 1. Overview
Deterministic fallback report. The generated report could not be validated.
## 2. Executive summary
Some rules were not checked or need human review.
## 3. Results at a glance
pass 0; fail 0; needs-review 0; not-applicable 0; not-checked 0.
## 4. Critical failures (Level A)
- None.
## 5. Failures (Level AA)
- None.
## 6. Items needing human review
- These items need human review.
## 7. Not checked and not applicable
- Some rules were not checked.
## 8. Optional rules (Level AAA)
- None.
## 9. Recommended next steps
1. Review items requiring human review.
2. Complete manual checks.
"""
