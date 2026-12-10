from uuid import UUID

from langchain_core.runnables import RunnableConfig
from sqlalchemy import select

from app.agents.nodes.common import (
    build_request_context_from_state,
    get_existing_step,
    node_db_session,
    record_step_idempotent,
)
from app.agents.orchestrator.state import CareOpsGraphState
from app.models.workflows import WorkflowRun
from app.modules.approvals.service import create_approval_proposal
from app.modules.audit.service import record_audit_event
from app.schemas.approvals import ApprovalProposalCreate


def prepare_approvals_node(
    state: CareOpsGraphState,
    config: RunnableConfig | None = None,
) -> CareOpsGraphState:
    """Persist idempotent Approval records BEFORE entering the interrupt() node."""
    run_id = UUID(state["workflow_run_id"])
    org_id = UUID(state["organization_id"])

    with node_db_session(state, config) as db:
        wf_run = db.scalar(
            select(WorkflowRun).where(
                WorkflowRun.organization_id == org_id,
                WorkflowRun.id == run_id,
            )
        )
        if state.get("error"):
            if wf_run is not None:
                wf_run.status = "Failed"
                wf_run.error_message = state["error"]
                db.flush()
            record_audit_event(
                db,
                organization_id=org_id,
                actor_id=UUID(state["initiated_by"]),
                actor_type="system_policy",
                actor_label="CareOps Orchestrator",
                action="Workflow Failed Before Approval Gate",
                target_type="workflow_run",
                target_id=str(run_id),
                department=state.get("department", "Operations"),
                policy_check="Escalated",
                details=state["error"] or "Workflow preparation failed.",
                workflow_run_id=run_id,
            )
            return {"status": "Failed"}

        existing_step = get_existing_step(
            db, workflow_run_id=run_id, step_key="approval_gate"
        )
        if existing_step is not None and state.get("approval_records"):
            return {"status": "Waiting for Approval"}

        ctx = build_request_context_from_state(state, actor_type="ai_agent")
        enquiry_result = state.get("enquiry_result") or {}
        doc_result = state.get("documentation_result") or {}
        appt_result = state.get("appointment_result") or {}
        task_proposal = state.get("task_proposal") or {}
        department = state.get("department") or "Cardiology"

        provisional_appt_id = appt_result.get("provisional_appointment_id")
        enquiry_id = enquiry_result.get("enquiry_id")
        is_clinical = bool(enquiry_result.get("is_clinical_escalation"))

        draft_payload = {
            "workflow_run_id": str(run_id),
            "department": department,
            "enquiry_id": enquiry_id,
            "is_clinical_escalation": is_clinical,
            "draft_reply": None if is_clinical else enquiry_result.get("ai_draft_reply"),
            "document_id": doc_result.get("document_id"),
            "provisional_appointment_id": provisional_appt_id,
            "slot_start_utc": appt_result.get("start_at_utc"),
            "slot_end_utc": appt_result.get("end_at_utc"),
            "task_proposal": task_proposal,
        }

        if provisional_appt_id:
            action_type = "confirm_appointment"
            linked_record_type = "appointment"
            linked_record_id = UUID(provisional_appt_id)
            category = "Appointment"
            title = f"Confirm {department} appointment & assign reception follow-up"
        elif is_clinical and enquiry_id:
            action_type = "clinical_escalation_followup"
            linked_record_type = "enquiry"
            linked_record_id = UUID(enquiry_id)
            category = "Patient Reply"
            title = f"Review clinical escalation & assign triage follow-up"
        else:
            action_type = "execute_workflow_bundle"
            linked_record_type = "workflow_run"
            linked_record_id = run_id
            category = "Appointment"
            title = f"Authorize {department} administrative workflow actions"

        summary = (
            f"Proposed by multi-agent workflow ({run_id}): "
            + ("Confirm provisional slot, " if provisional_appt_id else "No slot held, ")
            + ("assign reception follow-up task" if task_proposal.get("valid") else "task review")
            + (" (clinical escalation — outbound reply suppressed)." if is_clinical else " & record confirmation.")
        )
        rationale = (
            "All preliminary checks completed. Human authorization is required before confirming bookings, "
            "creating staff assignments, or recording patient confirmations."
        )

        approval = create_approval_proposal(
            db,
            ctx=ctx,
            payload=ApprovalProposalCreate(
                workflow_run_id=run_id,
                category=category,  # type: ignore[arg-type]
                department=department,
                proposed_by_agent="CareOps Orchestrator",
                title=title,
                summary=summary,
                rationale=rationale,
                action_type=action_type,
                draft_payload=draft_payload,
                linked_record_type=linked_record_type,
                linked_record_id=linked_record_id,
            ),
            proposed_by_user_id=None,
        )

        if wf_run is not None:
            wf_run.status = "Waiting for Approval"
            wf_run.execution_plan = state.get("execution_plan", {})
            db.flush()

        record_step_idempotent(
            db,
            organization_id=org_id,
            workflow_run_id=run_id,
            step_key="approval_gate",
            step_order=5,
            title="Human Approval Gate",
            agent_code="staff_workflow",
            agent_name="Approval Governance Gate",
            status="Waiting for Approval",
            summary=f"Waiting for authorized staff decision on approval {approval.id}.",
            output_payload={
                "approval_id": str(approval.id),
                "action_type": approval.action_type,
                "action_hash": approval.action_hash,
            },
            requires_approval=True,
        )

        return {
            "status": "Waiting for Approval",
            "approval_records": [
                {
                    "approval_id": str(approval.id),
                    "action_type": approval.action_type,
                    "action_hash": approval.action_hash,
                    "linked_record_type": approval.linked_record_type,
                    "linked_record_id": str(approval.linked_record_id) if approval.linked_record_id else None,
                }
            ],
        }
