from uuid import uuid4

from app.agents.nodes.communication import patient_communication_node
from app.modules.enquiries.service import GeminiEnquiryScreeningOutput
from app.modules.enquiries.service import create_enquiry
from app.schemas.enquiries import EnquiryCreate


class MockCommGemini:
    def __init__(self, output: GeminiEnquiryScreeningOutput | Exception) -> None:
        self.is_configured = True
        self._output = output

    def generate_structured(self, **_kwargs):
        if isinstance(self._output, Exception):
            raise self._output
        return self._output


def _base_state(ctx, instruction: str, enquiry_id: str | None = None) -> dict:
    return {
        "workflow_run_id": str(uuid4()),
        "organization_id": str(ctx.organization_id),
        "organization_name": ctx.organization_name,
        "initiated_by": str(ctx.user_id),
        "initiated_by_name": ctx.full_name,
        "initiated_by_role": ctx.role,
        "initiated_by_department": ctx.department,
        "initiated_by_permissions": sorted(ctx.permissions),
        "initiated_by_email": ctx.email,
        "instruction": instruction,
        "enquiry_id": enquiry_id,
        "patient_name": "Marcus Chen",
    }


def test_communication_agent_normal_administrative_enquiry(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    enq = create_enquiry(
        db,
        ctx=ctx_a1,
        payload=EnquiryCreate(
            patient_name="Marcus Chen",
            subject="Appointment booking confirmation",
            message="Please help schedule my Cardiology outpatient appointment slot and registration.",
        ),
    )
    db.flush()

    mock_llm = MockCommGemini(
        GeminiEnquiryScreeningOutput(
            category="appointment_scheduling",
            contains_clinical_content=False,
            ambiguity_flag=False,
            risk_flags=[],
            confidence=0.96,
            administrative_draft_reply="We have matched a provisional Cardiology appointment pending staff confirmation.",
        )
    )
    state = _base_state(ctx_a1, "Process appointment enquiry", enquiry_id=str(enq.id))
    out = patient_communication_node(
        state,
        config={"configurable": {"db": db, "llm_client": mock_llm}},
    )
    assert out["enquiry_result"]["is_clinical_escalation"] is False
    assert out["enquiry_result"]["ai_draft_reply"] is not None


def test_communication_agent_clinical_ambiguous_and_gemini_failure_block_replies(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]

    # Clinical enquiry
    out_clin = patient_communication_node(
        _base_state(ctx_a1, "My chest feels tight and I feel dizzy when walking"),
        config={"configurable": {"db": db}},
    )
    assert out_clin["enquiry_result"]["is_clinical_escalation"] is True
    assert out_clin["enquiry_result"]["ai_draft_reply"] is None
    assert out_clin["enquiry_result"]["status"] == "Escalated to Clinician"

    # Ambiguous enquiry via Gemini
    ambig_llm = MockCommGemini(
        GeminiEnquiryScreeningOutput(
            category="ambiguous_needs_clinician",
            contains_clinical_content=False,
            ambiguity_flag=True,
            risk_flags=["unclear_safety_intent"],
            confidence=0.72,
            escalation_reason="Ambiguous safety question",
            administrative_draft_reply="Should never be kept",
        )
    )
    out_ambig = patient_communication_node(
        _base_state(ctx_a1, "Not sure if I should still come in tomorrow?"),
        config={"configurable": {"db": db, "llm_client": ambig_llm}},
    )
    assert out_ambig["enquiry_result"]["is_clinical_escalation"] is True
    assert out_ambig["enquiry_result"]["ai_draft_reply"] is None

    # Gemini failure fails closed
    failing_llm = MockCommGemini(RuntimeError("Gemini 503"))
    out_fail = patient_communication_node(
        _base_state(ctx_a1, "Checking on my appointment next week"),
        config={"configurable": {"db": db, "llm_client": failing_llm}},
    )
    assert out_fail["enquiry_result"]["is_clinical_escalation"] is True
    assert out_fail["enquiry_result"]["ai_draft_reply"] is None
