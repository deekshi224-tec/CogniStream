import { useState } from "react";
import {
  Badge,
  Button,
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
import { CheckCircle2, Database, GitBranch, Play } from "lucide-react";
import { api } from "../api/client";
import type { PipelineAuditResponse } from "../types/analytics";

interface PipelineAuditViewProps {
  audit: PipelineAuditResponse;
  onRefreshed: (nextAudit: PipelineAuditResponse) => void;
}

export function PipelineAuditView({ audit, onRefreshed }: PipelineAuditViewProps) {
  const [running, setRunning] = useState(false);

  const handleRun = async () => {
    setRunning(true);
    try {
      const res = await api.runPipeline(14);
      onRefreshed(res.audit);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <Card>
        <Flex justifyContent="between" alignItems="center">
          <div>
            <Title className="flex items-center gap-2">
              <GitBranch className="h-5 w-5 text-indigo-600" />
              Apache Airflow DAG: <span className="font-mono text-base">{audit.dag_id}</span>
            </Title>
            <Text>
              Schedule: <span className="font-semibold">{audit.schedule}</span> · Active OLAP Backend:{" "}
              <span className="font-mono font-semibold uppercase">{audit.backend_mode}</span>
            </Text>
          </div>
          <Button icon={Play} loading={running} onClick={() => void handleRun()}>
            Trigger Pipeline Run
          </Button>
        </Flex>

        <Grid numItemsSm={2} numItemsLg={5} className="mt-5 gap-3">
          {audit.dag_tasks.map((task) => (
            <div
              key={task.id}
              className="rounded-lg border border-emerald-200 bg-emerald-50/50 p-3"
            >
              <Flex justifyContent="between" alignItems="center">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                <Badge color="emerald" size="xs">success</Badge>
              </Flex>
              <div className="mt-2 font-mono text-xs font-semibold text-slate-800">{task.id}</div>
              <div className="mt-1 text-[11px] text-slate-500">{task.engine}</div>
            </div>
          ))}
        </Grid>
      </Card>

      <Grid numItemsLg={2} className="gap-6">
        <Card>
          <Title className="flex items-center gap-2">
            <Database className="h-4 w-4 text-indigo-600" /> ClickHouse / OLAP Table Inventory
          </Title>
          <Table className="mt-4">
            <TableHead>
              <TableRow>
                <TableHeaderCell>Table</TableHeaderCell>
                <TableHeaderCell>Engine</TableHeaderCell>
                <TableHeaderCell>Partition Key</TableHeaderCell>
                <TableHeaderCell>Rows</TableHeaderCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {audit.table_stats.map((tbl) => (
                <TableRow key={tbl.table}>
                  <TableCell className="font-mono text-xs font-semibold">{tbl.table}</TableCell>
                  <TableCell>
                    <Badge color="indigo" size="xs">{tbl.engine}</Badge>
                  </TableCell>
                  <TableCell className="font-mono text-xs">{tbl.partition_by}</TableCell>
                  <TableCell className="font-semibold">{tbl.rows.toLocaleString()}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>

        <Card>
          <Title>Recent Orchestration Runs</Title>
          <Table className="mt-4">
            <TableHead>
              <TableRow>
                <TableHeaderCell>Run ID</TableHeaderCell>
                <TableHeaderCell>Trigger</TableHeaderCell>
                <TableHeaderCell>Duration</TableHeaderCell>
                <TableHeaderCell>Status</TableHeaderCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {audit.recent_runs.slice(0, 6).map((run) => (
                <TableRow key={run.run_id}>
                  <TableCell className="font-mono text-xs">{run.run_id}</TableCell>
                  <TableCell className="text-xs">{run.trigger}</TableCell>
                  <TableCell className="text-xs">{run.duration_ms} ms</TableCell>
                  <TableCell>
                    <Badge color="emerald" size="xs">{run.status}</Badge>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Card>
      </Grid>

      <Card>
        <Title>ClickHouse Time-Series OLAP Schema (`01_schema.sql`)</Title>
        <Text>Monthly partitioned ReplacingMergeTree &amp; AggregatingMergeTree Materialized Views</Text>
        <pre className="mt-4 max-h-80 overflow-auto rounded-lg bg-slate-900 p-4 font-mono text-xs text-slate-100">
          {audit.clickhouse_schema_sql}
        </pre>
      </Card>
    </div>
  );
}
