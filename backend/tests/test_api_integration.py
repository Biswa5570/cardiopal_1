from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_full_api_integration_journey():
    with TestClient(app) as client:
        # 1. Health & System Status
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["simulation_mode"] is True

        s = client.get("/api/system/status")
        assert s.status_code == 200
        assert s.json()["metrics"]["total_patients"] >= 8

        # 2. Auth & RBAC check
        obs_res = client.post(
            "/api/simulation/generate-event",
            headers={"X-Demo-User": "observer"},
            json={"patient_id": "PAT-1001"},
        )
        assert obs_res.status_code == 403

        # 3. Patients & EHR
        pats = client.get("/api/patients")
        assert pats.status_code == 200
        assert len(pats.json()["items"]) >= 8

        p_detail = client.get("/api/patients/PAT-1004")
        assert p_detail.status_code == 200
        assert p_detail.json()["patient"]["patient_id"] == "PAT-1004"

        timeline = client.get("/api/patients/PAT-1001/timeline")
        assert timeline.status_code == 200
        assert len(timeline.json()["items"]) >= 1

        # 4. Generate Synthetic Cardiac Event
        gen = client.post(
            "/api/simulation/generate-event",
            headers={"X-Demo-User": "clinician"},
            json={"patient_id": "PAT-1002", "scenario": "possible_atrial_fibrillation_pattern"},
        )
        assert gen.status_code == 200
        new_event_id = gen.json()["generated"]["event_id"]

        # 5. Fetch Waveform & Event Details
        ev_detail = client.get(f"/api/events/{new_event_id}")
        assert ev_detail.status_code == 200
        assert ev_detail.json()["waveform"]["is_synthetic"] is True
        assert len(ev_detail.json()["waveform"]["samples"]) > 100

        # 6. Execute LangGraph Multi-Agent Workflow
        analyze = client.post(f"/api/events/{new_event_id}/analyze", json={})
        assert analyze.status_code == 200
        assert analyze.json()["paused_at_human_review"] is True

        # 7. Check Agent Trace & Report & PDF
        trace = client.get(f"/api/events/{new_event_id}/agent-trace")
        assert trace.status_code == 200
        assert len(trace.json()["nodes"]) == 8

        rpt = client.get(f"/api/events/{new_event_id}/report")
        assert rpt.status_code == 200
        assert rpt.json()["review_status"] == "pending_review"

        pdf = client.get(f"/api/events/{new_event_id}/report/pdf")
        assert pdf.status_code == 200
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content[:4] == b"%PDF"

        # 8. Human Review Approval -> Simulated Tasks -> Audit
        rev = client.post(
            f"/api/events/{new_event_id}/review/approve",
            headers={"X-Demo-User": "reviewer"},
            json={
                "comments": "Integration test approval confirmed.",
                "checklist": {"telemetry_reviewed": True, "ehr_checked": True},
                "confirmed": True,
            },
        )
        assert rev.status_code == 200
        assert rev.json()["workflow_status"] == "approved"
        tasks = rev.json()["tasks_created"]
        assert len(tasks) >= 1

        task_id = tasks[0]["task_id"]
        comp = client.post(f"/api/workflow/tasks/{task_id}/complete", json={"notes": "Done in test"})
        assert comp.status_code == 200
        assert comp.json()["status"] == "completed"

        audit = client.get(f"/api/audit/{new_event_id}")
        assert audit.status_code == 200
        assert len(audit.json()["items"]) >= 4
