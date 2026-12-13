import { Badge, BarChart, Card, Flex, Grid, Text, Title, Tracker } from "@tremor/react";
import type { FlowBlocksResponse } from "../types/analytics";

interface FlowTimelineViewProps {
  flowBlocks: FlowBlocksResponse;
}

export function FlowTimelineView({ flowBlocks }: FlowTimelineViewProps) {
  return (
    <div className="space-y-6">
      <Grid numItemsLg={3} className="gap-6">
        <Card>
          <Title>Coding Block Duration Distribution</Title>
          <Text>Only 90+ minute uninterrupted streaks qualify as Deep Flow</Text>
          <BarChart
            className="mt-4 h-64"
            data={flowBlocks.duration_distribution}
            index="bucket"
            categories={["Blocks"]}
            colors={["indigo"]}
            yAxisWidth={42}
            showAnimation
          />
        </Card>

        <Card className="lg:col-span-2">
          <Flex justifyContent="between" alignItems="center">
            <div>
              <Title>Developer Flow-State Session Tracker ({flowBlocks.latest_date})</Title>
              <Text>
                Green = Uninterrupted 90m+ Deep Flow · Amber = Human/Jira Interruption · Rose = CI/CD Slack Alert Break
              </Text>
            </div>
            <div className="flex gap-2">
              <Badge color="emerald" size="xs">90m+ Flow</Badge>
              <Badge color="rose" size="xs">CI/CD Break</Badge>
              <Badge color="amber" size="xs">DM / Jira</Badge>
            </div>
          </Flex>

          <div className="mt-5 space-y-4">
            {flowBlocks.developer_timelines.map((dev) => {
              const deepCount = dev.segments.filter((s) => s.is_deep_flow).length;
              return (
                <div key={dev.developer_id} className="rounded-lg border border-slate-200 p-3">
                  <Flex justifyContent="between" className="mb-2">
                    <div>
                      <span className="text-sm font-semibold text-slate-800">{dev.developer_name}</span>
                      <span className="ml-2 text-xs text-slate-500">{dev.team_name}</span>
                    </div>
                    <Badge color={deepCount > 0 ? "emerald" : "rose"} size="xs">
                      {deepCount} Deep Flow {deepCount === 1 ? "Block" : "Blocks"}
                    </Badge>
                  </Flex>
                  <Tracker data={dev.tracker} className="h-3" />
                  <div className="mt-2 flex flex-wrap gap-2">
                    {dev.segments.map((seg) => (
                      <span
                        key={seg.block_id}
                        className={`inline-flex items-center rounded px-2 py-0.5 text-[11px] font-medium ${
                          seg.is_deep_flow
                            ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
                            : seg.interrupted_by === "slack_ci_cd"
                            ? "bg-rose-50 text-rose-700 ring-1 ring-rose-200"
                            : "bg-amber-50 text-amber-700 ring-1 ring-amber-200"
                        }`}
                      >
                        {seg.start}–{seg.end} ({Math.round(seg.duration_mins)}m)
                        {seg.recovery_tax_mins > 0 ? ` · tax ${Math.round(seg.recovery_tax_mins)}m` : ""}
                      </span>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        </Card>
      </Grid>
    </div>
  );
}
