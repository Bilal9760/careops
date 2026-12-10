from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenPolicyError, NotFoundError, ValidationError
from app.core.idempotency import check_idempotency, store_idempotency
from app.core.security import RequestContext
from app.models.identity import OrganizationMember, Profile
from app.models.operations import StaffTask
from app.models.workflows import WorkflowRun
from app.modules.audit.service import record_audit_event
from app.schemas.tasks import StaffTaskCreate, StaffTaskStatusUpdate

ALLOWED_STATUS_TRANSITIONS: dict[str, set[str]] = {
    "Pending": {"In Progress", "Completed", "Cancelled"},
    "In Progress": {"Pending", "Completed", "Cancelled"},
    "Completed": set(),
    "Cancelled": set(),
}


def create_task(
    db: Session,
    *,
    ctx: RequestContext,
    payload: StaffTaskCreate,
    idempotency_key: str | None = None,
) -> StaffTask:
    if "tasks:create" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: tasks:create")

    endpoint = "POST /api/v1/tasks"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        task_id = UUID(cached.body["task_id"])
        return get_task(db, ctx=ctx, task_id=task_id)

    if payload.workflow_run_id is not None:
        workflow = db.scalar(
            select(WorkflowRun).where(
                WorkflowRun.organization_id == ctx.organization_id,
                WorkflowRun.id == payload.workflow_run_id,
            )
        )
        if workflow is None:
            raise ValidationError("Related workflow must belong to this organization.")

    assignee_name = "Unassigned Queue"
    if payload.assignee_id is not None:
        member = db.scalar(
            select(OrganizationMember).where(
                OrganizationMember.organization_id == ctx.organization_id,
                OrganizationMember.user_id == payload.assignee_id,
                OrganizationMember.is_active.is_(True),
            )
        )
        if member is None:
            raise ValidationError("Assignee must be an active member of this organization.")
        profile = db.scalar(select(Profile).where(Profile.id == payload.assignee_id))
        assignee_name = profile.full_name if profile else "Staff Member"

    task = StaffTask(
        organization_id=ctx.organization_id,
        workflow_run_id=payload.workflow_run_id,
        title=payload.title,
        team=payload.team,
        assignee_id=payload.assignee_id,
        assignee_name=assignee_name,
        priority=payload.priority,
        due_at=payload.due_at,
        source_agent=payload.source_agent,
        status="Pending",
        notes=payload.notes,
    )
    db.add(task)
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Staff Task Created",
        target_type="task",
        target_id=str(task.id),
        department=task.team,
        policy_check="Passed",
        details=f"Created task '{task.title}' assigned to {task.team} ({task.assignee_name}).",
        after_state={"status": task.status, "team": task.team, "assignee": task.assignee_name},
        workflow_run_id=task.workflow_run_id,
    )
    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=201,
        response_body={"task_id": str(task.id)},
    )
    return task


def list_tasks(
    db: Session,
    *,
    ctx: RequestContext,
    team: str | None = None,
    status_filter: str | None = None,
) -> list[StaffTask]:
    if "tasks:read" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: tasks:read")

    stmt = (
        select(StaffTask)
        .where(StaffTask.organization_id == ctx.organization_id)
        .order_by(StaffTask.created_at.desc())
    )
    if team:
        stmt = stmt.where(StaffTask.team == team)
    if status_filter:
        stmt = stmt.where(StaffTask.status == status_filter)
    return list(db.scalars(stmt).all())


def get_task(db: Session, *, ctx: RequestContext, task_id: UUID) -> StaffTask:
    if "tasks:read" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: tasks:read")

    task = db.scalar(
        select(StaffTask).where(
            StaffTask.organization_id == ctx.organization_id,
            StaffTask.id == task_id,
        )
    )
    if task is None:
        raise NotFoundError("Staff task not found in organization.")
    return task


def update_task_status(
    db: Session,
    *,
    ctx: RequestContext,
    task_id: UUID,
    payload: StaffTaskStatusUpdate,
    idempotency_key: str | None = None,
) -> StaffTask:
    """Explicitly transition a task status instead of a non-idempotent toggle."""
    if "tasks:update_status" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: tasks:update_status")

    endpoint = f"PATCH /api/v1/tasks/{task_id}/status"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        return get_task(db, ctx=ctx, task_id=task_id)

    task = db.scalar(
        select(StaffTask)
        .where(
            StaffTask.organization_id == ctx.organization_id,
            StaffTask.id == task_id,
        )
        .with_for_update()
    )
    if task is None:
        raise NotFoundError("Staff task not found in organization.")

    if payload.expected_status is not None and task.status != payload.expected_status:
        raise ConflictError(
            f"Task status mismatch: expected '{payload.expected_status}', found '{task.status}'."
        )

    if payload.status == task.status:
        return task

    allowed = ALLOWED_STATUS_TRANSITIONS.get(task.status, set())
    if payload.status not in allowed:
        raise ConflictError(
            f"Invalid task status transition from '{task.status}' to '{payload.status}'."
        )

    before_state = {"status": task.status, "notes": task.notes}
    task.status = payload.status
    if payload.notes:
        task.notes = f"{task.notes}\n{payload.notes}".strip()
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Staff Task Status Updated",
        target_type="task",
        target_id=str(task.id),
        department=task.team,
        policy_check="Passed",
        details=f"Updated task '{task.title}' status from {before_state['status']} to {task.status}.",
        before_state=before_state,
        after_state={"status": task.status, "notes": task.notes},
        workflow_run_id=task.workflow_run_id,
    )
    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=200,
        response_body={"task_id": str(task.id), "status": task.status},
    )
    return task
