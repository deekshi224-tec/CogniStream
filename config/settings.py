"""
CogniStream Configuration Settings
Uses Pydantic Settings for type-safe configuration management.
"""
import os
from pathlib import Path
from typing import Any
from functools import lru_cache

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class APIAuthConfig(BaseSettings):
    type: str = "none"
    token: str | None = None


class APIPaginationConfig(BaseSettings):
    page_size: int = 100
    max_pages: int = 10


class APIEndpointsConfig(BaseSettings):
    events: str = "/api/events"
    repos: str = "/api/repos"
    messages: str = "/api/messages"
    channels: str = "/api/channels"
    users: str = "/api/users"
    activity: str = "/api/activity"
    sessions: str = "/api/sessions"


class APIConfig(BaseSettings):
    base_url: str = "http://localhost:8000"
    endpoints: APIEndpointsConfig = Field(default_factory=APIEndpointsConfig)
    auth: APIAuthConfig = Field(default_factory=APIAuthConfig)
    pagination: APIPaginationConfig = Field(default_factory=APIPaginationConfig)


class ExtractionConfig(BaseSettings):
    cron: str = "0 2 * * *"
    lookback_hours: int = 26
    batch_size: int = 1000
    retry_max_attempts: int = 3
    retry_backoff_seconds: int = 5


class StorageClickHouseConfig(BaseSettings):
    host: str = "localhost"
    port: int = 8123
    database: str = "cognistream"
    user: str = "default"
    password: str | None = None


class StorageConfig(BaseSettings):
    type: str = "sqlite"
    path: str = "./data/cognistream.db"
    clickhouse: StorageClickHouseConfig = Field(default_factory=StorageClickHouseConfig)


class LoggingConfig(BaseSettings):
    level: str = "INFO"
    format: str = "json"
    file: str = "./logs/extraction.log"


class AirflowDefaultArgsConfig(BaseSettings):
    owner: str = "cognistream"
    depends_on_past: bool = False
    start_date: str = "2024-01-01"
    retries: int = 1
    retry_delay_minutes: int = 5


class AirflowConfig(BaseSettings):
    dags_folder: str = "./dags"
    default_args: AirflowDefaultArgsConfig = Field(default_factory=AirflowDefaultArgsConfig)


class Settings(BaseSettings):
    """Main application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_nested_delimiter="__",
        extra="ignore",
    )

    apis: dict[str, APIConfig] = Field(default_factory=dict)
    extraction: ExtractionConfig = Field(default_factory=ExtractionConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    airflow: AirflowConfig = Field(default_factory=AirflowConfig)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Settings":
        """Load settings from YAML file."""
        with open(path) as f:
            data = yaml.safe_load(f)
        return cls(**data)


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    config_path = Path(__file__).parent / "settings.yaml"
    if config_path.exists():
        return Settings.from_yaml(config_path)
    return Settings()


# For backwards compatibility
settings = get_settings()