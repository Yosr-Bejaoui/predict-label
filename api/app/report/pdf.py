
"""PDF export for accessibility reports."""

from __future__ import annotations

import html

from playwright.sync_api import sync_playwright


def render_report_pdf(report_text: str, language: str = "en") -> bytes:
    """Render Markdown-like report text to PDF."""
    if language not in {"en", "fr", "ar"}:
        raise ValueError(f"unsupported language: {language!r}")

    direction = "rtl" if language == "ar" else "ltr"
    body = "".join(
        f"<p>{html.escape(line)}</p>" if line else "<p><br></p>"
        for line in report_text.splitlines()
    )

    page_html = f"""<!doctype html>
<html lang="{language}" dir="{direction}">
<head><meta charset="utf-8"><style>
body {{ font-family: Arial, sans-serif; margin: 24mm; line-height: 1.45; }}
h1 {{ font-size: 24px; }} p {{ white-space: pre-wrap; }}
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

