from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    DEMO_USERS,
    DemoUser,
    authenticate_demo_user,
    create_access_token,
    get_current_user,
)
from app.database.session import active_db_dialect, get_db
from app.models.entities import CardiacEvent, Patient, SbarReport, WorkflowTask
from app.schemas.domain import HealthResponse, LoginRequest
from app.simulation.engine import simulation_engine
from app.tools.mcp_adapter import mcp_adapter

router = APIRouter(prefix="/api", tags=["health-and-system"])


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)):
    settings = get_settings()
    connected = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        connected = False
    return HealthResponse(
        status="ok" if connected else "degraded",
        app_name=settings.APP_NAME,
        simulation_mode=settings.SIMULATION_MODE,
        ai_mode=settings.ai_mode_label,
        database_dialect=active_db_dialect,
        database_connected=connected,
        timestamp=datetime.now(timezone.utc),
    )


@router.get("/system/status")
def system_status(db: Session = Depends(get_db)):
    settings = get_settings()
    total_patients = db.query(Patient).count()
    total_events = db.query(CardiacEvent).count()
    awaiting_review = db.query(CardiacEvent).filter(CardiacEvent.workflow_status == "awaiting_review").count()
    total_reports = db.query(SbarReport).count()
    pending_tasks = db.query(WorkflowTask).filter(WorkflowTask.status == "pending").count()

    return {
        "app_name": settings.APP_NAME,
        "simulation_mode": settings.SIMULATION_MODE,
        "simulation_feed_running": simulation_engine.running,
        "integrations": {
            "llm_provider": {
                "name": settings.LLM_PROVIDER,
                "model": settings.OPENAI_MODEL if settings.has_openai_key else "deterministic-demo-engine",
                "status": "real" if settings.has_openai_key else "mocked_demo_fallback",
                "mode_label": settings.ai_mode_label,
            },
            "database": {
                "dialect": active_db_dialect,
                "status": "real_local" if active_db_dialect == "sqlite" else "real_postgres",
            },
            "ehr_service": {"status": "mocked_fhir_synthetic"},
            "cpoe_hospital_alerts": {"status": "disabled_simulation_only"},
            "observability": {
                "langsmith": "enabled" if (settings.LANGCHAIN_TRACING_V2 and settings.LANGCHAIN_API_KEY) else "optional_unconfigured",
                "langfuse": "enabled" if settings.LANGFUSE_PUBLIC_KEY else "optional_unconfigured",
            },
            "redis": {"status": "configured" if settings.REDIS_URL else "in_memory_fallback"},
        },
        "metrics": {
            "total_patients": total_patients,
            "total_events": total_events,
            "awaiting_review": awaiting_review,
            "reports_generated": total_reports,
            "pending_tasks": pending_tasks,
        },
        "disclaimer": "NOT HIPAA-CERTIFIED. Synthetic research and demonstration prototype only.",
    }


@router.post("/auth/login")
def demo_login(payload: LoginRequest):
    user = authenticate_demo_user(payload.username, payload.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid demonstration credentials.",
        )
    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": user.model_dump()}


@router.get("/auth/me")
def get_me(user: DemoUser = Depends(get_current_user)):
    return {
        "user": user.model_dump(),
        "available_demo_accounts": [
            {"username": k, "role": v["role"], "display_name": v["display_name"]}
            for k, v in DEMO_USERS.items()
        ],
    }


@router.get("/mcp/tools")
def list_mcp_tools():
    return {"tools": mcp_adapter.list_tools()}
