from __future__ import annotations

import pandas as pd


def detect_anomalies(records: pd.DataFrame, entities: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    if not records.empty and "url" in records:
        duplicated_urls = records[records["url"].duplicated(keep=False)]
        for _, row in duplicated_urls.iterrows():
            rows.append(
                {
                    "tipo": "url_duplicada",
                    "score": 0.6,
                    "descricao": row.get("url", ""),
                    "source": row.get("source", ""),
                }
            )
    if not entities.empty and "normalized_value" in entities:
        counts = entities["normalized_value"].value_counts()
        for value, count in counts[counts >= 3].items():
            rows.append(
                {"tipo": "entidade_recorrente", "score": min(1.0, count / 10), "descricao": value, "source": "multi"}
            )
    return pd.DataFrame(rows, columns=["tipo", "score", "descricao", "source"])
