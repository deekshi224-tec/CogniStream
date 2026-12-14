"""
CogniStream FastAPI Backend
Provides REST API for the React dashboard to query analytics data.
Supports both ClickHouse (production) and SQLite (development).
"""
import os
import sqlite3
from datetime import datetime, timedelta
from typing import List, Optional, Any
from contextlib import contextmanager

from fastapi import FastAPI, Query, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# Try to import ClickHouse, but make it optional
try:
    import clickhouse_connect
    CLICKHOUSE_AVAILABLE = True
except ImportError:
    CLICKHOUSE_AVAILABLE = False

app = FastAPI(
    title="CogniStream API",
    description="Developer Flow-State & Cognitive Load Analytics API",
    version="0.3.0",
)

# CORS for React frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Database configuration
USE_CLICKHOUSE = os.getenv("USE_CLICKHOUSE", "false").lower() == "true" and CLICKHOUSE_AVAILABLE
# Use absolute path for SQLite
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
SQLITE_PATH = os.getenv("SQLITE_PATH", os.path.join(PROJECT_ROOT, "data", "cognistream.db"))
# Ensure absolute path
SQLITE_PATH = os.path.abspath(SQLITE_PATH)
CLICKHOUSE_HOST = os.getenv("CLICKHOUSE_HOST", "localhost")
CLICKHOUSE_PORT = int(os.getenv("CLICKHOUSE_PORT", "8123"))
CLICKHOUSE_DB = os.getenv("CLICKHOUSE_DB", "cognistream")
CLICKHOUSE_USER = os.getenv("CLICKHOUSE_USER", "default")
CLICKHOUSE_PASSWORD = os.getenv("CLICKHOUSE_PASSWORD", "")

@contextmanager
def get_db_connection():
    """Get database connection (SQLite or ClickHouse)."""
    if USE_CLICKHOUSE:
        try:
            import clickhouse_connect
            client = clickhouse_connect.get_client(
                host=os.getenv("CLICKHOUSE_HOST", "localhost"),
                port=int(os.getenv("CLICKHOUSE_PORT", "8123")),
                database=os.getenv("CLICKHOUSE_DB", "cognistream"),
                username=os.getenv("CLICKHOUSE_USER", "default"),
                password=os.getenv("CLICKHOUSE_PASSWORD", ""),
            )
            yield client
        except Exception as e:
            raise HTTPException(status_code=503, detail=f"ClickHouse unavailable: {str(e)}")
    else:
        conn = sqlite3.connect(SQLITE_PATH)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()


# ============================================
# Helper Functions
# ============================================

def execute_query(db, query: str, params: Optional[list] = None) -> List[dict]:
    """Execute query and return list of dicts. Works with both SQLite and ClickHouse."""
    try:
        if USE_CLICKHOUSE:
            result = db.query(query, parameters=params or [])
            columns = result.column_names
            return [dict(zip(columns, row)) for row in result.result_rows]
        else:
            # SQLite
            cursor = db.execute(query, params or [])
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


def get_db():
    """FastAPI dependency for database connection."""
    with get_db_connection() as db:
        yield db


# ============================================
# Pydantic Models
# ============================================

class DeveloperDailyMetrics(BaseModel):
    date: str
    user_id: str
    user_name: str
    team: str
    coding_minutes: float
    flow_minutes: float
    num_sessions: int
    num_flow_sessions: int
    lines_changed: int
    characters_typed: int
    files_touched: int
    projects_worked_on: int
    commits: int
    prs_opened: int
    prs_merged: int
    reviews_submitted: int
    messages_sent: int
    bot_notifications_received: int
    ci_cd_alerts: int
    deploy_notifications: int
    jira_updates: int
    context_switches: int
    flow_percentage: float
    interruption_rate: float


class TeamDailyMetrics(BaseModel):
    date: str
    team: str
    active_developers: int
    total_coding_hours: float
    total_flow_hours: float
    avg_flow_percentage: float
    total_commits: int
    total_prs: int
    total_reviews: int
    total_messages: int
    total_bot_interruptions: int
    ci_cd_interruptions: int
    deploy_interruptions: int
    avg_context_switches: float
    max_context_switches: int
    team_flow_health_score: float


class FlowBlock(BaseModel):
    id: str
    user_id: str
    user_name: str
    team: str
    date: str
    block_start: str
    block_end: str
    duration_minutes: float
    project: Optional[str]
    primary_language: Optional[str]
    lines_changed: int
    files_touched: int
    is_flow_state: bool
    coding_ratio: float
    interruption_count: int
    ci_cd_interruptions: int
    deploy_interruptions: int
    alert_interruptions: int
    jira_interruptions: int
    human_interruptions: int
    first_interruption_time: Optional[str]
    last_interruption_time: Optional[str]
    time_to_first_interruption_minutes: Optional[float]
    flow_recovered: bool
    recovery_time_minutes: Optional[float]


class InterruptionEvent(BaseModel):
    id: str
    user_id: str
    user_name: str
    team: str
    timestamp: str
    date: str
    hour: int
    source: str
    type: str
    channel: Optional[str]
    in_flow_block: bool
    flow_block_id: Optional[str]
    time_into_flow_minutes: float
    flow_recovered: bool
    recovery_time_minutes: Optional[float]
    context_switch: bool


class ContextSwitchingTax(BaseModel):
    date: str
    user_id: str
    user_name: str
    team: str
    source: str
    type: str
    interruption_count: int
    tax_minutes: float
    avg_recovery_minutes: float


class TeamSummary(BaseModel):
    team: str
    active_developers: int
    total_coding_hours: float
    total_flow_hours: float
    avg_flow_percentage: float
    total_interruptions: int
    context_switching_tax_minutes: float
    team_flow_health_score: float


class DashboardSummary(BaseModel):
    date: str
    total_developers: int
    total_coding_hours: float
    total_flow_hours: float
    avg_flow_percentage: float
    total_interruptions: int
    total_context_switching_tax_minutes: float
    teams: List[TeamSummary]


# ============================================
# Helper Functions
# ============================================

def execute_query(db, query: str, params: Optional[list] = None) -> List[dict]:
    """Execute query and return list of dicts. Works with both SQLite and ClickHouse."""
    try:
        if USE_CLICKHOUSE:
            result = db.query(query, parameters=params or [])
            columns = result.column_names
            return [dict(zip(columns, row)) for row in result.result_rows]
        else:
            # SQLite
            cursor = db.execute(query, params or [])
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


def get_db():
    """FastAPI dependency for database connection."""
    with get_db_connection() as db:
        yield db


# ============================================
# Pydantic Models
# ============================================

class DeveloperDailyMetrics(BaseModel):
    date: str
    user_id: str
    user_name: str
    team: str
    coding_minutes: float
    flow_minutes: float
    num_sessions: int
    num_flow_sessions: int
    lines_changed: int
    characters_typed: int
    files_touched: int
    projects_worked_on: int
    commits: int
    prs_opened: int
    prs_merged: int
    reviews_submitted: int
    messages_sent: int
    bot_notifications_received: int
    ci_cd_alerts: int
    deploy_notifications: int
    jira_updates: int
    context_switches: int
    flow_percentage: float
    interruption_rate: float


class TeamDailyMetrics(BaseModel):
    date: str
    team: str
    active_developers: int
    total_coding_hours: float
    total_flow_hours: float
    avg_flow_percentage: float
    total_commits: int
    total_prs: int
    total_reviews: int
    total_messages: int
    total_bot_interruptions: int
    ci_cd_interruptions: int
    deploy_interruptions: int
    avg_context_switches: float
    max_context_switches: int
    team_flow_health_score: float


class FlowBlock(BaseModel):
    id: str
    user_id: str
    user_name: str
    team: str
    date: str
    block_start: str
    block_end: str
    duration_minutes: float
    project: Optional[str]
    primary_language: Optional[str]
    lines_changed: int
    files_touched: int
    is_flow_state: bool
    coding_ratio: float
    interruption_count: int
    ci_cd_interruptions: int
    deploy_interruptions: int
    alert_interruptions: int
    jira_interruptions: int
    human_interruptions: int
    first_interruption_time: Optional[str]
    last_interruption_time: Optional[str]
    time_to_first_interruption_minutes: Optional[float]
    flow_recovered: bool
    recovery_time_minutes: Optional[float]


class InterruptionEvent(BaseModel):
    id: str
    user_id: str
    user_name: str
    team: str
    timestamp: str
    date: str
    hour: int
    source: str
    type: str
    channel: Optional[str]
    in_flow_block: bool
    flow_block_id: Optional[str]
    time_into_flow_minutes: float
    flow_recovered: bool
    recovery_time_minutes: Optional[float]
    context_switch: bool


class ContextSwitchingTax(BaseModel):
    date: str
    user_id: str
    user_name: str
    team: str
    source: str
    type: str
    interruption_count: int
    tax_minutes: float
    avg_recovery_minutes: float


class TeamSummary(BaseModel):
    team: str
    active_developers: int
    total_coding_hours: float
    total_flow_hours: float
    avg_flow_percentage: float
    total_interruptions: int
    context_switching_tax_minutes: float
    team_flow_health_score: float


class DashboardSummary(BaseModel):
    date: str
    total_developers: int
    total_coding_hours: float
    total_flow_hours: float
    avg_flow_percentage: float
    total_interruptions: int
    total_context_switching_tax_minutes: float
    teams: List[TeamSummary]


# ============================================
# Helper Functions
# ============================================

def execute_query(db, query: str, params: Optional[list] = None) -> List[dict]:
    """Execute query and return list of dicts. Works with both SQLite and ClickHouse."""
    try:
        if USE_CLICKHOUSE:
            result = db.query(query, parameters=params or [])
            columns = result.column_names
            return [dict(zip(columns, row)) for row in result.result_rows]
        else:
            # SQLite
            cursor = db.execute(query, params or [])
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


def get_db():
    """FastAPI dependency for database connection."""
    with get_db_connection() as db:
        yield db


# ============================================
# Pydantic Models
# ============================================

class DeveloperDailyMetrics(BaseModel):
    date: str
    user_id: str
    user_name: str
    team: str
    coding_minutes: float
    flow_minutes: float
    num_sessions: int
    num_flow_sessions: int
    lines_changed: int
    characters_typed: int
    files_touched: int
    projects_worked_on: int
    commits: int
    prs_opened: int
    prs_merged: int
    reviews_submitted: int
    messages_sent: int
    bot_notifications_received: int
    ci_cd_alerts: int
    deploy_notifications: int
    jira_updates: int
    context_switches: int
    flow_percentage: float
    interruption_rate: float


class TeamDailyMetrics(BaseModel):
    date: str
    team: str
    active_developers: int
    total_coding_hours: float
    total_flow_hours: float
    avg_flow_percentage: float
    total_commits: int
    total_prs: int
    total_reviews: int
    total_messages: int
    total_bot_interruptions: int
    ci_cd_interruptions: int
    deploy_interruptions: int
    avg_context_switches: float
    max_context_switches: int
    team_flow_health_score: float


class FlowBlock(BaseModel):
    id: str
    user_id: str
    user_name: str
    team: str
    date: str
    block_start: str
    block_end: str
    duration_minutes: float
    project: Optional[str]
    primary_language: Optional[str]
    lines_changed: int
    files_touched: int
    is_flow_state: bool
    coding_ratio: float
    interruption_count: int
    ci_cd_interruptions: int
    deploy_interruptions: int
    alert_interruptions: int
    jira_interruptions: int
    human_interruptions: int
    first_interruption_time: Optional[str]
    last_interruption_time: Optional[str]
    time_to_first_interruption_minutes: Optional[float]
    flow_recovered: bool
    recovery_time_minutes: Optional[float]


class InterruptionEvent(BaseModel):
    id: str
    user_id: str
    user_name: str
    team: str
    timestamp: str
    date: str
    hour: int
    source: str
    type: str
    channel: Optional[str]
    in_flow_block: bool
    flow_block_id: Optional[str]
    time_into_flow_minutes: float
    flow_recovered: bool
    recovery_time_minutes: Optional[float]
    context_switch: bool


class ContextSwitchingTax(BaseModel):
    date: str
    user_id: str
    user_name: str
    team: str
    source: str
    type: str
    interruption_count: int
    tax_minutes: float
    avg_recovery_minutes: float


class TeamSummary(BaseModel):
    team: str
    active_developers: int
    total_coding_hours: float
    total_flow_hours: float
    avg_flow_percentage: float
    total_interruptions: int
    context_switching_tax_minutes: float
    team_flow_health_score: float


class DashboardSummary(BaseModel):
    date: str
    total_developers: int
    total_coding_hours: float
    total_flow_hours: float
    avg_flow_percentage: float
    total_interruptions: int
    total_context_switching_tax_minutes: float
    teams: List[TeamSummary]


# ============================================
# Helper Functions
# ============================================

def execute_query(db, query: str, params: Optional[list] = None) -> List[dict]:
    """Execute query and return list of dicts. Works with both SQLite and ClickHouse."""
    try:
        if USE_CLICKHOUSE:
            result = db.query(query, parameters=params or [])
            columns = result.column_names
            return [dict(zip(columns, row)) for row in result.result_rows]
        else:
            # SQLite
            cursor = db.execute(query, params or [])
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")


def get_db():
    """FastAPI dependency for database connection."""
    with get_db_connection() as db:
        yield db


# ============================================
# API Endpoints
# ============================================

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "service": "cognistream-api", "db": "clickhouse" if USE_CLICKHOUSE else "sqlite"}


@app.get("/api/dashboard/summary", response_model=DashboardSummary)
async def get_dashboard_summary(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    db=Depends(get_db)
):
    """Get dashboard summary for a specific date."""
    
    # Get overall stats
    if USE_CLICKHOUSE:
        stats_query = """
            SELECT 
                COUNT(DISTINCT user_id) as total_developers,
                SUM(coding_minutes)/60 as total_coding_hours,
                SUM(flow_minutes)/60 as total_flow_hours,
                AVG(flow_percentage) as avg_flow_percentage,
                SUM(num_interruptions) as total_interruptions,
                SUM(context_switching_tax_minutes) as total_context_switching_tax_minutes
            FROM dev_daily_activity
            WHERE date = {date:String}
        """
        params = [date]
    else:
        stats_query = """
            SELECT 
                COUNT(DISTINCT user_id) as total_developers,
                SUM(coding_minutes)/60 as total_coding_hours,
                SUM(flow_minutes)/60 as total_flow_hours,
                AVG(flow_percentage) as avg_flow_percentage,
                SUM(num_interruptions) as total_interruptions,
                SUM(context_switching_tax_minutes) as total_context_switching_tax_minutes
            FROM dev_daily_activity
            WHERE date = ?
        """
        params = [date]
    
    stats = execute_query(db, stats_query, params)
    overall = stats[0] if stats else {}
    
    # Get team breakdown
    if USE_CLICKHOUSE:
        team_query = """
            SELECT 
                team,
                active_developers,
                total_coding_hours,
                total_flow_hours,
                avg_flow_percentage,
                total_interruptions,
                ci_cd_interruptions + deploy_interruptions + alert_interruptions + jira_interruptions + human_interruptions as total_interruptions,
                context_switching_tax_minutes,
                team_flow_health_score
            FROM team_daily_metrics
            WHERE date = {date:String}
            ORDER BY team
        """
        params = [date]
    else:
        team_query = """
            SELECT 
                team,
                active_developers,
                total_coding_hours,
                total_flow_hours,
                avg_flow_percentage,
                total_interruptions,
                ci_cd_interruptions + deploy_interruptions + alert_interruptions + jira_interruptions + human_interruptions as total_interruptions,
                context_switching_tax_minutes,
                team_flow_health_score
            FROM team_daily_metrics
            WHERE date = ?
            ORDER BY team
        """
        params = [date]
    
    teams_data = execute_query(db, team_query, params)
    
    teams = [
        TeamSummary(
            team=row["team"],
            active_developers=row["active_developers"],
            total_coding_hours=row["total_coding_hours"],
            total_flow_hours=row["total_flow_hours"],
            avg_flow_percentage=round(row["avg_flow_percentage"], 1),
            total_interruptions=row["total_interruptions"],
            context_switching_tax_minutes=round(row["context_switching_tax_minutes"], 1),
            team_flow_health_score=round(row["team_flow_health_score"], 1),
        )
        for row in teams_data
    ]
    
    return DashboardSummary(
        date=date,
        total_developers=overall.get("total_developers", 0),
        total_coding_hours=round(overall.get("total_coding_hours", 0), 1),
        total_flow_hours=round(overall.get("total_flow_hours", 0), 1),
        avg_flow_percentage=round(overall.get("avg_flow_percentage", 0), 1),
        total_interruptions=overall.get("total_interruptions", 0),
        total_context_switching_tax_minutes=round(overall.get("total_context_switching_tax_minutes", 0), 1),
        teams=teams,
    )


@app.get("/api/developers", response_model=List[DeveloperDailyMetrics])
async def get_developers(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    team: Optional[str] = Query(None, description="Filter by team"),
    db=Depends(get_db)
):
    """Get developer daily metrics for a specific date."""
    
    if USE_CLICKHOUSE:
        query = """
            SELECT 
                date, user_id, user_name, team,
                coding_minutes, flow_minutes, num_sessions, num_flow_sessions,
                lines_changed, characters_typed, files_touched, projects_worked_on,
                commits, prs_opened, prs_merged, reviews_submitted,
                messages_sent, bot_notifications_received, ci_cd_alerts,
                deploy_notifications, jira_updates,
                context_switches, flow_percentage, interruption_rate
            FROM dev_daily_activity
            WHERE date = {date:String}
        """
        params = [date]
        if team:
            query += " AND team = {team:String}"
            params.append(team)
        query += " ORDER BY flow_percentage DESC"
    else:
        query = """
            SELECT 
                date, user_id, user_name, team,
                coding_minutes, flow_minutes, num_sessions, num_flow_sessions,
                lines_changed, characters_typed, files_touched, projects_worked_on,
                commits, prs_opened, prs_merged, reviews_submitted,
                messages_sent, bot_notifications_received, ci_cd_alerts,
                deploy_notifications, jira_updates,
                context_switches, flow_percentage, interruption_rate
            FROM dev_daily_activity
            WHERE date = ?
        """
        params = [date]
        if team:
            query += " AND team = ?"
            params.append(team)
        query += " ORDER BY flow_percentage DESC"
    
    rows = execute_query(db, query, params)
    return [DeveloperDailyMetrics(**row) for row in rows]


@app.get("/api/teams", response_model=List[TeamDailyMetrics])
async def get_teams(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    db=Depends(get_db)
):
    """Get team daily metrics for a specific date."""
    
    if USE_CLICKHOUSE:
        query = "SELECT * FROM team_daily_metrics WHERE date = {date:String} ORDER BY team"
        params = [date]
    else:
        query = "SELECT * FROM team_daily_metrics WHERE date = ? ORDER BY team"
        params = [date]
    
    rows = execute_query(db, query, params)
    return [TeamDailyMetrics(**row) for row in rows]


@app.get("/api/flow-blocks", response_model=List[FlowBlock])
async def get_flow_blocks(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    team: Optional[str] = Query(None, description="Filter by team"),
    flow_only: bool = Query(True, description="Only return flow state blocks"),
    db=Depends(get_db)
):
    """Get flow blocks for a specific date."""
    
    if USE_CLICKHOUSE:
        query = "SELECT * FROM flow_blocks_detailed WHERE date = {date:String}"
        params = [date]
    else:
        query = "SELECT * FROM flow_blocks_detailed WHERE date = ?"
        params = [date]
    
    if user_id:
        if USE_CLICKHOUSE:
            query += " AND user_id = {user_id:String}"
        else:
            query += " AND user_id = ?"
        params.append(user_id)
    
    if team:
        if USE_CLICKHOUSE:
            query += " AND team = {team:String}"
        else:
            query += " AND team = ?"
        params.append(team)
    
    if flow_only:
        query += " AND is_flow_state = 1"
    
    query += " ORDER BY block_start"
    
    rows = execute_query(db, query, params)
    return [FlowBlock(**row) for row in rows]


@app.get("/api/interruptions", response_model=List[InterruptionEvent])
async def get_interruptions(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    team: Optional[str] = Query(None, description="Filter by team"),
    source: Optional[str] = Query(None, description="Filter by source (slack, github)"),
    in_flow_only: bool = Query(True, description="Only interruptions during flow blocks"),
    db=Depends(get_db)
):
    """Get interruption events for a specific date."""
    
    if USE_CLICKHOUSE:
        query = "SELECT * FROM interruption_events WHERE date = {date:String}"
        params = [date]
    else:
        query = "SELECT * FROM interruption_events WHERE date = ?"
        params = [date]
    
    if user_id:
        if USE_CLICKHOUSE:
            query += " AND user_id = {user_id:String}"
        else:
            query += " AND user_id = ?"
        params.append(user_id)
    
    if team:
        if USE_CLICKHOUSE:
            query += " AND team = {team:String}"
        else:
            query += " AND team = ?"
        params.append(team)
    
    if source:
        if USE_CLICKHOUSE:
            query += " AND source = {source:String}"
        else:
            query += " AND source = ?"
        params.append(source)
    
    if in_flow_only:
        query += " AND in_flow_block = 1"
    
    query += " ORDER BY timestamp"
    
    rows = execute_query(db, query, params)
    return [InterruptionEvent(**row) for row in rows]


@app.get("/api/context-switching-tax", response_model=List[ContextSwitchingTax])
async def get_context_switching_tax(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    db=Depends(get_db)
):
    """Get context switching tax breakdown for a specific date."""
    
    if USE_CLICKHOUSE:
        query = "SELECT * FROM context_switching_tax WHERE date = {date:String}"
        params = [date]
    else:
        query = "SELECT * FROM context_switching_tax WHERE date = ?"
        params = [date]
    
    if user_id:
        if USE_CLICKHOUSE:
            query += " AND user_id = {user_id:String}"
        else:
            query += " AND user_id = ?"
        params.append(user_id)
    
    query += " ORDER BY tax_minutes DESC"
    
    rows = execute_query(db, query, params)
    return [ContextSwitchingTax(**row) for row in rows]


@app.get("/api/flow-trends")
async def get_flow_trends(
    team: Optional[str] = Query(None, description="Filter by team"),
    days: int = Query(14, description="Number of days to look back"),
    db=Depends(get_db)
):
    """Get flow trends over time."""
    
    end_date = datetime.utcnow().date()
    start_date = end_date - timedelta(days=days)
    
    if USE_CLICKHOUSE:
        query = """
            SELECT 
                date,
                team,
                SUM(flow_minutes)/60 as total_flow_hours,
                SUM(coding_minutes)/60 as total_coding_hours,
                AVG(flow_percentage) as avg_flow_percentage,
                SUM(num_interruptions) as total_interruptions,
                SUM(context_switching_tax_minutes) as total_tax_minutes
            FROM dev_daily_activity
            WHERE date >= {start_date:String} AND date <= {end_date:String}
        """
        params = [start_date.isoformat(), end_date.isoformat()]
    else:
        query = """
            SELECT 
                date,
                team,
                SUM(flow_minutes)/60 as total_flow_hours,
                SUM(coding_minutes)/60 as total_coding_hours,
                AVG(flow_percentage) as avg_flow_percentage,
                SUM(num_interruptions) as total_interruptions,
                SUM(context_switching_tax_minutes) as total_tax_minutes
            FROM dev_daily_activity
            WHERE date >= ? AND date <= ?
        """
        params = [start_date.isoformat(), end_date.isoformat()]
    
    if team:
        if USE_CLICKHOUSE:
            query += " AND team = {team:String}"
        else:
            query += " AND team = ?"
        params.append(team)
    
    query += " GROUP BY date, team ORDER BY date, team"
    
    rows = execute_query(db, query, params)
    return rows


@app.get("/api/interruption-breakdown")
async def get_interruption_breakdown(
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    team: Optional[str] = Query(None, description="Filter by team"),
    db=Depends(get_db)
):
    """Get interruption type breakdown for a date."""
    
    if USE_CLICKHOUSE:
        query = """
            SELECT 
                source,
                type,
                COUNT(*) as count,
                SUM(if(context_switch, 1, 0)) as context_switches,
                AVG(recovery_time_minutes) as avg_recovery_minutes
            FROM interruption_events
            WHERE date = {date:String}
        """
        params = [date]
    else:
        query = """
            SELECT 
                source,
                type,
                COUNT(*) as count,
                SUM(CASE WHEN context_switch THEN 1 ELSE 0 END) as context_switches,
                AVG(recovery_time_minutes) as avg_recovery_minutes
            FROM interruption_events
            WHERE date = ?
        """
        params = [date]
    
    if team:
        if USE_CLICKHOUSE:
            query += " AND team = {team:String}"
        else:
            query += " AND team = ?"
        params.append(team)
    
    query += " GROUP BY source, type ORDER BY count DESC"
    
    rows = execute_query(db, query, params)
    return rows


@app.get("/api/developer/{user_id}/timeline")
async def get_developer_timeline(
    user_id: str,
    date: str = Query(..., description="Date in YYYY-MM-DD format"),
    db=Depends(get_db)
):
    """Get detailed timeline for a specific developer on a date."""
    
    if USE_CLICKHOUSE:
        flow_query = "SELECT * FROM flow_blocks_detailed WHERE date = {date:String} AND user_id = {user_id:String} ORDER BY block_start"
        int_query = "SELECT * FROM interruption_events WHERE date = {date:String} AND user_id = {user_id:String} ORDER BY timestamp"
        metrics_query = "SELECT * FROM dev_daily_activity WHERE date = {date:String} AND user_id = {user_id:String}"
        params = [date, user_id]
    else:
        flow_query = "SELECT * FROM flow_blocks_detailed WHERE date = ? AND user_id = ? ORDER BY block_start"
        int_query = "SELECT * FROM interruption_events WHERE date = ? AND user_id = ? ORDER BY timestamp"
        metrics_query = "SELECT * FROM dev_daily_activity WHERE date = ? AND user_id = ?"
        params = [date, user_id]
    
    flow_blocks = execute_query(db, flow_query, params)
    interruptions = execute_query(db, int_query, params)
    metrics = execute_query(db, metrics_query, params)
    
    return {
        "user_id": user_id,
        "date": date,
        "metrics": metrics[0] if metrics else None,
        "flow_blocks": flow_blocks,
        "interruptions": interruptions,
    }


@app.get("/api/teams")
async def list_teams(db=Depends(get_db)):
    """List all teams."""
    query = "SELECT DISTINCT team FROM dev_daily_activity ORDER BY team"
    rows = execute_query(db, query)
    return [row["team"] for row in rows]


@app.get("/api/developers")
async def list_developers(
    team: Optional[str] = Query(None, description="Filter by team"),
    db=Depends(get_db)
):
    """List all developers, optionally filtered by team."""
    query = "SELECT DISTINCT user_id, user_name, team FROM dev_daily_activity"
    params = []
    
    if team:
        if USE_CLICKHOUSE:
            query += " WHERE team = {team:String}"
        else:
            query += " WHERE team = ?"
        params.append(team)
    
    query += " ORDER BY user_name"
    rows = execute_query(db, query, params)
    return rows


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
