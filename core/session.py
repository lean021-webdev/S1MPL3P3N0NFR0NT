from __future__ import annotations

import random
import time
from urllib.parse import urlparse

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential_jitter

import config
from core.logger import setup_logger
from core.rate_limiter import RateLimiter

limiter = RateLimiter()


class HTTPSession:
    def __init__(self, timeout: float | None = None):
        self.logger = setup_logger("http")
        self.client = httpx.Client(
            timeout=timeout or config.REQUEST_TIMEOUT,
            follow_redirects=True,
            trust_env=False,
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
        )

    def __enter__(self) -> HTTPSession:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def close(self) -> None:
        self.client.close()

    def headers(self) -> dict[str, str]:
        return {
            "User-Agent": random.choice(config.USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.7",
            "Cache-Control": "no-cache",
        }

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential_jitter(initial=1, max=12),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError)),
        reraise=True,
    )
    def get(self, url: str) -> httpx.Response:
        domain = urlparse(url).netloc
        limiter.wait(domain)
        started = time.perf_counter()
        response = self.client.get(url, headers=self.headers())
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        if len(response.content) > config.MAX_RESPONSE_BYTES:
            raise httpx.HTTPError(f"Response too large: {len(response.content)} bytes")
        self.logger.info(
            "http_get",
            extra={"endpoint": url, "status_code": response.status_code, "elapsed_ms": elapsed_ms},
        )
        response.raise_for_status()
        return response
