export interface SystemStatus {
  app_name: string;
  simulation_mode: boolean;
  simulation_feed_running: boolean;
  integrations: {
    llm_provider: {
      name: string;
      model: string;
      status: string;
      mode_label: string;
    };
    database: {
      dialect: string;
      status: string;
    };
    ehr_service: { status: string };
    cpoe_hospital_alerts: { status: string };
    observability: {
      langsmith: string;
      langfuse: string;
    };
    redis: { status: string };
  };
  metrics: {
    total_patients: number;
    total_events: number;
    awaiting_review: number;
    reports_generated: number;
    pending_tasks: number;
  };
  disclaimer: string;
}

export interface PatientSummary {
  patient_id: string;
  full_name: string;
  age: number;
  sex: string;
  mrn: string;
  is_synthetic: boolean;
  primary_condition: string;
  comorbidities: string[];
  baseline_hr: number;
  baseline_bp: string;
  baseline_spo2: number;
  events_count: number;
  latest_event: {
    event_id: string;
    event_type: string;
    priority: string;
    event_timestamp: string;
  } | null;
  data_flags: string[];
  updated_at: string;
}

export interface CardiacEventItem {
  event_id: string;
  patient_id: string;
  event_type: string;
  scenario_tag: string;
  priority: "critical" | "high" | "medium" | "low";
  workflow_status: string;
  source_device: string;
  heart_rate: number | null;
  bp_systolic: number | null;
  bp_diastolic: number | null;
  spo2: number | null;
  pr_interval_ms: number | null;
  qrs_duration_ms: number | null;
  qtc_ms: number | null;
  signal_quality: string;
  waveform_preset: string;
  event_timestamp: string;
  metadata?: Record<string, unknown>;
}

export interface WaveformData {
  preset: string;
  preset_label: string;
  lead_name: string;
  sampling_rate_hz: number;
  duration_seconds: number;
  samples: number[];
  timestamps_ms: number[];
  annotations: { time_ms: number; label: string }[];
  is_synthetic: boolean;
  disclaimer: string;
}

export interface AgentNodeTrace {
  agent_name: string;
  display_name: string;
  description: string;
  step_order: number;
  status: "waiting" | "running" | "completed" | "failed" | "requires_review";
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  input_summary: Record<string, unknown>;
  output_summary: Record<string, unknown>;
  tool_calls: {
    tool_name: string;
    status: string;
    duration_ms: number;
    error?: string | null;
  }[];
  token_usage: Record<string, unknown>;
  error_message: string | null;
}

export interface ReportListItem {
  report_id: string;
  event_id: string;
  patient_id: string;
  patient_name: string;
  event_type: string;
  priority: string;
  report_status: string;
  review_status: string;
  validation_status: string;
  concise_summary: string;
  created_at: string;
  updated_at: string;
}

export interface WorkflowTaskItem {
  task_id: string;
  event_id: string;
  patient_id: string;
  task_category: string;
  title: string;
  description: string;
  assigned_role: string;
  priority: string;
  status: "pending" | "completed";
  is_simulated: boolean;
  completed_by: string | null;
  completed_at: string | null;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  event_id: string | null;
  patient_id: string | null;
  actor_type: string;
  actor_id: string;
  agent_name: string | null;
  operation: string;
  workflow_transition: string | null;
  status: string;
  duration_ms: number | null;
  details: Record<string, unknown>;
  timestamp: string;
}

export type DemoRoleKey = "admin" | "clinician" | "reviewer" | "observer";
