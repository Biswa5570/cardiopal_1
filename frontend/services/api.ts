import { useAppStore } from "@/stores/appStore";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export const WS_BASE =
  process.env.NEXT_PUBLIC_WS_URL || API_BASE.replace(/^http/, "ws");

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const demoUserKey = useAppStore.getState().demoUserKey;
  const headers = new Headers(options.headers);
  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  headers.set("X-Demo-User", demoUserKey);

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `API Error (${res.status})`;
    try {
      const errBody = await res.json();
      message = errBody.detail || errBody.message || message;
    } catch {
      // ignore parse failure
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => apiFetch<Record<string, unknown>>("/api/health"),
  getSystemStatus: () => apiFetch<import("@/types").SystemStatus>("/api/system/status"),
  getAuthMe: () => apiFetch<Record<string, unknown>>("/api/auth/me"),
  getMcpTools: () => apiFetch<{ tools: { name: string; description: string }[] }>("/api/mcp/tools"),

  // Patients
  listPatients: (params?: { search?: string; sort_by?: string }) => {
    const sp = new URLSearchParams();
    if (params?.search) sp.set("search", params.search);
    if (params?.sort_by) sp.set("sort_by", params.sort_by);
    const qs = sp.toString();
    return apiFetch<{ items: import("@/types").PatientSummary[]; meta: { total: number } }>(
      `/api/patients${qs ? `?${qs}` : ""}`
    );
  },
  getPatientDetail: (patientId: string) => apiFetch<Record<string, unknown>>(`/api/patients/${patientId}`),
  getPatientTimeline: (patientId: string, category?: string) => {
    const qs = category && category !== "all" ? `?category=${encodeURIComponent(category)}` : "";
    return apiFetch<{ patient_id: string; patient_name: string; items: Record<string, unknown>[] }>(
      `/api/patients/${patientId}/timeline${qs}`
    );
  },

  // Events
  listEvents: (params?: {
    patient_id?: string;
    event_type?: string;
    priority?: string;
    workflow_status?: string;
    limit?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params?.patient_id) sp.set("patient_id", params.patient_id);
    if (params?.event_type) sp.set("event_type", params.event_type);
    if (params?.priority) sp.set("priority", params.priority);
    if (params?.workflow_status) sp.set("workflow_status", params.workflow_status);
    if (params?.limit) sp.set("limit", String(params.limit));
    const qs = sp.toString();
    return apiFetch<{ items: import("@/types").CardiacEventItem[]; meta: { total: number } }>(
      `/api/events${qs ? `?${qs}` : ""}`
    );
  },
  getEventDetail: (eventId: string, preset?: string) => {
    const qs = preset ? `?preset=${encodeURIComponent(preset)}` : "";
    return apiFetch<{
      event: import("@/types").CardiacEventItem;
      patient_baseline: Record<string, unknown>;
      waveform: import("@/types").WaveformData;
      available_presets: { id: string; label: string }[];
    }>(`/api/events/${eventId}${qs}`);
  },
  createEvent: (body: Record<string, unknown>) =>
    apiFetch<{ event_id: string; patient_id: string; workflow_status: string }>("/api/events", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  analyzeEvent: (eventId: string, body?: { simulate_agent_failure?: string | null; force_rerun?: boolean }) =>
    apiFetch<Record<string, unknown>>(`/api/events/${eventId}/analyze`, {
      method: "POST",
      body: JSON.stringify(body || {}),
    }),
  getEventAnalysis: (eventId: string) => apiFetch<Record<string, unknown>>(`/api/events/${eventId}/analysis`),

  // Agents
  getAgentsStatus: () => apiFetch<{ agents: Record<string, unknown>[] }>("/api/agents/status"),
  getEventAgentTrace: (eventId: string) =>
    apiFetch<{
      event_id: string;
      patient_id: string;
      workflow_status: string;
      nodes: import("@/types").AgentNodeTrace[];
      trace: import("@/types").AuditLogItem[];
    }>(`/api/events/${eventId}/agent-trace`),

  // Reports
  listReports: (params?: { review_status?: string }) => {
    const qs = params?.review_status ? `?review_status=${encodeURIComponent(params.review_status)}` : "";
    return apiFetch<{ items: import("@/types").ReportListItem[]; total: number }>(`/api/reports${qs}`);
  },
  getEventReport: (eventId: string) => apiFetch<Record<string, unknown>>(`/api/events/${eventId}/report`),
  getReportPdfUrl: (eventId: string) => `${API_BASE}/api/events/${eventId}/report/pdf`,

  // Human Review
  submitReview: (
    eventId: string,
    action: "approve" | "reject" | "modify" | "request-data",
    body: {
      comments: string;
      checklist: Record<string, boolean>;
      confirmed: boolean;
      modified_notes?: string;
    }
  ) =>
    apiFetch<Record<string, unknown>>(`/api/events/${eventId}/review/${action}`, {
      method: "POST",
      body: JSON.stringify(body),
    }),

  // Tasks & Simulation
  listWorkflowTasks: (status?: string) => {
    const qs = status ? `?status=${encodeURIComponent(status)}` : "";
    return apiFetch<{ items: import("@/types").WorkflowTaskItem[]; total: number }>(`/api/workflow/tasks${qs}`);
  },
  completeTask: (taskId: string, notes?: string) =>
    apiFetch<Record<string, unknown>>(`/api/workflow/tasks/${taskId}/complete`, {
      method: "POST",
      body: JSON.stringify({ notes }),
    }),
  startSimulation: () => apiFetch<Record<string, unknown>>("/api/simulation/start", { method: "POST" }),
  stopSimulation: () => apiFetch<Record<string, unknown>>("/api/simulation/stop", { method: "POST" }),
  generateSimEvent: (body?: { patient_id?: string; scenario?: string; auto_analyze?: boolean }) =>
    apiFetch<{ generated: { event_id: string; patient_id: string }; analysis?: unknown }>(
      "/api/simulation/generate-event",
      {
        method: "POST",
        body: JSON.stringify(body || {}),
      }
    ),

  // Audit
  listAuditLogs: (params?: { event_id?: string; agent_name?: string; status?: string }) => {
    const sp = new URLSearchParams();
    if (params?.event_id) sp.set("event_id", params.event_id);
    if (params?.agent_name) sp.set("agent_name", params.agent_name);
    if (params?.status) sp.set("status", params.status);
    const qs = sp.toString();
    return apiFetch<{
      items: import("@/types").AuditLogItem[];
      meta: { total: number };
      observability: Record<string, unknown>;
    }>(`/api/audit${qs ? `?${qs}` : ""}`);
  },
};
