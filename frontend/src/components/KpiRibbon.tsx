import { BadgeDelta, Card, Flex, Grid, Metric, ProgressBar, Text } from "@tremor/react";
import { Activity, AlertTriangle, BrainCircuit, Clock, Zap } from "lucide-react";
import type { OverviewResponse } from "../types/analytics";

interface KpiRibbonProps {
  overview: OverviewResponse;
}

export function KpiRibbon({ overview }: KpiRibbonProps) {
  const { kpis } = overview;

  return (
    <Grid numItemsSm={2} numItemsLg={4} className="gap-4">
      <Card decoration="top" decorationColor="rose">
        <Flex alignItems="start" justifyContent="between">
          <div>
            <Text className="font-medium text-slate-500">Peak Flow Loss (Context Tax)</Text>
            <Metric className="mt-1 text-slate-900">{kpis.peak_flow_loss_pct}%</Metric>
          </div>
          <div className="rounded-lg bg-rose-50 p-2 text-rose-600">
            <AlertTriangle className="h-5 w-5" />
          </div>
        </Flex>
        <Flex className="mt-3" justifyContent="between">
          <Text className="text-xs text-slate-500">
            CI/CD Slack Alerts share: <span className="font-semibold text-rose-600">{kpis.ci_cd_peak_loss_pct}%</span>
          </Text>
          <BadgeDelta deltaType={kpis.peak_flow_loss_pct > 30 ? "decrease" : "unchanged"} size="xs">
            {kpis.context_switching_tax_hours}h lost
          </BadgeDelta>
        </Flex>
        <ProgressBar value={Math.min(100, kpis.peak_flow_loss_pct)} color="rose" className="mt-2" />
      </Card>

      <Card decoration="top" decorationColor="emerald">
        <Flex alignItems="start" justifyContent="between">
          <div>
            <Text className="font-medium text-slate-500">Deep Flow Ratio (90m+ Blocks)</Text>
            <Metric className="mt-1 text-slate-900">{kpis.deep_flow_pct}%</Metric>
          </div>
          <div className="rounded-lg bg-emerald-50 p-2 text-emerald-600">
            <Zap className="h-5 w-5" />
          </div>
        </Flex>
        <Flex className="mt-3" justifyContent="between">
          <Text className="text-xs text-slate-500">
            {kpis.deep_flow_hours}h deep flow / {kpis.total_ide_hours}h IDE
          </Text>
          <BadgeDelta deltaType={kpis.deep_flow_pct >= 55 ? "increase" : "moderateDecrease"} size="xs">
            {kpis.deep_flow_blocks_count} blocks
          </BadgeDelta>
        </Flex>
        <ProgressBar value={Math.min(100, kpis.deep_flow_pct)} color="emerald" className="mt-2" />
      </Card>

      <Card decoration="top" decorationColor="amber">
        <Flex alignItems="start" justifyContent="between">
          <div>
            <Text className="font-medium text-slate-500">Cognitive Load Index</Text>
            <Metric className="mt-1 text-slate-900">{kpis.avg_cognitive_load} / 100</Metric>
          </div>
          <div className="rounded-lg bg-amber-50 p-2 text-amber-600">
            <BrainCircuit className="h-5 w-5" />
          </div>
        </Flex>
        <Flex className="mt-3" justifyContent="between">
          <Text className="text-xs text-slate-500">
            {kpis.interruptions_count} mid-flow interruptions
          </Text>
          <BadgeDelta deltaType={kpis.avg_cognitive_load > 65 ? "decrease" : "moderateIncrease"} size="xs">
            {kpis.avg_cognitive_load >= 66 ? "High Strain" : kpis.avg_cognitive_load >= 52 ? "Moderate" : "Healthy"}
          </BadgeDelta>
        </Flex>
        <ProgressBar
          value={Math.min(100, kpis.avg_cognitive_load)}
          color={kpis.avg_cognitive_load >= 66 ? "rose" : "amber"}
          className="mt-2"
        />
      </Card>

      <Card decoration="top" decorationColor="indigo">
        <Flex alignItems="start" justifyContent="between">
          <div>
            <Text className="font-medium text-slate-500">Output Activity (Vanity Baseline)</Text>
            <Metric className="mt-1 text-slate-900">{kpis.total_commits} commits</Metric>
          </div>
          <div className="rounded-lg bg-indigo-50 p-2 text-indigo-600">
            <Activity className="h-5 w-5" />
          </div>
        </Flex>
        <Flex className="mt-3" justifyContent="between">
          <Text className="text-xs text-slate-500">
            {kpis.tickets_closed} Jira tickets closed
          </Text>
          <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
            <Clock className="h-3 w-3" /> {overview.query_ms}ms OLAP
          </span>
        </Flex>
        <Text className="mt-2 text-[11px] text-slate-400">
          High commit volume can mask severe context-switching friction.
        </Text>
      </Card>
    </Grid>
  );
}
