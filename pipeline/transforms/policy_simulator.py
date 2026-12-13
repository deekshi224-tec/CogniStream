"""Polars 'What-If' Notification Policy Simulator replaying historical event logs."""

from __future__ import annotations

from dataclasses import dataclass

import polars as pl

from pipeline.transforms.flow_engine import compute_flow_and_interruptions


@dataclass(frozen=True)
class PolicyConfig:
    team_id: str | None = "team-alpha"
    batch_ci_cd_alerts: bool = True
    protect_morning_focus: bool = True      # 09:00-12:00 focus shield
    protect_afternoon_focus: bool = False   # 14:00-17:00 focus shield
    mute_human_dms_in_flow: bool = False
    defer_jira_escalations: bool = False


def simulate_notification_policy(events_df: pl.DataFrame, policy: PolicyConfig) -> dict:
    """Replay raw events with policy filters applied and measure recovered cognitive flow."""
    scoped = events_df
    if policy.team_id and policy.team_id != "all":
        scoped = scoped.filter(pl.col("team_id") == policy.team_id)

    baseline = compute_flow_and_interruptions(scoped)

    # Build Polars suppression predicates representing deferred/batched notifications
    drop_conditions: list[pl.Expr] = []

    if policy.batch_ci_cd_alerts:
        drop_conditions.append(pl.col("category") == "interruption_ci_cd")

    focus_hours_expr = pl.lit(False)
    if policy.protect_morning_focus:
        focus_hours_expr = focus_hours_expr | ((pl.col("hour_of_day") >= 9) & (pl.col("hour_of_day") < 12))
    if policy.protect_afternoon_focus:
        focus_hours_expr = focus_hours_expr | ((pl.col("hour_of_day") >= 14) & (pl.col("hour_of_day") < 17))

    if policy.mute_human_dms_in_flow:
        drop_conditions.append(
            pl.col("category").is_in(["interruption_dm", "interruption_channel"]) & focus_hours_expr
        )

    if policy.defer_jira_escalations:
        drop_conditions.append(
            pl.col("category").is_in(["interruption_jira", "interruption_pr"]) & focus_hours_expr
        )

    if drop_conditions:
        combined_drop = drop_conditions[0]
        for cond in drop_conditions[1:]:
            combined_drop = combined_drop | cond
        simulated_events = scoped.filter(~combined_drop)
    else:
        simulated_events = scoped

    simulated = compute_flow_and_interruptions(simulated_events)

    def _summarize(flow_df: pl.DataFrame, int_df: pl.DataFrame) -> dict[str, float]:
        if flow_df.is_empty():
            return {
                "deep_flow_hours": 0.0,
                "total_ide_hours": 0.0,
                "deep_flow_pct": 0.0,
                "deep_flow_blocks": 0,
                "context_switching_tax_hours": 0.0,
                "peak_flow_loss_pct": 0.0,
                "avg_cognitive_load": 0.0,
                "interruptions_count": 0,
            }
        total_mins = float(flow_df["duration_mins"].sum())
        deep_mins = float(flow_df.filter(pl.col("is_deep_flow") == 1)["duration_mins"].sum())
        tax_mins = float(flow_df["recovery_tax_mins"].sum())
        peak_df = flow_df.filter(pl.col("is_peak_window") == 1)
        peak_dur = float(peak_df["duration_mins"].sum()) if not peak_df.is_empty() else 0.0
        peak_tax = float(peak_df["recovery_tax_mins"].sum()) if not peak_df.is_empty() else 0.0
        peak_denom = peak_dur + peak_tax

        return {
            "deep_flow_hours": round(deep_mins / 60.0, 2),
            "total_ide_hours": round(total_mins / 60.0, 2),
            "deep_flow_pct": round((deep_mins / total_mins * 100.0) if total_mins > 0 else 0.0, 1),
            "deep_flow_blocks": int(flow_df.filter(pl.col("is_deep_flow") == 1).height),
            "context_switching_tax_hours": round(tax_mins / 60.0, 2),
            "peak_flow_loss_pct": round((peak_tax / peak_denom * 100.0) if peak_denom > 0 else 0.0, 1),
            "avg_cognitive_load": round(float(flow_df["cognitive_load_score"].mean() or 0.0), 1),
            "interruptions_count": int(int_df.height),
        }

    base_stats = _summarize(baseline.flow_blocks_df, baseline.interruptions_df)
    sim_stats = _summarize(simulated.flow_blocks_df, simulated.interruptions_df)

    return {
        "team_id": policy.team_id or "all",
        "baseline": base_stats,
        "projected": sim_stats,
        "delta": {
            "deep_flow_hours_gained": round(sim_stats["deep_flow_hours"] - base_stats["deep_flow_hours"], 2),
            "deep_flow_pct_gained": round(sim_stats["deep_flow_pct"] - base_stats["deep_flow_pct"], 1),
            "deep_flow_blocks_gained": sim_stats["deep_flow_blocks"] - base_stats["deep_flow_blocks"],
            "tax_hours_saved": round(
                base_stats["context_switching_tax_hours"] - sim_stats["context_switching_tax_hours"], 2
            ),
            "peak_flow_loss_reduced_pct": round(
                base_stats["peak_flow_loss_pct"] - sim_stats["peak_flow_loss_pct"], 1
            ),
            "cognitive_load_reduction": round(
                base_stats["avg_cognitive_load"] - sim_stats["avg_cognitive_load"], 1
            ),
            "interruptions_prevented": base_stats["interruptions_count"] - sim_stats["interruptions_count"],
        },
    }
