"""Central configuration, team rosters, and cognitive flow constants for CogniStream."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.getenv("COGNISTREAM_DATA_DIR", str(BASE_DIR / "data")))
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"

LOOKBACK_DAYS = int(os.getenv("COGNISTREAM_LOOKBACK_DAYS", "14"))

# Flow-state physics & cognitive science thresholds (Gloria Mark / attention residue model)
DEEP_FLOW_THRESHOLD_MINS = 90.0
WARMUP_THRESHOLD_MINS = 20.0
SESSION_GAP_TOLERANCE_MINS = 8.0
PEAK_WINDOWS = ((9, 12), (14, 17))  # 09:00-12:00 and 14:00-17:00 UTC/local work hours

# Recovery / attention-residue tax (minutes) per interruption trigger
RECOVERY_TAX_BY_TRIGGER: dict[str, float] = {
    "slack_ci_cd": 23.0,      # High urgency alert breaks deep mental model
    "slack_dm": 19.0,         # Direct human ping requiring context switch
    "slack_channel": 14.0,    # @channel / noisy thread mention
    "jira_escalation": 21.0,  # Priority ticket reassignment / triage
    "github_pr_ping": 16.0,   # Urgent PR review request
}


@dataclass(frozen=True)
class DeveloperProfile:
    developer_id: str
    name: str
    role: str
    team_id: str
    team_name: str
    primary_repo: str
    ci_cd_alert_rate: float      # Probability of automated CI/CD Slack alert during peak IDE block
    human_ping_rate: float       # Probability of Slack DM / @channel ping during coding
    jira_churn_rate: float       # Probability of Jira escalation / reassignment
    commit_velocity: float       # Commits per coding session (illustrates vanity metric paradox)


TEAMS: dict[str, str] = {
    "team-alpha": "Team A · Core Platform",
    "team-beta": "Team B · AI & Data Infra",
    "team-gamma": "Team C · Product Experience",
}

DEVELOPERS: list[DeveloperProfile] = [
    # Team A: High output metrics, heavily fragmented by automated CI/CD Slack alerts (~40% peak flow loss)
    DeveloperProfile("dev-a1", "Maya Lin", "Staff Backend Eng", "team-alpha", TEAMS["team-alpha"], "core-gateway", 0.88, 0.16, 0.10, 1.35),
    DeveloperProfile("dev-a2", "Liam O'Connor", "Platform Eng", "team-alpha", TEAMS["team-alpha"], "auth-service", 0.90, 0.14, 0.09, 1.25),
    DeveloperProfile("dev-a3", "Priya Nair", "Distributed Systems", "team-alpha", TEAMS["team-alpha"], "event-router", 0.86, 0.18, 0.12, 1.40),
    DeveloperProfile("dev-a4", "Noah Vance", "SRE / Backend", "team-alpha", TEAMS["team-alpha"], "infra-pipelines", 0.92, 0.14, 0.08, 1.30),
    # Team B: Low CI/CD noise, high Slack DM & Jira escalation churn
    DeveloperProfile("dev-b1", "Elena Rostova", "ML Systems Eng", "team-beta", TEAMS["team-beta"], "feature-store", 0.10, 0.82, 0.58, 0.95),
    DeveloperProfile("dev-b2", "Marcus Chen", "Data Pipeline Eng", "team-beta", TEAMS["team-beta"], "polars-etl", 0.09, 0.78, 0.62, 0.90),
    DeveloperProfile("dev-b3", "Sofia Patel", "Analytics Eng", "team-beta", TEAMS["team-beta"], "olap-models", 0.11, 0.75, 0.60, 1.00),
    DeveloperProfile("dev-b4", "David Kim", "Inference Eng", "team-beta", TEAMS["team-beta"], "model-serving", 0.08, 0.84, 0.55, 0.85),
    # Team C: Protected deep-focus culture & async CI/CD digests (benchmark)
    DeveloperProfile("dev-c1", "Aria Montgomery", "Principal Frontend", "team-gamma", TEAMS["team-gamma"], "cognistream-ui", 0.04, 0.14, 0.08, 1.05),
    DeveloperProfile("dev-c2", "Julian Brooks", "Design Systems", "team-gamma", TEAMS["team-gamma"], "ui-primitives", 0.05, 0.12, 0.07, 0.95),
    DeveloperProfile("dev-c3", "Zara Al-Mansoor", "Fullstack Eng", "team-gamma", TEAMS["team-gamma"], "api-bff", 0.04, 0.15, 0.09, 1.10),
    DeveloperProfile("dev-c4", "Theo Alvarez", "Product Eng", "team-gamma", TEAMS["team-gamma"], "telemetry-sdk", 0.03, 0.13, 0.08, 1.00),
]

DEV_BY_ID: dict[str, DeveloperProfile] = {d.developer_id: d for d in DEVELOPERS}
