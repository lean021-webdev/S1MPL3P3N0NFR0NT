from __future__ import annotations

from pathlib import Path

import config


def extract_pdf_text(path: Path | str) -> str:
    pdf_path = Path(path)
    if not pdf_path.exists() or not pdf_path.is_file():
        return ""
    if pdf_path.stat().st_size > config.MAX_PDF_SIZE_MB * 1024 * 1024:
        raise ValueError(f"PDF exceeds configured limit: {pdf_path}")

    try:
        import pdfplumber
    except Exception as exc:
        raise RuntimeError("pdfplumber is required to extract PDF text") from exc

    pages: list[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            pages.append(page.extract_text() or "")

    return "\n".join(pages).strip()
