from __future__ import annotations

import re
from collections.abc import Mapping

import pandas as pd

_MONEY_RE = re.compile(r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2})")


def _parse_brl(value: object) -> float | None:
    if isinstance(value, Mapping):
        text = " ".join(str(item) for item in value.values())
    else:
        text = str(value)
    match = _MONEY_RE.search(text)
    if not match:
        return None
    amount = match.group(1).replace(".", "").replace(",", ".")
    try:
        return float(amount)
    except ValueError:
        return None


def suspicious_spending(records: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    if records.empty:
        return pd.DataFrame(columns=["source", "url", "title", "valor_estimado", "motivo"])
    for _, row in records.iterrows():
        amount = _parse_brl(row.to_dict())
        if amount is not None and amount >= 100000:
            rows.append(
                {
                    "source": row.get("source", ""),
                    "url": row.get("url", ""),
                    "title": row.get("title", ""),
                    "valor_estimado": amount,
                    "motivo": "valor_alto_detectado",
                }
            )
    return pd.DataFrame(rows, columns=["source", "url", "title", "valor_estimado", "motivo"])
