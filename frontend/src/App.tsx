import { useCallback, useEffect, useState } from "react";
import {
  Badge,
  Flex,
  Select,
  SelectItem,
  Tab,
  TabGroup,
  TabList,
  TabPanel,
  TabPanels,
  Text,
  Title,
} from "@tremor/react";
import { Activity, BrainCircuit, Database, GitCompare, ShieldCheck, Users, Zap } from "lucide-react";
import { api } from "./api/client";
import { ContextSwitchingView } from "./components/ContextSwitchingView";
import { DeveloperTable } from "./components/DeveloperTable";
import { FlowTimelineView } from "./components/FlowTimelineView";
import { KpiRibbon } from "./components/KpiRibbon";
import { OutputVsFlowView } from "./components/OutputVsFlowView";
import { PipelineAuditView } from "./components/PipelineAuditView";
import { PolicySimulatorView } from "./components/PolicySimulatorView";
import type {
  ContextSwitchingResponse,
  DeveloperMetrics,
  FlowBlocksResponse,
  OverviewResponse,
  PipelineAuditResponse,
  TeamComparisonRow,
} from "./types/analytics";

export default function App() {
  const [teamId, setTeamId] = useState<string>("team-alpha");
  const [days, setDays] = useState<number>(14);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [teams, setTeams] = useState<TeamComparisonRow[]>([]);
  const [contextData, setContextData] = useState<ContextSwitchingResponse | null>(null);
  const [flowBlocks, setFlowBlocks] = useState<FlowBlocksResponse | null>(null);
  const [developers, setDevelopers] = useState<DeveloperMetrics[]>([]);
  const [audit, setAudit] = useState<PipelineAuditResponse | null>(null);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, tm, ctx, fb, devs, aud] = await Promise.all([
        api.getOverview(teamId, days),
        api.getTeams(days),
        api.getContextSwitching(teamId, days),
        api.getFlowBlocks(teamId, Math.min(days, 7)),
        api.getDevelopers(teamId, days),
        api.getPipelineAudit(),
      ]);
      setOverview(ov);
      setTeams(tm.teams);
      setContextData(ctx);
      setFlowBlocks(fb);
      setDevelopers(devs.developers);
      setAudit(aud);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load CogniStream telemetry");
    } finally {
      setLoading(false);
    }
  }, [teamId, days]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6 lg:px-8">
          <Flex flexDirection="col" className="gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-sm">
                <BrainCircuit className="h-6 w-6" />
              </div>
              <div>
                <div className="flex items-center gap-2">
                  <Title className="text-xl font-bold text-slate-900">CogniStream</Title>
                  <Badge color="indigo" size="xs">Flow-State OLAP</Badge>
                </div>
                <Text className="text-xs text-slate-500">
                  Developer Cognitive Load, 90m+ Flow Blocks &amp; Context-Switching Tax Analytics
                </Text>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-3">
              <div className="w-56">
                <Select value={teamId} onValueChange={setTeamId} aria-label="Team Filter">
                  {(overview?.teams ?? [
                    { id: "all", name: "All Engineering Teams" },
                    { id: "team-alpha", name: "Team A · Core Platform" },
                    { id: "team-beta", name: "Team B · AI & Data Infra" },
                    { id: "team-gamma", name: "Team C · Product Experience" },
                  ]).map((t) => (
                    <SelectItem key={t.id} value={t.id}>
                      {t.name}
                    </SelectItem>
                  ))}
                </Select>
              </div>

              <div className="w-36">
                <Select value={String(days)} onValueChange={(v) => setDays(Number(v))} aria-label="Window Filter">
                  <SelectItem value="7">Last 7 days</SelectItem>
                  <SelectItem value="14">Last 14 days</SelectItem>
                </Select>
              </div>
            </div>
          </Flex>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
        {error && (
          <div className="mb-6 rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
            <strong>Backend Connection Error:</strong> {error}
          </div>
        )}

        {loading && !overview ? (
          <div className="flex h-64 items-center justify-center text-sm text-slate-500">
            Loading Polars / ClickHouse cognitive telemetry...
          </div>
        ) : (
          overview && (
            <div className="space-y-6">
              <KpiRibbon overview={overview} />

              <TabGroup>
                <TabList variant="solid" className="bg-white border border-slate-200 p-1">
                  <Tab icon={Activity}>Context-Switching Tax</Tab>
                  <Tab icon={Zap}>90m+ Flow Blocks</Tab>
                  <Tab icon={GitCompare}>Output vs. Flow Paradox</Tab>
                  <Tab icon={ShieldCheck}>Policy Simulator</Tab>
                  <Tab icon={Users}>Developers</Tab>
                  <Tab icon={Database}>Airflow &amp; ClickHouse Audit</Tab>
                </TabList>

                <TabPanels className="mt-6">
                  <TabPanel>
                    {contextData && (
                      <ContextSwitchingView overview={overview} contextData={contextData} />
                    )}
                  </TabPanel>

                  <TabPanel>
                    {flowBlocks && <FlowTimelineView flowBlocks={flowBlocks} />}
                  </TabPanel>

                  <TabPanel>
                    <OutputVsFlowView teams={teams} />
                  </TabPanel>

                  <TabPanel>
                    <PolicySimulatorView teams={overview.teams} />
                  </TabPanel>

                  <TabPanel>
                    <DeveloperTable developers={developers} />
                  </TabPanel>

                  <TabPanel>
                    {audit && (
                      <PipelineAuditView
                        audit={audit}
                        onRefreshed={(nextAudit) => {
                          setAudit(nextAudit);
                          void loadDashboard();
                        }}
                      />
                    )}
                  </TabPanel>
                </TabPanels>
              </TabGroup>
            </div>
          )
        )}
      </main>
    </div>
  );
}
