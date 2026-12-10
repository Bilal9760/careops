from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.models.governance import IntegrationConnector

router = APIRouter(prefix="/integrations", tags=["integrations"])


class IntegrationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    vendor: str
    protocol: str
    category: str
    status: str
    is_simulated: bool
    last_sync_at: datetime | None
    records_synced_today: int
    endpoint_summary: str


@router.get("", response_model=list[IntegrationOut])
def get_integrations_endpoint(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    ctx: RequestContext = Depends(require_permission("integrations:read")),
    db: Session = Depends(get_db),
) -> list[Any]:
    stmt = (
        select(IntegrationConnector)
        .where(IntegrationConnector.organization_id == ctx.organization_id)
        .order_by(IntegrationConnector.name.asc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())
