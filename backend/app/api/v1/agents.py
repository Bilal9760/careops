from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.errors import ConflictError, ForbiddenPolicyError, NotFoundError
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.models.agents import AgentDefinition
from app.modules.audit.service import record_audit_event

router = APIRouter(prefix="/agents", tags=["agents"])


class AgentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    role: str
    department_scope: str
    status: str
    mvp_implemented: bool
    preview_only: bool
    guardrail_rule: str
    capabilities: list[Any]
    last_action: str
    last_activity_at: datetime | None


class AgentStatusPatch(BaseModel):
    status: str


@router.get("", response_model=list[AgentOut])
def get_agents(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: RequestContext = Depends(require_permission("agents:read")),
    db: Session = Depends(get_db),
) -> list[AgentDefinition]:
    stmt = (
        select(AgentDefinition)
        .where(AgentDefinition.organization_id == ctx.organization_id)
        .order_by(AgentDefinition.mvp_implemented.desc(), AgentDefinition.name.asc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(stmt).all())


@router.patch("/{agent_id}/status", response_model=AgentOut)
def patch_agent_status(
    agent_id: UUID,
    payload: AgentStatusPatch,
    ctx: RequestContext = Depends(require_permission("agents:manage")),
    db: Session = Depends(get_db),
) -> AgentDefinition:
    if payload.status not in ("Active", "Paused", "Reviewing"):
        raise ConflictError("Invalid agent status; expected Active, Paused, or Reviewing.")

    agent = db.scalar(
        select(AgentDefinition)
        .where(
            AgentDefinition.organization_id == ctx.organization_id,
            AgentDefinition.id == agent_id,
        )
        .with_for_update()
    )
    if agent is None:
        raise NotFoundError("Agent not found in organization.")

    if agent.preview_only and payload.status == "Active":
        raise ForbiddenPolicyError(
            f"{agent.name} is marked Preview Only in MVP and cannot be activated for live execution."
        )

    before = {"status": agent.status}
    agent.status = payload.status
    db.flush()
    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Agent Status Updated",
        target_type="agent",
        target_id=str(agent.id),
        department=agent.department_scope,
        policy_check="Passed",
        details=f"Changed {agent.name} status to {payload.status}.",
        before_state=before,
        after_state={"status": agent.status},
    )
    db.commit()
    return agent
