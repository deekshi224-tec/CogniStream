"""Unit & integration tests for CogniStream extractors, Polars flow engine, and policy simulator."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import polars as pl

from pipeline.extractors import (
    extract_github_events,
    extract_ide_events,
    extract_jira_events,
    extract_slack_events,
)
from pipeline.run_pipeline import run_etl_pipeline
from pipeline.transforms import (
    PolicyConfig,
    clean_raw_events,
    compute_flow_and_interruptions,
    simulate_notification_policy,
)


def test_extractors_produce_valid_events():
    anchor = datetime(2026, 12, 11, tzinfo=timezone.utc)
    ide = extract_ide_events(end_date=anchor, lookback_days=7)
    slack = extract_slack_events(end_date=anchor, lookback_days=7)
    github = extract_github_events(end_date=anchor, lookback_days=7)
    jira = extract_jira_events(end_date=anchor, lookback_days=7)

    assert len(ide) > 500
    assert len(slack) > 30
    assert len(github) > 50
    assert len(jira) > 30

    df = clean_raw_events(ide + slack + github + jira)
    assert df.height == len(ide) + len(slack) + len(github) + len(jira)
    assert set(df["source"].unique().to_list()) == {"ide", "slack", "github", "jira"}


def test_90_min_uninterrupted_flow_block_detection():
    # Synthetic developer session: 180 mins uninterrupted on day 1; interrupted at 45m on day 2
    records = []
    for m in range(0, 180, 5):
        records.append(
            {
                "event_id": f"ide-d1-{m}",
                "timestamp": f"2026-12-10T09:{m // 60:02d}:{m % 60:02d}+00:00"
                if m < 60
                else f"2026-12-10T{9 + m // 60:02d}:{m % 60:02d}:00+00:00",
                "team_id": "team-test",
                "team_name": "Team Test",
                "developer_id": "dev-t1",
                "developer_name": "Test Dev",
                "source": "ide",
                "event_type": "vscode_heartbeat",
                "category": "deep_work",
                "duration_mins": 5.0,
            }
        )
    # Fix timestamps cleanly using datetime arithmetic
    from datetime import timedelta

    base_d1 = datetime(2026, 12, 10, 9, 0, tzinfo=timezone.utc)
    records = [
        {
            "event_id": f"ide-d1-{m}",
            "timestamp": (base_d1 + timedelta(minutes=m)).isoformat(),
            "team_id": "team-test",
            "team_name": "Team Test",
            "developer_id": "dev-t1",
            "developer_name": "Test Dev",
            "source": "ide",
            "event_type": "vscode_heartbeat",
            "category": "deep_work",
            "duration_mins": 5.0,
        }
        for m in range(0, 180, 5)
    ]

    # Add a Slack CI/CD alert at +45 mins on a separate day (120m total session)
    base_d2 = datetime(2026, 12, 11, 9, 0, tzinfo=timezone.utc)
    records.extend(
        {
            "event_id": f"ide-d2-{m}",
            "timestamp": (base_d2 + timedelta(minutes=m)).isoformat(),
            "team_id": "team-test",
            "team_name": "Team Test",
            "developer_id": "dev-t1",
            "developer_name": "Test Dev",
            "source": "ide",
            "event_type": "vscode_heartbeat",
            "category": "deep_work",
            "duration_mins": 5.0,
        }
        for m in range(0, 120, 5)
    )
    records.append(
        {
            "event_id": "slack-break-d2",
            "timestamp": (base_d2 + timedelta(minutes=45)).isoformat(),
            "team_id": "team-test",
            "team_name": "Team Test",
            "developer_id": "dev-t1",
            "developer_name": "Test Dev",
            "source": "slack",
            "event_type": "ci_cd_alert",
            "category": "interruption_ci_cd",
            "is_automated": True,
            "metadata": {"trigger_source": "slack_ci_cd"},
        }
    )

    df = clean_raw_events(records)
    res = compute_flow_and_interruptions(df)

    d1_blocks = res.flow_blocks_df.filter(pl.col("block_date") == base_d1.date())
    assert d1_blocks.height == 1
    assert d1_blocks["is_deep_flow"][0] == 1
    assert d1_blocks["duration_mins"][0] == 180.0

    d2_blocks = res.flow_blocks_df.filter(pl.col("block_date") == base_d2.date())
    assert d2_blocks.height == 2
    assert d2_blocks.filter(pl.col("is_deep_flow") == 1).height == 0
    assert res.interruptions_df.height == 1
    assert res.interruptions_df["trigger_source"][0] == "slack_ci_cd"


def test_team_alpha_peak_loss_and_policy_recovery(tmp_path: Path, monkeypatch):
    monkeypatch.setattr("pipeline.loaders.local_loader.PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr("pipeline.loaders.local_loader.RAW_DIR", tmp_path / "raw")

    summary = run_etl_pipeline(lookback_days=14, trigger="pytest")
    assert summary["status"] == "success"
    assert summary["tables"]["raw_events"] > 5000

    events_df = pl.read_parquet(tmp_path / "processed" / "raw_events.parquet")
    sim = simulate_notification_policy(
        events_df,
        PolicyConfig(team_id="team-alpha", batch_ci_cd_alerts=True, protect_morning_focus=True),
    )

    # Team A loses ~40% of peak flow in baseline and dramatically recovers flow when CI/CD alerts are batched
    assert 30.0 <= sim["baseline"]["peak_flow_loss_pct"] <= 55.0
    assert sim["delta"]["deep_flow_hours_gained"] > 50.0
    assert sim["delta"]["tax_hours_saved"] > 80.0
    assert sim["projected"]["peak_flow_loss_pct"] < 15.0
