from uuid import UUID

from langchain_core.runnables import RunnableConfig

from app.agents.nodes.common import (
    build_request_context_from_state,
    get_existing_step,
    node_db_session,
    record_step_idempotent,
)
from app.agents.orchestrator.state import CareOpsGraphState
from app.modules.documents.service import get_document


def _pick_field_value(doc_fields: dict, key: str) -> str | None:
    entry = doc_fields.get(key)
    if isinstance(entry, dict):
        val = entry.get("value")
        return str(val).strip() if val else None
    if isinstance(entry, str) and entry.strip():
        return entry.strip()
    return None


def documentation_node(
    state: CareOpsGraphState,
    config: RunnableConfig | None = None,
) -> CareOpsGraphState:
    """Agent 2: Inspect uploaded document extraction, separate extracted vs verified fields, and flag gaps."""
    run_id = UUID(state["workflow_run_id"])
    org_id = UUID(state["organization_id"])

    with node_db_session(state, config) as db:
        existing_step = get_existing_step(
            db, workflow_run_id=run_id, step_key="documentation"
        )
        if existing_step is not None and state.get("documentation_result"):
            return {}

        ctx = build_request_context_from_state(state)
        doc_id_str = state.get("document_id")

        if not doc_id_str:
            doc_result = {
                "document_id": None,
                "extraction_status": "missing_document",
                "status": "Needs Review",
                "extracted_fields": {},
                "review_required_fields": ["no_registration_document_attached"],
                "verified_fields": {},
                "derived_patient_name": state.get("patient_name"),
                "derived_department": state.get("department"),
                "has_unverified_fields": True,
            }
            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="documentation",
                step_order=2,
                title="Review Uploaded Registration Document",
                agent_code="documentation",
                agent_name="Documentation Agent",
                status="Completed",
                summary="No registration document attached; flagged for reception document collection.",
                output_payload=doc_result,
            )
            return {"documentation_result": doc_result}

        doc = get_document(db, ctx=ctx, document_id=UUID(doc_id_str))
        verified = dict(doc.verified_fields or {})
        extracted = dict(doc.extracted_fields or {})
        review_required = list(doc.review_required_fields or [])

        # Prefer verified fields; fall back to unverified extracted proposal as hint only.
        derived_patient_name = (
            _pick_field_value(verified, "patient_name")
            or _pick_field_value(extracted, "patient_name")
            or state.get("patient_name")
        )
        derived_dept = (
            _pick_field_value(verified, "department")
            or _pick_field_value(extracted, "department")
            or state.get("department")
        )

        has_unverified = doc.status != "Verified" or bool(review_required)
        summary = (
            f"Document '{doc.file_name}' ({doc.extraction_status}): "
            f"{len(verified)} verified, {len(review_required)} field(s) requiring staff review."
        )

        doc_result = {
            "document_id": str(doc.id),
            "file_name": doc.file_name,
            "extraction_status": doc.extraction_status,
            "status": doc.status,
            "extracted_fields": extracted,
            "review_required_fields": review_required,
            "verified_fields": verified,
            "derived_patient_name": derived_patient_name,
            "derived_department": derived_dept,
            "has_unverified_fields": has_unverified,
        }

        record_step_idempotent(
            db,
            organization_id=org_id,
            workflow_run_id=run_id,
            step_key="documentation",
            step_order=2,
            title="Extract & Flag Registration Details",
            agent_code="documentation",
            agent_name="Documentation Agent",
            status="Completed",
            summary=summary,
            output_payload=doc_result,
        )

        updates: CareOpsGraphState = {"documentation_result": doc_result}
        if derived_patient_name and not state.get("patient_name"):
            updates["patient_name"] = derived_patient_name
        return updates
