"""Notification Policy 'What-If' Simulator API endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.models import PolicySimulationRequest
from backend.app.repository import CogniStreamRepository
from pipeline.transforms.policy_simulator import PolicyConfig

router = APIRouter(prefix="/api/v1/simulator", tags=["simulator"])
repo = CogniStreamRepository()


@router.post("/policy")
def run_policy_simulation(req: PolicySimulationRequest):
    config = PolicyConfig(
        team_id=req.team_id,
        batch_ci_cd_alerts=req.batch_ci_cd_alerts,
        protect_morning_focus=req.protect_morning_focus,
        protect_afternoon_focus=req.protect_afternoon_focus,
        mute_human_dms_in_flow=req.mute_human_dms_in_flow,
        defer_jira_escalations=req.defer_jira_escalations,
    )
    return repo.simulate_policy(config)
