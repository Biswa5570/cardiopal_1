# CardioPal Live Demonstration Guide

Follow this 5-minute walkthrough to demonstrate the full multi-agent workflow:

1. **Overview Dashboard (`/dashboard`):** Highlight the persistent **SIMULATION MODE** badge, live KPI cards, event distribution charts, and multi-agent pipeline status.
2. **Synthetic Patient Cohort (`/patients`):** Open `PAT-1002` (Beatrice Holloway - Synthetic) to show HFrEF history, hypokalemia (`K+ 3.1`), and the conflicting `Sotalol` medication flag.
3. **Live Event Monitor (`/events`):** Select `PAT-1002` and click **Generate Synthetic Event** (`Possible AFib Pattern`). Inspect the interactive NumPy ECG waveform (use Zoom In / Preset switcher) and click **Start AI Workflow**.
4. **Multi-Agent Workspace (`/agents`):** Inspect the LangGraph topology (`clinical_triage` and `ehr_synthesizer` running in parallel -> `guideline_safety` -> `clinical_validation` -> `sbar_synthesis` -> `human_review`). Click individual nodes to show actual tool calls and timings.
5. **SBAR Report (`/reports/[id]`):** Show source-attributed guideline excerpts, identified data gaps, and click **Export PDF** to download a formatted clinical SBAR PDF.
6. **Human Review Hub (`/review`):** Demonstrate that **Approve Workflow** is disabled until explicit confirmation is checked. Check confirmation and approve.
7. **Simulated Tasks & Audit (`/tasks` and `/audit`):** Show the 3 newly generated simulated workflow tasks, mark one completed, and verify every transition is persisted in the audit trail.
