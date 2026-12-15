"use client";

import React, { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Background,
  Controls,
  Edge,
  MarkerType,
  Node,
  ReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import { AlertTriangle, Bot, CheckCircle2, ClipboardCheck, FileText, Play, RotateCcw } from "lucide-react";
import { api } from "@/services/api";
import { formatDateTime, formatLabel } from "@/lib/utils";
import { useAppStore } from "@/stores/appStore";
import { AgentNodeTrace } from "@/types";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/primitives";

const NODE_POSITIONS: Record<string, { x: number; y: number }> = {
  event_ingestion: { x: 280, y: 10 },
  orchestrator: { x: 280, y: 100 },
  clinical_triage: { x: 30, y: 210 },
  ehr_synthesizer: { x: 280, y: 210 },
  guideline_safety: { x: 530, y: 210 },
  clinical_validation: { x: 280, y: 330 },
  sbar_synthesis: { x: 280, y: 430 },
  human_review: { x: 280, y: 530 },
  simulated_execution: { x: 280, y: 630 },
};

function statusBorder(status: string): string {
  switch (status) {
    case "completed":
      return "2px solid #059669";
    case "running":
      return "2px solid #0891B2";
    case "failed":
      return "2px solid #DC2626";
    case "requires_review":
      return "2px solid #D97706";
    default:
      return "1px solid #CBD5E1";
  }
}

function AgentsWorkspaceContent() {
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const { selectedEventId, setSelectedEventId } = useAppStore();
  const [selectedNodeKey, setSelectedNodeKey] = useState<string>("clinical_triage");
  const [simFailure, setSimFailure] = useState<string>("");

  const urlEvent = searchParams.get("event");
  useEffect(() => {
    if (urlEvent) setSelectedEventId(urlEvent);
  }, [urlEvent, setSelectedEventId]);

  const { data: eventsData } = useQuery({
    queryKey: ["events"],
    queryFn: () => api.listEvents({ limit: 50 }),
  });

  const events = eventsData?.items || [];
  const activeEventId = selectedEventId || events[0]?.event_id || "EVT-2001";

  const { data: traceData, isLoading } = useQuery({
    queryKey: ["agent-trace", activeEventId],
    queryFn: () => api.getEventAgentTrace(activeEventId),
    enabled: Boolean(activeEventId),
  });

  const runMutation = useMutation({
    mutationFn: () =>
      api.analyzeEvent(activeEventId, {
        force_rerun: true,
        simulate_agent_failure: simFailure || null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["agent-trace", activeEventId] });
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      queryClient.invalidateQueries({ queryKey: ["agents-status"] });
      queryClient.invalidateQueries({ queryKey: ["audit"] });
    },
  });

  const nodesList = useMemo(() => traceData?.nodes || [], [traceData]);
  const nodeMap = useMemo(() => {
    const map: Record<string, AgentNodeTrace> = {};
    for (const n of nodesList) map[n.agent_name] = n;
    return map;
  }, [nodesList]);

  const flowNodes: Node[] = useMemo(() => {
    const ingestionNode: Node = {
      id: "event_ingestion",
      position: NODE_POSITIONS.event_ingestion,
      data: {
        label: (
          <div className="text-left">
            <div className="text-[11px] font-bold text-clinical-navy">EVENT INGESTION</div>
            <div className="text-[10px] text-slate-500">Event {activeEventId} (Pydantic Validated)</div>
          </div>
        ),
      },
      style: {
        background: "#FFFFFF",
        border: "2px solid #0D9488",
        borderRadius: 10,
        padding: 8,
        width: 230,
      },
    };

    const agentFlowNodes: Node[] = nodesList.map((n) => ({
      id: n.agent_name,
      position: NODE_POSITIONS[n.agent_name] || { x: 280, y: 150 },
      data: {
        label: (
          <div className="text-left">
            <div className="flex items-center justify-between gap-1">
              <span className="text-[11px] font-bold text-clinical-navy">{n.display_name}</span>
            </div>
            <div className="mt-1 flex items-center justify-between text-[10px] text-slate-500">
              <span className="uppercase">{n.status.replace(/_/g, " ")}</span>
              <span>{n.duration_ms ? `${n.duration_ms} ms` : "—"}</span>
            </div>
          </div>
        ),
      },
      style: {
        background: selectedNodeKey === n.agent_name ? "#F0FDFA" : "#FFFFFF",
        border: statusBorder(n.status),
        borderRadius: 10,
        padding: 8,
        width: 225,
      },
    }));

    return [ingestionNode, ...agentFlowNodes];
  }, [activeEventId, nodesList, selectedNodeKey]);

  const flowEdges: Edge[] = useMemo(() => {
    const isRunning = runMutation.isPending;
    const pairs: [string, string][] = [
      ["event_ingestion", "orchestrator"],
      ["orchestrator", "clinical_triage"],
      ["orchestrator", "ehr_synthesizer"],
      ["clinical_triage", "guideline_safety"],
      ["ehr_synthesizer", "guideline_safety"],
      ["guideline_safety", "clinical_validation"],
      ["clinical_validation", "sbar_synthesis"],
      ["sbar_synthesis", "human_review"],
      ["human_review", "simulated_execution"],
    ];
    return pairs.map(([source, target]) => ({
      id: `${source}-${target}`,
      source,
      target,
      animated: isRunning || nodeMap[target]?.status === "running",
      markerEnd: { type: MarkerType.ArrowClosed, color: "#0D9488" },
      style: {
        stroke: nodeMap[target]?.status === "failed" ? "#DC2626" : "#0D9488",
        strokeWidth: 1.8,
      },
    }));
  }, [nodeMap, runMutation.isPending]);

  const selectedNode = nodeMap[selectedNodeKey];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-clinical-navy">Multi-Agent LangGraph Workspace</h1>
          <p className="text-xs text-slate-500">
            Interactive orchestration graph, tool-call provenance, partial failure inspection, and real backend execution traces.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Workspace Event Selector"
            value={activeEventId}
            onChange={(e) => setSelectedEventId(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium"
          >
            {events.map((ev) => (
              <option key={ev.event_id} value={ev.event_id}>
                {ev.event_id} — {ev.patient_id} ({formatLabel(ev.event_type)})
              </option>
            ))}
          </select>

          <select
            aria-label="QA Failure Simulation"
            value={simFailure}
            onChange={(e) => setSimFailure(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-xs text-slate-600"
          >
            <option value="">Normal Execution</option>
            <option value="clinical_triage">Simulate Triage Failure</option>
            <option value="ehr_synthesizer">Simulate EHR Failure</option>
            <option value="guideline_safety">Simulate Guideline Failure</option>
          </select>

          <Button onClick={() => runMutation.mutate()} disabled={runMutation.isPending}>
            {runMutation.isPending ? <RotateCcw className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
            {runMutation.isPending ? "Executing LangGraph..." : "Run / Re-Run Workflow"}
          </Button>
        </div>
      </div>

      {/* Status Bar */}
      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-3 p-3.5 text-xs">
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-semibold text-clinical-navy">Event: {activeEventId}</span>
            <span>Patient: {traceData?.patient_id || "—"}</span>
            <StatusBadge status={traceData?.workflow_status || "ingested"} />
          </div>
          <div className="flex flex-wrap gap-2">
            <Link href={`/reports/${activeEventId}`}>
              <Button size="sm" variant="outline">
                <FileText className="h-3.5 w-3.5" /> View SBAR Report
              </Button>
            </Link>
            <Link href={`/review?event=${activeEventId}`}>
              <Button size="sm">
                <ClipboardCheck className="h-3.5 w-3.5" /> Open Human Review
              </Button>
            </Link>
          </div>
        </CardContent>
      </Card>

      {/* Graph + Side Inspector */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader>
            <CardTitle>LangGraph StateGraph Topology (Click any node to inspect)</CardTitle>
          </CardHeader>
          <CardContent className="p-2">
            <div className="h-[540px] w-full rounded-lg border border-slate-200 bg-slate-50">
              {isLoading ? (
                <div className="p-6">
                  <LoadingSkeleton rows={6} />
                </div>
              ) : (
                <ReactFlow
                  nodes={flowNodes}
                  edges={flowEdges}
                  fitView
                  onNodeClick={(_, node) => {
                    if (node.id !== "event_ingestion") {
                      setSelectedNodeKey(node.id);
                    }
                  }}
                >
                  <Background gap={18} size={1} color="#E2E8F0" />
                  <Controls />
                </ReactFlow>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Side Panel */}
        <Card className="lg:col-span-5">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Bot className="h-4 w-4 text-teal-600" />
              {selectedNode ? selectedNode.display_name : "Node Details"}
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            {!selectedNode ? (
              <p className="text-slate-500">Select an agent node in the graph to view its execution details.</p>
            ) : (
              <>
                <div className="flex items-center justify-between">
                  <span className="text-slate-600">{selectedNode.description}</span>
                  <StatusBadge status={selectedNode.status} />
                </div>

                {selectedNode.error_message && (
                  <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-800">
                    <p className="flex items-center gap-1.5 font-semibold">
                      <AlertTriangle className="h-4 w-4" /> Agent Error
                    </p>
                    <p className="mt-1">{selectedNode.error_message}</p>
                  </div>
                )}

                <div className="grid grid-cols-2 gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <div>
                    <p className="text-[10px] uppercase text-slate-400">Started</p>
                    <p className="font-medium">{formatDateTime(selectedNode.started_at)}</p>
                  </div>
                  <div>
                    <p className="text-[10px] uppercase text-slate-400">Completed</p>
                    <p className="font-medium">{formatDateTime(selectedNode.completed_at)}</p>
                  </div>
                  <div>
                    <p className="text-[10px] uppercase text-slate-400">Duration</p>
                    <p className="font-medium">{selectedNode.duration_ms ?? "—"} ms</p>
                  </div>
                  <div>
                    <p className="text-[10px] uppercase text-slate-400">Tool Calls</p>
                    <p className="font-medium">{selectedNode.tool_calls?.length ?? 0}</p>
                  </div>
                </div>

                <div>
                  <p className="mb-1 font-semibold text-clinical-navy">Input Summary</p>
                  <pre className="max-h-28 overflow-auto rounded-lg bg-slate-900 p-2.5 text-[11px] text-slate-100">
                    {JSON.stringify(selectedNode.input_summary, null, 2)}
                  </pre>
                </div>

                <div>
                  <p className="mb-1 font-semibold text-clinical-navy">Output Summary</p>
                  <pre className="max-h-32 overflow-auto rounded-lg bg-slate-900 p-2.5 text-[11px] text-teal-200">
                    {JSON.stringify(selectedNode.output_summary, null, 2)}
                  </pre>
                </div>

                {selectedNode.tool_calls?.length > 0 && (
                  <div>
                    <p className="mb-1.5 font-semibold text-clinical-navy">Actual Tool Executions</p>
                    <div className="space-y-1.5">
                      {selectedNode.tool_calls.map((tc, i) => (
                        <div
                          key={i}
                          className="flex items-center justify-between rounded border border-slate-200 px-2.5 py-1.5"
                        >
                          <span className="flex items-center gap-1.5 font-mono text-[11px]">
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
                            {tc.tool_name}
                          </span>
                          <span className="text-[11px] text-slate-500">
                            {tc.status} ({tc.duration_ms}ms)
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Chronological Backend Execution Trace */}
      <Card>
        <CardHeader>
          <CardTitle>Chronological Agent Execution Trace ({traceData?.trace?.length ?? 0} entries)</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2 text-xs">
          {(traceData?.trace || []).length === 0 ? (
            <p className="text-slate-500">No execution trace recorded yet for this event. Click &quot;Run / Re-Run Workflow&quot; above.</p>
          ) : (
            (traceData?.trace || []).map((t) => (
              <div key={t.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2">
                <div className="flex items-center gap-2">
                  <StatusBadge status={t.status} />
                  <span className="font-semibold text-clinical-navy">{formatLabel(t.operation)}</span>
                  {t.workflow_transition && (
                    <span className="rounded bg-white px-2 py-0.5 text-[11px] text-slate-600 border border-slate-200">
                      {t.workflow_transition}
                    </span>
                  )}
                </div>
                <div className="text-[11px] text-slate-500">
                  {t.duration_ms ? `${t.duration_ms} ms • ` : ""}
                  {formatDateTime(t.timestamp)}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}

export default function AgentsWorkspacePage() {
  return (
    <Suspense fallback={<LoadingSkeleton rows={6} />}>
      <AgentsWorkspaceContent />
    </Suspense>
  );
}
