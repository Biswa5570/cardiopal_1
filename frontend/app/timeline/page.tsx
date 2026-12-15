"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Clock } from "lucide-react";
import { api } from "@/services/api";
import { formatDateTime, formatLabel } from "@/lib/utils";
import { useAppStore } from "@/stores/appStore";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  LoadingSkeleton,
  ProvenanceBadge,
} from "@/components/ui/primitives";

export default function TimelinePage() {
  const { selectedPatientId, setSelectedPatientId } = useAppStore();
  const [category, setCategory] = useState("all");

  const { data: patientsData } = useQuery({
    queryKey: ["patients"],
    queryFn: () => api.listPatients(),
  });

  const patientId = selectedPatientId || patientsData?.items?.[0]?.patient_id || "PAT-1001";

  const { data: timelineData, isLoading } = useQuery({
    queryKey: ["patient-timeline", patientId, category],
    queryFn: () => api.getPatientTimeline(patientId, category),
    enabled: Boolean(patientId),
  });

  const categoryStyles: Record<string, string> = {
    cardiac_event: "border-red-500 bg-red-50/40",
    laboratory: "border-cyan-500 bg-cyan-50/40",
    medication: "border-amber-500 bg-amber-50/40",
    vitals: "border-teal-500 bg-teal-50/40",
    encounter: "border-slate-400 bg-slate-50/60",
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-clinical-navy">Chronological Patient Timeline</h1>
          <p className="text-xs text-slate-500">
            Unified longitudinal view of cardiac events, lab observations, medication changes, vitals, and encounters.
          </p>
        </div>
        <ProvenanceBadge kind="ehr" />
      </div>

      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 p-4">
          <select
            aria-label="Timeline Patient"
            value={patientId}
            onChange={(e) => setSelectedPatientId(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs font-medium"
          >
            {(patientsData?.items || []).map((p) => (
              <option key={p.patient_id} value={p.patient_id}>
                {p.patient_id} — {p.full_name}
              </option>
            ))}
          </select>

          <select
            aria-label="Timeline Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs"
          >
            <option value="all">All Categories</option>
            <option value="cardiac_event">Cardiac Events</option>
            <option value="laboratory">Laboratory Results</option>
            <option value="medication">Medications</option>
            <option value="vitals">Vital Signs</option>
            <option value="encounter">Encounters</option>
          </select>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Clock className="h-4 w-4 text-teal-600" />
            {timelineData?.patient_name || patientId}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {isLoading ? (
            <LoadingSkeleton rows={5} />
          ) : (
            <div className="space-y-3">
              {(timelineData?.items || []).map((item) => {
                const cat = String(item.category || "encounter");
                return (
                  <div
                    key={String(item.id)}
                    className={`rounded-r-lg border-l-4 p-3.5 text-xs ${categoryStyles[cat] || categoryStyles.encounter}`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-white px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-slate-600 shadow-sm">
                          {formatLabel(cat)}
                        </span>
                        <span className="font-semibold text-clinical-navy">{String(item.title)}</span>
                      </div>
                      <span className="text-[11px] text-slate-500">{formatDateTime(String(item.timestamp))}</span>
                    </div>
                    <p className="mt-1.5 text-slate-600">{String(item.detail)}</p>
                    {Boolean(item.event_id) && (
                      <div className="mt-2">
                        <Link href={`/events?event=${String(item.event_id)}`}>
                          <Button size="sm" variant="outline">
                            Inspect Event {String(item.event_id)}
                          </Button>
                        </Link>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
