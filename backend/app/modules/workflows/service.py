from datetime import date
from uuid import UUID, uuid4

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.types import Command
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.orchestrator.graph import build_careops_graph, runtime_checkpointer
from app.agents.orchestrator.prompts import build_execution_plan
from app.agents.orchestrator.state import CareOpsGraphState
from app.core.errors import ConflictError, ForbiddenPolicyError, NotFoundError
from app.core.idempotency import check_idempotency, store_idempotency
from app.core.llm import GeminiClient
from app.core.security import RequestContext
from app.core.storage import DocumentStorageBackend
from app.models.approvals import Approval, ApprovalDecision
from app.models.operations import DocumentRecord, Patient, PatientEnquiry
from app.models.workflows import WorkflowRun, WorkflowStep
from app.modules.approvals.service import decide_approval
from app.modules.audit.service import record_audit_event
from app.schemas.approvals import ApprovalDecisionRequest


class WorkflowRunRequest(BaseModel):
    instruction: str = Field(min_length=5, max_length=3000)
    patient_id: UUID | None = None
    patient_name: str | None = Field(default=None, max_length=200)
    enquiry_id: UUID | None = None
    document_id: UUID | None = None
    preferred_date: date | None = None
    task_assignee_id: UUID | None = None
    task_team: str | None = Field(default=None, max_length=80)


def start_workflow_run(
    db: Session,
    *,
    ctx: RequestContext,
    payload: WorkflowRunRequest,
    idempotency_key: str | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    llm_client: GeminiClient | None = None,
    storage_client: DocumentStorageBackend | None = None,
) -> tuple[WorkflowRun, list[WorkflowStep], list[Approval]]:
    """Create a durable WorkflowRun and execute the LangGraph orchestrator up to the approval gate."""
    if "workflows:run" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: workflows:run")

    # Validate all optional record references before creating a workflow or invoking
    # an agent. This prevents cross-tenant references from becoming a partial run or
    # an opaque internal error later in the graph.
    if payload.patient_id is not None and db.scalar(
        select(Patient).where(
            Patient.organization_id == ctx.organization_id,
            Patient.id == payload.patient_id,
        )
    ) is None:
        raise NotFoundError("Patient record not found in organization.")
    if payload.enquiry_id is not None and db.scalar(
        select(PatientEnquiry).where(
            PatientEnquiry.organization_id == ctx.organization_id,
            PatientEnquiry.id == payload.enquiry_id,
        )
    ) is None:
        raise NotFoundError("Patient enquiry not found in organization.")
    if payload.document_id is not None and db.scalar(
        select(DocumentRecord).where(
            DocumentRecord.organization_id == ctx.organization_id,
            DocumentRecord.id == payload.document_id,
        )
    ) is None:
        raise NotFoundError("Document record not found in organization.")

    effective_idem = idempotency_key or uuid4().hex
    endpoint = "POST /api/v1/workflows/run"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        run_id = UUID(cached.body["workflow_run_id"])
        return get_workflow_run_detail(db, ctx=ctx, workflow_run_id=run_id)

    plan = build_execution_plan(payload.instruction, llm_client=llm_client)
    run_id = uuid4()
    thread_id = f"careops-wf-{run_id}"
    dept = str(plan.get("target_department", "Cardiology"))

    wf_run = WorkflowRun(
        id=run_id,
        organization_id=ctx.organization_id,
        initiated_by=ctx.user_id,
        title=payload.instruction[:200],
        instruction=payload.instruction,
        department=dept,
        status="Running",
        langgraph_thread_id=thread_id,
        idempotency_key=effective_idem,
        execution_plan=plan,
    )
    db.add(wf_run)
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Workflow Run Initiated",
        target_type="workflow_run",
        target_id=str(wf_run.id),
        department=dept,
        policy_check="Passed",
        details=f"Started LangGraph workflow ({thread_id}) for instruction.",
        after_state={"status": "Running", "thread_id": thread_id},
        workflow_run_id=wf_run.id,
    )

    initial_state: CareOpsGraphState = {
        "workflow_run_id": str(wf_run.id),
        "organization_id": str(ctx.organization_id),
        "organization_name": ctx.organization_name,
        "initiated_by": str(ctx.user_id),
        "initiated_by_name": ctx.full_name,
        "initiated_by_role": ctx.role,
        "initiated_by_department": ctx.department,
        "initiated_by_permissions": sorted(ctx.permissions),
        "initiated_by_email": ctx.email,
        "instruction": payload.instruction,
        "department": dept,
        "patient_id": str(payload.patient_id) if payload.patient_id else None,
        "patient_name": payload.patient_name,
        "enquiry_id": str(payload.enquiry_id) if payload.enquiry_id else None,
        "document_id": str(payload.document_id) if payload.document_id else None,
        "preferred_date": payload.preferred_date.isoformat() if payload.preferred_date else None,
        "task_assignee_id": str(payload.task_assignee_id) if payload.task_assignee_id else None,
        "task_team": payload.task_team,
        "execution_plan": plan,
        "status": "Running",
    }

    run_config = {
        "configurable": {
            "thread_id": thread_id,
            "db": db,
            "llm_client": llm_client,
            "storage_client": storage_client,
        }
    }

    if checkpointer is not None:
        graph = build_careops_graph(checkpointer=checkpointer)
        graph.invoke(initial_state, config=run_config)
    else:
        with runtime_checkpointer() as saver:
            graph = build_careops_graph(checkpointer=saver)
            graph.invoke(initial_state, config=run_config)

    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=201,
        response_body={"workflow_run_id": str(wf_run.id)},
    )
    return get_workflow_run_detail(db, ctx=ctx, workflow_run_id=wf_run.id)


def resume_workflow_after_approval(
    db: Session,
    *,
    ctx: RequestContext,
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    idempotency_key: str | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
    llm_client: GeminiClient | None = None,
    storage_client: DocumentStorageBackend | None = None,
) -> tuple[Approval, ApprovalDecision, WorkflowRun | None]:
    """Record human decision and resume the paused LangGraph workflow from its checkpoint."""
    approval, decision_row = decide_approval(
        db,
        ctx=ctx,
        approval_id=approval_id,
        payload=payload,
        idempotency_key=idempotency_key,
    )

    if approval.workflow_run_id is None:
        return approval, decision_row, None

    wf_run = db.scalar(
        select(WorkflowRun).where(
            WorkflowRun.organization_id == ctx.organization_id,
            WorkflowRun.id == approval.workflow_run_id,
        )
    )
    if wf_run is None:
        return approval, decision_row, None

    if wf_run.status != "Waiting for Approval":
        return approval, decision_row, wf_run

    resume_payload = {
        "decision": decision_row.decision,
        "approval_id": str(approval.id),
        "expected_action_hash": decision_row.expected_action_hash,
        "reviewer_id": str(ctx.user_id),
        "reviewer_name": ctx.full_name,
        "reviewer_role": ctx.role,
        "reviewer_permissions": sorted(ctx.permissions),
        "reviewer_email": ctx.email,
        "reviewer_department": ctx.department,
        "reviewer_actor_type": ctx.actor_type,
        "notes": decision_row.notes,
    }
    run_config = {
        "configurable": {
            "thread_id": wf_run.langgraph_thread_id,
            "db": db,
            "llm_client": llm_client,
            "storage_client": storage_client,
        }
    }

    if checkpointer is not None:
        graph = build_careops_graph(checkpointer=checkpointer)
        graph.invoke(Command(resume=resume_payload), config=run_config)
    else:
        with runtime_checkpointer() as saver:
            graph = build_careops_graph(checkpointer=saver)
            graph.invoke(Command(resume=resume_payload), config=run_config)

    db.refresh(wf_run)
    return approval, decision_row, wf_run


def list_workflow_runs(db: Session, *, ctx: RequestContext) -> list[WorkflowRun]:
    if "workflows:read" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: workflows:read")
    stmt = (
        select(WorkflowRun)
        .where(WorkflowRun.organization_id == ctx.organization_id)
        .order_by(WorkflowRun.created_at.desc())
    )
    return list(db.scalars(stmt).all())


def get_workflow_run_detail(
    db: Session,
    *,
    ctx: RequestContext,
    workflow_run_id: UUID,
) -> tuple[WorkflowRun, list[WorkflowStep], list[Approval]]:
    if "workflows:read" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: workflows:read")

    wf_run = db.scalar(
        select(WorkflowRun).where(
            WorkflowRun.organization_id == ctx.organization_id,
            WorkflowRun.id == workflow_run_id,
        )
    )
    if wf_run is None:
        raise NotFoundError("Workflow run not found in organization.")

    steps = list(
        db.scalars(
            select(WorkflowStep)
            .where(
                WorkflowStep.organization_id == ctx.organization_id,
                WorkflowStep.workflow_run_id == wf_run.id,
            )
            .order_by(WorkflowStep.step_order.asc())
        ).all()
    )
    approvals = list(
        db.scalars(
            select(Approval).where(
                Approval.organization_id == ctx.organization_id,
                Approval.workflow_run_id == wf_run.id,
            )
        ).all()
    )
    return wf_run, steps, approvals


def cancel_workflow_run(
    db: Session,
    *,
    ctx: RequestContext,
    workflow_run_id: UUID,
) -> WorkflowRun:
    if "workflows:cancel" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: workflows:cancel")

    wf_run = db.scalar(
        select(WorkflowRun)
        .where(
            WorkflowRun.organization_id == ctx.organization_id,
            WorkflowRun.id == workflow_run_id,
        )
        .with_for_update()
    )
    if wf_run is None:
        raise NotFoundError("Workflow run not found in organization.")
    if wf_run.status in ("Completed", "Cancelled"):
        raise ConflictError(f"Cannot cancel workflow with status '{wf_run.status}'.")

    before = {"status": wf_run.status}
    wf_run.status = "Cancelled"
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Workflow Run Cancelled",
        target_type="workflow_run",
        target_id=str(wf_run.id),
        department=wf_run.department,
        policy_check="Passed",
        details="Workflow run cancelled by authorized staff.",
        before_state=before,
        after_state={"status": "Cancelled"},
        workflow_run_id=wf_run.id,
    )
    return wf_run
