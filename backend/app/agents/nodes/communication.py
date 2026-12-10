from uuid import UUID

from langchain_core.runnables import RunnableConfig

from app.agents.nodes.common import (
    build_request_context_from_state,
    get_existing_step,
    get_node_clients,
    node_db_session,
    record_step_idempotent,
)
from app.agents.orchestrator.prompts import build_execution_plan
from app.agents.orchestrator.state import CareOpsGraphState
from app.modules.enquiries.service import create_enquiry, get_enquiry, screen_enquiry_safety
from app.schemas.enquiries import EnquiryCreate


def patient_communication_node(
    state: CareOpsGraphState,
    config: RunnableConfig | None = None,
) -> CareOpsGraphState:
    """Agent 1: Classify enquiry, enforce clinical safety guardrails, and draft admin reply."""
    run_id = UUID(state["workflow_run_id"])
    org_id = UUID(state["organization_id"])
    llm_client, _ = get_node_clients(config)

    with node_db_session(state, config) as db:
        existing_step = get_existing_step(
            db, workflow_run_id=run_id, step_key="communication"
        )
        if existing_step is not None and state.get("enquiry_result"):
            return {}

        plan = state.get("execution_plan") or build_execution_plan(
            state["instruction"], llm_client=llm_client
        )
        department = state.get("department") or str(plan.get("target_department", "Cardiology"))
        ctx = build_request_context_from_state(state)

        enquiry_id_str = state.get("enquiry_id")
        if enquiry_id_str:
            enquiry = get_enquiry(db, ctx=ctx, enquiry_id=UUID(enquiry_id_str))
            if not enquiry.is_clinical_escalation and (
                enquiry.classification == "unclassified"
                or (llm_client.is_configured and enquiry.confidence is None)
            ):
                screening = screen_enquiry_safety(
                    subject=enquiry.subject,
                    message=enquiry.message,
                    llm_client=llm_client,
                )
                is_esc = bool(screening["is_clinical_escalation"])
                enquiry.is_clinical_escalation = is_esc
                enquiry.escalation_reason = screening["escalation_reason"]  # type: ignore[assignment]
                enquiry.classification = str(screening["classification"])
                enquiry.confidence = screening["confidence"]  # type: ignore[assignment]
                enquiry.status = "Escalated to Clinician" if is_esc else (
                    "Draft Ready" if screening["ai_draft_reply"] else "New"
                )
                enquiry.assigned_team = "Clinical Triage" if is_esc else enquiry.assigned_team
                enquiry.ai_draft_reply = None if is_esc else screening["ai_draft_reply"]  # type: ignore[assignment]
                db.flush()
        else:
            enquiry = create_enquiry(
                db,
                ctx=ctx,
                payload=EnquiryCreate(
                    patient_id=UUID(state["patient_id"]) if state.get("patient_id") else None,
                    patient_name=state.get("patient_name") or "Synthetic Intake Patient",
                    subject=f"{department} Administrative Enquiry",
                    message=state["instruction"],
                    assigned_team="Reception",
                ),
                llm_client=llm_client,
            )

        is_esc = bool(enquiry.is_clinical_escalation)
        summary = (
            f"Clinical/ambiguous guardrail triggered; escalated to Clinical Triage ({enquiry.escalation_reason})."
            if is_esc
            else f"Classified as {enquiry.classification}; prepared administrative confirmation draft."
        )

        enquiry_result = {
            "enquiry_id": str(enquiry.id),
            "patient_name": enquiry.patient_name,
            "is_clinical_escalation": is_esc,
            "classification": enquiry.classification,
            "escalation_reason": enquiry.escalation_reason,
            "ai_draft_reply": None if is_esc else enquiry.ai_draft_reply,
            "status": enquiry.status,
        }

        record_step_idempotent(
            db,
            organization_id=org_id,
            workflow_run_id=run_id,
            step_key="communication",
            step_order=1,
            title="Screen Patient Enquiry & Draft Administrative Reply",
            agent_code="patient_communication",
            agent_name="Patient Communication Agent",
            status="Completed",
            summary=summary,
            output_payload=enquiry_result,
        )

        return {
            "department": department,
            "execution_plan": plan,
            "enquiry_id": str(enquiry.id),
            "enquiry_result": enquiry_result,
        }
