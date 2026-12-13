import {
  Badge,
  BarChart,
  Callout,
  Card,
  Flex,
  Grid,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
  Text,
  Title,
} from "@tremor/react";
import { AlertCircle } from "lucide-react";
import type { TeamComparisonRow } from "../types/analytics";

interface OutputVsFlowViewProps {
  teams: TeamComparisonRow[];
}

export function OutputVsFlowView({ teams }: OutputVsFlowViewProps) {
  const teamAlpha = teams.find((t) => t.team_id === "team-alpha");

  const paradoxChartData = teams.map((t) => ({
    team: t.team_name.split(" · ")[0],
    "Deep Flow %": t.deep_flow_pct,
    "Peak Flow Loss %": t.peak_flow_loss_pct,
    "CI/CD Alert Loss %": t.ci_cd_peak_loss_pct,
  }));

  const vanityChartData = teams.map((t) => ({
    team: t.team_name.split(" · ")[0],
    "Git Commits": t.commits,
    "Jira Tickets Closed": t.tickets_closed,
  }));

  return (
    <div className="space-y-6">
      {teamAlpha && (
        <Callout
          title={`Key Finding: ${teamAlpha.team_name} Output Paradox Exposed`}
          icon={AlertCircle}
          color="rose"
        >
          On traditional engineering dashboards, Team A leads with <strong>{teamAlpha.commits} commits</strong> and{" "}
          <strong>{teamAlpha.tickets_closed} closed tickets</strong>. CogniStream reveals they lose{" "}
          <strong>{teamAlpha.peak_flow_loss_pct}%</strong> of their peak cognitive flow state (with{" "}
          <strong>{teamAlpha.ci_cd_peak_loss_pct}%</strong> directly triggered by poorly timed automated{" "}
          <strong>CI/CD Slack alerts</strong>), leaving only <strong>{teamAlpha.deep_flow_pct}%</strong> of IDE time
          in 90+ min Deep Flow.
        </Callout>
      )}

      <Grid numItemsLg={2} className="gap-6">
        <Card>
          <Title>Cognitive Health Reality (Flow vs. Friction)</Title>
          <Text>Comparing Deep Flow Ratio against Peak Cognitive Loss by team</Text>
          <BarChart
            className="mt-4 h-72"
            data={paradoxChartData}
            index="team"
            categories={["Deep Flow %", "Peak Flow Loss %", "CI/CD Alert Loss %"]}
            colors={["emerald", "amber", "rose"]}
            valueFormatter={(v) => `${v}%`}
            yAxisWidth={48}
            showAnimation
          />
        </Card>

        <Card>
          <Title>Traditional Vanity Metrics (Commits &amp; Tickets)</Title>
          <Text>Why measuring raw output misses severe developer burnout &amp; friction</Text>
          <BarChart
            className="mt-4 h-72"
            data={vanityChartData}
            index="team"
            categories={["Git Commits", "Jira Tickets Closed"]}
            colors={["indigo", "cyan"]}
            yAxisWidth={48}
            showAnimation
          />
        </Card>
      </Grid>

      <Card>
        <Title>Cross-Team Cognitive Load &amp; Output Matrix</Title>
        <Table className="mt-4">
          <TableHead>
            <TableRow>
              <TableHeaderCell>Team</TableHeaderCell>
              <TableHeaderCell>IDE Hours</TableHeaderCell>
              <TableHeaderCell>Deep Flow %</TableHeaderCell>
              <TableHeaderCell>Context Tax (hrs)</TableHeaderCell>
              <TableHeaderCell>Peak Flow Loss</TableHeaderCell>
              <TableHeaderCell>CI/CD Loss Share</TableHeaderCell>
              <TableHeaderCell>Cognitive Load</TableHeaderCell>
              <TableHeaderCell>Commits / Tickets</TableHeaderCell>
              <TableHeaderCell>Primary Blocker</TableHeaderCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {teams.map((t) => (
              <TableRow key={t.team_id}>
                <TableCell className="font-semibold text-slate-900">{t.team_name}</TableCell>
                <TableCell>{t.ide_hours}h</TableCell>
                <TableCell>
                  <Badge color={t.deep_flow_pct >= 55 ? "emerald" : t.deep_flow_pct >= 35 ? "amber" : "rose"}>
                    {t.deep_flow_pct}%
                  </Badge>
                </TableCell>
                <TableCell className="text-rose-600 font-medium">{t.context_tax_hours}h</TableCell>
                <TableCell className="font-semibold">{t.peak_flow_loss_pct}%</TableCell>
                <TableCell>{t.ci_cd_peak_loss_pct}%</TableCell>
                <TableCell>{t.avg_cognitive_load} / 100</TableCell>
                <TableCell className="text-xs text-slate-500">
                  {t.commits} commits · {t.tickets_closed} tickets
                </TableCell>
                <TableCell>
                  <Badge color="slate" size="xs">{t.top_blocker}</Badge>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Card>
    </div>
  );
}
