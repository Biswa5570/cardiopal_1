from __future__ import annotations

from typing import Any, Callable, Dict, Type

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.tools.clinical_tools import (
    AuditEventInput,
    CreateTaskInput,
    DrugInteractionInput,
    EventIdInput,
    PatientIdInput,
    RetrieveReferenceInput,
    ValidateContextInput,
    check_mock_drug_interactions,
    create_simulated_workflow_task,
    execute_logged_tool,
    generate_sbar_report_tool,
    get_ecg_samples,
    get_patient_history,
    get_patient_labs,
    get_patient_medications,
    get_patient_record,
    get_patient_vitals,
    get_telemetry_event,
    record_audit_event,
    retrieve_clinical_reference,
    validate_patient_context,
)


class MCPToolDefinition(BaseModel):
    name: str
    description: str
    input_schema: Dict[str, Any]


TOOL_REGISTRY: Dict[str, tuple[Type[BaseModel], Callable[[Session, Any], Dict[str, Any]], str]] = {
    "get_patient_record": (PatientIdInput, get_patient_record, "Retrieve synthetic FHIR-inspired patient demographics, allergies, and encounters."),
    "get_patient_labs": (PatientIdInput, get_patient_labs, "Retrieve recent and historical laboratory observations."),
    "get_patient_medications": (PatientIdInput, get_patient_medications, "Retrieve medication statements and discrepancy notes."),
    "get_patient_vitals": (PatientIdInput, get_patient_vitals, "Retrieve recent vital sign observations."),
    "get_patient_history": (PatientIdInput, get_patient_history, "Retrieve patient historical cardiac events."),
    "get_telemetry_event": (EventIdInput, get_telemetry_event, "Retrieve simulated telemetry event metrics and metadata."),
    "get_ecg_samples": (EventIdInput, get_ecg_samples, "Retrieve synthetic ECG waveform metadata and annotations."),
    "retrieve_clinical_reference": (RetrieveReferenceInput, retrieve_clinical_reference, "Query curated local clinical reference RAG store."),
    "check_mock_drug_interactions": (DrugInteractionInput, check_mock_drug_interactions, "Check mock medication interaction and lab safety rules."),
    "validate_patient_context": (ValidateContextInput, validate_patient_context, "Validate cross-agent patient and event identity alignment."),
    "generate_sbar_report": (EventIdInput, generate_sbar_report_tool, "Retrieve or verify generated SBAR report status."),
    "create_simulated_workflow_task": (CreateTaskInput, create_simulated_workflow_task, "Create a simulated follow-up workflow task after human approval."),
    "record_audit_event": (AuditEventInput, record_audit_event, "Persist an immutable audit trail entry."),
}


class MCPToolAdapter:
    """MCP-compatible tool discovery and invocation adapter backed by local Python services."""

    def list_tools(self) -> list[Dict[str, Any]]:
        tools = []
        for name, (schema_cls, _, desc) in TOOL_REGISTRY.items():
            tools.append(
                MCPToolDefinition(
                    name=name,
                    description=desc,
                    input_schema=schema_cls.model_json_schema(),
                ).model_dump()
            )
        return tools

    def call_tool(self, name: str, arguments: Dict[str, Any], db: Session) -> Dict[str, Any]:
        if name not in TOOL_REGISTRY:
            return {"isError": True, "content": [{"type": "text", "text": f"Unknown MCP tool: {name}"}]}
        schema_cls, handler, _ = TOOL_REGISTRY[name]
        result, record = execute_logged_tool(name, schema_cls, arguments, handler, db)
        return {
            "isError": record.status == "error",
            "tool": name,
            "duration_ms": record.duration_ms,
            "structuredContent": result,
        }


mcp_adapter = MCPToolAdapter()
