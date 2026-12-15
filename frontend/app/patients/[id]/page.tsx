"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowLeft, AlertCircle } from "lucide-react";
import { api } from "@/services/api";
import { formatDateTime, formatLabel } from "@/lib/utils";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  LoadingSkeleton,
  PriorityBadge,
  ProvenanceBadge,
  StatusBadge,
} from "@/components/ui/primitives";

const TABS = [
  "Overview",
  "Medical History",
  "Medications",
  "Laboratory Results",
  "Vital Signs",
  "Cardiac Events",
  "Timeline",
] as const;

export default function PatientDetailPage() {
  const params = useParams<{ id: string }>();
  const patientId = params.id;
  const [activeTab, setActiveTab] = useState<(typeof TABS)[number]>("Overview");

  const { data, isLoading } = useQuery({
    queryKey: ["patient-detail", patientId],
    queryFn: () => api.getPatientDetail(patientId),
  });

  const { data: timelineData } = useQuery({
    queryKey: ["patient-timeline", patientId],
    queryFn: () => api.getPatientTimeline(patientId),
  });

  if (isLoading || !data) {
    return <LoadingSkeleton rows={6} />;
  }

  const patient = data.patient as Record<string, unknown>;
  const allergies = (data.allergies || []) as Record<string, unknown>[];
  const medications = (data.medications || []) as Record<string, unknown>[];
  const labs = (data.labs || []) as Record<string, unknown>[];
  const vitals = (data.vitals || []) as Record<string, unknown>[];
  const events = (data.cardiac_events || []) as Record<string, unknown>[];
  const medicalHistory = (patient.medical_history || []) as Record<string, unknown>[];
  const comorbidities = (patient.comorbidities || []) as string[];

  const vitalsChart = [...vitals].reverse().map((v) => ({
    time: new Date(String(v.recorded_at)).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    hr: Number(v.heart_rate),
    sbp: Number(v.bp_systolic),
    spo2: Number(v.spo2),
  }));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link href="/patients">
            <Button size="sm" variant="outline">
              <ArrowLeft className="h-3.5 w-3.5" /> Back
            </Button>
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl font-bold text-clinical-navy">{String(patient.full_name)}</h1>
              <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold">
                {String(patient.patient_id)}
              </span>
              <ProvenanceBadge kind="ehr" />
            </div>
            <p className="text-xs text-slate-500">
              {String(patient.age)} yrs • {String(patient.sex)} • MRN: {String(patient.mrn)} •{" "}
              {String(patient.primary_condition)}
            </p>
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2">
        {TABS.map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setActiveTab(tab)}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              activeTab === tab
                ? "bg-teal-600 text-white"
                : "bg-white text-slate-600 hover:bg-slate-100"
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeTab === "Overview" && (
        <div className="grid gap-5 md:grid-cols-3">
          <Card>
            <CardHeader>
              <CardTitle>Baseline Telemetry Profile</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              <p>
                <span className="text-slate-500">Baseline HR:</span>{" "}
                <span className="font-semibold">{String(patient.baseline_hr)} bpm</span>
              </p>
              <p>
                <span className="text-slate-500">Baseline BP:</span>{" "}
                <span className="font-semibold">
                  {String(patient.baseline_bp_systolic)}/{String(patient.baseline_bp_diastolic)} mmHg
                </span>
              </p>
              <p>
                <span className="text-slate-500">Baseline SpO2:</span>{" "}
                <span className="font-semibold">{String(patient.baseline_spo2)}%</span>
              </p>
              <p>
                <span className="text-slate-500">Baseline QTc:</span>{" "}
                <span className="font-semibold">{String(patient.baseline_qtc_ms ?? "N/A")} ms</span>
              </p>
              <p className="pt-2 text-slate-600">{String(patient.previous_ecg_summary || "No prior ECG summary.")}</p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Comorbidities & Allergies</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="flex flex-wrap gap-1.5">
                {comorbidities.map((c) => (
                  <span key={c} className="rounded-full bg-slate-100 px-2.5 py-1 font-medium text-slate-700">
                    {c}
                  </span>
                ))}
              </div>
              <div className="border-t border-slate-100 pt-2">
                <p className="mb-1.5 font-semibold text-slate-700">Allergies (AllergyIntolerance)</p>
                {allergies.length === 0 ? (
                  <p className="text-slate-400">No known allergies documented.</p>
                ) : (
                  allergies.map((a) => (
                    <div key={String(a.id)} className="rounded border border-red-200 bg-red-50/50 p-2 text-red-900">
                      <span className="font-semibold">{String(a.substance)}</span> — {String(a.reaction)} (
                      {String(a.severity)})
                    </div>
                  ))
                )}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Recent Events & Data Flags</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {(patient.data_flags as string[])?.length > 0 && (
                <div className="rounded border border-amber-200 bg-amber-50 p-2 text-amber-800">
                  <p className="flex items-center gap-1 font-semibold">
                    <AlertCircle className="h-3.5 w-3.5" /> EHR Flags
                  </p>
                  <p className="mt-0.5">{(patient.data_flags as string[]).join(", ")}</p>
                </div>
              )}
              {events.slice(0, 3).map((ev) => (
                <Link
                  key={String(ev.event_id)}
                  href={`/events?event=${String(ev.event_id)}`}
                  className="block rounded border border-slate-100 p-2 hover:border-teal-300"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold">{String(ev.event_id)}</span>
                    <PriorityBadge priority={String(ev.priority)} />
                  </div>
                  <p className="mt-1 text-slate-600">{formatLabel(String(ev.event_type))}</p>
                </Link>
              ))}
            </CardContent>
          </Card>
        </div>
      )}

      {activeTab === "Medical History" && (
        <Card>
          <CardHeader>
            <CardTitle>Medical History & Conditions</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {medicalHistory.map((h, i) => (
              <div key={i} className="flex items-center justify-between rounded-lg border border-slate-100 p-3">
                <div>
                  <p className="font-semibold text-clinical-navy">{String(h.condition)}</p>
                  <p className="text-slate-500">Onset / Year: {String(h.year)}</p>
                </div>
                <StatusBadge status={String(h.status)} />
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {activeTab === "Medications" && (
        <Card>
          <CardHeader>
            <CardTitle>Medication Statements (Mock EHR)</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto p-0">
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Medication</th>
                  <th className="px-4 py-2.5">Class</th>
                  <th className="px-4 py-2.5">Dosage</th>
                  <th className="px-4 py-2.5">Frequency</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {medications.map((m) => (
                  <tr key={String(m.id)}>
                    <td className="px-4 py-2.5 font-semibold text-clinical-navy">{String(m.medication_name)}</td>
                    <td className="px-4 py-2.5 text-slate-600">{String(m.drug_class)}</td>
                    <td className="px-4 py-2.5">{String(m.dosage_display)}</td>
                    <td className="px-4 py-2.5">{String(m.frequency)}</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={m.status === "conflicting" ? "failed" : "completed"} />
                      <span className="ml-1 text-[11px] text-slate-500">({String(m.status)})</span>
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">{String(m.notes || "—")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {activeTab === "Laboratory Results" && (
        <Card>
          <CardHeader>
            <CardTitle>Laboratory Observations (Electrolytes & Renal)</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto p-0">
            <table className="w-full text-left text-xs">
              <thead className="border-b bg-slate-50 text-[11px] uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Test</th>
                  <th className="px-4 py-2.5">Value</th>
                  <th className="px-4 py-2.5">Reference Range</th>
                  <th className="px-4 py-2.5">Flag</th>
                  <th className="px-4 py-2.5">Collected</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {labs.map((l) => (
                  <tr key={String(l.id)}>
                    <td className="px-4 py-2.5 font-semibold text-clinical-navy">
                      {String(l.test_name)} ({String(l.test_code)})
                    </td>
                    <td className="px-4 py-2.5 font-mono font-bold">
                      {String(l.value ?? "Unavailable")} {String(l.unit)}
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">{String(l.reference_range)}</td>
                    <td className="px-4 py-2.5">
                      <PriorityBadge
                        priority={
                          l.abnormal_flag === "critical"
                            ? "critical"
                            : l.abnormal_flag === "high" || l.abnormal_flag === "low"
                              ? "high"
                              : "low"
                        }
                      />
                    </td>
                    <td className="px-4 py-2.5 text-slate-500">{formatDateTime(String(l.collected_at))}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {activeTab === "Vital Signs" && (
        <Card>
          <CardHeader>
            <CardTitle>Vital Signs Trend (HR, Systolic BP, SpO2)</CardTitle>
          </CardHeader>
          <CardContent className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={vitalsChart}>
                <CartesianGrid stroke="#E2E8F0" strokeDasharray="3 3" />
                <XAxis dataKey="time" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Line type="monotone" dataKey="hr" name="Heart Rate (bpm)" stroke="#0D9488" strokeWidth={2} />
                <Line type="monotone" dataKey="sbp" name="Systolic BP (mmHg)" stroke="#0F2942" strokeWidth={2} />
                <Line type="monotone" dataKey="spo2" name="SpO2 (%)" stroke="#0891B2" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      )}

      {activeTab === "Cardiac Events" && (
        <Card>
          <CardHeader>
            <CardTitle>Cardiac Event History</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {events.map((ev) => (
              <div key={String(ev.event_id)} className="flex items-center justify-between rounded-lg border border-slate-200 p-3 text-xs">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-bold text-clinical-navy">{String(ev.event_id)}</span>
                    <PriorityBadge priority={String(ev.priority)} />
                    <StatusBadge status={String(ev.workflow_status)} />
                  </div>
                  <p className="mt-1 text-slate-600">
                    {formatLabel(String(ev.event_type))} • HR: {String(ev.heart_rate ?? "N/A")} bpm •{" "}
                    {formatDateTime(String(ev.event_timestamp))}
                  </p>
                </div>
                <Link href={`/events?event=${String(ev.event_id)}`}>
                  <Button size="sm" variant="outline">
                    Open Event
                  </Button>
                </Link>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {activeTab === "Timeline" && (
        <Card>
          <CardHeader>
            <CardTitle>Chronological Patient Timeline</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {(timelineData?.items || []).map((item) => (
              <div key={String(item.id)} className="border-l-2 border-teal-500 pl-4 pb-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-clinical-navy">{String(item.title)}</span>
                  <span className="text-[11px] text-slate-400">{formatDateTime(String(item.timestamp))}</span>
                </div>
                <p className="mt-0.5 text-slate-600">{String(item.detail)}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
