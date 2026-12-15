from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.core.security import DemoUser, require_permission
from app.database.session import get_db
from app.models.entities import (
    AgentExecution,
    AgentOutput,
    CardiacEvent,
    Patient,
    ReviewDecision,
    SbarReport,
    ValidationResult,
)
from app.services.pdf_export import generate_sbar_pdf_bytes

router = APIRouter(prefix="/api", tags=["reports"])


@router.get("/reports")
def list_reports(
    review_status: Optional[str] = None,
    patient_id: Optional[str] = None,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    query = db.query(SbarReport)
    if review_status:
        query = query.filter(SbarReport.review_status == review_status)
    if patient_id:
        query = query.filter(SbarReport.patient_id == patient_id)

    reports = query.order_by(SbarReport.created_at.desc()).all()
    items = []
    for r in reports:
        event = db.query(CardiacEvent).filter(CardiacEvent.event_id == r.event_id).first()
        patient = db.query(Patient).filter(Patient.patient_id == r.patient_id).first()
        val = db.query(ValidationResult).filter(ValidationResult.event_id == r.event_id).first()
        items.append(
            {
                "report_id": r.report_id,
                "event_id": r.event_id,
                "patient_id": r.patient_id,
                "patient_name": patient.full_name if patient else r.patient_id,
                "event_type": event.event_type if event else "unknown",
                "priority": event.priority if event else "medium",
                "report_status": r.report_status,
                "review_status": r.review_status,
                "validation_status": val.validation_status if val else "Requires manual verification",
                "concise_summary": r.concise_summary,
                "created_at": r.created_at.isoformat(),
                "updated_at": r.updated_at.isoformat(),
            }
        )
    return {"items": items, "total": len(items)}


def _build_full_report_response(db: Session, event_id: str) -> dict:
    report = db.query(SbarReport).filter(SbarReport.event_id == event_id).first()
    if not report:
        raise HTTPException(status_code=404, detail=f"SBAR report for event '{event_id}' not found.")

    event = db.query(CardiacEvent).filter(CardiacEvent.event_id == event_id).first()
    patient = db.query(Patient).filter(Patient.patient_id == report.patient_id).first()
    validation = db.query(ValidationResult).filter(ValidationResult.event_id == event_id).first()
    outputs = db.query(AgentOutput).filter(AgentOutput.event_id == event_id).all()
    executions = (
        db.query(AgentExecution)
        .filter(AgentExecution.event_id == event_id)
        .order_by(AgentExecution.step_order.asc())
        .all()
    )
    decisions = (
        db.query(ReviewDecision)
        .filter(ReviewDecision.event_id == event_id)
        .order_by(ReviewDecision.decided_at.desc())
        .all()
    )

    out_map = {o.agent_name: o.payload for o in outputs}

    return {
        "report_id": report.report_id,
        "event_id": report.event_id,
        "patient_id": report.patient_id,
        "patient_name": patient.full_name if patient else report.patient_id,
        "report_status": report.report_status,
        "review_status": report.review_status,
        "concise_summary": report.concise_summary,
        "situation": report.situation,
        "background": report.background,
        "assessment": report.assessment,
        "recommendation": report.recommendation,
        "reviewer_notes": report.reviewer_notes,
        "disclaimer": report.disclaimer,
        "created_at": report.created_at.isoformat(),
        "event_overview": {
            "event_type": event.event_type if event else None,
            "priority": event.priority if event else None,
            "heart_rate": event.heart_rate if event else None,
            "bp": f"{event.bp_systolic}/{event.bp_diastolic}" if event and event.bp_systolic else None,
            "spo2": event.spo2 if event else None,
            "signal_quality": event.signal_quality if event else None,
            "event_timestamp": event.event_timestamp.isoformat() if event else None,
        },
        "telemetry_findings": out_map.get("clinical_triage", {}),
        "ehr_findings": out_map.get("ehr_synthesizer", {}),
        "guideline_references": (out_map.get("guideline_safety") or {}).get("reference_findings", []),
        "drug_safety_flags": (out_map.get("guideline_safety") or {}).get("drug_interaction_flags", []),
        "source_references": (out_map.get("guideline_safety") or {}).get("sources", []),
        "validation_results": {
            "validation_status": validation.validation_status,
            "checks_passed": validation.checks_passed,
            "discrepancies": validation.discrepancies,
            "missing_data": validation.missing_data,
            "safety_conflicts": validation.safety_conflicts,
            "unsupported_claims": validation.unsupported_claims,
        }
        if validation
        else {},
        "data_gaps": (report.assessment or {}).get("data_gaps", []),
        "agent_execution_summary": [
            {
                "agent_name": ex.agent_name,
                "status": ex.status,
                "duration_ms": ex.duration_ms,
                "error_message": ex.error_message,
            }
            for ex in executions
        ],
        "human_review_records": [
            {
                "decision": d.decision,
                "reviewer_name": d.reviewer_name,
                "reviewer_role": d.reviewer_role,
                "comments": d.comments,
                "checklist": d.checklist,
                "decided_at": d.decided_at.isoformat(),
            }
            for d in decisions
        ],
    }


@router.get("/events/{event_id}/report")
def get_event_report(
    event_id: str,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    return _build_full_report_response(db, event_id)


@router.get("/events/{event_id}/report/pdf")
def export_event_report_pdf(
    event_id: str,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    report_data = _build_full_report_response(db, event_id)
    pdf_bytes = generate_sbar_pdf_bytes(report_data)
    filename = f"CardioPal_{report_data['report_id']}_{event_id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
