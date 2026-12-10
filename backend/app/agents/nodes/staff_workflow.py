from uuid import UUID

from langchain_core.runnables import RunnableConfig
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy import select

from app.agents.nodes.common import (
    build_request_context_from_state,
    get_existing_step,
    node_db_session,
    record_step_idempotent,
)
from app.agents.orchestrator.state import CareOpsGraphState
from app.models.identity import OrganizationMember, Profile
from app.schemas.tasks import StaffTaskCreate


def staff_workflow_node(
    state: CareOpsGraphState,
    config: RunnableConfig | None = None,
) -> CareOpsGraphState:
    """Agent 4: Validate department/assignee/permissions and prepare a follow-up task proposal."""
    run_id = UUID(state["workflow_run_id"])
    org_id = UUID(state["organization_id"])

    with node_db_session(state, config) as db:
        existing_step = get_existing_step(
            db, workflow_run_id=run_id, step_key="staff_workflow"
        )
        if existing_step is not None and state.get("task_proposal"):
            return {}

        ctx = build_request_context_from_state(state)
        if "tasks:create" not in ctx.permissions:
            proposal = {
                "valid": False,
                "validation_error": "Initiating user lacks tasks:create permission.",
            }
            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="staff_workflow",
                step_order=4,
                title="Prepare Reception Follow-Up Task",
                agent_code="staff_workflow",
                agent_name="Staff Workflow Agent",
                status="Failed",
                summary=proposal["validation_error"],
                output_payload=proposal,
            )
            return {"task_proposal": proposal, "error": proposal["validation_error"]}

        plan = state.get("execution_plan") or {}
        enquiry_result = state.get("enquiry_result") or {}
        is_esc = bool(enquiry_result.get("is_clinical_escalation"))

        team = state.get("task_team") or ("Reception" if not is_esc else str(plan.get("task_team", "Reception")))
        patient_label = state.get("patient_name") or enquiry_result.get("patient_name") or "Patient"
        default_title = (
            f"Clinical triage handoff review for {patient_label}"
            if is_esc
            else str(plan.get("task_title") or f"Reception follow-up for {patient_label} intake & appointment confirmation")
        )

        assignee_id_str = state.get("task_assignee_id")
        assignee_uuid: UUID | None = None
        assignee_name = "Reception Queue"

        if assignee_id_str:
            try:
                assignee_uuid = UUID(assignee_id_str)
            except ValueError:
                err = "Invalid assignee UUID supplied for staff task."
                proposal = {"valid": False, "validation_error": err}
                record_step_idempotent(
                    db,
                    organization_id=org_id,
                    workflow_run_id=run_id,
                    step_key="staff_workflow",
                    step_order=4,
                    title="Prepare Reception Follow-Up Task",
                    agent_code="staff_workflow",
                    agent_name="Staff Workflow Agent",
                    status="Failed",
                    summary=err,
                    output_payload=proposal,
                )
                return {"task_proposal": proposal, "error": err}

            member = db.scalar(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == org_id,
                    OrganizationMember.user_id == assignee_uuid,
                    OrganizationMember.is_active.is_(True),
                )
            )
            if member is None:
                err = "Assignee is not an active member of this organization."
                proposal = {"valid": False, "validation_error": err}
                record_step_idempotent(
                    db,
                    organization_id=org_id,
                    workflow_run_id=run_id,
                    step_key="staff_workflow",
                    step_order=4,
                    title="Prepare Reception Follow-Up Task",
                    agent_code="staff_workflow",
                    agent_name="Staff Workflow Agent",
                    status="Failed",
                    summary=err,
                    output_payload=proposal,
                )
                return {"task_proposal": proposal, "error": err}

            profile = db.scalar(select(Profile).where(Profile.id == assignee_uuid))
            assignee_name = profile.full_name if profile else "Assigned Staff"
        else:
            # Prefer active reception coordinator in this organization if available
            reception_member = db.scalar(
                select(OrganizationMember).where(
                    OrganizationMember.organization_id == org_id,
                    OrganizationMember.role == "reception_coordinator",
                    OrganizationMember.is_active.is_(True),
                )
            )
            if reception_member is not None:
                assignee_uuid = reception_member.user_id
                profile = db.scalar(select(Profile).where(Profile.id == assignee_uuid))
                assignee_name = profile.full_name if profile else "Reception Coordinator"

        try:
            validated = StaffTaskCreate(
                title=default_title[:240],
                team=team,  # type: ignore[arg-type]
                assignee_id=assignee_uuid,
                priority="High" if is_esc else "Standard",
                source_agent="Staff Workflow Agent",
                workflow_run_id=run_id,
                notes=f"Prepared by Staff Workflow Agent for workflow {run_id}; awaiting staff approval before creation.",
            )
        except PydanticValidationError as exc:
            err = f"Invalid task department or payload: {exc.errors()[0].get('msg', 'validation failed')}"
            proposal = {"valid": False, "validation_error": err}
            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="staff_workflow",
                step_order=4,
                title="Prepare Reception Follow-Up Task",
                agent_code="staff_workflow",
                agent_name="Staff Workflow Agent",
                status="Failed",
                summary=err,
                output_payload=proposal,
            )
            return {"task_proposal": proposal, "error": err}

        proposal = {
            "valid": True,
            "title": validated.title,
            "team": validated.team,
            "assignee_id": str(validated.assignee_id) if validated.assignee_id else None,
            "assignee_name": assignee_name,
            "priority": validated.priority,
            "notes": validated.notes,
            "idempotency_key": f"wf:{run_id}:staff_task",
        }
        summary = f"Prepared {validated.team} follow-up task proposal assigned to {assignee_name} (executes after approval)."
        record_step_idempotent(
            db,
            organization_id=org_id,
            workflow_run_id=run_id,
            step_key="staff_workflow",
            step_order=4,
            title="Prepare Reception Follow-Up Task",
            agent_code="staff_workflow",
            agent_name="Staff Workflow Agent",
            status="Completed",
            summary=summary,
            output_payload=proposal,
        )
        return {"task_proposal": proposal}
