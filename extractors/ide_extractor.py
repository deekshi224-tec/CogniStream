"""
IDE Activity Extractor for CogniStream
Pulls coding activity data from IDE telemetry API (mock) and normalizes for storage.
Calculates sessions, flow states, and productivity metrics.
"""
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Iterator

import httpx
import polars as pl
from pydantic import BaseModel, Field

from config.settings import get_settings, APIConfig

logger = logging.getLogger(__name__)


class IDEEvent(BaseModel):
    """Normalized IDE activity event model."""
    id: str
    user_id: str
    user_name: str
    editor: str
    os: str
    team: str
    project: str
    project_path: str
    activity_type: str
    language: str
    file_path: str | None
    start_time: datetime
    end_time: datetime
    duration_seconds: int
    lines_changed: int
    characters_typed: int
    cursor_moves: int
    metadata: dict = Field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: dict) -> "IDEEvent":
        start_time_str = raw["start_time"]
        end_time_str = raw["end_time"]
        # Handle various ISO formats: Z, +00:00, +00:00Z
        for ts_str in [start_time_str, end_time_str]:
            # Replace +00:00Z with +00:00
            ts_str = ts_str.replace("+00:00Z", "+00:00")
            # Replace trailing Z with +00:00
            if ts_str.endswith("Z"):
                ts_str = ts_str[:-1] + "+00:00"
            # If no timezone info, add +00:00
            elif not ("+" in ts_str or ts_str.endswith("Z")):
                ts_str = ts_str + "+00:00"
        
        return cls(
            id=raw["id"],
            user_id=raw["user_id"],
            user_name=raw["user_name"],
            editor=raw["editor"],
            os=raw["os"],
            team=raw["team"],
            project=raw["project"],
            project_path=raw["project_path"],
            activity_type=raw["activity_type"],
            language=raw["language"],
            file_path=raw.get("file_path"),
            start_time=datetime.fromisoformat(start_time_str.replace("+00:00Z", "+00:00").replace("Z", "+00:00")),
            end_time=datetime.fromisoformat(end_time_str.replace("+00:00Z", "+00:00").replace("Z", "+00:00")),
            duration_seconds=raw["duration_seconds"],
            lines_changed=raw["metadata"].get("lines_changed", 0),
            characters_typed=raw["metadata"].get("characters_typed", 0),
            cursor_moves=raw["metadata"].get("cursor_moves", 0),
            metadata={k: v for k, v in raw["metadata"].items()
                      if k not in ["lines_changed", "characters_typed", "cursor_moves"]},
        )


class IDESession(BaseModel):
    """Aggregated IDE session model."""
    session_id: str
    user_id: str
    user_name: str
    team: str
    project: str
    editor: str
    start_time: datetime
    end_time: datetime
    total_duration_seconds: int
    activity_breakdown: dict  # activity_type -> seconds
    files_touched: list[str]
    languages: list[str]
    total_lines_changed: int
    total_characters_typed: int
    is_flow_session: bool
    flow_percentage: float = 0.0  # % of session in flow activities


class IDEExtractor:
    """Extracts IDE activity events and sessions from the API."""

    def __init__(self, settings=None):
        self.settings = settings or get_settings()
        self.ide_config = self.settings.apis.get("ide", APIConfig())
        self.client = httpx.Client(
            base_url=self.ide_config.base_url,
            timeout=30.0,
        )

    def fetch_events_page(
        self,
        page: int = 1,
        per_page: int = 500,
        since: datetime | None = None,
        until: datetime | None = None,
        user_id: str | None = None
    ) -> dict:
        """Fetch a single page of activity events."""
        params = {"page": page, "per_page": per_page}
        if since:
            params["since"] = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        if until:
            params["until"] = until.strftime("%Y-%m-%dT%H:%M:%SZ")
        if user_id:
            params["user_id"] = user_id

        response = self.client.get(self.ide_config.endpoints.activity, params=params)
        response.raise_for_status()
        return response.json()

    def fetch_sessions_page(
        self,
        since: datetime | None = None,
        until: datetime | None = None,
        user_id: str | None = None
    ) -> dict:
        """Fetch aggregated sessions."""
        params = {}
        if since:
            params["since"] = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        if until:
            params["until"] = until.strftime("%Y-%m-%dT%H:%M:%SZ")
        if user_id:
            params["user_id"] = user_id

        response = self.client.get(self.ide_config.endpoints.sessions, params=params)
        response.raise_for_status()
        return response.json()

    def fetch_all_events(
        self,
        since: datetime,
        until: datetime | None = None,
        user_id: str | None = None
    ) -> Iterator[IDEEvent]:
        """Fetch all events in a time range with pagination."""
        per_page = self.ide_config.pagination.page_size
        max_pages = self.ide_config.pagination.max_pages

        for page in range(1, max_pages + 1):
            try:
                data = self.fetch_events_page(page, per_page, since, until, user_id)
            except httpx.HTTPError as e:
                logger.error(f"Failed to fetch events page {page}: {e}")
                break

            events = data.get("events", [])
            if not events:
                break

            for raw in events:
                yield IDEEvent.from_raw(raw)

            if not data.get("has_more", False) or len(events) < per_page:
                break

    def fetch_all_sessions(
        self,
        since: datetime,
        until: datetime | None = None,
        user_id: str | None = None
    ) -> list[IDESession]:
        """Fetch all sessions in a time range."""
        try:
            data = self.fetch_sessions_page(since, until, user_id)
            return [IDESession(**s) for s in data.get("sessions", [])]
        except httpx.HTTPError as e:
            logger.error(f"Failed to fetch sessions: {e}")
            return []

    def extract_events_to_dataframe(
        self,
        since: datetime,
        until: datetime | None = None,
        user_id: str | None = None
    ) -> pl.DataFrame:
        """Extract events and return as Polars DataFrame."""
        events = list(self.fetch_all_events(since, until, user_id))

        if not events:
            logger.warning("No IDE events extracted")
            return pl.DataFrame(schema={
                "id": pl.String,
                "user_id": pl.String,
                "user_name": pl.String,
                "editor": pl.String,
                "os": pl.String,
                "team": pl.String,
                "project": pl.String,
                "project_path": pl.String,
                "activity_type": pl.String,
                "language": pl.String,
                "file_path": pl.String,
                "start_time": pl.Datetime("us", "UTC"),
                "end_time": pl.Datetime("us", "UTC"),
                "duration_seconds": pl.Int64,
                "lines_changed": pl.Int64,
                "characters_typed": pl.Int64,
                "cursor_moves": pl.Int64,
                "metadata": pl.String,
            })

        df = pl.DataFrame([e.model_dump() for e in events])
        df = df.with_columns(pl.col("metadata").map_elements(json.dumps, return_dtype=pl.String))
        logger.info(f"Extracted {len(df)} IDE events")
        return df

    def extract_sessions_to_dataframe(
        self,
        since: datetime,
        until: datetime | None = None,
        user_id: str | None = None
    ) -> pl.DataFrame:
        """Extract sessions and return as Polars DataFrame."""
        sessions = self.fetch_all_sessions(since, until, user_id)

        if not sessions:
            logger.warning("No IDE sessions extracted")
            return pl.DataFrame(schema={
                "session_id": pl.String,
                "user_id": pl.String,
                "user_name": pl.String,
                "team": pl.String,
                "project": pl.String,
                "editor": pl.String,
                "start_time": pl.Datetime("us", "UTC"),
                "end_time": pl.Datetime("us", "UTC"),
                "total_duration_seconds": pl.Int64,
                "activity_breakdown": pl.String,
                "files_touched": pl.String,
                "languages": pl.String,
                "total_lines_changed": pl.Int64,
                "total_characters_typed": pl.Int64,
                "is_flow_session": pl.Boolean,
                "flow_percentage": pl.Float64,
            })

        sessions_data = []
        for s in sessions:
            d = s.model_dump()
            # Serialize list/dict fields to JSON strings
            for col in ["activity_breakdown", "files_touched", "languages"]:
                if col in d and not isinstance(d[col], str):
                    d[col] = json.dumps(d[col])
            sessions_data.append(d)
        
        df = pl.DataFrame(sessions_data)
        logger.info(f"Extracted {len(df)} IDE sessions")
        return df

    def extract_incremental_events(self, last_cursor: datetime | None = None) -> pl.DataFrame:
        """Extract events since last cursor."""
        lookback = timedelta(hours=self.settings.extraction.lookback_hours)
        since = last_cursor or (datetime.utcnow() - lookback)
        until = datetime.utcnow()
        return self.extract_events_to_dataframe(since, until)

    def extract_incremental_sessions(self, last_cursor: datetime | None = None) -> pl.DataFrame:
        """Extract sessions since last cursor."""
        lookback = timedelta(hours=self.settings.extraction.lookback_hours)
        since = last_cursor or (datetime.utcnow() - lookback)
        until = datetime.utcnow()
        return self.extract_sessions_to_dataframe(since, until)

    def close(self):
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


def main():
    """CLI entry point for testing extraction."""
    import structlog
    structlog.configure(
        processors=[structlog.dev.ConsoleRenderer()],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
    )

    logging.basicConfig(level=logging.INFO)

    with IDEExtractor() as extractor:
        print("=== Events ===")
        events_df = extractor.extract_incremental_events()
        print(events_df.head(10))
        print(f"\nTotal events: {len(events_df)}")
        print(f"Users: {events_df['user_id'].unique().to_list()}")
        print(f"Activity types: {events_df['activity_type'].value_counts()}")

        print("\n=== Sessions ===")
        sessions_df = extractor.extract_incremental_sessions()
        print(sessions_df.head(10))
        print(f"\nTotal sessions: {len(sessions_df)}")
        print(f"Flow sessions: {sessions_df.filter(pl.col('is_flow_session')).height}")
        print(f"Avg session duration: {sessions_df['total_duration_seconds'].mean() / 60:.1f} min")


if __name__ == "__main__":
    main()