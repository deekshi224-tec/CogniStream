-- ============================================================================
-- CogniStream ClickHouse OLAP Analytical Queries
-- ============================================================================

-- Query 1: Context-Switching Tax & Peak Cognitive Flow Loss by Team
SELECT
    team_id,
    team_name,
    round(sum(duration_mins) / 60.0, 2) AS total_ide_hours,
    round(sumIf(duration_mins, is_deep_flow = 1) / 60.0, 2) AS uninterrupted_flow_hours,
    round(sum(recovery_tax_mins) / 60.0, 2) AS context_switching_tax_hours,
    countIf(is_deep_flow = 1) AS deep_flow_blocks_90m_plus,
    round(
        100.0 * sumIf(recovery_tax_mins, is_peak_window = 1) /
        nullIf(sumIf(duration_mins + recovery_tax_mins, is_peak_window = 1), 0),
        1
    ) AS peak_flow_loss_pct,
    round(avg(cognitive_load_score), 1) AS avg_cognitive_load
FROM cognistream.flow_blocks
WHERE block_date >= today() - 14
GROUP BY team_id, team_name
ORDER BY peak_flow_loss_pct DESC;

-- Query 2: Interruption Trigger Attribution (Proving CI/CD Slack Alert Impact)
SELECT
    team_id,
    trigger_source,
    count() AS interruption_count,
    round(sum(lost_flow_mins) / 60.0, 2) AS lost_flow_hours,
    round(sum(recovery_tax_mins) / 60.0, 2) AS recovery_tax_hours,
    round(100.0 * countIf(in_peak_flow = 1) / count(), 1) AS pct_during_peak_flow
FROM cognistream.interruption_events
WHERE event_date >= today() - 14
GROUP BY team_id, trigger_source
ORDER BY team_id, lost_flow_hours DESC;

-- Query 3: Hourly Cognitive Friction Heatmap (When do developers lose flow?)
SELECT
    hour_of_day,
    trigger_source,
    count() AS interruptions,
    round(sum(recovery_tax_mins), 1) AS total_tax_mins
FROM cognistream.interruption_events
WHERE event_date >= today() - 14
GROUP BY hour_of_day, trigger_source
ORDER BY hour_of_day ASC, total_tax_mins DESC;

-- Query 4: Flawed Output Metrics vs. True Flow State (Commits/LOC vs Flow Ratio)
SELECT
    e.team_id,
    e.team_name,
    countIf(e.event_type = 'commit') AS total_commits,
    sumIf(e.lines_changed, e.event_type = 'commit') AS total_loc_changed,
    countIf(e.source = 'jira' AND e.event_type = 'ticket_closed') AS tickets_closed,
    round(100.0 * sumIf(f.duration_mins, f.is_deep_flow = 1) / nullIf(sum(f.duration_mins), 0), 1) AS deep_flow_pct
FROM cognistream.raw_events e
LEFT JOIN cognistream.flow_blocks f
    ON e.team_id = f.team_id AND e.developer_id = f.developer_id AND e.event_date = f.block_date
WHERE e.event_date >= today() - 14
GROUP BY e.team_id, e.team_name;
