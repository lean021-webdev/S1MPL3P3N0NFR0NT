from __future__ import annotations

from pathlib import Path

import pandas as pd

import config
from core.filesystem import ensure_dir, safe_child
from parsers.pdf_parser import extract_pdf_text
from scrapers.base import BaseScraper, ScrapeRecord


class DiarioScraper(BaseScraper):
    def __init__(self):
        super().__init__("diario")

    def scrape(self, target: str | None = None) -> pd.DataFrame:
        soup = self.soup(config.URLS["diario"])
        rows: list[dict[str, object]] = []
        target_norm = (target or "").casefold()
        ensure_dir(config.PDF_DIR)

        for link in soup.select("a[href$='.pdf'], a[href*='.pdf']"):
            url = self.absolute_url(config.URLS["diario"], link.get("href"))
            title = link.get_text(" ", strip=True) or Path(url).name
            try:
                response = self.session.get(url)
                filename = Path(url.split("?")[0]).name or f"{self.content_hash(url)}.pdf"
                path = safe_child(config.PDF_DIR, filename)
                path.write_bytes(response.content)
                text = extract_pdf_text(path)
                if target_norm and target_norm not in text.casefold() and target_norm not in title.casefold():
                    continue
                rows.append(
                    ScrapeRecord(
                        source=self.name,
                        url=url,
                        title=title,
                        content=text[:200000],
                        record_type="pdf",
                        metadata={"pdf": str(path), "text_size": len(text)},
                    ).as_dict()
                )
            except Exception:
                self.logger.exception("pdf_scrape_failed", extra={"scraper": self.name, "endpoint": url})

        return pd.DataFrame(rows)
