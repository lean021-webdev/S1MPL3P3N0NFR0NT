from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from core.cache import Cache
from core.hashing import sha256_text
from core.logger import setup_logger
from core.session import HTTPSession
from parsers.normalization import strip_html, utc_now_iso


@dataclass(slots=True)
class ScrapeRecord:
    source: str
    url: str
    title: str = ""
    content: str = ""
    record_type: str = "html"
    collected_at: str = field(default_factory=utc_now_iso)
    metadata: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        payload = {
            "source": self.source,
            "url": self.url,
            "title": strip_html(self.title),
            "content": strip_html(self.content),
            "record_type": self.record_type,
            "collected_at": self.collected_at,
            "content_hash": sha256_text(f"{self.url}|{self.title}|{self.content}"),
        }
        payload.update({f"meta_{key}": value for key, value in self.metadata.items()})
        return payload


class BaseScraper:
    def __init__(self, name: str, session: HTTPSession | None = None, cache: Cache | None = None):
        self.name = name
        self.session = session or HTTPSession()
        self.cache = cache or Cache()
        self.logger = setup_logger(name)
        self._owns_session = session is None

    def close(self) -> None:
        if self._owns_session:
            self.session.close()

    def __enter__(self) -> BaseScraper:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def fetch(self, url: str) -> str:
        cached = self.cache.load(url) if self.cache.exists(url) else None
        if cached and isinstance(cached.get("content"), str):
            cached_type = str(cached.get("content_type", ""))
            if cached_type and not self._is_textual_response(cached_type):
                self.logger.warning("ignored_non_text_cache", extra={"scraper": self.name, "endpoint": url})
            else:
                self.logger.info("cache_hit", extra={"scraper": self.name, "endpoint": url})
                return cached["content"]

        response = self.session.get(url)
        content_type = response.headers.get("content-type", "")
        if not self._is_textual_response(content_type):
            raise ValueError(f"Unexpected non-text response from {url}: {content_type}")
        text = response.text
        if "text/html" in content_type and not text.strip():
            raise ValueError(f"Empty HTML response from {url}")

        self.cache.save(
            url,
            {
                "url": url,
                "status_code": response.status_code,
                "content_type": content_type,
                "content": text,
                "collected_at": utc_now_iso(),
            },
        )
        return text

    def soup(self, url: str) -> BeautifulSoup:
        return BeautifulSoup(self.fetch(url), "lxml")

    def absolute_url(self, base_url: str, href: str | None) -> str:
        return urljoin(base_url, href or "")

    def content_hash(self, content: str) -> str:
        return sha256_text(content)

    def _is_textual_response(self, content_type: str) -> bool:
        normalized = content_type.casefold()
        return any(
            marker in normalized
            for marker in ("text/html", "text/plain", "application/json", "application/xml", "text/xml")
        )
