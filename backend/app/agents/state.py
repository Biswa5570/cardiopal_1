from __future__ import annotations

import operator
from typing import Annotated, Any, Dict, List, Optional
from typing_extensions import TypedDict


def merge_dicts(left: Dict[str, Any], right: Dict[str, Any]) -> Dict[str, Any]:
    merged = dict(left or {})
    merged.update(right or {})
    return merged


class CardioPalState(TypedDict, total=False):
    event_id: str
    patient_id: str
    simulate_agent_failure: Optional[str]
    event_data: Dict[str, Any]
    telemetry_analysis: Dict[str, Any]
    ehr_context: Dict[str, Any]
    guideline_findings: Dict[str, Any]
    validation_results: Dict[str, Any]
    sbar_report: Dict[str, Any]
    agent_status: Annotated[Dict[str, str], merge_dicts]
    errors: Annotated[List[Dict[str, Any]], operator.add]
    trace_events: Annotated[List[Dict[str, Any]], operator.add]
    review_status: str
    approval_record: Optional[Dict[str, Any]]
