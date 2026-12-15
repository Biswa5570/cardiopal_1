from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import DemoUser, require_permission
from app.database.session import get_db
from app.models.entities import AgentExecution, AuditLog, CardiacEvent

router = APIRouter(prefix="/api", tags=["agents"])

AGENT_CATALOG = [
    ("orchestrator", "LangGraph Orchestrator", "Coordinates parallel and sequential agent execution and human checkpoints."),
    ("clinical_triage", "Clinical Triage Agent", "Analyzes simulated telemetry waveform metrics against patient baseline."),
    ("ehr_synthesizer", "EHR Deep Synthesizer", "Retrieves FHIR-inspired patient history, labs, medications, and timelines."),
    ("guideline_safety", "Guideline & Drug Safety Agent", "Queries curated clinical reference RAG store and mock drug interaction rules."),
    ("clinical_validation", "Clinical Validation Agent", "Cross-checks agent alignment, freshness, missing labs, and discrepancies."),
    ("sbar_synthesis", "CarePlan & SBAR Synthesis Agent", "Generates concise & detailed SBAR report with source traceability."),
    ("human_review", "Human Review Checkpoint", "Mandatory human-in-the-loop approval pause before simulated execution."),
    ("simulated_execution", "Simulated Order Queue", "Creates mock follow-up workflow tasks strictly after approval."),
]


@router.get("/agents/status")
def get_agents_status(
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    items = []
    for agent_key, label, desc in AGENT_CATALOG:
        latest = (
            db.query(AgentExecution)
            .filter(AgentExecution.agent_name == agent_key)
            .order_by(AgentExecution.created_at.desc())
            .first()
        )
        total_runs = db.query(AgentExecution).filter(AgentExecution.agent_name == agent_key).count()
        failed_runs = (
            db.query(AgentExecution)
            .filter(AgentExecution.agent_name == agent_key, AgentExecution.status == "failed")
            .count()
        )
        items.append(
            {
                "agent_name": agent_key,
                "display_name": label,
                "description": desc,
                "latest_status": latest.status if latest else "waiting",
                "last_event_id": latest.event_id if latest else None,
                "last_duration_ms": latest.duration_ms if latest else None,
                "last_run_at": latest.completed_at.isoformat() if (latest and latest.completed_at) else None,
                "total_runs": total_runs,
                "failed_runs": failed_runs,
            }
        )
    return {"agents": items}


@router.get("/events/{event_id}/agent-trace")
def get_event_agent_trace(
    event_id: str,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    event = db.query(CardiacEvent).filter(CardiacEvent.event_id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail=f"Event '{event_id}' not found.")

    executions = (
        db.query(AgentExecution)
        .filter(AgentExecution.event_id == event_id)
        .order_by(AgentExecution.step_order.asc(), AgentExecution.created_at.asc())
        .all()
    )
    audit_entries = (
        db.query(AuditLog)
        .filter(AuditLog.event_id == event_id)
        .order_by(AuditLog.timestamp.asc())
        .all()
    )

    exec_map = {ex.agent_name: ex for ex in executions}
    nodes = []
    for idx, (agent_key, label, desc) in enumerate(AGENT_CATALOG):
        ex = exec_map.get(agent_key)
        nodes.append(
            {
                "agent_name": agent_key,
                "display_name": label,
                "description": desc,
                "step_order": ex.step_order if ex else idx + 1,
                "status": ex.status if ex else "waiting",
                "started_at": ex.started_at.isoformat() if (ex and ex.started_at) else None,
                "completed_at": ex.completed_at.isoformat() if (ex and ex.completed_at) else None,
                "duration_ms": ex.duration_ms if ex else None,
                "input_summary": ex.input_summary if ex else {},
                "output_summary": ex.output_summary if ex else {},
                "tool_calls": ex.tool_calls if ex else [],
                "token_usage": ex.token_usage if ex else {},
                "error_message": ex.error_message if ex else None,
            }
        )

    trace = [
        {
            "id": a.id,
            "timestamp": a.timestamp.isoformat(),
            "actor_type": a.actor_type,
            "actor_id": a.actor_id,
            "agent_name": a.agent_name,
            "operation": a.operation,
            "workflow_transition": a.workflow_transition,
            "status": a.status,
            "duration_ms": a.duration_ms,
            "details": a.details,
        }
        for a in audit_entries
    ]

    return {
        "event_id": event_id,
        "patient_id": event.patient_id,
        "workflow_status": event.workflow_status,
        "nodes": nodes,
        "trace": trace,
    }
