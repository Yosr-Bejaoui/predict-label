"""Generate a localized Markdown audit report.

NormalizedReport -> DATA -> validated cache lookup -> prompt -> LLM -> validation
-> cache write or deterministic fallback.
"""

from __future__ import annotations

import logging
from datetime import timezone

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


_FALLBACK_COPY = {
    "en": {
        "title": "Accessibility Audit Report",
        "sections": (
            "Overview", "Executive summary", "Required results at a glance",
            "Level A failures", "Level AA failures", "Items needing human review",
            "Not checked and not applicable", "Optional rules (Level AAA)",
            "Recommended next steps",
        ),
        "intro": (
            "This report summarizes findings from automated checks. It is not "
            "a full manual audit or certification."
        ),
        "executive": (
            "The scan covered {pages} pages and found {failures} required "
            "failures, {reviews} required checks needing human review, and "
            "{unchecked} required checks with no automated evidence. "
            "Address the Level A findings first, then verify uncertain and "
            "untested items. These results do not establish overall WCAG conformance."
        ),
        "counts_note": (
            "Counts below cover required WCAG Level A and AA rules only; "
            "optional Level AAA rules are reported separately."
        ),
        "status_names": {
            "pass": "Passed",
            "fail": "Failed",
            "needs-review": "Needs human review",
            "not-applicable": "Not applicable",
            "not-checked": "Not checked",
        },
        "no_failures": "No failures were reported by the automated tools in this group.",
        "why": "Why this matters",
        "observation": "What the scan found",
        "failure_observation": (
            "The automated tools reported a problem for this criterion. "
            "See the detailed results above for affected pages and elements."
        ),
        "review_observation": (
            "The tools could not reach a reliable verdict. See the detailed "
            "results above and verify this criterion manually."
        ),
        "action": "Recommended correction",
        "confidence": "Evidence confidence",
        "detail_reference": (
            "Expand this criterion in the detailed results above for exact URLs, "
            "selectors, and tool evidence."
        ),
        "confidence_note": (
            "This is a scanner evidence-strength score, not a probability "
            "that the site conforms."
        ),
        "review_note": (
            "The tools could not reach a reliable verdict. A person should "
            "review these items; they are neither confirmed failures nor passes."
        ),
        "unchecked_note": (
            "{count} required rules have no automated evidence. Not checked is "
            "not a pass; manually verify the applicable rules. The detailed "
            "results above contain the full criterion list."
        ),
        "na_note": (
            "{count} required rules were marked not applicable. Confirm that "
            "the scan did not miss content that would trigger them."
        ),
        "optional_note": (
            "Level AAA checks are optional and excluded from required-rule counts. "
            "See the detailed results above for individual criteria."
        ),
        "optional_summary": "Optional-rule summary",
        "next_a": "Resolve the Level A findings detailed above (count: {count}).",
        "next_aa": "Then resolve the Level AA findings (count: {count}).",
        "next_review": "Have a person review the uncertain findings listed above (count: {count}).",
        "next_unchecked": "Manually assess the required rules listed above (count: {count}).",
        "next_rerun": "Re-run the scan after changes and verify the affected pages with keyboard and assistive technology.",
        "none": "None.",
        "no_evidence": "No evidence was recorded.",
        "level": "Level",
        "status": "Status",
    },
    "fr": {
        "title": "Rapport d'audit d'accessibilité",
        "sections": (
            "Aperçu", "Résumé exécutif", "Résultats des règles obligatoires",
            "Échecs de niveau A", "Échecs de niveau AA", "Éléments nécessitant une révision humaine",
            "Non vérifiés et non applicables", "Règles optionnelles (niveau AAA)",
            "Prochaines étapes recommandées",
        ),
        "intro": (
            "Ce rapport synthétise les résultats des contrôles automatisés. "
            "Il ne remplace pas un audit manuel complet et ne constitue pas "
            "une certification."
        ),
        "executive": (
            "L'analyse a couvert {pages} pages et a relevé {failures} échecs "
            "parmi les règles obligatoires, {reviews} contrôles nécessitant une "
            "révision humaine et {unchecked} règles sans preuve automatisée. "
            "Traitez d'abord les échecs de niveau A, puis vérifiez les éléments "
            "incertains et non testés. Ces résultats ne prouvent pas la conformité WCAG."
        ),
        "counts_note": (
            "Les nombres ci-dessous concernent uniquement les règles obligatoires "
            "WCAG de niveaux A et AA; les règles AAA optionnelles sont séparées."
        ),
        "status_names": {
            "pass": "Réussi",
            "fail": "Échec",
            "needs-review": "Révision humaine requise",
            "not-applicable": "Non applicable",
            "not-checked": "Non vérifié",
        },
        "no_failures": "Aucun échec n'a été signalé par les outils dans ce groupe.",
        "why": "Pourquoi c'est important",
        "observation": "Constat de l'analyse",
        "failure_observation": (
            "Les outils ont signalé un problème pour ce critère. Consultez "
            "les résultats détaillés ci-dessus pour les pages et éléments concernés."
        ),
        "review_observation": (
            "Les outils n'ont pas permis de conclure. Consultez les résultats "
            "détaillés ci-dessus et vérifiez ce critère manuellement."
        ),
        "action": "Correction recommandée",
        "confidence": "Fiabilité des preuves",
        "detail_reference": (
            "Développez ce critère dans les résultats détaillés ci-dessus pour "
            "consulter les URL, sélecteurs et preuves complètes."
        ),
        "confidence_note": (
            "Il s'agit d'un score de solidité des preuves automatisées, "
            "pas d'une probabilité de conformité."
        ),
        "review_note": (
            "Les outils n'ont pas permis de conclure. Une personne doit "
            "examiner ces éléments; ils ne sont ni des échecs confirmés ni des réussites."
        ),
        "unchecked_note": (
            "{count} règles obligatoires n'ont aucune preuve automatisée. "
            "Non vérifié ne signifie pas réussi; vérifiez manuellement les règles "
            "applicables. La liste complète figure dans les résultats détaillés ci-dessus."
        ),
        "na_note": (
            "{count} règles obligatoires ont été marquées non applicables. "
            "Vérifiez que l'analyse n'a pas manqué de contenu pertinent."
        ),
        "optional_note": (
            "Les contrôles AAA sont optionnels et exclus des résultats obligatoires. "
            "Consultez les résultats détaillés ci-dessus pour chaque critère."
        ),
        "optional_summary": "Résumé des règles optionnelles",
        "next_a": "Corrigez les échecs de niveau A détaillés ci-dessus (nombre : {count}).",
        "next_aa": "Corrigez ensuite les échecs de niveau AA (nombre : {count}).",
        "next_review": "Demandez à une personne de vérifier les éléments incertains (nombre : {count}).",
        "next_unchecked": "Évaluez manuellement les règles obligatoires sans preuve (nombre : {count}).",
        "next_rerun": "Relancez l'analyse après les corrections et vérifiez les pages au clavier et avec une technologie d'assistance.",
        "none": "Aucun.",
        "no_evidence": "Aucune preuve n'a été enregistrée.",
        "level": "Niveau",
        "status": "État",
    },
    "ar": {
        "title": "تقرير تدقيق إمكانية الوصول",
        "sections": (
            "نظرة عامة", "الملخص التنفيذي", "نتائج القواعد المطلوبة",
            "إخفاقات المستوى A", "إخفاقات المستوى AA", "عناصر تحتاج إلى مراجعة بشرية",
            "غير المفحوص وغير المنطبق", "القواعد الاختيارية (المستوى AAA)",
            "الخطوات التالية الموصى بها",
        ),
        "intro": (
            "يلخص هذا التقرير نتائج فحوصات آلية. ولا يغني عن تدقيق يدوي كامل "
            "أو يُعد شهادة امتثال."
        ),
        "executive": (
            "شمل الفحص {pages} صفحات، ورصد {failures} إخفاقات في القواعد المطلوبة، "
            "و{reviews} فحوصات تحتاج إلى مراجعة بشرية، و{unchecked} قواعد دون أدلة آلية. "
            "ابدأ بإصلاح إخفاقات المستوى A، ثم راجع النتائج غير المؤكدة وغير المفحوصة. "
            "هذه النتائج لا تثبت التوافق مع WCAG."
        ),
        "counts_note": (
            "الأعداد أدناه تشمل قواعد WCAG المطلوبة من المستويين A وAA فقط؛ "
            "وتُعرض قواعد AAA الاختيارية بشكل منفصل."
        ),
        "status_names": {
            "pass": "اجتاز",
            "fail": "إخفاق",
            "needs-review": "تحتاج إلى مراجعة بشرية",
            "not-applicable": "لا ينطبق",
            "not-checked": "لم يتم فحصه",
        },
        "no_failures": "لم ترصد أدوات الفحص إخفاقات في هذه المجموعة.",
        "why": "أهمية المعيار",
        "observation": "نتيجة الفحص",
        "failure_observation": (
            "أشارت الأدوات إلى مشكلة في هذا المعيار. راجع النتائج التفصيلية "
            "أعلاه لمعرفة الصفحات والعناصر المتأثرة."
        ),
        "review_observation": (
            "لم تتمكن الأدوات من الوصول إلى نتيجة موثوقة. راجع النتائج التفصيلية "
            "أعلاه وتحقق من هذا المعيار يدوياً."
        ),
        "action": "الإجراء التصحيحي الموصى به",
        "confidence": "قوة الأدلة",
        "detail_reference": (
            "وسّع هذا المعيار في النتائج التفصيلية أعلاه للاطلاع على الروابط "
            "والمحددات وأدلة الأدوات كاملة."
        ),
        "confidence_note": (
            "هذه درجة لقوة الأدلة الآلية وليست احتمالاً للتوافق."
        ),
        "review_note": (
            "لم تتمكن الأدوات من الوصول إلى نتيجة موثوقة. يجب أن يراجع شخص هذه العناصر؛ "
            "فهي ليست إخفاقات مؤكدة ولا حالات اجتياز."
        ),
        "unchecked_note": (
            "لا تتوفر أدلة آلية على {count} من القواعد المطلوبة. عدم الفحص "
            "لا يعني الاجتياز؛ تحقق يدوياً من القواعد المنطبقة. القائمة الكاملة "
            "موجودة في النتائج التفصيلية أعلاه."
        ),
        "na_note": (
            "صُنّفت {count} من القواعد المطلوبة على أنها لا تنطبق. تحقق من أن "
            "الفحص لم يغفل محتوى ذا صلة."
        ),
        "optional_note": (
            "فحوصات المستوى AAA اختيارية ولا تدخل في النتائج المطلوبة. "
            "راجع النتائج التفصيلية أعلاه لكل معيار."
        ),
        "optional_summary": "ملخص القواعد الاختيارية",
        "next_a": "أصلح إخفاقات المستوى A المفصلة أعلاه (العدد: {count}).",
        "next_aa": "ثم أصلح إخفاقات المستوى AA (العدد: {count}).",
        "next_review": "اطلب من شخص مراجعة العناصر غير المؤكدة المذكورة أعلاه (العدد: {count}).",
        "next_unchecked": "تحقق يدوياً من القواعد المطلوبة المذكورة أعلاه (العدد: {count}).",
        "next_rerun": "أعد الفحص بعد التعديلات وتحقق من الصفحات بلوحة المفاتيح والتقنيات المساعدة.",
        "none": "لا يوجد.",
        "no_evidence": "لم يتم تسجيل أدلة.",
        "level": "المستوى",
        "status": "الحالة",
    },
}

_FINDING_GUIDANCE = {
    "alt_text": (
        "Meaningful images need text alternatives; decorative images should be ignored by screen readers.",
        "Inspect each flagged image. Add concise purpose-based alt text, or use an empty alt value for purely decorative images.",
    ),
    "info_relationships": (
        "Semantic structure lets assistive technology identify lists, headings, labels, and their relationships.",
        "Use valid list markup and semantic headings; ensure form labels are programmatically associated with their controls.",
    ),
    "color_only": (
        "Users must not need to distinguish information by color alone.",
        "Add a second cue such as an underline, text label, or icon, and verify the distinction without color.",
    ),
    "contrast_min": (
        "Low text contrast can make content difficult to read, especially for people with low vision.",
        "Adjust text and background colors, then recheck the affected states. WCAG 1.4.3 generally requires 4.5:1 for normal text and 3:1 for large text.",
    ),
    "pause_stop_hide": (
        "Moving or auto-updating content can prevent users from reading or interacting at their own pace.",
        "Review moving and auto-updating content; provide pause, stop, or hide controls where required.",
    ),
    "page_title": (
        "A page title helps people identify the current page in browser tabs, history, and assistive technology.",
        "Give every page a concise, descriptive title that identifies its topic and distinguishes it from other pages.",
    ),
    "focus_order": (
        "Keyboard focus should move through interactive content in an order that preserves meaning and operation.",
        "Verify the reported sequence with Tab and Shift+Tab. Align DOM order, visual order, and focus order; avoid positive tabindex values.",
    ),
    "link_purpose_context": (
        "A link needs an accessible name that lets users understand its purpose or destination.",
        "Give each link meaningful visible text or an accessible name, including icon-only links; avoid generic or empty link labels.",
    ),
    "lang_page": (
        "The document language helps screen readers pronounce page content correctly.",
        "Set the correct language on the html element for each page, and mark passages in another language when needed.",
    ),
    "name_role_value": (
        "Assistive technology needs the correct name, role, and state for interactive controls.",
        "Prefer native HTML controls. For custom widgets, expose an accessible name, correct role, and current state/value.",
    ),
    "labels_instructions": (
        "Form fields need labels and instructions that people can identify and understand.",
        "Associate each field with a visible label, and provide clear instructions for required formats or input.",
    ),
}

_LOCALIZED_RULE_NAMES = {
    "fr": {
        "alt_text": "Contenu non textuel",
        "info_relationships": "Information et relations",
        "color_only": "Utilisation de la couleur",
        "contrast_min": "Contraste minimum",
        "pause_stop_hide": "Pause, arrêt et masquage",
        "page_title": "Titre de page",
        "focus_order": "Ordre du focus",
        "link_purpose_context": "Fonction du lien dans son contexte",
        "lang_page": "Langue de la page",
        "labels_instructions": "Étiquettes ou instructions",
        "name_role_value": "Nom, rôle et valeur",
    },
    "ar": {
        "alt_text": "المحتوى غير النصي",
        "info_relationships": "المعلومات والعلاقات",
        "color_only": "استخدام اللون",
        "contrast_min": "التباين (الحد الأدنى)",
        "pause_stop_hide": "الإيقاف والإيقاف المؤقت والإخفاء",
        "page_title": "عنوان الصفحة",
        "focus_order": "ترتيب التركيز",
        "link_purpose_context": "غرض الرابط ضمن السياق",
        "lang_page": "لغة الصفحة",
        "labels_instructions": "التسميات أو التعليمات",
        "name_role_value": "الاسم والدور والقيمة",
    },
}

_LOCALIZED_FINDING_GUIDANCE = {
    "fr": {
        "alt_text": (
            "Les images porteuses d'information doivent avoir une alternative textuelle; les images décoratives doivent être ignorées.",
            "Décrivez brièvement la fonction de chaque image signalée dans son texte alternatif; laissez-le vide uniquement pour une image décorative.",
        ),
        "info_relationships": (
            "Une structure sémantique permet aux technologies d'assistance d'identifier les listes, titres, libellés et relations.",
            "Utilisez des listes HTML valides et des titres sémantiques; associez chaque libellé de formulaire à son contrôle.",
        ),
        "color_only": (
            "L'information ne doit pas dépendre uniquement de la couleur.",
            "Ajoutez un indice distinct, comme un soulignement, une icône ou un libellé, puis vérifiez sans percevoir les couleurs.",
        ),
        "contrast_min": (
            "Un contraste insuffisant peut rendre le texte difficile à lire, notamment pour les personnes malvoyantes.",
            "Ajustez les couleurs du texte et du fond. Visez au moins 4,5:1 pour le texte courant et 3:1 pour le grand texte, puis retestez.",
        ),
        "pause_stop_hide": (
            "Un contenu animé ou actualisé automatiquement peut empêcher les personnes de lire à leur rythme.",
            "Repérez les contenus mobiles ou actualisés automatiquement et ajoutez des commandes de pause, d'arrêt ou de masquage si nécessaire.",
        ),
        "page_title": (
            "Un titre descriptif aide à identifier la page dans les onglets, l'historique et les technologies d'assistance.",
            "Ajoutez à chaque page un titre concis qui décrit son sujet et la distingue des autres pages.",
        ),
        "focus_order": (
            "Le focus clavier doit suivre un ordre qui conserve le sens et l'utilisabilité de la page.",
            "Vérifiez l'ordre avec Tab et Maj+Tab; alignez l'ordre du DOM, l'ordre visuel et l'ordre du focus.",
        ),
        "link_purpose_context": (
            "Le nom accessible d'un lien doit permettre de comprendre sa fonction ou sa destination.",
            "Donnez à chaque lien un texte visible ou un nom accessible explicite, y compris aux liens constitués d'une icône.",
        ),
        "lang_page": (
            "La langue du document aide les lecteurs d'écran à prononcer correctement son contenu.",
            "Définissez la langue principale correcte sur l'élément html de chaque page et indiquez les passages dans une autre langue.",
        ),
        "labels_instructions": (
            "Les champs de formulaire doivent avoir des libellés et des instructions compréhensibles.",
            "Associez chaque champ à un libellé visible et précisez clairement le format attendu ou les contraintes de saisie.",
        ),
        "name_role_value": (
            "Les technologies d'assistance doivent connaître le nom, le rôle et l'état des commandes interactives.",
            "Privilégiez les contrôles HTML natifs; pour les composants personnalisés, exposez un nom, un rôle et un état corrects.",
        ),
    },
    "ar": {
        "alt_text": (
            "تحتاج الصور التي تنقل معنى إلى بديل نصي، بينما ينبغي تجاهل الصور الزخرفية.",
            "أضف وصفاً موجزاً لوظيفة كل صورة أشار إليها الفحص، واستخدم نصاً بديلاً فارغاً للصورة الزخرفية فقط.",
        ),
        "info_relationships": (
            "تساعد البنية الدلالية التقنيات المساعدة على تحديد القوائم والعناوين والتسميات والعلاقات بينها.",
            "استخدم ترميزاً صحيحاً للقوائم وعناوين دلالية، واربط كل تسمية نموذج بحقلها برمجياً.",
        ),
        "color_only": (
            "يجب ألا تعتمد المعلومات على اللون وحده.",
            "أضف مؤشراً آخر مثل التسطير أو الأيقونة أو النص، ثم تحقق من وضوح الفرق دون الاعتماد على اللون.",
        ),
        "contrast_min": (
            "قد يجعل ضعف التباين قراءة النص صعبة، خصوصاً للأشخاص ضعاف البصر.",
            "عدّل ألوان النص والخلفية؛ استهدف نسبة 4.5:1 للنص العادي و3:1 للنص الكبير، ثم أعد الفحص.",
        ),
        "pause_stop_hide": (
            "قد يمنع المحتوى المتحرك أو المتجدد تلقائياً بعض الأشخاص من القراءة والتفاعل بالسرعة المناسبة لهم.",
            "راجع المحتوى المتحرك أو المتجدد تلقائياً، وأضف عناصر للتحكم بالإيقاف المؤقت أو الإيقاف أو الإخفاء عند الحاجة.",
        ),
        "page_title": (
            "يساعد عنوان الصفحة الواضح على معرفة الصفحة في علامات التبويب والسجل والتقنيات المساعدة.",
            "أضف لكل صفحة عنواناً موجزاً يصف موضوعها ويميزها عن الصفحات الأخرى.",
        ),
        "focus_order": (
            "ينبغي أن ينتقل تركيز لوحة المفاتيح بترتيب يحافظ على معنى الصفحة وإمكانية استخدامها.",
            "تحقق من الترتيب باستخدام Tab وShift+Tab، واجعل ترتيب DOM والترتيب المرئي وترتيب التركيز متوافقاً.",
        ),
        "link_purpose_context": (
            "ينبغي أن يوضح الاسم المتاح للرابط غرضه أو وجهته.",
            "أضف لكل رابط نصاً ظاهراً أو اسماً متاحاً واضحاً، بما في ذلك الروابط التي تتكون من أيقونة.",
        ),
        "lang_page": (
            "تساعد لغة المستند قارئات الشاشة على نطق المحتوى بصورة صحيحة.",
            "حدد اللغة الأساسية الصحيحة على عنصر html لكل صفحة، وحدد المقاطع المكتوبة بلغة أخرى عند الحاجة.",
        ),
        "labels_instructions": (
            "تحتاج حقول النماذج إلى تسميات وتعليمات يمكن للمستخدمين العثور عليها وفهمها.",
            "اربط كل حقل بتسمية ظاهرة، ووضح صيغة الإدخال أو القيود المطلوبة.",
        ),
        "name_role_value": (
            "تحتاج التقنيات المساعدة إلى معرفة اسم عناصر التحكم التفاعلية ودورها وحالتها.",
            "فضّل عناصر HTML الأصلية؛ وفي المكونات المخصصة، وفّر اسماً ودوراً وحالة صحيحة.",
        ),
    },
}

_FINDING_OBSERVATIONS = {
    "en": {
        "alt_text": "The tools found no definite violation, but this check still needs human judgment.",
        "info_relationships": "The tools flagged list structures that contain unexpected elements.",
        "color_only": "The tool could not determine whether links remain distinguishable without color.",
        "contrast_min": "Color-contrast checks flagged text/background combinations on scanned pages.",
        "pause_stop_hide": "No automated violation was reported; moving or auto-updating content still needs review.",
        "page_title": "At least one scanned page has no document title.",
        "focus_order": "The keyboard test found a potentially unexpected focus sequence that needs confirmation.",
        "link_purpose_context": "The tools found links without a discernible accessible name.",
        "lang_page": "The tools found pages whose root html element has no language attribute.",
        "labels_instructions": "The tools found a form field without an associated label.",
        "name_role_value": "The tools found interactive links without a discernible accessible name.",
    },
    "fr": {
        "alt_text": "Aucune violation certaine n'a été détectée, mais ce contrôle nécessite un jugement humain.",
        "info_relationships": "Les outils ont signalé des listes contenant des éléments inattendus.",
        "color_only": "L'outil n'a pas pu déterminer si les liens restent identifiables sans la couleur.",
        "contrast_min": "Les contrôles de contraste ont signalé des combinaisons de texte et d'arrière-plan.",
        "pause_stop_hide": "Aucune violation automatique n'a été signalée; les contenus mobiles ou actualisés doivent être vérifiés.",
        "page_title": "Au moins une page analysée ne possède pas de titre de document.",
        "focus_order": "Le test clavier a détecté un ordre de focus potentiellement inattendu à confirmer.",
        "link_purpose_context": "Les outils ont trouvé des liens sans nom accessible discernable.",
        "lang_page": "L'élément html de certaines pages signalées ne définit pas la langue du document.",
        "labels_instructions": "Un champ de formulaire signalé n'a pas de libellé associé.",
        "name_role_value": "Des liens signalés n'ont pas de nom accessible discernable.",
    },
    "ar": {
        "alt_text": "لم ترصد الأدوات مخالفة مؤكدة، لكن هذا الفحص يحتاج إلى تقدير بشري.",
        "info_relationships": "أشارت الأدوات إلى قوائم تحتوي على عناصر غير متوقعة.",
        "color_only": "لم تتمكن الأداة من تحديد ما إذا كانت الروابط مميزة دون الاعتماد على اللون.",
        "contrast_min": "أشارت فحوصات التباين إلى مجموعات من ألوان النص والخلفية تحتاج إلى مراجعة.",
        "pause_stop_hide": "لم ترصد الأدوات مخالفة آلية؛ ويجب مراجعة المحتوى المتحرك أو المتجدد.",
        "page_title": "تفتقر صفحة واحدة على الأقل من الصفحات المفحوصة إلى عنوان للمستند.",
        "focus_order": "رصد اختبار لوحة المفاتيح ترتيب تركيز قد يكون غير متوقع ويحتاج إلى تأكيد.",
        "link_purpose_context": "وجدت الأدوات روابط لا تملك اسماً واضحاً للتقنيات المساعدة.",
        "lang_page": "لا يحدد عنصر html في بعض الصفحات المفحوصة لغة المستند.",
        "labels_instructions": "لا يملك أحد حقول النموذج التي أشار إليها الفحص تسمية مرتبطة به.",
        "name_role_value": "وجدت الأدوات روابط تفاعلية لا تملك اسماً واضحاً للتقنيات المساعدة.",
    },
}

_GENERIC_GUIDANCE = {
    "en": (
        "This criterion defines an accessibility requirement for {rule_name}.",
        "Review the cited evidence against this criterion and correct the affected content; then retest with the relevant assistive technology.",
    ),
    "fr": (
        "Ce critère définit une exigence d'accessibilité concernant « {rule_name} ».",
        "Examinez les preuves citées au regard de ce critère, corrigez le contenu concerné, puis refaites le test avec la technologie d'assistance adaptée.",
    ),
    "ar": (
        "يحدد هذا المعيار متطلباً لإمكانية الوصول يتعلق بـ «{rule_name}».",
        "راجع الأدلة المذكورة وفق هذا المعيار، وصحح المحتوى المتأثر، ثم أعد الاختبار باستخدام التقنية المساعدة المناسبة.",
    ),
}


def _guidance(check: dict, language: str) -> tuple[str, str]:
    specific = _FINDING_GUIDANCE.get(check["check_id"])
    if language == "en" and specific:
        return specific
    localized = _LOCALIZED_FINDING_GUIDANCE.get(language, {}).get(check["check_id"])
    if localized:
        return localized
    meaning, action = _GENERIC_GUIDANCE[language]
    return meaning.format(rule_name=check["rule_name"]), action


def _finding_details(check: dict, copy: dict) -> list[str]:
    meaning, action = _guidance(check, copy["language"])
    localized_names = _LOCALIZED_RULE_NAMES.get(copy["language"], {})
    rule_name = localized_names.get(check["check_id"], check["rule_name"])
    expected_status = (
        "needs-review"
        if check["check_id"] in {"alt_text", "color_only", "pause_stop_hide", "focus_order"}
        else "fail"
    )
    observation = (
        _FINDING_OBSERVATIONS.get(copy["language"], {}).get(check["check_id"])
        if check["status"] == expected_status
        else None
    ) or copy[
        "failure_observation" if check["status"] == "fail" else "review_observation"
    ]
    lines = [
        "",
        f"### WCAG {check['wcag_criterion']} — {rule_name} ({copy['level']} {check['level']})",
        "",
        f"**{copy['observation']}:** {observation}",
        "",
        f"**{copy['why']}:** {meaning}",
        "",
        f"**{copy['action']}:** {action}",
        "",
        f"**{copy['confidence']}:** {round(check.get('confidence', 0) * 100)}%.",
        copy["confidence_note"],
        "",
        f"*{copy['detail_reference']}*",
    ]
    return lines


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
    copy = {**_FALLBACK_COPY[language], "language": language}
    optional = data["optional_checks"]
    optional_counts = {
        status: sum(check["status"] == status for check in optional)
        for status in copy["status_names"]
    }
    optional_attention = [
        check for check in optional
        if check["status"] in ("fail", "needs-review")
    ]
    sections = copy["sections"]
    failures_a = [c for c in fails if c["level"] == "A"]
    failures_aa = [c for c in fails if c["level"] == "AA"]
    scan_date = normalized.scanned_at.astimezone(timezone.utc).strftime(
        "%Y-%m-%d %H:%M UTC"
    )

    lines = [
        f"# {copy['title']}",
        "",
        f"## 1. {sections[0]}",
        copy["intro"],
        "",
        f"**URL:** {data['url']}",
        f"**Scan date:** {scan_date}",
        f"**Pages scanned:** {data['pages_scanned']}",
        "",
        f"## 2. {sections[1]}",
        copy["executive"].format(
            pages=data["pages_scanned"],
            failures=counts["fail"],
            reviews=counts["needs-review"],
            unchecked=counts["not-checked"],
        ),
        "",
        f"## 3. {sections[2]}",
        copy["counts_note"],
    ]
    lines.extend(
        f"- **{copy['status_names'][status]}:** {counts[status]}"
        for status in copy["status_names"]
    )

    lines += ["", f"## 4. {sections[3]}"]
    lines += (
        sum(
            (_finding_details(c, copy) for c in failures_a),
            [],
        )
        if failures_a
        else ["", copy["no_failures"]]
    )

    lines += ["", f"## 5. {sections[4]}"]
    lines += (
        sum(
            (_finding_details(c, copy) for c in failures_aa),
            [],
        )
        if failures_aa
        else ["", copy["no_failures"]]
    )

    lines += ["", f"## 6. {sections[5]}", copy["review_note"]]
    lines += (
        sum(
            (_finding_details(c, copy) for c in reviews),
            [],
        )
        if reviews
        else ["", copy["none"]]
    )

    lines += [
        "",
        f"## 7. {sections[6]}",
        copy["unchecked_note"].format(count=len(unchecked)),
        "",
        copy["na_note"].format(count=len(not_applicable)),
    ]

    lines += ["", f"## 8. {sections[7]}", copy["optional_note"]]
    lines += sum(
        (_finding_details(c, copy) for c in optional_attention),
        [],
    )
    lines += [
        "",
        f"{copy['optional_summary']}: "
        + "; ".join(
            f"{copy['status_names'][status]} {optional_counts[status]}"
            for status in copy["status_names"]
        )
        + ".",
    ]

    next_steps = []
    if failures_a:
        next_steps.append(copy["next_a"].format(count=len(failures_a)))
    if failures_aa:
        next_steps.append(copy["next_aa"].format(count=len(failures_aa)))
    if reviews:
        next_steps.append(copy["next_review"].format(count=len(reviews)))
    if unchecked:
        next_steps.append(copy["next_unchecked"].format(count=len(unchecked)))
    next_steps.append(copy["next_rerun"])
    lines += ["", f"## 9. {sections[8]}"]
    lines += [f"{index}. {step}" for index, step in enumerate(next_steps, 1)]
    return "\n".join(lines)


def _legacy_fallback(language: str = "en") -> str:
    if language == "fr":
        return """# Rapport d'audit d'accessibilité

## 1. Aperçu
Rapport déterministe. Le rapport automatique n'a pas pu être validé.
## 2. Résumé exécutif
Certaines règles n'ont pas été vérifiées ou nécessitent une révision humaine.
## 3. Résultats des règles obligatoires
pass 0; fail 0; needs-review 0; not-applicable 0; not-checked 0.
## 4. Échecs de niveau A
- Aucun.
## 5. Échecs de niveau AA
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
## 3. نتائج القواعد المطلوبة
pass 0; fail 0; needs-review 0; not-applicable 0; not-checked 0.
## 4. إخفاقات المستوى A
- لا يوجد.
## 5. إخفاقات المستوى AA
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
## 3. Required results at a glance
pass 0; fail 0; needs-review 0; not-applicable 0; not-checked 0.
## 4. Level A failures
- None.
## 5. Level AA failures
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
