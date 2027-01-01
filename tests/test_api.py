"""FastAPI integration tests covering all CogniStream analytics, simulator, and pipeline endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app.main import app

client = TestClient(app)


def test_health_and_overview_endpoints():
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["total_raw_events"] > 0

    ov = client.get("/api/v1/overview?team_id=team-alpha&days=14")
    assert ov.status_code == 200
    ov_json = ov.json()
    assert ov_json["kpis"]["ci_cd_peak_loss_pct"] >= 35.0
    assert len(ov_json["daily_trend"]) >= 5


def test_teams_context_flow_developers_and_audit():
    teams = client.get("/api/v1/teams?days=14")
    assert teams.status_code == 200
    assert len(teams.json()["teams"]) == 3

    ctx = client.get("/api/v1/context-switching?team_id=team-alpha&days=14")
    assert ctx.status_code == 200
    assert ctx.json()["by_trigger"][0]["trigger_source"] == "slack_ci_cd"

    fb = client.get("/api/v1/flow-blocks?team_id=all&days=7")
    assert fb.status_code == 200
    assert len(fb.json()["developer_timelines"]) == 12

    devs = client.get("/api/v1/developers?team_id=all&days=14")
    assert devs.status_code == 200
    assert len(devs.json()["developers"]) == 12

    audit = client.get("/api/v1/pipeline/audit")
    assert audit.status_code == 200
    assert audit.json()["dag_id"] == "cognistream_daily_cognitive_flow_etl"


def test_policy_simulator_endpoint():
    resp = client.post(
        "/api/v1/simulator/policy",
        json={
            "team_id": "team-alpha",
            "batch_ci_cd_alerts": True,
            "protect_morning_focus": True,
            "protect_afternoon_focus": False,
            "mute_human_dms_in_flow": False,
            "defer_jira_escalations": False,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["delta"]["deep_flow_hours_gained"] > 0
    assert data["delta"]["tax_hours_saved"] > 0

def test_policy_simulator_rejects_blank_team_id():
    resp = client.post(
        "/api/v1/simulator/policy",
        json={"team_id": "   "},
    )
    assert resp.status_code == 422


def test_pipeline_rejects_blank_trigger():
    resp = client.post(
        "/api/v1/pipeline/run",
        json={"lookback_days": 14, "trigger": "   "},
    )
    assert resp.status_code == 422

def test_output_vs_flow_endpoint():
    resp = client.get("/api/v1/output-vs-flow?days=14")

    assert resp.status_code == 200
    data = resp.json()

    assert data["days"] == 14
    assert len(data["teams"]) == 3

    for team in data["teams"]:
        assert "commits" in team
        assert "loc_changed" in team
        assert "deep_flow_hours" in team
        assert "deep_flow_pct" in team
        assert "commits_per_flow_hour" in team
        assert "loc_per_flow_hour" in team
        assert team["commits"] >= 0
        assert team["deep_flow_hours"] >= 0
def test_productivity_trends_endpoint():
    response = client.get(
        "/api/v1/productivity-trends?days=14"
    )

    assert response.status_code == 200

    data = response.json()

    assert data["team_id"] == "all"
    assert data["days"] == 14
    assert "daily_trends" in data

    for item in data["daily_trends"]:
        assert "commits" in item
        assert "deep_flow_hours" in item
        assert "interruptions" in item
        assert "avg_cognitive_load" in item


def test_productivity_trends_rejects_invalid_days():
    response = client.get(
        "/api/v1/productivity-trends?days=100"
    )

    assert response.status_code == 422
def test_developer_comparison_endpoint():
    response = client.get(
        "/api/v1/developer-comparison?team_id=all&days=14"
    )

    assert response.status_code == 200
    data = response.json()

    assert data["team_id"] == "all"
    assert data["days"] == 14
    assert len(data["developers"]) == 12
    assert len(data["team_summaries"]) == 3

    for developer in data["developers"]:
        assert "deep_flow_hours" in developer
        assert "commits" in developer
        assert "interruptions" in developer

    assert "commits" in data["metric_leaders"]
    assert "deep_flow_hours" in data["metric_leaders"]
    assert "interruptions" in data["metric_leaders"]


def test_developer_comparison_rejects_invalid_days():
    response = client.get(
        "/api/v1/developer-comparison?days=100"
    )

    assert response.status_code == 422
def test_developer_performance_endpoint():
    response = client.get(
        "/api/v1/developer-performance?team_id=all&days=14"
    )

    assert response.status_code == 200
    data = response.json()

    assert data["team_id"] == "all"
    assert data["days"] == 14
    assert len(data["developers"]) == 12
    assert 0 <= data["team_average_score"] <= 100

    for developer in data["developers"]:
        assert 0 <= developer["performance_score"] <= 100
        assert developer["performance_category"] in [
            "Excellent",
            "Good",
            "Developing",
            "Needs Attention",
        ]
        assert "suggestions" in developer


def test_developer_performance_rejects_invalid_days():
    response = client.get(
        "/api/v1/developer-performance?days=100"
    )

    assert response.status_code == 422
def test_team_cognitive_load_endpoint():
    response = client.get(
        "/api/v1/team-cognitive-load?team_id=all&days=14"
    )
    assert response.status_code == 200

    data = response.json()
    assert data["team_id"] == "all"
    assert data["days"] == 14
    assert data["total_developers"] == 12
    assert 0 <= data["average_cognitive_load"] <= 100

    distribution = data["load_distribution"]
    assert sum(distribution.values()) == 12

    for developer in data["developers"]:
        assert developer["load_category"] in [
            "Low", "Medium", "High"
        ]

    assert isinstance(data["recommendations"], list)


def test_team_cognitive_load_invalid_days():
    response = client.get(
        "/api/v1/team-cognitive-load?days=100"
    )
    assert response.status_code == 422


def test_developer_interruption_impact():
    response = client.get(
        "/api/v1/developer-interruption-impact",
        params={"days": 14},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["days"] == 14
    assert len(data["developers"]) > 0

    for dev in data["developers"]:
        assert dev["interruptions"] >= 0
        assert dev["lost_flow_hours"] >= 0
        assert dev["recovery_hours"] >= 0
        assert 0 <= dev["peak_interruptions"] <= dev["interruptions"]
        assert "top_trigger" in dev

def test_focus_recovery_endpoint():
    response = client.get(
        "/api/v1/focus-recovery",
        params={"days": 14},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["days"] == 14
    assert len(data["developers"]) > 0

    for dev in data["developers"]:
        assert dev["recovery_hours"] >= 0
        assert dev["average_recovery_mins"] >= 0
        assert 0 <= dev["peak_recovery_hours"] <= dev["recovery_hours"]


def test_focus_recovery_invalid_days():
    response = client.get(
        "/api/v1/focus-recovery",
        params={"days": 0},
    )
    assert response.status_code == 422

def test_workload_distribution_endpoint():
    response = client.get(
        "/api/v1/workload-distribution",
        params={"team_id": "all", "days": 14},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["team_id"] == "all"
    assert data["days"] == 14
    assert data["developer_count"] == len(data["developers"])
    assert data["developer_count"] > 0

    total = data["total_workload_hours"]
    assert total >= 0
    assert abs(
        sum(dev["workload_hours"] for dev in data["developers"]) - total
    ) < 0.01

    shares = sum(
        dev["workload_share_pct"] for dev in data["developers"]
    )
    assert abs(shares - (100 if total else 0)) < 0.1

    for dev in data["developers"]:
        assert dev["workload_hours"] >= 0
        assert 0 <= dev["workload_share_pct"] <= 100


def test_workload_distribution_invalid_days():
    response = client.get(
        "/api/v1/workload-distribution",
        params={"days": 0},
    )
    assert response.status_code == 422

def test_workload_imbalance_endpoint():
    response = client.get(
        "/api/v1/workload-imbalance",
        params={"team_id": "all", "days": 14},
    )

    assert response.status_code == 200


def test_workload_imbalance_invalid_days():
    response = client.get(
        "/api/v1/workload-imbalance",
        params={"days": 0},
    )

    assert response.status_code == 422
def test_developer_burnout_risk_endpoint():
    response = client.get(
        "/api/v1/developer-burnout-risk",
        params={"team_id": "all", "days": 14},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["team_id"] == "all"
    assert data["days"] == 14
    assert len(data["developers"]) > 0

    counts = data["risk_categories"]
    assert sum(counts.values()) == len(data["developers"])

    for dev in data["developers"]:
        assert 0 <= dev["risk_score"] <= 100
        assert dev["risk_category"] in {"Low", "Medium", "High"}


def test_developer_burnout_risk_invalid_days():
    response = client.get(
        "/api/v1/developer-burnout-risk",
        params={"days": 0},
    )
    assert response.status_code == 422

def test_team_focus_efficiency_endpoint():
    response = client.get(
        "/api/v1/team-focus-efficiency",
        params={"days": 14},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["days"] == 14
    teams = data["teams"]
    assert len(teams) > 0
    assert sum(data["efficiency_categories"].values()) == len(teams)

    scores = [team["focus_efficiency_pct"] for team in teams]
    assert scores == sorted(scores, reverse=True)

    for rank, team in enumerate(teams, start=1):
        assert team["rank"] == rank
        assert 0 <= team["focus_efficiency_pct"] <= 100
        assert team["efficiency_category"] in {"High", "Medium", "Low"}


def test_team_focus_efficiency_invalid_days():
    response = client.get(
        "/api/v1/team-focus-efficiency",
        params={"days": 0},
    )
    assert response.status_code == 422

def test_team_burnout_risk_endpoint():
    response = client.get(
        "/api/v1/team-burnout-risk",
        params={"days": 14},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["days"] == 14
    teams = data["teams"]
    assert len(teams) > 0
    assert sum(data["risk_categories"].values()) == len(teams)

    scores = [team["avg_risk_score"] for team in teams]
    assert scores == sorted(scores, reverse=True)

    for rank, team in enumerate(teams, start=1):
        assert team["rank"] == rank
        assert 0 <= team["avg_risk_score"] <= 100
        assert team["developer_count"] > 0
        assert 0 <= team["high_risk_count"] <= team["developer_count"]
        assert team["risk_category"] in {"Low", "Medium", "High"}


def test_team_burnout_risk_invalid_days():
    response = client.get(
        "/api/v1/team-burnout-risk",
        params={"days": 0},
    )
    assert response.status_code == 422


def test_developer_productivity_trends_endpoint():
    response = client.get(
        "/api/v1/developer-productivity-trends",
        params={"team_id": "all", "days": 14},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["team_id"] == "all"
    assert data["days"] == 14
    assert "developers" in data
    assert isinstance(data["developers"], list)


def test_developer_productivity_trends_invalid_days():
    response = client.get(
        "/api/v1/developer-productivity-trends",
        params={"days": 100},
    )

    assert response.status_code == 422

def test_developer_focus_stability_endpoint():
    response = client.get(
        "/api/v1/developer-focus-stability",
        params={"team_id": "all", "days": 14},
    )
    assert response.status_code == 200
    data = response.json()

    assert data["team_id"] == "all"
    assert data["days"] == 14
    assert len(data["developers"]) > 0
    assert sum(data["stability_categories"].values()) == len(data["developers"])

    for dev in data["developers"]:
        assert dev["active_days"] >= 0
        assert dev["total_focus_hours"] >= 0
        assert dev["average_daily_focus_hours"] >= 0
        assert dev["focus_variability_hours"] >= 0
        assert 0 <= dev["stability_score"] <= 100
        assert dev["stability_category"] in {"High", "Medium", "Low"}


def test_developer_focus_stability_invalid_days():
    response = client.get(
        "/api/v1/developer-focus-stability",
        params={"days": 100},
    )
    assert response.status_code == 422

def test_team_focus_stability_endpoint():
    response = client.get(
        "/api/v1/team-focus-stability?days=14"
    )

    assert response.status_code == 200

    data = response.json()

    assert "teams" in data
    assert "team_count" in data
    assert "stability_categories" in data
    assert data["days"] == 14


def test_team_focus_stability_rejects_invalid_days():
    response = client.get(
        "/api/v1/team-focus-stability?days=100"
    )

    assert response.status_code == 422

def test_team_productivity_consistency():
    response = client.get(
        "/api/v1/team-productivity-consistency?days=14"
    )

    assert response.status_code == 200
    data = response.json()

    assert data["days"] == 14
    assert data["team_count"] == len(data["teams"])
    assert data["team_count"] > 0

    for team in data["teams"]:
        assert "team_id" in team
        assert "developer_count" in team
        assert "average_consistency_score" in team
        assert "total_output" in team
        assert "high_consistency_count" in team
        assert "rank" in team
        assert team["consistency_category"] in (
            "High", "Medium", "Low"
        )
        assert 0 <= team["average_consistency_score"] <= 100


def test_team_productivity_consistency_invalid_days():
    response = client.get(
        "/api/v1/team-productivity-consistency?days=100"
    )

    assert response.status_code == 422
    
def test_developer_context_switching_endpoint():
    response = client.get(
        "/api/v1/developer-context-switching",
        params={"team_id": "all", "days": 14},
    )

    assert response.status_code == 200
    data = response.json()

    assert data["team_id"] == "all"
    assert data["days"] == 14
    assert len(data["developers"]) == 12

    assert sum(data["severity_categories"].values()) == 12

    for dev in data["developers"]:
        assert dev["interruptions"] >= 0
        assert 0 <= dev["peak_interruptions"] <= dev["interruptions"]
        assert 0 <= dev["peak_interruption_pct"] <= 100
        assert dev["average_recovery_mins"] >= 0
        assert dev["severity_category"] in {"High", "Medium", "Low"}
        assert "top_trigger" in dev


def test_developer_context_switching_invalid_days():
    response = client.get(
        "/api/v1/developer-context-switching",
        params={"days": 100},
    )

    assert response.status_code == 422