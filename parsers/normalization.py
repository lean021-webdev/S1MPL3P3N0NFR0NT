from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from html import unescape
from typing import Any

_TAG_RE = re.compile(r"<[^>]+>")
_SPACE_RE = re.compile(r"\s+")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def strip_html(value: Any) -> str:
    text = "" if value is None else str(value)
    text = unescape(_TAG_RE.sub(" ", text))
    return _SPACE_RE.sub(" ", text).strip()


def normalize_text(value: Any, *, ascii_only: bool = True) -> str:
    text = strip_html(value)
    text = unicodedata.normalize("NFKD", text)
    if ascii_only:
        text = text.encode("ascii", "ignore").decode("utf-8")
    text = text.lower()
    text = _SPACE_RE.sub(" ", text)
    return text.strip()


def normalize_identifier(value: Any) -> str:
    return re.sub(r"\D+", "", "" if value is None else str(value))


def stable_record_key(record: dict[str, Any]) -> tuple[str, ...]:
    source = normalize_text(record.get("source", ""))
    url = normalize_text(record.get("url", ""))
    title = normalize_text(record.get("title", ""))
    raw_hash = normalize_text(record.get("content_hash", ""))
    return (source, url, title, raw_hash)
