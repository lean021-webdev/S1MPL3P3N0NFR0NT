from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pandas as pd


class Database:
    def __init__(self, path: Path | str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, timeout=30, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        self.execute("PRAGMA foreign_keys=ON")
        self.execute("PRAGMA journal_mode=WAL")
        self.execute("PRAGMA busy_timeout=5000")

    def close(self) -> None:
        with self._lock:
            self.conn.close()

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *_args: object) -> None:
        self.close()

    def init_schema(self, schema_path: Path | str) -> None:
        schema = Path(schema_path).read_text(encoding="utf-8")
        with self._lock:
            self.conn.executescript(schema)
            self.conn.commit()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            try:
                yield self.conn
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise

    def execute(self, sql: str, params: Sequence[Any] = ()) -> sqlite3.Cursor:
        with self.transaction() as conn:
            return conn.execute(sql, params)

    def executemany(self, sql: str, rows: Sequence[Sequence[Any]]) -> None:
        with self.transaction() as conn:
            conn.executemany(sql, rows)

    def insert_document(
        self,
        source: str,
        url: str,
        title: str,
        content_hash: str,
        raw_text: str,
        collected_at: str,
    ) -> None:
        self.execute(
            """
            INSERT INTO documents(source, url, title, content_hash, raw_text, collected_at)
            VALUES(?, ?, ?, ?, ?, ?)
            ON CONFLICT(url) DO UPDATE SET
                title=excluded.title,
                content_hash=excluded.content_hash,
                raw_text=excluded.raw_text,
                collected_at=excluded.collected_at
            """,
            (source, url, title, content_hash, raw_text, collected_at),
        )

    def insert_entity(
        self,
        entity_type: str,
        entity_value: str,
        normalized_value: str,
        source: str = "",
        confidence: float = 1.0,
    ) -> None:
        self.execute(
            """
            INSERT OR IGNORE INTO entities(entity_type, entity_value, normalized_value, source, confidence)
            VALUES(?, ?, ?, ?, ?)
            """,
            (entity_type, entity_value, normalized_value, source, confidence),
        )

    def insert_relation(
        self,
        entity_a: str,
        entity_b: str,
        relation_type: str,
        weight: float = 1.0,
        source: str = "",
    ) -> None:
        a, b = sorted((entity_a, entity_b))
        self.execute(
            """
            INSERT OR IGNORE INTO relations(entity_a, entity_b, relation_type, weight, source)
            VALUES(?, ?, ?, ?, ?)
            """,
            (a, b, relation_type, weight, source),
        )

    def insert_scraper_run(
        self,
        scraper: str,
        status: str,
        records: int,
        error: str | None,
        started_at: str,
        finished_at: str,
    ) -> None:
        self.execute(
            """
            INSERT INTO scraper_runs(scraper, status, records, error, started_at, finished_at)
            VALUES(?, ?, ?, ?, ?, ?)
            """,
            (scraper, status, records, error, started_at, finished_at),
        )

    def dataframe(self, sql: str, params: Sequence[Any] = ()) -> pd.DataFrame:
        with self._lock:
            return pd.read_sql_query(sql, self.conn, params=params)

    def health_check(self) -> bool:
        row = self.execute("SELECT 1 AS ok").fetchone()
        return bool(row and row["ok"] == 1)
