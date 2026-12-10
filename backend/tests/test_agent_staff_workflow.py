from uuid import uuid4

from sqlalchemy import select

from app.agents.nodes.staff_workflow import staff_workflow_node
from app.core.permissions import permissions_for_role
from app.models.operations import StaffTask
from app.modules.tasks.service import create_task
from app.schemas.tasks import StaffTaskCreate


def _staff_state(ctx, *, run_id: str | None = None, assignee_id: str | None = None, team: str = "Reception") -> dict:
    return {
        "workflow_run_id": run_id or str(uuid4()),
        "organization_id": str(ctx.organization_id),
        "organization_name": ctx.organization_name,
        "initiated_by": str(ctx.user_id),
        "initiated_by_name": ctx.full_name,
        "initiated_by_role": ctx.role,
        "initiated_by_department": ctx.department,
        "initiated_by_permissions": sorted(ctx.permissions),
        "initiated_by_email": ctx.email,
        "instruction": "Assign a follow-up task to reception",
        "department": "Cardiology",
        "patient_name": "Marcus Chen",
        "task_assignee_id": assignee_id,
        "task_team": team,
    }


def test_staff_workflow_agent_valid_invalid_unauthorized_and_duplicate(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    ctx_b1 = phase2_db["ctx_b1"]

    # 1. Valid task proposal (not yet created in tasks table prior to approval)
    run_id = str(uuid4())
    out_valid = staff_workflow_node(
        _staff_state(ctx_a1, run_id=run_id, assignee_id=str(ctx_a2.user_id)),
        config={"configurable": {"db": db}},
    )
    proposal = out_valid["task_proposal"]
    assert proposal["valid"] is True
    assert proposal["team"] == "Reception"
    assert proposal["assignee_id"] == str(ctx_a2.user_id)
    assert db.scalar(select(StaffTask).where(StaffTask.organization_id == ctx_a1.organization_id)) is None

    # 2. Invalid cross-org assignee rejected
    out_invalid = staff_workflow_node(
        _staff_state(ctx_a1, assignee_id=str(ctx_b1.user_id)),
        config={"configurable": {"db": db}},
    )
    assert out_invalid["task_proposal"]["valid"] is False
    assert "active member" in out_invalid["task_proposal"]["validation_error"]

    # 3. Unauthorized user lacking tasks:create rejected
    unauth_state = _staff_state(ctx_a1)
    unauth_state["initiated_by_permissions"] = sorted(permissions_for_role("clinician_reviewer"))
    out_unauth = staff_workflow_node(unauth_state, config={"configurable": {"db": db}})
    assert out_unauth["task_proposal"]["valid"] is False
    assert "tasks:create" in out_unauth["task_proposal"]["validation_error"]

    # 4. Duplicate task prevention via deterministic idempotency_key
    t1 = create_task(
        db,
        ctx=ctx_a1,
        payload=StaffTaskCreate(
            title=proposal["title"],
            team=proposal["team"],
            assignee_id=ctx_a2.user_id,
        ),
        idempotency_key=proposal["idempotency_key"],
    )
    t2 = create_task(
        db,
        ctx=ctx_a1,
        payload=StaffTaskCreate(
            title=proposal["title"],
            team=proposal["team"],
            assignee_id=ctx_a2.user_id,
        ),
        idempotency_key=proposal["idempotency_key"],
    )
    assert t1.id == t2.id
