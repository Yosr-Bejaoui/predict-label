
"""PDF export for accessibility reports."""

from __future__ import annotations

from markdown_it import MarkdownIt
from playwright.sync_api import sync_playwright


_MARKDOWN = MarkdownIt("default", {"html": False, "linkify": False}).disable("image")


def render_report_pdf(report_text: str, language: str = "en") -> bytes:
    """Render a Markdown report to a formatted PDF."""
    if language not in {"en", "fr", "ar"}:
        raise ValueError(f"unsupported language: {language!r}")

    direction = "rtl" if language == "ar" else "ltr"
    body = _MARKDOWN.render(report_text)

    page_html = f"""<!doctype html>
<html lang="{language}" dir="{direction}">
<head><meta charset="utf-8"><style>
@page {{ size: A4; margin: 20mm 18mm; }}
body {{ color: #263638; font-family: Arial, sans-serif; font-size: 10.5pt; line-height: 1.55; }}
h1, h2, h3 {{ break-after: avoid; line-height: 1.25; }}
h1 {{ color: #116e66; font-size: 24pt; margin: 0 0 18pt; padding-bottom: 10pt; border-bottom: 2px solid #dce8e4; }}
h2 {{ color: #203735; font-size: 16pt; margin: 24pt 0 9pt; padding-bottom: 5pt; border-bottom: 1px solid #e1e9e6; }}
h3 {{ color: #31514d; font-size: 12pt; margin: 17pt 0 6pt; }}
p {{ margin: 0 0 9pt; overflow-wrap: anywhere; }}
strong {{ color: #203735; }}
ul, ol {{ margin: 5pt 0 12pt; padding-inline-start: 22pt; }}
li {{ margin: 3pt 0; padding-inline-start: 2pt; }}
a {{ color: #0d766b; text-decoration: underline; }}
table {{ width: 100%; border-collapse: collapse; margin: 12pt 0; font-size: 9pt; }}
th, td {{ border: 1px solid #dce5e1; padding: 6pt 7pt; text-align: start; vertical-align: top; }}
th {{ background: #f0f5f2; color: #203735; }}
tr {{ break-inside: avoid; }}
blockquote {{ margin: 12pt 0; padding-inline-start: 12pt; border-inline-start: 3px solid #8daea4; color: #536564; }}
pre, code {{ font-family: "Courier New", monospace; }}
pre {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
</style></head>
<body>{body}</body></html>
"""

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.set_content(page_html)
            pdf = page.pdf(format="A4", print_background=True)
        finally:
            browser.close()
    return pdf

