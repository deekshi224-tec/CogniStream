"""Local Parquet + metadata OLAP store for zero-dependency Polars execution."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import polars as pl

from pipeline.config import PROCESSED_DIR, RAW_DIR


def save_raw_payloads(source_map: dict[str, list[dict[str, Any]]], raw_dir: Path | None = None) -> dict[str, str]:
    """Persist extracted JSON payloads per source API (mirrors S3/staging landing zone)."""
    target_dir = raw_dir or RAW_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}
    for source, records in source_map.items():
        path = target_dir / f"{source}_events.json"
        path.write_text(json.dumps(records, indent=2), encoding="utf-8")
        written[source] = str(path)
    return written


def load_to_local_store(
    events_df: pl.DataFrame,
    flow_blocks_df: pl.DataFrame,
    interruptions_df: pl.DataFrame,
    run_meta: dict[str, Any],
    processed_dir: Path | None = None,
) -> dict[str, Any]:
    """Write columnar Parquet tables and pipeline audit metadata."""
    target_dir = processed_dir or PROCESSED_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    events_path = target_dir / "raw_events.parquet"
    flow_path = target_dir / "flow_blocks.parquet"
    interrupts_path = target_dir / "interruption_events.parquet"
    meta_path = target_dir / "pipeline_runs.json"

    events_df.write_parquet(events_path)
    flow_blocks_df.write_parquet(flow_path)
    interruptions_df.write_parquet(interrupts_path)

    history: list[dict[str, Any]] = []
    if meta_path.exists():
        try:
            history = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            history = []

    run_record = {
        **run_meta,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "tables": {
            "raw_events": events_df.height,
            "flow_blocks": flow_blocks_df.height,
            "interruption_events": interruptions_df.height,
        },
    }
    history.insert(0, run_record)
    meta_path.write_text(json.dumps(history[:25], indent=2), encoding="utf-8")

    return run_record
