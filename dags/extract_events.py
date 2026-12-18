"""
CogniStream Event Extraction DAG
Daily extraction of GitHub, Slack, and IDE events into the data lake.
"""
from datetime import datetime, timedelta
from typing import Any

# Airflow imports (will work when Airflow is installed)
try:
    from airflow import DAG
    from airflow.operators.python import PythonOperator
    from airflow.utils.dates import days_ago
    AIRFLOW_AVAILABLE = True
except ImportError:
    AIRFLOW_AVAILABLE = False
    # Mock classes for local development
    class DAG:
        def __init__(self, *args, **kwargs): pass
        def __enter__(self): return self
        def __exit__(self, *args): pass

    class PythonOperator:
        def __init__(self, *args, **kwargs): pass

    def days_ago(n): return datetime.now() - timedelta(days=n)


from config.settings import get_settings

settings = get_settings()

default_args = {
    "owner": settings.airflow.default_args.owner,
    "depends_on_past": settings.airflow.default_args.depends_on_past,
    "start_date": datetime.fromisoformat(settings.airflow.default_args.start_date),
    "retries": settings.airflow.default_args.retries,
    "retry_delay": timedelta(minutes=settings.airflow.default_args.retry_delay_minutes),
}

dag = DAG(
    "cognistream_extract_events",
    default_args=default_args,
    description="Extract events from GitHub, Slack, and IDE APIs",
    schedule_interval=settings.extraction.cron,
    catchup=False,
    max_active_runs=1,
    tags=["cognistream", "extraction", "daily"],
)


def extract_github_events(**context) -> dict[str, Any]:
    """Extract GitHub events and store in database."""
    from extractors.github_extractor import GitHubExtractor
    from storage.database import get_database

    db = get_database()
    last_cursor = db.get_last_cursor("github")

    with GitHubExtractor() as extractor:
        df = extractor.extract_incremental(
            last_cursor=datetime.fromisoformat(last_cursor) if last_cursor else None
        )

    if not df.is_empty():
        inserted = db.insert_dataframe("github_events", df)
        new_cursor = df["created_at"].max()
        db.set_last_cursor("github", new_cursor.isoformat(), len(df))
        return {"source": "github", "extracted": len(df), "inserted": inserted, "cursor": new_cursor.isoformat()}
    return {"source": "github", "extracted": 0, "inserted": 0}


def extract_slack_messages(**context) -> dict[str, Any]:
    """Extract Slack messages and store in database."""
    from extractors.slack_extractor import SlackExtractor
    from storage.database import get_database

    db = get_database()
    last_cursor = db.get_last_cursor("slack")

    with SlackExtractor() as extractor:
        df = extractor.extract_incremental(
            last_cursor=datetime.fromisoformat(last_cursor) if last_cursor else None
        )

    if not df.is_empty():
        inserted = db.insert_dataframe("slack_messages", df)
        new_cursor = df["created_at"].max()
        db.set_last_cursor("slack", new_cursor.isoformat(), len(df))
        return {"source": "slack", "extracted": len(df), "inserted": inserted, "cursor": new_cursor.isoformat()}
    return {"source": "slack", "extracted": 0, "inserted": 0}


def extract_ide_events(**context) -> dict[str, Any]:
    """Extract IDE events and sessions and store in database."""
    from extractors.ide_extractor import IDEExtractor
    from storage.database import get_database

    db = get_database()
    last_cursor = db.get_last_cursor("ide")

    with IDEExtractor() as extractor:
        events_df = extractor.extract_incremental_events(
            last_cursor=datetime.fromisoformat(last_cursor) if last_cursor else None
        )
        sessions_df = extractor.extract_incremental_sessions(
            last_cursor=datetime.fromisoformat(last_cursor) if last_cursor else None
        )

    results = {"source": "ide", "events_extracted": 0, "sessions_extracted": 0}

    if not events_df.is_empty():
        inserted = db.insert_dataframe("ide_events", events_df)
        results["events_extracted"] = len(events_df)
        results["events_inserted"] = inserted

    if not sessions_df.is_empty():
        inserted = db.insert_dataframe("ide_sessions", sessions_df)
        results["sessions_extracted"] = len(sessions_df)
        results["sessions_inserted"] = inserted

    if results["events_extracted"] > 0 or results["sessions_extracted"] > 0:
        # Use events cursor if available, else sessions
        cursor_df = events_df if not events_df.is_empty() else sessions_df
        new_cursor = cursor_df["start_time" if "start_time" in cursor_df.columns else "created_at"].max()
        db.set_last_cursor("ide", new_cursor.isoformat(), results["events_extracted"] + results["sessions_extracted"])
        results["cursor"] = new_cursor.isoformat()

    return results


def validate_extraction(context: dict = None) -> dict[str, Any]:
    """Validate that extraction completed successfully."""
    from storage.database import get_database

    db = get_database()
    counts = db.get_table_counts()

    # Pull results from previous tasks
    # Handle both Airflow context (context["ti"]) and local context (context["ti"] directly)
    if context is None:
        context = {}
    
    ti = context.get("ti")
    if ti is None and "context" in context:
        # Nested context structure
        ti = context["context"].get("ti")
    
    github_result = ti.xcom_pull(task_ids="extract_github") if ti else {}
    slack_result = ti.xcom_pull(task_ids="extract_slack") if ti else {}
    ide_result = ti.xcom_pull(task_ids="extract_ide") if ti else {}

    validation = {
        "github_events": counts.get("github_events", 0),
        "slack_messages": counts.get("slack_messages", 0),
        "ide_events": counts.get("ide_events", 0),
        "ide_sessions": counts.get("ide_sessions", 0),
        "extraction_summary": {
            "github": github_result,
            "slack": slack_result,
            "ide": ide_result,
        }
    }

    # Log summary
    print(f"Extraction validation: {validation}")
    return validation


# Define tasks
if AIRFLOW_AVAILABLE:
    extract_github_task = PythonOperator(
        task_id="extract_github",
        python_callable=extract_github_events,
        provide_context=True,
        dag=dag,
    )

    extract_slack_task = PythonOperator(
        task_id="extract_slack",
        python_callable=extract_slack_messages,
        provide_context=True,
        dag=dag,
    )

    extract_ide_task = PythonOperator(
        task_id="extract_ide",
        python_callable=extract_ide_events,
        provide_context=True,
        dag=dag,
    )

    validate_task = PythonOperator(
        task_id="validate_extraction",
        python_callable=validate_extraction,
        provide_context=True,
        dag=dag,
    )

    # Dependencies: all extractions run in parallel, then validate
    [extract_github_task, extract_slack_task, extract_ide_task] >> validate_task


# --- Local Runner (for development without Airflow) ---

def run_local_extraction():
    """Run all extractions locally without Airflow."""
    import logging
    import structlog

    structlog.configure(
        processors=[structlog.dev.ConsoleRenderer()],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )
    logging.basicConfig(level=logging.INFO)

    print("=" * 60)
    print("CogniStream Local Extraction Run")
    print("=" * 60)

    # Run extractions
    print("\n[1/4] Extracting GitHub events...")
    github_result = extract_github_events()
    print(f"   Result: {github_result}")

    print("\n[2/4] Extracting Slack messages...")
    slack_result = extract_slack_messages()
    print(f"   Result: {slack_result}")

    print("\n[3/4] Extracting IDE events...")
    ide_result = extract_ide_events()
    print(f"   Result: {ide_result}")

    print("\n[4/4] Validating extraction...")
    class MockTI:
        def xcom_pull(self, task_ids):
            return {
                "extract_github": github_result,
                "extract_slack": slack_result,
                "extract_ide": ide_result,
            }.get(task_ids)
    
    validation = validate_extraction({"ti": MockTI()})
    print(f"   Validation: {validation}")

    print("\n" + "=" * 60)
    print("Extraction complete!")
    print("=" * 60)


if __name__ == "__main__":
    run_local_extraction()