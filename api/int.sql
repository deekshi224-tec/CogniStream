-- CogniStream ClickHouse Schema
-- Optimized for time-series analytics with MergeTree engine

-- ============================================
-- RAW EVENT TABLES (immutable, append-only)
-- ============================================

CREATE DATABASE IF NOT EXISTS cognistream;

-- GitHub Events
CREATE TABLE IF NOT EXISTS cognistream.github_events
(
    id String,
    type String,
    actor_id UInt64,
    actor_login String,
    repo_id UInt64,
    repo_name String,
    created_at DateTime64(3, 'UTC'),
    payload String,  -- JSON
    extracted_at DateTime DEFAULT now()
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(created_at)
ORDER BY (actor_login, created_at, id)
TTL created_at + INTERVAL 2 YEAR
SETTINGS index_granularity = 8192;

-- Slack Messages
CREATE TABLE IF NOT EXISTS cognistream.slack_messages
(
    id String,
    channel_id String,
    channel_name String,
    user_id String,
    user_name String,
    is_bot Boolean,
    bot_type String,
    text String,
    ts Float64,
    thread_ts Nullable(Float64),
    is_thread_reply Boolean,
    event_type String,
    created_at DateTime64(3, 'UTC'),
    raw String,  -- JSON
    extracted_at DateTime DEFAULT now()
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(created_at)
ORDER BY (channel_name, created_at, id)
TTL created_at + INTERVAL 2 YEAR
SETTINGS index_granularity = 8192;

-- IDE Events
CREATE TABLE IF NOT EXISTS cognistream.ide_events
(
    id String,
    user_id String,
    user_name String,
    editor String,
    os String,
    team String,
    project String,
    project_path String,
    activity_type String,
    language String,
    file_path Nullable(String),
    start_time DateTime64(3, 'UTC'),
    end_time DateTime64(3, 'UTC'),
    duration_seconds UInt32,
    lines_changed UInt32,
    characters_typed UInt32,
    cursor_moves UInt32,
    metadata String,  -- JSON
    extracted_at DateTime DEFAULT now()
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(start_time)
ORDER BY (user_id, start_time, id)
TTL start_time + INTERVAL 2 YEAR
SETTINGS index_granularity = 8192;

-- IDE Sessions (aggregated)
CREATE TABLE IF NOT EXISTS cognistream.ide_sessions
(
    session_id String,
    user_id String,
    user_name String,
    team String,
    project String,
    editor String,
    start_time DateTime64(3, 'UTC'),
    end_time DateTime64(3, 'UTC'),
    total_duration_seconds UInt32,
    activity_breakdown String,  -- JSON
    files_touched String,  -- JSON array
    languages String,  -- JSON array
    total_lines_changed UInt32,
    total_characters_typed UInt32,
    is_flow_session Boolean,
    flow_percentage Float32,
    extracted_at DateTime DEFAULT now()
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(start_time)
ORDER BY (user_id, start_time, session_id)
TTL start_time + INTERVAL 2 YEAR
SETTINGS index_granularity = 8192;

-- ============================================
-- ANALYTICAL TABLES (materialized, refreshed daily)
-- ============================================

-- Developer Daily Activity
CREATE TABLE IF NOT EXISTS cognistream.dev_daily_activity
(
    date Date,
    user_id String,
    user_name String,
    team String,
    
    -- IDE metrics
    coding_minutes Float32,
    flow_minutes Float32,
    num_sessions UInt16,
    num_flow_sessions UInt16,
    lines_changed UInt32,
    characters_typed UInt32,
    files_touched UInt16,
    projects_worked_on UInt8,
    
    -- GitHub metrics
    commits UInt16,
    prs_opened UInt8,
    prs_merged UInt8,
    prs_reviewed UInt8,
    reviews_submitted UInt8,
    
    -- Slack metrics
    messages_sent UInt16,
    bot_notifications_received UInt16,
    ci_cd_alerts UInt8,
    deploy_notifications UInt8,
    alert_notifications UInt8,
    jira_updates UInt8,
    
    -- Derived metrics
    context_switches UInt16,
    flow_percentage Float32,
    interruption_rate Float32,
    
    updated_at DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(updated_at)
PARTITION BY toYYYYMM(date)
ORDER BY (team, user_id, date)
TTL date + INTERVAL 3 YEAR
SETTINGS index_granularity = 8192;

-- Team Daily Metrics
CREATE TABLE IF NOT EXISTS cognistream.team_daily_metrics
(
    date Date,
    team String,
    
    active_developers UInt16,
    total_coding_hours Float32,
    total_flow_hours Float32,
    avg_flow_percentage Float32,
    
    total_commits UInt16,
    total_prs UInt16,
    total_reviews UInt16,
    
    total_messages UInt16,
    total_bot_interruptions UInt16,
    ci_cd_interruptions UInt8,
    deploy_interruptions UInt8,
    
    avg_context_switches Float32,
    max_context_switches UInt16,
    
    updated_at DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(updated_at)
PARTITION BY toYYYYMM(date)
ORDER BY (team, date)
TTL date + INTERVAL 3 YEAR
SETTINGS index_granularity = 8192;

-- Flow Blocks with Interruptions
CREATE TABLE IF NOT EXISTS cognistream.flow_blocks_detailed
(
    id String,
    user_id String,
    user_name String,
    team String,
    date Date,
    
    block_start DateTime64(3, 'UTC'),
    block_end DateTime64(3, 'UTC'),
    duration_minutes Float32,
    
    project String,
    primary_language String,
    lines_changed UInt32,
    files_touched UInt16,
    
    is_flow_session Boolean,
    coding_ratio Float32,
    
    -- Interruption details
    interruption_count UInt8,
    ci_cd_interruptions UInt8,
    deploy_interruptions UInt8,
    alert_interruptions UInt8,
    jira_interruptions UInt8,
    human_interruptions UInt8,
    
    first_interruption_time Nullable(DateTime64(3, 'UTC')),
    last_interruption_time Nullable(DateTime64(3, 'UTC')),
    time_to_first_interruption_minutes Nullable(Float32),
    
    flow_recovered Boolean,
    recovery_time_minutes Nullable(Float32),
    
    updated_at DateTime DEFAULT now()
)
ENGINE = ReplacingMergeTree(updated_at)
PARTITION BY toYYYYMM(date)
ORDER BY (user_id, block_start, id)
TTL date + INTERVAL 2 YEAR
SETTINGS index_granularity = 8192;

-- Interruption Events for Root Cause Analysis
CREATE TABLE IF NOT EXISTS cognistream.interruption_events
(
    id String,
    user_id String,
    user_name String,
    team String,
    timestamp DateTime64(3, 'UTC'),
    date Date,
    hour UInt8,
    
    source String,  -- slack, github, meeting, etc.
    type String,    -- ci_alert, deploy, mention, dm, pr_review, etc.
    channel String,
    
    -- Context
    in_flow_block Boolean,
    flow_block_id Nullable(String),
    time_into_flow_minutes Nullable(Float32),
    
    -- Impact
    flow_recovered Boolean,
    recovery_time_minutes Nullable(Float32),
    context_switch Boolean,
    
    updated_at DateTime DEFAULT now()
)
ENGINE = MergeTree()
PARTITION BY toYYYYMM(date)
ORDER BY (user_id, timestamp, id)
TTL date + INTERVAL 2 YEAR
SETTINGS index_granularity = 8192;

-- Context Switching Tax by Source
CREATE TABLE IF NOT EXISTS cognistream.context_switching_tax
(
    date Date,
    user_id String,
    user_name String,
    team String,
    
    source String,
    type String,
    
    interruption_count UInt16,
    tax_minutes Float32,
    avg_recovery_minutes Float32,
    
    updated_at DateTime DEFAULT now(),
    
    PRIMARY KEY (date, user_id, source, type)
)
ENGINE = ReplacingMergeTree(updated_at)
PARTITION BY toYYYYMM(date)
ORDER BY (date, user_id, source, type)
TTL date + INTERVAL 3 YEAR
SETTINGS index_granularity = 8192;

-- ============================================
-- MATERIALIZED VIEWS FOR REAL-TIME AGGREGATIONS
-- ============================================

-- Hourly interruption counts by type (for real-time dashboards)
CREATE MATERIALIZED VIEW IF NOT EXISTS cognistream.interruptions_hourly_mv
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMMDD(date)
ORDER BY (date, hour, source, type)
AS SELECT
    toDate(timestamp) as date,
    toHour(timestamp) as hour,
    source,
    type,
    count() as interruption_count,
    sum(if(context_switch, 1, 0)) as context_switch_count,
    avg(recovery_time_minutes) as avg_recovery_minutes
FROM cognistream.interruption_events
GROUP BY date, hour, source, type;

-- Daily team flow metrics (for dashboards)
CREATE MATERIALIZED VIEW IF NOT EXISTS cognistream.team_flow_daily_mv
ENGINE = SummingMergeTree()
PARTITION BY toYYYYMM(date)
ORDER BY (team, date)
AS SELECT
    date,
    team,
    sum(flow_minutes) as total_flow_minutes,
    sum(coding_minutes) as total_coding_minutes,
    sum(context_switches) as total_context_switches,
    avg(flow_percentage) as avg_flow_percentage,
    count(DISTINCT user_id) as active_developers
FROM cognistream.dev_daily_activity
GROUP BY date, team;

-- ============================================
-- INDEXES FOR COMMON QUERY PATTERNS
-- ============================================

-- Secondary indexes for common filters
ALTER TABLE cognistream.github_events ADD INDEX idx_type type TYPE set(100) GRANULARITY 1;
ALTER TABLE cognistream.github_events ADD INDEX idx_repo repo_name TYPE set(100) GRANULARITY 1;

ALTER TABLE cognistream.slack_messages ADD INDEX idx_bot_type bot_type TYPE set(100) GRANULARITY 1;
ALTER TABLE cognistream.slack_messages ADD INDEX idx_channel channel_name TYPE set(100) GRANULARITY 1;

ALTER TABLE cognistream.ide_events ADD INDEX idx_activity activity_type TYPE set(100) GRANULARITY 1;
ALTER TABLE cognistream.ide_events ADD INDEX idx_project project TYPE set(100) GRANULARITY 1;

-- ============================================
-- TTL FOR DATA RETENTION
-- ============================================

-- Raw events: 2 years
-- Analytical tables: 3 years
-- MV tables: 1 year (auto-refreshed)
