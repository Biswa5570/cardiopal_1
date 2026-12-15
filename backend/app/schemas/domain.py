from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# --- Agent Structured Output Contracts ---


class ClinicalTriageOutput(BaseModel):
    event_id: str
    event_category: str
    priority: str
    confidence: float = Field(ge=0.0, le=1.0)
    observations: List[str] = Field(default_factory=list)
    baseline_comparison: Dict[str, Any] = Field(default_factory=dict)
    signal_quality: str
    limitations: List[str] = Field(default_factory=list)
    requires_human_review: bool = True
    disclaimer: str = (
        "AI telemetry classification for demonstration only; requires qualified clinical verification."
    )


class EHRSynthesizerOutput(BaseModel):
    patient_id: str
    demographics: Dict[str, Any] = Field(default_factory=dict)
    fhir_bundle_summary: Dict[str, int] = Field(default_factory=dict)
    medical_history: List[Dict[str, Any]] = Field(default_factory=list)
    comorbidities: List[str] = Field(default_factory=list)
    current_medications: List[Dict[str, Any]] = Field(default_factory=list)
    latest_labs: List[Dict[str, Any]] = Field(default_factory=list)
    recent_vitals: List[Dict[str, Any]] = Field(default_factory=list)
    allergies: List[Dict[str, Any]] = Field(default_factory=list)
    historical_events: List[Dict[str, Any]] = Field(default_factory=list)
    previous_ecg_summary: Optional[str] = None
    missing_records: List[str] = Field(default_factory=list)
    conflicting_records: List[str] = Field(default_factory=list)
    timeline: List[Dict[str, Any]] = Field(default_factory=list)
    sources: List[str] = Field(default_factory=list)


class GuidelineSafetyOutput(BaseModel):
    reference_findings: List[Dict[str, Any]] = Field(default_factory=list)
    potential_safety_flags: List[Dict[str, Any]] = Field(default_factory=list)
    drug_interaction_flags: List[Dict[str, Any]] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    ai_interpretation_note: str = ""
    verification_required: bool = True


class ClinicalValidationOutput(BaseModel):
    event_id: str
    patient_id: str
    validation_status: str  # Validated for review | Partially validated | Conflicting information | Insufficient data | Requires manual verification
    checks_passed: List[str] = Field(default_factory=list)
    discrepancies: List[Dict[str, Any]] = Field(default_factory=list)
    missing_data: List[str] = Field(default_factory=list)
    safety_conflicts: List[Dict[str, Any]] = Field(default_factory=list)
    unsupported_claims: List[str] = Field(default_factory=list)
    requires_manual_verification: bool = True
    sources_checked: List[str] = Field(default_factory=list)


class SBARReportOutput(BaseModel):
    report_id: str
    event_id: str
    patient_id: str
    concise_summary: str
    situation: Dict[str, Any] = Field(default_factory=dict)
    background: Dict[str, Any] = Field(default_factory=dict)
    assessment: Dict[str, Any] = Field(default_factory=dict)
    recommendation: Dict[str, Any] = Field(default_factory=dict)
    source_references: List[Dict[str, Any]] = Field(default_factory=list)
    data_gaps: List[str] = Field(default_factory=list)
    disclaimer: str = (
        "AI-GENERATED SIMULATION-ONLY REPORT: Built from synthetic patient and telemetry data. "
        "Not medically validated; requires qualified clinical review before any action."
    )


# --- API Request / Response Schemas ---


class LoginRequest(BaseModel):
    username: str
    password: str


class CreateEventRequest(BaseModel):
    patient_id: str = Field(min_length=3, max_length=32)
    event_type: str = Field(min_length=3, max_length=80)
    priority: str = Field(default="medium", pattern="^(critical|high|medium|low)$")
    heart_rate: Optional[float] = Field(default=None, ge=20, le=260)
    bp_systolic: Optional[int] = Field(default=120, ge=50, le=260)
    bp_diastolic: Optional[int] = Field(default=76, ge=30, le=160)
    spo2: Optional[float] = Field(default=97.0, ge=50, le=100)
    pr_interval_ms: Optional[int] = Field(default=160, ge=60, le=450)
    qrs_duration_ms: Optional[int] = Field(default=92, ge=40, le=260)
    qtc_ms: Optional[int] = Field(default=430, ge=250, le=700)
    signal_quality: str = Field(default="acceptable")
    waveform_preset: str = Field(default="sinus_tachycardia")
    idempotency_key: Optional[str] = Field(default=None, max_length=64)
    note: Optional[str] = Field(default=None, max_length=500)


class GenerateSimEventRequest(BaseModel):
    patient_id: Optional[str] = None
    scenario: Optional[str] = None
    auto_analyze: bool = False


class HumanReviewRequest(BaseModel):
    reviewer_id: Optional[str] = None
    reviewer_name: Optional[str] = None
    comments: str = Field(min_length=3, max_length=2000)
    checklist: Dict[str, bool] = Field(default_factory=dict)
    confirmed: bool = False
    modified_notes: Optional[str] = Field(default=None, max_length=2000)


class AnalyzeEventRequest(BaseModel):
    simulate_agent_failure: Optional[str] = None  # Optional QA hook to verify partial failure handling
    force_rerun: bool = False


class CompleteTaskRequest(BaseModel):
    notes: Optional[str] = None


class SimulationToggleResponse(BaseModel):
    running: bool
    interval_seconds: int
    message: str


class PaginatedMeta(BaseModel):
    total: int
    limit: int
    offset: int


class HealthResponse(BaseModel):
    status: str
    app_name: str
    simulation_mode: bool
    ai_mode: str
    database_dialect: str
    database_connected: bool
    timestamp: datetime
