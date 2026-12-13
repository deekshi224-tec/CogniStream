"""Mock VSCode Activity Watch API extractor generating IDE coding focus sessions."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from pipeline.config import DEVELOPERS
from pipeline.extractors.base import build_event, get_work_days, is_weekday, seeded_rng


def extract_ide_events(end_date: datetime | None = None, lookback_days: int = 14) -> list[dict[str, Any]]:
    """Simulate VSCode Activity Watch heartbeats across morning & afternoon coding blocks."""
    events: list[dict[str, Any]] = []
    days = get_work_days(end_date, lookback_days)

    for day in days:
        if not is_weekday(day):
            continue
        rng = seeded_rng("vscode-activity-watch", day)

        for dev in DEVELOPERS:
            # Morning deep work window (~09:05 to ~12:15) & afternoon window (~13:45 to ~17:15)
            sessions = [
                (9, rng.randint(5, 22), rng.randint(155, 195)),
                (13, rng.randint(40, 58), rng.randint(165, 205)),
            ]
            for idx, (start_hr, start_min, total_mins) in enumerate(sessions):
                session_start = day.replace(hour=start_hr, minute=start_min)
                # Emit 5-minute IDE focus heartbeats to allow realistic Polars sessionization
                elapsed = 0
                step = 5
                while elapsed < total_mins:
                    hb_ts = session_start + timedelta(minutes=elapsed)
                    hb_dur = min(step, total_mins - elapsed)
                    events.append(
                        build_event(
                            event_id=f"ide-{dev.developer_id}-{day:%Y%m%d}-{idx}-{elapsed}",
                            timestamp=hb_ts,
                            dev=dev,
                            source="ide",
                            event_type="vscode_heartbeat",
                            category="deep_work",
                            severity="none",
                            duration_mins=hb_dur,
                            is_automated=False,
                            channel_or_repo=dev.primary_repo,
                            summary=f"Active VSCode focus in {dev.primary_repo}",
                            metadata={
                                "editor": "vscode",
                                "window_index": idx,
                                "language": "python" if "team-beta" in dev.team_id else "typescript" if "team-gamma" in dev.team_id else "go",
                                "is_debugging": rng.random() < 0.18,
                            },
                        )
                    )
                    elapsed += step

    return events
