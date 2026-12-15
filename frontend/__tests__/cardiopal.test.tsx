import React from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import DashboardPage from "@/app/dashboard/page";
import PatientsPage from "@/app/patients/page";
import HumanReviewPage from "@/app/review/page";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
  useParams: () => ({ id: "EVT-2001" }),
}));

vi.mock("@/services/api", () => ({
  api: {
    getSystemStatus: vi.fn().mockResolvedValue({
      app_name: "CardioPal",
      simulation_mode: true,
      simulation_feed_running: false,
      integrations: {
        llm_provider: { name: "openai", model: "deterministic-demo-engine", status: "mocked", mode_label: "Demo AI Mode" },
        database: { dialect: "sqlite", status: "real_local" },
        ehr_service: { status: "mocked" },
        cpoe_hospital_alerts: { status: "disabled" },
        observability: { langsmith: "optional", langfuse: "optional" },
        redis: { status: "in_memory" },
      },
      metrics: { total_patients: 8, total_events: 15, awaiting_review: 2, reports_generated: 3, pending_tasks: 3 },
      disclaimer: "Simulation Only",
    }),
    listEvents: vi.fn().mockResolvedValue({
      items: [
        {
          event_id: "EVT-2001",
          patient_id: "PAT-1001",
          event_type: "tachycardia_alert",
          priority: "high",
          workflow_status: "awaiting_review",
          heart_rate: 134,
          event_timestamp: "2026-12-15T10:00:00Z",
        },
      ],
      meta: { total: 1 },
    }),
    getAgentsStatus: vi.fn().mockResolvedValue({
      agents: [{ agent_name: "clinical_triage", display_name: "Clinical Triage Agent", latest_status: "completed", last_event_id: "EVT-2001" }],
    }),
    listReports: vi.fn().mockResolvedValue({
      items: [
        {
          report_id: "RPT-123456",
          event_id: "EVT-2001",
          patient_id: "PAT-1001",
          patient_name: "Arthur Pendelton (Synthetic)",
          event_type: "tachycardia_alert",
          priority: "high",
          report_status: "generated",
          review_status: "pending_review",
          validation_status: "Validated for review",
          concise_summary: "[SIMULATION-ONLY] Tachycardia alert awaiting review.",
          created_at: "2026-12-15T10:01:00Z",
          updated_at: "2026-12-15T10:01:00Z",
        },
      ],
      total: 1,
    }),
    getEventReport: vi.fn().mockResolvedValue({
      report_id: "RPT-123456",
      event_id: "EVT-2001",
      patient_id: "PAT-1001",
      patient_name: "Arthur Pendelton (Synthetic)",
      review_status: "pending_review",
      concise_summary: "[SIMULATION-ONLY] Tachycardia summary.",
      disclaimer: "SIMULATION-ONLY AI REPORT",
      event_overview: { event_type: "tachycardia_alert", priority: "high", heart_rate: 134, bp: "118/74", spo2: 95, signal_quality: "acceptable" },
      background: { previous_ecg: "Normal sinus rhythm" },
      validation_results: { validation_status: "Validated for review", discrepancies: [] },
      data_gaps: [],
      source_references: [{ ref_code: "REF-AHA-AFIB-2023", title: "2023 AHA Guideline" }],
    }),
    listAuditLogs: vi.fn().mockResolvedValue({
      items: [{ id: "1", operation: "human_review_requested", event_id: "EVT-2001", timestamp: "2026-12-15T10:01:00Z", status: "pending_review" }],
      observability: { success_rate: 100 },
    }),
    listPatients: vi.fn().mockResolvedValue({
      items: [
        {
          patient_id: "PAT-1001",
          full_name: "Arthur Pendelton (Synthetic)",
          age: 72,
          sex: "Male",
          mrn: "SYN-MRN-88401",
          is_synthetic: true,
          primary_condition: "Paroxysmal Atrial Fibrillation",
          comorbidities: ["Hypertension"],
          baseline_hr: 74,
          baseline_bp: "134/78",
          baseline_spo2: 97,
          events_count: 3,
          latest_event: null,
          data_flags: [],
          updated_at: "2026-12-15T10:00:00Z",
        },
      ],
      meta: { total: 1 },
    }),
    getReportPdfUrl: (id: string) => `http://localhost:8000/api/events/${id}/report/pdf`,
  },
}));

function wrap(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>);
}

describe("CardioPal Frontend Unit Tests", () => {
  it("renders dashboard overview KPIs and feed", async () => {
    wrap(<DashboardPage />);
    expect(await screen.findByText("Clinical Workflow Overview")).toBeInTheDocument();
    expect(await screen.findByText("Monitored Patients")).toBeInTheDocument();
    expect((await screen.findAllByText(/EVT-2001/)).length).toBeGreaterThanOrEqual(1);
  });

  it("renders synthetic patient directory and supports search input", async () => {
    wrap(<PatientsPage />);
    expect(await screen.findByText("Arthur Pendelton (Synthetic)")).toBeInTheDocument();
    const input = screen.getByPlaceholderText(/Search by patient ID/i);
    fireEvent.change(input, { target: { value: "Arthur" } });
    expect((input as HTMLInputElement).value).toBe("Arthur");
  });

  it("renders human review hub requiring explicit confirmation checkbox before approve", async () => {
    wrap(<HumanReviewPage />);
    expect(await screen.findByText(/Human-in-the-Loop Review Hub/i)).toBeInTheDocument();
    const approveBtn = await screen.findByRole("button", { name: /Approve Workflow/i });
    expect(approveBtn).toBeDisabled();
    const confirmBox = screen.getByLabelText(/I explicitly confirm this review decision/i);
    fireEvent.click(confirmBox);
    expect(approveBtn).not.toBeDisabled();
  });
});
