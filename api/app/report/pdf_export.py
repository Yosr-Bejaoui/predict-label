"""PDF export for generated Markdown audit reports (Markdown -> HTML -> PDF)."""

from __future__ import annotations

import html
import logging
import re

import markdown
from playwright.sync_api import sync_playwright

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES = ("en", "fr", "ar")


_LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
_FENCE = re.compile(r"^\s*(```|~~~)")


def _normalize_lists(text: str) -> str:
    """Insert the blank line python-markdown needs before a list."""
    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if _FENCE.match(line):
            in_fence = not in_fence
        elif (
            not in_fence
            and _LIST_ITEM.match(line)
            and out
            and out[-1].strip()
            and not _LIST_ITEM.match(out[-1])
            and not out[-1].startswith((" ", "\t"))
        ):
            out.append("")
        out.append(line)
    return "\n".join(out)


def markdown_to_html(report_text: str) -> str:
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "sane_lists", "nl2br"],
        output_format="html",
    )
    # Raw HTML disabled: evidence like "<img>" must be shown as text.
    md.preprocessors.deregister("html_block")
    md.inlinePatterns.deregister("html")
    return md.convert(_normalize_lists(report_text))


LATIN_FONTS = '"Noto Sans", "DejaVu Sans", "Helvetica Neue", Arial, sans-serif'
ARABIC_FONTS = (
    '"Noto Sans Arabic", "Noto Naskh Arabic", "DejaVu Sans", Tahoma, Arial, sans-serif'
)
MONO_FONTS = '"DejaVu Sans Mono", "Noto Sans Mono", Menlo, Consolas, monospace'

CSS = """
@page { size: A4; margin: 18mm 16mm; }
* { box-sizing: border-box; }
html { font-size: 11pt; }
body { font-family: %(font)s; line-height: 1.6; color: #1a1a1a; margin: 0; }
h1 { font-size: 20pt; margin: 0 0 8mm; padding-bottom: 3mm; border-bottom: 2px solid #333; }
h2 { font-size: 14pt; margin: 8mm 0 3mm; break-after: avoid; }
h3 { font-size: 12pt; margin: 5mm 0 2mm; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
p:has(+ pre), p:has(+ ul), p:has(+ ol) { break-after: avoid; }
ul, ol { padding-inline-start: 7mm; }
li { margin: 1mm 0; }
a { color: #0b4f9e; word-break: break-all; }
table { border-collapse: collapse; width: 100%%; margin: 4mm 0; break-inside: avoid; }
th, td { border: 1px solid #888; padding: 2mm 3mm; text-align: start; }
th { background: #eee; }
code, pre { font-family: %(mono)s; direction: ltr; unicode-bidi: isolate; }
code { background: #f1f1f1; padding: 0 1mm; border-radius: 1mm; font-size: 0.92em; }
pre { background: #f6f6f6; border: 1px solid #ccc; border-radius: 2mm; padding: 3mm;
      text-align: left; white-space: pre-wrap; overflow-wrap: anywhere; break-inside: avoid; }
pre code { background: none; padding: 0; }
"""

# A run of Latin text/numbers (URLs, dates, "<img>", "4.5:1", "Body text #999 on #fff ...").
# It starts and ends on a letter, digit or closing bracket so trailing Arabic
# punctuation or a final "." stays outside the run (correct RTL sentence end).
_LATIN_RUN = re.compile(
    r"(?:[A-Za-z0-9#@]|&lt;)"
    r"(?:[A-Za-z0-9#@_%+=/:.\-~?;,()'\"\s]|&lt;|&gt;|&amp;)*"
    r"(?:[A-Za-z0-9%)]|&gt;)"
    r"|[A-Za-z0-9]"
)
_TAG_OR_TEXT = re.compile(r"(<[^>]+>)")


def _wrap_run(match: re.Match) -> str:
    run = match.group(0)
    tail = ""
    # A ")" belongs to the run only if it closes a "(" inside the run.
    while run.endswith(")") and run.count(")") > run.count("("):
        run, tail = run[:-1], ")" + tail
    if not run:
        return tail
    return f'<bdi dir="ltr">{run}</bdi>{tail}'


def isolate_ltr_runs(body_html: str) -> str:
    """Wrap Latin runs in <bdi dir="ltr"> so bidi cannot scramble them.

    Code (<pre>, <code>) is already isolated by CSS and is left untouched.
    """
    out: list[str] = []
    skip = 0  # depth inside <pre>/<code>
    for part in _TAG_OR_TEXT.split(body_html):
        if part.startswith("<"):
            name = part.strip("<>/ ").split(None, 1)[0].lower() if part.strip("<>/ ") else ""
            if name in ("pre", "code"):
                skip += -1 if part.startswith("</") else 1
                skip = max(skip, 0)
            out.append(part)
        elif skip or not part.strip():
            out.append(part)
        else:
            out.append(_LATIN_RUN.sub(_wrap_run, part))
    return "".join(out)

def build_html(report_text: str, language: str = "en") -> str:
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(f"unsupported language: {language!r}")
    direction = "rtl" if language == "ar" else "ltr"
    font = ARABIC_FONTS if language == "ar" else LATIN_FONTS
    css = CSS % {"font": font, "mono": MONO_FONTS}
    body = markdown_to_html(report_text)
    if language == "ar":
        body = isolate_ltr_runs(body)
    return (
        "<!doctype html>\n"
        f'<html lang="{html.escape(language)}" dir="{direction}">\n'
        '<head><meta charset="utf-8">'
        f"<title>Accessibility report</title><style>{css}</style></head>\n"
        f"<body>{body}</body></html>\n"
    )



def export_pdf(report_text: str, language: str = "en") -> bytes:
    """Render a Markdown report to PDF bytes. Synchronous (sync Playwright)."""
    page_html = build_html(report_text, language)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            context = browser.new_context()
            # No external requests: abort anything that is not inline.
            context.route(
                "**/*",
                lambda route: route.abort()
                if route.request.url.startswith(("http://", "https://"))
                else route.continue_(),
            )
            page = context.new_page()
            page.set_content(page_html, wait_until="load")
            page.evaluate("document.fonts.ready")
            pdf = page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
        finally:
            browser.close()
    return pdf