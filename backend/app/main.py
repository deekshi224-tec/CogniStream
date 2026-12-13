"""CogniStream FastAPI application entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.models import HealthResponse
from backend.app.repository import CogniStreamRepository
from backend.app.routers import analytics, pipeline, simulator

repo = CogniStreamRepository()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure initial telemetry dataset is generated & processed on startup
    repo.ensure_initialized()
    yield


app = FastAPI(
    title="CogniStream Analytics API",
    description="Developer Flow-State & Cognitive Load OLAP API powered by Polars & ClickHouse",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(analytics.router)
app.include_router(simulator.router)
app.include_router(pipeline.router)


@app.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
def health_check():
    return repo.get_health()
