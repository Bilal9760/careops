from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

TaskStatus = Literal["Pending", "In Progress", "Completed", "Cancelled"]
TaskPriority = Literal["High", "Standard", "Low"]
TaskTeam = Literal[
    "Reception",
    "Cardiology",
    "Radiology",
    "General Surgery",
    "Billing",
    "Ward B",
    "Executive Administration",
]


class StaffTaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=240)
    team: TaskTeam
    assignee_id: UUID | None = None
    priority: TaskPriority = "Standard"
    due_at: datetime | None = None
    source_agent: str = Field(default="Staff Workflow Agent", max_length=120)
    workflow_run_id: UUID | None = None
    notes: str = Field(default="", max_length=2000)


class StaffTaskStatusUpdate(BaseModel):
    status: TaskStatus
    expected_status: TaskStatus | None = None
    notes: str | None = Field(default=None, max_length=500)


class StaffTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    workflow_run_id: UUID | None
    title: str
    team: str
    assignee_id: UUID | None
    assignee_name: str
    priority: str
    due_at: datetime | None
    source_agent: str
    status: str
    notes: str
    created_at: datetime
    updated_at: datetime
