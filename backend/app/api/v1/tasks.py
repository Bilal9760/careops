from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.modules.tasks.service import create_task, get_task, list_tasks, update_task_status
from app.schemas.tasks import StaffTaskCreate, StaffTaskOut, StaffTaskStatusUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=list[StaffTaskOut])
def get_tasks_endpoint(
    team: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: RequestContext = Depends(require_permission("tasks:read")),
    db: Session = Depends(get_db),
) -> list[Any]:
    rows = list_tasks(db, ctx=ctx, team=team, status_filter=status_filter)
    return rows[offset : offset + limit]


@router.post("", response_model=StaffTaskOut, status_code=status.HTTP_201_CREATED)
def create_task_endpoint(
    payload: StaffTaskCreate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("tasks:create")),
    db: Session = Depends(get_db),
) -> Any:
    task = create_task(
        db, ctx=ctx, payload=payload, idempotency_key=idempotency_key
    )
    db.commit()
    return task


@router.get("/{task_id}", response_model=StaffTaskOut)
def get_task_detail_endpoint(
    task_id: UUID,
    ctx: RequestContext = Depends(require_permission("tasks:read")),
    db: Session = Depends(get_db),
) -> Any:
    return get_task(db, ctx=ctx, task_id=task_id)


@router.patch("/{task_id}/status", response_model=StaffTaskOut)
def update_task_status_endpoint(
    task_id: UUID,
    payload: StaffTaskStatusUpdate,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("tasks:update_status")),
    db: Session = Depends(get_db),
) -> Any:
    task = update_task_status(
        db,
        ctx=ctx,
        task_id=task_id,
        payload=payload,
        idempotency_key=idempotency_key,
    )
    db.commit()
    return task
