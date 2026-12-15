# CardioPal REST & WebSocket API Documentation

Base URL: `http://localhost:8000` (Swagger UI available at `/docs`)

## Authentication & Demo RBAC
All endpoints support either `Authorization: Bearer <token>` (obtained from `POST /api/auth/login`) or the `X-Demo-User` header (`admin`, `clinician`, `reviewer`, `observer`).

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/api/health` | GET | Health, AI mode, database dialect & connectivity |
| `/api/system/status` | GET | Integration status matrix and KPI counters |
| `/api/auth/login` | POST | Issue JWT for demo user credentials |
| `/api/auth/me` | GET | Return active demo user and role list |
| `/api/mcp/tools` | GET | List 13 MCP-compatible clinical tool schemas |
| `/api/patients` | GET | Paginated/searchable synthetic patient directory |
| `/api/patients/{patient_id}` | GET | Full FHIR-inspired patient profile, labs, meds, vitals, events |
| `/api/patients/{patient_id}/labs` | GET | Patient laboratory observations |
| `/api/patients/{patient_id}/medications` | GET | Patient medication statements & conflicts |
| `/api/patients/{patient_id}/timeline` | GET | Chronological patient timeline with category filter |
| `/api/events` | GET | Filterable cardiac events list |
| `/api/events` | POST | Ingest simulated cardiac event (with idempotency key) |
| `/api/events/{event_id}` | GET | Event metrics, baseline comparison, and NumPy waveform samples |
| `/api/events/{event_id}/analyze` | POST | Trigger LangGraph 5-agent workflow (pauses at human review) |
| `/api/events/{event_id}/analysis` | GET | Retrieve structured agent outputs, validation, and report link |
| `/api/agents/status` | GET | Per-agent execution statistics and latest status |
| `/api/events/{event_id}/agent-trace` | GET | Node-by-node execution trace & tool-call records |
| `/api/reports` | GET | List generated SBAR reports |
| `/api/events/{event_id}/report` | GET | 14-section detailed SBAR report JSON |
| `/api/events/{event_id}/report/pdf` | GET | Download formatted ReportLab PDF SBAR report |
| `/api/events/{event_id}/review/approve` | POST | Explicit human approval -> creates simulated workflow tasks |
| `/api/events/{event_id}/review/reject` | POST | Reject report with mandatory confirmation |
| `/api/events/{event_id}/review/modify` | POST | Modify non-clinical review notes |
| `/api/events/{event_id}/review/request-data` | POST | Request additional data & create verification task |
| `/api/workflow/tasks` | GET | List simulated workflow tasks |
| `/api/workflow/tasks/{task_id}/complete` | POST | Mark a simulated task completed |
| `/api/simulation/start` | POST | Start background simulation event stream |
| `/api/simulation/stop` | POST | Pause background simulation stream |
| `/api/simulation/generate-event` | POST | Generate an on-demand synthetic cardiac event |
| `/api/audit` | GET | Filterable audit logs + observability KPIs |
| `/api/audit/{event_id}` | GET | Event-specific audit trail |
| `/ws/events` | WS | Real-time telemetry event stream |
| `/ws/agent-trace` | WS | Real-time agent state transition stream |

### Example Response: `GET /api/health`
```json
{
  "status": "ok",
  "app_name": "CardioPal",
  "simulation_mode": true,
  "ai_mode": "Demo AI Mode (Deterministic Fallback)",
  "database_dialect": "sqlite",
  "database_connected": true,
  "timestamp": "2026-12-15T14:50:00Z"
}
```
