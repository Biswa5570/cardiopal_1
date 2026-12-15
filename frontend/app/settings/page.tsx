"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Settings, ShieldCheck } from "lucide-react";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  LoadingSkeleton,
  StatusBadge,
} from "@/components/ui/primitives";

export default function SettingsPage() {
  const { demoUserKey, setDemoUserKey, compactDensity, setCompactDensity } = useAppStore();

  const { data: sysStatus, isLoading } = useQuery({
    queryKey: ["system-status"],
    queryFn: api.getSystemStatus,
  });

  const { data: authData } = useQuery({
    queryKey: ["auth-me", demoUserKey],
    queryFn: api.getAuthMe,
  });

  const { data: mcpData } = useQuery({
    queryKey: ["mcp-tools"],
    queryFn: api.getMcpTools,
  });

  if (isLoading || !sysStatus) {
    return <LoadingSkeleton rows={6} />;
  }

  const user = (authData?.user || {}) as Record<string, string>;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-bold text-clinical-navy">System Settings &amp; Integration Status</h1>
        <p className="text-xs text-slate-500">
          Transparent inventory of active local integrations, mocked EHR/simulation services, and demo RBAC roles.
        </p>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Settings className="h-4 w-4 text-teal-600" />
              Integration Transparency Matrix
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
              <div>
                <p className="font-semibold text-clinical-navy">LLM Provider ({sysStatus.integrations.llm_provider.name})</p>
                <p className="text-slate-500">Model: {sysStatus.integrations.llm_provider.model}</p>
              </div>
              <span className="rounded bg-slate-100 px-2 py-1 font-medium text-slate-700">
                {sysStatus.integrations.llm_provider.mode_label}
              </span>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
              <div>
                <p className="font-semibold text-clinical-navy">Database Engine</p>
                <p className="text-slate-500">Active dialect: {sysStatus.integrations.database.dialect}</p>
              </div>
              <StatusBadge status="completed" />
            </div>

            <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
              <div>
                <p className="font-semibold text-clinical-navy">FHIR EHR Service</p>
                <p className="text-slate-500">Synthetic in-database FHIR-inspired resources</p>
              </div>
              <span className="rounded bg-amber-50 px-2 py-1 font-medium text-amber-800">Mocked Synthetic</span>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
              <div>
                <p className="font-semibold text-clinical-navy">Hospital CPOE &amp; Clinical Alerts</p>
                <p className="text-slate-500">Blocked by safety boundary</p>
              </div>
              <span className="rounded bg-red-50 px-2 py-1 font-medium text-red-800">Disabled (Simulation Only)</span>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
              <div>
                <p className="font-semibold text-clinical-navy">Observability (LangSmith / Langfuse)</p>
                <p className="text-slate-500">
                  LangSmith: {sysStatus.integrations.observability.langsmith} | Langfuse:{" "}
                  {sysStatus.integrations.observability.langfuse}
                </p>
              </div>
              <span className="rounded bg-slate-100 px-2 py-1 font-medium text-slate-600">Optional</span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-teal-600" />
              Demo User Profile &amp; Preferences
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4 text-xs">
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <p><strong>Signed in Demo User:</strong> {user.display_name || demoUserKey}</p>
              <p><strong>Role:</strong> {user.role || "Reviewer"}</p>
              <p><strong>Department:</strong> {user.department || "Clinical Quality & Review"}</p>
            </div>

            <div>
              <label className="mb-1 block font-semibold text-clinical-navy" htmlFor="settings-role">
                Switch Demo RBAC Role
              </label>
              <select
                id="settings-role"
                value={demoUserKey}
                onChange={(e) => setDemoUserKey(e.target.value as any)}
                className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-xs"
              >
                <option value="admin">Administrator (Full Demo Access)</option>
                <option value="clinician">Clinician Demo User (Simulate, Analyze, Review)</option>
                <option value="reviewer">Reviewer (Analyze, Review, Complete Tasks)</option>
                <option value="observer">Read-only Observer (View Only)</option>
              </select>
            </div>

            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={compactDensity}
                onChange={(e) => setCompactDensity(e.target.checked)}
                className="rounded border-slate-300 text-teal-600"
              />
              <span>Prefer compact table density</span>
            </label>

            <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-900">
              {sysStatus.disclaimer}
            </div>
          </CardContent>
        </Card>
      </div>

      {/* MCP Tool Registry */}
      <Card>
        <CardHeader>
          <CardTitle>MCP-Compatible Clinical Tool Adapter ({mcpData?.tools?.length ?? 0} Registered Tools)</CardTitle>
        </CardHeader>
        <CardContent className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3 text-xs">
          {(mcpData?.tools || []).map((t) => (
            <div key={t.name} className="rounded-lg border border-slate-200 p-3">
              <p className="font-mono font-semibold text-clinical-navy">{t.name}</p>
              <p className="mt-1 text-slate-500">{t.description}</p>
            </div>
          ))}
        </CardContent>
      </Card>
    </div>
  );
}
