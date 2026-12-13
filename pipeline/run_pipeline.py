"""End-to-end CogniStream ETL pipeline runner (Extract -> Polars Transform -> Load)."""

from __future__ import annotations

import os
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from pipeline.config import LOOKBACK_DAYS
from pipeline.extractors import (
    extract_github_events,
    extract_ide_events,
    extract_jira_events,
    extract_slack_events,
)
from pipeline.loaders.clickhouse_loader import load_to_clickhouse
from pipeline.loaders.local_loader import load_to_local_store, save_raw_payloads
from pipeline.transforms import clean_raw_events, compute_flow_and_interruptions


def run_etl_pipeline(
    lookback_days: int = LOOKBACK_DAYS,
    backend: str | None = None,
    trigger: str = "manual",
) -> dict[str, Any]:
    """Execute full CogniStream orchestration DAG stages and return run audit metadata."""
    t0 = time.perf_counter()
    run_id = f"cognistream-{datetime.now(timezone.utc):%Y%m%dT%H%M%SZ}-{uuid.uuid4().hex[:6]}"
    target_backend = (backend or os.getenv("COGNISTREAM_BACKEND", "local")).lower()

    tasks_log: list[dict[str, Any]] = []

    def _run_stage(task_id: str, fn, *args, **kwargs):
        s0 = time.perf_counter()
        result = fn(*args, **kwargs)
        tasks_log.append(
            {
                "task_id": task_id,
                "status": "success",
                "duration_ms": round((time.perf_counter() - s0) * 1000, 1),
            }
        )
        return result

    # 1. Extract API event streams
    github_events = _run_stage("extract_github_events", extract_github_events, lookback_days=lookback_days)
    slack_events = _run_stage("extract_slack_events", extract_slack_events, lookback_days=lookback_days)
    jira_events = _run_stage("extract_jira_events", extract_jira_events, lookback_days=lookback_days)
    ide_events = _run_stage("extract_ide_activity", extract_ide_events, lookback_days=lookback_days)

    save_raw_payloads(
        {
            "github": github_events,
            "slack": slack_events,
            "jira": jira_events,
            "ide": ide_events,
        }
    )

    all_raw = github_events + slack_events + jira_events + ide_events

    # 2. Polars clean & normalize
    events_df = _run_stage("polars_clean_and_normalize", clean_raw_events, all_raw)

    # 3. Polars Flow-State & Context-Switching Tax computation
    analytics = _run_stage("polars_flow_state_engine", compute_flow_and_interruptions, events_df)

    # 4. Load into target OLAP store (always write local Parquet cache; optionally push to ClickHouse)
    if target_backend == "clickhouse":
        _run_stage(
            "load_to_clickhouse",
            load_to_clickhouse,
            events_df,
            analytics.flow_blocks_df,
            analytics.interruptions_df,
        )

    run_meta = {
        "run_id": run_id,
        "dag_id": "cognistream_daily_cognitive_flow_etl",
        "trigger": trigger,
        "backend": target_backend,
        "lookback_days": lookback_days,
        "status": "success",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
        "extracted_counts": {
            "github": len(github_events),
            "slack": len(slack_events),
            "jira": len(jira_events),
            "ide": len(ide_events),
        },
        "tasks": tasks_log,
    }
    return load_to_local_store(
        events_df,
        analytics.flow_blocks_df,
        analytics.interruptions_df,
        run_meta,
    )


if __name__ == "__main__":
    summary = run_etl_pipeline(trigger="cli")
    print(f"Pipeline completed: {summary['run_id']} ({summary['duration_ms']} ms) -> {summary['tables']}")
