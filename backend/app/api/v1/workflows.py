from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from langgraph.checkpoint.base import BaseCheckpointSaver
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.agents.orchestrator.graph import get_checkpointer_override
from app.core.database import get_db
from app.core.llm import GeminiClient, get_gemini_client
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.core.storage import DocumentStorageBackend, get_storage_backend
from app.modules.workflows.service import (
    WorkflowRunRequest,
    cancel_workflow_run,
    get_workflow_run_detail,
    list_workflow_runs,
    start_workflow_run,
)
from app.schemas.approvals import ApprovalOut

router = APIRouter(prefix="/workflows", tags=["workflows"])


class WorkflowStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    step_key: str
    step_order: int
    title: str
    agent_code: str
    agent_name: str
    status: str
    summary: str
    output_payload: dict[str, Any]
    requires_approval: bool
    executed_at: datetime | None


class WorkflowRunSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    title: str
    instruction: str
    department: str
    status: str
    langgraph_thread_id: str
    execution_plan: dict[str, Any]
    error_message: str | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class WorkflowRunDetailOut(BaseModel):
    workflow: WorkflowRunSummaryOut
    steps: list[WorkflowStepOut]
    approvals: list[ApprovalOut]


@router.post("/run", response_model=WorkflowRunDetailOut, status_code=status.HTTP_201_CREATED)
def run_workflow_endpoint(
    payload: WorkflowRunRequest,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("workflows:run")),
    db: Session = Depends(get_db),
    checkpointer: BaseCheckpointSaver | None = Depends(get_checkpointer_override),
    llm: GeminiClient = Depends(get_gemini_client),
    storage: DocumentStorageBackend = Depends(get_storage_backend),
) -> dict[str, Any]:
    wf_run, steps, approvals = start_workflow_run(
        db,
        ctx=ctx,
        payload=payload,
        idempotency_key=idempotency_key,
        checkpointer=checkpointer,
        llm_client=llm,
        storage_client=storage,
    )
    db.commit()
    return {"workflow": wf_run, "steps": steps, "approvals": approvals}


@router.get("", response_model=list[WorkflowRunSummaryOut])
def get_workflows_endpoint(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    status_filter: str | None = Query(default=None, alias="status"),
    ctx: RequestContext = Depends(require_permission("workflows:read")),
    db: Session = Depends(get_db),
) -> list[Any]:
    rows = list_workflow_runs(db, ctx=ctx)
    if status_filter:
        rows = [r for r in rows if r.status == status_filter]
    return rows[offset : offset + limit]


@router.get("/{workflow_run_id}", response_model=WorkflowRunDetailOut)
def get_workflow_detail_endpoint(
    workflow_run_id: UUID,
    ctx: RequestContext = Depends(require_permission("workflows:read")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    wf_run, steps, approvals = get_workflow_run_detail(
        db, ctx=ctx, workflow_run_id=workflow_run_id
    )
    return {"workflow": wf_run, "steps": steps, "approvals": approvals}


@router.post("/{workflow_run_id}/cancel", response_model=WorkflowRunSummaryOut)
def cancel_workflow_endpoint(
    workflow_run_id: UUID,
    ctx: RequestContext = Depends(require_permission("workflows:cancel")),
    db: Session = Depends(get_db),
) -> Any:
    wf_run = cancel_workflow_run(db, ctx=ctx, workflow_run_id=workflow_run_id)
    db.commit()
    return wf_run
