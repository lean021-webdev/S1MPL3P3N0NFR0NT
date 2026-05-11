from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import networkx as nx
import pandas as pd

import config
from analysis.anomaly_detection import detect_anomalies
from analysis.clustering import simple_clusters
from analysis.entity_correlation import entity_index
from analysis.graph_analysis import build_graph, build_relations
from analysis.spending_analysis import suspicious_spending
from analysis.temporal_analysis import build_timeline
from core.filesystem import atomic_write_text, copy_if_exists, ensure_dir
from parsers.normalization import strip_html, utc_now_iso


@dataclass(slots=True)
class ExportResult:
    export_dir: Path
    summary: dict[str, Any]


class InvestigationExporter:
    def __init__(self, base_dir: Path | None = None):
        self.base_dir = Path(base_dir or config.EXPORTS_DIR)

    def create_run_dir(self) -> Path:
        stamp = utc_now_iso().replace("-", "_").replace(":", "").replace("T", "_").replace("Z", "")
        run_dir = self.base_dir / f"investigacao_{stamp}"
        for subdir in ("html", "pdfs", "json_brutos", "imagens", "graficos", "logs"):
            ensure_dir(run_dir / subdir)
        return run_dir

    def export(
        self,
        records: pd.DataFrame,
        entities: pd.DataFrame,
        target: str | None = None,
        scraper_runs: list[dict[str, Any]] | None = None,
    ) -> ExportResult:
        run_dir = self.create_run_dir()
        clean_records = self._clean_records(records)
        clean_entities = self._clean_entities(entities)
        runs_frame = pd.DataFrame(scraper_runs or [])
        relations = build_relations(clean_entities)
        timeline = build_timeline(clean_records)
        anomalies = detect_anomalies(clean_records, clean_entities)
        spending = suspicious_spending(clean_records)
        clusters = simple_clusters(clean_entities)
        entity_summary = entity_index(clean_entities)

        graph = build_graph(relations)
        nx.write_gexf(graph, run_dir / "graficos" / "network.gexf")

        outputs = {
            "resumo_geral": self._summary_frame(clean_records, clean_entities, anomalies, target, runs_frame),
            "entidades_correlacionadas": relations,
            "timeline_eventos": timeline,
            "anomalias_detectadas": anomalies,
            "gastos_suspeitos": spending,
            "licitacoes": self._filter_records(clean_records, "licit"),
            "contratos": self._filter_records(clean_records, "contrat"),
            "pessoas": clean_entities[clean_entities["entity_type"].isin(["cpf", "termo_relevante"])]
            if not clean_entities.empty
            else clean_entities,
            "empresas": clean_entities[clean_entities["entity_type"].isin(["cnpj"])]
            if not clean_entities.empty
            else clean_entities,
            "redes_sociais": pd.DataFrame(columns=["source", "url", "title", "profile"]),
            "fontes_coletadas": self._sources_frame(clean_records, runs_frame),
            "urls_visitadas": clean_records.reindex(columns=["source", "url", "title", "collected_at"]),
        }

        for name, frame in outputs.items():
            self._write_csv(run_dir / f"{name}.csv", frame)

        summary = outputs["resumo_geral"].iloc[0].to_dict()
        evidences = {
            "metadata": {"target": target, "generated_at": utc_now_iso(), "schema_version": "1.0"},
            "summary": summary,
            "records": clean_records.to_dict("records"),
            "scraper_runs": runs_frame.to_dict("records"),
            "entities": entity_summary.to_dict("records"),
            "relations": relations.to_dict("records"),
            "clusters": clusters.to_dict("records"),
        }
        self._write_json(run_dir / "resumo_geral.json", {"metadata": evidences["metadata"], "summary": summary})
        self._write_json(run_dir / "evidencias.json", evidences)

        self._copy_assets(clean_records, run_dir)
        self._copy_logs(run_dir)
        self._write_pdf(run_dir / "relatorio_final.pdf", summary, clean_entities, relations, anomalies, timeline)
        return ExportResult(run_dir, summary)

    def _clean_records(self, records: pd.DataFrame) -> pd.DataFrame:
        if records.empty:
            return pd.DataFrame(
                columns=["source", "url", "title", "content", "record_type", "collected_at", "content_hash"]
            )
        frame = records.copy()
        for column in frame.columns:
            if frame[column].dtype == object:
                frame[column] = frame[column].map(strip_html)
        frame["collected_at"] = pd.to_datetime(frame.get("collected_at"), utc=True, errors="coerce").dt.strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        )
        frame["collected_at"] = frame["collected_at"].fillna(utc_now_iso())
        return frame.drop_duplicates(subset=[col for col in ["source", "url", "content_hash"] if col in frame.columns])

    def _clean_entities(self, entities: pd.DataFrame) -> pd.DataFrame:
        if entities.empty:
            return pd.DataFrame(columns=["entity_type", "entity_value", "normalized_value", "source", "confidence"])
        frame = entities.copy()
        for column in frame.columns:
            if frame[column].dtype == object:
                frame[column] = frame[column].map(strip_html)
        return frame.drop_duplicates(subset=["entity_type", "normalized_value", "source"])

    def _write_csv(self, path: Path, frame: pd.DataFrame) -> None:
        ensure_dir(path.parent)
        frame.to_csv(path, index=False, encoding="utf-8-sig", sep=config.CSV_DELIMITER, quoting=csv.QUOTE_MINIMAL)

    def _write_json(self, path: Path, payload: dict[str, Any]) -> None:
        atomic_write_text(path, json.dumps(payload, ensure_ascii=False, indent=2, default=str))

    def _summary_frame(
        self,
        records: pd.DataFrame,
        entities: pd.DataFrame,
        anomalies: pd.DataFrame,
        target: str | None,
        scraper_runs: pd.DataFrame,
    ) -> pd.DataFrame:
        total_sources = int(len(scraper_runs)) if not scraper_runs.empty else int(records["source"].nunique()) if "source" in records and not records.empty else 0
        failed_sources = int((scraper_runs["status"] == "failed").sum()) if "status" in scraper_runs else 0
        return pd.DataFrame(
            [
                {
                    "generated_at": utc_now_iso(),
                    "target": target or "",
                    "total_registros": int(len(records)),
                    "total_entidades": int(len(entities)),
                    "total_fontes": total_sources,
                    "total_falhas_coleta": failed_sources,
                    "total_anomalias": int(len(anomalies)),
                }
            ]
        )

    def _sources_frame(self, records: pd.DataFrame, scraper_runs: pd.DataFrame | None = None) -> pd.DataFrame:
        if scraper_runs is not None and not scraper_runs.empty:
            return scraper_runs.reindex(
                columns=["source", "status", "registros", "error", "started_at", "finished_at"]
            ).fillna("")
        if records.empty or "source" not in records:
            return pd.DataFrame(columns=["source", "status", "registros", "error", "started_at", "finished_at"])
        frame = records.groupby("source").size().reset_index(name="registros")
        frame["status"] = "ok"
        frame["error"] = ""
        frame["started_at"] = ""
        frame["finished_at"] = ""
        return frame.reindex(columns=["source", "status", "registros", "error", "started_at", "finished_at"])

    def _filter_records(self, records: pd.DataFrame, needle: str) -> pd.DataFrame:
        if records.empty:
            return records
        mask = records.astype(str).apply(lambda row: row.str.casefold().str.contains(needle, regex=False).any(), axis=1)
        return records[mask]

    def _copy_assets(self, records: pd.DataFrame, run_dir: Path) -> None:
        if records.empty:
            return
        for value in records.get("meta_pdf", pd.Series(dtype=str)).dropna().astype(str):
            copy_if_exists(Path(value), run_dir / "pdfs" / Path(value).name)

    def _copy_logs(self, run_dir: Path) -> None:
        log_file = config.LOG_DIR / "tecdados.log"
        copy_if_exists(log_file, run_dir / "logs" / "tecdados.log")

    def _write_pdf(
        self,
        path: Path,
        summary: dict[str, Any],
        entities: pd.DataFrame,
        relations: pd.DataFrame,
        anomalies: pd.DataFrame,
        timeline: pd.DataFrame,
    ) -> None:
        lines = [
            "TecDados OSINT - Relatorio Final",
            f"Gerado em: {summary.get('generated_at', utc_now_iso())}",
            f"Alvo: {summary.get('target', '')}",
            f"Registros: {summary.get('total_registros', 0)}",
            f"Entidades: {summary.get('total_entidades', 0)}",
            f"Correlacoes: {len(relations)}",
            f"Anomalias: {len(anomalies)}",
            f"Eventos na timeline: {len(timeline)}",
            "",
            "Principais entidades:",
        ]
        for _, row in entities.head(20).iterrows():
            lines.append(f"- {row.get('entity_type', '')}: {row.get('entity_value', '')} ({row.get('source', '')})")
        self._minimal_pdf(path, lines)

    def _minimal_pdf(self, path: Path, lines: list[str]) -> None:
        ensure_dir(path.parent)
        escaped = [line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for line in lines[:45]]
        text_ops = ["BT", "/F1 11 Tf", "50 790 Td"]
        for index, line in enumerate(escaped):
            if index:
                text_ops.append("0 -16 Td")
            text_ops.append(f"({line}) Tj")
        text_ops.append("ET")
        stream = "\n".join(text_ops).encode("latin-1", errors="replace")
        objects = [
            b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
            b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
            b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
            b"5 0 obj << /Length " + str(len(stream)).encode() + b" >> stream\n" + stream + b"\nendstream endobj\n",
        ]
        content = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for obj in objects:
            offsets.append(len(content))
            content.extend(obj)
        xref = len(content)
        content.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
        for offset in offsets[1:]:
            content.extend(f"{offset:010d} 00000 n \n".encode())
        content.extend(f"trailer << /Root 1 0 R /Size {len(objects) + 1} >>\nstartxref\n{xref}\n%%EOF\n".encode())
        path.write_bytes(bytes(content))
