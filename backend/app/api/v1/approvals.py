from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.agents.orchestrator.graph import get_checkpointer_override
from app.core.database import get_db
from app.core.llm import GeminiClient, get_gemini_client
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.core.storage import DocumentStorageBackend, get_storage_backend
from app.modules.approvals.service import get_approval, list_approvals
from app.modules.workflows.service import resume_workflow_after_approval
from app.schemas.approvals import ApprovalDecisionOut, ApprovalDecisionRequest, ApprovalOut

router = APIRouter(prefix="/approvals", tags=["approvals"])


class ApprovalDecisionResponse(BaseModel):
    approval: ApprovalOut
    decision: ApprovalDecisionOut
    workflow_status: str | None = None


@router.get("", response_model=list[ApprovalOut])
def get_approvals_endpoint(
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: RequestContext = Depends(require_permission("approvals:read")),
    db: Session = Depends(get_db),
) -> list[Any]:
    rows = list_approvals(
        db, organization_id=ctx.organization_id, status_filter=status_filter
    )
    return rows[offset : offset + limit]


@router.get("/{approval_id}", response_model=ApprovalOut)
def get_approval_detail_endpoint(
    approval_id: UUID,
    ctx: RequestContext = Depends(require_permission("approvals:read")),
    db: Session = Depends(get_db),
) -> Any:
    return get_approval(db, organization_id=ctx.organization_id, approval_id=approval_id)


@router.post("/{approval_id}/decision", response_model=ApprovalDecisionResponse)
def decide_approval_endpoint(
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("approvals:decide")),
    db: Session = Depends(get_db),
    checkpointer: BaseCheckpointSaver | None = Depends(get_checkpointer_override),
    llm: GeminiClient = Depends(get_gemini_client),
    storage: DocumentStorageBackend = Depends(get_storage_backend),
) -> dict[str, Any]:
    approval, decision_row, wf_run = resume_workflow_after_approval(
        db,
        ctx=ctx,
        approval_id=approval_id,
        payload=payload,
        idempotency_key=idempotency_key,
        checkpointer=checkpointer,
        llm_client=llm,
        storage_client=storage,
    )
    db.commit()
    return {
        "approval": approval,
        "decision": decision_row,
        "workflow_status": wf_run.status if wf_run is not None else None,
    }
