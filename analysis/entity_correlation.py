from __future__ import annotations

import pandas as pd


def entity_index(entities: pd.DataFrame) -> pd.DataFrame:
    columns = ["entity_type", "entity_value", "normalized_value", "source", "confidence", "ocorrencias"]
    if entities.empty:
        return pd.DataFrame(columns=columns)
    group_cols = ["entity_type", "entity_value", "normalized_value", "source", "confidence"]
    return entities.groupby(group_cols, dropna=False).size().reset_index(name="ocorrencias").reindex(columns=columns)
