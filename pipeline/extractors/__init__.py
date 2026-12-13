"""Mock API extractors for GitHub, Slack, Jira, and VSCode Activity Watch."""

from pipeline.extractors.github_extractor import extract_github_events
from pipeline.extractors.ide_extractor import extract_ide_events
from pipeline.extractors.jira_extractor import extract_jira_events
from pipeline.extractors.slack_extractor import extract_slack_events

__all__ = [
    "extract_github_events",
    "extract_ide_events",
    "extract_jira_events",
    "extract_slack_events",
]
