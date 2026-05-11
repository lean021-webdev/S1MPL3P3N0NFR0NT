from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import config
from core.hashing import sha256_text


class Cache:
    def __init__(self, base: Path | None = None, ttl_seconds: int | None = None):
        self.base = Path(base or config.CACHE_DIR)
        self.ttl_seconds = ttl_seconds if ttl_seconds is not None else config.CACHE_TTL_SECONDS
        self.base.mkdir(parents=True, exist_ok=True)

    def _path(self, url: str) -> Path:
        return self.base / f"{sha256_text(url)}.json"

    def exists(self, url: str) -> bool:
        path = self._path(url)
        if not path.exists():
            return False
        if self.ttl_seconds <= 0:
            return True
        return (time.time() - path.stat().st_mtime) <= self.ttl_seconds

    def load(self, url: str) -> dict[str, Any] | None:
        path = self._path(url)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return None

    def save(self, url: str, payload: dict[str, Any]) -> None:
        path = self._path(url)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        os.replace(tmp, path)
