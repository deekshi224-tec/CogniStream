"""Shared utilities for deterministic mock developer API extraction."""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta, timezone
from typing import Any

from pipeline.config import DeveloperProfile


def seeded_rng(salt: str, ref_date: datetime) -> random.Random:
    """Create a deterministic RNG scoped to an extractor name and date."""
    digest = hashlib.sha256(f"{salt}:{ref_date.strftime('%Y-%m-%d')}".encode()).hexdigest()
    return random.Random(int(digest[:16], 16))


def get_work_days(end_date: datetime | None = None, lookback_days: int = 14) -> list[datetime]:
    """Return UTC midnight datetimes for the lookback window ending on end_date."""
    anchor = (end_date or datetime.now(timezone.utc)).replace(
        hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc
    )
    return [anchor - timedelta(days=offset) for offset in range(lookback_days - 1, -1, -1)]


def is_weekday(day: datetime) -> bool:
    return day.weekday() < 5


def build_event(
    *,
    event_id: str,
    timestamp: datetime,
    dev: DeveloperProfile,
    source: str,
    event_type: str,
    category: str,
    severity: str = "none",
    duration_mins: float = 0.0,
    is_automated: bool = False,
    channel_or_repo: str = "",
    summary: str = "",
    lines_changed: int = 0,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a canonical raw API payload record."""
    return {
        "event_id": event_id,
        "timestamp": timestamp.astimezone(timezone.utc).isoformat(),
        "team_id": dev.team_id,
        "team_name": dev.team_name,
        "developer_id": dev.developer_id,
        "developer_name": dev.name,
        "source": source,
        "event_type": event_type,
        "category": category,
        "severity": severity,
        "duration_mins": round(float(duration_mins), 2),
        "is_automated": bool(is_automated),
        "channel_or_repo": channel_or_repo or dev.primary_repo,
        "summary": summary,
        "lines_changed": int(lines_changed),
        "metadata": metadata or {},
    }
