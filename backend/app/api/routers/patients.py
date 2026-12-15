from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.core.security import DemoUser, require_permission
from app.database.session import get_db
from app.models.entities import (
    Allergy,
    CardiacEvent,
    Encounter,
    LaboratoryResult,
    Medication,
    Patient,
    VitalObservation,
)

router = APIRouter(prefix="/api/patients", tags=["patients"])


@router.get("")
def list_patients(
    search: Optional[str] = None,
    sort_by: str = Query(default="patient_id"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    query = db.query(Patient)
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            (Patient.patient_id.ilike(term))
            | (Patient.full_name.ilike(term))
            | (Patient.primary_condition.ilike(term))
        )

    total = query.count()
    patients = query.order_by(Patient.patient_id.asc()).offset(offset).limit(limit).all()

    items = []
    for p in patients:
        events = (
            db.query(CardiacEvent)
            .filter(CardiacEvent.patient_id == p.patient_id)
            .order_by(CardiacEvent.event_timestamp.desc())
            .all()
        )
        latest = events[0] if events else None
        items.append(
            {
                "patient_id": p.patient_id,
                "full_name": p.full_name,
                "age": p.age,
                "sex": p.sex,
                "mrn": p.mrn,
                "is_synthetic": p.is_synthetic,
                "primary_condition": p.primary_condition,
                "comorbidities": p.comorbidities,
                "baseline_hr": p.baseline_hr,
                "baseline_bp": f"{p.baseline_bp_systolic}/{p.baseline_bp_diastolic}",
                "baseline_spo2": p.baseline_spo2,
                "events_count": len(events),
                "latest_event": {
                    "event_id": latest.event_id,
                    "event_type": latest.event_type,
                    "priority": latest.priority,
                    "event_timestamp": latest.event_timestamp.isoformat(),
                }
                if latest
                else None,
                "data_flags": p.data_flags,
                "updated_at": p.updated_at.isoformat(),
            }
        )

    if sort_by == "events_count":
        items.sort(key=lambda x: x["events_count"], reverse=True)
    elif sort_by == "age":
        items.sort(key=lambda x: x["age"], reverse=True)

    return {"items": items, "meta": {"total": total, "limit": limit, "offset": offset}}


@router.get("/{patient_id}")
def get_patient_detail(
    patient_id: str,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    p = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not p:
        raise HTTPException(status_code=404, detail=f"Patient '{patient_id}' not found.")

    allergies = db.query(Allergy).filter(Allergy.patient_id == patient_id).all()
    encounters = db.query(Encounter).filter(Encounter.patient_id == patient_id).all()
    vitals = (
        db.query(VitalObservation)
        .filter(VitalObservation.patient_id == patient_id)
        .order_by(VitalObservation.recorded_at.desc())
        .all()
    )
    labs = (
        db.query(LaboratoryResult)
        .filter(LaboratoryResult.patient_id == patient_id)
        .order_by(LaboratoryResult.collected_at.desc())
        .all()
    )
    meds = db.query(Medication).filter(Medication.patient_id == patient_id).all()
    events = (
        db.query(CardiacEvent)
        .filter(CardiacEvent.patient_id == patient_id)
        .order_by(CardiacEvent.event_timestamp.desc())
        .all()
    )

    return {
        "patient": {
            "patient_id": p.patient_id,
            "full_name": p.full_name,
            "age": p.age,
            "sex": p.sex,
            "mrn": p.mrn,
            "is_synthetic": p.is_synthetic,
            "primary_condition": p.primary_condition,
            "comorbidities": p.comorbidities,
            "medical_history": p.medical_history,
            "baseline_hr": p.baseline_hr,
            "baseline_bp_systolic": p.baseline_bp_systolic,
            "baseline_bp_diastolic": p.baseline_bp_diastolic,
            "baseline_spo2": p.baseline_spo2,
            "baseline_qtc_ms": p.baseline_qtc_ms,
            "previous_ecg_summary": p.previous_ecg_summary,
            "data_flags": p.data_flags,
        },
        "allergies": [
            {"id": a.id, "substance": a.substance, "reaction": a.reaction, "severity": a.severity}
            for a in allergies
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
        "vitals": [
            {
                "id": v.id,
                "heart_rate": v.heart_rate,
                "bp_systolic": v.bp_systolic,
                "bp_diastolic": v.bp_diastolic,
                "spo2": v.spo2,
                "respiratory_rate": v.respiratory_rate,
                "recorded_at": v.recorded_at.isoformat(),
                "source": v.source,
            }
            for v in vitals
        ],
        "labs": [
            {
                "id": lab.id,
                "test_code": lab.test_code,
                "test_name": lab.test_name,
                "value": lab.value,
                "unit": lab.unit,
                "reference_range": lab.reference_range,
                "abnormal_flag": lab.abnormal_flag,
                "collected_at": lab.collected_at.isoformat(),
            }
            for lab in labs
        ],
        "medications": [
            {
                "id": m.id,
                "medication_name": m.medication_name,
                "drug_class": m.drug_class,
                "dosage_display": m.dosage_display,
                "frequency": m.frequency,
                "status": m.status,
                "notes": m.notes,
            }
            for m in meds
        ],
        "cardiac_events": [
            {
                "event_id": e.event_id,
                "event_type": e.event_type,
                "priority": e.priority,
                "workflow_status": e.workflow_status,
                "heart_rate": e.heart_rate,
                "spo2": e.spo2,
                "signal_quality": e.signal_quality,
                "event_timestamp": e.event_timestamp.isoformat(),
            }
            for e in events
        ],
    }


@router.get("/{patient_id}/labs")
def get_patient_labs_endpoint(
    patient_id: str,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    if not db.query(Patient).filter(Patient.patient_id == patient_id).first():
        raise HTTPException(status_code=404, detail=f"Patient '{patient_id}' not found.")
    labs = (
        db.query(LaboratoryResult)
        .filter(LaboratoryResult.patient_id == patient_id)
        .order_by(LaboratoryResult.collected_at.desc())
        .all()
    )
    return {
        "patient_id": patient_id,
        "items": [
            {
                "id": lab.id,
                "test_code": lab.test_code,
                "test_name": lab.test_name,
                "value": lab.value,
                "unit": lab.unit,
                "reference_range": lab.reference_range,
                "abnormal_flag": lab.abnormal_flag,
                "collected_at": lab.collected_at.isoformat(),
                "fhir_resource": lab.fhir_resource,
            }
            for lab in labs
        ],
    }


@router.get("/{patient_id}/medications")
def get_patient_meds_endpoint(
    patient_id: str,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    if not db.query(Patient).filter(Patient.patient_id == patient_id).first():
        raise HTTPException(status_code=404, detail=f"Patient '{patient_id}' not found.")
    meds = db.query(Medication).filter(Medication.patient_id == patient_id).all()
    return {
        "patient_id": patient_id,
        "items": [
            {
                "id": m.id,
                "medication_name": m.medication_name,
                "drug_class": m.drug_class,
                "dosage_display": m.dosage_display,
                "frequency": m.frequency,
                "status": m.status,
                "source_system": m.source_system,
                "started_at": m.started_at.isoformat(),
                "notes": m.notes,
                "fhir_resource": m.fhir_resource,
            }
            for m in meds
        ],
    }


@router.get("/{patient_id}/timeline")
def get_patient_timeline_endpoint(
    patient_id: str,
    category: Optional[str] = None,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    patient = db.query(Patient).filter(Patient.patient_id == patient_id).first()
    if not patient:
        raise HTTPException(status_code=404, detail=f"Patient '{patient_id}' not found.")

    timeline = []
    for e in db.query(Encounter).filter(Encounter.patient_id == patient_id).all():
        timeline.append(
            {
                "id": f"enc-{e.id}",
                "category": "encounter",
                "timestamp": e.started_at.isoformat(),
                "title": f"Encounter {e.encounter_code}: {e.department}",
                "detail": e.reason,
                "severity": "info",
            }
        )
    for v in db.query(VitalObservation).filter(VitalObservation.patient_id == patient_id).all():
        timeline.append(
            {
                "id": f"vit-{v.id}",
                "category": "vitals",
                "timestamp": v.recorded_at.isoformat(),
                "title": f"Vital Signs: HR {v.heart_rate} bpm | BP {v.bp_systolic}/{v.bp_diastolic} mmHg",
                "detail": f"SpO2 {v.spo2}% | Source: {v.source}",
                "severity": "normal",
            }
        )
    for lab in db.query(LaboratoryResult).filter(LaboratoryResult.patient_id == patient_id).all():
        timeline.append(
            {
                "id": f"lab-{lab.id}",
                "category": "laboratory",
                "timestamp": lab.collected_at.isoformat(),
                "title": f"{lab.test_name}: {lab.value} {lab.unit}",
                "detail": f"Flag: {lab.abnormal_flag} | Ref: {lab.reference_range}",
                "severity": lab.abnormal_flag or "normal",
            }
        )
    for m in db.query(Medication).filter(Medication.patient_id == patient_id).all():
        timeline.append(
            {
                "id": f"med-{m.id}",
                "category": "medication",
                "timestamp": m.started_at.isoformat(),
                "title": f"Medication ({m.status}): {m.medication_name} {m.dosage_display}",
                "detail": f"{m.frequency} | {m.notes or m.drug_class}",
                "severity": "warning" if m.status == "conflicting" else "info",
            }
        )
    for ev in db.query(CardiacEvent).filter(CardiacEvent.patient_id == patient_id).all():
        timeline.append(
            {
                "id": f"evt-{ev.id}",
                "category": "cardiac_event",
                "timestamp": ev.event_timestamp.isoformat(),
                "title": f"{ev.event_id}: {ev.event_type.replace('_', ' ')}",
                "detail": f"Priority: {ev.priority} | HR: {ev.heart_rate or 'N/A'} | Status: {ev.workflow_status}",
                "severity": ev.priority,
                "event_id": ev.event_id,
            }
        )

    if category and category != "all":
        timeline = [item for item in timeline if item["category"] == category]

    timeline.sort(key=lambda item: item["timestamp"], reverse=True)
    return {"patient_id": patient_id, "patient_name": patient.full_name, "items": timeline}
