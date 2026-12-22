"""
GitHub Events Extractor for CogniStream
Pulls event data from GitHub API (mock) and normalizes for storage.
"""
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterator
from urllib.parse import urljoin

import httpx
import polars as pl
from pydantic import BaseModel, Field

from config.settings import get_settings, APIConfig

logger = logging.getLogger(__name__)


class GitHubEvent(BaseModel):
    """Normalized GitHub event model."""
    id: str
    type: str
    actor_id: int
    actor_login: str
    repo_id: int
    repo_name: str
    created_at: datetime
    payload: dict = Field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: dict) -> "GitHubEvent":
        created_at_str = raw["created_at"]
        if created_at_str.endswith("Z"):
            created_at_str = created_at_str.replace("Z", "+00:00")
        elif not ("+" in created_at_str or created_at_str.endswith("Z")):
            created_at_str = created_at_str + "+00:00"
        
        return cls(
            id=raw["id"],
            type=raw["type"],
            actor_id=raw["actor"]["id"],
            actor_login=raw["actor"]["login"],
            repo_id=raw["repo"]["id"],
            repo_name=raw["repo"]["name"],
            created_at=datetime.fromisoformat(created_at_str),
            payload=raw.get("payload", {}),
        )


class GitHubExtractor:
    """Extracts GitHub events from the API."""

    def __init__(self, settings=None):
        self.settings = settings or get_settings()
        self.github_config = self.settings.apis.get("github", APIConfig())
        self.client = httpx.Client(
            base_url=self.github_config.base_url,
            timeout=30.0,
            headers={"Accept": "application/vnd.github+json"},
        )
        self._setup_auth(self.github_config.auth)

    def _setup_auth(self, auth):
        if auth.type == "token" and auth.token:
            self.client.headers["Authorization"] = f"Bearer {auth.token}"

    def fetch_events_page(self, page: int, per_page: int, since: datetime | None = None, until: datetime | None = None) -> list[dict]:
        """Fetch a single page of events."""
        params = {"page": page, "per_page": per_page}
        if since:
            params["since"] = since.strftime("%Y-%m-%dT%H:%M:%SZ")
        if until:
            params["until"] = until.strftime("%Y-%m-%dT%H:%M:%SZ")

        response = self.client.get(self.github_config.endpoints.events, params=params)
        response.raise_for_status()
        return response.json()

    def fetch_all_events(self, since: datetime, until: datetime | None = None) -> Iterator[GitHubEvent]:
        """Fetch all events in a time range with pagination."""
        per_page = self.github_config.pagination.page_size
        max_pages = self.github_config.pagination.max_pages

        for page in range(1, max_pages + 1):
            try:
                raw_events = self.fetch_events_page(page, per_page, since, until)
            except httpx.HTTPError as e:
                logger.error(f"Failed to fetch page {page}: {e}")
                break

            if not raw_events:
                logger.info(f"No more events at page {page}")
                break

            for raw in raw_events:
                event_time = datetime.fromisoformat(raw["created_at"].replace("Z", "+00:00"))
                # Make timezone-naive for comparison
                if event_time.tzinfo is not None:
                    event_time = event_time.replace(tzinfo=None)
                if until and event_time > until:
                    continue
                yield GitHubEvent.from_raw(raw)

            if len(raw_events) < per_page:
                break

    def extract_to_dataframe(self, since: datetime, until: datetime | None = None) -> pl.DataFrame:
        """Extract events and return as Polars DataFrame."""
        events = list(self.fetch_all_events(since, until))

        if not events:
            logger.warning("No events extracted")
            return pl.DataFrame(schema={
                "id": pl.String,
                "type": pl.String,
                "actor_id": pl.Int64,
                "actor_login": pl.String,
                "repo_id": pl.Int64,
                "repo_name": pl.String,
                "created_at": pl.Datetime("us", "UTC"),
                "payload": pl.String,  # Store as JSON string
            })

        df = pl.DataFrame([e.model_dump() for e in events])
        # Serialize payload to JSON string for storage
        df = df.with_columns(pl.col("payload").map_elements(json.dumps, return_dtype=pl.String))
        logger.info(f"Extracted {len(df)} GitHub events")
        return df

    def extract_incremental(self, last_cursor: datetime | None = None) -> pl.DataFrame:
        """Extract events since last cursor (for incremental loads)."""
        lookback = timedelta(hours=self.settings.extraction.lookback_hours)
        since = last_cursor or (datetime.utcnow() - lookback)
        until = datetime.utcnow()
        return self.extract_to_dataframe(since, until)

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

    with GitHubExtractor() as extractor:
        df = extractor.extract_incremental()
        print(df.head(10))
        print(f"\nTotal events: {len(df)}")
        print(f"Event types: {df['type'].unique().to_list()}")
        print(f"Actors: {df['actor_login'].unique().to_list()}")
        print(f"Repos: {df['repo_name'].unique().to_list()}")


if __name__ == "__main__":
    main()