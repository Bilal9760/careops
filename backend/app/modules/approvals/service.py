import hmac
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenPolicyError, NotFoundError
from app.core.idempotency import canonical_sha256, check_idempotency, store_idempotency
from app.core.security import RequestContext
from app.models.approvals import Approval, ApprovalDecision
from app.models.workflows import WorkflowRun
from app.modules.audit.service import record_audit_event
from app.schemas.approvals import ApprovalDecisionRequest, ApprovalProposalCreate


def compute_action_hash(
    *,
    action_type: str,
    linked_record_type: str | None,
    linked_record_id: UUID | None,
    draft_payload: dict[str, Any],
) -> str:
    """Compute canonical SHA-256 hash over the exact proposed action payload."""
    canonical_body = {
        "action_type": action_type,
        "linked_record_type": linked_record_type,
        "linked_record_id": str(linked_record_id) if linked_record_id else None,
        "draft_payload": draft_payload,
    }
    return canonical_sha256(canonical_body)


def create_approval_proposal(
    db: Session,
    *,
    ctx: RequestContext,
    payload: ApprovalProposalCreate,
    proposed_by_user_id: UUID | None = None,
) -> Approval:
    """Idempotently create an approval proposal with canonical action_hash."""
    if payload.workflow_run_id is not None:
        workflow = db.scalar(
            select(WorkflowRun).where(
                WorkflowRun.organization_id == ctx.organization_id,
                WorkflowRun.id == payload.workflow_run_id,
            )
        )
        if workflow is None:
            raise NotFoundError("Related workflow does not belong to this organization.")

    action_hash = compute_action_hash(
        action_type=payload.action_type,
        linked_record_type=payload.linked_record_type,
        linked_record_id=payload.linked_record_id,
        draft_payload=payload.draft_payload,
    )

    existing = db.scalar(
        select(Approval).where(
            Approval.organization_id == ctx.organization_id,
            Approval.workflow_run_id == payload.workflow_run_id,
            Approval.action_type == payload.action_type,
            Approval.action_hash == action_hash,
        )
    )
    if existing is not None:
        return existing

    approval = Approval(
        organization_id=ctx.organization_id,
        workflow_run_id=payload.workflow_run_id,
        category=payload.category,
        department=payload.department,
        proposed_by_agent=payload.proposed_by_agent,
        proposed_by_user_id=proposed_by_user_id,
        title=payload.title,
        summary=payload.summary,
        rationale=payload.rationale,
        action_type=payload.action_type,
        action_hash=action_hash,
        draft_payload=payload.draft_payload,
        linked_record_type=payload.linked_record_type,
        linked_record_id=payload.linked_record_id,
        status="Pending",
    )
    db.add(approval)
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=payload.proposed_by_agent,
        action="Approval Proposal Created",
        target_type="approval",
        target_id=str(approval.id),
        department=approval.department,
        policy_check="Human Approval Required",
        details=f"Created approval gate '{approval.title}' ({approval.action_type}).",
        after_state={"status": approval.status, "action_hash": approval.action_hash},
        workflow_run_id=approval.workflow_run_id,
    )
    return approval


def list_approvals(
    db: Session,
    *,
    organization_id: UUID,
    status_filter: str | None = None,
) -> list[Approval]:
    stmt = (
        select(Approval)
        .where(Approval.organization_id == organization_id)
        .order_by(Approval.created_at.desc())
    )
    if status_filter:
        stmt = stmt.where(Approval.status == status_filter)
    return list(db.scalars(stmt).all())


def get_approval(db: Session, *, organization_id: UUID, approval_id: UUID) -> Approval:
    approval = db.scalar(
        select(Approval).where(
            Approval.organization_id == organization_id,
            Approval.id == approval_id,
        )
    )
    if approval is None:
        raise NotFoundError("Approval proposal not found.")
    return approval


def decide_approval(
    db: Session,
    *,
    ctx: RequestContext,
    approval_id: UUID,
    payload: ApprovalDecisionRequest,
    idempotency_key: str | None = None,
) -> tuple[Approval, ApprovalDecision]:
    """Approve, reject, or cancel a Pending approval after verifying permissions, anti-self-approval, and payload hash."""
    if "approvals:decide" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: approvals:decide")

    if ctx.actor_type != "staff_member":
        raise ForbiddenPolicyError("Autonomous agents cannot approve or decide sensitive actions.")

    endpoint = f"POST /api/v1/approvals/{approval_id}/decision"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        approval = get_approval(db, organization_id=ctx.organization_id, approval_id=approval_id)
        decision_row = db.scalar(
            select(ApprovalDecision).where(
                ApprovalDecision.organization_id == ctx.organization_id,
                ApprovalDecision.approval_id == approval_id,
            )
        )
        if decision_row is None:
            raise ConflictError("Cached idempotency record has no matching decision row.")
        return approval, decision_row

    approval = db.scalar(
        select(Approval)
        .where(
            Approval.organization_id == ctx.organization_id,
            Approval.id == approval_id,
        )
        .with_for_update()
    )
    if approval is None:
        raise NotFoundError("Approval proposal not found.")

    if approval.proposed_by_user_id is not None and approval.proposed_by_user_id == ctx.user_id:
        raise ForbiddenPolicyError(
            "Self-approval is prohibited; a different authorized staff member must review this proposal."
        )

    if approval.status != "Pending":
        raise ConflictError(
            f"Approval cannot be decided because its current status is '{approval.status}'."
        )

    existing_decision = db.scalar(
        select(ApprovalDecision).where(ApprovalDecision.approval_id == approval.id)
    )
    if existing_decision is not None:
        raise ConflictError("A decision has already been recorded for this approval.")

    recomputed_hash = compute_action_hash(
        action_type=approval.action_type,
        linked_record_type=approval.linked_record_type,
        linked_record_id=approval.linked_record_id,
        draft_payload=approval.draft_payload,
    )
    if not hmac.compare_digest(recomputed_hash, approval.action_hash) or not hmac.compare_digest(
        payload.expected_action_hash, approval.action_hash
    ):
        record_audit_event(
            db,
            organization_id=ctx.organization_id,
            actor_id=ctx.user_id,
            actor_type=ctx.actor_type,
            actor_label=ctx.full_name,
            action="Approval Hash Verification Failed",
            target_type="approval",
            target_id=str(approval.id),
            department=approval.department,
            policy_check="Escalated",
            details="Rejected approval decision due to action payload hash mismatch.",
            before_state={"stored_hash": approval.action_hash, "recomputed_hash": recomputed_hash},
            after_state={"expected_action_hash": payload.expected_action_hash},
            workflow_run_id=approval.workflow_run_id,
        )
        raise ConflictError(
            "Approval payload hash mismatch; the proposed action appears stale or modified."
        )

    before_state = {"status": approval.status}
    approval.status = payload.decision
    decided_at = datetime.now(timezone.utc)
    decision_row = ApprovalDecision(
        organization_id=ctx.organization_id,
        approval_id=approval.id,
        reviewer_id=ctx.user_id,
        decision=payload.decision,
        notes=payload.notes,
        expected_action_hash=payload.expected_action_hash,
        decided_at=decided_at,
    )
    db.add(decision_row)
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action=f"Approval {payload.decision}",
        target_type="approval",
        target_id=str(approval.id),
        department=approval.department,
        policy_check="Passed",
        details=f"Staff member {ctx.full_name} marked approval as {payload.decision}.",
        before_state=before_state,
        after_state={"status": approval.status, "decision_id": str(decision_row.id)},
        workflow_run_id=approval.workflow_run_id,
    )

    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=200,
        response_body={"approval_id": str(approval.id), "decision": payload.decision},
    )
    return approval, decision_row


def revalidate_approved_action(
    db: Session,
    *,
    organization_id: UUID,
    approval_id: UUID,
    expected_action_type: str,
    expected_linked_record_id: UUID | None,
    expected_draft_payload: dict[str, Any] | None = None,
) -> Approval:
    """Revalidate an Approved record right before executing downstream state changes."""
    approval = db.scalar(
        select(Approval)
        .where(
            Approval.organization_id == organization_id,
            Approval.id == approval_id,
        )
        .with_for_update()
    )
    if approval is None:
        raise NotFoundError("Referenced approval record does not exist in this organization.")

    if approval.status != "Approved":
        raise ForbiddenPolicyError(
            f"Referenced approval is '{approval.status}', not 'Approved'."
        )

    if approval.action_type != expected_action_type:
        raise ConflictError("Approval action_type does not match the target operation.")

    if expected_linked_record_id is not None and approval.linked_record_id != expected_linked_record_id:
        raise ConflictError("Approval linked_record_id does not match the target record.")

    recomputed_hash = compute_action_hash(
        action_type=approval.action_type,
        linked_record_type=approval.linked_record_type,
        linked_record_id=approval.linked_record_id,
        draft_payload=approval.draft_payload,
    )
    if not hmac.compare_digest(recomputed_hash, approval.action_hash):
        raise ConflictError("Stored approval payload integrity check failed.")

    if expected_draft_payload is not None:
        expected_hash = compute_action_hash(
            action_type=expected_action_type,
            linked_record_type=approval.linked_record_type,
            linked_record_id=expected_linked_record_id,
            draft_payload=expected_draft_payload,
        )
        if not hmac.compare_digest(expected_hash, approval.action_hash):
            raise ConflictError("Execution payload does not match the exact approved payload.")

    decision = db.scalar(
        select(ApprovalDecision).where(
            ApprovalDecision.organization_id == organization_id,
            ApprovalDecision.approval_id == approval.id,
            ApprovalDecision.decision == "Approved",
        )
    )
    if decision is None:
        raise ForbiddenPolicyError("No recorded human approval decision found for this action.")

    return approval
