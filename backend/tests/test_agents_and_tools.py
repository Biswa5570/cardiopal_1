from __future__ import annotations

import os
import tempfile

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.agents.orchestrator import run_cardiopal_workflow
from app.database.session import Base
from app.models.entities import AuditLog, CardiacEvent, SbarReport, WorkflowTask
from app.schemas.domain import CreateEventRequest
from app.services.pdf_export import generate_sbar_pdf_bytes
from app.services.review_service import process_human_review
from app.simulation.ecg_generator import generate_synthetic_ecg
from app.tools.clinical_tools import (
    PatientIdInput,
    RetrieveReferenceInput,
    get_patient_labs,
    get_patient_medications,
    get_patient_record,
    retrieve_clinical_reference,
)
from app.tools.mcp_adapter import mcp_adapter
from scripts.seed_db import seed_database


@pytest.fixture()
def temp_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    url = f"sqlite:///{path}"
    eng = create_engine(url, connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=eng)
    import app.models.entities  # noqa: F401

    Base.metadata.create_all(bind=eng)
    with TestingSession() as db:
        seed_database(db, run_sample_workflows=False)
    yield TestingSession
    eng.dispose()
    if os.path.exists(path):
        os.remove(path)


def test_pydantic_event_validation():
    req = CreateEventRequest(
        patient_id="PAT-1001",
        event_type="tachycardia_alert",
        priority="high",
        heart_rate=135.0,
    )
    assert req.heart_rate == 135.0
    with pytest.raises(Exception):
        CreateEventRequest(patient_id="PAT-1001", event_type="tachycardia_alert", priority="invalid_prio")


def test_ecg_waveform_generation():
    wf = generate_synthetic_ecg(preset="atrial_fibrillation_pattern", heart_rate=125.0, duration_seconds=4.0, sampling_rate_hz=250)
    assert wf["is_synthetic"] is True
    assert len(wf["samples"]) == 1000
    assert len(wf["timestamps_ms"]) == 1000


def test_patient_tools_and_mcp_adapter(temp_db):
    with temp_db() as db:
        rec = get_patient_record(db, PatientIdInput(patient_id="PAT-1002"))
        assert rec["found"] is True
        assert rec["patient"]["is_synthetic"] is True

        labs = get_patient_labs(db, PatientIdInput(patient_id="PAT-1002"))
        assert labs["count"] >= 4

        meds = get_patient_medications(db, PatientIdInput(patient_id="PAT-1002"))
        assert meds["count"] >= 3

        refs = retrieve_clinical_reference(db, RetrieveReferenceInput(query="atrial fibrillation potassium", top_k=2))
        assert refs["count"] == 2

        mcp_tools = mcp_adapter.list_tools()
        assert len(mcp_tools) == 13
        mcp_res = mcp_adapter.call_tool("get_patient_record", {"patient_id": "PAT-1001"}, db)
        assert mcp_res["isError"] is False
        assert mcp_res["structuredContent"]["found"] is True


def test_langgraph_workflow_human_checkpoint_and_review(temp_db):
    with temp_db() as db:
        # Run workflow for PAT-1002 conflicting medication/hypokalemia event EVT-2005
        res = run_cardiopal_workflow(db, "EVT-2005", session_factory=temp_db)
        assert res["workflow_status"] == "awaiting_review"
        assert res["paused_at_human_review"] is True
        assert res["validation_status"] in ("Conflicting information", "Requires manual verification")

        # Verify no tasks exist prior to human approval
        tasks_before = db.query(WorkflowTask).filter(WorkflowTask.event_id == "EVT-2005").count()
        assert tasks_before == 0

        report = db.query(SbarReport).filter(SbarReport.event_id == "EVT-2005").first()
        assert report is not None
        assert "SIMULATION-ONLY" in report.disclaimer

        # Verify confirmation is mandatory
        with pytest.raises(ValueError):
            process_human_review(
                db=db,
                event_id="EVT-2005",
                decision="approve",
                reviewer_id="USR-REV-01",
                reviewer_name="Dr. Marcus Chen",
                reviewer_role="Reviewer",
                comments="Attempt without confirm",
                checklist={},
                confirmed=False,
            )

        # Approve with explicit confirmation
        approved = process_human_review(
            db=db,
            event_id="EVT-2005",
            decision="approve",
            reviewer_id="USR-REV-01",
            reviewer_name="Dr. Marcus Chen",
            reviewer_role="Reviewer",
            comments="Verified wide-complex telemetry and hypokalemia flags.",
            checklist={"telemetry_reviewed": True},
            confirmed=True,
        )
        assert approved["workflow_status"] == "approved"
        assert len(approved["tasks_created"]) == 3

        # Verify PDF generation works
        pdf_bytes = generate_sbar_pdf_bytes(report.full_payload)
        assert pdf_bytes[:4] == b"%PDF"

        # Verify audit records exist
        audit_count = db.query(AuditLog).filter(AuditLog.event_id == "EVT-2005").count()
        assert audit_count >= 5


def test_partial_agent_failure_resilience(temp_db):
    with temp_db() as db:
        res = run_cardiopal_workflow(
            db,
            "EVT-2001",
            simulate_agent_failure="ehr_synthesizer",
            force_rerun=True,
            session_factory=temp_db,
        )
        assert res["agent_status"]["clinical_triage"] == "completed"
        assert res["agent_status"]["ehr_synthesizer"] == "failed"
        assert len(res["errors"]) == 1
        assert res["validation_status"] == "Insufficient data"
        ev = db.query(CardiacEvent).filter(CardiacEvent.event_id == "EVT-2001").first()
        assert ev.workflow_status == "awaiting_review"
