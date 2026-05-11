from __future__ import annotations

import pandas as pd


def build_timeline(records: pd.DataFrame) -> pd.DataFrame:
    columns = ["timestamp", "source", "title", "url", "event_type"]
    if records.empty:
        return pd.DataFrame(columns=columns)
    frame = records.copy()
    frame["timestamp"] = pd.to_datetime(frame.get("collected_at"), utc=True, errors="coerce").dt.strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    frame["event_type"] = frame.get("record_type", "coleta")
    return frame.reindex(columns=columns).dropna(subset=["timestamp"]).drop_duplicates()
