from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import record_agent_finish, record_agent_start
from app.agents.state import CardioPalState
from app.schemas.domain import EHRSynthesizerOutput
from app.tools.clinical_tools import (
    EventIdInput,
    PatientIdInput,
    execute_logged_tool,
    get_patient_history,
    get_patient_labs,
    get_patient_medications,
    get_patient_record,
    get_patient_vitals,
    get_telemetry_event,
)


def run_ehr_synthesizer_agent(state: CardioPalState, db: Session) -> Dict[str, Any]:
    event_id = state["event_id"]
    patient_id = state["patient_id"]
    agent_name = "ehr_synthesizer"

    exec_row = record_agent_start(
        db=db,
        event_id=event_id,
        patient_id=patient_id,
        agent_name=agent_name,
        step_order=3,
        input_summary={"patient_id": patient_id, "event_id": event_id},
    )
    tool_logs: List[Dict[str, Any]] = []

    try:
        if state.get("simulate_agent_failure") == agent_name:
            raise RuntimeError("Simulated EHR Synthesizer Agent failure requested for QA verification.")

        rec_res, rec_log = execute_logged_tool(
            "get_patient_record", PatientIdInput, {"patient_id": patient_id}, get_patient_record, db
        )
        tool_logs.append(rec_log.model_dump())

        labs_res, labs_log = execute_logged_tool(
            "get_patient_labs", PatientIdInput, {"patient_id": patient_id}, get_patient_labs, db
        )
        tool_logs.append(labs_log.model_dump())

        meds_res, meds_log = execute_logged_tool(
            "get_patient_medications", PatientIdInput, {"patient_id": patient_id}, get_patient_medications, db
        )
        tool_logs.append(meds_log.model_dump())

        vitals_res, vitals_log = execute_logged_tool(
            "get_patient_vitals", PatientIdInput, {"patient_id": patient_id}, get_patient_vitals, db
        )
        tool_logs.append(vitals_log.model_dump())

        hist_res, hist_log = execute_logged_tool(
            "get_patient_history", PatientIdInput, {"patient_id": patient_id}, get_patient_history, db
        )
        tool_logs.append(hist_log.model_dump())

        ev_res, ev_log = execute_logged_tool(
            "get_telemetry_event", EventIdInput, {"event_id": event_id}, get_telemetry_event, db
        )
        tool_logs.append(ev_log.model_dump())

        if not rec_res.get("found"):
            raise ValueError(f"Patient {patient_id} not found in mock EHR.")

        patient = rec_res["patient"]
        labs = labs_res.get("labs", [])
        meds = meds_res.get("medications", [])
        vitals = vitals_res.get("vitals", [])
        allergies = rec_res.get("allergies", [])
        encounters = rec_res.get("encounters", [])
        hist_events = hist_res.get("historical_events", [])
        current_event = ev_res.get("event") or {}

        missing_records: List[str] = []
        conflicting_records: List[str] = []

        # Detect missing or stale labs (never fabricate missing labs!)
        lab_codes = {lab["test_code"] for lab in labs}
        if "K" not in lab_codes:
            missing_records.append("Recent Serum Potassium (K+) result unavailable in mock EHR.")
        if "MG" not in lab_codes:
            missing_records.append("Recent Serum Magnesium (Mg2+) result unavailable in mock EHR.")
        for lab in labs:
            if lab.get("age_hours", 0) > 48:
                missing_records.append(f"Lab '{lab['test_name']}' is outdated ({lab['age_hours']}h old).")

        # Detect medication conflicts & allergy overlaps
        allergy_substances = {a["substance"].lower() for a in allergies}
        for m in meds:
            if m.get("status") == "conflicting":
                conflicting_records.append(
                    f"Medication discrepancy for {m['medication_name']} ({m['dosage_display']}): {m.get('notes') or 'Status conflict between lists.'}"
                )
            if m["medication_name"].lower() in allergy_substances:
                conflicting_records.append(
                    f"Allergy-medication conflict: {m['medication_name']} appears on medication list despite documented allergy."
                )

        # Detect telemetry vs EHR vital conflict hint
        meta = current_event.get("metadata") or {}
        if meta.get("ehr_conflict_hint"):
            conflicting_records.append(str(meta["ehr_conflict_hint"]))

        # Build chronological timeline
        timeline: List[Dict[str, Any]] = []
        for enc in encounters:
            timeline.append(
                {
                    "timestamp": enc["started_at"],
                    "category": "encounter",
                    "title": f"{enc['department']} ({enc['encounter_code']})",
                    "detail": enc["reason"],
                }
            )
        for v in vitals[:3]:
            timeline.append(
                {
                    "timestamp": v["recorded_at"],
                    "category": "vital_sign",
                    "title": f"EHR Vitals: HR {v['heart_rate']} bpm, BP {v['bp_systolic']}/{v['bp_diastolic']}",
                    "detail": f"SpO2 {v['spo2']}% | Source: {v['source']}",
                }
            )
        for lab in labs:
            timeline.append(
                {
                    "timestamp": lab["collected_at"],
                    "category": "laboratory",
                    "title": f"Lab {lab['test_name']}: {lab['value']} {lab['unit']} ({lab['abnormal_flag']})",
                    "detail": f"Ref range: {lab['reference_range']}",
                }
            )
        for he in hist_events[:5]:
            timeline.append(
                {
                    "timestamp": he["event_timestamp"],
                    "category": "cardiac_event",
                    "title": f"{he['event_id']}: {he['event_type']} ({he['priority']})",
                    "detail": f"Status: {he['workflow_status']}",
                }
            )
        timeline.sort(key=lambda item: item["timestamp"], reverse=True)

        sources = [
            f"FHIR:Patient/{patient_id}",
            f"FHIR:Encounter/{encounters[0]['encounter_code']}" if encounters else "FHIR:Encounter/None",
            f"FHIR:Observation/Labs({len(labs)})",
            f"FHIR:MedicationStatement({len(meds)})",
            f"FHIR:AllergyIntolerance({len(allergies)})",
        ]

        output = EHRSynthesizerOutput(
            patient_id=patient_id,
            demographics={
                "full_name": patient["full_name"],
                "age": patient["age"],
                "sex": patient["sex"],
                "mrn": patient["mrn"],
                "primary_condition": patient["primary_condition"],
                "is_synthetic": True,
            },
            fhir_bundle_summary={
                "Patient": 1,
                "Encounter": len(encounters),
                "Observation_Labs": len(labs),
                "Observation_Vitals": len(vitals),
                "MedicationStatement": len(meds),
                "AllergyIntolerance": len(allergies),
                "DiagnosticReport_ECG": 1 if patient.get("previous_ecg_summary") else 0,
            },
            medical_history=patient.get("medical_history", []),
            comorbidities=patient.get("comorbidities", []),
            current_medications=meds,
            latest_labs=labs,
            recent_vitals=vitals,
            allergies=allergies,
            historical_events=hist_events,
            previous_ecg_summary=patient.get("previous_ecg_summary"),
            missing_records=missing_records,
            conflicting_records=conflicting_records,
            timeline=timeline,
            sources=sources,
        ).model_dump()

        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="completed",
            output_payload=output,
            output_summary={
                "labs_count": len(labs),
                "meds_count": len(meds),
                "missing_count": len(missing_records),
                "conflicts_count": len(conflicting_records),
            },
            tool_calls=tool_logs,
            sources=sources,
        )
        return {
            "ehr_context": output,
            "agent_status": {agent_name: "completed"},
            "trace_events": [trace_ev],
        }
    except Exception as exc:
        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="failed",
            output_payload={"error": str(exc)},
            output_summary={"error": str(exc)},
            tool_calls=tool_logs,
            sources=[],
            error_message=str(exc),
            is_partial=True,
        )
        return {
            "ehr_context": {"error": str(exc), "failed": True},
            "agent_status": {agent_name: "failed"},
            "errors": [{"agent": agent_name, "error": str(exc)}],
            "trace_events": [trace_ev],
        }
