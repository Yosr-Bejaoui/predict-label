from app.report.pdf import render_report_pdf


class FakePage:
    def __init__(self):
        self.html = ""

    def set_content(self, html):
        self.html = html

    def pdf(self, **kwargs):
        assert kwargs["format"] == "A4"
        return b"%PDF-1.4\nfake"


class FakeBrowser:
    def __init__(self, page):
        self.page = page

    def new_page(self):
        return self.page

    def launch(self, headless=True):
        assert headless is True
        return self

    def close(self):
        pass


class FakePlaywright:
    def __init__(self, browser):
        self.chromium = browser


def test_render_pdf_en_fr_and_ar(monkeypatch):
    pages = []

    class Context:
        def __enter__(self):
            page = FakePage()
            pages.append(page)
            browser = FakeBrowser(page)
            return FakePlaywright(browser)

        def __exit__(self, exc_type, exc, tb):
            pass

    monkeypatch.setattr(
        "app.report.pdf.sync_playwright",
        lambda: Context(),
    )

    for language in ("en", "fr", "ar"):
        pdf = render_report_pdf("# Accessibility report", language)
        assert pdf.startswith(b"%PDF")
        assert pdf

    assert 'dir="rtl"' in pages[-1].html


def test_render_pdf_formats_markdown_and_escapes_html(monkeypatch):
    class Context:
        def __enter__(self):
            page = FakePage()
            browser = FakeBrowser(page)
            self.page = page
            return FakePlaywright(browser)

        def __exit__(self, exc_type, exc, tb):
            pass

    context = Context()
    monkeypatch.setattr("app.report.pdf.sync_playwright", lambda: context)

    render_report_pdf(
        "# Accessibility Audit Report\n\n**URL:** https://example.com\n\n"
        "## 1. Overview\n\n- One finding\n\n"
        "<script>alert(1)</script>\n"
    )

    assert "<h1>Accessibility Audit Report</h1>" in context.page.html
    assert "<strong>URL:</strong>" in context.page.html
    assert "<h2>1. Overview</h2>" in context.page.html
    assert "<li>One finding</li>" in context.page.html
    assert "<script>" not in context.page.html
    assert "&lt;script&gt;" in context.page.html


def test_render_pdf_includes_table_markup(monkeypatch):
    class Context:
        def __enter__(self):
            page = FakePage()
            browser = FakeBrowser(page)
            self.page = page
            return FakePlaywright(browser)

        def __exit__(self, exc_type, exc, tb):
            pass

    context = Context()
    monkeypatch.setattr("app.report.pdf.sync_playwright", lambda: context)

    render_report_pdf("| Rule | Status |\n| --- | --- |\n| 1.1.1 | Failed |")

    assert "<table>" in context.page.html
    assert "<th>Rule</th>" in context.page.html
    assert "<td>Failed</td>" in context.page.html
