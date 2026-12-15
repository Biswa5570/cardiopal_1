from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.entities import AgentExecution, AgentOutput, AuditLog
from app.services.ws_manager import ws_manager


def record_agent_start(
    db: Session,
    event_id: str,
    patient_id: str,
    agent_name: str,
    step_order: int,
    input_summary: Dict[str, Any],
) -> AgentExecution:
    now = datetime.now(timezone.utc)
    exec_row = AgentExecution(
        event_id=event_id,
        patient_id=patient_id,
        agent_name=agent_name,
        step_order=step_order,
        status="running",
        started_at=now,
        input_summary=input_summary,
        output_summary={},
        tool_calls=[],
        token_usage={},
    )
    db.add(exec_row)
    db.commit()
    db.refresh(exec_row)

    ws_manager.emit_sync(
        "trace",
        {
            "type": "agent_status",
            "event_id": event_id,
            "agent_name": agent_name,
            "status": "running",
            "timestamp": now.isoformat(),
        },
    )
    return exec_row


def record_agent_finish(
    db: Session,
    exec_row: AgentExecution,
    status: str,
    output_payload: Dict[str, Any],
    output_summary: Dict[str, Any],
    tool_calls: List[Dict[str, Any]],
    sources: List[str],
    token_usage: Optional[Dict[str, Any]] = None,
    error_message: Optional[str] = None,
    is_partial: bool = False,
) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    started = exec_row.started_at.replace(tzinfo=timezone.utc) if exec_row.started_at else now
    duration_ms = max(1, int((now - started).total_seconds() * 1000))

    exec_row.status = status
    exec_row.completed_at = now
    exec_row.duration_ms = duration_ms
    exec_row.output_summary = output_summary
    exec_row.tool_calls = tool_calls
    exec_row.token_usage = token_usage or {}
    exec_row.error_message = error_message

    out_row = AgentOutput(
        event_id=exec_row.event_id,
        agent_name=exec_row.agent_name,
        schema_version="1.0",
        payload=output_payload,
        sources=sources,
        is_partial=is_partial,
    )
    db.add(out_row)

    db.add(
        AuditLog(
            event_id=exec_row.event_id,
            patient_id=exec_row.patient_id,
            actor_type="agent",
            actor_id=exec_row.agent_name,
            agent_name=exec_row.agent_name,
            operation=f"{exec_row.agent_name}_execution",
            workflow_transition=f"running -> {status}",
            status="success" if status in ("completed", "requires_review") else "error",
            duration_ms=duration_ms,
            details={"tool_calls_count": len(tool_calls), "error": error_message},
        )
    )
    db.commit()

    trace_event = {
        "type": "agent_status",
        "event_id": exec_row.event_id,
        "agent_name": exec_row.agent_name,
        "status": status,
        "duration_ms": duration_ms,
        "tool_calls": tool_calls,
        "error": error_message,
        "timestamp": now.isoformat(),
    }
    ws_manager.emit_sync("trace", trace_event)
    return trace_event
