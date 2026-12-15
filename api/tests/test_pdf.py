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
