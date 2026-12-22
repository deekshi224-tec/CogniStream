"""
Slack Messages Extractor for CogniStream
Pulls message data from Slack API (mock) and normalizes for storage.
Identifies bot/automated messages vs human messages for interruption analysis.
"""
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Iterator
from urllib.parse import urljoin

import httpx
import polars as pl
from pydantic import BaseModel, Field

from config.settings import get_settings, APIConfig

logger = logging.getLogger(__name__)


class SlackMessage(BaseModel):
    """Normalized Slack message model."""
    id: str  # Generated from ts
    channel_id: str
    channel_name: str
    user_id: str
    user_name: str
    is_bot: bool
    bot_type: str = ""  # ci, deploy, alert, jira, etc. Empty for human messages
    text: str
    ts: float  # Slack timestamp
    thread_ts: float | None
    is_thread_reply: bool
    event_type: str  # message, bot_message, etc.
    created_at: datetime
    raw: dict = Field(default_factory=dict)

    @classmethod
    def from_raw(cls, raw: dict, channel_name: str) -> "SlackMessage":
        ts = float(raw.get("ts", 0))
        thread_ts = raw.get("thread_ts")
        is_bot = raw.get("subtype") == "bot_message" or raw.get("bot_id") is not None
        bot_type = ""

        if is_bot:
            bot_name = raw.get("username", "").lower()
            if "ci" in bot_name or "build" in bot_name:
                bot_type = "ci"
            elif "deploy" in bot_name:
                bot_type = "deploy"
            elif "alert" in bot_name or "pager" in bot_name:
                bot_type = "alert"
            elif "jira" in bot_name:
                bot_type = "jira"
            else:
                bot_type = "other"

        return cls(
            id=f"slack_{raw.get('ts', '').replace('.', '_')}",
            channel_id=raw.get("channel", ""),
            channel_name=channel_name,
            user_id=raw.get("user", raw.get("bot_id", "")),
            user_name=raw.get("username", raw.get("user", "")),
            is_bot=is_bot,
            bot_type=bot_type,
            text=raw.get("text", ""),
            ts=ts,
            thread_ts=float(thread_ts) if thread_ts else None,
            is_thread_reply=thread_ts is not None,
            event_type=raw.get("type", "message"),
            created_at=datetime.fromtimestamp(ts),
            raw=raw,
        )


class SlackExtractor:
    """Extracts Slack messages from the API."""

    def __init__(self, settings=None):
        self.settings = settings or get_settings()
        self.slack_config = self.settings.apis.get("slack", APIConfig())
        self.client = httpx.Client(
            base_url=self.slack_config.base_url,
            timeout=30.0,
        )
        self._channel_cache: dict[str, str] = {}
        self._setup_auth(self.slack_config.auth)

    def _setup_auth(self, auth):
        if auth.type == "bot_token" and auth.token:
            self.client.headers["Authorization"] = f"Bearer {auth.token}"

    def fetch_channels(self) -> dict[str, str]:
        """Fetch and cache channel ID -> name mapping."""
        if self._channel_cache:
            return self._channel_cache

        response = self.client.get(self.slack_config.endpoints.channels)
        response.raise_for_status()
        data = response.json()
        self._channel_cache = {ch["id"]: ch["name"] for ch in data.get("channels", [])}
        return self._channel_cache

    def fetch_messages_page(
        self,
        channel: str | None = None,
        oldest: float | None = None,
        latest: float | None = None,
        cursor: str | None = None,
        limit: int = 200
    ) -> dict:
        """Fetch a single page of messages."""
        params = {"limit": limit}
        if channel:
            params["channel"] = channel
        if oldest:
            params["oldest"] = str(oldest)
        if latest:
            params["latest"] = str(latest)
        if cursor:
            params["cursor"] = cursor

        response = self.client.get(self.slack_config.endpoints.messages, params=params)
        response.raise_for_status()
        return response.json()

    def fetch_all_messages(
        self,
        since: datetime,
        until: datetime | None = None,
        channel: str | None = None
    ) -> Iterator[SlackMessage]:
        """Fetch all messages in a time range with pagination."""
        channel_map = self.fetch_channels()
        oldest = since.timestamp()
        latest = until.timestamp() if until else None
        per_page = self.slack_config.pagination.page_size
        max_pages = self.slack_config.pagination.max_pages

        channels_to_fetch = [channel] if channel else list(channel_map.keys())

        for ch_id in channels_to_fetch:
            ch_name = channel_map.get(ch_id, ch_id)
            cursor = None

            for page in range(max_pages):
                try:
                    data = self.fetch_messages_page(
                        channel=ch_id,
                        oldest=oldest,
                        latest=latest,
                        cursor=cursor,
                        limit=per_page
                    )
                except httpx.HTTPError as e:
                    logger.error(f"Failed to fetch messages for {ch_name} page {page}: {e}")
                    break

                messages = data.get("messages", [])
                if not messages:
                    break

                for raw in messages:
                    yield SlackMessage.from_raw(raw, ch_name)

                if not data.get("has_more", False):
                    break

                cursor = data.get("response_metadata", {}).get("next_cursor")
                if not cursor:
                    break

    def extract_to_dataframe(
        self,
        since: datetime,
        until: datetime | None = None,
        channel: str | None = None
    ) -> pl.DataFrame:
        """Extract messages and return as Polars DataFrame."""
        messages = list(self.fetch_all_messages(since, until, channel))

        if not messages:
            logger.warning("No messages extracted")
            return pl.DataFrame(schema={
                "id": pl.String,
                "channel_id": pl.String,
                "channel_name": pl.String,
                "user_id": pl.String,
                "user_name": pl.String,
                "is_bot": pl.Boolean,
                "bot_type": pl.String,
                "text": pl.String,
                "ts": pl.Float64,
                "thread_ts": pl.Float64,
                "is_thread_reply": pl.Boolean,
                "event_type": pl.String,
                "created_at": pl.Datetime("us", "UTC"),
                "raw": pl.String,
            })

        df = pl.DataFrame([m.model_dump() for m in messages])
        df = df.with_columns(pl.col("raw").map_elements(json.dumps, return_dtype=pl.String))
        logger.info(f"Extracted {len(df)} Slack messages")
        return df

    def extract_incremental(self, last_cursor: datetime | None = None) -> pl.DataFrame:
        """Extract messages since last cursor."""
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

    with SlackExtractor() as extractor:
        df = extractor.extract_incremental()
        print(df.head(10))
        print(f"\nTotal messages: {len(df)}")
        print(f"Bot messages: {df.filter(pl.col('is_bot')).height}")
        print(f"Human messages: {df.filter(~pl.col('is_bot')).height}")
        print(f"Bot types: {df.filter(pl.col('is_bot'))['bot_type'].unique().to_list()}")
        print(f"Channels: {df['channel_name'].unique().to_list()}")


if __name__ == "__main__":
    main()