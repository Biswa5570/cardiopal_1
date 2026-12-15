from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import record_agent_finish, record_agent_start
from app.agents.state import CardioPalState
from app.schemas.domain import ClinicalTriageOutput
from app.services.llm_provider import llm_provider
from app.tools.clinical_tools import (
    EventIdInput,
    PatientIdInput,
    execute_logged_tool,
    get_ecg_samples,
    get_patient_record,
    get_telemetry_event,
)


def run_clinical_triage_agent(state: CardioPalState, db: Session) -> Dict[str, Any]:
    event_id = state["event_id"]
    patient_id = state["patient_id"]
    agent_name = "clinical_triage"

    exec_row = record_agent_start(
        db=db,
        event_id=event_id,
        patient_id=patient_id,
        agent_name=agent_name,
        step_order=2,
        input_summary={"event_id": event_id, "patient_id": patient_id},
    )
    tool_logs: List[Dict[str, Any]] = []

    try:
        if state.get("simulate_agent_failure") == agent_name:
            raise RuntimeError("Simulated Clinical Triage Agent failure requested for QA verification.")

        ev_res, ev_rec = execute_logged_tool(
            "get_telemetry_event", EventIdInput, {"event_id": event_id}, get_telemetry_event, db
        )
        tool_logs.append(ev_rec.model_dump())

        ecg_res, ecg_rec = execute_logged_tool(
            "get_ecg_samples", EventIdInput, {"event_id": event_id}, get_ecg_samples, db
        )
        tool_logs.append(ecg_rec.model_dump())

        pat_res, pat_rec = execute_logged_tool(
            "get_patient_record", PatientIdInput, {"patient_id": patient_id}, get_patient_record, db
        )
        tool_logs.append(pat_rec.model_dump())

        event = ev_res.get("event") or {}
        patient = pat_res.get("patient") or {}
        ecg = ecg_res.get("sample") or {}

        hr = event.get("heart_rate")
        baseline_hr = patient.get("baseline_hr")
        spo2 = event.get("spo2")
        sbp = event.get("bp_systolic")
        dbp = event.get("bp_diastolic")
        pr = event.get("pr_interval_ms")
        qrs = event.get("qrs_duration_ms")
        qtc = event.get("qtc_ms")
        signal_quality = event.get("signal_quality", "acceptable")

        observations: List[str] = []
        limitations: List[str] = []

        if hr is not None and baseline_hr is not None:
            diff = round(hr - baseline_hr, 1)
            sign = "+" if diff >= 0 else ""
            observations.append(f"Telemetry HR {hr} bpm ({sign}{diff} bpm vs baseline {baseline_hr} bpm).")
        elif hr is None:
            limitations.append("Heart rate value is missing from incoming telemetry packet.")

        if spo2 is not None:
            observations.append(f"SpO2 recorded at {spo2}% (baseline {patient.get('baseline_spo2', 'N/A')}%).")
            if spo2 < 92:
                observations.append("Reduced SpO2 (<92%) flagged for clinical review.")
        if sbp is not None and dbp is not None:
            observations.append(f"Telemetry BP {sbp}/{dbp} mmHg (baseline {patient.get('baseline_bp_systolic', 'N/A')}/{patient.get('baseline_bp_diastolic', 'N/A')} mmHg).")

        if pr is None:
            limitations.append("PR interval unavailable in telemetry metadata.")
        elif pr > 200:
            observations.append(f"Prolonged PR interval noted ({pr} ms; >200 ms threshold).")

        if qrs is None:
            limitations.append("QRS duration unavailable.")
        elif qrs >= 120:
            observations.append(f"Wide QRS duration observed ({qrs} ms; >=120 ms).")

        if qtc is None:
            limitations.append("QTc interval unavailable.")
        elif qtc >= 480:
            observations.append(f"Prolonged QTc noted ({qtc} ms vs baseline {patient.get('baseline_qtc_ms', 'N/A')} ms).")

        if signal_quality in ("poor_artifact", "inconclusive_dropout"):
            limitations.append(f"Telemetry signal quality flagged as '{signal_quality}'; automated measurements may be unreliable.")

        raw_type = event.get("event_type", "inconclusive_telemetry")
        category_map = {
            "tachycardia_alert": "tachycardia_like_event",
            "bradycardia_alert": "bradycardia_like_event",
            "irregular_rhythm_alert": "irregular_rhythm_alert",
            "possible_atrial_fibrillation_pattern": "possible_atrial_fibrillation_pattern",
            "possible_ventricular_rhythm_alert": "possible_ventricular_rhythm_alert",
            "signal_artifact": "signal_artifact",
            "inconclusive_telemetry": "inconclusive_telemetry",
            "normal_telemetry_sample": "normal_telemetry_sample",
        }
        event_category = category_map.get(raw_type, "inconclusive_telemetry")

        confidence = 0.89
        if signal_quality == "poor_artifact":
            confidence = 0.52
        elif signal_quality == "inconclusive_dropout" or hr is None:
            confidence = 0.38
        elif event_category == "possible_ventricular_rhythm_alert":
            confidence = 0.86

        fallback_note = (
            f"Telemetry categorized as {event_category} (requires clinical verification). "
            f"Signal quality: {signal_quality}. Samples analyzed: {ecg.get('samples_count', 0)}."
        )
        llm_res = llm_provider.complete_structured_summary(
            system_prompt=(
                "You are a Clinical Triage telemetry summarization assistant. "
                "Never claim a definitive medical diagnosis. Use phrases like 'possible pattern' and 'requires clinical verification'."
            ),
            user_payload={"event": event, "observations": observations, "limitations": limitations},
            fallback_text=fallback_note,
        )
        observations.append(f"AI Telemetry Note: {llm_res.content}")

        output = ClinicalTriageOutput(
            event_id=event_id,
            event_category=event_category,
            priority=event.get("priority", "medium"),
            confidence=confidence,
            observations=observations,
            baseline_comparison={
                "telemetry_hr": hr,
                "baseline_hr": baseline_hr,
                "hr_delta": round(hr - baseline_hr, 1) if (hr is not None and baseline_hr is not None) else None,
                "telemetry_bp": f"{sbp}/{dbp}" if sbp and dbp else None,
                "baseline_bp": f"{patient.get('baseline_bp_systolic')}/{patient.get('baseline_bp_diastolic')}",
                "telemetry_qtc_ms": qtc,
                "baseline_qtc_ms": patient.get("baseline_qtc_ms"),
            },
            signal_quality=signal_quality,
            limitations=limitations,
            requires_human_review=True,
        ).model_dump()

        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="completed",
            output_payload=output,
            output_summary={"category": event_category, "priority": output["priority"], "confidence": confidence},
            tool_calls=tool_logs,
            sources=[f"TelemetryEvent:{event_id}", f"TelemetrySample:{event_id}", f"PatientBaseline:{patient_id}"],
            token_usage=llm_res.to_usage_dict(),
        )
        return {
            "telemetry_analysis": output,
            "agent_status": {agent_name: "completed"},
            "trace_events": [trace_ev],
        }
    except Exception as exc:
        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="failed",
            output_payload={"error": str(exc), "requires_human_review": True},
            output_summary={"error": str(exc)},
            tool_calls=tool_logs,
            sources=[],
            error_message=str(exc),
            is_partial=True,
        )
        return {
            "telemetry_analysis": {"error": str(exc), "failed": True},
            "agent_status": {agent_name: "failed"},
            "errors": [{"agent": agent_name, "error": str(exc)}],
            "trace_events": [trace_ev],
        }
