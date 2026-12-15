from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Type

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.models.entities import (
    Allergy,
    AuditLog,
    CardiacEvent,
    Encounter,
    LaboratoryResult,
    Medication,
    Patient,
    SbarReport,
    TelemetrySample,
    VitalObservation,
    WorkflowTask,
)
from app.rag.knowledge_base import check_drug_interactions, search_clinical_references

logger = get_logger(__name__)


# --- Tool Input / Output Schemas ---


class PatientIdInput(BaseModel):
    patient_id: str = Field(min_length=3, max_length=32)


class EventIdInput(BaseModel):
    event_id: str = Field(min_length=3, max_length=32)


class RetrieveReferenceInput(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    category: Optional[str] = None
    top_k: int = Field(default=3, ge=1, le=10)


class DrugInteractionInput(BaseModel):
    medication_names: List[str] = Field(default_factory=list)
    labs: List[Dict[str, Any]] = Field(default_factory=list)


class ValidateContextInput(BaseModel):
    event_id: str
    patient_id: str
    triage_patient_id: Optional[str] = None
    ehr_patient_id: Optional[str] = None


class CreateTaskInput(BaseModel):
    event_id: str
    patient_id: str
    task_category: str
    title: str
    description: str
    assigned_role: str = "Cardiology Reviewer (Simulated)"
    priority: str = "medium"


class AuditEventInput(BaseModel):
    event_id: Optional[str] = None
    patient_id: Optional[str] = None
    actor_type: str
    actor_id: str
    agent_name: Optional[str] = None
    operation: str
    workflow_transition: Optional[str] = None
    status: str
    duration_ms: Optional[int] = None
    details: Dict[str, Any] = Field(default_factory=dict)


class ToolExecutionRecord(BaseModel):
    tool_name: str
    status: str
    duration_ms: int
    input_args: Dict[str, Any]
    output_summary: Dict[str, Any]
    error: Optional[str] = None


def execute_logged_tool(
    tool_name: str,
    input_model: Type[BaseModel],
    raw_input: Dict[str, Any],
    handler: Callable[[Session, BaseModel], Dict[str, Any]],
    db: Session,
) -> tuple[Dict[str, Any], ToolExecutionRecord]:
    start = time.perf_counter()
    try:
        validated = input_model(**raw_input)
        result = handler(db, validated)
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        summary = {
            "keys": list(result.keys())[:8],
            "count": result.get("count") if isinstance(result.get("count"), int) else None,
        }
        record = ToolExecutionRecord(
            tool_name=tool_name,
            status="success",
            duration_ms=elapsed_ms,
            input_args=raw_input,
            output_summary=summary,
        )
        return result, record
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        logger.error("Tool execution failed", extra={"extra_data": {"tool": tool_name, "error": str(exc)}})
        record = ToolExecutionRecord(
            tool_name=tool_name,
            status="error",
            duration_ms=elapsed_ms,
            input_args=raw_input,
            output_summary={},
            error=str(exc),
        )
        return {"error": str(exc), "available": False}, record


# --- 13 Modular Clinical & Workflow Tools ---


def get_patient_record(db: Session, params: PatientIdInput) -> Dict[str, Any]:
    patient = db.query(Patient).filter(Patient.patient_id == params.patient_id).first()
    if not patient:
        return {"found": False, "patient": None, "fhir_resource": None}
    allergies = db.query(Allergy).filter(Allergy.patient_id == params.patient_id).all()
    encounters = db.query(Encounter).filter(Encounter.patient_id == params.patient_id).all()
    return {
        "found": True,
        "patient": {
            "patient_id": patient.patient_id,
            "full_name": patient.full_name,
            "age": patient.age,
            "sex": patient.sex,
            "mrn": patient.mrn,
            "is_synthetic": patient.is_synthetic,
            "primary_condition": patient.primary_condition,
            "comorbidities": patient.comorbidities,
            "medical_history": patient.medical_history,
            "baseline_hr": patient.baseline_hr,
            "baseline_bp_systolic": patient.baseline_bp_systolic,
            "baseline_bp_diastolic": patient.baseline_bp_diastolic,
            "baseline_spo2": patient.baseline_spo2,
            "baseline_qtc_ms": patient.baseline_qtc_ms,
            "previous_ecg_summary": patient.previous_ecg_summary,
            "data_flags": patient.data_flags,
        },
        "allergies": [
            {"substance": a.substance, "reaction": a.reaction, "severity": a.severity} for a in allergies
        ],
        "encounters": [
            {
                "encounter_code": e.encounter_code,
                "department": e.department,
                "status": e.status,
                "reason": e.reason,
                "started_at": e.started_at.isoformat(),
            }
            for e in encounters
        ],
        "fhir_resource": {
            "resourceType": "Patient",
            "id": patient.patient_id,
            "name": [{"text": patient.full_name}],
            "gender": patient.sex.lower(),
            "synthetic": True,
        },
    }


def get_patient_labs(db: Session, params: PatientIdInput) -> Dict[str, Any]:
    labs = (
        db.query(LaboratoryResult)
        .filter(LaboratoryResult.patient_id == params.patient_id)
        .order_by(LaboratoryResult.collected_at.desc())
        .all()
    )
    items = [
        {
            "test_code": lab.test_code,
            "test_name": lab.test_name,
            "value": lab.value,
            "unit": lab.unit,
            "reference_range": lab.reference_range,
            "abnormal_flag": lab.abnormal_flag,
            "collected_at": lab.collected_at.isoformat(),
            "age_hours": round(
                (datetime.now(timezone.utc) - lab.collected_at.replace(tzinfo=timezone.utc)).total_seconds() / 3600.0,
                1,
            ),
            "notes": lab.notes,
        }
        for lab in labs
    ]
    return {"patient_id": params.patient_id, "count": len(items), "labs": items}


def get_patient_medications(db: Session, params: PatientIdInput) -> Dict[str, Any]:
    meds = db.query(Medication).filter(Medication.patient_id == params.patient_id).all()
    items = [
        {
            "medication_name": m.medication_name,
            "drug_class": m.drug_class,
            "dosage_display": m.dosage_display,
            "frequency": m.frequency,
            "status": m.status,
            "source_system": m.source_system,
            "notes": m.notes,
        }
        for m in meds
    ]
    return {"patient_id": params.patient_id, "count": len(items), "medications": items}


def get_patient_vitals(db: Session, params: PatientIdInput) -> Dict[str, Any]:
    vitals = (
        db.query(VitalObservation)
        .filter(VitalObservation.patient_id == params.patient_id)
        .order_by(VitalObservation.recorded_at.desc())
        .all()
    )
    items = [
        {
            "heart_rate": v.heart_rate,
            "bp_systolic": v.bp_systolic,
            "bp_diastolic": v.bp_diastolic,
            "spo2": v.spo2,
            "respiratory_rate": v.respiratory_rate,
            "temperature_c": v.temperature_c,
            "recorded_at": v.recorded_at.isoformat(),
            "source": v.source,
        }
        for v in vitals
    ]
    return {"patient_id": params.patient_id, "count": len(items), "vitals": items}


def get_patient_history(db: Session, params: PatientIdInput) -> Dict[str, Any]:
    events = (
        db.query(CardiacEvent)
        .filter(CardiacEvent.patient_id == params.patient_id)
        .order_by(CardiacEvent.event_timestamp.desc())
        .all()
    )
    items = [
        {
            "event_id": e.event_id,
            "event_type": e.event_type,
            "priority": e.priority,
            "workflow_status": e.workflow_status,
            "heart_rate": e.heart_rate,
            "event_timestamp": e.event_timestamp.isoformat(),
        }
        for e in events
    ]
    return {"patient_id": params.patient_id, "count": len(items), "historical_events": items}


def get_telemetry_event(db: Session, params: EventIdInput) -> Dict[str, Any]:
    ev = db.query(CardiacEvent).filter(CardiacEvent.event_id == params.event_id).first()
    if not ev:
        return {"found": False, "event": None}
    return {
        "found": True,
        "event": {
            "event_id": ev.event_id,
            "patient_id": ev.patient_id,
            "event_type": ev.event_type,
            "scenario_tag": ev.scenario_tag,
            "priority": ev.priority,
            "workflow_status": ev.workflow_status,
            "source_device": ev.source_device,
            "heart_rate": ev.heart_rate,
            "bp_systolic": ev.bp_systolic,
            "bp_diastolic": ev.bp_diastolic,
            "spo2": ev.spo2,
            "pr_interval_ms": ev.pr_interval_ms,
            "qrs_duration_ms": ev.qrs_duration_ms,
            "qtc_ms": ev.qtc_ms,
            "signal_quality": ev.signal_quality,
            "waveform_preset": ev.waveform_preset,
            "event_timestamp": ev.event_timestamp.isoformat(),
            "metadata": ev.metadata_json,
        },
    }


def get_ecg_samples(db: Session, params: EventIdInput) -> Dict[str, Any]:
    sample = db.query(TelemetrySample).filter(TelemetrySample.event_id == params.event_id).first()
    if not sample:
        return {"found": False, "sample": None}
    return {
        "found": True,
        "sample": {
            "event_id": sample.event_id,
            "lead_name": sample.lead_name,
            "sampling_rate_hz": sample.sampling_rate_hz,
            "duration_seconds": sample.duration_seconds,
            "preset": sample.preset,
            "samples_count": len(sample.samples or []),
            "annotations": sample.annotations,
            "is_synthetic": sample.is_synthetic,
        },
    }


def retrieve_clinical_reference(db: Session, params: RetrieveReferenceInput) -> Dict[str, Any]:
    refs = search_clinical_references(db, query=params.query, category=params.category, top_k=params.top_k)
    return {"count": len(refs), "references": refs}


def check_mock_drug_interactions(db: Session, params: DrugInteractionInput) -> Dict[str, Any]:
    flags = check_drug_interactions(params.medication_names, params.labs)
    return {"count": len(flags), "flags": flags}


def validate_patient_context(db: Session, params: ValidateContextInput) -> Dict[str, Any]:
    patient = db.query(Patient).filter(Patient.patient_id == params.patient_id).first()
    event = db.query(CardiacEvent).filter(CardiacEvent.event_id == params.event_id).first()
    id_match = (
        bool(patient and event)
        and event.patient_id == params.patient_id
        and (params.triage_patient_id is None or params.triage_patient_id == params.patient_id)
        and (params.ehr_patient_id is None or params.ehr_patient_id == params.patient_id)
    )
    return {"valid_identity_alignment": id_match, "patient_exists": patient is not None, "event_exists": event is not None}


def generate_sbar_report_tool(db: Session, params: EventIdInput) -> Dict[str, Any]:
    report = db.query(SbarReport).filter(SbarReport.event_id == params.event_id).first()
    return {"found": report is not None, "report_id": report.report_id if report else None}


def create_simulated_workflow_task(db: Session, params: CreateTaskInput) -> Dict[str, Any]:
    task_code = f"TSK-{uuid.uuid4().hex[:6].upper()}"
    task = WorkflowTask(
        task_id=task_code,
        event_id=params.event_id,
        patient_id=params.patient_id,
        task_category=params.task_category,
        title=params.title,
        description=params.description,
        assigned_role=params.assigned_role,
        priority=params.priority,
        status="pending",
        is_simulated=True,
    )
    db.add(task)
    db.flush()
    return {"task_id": task_code, "status": "pending", "is_simulated": True}


def record_audit_event(db: Session, params: AuditEventInput) -> Dict[str, Any]:
    entry = AuditLog(
        event_id=params.event_id,
        patient_id=params.patient_id,
        actor_type=params.actor_type,
        actor_id=params.actor_id,
        agent_name=params.agent_name,
        operation=params.operation,
        workflow_transition=params.workflow_transition,
        status=params.status,
        duration_ms=params.duration_ms,
        details=params.details,
    )
    db.add(entry)
    db.flush()
    return {"audit_id": entry.id, "recorded": True}
