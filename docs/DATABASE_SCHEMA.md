# CardioPal Database Schema

CardioPal uses SQLAlchemy 2.0 + Alembic migrations supporting PostgreSQL (with `pgvector`) and automatic SQLite fallback (`backend/cardiopal.db`). All tables use UUID primary keys and `created_at` / `updated_at` timestamps.

## Tables (16)

1. `patients`: Synthetic demographics, baseline HR/BP/SpO2/QTc, comorbidities, medical history, prior ECG summary.
2. `encounters`: FHIR-inspired `Encounter` metadata linked to `patients.patient_id`.
3. `cardiac_events`: Simulated cardiac telemetry events with `event_id`, `idempotency_key`, `priority`, `workflow_status`, intervals, and signal quality.
4. `telemetry_samples`: NumPy-generated synthetic Lead II waveform arrays (`samples`, `timestamps_ms`, `annotations`).
5. `vital_observations`: Historical vital observations (`Observation` FHIR payload).
6. `laboratory_results`: Electrolytes (K+, Mg2+), renal (Creatinine, eGFR), Troponin, INR, BNP with abnormal flags.
7. `medications`: Medication statements including intentional `conflicting` status scenarios.
8. `allergies`: `AllergyIntolerance` entries with severity and reaction.
9. `agent_executions`: Per-node execution timing, status, input/output summaries, tool calls, token usage, and errors.
10. `agent_outputs`: Structured Pydantic JSON payloads saved by each specialized agent.
11. `clinical_references`: Curated local reference chunks with metadata, URLs, keywords, and vector embeddings.
12. `validation_results`: Cross-validation status, passed checks, discrepancies, missing data, and safety conflicts.
13. `sbar_reports`: Concise and structured SBAR sections (`situation`, `background`, `assessment`, `recommendation`), review status, and disclaimer.
14. `review_decisions`: Immutable record of human reviewer approvals, rejections, modifications, and data requests.
15. `workflow_tasks`: Simulated follow-up tasks (`is_simulated=true`) created only after approval or data request.
16. `audit_logs`: Immutable chronological audit history indexed by `event_id` and `timestamp`.
