from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import record_agent_finish, record_agent_start
from app.agents.state import CardioPalState
from app.models.entities import ValidationResult
from app.schemas.domain import ClinicalValidationOutput
from app.tools.clinical_tools import ValidateContextInput, execute_logged_tool, validate_patient_context


def run_validation_agent(state: CardioPalState, db: Session) -> Dict[str, Any]:
    event_id = state["event_id"]
    patient_id = state["patient_id"]
    agent_name = "clinical_validation"

    exec_row = record_agent_start(
        db=db,
        event_id=event_id,
        patient_id=patient_id,
        agent_name=agent_name,
        step_order=5,
        input_summary={"event_id": event_id, "patient_id": patient_id},
    )
    tool_logs: List[Dict[str, Any]] = []

    try:
        if state.get("simulate_agent_failure") == agent_name:
            raise RuntimeError("Simulated Clinical Validation Agent failure requested for QA verification.")

        triage = state.get("telemetry_analysis") or {}
        ehr = state.get("ehr_context") or {}
        guidelines = state.get("guideline_findings") or {}

        val_res, val_log = execute_logged_tool(
            "validate_patient_context",
            ValidateContextInput,
            {
                "event_id": event_id,
                "patient_id": patient_id,
                "triage_patient_id": patient_id if not triage.get("failed") else None,
                "ehr_patient_id": ehr.get("patient_id") if not ehr.get("failed") else None,
            },
            validate_patient_context,
            db,
        )
        tool_logs.append(val_log.model_dump())

        checks_passed: List[str] = []
        discrepancies: List[Dict[str, Any]] = []
        missing_data: List[str] = []
        safety_conflicts: List[Dict[str, Any]] = []
        unsupported_claims: List[str] = []

        if val_res.get("valid_identity_alignment"):
            checks_passed.append("Cross-agent patient_id and event_id alignment verified.")
        else:
            discrepancies.append(
                {
                    "type": "identity_mismatch",
                    "detail": "Patient/event alignment could not be verified across all upstream agents.",
                }
            )

        # Upstream agent failures
        upstream_failed = [
            name
            for name, payload in (
                ("clinical_triage", triage),
                ("ehr_synthesizer", ehr),
                ("guideline_safety", guidelines),
            )
            if payload.get("failed")
        ]
        if upstream_failed:
            missing_data.append(f"Upstream agent failure(s): {', '.join(upstream_failed)}.")
        else:
            checks_passed.append("All upstream investigative agents completed without runtime errors.")

        # Signal quality & telemetry limitations
        sig_quality = triage.get("signal_quality")
        if sig_quality in ("poor_artifact", "inconclusive_dropout"):
            discrepancies.append(
                {
                    "type": "signal_quality_limitation",
                    "detail": f"Telemetry signal quality is '{sig_quality}'; manual 12-lead ECG verification required.",
                }
            )
        elif sig_quality:
            checks_passed.append(f"Telemetry signal quality acceptable ({sig_quality}).")

        for lim in triage.get("limitations", []):
            missing_data.append(f"Telemetry limitation: {lim}")

        # EHR missing & conflicting records
        for m in ehr.get("missing_records", []):
            missing_data.append(m)
        for c in ehr.get("conflicting_records", []):
            discrepancies.append({"type": "ehr_conflict", "detail": c})

        # Guideline & drug safety checks
        sources = guidelines.get("sources") or []
        if sources:
            checks_passed.append(f"Cited references verified against local curated knowledge base ({len(sources)} source(s)).")
        else:
            unsupported_claims.append("No verified clinical guideline sources attached; statements require manual reference lookup.")

        for df in guidelines.get("drug_interaction_flags", []):
            safety_conflicts.append(df)
        for sf in guidelines.get("potential_safety_flags", []):
            safety_conflicts.append(sf)

        # Determine validation status without auto-resolving medical contradictions
        if upstream_failed or sig_quality == "inconclusive_dropout":
            validation_status = "Insufficient data"
        elif discrepancies or safety_conflicts:
            validation_status = "Conflicting information"
        elif missing_data or unsupported_claims:
            validation_status = "Partially validated"
        elif sig_quality == "poor_artifact":
            validation_status = "Requires manual verification"
        else:
            validation_status = "Validated for review"

        output = ClinicalValidationOutput(
            event_id=event_id,
            patient_id=patient_id,
            validation_status=validation_status,
            checks_passed=checks_passed,
            discrepancies=discrepancies,
            missing_data=missing_data,
            safety_conflicts=safety_conflicts,
            unsupported_claims=unsupported_claims,
            requires_manual_verification=True,
            sources_checked=[s.get("ref_code", "") for s in sources if s.get("ref_code")],
        ).model_dump()

        # Persist / upsert ValidationResult
        existing = db.query(ValidationResult).filter(ValidationResult.event_id == event_id).first()
        if existing:
            existing.validation_status = validation_status
            existing.checks_passed = checks_passed
            existing.discrepancies = discrepancies
            existing.missing_data = missing_data
            existing.safety_conflicts = safety_conflicts
            existing.unsupported_claims = unsupported_claims
            existing.requires_manual_verification = True
        else:
            db.add(
                ValidationResult(
                    event_id=event_id,
                    validation_status=validation_status,
                    checks_passed=checks_passed,
                    discrepancies=discrepancies,
                    missing_data=missing_data,
                    safety_conflicts=safety_conflicts,
                    unsupported_claims=unsupported_claims,
                    requires_manual_verification=True,
                )
            )
        db.commit()

        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="completed",
            output_payload=output,
            output_summary={
                "validation_status": validation_status,
                "discrepancies": len(discrepancies),
                "missing_data": len(missing_data),
                "safety_conflicts": len(safety_conflicts),
            },
            tool_calls=tool_logs,
            sources=output["sources_checked"],
        )
        return {
            "validation_results": output,
            "agent_status": {agent_name: "completed"},
            "trace_events": [trace_ev],
        }
    except Exception as exc:
        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="failed",
            output_payload={"validation_status": "Requires manual verification", "error": str(exc)},
            output_summary={"error": str(exc)},
            tool_calls=tool_logs,
            sources=[],
            error_message=str(exc),
            is_partial=True,
        )
        return {
            "validation_results": {
                "validation_status": "Requires manual verification",
                "error": str(exc),
                "failed": True,
            },
            "agent_status": {agent_name: "failed"},
            "errors": [{"agent": agent_name, "error": str(exc)}],
            "trace_events": [trace_ev],
        }
