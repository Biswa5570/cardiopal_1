"use client";

import React, { Suspense, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, ClipboardCheck, HelpCircle, XCircle } from "lucide-react";
import { api } from "@/services/api";
import { formatDateTime, formatLabel } from "@/lib/utils";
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

function HumanReviewContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryClient = useQueryClient();

  const { data: reportsData, isLoading: listLoading } = useQuery({
    queryKey: ["reports"],
    queryFn: () => api.listReports(),
  });

  const reports = useMemo(() => reportsData?.items || [], [reportsData]);
  const urlEvent = searchParams.get("event");
  const [selectedEventId, setSelectedEventId] = useState<string | null>(urlEvent);

  useEffect(() => {
    if (urlEvent) {
      setSelectedEventId(urlEvent);
    } else if (!selectedEventId && reports.length > 0) {
      const pending = reports.find((r) => r.review_status === "pending_review") || reports[0];
      setSelectedEventId(pending.event_id);
    }
  }, [urlEvent, reports, selectedEventId]);

  const { data: reportDetail, isLoading: detailLoading } = useQuery({
    queryKey: ["event-report", selectedEventId],
    queryFn: () => api.getEventReport(selectedEventId!),
    enabled: Boolean(selectedEventId),
  });

  const [comments, setComments] = useState("Reviewed synthetic telemetry, EHR context, and validation findings.");
  const [modifiedNotes, setModifiedNotes] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [checklist, setChecklist] = useState({
    telemetry_reviewed: true,
    ehr_and_labs_checked: true,
    references_verified: true,
    simulation_disclaimer_understood: true,
  });
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const reviewMutation = useMutation({
    mutationFn: (action: "approve" | "reject" | "modify" | "request-data") =>
      api.submitReview(selectedEventId!, action, {
        comments,
        checklist,
        confirmed,
        modified_notes: modifiedNotes || undefined,
      }),
    onSuccess: (res) => {
      setActionError(null);
      setActionSuccess(
        `Decision '${String(res.decision)}' recorded for ${String(res.event_id)}. Simulated tasks created: ${
          ((res.tasks_created as unknown[]) || []).length
        }`
      );
      setConfirmed(false);
      queryClient.invalidateQueries({ queryKey: ["reports"] });
      queryClient.invalidateQueries({ queryKey: ["event-report", selectedEventId] });
      queryClient.invalidateQueries({ queryKey: ["events"] });
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["audit"] });
      queryClient.invalidateQueries({ queryKey: ["system-status"] });
    },
    onError: (err: Error) => {
      setActionSuccess(null);
      setActionError(err.message);
    },
  });

  const r = reportDetail as Record<string, any> | undefined;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-clinical-navy">Human-in-the-Loop Review Hub</h1>
          <p className="text-xs text-slate-500">
            Mandatory human approval checkpoint. AI orchestrator cannot trigger simulated tasks without explicit confirmation.
          </p>
        </div>
        <ProvenanceBadge kind="human" />
      </div>

      {/* Queue Selector */}
      <Card>
        <CardContent className="flex flex-wrap items-center gap-2 p-3.5">
          <span className="text-xs font-semibold text-slate-600">Reports Queue:</span>
          {listLoading ? (
            <span className="text-xs text-slate-400">Loading...</span>
          ) : (
            reports.map((item) => (
              <button
                key={item.event_id}
                type="button"
                onClick={() => {
                  setSelectedEventId(item.event_id);
                  setActionSuccess(null);
                  setActionError(null);
                }}
                className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                  selectedEventId === item.event_id
                    ? "border-teal-600 bg-teal-50 text-teal-900"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                <span className="font-mono font-bold">{item.event_id}</span>
                <StatusBadge status={item.review_status} />
              </button>
            ))
          )}
        </CardContent>
      </Card>

      {!selectedEventId || detailLoading ? (
        <LoadingSkeleton rows={6} />
      ) : !r ? (
        <EmptyState title="No report selected" description="Select a generated SBAR report above." />
      ) : (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* LEFT PANEL: Patient & Event Summary */}
          <Card className="lg:col-span-3">
            <CardHeader>
              <CardTitle>Patient &amp; Event Context</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div>
                <p className="font-semibold text-clinical-navy">{r.patient_name}</p>
                <p className="text-slate-500">ID: {r.patient_id}</p>
              </div>
              <div className="flex flex-wrap gap-1.5">
                <PriorityBadge priority={r.event_overview?.priority} />
                <StatusBadge status={r.review_status} />
              </div>
              <div className="space-y-1 rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                <p><strong>Event:</strong> {r.event_id}</p>
                <p><strong>Type:</strong> {formatLabel(r.event_overview?.event_type)}</p>
                <p><strong>HR:</strong> {r.event_overview?.heart_rate ?? "N/A"} bpm</p>
                <p><strong>BP:</strong> {r.event_overview?.bp ?? "N/A"}</p>
                <p><strong>SpO2:</strong> {r.event_overview?.spo2 ?? "N/A"}%</p>
                <p><strong>Signal:</strong> {r.event_overview?.signal_quality}</p>
              </div>
              <div>
                <p className="font-semibold text-slate-700">Prior ECG Summary</p>
                <p className="mt-0.5 text-slate-600">{r.background?.previous_ecg || "Unavailable"}</p>
              </div>
              <Link href={`/patients/${r.patient_id}`}>
                <Button size="sm" variant="outline" className="w-full">
                  View Full Patient Profile
                </Button>
              </Link>
            </CardContent>
          </Card>

          {/* CENTER PANEL: AI SBAR Report & Validation */}
          <Card className="lg:col-span-5">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>AI SBAR Report &amp; Validation ({r.report_id})</CardTitle>
              <ProvenanceBadge kind="ai" />
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-[11px] text-amber-900">
                {r.disclaimer}
              </div>

              <div className="rounded-lg bg-slate-50 p-3">
                <p className="font-semibold text-clinical-navy">Executive Summary</p>
                <p className="mt-1 text-slate-700">{r.concise_summary}</p>
              </div>

              <div>
                <p className="font-semibold text-clinical-navy">Validation Findings</p>
                <p className="mt-0.5 font-medium text-teal-700">
                  Status: {r.validation_results?.validation_status}
                </p>
                {(r.validation_results?.discrepancies || []).map((d: any, i: number) => (
                  <p key={i} className="mt-1 text-red-700">
                    ⚠ {d.type}: {d.detail}
                  </p>
                ))}
              </div>

              <div>
                <p className="font-semibold text-clinical-navy">Data Gaps ({(r.data_gaps || []).length})</p>
                {(r.data_gaps || []).length === 0 ? (
                  <p className="text-slate-500">None detected.</p>
                ) : (
                  (r.data_gaps || []).map((g: string, i: number) => (
                    <p key={i} className="text-slate-600">• {g}</p>
                  ))
                )}
              </div>

              <div>
                <p className="font-semibold text-clinical-navy">Supporting References</p>
                {(r.source_references || []).map((s: any, i: number) => (
                  <p key={i} className="text-teal-700">
                    • [{s.ref_code}] {s.title}
                  </p>
                ))}
              </div>
            </CardContent>
          </Card>

          {/* RIGHT PANEL: Review Checklist & Decision Controls */}
          <Card className="lg:col-span-4">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <ClipboardCheck className="h-4 w-4 text-teal-600" />
                Reviewer Sign-Off Controls
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-xs">
              <div className="space-y-2">
                <p className="font-semibold text-clinical-navy">Verification Checklist</p>
                {Object.entries(checklist).map(([key, val]) => (
                  <label key={key} className="flex items-center gap-2 text-slate-700">
                    <input
                      type="checkbox"
                      checked={val}
                      onChange={(e) => setChecklist((prev) => ({ ...prev, [key]: e.target.checked }))}
                      className="rounded border-slate-300 text-teal-600"
                    />
                    <span>{formatLabel(key)}</span>
                  </label>
                ))}
              </div>

              <div>
                <label className="mb-1 block font-semibold text-clinical-navy" htmlFor="review-comments">
                  Reviewer Comments (Required)
                </label>
                <textarea
                  id="review-comments"
                  rows={3}
                  value={comments}
                  onChange={(e) => setComments(e.target.value)}
                  className="w-full rounded-lg border border-slate-200 p-2 text-xs focus:border-teal-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block font-semibold text-clinical-navy" htmlFor="modified-notes">
                  Non-Clinical Review Note Override (Optional)
                </label>
                <input
                  id="modified-notes"
                  type="text"
                  value={modifiedNotes}
                  onChange={(e) => setModifiedNotes(e.target.value)}
                  placeholder="Optional workflow note..."
                  className="h-9 w-full rounded-lg border border-slate-200 px-2.5 text-xs focus:border-teal-500 focus:outline-none"
                />
              </div>

              <label className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-2.5 text-amber-900">
                <input
                  type="checkbox"
                  checked={confirmed}
                  onChange={(e) => setConfirmed(e.target.checked)}
                  className="mt-0.5 rounded border-amber-400 text-teal-600"
                />
                <span>
                  I explicitly confirm this review decision for the <strong>simulated workflow only</strong> (no real
                  hospital orders or alerts will be sent).
                </span>
              </label>

              {actionError && (
                <div className="rounded-lg border border-red-200 bg-red-50 p-2.5 text-red-800">{actionError}</div>
              )}
              {actionSuccess && (
                <div className="space-y-2 rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-emerald-900">
                  <p>{actionSuccess}</p>
                  <Button size="sm" variant="outline" onClick={() => router.push("/tasks")}>
                    View Created Simulated Tasks →
                  </Button>
                </div>
              )}

              <div className="grid grid-cols-2 gap-2">
                <Button
                  disabled={!confirmed || reviewMutation.isPending}
                  onClick={() => reviewMutation.mutate("approve")}
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Approve Workflow
                </Button>
                <Button
                  variant="outline"
                  disabled={!confirmed || reviewMutation.isPending}
                  onClick={() => reviewMutation.mutate("request-data")}
                >
                  <HelpCircle className="h-3.5 w-3.5" /> Request Data
                </Button>
                <Button
                  variant="outline"
                  disabled={!confirmed || reviewMutation.isPending}
                  onClick={() => reviewMutation.mutate("modify")}
                >
                  Modify Notes
                </Button>
                <Button
                  variant="danger"
                  disabled={!confirmed || reviewMutation.isPending}
                  onClick={() => reviewMutation.mutate("reject")}
                >
                  <XCircle className="h-3.5 w-3.5" /> Reject Report
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      )}
    </div>
  );
}

export default function HumanReviewPage() {
  return (
    <Suspense fallback={<LoadingSkeleton rows={6} />}>
      <HumanReviewContent />
    </Suspense>
  );
}
