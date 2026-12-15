from __future__ import annotations

import uuid
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import record_agent_finish, record_agent_start
from app.agents.state import CardioPalState
from app.models.entities import SbarReport
from app.schemas.domain import SBARReportOutput
from app.services.llm_provider import llm_provider


def run_sbar_synthesis_agent(state: CardioPalState, db: Session) -> Dict[str, Any]:
    event_id = state["event_id"]
    patient_id = state["patient_id"]
    agent_name = "sbar_synthesis"

    exec_row = record_agent_start(
        db=db,
        event_id=event_id,
        patient_id=patient_id,
        agent_name=agent_name,
        step_order=6,
        input_summary={"event_id": event_id, "patient_id": patient_id},
    )

    try:
        if state.get("simulate_agent_failure") == agent_name:
            raise RuntimeError("Simulated SBAR Synthesis Agent failure requested for QA verification.")

        event_data = state.get("event_data") or {}
        triage = state.get("telemetry_analysis") or {}
        ehr = state.get("ehr_context") or {}
        guidelines = state.get("guideline_findings") or {}
        validation = state.get("validation_results") or {}

        demographics = ehr.get("demographics") or {}
        patient_label = demographics.get("full_name", patient_id)
        event_cat = triage.get("event_category", event_data.get("event_type", "telemetry_alert"))
        priority = triage.get("priority", event_data.get("priority", "medium"))
        val_status = validation.get("validation_status", "Requires manual verification")

        situation = {
            "event_id": event_id,
            "received_at": event_data.get("event_timestamp"),
            "event_classification": event_cat,
            "assigned_priority": priority,
            "source_device": event_data.get("source_device", "SIM-TELEMETRY-GATEWAY"),
            "patient_label": f"{patient_label} ({patient_id})",
        }

        background = {
            "primary_condition": demographics.get("primary_condition", "Unavailable"),
            "comorbidities": ehr.get("comorbidities", []),
            "current_medications": ehr.get("current_medications", []),
            "recent_labs": ehr.get("latest_labs", []),
            "previous_ecg": ehr.get("previous_ecg_summary", "Unavailable"),
            "allergies": ehr.get("allergies", []),
        }

        data_gaps = list(
            dict.fromkeys(
                (validation.get("missing_data") or [])
                + (guidelines.get("missing_information") or [])
                + (triage.get("limitations") or [])
            )
        )

        assessment = {
            "telemetry_observations": triage.get("observations", []),
            "baseline_comparison": triage.get("baseline_comparison", {}),
            "signal_quality": triage.get("signal_quality", "unknown"),
            "confidence": triage.get("confidence"),
            "validation_status": val_status,
            "discrepancies": validation.get("discrepancies", []),
            "safety_flags": (guidelines.get("drug_interaction_flags") or [])
            + (guidelines.get("potential_safety_flags") or []),
            "data_gaps": data_gaps,
        }

        review_items: List[str] = [
            "Qualified clinician verification of synthetic telemetry waveform against 12-lead ECG context.",
        ]
        if data_gaps:
            review_items.append("Address identified laboratory/telemetry data gaps prior to downstream action.")
        if assessment["safety_flags"]:
            review_items.append("Review flagged medication interactions and electrolyte parameters with clinical team.")
        if validation.get("discrepancies"):
            review_items.append("Reconcile conflicting EHR/telemetry records flagged by Clinical Validation Agent.")

        recommendation = {
            "information_gathering_tasks": [
                "Verify electrode lead contact and repeat telemetry segment if signal artifact suspected."
                if triage.get("signal_quality") in ("poor_artifact", "inconclusive_dropout")
                else "Confirm telemetry rate/intervals via standard diagnostic ECG workflow.",
                "Review recent serum electrolytes (K+, Mg2+) and renal panel (creatinine/eGFR).",
            ],
            "items_requiring_clinical_review": review_items,
            "communication_workflow": "Route SBAR summary to Human Review Hub for mandatory reviewer sign-off.",
            "pending_review_actions": [
                "Cardiology Review Request (Simulated)",
                "Telemetry & Lab Verification Task (Simulated)",
                "Clinical Documentation Sign-off (Simulated)",
            ],
            "non_prescriptive_notice": "No medications, dosages, or clinical orders are recommended or executed by AI.",
        }

        fallback_concise = (
            f"[SIMULATION-ONLY] {patient_label} ({patient_id}): {event_cat.replace('_', ' ')} "
            f"(Priority: {priority.upper()}, Validation: {val_status}). "
            f"Safety/discrepancy flags: {len(assessment['safety_flags']) + len(assessment['discrepancies'])}; "
            f"Data gaps: {len(data_gaps)}. Requires mandatory human clinical review."
        )
        llm_res = llm_provider.complete_structured_summary(
            system_prompt=(
                "Write a concise 2-sentence SBAR clinical workflow summary for human review. "
                "Label clearly as simulation-only and never recommend treatment doses."
            ),
            user_payload={"situation": situation, "validation_status": val_status, "data_gaps": data_gaps},
            fallback_text=fallback_concise,
        )

        existing_report = db.query(SbarReport).filter(SbarReport.event_id == event_id).first()
        report_id = existing_report.report_id if existing_report else f"RPT-{uuid.uuid4().hex[:6].upper()}"

        report_payload = SBARReportOutput(
            report_id=report_id,
            event_id=event_id,
            patient_id=patient_id,
            concise_summary=llm_res.content,
            situation=situation,
            background=background,
            assessment=assessment,
            recommendation=recommendation,
            source_references=guidelines.get("sources", []),
            data_gaps=data_gaps,
        ).model_dump()

        if existing_report:
            existing_report.concise_summary = report_payload["concise_summary"]
            existing_report.situation = situation
            existing_report.background = background
            existing_report.assessment = assessment
            existing_report.recommendation = recommendation
            existing_report.full_payload = report_payload
            existing_report.review_status = "pending_review"
        else:
            db.add(
                SbarReport(
                    report_id=report_id,
                    event_id=event_id,
                    patient_id=patient_id,
                    report_status="generated",
                    review_status="pending_review",
                    concise_summary=report_payload["concise_summary"],
                    situation=situation,
                    background=background,
                    assessment=assessment,
                    recommendation=recommendation,
                    full_payload=report_payload,
                )
            )
        db.commit()

        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="completed",
            output_payload=report_payload,
            output_summary={"report_id": report_id, "validation_status": val_status, "data_gaps": len(data_gaps)},
            tool_calls=[],
            sources=[s.get("ref_code", "") for s in guidelines.get("sources", []) if s.get("ref_code")],
            token_usage=llm_res.to_usage_dict(),
        )
        return {
            "sbar_report": report_payload,
            "agent_status": {agent_name: "completed"},
            "review_status": "pending_review",
            "trace_events": [trace_ev],
        }
    except Exception as exc:
        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="failed",
            output_payload={"error": str(exc)},
            output_summary={"error": str(exc)},
            tool_calls=[],
            sources=[],
            error_message=str(exc),
            is_partial=True,
        )
        return {
            "sbar_report": {"error": str(exc), "failed": True},
            "agent_status": {agent_name: "failed"},
            "errors": [{"agent": agent_name, "error": str(exc)}],
            "trace_events": [trace_ev],
        }
