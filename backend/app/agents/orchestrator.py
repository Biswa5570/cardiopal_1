from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.base import record_agent_finish, record_agent_start
from app.agents.clinical_triage import run_clinical_triage_agent
from app.agents.ehr_synthesizer import run_ehr_synthesizer_agent
from app.agents.guideline_safety import run_guideline_safety_agent
from app.agents.sbar_synthesis import run_sbar_synthesis_agent
from app.agents.state import CardioPalState
from app.agents.validation import run_validation_agent
from app.database.session import SessionLocal
from app.models.entities import AgentExecution, AgentOutput, AuditLog, CardiacEvent
from app.services.ws_manager import ws_manager

_checkpointer = MemorySaver()


def build_cardiopal_graph(session_factory: Callable[[], Session] = SessionLocal):
    def orchestrator_init_node(state: CardioPalState) -> Dict[str, Any]:
        with session_factory() as db:
            event_id = state["event_id"]
            patient_id = state["patient_id"]
            exec_row = record_agent_start(
                db=db,
                event_id=event_id,
                patient_id=patient_id,
                agent_name="orchestrator",
                step_order=1,
                input_summary={"event_id": event_id, "patient_id": patient_id},
            )
            event = db.query(CardiacEvent).filter(CardiacEvent.event_id == event_id).first()
            event_data = {}
            if event:
                event.workflow_status = "analyzing"
                db.commit()
                event_data = {
                    "event_id": event.event_id,
                    "patient_id": event.patient_id,
                    "event_type": event.event_type,
                    "scenario_tag": event.scenario_tag,
                    "priority": event.priority,
                    "source_device": event.source_device,
                    "event_timestamp": event.event_timestamp.isoformat(),
                }
            trace_ev = record_agent_finish(
                db=db,
                exec_row=exec_row,
                status="completed",
                output_payload={"initialized": True, "parallel_branches": ["clinical_triage", "ehr_synthesizer"]},
                output_summary={"initialized": True},
                tool_calls=[],
                sources=[f"Event:{event_id}"],
            )
            return {
                "event_data": event_data,
                "agent_status": {"orchestrator": "completed"},
                "review_status": "analyzing",
                "trace_events": [trace_ev],
            }

    def clinical_triage_node(state: CardioPalState) -> Dict[str, Any]:
        with session_factory() as db:
            return run_clinical_triage_agent(state, db)

    def ehr_synthesizer_node(state: CardioPalState) -> Dict[str, Any]:
        with session_factory() as db:
            return run_ehr_synthesizer_agent(state, db)

    def guideline_safety_node(state: CardioPalState) -> Dict[str, Any]:
        with session_factory() as db:
            return run_guideline_safety_agent(state, db)

    def clinical_validation_node(state: CardioPalState) -> Dict[str, Any]:
        with session_factory() as db:
            return run_validation_agent(state, db)

    def sbar_synthesis_node(state: CardioPalState) -> Dict[str, Any]:
        with session_factory() as db:
            return run_sbar_synthesis_agent(state, db)

    def human_review_checkpoint_node(state: CardioPalState) -> Dict[str, Any]:
        with session_factory() as db:
            event_id = state["event_id"]
            patient_id = state["patient_id"]
            now = datetime.now(timezone.utc)
            exec_row = AgentExecution(
                event_id=event_id,
                patient_id=patient_id,
                agent_name="human_review",
                step_order=7,
                status="requires_review",
                started_at=now,
                completed_at=now,
                duration_ms=1,
                input_summary={"sbar_ready": not (state.get("sbar_report") or {}).get("failed")},
                output_summary={"checkpoint": "paused_for_human_approval"},
                tool_calls=[],
                token_usage={},
            )
            db.add(exec_row)
            event = db.query(CardiacEvent).filter(CardiacEvent.event_id == event_id).first()
            if event:
                has_errors = bool(state.get("errors"))
                event.workflow_status = "awaiting_review"
                if has_errors:
                    event.metadata_json = {**(event.metadata_json or {}), "partial_agent_failures": state.get("errors")}
            db.add(
                AuditLog(
                    event_id=event_id,
                    patient_id=patient_id,
                    actor_type="system",
                    actor_id="LANGGRAPH-ORCHESTRATOR",
                    agent_name="human_review",
                    operation="human_review_requested",
                    workflow_transition="analyzing -> awaiting_review",
                    status="pending_review",
                    details={"errors": state.get("errors", [])},
                )
            )
            db.commit()
            trace_ev = {
                "type": "agent_status",
                "event_id": event_id,
                "agent_name": "human_review",
                "status": "requires_review",
                "timestamp": now.isoformat(),
            }
            ws_manager.emit_sync("trace", trace_ev)
            ws_manager.emit_sync(
                "events",
                {"type": "event_updated", "event_id": event_id, "workflow_status": "awaiting_review"},
            )
            return {
                "agent_status": {"human_review": "requires_review"},
                "review_status": "pending_review",
                "trace_events": [trace_ev],
            }

    def simulated_execution_node(state: CardioPalState) -> Dict[str, Any]:
        # Only reached after explicit human approval resumes the LangGraph thread
        return {
            "agent_status": {"simulated_execution": "completed"},
            "review_status": "approved",
        }

    builder = StateGraph(CardioPalState)
    builder.add_node("orchestrator_init", orchestrator_init_node)
    builder.add_node("clinical_triage", clinical_triage_node)
    builder.add_node("ehr_synthesizer", ehr_synthesizer_node)
    builder.add_node("guideline_safety", guideline_safety_node)
    builder.add_node("clinical_validation", clinical_validation_node)
    builder.add_node("sbar_synthesis", sbar_synthesis_node)
    builder.add_node("human_review_checkpoint", human_review_checkpoint_node)
    builder.add_node("simulated_execution", simulated_execution_node)

    builder.add_edge(START, "orchestrator_init")
    # Parallel branch fan-out
    builder.add_edge("orchestrator_init", "clinical_triage")
    builder.add_edge("orchestrator_init", "ehr_synthesizer")
    # Converge into Guideline & Drug Safety Agent
    builder.add_edge(["clinical_triage", "ehr_synthesizer"], "guideline_safety")
    builder.add_edge("guideline_safety", "clinical_validation")
    builder.add_edge("clinical_validation", "sbar_synthesis")
    builder.add_edge("sbar_synthesis", "human_review_checkpoint")
    builder.add_edge("human_review_checkpoint", "simulated_execution")
    builder.add_edge("simulated_execution", END)

    return builder.compile(checkpointer=_checkpointer, interrupt_before=["simulated_execution"])


def run_cardiopal_workflow(
    db: Session,
    event_id: str,
    simulate_agent_failure: Optional[str] = None,
    force_rerun: bool = False,
    session_factory: Callable[[], Session] = SessionLocal,
) -> Dict[str, Any]:
    event = db.query(CardiacEvent).filter(CardiacEvent.event_id == event_id).first()
    if not event:
        raise ValueError(f"Event '{event_id}' not found.")

    if force_rerun or db.query(AgentExecution).filter(AgentExecution.event_id == event_id).count() > 0:
        # Clear previous execution rows for clean idempotent re-run trace
        db.query(AgentExecution).filter(AgentExecution.event_id == event_id).delete()
        db.query(AgentOutput).filter(AgentOutput.event_id == event_id).delete()
        db.commit()

    graph = build_cardiopal_graph(session_factory=session_factory)
    initial_state: CardioPalState = {
        "event_id": event.event_id,
        "patient_id": event.patient_id,
        "simulate_agent_failure": simulate_agent_failure,
        "agent_status": {},
        "errors": [],
        "trace_events": [],
        "review_status": "pending",
        "approval_record": None,
    }
    config = {"configurable": {"thread_id": f"cardiopal-{event.event_id}"}}
    final_state = graph.invoke(initial_state, config=config)

    # Refresh DB view and return full trace summary
    db.expire_all()
    return {
        "event_id": event.event_id,
        "patient_id": event.patient_id,
        "workflow_status": "awaiting_review",
        "agent_status": final_state.get("agent_status", {}),
        "errors": final_state.get("errors", []),
        "sbar_report_id": (final_state.get("sbar_report") or {}).get("report_id"),
        "validation_status": (final_state.get("validation_results") or {}).get("validation_status"),
        "paused_at_human_review": True,
    }
