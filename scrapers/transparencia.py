from __future__ import annotations

from io import StringIO

import pandas as pd

import config
from parsers.normalization import strip_html, utc_now_iso
from scrapers.base import BaseScraper


class TransparenciaScraper(BaseScraper):
    def __init__(self):
        super().__init__("transparencia")

    def scrape(self, target: str | None = None) -> list[pd.DataFrame]:
        html = self.fetch(config.URLS["transparencia"])
        try:
            tables = pd.read_html(StringIO(html))
        except ValueError:
            tables = []

        output: list[pd.DataFrame] = []
        target_norm = (target or "").casefold()
        for idx, table in enumerate(tables):
            table = table.copy()
            table.columns = [strip_html(col) or f"coluna_{pos}" for pos, col in enumerate(table.columns)]
            if self._is_noise_table(table):
                self.logger.info("ignored_noise_table", extra={"scraper": self.name, "endpoint": config.URLS["transparencia"]})
                continue
            table["source"] = self.name
            table["url"] = config.URLS["transparencia"]
            table["record_type"] = "table"
            table["table_id"] = idx
            table["collected_at"] = utc_now_iso()
            if target_norm:
                mask = table.astype(str).apply(
                    lambda row: row.str.casefold().str.contains(target_norm, regex=False).any(), axis=1
                )
                table = table[mask]
            output.append(table.drop_duplicates())

        return output

    def _is_noise_table(self, table: pd.DataFrame) -> bool:
        text = " ".join(map(str, table.columns)).casefold()
        if not table.empty:
            text += " " + " ".join(table.astype(str).head(5).agg(" ".join, axis=1).tolist()).casefold()
        noise_terms = ("cookielawinfo", "cookie consent", "gdpr cookie", "user consent", "privacy")
        return any(term in text for term in noise_terms)
