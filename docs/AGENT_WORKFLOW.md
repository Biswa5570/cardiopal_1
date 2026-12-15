# CardioPal Multi-Agent Workflow (LangGraph)

## StateGraph Topology

```mermaid
flowchart TD
    START((START)) --> INIT[orchestrator_init]
    INIT --> TRIAGE[clinical_triage]
    INIT --> EHR[ehr_synthesizer]
    TRIAGE --> GUIDE[guideline_safety]
    EHR --> GUIDE
    GUIDE --> VAL[clinical_validation]
    VAL --> SBAR[sbar_synthesis]
    SBAR --> REVIEW[human_review_checkpoint]
    REVIEW -. "interrupt_before (Mandatory Human Approval)" .-> EXEC[simulated_execution]
    EXEC --> END((END))
```

## Shared State (`CardioPalState`)

All agents read and write through a typed `CardioPalState` dictionary with reducer functions (`merge_dicts` for `agent_status`, `operator.add` for `errors` and `trace_events`) so concurrent branches (`clinical_triage` and `ehr_synthesizer`) merge deterministically without overwriting each other.

## Agent Responsibilities

1. **Clinical Triage Agent (`clinical_triage.py`):** Evaluates incoming HR, BP, SpO2, PR/QRS/QTc intervals, waveform preset, and signal quality against patient baseline. Never claims definitive medical diagnosis.
2. **EHR Deep Synthesizer (`ehr_synthesizer.py`):** Queries FHIR-inspired patient, encounter, observation, medication, allergy, and historical event records; flags missing/stale labs and conflicting medication entries without fabricating missing values.
3. **Guideline & Drug Safety Agent (`guideline_safety.py`):** Queries curated local reference passages and mock drug-interaction rules, separating verified guideline excerpts from AI notes.
4. **Clinical Validation Agent (`validation.py`):** Cross-checks patient/event alignment, upstream errors, signal quality, missing data, and safety conflicts; assigns one of `Validated for review`, `Partially validated`, `Conflicting information`, `Insufficient data`, or `Requires manual verification`.
5. **CarePlan & SBAR Synthesis Agent (`sbar_synthesis.py`):** Produces concise and expandable SBAR sections with source references, data gaps, and mandatory simulation disclaimers.

## Failure Handling & Human Checkpoint

- If any investigative agent raises an exception (or is triggered with `simulate_agent_failure`), its `AgentExecution` record is saved as `failed`, successful sibling outputs are preserved, and `Clinical Validation` automatically downgrades status to `Insufficient data`.
- The graph compiles with `MemorySaver` and `interrupt_before=["simulated_execution"]`. Simulated follow-up tasks can **only** be created through `POST /api/events/{event_id}/review/approve` with `confirmed: true`.
