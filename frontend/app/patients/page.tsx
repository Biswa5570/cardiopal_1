"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Search, Users } from "lucide-react";
import { api } from "@/services/api";
import { formatDateTime, formatLabel } from "@/lib/utils";
import { useAppStore } from "@/stores/appStore";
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
} from "@/components/ui/primitives";

export default function PatientsPage() {
  const { globalSearch } = useAppStore();
  const [search, setSearch] = useState(globalSearch);
  const [sortBy, setSortBy] = useState("patient_id");
  const [flagFilter, setFlagFilter] = useState("all");

  const { data, isLoading } = useQuery({
    queryKey: ["patients", search, sortBy],
    queryFn: () => api.listPatients({ search: search || undefined, sort_by: sortBy }),
  });

  const patients = (data?.items || []).filter((p) => {
    if (flagFilter === "flagged") return p.data_flags.length > 0;
    if (flagFilter === "clean") return p.data_flags.length === 0;
    return true;
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-clinical-navy">Synthetic Patient Directory</h1>
          <p className="text-xs text-slate-500">
            Fictional FHIR-inspired patient cohort with baseline telemetry, laboratory panels, and medication logs.
          </p>
        </div>
        <ProvenanceBadge kind="ehr" />
      </div>

      {/* Controls */}
      <Card>
        <CardContent className="flex flex-wrap items-center gap-3 p-4">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by patient ID, name, or condition..."
              className="h-9 w-full rounded-lg border border-slate-200 bg-slate-50 pl-9 pr-3 text-xs focus:border-teal-500 focus:bg-white focus:outline-none"
            />
          </div>
          <select
            aria-label="Sort Patients"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs"
          >
            <option value="patient_id">Sort by Patient ID</option>
            <option value="events_count">Sort by Event Count</option>
            <option value="age">Sort by Age</option>
          </select>
          <select
            aria-label="Filter Data Flags"
            value={flagFilter}
            onChange={(e) => setFlagFilter(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs"
          >
            <option value="all">All Patients</option>
            <option value="flagged">With EHR Data Flags</option>
            <option value="clean">No Data Flags</option>
          </select>
        </CardContent>
      </Card>

      {/* Directory Table */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Users className="h-4 w-4 text-teal-600" />
            Patients ({patients.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto p-0">
          {isLoading ? (
            <div className="p-5">
              <LoadingSkeleton rows={5} />
            </div>
          ) : patients.length === 0 ? (
            <div className="p-6">
              <EmptyState title="No synthetic patients found" description="Try clearing the search input or filter." />
            </div>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="px-4 py-3">Patient ID</th>
                  <th className="px-4 py-3">Fictional Name</th>
                  <th className="px-4 py-3">Age / Sex</th>
                  <th className="px-4 py-3">Primary Medical History</th>
                  <th className="px-4 py-3">Latest Event</th>
                  <th className="px-4 py-3">Events</th>
                  <th className="px-4 py-3">Updated</th>
                  <th className="px-4 py-3 text-right">Profile</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {patients.map((p) => (
                  <tr key={p.patient_id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono font-semibold text-clinical-navy">{p.patient_id}</td>
                    <td className="px-4 py-3">
                      <p className="font-semibold text-slate-800">{p.full_name}</p>
                      <p className="text-[11px] text-slate-400">MRN: {p.mrn}</p>
                    </td>
                    <td className="px-4 py-3 text-slate-600">
                      {p.age}y / {p.sex}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-slate-700">{p.primary_condition}</p>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {p.comorbidities.slice(0, 2).map((c) => (
                          <span key={c} className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-600">
                            {c}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      {p.latest_event ? (
                        <div className="space-y-1">
                          <div className="flex items-center gap-1.5">
                            <span className="font-mono font-medium">{p.latest_event.event_id}</span>
                            <PriorityBadge priority={p.latest_event.priority} />
                          </div>
                          <p className="text-[11px] text-slate-500">{formatLabel(p.latest_event.event_type)}</p>
                        </div>
                      ) : (
                        <span className="text-slate-400">None</span>
                      )}
                    </td>
                    <td className="px-4 py-3 font-semibold text-clinical-navy">{p.events_count}</td>
                    <td className="px-4 py-3 text-[11px] text-slate-500">{formatDateTime(p.updated_at)}</td>
                    <td className="px-4 py-3 text-right">
                      <Link href={`/patients/${p.patient_id}`}>
                        <Button size="sm" variant="outline">
                          Open <ArrowRight className="h-3.5 w-3.5" />
                        </Button>
                      </Link>
                    </td>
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
