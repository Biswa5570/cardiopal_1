from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.agents.orchestrator import run_cardiopal_workflow
from app.core.security import DemoUser, require_permission, sanitize_text
from app.database.session import get_db
from app.models.entities import (
    AgentOutput,
    AuditLog,
    CardiacEvent,
    Patient,
    SbarReport,
    TelemetrySample,
    ValidationResult,
)
from app.schemas.domain import AnalyzeEventRequest, CreateEventRequest
from app.services.ws_manager import ws_manager
from app.simulation.ecg_generator import WAVEFORM_PRESETS, generate_synthetic_ecg

router = APIRouter(prefix="/api/events", tags=["events"])


@router.get("")
def list_events(
    patient_id: Optional[str] = None,
    event_type: Optional[str] = None,
    priority: Optional[str] = None,
    workflow_status: Optional[str] = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    query = db.query(CardiacEvent)
    if patient_id:
        query = query.filter(CardiacEvent.patient_id == patient_id)
    if event_type:
        query = query.filter(CardiacEvent.event_type == event_type)
    if priority:
        query = query.filter(CardiacEvent.priority == priority)
    if workflow_status:
        query = query.filter(CardiacEvent.workflow_status == workflow_status)

    total = query.count()
    events = query.order_by(CardiacEvent.event_timestamp.desc()).offset(offset).limit(limit).all()

    return {
        "items": [
            {
                "event_id": e.event_id,
                "patient_id": e.patient_id,
                "event_type": e.event_type,
                "scenario_tag": e.scenario_tag,
                "priority": e.priority,
                "workflow_status": e.workflow_status,
                "source_device": e.source_device,
                "heart_rate": e.heart_rate,
                "bp_systolic": e.bp_systolic,
                "bp_diastolic": e.bp_diastolic,
                "spo2": e.spo2,
                "pr_interval_ms": e.pr_interval_ms,
                "qrs_duration_ms": e.qrs_duration_ms,
                "qtc_ms": e.qtc_ms,
                "signal_quality": e.signal_quality,
                "waveform_preset": e.waveform_preset,
                "event_timestamp": e.event_timestamp.isoformat(),
                "metadata": e.metadata_json,
            }
            for e in events
        ],
        "meta": {"total": total, "limit": limit, "offset": offset},
    }


@router.post("", status_code=201)
def create_event(
    payload: CreateEventRequest,
    db: Session = Depends(get_db),
    user: DemoUser = Depends(require_permission("simulate")),
):
    patient = db.query(Patient).filter(Patient.patient_id == payload.patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail=f"Synthetic patient '{payload.patient_id}' not found.")

    if payload.idempotency_key:
        existing = db.query(CardiacEvent).filter(CardiacEvent.idempotency_key == payload.idempotency_key).first()
        if existing:
            return {"event_id": existing.event_id, "duplicate_prevented": True, "workflow_status": existing.workflow_status}

    event_id = f"EVT-{uuid.uuid4().hex[:6].upper()}"
    now = datetime.now(timezone.utc)
    event = CardiacEvent(
        event_id=event_id,
        patient_id=payload.patient_id,
        idempotency_key=payload.idempotency_key or f"api-{event_id}",
        event_type=payload.event_type,
        scenario_tag="manual_ingested_event",
        priority=payload.priority,
        workflow_status="ingested",
        source_device="SIM-API-INGESTION",
        heart_rate=payload.heart_rate,
        bp_systolic=payload.bp_systolic,
        bp_diastolic=payload.bp_diastolic,
        spo2=payload.spo2,
        pr_interval_ms=payload.pr_interval_ms,
        qrs_duration_ms=payload.qrs_duration_ms,
        qtc_ms=payload.qtc_ms,
        signal_quality=payload.signal_quality,
        waveform_preset=payload.waveform_preset,
        event_timestamp=now,
        metadata_json={"note": sanitize_text(payload.note), "is_synthetic": True},
    )
    db.add(event)

    waveform = generate_synthetic_ecg(
        preset=payload.waveform_preset,
        heart_rate=payload.heart_rate or patient.baseline_hr,
        duration_seconds=6.0,
        sampling_rate_hz=250,
    )
    db.add(
        TelemetrySample(
            event_id=event_id,
            lead_name=waveform["lead_name"],
            sampling_rate_hz=waveform["sampling_rate_hz"],
            duration_seconds=waveform["duration_seconds"],
            preset=waveform["preset"],
            samples=waveform["samples"],
            timestamps_ms=waveform["timestamps_ms"],
            annotations=waveform["annotations"],
            is_synthetic=True,
        )
    )
    db.add(
        AuditLog(
            event_id=event_id,
            patient_id=payload.patient_id,
            actor_type="human",
            actor_id=user.user_id,
            operation="event_ingested",
            workflow_transition="none -> ingested",
            status="success",
            details={"event_type": payload.event_type, "priority": payload.priority},
        )
    )
    db.commit()

    ws_manager.emit_sync(
        "events",
        {
            "type": "event_created",
            "event_id": event_id,
            "patient_id": payload.patient_id,
            "event_type": payload.event_type,
            "priority": payload.priority,
            "workflow_status": "ingested",
            "event_timestamp": now.isoformat(),
        },
    )
    return {"event_id": event_id, "patient_id": payload.patient_id, "workflow_status": "ingested"}


@router.get("/{event_id}")
def get_event_detail(
    event_id: str,
    preset: Optional[str] = None,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    event = db.query(CardiacEvent).filter(CardiacEvent.event_id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail=f"Event '{event_id}' not found.")

    patient = db.query(Patient).filter(Patient.patient_id == event.patient_id).first()
    sample = db.query(TelemetrySample).filter(TelemetrySample.event_id == event_id).first()

    if preset and preset in WAVEFORM_PRESETS:
        waveform = generate_synthetic_ecg(preset=preset, heart_rate=event.heart_rate or 75.0)
    elif sample:
        waveform = {
            "preset": sample.preset,
            "preset_label": WAVEFORM_PRESETS.get(sample.preset, sample.preset),
            "lead_name": sample.lead_name,
            "sampling_rate_hz": sample.sampling_rate_hz,
            "duration_seconds": sample.duration_seconds,
            "samples": sample.samples,
            "timestamps_ms": sample.timestamps_ms,
            "annotations": sample.annotations,
            "is_synthetic": sample.is_synthetic,
            "disclaimer": "SYNTHETIC WAVEFORM DATA FOR DEMONSTRATION ONLY - NOT A CLINICALLY VALIDATED ECG.",
        }
    else:
        waveform = generate_synthetic_ecg(preset=event.waveform_preset, heart_rate=event.heart_rate or 75.0)

    return {
        "event": {
            "event_id": event.event_id,
            "patient_id": event.patient_id,
            "event_type": event.event_type,
            "scenario_tag": event.scenario_tag,
            "priority": event.priority,
            "workflow_status": event.workflow_status,
            "source_device": event.source_device,
            "heart_rate": event.heart_rate,
            "bp_systolic": event.bp_systolic,
            "bp_diastolic": event.bp_diastolic,
            "spo2": event.spo2,
            "pr_interval_ms": event.pr_interval_ms,
            "qrs_duration_ms": event.qrs_duration_ms,
            "qtc_ms": event.qtc_ms,
            "signal_quality": event.signal_quality,
            "waveform_preset": event.waveform_preset,
            "event_timestamp": event.event_timestamp.isoformat(),
            "metadata": event.metadata_json,
        },
        "patient_baseline": {
            "full_name": patient.full_name if patient else event.patient_id,
            "baseline_hr": patient.baseline_hr if patient else None,
            "baseline_bp": f"{patient.baseline_bp_systolic}/{patient.baseline_bp_diastolic}" if patient else None,
            "baseline_spo2": patient.baseline_spo2 if patient else None,
            "baseline_qtc_ms": patient.baseline_qtc_ms if patient else None,
        },
        "waveform": waveform,
        "available_presets": [{"id": k, "label": v} for k, v in WAVEFORM_PRESETS.items()],
    }


@router.post("/{event_id}/analyze")
def analyze_event(
    event_id: str,
    body: Optional[AnalyzeEventRequest] = None,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("analyze")),
):
    event = db.query(CardiacEvent).filter(CardiacEvent.event_id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail=f"Event '{event_id}' not found.")

    req = body or AnalyzeEventRequest()
    result = run_cardiopal_workflow(
        db=db,
        event_id=event_id,
        simulate_agent_failure=req.simulate_agent_failure,
        force_rerun=req.force_rerun,
    )
    return result


@router.get("/{event_id}/analysis")
def get_event_analysis(
    event_id: str,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    event = db.query(CardiacEvent).filter(CardiacEvent.event_id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail=f"Event '{event_id}' not found.")

    outputs = db.query(AgentOutput).filter(AgentOutput.event_id == event_id).all()
    validation = db.query(ValidationResult).filter(ValidationResult.event_id == event_id).first()
    report = db.query(SbarReport).filter(SbarReport.event_id == event_id).first()

    return {
        "event_id": event_id,
        "workflow_status": event.workflow_status,
        "agent_outputs": {
            o.agent_name: {
                "payload": o.payload,
                "sources": o.sources,
                "is_partial": o.is_partial,
                "created_at": o.created_at.isoformat(),
            }
            for o in outputs
        },
        "validation": {
            "validation_status": validation.validation_status,
            "checks_passed": validation.checks_passed,
            "discrepancies": validation.discrepancies,
            "missing_data": validation.missing_data,
            "safety_conflicts": validation.safety_conflicts,
            "unsupported_claims": validation.unsupported_claims,
        }
        if validation
        else None,
        "report_id": report.report_id if report else None,
        "review_status": report.review_status if report else None,
    }
