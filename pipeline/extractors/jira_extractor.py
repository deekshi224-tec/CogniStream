"""Mock Jira API extractor generating ticket closures and mid-flow priority escalations."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pipeline.config import DEVELOPERS
from pipeline.extractors.base import build_event, get_work_days, is_weekday, seeded_rng


def extract_jira_events(end_date: datetime | None = None, lookback_days: int = 14) -> list[dict[str, Any]]:
    """Simulate Jira ticket completions (vanity output) and unplanned priority escalations."""
    events: list[dict[str, Any]] = []
    days = get_work_days(end_date, lookback_days)

    for day in days:
        if not is_weekday(day):
            continue
        rng = seeded_rng("jira-cloud-api", day)

        for dev in DEVELOPERS:
            # Closed tickets (output metric)
            closed_count = rng.randint(1, 3) if dev.team_id == "team-alpha" else rng.randint(1, 2)
            for idx in range(closed_count):
                events.append(
                    build_event(
                        event_id=f"jira-close-{dev.developer_id}-{day:%Y%m%d}-{idx}",
                        timestamp=day.replace(hour=rng.choice([11, 16]), minute=rng.randint(10, 50)),
                        dev=dev,
                        source="jira",
                        event_type="ticket_closed",
                        category="output_ticket",
                        severity="none",
                        duration_mins=0.0,
                        is_automated=False,
                        channel_or_repo="ENG-BOARD",
                        summary=f"Resolved ENG-{rng.randint(1200, 3999)}",
                        metadata={"story_points": rng.choice([1, 2, 3, 5])},
                    )
                )

            # Mid-flow Jira escalations / unplanned bug reassignments
            if rng.random() < dev.jira_churn_rate:
                hr = rng.choice([10, 15])
                events.append(
                    build_event(
                        event_id=f"jira-esc-{dev.developer_id}-{day:%Y%m%d}",
                        timestamp=day.replace(hour=hr, minute=rng.randint(12, 46)),
                        dev=dev,
                        source="jira",
                        event_type="priority_escalation",
                        category="interruption_jira",
                        severity="high",
                        duration_mins=0.0,
                        is_automated=False,
                        channel_or_repo="ENG-TRIAGE",
                        summary=f"P1 Bug reassigned mid-sprint: ENG-{rng.randint(4000, 4999)}",
                        metadata={"trigger_source": "jira_escalation"},
                    )
                )

    return events
