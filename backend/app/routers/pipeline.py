"""Orchestration & ClickHouse audit API endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from backend.app.models import PipelineRunRequest
from backend.app.repository import CogniStreamRepository
from pipeline.run_pipeline import run_etl_pipeline

router = APIRouter(prefix="/api/v1/pipeline", tags=["pipeline"])
repo = CogniStreamRepository()


@router.get("/audit")
def get_pipeline_audit():
    return repo.get_pipeline_audit()


@router.post("/run")
def trigger_pipeline_run(req: PipelineRunRequest):
    run_result = run_etl_pipeline(lookback_days=req.lookback_days, trigger=req.trigger)
    return {"run": run_result, "audit": repo.get_pipeline_audit()}
