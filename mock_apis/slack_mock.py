"""
Mock Slack API Server for CogniStream Week 1 Development
Simulates Slack Conversations API with realistic message/interruption data.
"""
import json
import random
from datetime import datetime, timedelta
from typing import Any
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading


# --- Mock Data Generators ---

SLACK_USERS = [
    {"id": "U01ALICE", "name": "alice-chen", "real_name": "Alice Chen", "team": "platform", "tz": "America/Los_Angeles"},
    {"id": "U02BOB", "name": "bob-martinez", "real_name": "Bob Martinez", "team": "frontend", "tz": "America/New_York"},
    {"id": "U03CAROL", "name": "carol-park", "real_name": "Carol Park", "team": "backend", "tz": "America/Los_Angeles"},
    {"id": "U04DAVID", "name": "david-kim", "real_name": "David Kim", "team": "platform", "tz": "America/Chicago"},
    {"id": "U05EMMA", "name": "emma-wilson", "real_name": "Emma Wilson", "team": "ml", "tz": "Europe/London"},
    {"id": "U06FRANK", "name": "frank-liu", "real_name": "Frank Liu", "team": "frontend", "tz": "America/Los_Angeles"},
    {"id": "U07GRACE", "name": "grace-taylor", "real_name": "Grace Taylor", "team": "backend", "tz": "America/New_York"},
    {"id": "U08HENRY", "name": "henry-nguyen", "real_name": "Henry Nguyen", "team": "platform", "tz": "America/Los_Angeles"},
    # Bot users that generate automated notifications
    {"id": "U_CI_BOT", "name": "ci-bot", "real_name": "CI/CD Bot", "is_bot": True, "team": "infra"},
    {"id": "U_DEPLOY_BOT", "name": "deploy-bot", "real_name": "Deploy Bot", "is_bot": True, "team": "infra"},
    {"id": "U_ALERT_BOT", "name": "alert-bot", "real_name": "Alert Bot", "is_bot": True, "team": "infra"},
    {"id": "U_JIRA_BOT", "name": "jira-bot", "real_name": "Jira Bot", "is_bot": True, "team": "infra"},
]

CHANNELS = [
    {"id": "C01PLATFORM", "name": "platform-team", "is_private": False, "topic": "Platform engineering discussions"},
    {"id": "C02FRONTEND", "name": "frontend-team", "is_private": False, "topic": "Frontend team channel"},
    {"id": "C03BACKEND", "name": "backend-team", "is_private": False, "topic": "Backend engineering"},
    {"id": "C04ML", "name": "ml-team", "is_private": False, "topic": "Machine learning team"},
    {"id": "C05GENERAL", "name": "general", "is_private": False, "topic": "Company-wide announcements"},
    {"id": "C06RANDOM", "name": "random", "is_private": False, "topic": "Non-work banter"},
    {"id": "C07CI", "name": "ci-cd-alerts", "is_private": False, "topic": "Automated CI/CD notifications"},
    {"id": "C08DEPLOYS", "name": "deploys", "is_private": False, "topic": "Deployment notifications"},
    {"id": "C09ALERTS", "name": "alerts", "is_private": False, "topic": "System alerts and paging"},
    {"id": "C10JIRA", "name": "jira-updates", "is_private": False, "topic": "Automated Jira ticket updates"},
    # DM channels (simulated)
    {"id": "D01ALICE", "name": "alice-chen", "is_private": True, "is_im": True},
    {"id": "D02BOB", "name": "bob-martinez", "is_private": True, "is_im": True},
    {"id": "D03CAROL", "name": "carol-park", "is_private": True, "is_im": True},
]

# Message templates by source type
HUMAN_MESSAGES = [
    "Hey team, just pushed a fix for the cache issue",
    "Anyone free for a quick code review? #1234",
    "Lunch in 10?",
    "The deploy is stuck on staging",
    "Great work on the PR! Approved 👍",
    "Can someone take a look at this flaky test?",
    "Meeting in 5 min",
    "I'm seeing high latency on the API",
    "PR ready for review: #5678",
    "Coffee break ☕",
    "This bug is blocking the release",
    "Thanks for the quick turnaround!",
    "Anyone know who owns the auth service?",
    "Just merged to main 🎉",
    "Need help debugging this locally",
]

CI_CD_MESSAGES = [
    "✅ Build #1245 passed for cognistream/api@main",
    "❌ Build #1246 failed for cognistream/frontend@feature/auth",
    "🚀 Deploy started: cognistream/api v2.3.1 to staging",
    "✅ Deploy completed: cognistream/api v2.3.1 to staging",
    "❌ Deploy failed: cognistream/data-pipeline to production",
    "🔄 Pipeline triggered: cognistream/ml-models@main",
    "⏳ Waiting for approval: cognistream/frontend@feature/cache to production",
    "✅ All checks passed for PR #5678",
    "❌ Tests failed for PR #5679: 3 failures in integration suite",
    "🚨 Build timeout: cognistream/infra@main (60min)",
    "📦 Package published: @cognistream/ui@1.4.2",
    "🔍 Security scan completed for cognistream/api@main",
    "⚡ Performance benchmark: 12% faster than baseline",
]

ALERT_MESSAGES = [
    "🚨 CRITICAL: API latency p99 > 2s for 5min",
    "⚠️ WARNING: Error rate 5% on /api/v1/users",
    "🚨 CRITICAL: Database connection pool exhausted",
    "⚠️ WARNING: Memory usage > 85% on worker-3",
    "🚨 PAGER: On-call alert for platform team",
    "⚠️ WARNING: Disk space < 10% on kafka-2",
    "🚨 CRITICAL: Kafka consumer lag > 100k messages",
    "⚠️ WARNING: SSL cert expires in 7 days",
]

JIRA_MESSAGES = [
    "📋 JIRA-1234 moved to *In Progress* by Alice Chen",
    "📋 JIRA-1235 moved to *Code Review* by Bob Martinez",
    "📋 JIRA-1236 moved to *Done* by Carol Park",
    "📋 JIRA-1237 created: *Investigate memory leak in worker* (High)",
    "📋 JIRA-1238 updated: *Add TypeScript types* assigned to Frank Liu",
    "📋 JIRA-1239 commented: *Blocked on design review* by Emma Wilson",
    "📋 JIRA-1240 moved to *Ready for Deploy* by David Kim",
]


def generate_message_id() -> str:
    return f"{int(datetime.utcnow().timestamp() * 1e6)}.{random.randint(100000, 999999)}"


def generate_human_message(channel: dict, timestamp: datetime) -> dict:
    user = random.choice([u for u in SLACK_USERS if not u.get("is_bot")])
    ts = timestamp.timestamp()
    return {
        "type": "message",
        "user": user["id"],
        "text": random.choice(HUMAN_MESSAGES),
        "ts": f"{ts:.3f}",
        "channel": channel["id"],
        "event_ts": f"{ts:.3f}",
    }


def generate_bot_message(channel: dict, timestamp: datetime, bot_type: str) -> dict:
    bots = [u for u in SLACK_USERS if u.get("is_bot")]
    bot = next((b for b in bots if bot_type in b["name"]), random.choice(bots))

    if bot_type == "ci":
        text = random.choice(CI_CD_MESSAGES)
    elif bot_type == "alert":
        text = random.choice(ALERT_MESSAGES)
    elif bot_type == "jira":
        text = random.choice(JIRA_MESSAGES)
    elif bot_type == "deploy":
        text = random.choice([m for m in CI_CD_MESSAGES if "Deploy" in m])
    else:
        text = random.choice(CI_CD_MESSAGES + ALERT_MESSAGES + JIRA_MESSAGES)

    ts = timestamp.timestamp()
    return {
        "type": "message",
        "user": bot["id"],
        "bot_id": bot["id"],
        "text": text,
        "ts": f"{ts:.3f}",
        "channel": channel["id"],
        "event_ts": f"{ts:.3f}",
        "subtype": "bot_message",
        "username": bot["name"],
    }


def generate_thread_reply(parent_ts: str, channel: dict, timestamp: datetime) -> dict:
    user = random.choice([u for u in SLACK_USERS if not u.get("is_bot")])
    ts = timestamp.timestamp()
    return {
        "type": "message",
        "user": user["id"],
        "text": random.choice([
            "On it!",
            "Looking now",
            "Done",
            "Thanks for the update",
            "Any updates?",
        ]),
        "ts": f"{ts:.3f}",
        "channel": channel["id"],
        "event_ts": f"{ts:.3f}",
        "thread_ts": parent_ts,
        "parent_user_id": user["id"],
    }


def generate_messages_for_period(start: datetime, end: datetime) -> list[dict]:
    """Generate realistic Slack messages for a time period."""
    messages = []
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

        # Activity patterns
        if day_of_week >= 5:  # Weekend
            base_rate = 5
            bot_rate = 2  # CI still runs on weekends
        elif 9 <= hour_of_day <= 18:  # Work hours
            base_rate = 80
            bot_rate = 30
        elif 19 <= hour_of_day <= 22:  # Evening
            base_rate = 20
            bot_rate = 15
        else:  # Night
            base_rate = 3
            bot_rate = 5

        # Human messages
        num_human = int(base_rate * random.uniform(0.5, 1.5))
        for _ in range(num_human):
            channel = random.choice(CHANNELS)
            msg_time = hour_start + timedelta(
                minutes=random.randint(0, 59),
                seconds=random.randint(0, 59)
            )
            msg = generate_human_message(channel, msg_time)
            messages.append(msg)

            # 15% chance of thread reply
            if random.random() < 0.15:
                reply_time = msg_time + timedelta(minutes=random.randint(1, 30))
                reply = generate_thread_reply(msg["ts"], channel, reply_time)
                messages.append(reply)

        # Bot messages (CI/CD, alerts, Jira)
        num_bot = int(bot_rate * random.uniform(0.5, 1.5))
        bot_channels = [c for c in CHANNELS if c["name"] in ["ci-cd-alerts", "deploys", "alerts", "jira-updates"]]
        for _ in range(num_bot):
            channel = random.choice(bot_channels)
            msg_time = hour_start + timedelta(
                minutes=random.randint(0, 59),
                seconds=random.randint(0, 59)
            )
            bot_type = channel["name"].split("-")[0]  # ci, deploy, alert, jira
            msg = generate_bot_message(channel, msg_time, bot_type)
            messages.append(msg)

    # Sort by timestamp
    messages.sort(key=lambda m: float(m["ts"]))
    return messages


# --- HTTP Server ---

class SlackMockHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        if path == "/api/messages":
            self.handle_messages(query)
        elif path == "/api/channels":
            self.handle_channels()
        elif path == "/api/users":
            self.handle_users()
        else:
            self.send_error(404)

    def handle_messages(self, query: dict):
        try:
            per_page = min(int(query.get("per_page", ["200"])[0]), 200)
            page = int(query.get("page", ["1"])[0])
            channel = query.get("channel", [None])[0]
            oldest = query.get("oldest", [None])[0]
            latest = query.get("latest", [None])[0]

            now = datetime.utcnow()
            if oldest:
                try:
                    since_dt = datetime.fromtimestamp(float(oldest))
                except ValueError:
                    since_dt = now - timedelta(hours=26)
            else:
                since_dt = now - timedelta(hours=26)

            if latest:
                try:
                    until_dt = datetime.fromtimestamp(float(latest))
                except ValueError:
                    until_dt = now
            else:
                until_dt = now

            # Generate messages
            all_messages = generate_messages_for_period(since_dt, until_dt)

            # Filter by channel if specified
            if channel:
                all_messages = [m for m in all_messages if m["channel"] == channel]

            # Paginate
            start = (page - 1) * per_page
            end = start + per_page
            page_messages = all_messages[start:end]

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "ok": True,
                "messages": page_messages,
                "has_more": end < len(all_messages),
                "response_metadata": {"next_cursor": str(page + 1)} if end < len(all_messages) else {}
            }).encode())
        except Exception as e:
            print(f"Error in handle_messages: {e}")
            import traceback
            traceback.print_exc()
            self.send_error(500)

    def handle_channels(self):
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "channels": CHANNELS}).encode())
        except Exception as e:
            print(f"Error in handle_channels: {e}")
            import traceback
            traceback.print_exc()
            self.send_error(500)

    def handle_users(self):
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": True, "members": SLACK_USERS}).encode())
        except Exception as e:
            print(f"Error in handle_users: {e}")
            import traceback
            traceback.print_exc()
            self.send_error(500)

    def log_message(self, format, *args):
        pass


def run_server(port: int = 8002):
    server = HTTPServer(("localhost", port), SlackMockHandler)
    print(f"[Slack] Mock Slack API running on http://localhost:{port}")
    print(f"   Messages: http://localhost:{port}/api/messages")
    print(f"   Channels: http://localhost:{port}/api/channels")
    print(f"   Users:    http://localhost:{port}/api/users")
    server.serve_forever()


if __name__ == "__main__":
    run_server()