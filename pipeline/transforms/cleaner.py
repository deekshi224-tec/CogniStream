"""Polars-based data cleaning, schema normalization, and deduplication."""

from __future__ import annotations

import json
from typing import Any

import polars as pl

RAW_EVENT_SCHEMA = {
    "event_id": pl.String,
    "timestamp": pl.String,
    "team_id": pl.String,
    "team_name": pl.String,
    "developer_id": pl.String,
    "developer_name": pl.String,
    "source": pl.String,
    "event_type": pl.String,
    "category": pl.String,
    "severity": pl.String,
    "duration_mins": pl.Float64,
    "is_automated": pl.Boolean,
    "channel_or_repo": pl.String,
    "summary": pl.String,
    "lines_changed": pl.Int64,
    "metadata_json": pl.String,
}


def clean_raw_events(records: list[dict[str, Any]]) -> pl.DataFrame:
    """Normalize heterogeneous API payloads into a clean, typed, deduplicated Polars DataFrame."""
    if not records:
        return pl.DataFrame(
            schema={
                **RAW_EVENT_SCHEMA,
                "timestamp": pl.Datetime("ms", "UTC"),
                "event_date": pl.Date,
                "hour_of_day": pl.Int8,
            }
        )

    normalized: list[dict[str, Any]] = []
    for rec in records:
        meta = rec.get("metadata")
        normalized.append(
            {
                "event_id": str(rec["event_id"]),
                "timestamp": str(rec["timestamp"]),
                "team_id": str(rec["team_id"]),
                "team_name": str(rec["team_name"]),
                "developer_id": str(rec["developer_id"]),
                "developer_name": str(rec["developer_name"]),
                "source": str(rec["source"]).lower(),
                "event_type": str(rec["event_type"]),
                "category": str(rec["category"]),
                "severity": str(rec.get("severity", "none")).lower(),
                "duration_mins": float(rec.get("duration_mins") or 0.0),
                "is_automated": bool(rec.get("is_automated", False)),
                "channel_or_repo": str(rec.get("channel_or_repo") or ""),
                "summary": str(rec.get("summary") or ""),
                "lines_changed": int(rec.get("lines_changed") or 0),
                "metadata_json": json.dumps(meta) if isinstance(meta, dict) else str(meta or "{}"),
            }
        )

    df = pl.DataFrame(normalized, schema=RAW_EVENT_SCHEMA)

    return (
        df.drop_nulls(subset=["event_id", "timestamp", "developer_id", "team_id"])
        .unique(subset=["event_id"], keep="last")
        .with_columns(
            pl.col("timestamp")
            .str.to_datetime(time_zone="UTC", strict=False)
            .dt.cast_time_unit("ms")
            .alias("timestamp")
        )
        .drop_nulls(subset=["timestamp"])
        .with_columns(
            pl.col("timestamp").dt.date().alias("event_date"),
            pl.col("timestamp").dt.hour().cast(pl.Int8).alias("hour_of_day"),
            pl.col("duration_mins").clip(lower_bound=0.0),
            pl.col("lines_changed").clip(lower_bound=0),
        )
        .sort(["team_id", "developer_id", "timestamp", "event_id"])
    )
