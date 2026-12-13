export interface TeamOption {
  id: string;
  name: string;
}

export interface OverviewResponse {
  team_id: string;
  days: number;
  query_ms: number;
  kpis: {
    total_ide_hours: number;
    deep_flow_hours: number;
    deep_flow_pct: number;
    deep_flow_blocks_count: number;
    context_switching_tax_hours: number;
    peak_flow_loss_pct: number;
    ci_cd_peak_loss_pct: number;
    avg_cognitive_load: number;
    interruptions_count: number;
    total_commits: number;
    tickets_closed: number;
  };
  teams: TeamOption[];
  daily_trend: Array<{
    date: string;
    iso_date: string;
    "Deep Flow (hrs)": number;
    "Context-Switching Tax (hrs)": number;
    "Total IDE (hrs)": number;
    "Cognitive Load": number;
  }>;
}

export interface TeamComparisonRow {
  team_id: string;
  team_name: string;
  ide_hours: number;
  deep_flow_hours: number;
  deep_flow_pct: number;
  deep_flow_blocks: number;
  context_tax_hours: number;
  peak_flow_loss_pct: number;
  ci_cd_peak_loss_pct: number;
  avg_cognitive_load: number;
  commits: number;
  loc_changed: number;
  tickets_closed: number;
  interruptions: number;
  top_blocker: string;
}

export interface ContextSwitchingResponse {
  team_id: string;
  days: number;
  avg_time_before_interruption_mins: number;
  by_trigger: Array<{
    trigger_source: string;
    name: string;
    count: number;
    lost_hours: number;
    recovery_hours: number;
    share_pct: number;
    peak_pct: number;
  }>;
  hourly_friction: Array<{
    hour: string;
    "CI/CD Slack Alerts (hrs)": number;
    "Slack DMs & Mentions (hrs)": number;
    "Jira & PR Escalations (hrs)": number;
    total_interruptions: number;
  }>;
  recent_interruptions: Array<{
    interruption_id: string;
    timestamp: string;
    developer_name: string;
    team_name: string;
    trigger_label: string;
    trigger_source: string;
    channel_or_repo: string;
    summary: string;
    prior_streak_mins: number;
    lost_flow_mins: number;
    in_peak_flow: boolean;
  }>;
}

export interface FlowBlocksResponse {
  latest_date: string | null;
  duration_distribution: Array<{
    bucket: string;
    Blocks: number;
  }>;
  developer_timelines: Array<{
    developer_id: string;
    developer_name: string;
    team_id: string;
    team_name: string;
    date: string;
    tracker: Array<{
      color: "emerald" | "amber" | "rose";
      tooltip: string;
    }>;
    segments: Array<{
      block_id: string;
      start: string;
      end: string;
      duration_mins: number;
      is_deep_flow: boolean;
      interrupted_by: string;
      recovery_tax_mins: number;
      cognitive_load_score: number;
    }>;
  }>;
}

export interface DeveloperMetrics {
  developer_id: string;
  name: string;
  role: string;
  team_id: string;
  team_name: string;
  primary_repo: string;
  ide_hours: number;
  deep_flow_hours: number;
  deep_flow_pct: number;
  deep_flow_blocks: number;
  context_tax_hours: number;
  interruptions: number;
  avg_cognitive_load: number;
  burnout_risk: "Optimal" | "Elevated" | "Critical";
  top_interruption_trigger: string;
  commits: number;
}

export interface PolicySimulationPayload {
  team_id: string;
  batch_ci_cd_alerts: boolean;
  protect_morning_focus: boolean;
  protect_afternoon_focus: boolean;
  mute_human_dms_in_flow: boolean;
  defer_jira_escalations: boolean;
}

export interface PolicySummaryMetrics {
  deep_flow_hours: number;
  total_ide_hours: number;
  deep_flow_pct: number;
  deep_flow_blocks: number;
  context_switching_tax_hours: number;
  peak_flow_loss_pct: number;
  avg_cognitive_load: number;
  interruptions_count: number;
}

export interface PolicySimulationResponse {
  team_id: string;
  baseline: PolicySummaryMetrics;
  projected: PolicySummaryMetrics;
  delta: {
    deep_flow_hours_gained: number;
    deep_flow_pct_gained: number;
    deep_flow_blocks_gained: number;
    tax_hours_saved: number;
    peak_flow_loss_reduced_pct: number;
    cognitive_load_reduction: number;
    interruptions_prevented: number;
  };
}

export interface PipelineAuditResponse {
  dag_id: string;
  schedule: string;
  backend_mode: string;
  dag_tasks: Array<{
    id: string;
    upstream: string[];
    engine: string;
  }>;
  table_stats: Array<{
    table: string;
    engine: string;
    rows: number;
    partition_by: string;
  }>;
  recent_runs: Array<{
    run_id: string;
    dag_id: string;
    trigger: string;
    backend: string;
    status: string;
    duration_ms: number;
    completed_at: string;
    tables: Record<string, number>;
    extracted_counts?: Record<string, number>;
  }>;
  clickhouse_schema_sql: string;
}
