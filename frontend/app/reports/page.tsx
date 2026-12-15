"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Download, FileText } from "lucide-react";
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

export default function ReportsLibraryPage() {
  const [statusFilter, setStatusFilter] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["reports", statusFilter],
    queryFn: () => api.listReports({ review_status: statusFilter || undefined }),
  });

  const reports = data?.items || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-clinical-navy">Clinical SBAR Reports</h1>
          <p className="text-xs text-slate-500">
            AI-synthesized, source-attributed SBAR reports awaiting or cleared by human clinical review.
          </p>
        </div>
        <ProvenanceBadge kind="ai" />
      </div>

      <Card>
        <CardContent className="flex items-center gap-3 p-3.5">
          <select
            aria-label="Filter Report Review Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs"
          >
            <option value="">All Review Statuses</option>
            <option value="pending_review">Pending Review</option>
            <option value="approved">Approved</option>
            <option value="rejected">Rejected</option>
            <option value="data_requested">Data Requested</option>
            <option value="modified">Modified</option>
          </select>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileText className="h-4 w-4 text-teal-600" />
            Generated Reports ({reports.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {isLoading ? (
            <LoadingSkeleton rows={4} />
          ) : reports.length === 0 ? (
            <EmptyState
              title="No SBAR reports found"
              description="Run the multi-agent AI workflow on any event in Live Event Monitor to generate a report."
            />
          ) : (
            reports.map((r) => (
              <div
                key={r.report_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4 hover:border-teal-300"
              >
                <div className="max-w-3xl space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-clinical-navy">{r.report_id}</span>
                    <span className="text-xs font-semibold text-slate-600">
                      {r.event_id} • {r.patient_name} ({r.patient_id})
                    </span>
                    <PriorityBadge priority={r.priority} />
                    <StatusBadge status={r.review_status} />
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-700">
                      Validation: {r.validation_status}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600">{r.concise_summary}</p>
                  <p className="text-[11px] text-slate-400">
                    {formatLabel(r.event_type)} • Generated {formatDateTime(r.created_at)}
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <a href={api.getReportPdfUrl(r.event_id)} target="_blank" rel="noreferrer">
                    <Button size="sm" variant="outline">
                      <Download className="h-3.5 w-3.5" /> PDF
                    </Button>
                  </a>
                  <Link href={`/reports/${r.event_id}`}>
                    <Button size="sm">Open Report</Button>
                  </Link>
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
