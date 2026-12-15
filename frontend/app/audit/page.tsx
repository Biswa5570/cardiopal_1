"use client";

import React, { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ShieldAlert } from "lucide-react";
import { api } from "@/services/api";
import { formatDateTime, formatLabel } from "@/lib/utils";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/primitives";

export default function AuditObservabilityPage() {
  const [eventFilter, setEventFilter] = useState("");
  const [agentFilter, setAgentFilter] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["audit", eventFilter, agentFilter],
    queryFn: () =>
      api.listAuditLogs({
        event_id: eventFilter || undefined,
        agent_name: agentFilter || undefined,
      }),
  });

  const { data: agentsStatus } = useQuery({
    queryKey: ["agents-status"],
    queryFn: api.getAgentsStatus,
  });

  const obs = (data?.observability || {}) as Record<string, any>;
  const logs = data?.items || [];

  const agentChartData = useMemo(() => {
    return (agentsStatus?.agents || []).map((a) => ({
      name: String(a.agent_name).replace(/_/g, " "),
      success: Math.max(0, Number(a.total_runs || 0) - Number(a.failed_runs || 0)),
      failed: Number(a.failed_runs || 0),
    }));
  }, [agentsStatus]);

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-clinical-navy">Audit Trail &amp; Agent Observability</h1>
        <p className="text-xs text-slate-500">
          Immutable operational audit trail, latency metrics, tool-call reliability, and human review statistics.
        </p>
      </div>

      {/* KPI Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card>
          <CardContent className="p-4">
            <p className="text-xs text-slate-500">Total Agent Executions</p>
            <p className="mt-1 text-2xl font-bold text-clinical-navy">{obs.total_executions ?? 0}</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs text-slate-500">Success Rate</p>
            <p className="mt-1 text-2xl font-bold text-emerald-600">{obs.success_rate ?? 100}%</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs text-slate-500">Avg Execution Latency</p>
            <p className="mt-1 text-2xl font-bold text-cyan-700">{obs.avg_duration_ms ?? 0} ms</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs text-slate-500">Failed Tool Calls</p>
            <p className="mt-1 text-2xl font-bold text-red-600">{obs.failed_tool_calls ?? 0}</p>
          </CardContent>
        </Card>
        <Card>
          <CardContent className="p-4">
            <p className="text-xs text-slate-500">LLM Tokens Used</p>
            <p className="mt-1 text-2xl font-bold text-clinical-navy">{obs.total_tokens ?? 0}</p>
          </CardContent>
        </Card>
      </div>

      {/* Chart + Review Stats */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Agent Execution Success vs Failure</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={agentChartData}>
                <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="success" name="Succeeded" fill="#0D9488" radius={[4, 4, 0, 0]} />
                <Bar dataKey="failed" name="Failed" fill="#DC2626" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Human Review Statistics</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg bg-emerald-50 p-3">
              <span className="font-medium text-emerald-900">Approved</span>
              <span className="text-lg font-bold text-emerald-700">{obs.review_statistics?.approve ?? 0}</span>
            </div>
            <div className="flex items-center justify-between rounded-lg bg-amber-50 p-3">
              <span className="font-medium text-amber-900">Data Requested / Modified</span>
              <span className="text-lg font-bold text-amber-700">
                {(obs.review_statistics?.request_data ?? 0) + (obs.review_statistics?.modify ?? 0)}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg bg-red-50 p-3">
              <span className="font-medium text-red-900">Rejected</span>
              <span className="text-lg font-bold text-red-700">{obs.review_statistics?.reject ?? 0}</span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Filters + Audit Table */}
      <Card>
        <CardHeader className="flex flex-wrap items-center justify-between gap-3">
          <CardTitle className="flex items-center gap-2">
            <ShieldAlert className="h-4 w-4 text-teal-600" />
            Audit Log Entries ({logs.length})
          </CardTitle>
          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              value={eventFilter}
              onChange={(e) => setEventFilter(e.target.value)}
              placeholder="Filter Event ID (e.g. EVT-2001)"
              className="h-8 rounded-lg border border-slate-200 px-2.5 text-xs"
            />
            <select
              aria-label="Filter Audit Agent"
              value={agentFilter}
              onChange={(e) => setAgentFilter(e.target.value)}
              className="h-8 rounded-lg border border-slate-200 bg-white px-2.5 text-xs"
            >
              <option value="">All Agents</option>
              <option value="orchestrator">Orchestrator</option>
              <option value="clinical_triage">Clinical Triage</option>
              <option value="ehr_synthesizer">EHR Synthesizer</option>
              <option value="guideline_safety">Guideline &amp; Safety</option>
              <option value="clinical_validation">Clinical Validation</option>
              <option value="sbar_synthesis">SBAR Synthesis</option>
              <option value="human_review">Human Review</option>
            </select>
          </div>
        </CardHeader>
        <CardContent className="overflow-x-auto p-0">
          {isLoading ? (
            <div className="p-5">
              <LoadingSkeleton rows={5} />
            </div>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Timestamp</th>
                  <th className="px-4 py-2.5">Event ID</th>
                  <th className="px-4 py-2.5">Actor / Agent</th>
                  <th className="px-4 py-2.5">Operation</th>
                  <th className="px-4 py-2.5">Transition</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Duration</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {logs.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-2.5 text-slate-500">{formatDateTime(l.timestamp)}</td>
                    <td className="px-4 py-2.5 font-mono font-semibold text-clinical-navy">{l.event_id || "—"}</td>
                    <td className="px-4 py-2.5">
                      {l.agent_name ? formatLabel(l.agent_name) : `${l.actor_type}:${l.actor_id}`}
                    </td>
                    <td className="px-4 py-2.5 font-medium">{formatLabel(l.operation)}</td>
                    <td className="px-4 py-2.5 text-slate-500">{l.workflow_transition || "—"}</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={l.status} />
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">{l.duration_ms ? `${l.duration_ms} ms` : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
