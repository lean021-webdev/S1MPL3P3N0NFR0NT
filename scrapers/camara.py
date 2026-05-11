from __future__ import annotations

import pandas as pd

import config
from scrapers.base import BaseScraper, ScrapeRecord


class CamaraScraper(BaseScraper):
    def __init__(self):
        super().__init__("camara")

    def scrape(self, target: str | None = None) -> pd.DataFrame:
        soup = self.soup(config.URLS["camara"])
        rows: list[dict[str, object]] = []
        target_norm = (target or "").casefold()

        for anchor in soup.select("a[href]"):
            href = anchor.get("href")
            text = anchor.get_text(" ", strip=True)
            if not text:
                continue
            if target_norm and target_norm not in text.casefold() and target_norm not in (href or "").casefold():
                continue
            rows.append(
                ScrapeRecord(
                    source=self.name,
                    url=self.absolute_url(config.URLS["camara"], href),
                    title=text,
                    content=text,
                    metadata={"selector": "a[href]"},
                ).as_dict()
            )

        return pd.DataFrame(rows)
