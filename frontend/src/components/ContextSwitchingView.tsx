import {
  AreaChart,
  Badge,
  BarChart,
  BarList,
  Card,
  DonutChart,
  Flex,
  Grid,
  Metric,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
  Text,
  Title,
} from "@tremor/react";
import type { ContextSwitchingResponse, OverviewResponse } from "../types/analytics";

interface ContextSwitchingViewProps {
  overview: OverviewResponse;
  contextData: ContextSwitchingResponse;
}

export function ContextSwitchingView({ overview, contextData }: ContextSwitchingViewProps) {
  const barListData = contextData.by_trigger.map((item) => ({
    name: `${item.name} (${item.count} events)`,
    value: item.lost_hours,
  }));

  const donutData = contextData.by_trigger.map((item) => ({
    name: item.name,
    lostHours: item.lost_hours,
  }));

  return (
    <div className="space-y-6">
      <Grid numItemsLg={3} className="gap-6">
        <Card className="lg:col-span-2">
          <Flex justifyContent="between" alignItems="start">
            <div>
              <Title>Deep Flow vs. Context-Switching Tax Over Time</Title>
              <Text>Daily hours in 90+ min uninterrupted flow vs. attention-residue recovery tax</Text>
            </div>
            <Badge color="indigo">Polars + ClickHouse OLAP</Badge>
          </Flex>
          <AreaChart
            className="mt-4 h-72"
            data={overview.daily_trend}
            index="date"
            categories={["Deep Flow (hrs)", "Context-Switching Tax (hrs)"]}
            colors={["emerald", "rose"]}
            valueFormatter={(v) => `${v} hrs`}
            yAxisWidth={56}
            showAnimation
          />
        </Card>

        <Card>
          <Title>Interruption Tax Attribution</Title>
          <Text>Hours of cognitive flow lost by interruption source</Text>
          <DonutChart
            className="mt-5 h-44"
            data={donutData}
            category="lostHours"
            index="name"
            colors={["rose", "amber", "indigo", "cyan", "slate"]}
            valueFormatter={(v) => `${v}h lost`}
            showAnimation
          />
          <BarList
            className="mt-5"
            data={barListData}
            color="rose"
            valueFormatter={(v: number) => `${v}h`}
          />
        </Card>
      </Grid>

      <Grid numItemsLg={3} className="gap-6">
        <Card className="lg:col-span-2">
          <Flex justifyContent="between" alignItems="center">
            <div>
              <Title>Hourly Cognitive Friction Profile (When Flow Breaks)</Title>
              <Text>Lost flow hours grouped by hour of workday &amp; trigger class</Text>
            </div>
            <div className="text-right">
              <Text className="text-xs text-slate-500">Avg Focus Streak Before Break</Text>
              <Metric className="text-xl text-rose-600">
                {contextData.avg_time_before_interruption_mins} mins
              </Metric>
            </div>
          </Flex>
          <BarChart
            className="mt-4 h-72"
            data={contextData.hourly_friction}
            index="hour"
            categories={[
              "CI/CD Slack Alerts (hrs)",
              "Slack DMs & Mentions (hrs)",
              "Jira & PR Escalations (hrs)",
            ]}
            colors={["rose", "amber", "indigo"]}
            stack
            valueFormatter={(v) => `${v} hrs`}
            yAxisWidth={52}
            showAnimation
          />
        </Card>

        <Card>
          <Title>Peak Window Diagnostic</Title>
          <Text className="mt-1">Why developers fail to reach 90-min deep flow</Text>
          <div className="mt-4 space-y-3">
            {contextData.by_trigger.map((t) => (
              <div key={t.trigger_source} className="rounded-lg border border-slate-200 bg-slate-50/70 p-3">
                <Flex justifyContent="between">
                  <Text className="font-semibold text-slate-800">{t.name}</Text>
                  <Badge color={t.trigger_source === "slack_ci_cd" ? "rose" : "amber"} size="xs">
                    {t.share_pct}% of loss
                  </Badge>
                </Flex>
                <Flex className="mt-2 text-xs text-slate-500" justifyContent="between">
                  <span>{t.count} interruptions</span>
                  <span>{t.peak_pct}% hit during peak hours</span>
                </Flex>
              </div>
            ))}
          </div>
        </Card>
      </Grid>

      <Card>
        <Title>Recent Flow-Breaking Interruption Events</Title>
        <Text>Exact telemetry events that shattered active VSCode IDE sessions</Text>
        <Table className="mt-4">
          <TableHead>
            <TableRow>
              <TableHeaderCell>Developer</TableHeaderCell>
              <TableHeaderCell>Team</TableHeaderCell>
              <TableHeaderCell>Trigger Source</TableHeaderCell>
              <TableHeaderCell>Channel / Repo</TableHeaderCell>
              <TableHeaderCell>Event Summary</TableHeaderCell>
              <TableHeaderCell>Prior Streak</TableHeaderCell>
              <TableHeaderCell>Flow Lost</TableHeaderCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {contextData.recent_interruptions.slice(0, 10).map((ev) => (
              <TableRow key={ev.interruption_id}>
                <TableCell className="font-medium text-slate-800">{ev.developer_name}</TableCell>
                <TableCell>{ev.team_name}</TableCell>
                <TableCell>
                  <Badge color={ev.trigger_source === "slack_ci_cd" ? "rose" : "amber"} size="xs">
                    {ev.trigger_label}
                  </Badge>
                </TableCell>
                <TableCell className="font-mono text-xs text-slate-600">{ev.channel_or_repo}</TableCell>
                <TableCell className="max-w-xs truncate text-xs text-slate-600">{ev.summary}</TableCell>
                <TableCell>{ev.prior_streak_mins}m</TableCell>
                <TableCell className="font-semibold text-rose-600">-{ev.lost_flow_mins}m</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
