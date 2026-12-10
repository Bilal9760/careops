from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class AvailabilitySlotOut(BaseModel):
    clinician_id: UUID
    clinician_name: str
    department: str
    start_at_utc: datetime
    end_at_utc: datetime
    local_timezone: str
    local_date: str
    local_time_range: str


class ProvisionalHoldCreate(BaseModel):
    patient_id: UUID
    clinician_id: UUID
    department: str = Field(min_length=2, max_length=120)
    start_at: datetime
    end_at: datetime
    visit_type: str = Field(min_length=2, max_length=120)
    matched_by_agent: bool = False
    notes: str = ""


class DirectAppointmentCreate(BaseModel):
    patient_id: UUID
    clinician_id: UUID
    department: str = Field(min_length=2, max_length=120)
    start_at: datetime
    end_at: datetime
    visit_type: str = Field(min_length=2, max_length=120)
    approval_id: UUID | None = None
    notes: str = ""


class AppointmentConfirmRequest(BaseModel):
    approval_id: UUID | None = None
    notes: str | None = None


class AppointmentCancelRequest(BaseModel):
    reason: str = Field(min_length=2, max_length=500)


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    patient_id: UUID
    clinician_id: UUID
    department: str
    start_at: datetime
    end_at: datetime
    local_timezone: str = "UTC"
    local_time_range: str = ""
    visit_type: str
    status: str
    provisional_expires_at: datetime | None
    matched_by_agent: bool
    approval_id: UUID | None
    notes: str


class AvailabilityQuery(BaseModel):
    department: str = Field(min_length=2, max_length=120)
    target_date: date
    clinician_id: UUID | None = None
    timezone_name: str | None = None
