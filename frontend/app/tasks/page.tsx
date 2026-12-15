"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, CheckSquare } from "lucide-react";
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

export default function WorkflowTasksPage() {
  const queryClient = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["tasks", statusFilter],
    queryFn: () => api.listWorkflowTasks(statusFilter || undefined),
  });

  const completeMutation = useMutation({
    mutationFn: (taskId: string) => api.completeTask(taskId, "Completed by demo user in Workflow Tasks"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["audit"] });
      queryClient.invalidateQueries({ queryKey: ["system-status"] });
    },
  });

  const tasks = data?.items || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-clinical-navy">Simulated Workflow Tasks</h1>
          <p className="text-xs text-slate-500">
            Mock follow-up coordination tasks generated strictly after explicit human reviewer approval.
          </p>
        </div>
        <ProvenanceBadge kind="simulated" />
      </div>

      <Card>
        <CardContent className="flex items-center gap-3 p-3.5">
          <select
            aria-label="Filter Tasks Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-xs"
          >
            <option value="">All Tasks</option>
            <option value="pending">Pending</option>
            <option value="completed">Completed</option>
          </select>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <CheckSquare className="h-4 w-4 text-teal-600" />
            Task Queue ({tasks.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {isLoading ? (
            <LoadingSkeleton rows={4} />
          ) : tasks.length === 0 ? (
            <EmptyState
              title="No simulated tasks yet"
              description="Approve a report in the Human Review Hub to generate simulated workflow tasks."
            />
          ) : (
            tasks.map((task) => (
              <div
                key={task.task_id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-clinical-navy">{task.task_id}</span>
                    <PriorityBadge priority={task.priority} />
                    <StatusBadge status={task.status} />
                    <ProvenanceBadge kind="simulated" />
                  </div>
                  <p className="text-sm font-semibold text-slate-800">{task.title}</p>
                  <p className="text-xs text-slate-600">{task.description}</p>
                  <p className="text-[11px] text-slate-400">
                    Event:{" "}
                    <Link href={`/reports/${task.event_id}`} className="font-medium text-teal-700 hover:underline">
                      {task.event_id}
                    </Link>{" "}
                    • Patient: {task.patient_id} • Role: {task.assigned_role} • Category:{" "}
                    {formatLabel(task.task_category)} • Created: {formatDateTime(task.created_at)}
                  </p>
                  {task.completed_by && (
                    <p className="text-[11px] text-emerald-700">
                      Completed by {task.completed_by} at {formatDateTime(task.completed_at)}
                    </p>
                  )}
                </div>

                <div>
                  {task.status === "pending" ? (
                    <Button
                      size="sm"
                      onClick={() => completeMutation.mutate(task.task_id)}
                      disabled={completeMutation.isPending}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Mark Completed
                    </Button>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-700">
                      <CheckCircle2 className="h-4 w-4" /> Done
                    </span>
                  )}
                </div>
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
