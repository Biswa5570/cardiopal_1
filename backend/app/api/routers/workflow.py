from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agents.orchestrator import run_cardiopal_workflow
from app.core.config import get_settings
from app.core.security import DemoUser, require_permission, sanitize_text
from app.database.session import get_db
from app.models.entities import AuditLog, WorkflowTask
from app.schemas.domain import CompleteTaskRequest, GenerateSimEventRequest, SimulationToggleResponse
from app.simulation.engine import simulation_engine

router = APIRouter(prefix="/api", tags=["workflow-and-simulation"])


@router.get("/workflow/tasks")
def list_workflow_tasks(
    status: Optional[str] = None,
    event_id: Optional[str] = None,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("read")),
):
    query = db.query(WorkflowTask)
    if status:
        query = query.filter(WorkflowTask.status == status)
    if event_id:
        query = query.filter(WorkflowTask.event_id == event_id)
    tasks = query.order_by(WorkflowTask.created_at.desc()).all()
    return {
        "items": [
            {
                "task_id": t.task_id,
                "event_id": t.event_id,
                "patient_id": t.patient_id,
                "task_category": t.task_category,
                "title": t.title,
                "description": t.description,
                "assigned_role": t.assigned_role,
                "priority": t.priority,
                "status": t.status,
                "is_simulated": t.is_simulated,
                "completed_by": t.completed_by,
                "completed_at": t.completed_at.isoformat() if t.completed_at else None,
                "created_at": t.created_at.isoformat(),
            }
            for t in tasks
        ],
        "total": len(tasks),
    }


@router.post("/workflow/tasks/{task_id}/complete")
def complete_workflow_task(
    task_id: str,
    body: Optional[CompleteTaskRequest] = None,
    db: Session = Depends(get_db),
    user: DemoUser = Depends(require_permission("task_complete")),
):
    task = db.query(WorkflowTask).filter(WorkflowTask.task_id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail=f"Workflow task '{task_id}' not found.")
    if task.status == "completed":
        return {"task_id": task.task_id, "status": "completed", "already_completed": True}

    now = datetime.now(timezone.utc)
    task.status = "completed"
    task.completed_by = user.display_name
    task.completed_at = now
    db.add(
        AuditLog(
            event_id=task.event_id,
            patient_id=task.patient_id,
            actor_type="human",
            actor_id=user.user_id,
            operation="simulated_task_completed",
            workflow_transition="pending -> completed",
            status="success",
            details={
                "task_id": task.task_id,
                "notes": sanitize_text(body.notes) if body and body.notes else None,
                "simulated_only": True,
            },
        )
    )
    db.commit()
    return {"task_id": task.task_id, "status": "completed", "completed_by": task.completed_by, "completed_at": now.isoformat()}


@router.get("/simulation/status")
def get_simulation_status():
    settings = get_settings()
    return {
        "running": simulation_engine.running,
        "interval_seconds": settings.SIMULATION_INTERVAL_SECONDS,
        "simulation_mode": settings.SIMULATION_MODE,
    }


@router.post("/simulation/start", response_model=SimulationToggleResponse)
async def start_simulation(
    _: DemoUser = Depends(require_permission("simulate")),
):
    settings = get_settings()
    running = simulation_engine.start()
    return SimulationToggleResponse(
        running=running,
        interval_seconds=settings.SIMULATION_INTERVAL_SECONDS,
        message="Background synthetic telemetry event feed started.",
    )


@router.post("/simulation/stop", response_model=SimulationToggleResponse)
async def stop_simulation(
    _: DemoUser = Depends(require_permission("simulate")),
):
    settings = get_settings()
    running = simulation_engine.stop()
    return SimulationToggleResponse(
        running=running,
        interval_seconds=settings.SIMULATION_INTERVAL_SECONDS,
        message="Background synthetic telemetry event feed paused.",
    )


@router.post("/simulation/generate-event")
def generate_simulation_event(
    body: Optional[GenerateSimEventRequest] = None,
    db: Session = Depends(get_db),
    _: DemoUser = Depends(require_permission("simulate")),
):
    req = body or GenerateSimEventRequest()
    try:
        generated = simulation_engine.generate_event(db, patient_id=req.patient_id, scenario=req.scenario)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    analysis = None
    if req.auto_analyze:
        analysis = run_cardiopal_workflow(db, generated["event_id"])

    return {"generated": generated, "analysis": analysis}
