# CardioPal

**AI-Powered Multi-Agent Cardiac Event Intelligence & Clinical Workflow Orchestration Platform**

> **IMPORTANT SAFETY & SIMULATION DISCLAIMER:**
> CardioPal is a research and hackathon demonstration prototype, **NOT** a certified medical device, HIPAA-certified platform, or clinical decision-support system. All patients, telemetry waveforms, EHR records, drug interaction checks, and follow-up workflow tasks are **100% synthetic and simulation-only**. CardioPal never diagnoses real patients, never prescribes medications or dosages, never sends real hospital alerts, and enforces mandatory human review on every AI-generated SBAR report.

---

## 1. Problem Statement

Clinical teams responding to cardiac telemetry alerts must mentally synthesize fragmented data across telemetry monitors, electronic health records (EHR), laboratory trends, medication administration logs, and clinical reference guidelines—contributing to alarm fatigue, cognitive load, and delayed context gathering.

## 2. Proposed Solution

**CardioPal** coordinates five specialized AI agents through a **LangGraph StateGraph** orchestrator to transform incoming simulated cardiac telemetry events into structured, traceable, source-attributed **SBAR** reports—pausing at a mandatory **Human-in-the-Loop (HITL) Review Hub** before creating any simulated follow-up workflow tasks, while persisting every operation in an immutable audit trail.

## 3. Key Features

- **5 Specialized Agents + LangGraph Orchestrator:** Parallel execution of Clinical Triage and EHR Deep Synthesis, followed by Guideline & Drug Safety RAG, Clinical Validation, and CarePlan/SBAR Synthesis.
- **Interactive React Flow Agent Workspace:** Live topology graph with per-node timing, tool-call provenance, partial failure visibility, and chronological execution traces.
- **NumPy Synthetic ECG Waveform Engine:** Real-time interactive waveforms (Normal Sinus, Tachycardia, Bradycardia, Irregular Rhythm, Possible AFib Pattern, Ventricular Alert, Motion Artifact, Inconclusive Dropout) with zoom/pan controls and preset switching.
- **FHIR-Inspired Mock EHR & 15 Pre-Seeded Scenarios:** 8 synthetic patients and 15 cardiac event scenarios covering electrolyte discrepancies, missing labs, medication conflicts, signal artifacts, and historical comparisons.
- **Curated Clinical Knowledge RAG:** Local vector-indexed clinical reference retrieval with strict separation between verified guideline excerpts and AI commentary.
- **Mandatory Human Review Checkpoint:** LangGraph `interrupt_before` checkpoint requiring explicit reviewer confirmation before creating simulated tasks (`Approve`, `Modify`, `Request Data`, `Reject`).
- **Professional PDF SBAR Export & Audit Observability:** ReportLab PDF generation, token/latency tracking, and role-based demo access control (Admin, Clinician, Reviewer, Read-only Observer).
- **Zero-Credential Resilience:** Runs in deterministic **Demo AI Mode** without an `OPENAI_API_KEY` and automatically falls back from PostgreSQL to **SQLite** when PostgreSQL is unavailable.

## 4. Why CardioPal Is Different

Unlike generic single-prompt medical chatbots, CardioPal enforces:
1. **Typed Multi-Agent Isolation & Cross-Validation:** A dedicated Clinical Validation Agent checks patient alignment, lab freshness, missing data, and contradictions rather than blindly trusting upstream LLM text.
2. **Hard Human-in-the-Loop Enforcement:** Simulated downstream tasks cannot be created without explicit reviewer confirmation.
3. **Full Provenance & Transparency Badges:** Every UI card explicitly distinguishes `AI-Generated`, `Retrieved EHR`, `Clinical Reference`, `Human-Entered`, and `Simulated Action`.

## 5. System Architecture

```mermaid
flowchart TB
    FE["Next.js 14 Dashboard (App Router, Recharts, React Flow)"]
    API["FastAPI Backend + WebSockets (/ws/events, /ws/agent-trace)"]
    LG["LangGraph StateGraph Orchestrator"]
    T["Agent 1: Clinical Triage (Parallel)"]
    E["Agent 2: EHR Synthesizer (Parallel)"]
    G["Agent 3: Guideline & Drug Safety RAG"]
    V["Agent 4: Clinical Validation"]
    S["Agent 5: SBAR Synthesis"]
    H["Mandatory Human Review Checkpoint (interrupt_before)"]
    Q["Simulated Workflow Task Queue"]
    DB["PostgreSQL + pgvector / SQLite Fallback (16 Tables + Audit Trail)"]

    FE <-->|"REST + WebSockets"| API
    API --> LG
    LG --> T
    LG --> E
    T --> G
    E --> G
    G --> V
    V --> S
    S --> H
    H -->|"Explicit Human Approval"| Q
    API <--> DB
    LG <--> DB
```

## 6. Multi-Agent Architecture

See [docs/AGENT_WORKFLOW.md](docs/AGENT_WORKFLOW.md) for full details on state transitions, parallel fan-out, failure handling, and the 13 MCP-compatible clinical tools.

## 7. Technology Stack

- **Frontend:** Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, Lucide React, Recharts, React Flow (`@xyflow/react`), TanStack Query, Zustand, Zod, Vitest, Playwright.
- **Backend:** Python 3.11+ (tested on 3.13), FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, LangGraph, OpenAI SDK (with deterministic Demo AI fallback), NumPy, ReportLab, Pytest.
- **Database:** PostgreSQL (`pgvector/pgvector:pg16`) with automatic SQLite fallback (`cardiopal.db`) + optional Redis.

## 8. Complete Workflow

1. **Event Ingestion:** Simulated telemetry arrives (seeded or generated via Simulation Engine) and is validated with Pydantic.
2. **Parallel Investigation:** `clinical_triage` and `ehr_synthesizer` execute concurrently via LangGraph.
3. **Guideline & Safety Check:** `guideline_safety` retrieves curated clinical reference passages and checks mock medication/electrolyte interactions.
4. **Cross-Validation:** `clinical_validation` identifies contradictions, stale/missing labs, and signal quality limits.
5. **SBAR Synthesis:** `sbar_synthesis` produces a concise and expandable SBAR report labeled simulation-only.
6. **Human Review Pause:** LangGraph pauses prior to `simulated_execution`. A reviewer inspects and explicitly confirms Approve / Request Data / Modify / Reject.
7. **Simulated Execution & Audit:** Upon approval, mock follow-up tasks are created and every step is persisted in `audit_logs`.

## 9. Installation & Running Locally

### Prerequisites
- Python 3.11+ (`uv` or `pip`)
- Node.js 20+ and `npm`
- Optional: Docker & Docker Compose (for PostgreSQL + pgvector + Redis)

### Backend Setup & Start
```powershell
cd backend
uv venv .venv
uv pip install --python .venv -r requirements.txt
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m scripts.seed_db
.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend Setup & Start
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000` in your browser. Backend Swagger docs are available at `http://localhost:8000/docs`.

### Docker Compose (Full Stack with PostgreSQL + pgvector + Redis)
```bash
docker compose up --build -d
```

## 10. Running Tests

```powershell
# Backend unit & integration tests
cd backend
.venv\Scripts\pytest.exe -v

# Frontend unit tests, typecheck, lint, and build
cd frontend
npm run typecheck
npm run lint
npm test
npm run build

# End-to-end Playwright test (with backend & frontend running)
npx playwright test
```

## 11. Demo Credentials & RBAC Roles

| Username | Password | Role | Capabilities |
| :--- | :--- | :--- | :--- |
| `admin` | `cardiopal-admin-demo` | Administrator | Full demo access |
| `clinician` | `cardiopal-clinician-demo` | Clinician Demo User | Simulate, analyze, review, complete tasks |
| `reviewer` | `cardiopal-reviewer-demo` | Reviewer | Analyze, review, complete tasks |
| `observer` | `cardiopal-observer-demo` | Read-only Observer | Read-only access (POST actions return 403) |

You can switch roles directly from the top navigation bar in the UI or via `POST /api/auth/login` and `X-Demo-User` header.

## 12. Sample Synthetic Patients

8 fictional patients (`PAT-1001` through `PAT-1008`) including scenarios for Paroxysmal AFib, HFrEF with hypokalemia and conflicting Sotalol/Amiodarone records, Sinus Node Dysfunction on Metoprolol+Diltiazem, missing electrolyte panels (`PAT-1004`), and severe Amiodarone allergy/hyperkalemia (`PAT-1005`).

## 13. Documentation Index

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Multi-Agent LangGraph Workflow](docs/AGENT_WORKFLOW.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [Setup Guide (Windows / macOS / Linux)](docs/SETUP_GUIDE.md)
- [Live Demo Script](docs/DEMO_GUIDE.md)
- [Security & Safety Boundaries](docs/SECURITY.md)
- [Troubleshooting Guide](docs/TROUBLESHOOTING.md)

## 14. Screenshots

- *Overview Dashboard* (`docs/screenshots/overview.png` — capture after starting locally)
- *Live Event Monitor & Synthetic ECG* (`docs/screenshots/live-monitor.png`)
- *LangGraph Agent Workspace* (`docs/screenshots/agent-workspace.png`)
- *Human Review Hub & SBAR Report* (`docs/screenshots/review-hub.png`)

## 15. Limitations & Future Scope

- Uses deterministic Demo AI fallback when `OPENAI_API_KEY` is omitted.
- Clinical reference RAG relies on curated local reference digests; external PubMed/SMART-on-FHIR connectors can be mounted via the MCP adapter in future phases.
- Not validated for clinical use or real PHI.
