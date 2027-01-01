"""Unified OLAP analytics repository supporting Polars Parquet (local) and ClickHouse."""

from __future__ import annotations

import json
import os
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

import polars as pl

from pipeline.config import DEVELOPERS, PROCESSED_DIR, TEAMS
from pipeline.run_pipeline import run_etl_pipeline
from pipeline.transforms.policy_simulator import PolicyConfig, simulate_notification_policy

TRIGGER_LABELS: dict[str, str] = {
    "slack_ci_cd": "Automated CI/CD Slack Alerts",
    "slack_dm": "Slack Direct Messages",
    "slack_channel": "Slack @channel Mentions",
    "jira_escalation": "Jira Priority Escalations",
    "github_pr_ping": "Urgent GitHub PR Pings",
}


class CogniStreamRepository:
    """Serves sub-second cognitive flow & friction analytics from Polars/Parquet or ClickHouse."""

    def __init__(self, processed_dir: Path = PROCESSED_DIR) -> None:
        self.processed_dir = processed_dir
        self.backend = os.getenv("COGNISTREAM_BACKEND", "local").lower()

    def ensure_initialized(self) -> None:
        required = [
            self.processed_dir / "raw_events.parquet",
            self.processed_dir / "flow_blocks.parquet",
            self.processed_dir / "interruption_events.parquet",
        ]
        if not all(p.exists() for p in required):
            run_etl_pipeline(trigger="auto_bootstrap")

    def _load_tables(self) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
        self.ensure_initialized()
        events_df = pl.read_parquet(self.processed_dir / "raw_events.parquet")
        flow_df = pl.read_parquet(self.processed_dir / "flow_blocks.parquet")
        int_df = pl.read_parquet(self.processed_dir / "interruption_events.parquet")
        return events_df, flow_df, int_df

    def _filter_scope(
        self,
        events_df: pl.DataFrame,
        flow_df: pl.DataFrame,
        int_df: pl.DataFrame,
        team_id: str = "all",
        days: int = 14,
    ) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
        if not events_df.is_empty():
            max_date = events_df["event_date"].max()
            cutoff = max_date - timedelta(days=days - 1)
            events_df = events_df.filter(pl.col("event_date") >= cutoff)
            flow_df = flow_df.filter(pl.col("block_date") >= cutoff)
            int_df = int_df.filter(pl.col("event_date") >= cutoff)

        if team_id and team_id != "all":
            events_df = events_df.filter(pl.col("team_id") == team_id)
            flow_df = flow_df.filter(pl.col("team_id") == team_id)
            int_df = int_df.filter(pl.col("team_id") == team_id)

        return events_df, flow_df, int_df

    def get_health(self) -> dict[str, Any]:
        events_df, flow_df, int_df = self._load_tables()
        runs = self._read_runs()
        return {
            "status": "ok",
            "backend": self.backend,
            "total_raw_events": events_df.height,
            "total_flow_blocks": flow_df.height,
            "total_interruptions": int_df.height,
            "last_run_id": runs[0]["run_id"] if runs else None,
        }

    def get_overview(self, team_id: str = "all", days: int = 14) -> dict[str, Any]:
        t0 = time.perf_counter()
        events_df, flow_df, int_df = self._filter_scope(*self._load_tables(), team_id=team_id, days=days)

        total_ide_mins = float(flow_df["duration_mins"].sum()) if not flow_df.is_empty() else 0.0
        deep_flow_mins = (
            float(flow_df.filter(pl.col("is_deep_flow") == 1)["duration_mins"].sum())
            if not flow_df.is_empty()
            else 0.0
        )
        tax_mins = float(flow_df["recovery_tax_mins"].sum()) if not flow_df.is_empty() else 0.0

        peak_flow = flow_df.filter(pl.col("is_peak_window") == 1) if not flow_df.is_empty() else flow_df
        peak_dur = float(peak_flow["duration_mins"].sum()) if not peak_flow.is_empty() else 0.0
        peak_tax = float(peak_flow["recovery_tax_mins"].sum()) if not peak_flow.is_empty() else 0.0
        peak_loss_pct = (peak_tax / (peak_dur + peak_tax) * 100.0) if (peak_dur + peak_tax) > 0 else 0.0

        # Share of peak cognitive loss directly caused by automated CI/CD Slack alerts
        ci_cd_tax = (
            float(
                int_df.filter((pl.col("in_peak_flow") == 1) & (pl.col("trigger_source") == "slack_ci_cd"))[
                    "lost_flow_mins"
                ].sum()
            )
            if not int_df.is_empty()
            else 0.0
        )
        ci_cd_peak_loss_pct = (ci_cd_tax / (peak_dur + peak_tax) * 100.0) if (peak_dur + peak_tax) > 0 else 0.0

        total_commits = events_df.filter(pl.col("event_type") == "commit").height if not events_df.is_empty() else 0
        tickets_closed = (
            events_df.filter(pl.col("event_type") == "ticket_closed").height if not events_df.is_empty() else 0
        )

        # Daily time-series trend for Tremor AreaChart
        daily_trend: list[dict[str, Any]] = []
        if not flow_df.is_empty():
            daily_agg = (
                flow_df.group_by("block_date")
                .agg(
                    (pl.col("duration_mins").sum() / 60.0).alias("ide_hours"),
                    (
                        pl.when(pl.col("is_deep_flow") == 1)
                        .then(pl.col("duration_mins"))
                        .otherwise(0.0)
                        .sum()
                        / 60.0
                    ).alias("deep_flow_hours"),
                    (pl.col("recovery_tax_mins").sum() / 60.0).alias("context_tax_hours"),
                    pl.col("cognitive_load_score").mean().alias("cognitive_load"),
                )
                .sort("block_date")
            )
            for row in daily_agg.iter_rows(named=True):
                daily_trend.append(
                    {
                        "date": row["block_date"].strftime("%b %d"),
                        "iso_date": row["block_date"].isoformat(),
                        "Deep Flow (hrs)": round(row["deep_flow_hours"], 1),
                        "Context-Switching Tax (hrs)": round(row["context_tax_hours"], 1),
                        "Total IDE (hrs)": round(row["ide_hours"], 1),
                        "Cognitive Load": round(row["cognitive_load"], 1),
                    }
                )

        return {
            "team_id": team_id,
            "days": days,
            "query_ms": round((time.perf_counter() - t0) * 1000, 2),
            "kpis": {
                "total_ide_hours": round(total_ide_mins / 60.0, 1),
                "deep_flow_hours": round(deep_flow_mins / 60.0, 1),
                "deep_flow_pct": round((deep_flow_mins / total_ide_mins * 100.0) if total_ide_mins > 0 else 0.0, 1),
                "deep_flow_blocks_count": int(flow_df.filter(pl.col("is_deep_flow") == 1).height) if not flow_df.is_empty() else 0,
                "context_switching_tax_hours": round(tax_mins / 60.0, 1),
                "peak_flow_loss_pct": round(peak_loss_pct, 1),
                "ci_cd_peak_loss_pct": round(ci_cd_peak_loss_pct, 1),
                "avg_cognitive_load": round(float(flow_df["cognitive_load_score"].mean() or 0.0), 1) if not flow_df.is_empty() else 0.0,
                "interruptions_count": int_df.height,
                "total_commits": total_commits,
                "tickets_closed": tickets_closed,
            },
            "teams": [{"id": "all", "name": "All Engineering Teams"}]
            + [{"id": tid, "name": tname} for tid, tname in TEAMS.items()],
            "daily_trend": daily_trend,
        }

    def get_team_comparison(self, days: int = 14) -> dict[str, Any]:
        events_df, flow_df, int_df = self._filter_scope(*self._load_tables(), team_id="all", days=days)

        rows: list[dict[str, Any]] = []
        for team_id, team_name in TEAMS.items():
            t_flow = flow_df.filter(pl.col("team_id") == team_id)
            t_int = int_df.filter(pl.col("team_id") == team_id)
            t_ev = events_df.filter(pl.col("team_id") == team_id)

            ide_mins = float(t_flow["duration_mins"].sum()) if not t_flow.is_empty() else 0.0
            deep_mins = float(t_flow.filter(pl.col("is_deep_flow") == 1)["duration_mins"].sum()) if not t_flow.is_empty() else 0.0
            tax_mins = float(t_flow["recovery_tax_mins"].sum()) if not t_flow.is_empty() else 0.0

            peak = t_flow.filter(pl.col("is_peak_window") == 1)
            peak_dur = float(peak["duration_mins"].sum()) if not peak.is_empty() else 0.0
            peak_tax = float(peak["recovery_tax_mins"].sum()) if not peak.is_empty() else 0.0
            peak_loss = (peak_tax / (peak_dur + peak_tax) * 100.0) if (peak_dur + peak_tax) > 0 else 0.0

            ci_cd_tax = (
                float(
                    t_int.filter((pl.col("in_peak_flow") == 1) & (pl.col("trigger_source") == "slack_ci_cd"))[
                        "lost_flow_mins"
                    ].sum()
                )
                if not t_int.is_empty()
                else 0.0
            )
            ci_cd_loss_pct = (ci_cd_tax / (peak_dur + peak_tax) * 100.0) if (peak_dur + peak_tax) > 0 else 0.0

            commits = t_ev.filter(pl.col("event_type") == "commit").height
            loc = int(t_ev.filter(pl.col("event_type") == "commit")["lines_changed"].sum() or 0)
            tickets = t_ev.filter(pl.col("event_type") == "ticket_closed").height

            top_trigger = "None"
            if not t_int.is_empty():
                top_row = (
                    t_int.group_by("trigger_source")
                    .agg(pl.col("lost_flow_mins").sum().alias("lost"))
                    .sort("lost", descending=True)
                    .row(0, named=True)
                )
                top_trigger = TRIGGER_LABELS.get(top_row["trigger_source"], top_row["trigger_source"])

            rows.append(
                {
                    "team_id": team_id,
                    "team_name": team_name,
                    "ide_hours": round(ide_mins / 60.0, 1),
                    "deep_flow_hours": round(deep_mins / 60.0, 1),
                    "deep_flow_pct": round((deep_mins / ide_mins * 100.0) if ide_mins > 0 else 0.0, 1),
                    "deep_flow_blocks": int(t_flow.filter(pl.col("is_deep_flow") == 1).height),
                    "context_tax_hours": round(tax_mins / 60.0, 1),
                    "peak_flow_loss_pct": round(peak_loss, 1),
                    "ci_cd_peak_loss_pct": round(ci_cd_loss_pct, 1),
                    "avg_cognitive_load": round(float(t_flow["cognitive_load_score"].mean() or 0.0), 1),
                    "commits": commits,
                    "loc_changed": loc,
                    "tickets_closed": tickets,
                    "interruptions": t_int.height,
                    "top_blocker": top_trigger,
                }
            )

        return {"days": days, "teams": rows}

    def get_output_vs_flow(self, days: int = 14) -> dict[str, Any]:
        """Compare engineering output with uninterrupted deep-flow time."""
        events_df, flow_df, _ = self._filter_scope(
            *self._load_tables(),
            team_id="all",
            days=days,
        )

        rows: list[dict[str, Any]] = []

        for team_id, team_name in TEAMS.items():
            team_events = events_df.filter(pl.col("team_id") == team_id)
            team_flow = flow_df.filter(pl.col("team_id") == team_id)

            commits_df = team_events.filter(
                pl.col("event_type") == "commit"
            )

            commits = commits_df.height
            loc_changed = int(commits_df["lines_changed"].sum() or 0)

            total_flow_mins = (
                float(team_flow["duration_mins"].sum())
                if not team_flow.is_empty()
                else 0.0
            )

            deep_flow_mins = (
                float(
                    team_flow.filter(pl.col("is_deep_flow") == 1)[
                        "duration_mins"
                    ].sum()
                )
                if not team_flow.is_empty()
                else 0.0
            )

            deep_flow_hours = deep_flow_mins / 60.0

            rows.append(
                {
                    "team_id": team_id,
                    "team_name": team_name,
                    "commits": commits,
                    "loc_changed": loc_changed,
                    "ide_hours": round(total_flow_mins / 60.0, 1),
                    "deep_flow_hours": round(deep_flow_hours, 1),
                    "deep_flow_pct": round(
                        deep_flow_mins / total_flow_mins * 100.0
                        if total_flow_mins > 0
                        else 0.0,
                        1,
                    ),
                    "commits_per_flow_hour": round(
                        commits / deep_flow_hours
                        if deep_flow_hours > 0
                        else 0.0,
                        2,
                    ),
                    "loc_per_flow_hour": round(
                        loc_changed / deep_flow_hours
                        if deep_flow_hours > 0
                        else 0.0,
                        2,
                    ),
                    "tickets_closed": team_events.filter(
                        pl.col("event_type") == "ticket_closed"
                    ).height,
                }
            )

        return {"days": days, "teams": rows}

    def get_context_switching(self, team_id: str = "all", days: int = 14) -> dict[str, Any]:
        _, flow_df, int_df = self._filter_scope(*self._load_tables(), team_id=team_id, days=days)

        by_trigger: list[dict[str, Any]] = []
        if not int_df.is_empty():
            total_lost = float(int_df["lost_flow_mins"].sum() or 1.0)
            agg = (
                int_df.group_by("trigger_source")
                .agg(
                    pl.len().alias("count"),
                    (pl.col("lost_flow_mins").sum() / 60.0).alias("lost_hours"),
                    (pl.col("recovery_tax_mins").sum() / 60.0).alias("recovery_hours"),
                    (pl.col("in_peak_flow").mean() * 100.0).alias("peak_pct"),
                )
                .sort("lost_hours", descending=True)
            )
            for row in agg.iter_rows(named=True):
                by_trigger.append(
                    {
                        "trigger_source": row["trigger_source"],
                        "name": TRIGGER_LABELS.get(row["trigger_source"], row["trigger_source"]),
                        "count": row["count"],
                        "lost_hours": round(row["lost_hours"], 1),
                        "recovery_hours": round(row["recovery_hours"], 1),
                        "share_pct": round((row["lost_hours"] * 60.0 / total_lost) * 100.0, 1),
                        "peak_pct": round(row["peak_pct"], 1),
                    }
                )

        # Hourly breakdown (09:00 - 17:00) for stacked friction chart
        hourly: list[dict[str, Any]] = []
        for hr in range(9, 18):
            hr_df = int_df.filter(pl.col("hour_of_day") == hr) if not int_df.is_empty() else int_df
            ci_cd_mins = float(hr_df.filter(pl.col("trigger_source") == "slack_ci_cd")["lost_flow_mins"].sum()) if not hr_df.is_empty() else 0.0
            dm_mins = float(hr_df.filter(pl.col("trigger_source").is_in(["slack_dm", "slack_channel"]))["lost_flow_mins"].sum()) if not hr_df.is_empty() else 0.0
            jira_pr_mins = float(hr_df.filter(pl.col("trigger_source").is_in(["jira_escalation", "github_pr_ping"]))["lost_flow_mins"].sum()) if not hr_df.is_empty() else 0.0
            hourly.append(
                {
                    "hour": f"{hr:02d}:00",
                    "CI/CD Slack Alerts (hrs)": round(ci_cd_mins / 60.0, 2),
                    "Slack DMs & Mentions (hrs)": round(dm_mins / 60.0, 2),
                    "Jira & PR Escalations (hrs)": round(jira_pr_mins / 60.0, 2),
                    "total_interruptions": hr_df.height if not hr_df.is_empty() else 0,
                }
            )

        recent_events: list[dict[str, Any]] = []
        if not int_df.is_empty():
            for row in int_df.sort("timestamp", descending=True).head(30).iter_rows(named=True):
                recent_events.append(
                    {
                        "interruption_id": row["interruption_id"],
                        "timestamp": row["timestamp"].isoformat(),
                        "developer_name": row["developer_name"],
                        "team_name": row["team_name"],
                        "trigger_label": TRIGGER_LABELS.get(row["trigger_source"], row["trigger_source"]),
                        "trigger_source": row["trigger_source"],
                        "channel_or_repo": row["channel_or_repo"],
                        "summary": row["summary"],
                        "prior_streak_mins": round(row["prior_streak_mins"], 0),
                        "lost_flow_mins": round(row["lost_flow_mins"], 0),
                        "in_peak_flow": bool(row["in_peak_flow"]),
                    }
                )

        # Average block duration before interruption vs uninterrupted
        avg_fragmented_mins = (
            round(float(flow_df.filter(pl.col("interrupted_by") != "none")["duration_mins"].mean() or 0.0), 1)
            if not flow_df.is_empty()
            else 0.0
        )

        return {
            "team_id": team_id,
            "days": days,
            "avg_time_before_interruption_mins": avg_fragmented_mins,
            "by_trigger": by_trigger,
            "hourly_friction": hourly,
            "recent_interruptions": recent_events,
        }

    def get_productivity_trends(self, team_id: str = "all", days: int = 14) -> dict[str, Any]:
        """Return daily engineering productivity and cognitive flow trends."""
        events_df, flow_df, int_df = self._filter_scope(*self._load_tables(), team_id=team_id, days=days)
        daily = {}
        def get_day(date_value):
            date_key = date_value.isoformat()
            if date_key not in daily:
                daily[date_key] = {"date": date_key, "commits": 0, "tickets_closed": 0, "ide_hours": 0.0, "deep_flow_hours": 0.0, "context_tax_hours": 0.0, "interruptions": 0, "avg_cognitive_load": 0.0, "deep_flow_pct": 0.0}
            return daily[date_key]
        if not events_df.is_empty():
            grouped = events_df.group_by("event_date").agg((pl.col("event_type") == "commit").sum().alias("commits"), (pl.col("event_type") == "ticket_closed").sum().alias("tickets_closed"))
            for row in grouped.iter_rows(named=True):
                item = get_day(row["event_date"])
                item["commits"] = int(row["commits"])
                item["tickets_closed"] = int(row["tickets_closed"])
        if not flow_df.is_empty():
            grouped = flow_df.group_by("block_date").agg(pl.col("duration_mins").sum().alias("ide_mins"), pl.when(pl.col("is_deep_flow") == 1).then(pl.col("duration_mins")).otherwise(0.0).sum().alias("deep_mins"), pl.col("recovery_tax_mins").sum().alias("tax_mins"), pl.col("cognitive_load_score").mean().alias("cognitive_load"))
            for row in grouped.iter_rows(named=True):
                item = get_day(row["block_date"])
                item["ide_hours"] = round(row["ide_mins"] / 60.0, 2)
                item["deep_flow_hours"] = round(row["deep_mins"] / 60.0, 2)
                item["context_tax_hours"] = round(row["tax_mins"] / 60.0, 2)
                item["avg_cognitive_load"] = round(row["cognitive_load"] or 0.0, 1)
                item["deep_flow_pct"] = round(row["deep_mins"] / row["ide_mins"] * 100.0 if row["ide_mins"] > 0 else 0.0, 1)
        if not int_df.is_empty():
            grouped = int_df.group_by("event_date").len().rename({"len": "interruptions"})
            for row in grouped.iter_rows(named=True):
                get_day(row["event_date"])["interruptions"] = int(row["interruptions"])
        trends = sorted(daily.values(), key=lambda item: item["date"])
        return {"team_id": team_id, "days": days, "total_days": len(trends), "daily_trends": trends}

    def get_flow_blocks(
        self,
        team_id: str = "all",
        developer_id: str = "all",
        days: int = 7,
    ) -> dict[str, Any]:
        _, flow_df, int_df = self._filter_scope(*self._load_tables(), team_id=team_id, days=days)
        if developer_id and developer_id != "all":
            flow_df = flow_df.filter(pl.col("developer_id") == developer_id)
            int_df = int_df.filter(pl.col("developer_id") == developer_id)

        # Build latest workday timeline tracks per developer for visual block inspection
        latest_date = flow_df["block_date"].max() if not flow_df.is_empty() else None
        day_blocks: list[dict[str, Any]] = []
        if latest_date is not None:
            latest_df = flow_df.filter(pl.col("block_date") == latest_date).sort(["team_id", "developer_id", "start_time"])
            for dev_id_val, group in latest_df.group_by("developer_id", maintain_order=True):
                first = group.row(0, named=True)
                segments = []
                tracker = []
                for blk in group.iter_rows(named=True):
                    is_deep = blk["is_deep_flow"] == 1
                    status_color = "emerald" if is_deep else ("rose" if blk["interrupted_by"] == "slack_ci_cd" else "amber")
                    label = (
                        f"{blk['start_time'].strftime('%H:%M')}–{blk['end_time'].strftime('%H:%M')} · "
                        f"{round(blk['duration_mins'])}m "
                        + ("(Deep Flow 90m+)" if is_deep else f"(Broken by {TRIGGER_LABELS.get(blk['interrupted_by'], blk['interrupted_by'])})")
                    )
                    tracker.append({"color": status_color, "tooltip": label})
                    segments.append(
                        {
                            "block_id": blk["block_id"],
                            "start": blk["start_time"].strftime("%H:%M"),
                            "end": blk["end_time"].strftime("%H:%M"),
                            "duration_mins": round(blk["duration_mins"], 1),
                            "is_deep_flow": is_deep,
                            "interrupted_by": blk["interrupted_by"],
                            "recovery_tax_mins": round(blk["recovery_tax_mins"], 1),
                            "cognitive_load_score": blk["cognitive_load_score"],
                        }
                    )
                day_blocks.append(
                    {
                        "developer_id": first["developer_id"],
                        "developer_name": first["developer_name"],
                        "team_id": first["team_id"],
                        "team_name": first["team_name"],
                        "date": latest_date.isoformat(),
                        "tracker": tracker,
                        "segments": segments,
                    }
                )

        # Distribution histogram of block lengths
        buckets = [
            ("< 30m (Severely Fragmented)", 0, 30),
            ("30–60m (Interrupted)", 30, 60),
            ("60–89m (Near-Flow Cut Short)", 60, 90),
            ("90m+ (Uninterrupted Deep Flow)", 90, 9999),
        ]
        distribution = []
        for label, lo, hi in buckets:
            cnt = (
                flow_df.filter((pl.col("duration_mins") >= lo) & (pl.col("duration_mins") < hi)).height
                if not flow_df.is_empty()
                else 0
            )
            distribution.append({"bucket": label, "Blocks": cnt})

        return {
            "latest_date": latest_date.isoformat() if latest_date else None,
            "duration_distribution": distribution,
            "developer_timelines": day_blocks,
        }

    def get_developers(self, team_id: str = "all", days: int = 14) -> dict[str, Any]:
        events_df, flow_df, int_df = self._filter_scope(*self._load_tables(), team_id=team_id, days=days)
        results: list[dict[str, Any]] = []

        for dev in DEVELOPERS:
            if team_id != "all" and dev.team_id != team_id:
                continue
            d_flow = flow_df.filter(pl.col("developer_id") == dev.developer_id)
            d_int = int_df.filter(pl.col("developer_id") == dev.developer_id)
            d_ev = events_df.filter(pl.col("developer_id") == dev.developer_id)

            ide_mins = float(d_flow["duration_mins"].sum()) if not d_flow.is_empty() else 0.0
            deep_mins = float(d_flow.filter(pl.col("is_deep_flow") == 1)["duration_mins"].sum()) if not d_flow.is_empty() else 0.0
            tax_mins = float(d_flow["recovery_tax_mins"].sum()) if not d_flow.is_empty() else 0.0
            cog_load = float(d_flow["cognitive_load_score"].mean() or 0.0) if not d_flow.is_empty() else 0.0

            risk = "Critical" if cog_load >= 66 else ("Elevated" if cog_load >= 50 else "Optimal")
            top_trigger = "None"
            if not d_int.is_empty():
                top_src = (
                    d_int.group_by("trigger_source")
                    .agg(pl.col("lost_flow_mins").sum().alias("lost"))
                    .sort("lost", descending=True)
                    .row(0, named=True)["trigger_source"]
                )
                top_trigger = TRIGGER_LABELS.get(top_src, top_src)

            results.append(
                {
                    "developer_id": dev.developer_id,
                    "name": dev.name,
                    "role": dev.role,
                    "team_id": dev.team_id,
                    "team_name": dev.team_name,
                    "primary_repo": dev.primary_repo,
                    "ide_hours": round(ide_mins / 60.0, 1),
                    "deep_flow_hours": round(deep_mins / 60.0, 1),
                    "deep_flow_pct": round((deep_mins / ide_mins * 100.0) if ide_mins > 0 else 0.0, 1),
                    "deep_flow_blocks": int(d_flow.filter(pl.col("is_deep_flow") == 1).height) if not d_flow.is_empty() else 0,
                    "context_tax_hours": round(tax_mins / 60.0, 1),
                    "interruptions": d_int.height,
                    "avg_cognitive_load": round(cog_load, 1),
                    "burnout_risk": risk,
                    "top_interruption_trigger": top_trigger,
                    "commits": d_ev.filter(pl.col("event_type") == "commit").height,
                }
            )

        results.sort(key=lambda r: r["avg_cognitive_load"], reverse=True)
        return {"developers": results}

    def simulate_policy(self, config: PolicyConfig) -> dict[str, Any]:
        events_df, _, _ = self._load_tables()
        return simulate_notification_policy(events_df, config)
    def get_developer_comparison(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        developers = self.get_developers(team_id=team_id, days=days)["developers"]

        team_summaries = []
        team_ids = sorted({dev["team_id"] for dev in developers})

        for current_team in team_ids:
            members = [dev for dev in developers if dev["team_id"] == current_team]
            count = len(members)

            team_summaries.append({
                "team_id": current_team,
                "team_name": members[0]["team_name"],
                "developer_count": count,
                "avg_deep_flow_hours": round(
                    sum(d["deep_flow_hours"] for d in members) / count, 1
                ),
                "avg_cognitive_load": round(
                    sum(d["avg_cognitive_load"] for d in members) / count, 1
                ),
                "total_commits": sum(d["commits"] for d in members),
                "total_interruptions": sum(d["interruptions"] for d in members),
            })

        leaders = {}
        if developers:
            for metric in ("commits", "deep_flow_hours", "interruptions"):
                leader = max(developers, key=lambda d: d[metric])
                leaders[metric] = {
                    "developer_id": leader["developer_id"],
                    "name": leader["name"],
                    "value": leader[metric],
                }

        ranked = sorted(
            developers,
            key=lambda d: d["deep_flow_hours"],
            reverse=True,
        )

        return {
            "team_id": team_id,
            "days": days,
            "developers": ranked,
            "team_summaries": team_summaries,
            "metric_leaders": leaders,
        }


    def get_developer_performance(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        developers = self.get_developers(
            team_id=team_id, days=days
        )["developers"]

        if not developers:
            return {
                "team_id": team_id,
                "days": days,
                "developers": [],
                "team_average_score": 0.0,
            }

        max_output_rate = max(
            (d["commits"] / d["ide_hours"] if d["ide_hours"] > 0 else 0)
            for d in developers
        )

        results = []

        for dev in developers:
            flow_score = min(dev["deep_flow_pct"], 100.0)

            output_rate = (
                dev["commits"] / dev["ide_hours"]
                if dev["ide_hours"] > 0 else 0.0
            )
            output_score = (
                output_rate / max_output_rate * 100
                if max_output_rate > 0 else 0.0
            )

            interruption_score = max(
                0.0, 100.0 - dev["interruptions"] * 5.0
            )
            cognitive_score = max(
                0.0, 100.0 - dev["avg_cognitive_load"]
            )

            score = round(
                flow_score * 0.40
                + output_score * 0.25
                + interruption_score * 0.15
                + cognitive_score * 0.20,
                1,
            )

            category = (
                "Excellent" if score >= 80
                else "Good" if score >= 65
                else "Developing" if score >= 50
                else "Needs Attention"
            )

            suggestions = []
            if dev["deep_flow_pct"] < 50:
                suggestions.append("Increase uninterrupted deep-work time")
            if dev["interruptions"] >= 10:
                suggestions.append("Reduce frequent interruptions")
            if dev["avg_cognitive_load"] >= 60:
                suggestions.append("Review workload and cognitive load")
            if output_rate == 0:
                suggestions.append("Review coding activity and output data")
            if not suggestions:
                suggestions.append("Maintain current productivity practices")

            results.append({
                "developer_id": dev["developer_id"],
                "name": dev["name"],
                "team_id": dev["team_id"],
                "performance_score": score,
                "performance_category": category,
                "deep_flow_score": round(flow_score, 1),
                "output_score": round(output_score, 1),
                "interruption_score": round(interruption_score, 1),
                "cognitive_health_score": round(cognitive_score, 1),
                "suggestions": suggestions,
            })

        results.sort(
            key=lambda d: d["performance_score"],
            reverse=True,
        )

        return {
            "team_id": team_id,
            "days": days,
            "developers": results,
            "team_average_score": round(
                sum(d["performance_score"] for d in results)
                / len(results), 1
            ),
        }

    def get_team_cognitive_load(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        developers = self.get_developers(
            team_id=team_id, days=days
        )["developers"]

        low_count = 0
        medium_count = 0
        high_count = 0

        results = []

        for dev in developers:
            load = dev["avg_cognitive_load"]

            if load >= 60:
                category = "High"
                high_count += 1
            elif load >= 40:
                category = "Medium"
                medium_count += 1
            else:
                category = "Low"
                low_count += 1

            results.append({
                "developer_id": dev["developer_id"],
                "name": dev["name"],
                "team_id": dev["team_id"],
                "cognitive_load": round(load, 1),
                "load_category": category,
            })

        results.sort(
            key=lambda d: d["cognitive_load"],
            reverse=True,
        )

        total = len(results)

        average_load = (
            round(
                sum(d["cognitive_load"] for d in results)
                / total, 1
            )
            if total else 0.0
        )

        recommendations = []

        if high_count > 0:
            recommendations.append(
                "Review workload for high-load developers"
            )

        if medium_count > 0:
            recommendations.append(
                "Monitor workload and encourage regular breaks"
            )

        if total and high_count == 0 and medium_count == 0:
            recommendations.append(
                "Maintain current workload balance"
            )

        return {
            "team_id": team_id,
            "days": days,
            "total_developers": total,
            "average_cognitive_load": average_load,
            "load_distribution": {
                "low": low_count,
                "medium": medium_count,
                "high": high_count,
            },
            "developers": results,
            "recommendations": recommendations,
        }


    def _read_runs(self) -> list[dict[str, Any]]:
        meta_path = self.processed_dir / "pipeline_runs.json"
        if not meta_path.exists():
            return []
        try:
            return json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:
            return []

    def get_pipeline_audit(self) -> dict[str, Any]:
        self.ensure_initialized()
        events_df, flow_df, int_df = self._load_tables()
        runs = self._read_runs()
        schema_path = Path(__file__).resolve().parents[2] / "clickhouse" / "init" / "01_schema.sql"
        schema_sql = schema_path.read_text(encoding="utf-8") if schema_path.exists() else ""

        return {
            "dag_id": "cognistream_daily_cognitive_flow_etl",
            "schedule": "@daily (02:00 UTC)",
            "backend_mode": self.backend,
            "dag_tasks": [
                {"id": "extract_github_events", "upstream": [], "engine": "Python REST Extractor"},
                {"id": "extract_slack_events", "upstream": [], "engine": "Python Slack Events Extractor"},
                {"id": "extract_jira_events", "upstream": [], "engine": "Python Jira Cloud Extractor"},
                {"id": "extract_ide_activity", "upstream": [], "engine": "VSCode Activity Watch Extractor"},
                {
                    "id": "polars_flow_calc_and_clickhouse_load",
                    "upstream": [
                        "extract_github_events",
                        "extract_slack_events",
                        "extract_jira_events",
                        "extract_ide_activity",
                    ],
                    "engine": "Polars Vectorized Engine -> ClickHouse MergeTree",
                },
            ],
            "table_stats": [
                {"table": "cognistream.raw_events", "engine": "ReplacingMergeTree", "rows": events_df.height, "partition_by": "toYYYYMM(timestamp)"},
                {"table": "cognistream.flow_blocks", "engine": "ReplacingMergeTree", "rows": flow_df.height, "partition_by": "toYYYYMM(start_time)"},
                {"table": "cognistream.interruption_events", "engine": "ReplacingMergeTree", "rows": int_df.height, "partition_by": "toYYYYMM(timestamp)"},
            ],
            "recent_runs": runs[:10],
            "clickhouse_schema_sql": schema_sql,
        }
 
    def get_developer_interruption_impact(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        _, _, int_df = self._filter_scope(
            *self._load_tables(), team_id=team_id, days=days
        )

        developers = self.get_developers(
            team_id=team_id, days=days
        )["developers"]

        results = []

        for dev in developers:
            d_int = int_df.filter(
                pl.col("developer_id") == dev["developer_id"]
            )

            lost_mins = (
                float(d_int["lost_flow_mins"].sum())
                if not d_int.is_empty() else 0.0
            )

            recovery_mins = (
                float(d_int["recovery_tax_mins"].sum())
                if not d_int.is_empty() else 0.0
            )

            peak_count = (
                d_int.filter(pl.col("in_peak_flow") == True).height
                if not d_int.is_empty() else 0
            )

            results.append({
                "developer_id": dev["developer_id"],
                "name": dev["name"],
                "team_name": dev["team_name"],
                "interruptions": d_int.height,
                "lost_flow_hours": round(lost_mins / 60, 2),
                "recovery_hours": round(recovery_mins / 60, 2),
                "peak_interruptions": peak_count,
                "top_trigger": dev["top_interruption_trigger"],
            })

        results.sort(
            key=lambda row: row["lost_flow_hours"],
            reverse=True,
        )

        return {
            "team_id": team_id,
            "days": days,
            "developers": results,
        }

    def get_focus_recovery(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        _, _, int_df = self._filter_scope(
            *self._load_tables(), team_id=team_id, days=days
        )

        developers = self.get_developers(
            team_id=team_id, days=days
        )["developers"]

        results = []

        for dev in developers:
            events = int_df.filter(
                pl.col("developer_id") == dev["developer_id"]
            )

            total_mins = (
                float(events["recovery_tax_mins"].sum())
                if not events.is_empty() else 0.0
            )

            peak_events = events.filter(
                pl.col("in_peak_flow") == 1
            )

            peak_mins = (
                float(peak_events["recovery_tax_mins"].sum())
                if not peak_events.is_empty() else 0.0
            )

            results.append({
                "developer_id": dev["developer_id"],
                "name": dev["name"],
                "team_id": dev["team_id"],
                "interruptions": events.height,
                "recovery_hours": round(total_mins / 60, 2),
                "average_recovery_mins": round(
                    total_mins / events.height
                    if events.height else 0.0, 2
                ),
                "peak_recovery_hours": round(peak_mins / 60, 2),
            })

        results.sort(
            key=lambda row: row["recovery_hours"],
            reverse=True,
        )

        return {
            "team_id": team_id,
            "days": days,
            "developers": results,
        }

    def get_workload_distribution(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        developers = self.get_developers(
            team_id=team_id, days=days
        )["developers"]

        total_hours = sum(
            dev["ide_hours"] for dev in developers
        )

        count = len(developers)
        average_hours = total_hours / count if count else 0.0

        results = []

        for dev in developers:
            hours = dev["ide_hours"]

            results.append({
                "developer_id": dev["developer_id"],
                "name": dev["name"],
                "team_id": dev["team_id"],
                "workload_hours": hours,
                "workload_share_pct": round(
                    hours / total_hours * 100
                    if total_hours else 0.0, 2
                ),
                "difference_from_average_hours": round(
                    hours - average_hours, 2
                ),
            })

        results.sort(
            key=lambda row: row["workload_hours"],
            reverse=True,
        )

        return {
            "team_id": team_id,
            "days": days,
            "developer_count": count,
            "total_workload_hours": round(total_hours, 2),
            "average_workload_hours": round(average_hours, 2),
            "developers": results,
        }

    def get_workload_imbalance(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        workload = self.get_workload_distribution(
            team_id=team_id, days=days
        )

        average = workload["average_workload_hours"]
        results = []
        counts = {"High": 0, "Balanced": 0, "Low": 0}

        for dev in workload["developers"]:
            hours = dev["workload_hours"]

            if average == 0:
                category = "Balanced"
            elif hours > average * 1.25:
                category = "High"
            elif hours < average * 0.75:
                category = "Low"
            else:
                category = "Balanced"

            counts[category] += 1

            results.append({
                **dev,
                "workload_category": category,
            })

        return {
            "team_id": team_id,
            "days": days,
            "average_workload_hours": average,
            "workload_categories": counts,
            "developers": results,
        }
    def get_developer_burnout_risk(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        developers = self.get_developers(
            team_id=team_id, days=days
        )["developers"]

        results = []
        counts = {"Low": 0, "Medium": 0, "High": 0}

        for dev in developers:
            load = min(100.0, max(0.0, dev["avg_cognitive_load"]))
            flow_risk = 100.0 - min(100.0, dev["deep_flow_pct"])

            hours = dev["ide_hours"]
            recovery_risk = (
                min(100.0, dev["context_tax_hours"] / hours * 100)
                if hours > 0 else 0.0
            )

            interruption_risk = (
                min(100.0, dev["interruptions"] / hours * 20)
                if hours > 0 else 0.0
            )

            score = round(
                load * 0.40
                + recovery_risk * 0.25
                + interruption_risk * 0.20
                + flow_risk * 0.15,
                1,
            )

            category = (
                "High" if score >= 65
                else "Medium" if score >= 40
                else "Low"
            )

            counts[category] += 1

            results.append({
                "developer_id": dev["developer_id"],
                "name": dev["name"],
                "team_id": dev["team_id"],
                "risk_score": score,
                "risk_category": category,
            })

        results.sort(
            key=lambda d: d["risk_score"], reverse=True
        )

        return {
            "team_id": team_id,
            "days": days,
            "risk_categories": counts,
            "developers": results,
        }


    def get_team_focus_efficiency(
        self, days: int = 14
    ) -> dict[str, Any]:
        teams = self.get_team_comparison(days=days)["teams"]

        results = []
        counts = {"High": 0, "Medium": 0, "Low": 0}

        for team in teams:
            efficiency = team["deep_flow_pct"]

            category = (
                "High" if efficiency >= 60
                else "Medium" if efficiency >= 40
                else "Low"
            )

            counts[category] += 1

            results.append({
                "team_id": team["team_id"],
                "team_name": team["team_name"],
                "ide_hours": team["ide_hours"],
                "deep_flow_hours": team["deep_flow_hours"],
                "focus_efficiency_pct": efficiency,
                "efficiency_category": category,
            })

        results.sort(
            key=lambda t: t["focus_efficiency_pct"],
            reverse=True,
        )

        for rank, team in enumerate(results, start=1):
            team["rank"] = rank

        return {
            "days": days,
            "efficiency_categories": counts,
            "teams": results,
        }


    def get_team_burnout_risk(
        self, days: int = 14
    ) -> dict[str, Any]:
        developers = self.get_developer_burnout_risk(
            team_id="all", days=days
        )["developers"]

        results = []
        counts = {"Low": 0, "Medium": 0, "High": 0}

        for team_id, team_name in TEAMS.items():
            members = [
                dev for dev in developers
                if dev["team_id"] == team_id
            ]

            if not members:
                continue

            avg_risk = round(
                sum(dev["risk_score"] for dev in members)
                / len(members),
                1,
            )

            high_risk = sum(
                dev["risk_category"] == "High"
                for dev in members
            )

            category = (
                "High" if avg_risk >= 65
                else "Medium" if avg_risk >= 40
                else "Low"
            )

            counts[category] += 1

            results.append({
                "team_id": team_id,
                "team_name": team_name,
                "developer_count": len(members),
                "avg_risk_score": avg_risk,
                "high_risk_count": high_risk,
                "risk_category": category,
            })

        results.sort(
            key=lambda team: team["avg_risk_score"],
            reverse=True,
        )

        for rank, team in enumerate(results, start=1):
            team["rank"] = rank

        return {
            "days": days,
            "risk_categories": counts,
            "teams": results,
        }

    def get_productivity_consistency(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        events_df, _, _ = self._filter_scope(
            *self._load_tables(), team_id=team_id, days=days
        )

        results = []
        counts = {"High": 0, "Medium": 0, "Low": 0}

        for dev in DEVELOPERS:
            if team_id != "all" and dev.team_id != team_id:
                continue

            dev_events = events_df.filter(
                pl.col("developer_id") == dev.developer_id
            )

            output_events = dev_events.filter(
                pl.col("event_type").is_in(
                    ["commit", "ticket_closed"]
                )
            )

            daily_output = (
                output_events.group_by("event_date")
                .len()
                .sort("event_date")
            )

            values = (
                daily_output["len"].to_list()
                if not daily_output.is_empty() else []
            )

            active_days = len(values)
            total_output = sum(values)

            average = (
                total_output / active_days
                if active_days else 0.0
            )

            variance = (
                sum((v - average) ** 2 for v in values)
                / active_days
                if active_days else 0.0
            )

            deviation = variance ** 0.5

            consistency = (
                max(0.0, 100.0 * (1 - deviation / average))
                if average > 0 else 0.0
            )

            category = (
                "High" if consistency >= 75
                else "Medium" if consistency >= 50
                else "Low"
            )

            counts[category] += 1

            results.append({
                "developer_id": dev.developer_id,
                "name": dev.name,
                "team_id": dev.team_id,
                "active_days": active_days,
                "total_output": total_output,
                "average_daily_output": round(average, 2),
                "consistency_score": round(consistency, 1),
                "consistency_category": category,
            })

        results.sort(
            key=lambda d: d["consistency_score"],
            reverse=True
        )

        return {
            "team_id": team_id,
            "days": days,
            "consistency_categories": counts,
            "developers": results,
        }
    def get_developer_productivity_trends(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        events_df, _, _ = self._filter_scope(
            *self._load_tables(), team_id=team_id, days=days
        )

        results = []

        for dev in DEVELOPERS:
            if team_id != "all" and dev.team_id != team_id:
                continue

            output = events_df.filter(
                (pl.col("developer_id") == dev.developer_id)
                & pl.col("event_type").is_in(
                    ["commit", "ticket_closed"]
                )
            )

            dates = (
                output["event_date"].unique().sort().to_list()
                if not output.is_empty() else []
            )

            midpoint = len(dates) // 2
            previous_dates = dates[:midpoint]
            recent_dates = dates[midpoint:]

            previous = output.filter(
                pl.col("event_date").is_in(previous_dates)
            ).height if previous_dates else 0

            recent = output.filter(
                pl.col("event_date").is_in(recent_dates)
            ).height if recent_dates else 0

            previous_avg = (
                previous / len(previous_dates)
                if previous_dates else 0.0
            )

            recent_avg = (
                recent / len(recent_dates)
                if recent_dates else 0.0
            )

            change = (
                (recent_avg - previous_avg) / previous_avg * 100
                if previous_avg > 0 else 0.0
            )

            if not previous_dates:
                category = "Insufficient Data"
            elif change > 10:
                category = "Improving"
            elif change < -10:
                category = "Declining"
            else:
                category = "Stable"

            results.append({
                "developer_id": dev.developer_id,
                "name": dev.name,
                "team_id": dev.team_id,
                "previous_output": previous,
                "recent_output": recent,
                "previous_daily_average": round(previous_avg, 2),
                "recent_daily_average": round(recent_avg, 2),
                "change_pct": round(change, 2),
                "trend_category": category,
            })

        return {
            "team_id": team_id,
            "days": days,
            "developers": results,
        }


    def get_developer_focus_stability(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        _, flow_df, _ = self._filter_scope(
            *self._load_tables(), team_id=team_id, days=days
        )

        results = []
        counts = {"High": 0, "Medium": 0, "Low": 0}

        for dev in DEVELOPERS:
            if team_id != "all" and dev.team_id != team_id:
                continue

            blocks = flow_df.filter(
                pl.col("developer_id") == dev.developer_id
            )

            daily = (
                blocks.with_columns(
                    pl.when(pl.col("is_deep_flow") == 1)
                    .then(pl.col("duration_mins"))
                    .otherwise(0.0)
                    .alias("focus_mins")
                )
                .group_by("block_date")
                .agg(pl.col("focus_mins").sum())
                .sort("block_date")
            )

            values = (
                daily["focus_mins"].to_list()
                if not daily.is_empty() else []
            )

            active_days = len(values)
            total = sum(values)
            average = total / active_days if active_days else 0.0

            variance = (
                sum((v - average) ** 2 for v in values)
                / active_days
                if active_days else 0.0
            )

            deviation = variance ** 0.5

            score = (
                max(0.0, 100.0 * (1 - deviation / average))
                if average > 0 else 0.0
            )

            category = (
                "High" if score >= 75
                else "Medium" if score >= 50
                else "Low"
            )

            counts[category] += 1

            results.append({
                "developer_id": dev.developer_id,
                "name": dev.name,
                "team_id": dev.team_id,
                "active_days": active_days,
                "total_focus_hours": round(total / 60, 2),
                "average_daily_focus_hours": round(average / 60, 2),
                "focus_variability_hours": round(deviation / 60, 2),
                "stability_score": round(score, 1),
                "stability_category": category,
            })

        results.sort(
            key=lambda d: d["stability_score"],
            reverse=True,
        )

        return {
            "team_id": team_id,
            "days": days,
            "stability_categories": counts,
            "developers": results,
        }

    def get_team_focus_stability(
        self, days: int = 14
    ) -> dict[str, Any]:
        data = self.get_developer_focus_stability(
            team_id="all",
            days=days,
        )

        developers = data["developers"]
        teams = []
        counts = {"High": 0, "Medium": 0, "Low": 0}

        team_ids = sorted({
            dev["team_id"] for dev in developers
        })

        for team_id in team_ids:
            members = [
                dev for dev in developers
                if dev["team_id"] == team_id
            ]

            average = sum(
                dev["stability_score"] for dev in members
            ) / len(members)

            category = (
                "High" if average >= 75
                else "Medium" if average >= 50
                else "Low"
            )

            counts[category] += 1

            teams.append({
                "team_id": team_id,
                "developer_count": len(members),
                "average_stability_score": round(average, 1),
                "total_focus_hours": round(sum(
                    dev["total_focus_hours"] for dev in members
                ), 2),
                "high_stability_count": sum(
                    dev["stability_category"] == "High"
                    for dev in members
                ),
                "stability_category": category,
            })

        teams.sort(
            key=lambda team: team["average_stability_score"],
            reverse=True,
        )

        for rank, team in enumerate(teams, start=1):
            team["rank"] = rank

        return {
            "days": days,
            "team_count": len(teams),
            "stability_categories": counts,
            "teams": teams,
        }


    def get_team_productivity_consistency(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        developers = self.get_productivity_consistency(
            team_id=team_id,
            days=days,
        )["developers"]

        teams = []
        counts = {"High": 0, "Medium": 0, "Low": 0}

        team_ids = sorted({
            dev["team_id"] for dev in developers
        })

        for team_id in team_ids:
            members = [
                dev for dev in developers
                if dev["team_id"] == team_id
            ]

            average = sum(
                dev["consistency_score"] for dev in members
            ) / len(members)

            category = (
                "High" if average >= 75
                else "Medium" if average >= 50
                else "Low"
            )

            counts[category] += 1

            teams.append({
                "team_id": team_id,
                "developer_count": len(members),
                "average_consistency_score": round(average, 1),
                "total_output": sum(
                    dev["total_output"] for dev in members
                ),
                "high_consistency_count": sum(
                    dev["consistency_category"] == "High"
                    for dev in members
                ),
                "consistency_category": category,
            })

        teams.sort(
            key=lambda team: team["average_consistency_score"],
            reverse=True,
        )

        for rank, team in enumerate(teams, start=1):
            team["rank"] = rank

        return {
            "days": days,
            "team_count": len(teams),
            "consistency_categories": counts,
            "teams": teams,
        }


    def get_developer_context_switching(
        self, team_id: str = "all", days: int = 14
    ) -> dict[str, Any]:
        _, _, int_df = self._filter_scope(
            *self._load_tables(),
            team_id=team_id,
            days=days,
        )

        developers = self.get_developers(
            team_id=team_id,
            days=days,
        )["developers"]

        results = []
        counts = {"High": 0, "Medium": 0, "Low": 0}

        for dev in developers:
            events = int_df.filter(
                pl.col("developer_id") == dev["developer_id"]
            )

            total = events.height

            recovery_mins = (
                float(events["recovery_tax_mins"].sum())
                if total else 0.0
            )

            peak_count = (
                events.filter(
                    pl.col("in_peak_flow") == True
                ).height
                if total else 0
            )

            peak_pct = (
                peak_count / total * 100
                if total else 0.0
            )

            avg_recovery = (
                recovery_mins / total
                if total else 0.0
            )

            category = (
                "High" if peak_pct >= 60
                else "Medium" if peak_pct >= 30
                else "Low"
            )

            counts[category] += 1

            results.append({
                "developer_id": dev["developer_id"],
                "name": dev["name"],
                "team_id": dev["team_id"],
                "interruptions": total,
                "peak_interruptions": peak_count,
                "peak_interruption_pct": round(peak_pct, 1),
                "average_recovery_mins": round(avg_recovery, 2),
                "top_trigger": dev["top_interruption_trigger"],
                "severity_category": category,
            })

        results.sort(
            key=lambda row: row["peak_interruption_pct"],
            reverse=True,
        )

        return {
            "team_id": team_id,
            "days": days,
            "severity_categories": counts,
            "developers": results,
        }


