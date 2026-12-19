from pathlib import Path

import pytest

from app.report.pdf_export import (
    build_html,
    export_pdf,
    isolate_ltr_runs,
    markdown_to_html,
)

# api/tests/test_pdf_export.py -> parents[2] = racine du dépôt (predict-label)
SAMPLES = Path(__file__).resolve().parents[2] / "docs" / "report_samples"


def _report(language: str) -> str:
    return (SAMPLES / f"report_{language}.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("language", ["en", "fr", "ar"])
def test_export_pdf_returns_pdf_bytes(language):
    pdf = export_pdf(_report(language), language)
    assert isinstance(pdf, bytes)
    assert pdf.startswith(b"%PDF")


def test_unsupported_language_raises():
    with pytest.raises(ValueError):
        export_pdf("# x", "de")


def test_arabic_html_is_rtl():
    out = build_html(_report("ar"), "ar")
    assert 'lang="ar"' in out and 'dir="rtl"' in out
    assert "Noto Sans Arabic" in out


@pytest.mark.parametrize("language", ["en", "fr"])
def test_latin_html_is_ltr(language):
    out = build_html(_report(language), language)
    assert f'lang="{language}"' in out and 'dir="ltr"' in out


def test_html_has_no_external_resources():
    out = build_html(_report("en"), "en")
    assert "<link" not in out and "<script" not in out
    assert 'src="http' not in out and "@import" not in out


def test_markdown_features_render():
    report = _report("en") + "\n\n```text\ncode sample\n```"
    out = markdown_to_html(report)
    assert "<table>" in out and "<pre><code" in out and "<h2>" in out


def test_raw_html_in_evidence_is_escaped():
    out = markdown_to_html("Evidence: 3 <img src=x onerror=alert(1)> and <script>x</script>")
    assert "<img" not in out and "<script" not in out
    assert "&lt;img" in out


def test_list_right_after_paragraph_is_rendered_as_list():
    out = markdown_to_html("Intro line:\n- one\n- two\n\n```\n- not a list\n```")
    assert out.count("<li>") == 2
    assert "- not a list" in out


def test_arabic_latin_runs_are_isolated():
    out = isolate_ltr_runs(markdown_to_html("الدليل: 3 <img> و 2026-11-01 و (المستوى A) `code`"))
    assert '<bdi dir="ltr">3 &lt;img&gt;</bdi>' in out
    assert '<bdi dir="ltr">2026-11-01</bdi>' in out
    assert '(المستوى <bdi dir="ltr">A</bdi>)' in out
    assert "<code>code</code>" in out  # code untouched