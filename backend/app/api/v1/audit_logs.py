from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.modules.audit.service import list_audit_logs

router = APIRouter(prefix="/audit-logs", tags=["audit"])


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    timestamp: datetime
    actor_id: UUID | None
    actor_type: str
    actor_label: str
    action: str
    target_type: str
    target_id: str
    department: str
    policy_check: str
    details: str
    before_state: dict[str, Any] | None
    after_state: dict[str, Any] | None
    workflow_run_id: UUID | None


@router.get("", response_model=list[AuditLogOut])
def get_audit_logs_endpoint(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    ctx: RequestContext = Depends(require_permission("audit:read")),
    db: Session = Depends(get_db),
) -> list[Any]:
    return list_audit_logs(
        db,
        organization_id=ctx.organization_id,
        limit=limit,
        offset=offset,
    )
