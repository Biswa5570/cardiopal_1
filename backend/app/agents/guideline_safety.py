from __future__ import annotations

from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.agents.base import record_agent_finish, record_agent_start
from app.agents.state import CardioPalState
from app.schemas.domain import GuidelineSafetyOutput
from app.services.llm_provider import llm_provider
from app.tools.clinical_tools import (
    DrugInteractionInput,
    RetrieveReferenceInput,
    check_mock_drug_interactions,
    execute_logged_tool,
    retrieve_clinical_reference,
)


def run_guideline_safety_agent(state: CardioPalState, db: Session) -> Dict[str, Any]:
    event_id = state["event_id"]
    patient_id = state["patient_id"]
    agent_name = "guideline_safety"

    exec_row = record_agent_start(
        db=db,
        event_id=event_id,
        patient_id=patient_id,
        agent_name=agent_name,
        step_order=4,
        input_summary={"event_id": event_id, "patient_id": patient_id},
    )
    tool_logs: List[Dict[str, Any]] = []

    try:
        if state.get("simulate_agent_failure") == agent_name:
            raise RuntimeError("Simulated Guideline & Drug Safety Agent failure requested for QA verification.")

        triage = state.get("telemetry_analysis") or {}
        ehr = state.get("ehr_context") or {}

        event_category = triage.get("event_category", "cardiac telemetry")
        signal_quality = triage.get("signal_quality", "acceptable")
        meds = ehr.get("current_medications") or []
        labs = ehr.get("latest_labs") or []
        missing_records = ehr.get("missing_records") or []
        conflicting_records = ehr.get("conflicting_records") or []

        query_parts = [event_category.replace("_", " "), signal_quality]
        if missing_records:
            query_parts.append("electrolyte potassium missing lab")
        if conflicting_records or meds:
            query_parts.append("medication reconciliation interaction")

        ref_res, ref_log = execute_logged_tool(
            "retrieve_clinical_reference",
            RetrieveReferenceInput,
            {"query": " ".join(query_parts), "top_k": 3},
            retrieve_clinical_reference,
            db,
        )
        tool_logs.append(ref_log.model_dump())

        med_names = [m.get("medication_name", "") for m in meds if m.get("medication_name")]
        drug_res, drug_log = execute_logged_tool(
            "check_mock_drug_interactions",
            DrugInteractionInput,
            {"medication_names": med_names, "labs": labs},
            check_mock_drug_interactions,
            db,
        )
        tool_logs.append(drug_log.model_dump())

        references = ref_res.get("references", [])
        drug_flags = drug_res.get("flags", [])

        potential_safety_flags: List[Dict[str, Any]] = []
        missing_info: List[str] = list(missing_records)

        if triage.get("failed"):
            missing_info.append("Telemetry analysis unavailable due to Clinical Triage Agent failure.")
        if ehr.get("failed"):
            missing_info.append("EHR patient context unavailable due to EHR Synthesizer failure.")

        # Flag QTc / potassium / allergy conflicts at data level
        qtc = (triage.get("baseline_comparison") or {}).get("telemetry_qtc_ms")
        if qtc and qtc >= 480:
            potential_safety_flags.append(
                {
                    "flag": "QTc Prolongation Context",
                    "detail": f"Telemetry QTc is {qtc} ms (>=480 ms); review QT-prolonging medications and electrolytes.",
                    "source_ref": "REF-AHA-VENT-2017",
                }
            )
        for c in conflicting_records:
            potential_safety_flags.append(
                {
                    "flag": "Record Discrepancy",
                    "detail": c,
                    "source_ref": "REF-MED-RECON-2023",
                }
            )

        if not references:
            missing_info.append("No matching reference passages returned from clinical knowledge base.")

        fallback_interp = (
            f"Retrieved {len(references)} verified local reference passage(s) and identified "
            f"{len(drug_flags)} mock drug-interaction/lab flag(s). "
            "All guideline excerpts are separated from AI commentary; no medication doses are recommended."
        )
        llm_res = llm_provider.complete_structured_summary(
            system_prompt=(
                "You summarize retrieved clinical guideline passages and data-level medication flags. "
                "NEVER prescribe medications or recommend dosages. Distinguish verified references from AI notes."
            ),
            user_payload={
                "event_category": event_category,
                "references": [r["title"] for r in references],
                "drug_flags": drug_flags,
                "safety_flags": potential_safety_flags,
            },
            fallback_text=fallback_interp,
        )

        output = GuidelineSafetyOutput(
            reference_findings=[
                {
                    "ref_code": r["ref_code"],
                    "title": r["title"],
                    "excerpt": r["excerpt"],
                    "relevance_score": r["relevance_score"],
                }
                for r in references
            ],
            potential_safety_flags=potential_safety_flags,
            drug_interaction_flags=drug_flags,
            missing_information=missing_info,
            sources=[
                {
                    "ref_code": r["ref_code"],
                    "title": r["title"],
                    "source_organization": r["source_organization"],
                    "publication_date": r["publication_date"],
                    "version": r["version"],
                    "url": r["url"],
                }
                for r in references
            ],
            ai_interpretation_note=llm_res.content,
            verification_required=True,
        ).model_dump()

        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="completed",
            output_payload=output,
            output_summary={
                "references_found": len(references),
                "drug_flags": len(drug_flags),
                "safety_flags": len(potential_safety_flags),
            },
            tool_calls=tool_logs,
            sources=[r["ref_code"] for r in references],
            token_usage=llm_res.to_usage_dict(),
        )
        return {
            "guideline_findings": output,
            "agent_status": {agent_name: "completed"},
            "trace_events": [trace_ev],
        }
    except Exception as exc:
        trace_ev = record_agent_finish(
            db=db,
            exec_row=exec_row,
            status="failed",
            output_payload={"error": str(exc), "verification_required": True},
            output_summary={"error": str(exc)},
            tool_calls=tool_logs,
            sources=[],
            error_message=str(exc),
            is_partial=True,
        )
        return {
            "guideline_findings": {"error": str(exc), "failed": True},
            "agent_status": {agent_name: "failed"},
            "errors": [{"agent": agent_name, "error": str(exc)}],
            "trace_events": [trace_ev],
        }
