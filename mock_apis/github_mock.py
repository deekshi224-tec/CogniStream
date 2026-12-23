"""
Mock GitHub API Server for CogniStream Week 1 Development
Simulates GitHub Events API with realistic developer activity data.
"""
import json
import random
from datetime import datetime, timedelta
from typing import Any
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading
import time


# --- Mock Data Generators ---

DEVELOPERS = [
    {"id": 1, "login": "alice-chen", "name": "Alice Chen", "team": "platform"},
    {"id": 2, "login": "bob-martinez", "name": "Bob Martinez", "team": "frontend"},
    {"id": 3, "login": "carol-park", "name": "Carol Park", "team": "backend"},
    {"id": 4, "login": "david-kim", "name": "David Kim", "team": "platform"},
    {"id": 5, "login": "emma-wilson", "name": "Emma Wilson", "team": "ml"},
    {"id": 6, "login": "frank-liu", "name": "Frank Liu", "team": "frontend"},
    {"id": 7, "login": "grace-taylor", "name": "Grace Taylor", "team": "backend"},
    {"id": 8, "login": "henry-nguyen", "name": "Henry Nguyen", "team": "platform"},
]

REPOS = [
    {"id": 101, "name": "cognistream/api", "full_name": "cognistream/api", "private": True},
    {"id": 102, "name": "cognistream/frontend", "full_name": "cognistream/frontend", "private": True},
    {"id": 103, "name": "cognistream/data-pipeline", "full_name": "cognistream/data-pipeline", "private": True},
    {"id": 104, "name": "cognistream/ml-models", "full_name": "cognistream/ml-models", "private": True},
    {"id": 105, "name": "cognistream/infra", "full_name": "cognistream/infra", "private": True},
]

EVENT_TYPES = [
    "PushEvent",
    "PullRequestEvent",
    "PullRequestReviewEvent",
    "PullRequestReviewCommentEvent",
    "IssueCommentEvent",
    "IssuesEvent",
    "CreateEvent",
    "DeleteEvent",
    "ForkEvent",
    "WatchEvent",
]

ACTIONS = {
    "PushEvent": ["pushed"],
    "PullRequestEvent": ["opened", "closed", "reopened", "synchronize", "ready_for_review"],
    "PullRequestReviewEvent": ["submitted", "dismissed"],
    "PullRequestReviewCommentEvent": ["created", "edited", "deleted"],
    "IssueCommentEvent": ["created", "edited", "deleted"],
    "IssuesEvent": ["opened", "closed", "reopened", "assigned"],
    "CreateEvent": ["branch", "tag"],
    "DeleteEvent": ["branch", "tag"],
    "ForkEvent": ["forked"],
    "WatchEvent": ["started"],
}


def generate_commit_sha() -> str:
    return "".join(random.choices("0123456789abcdef", k=40))


def generate_event_id() -> int:
    return random.randint(10_000_000_000, 99_999_999_999)


def generate_push_event(actor: dict, repo: dict, timestamp: datetime) -> dict:
    commits = []
    num_commits = random.randint(1, 5)
    for i in range(num_commits):
        commits.append({
            "sha": generate_commit_sha(),
            "author": {"name": actor["name"], "email": f"{actor['login']}@company.com"},
            "message": random.choice([
                "feat: add new API endpoint",
                "fix: resolve race condition in cache",
                "refactor: extract common utilities",
                "test: add integration tests for auth",
                "docs: update API documentation",
                "chore: update dependencies",
            ]),
            "url": f"https://github.com/{repo['full_name']}/commit/{generate_commit_sha()}",
        })
    return {
        "id": str(generate_event_id()),
        "type": "PushEvent",
        "actor": {"id": actor["id"], "login": actor["login"], "display_login": actor["login"]},
        "repo": {"id": repo["id"], "name": repo["name"]},
        "payload": {
            "push_id": random.randint(1_000_000, 9_999_999),
            "size": len(commits),
            "distinct_size": len(commits),
            "ref": f"refs/heads/{random.choice(['main', 'develop', 'feature/auth', 'feature/cache', 'bugfix/race-condition'])}",
            "head": generate_commit_sha(),
            "before": generate_commit_sha(),
            "commits": commits,
        },
        "public": False,
        "created_at": timestamp.isoformat() + "Z",
    }


def generate_pr_event(actor: dict, repo: dict, timestamp: datetime) -> dict:
    action = random.choice(ACTIONS["PullRequestEvent"])
    return {
        "id": str(generate_event_id()),
        "type": "PullRequestEvent",
        "actor": {"id": actor["id"], "login": actor["login"], "display_login": actor["login"]},
        "repo": {"id": repo["id"], "name": repo["name"]},
        "payload": {
            "action": action,
            "number": random.randint(1, 500),
            "pull_request": {
                "id": random.randint(10_000, 99_999),
                "number": random.randint(1, 500),
                "title": random.choice([
                    "Add user authentication flow",
                    "Optimize database query performance",
                    "Implement caching layer",
                    "Fix memory leak in worker",
                    "Add TypeScript types for API",
                    "Refactor component library",
                ]),
                "state": "open" if action != "closed" else "closed",
                "user": {"login": actor["login"]},
                "created_at": (timestamp - timedelta(hours=random.randint(1, 48))).isoformat() + "Z",
                "updated_at": timestamp.isoformat() + "Z",
                "merged_at": timestamp.isoformat() + "Z" if action == "closed" and random.random() > 0.3 else None,
                "head": {"ref": f"feature/{random.choice(['auth', 'cache', 'perf', 'types'])}"},
                "base": {"ref": "main"},
            },
        },
        "public": False,
        "created_at": timestamp.isoformat() + "Z",
    }


def generate_pr_review_event(actor: dict, repo: dict, timestamp: datetime) -> dict:
    action = random.choice(ACTIONS["PullRequestReviewEvent"])
    return {
        "id": str(generate_event_id()),
        "type": "PullRequestReviewEvent",
        "actor": {"id": actor["id"], "login": actor["login"], "display_login": actor["login"]},
        "repo": {"id": repo["id"], "name": repo["name"]},
        "payload": {
            "action": action,
            "review": {
                "id": random.randint(100_000, 999_999),
                "user": {"login": actor["login"]},
                "state": random.choice(["approved", "changes_requested", "commented"]),
                "body": random.choice([
                    "LGTM! Good work on the test coverage.",
                    "Please add error handling for the edge case.",
                    "Consider using a more efficient algorithm here.",
                    "This looks good, but we need to update the docs.",
                    "Nit: variable naming could be clearer.",
                ]),
                "submitted_at": timestamp.isoformat() + "Z",
            },
            "pull_request": {"number": random.randint(1, 500)},
        },
        "public": False,
        "created_at": timestamp.isoformat() + "Z",
    }


def generate_issue_comment_event(actor: dict, repo: dict, timestamp: datetime) -> dict:
    return {
        "id": str(generate_event_id()),
        "type": "IssueCommentEvent",
        "actor": {"id": actor["id"], "login": actor["login"], "display_login": actor["login"]},
        "repo": {"id": repo["id"], "name": repo["name"]},
        "payload": {
            "action": random.choice(ACTIONS["IssueCommentEvent"]),
            "issue": {"number": random.randint(1, 500)},
            "comment": {
                "id": random.randint(1_000_000, 9_999_999),
                "user": {"login": actor["login"]},
                "body": random.choice([
                    "I'll take a look at this today.",
                    "This is related to #123",
                    "Can we prioritize this for the sprint?",
                    "Already fixed in my branch, will PR soon.",
                    "Thanks for the detailed report!",
                ]),
                "created_at": timestamp.isoformat() + "Z",
            },
        },
        "public": False,
        "created_at": timestamp.isoformat() + "Z",
    }


def generate_generic_event(actor: dict, repo: dict, timestamp: datetime, event_type: str) -> dict:
    return {
        "id": str(generate_event_id()),
        "type": event_type,
        "actor": {"id": actor["id"], "login": actor["login"], "display_login": actor["login"]},
        "repo": {"id": repo["id"], "name": repo["name"]},
        "payload": {
            "action": random.choice(ACTIONS.get(event_type, ["created"])),
            "ref": f"refs/heads/{random.choice(['feature/new', 'bugfix/issue'])}",
            "ref_type": random.choice(["branch", "tag"]),
        },
        "public": False,
        "created_at": timestamp.isoformat() + "Z",
    }


def generate_events_for_period(start: datetime, end: datetime, events_per_hour: int = 50) -> list[dict]:
    """Generate realistic GitHub events for a time period."""
    events = []
    # Ensure both datetimes are timezone-naive for subtraction
    if start.tzinfo is not None:
        start = start.replace(tzinfo=None)
    if end.tzinfo is not None:
        end = end.replace(tzinfo=None)
    
    total_hours = int((end - start).total_seconds() / 3600) + 1

    for hour in range(total_hours):
        hour_start = start + timedelta(hours=hour)
        # Simulate work hours: more activity 9am-6pm on weekdays
        hour_of_day = hour_start.hour
        day_of_week = hour_start.weekday()

        if day_of_week >= 5:  # Weekend
            activity_factor = 0.1
        elif 9 <= hour_of_day <= 18:  # Work hours
            activity_factor = 1.0
        elif 19 <= hour_of_day <= 22:  # Evening
            activity_factor = 0.3
        else:  # Night
            activity_factor = 0.05

        num_events = int(events_per_hour * activity_factor * random.uniform(0.5, 1.5))

        for _ in range(num_events):
            actor = random.choice(DEVELOPERS)
            repo = random.choice(REPOS)
            event_time = hour_start + timedelta(
                minutes=random.randint(0, 59),
                seconds=random.randint(0, 59)
            )

            event_type = random.choices(
                EVENT_TYPES,
                weights=[0.25, 0.15, 0.1, 0.08, 0.12, 0.08, 0.05, 0.03, 0.02, 0.02],
                k=1
            )[0]

            if event_type == "PushEvent":
                event = generate_push_event(actor, repo, event_time)
            elif event_type == "PullRequestEvent":
                event = generate_pr_event(actor, repo, event_time)
            elif event_type == "PullRequestReviewEvent":
                event = generate_pr_review_event(actor, repo, event_time)
            elif event_type == "IssueCommentEvent":
                event = generate_issue_comment_event(actor, repo, event_time)
            else:
                event = generate_generic_event(actor, repo, event_time, event_type)

            events.append(event)

    # Sort by created_at
    events.sort(key=lambda e: e["created_at"])
    return events


# --- HTTP Server ---

class GitHubMockHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/api/events":
            self.handle_events(query)
        elif path == "/api/repos":
            self.handle_repos()
        else:
            self.send_error(404)

    def handle_events(self, query: dict):
        # Parse query params
        per_page = min(int(query.get("per_page", ["100"])[0]), 100)
        page = int(query.get("page", ["1"])[0])
        since = query.get("since", [None])[0]
        until = query.get("until", [None])[0]

        import sys
        sys.stderr.write(f"[DEBUG] handle_events called: since={since}, until={until}, page={page}, per_page={per_page}\n")
        sys.stderr.flush()

        # Default to last 26 hours if no since parameter
        now = datetime.utcnow()
        if since:
            try:
                since_dt = datetime.fromisoformat(since.replace("Z", "+00:00"))
                if since_dt.tzinfo is not None:
                    since_dt = since_dt.replace(tzinfo=None)
            except ValueError:
                since_dt = now - timedelta(hours=26)
        else:
            since_dt = now - timedelta(hours=26)

        if until:
            try:
                until_dt = datetime.fromisoformat(until.replace("Z", "+00:00"))
                if until_dt.tzinfo is not None:
                    until_dt = until_dt.replace(tzinfo=None)
            except ValueError:
                until_dt = now
        else:
            until_dt = now

        sys.stderr.write(f"[DEBUG] Final since_dt={since_dt}, until_dt={until_dt}\n")
        sys.stderr.flush()

        # Generate events
        all_events = generate_events_for_period(since_dt, until_dt, events_per_hour=80)
        sys.stderr.write(f"[DEBUG] Generated {len(all_events)} events for {since_dt} to {until_dt}\n")
        sys.stderr.flush()

        # Paginate
        start = (page - 1) * per_page
        end = start + per_page
        page_events = all_events[start:end]

        # Response headers
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Link", f'<http://localhost:8001/api/events?page={page+1}&per_page={per_page}>; rel="next"')
        self.send_header("X-RateLimit-Remaining", "4999")
        self.end_headers()

        self.wfile.write(json.dumps(page_events).encode())

    def handle_repos(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(REPOS).encode())

    def log_message(self, format, *args):
        # Suppress default log messages
        pass


def run_server(port: int = 8001):
    server = HTTPServer(("0.0.0.0", port), GitHubMockHandler)
    print(f"[GitHub] Mock GitHub API running on http://localhost:{port}")
    print(f"   Events: http://localhost:{port}/api/events")
    print(f"   Repos:  http://localhost:{port}/api/repos")
    try:
        server.serve_forever()
    except Exception as e:
        print(f"Server error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    run_server()