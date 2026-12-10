from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ApprovalDecisionType = Literal["Approved", "Rejected", "Cancelled"]


class ApprovalProposalCreate(BaseModel):
    workflow_run_id: UUID | None = None
    category: Literal["Appointment", "Billing", "Patient Reply", "Discharge", "Document"]
    department: str = Field(min_length=2, max_length=120)
    proposed_by_agent: str = Field(min_length=2, max_length=120)
    title: str = Field(min_length=2, max_length=240)
    summary: str = Field(min_length=2, max_length=2000)
    rationale: str = Field(min_length=2, max_length=2000)
    action_type: str = Field(min_length=2, max_length=80)
    draft_payload: dict[str, Any] = Field(default_factory=dict)
    linked_record_type: str | None = Field(default=None, max_length=64)
    linked_record_id: UUID | None = None


class ApprovalDecisionRequest(BaseModel):
    decision: ApprovalDecisionType
    expected_action_hash: str = Field(min_length=64, max_length=64)
    notes: str | None = Field(default=None, max_length=1000)


class ApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    workflow_run_id: UUID | None
    category: str
    department: str
    proposed_by_agent: str
    title: str
    summary: str
    rationale: str
    action_type: str
    action_hash: str
    draft_payload: dict[str, Any]
    linked_record_type: str | None
    linked_record_id: UUID | None
    status: str
    created_at: datetime
    updated_at: datetime


class ApprovalDecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    approval_id: UUID
    reviewer_id: UUID
    decision: str
    notes: str | None
    expected_action_hash: str
    decided_at: datetime
