"""Manual check: render the sample reports to PDF.

Run from the api/ folder:  python -m app.report.check_pdf
"""

from pathlib import Path

from app.report.pdf_export import export_pdf

HERE = Path(__file__).resolve()
REPO_ROOT = HERE.parents[3]   # predict-label/
API_DIR = HERE.parents[2]     # predict-label/api/
SAMPLES = REPO_ROOT / "docs" / "report_samples"
OUT = API_DIR / ".check_pdf"
OUT.mkdir(exist_ok=True)

for lang in ("en", "fr", "ar"):
    sample = SAMPLES / f"report_{lang}.md"
    if not sample.exists():
        print(f"missing: {sample}")
        continue

    pdf = export_pdf(sample.read_text(encoding="utf-8"), lang)
    (OUT / f"report_{lang}.pdf").write_bytes(pdf)
    print(lang, len(pdf), "bytes")