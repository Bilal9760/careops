from typing import Any, TypedDict


class CareOpsGraphState(TypedDict, total=False):
    """Serializable LangGraph state persisted via PostgresSaver checkpointer."""

    workflow_run_id: str
    organization_id: str
    organization_name: str
    initiated_by: str
    initiated_by_name: str
    initiated_by_role: str
    initiated_by_department: str
    initiated_by_permissions: list[str]
    initiated_by_email: str

    instruction: str
    department: str
    patient_id: str | None
    patient_name: str | None
    enquiry_id: str | None
    document_id: str | None
    preferred_date: str | None
    task_assignee_id: str | None
    task_team: str | None

    execution_plan: dict[str, Any]
    enquiry_result: dict[str, Any]
    documentation_result: dict[str, Any]
    appointment_result: dict[str, Any]
    task_proposal: dict[str, Any]

    approval_records: list[dict[str, Any]]
    human_decision: dict[str, Any] | None
    execution_result: dict[str, Any]

    status: str
    error: str | None
