"""ClickHouse batch loader via clickhouse-connect for OLAP production deployments."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import polars as pl


def _get_clickhouse_client():
    import clickhouse_connect

    return clickhouse_connect.get_client(
        host=os.getenv("CLICKHOUSE_HOST", "localhost"),
        port=int(os.getenv("CLICKHOUSE_PORT", "8123")),
        username=os.getenv("CLICKHOUSE_USER", "cognistream"),
        password=os.getenv("CLICKHOUSE_PASSWORD", "cognistream_dev"),
        database=os.getenv("CLICKHOUSE_DATABASE", "cognistream"),
    )


def ensure_clickhouse_schema(schema_sql_path: Path | None = None) -> None:
    """Execute DDL statements from clickhouse/init/01_schema.sql idempotently."""
    client = _get_clickhouse_client()
    sql_path = schema_sql_path or Path(__file__).resolve().parents[2] / "clickhouse" / "init" / "01_schema.sql"
    sql_text = sql_path.read_text(encoding="utf-8")
    for stmt in [s.strip() for s in sql_text.split(";") if s.strip()]:
        client.command(stmt)


def load_to_clickhouse(
    events_df: pl.DataFrame,
    flow_blocks_df: pl.DataFrame,
    interruptions_df: pl.DataFrame,
) -> dict[str, int]:
    """Batch-insert Polars DataFrames into ClickHouse MergeTree tables."""
    client = _get_clickhouse_client()
    ensure_clickhouse_schema()

    events_cols = [
        "event_id",
        "timestamp",
        "team_id",
        "team_name",
        "developer_id",
        "developer_name",
        "source",
        "event_type",
        "category",
        "severity",
        "duration_mins",
        "is_automated",
        "channel_or_repo",
        "summary",
        "lines_changed",
        "metadata_json",
    ]
    ch_events = events_df.select(events_cols).with_columns(pl.col("is_automated").cast(pl.UInt8))

    flow_cols = [
        "block_id",
        "team_id",
        "team_name",
        "developer_id",
        "developer_name",
        "block_date",
        "start_time",
        "end_time",
        "duration_mins",
        "is_deep_flow",
        "is_peak_window",
        "interrupted_by",
        "interruption_event_id",
        "recovery_tax_mins",
        "cognitive_load_score",
        "primary_repo",
    ]
    ch_flow = flow_blocks_df.select(flow_cols)

    int_cols = [
        "interruption_id",
        "timestamp",
        "event_date",
        "hour_of_day",
        "team_id",
        "developer_id",
        "trigger_source",
        "is_automated",
        "in_peak_flow",
        "prior_streak_mins",
        "lost_flow_mins",
        "recovery_tax_mins",
        "channel_or_repo",
        "summary",
    ]
    ch_ints = interruptions_df.select(int_cols)

    if ch_events.height > 0:
        client.insert("raw_events", ch_events.rows(), column_names=events_cols)
    if ch_flow.height > 0:
        client.insert("flow_blocks", ch_flow.rows(), column_names=flow_cols)
    if ch_ints.height > 0:
        client.insert("interruption_events", ch_ints.rows(), column_names=int_cols)

    return {
        "raw_events": ch_events.height,
        "flow_blocks": ch_flow.height,
        "interruption_events": ch_ints.height,
    }
