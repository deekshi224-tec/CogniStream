import {
  Badge,
  Card,
  ProgressBar,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
  Text,
  Title,
} from "@tremor/react";
import type { DeveloperMetrics } from "../types/analytics";

interface DeveloperTableProps {
  developers: DeveloperMetrics[];
}

export function DeveloperTable({ developers }: DeveloperTableProps) {
  return (
    <Card>
      <Title>Developer Cognitive Load &amp; Burnout Risk Index</Title>
      <Text>
        Identifies engineers experiencing excessive context-switching strain behind healthy commit counts
      </Text>

      <Table className="mt-4">
        <TableHead>
          <TableRow>
            <TableHeaderCell>Developer</TableHeaderCell>
            <TableHeaderCell>Team</TableHeaderCell>
            <TableHeaderCell>IDE Hours</TableHeaderCell>
            <TableHeaderCell>Deep Flow %</TableHeaderCell>
            <TableHeaderCell>90m+ Blocks</TableHeaderCell>
            <TableHeaderCell>Context Tax</TableHeaderCell>
            <TableHeaderCell>Cognitive Load</TableHeaderCell>
            <TableHeaderCell>Burnout Risk</TableHeaderCell>
            <TableHeaderCell>Primary Friction Trigger</TableHeaderCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {developers.map((dev) => {
            const riskColor =
              dev.burnout_risk === "Critical"
                ? "rose"
                : dev.burnout_risk === "Elevated"
                ? "amber"
                : "emerald";
            return (
              <TableRow key={dev.developer_id}>
                <TableCell>
                  <div className="font-semibold text-slate-900">{dev.name}</div>
                  <div className="text-xs text-slate-500">
                    {dev.role} · <span className="font-mono">{dev.primary_repo}</span>
                  </div>
                </TableCell>
                <TableCell className="text-xs text-slate-600">{dev.team_name}</TableCell>
                <TableCell>{dev.ide_hours}h</TableCell>
                <TableCell>
                  <span className="font-semibold">{dev.deep_flow_pct}%</span>
                  <ProgressBar
                    value={Math.min(100, dev.deep_flow_pct)}
                    color={dev.deep_flow_pct >= 55 ? "emerald" : dev.deep_flow_pct >= 30 ? "amber" : "rose"}
                    className="mt-1 w-20"
                  />
                </TableCell>
                <TableCell>{dev.deep_flow_blocks}</TableCell>
                <TableCell className="font-medium text-rose-600">{dev.context_tax_hours}h</TableCell>
                <TableCell className="font-semibold">{dev.avg_cognitive_load}</TableCell>
                <TableCell>
                  <Badge color={riskColor} size="xs">
                    {dev.burnout_risk}
                  </Badge>
                </TableCell>
                <TableCell>
                  <Badge color="slate" size="xs">
                    {dev.top_interruption_trigger}
                  </Badge>
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </Card>
  );
}
