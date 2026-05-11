from __future__ import annotations

import pandas as pd


def simple_clusters(entities: pd.DataFrame) -> pd.DataFrame:
    if entities.empty:
        return pd.DataFrame(columns=["cluster_id", "entity", "entity_type", "source"])
    frame = entities.copy()
    frame["cluster_id"] = frame["normalized_value"].astype(str).str[:4].fillna("")
    return (
        frame.rename(columns={"normalized_value": "entity"})
        .reindex(columns=["cluster_id", "entity", "entity_type", "source"])
        .drop_duplicates()
    )
