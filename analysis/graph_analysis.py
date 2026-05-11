from __future__ import annotations

from itertools import combinations
from typing import Any

import networkx as nx
import pandas as pd


def build_relations(entities: pd.DataFrame) -> pd.DataFrame:
    if entities.empty or "source" not in entities:
        return pd.DataFrame(columns=["entity_a", "entity_b", "relation_type", "weight", "source"])

    rows: list[dict[str, Any]] = []
    for source, group in entities.groupby("source", dropna=False):
        values = sorted(set(group["normalized_value"].dropna().astype(str)))
        for a, b in combinations(values[:50], 2):
            rows.append(
                {"entity_a": a, "entity_b": b, "relation_type": "coocorrencia_fonte", "weight": 1.0, "source": source}
            )
    return (
        pd.DataFrame(rows).drop_duplicates()
        if rows
        else pd.DataFrame(columns=["entity_a", "entity_b", "relation_type", "weight", "source"])
    )


def build_graph(relations: list[dict[str, Any]] | pd.DataFrame) -> nx.Graph:
    graph = nx.Graph()
    rows = relations.to_dict("records") if isinstance(relations, pd.DataFrame) else relations
    for rel in rows:
        a = str(rel.get("entity_a", ""))
        b = str(rel.get("entity_b", ""))
        if not a or not b or a == b:
            continue
        graph.add_edge(a, b, relation=rel.get("relation_type", ""), weight=float(rel.get("weight", 1.0)))
    return graph
