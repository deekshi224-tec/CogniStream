import type {
  ContextSwitchingResponse,
  DeveloperMetrics,
  FlowBlocksResponse,
  OverviewResponse,
  PipelineAuditResponse,
  PolicySimulationPayload,
  PolicySimulationResponse,
  TeamComparisonRow,
} from "../types/analytics";

const BASE = "/api/v1";

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) {
    const text = await res.text();
    if (res.status === 500 && !text) {
      throw new Error(
        "FastAPI backend is not running on port 8000. Run `.venv\\Scripts\\python.exe -m uvicorn backend.app.main:app --port 8000` in a second terminal (or run `./start_cognistream.ps1`)."
      );
    }
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getOverview: (teamId: string, days: number) =>
    fetchJson<OverviewResponse>(`${BASE}/overview?team_id=${encodeURIComponent(teamId)}&days=${days}`),

  getTeams: (days: number) =>
    fetchJson<{ days: number; teams: TeamComparisonRow[] }>(`${BASE}/teams?days=${days}`),

  getContextSwitching: (teamId: string, days: number) =>
    fetchJson<ContextSwitchingResponse>(
      `${BASE}/context-switching?team_id=${encodeURIComponent(teamId)}&days=${days}`
    ),

  getFlowBlocks: (teamId: string, days: number) =>
    fetchJson<FlowBlocksResponse>(
      `${BASE}/flow-blocks?team_id=${encodeURIComponent(teamId)}&days=${days}`
    ),

  getDevelopers: (teamId: string, days: number) =>
    fetchJson<{ developers: DeveloperMetrics[] }>(
      `${BASE}/developers?team_id=${encodeURIComponent(teamId)}&days=${days}`
    ),

  simulatePolicy: (payload: PolicySimulationPayload) =>
    fetchJson<PolicySimulationResponse>(`${BASE}/simulator/policy`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  getPipelineAudit: () => fetchJson<PipelineAuditResponse>(`${BASE}/pipeline/audit`),

  runPipeline: (lookbackDays = 14) =>
    fetchJson<{ run: unknown; audit: PipelineAuditResponse }>(`${BASE}/pipeline/run`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lookback_days: lookbackDays, trigger: "dashboard_ui" }),
    }),
};
