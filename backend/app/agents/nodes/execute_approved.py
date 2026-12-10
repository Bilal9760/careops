from datetime import datetime, timezone
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from sqlalchemy import select

from app.agents.nodes.common import (
    get_existing_step,
    node_db_session,
    record_step_idempotent,
)
from app.agents.orchestrator.state import CareOpsGraphState
from app.core.errors import CareOpsError
from app.core.security import RequestContext
from app.models.approvals import Approval
from app.models.workflows import WorkflowRun
from app.modules.appointments.service import cancel_appointment, confirm_appointment
from app.modules.approvals.service import revalidate_approved_action
from app.modules.audit.service import record_audit_event
from app.modules.enquiries.service import send_enquiry_reply
from app.modules.tasks.service import create_task
from app.schemas.appointments import AppointmentCancelRequest, AppointmentConfirmRequest
from app.schemas.enquiries import EnquiryReplyRequest
from app.schemas.tasks import StaffTaskCreate


def _build_reviewer_context(state: CareOpsGraphState, decision_data: dict) -> RequestContext:
    return RequestContext(
        user_id=UUID(decision_data["reviewer_id"]),
        organization_id=UUID(state["organization_id"]),
        organization_name=state.get("organization_name", "Northstar Medical Centre"),
        role=decision_data.get("reviewer_role", "admin"),
        permissions=frozenset(decision_data.get("reviewer_permissions", [])),
        email=decision_data.get("reviewer_email", ""),
        full_name=decision_data.get("reviewer_name", "Authorized Reviewer"),
        department=decision_data.get("reviewer_department", "Operations"),
        actor_type=decision_data.get("reviewer_actor_type", "staff_member"),
    )


def execute_approved_node(
    state: CareOpsGraphState,
    config: RunnableConfig | None = None,
) -> CareOpsGraphState:
    """Revalidate exact approved payload and execute authorized operations deterministically."""
    run_id = UUID(state["workflow_run_id"])
    org_id = UUID(state["organization_id"])
    decision_data = state.get("human_decision") or {}
    decision_str = decision_data.get("decision", "Rejected")

    with node_db_session(state, config) as db:
        existing_exec = get_existing_step(
            db, workflow_run_id=run_id, step_key="execute_approved"
        )
        if existing_exec is not None and state.get("status") in ("Completed", "Cancelled", "Failed"):
            return {}

        wf_run = db.scalar(
            select(WorkflowRun).where(
                WorkflowRun.organization_id == org_id,
                WorkflowRun.id == run_id,
            )
        )
        reviewer_ctx = _build_reviewer_context(state, decision_data)
        appt_result = state.get("appointment_result") or {}
        provisional_appt_id = appt_result.get("provisional_appointment_id")

        if decision_str in ("Rejected", "Cancelled"):
            if provisional_appt_id:
                try:
                    cancel_appointment(
                        db,
                        ctx=reviewer_ctx,
                        appointment_id=UUID(provisional_appt_id),
                        payload=AppointmentCancelRequest(
                            reason=f"Workflow {decision_str.lower()} during human approval."
                        ),
                        idempotency_key=f"wf:{run_id}:cancel_appt",
                    )
                except CareOpsError:
                    pass

            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="approval_gate",
                step_order=5,
                title="Human Approval Gate",
                agent_code="staff_workflow",
                agent_name="Approval Governance Gate",
                status=decision_str,
                summary=f"Proposal {decision_str.lower()} by {reviewer_ctx.full_name}.",
                output_payload={"decision": decision_str},
                requires_approval=True,
            )
            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="execute_approved",
                step_order=6,
                title="Execute Authorized Operations",
                agent_code="staff_workflow",
                agent_name="Deterministic Execution Layer",
                status="Cancelled",
                summary=f"Execution aborted because approval was {decision_str.lower()}.",
                output_payload={"decision": decision_str},
            )
            if wf_run is not None:
                wf_run.status = "Cancelled"
                db.flush()

            record_audit_event(
                db,
                organization_id=org_id,
                actor_id=reviewer_ctx.user_id,
                actor_type=reviewer_ctx.actor_type,
                actor_label=reviewer_ctx.full_name,
                action=f"Workflow Cancelled ({decision_str})",
                target_type="workflow_run",
                target_id=str(run_id),
                department=state.get("department", "Operations"),
                policy_check="Passed",
                details=f"Workflow {decision_str.lower()} by staff; provisional hold released.",
                workflow_run_id=run_id,
            )
            return {"status": "Cancelled", "execution_result": {"decision": decision_str}}

        # Approved path: revalidate exact approval payload & execute deterministic services
        approval_id_str = decision_data.get("approval_id") or (
            (state.get("approval_records") or [{}])[0].get("approval_id")
        )
        if not approval_id_str:
            err = "Missing approval_id on workflow resume."
            if wf_run is not None:
                wf_run.status = "Failed"
                wf_run.error_message = err
                db.flush()
            return {"status": "Failed", "error": err}

        approval_id = UUID(approval_id_str)
        approval_row = db.scalar(
            select(Approval).where(
                Approval.organization_id == org_id,
                Approval.id == approval_id,
            )
        )

        exec_result: dict[str, object] = {
            "confirmed_appointment_id": None,
            "created_task_id": None,
            "dispatched_reply_enquiry_id": None,
        }

        try:
            # All downstream side effects share a savepoint. If a later operation
            # fails, an appointment or task cannot be committed as a misleading
            # partial success while the workflow is marked Failed.
            with db.begin_nested():
                if approval_row is None:
                    raise CareOpsError("Approval record not found.")

                revalidate_approved_action(
                    db,
                    organization_id=org_id,
                    approval_id=approval_id,
                    expected_action_type=approval_row.action_type,
                    expected_linked_record_id=approval_row.linked_record_id,
                    expected_draft_payload=approval_row.draft_payload,
                )

                approved_payload = approval_row.draft_payload or {}
                approved_appt_id = approved_payload.get("provisional_appointment_id")
                if approved_appt_id:
                    confirmed = confirm_appointment(
                        db,
                        ctx=reviewer_ctx,
                        appointment_id=UUID(approved_appt_id),
                        payload=AppointmentConfirmRequest(
                            approval_id=approval_id,
                            notes=f"Confirmed via workflow {run_id} approval {approval_id}.",
                        ),
                        idempotency_key=f"wf:{run_id}:confirm_appt",
                    )
                    exec_result["confirmed_appointment_id"] = str(confirmed.id)

                task_prop = approved_payload.get("task_proposal") or {}
                if task_prop.get("valid"):
                    created_task = create_task(
                        db,
                        ctx=reviewer_ctx,
                        payload=StaffTaskCreate(
                            title=task_prop["title"],
                            team=task_prop["team"],
                            assignee_id=UUID(task_prop["assignee_id"]) if task_prop.get("assignee_id") else None,
                            priority=task_prop.get("priority", "Standard"),
                            source_agent="Staff Workflow Agent",
                            workflow_run_id=run_id,
                            notes=task_prop.get("notes", ""),
                        ),
                        idempotency_key=task_prop.get("idempotency_key") or f"wf:{run_id}:staff_task",
                    )
                    exec_result["created_task_id"] = str(created_task.id)

                approved_enq_id = approved_payload.get("enquiry_id")
                approved_reply = approved_payload.get("draft_reply")
                is_clinical = bool(approved_payload.get("is_clinical_escalation"))
                if approved_enq_id and approved_reply and not is_clinical:
                    sent_enq = send_enquiry_reply(
                        db,
                        ctx=reviewer_ctx,
                        enquiry_id=UUID(approved_enq_id),
                        payload=EnquiryReplyRequest(
                            final_reply=approved_reply,
                            approval_id=approval_id,
                        ),
                        idempotency_key=f"wf:{run_id}:send_reply",
                        expected_approval_action_type=approval_row.action_type,
                    )
                    exec_result["dispatched_reply_enquiry_id"] = str(sent_enq.id)

        except CareOpsError as exc:
            if wf_run is not None:
                wf_run.status = "Failed"
                wf_run.error_message = exc.message
                db.flush()

            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="execute_approved",
                step_order=6,
                title="Execute Authorized Operations",
                agent_code="staff_workflow",
                agent_name="Deterministic Execution Layer",
                status="Failed",
                summary=f"Execution failed after approval: {exc.message}",
                output_payload={"error": exc.message},
            )
            record_audit_event(
                db,
                organization_id=org_id,
                actor_id=reviewer_ctx.user_id,
                actor_type=reviewer_ctx.actor_type,
                actor_label=reviewer_ctx.full_name,
                action="Workflow Execution Failed",
                target_type="workflow_run",
                target_id=str(run_id),
                department=state.get("department", "Operations"),
                policy_check="Escalated",
                details=exc.message,
                workflow_run_id=run_id,
            )
            return {"status": "Failed", "error": exc.message, "execution_result": exec_result}

        # All required operations succeeded -> mark Completed
        now_utc = datetime.now(timezone.utc)
        record_step_idempotent(
            db,
            organization_id=org_id,
            workflow_run_id=run_id,
            step_key="approval_gate",
            step_order=5,
            title="Human Approval Gate",
            agent_code="staff_workflow",
            agent_name="Approval Governance Gate",
            status="Completed",
            summary=f"Approved by {reviewer_ctx.full_name}.",
            output_payload={"decision": "Approved", "approval_id": str(approval_id)},
            requires_approval=True,
        )
        record_step_idempotent(
            db,
            organization_id=org_id,
            workflow_run_id=run_id,
            step_key="execute_approved",
            step_order=6,
            title="Execute Authorized Operations",
            agent_code="staff_workflow",
            agent_name="Deterministic Execution Layer",
            status="Completed",
            summary="Confirmed appointment (if held), created reception follow-up task, and recorded audit trail.",
            output_payload=exec_result,
        )
        if wf_run is not None:
            wf_run.status = "Completed"
            wf_run.completed_at = now_utc
            db.flush()

        record_audit_event(
            db,
            organization_id=org_id,
            actor_id=reviewer_ctx.user_id,
            actor_type=reviewer_ctx.actor_type,
            actor_label=reviewer_ctx.full_name,
            action="Workflow Completed",
            target_type="workflow_run",
            target_id=str(run_id),
            department=state.get("department", "Operations"),
            policy_check="Passed",
            details="All authorized workflow operations executed and verified.",
            after_state=exec_result,
            workflow_run_id=run_id,
        )
        return {"status": "Completed", "execution_result": exec_result}
