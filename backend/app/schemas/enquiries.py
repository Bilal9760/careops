from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class EnquiryCreate(BaseModel):
    patient_id: UUID | None = None
    patient_name: str = Field(min_length=1, max_length=200)
    mrn: str = Field(default="", max_length=40)
    channel: Literal["Patient Portal", "Email", "SMS Intake"] = "Patient Portal"
    subject: str = Field(min_length=1, max_length=240)
    message: str = Field(min_length=1, max_length=5000)
    assigned_team: str = Field(default="Reception", max_length=120)


class EnquiryUpdate(BaseModel):
    assigned_team: str | None = Field(default=None, max_length=120)
    ai_draft_reply: str | None = Field(default=None, max_length=5000)


class EnquiryReplyRequest(BaseModel):
    final_reply: str = Field(min_length=1, max_length=5000)
    approval_id: UUID | None = None


class EnquiryEscalateRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=1000)


class EnquiryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    patient_id: UUID | None
    patient_name: str
    mrn: str
    channel: str
    subject: str
    message: str
    received_at: datetime
    is_clinical_escalation: bool
    escalation_reason: str | None
    classification: str
    confidence: float | None
    status: str
    assigned_team: str
    ai_draft_reply: str | None
