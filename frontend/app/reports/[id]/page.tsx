"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, Check, Copy, Download, Printer } from "lucide-react";
import { api } from "@/services/api";
import { formatDateTime, formatLabel } from "@/lib/utils";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  LoadingSkeleton,
  ProvenanceBadge,
  StatusBadge,
} from "@/components/ui/primitives";

export default function DetailedReportPage() {
  const params = useParams<{ id: string }>();
  const eventId = params.id;
  const [copied, setCopied] = useState(false);

  const { data: report, isLoading, error } = useQuery({
    queryKey: ["event-report", eventId],
    queryFn: () => api.getEventReport(eventId),
  });

  if (isLoading) return <LoadingSkeleton rows={8} />;

  if (error || !report) {
    return (
      <Card>
        <CardContent className="space-y-3 p-6 text-xs">
          <p className="font-semibold text-red-700">SBAR report not yet generated for {eventId}.</p>
          <Link href={`/events?event=${eventId}`}>
            <Button size="sm">Go to Event &amp; Run AI Workflow</Button>
          </Link>
        </CardContent>
      </Card>
    );
  }

  const r = report as Record<string, any>;

  const handleCopySummary = async () => {
    await navigator.clipboard.writeText(
      `CardioPal SBAR (${r.report_id} / ${r.event_id})\n${r.concise_summary}\n\n${r.disclaimer}`
    );
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="space-y-5">
      {/* Header & Actions */}
      <div className="flex flex-wrap items-center justify-between gap-3 no-print">
        <div className="flex items-center gap-3">
          <Link href="/reports">
            <Button size="sm" variant="outline">
              <ArrowLeft className="h-3.5 w-3.5" /> Back
            </Button>
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold text-clinical-navy">{r.report_id}</h1>
              <StatusBadge status={r.review_status} />
              <ProvenanceBadge kind="ai" />
            </div>
            <p className="text-xs text-slate-500">
              Event {r.event_id} • Patient {r.patient_name} ({r.patient_id})
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={handleCopySummary}>
            {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? "Copied" : "Copy Summary"}
          </Button>
          <Button size="sm" variant="outline" onClick={() => window.print()}>
            <Printer className="h-3.5 w-3.5" /> Print
          </Button>
          <a href={api.getReportPdfUrl(r.event_id)} target="_blank" rel="noreferrer">
            <Button size="sm" variant="secondary">
              <Download className="h-3.5 w-3.5" /> Export PDF
            </Button>
          </a>
          <Link href={`/review?event=${r.event_id}`}>
            <Button size="sm">Open in Human Review Hub</Button>
          </Link>
        </div>
      </div>

      {/* Mandatory Disclaimer */}
      <div className="rounded-xl border border-red-200 bg-red-50 p-3.5 text-xs text-red-900">
        <div className="flex items-start gap-2">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-600" />
          <p className="font-medium">{r.disclaimer}</p>
        </div>
      </div>

      {/* 1. Event Overview & Summary */}
      <Card>
        <CardHeader>
          <CardTitle>1. Event Overview &amp; Executive SBAR Summary</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3 text-xs">
          <p className="rounded-lg bg-slate-50 p-3 font-medium text-clinical-navy">{r.concise_summary}</p>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <div>
              <span className="text-slate-400">Type:</span>{" "}
              <span className="font-semibold">{formatLabel(r.event_overview?.event_type)}</span>
            </div>
            <div>
              <span className="text-slate-400">HR:</span>{" "}
              <span className="font-semibold">{r.event_overview?.heart_rate ?? "N/A"} bpm</span>
            </div>
            <div>
              <span className="text-slate-400">BP:</span>{" "}
              <span className="font-semibold">{r.event_overview?.bp ?? "N/A"}</span>
            </div>
            <div>
              <span className="text-slate-400">SpO2:</span>{" "}
              <span className="font-semibold">{r.event_overview?.spo2 ?? "N/A"}%</span>
            </div>
            <div>
              <span className="text-slate-400">Signal:</span>{" "}
              <span className="font-semibold">{r.event_overview?.signal_quality}</span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 2-5. SBAR Core Sections */}
      <div className="grid gap-5 md:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>2. Situation</CardTitle>
            <ProvenanceBadge kind="ai" />
          </CardHeader>
          <CardContent className="space-y-1.5 text-xs">
            <p><strong>Patient:</strong> {r.situation?.patient_label}</p>
            <p><strong>Classification:</strong> {formatLabel(r.situation?.event_classification)}</p>
            <p><strong>Priority:</strong> {String(r.situation?.assigned_priority).toUpperCase()}</p>
            <p><strong>Received:</strong> {formatDateTime(r.situation?.received_at)}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>3. Background (Mock EHR)</CardTitle>
            <ProvenanceBadge kind="ehr" />
          </CardHeader>
          <CardContent className="space-y-1.5 text-xs">
            <p><strong>Primary Condition:</strong> {r.background?.primary_condition}</p>
            <p><strong>Comorbidities:</strong> {(r.background?.comorbidities || []).join(", ") || "None"}</p>
            <p><strong>Prior ECG:</strong> {r.background?.previous_ecg || "Unavailable"}</p>
            <p>
              <strong>Medications:</strong>{" "}
              {(r.background?.current_medications || [])
                .map((m: any) => `${m.medication_name} ${m.dosage_display} (${m.status})`)
                .join("; ") || "None"}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>4. Assessment</CardTitle>
            <ProvenanceBadge kind="ai" />
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <p><strong>Validation Status:</strong> {r.assessment?.validation_status}</p>
            <p><strong>Model Classification Confidence:</strong> {r.assessment?.confidence ?? "N/A"}</p>
            <ul className="list-disc space-y-1 pl-4 text-slate-700">
              {(r.assessment?.telemetry_observations || []).map((o: string, i: number) => (
                <li key={i}>{o}</li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>5. Review Items (Non-Prescriptive)</CardTitle>
            <ProvenanceBadge kind="simulated" />
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <ul className="list-disc space-y-1 pl-4 text-slate-700">
              {(r.recommendation?.items_requiring_clinical_review || []).map((item: string, i: number) => (
                <li key={i}>{item}</li>
              ))}
            </ul>
            <p className="rounded bg-amber-50 p-2 text-amber-900">
              {r.recommendation?.non_prescriptive_notice}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* 6-11. Telemetry, EHR, Guidelines, Drug Safety, Validation, Data Gaps */}
      <div className="grid gap-5 md:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>6. Telemetry &amp; 7. EHR Findings</CardTitle>
            <ProvenanceBadge kind="ehr" />
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <p><strong>Baseline HR Comparison:</strong> {JSON.stringify(r.telemetry_findings?.baseline_comparison || {})}</p>
            <p><strong>FHIR Bundle Summary:</strong> {JSON.stringify(r.ehr_findings?.fhir_bundle_summary || {})}</p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>8. Guideline References &amp; 9. Drug Safety Flags</CardTitle>
            <ProvenanceBadge kind="reference" />
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {(r.drug_safety_flags || []).length === 0 ? (
              <p className="text-slate-500">No mock medication interaction flags triggered.</p>
            ) : (
              (r.drug_safety_flags || []).map((f: any, i: number) => (
                <div key={i} className="rounded border border-amber-200 bg-amber-50 p-2 text-amber-900">
                  <strong>{f.flag_id} ({f.severity}):</strong> {f.description}
                </div>
              ))
            )}
            {(r.guideline_references || []).map((g: any, i: number) => (
              <div key={i} className="rounded border border-slate-200 p-2">
                <p className="font-semibold text-clinical-navy">[{g.ref_code}] {g.title}</p>
                <p className="mt-1 text-slate-600">{g.excerpt}</p>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>10. Validation Results</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <p><strong>Status:</strong> {r.validation_results?.validation_status}</p>
            {(r.validation_results?.checks_passed || []).map((c: string, i: number) => (
              <p key={i} className="text-emerald-700">✓ {c}</p>
            ))}
            {(r.validation_results?.discrepancies || []).map((d: any, i: number) => (
              <p key={i} className="text-red-700">⚠ {d.type}: {d.detail}</p>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>11. Identified Data Gaps</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1.5 text-xs">
            {(r.data_gaps || []).length === 0 ? (
              <p className="text-slate-500">No missing records or telemetry gaps identified.</p>
            ) : (
              (r.data_gaps || []).map((g: string, i: number) => (
                <p key={i} className="rounded border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-slate-700">
                  • {g}
                </p>
              ))
            )}
          </CardContent>
        </Card>
      </div>

      {/* 12-14. Agent Execution, Sources, Human Review Record */}
      <div className="grid gap-5 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle>12. Agent Execution Summary</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1.5 text-xs">
            {(r.agent_execution_summary || []).map((ex: any, i: number) => (
              <div key={i} className="flex items-center justify-between">
                <span>{formatLabel(ex.agent_name)}</span>
                <span className="text-slate-500">{ex.status} ({ex.duration_ms ?? 0}ms)</span>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>13. Source References</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1.5 text-xs">
            {(r.source_references || []).map((s: any, i: number) => (
              <div key={i}>
                <a href={s.url} target="_blank" rel="noreferrer" className="font-medium text-teal-700 hover:underline">
                  {s.title}
                </a>
                <p className="text-[11px] text-slate-400">
                  {s.source_organization} • {s.publication_date} (v{s.version})
                </p>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>14. Human Review Record</CardTitle>
            <ProvenanceBadge kind="human" />
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {(r.human_review_records || []).length === 0 ? (
              <p className="text-amber-700">Awaiting mandatory human review sign-off.</p>
            ) : (
              (r.human_review_records || []).map((hr: any, i: number) => (
                <div key={i} className="rounded border border-emerald-200 bg-emerald-50/50 p-2">
                  <p className="font-semibold text-emerald-900">
                    {formatLabel(hr.decision)} by {hr.reviewer_name}
                  </p>
                  <p className="mt-0.5 text-slate-700">{hr.comments}</p>
                  <p className="mt-0.5 text-[10px] text-slate-400">{formatDateTime(hr.decided_at)}</p>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
