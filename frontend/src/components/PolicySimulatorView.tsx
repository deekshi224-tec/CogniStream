import { useEffect, useState } from "react";
import {
  Badge,
  BarChart,
  Button,
  Callout,
  Card,
  Flex,
  Grid,
  Metric,
  Select,
  SelectItem,
  Text,
  Title,
} from "@tremor/react";
import { ShieldCheck, Sliders, Sparkles } from "lucide-react";
import { api } from "../api/client";
import type { PolicySimulationPayload, PolicySimulationResponse, TeamOption } from "../types/analytics";

interface PolicySimulatorViewProps {
  teams: TeamOption[];
}

export function PolicySimulatorView({ teams }: PolicySimulatorViewProps) {
  const [payload, setPayload] = useState<PolicySimulationPayload>({
    team_id: "team-alpha",
    batch_ci_cd_alerts: true,
    protect_morning_focus: true,
    protect_afternoon_focus: false,
    mute_human_dms_in_flow: false,
    defer_jira_escalations: false,
  });
  const [result, setResult] = useState<PolicySimulationResponse | null>(null);
  const [loading, setLoading] = useState(false);

  const runSimulation = async (cfg: PolicySimulationPayload) => {
    setLoading(true);
    try {
      const data = await api.simulatePolicy(cfg);
      setResult(data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void runSimulation(payload);
  }, []);

  const toggle = (key: keyof Omit<PolicySimulationPayload, "team_id">) => {
    const next = { ...payload, [key]: !payload[key] };
    setPayload(next);
    void runSimulation(next);
  };

  const chartData = result
    ? [
        {
          metric: "Deep Flow %",
          Baseline: result.baseline.deep_flow_pct,
          Projected: result.projected.deep_flow_pct,
        },
        {
          metric: "Peak Flow Loss %",
          Baseline: result.baseline.peak_flow_loss_pct,
          Projected: result.projected.peak_flow_loss_pct,
        },
        {
          metric: "Cognitive Load",
          Baseline: result.baseline.avg_cognitive_load,
          Projected: result.projected.avg_cognitive_load,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <Callout
        title="Notification Policy 'What-If' Simulator (Powered by Polars Event Replay)"
        icon={Sparkles}
        color="indigo"
      >
        Toggle engineering notification policies below. CogniStream replays historical raw API events through the
        Polars Flow-State Engine to quantify exact deep flow recovered before deploying Slack/CI-CD rule changes.
      </Callout>

      <Grid numItemsLg={3} className="gap-6">
        <Card>
          <Flex justifyContent="between" alignItems="center">
            <Title className="flex items-center gap-2">
              <Sliders className="h-4 w-4 text-indigo-600" /> Policy Controls
            </Title>
            <Badge color="indigo" size="xs">Live Replay</Badge>
          </Flex>

          <div className="mt-4 space-y-4">
            <div>
              <Text className="mb-1 text-xs font-medium text-slate-600">Target Engineering Scope</Text>
              <Select
                value={payload.team_id}
                onValueChange={(val) => {
                  const next = { ...payload, team_id: val };
                  setPayload(next);
                  void runSimulation(next);
                }}
              >
                {teams.map((t) => (
                  <SelectItem key={t.id} value={t.id}>
                    {t.name}
                  </SelectItem>
                ))}
              </Select>
            </div>

            {[
              {
                key: "batch_ci_cd_alerts" as const,
                title: "Batch Automated CI/CD Slack Alerts",
                desc: "Route non-P0 build/test bots to 12:30 & 17:30 async digests.",
              },
              {
                key: "protect_morning_focus" as const,
                title: "Protect Morning Focus Window (09:00–12:00)",
                desc: "Enable focus shield during peak morning cognitive hours.",
              },
              {
                key: "protect_afternoon_focus" as const,
                title: "Protect Afternoon Focus Window (14:00–17:00)",
                desc: "Extend async focus shield across afternoon coding blocks.",
              },
              {
                key: "mute_human_dms_in_flow" as const,
                title: "Auto-DND Slack DMs During Active IDE Flow",
                desc: "Hold non-urgent DMs & @channel mentions until coding break.",
              },
              {
                key: "defer_jira_escalations" as const,
                title: "Defer Non-Critical Jira & PR Pings",
                desc: "Queue routine ticket triage & PR requests outside focus blocks.",
              },
            ].map((item) => (
              <label
                key={item.key}
                className="flex cursor-pointer items-start gap-3 rounded-lg border border-slate-200 p-3 hover:bg-slate-50"
              >
                <input
                  type="checkbox"
                  checked={payload[item.key]}
                  onChange={() => toggle(item.key)}
                  className="mt-1 h-4 w-4 rounded border-slate-300 text-indigo-600 focus:ring-indigo-500"
                />
                <div>
                  <div className="text-sm font-semibold text-slate-800">{item.title}</div>
                  <div className="text-xs text-slate-500">{item.desc}</div>
                </div>
              </label>
            ))}

            <Button
              loading={loading}
              onClick={() => void runSimulation(payload)}
              className="w-full"
              icon={ShieldCheck}
            >
              Recalculate Policy Impact
            </Button>
          </div>
        </Card>

        <div className="space-y-6 lg:col-span-2">
          {result && (
            <>
              <Grid numItemsSm={3} className="gap-4">
                <Card decoration="top" decorationColor="emerald">
                  <Text>Deep Flow Gained</Text>
                  <Metric className="mt-1 text-emerald-600">
                    +{result.delta.deep_flow_hours_gained} hrs
                  </Metric>
                  <Text className="mt-1 text-xs text-slate-500">
                    +{result.delta.deep_flow_pct_gained}% Deep Flow Ratio ({result.delta.deep_flow_blocks_gained} new 90m+ blocks)
                  </Text>
                </Card>

                <Card decoration="top" decorationColor="indigo">
                  <Text>Context Tax Eliminated</Text>
                  <Metric className="mt-1 text-indigo-600">
                    -{result.delta.tax_hours_saved} hrs
                  </Metric>
                  <Text className="mt-1 text-xs text-slate-500">
                    {result.delta.interruptions_prevented} mid-flow interruptions prevented
                  </Text>
                </Card>

                <Card decoration="top" decorationColor="amber">
                  <Text>Peak Flow Loss Reduced</Text>
                  <Metric className="mt-1 text-slate-900">
                    -{result.delta.peak_flow_loss_reduced_pct}%
                  </Metric>
                  <Text className="mt-1 text-xs text-slate-500">
                    Cognitive Load drops by {result.delta.cognitive_load_reduction} pts
                  </Text>
                </Card>
              </Grid>

              <Card>
                <Title>Baseline vs. Simulated Policy Impact</Title>
                <Text>Before and after applying notification batching &amp; focus shields</Text>
                <BarChart
                  className="mt-4 h-72"
                  data={chartData}
                  index="metric"
                  categories={["Baseline", "Projected"]}
                  colors={["rose", "emerald"]}
                  yAxisWidth={48}
                  showAnimation
                />
              </Card>
            </>
          )}
        </div>
      </Grid>
    </div>
  );
}
