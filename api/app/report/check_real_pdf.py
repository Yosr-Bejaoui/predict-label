"""Render ANY Markdown report to PDF.

Run from the api/ folder:
    python -m app.report.check_real <report.md> <en|fr|ar>
"""

import sys
from pathlib import Path

from app.report.pdf_export import export_pdf

if len(sys.argv) != 3 or sys.argv[2] not in ("en", "fr", "ar"):
    sys.exit("usage: python -m app.report.check_real <report.md> <en|fr|ar>")

source = Path(sys.argv[1])
language = sys.argv[2]

out_dir = Path(__file__).resolve().parents[2] / ".check_pdf"
out_dir.mkdir(exist_ok=True)

pdf = export_pdf(source.read_text(encoding="utf-8"), language)
target = out_dir / f"{source.stem}.pdf"
target.write_bytes(pdf)
print("written:", target, len(pdf), "bytes")