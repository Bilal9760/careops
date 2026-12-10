from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

DocumentCategory = Literal[
    "GP Referral",
    "Intake Packet",
    "Insurance Authorization",
    "Discharge Summary",
]


class DocumentVerifyRequest(BaseModel):
    verified_fields: dict[str, str] = Field(min_length=1)
    notes: str | None = Field(default=None, max_length=500)


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    patient_id: UUID | None
    file_name: str
    mime_type: str
    file_size_bytes: int
    file_sha256: str
    storage_path: str
    document_type: str
    department: str
    extraction_status: str
    status: str
    extracted_fields: dict[str, Any]
    review_required_fields: list[str]
    verified_fields: dict[str, Any]
    verified_by: UUID | None
    verified_at: datetime | None
    created_at: datetime
