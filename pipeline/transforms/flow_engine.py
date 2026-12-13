"""Polars-powered Flow-State & Context-Switching Tax analytics engine."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import polars as pl

from pipeline.config import (
    DEEP_FLOW_THRESHOLD_MINS,
    PEAK_WINDOWS,
    RECOVERY_TAX_BY_TRIGGER,
    SESSION_GAP_TOLERANCE_MINS,
    WARMUP_THRESHOLD_MINS,
)


@dataclass(frozen=True)
class FlowAnalyticsResult:
    flow_blocks_df: pl.DataFrame
    interruptions_df: pl.DataFrame


def _is_in_peak_window(ts: datetime) -> bool:
    return any(start_hr <= ts.hour < end_hr for start_hr, end_hr in PEAK_WINDOWS)


def _extract_trigger_source(category: str, metadata_json: str) -> str:
    try:
        meta = json.loads(metadata_json)
        if "trigger_source" in meta:
            return str(meta["trigger_source"])
    except Exception:
        pass
    mapping = {
        "interruption_ci_cd": "slack_ci_cd",
        "interruption_dm": "slack_dm",
        "interruption_channel": "slack_channel",
        "interruption_jira": "jira_escalation",
        "interruption_pr": "github_pr_ping",
    }
    return mapping.get(category, category)


def sessionize_ide_heartbeats(events_df: pl.DataFrame) -> pl.DataFrame:
    """Use Polars window expressions to group VSCode heartbeats into continuous coding sessions."""
    ide_df = events_df.filter(pl.col("source") == "ide").sort(["developer_id", "timestamp"])
    if ide_df.is_empty():
        return pl.DataFrame(
            schema={
                "team_id": pl.String,
                "team_name": pl.String,
                "developer_id": pl.String,
                "developer_name": pl.String,
                "primary_repo": pl.String,
                "session_id": pl.Int64,
                "session_start": pl.Datetime("ms", "UTC"),
                "session_end": pl.Datetime("ms", "UTC"),
            }
        )

    sessionized = (
        ide_df.with_columns(
            pl.col("timestamp").shift(1).over("developer_id").alias("prev_ts"),
            pl.col("duration_mins").shift(1).over("developer_id").fill_null(5.0).alias("prev_dur"),
        )
        .with_columns(
            (
                (pl.col("timestamp") - pl.col("prev_ts")).dt.total_minutes() - pl.col("prev_dur")
            )
            .fill_null(SESSION_GAP_TOLERANCE_MINS + 1.0)
            .alias("gap_mins")
        )
        .with_columns(
            (pl.col("gap_mins") > SESSION_GAP_TOLERANCE_MINS).cast(pl.Int64).alias("is_new_session")
        )
        .with_columns(pl.col("is_new_session").cum_sum().alias("session_id"))
    )

    return sessionized.group_by(
        ["team_id", "team_name", "developer_id", "developer_name", "session_id"]
    ).agg(
        pl.col("channel_or_repo").first().alias("primary_repo"),
        pl.col("timestamp").min().alias("session_start"),
        (
            pl.col("timestamp").max()
            + pl.duration(minutes=pl.col("duration_mins").last().cast(pl.Int64))
        ).alias("session_end"),
    ).sort(["developer_id", "session_start"])


def compute_flow_and_interruptions(events_df: pl.DataFrame) -> FlowAnalyticsResult:
    """Calculate uninterrupted 90+ min flow blocks, context-switching tax, and cognitive load."""
    sessions_df = sessionize_ide_heartbeats(events_df)
    interrupt_raw_df = (
        events_df.filter(pl.col("category").str.starts_with("interruption_"))
        .sort(["developer_id", "timestamp"])
    )

    # Index interruptions per developer for fast interval slicing
    interrupts_by_dev: dict[str, list[dict[str, Any]]] = {}
    for row in interrupt_raw_df.iter_rows(named=True):
        interrupts_by_dev.setdefault(row["developer_id"], []).append(row)

    flow_rows: list[dict[str, Any]] = []
    interruption_rows: list[dict[str, Any]] = []

    for sess in sessions_df.iter_rows(named=True):
        dev_id = sess["developer_id"]
        sess_start: datetime = sess["session_start"]
        sess_end: datetime = sess["session_end"]
        sess_id = sess["session_id"]

        # Only events landing meaningfully inside an active IDE session break flow
        dev_interrupts = [
            ev
            for ev in interrupts_by_dev.get(dev_id, [])
            if (sess_start + timedelta(minutes=8)) <= ev["timestamp"] <= (sess_end - timedelta(minutes=5))
        ]

        cursor = sess_start
        sub_idx = 0
        # Walk interruptions sequentially; recover time advances cursor due to attention residue
        for ev in dev_interrupts:
            int_ts: datetime = ev["timestamp"]
            if int_ts <= cursor + timedelta(minutes=2):
                # Cascading interruption during recovery window extends cognitive load
                continue

            trigger = _extract_trigger_source(ev["category"], ev["metadata_json"])
            base_tax = RECOVERY_TAX_BY_TRIGGER.get(trigger, 18.0)
            block_dur = (int_ts - cursor).total_seconds() / 60.0

            # Aborted warm-up / mental context reload penalty: interrupting mid-ramp destroys
            # prior immersion investment in addition to direct recovery time
            reload_penalty = (
                min(block_dur * 0.45, WARMUP_THRESHOLD_MINS)
                if block_dur < DEEP_FLOW_THRESHOLD_MINS
                else 14.0
            )
            remaining_session = max(0.0, (sess_end - int_ts).total_seconds() / 60.0)
            actual_recovery_tax = min(base_tax, remaining_session)
            total_lost_flow = actual_recovery_tax + reload_penalty

            in_peak = _is_in_peak_window(int_ts) or _is_in_peak_window(cursor)
            is_deep = block_dur >= DEEP_FLOW_THRESHOLD_MINS
            cog_load = min(100.0, 42.0 + (total_lost_flow * 0.95) + (12.0 if in_peak else 0.0))

            flow_rows.append(
                {
                    "block_id": f"fb-{dev_id}-{sess_id}-{sub_idx}",
                    "team_id": sess["team_id"],
                    "team_name": sess["team_name"],
                    "developer_id": dev_id,
                    "developer_name": sess["developer_name"],
                    "block_date": cursor.date(),
                    "start_time": cursor,
                    "end_time": int_ts,
                    "duration_mins": round(block_dur, 2),
                    "is_deep_flow": 1 if is_deep else 0,
                    "is_peak_window": 1 if in_peak else 0,
                    "interrupted_by": trigger,
                    "interruption_event_id": ev["event_id"],
                    "recovery_tax_mins": round(total_lost_flow, 2),
                    "cognitive_load_score": round(cog_load, 1),
                    "primary_repo": sess["primary_repo"],
                }
            )

            interruption_rows.append(
                {
                    "interruption_id": f"int-{ev['event_id']}",
                    "timestamp": int_ts,
                    "event_date": int_ts.date(),
                    "hour_of_day": int(int_ts.hour),
                    "team_id": sess["team_id"],
                    "team_name": sess["team_name"],
                    "developer_id": dev_id,
                    "developer_name": sess["developer_name"],
                    "trigger_source": trigger,
                    "is_automated": 1 if ev["is_automated"] else 0,
                    "in_peak_flow": 1 if in_peak else 0,
                    "prior_streak_mins": round(block_dur, 2),
                    "lost_flow_mins": round(total_lost_flow, 2),
                    "recovery_tax_mins": round(actual_recovery_tax, 2),
                    "channel_or_repo": ev["channel_or_repo"],
                    "summary": ev["summary"],
                }
            )

            cursor = min(sess_end, int_ts + timedelta(minutes=actual_recovery_tax))
            sub_idx += 1

        # Trailing uninterrupted coding block until session end
        if cursor < sess_end - timedelta(minutes=2):
            tail_dur = (sess_end - cursor).total_seconds() / 60.0
            in_peak = _is_in_peak_window(cursor) or _is_in_peak_window(sess_end - timedelta(minutes=1))
            is_deep = tail_dur >= DEEP_FLOW_THRESHOLD_MINS
            cog_load = 28.0 if is_deep else 46.0

            flow_rows.append(
                {
                    "block_id": f"fb-{dev_id}-{sess_id}-{sub_idx}",
                    "team_id": sess["team_id"],
                    "team_name": sess["team_name"],
                    "developer_id": dev_id,
                    "developer_name": sess["developer_name"],
                    "block_date": cursor.date(),
                    "start_time": cursor,
                    "end_time": sess_end,
                    "duration_mins": round(tail_dur, 2),
                    "is_deep_flow": 1 if is_deep else 0,
                    "is_peak_window": 1 if in_peak else 0,
                    "interrupted_by": "none",
                    "interruption_event_id": "",
                    "recovery_tax_mins": 0.0,
                    "cognitive_load_score": round(cog_load, 1),
                    "primary_repo": sess["primary_repo"],
                }
            )

    flow_schema = {
        "block_id": pl.String,
        "team_id": pl.String,
        "team_name": pl.String,
        "developer_id": pl.String,
        "developer_name": pl.String,
        "block_date": pl.Date,
        "start_time": pl.Datetime("ms", "UTC"),
        "end_time": pl.Datetime("ms", "UTC"),
        "duration_mins": pl.Float64,
        "is_deep_flow": pl.Int8,
        "is_peak_window": pl.Int8,
        "interrupted_by": pl.String,
        "interruption_event_id": pl.String,
        "recovery_tax_mins": pl.Float64,
        "cognitive_load_score": pl.Float64,
        "primary_repo": pl.String,
    }
    int_schema = {
        "interruption_id": pl.String,
        "timestamp": pl.Datetime("ms", "UTC"),
        "event_date": pl.Date,
        "hour_of_day": pl.Int8,
        "team_id": pl.String,
        "team_name": pl.String,
        "developer_id": pl.String,
        "developer_name": pl.String,
        "trigger_source": pl.String,
        "is_automated": pl.Int8,
        "in_peak_flow": pl.Int8,
        "prior_streak_mins": pl.Float64,
        "lost_flow_mins": pl.Float64,
        "recovery_tax_mins": pl.Float64,
        "channel_or_repo": pl.String,
        "summary": pl.String,
    }

    flow_df = (
        pl.DataFrame(flow_rows, schema=flow_schema).sort(["team_id", "developer_id", "start_time"])
        if flow_rows
        else pl.DataFrame(schema=flow_schema)
    )
    int_df = (
        pl.DataFrame(interruption_rows, schema=int_schema).sort(["team_id", "timestamp"])
        if interruption_rows
        else pl.DataFrame(schema=int_schema)
    )
    return FlowAnalyticsResult(flow_blocks_df=flow_df, interruptions_df=int_df)
