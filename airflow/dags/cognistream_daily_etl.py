"""Apache Airflow DAG: CogniStream Daily Developer Flow-State & Cognitive Load ETL."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator

STAGING_DIR = Path("/opt/airflow/data/staging")
LOOKBACK_DAYS = 14


def _extract_to_staging(source: str, extractor_fn_name: str, **context) -> str:
    from pipeline import extractors

    STAGING_DIR.mkdir(parents=True, exist_ok=True)
    fn = getattr(extractors, extractor_fn_name)
    records = fn(lookback_days=LOOKBACK_DAYS)
    out_file = STAGING_DIR / f"{source}_{context['ds_nodash']}.json"
    out_file.write_text(json.dumps(records), encoding="utf-8")
    return str(out_file)


def _polars_transform_and_load(**context) -> dict:
    from pipeline.loaders.clickhouse_loader import load_to_clickhouse
    from pipeline.loaders.local_loader import load_to_local_store
    from pipeline.transforms import clean_raw_events, compute_flow_and_interruptions

    ds_nodash = context["ds_nodash"]
    all_raw = []
    for source in ["github", "slack", "jira", "ide"]:
        in_file = STAGING_DIR / f"{source}_{ds_nodash}.json"
        if in_file.exists():
            all_raw.extend(json.loads(in_file.read_text(encoding="utf-8")))

    events_df = clean_raw_events(all_raw)
    analytics = compute_flow_and_interruptions(events_df)

    load_to_clickhouse(events_df, analytics.flow_blocks_df, analytics.interruptions_df)
    return load_to_local_store(
        events_df,
        analytics.flow_blocks_df,
        analytics.interruptions_df,
        {
            "run_id": context["run_id"],
            "dag_id": context["dag"].dag_id,
            "trigger": "airflow_schedule",
            "backend": "clickhouse",
            "lookback_days": LOOKBACK_DAYS,
            "status": "success",
            "duration_ms": 0.0,
        },
    )


default_args = {
    "owner": "cognistream-data-eng",
    "depends_on_past": False,
    "email_on_failure": False,
    "retries": 2,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="cognistream_daily_cognitive_flow_etl",
    default_args=default_args,
    description="Extract GitHub, Slack, Jira, VSCode telemetry -> Polars Flow-State Engine -> ClickHouse OLAP",
    schedule="@daily",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["cognistream", "polars", "clickhouse", "developer-experience"],
) as dag:
    t_github = PythonOperator(
        task_id="extract_github_events",
        python_callable=_extract_to_staging,
        op_kwargs={"source": "github", "extractor_fn_name": "extract_github_events"},
    )
    t_slack = PythonOperator(
        task_id="extract_slack_events",
        python_callable=_extract_to_staging,
        op_kwargs={"source": "slack", "extractor_fn_name": "extract_slack_events"},
    )
    t_jira = PythonOperator(
        task_id="extract_jira_events",
        python_callable=_extract_to_staging,
        op_kwargs={"source": "jira", "extractor_fn_name": "extract_jira_events"},
    )
    t_ide = PythonOperator(
        task_id="extract_ide_activity",
        python_callable=_extract_to_staging,
        op_kwargs={"source": "ide", "extractor_fn_name": "extract_ide_events"},
    )
    t_transform_load = PythonOperator(
        task_id="polars_flow_calc_and_clickhouse_load",
        python_callable=_polars_transform_and_load,
    )

    [t_github, t_slack, t_jira, t_ide] >> t_transform_load
