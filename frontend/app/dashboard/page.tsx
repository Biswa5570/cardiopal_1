"use client";

import React, { useMemo } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, ArrowRight, Bot, ClipboardCheck, FileText, Play, Plus, ShieldCheck, Users } from "lucide-react";
import { api } from "@/services/api";
import { formatDateTime, formatLabel } from "@/lib/utils";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Button,
  LoadingSkeleton,
  PriorityBadge,
  StatusBadge,
} from "@/components/ui/primitives";
import { useAppStore } from "@/stores/appStore";

const PIE_COLORS = ["#0D9488", "#0891B2", "#D97706", "#DC2626", "#475569", "#6366F1"];

export default function DashboardPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const setSelectedEventId = useAppStore((s) => s.setSelectedEventId);

  const { data: sysStatus, isLoading: sysLoading } = useQuery({
    queryKey: ["system-status"],
    queryFn: api.getSystemStatus,
  });

  const { data: eventsData, isLoading: eventsLoading } = useQuery({
    queryKey: ["events", "dashboard"],
    queryFn: () => api.listEvents({ limit: 50 }),
  });

  const { data: agentsData } = useQuery({
    queryKey: ["agents-status"],
    queryFn: api.getAgentsStatus,
  });

  const { data: reportsData } = useQuery({
    queryKey: ["reports"],
    queryFn: () => api.listReports(),
  });

  const { data: auditData } = useQuery({
    queryKey: ["audit", "dashboard"],
    queryFn: () => api.listAuditLogs(),
  });

  const generateMutation = useMutation({
    mutationFn: () => api.generateSimEvent({ auto_analyze: false }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.invalidateQueries({ queryKey: ["system-status"] });
      setSelectedEventId(res.generated.event_id);
      router.push(`/events?event=${res.generated.event_id}`);
    },
  });

  const events = useMemo(() => eventsData?.items || [], [eventsData]);

  const categoryChartData = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const ev of events) {
      const label = formatLabel(ev.event_type);
      counts[label] = (counts[label] || 0) + 1;
    }
    return Object.entries(counts).map(([name, count]) => ({ name, count }));
  }, [events]);

  const trendChartData = useMemo(() => {
    const buckets: Record<string, number> = {};
    for (const ev of [...events].reverse()) {
      const d = new Date(ev.event_timestamp);
      const key = `${d.getHours().toString().padStart(2, "0")}:00`;
      buckets[key] = (buckets[key] || 0) + 1;
    }
    return Object.entries(buckets).map(([hour, eventsCount]) => ({ hour, eventsCount }));
  }, [events]);

  const observability = (auditData?.observability || {}) as Record<string, unknown>;
  const successRate = observability.success_rate ?? 100;
  const pendingReports = (reportsData?.items || []).filter((r) => r.review_status === "pending_review");

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      {generateMutation.isError && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
          {(generateMutation.error as Error)?.message || "Unable to generate synthetic event."}
        </div>
      )}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-clinical-navy">Clinical Workflow Overview</h1>
          <p className="text-xs text-slate-500">
            Multi-agent synthetic cardiac telemetry orchestration, validation, and human-in-the-loop review.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            onClick={() => generateMutation.mutate()}
            disabled={generateMutation.isPending}
          >
            <Plus className="h-4 w-4" />
            {generateMutation.isPending ? "Generating..." : "Generate Synthetic Event"}
          </Button>
          <Button onClick={() => router.push("/events")}>
            <Play className="h-4 w-4" />
            Open Live Monitor
          </Button>
        </div>
      </div>

      {/* Top KPI Cards */}
      {sysLoading ? (
        <LoadingSkeleton rows={2} />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Monitored Patients</span>
                <Users className="h-4 w-4 text-teal-600" />
              </div>
              <p className="mt-2 text-2xl font-bold text-clinical-navy">
                {sysStatus?.metrics?.total_patients ?? 0}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">Synthetic EHR cohort</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Incoming Events</span>
                <Activity className="h-4 w-4 text-cyan-600" />
              </div>
              <p className="mt-2 text-2xl font-bold text-clinical-navy">
                {sysStatus?.metrics?.total_events ?? 0}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">Simulated telemetry packets</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Awaiting Review</span>
                <ClipboardCheck className="h-4 w-4 text-amber-600" />
              </div>
              <p className="mt-2 text-2xl font-bold text-amber-600">
                {sysStatus?.metrics?.awaiting_review ?? 0}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">Human approval checkpoint</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Reports Generated</span>
                <FileText className="h-4 w-4 text-teal-600" />
              </div>
              <p className="mt-2 text-2xl font-bold text-clinical-navy">
                {sysStatus?.metrics?.reports_generated ?? 0}
              </p>
              <p className="mt-1 text-[11px] text-slate-400">Traceable SBAR reports</p>
            </CardContent>
          </Card>
          <Card>
            <CardContent className="p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-500">
                <span>Agent Success Rate</span>
                <ShieldCheck className="h-4 w-4 text-emerald-600" />
              </div>
              <p className="mt-2 text-2xl font-bold text-emerald-600">{String(successRate)}%</p>
              <p className="mt-1 text-[11px] text-slate-400">LangGraph node reliability</p>
            </CardContent>
          </Card>
        </div>
      )}

      {/* Charts Row */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Event Category Distribution</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={categoryChartData}
                  dataKey="count"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  outerRadius={82}
                  label={({ name, count }) => `${name.slice(0, 16)} (${count})`}
                >
                  {categoryChartData.map((_, i) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Incoming Event Trend (Hourly Buckets)</CardTitle>
          </CardHeader>
          <CardContent className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={trendChartData}>
                <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" />
                <XAxis dataKey="hour" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="eventsCount" stroke="#0891B2" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      </div>

      {/* Live Feed + Agent Activity + Pending Reviews */}
      <div className="grid gap-6 lg:grid-cols-3">
        {/* Live Event Feed */}
        <Card className="lg:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Recent Synthetic Cardiac Events</CardTitle>
            <Link href="/events" className="text-xs font-medium text-teal-600 hover:underline">
              View all →
            </Link>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {eventsLoading ? (
              <LoadingSkeleton rows={4} />
            ) : (
              events.slice(0, 6).map((ev) => (
                <div
                  key={ev.event_id}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50/70 p-3 hover:border-teal-200"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-clinical-navy">{ev.event_id}</span>
                      <span className="text-xs font-medium text-slate-600">{ev.patient_id}</span>
                      <PriorityBadge priority={ev.priority} />
                      <StatusBadge status={ev.workflow_status} />
                    </div>
                    <p className="mt-1 text-xs text-slate-600">
                      {formatLabel(ev.event_type)} • HR: {ev.heart_rate ?? "N/A"} bpm • {formatDateTime(ev.event_timestamp)}
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => {
                      setSelectedEventId(ev.event_id);
                      router.push(`/events?event=${ev.event_id}`);
                    }}
                  >
                    Inspect <ArrowRight className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        {/* Agent Activity Panel */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Multi-Agent Pipeline Status</CardTitle>
            <Link href="/agents" className="text-xs font-medium text-teal-600 hover:underline">
              Workspace →
            </Link>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {(agentsData?.agents || []).map((ag) => {
              const name = String(ag.display_name || ag.agent_name);
              const status = String(ag.latest_status || "waiting");
              const lastEv = ag.last_event_id ? String(ag.last_event_id) : "—";
              return (
                <div key={String(ag.agent_name)} className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2">
                  <div className="min-w-0">
                    <p className="flex items-center gap-1.5 truncate text-xs font-semibold text-clinical-navy">
                      <Bot className="h-3.5 w-3.5 shrink-0 text-teal-600" />
                      {name}
                    </p>
                    <p className="text-[11px] text-slate-400">Last event: {lastEv}</p>
                  </div>
                  <StatusBadge status={status} />
                </div>
              );
            })}
          </CardContent>
        </Card>
      </div>

      {/* Pending Review + Recent Audit */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Pending Human Review Queue</CardTitle>
            <Link href="/review" className="text-xs font-medium text-teal-600 hover:underline">
              Open Review Hub →
            </Link>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {pendingReports.length === 0 ? (
              <p className="text-xs text-slate-500">All generated reports have been reviewed.</p>
            ) : (
              pendingReports.slice(0, 4).map((r) => (
                <div key={r.report_id} className="flex items-center justify-between rounded-lg border border-amber-200/70 bg-amber-50/40 p-3">
                  <div>
                    <p className="text-xs font-semibold text-clinical-navy">
                      {r.report_id} • {r.event_id} ({r.patient_id})
                    </p>
                    <p className="text-[11px] text-slate-600">
                      {formatLabel(r.event_type)} • Validation: {r.validation_status}
                    </p>
                  </div>
                  <Button size="sm" onClick={() => router.push(`/review?event=${r.event_id}`)}>
                    Review
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>Recent Audit Activity</CardTitle>
            <Link href="/audit" className="text-xs font-medium text-teal-600 hover:underline">
              Full Audit Log →
            </Link>
          </CardHeader>
          <CardContent className="space-y-2">
            {(auditData?.items || []).slice(0, 6).map((a) => (
              <div key={a.id} className="flex items-center justify-between border-b border-slate-100 pb-2 text-xs last:border-0">
                <div>
                  <span className="font-semibold text-slate-800">{formatLabel(a.operation)}</span>
                  <span className="ml-2 text-slate-500">{a.event_id || "SYSTEM"}</span>
                </div>
                <span className="text-[11px] text-slate-400">{formatDateTime(a.timestamp)}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
