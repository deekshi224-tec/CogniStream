"""
Mock IDE Activity API Server for CogniStream Week 1 Development
Simulates VSCode Activity Watch / editor telemetry with realistic coding sessions.
"""
import json
import random
from datetime import datetime, timedelta
from typing import Any
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs


# --- Mock Data Generators ---

IDE_USERS = [
    {"id": "dev_alice", "name": "Alice Chen", "editor": "vscode", "os": "macOS", "team": "platform"},
    {"id": "dev_bob", "name": "Bob Martinez", "editor": "vscode", "os": "Windows", "team": "frontend"},
    {"id": "dev_carol", "name": "Carol Park", "editor": "vscode", "os": "Linux", "team": "backend"},
    {"id": "dev_david", "name": "David Kim", "editor": "vscode", "os": "macOS", "team": "platform"},
    {"id": "dev_emma", "name": "Emma Wilson", "editor": "cursor", "os": "macOS", "team": "ml"},
    {"id": "dev_frank", "name": "Frank Liu", "editor": "vscode", "os": "Windows", "team": "frontend"},
    {"id": "dev_grace", "name": "Grace Taylor", "editor": "vscode", "os": "Linux", "team": "backend"},
    {"id": "dev_henry", "name": "Henry Nguyen", "editor": "vscode", "os": "macOS", "team": "platform"},
]

PROJECTS = [
    {"name": "cognistream-api", "path": "/Users/alice/work/cognistream/api", "language": "python"},
    {"name": "cognistream-frontend", "path": "/Users/bob/work/cognistream/frontend", "language": "typescript"},
    {"name": "cognistream-data-pipeline", "path": "/Users/carol/work/cognistream/data-pipeline", "language": "python"},
    {"name": "cognistream-ml-models", "path": "/Users/emma/work/cognistream/ml-models", "language": "python"},
    {"name": "cognistream-infra", "path": "/Users/david/work/cognistream/infra", "language": "typescript"},
]

LANGUAGES = ["python", "typescript", "javascript", "json", "yaml", "markdown", "sql", "dockerfile", "toml"]

# Activity types with realistic durations (seconds)
ACTIVITY_TYPES = {
    "editing": {"weight": 0.45, "duration_range": (5, 180)},
    "navigation": {"weight": 0.15, "duration_range": (1, 30)},
    "debugging": {"weight": 0.08, "duration_range": (30, 600)},
    "testing": {"weight": 0.07, "duration_range": (10, 300)},
    "reviewing": {"weight": 0.05, "duration_range": (30, 300)},
    "refactoring": {"weight": 0.05, "duration_range": (60, 600)},
    "idle": {"weight": 0.10, "duration_range": (60, 1800)},
    "terminal": {"weight": 0.05, "duration_range": (5, 120)},
}

FILE_PATTERNS = {
    "python": [".py", ".pyi", ".toml", ".cfg", ".ini"],
    "typescript": [".ts", ".tsx", ".json", ".css", ".scss"],
    "javascript": [".js", ".jsx", ".json", ".css"],
    "general": [".md", ".txt", ".yaml", ".yml", ".json", ".sql", ".sh"],
}


def generate_session_id() -> str:
    return f"sess_{int(datetime.utcnow().timestamp() * 1e6)}_{random.randint(1000, 9999)}"


def generate_event_id() -> str:
    return f"evt_{int(datetime.utcnow().timestamp() * 1e6)}_{random.randint(100000, 999999)}"


def random_file_path(project: dict) -> str:
    lang = project["language"]
    extensions = FILE_PATTERNS.get(lang, FILE_PATTERNS["general"])
    dirs = ["src", "tests", "scripts", "config", "docs", "components", "lib", "utils", "models", "services"]
    filename = f"{random.choice(['main', 'utils', 'config', 'service', 'model', 'component', 'handler', 'controller', 'repository', 'schema', 'migration', 'test'])}.{random.choice(extensions)}"
    return f"{project['path']}/{random.choice(dirs)}/{filename}"


def generate_ide_event(user: dict, project: dict, timestamp: datetime, activity_type: str) -> dict:
    duration = random.randint(*ACTIVITY_TYPES[activity_type]["duration_range"])

    event = {
        "id": generate_event_id(),
        "user_id": user["id"],
        "user_name": user["name"],
        "editor": user["editor"],
        "os": user["os"],
        "team": user["team"],
        "project": project["name"],
        "project_path": project["path"],
        "activity_type": activity_type,
        "language": project["language"],
        "file_path": random_file_path(project) if activity_type != "idle" else None,
        "start_time": timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end_time": (timestamp + timedelta(seconds=duration)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "duration_seconds": duration,
        "metadata": {
            "lines_changed": random.randint(1, 50) if activity_type in ["editing", "refactoring"] else 0,
            "characters_typed": random.randint(10, 500) if activity_type == "editing" else 0,
            "cursor_moves": random.randint(5, 100) if activity_type == "navigation" else 0,
        }
    }

    # Add activity-specific metadata
    if activity_type == "debugging":
        event["metadata"]["breakpoints"] = random.randint(1, 5)
        event["metadata"]["debug_sessions"] = 1
    elif activity_type == "testing":
        event["metadata"]["tests_run"] = random.randint(1, 50)
        event["metadata"]["tests_passed"] = random.randint(0, 50)
    elif activity_type == "terminal":
        event["metadata"]["command"] = random.choice([
            "pytest", "npm test", "python -m pytest", "cargo test",
            "go test", "./run_tests.sh", "npm run build", "make test"
        ])

    return event


def generate_coding_session(user: dict, project: dict, start_time: datetime, target_duration_minutes: int) -> list[dict]:
    """Generate a realistic coding session with flow states and interruptions."""
    events = []
    current_time = start_time
    end_time = start_time + timedelta(minutes=target_duration_minutes)

    # Session state
    in_flow = False
    flow_remaining = 0
    session_events = 0

    while current_time < end_time and session_events < 200:  # Cap events per session
        # Determine if entering/exiting flow state
        if not in_flow and random.random() < 0.15:  # 15% chance to enter flow per decision point
            in_flow = True
            flow_remaining = random.randint(45, 180)  # 45 min to 3 hours of flow
        elif in_flow:
            flow_remaining -= 1
            if flow_remaining <= 0 or random.random() < 0.02:  # 2% chance to break flow per minute
                in_flow = False

        # Choose activity based on flow state
        if in_flow:
            # Flow state: mostly editing, refactoring, debugging
            activity = random.choices(
                ["editing", "refactoring", "debugging", "navigation", "testing"],
                weights=[0.50, 0.15, 0.10, 0.15, 0.10],
                k=1
            )[0]
            # Longer durations in flow
            duration_multiplier = random.uniform(2.0, 5.0)
        else:
            # Non-flow: more navigation, idle, shorter editing bursts
            activity = random.choices(
                ["editing", "navigation", "idle", "terminal", "testing", "reviewing"],
                weights=[0.25, 0.25, 0.20, 0.10, 0.10, 0.10],
                k=1
            )[0]
            duration_multiplier = random.uniform(0.5, 1.5)

        # Generate event
        event = generate_ide_event(user, project, current_time, activity)
        # Apply duration multiplier
        event["duration_seconds"] = int(event["duration_seconds"] * duration_multiplier)
        event["end_time"] = (current_time + timedelta(seconds=event["duration_seconds"])).strftime("%Y-%m-%dT%H:%M:%SZ")
        events.append(event)

        current_time = current_time + timedelta(seconds=event["duration_seconds"])
        session_events += 1

        # Small gap between activities
        gap = random.randint(1, 30)
        current_time += timedelta(seconds=gap)

    return events


def generate_sessions_for_period(start: datetime, end: datetime) -> list[dict]:
    """Generate realistic IDE sessions for all developers over a time period."""
    all_sessions = []
    # Ensure both datetimes are timezone-naive for subtraction
    if start.tzinfo is not None:
        start = start.replace(tzinfo=None)
    if end.tzinfo is not None:
        end = end.replace(tzinfo=None)
    
    total_hours = int((end - start).total_seconds() / 3600) + 1

    for hour in range(total_hours):
        hour_start = start + timedelta(hours=hour)
        hour_of_day = hour_start.hour
        day_of_week = hour_start.weekday()

        # Determine probability of starting a session this hour
        if day_of_week >= 5:  # Weekend
            session_prob = 0.05
            avg_sessions = 0.2
        elif 9 <= hour_of_day <= 11:  # Morning peak
            session_prob = 0.4
            avg_sessions = 1.5
        elif 12 <= hour_of_day <= 13:  # Lunch
            session_prob = 0.1
            avg_sessions = 0.3
        elif 14 <= hour_of_day <= 17:  # Afternoon peak
            session_prob = 0.5
            avg_sessions = 2.0
        elif 18 <= hour_of_day <= 21:  # Evening
            session_prob = 0.25
            avg_sessions = 1.0
        else:  # Night
            session_prob = 0.02
            avg_sessions = 0.1

        # Number of developers starting sessions this hour
        num_starters = int(len(IDE_USERS) * session_prob * random.uniform(0.5, 1.5))

        for _ in range(num_starters):
            user = random.choice(IDE_USERS)
            project = random.choice(PROJECTS)
            session_start = hour_start + timedelta(
                minutes=random.randint(0, 59),
                seconds=random.randint(0, 59)
            )

            # Session duration: 15 min to 4 hours
            if 9 <= hour_of_day <= 17:
                duration = random.randint(60, 240)  # 1-4 hours during work
            else:
                duration = random.randint(15, 120)  # 15 min - 2 hours off-hours

            session_events = generate_coding_session(user, project, session_start, duration)
            all_sessions.extend(session_events)

    # Sort by start_time
    all_sessions.sort(key=lambda e: e["start_time"])
    return all_sessions


def generate_sessions_summary(events: list[dict]) -> list[dict]:
    """Aggregate events into sessions (group by user + continuous activity)."""
    if not events:
        return []

    sessions = []
    current_session = None
    SESSION_GAP_THRESHOLD = 15 * 60  # 15 minutes

    for event in events:
        event_start = datetime.fromisoformat(event["start_time"].replace("Z", "+00:00"))

        if current_session is None:
            current_session = {
                "session_id": generate_session_id(),
                "user_id": event["user_id"],
                "user_name": event["user_name"],
                "team": event["team"],
                "project": event["project"],
                "editor": event["editor"],
                "start_time": event["start_time"],
                "end_time": event["end_time"],
                "total_duration_seconds": event["duration_seconds"],
                "activity_breakdown": {event["activity_type"]: event["duration_seconds"]},
                "files_touched": set(),
                "languages": set(),
                "total_lines_changed": event["metadata"].get("lines_changed", 0),
                "total_characters_typed": event["metadata"].get("characters_typed", 0),
                "is_flow_session": False,
            }
            if event["file_path"]:
                current_session["files_touched"].add(event["file_path"])
            current_session["languages"].add(event["language"])
        else:
            # Check if same user and within session gap
            last_end = datetime.fromisoformat(current_session["end_time"].replace("Z", "+00:00"))
            gap = (event_start - last_end).total_seconds()

            same_user = event["user_id"] == current_session["user_id"]
            continuous = gap <= SESSION_GAP_THRESHOLD

            if same_user and continuous:
                # Extend current session
                current_session["end_time"] = event["end_time"]
                current_session["total_duration_seconds"] += event["duration_seconds"]
                current_session["activity_breakdown"][event["activity_type"]] = (
                    current_session["activity_breakdown"].get(event["activity_type"], 0) + event["duration_seconds"]
                )
                if event["file_path"]:
                    current_session["files_touched"].add(event["file_path"])
                current_session["languages"].add(event["language"])
                current_session["total_lines_changed"] += event["metadata"].get("lines_changed", 0)
                current_session["total_characters_typed"] += event["metadata"].get("characters_typed", 0)
            else:
                # Finalize current session
                current_session["files_touched"] = list(current_session["files_touched"])
                current_session["languages"] = list(current_session["languages"])
                # Determine if flow session: >90 min with >60% editing/refactoring
                editing_time = sum(
                    v for k, v in current_session["activity_breakdown"].items()
                    if k in ["editing", "refactoring", "debugging"]
                )
                current_session["is_flow_session"] = (
                    current_session["total_duration_seconds"] >= 5400 and  # 90 min
                    editing_time / current_session["total_duration_seconds"] >= 0.6
                )
                sessions.append(current_session)

                # Start new session
                current_session = {
                    "session_id": generate_session_id(),
                    "user_id": event["user_id"],
                    "user_name": event["user_name"],
                    "team": event["team"],
                    "project": event["project"],
                    "editor": event["editor"],
                    "start_time": event["start_time"],
                    "end_time": event["end_time"],
                    "total_duration_seconds": event["duration_seconds"],
                    "activity_breakdown": {event["activity_type"]: event["duration_seconds"]},
                    "files_touched": set([event["file_path"]]) if event["file_path"] else set(),
                    "languages": set([event["language"]]),
                    "total_lines_changed": event["metadata"].get("lines_changed", 0),
                    "total_characters_typed": event["metadata"].get("characters_typed", 0),
                    "is_flow_session": False,
                }

    # Don't forget the last session
    if current_session:
        current_session["files_touched"] = list(current_session["files_touched"])
        current_session["languages"] = list(current_session["languages"])
        editing_time = sum(
            v for k, v in current_session["activity_breakdown"].items()
            if k in ["editing", "refactoring", "debugging"]
        )
        current_session["is_flow_session"] = (
            current_session["total_duration_seconds"] >= 5400 and
            editing_time / current_session["total_duration_seconds"] >= 0.6
        )
        sessions.append(current_session)

    return sessions


# --- HTTP Server ---

class IDEMockHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/api/activity":
            self.handle_activity(query)
        elif path == "/api/sessions":
            self.handle_sessions(query)
        else:
            self.send_error(404)

    def handle_activity(self, query: dict):
        try:
            per_page = min(int(query.get("per_page", ["500"])[0]), 500)
            page = int(query.get("page", ["1"])[0])
            since = query.get("since", [None])[0]
            until = query.get("until", [None])[0]
            user_id = query.get("user_id", [None])[0]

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

            all_events = generate_sessions_for_period(since_dt, until_dt)

            if user_id:
                all_events = [e for e in all_events if e["user_id"] == user_id]

            start = (page - 1) * per_page
            end = start + per_page
            page_events = all_events[start:end]

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "events": page_events,
                "page": page,
                "per_page": per_page,
                "total": len(all_events),
                "has_more": end < len(all_events)
            }).encode())
        except Exception as e:
            print(f"Error in handle_activity: {e}")
            import traceback
            traceback.print_exc()
            self.send_error(500)

    def handle_sessions(self, query: dict):
        since = query.get("since", [None])[0]
        until = query.get("until", [None])[0]
        user_id = query.get("user_id", [None])[0]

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

        try:
            all_events = generate_sessions_for_period(since_dt, until_dt)
            sessions = generate_sessions_summary(all_events)

            if user_id:
                sessions = [s for s in sessions if s["user_id"] == user_id]

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "sessions": sessions,
                "total": len(sessions)
            }).encode())
        except Exception as e:
            print(f"Error in handle_sessions: {e}")
            import traceback
            traceback.print_exc()
            self.send_error(500)

    def log_message(self, format, *args):
        pass


def run_server(port: int = 8003):
    server = HTTPServer(("localhost", port), IDEMockHandler)
    print(f"[IDE] Mock IDE Activity API running on http://localhost:{port}")
    print(f"   Activity: http://localhost:{port}/api/activity")
    print(f"   Sessions: http://localhost:{port}/api/sessions")
    server.serve_forever()


if __name__ == "__main__":
    run_server()