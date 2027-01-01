"""Analytics API endpoints for CogniStream."""

from __future__ import annotations

from fastapi import APIRouter, Query

from backend.app.repository import CogniStreamRepository

router = APIRouter(prefix="/api/v1", tags=["analytics"])
repo = CogniStreamRepository()


@router.get("/overview")
def get_overview(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_overview(team_id=team_id, days=days)


@router.get("/teams")
def get_teams(days: int = Query(default=14, ge=1, le=60)):
    return repo.get_team_comparison(days=days)


@router.get("/context-switching")
def get_context_switching(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_context_switching(team_id=team_id, days=days)


@router.get("/flow-blocks")
def get_flow_blocks(
    team_id: str = Query(default="all"),
    developer_id: str = Query(default="all"),
    days: int = Query(default=7, ge=1, le=60),
):
    return repo.get_flow_blocks(team_id=team_id, developer_id=developer_id, days=days)


@router.get("/developers")
def get_developers(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_developers(team_id=team_id, days=days)


@router.get("/output-vs-flow")
def get_output_vs_flow(days: int = Query(default=14, ge=1, le=60)):
    return repo.get_output_vs_flow(days=days)
@router.get("/productivity-trends")
def get_productivity_trends(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_productivity_trends(
        team_id=team_id,
        days=days,
    )
@router.get("/developer-comparison")
def get_developer_comparison(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_developer_comparison(
        team_id=team_id,
        days=days,
    )
@router.get("/developer-performance")
def get_developer_performance(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_developer_performance(
        team_id=team_id,
        days=days,
    )
@router.get("/team-cognitive-load")
def get_team_cognitive_load(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_team_cognitive_load(
        team_id=team_id,
        days=days,
    )


@router.get("/developer-interruption-impact")
def get_developer_interruption_impact(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_developer_interruption_impact(
        team_id=team_id,
        days=days,
    )


@router.get("/focus-recovery")
def get_focus_recovery(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_focus_recovery(
        team_id=team_id,
        days=days,
    )

@router.get("/workload-distribution")
def get_workload_distribution(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_workload_distribution(
        team_id=team_id,
        days=days,
    )

@router.get("/workload-imbalance")
def get_workload_imbalance(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_workload_imbalance(
        team_id=team_id,
        days=days,
    )
@router.get("/developer-burnout-risk")
def get_developer_burnout_risk(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_developer_burnout_risk(
        team_id=team_id,
        days=days,
    )

@router.get("/team-focus-efficiency")
def get_team_focus_efficiency(
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_team_focus_efficiency(
        days=days,
    )

@router.get("/team-burnout-risk")
def get_team_burnout_risk(
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_team_burnout_risk(days=days)

@router.get("/productivity-consistency")
def get_productivity_consistency(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_productivity_consistency(
        team_id=team_id,
        days=days,
    )

@router.get("/developer-productivity-trends")
def get_developer_productivity_trends(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_developer_productivity_trends(
        team_id=team_id,
        days=days,
    )

@router.get("/developer-focus-stability")
def get_developer_focus_stability(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_developer_focus_stability(
        team_id=team_id,
        days=days,
    )

@router.get("/team-focus-stability")
def get_team_focus_stability(
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_team_focus_stability(days=days)

@router.get("/team-productivity-consistency")
def get_team_productivity_consistency(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_team_productivity_consistency(
        team_id=team_id,
        days=days,
    )


@router.get("/developer-context-switching")
def get_developer_context_switching(
    team_id: str = Query(default="all"),
    days: int = Query(default=14, ge=1, le=60),
):
    return repo.get_developer_context_switching(
        team_id=team_id,
        days=days,
    )