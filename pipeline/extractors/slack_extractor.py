"""Mock Slack API extractor simulating automated CI/CD alerts, DMs, and @channel pings."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from pipeline.config import DEVELOPERS
from pipeline.extractors.base import build_event, get_work_days, is_weekday, seeded_rng

CI_CD_CHANNELS = ["#ci-cd-alerts", "#deploy-bot-prod", "#build-matrix-ci"]
CI_CD_MESSAGES = [
    "Build #4821 failed on integration-suite (flaky timeout in redis-lock)",
    "PR preview environment provisioned — artifact checksum mismatch warning",
    "Canary deployment #1192 latency spike detected (>380ms p99)",
    "Pipeline stage `docker-layer-cache` retried (attempt 2/3)",
    "Dependency vulnerability scan flagged 2 transitive advisories",
]
DM_MESSAGES = [
    "Quick question on the gateway retry policy — got 2 mins?",
    "Hey, can you check why staging auth token expired?",
    "Customer escalated latency on tenant-42, mind hopping on a huddle?",
    "Reviewing your schema PR — why did we drop the composite index?",
]


def extract_slack_events(end_date: datetime | None = None, lookback_days: int = 14) -> list[dict[str, Any]]:
    """Simulate Slack messages & automated bot alerts intersecting IDE coding windows."""
    events: list[dict[str, Any]] = []
    days = get_work_days(end_date, lookback_days)

    for day in days:
        if not is_weekday(day):
            continue
        rng = seeded_rng("slack-events-api", day)

        for dev in DEVELOPERS:
            # 1. Automated CI/CD Slack alerts during peak IDE windows (09:30-11:55 and 14:10-16:50)
            # Team A receives frequent poorly-timed alerts mid-flow (~40% peak flow loss)
            peak_slots = [
                (9, rng.randint(42, 55)),
                (10, rng.randint(25, 38)),
                (11, rng.randint(10, 24)),
                (14, rng.randint(22, 36)),
                (15, rng.randint(12, 28)),
                (16, rng.randint(2, 18)),
            ]
            for idx, (hr, mn) in enumerate(peak_slots):
                if rng.random() < dev.ci_cd_alert_rate:
                    ts = day.replace(hour=hr, minute=0) + timedelta(minutes=mn)
                    events.append(
                        build_event(
                            event_id=f"slack-cicd-{dev.developer_id}-{day:%Y%m%d}-{idx}",
                            timestamp=ts,
                            dev=dev,
                            source="slack",
                            event_type="ci_cd_alert",
                            category="interruption_ci_cd",
                            severity="high",
                            duration_mins=0.0,
                            is_automated=True,
                            channel_or_repo=rng.choice(CI_CD_CHANNELS),
                            summary=rng.choice(CI_CD_MESSAGES),
                            metadata={"bot_id": "B-CICD-01", "trigger_source": "slack_ci_cd"},
                        )
                    )

            # Team C receives batched CI/CD digest safely during lunch/EOD (non-interrupting)
            if dev.team_id == "team-gamma":
                for digest_idx, (hr, mn) in enumerate([(12, 35), (17, 30)]):
                    events.append(
                        build_event(
                            event_id=f"slack-digest-{dev.developer_id}-{day:%Y%m%d}-{digest_idx}",
                            timestamp=day.replace(hour=hr, minute=mn),
                            dev=dev,
                            source="slack",
                            event_type="ci_cd_digest",
                            category="async_digest",
                            severity="low",
                            duration_mins=0.0,
                            is_automated=True,
                            channel_or_repo="#ci-digest",
                            summary="Batched CI/CD summary digest (non-interrupting focus policy)",
                            metadata={"bot_id": "B-DIGEST", "batched": True},
                        )
                    )

            # 2. Human Slack DMs & @channel mentions
            dm_slots = [(10, rng.randint(15, 38)), (15, rng.randint(5, 30))]
            for idx, (hr, mn) in enumerate(dm_slots):
                if rng.random() < dev.human_ping_rate:
                    is_dm = rng.random() < 0.72
                    ts = day.replace(hour=hr, minute=mn) + timedelta(minutes=rng.randint(0, 8))
                    events.append(
                        build_event(
                            event_id=f"slack-human-{dev.developer_id}-{day:%Y%m%d}-{idx}",
                            timestamp=ts,
                            dev=dev,
                            source="slack",
                            event_type="direct_message" if is_dm else "channel_mention",
                            category="interruption_dm" if is_dm else "interruption_channel",
                            severity="medium" if is_dm else "low",
                            duration_mins=0.0,
                            is_automated=False,
                            channel_or_repo="@dm" if is_dm else "#eng-all",
                            summary=rng.choice(DM_MESSAGES),
                            metadata={"trigger_source": "slack_dm" if is_dm else "slack_channel"},
                        )
                    )

    return events
