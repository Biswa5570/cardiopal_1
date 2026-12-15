from __future__ import annotations

import asyncio
import random
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.session import SessionLocal
from app.models.entities import AuditLog, CardiacEvent, Patient, TelemetrySample
from app.simulation.ecg_generator import generate_synthetic_ecg
from app.services.ws_manager import ws_manager

SIMULATION_SCENARIOS = [
    ("tachycardia_alert", "high", "sinus_tachycardia", 132.0, 118, 74, 95.0, 152, 92, 446, "acceptable"),
    ("bradycardia_alert", "high", "sinus_bradycardia", 43.0, 102, 64, 95.0, 218, 96, 428, "acceptable"),
    ("irregular_rhythm_alert", "medium", "irregular_rhythm", 86.0, 124, 76, 97.0, 166, 114, 454, "acceptable"),
    ("possible_atrial_fibrillation_pattern", "high", "atrial_fibrillation_pattern", 124.0, 112, 70, 95.0, None, 92, 450, "acceptable"),
    ("possible_ventricular_rhythm_alert", "critical", "ventricular_rhythm_alert", 148.0, 96, 60, 92.0, None, 142, 498, "acceptable"),
    ("signal_artifact", "low", "signal_artifact", 142.0, 120, 74, 98.0, None, None, None, "poor_artifact"),
    ("normal_telemetry_sample", "low", "normal_sinus", 72.0, 118, 74, 99.0, 158, 88, 418, "good"),
    ("inconclusive_telemetry", "medium", "inconclusive_signal", None, 116, 72, 97.0, None, None, None, "inconclusive_dropout"),
]


class SimulationEngine:
    def __init__(self) -> None:
        self.running: bool = False
        self._task: Optional[asyncio.Task] = None

    def generate_event(
        self,
        db: Session,
        patient_id: Optional[str] = None,
        scenario: Optional[str] = None,
    ) -> Dict[str, Any]:
        patients = db.query(Patient).all()
        if not patients:
            raise ValueError("No synthetic patients available. Seed the database first.")

        patient = (
            next((p for p in patients if p.patient_id == patient_id), None)
            if patient_id
            else random.choice(patients)
        )
        if not patient:
            raise ValueError(f"Patient '{patient_id}' not found.")

        chosen = (
            next((s for s in SIMULATION_SCENARIOS if s[0] == scenario), None)
            if scenario
            else random.choice(SIMULATION_SCENARIOS)
        )
        if not chosen:
            chosen = random.choice(SIMULATION_SCENARIOS)

        ev_type, prio, preset, hr, sbp, dbp, spo2, pr, qrs, qtc, quality = chosen
        event_id = f"EVT-{uuid.uuid4().hex[:6].upper()}"
        now = datetime.now(timezone.utc)

        event = CardiacEvent(
            event_id=event_id,
            patient_id=patient.patient_id,
            idempotency_key=f"sim-{event_id}",
            event_type=ev_type,
            scenario_tag=f"sim_{ev_type}",
            priority=prio,
            workflow_status="ingested",
            source_device="SIM-TELEMETRY-ENGINE",
            heart_rate=hr,
            bp_systolic=sbp,
            bp_diastolic=dbp,
            spo2=spo2,
            pr_interval_ms=pr,
            qrs_duration_ms=qrs,
            qtc_ms=qtc,
            signal_quality=quality,
            waveform_preset=preset,
            event_timestamp=now,
            metadata_json={"generated_by": "SimulationEngine", "is_synthetic": True},
        )
        db.add(event)

        waveform = generate_synthetic_ecg(
            preset=preset,
            heart_rate=hr or 74.0,
            duration_seconds=6.0,
            sampling_rate_hz=250,
            seed=random.randint(1, 99999),
        )
        db.add(
            TelemetrySample(
                event_id=event_id,
                lead_name=waveform["lead_name"],
                sampling_rate_hz=waveform["sampling_rate_hz"],
                duration_seconds=waveform["duration_seconds"],
                preset=waveform["preset"],
                samples=waveform["samples"],
                timestamps_ms=waveform["timestamps_ms"],
                annotations=waveform["annotations"],
                is_synthetic=True,
            )
        )
        db.add(
            AuditLog(
                event_id=event_id,
                patient_id=patient.patient_id,
                actor_type="simulation",
                actor_id="SIM-ENGINE",
                operation="synthetic_event_generated",
                workflow_transition="none -> ingested",
                status="success",
                details={"event_type": ev_type, "priority": prio, "preset": preset},
            )
        )
        db.commit()

        payload = {
            "type": "event_created",
            "event_id": event_id,
            "patient_id": patient.patient_id,
            "event_type": ev_type,
            "priority": prio,
            "workflow_status": "ingested",
            "event_timestamp": now.isoformat(),
        }
        ws_manager.emit_sync("events", payload)
        return payload

    async def _loop(self) -> None:
        settings = get_settings()
        while self.running:
            await asyncio.sleep(max(5, settings.SIMULATION_INTERVAL_SECONDS))
            if not self.running:
                break
            try:
                with SessionLocal() as db:
                    self.generate_event(db)
            except Exception:
                pass

    def start(self) -> bool:
        if not self.running:
            self.running = True
            self._task = asyncio.create_task(self._loop())
        return self.running

    def stop(self) -> bool:
        self.running = False
        if self._task and not self._task.done():
            self._task.cancel()
            self._task = None
        return self.running


simulation_engine = SimulationEngine()
