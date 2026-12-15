from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.security import DemoUser, require_permission
from app.database.session import get_db
from app.models.entities import AgentExecution, AuditLog, ReviewDecision

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
def list_audit_logs(
    event_id: Optional[str] = None,
    agent_name: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    query = db.query(AuditLog)
    if event_id:
        query = query.filter(AuditLog.event_id == event_id)
    if agent_name:
        query = query.filter(AuditLog.agent_name == agent_name)
    if status:
        query = query.filter(AuditLog.status == status)

    total = query.count()
    logs = query.order_by(AuditLog.timestamp.desc()).offset(offset).limit(limit).all()

    # Compute observability summary stats
    all_execs = db.query(AgentExecution).all()
    total_execs = len(all_execs)
    failed_execs = sum(1 for e in all_execs if e.status == "failed")
    durations = [e.duration_ms for e in all_execs if e.duration_ms is not None]
    avg_duration_ms = round(sum(durations) / len(durations), 1) if durations else 0.0
    total_tokens = sum((e.token_usage or {}).get("total_tokens", 0) for e in all_execs)
    failed_tools = sum(
        1
        for e in all_execs
        for tc in (e.tool_calls or [])
        if tc.get("status") == "error"
    )
    decisions = db.query(ReviewDecision).all()
    decision_counts = {
        "approve": sum(1 for d in decisions if d.decision == "approve"),
        "reject": sum(1 for d in decisions if d.decision == "reject"),
        "modify": sum(1 for d in decisions if d.decision == "modify"),
        "request_data": sum(1 for d in decisions if d.decision == "request_data"),
    }

    return {
        "items": [
            {
                "id": log_row.id,
                "event_id": log_row.event_id,
                "patient_id": log_row.patient_id,
                "actor_type": log_row.actor_type,
                "actor_id": log_row.actor_id,
                "agent_name": log_row.agent_name,
                "operation": log_row.operation,
                "workflow_transition": log_row.workflow_transition,
                "status": log_row.status,
                "duration_ms": log_row.duration_ms,
                "details": log_row.details,
                "timestamp": log_row.timestamp.isoformat(),
            }
            for log_row in logs
        ],
        "meta": {"total": total, "limit": limit, "offset": offset},
        "observability": {
            "total_executions": total_execs,
            "failed_executions": failed_execs,
            "success_rate": round(((total_execs - failed_execs) / total_execs) * 100, 1) if total_execs else 100.0,
            "avg_duration_ms": avg_duration_ms,
            "failed_tool_calls": failed_tools,
            "total_tokens": total_tokens,
            "review_statistics": decision_counts,
        },
    }


@router.get("/{event_id}")
def get_event_audit(
    event_id: str,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.event_id == event_id)
        .order_by(AuditLog.timestamp.asc())
        .all()
    )
    return {
        "event_id": event_id,
        "items": [
            {
                "id": log_row.id,
                "actor_type": log_row.actor_type,
                "actor_id": log_row.actor_id,
                "agent_name": log_row.agent_name,
                "operation": log_row.operation,
                "workflow_transition": log_row.workflow_transition,
                "status": log_row.status,
                "duration_ms": log_row.duration_ms,
                "details": log_row.details,
                "timestamp": log_row.timestamp.isoformat(),
            }
            for log_row in logs
        ],
    }
