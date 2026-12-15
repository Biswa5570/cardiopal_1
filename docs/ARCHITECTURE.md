# CardioPal System Architecture

## Architectural Principles

CardioPal is structured as a decoupled monorepo separating the Next.js clinical operations dashboard, FastAPI REST/WebSocket layer, LangGraph multi-agent orchestrator, modular clinical tool services, and SQLAlchemy persistence layer.

## Module Responsibilities

### Backend (`backend/app/`)
- `core/config.py`: Pydantic v2 environment configuration (`Settings`), CORS origins, optional OpenAI key detection, and DB URL resolution.
- `core/security.py`: Demo RBAC roles (`Administrator`, `Clinician Demo User`, `Reviewer`, `Read-only Observer`), JWT token helper, sliding-window rate limiter, and input sanitization.
- `core/logging.py`: Structured JSON logging with automatic redaction of sensitive keys.
- `database/session.py`: SQLAlchemy 2.0 engine initialization with automatic PostgreSQL connectivity check and SQLite fallback (`cardiopal.db`).
- `models/entities.py`: 16 relational tables with UUID primary keys, timestamps, foreign keys, and indexes.
- `simulation/ecg_generator.py` & `simulation/engine.py`: NumPy synthetic ECG waveform synthesis and background simulation event loop.
- `rag/knowledge_base.py`: Curated versioned clinical reference store, deterministic local vector embeddings, cosine similarity search, and mock drug interaction/electrolyte safety rules.
- `tools/clinical_tools.py` & `tools/mcp_adapter.py`: 13 validated, execution-logged Python tools exposed via an MCP-compatible adapter (`GET /api/mcp/tools`).
- `agents/`: Typed `CardioPalState`, LangGraph `StateGraph` orchestrator (`orchestrator.py`), and 5 specialized agent implementations.
- `services/`: LLM abstraction (`llm_provider.py`), human review processor (`review_service.py`), ReportLab PDF exporter (`pdf_export.py`), and WebSocket connection manager (`ws_manager.py`).
- `api/routers/`: Modular FastAPI routers (`health`, `patients`, `events`, `agents`, `reports`, `review`, `workflow`, `audit`, `ws`).

### Frontend (`frontend/`)
- `app/`: 10 Next.js App Router pages (`dashboard`, `events`, `patients`, `patients/[id]`, `timeline`, `agents`, `reports`, `reports/[id]`, `review`, `tasks`, `audit`, `settings`).
- `components/`: Persistent `AppShell` (sidebar, top bar, role switcher, WebSocket/polling indicator), `EcgWaveformChart` (Recharts with zoom/pan/presets), and reusable UI primitives.
- `services/api.ts`: Typed REST client attaching the active `X-Demo-User` role header.
- `hooks/useRealtimeUpdates.ts`: Native WebSocket client (`/ws/events`, `/ws/agent-trace`) with automatic reconnect and REST polling fallback.
- `stores/appStore.ts`: Zustand lightweight UI & selection state.
