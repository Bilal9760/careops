from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import NotFoundError
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.models.identity import Organization
from app.modules.audit.service import record_audit_event

router = APIRouter(prefix="/settings", tags=["settings"])


class OrganizationSettingsOut(BaseModel):
    organization_id: UUID
    hospital_name: str
    campus_code: str
    settings: dict[str, Any]


class OrganizationSettingsPatch(BaseModel):
    require_approval_bookings: bool | None = None
    require_approval_outbound_replies: bool | None = None
    require_approval_billing_over_limit: bool | None = None
    billing_approval_threshold: int | None = Field(default=None, ge=0, le=1000000)
    require_approval_discharge_packets: bool | None = None
    audit_retention_days: int | None = Field(default=None, ge=30, le=3650)


@router.get("", response_model=OrganizationSettingsOut)
def get_settings_endpoint(
    ctx: RequestContext = Depends(require_permission("settings:read")),
    db: Session = Depends(get_db),
) -> OrganizationSettingsOut:
    org = db.scalar(select(Organization).where(Organization.id == ctx.organization_id))
    if org is None:
        raise NotFoundError("Organization not found.")
    return OrganizationSettingsOut(
        organization_id=org.id,
        hospital_name=org.name,
        campus_code=org.campus_code,
        settings=org.settings or {},
    )


@router.patch("", response_model=OrganizationSettingsOut)
def update_settings_endpoint(
    payload: OrganizationSettingsPatch,
    ctx: RequestContext = Depends(require_permission("settings:update")),
    db: Session = Depends(get_db),
) -> OrganizationSettingsOut:
    org = db.scalar(
        select(Organization)
        .where(Organization.id == ctx.organization_id)
        .with_for_update()
    )
    if org is None:
        raise NotFoundError("Organization not found.")

    before_settings = dict(org.settings or {})
    updated_settings = dict(before_settings)
    for k, v in payload.model_dump(exclude_none=True).items():
        updated_settings[k] = v

    org.settings = updated_settings
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Organization Settings Updated",
        target_type="organization",
        target_id=str(org.id),
        department="Executive Administration",
        policy_check="Passed",
        details="Updated organizational governance and approval settings.",
        before_state=before_settings,
        after_state=updated_settings,
    )
    db.commit()

    return OrganizationSettingsOut(
        organization_id=org.id,
        hospital_name=org.name,
        campus_code=org.campus_code,
        settings=org.settings,
    )
