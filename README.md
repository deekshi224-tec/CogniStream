# CogniStream · Developer Flow-State & Cognitive Load Analytics

CogniStream replaces flawed engineering output metrics (*lines of code*, *commits*, *tickets closed*) with **cognitive friction & deep-flow telemetry**. By unifying event streams from **GitHub**, **Slack**, **Jira**, and **VSCode Activity Watch** through **Apache Airflow**, **Polars**, and **ClickHouse**, CogniStream pinpoints exact **Context-Switching Tax** and **Uninterrupted 90+ Minute Flow Blocks**.

---

## Key Architecture & Modules

| Module | Technology | Role |
|---|---|---|
| **Orchestration** | Apache Airflow (`airflow/dags/cognistream_daily_etl.py`) & CLI (`pipeline/run_pipeline.py`) | Extracts raw JSON payloads from GitHub, Slack, Jira, and VSCode Activity Watch APIs on a `@daily` schedule. |
| **Data Processing** | Python & Polars (`pipeline/transforms/`) | Cleans/deduplicates events, sessionizes IDE heartbeats, detects **90+ min Deep Flow Blocks**, computes **Context-Switching Tax** & **Cognitive Load Index**, and powers the **Policy Simulator**. |
| **OLAP Storage** | ClickHouse (`clickhouse/init/01_schema.sql`) & Local Polars/Parquet Store | Monthly partitioned `ReplacingMergeTree` tables & `AggregatingMergeTree` materialized views (`raw_events`, `flow_blocks`, `interruption_events`). |
| **API Layer** | FastAPI (`backend/app/`) | Serves sub-second aggregated analytics, What-If policy simulations, and Airflow/ClickHouse audit metadata. |
| **Dashboard UI** | React 18 + TypeScript + Tailwind CSS + **Tremor.js** (`frontend/`) | Enterprise analytics UI featuring KPI ribbons, Context-Switching attribution charts, 90m+ Flow Block trackers, Output-vs-Flow paradox analysis, and an interactive Policy Simulator. |

---

## Implemented Core & Advanced Features

1. **Uninterrupted Flow-State Engine (90+ min blocks)**: Polars window-expression sessionizer groups 5-minute VSCode Activity Watch heartbeats and slices coding windows against mid-session interruptions, computing attention-residue recovery tax and aborted warm-up penalties.
2. **Context-Switching Tax & Attribution**: Proves why **Team A (Core Platform)**—despite leading in commits and closed Jira tickets—loses **~41.5%** of peak cognitive flow due to automated **CI/CD Slack alerts** interrupting active IDE sessions.
3. **Output vs. Flow Paradox View**: Contrasts traditional vanity metrics (`commits`, `LOC`, `tickets closed`) against true cognitive health (`Deep Flow %`, `Peak Flow Loss %`, `Cognitive Load Index`).
4. **Notification Policy "What-If" Simulator** (`POST /api/v1/simulator/policy`): Replays historical raw events through the Polars engine to quantify deep flow hours recovered when batching CI/CD alerts, enabling Morning/Afternoon Focus Shields, or auto-muting Slack DMs during active flow.
5. **Developer Burnout & Cognitive Load Leaderboard**: Per-engineer flow efficiency, 90m+ block counts, and burnout risk classification (`Optimal`, `Elevated`, `Critical`).
6. **Airflow DAG & ClickHouse Schema Audit**: Inspects DAG task lineage, recent run timings, table row counts, and triggers on-demand ETL runs from the UI.

---

## Quickstart (Local Zero-Dependency Mode on Windows/macOS/Linux)

### 1. Backend & Polars Pipeline
```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

# Run ETL pipeline (Extract -> Polars Clean -> Flow Engine -> Parquet Store)
.venv\Scripts\python.exe -m pipeline.run_pipeline

# Start FastAPI server (auto-bootstraps data on startup if missing)
.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

### 2. Frontend (React + Tremor.js)
```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```
Open **http://localhost:5173** (API docs available at **http://localhost:8000/docs**).

### 3. Run Automated Tests
```powershell
.venv\Scripts\python.exe -m pytest -v
```

---

## Full Production Stack (Docker Compose: ClickHouse + Airflow + FastAPI + React)

```bash
docker compose up --build
```
- **CogniStream Dashboard**: http://localhost:5173
- **FastAPI Docs**: http://localhost:8000/docs
- **Apache Airflow UI**: http://localhost:8080 (`admin` / `admin`)
- **ClickHouse HTTP**: http://localhost:8123 (`cognistream` / `cognistream_dev`)
