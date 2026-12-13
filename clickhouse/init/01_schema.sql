-- ============================================================================
-- CogniStream ClickHouse OLAP Schema
-- Optimized for high-throughput time-series developer telemetry & flow analytics
-- ============================================================================

CREATE DATABASE IF NOT EXISTS cognistream;

-- 1. Unified Raw Event Stream (GitHub, Slack, Jira, VSCode Activity Watch)
-- Partitioned monthly and ordered by (team_id, developer_id, timestamp) for
-- fast team-level range scans and developer sessionization.
CREATE TABLE IF NOT EXISTS cognistream.raw_events
(
    event_id        String,
    timestamp       DateTime64(3, 'UTC'),
    event_date      Date MATERIALIZED toDate(timestamp),
    team_id         LowCardinality(String),
    team_name       LowCardinality(String),
    developer_id    LowCardinality(String),
    developer_name  String,
    source          Enum8('github' = 1, 'slack' = 2, 'jira' = 3, 'ide' = 4),
    event_type      LowCardinality(String),
    category        LowCardinality(String),   -- 'deep_work', 'interruption_ci_cd', 'interruption_dm', 'interruption_jira', 'output_commit', 'output_pr'
    severity        Enum8('none' = 0, 'low' = 1, 'medium' = 2, 'high' = 3, 'critical' = 4),
    duration_mins   Float32 DEFAULT 0,
    is_automated    UInt8 DEFAULT 0,
    channel_or_repo String DEFAULT '',
    summary         String DEFAULT '',
    lines_changed   UInt32 DEFAULT 0,
    metadata_json   String DEFAULT '{}',
    ingested_at     DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(ingested_at)
PARTITION BY toYYYYMM(timestamp)
ORDER BY (team_id, developer_id, timestamp, event_id)
TTL toDateTime(timestamp) + INTERVAL 365 DAY;

-- 2. Calculated Continuous Flow Blocks (Polars-computed coding sessions)
CREATE TABLE IF NOT EXISTS cognistream.flow_blocks
(
    block_id            String,
    team_id             LowCardinality(String),
    team_name           LowCardinality(String),
    developer_id        LowCardinality(String),
    developer_name      String,
    block_date          Date,
    start_time          DateTime64(3, 'UTC'),
    end_time            DateTime64(3, 'UTC'),
    duration_mins       Float32,
    is_deep_flow        UInt8,        -- 1 if uninterrupted duration >= 90 mins
    is_peak_window      UInt8,        -- 1 if overlaps 09:00-12:00 or 14:00-17:00
    interrupted_by      LowCardinality(String),  -- 'none', 'slack_ci_cd', 'slack_dm', 'jira_escalation', 'pr_review'
    interruption_event_id String DEFAULT '',
    recovery_tax_mins   Float32,      -- Attention residue penalty (e.g., 18-25 mins)
    cognitive_load_score Float32,     -- 0-100 composite load score for the block
    primary_repo        String DEFAULT '',
    computed_at         DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(computed_at)
PARTITION BY toYYYYMM(start_time)
ORDER BY (team_id, developer_id, start_time, block_id);

-- 3. Context-Switching Interruption Attribution Table
CREATE TABLE IF NOT EXISTS cognistream.interruption_events
(
    interruption_id     String,
    timestamp           DateTime64(3, 'UTC'),
    event_date          Date,
    hour_of_day         UInt8,
    team_id             LowCardinality(String),
    developer_id        LowCardinality(String),
    trigger_source      LowCardinality(String),  -- 'slack_ci_cd', 'slack_dm', 'slack_channel', 'jira_escalation', 'github_pr_ping'
    is_automated        UInt8,
    in_peak_flow        UInt8,
    prior_streak_mins   Float32,
    lost_flow_mins      Float32,      -- Potential remaining flow + attention residue tax
    recovery_tax_mins   Float32,
    channel_or_repo     String,
    summary             String,
    computed_at         DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(computed_at)
PARTITION BY toYYYYMM(timestamp)
ORDER BY (team_id, trigger_source, timestamp, interruption_id);

-- 4. Materialized View: Pre-aggregated Daily Team Cognitive Metrics
CREATE TABLE IF NOT EXISTS cognistream.daily_team_metrics_agg
(
    metric_date             Date,
    team_id                 LowCardinality(String),
    total_ide_mins          SimpleAggregateFunction(sum, Float64),
    deep_flow_mins          SimpleAggregateFunction(sum, Float64),
    recovery_tax_mins       SimpleAggregateFunction(sum, Float64),
    deep_flow_blocks        SimpleAggregateFunction(sum, UInt64),
    total_blocks            SimpleAggregateFunction(sum, UInt64)
)
ENGINE = AggregatingMergeTree()
PARTITION BY toYYYYMM(metric_date)
ORDER BY (team_id, metric_date);

CREATE MATERIALIZED VIEW IF NOT EXISTS cognistream.mv_daily_team_metrics
TO cognistream.daily_team_metrics_agg
AS SELECT
    block_date AS metric_date,
    team_id,
    sum(toFloat64(duration_mins)) AS total_ide_mins,
    sumIf(toFloat64(duration_mins), is_deep_flow = 1) AS deep_flow_mins,
    sum(toFloat64(recovery_tax_mins)) AS recovery_tax_mins,
    countIf(is_deep_flow = 1) AS deep_flow_blocks,
    count() AS total_blocks
FROM cognistream.flow_blocks
GROUP BY metric_date, team_id;
