from __future__ import annotations

import argparse
import json
import signal
import sys
from collections.abc import Iterable
from pathlib import Path

import pandas as pd

import config
from analysis.graph_analysis import build_relations
from core.filesystem import ensure_dir
from core.logger import setup_logger
from database.db import Database
from exports.exporter import InvestigationExporter
from parsers.entity_extractor import extract_entities
from parsers.normalization import strip_html, utc_now_iso
from scrapers.camara import CamaraScraper
from scrapers.diario_oficial import DiarioScraper
from scrapers.transparencia import TransparenciaScraper

STOP_REQUESTED = False


def _handle_shutdown(_signum: int, _frame: object) -> None:
    global STOP_REQUESTED
    STOP_REQUESTED = True


def ensure_dirs() -> None:
    for path in [
        config.DATA_DIR,
        config.CACHE_DIR,
        config.HTML_DIR,
        config.PDF_DIR,
        config.JSON_DIR,
        config.TMP_DIR,
        config.EXPORTS_DIR,
        config.LOG_DIR,
    ]:
        ensure_dir(Path(path))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Pipeline OSINT TecDados: coleta, normaliza, correlaciona, analisa e exporta."
    )
    parser.add_argument("--target", "-t", default="", help="Nome, empresa, CNPJ, tema ou palavra-chave a investigar.")
    parser.add_argument("--no-network", action="store_true", help="Executa sem chamadas HTTP, útil para validar exportação local.")
    return parser.parse_args(argv)


def _dataframes(result: object) -> Iterable[pd.DataFrame]:
    if isinstance(result, pd.DataFrame):
        yield result
    elif isinstance(result, list):
        for item in result:
            if isinstance(item, pd.DataFrame):
                yield item


def _normalize_frame(frame: pd.DataFrame, source: str) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame(
            columns=["source", "url", "title", "content", "record_type", "collected_at", "content_hash"]
        )
    output = frame.copy()
    output["source"] = output.get("source", source)
    output["url"] = output.get("url", "")
    output["title"] = output.get("title", output.astype(str).agg(" | ".join, axis=1).str[:180])
    output["content"] = output.get("content", output.astype(str).agg(" | ".join, axis=1))
    output["record_type"] = output.get("record_type", "record")
    output["collected_at"] = output.get("collected_at", utc_now_iso())
    if "content_hash" not in output:
        output["content_hash"] = (
            output.astype(str)
            .agg("|".join, axis=1)
            .map(lambda value: __import__("hashlib").sha256(value.encode("utf-8")).hexdigest())
        )
    for column in ("title", "content"):
        output[column] = output[column].map(strip_html)
    return output


def run_pipeline(target: str = "", no_network: bool = False) -> Path:
    ensure_dirs()
    logger = setup_logger("tecdados")
    db = Database(config.DB_PATH)
    db.init_schema(config.BASE_DIR / "database" / "schema.sql")

    scrapers = [] if no_network else [TransparenciaScraper(), CamaraScraper(), DiarioScraper()]
    all_records: list[pd.DataFrame] = []
    all_entities: list[dict[str, object]] = []
    scraper_runs: list[dict[str, object]] = []

    try:
        for scraper in scrapers:
            if STOP_REQUESTED:
                logger.warning("shutdown_requested_before_scraper", extra={"scraper": scraper.name})
                break
            started_at = utc_now_iso()
            records_count = 0
            error: str | None = None
            try:
                logger.info("scraper_start", extra={"scraper": scraper.name})
                result = scraper.scrape(target=target or None)
                for frame in _dataframes(result):
                    normalized = _normalize_frame(frame, scraper.name)
                    records_count += len(normalized)
                    all_records.append(normalized)
                    _persist_records(db, normalized, all_entities)
                logger.info("scraper_finished", extra={"scraper": scraper.name})
            except Exception as exc:
                error = repr(exc)
                logger.exception("scraper_failed", extra={"scraper": scraper.name})
            finally:
                finished_at = utc_now_iso()
                scraper.close()
                db.insert_scraper_run(
                    scraper.name, "failed" if error else "ok", records_count, error, started_at, finished_at
                )
                scraper_runs.append(
                    {
                        "source": scraper.name,
                        "status": "failed" if error else "ok",
                        "registros": records_count,
                        "error": error or "",
                        "started_at": started_at,
                        "finished_at": finished_at,
                    }
                )

        records = pd.concat(all_records, ignore_index=True) if all_records else pd.DataFrame()
        entities = pd.DataFrame(all_entities).drop_duplicates() if all_entities else pd.DataFrame()
        relations = build_relations(entities)
        for _, row in relations.iterrows():
            db.insert_relation(
                str(row.get("entity_a", "")),
                str(row.get("entity_b", "")),
                str(row.get("relation_type", "")),
                float(row.get("weight", 1.0)),
                str(row.get("source", "")),
            )

        export_result = InvestigationExporter().export(records, entities, target or None, scraper_runs=scraper_runs)
        logger.info("pipeline_finished", extra={"endpoint": str(export_result.export_dir)})
        return export_result.export_dir
    finally:
        db.close()


def _persist_records(db: Database, records: pd.DataFrame, all_entities: list[dict[str, object]]) -> None:
    for _, row in records.iterrows():
        raw = json.dumps(row.to_dict(), ensure_ascii=False, default=str)
        source = str(row.get("source", ""))
        db.insert_document(
            source=source,
            url=str(row.get("url", "")) or f"urn:{source}:{row.get('content_hash', '')}",
            title=str(row.get("title", source)),
            content_hash=str(row.get("content_hash", "")),
            raw_text=raw,
            collected_at=str(row.get("collected_at", utc_now_iso())),
        )
        for entity in extract_entities(raw, source=source):
            db.insert_entity(
                str(entity["entity_type"]),
                str(entity["entity_value"]),
                str(entity["normalized_value"]),
                str(entity.get("source", source)),
                float(entity.get("confidence", 1.0)),
            )
            all_entities.append(entity)


def main(argv: list[str] | None = None) -> int:
    signal.signal(signal.SIGINT, _handle_shutdown)
    signal.signal(signal.SIGTERM, _handle_shutdown)
    args = parse_args(argv)
    export_dir = run_pipeline(target=args.target, no_network=args.no_network)
    print(f"Execucao finalizada. Pasta exportada: {export_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
