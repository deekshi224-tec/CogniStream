
"""Pydantic response and request models for CogniStream API."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field, field_validator


class PolicySimulationRequest(BaseModel):
    team_id: str = Field(
        default="team-alpha",
        min_length=1,
        description="Team ID or 'all'"
    )
    batch_ci_cd_alerts: bool = Field(default=True, description="Batch CI/CD Slack alerts into scheduled digests")
    protect_morning_focus: bool = Field(default=True, description="Protect 09:00-12:00 peak cognitive window")
    protect_afternoon_focus: bool = Field(default=False, description="Protect 14:00-17:00 focus window")
    mute_human_dms_in_flow: bool = Field(default=False, description="Defer Slack DMs & @channel during focus blocks")
    defer_jira_escalations: bool = Field(default=False, description="Hold non-P0 Jira/PR pings until focus block ends")

    @field_validator("team_id", mode="before")
    @classmethod
    def validate_team_id(cls, value):
        if isinstance(value, str):
            value = value.strip()
        if not value:
            raise ValueError("team_id must not be empty or whitespace")
        return value


class PipelineRunRequest(BaseModel):
    lookback_days: int = Field(default=14, ge=3, le=60)
    trigger: str = Field(default="dashboard_manual", min_length=1)

    @field_validator("trigger", mode="before")
    @classmethod
    def validate_trigger(cls, value):
        if isinstance(value, str):
            value = value.strip()
        if not value:
            raise ValueError("trigger must not be empty or whitespace")
        return value


class HealthResponse(BaseModel):
    status: str
    backend: str
    total_raw_events: int
    total_flow_blocks: int
    total_interruptions: int
    last_run_id: str | None


class GenericDictResponse(BaseModel):
    data: dict[str, Any]
