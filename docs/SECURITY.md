# CardioPal Security, Safety & Privacy Boundaries

## Clinical Safety Boundary
- **Not a Medical Device:** CardioPal is strictly a research and hackathon demonstration platform.
- **Synthetic Data Only:** Never enter Protected Health Information (PHI) or real patient records.
- **No Autonomous Orders:** CardioPal cannot prescribe medication doses, execute CPOE orders, or send hospital alerts.
- **Mandatory Human Checkpoint:** The LangGraph `interrupt_before=["simulated_execution"]` barrier ensures no simulated downstream workflow task is created without explicit human confirmation.

## Engineering Controls Implemented
- **Environment Secrets:** API keys (`OPENAI_API_KEY`, `SECRET_KEY`) are read from environment variables and excluded via `.gitignore`.
- **Input Validation & Sanitization:** All REST payloads use Pydantic v2 schemas; user comments and notes are sanitized against script injection.
- **Demo RBAC:** 4 roles (`Administrator`, `Clinician Demo User`, `Reviewer`, `Read-only Observer`) restrict write/analyze/review endpoints (`403 Forbidden` for observers).
- **Rate Limiting & CORS:** Sliding-window API rate limiter and explicit `CORS_ORIGINS` configuration.
- **Log Redaction & Immutable Audit:** Sensitive headers/keys are redacted in structured logs; review decisions and workflow transitions are recorded in `audit_logs`.
