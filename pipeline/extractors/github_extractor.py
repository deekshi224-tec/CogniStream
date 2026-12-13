"""Mock GitHub API extractor generating commits, lines changed, and PR review pings."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pipeline.config import DEVELOPERS
from pipeline.extractors.base import build_event, get_work_days, is_weekday, seeded_rng

COMMIT_TITLES = [
    "feat: add idempotency key validation to event router",
    "fix: guard nil pointer in downstream retry backoff",
    "refactor: extract Polars sessionizer window expression",
    "perf: switch ClickHouse partition key to monthly bucket",
    "chore: bump workflow runner concurrency limits",
]


def extract_github_events(end_date: datetime | None = None, lookback_days: int = 14) -> list[dict[str, Any]]:
    """Simulate GitHub commits (output metrics) and urgent PR review pings."""
    events: list[dict[str, Any]] = []
    days = get_work_days(end_date, lookback_days)

    for day in days:
        if not is_weekday(day):
            continue
        rng = seeded_rng("github-rest-api", day)

        for dev in DEVELOPERS:
            # Commits: Team A pushes plenty of small commits (proving vanity output metric trap)
            num_commits = max(1, round(rng.uniform(2.5, 5.2) * dev.commit_velocity))
            for idx in range(num_commits):
                hr = rng.choice([10, 11, 14, 15, 16])
                mn = rng.randint(2, 55)
                loc = rng.randint(45, 290)
                events.append(
                    build_event(
                        event_id=f"gh-commit-{dev.developer_id}-{day:%Y%m%d}-{idx}",
                        timestamp=day.replace(hour=hr, minute=mn),
                        dev=dev,
                        source="github",
                        event_type="commit",
                        category="output_commit",
                        severity="none",
                        duration_mins=0.0,
                        is_automated=False,
                        channel_or_repo=dev.primary_repo,
                        summary=rng.choice(COMMIT_TITLES),
                        lines_changed=loc,
                        metadata={"sha": f"{rng.randint(10**7, 10**8 - 1):x}", "branch": "main"},
                    )
                )

            # Urgent PR review requests that interrupt afternoon coding
            if rng.random() < (0.28 if dev.team_id != "team-gamma" else 0.12):
                events.append(
                    build_event(
                        event_id=f"gh-pr-{dev.developer_id}-{day:%Y%m%d}",
                        timestamp=day.replace(hour=14, minute=rng.randint(45, 58)),
                        dev=dev,
                        source="github",
                        event_type="pr_review_requested",
                        category="interruption_pr",
                        severity="medium",
                        duration_mins=0.0,
                        is_automated=False,
                        channel_or_repo=dev.primary_repo,
                        summary=f"Urgent review requested on {dev.primary_repo}#PR-{rng.randint(400, 950)}",
                        metadata={"trigger_source": "github_pr_ping"},
                    )
                )

    return events
