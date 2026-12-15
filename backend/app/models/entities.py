from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


# 1. patients
class Patient(Base, TimestampMixin):
    __tablename__ = "patients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    patient_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    sex: Mapped[str] = mapped_column(String(20), nullable=False)
    mrn: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    primary_condition: Mapped[str] = mapped_column(String(200), nullable=False)
    comorbidities: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    medical_history: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    baseline_hr: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_bp_systolic: Mapped[int] = mapped_column(Integer, nullable=False)
    baseline_bp_diastolic: Mapped[int] = mapped_column(Integer, nullable=False)
    baseline_spo2: Mapped[float] = mapped_column(Float, nullable=False)
    baseline_qtc_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    previous_ecg_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    data_flags: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    encounters: Mapped[List["Encounter"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    cardiac_events: Mapped[List["CardiacEvent"]] = relationship(
        back_populates="patient", cascade="all, delete-orphan"
    )
    vitals: Mapped[List["VitalObservation"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    labs: Mapped[List["LaboratoryResult"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    medications: Mapped[List["Medication"]] = relationship(back_populates="patient", cascade="all, delete-orphan")
    allergies: Mapped[List["Allergy"]] = relationship(back_populates="patient", cascade="all, delete-orphan")


# 2. encounters
class Encounter(Base, TimestampMixin):
    __tablename__ = "encounters"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    encounter_code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.patient_id"), index=True, nullable=False)
    encounter_class: Mapped[str] = mapped_column(String(50), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="in-progress", nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ended_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    fhir_resource: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="encounters")


# 3. cardiac_events
class CardiacEvent(Base, TimestampMixin):
    __tablename__ = "cardiac_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    event_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.patient_id"), index=True, nullable=False)
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    event_type: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    scenario_tag: Mapped[str] = mapped_column(String(80), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # critical, high, medium, low
    workflow_status: Mapped[str] = mapped_column(
        String(40), index=True, default="ingested", nullable=False
    )  # ingested, analyzing, awaiting_review, approved, rejected, data_requested, failed
    source_device: Mapped[str] = mapped_column(String(80), default="SIM-TELEMETRY-01", nullable=False)
    heart_rate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bp_systolic: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    bp_diastolic: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    spo2: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pr_interval_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    qrs_duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    qtc_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    signal_quality: Mapped[str] = mapped_column(String(32), default="acceptable", nullable=False)
    waveform_preset: Mapped[str] = mapped_column(String(50), default="sinus_tachycardia", nullable=False)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="cardiac_events")
    telemetry_samples: Mapped[List["TelemetrySample"]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    agent_executions: Mapped[List["AgentExecution"]] = relationship(
        back_populates="event", cascade="all, delete-orphan"
    )
    sbar_reports: Mapped[List["SbarReport"]] = relationship(back_populates="event", cascade="all, delete-orphan")


# 4. telemetry_samples
class TelemetrySample(Base, TimestampMixin):
    __tablename__ = "telemetry_samples"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    event_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cardiac_events.event_id"), index=True, nullable=False
    )
    lead_name: Mapped[str] = mapped_column(String(20), default="Lead II (Synthetic)", nullable=False)
    sampling_rate_hz: Mapped[int] = mapped_column(Integer, default=250, nullable=False)
    duration_seconds: Mapped[float] = mapped_column(Float, default=6.0, nullable=False)
    preset: Mapped[str] = mapped_column(String(50), nullable=False)
    samples: Mapped[List[float]] = mapped_column(JSON, nullable=False)
    timestamps_ms: Mapped[List[float]] = mapped_column(JSON, nullable=False)
    annotations: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    event: Mapped["CardiacEvent"] = relationship(back_populates="telemetry_samples")


# 5. vital_observations
class VitalObservation(Base, TimestampMixin):
    __tablename__ = "vital_observations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.patient_id"), index=True, nullable=False)
    heart_rate: Mapped[float] = mapped_column(Float, nullable=False)
    bp_systolic: Mapped[int] = mapped_column(Integer, nullable=False)
    bp_diastolic: Mapped[int] = mapped_column(Integer, nullable=False)
    spo2: Mapped[float] = mapped_column(Float, nullable=False)
    respiratory_rate: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    temperature_c: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(80), default="Mock EHR Observation", nullable=False)
    fhir_resource: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="vitals")


# 6. laboratory_results
class LaboratoryResult(Base, TimestampMixin):
    __tablename__ = "laboratory_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.patient_id"), index=True, nullable=False)
    test_code: Mapped[str] = mapped_column(String(32), nullable=False)
    test_name: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    reference_range: Mapped[str] = mapped_column(String(64), nullable=False)
    abnormal_flag: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # normal, high, low, critical, missing
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fhir_resource: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="labs")


# 7. medications
class Medication(Base, TimestampMixin):
    __tablename__ = "medications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.patient_id"), index=True, nullable=False)
    medication_name: Mapped[str] = mapped_column(String(120), nullable=False)
    drug_class: Mapped[str] = mapped_column(String(80), nullable=False)
    dosage_display: Mapped[str] = mapped_column(String(80), nullable=False)
    frequency: Mapped[str] = mapped_column(String(80), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)  # active, held, conflicting, stopped
    source_system: Mapped[str] = mapped_column(String(80), default="Mock EHR MedicationStatement", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fhir_resource: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="medications")


# 8. allergies
class Allergy(Base, TimestampMixin):
    __tablename__ = "allergies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    patient_id: Mapped[str] = mapped_column(String(32), ForeignKey("patients.patient_id"), index=True, nullable=False)
    substance: Mapped[str] = mapped_column(String(120), nullable=False)
    reaction: Mapped[str] = mapped_column(String(200), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)  # mild, moderate, severe
    clinical_status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    fhir_resource: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="allergies")


# 9. agent_executions
class AgentExecution(Base, TimestampMixin):
    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    event_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cardiac_events.event_id"), index=True, nullable=False
    )
    patient_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    agent_name: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), index=True, nullable=False
    )  # waiting, running, completed, failed, requires_review
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    input_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    tool_calls: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    token_usage: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    event: Mapped["CardiacEvent"] = relationship(back_populates="agent_executions")


# 10. agent_outputs
class AgentOutput(Base, TimestampMixin):
    __tablename__ = "agent_outputs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    event_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cardiac_events.event_id"), index=True, nullable=False
    )
    agent_name: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(20), default="1.0", nullable=False)
    payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    sources: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    is_partial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# 11. clinical_references
class ClinicalReference(Base, TimestampMixin):
    __tablename__ = "clinical_references"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    ref_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_organization: Mapped[str] = mapped_column(String(120), nullable=False)
    publication_date: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    category: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    keywords: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[Optional[List[float]]] = mapped_column(JSON, nullable=True)


# 12. validation_results
class ValidationResult(Base, TimestampMixin):
    __tablename__ = "validation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    event_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cardiac_events.event_id"), unique=True, index=True, nullable=False
    )
    validation_status: Mapped[str] = mapped_column(String(50), nullable=False)
    checks_passed: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    discrepancies: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    missing_data: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    safety_conflicts: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    unsupported_claims: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    requires_manual_verification: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


# 13. sbar_reports
class SbarReport(Base, TimestampMixin):
    __tablename__ = "sbar_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    report_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    event_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cardiac_events.event_id"), index=True, nullable=False
    )
    patient_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    report_status: Mapped[str] = mapped_column(String(32), default="generated", nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(32), index=True, default="pending_review", nullable=False
    )  # pending_review, approved, rejected, data_requested, modified
    concise_summary: Mapped[str] = mapped_column(Text, nullable=False)
    situation: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    background: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    assessment: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    recommendation: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    full_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    disclaimer: Mapped[str] = mapped_column(
        Text,
        default=(
            "SIMULATION-ONLY AI REPORT: Generated from synthetic data for research/demonstration. "
            "Not a medical diagnosis or certified clinical decision-support system. Requires qualified clinical review."
        ),
        nullable=False,
    )

    event: Mapped["CardiacEvent"] = relationship(back_populates="sbar_reports")


# 14. review_decisions
class ReviewDecision(Base, TimestampMixin):
    __tablename__ = "review_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    event_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cardiac_events.event_id"), index=True, nullable=False
    )
    report_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)  # approve, reject, modify, request_data
    reviewer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(64), nullable=False)
    comments: Mapped[str] = mapped_column(Text, nullable=False)
    checklist: Mapped[Dict[str, bool]] = mapped_column(JSON, default=dict, nullable=False)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


# 15. workflow_tasks
class WorkflowTask(Base, TimestampMixin):
    __tablename__ = "workflow_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    task_id: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    event_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("cardiac_events.event_id"), index=True, nullable=False
    )
    patient_id: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    task_category: Mapped[str] = mapped_column(String(80), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_role: Mapped[str] = mapped_column(String(80), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, default="pending", nullable=False)  # pending, completed
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    completed_by: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# 16. audit_logs
class AuditLog(Base, TimestampMixin):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    event_id: Mapped[Optional[str]] = mapped_column(String(32), index=True, nullable=True)
    patient_id: Mapped[Optional[str]] = mapped_column(String(32), index=True, nullable=True)
    actor_type: Mapped[str] = mapped_column(String(32), nullable=False)  # system, agent, human, simulation
    actor_id: Mapped[str] = mapped_column(String(80), nullable=False)
    agent_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    operation: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    workflow_transition: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True, nullable=False)


Index("ix_events_patient_time", CardiacEvent.patient_id, CardiacEvent.event_timestamp)
Index("ix_audit_event_time", AuditLog.event_id, AuditLog.timestamp)
