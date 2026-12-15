from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.entities import (
    AgentExecution,
    AuditLog,
    CardiacEvent,
    ReviewDecision,
    SbarReport,
    WorkflowTask,
)
from app.services.ws_manager import ws_manager


def process_human_review(
    db: Session,
    event_id: str,
    decision: str,  # approve | reject | modify | request_data
    reviewer_id: str,
    reviewer_name: str,
    reviewer_role: str,
    comments: str,
    checklist: Dict[str, bool],
    confirmed: bool,
    modified_notes: Optional[str] = None,
) -> Dict[str, Any]:
    if not confirmed:
        raise ValueError("Explicit confirmation is required for every human review decision.")

    event = db.query(CardiacEvent).filter(CardiacEvent.event_id == event_id).first()
    if not event:
        raise ValueError(f"Event '{event_id}' not found.")

    report = db.query(SbarReport).filter(SbarReport.event_id == event_id).first()
    if not report:
        raise ValueError(f"No SBAR report exists for event '{event_id}'. Run AI workflow analysis first.")

    prev_status = event.workflow_status
    now = datetime.now(timezone.utc)

    decision_row = ReviewDecision(
        event_id=event_id,
        report_id=report.report_id,
        decision=decision,
        reviewer_id=reviewer_id,
        reviewer_name=reviewer_name,
        reviewer_role=reviewer_role,
        comments=comments,
        checklist=checklist,
        confirmed=confirmed,
        decided_at=now,
    )
    db.add(decision_row)

    created_tasks: List[Dict[str, Any]] = []

    if decision == "approve":
        event.workflow_status = "approved"
        report.review_status = "approved"
        if modified_notes:
            report.reviewer_notes = modified_notes

        # Update human_review and record simulated_execution step
        hr_exec = (
            db.query(AgentExecution)
            .filter(AgentExecution.event_id == event_id, AgentExecution.agent_name == "human_review")
            .first()
        )
        if hr_exec:
            hr_exec.status = "completed"
            hr_exec.completed_at = now
            hr_exec.output_summary = {"decision": "approve", "reviewer": reviewer_name}

        sim_exec = AgentExecution(
            event_id=event_id,
            patient_id=event.patient_id,
            agent_name="simulated_execution",
            step_order=8,
            status="completed",
            started_at=now,
            completed_at=now,
            duration_ms=2,
            input_summary={"approved_by": reviewer_name},
            output_summary={"tasks_created": 3, "simulated_only": True},
            tool_calls=[{"tool_name": "create_simulated_workflow_task", "status": "success"}],
            token_usage={},
        )
        db.add(sim_exec)

        # Create simulated follow-up workflow tasks
        task_specs = [
            (
                "cardiology_review",
                f"Cardiology Review Request ({event_id})",
                f"Simulated cardiology review for {event.event_type.replace('_', ' ')} on {event.patient_id}. Reviewer note: {comments}",
                "Cardiology Team (Simulated)",
                event.priority,
            ),
            (
                "ecg_verification",
                f"12-Lead ECG & Telemetry Correlation ({event_id})",
                "Simulated reminder to verify single-lead telemetry strip against diagnostic ECG.",
                "Telemetry Nurse (Simulated)",
                "high" if event.priority in ("critical", "high") else "medium",
            ),
            (
                "clinical_documentation",
                f"Complete Simulated Event Documentation ({report.report_id})",
                "Simulated documentation sign-off for SBAR report and data-gap follow-up.",
                "Attending Clinician (Simulated)",
                "medium",
            ),
        ]
        for cat, title, desc, role, prio in task_specs:
            t_code = f"TSK-{uuid.uuid4().hex[:6].upper()}"
            task = WorkflowTask(
                task_id=t_code,
                event_id=event_id,
                patient_id=event.patient_id,
                task_category=cat,
                title=title,
                description=desc,
                assigned_role=role,
                priority=prio,
                status="pending",
                is_simulated=True,
            )
            db.add(task)
            created_tasks.append({"task_id": t_code, "title": title, "assigned_role": role, "priority": prio})

    elif decision == "reject":
        event.workflow_status = "rejected"
        report.review_status = "rejected"
        report.reviewer_notes = comments
    elif decision == "modify":
        report.review_status = "modified"
        report.reviewer_notes = modified_notes or comments
        event.workflow_status = "awaiting_review"
    elif decision == "request_data":
        event.workflow_status = "data_requested"
        report.review_status = "data_requested"
        report.reviewer_notes = comments
        t_code = f"TSK-{uuid.uuid4().hex[:6].upper()}"
        task = WorkflowTask(
            task_id=t_code,
            event_id=event_id,
            patient_id=event.patient_id,
            task_category="data_collection_reminder",
            title=f"Additional Data / Lab Verification ({event_id})",
            description=f"Reviewer requested additional data: {comments}",
            assigned_role="Care Coordinator (Simulated)",
            priority="high",
            status="pending",
            is_simulated=True,
        )
        db.add(task)
        created_tasks.append({"task_id": t_code, "title": task.title, "assigned_role": task.assigned_role, "priority": "high"})
    else:
        raise ValueError(f"Unsupported review decision: {decision}")

    db.add(
        AuditLog(
            event_id=event_id,
            patient_id=event.patient_id,
            actor_type="human",
            actor_id=reviewer_id,
            agent_name="human_review",
            operation=f"human_review_{decision}",
            workflow_transition=f"{prev_status} -> {event.workflow_status}",
            status="success",
            details={
                "reviewer_name": reviewer_name,
                "reviewer_role": reviewer_role,
                "comments": comments,
                "tasks_created": [t["task_id"] for t in created_tasks],
                "simulated_only": True,
            },
        )
    )
    db.commit()

    ws_manager.emit_sync(
        "events",
        {"type": "event_updated", "event_id": event_id, "workflow_status": event.workflow_status},
    )
    ws_manager.emit_sync(
        "trace",
        {
            "type": "human_review_decision",
            "event_id": event_id,
            "decision": decision,
            "workflow_status": event.workflow_status,
            "timestamp": now.isoformat(),
        },
    )

    return {
        "event_id": event_id,
        "report_id": report.report_id,
        "decision": decision,
        "workflow_status": event.workflow_status,
        "review_status": report.review_status,
        "tasks_created": created_tasks,
        "decided_at": now.isoformat(),
    }
