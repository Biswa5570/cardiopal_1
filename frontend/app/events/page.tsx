"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, AlertTriangle, GitBranch, Pause, Play, Plus } from "lucide-react";
import { api } from "@/services/api";
import { formatDateTime, formatLabel } from "@/lib/utils";
import { useAppStore } from "@/stores/appStore";
import { EcgWaveformChart } from "@/components/charts/EcgWaveformChart";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  LoadingSkeleton,
  PriorityBadge,
  ProvenanceBadge,
  StatusBadge,
} from "@/components/ui/primitives";

function LiveEventsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();
  const { selectedEventId, setSelectedEventId } = useAppStore();

  const [priorityFilter, setPriorityFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [patientFilter, setPatientFilter] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [selectedPreset, setSelectedPreset] = useState<string | undefined>(undefined);
  const [simPatientId, setSimPatientId] = useState("PAT-1001");
  const [simScenario, setSimScenario] = useState("possible_atrial_fibrillation_pattern");

  const urlEvent = searchParams.get("event");
  useEffect(() => {
    if (urlEvent) {
      setSelectedEventId(urlEvent);
    }
  }, [urlEvent, setSelectedEventId]);

  const { data: sysStatus } = useQuery({
    queryKey: ["system-status"],
    queryFn: api.getSystemStatus,
  });

  const { data: patientsData } = useQuery({
    queryKey: ["patients"],
    queryFn: () => api.listPatients(),
  });

  const { data: eventsData, isLoading: eventsLoading } = useQuery({
    queryKey: ["events", priorityFilter, statusFilter, patientFilter, typeFilter],
    queryFn: () =>
      api.listEvents({
        priority: priorityFilter || undefined,
        workflow_status: statusFilter || undefined,
        patient_id: patientFilter || undefined,
        event_type: typeFilter || undefined,
        limit: 100,
      }),
  });

  const events = eventsData?.items || [];
  const activeEventId = selectedEventId || events[0]?.event_id || null;

  useEffect(() => {
    setSelectedPreset(undefined);
  }, [activeEventId]);

  const { data: eventDetail, isLoading: detailLoading } = useQuery({
    queryKey: ["event-detail", activeEventId, selectedPreset],
    queryFn: () => api.getEventDetail(activeEventId!, selectedPreset),
    enabled: Boolean(activeEventId),
  });

  const toggleFeedMutation = useMutation({
    mutationFn: (running: boolean) => (running ? api.stopSimulation() : api.startSimulation()),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["system-status"] }),
  });

  const generateMutation = useMutation({
    mutationFn: () =>
      api.generateSimEvent({
        patient_id: simPatientId,
        scenario: simScenario,
        auto_analyze: false,
      }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.invalidateQueries({ queryKey: ["system-status"] });
      setSelectedEventId(res.generated.event_id);
    },
  });

  const analyzeMutation = useMutation({
    mutationFn: (eventId: string) => api.analyzeEvent(eventId, { force_rerun: true }),
    onSuccess: (_, eventId) => {
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.invalidateQueries({ queryKey: ["event-detail", eventId] });
      queryClient.invalidateQueries({ queryKey: ["agent-trace", eventId] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      router.push(`/agents?event=${eventId}`);
    },
  });

  const feedRunning = sysStatus?.simulation_feed_running ?? false;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-clinical-navy">Live Telemetry Event Monitor</h1>
          <p className="text-xs text-slate-500">
            Inspect incoming synthetic ECG waveforms, telemetry intervals, and trigger multi-agent workflow analysis.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select Patient for Simulation"
            value={simPatientId}
            onChange={(e) => setSimPatientId(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-xs"
          >
            {(patientsData?.items || []).map((p) => (
              <option key={p.patient_id} value={p.patient_id}>
                {p.patient_id} — {p.full_name}
              </option>
            ))}
          </select>
          <select
            aria-label="Select Scenario"
            value={simScenario}
            onChange={(e) => setSimScenario(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-2.5 text-xs"
          >
            <option value="tachycardia_alert">Tachycardia Alert</option>
            <option value="bradycardia_alert">Bradycardia Alert</option>
            <option value="possible_atrial_fibrillation_pattern">Possible AFib Pattern</option>
            <option value="possible_ventricular_rhythm_alert">Possible Ventricular Alert</option>
            <option value="irregular_rhythm_alert">Irregular Rhythm</option>
            <option value="signal_artifact">Signal Artifact</option>
            <option value="inconclusive_telemetry">Inconclusive Signal</option>
            <option value="normal_telemetry_sample">Normal Telemetry Sample</option>
          </select>
          <Button onClick={() => generateMutation.mutate()} disabled={generateMutation.isPending}>
            <Plus className="h-4 w-4" />
            {generateMutation.isPending ? "Generating..." : "Generate Synthetic Event"}
          </Button>
          <Button
            variant={feedRunning ? "danger" : "outline"}
            onClick={() => toggleFeedMutation.mutate(feedRunning)}
          >
            {feedRunning ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
            {feedRunning ? "Pause Feed" : "Resume Feed"}
          </Button>
        </div>
      </div>

      {/* Filters */}
      {(generateMutation.isError || analyzeMutation.isError) && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800">
          {((generateMutation.error || analyzeMutation.error) as Error)?.message || "Action failed."}
        </div>
      )}

      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 p-3.5">
          <select
            aria-label="Filter by Patient"
            value={patientFilter}
            onChange={(e) => setPatientFilter(e.target.value)}
            className="h-8 rounded-lg border border-slate-200 bg-slate-50 px-2.5 text-xs"
          >
            <option value="">All Patients</option>
            {(patientsData?.items || []).map((p) => (
              <option key={p.patient_id} value={p.patient_id}>
                {p.patient_id}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by Event Type"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="h-8 rounded-lg border border-slate-200 bg-slate-50 px-2.5 text-xs"
          >
            <option value="">All Event Types</option>
            <option value="tachycardia_alert">Tachycardia Alert</option>
            <option value="bradycardia_alert">Bradycardia Alert</option>
            <option value="irregular_rhythm_alert">Irregular Rhythm</option>
            <option value="possible_atrial_fibrillation_pattern">Possible AFib Pattern</option>
            <option value="possible_ventricular_rhythm_alert">Possible Ventricular Alert</option>
            <option value="signal_artifact">Signal Artifact</option>
            <option value="inconclusive_telemetry">Inconclusive Telemetry</option>
            <option value="normal_telemetry_sample">Normal Telemetry</option>
          </select>
          <select
            aria-label="Filter by Priority"
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="h-8 rounded-lg border border-slate-200 bg-slate-50 px-2.5 text-xs"
          >
            <option value="">All Priorities</option>
            <option value="critical">Critical</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
          <select
            aria-label="Filter by Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-8 rounded-lg border border-slate-200 bg-slate-50 px-2.5 text-xs"
          >
            <option value="">All Statuses</option>
            <option value="ingested">Ingested</option>
            <option value="awaiting_review">Awaiting Review</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
            <option value="data_requested">Data Requested</option>
          </select>
          {(patientFilter || typeFilter || priorityFilter || statusFilter) && (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => {
                setPatientFilter("");
                setTypeFilter("");
                setPriorityFilter("");
                setStatusFilter("");
              }}
            >
              Reset Filters
            </Button>
          )}
        </CardContent>
      </Card>

      {/* Split Panel */}
      <div className="grid gap-6 lg:grid-cols-12">
        {/* Left Feed */}
        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle>Event Stream ({events.length})</CardTitle>
          </CardHeader>
          <CardContent className="max-h-[680px] space-y-2.5 overflow-y-auto p-3">
            {eventsLoading ? (
              <LoadingSkeleton rows={5} />
            ) : events.length === 0 ? (
              <EmptyState title="No matching events" description="Adjust your filters or generate a synthetic event." />
            ) : (
              events.map((ev) => {
                const isSelected = ev.event_id === activeEventId;
                return (
                  <button
                    key={ev.event_id}
                    type="button"
                    onClick={() => setSelectedEventId(ev.event_id)}
                    className={`w-full rounded-lg border p-3 text-left transition ${
                      isSelected
                        ? "border-teal-500 bg-teal-50/60 shadow-sm"
                        : "border-slate-200 bg-white hover:border-slate-300"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-clinical-navy">{ev.event_id}</span>
                      <PriorityBadge priority={ev.priority} />
                    </div>
                    <p className="mt-1 text-xs font-medium text-slate-700">{formatLabel(ev.event_type)}</p>
                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                      <span>{ev.patient_id} • HR {ev.heart_rate ?? "N/A"}</span>
                      <StatusBadge status={ev.workflow_status} />
                    </div>
                    <p className="mt-1 text-[10px] text-slate-400">{formatDateTime(ev.event_timestamp)}</p>
                  </button>
                );
              })
            )}
          </CardContent>
        </Card>

        {/* Right Detail & Waveform */}
        <div className="space-y-5 lg:col-span-8">
          {detailLoading || !eventDetail ? (
            <Card>
              <CardContent className="p-6">
                <LoadingSkeleton rows={5} />
              </CardContent>
            </Card>
          ) : (
            <>
              <Card>
                <CardHeader className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle className="text-base">{eventDetail.event.event_id}</CardTitle>
                      <PriorityBadge priority={eventDetail.event.priority} />
                      <StatusBadge status={eventDetail.event.workflow_status} />
                      <ProvenanceBadge kind="simulated" />
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Patient: {String(eventDetail.patient_baseline.full_name)} ({eventDetail.event.patient_id}) •{" "}
                      {formatLabel(eventDetail.event.event_type)}
                    </p>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <Button
                      onClick={() => analyzeMutation.mutate(eventDetail.event.event_id)}
                      disabled={analyzeMutation.isPending}
                    >
                      <GitBranch className="h-4 w-4" />
                      {analyzeMutation.isPending ? "Running Multi-Agent Workflow..." : "Start AI Workflow"}
                    </Button>
                  </div>
                </CardHeader>

                <CardContent className="space-y-5">
                  {/* Telemetry Metrics Grid */}
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-6">
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                      <p className="text-[11px] text-slate-500">Heart Rate</p>
                      <p className="text-base font-bold text-clinical-navy">
                        {eventDetail.event.heart_rate ?? "N/A"} <span className="text-xs font-normal">bpm</span>
                      </p>
                      <p className="text-[10px] text-slate-400">
                        Base: {String(eventDetail.patient_baseline.baseline_hr ?? "N/A")}
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                      <p className="text-[11px] text-slate-500">Blood Pressure</p>
                      <p className="text-base font-bold text-clinical-navy">
                        {eventDetail.event.bp_systolic ?? "-"}/{eventDetail.event.bp_diastolic ?? "-"}
                      </p>
                      <p className="text-[10px] text-slate-400">
                        Base: {String(eventDetail.patient_baseline.baseline_bp ?? "N/A")}
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                      <p className="text-[11px] text-slate-500">SpO2</p>
                      <p className="text-base font-bold text-clinical-navy">{eventDetail.event.spo2 ?? "N/A"}%</p>
                      <p className="text-[10px] text-slate-400">
                        Base: {String(eventDetail.patient_baseline.baseline_spo2 ?? "N/A")}%
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                      <p className="text-[11px] text-slate-500">PR Interval</p>
                      <p className="text-base font-bold text-clinical-navy">
                        {eventDetail.event.pr_interval_ms ?? "N/A"} <span className="text-xs font-normal">ms</span>
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                      <p className="text-[11px] text-slate-500">QRS Duration</p>
                      <p className="text-base font-bold text-clinical-navy">
                        {eventDetail.event.qrs_duration_ms ?? "N/A"} <span className="text-xs font-normal">ms</span>
                      </p>
                    </div>
                    <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                      <p className="text-[11px] text-slate-500">QTc</p>
                      <p className="text-base font-bold text-clinical-navy">
                        {eventDetail.event.qtc_ms ?? "N/A"} <span className="text-xs font-normal">ms</span>
                      </p>
                    </div>
                  </div>

                  {/* ECG Waveform */}
                  <EcgWaveformChart
                    waveform={eventDetail.waveform}
                    signalQuality={eventDetail.event.signal_quality}
                    availablePresets={eventDetail.available_presets}
                    selectedPreset={selectedPreset || eventDetail.waveform.preset}
                    onPresetChange={(p) => setSelectedPreset(p)}
                  />

                  {/* Metadata & Disclaimer */}
                  <div className="rounded-lg border border-amber-200 bg-amber-50/50 p-3 text-xs text-amber-900">
                    <div className="flex items-start gap-2">
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                      <div>
                        <p className="font-semibold">Non-Diagnostic Simulation Telemetry</p>
                        <p className="mt-0.5 text-amber-800">
                          {String(eventDetail.event.metadata?.note || "Synthetic telemetry packet for demonstration.")}
                        </p>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export default function LiveEventsPage() {
  return (
    <Suspense fallback={<LoadingSkeleton rows={6} />}>
      <LiveEventsContent />
    </Suspense>
  );
}
