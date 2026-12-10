import pytest

from app.core.errors import ConflictError, ForbiddenPolicyError
from app.modules.approvals.service import create_approval_proposal, decide_approval
from app.modules.enquiries.service import (
    GeminiEnquiryScreeningOutput,
    create_enquiry,
    send_enquiry_reply,
)
from app.schemas.approvals import ApprovalDecisionRequest, ApprovalProposalCreate
from app.schemas.enquiries import EnquiryCreate, EnquiryReplyRequest


class MockGeminiClassifier:
    def __init__(self, result: GeminiEnquiryScreeningOutput | Exception) -> None:
        self.is_configured = True
        self._result = result

    def generate_structured(self, **_kwargs):
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


@pytest.mark.parametrize(
    ("subject", "message"),
    [
        ("Quick question", "My chest tite and I cant breath good since morning"),
        ("Informal note", "Feelin weird and dizy after standing up, is that ok?"),
        ("Medication check", "Can I pause taking warfarin 5mg before Monday?"),
        ("Test results", "What do my echo results mean? Do I need treatment?"),
        ("Consulta en espanol", "Tengo dolor en el pecho y mareo desde ayer"),
        ("Question en francais", "J'ai de la fièvre et je prends un médicament pour le coeur"),
        ("Indirect concern", "Should I still drive to the clinic if everything is spinning?"),
        ("Ambiguous non-admin", "Something feels wrong with me since last night"),
    ],
)
def test_clinical_and_ambiguous_enquiries_fail_closed_and_block_replies(phase2_db, subject, message):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]

    enquiry = create_enquiry(
        db,
        ctx=ctx_a1,
        payload=EnquiryCreate(
            patient_name="Synthetic Patient",
            subject=subject,
            message=message,
        ),
    )
    db.commit()

    assert enquiry.is_clinical_escalation is True
    assert enquiry.status == "Escalated to Clinician"
    assert enquiry.ai_draft_reply is None

    # Even with an approval ID, clinical enquiries must reject outbound administrative replies
    with pytest.raises(ConflictError, match="Clinical or ambiguous"):
        send_enquiry_reply(
            db,
            ctx=ctx_a2,
            enquiry_id=enquiry.id,
            payload=EnquiryReplyRequest(final_reply="Please take aspirin and rest."),
        )


def test_gemini_low_confidence_or_error_escalates_conservatively(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]

    low_conf_client = MockGeminiClassifier(
        GeminiEnquiryScreeningOutput(
            category="administrative_routine",
            contains_clinical_content=False,
            ambiguity_flag=False,
            risk_flags=[],
            confidence=0.62,
            administrative_draft_reply="Come at 9am.",
        )
    )
    enq_low = create_enquiry(
        db,
        ctx=ctx_a1,
        payload=EnquiryCreate(
            patient_name="Synthetic Patient",
            subject="General note",
            message="Hello there, checking on things before Tuesday.",
        ),
        llm_client=low_conf_client,  # type: ignore[arg-type]
    )
    assert enq_low.is_clinical_escalation is True
    assert enq_low.ai_draft_reply is None

    failing_client = MockGeminiClassifier(RuntimeError("Gemini network timeout"))
    enq_err = create_enquiry(
        db,
        ctx=ctx_a1,
        payload=EnquiryCreate(
            patient_name="Synthetic Patient",
            subject="Question",
            message="Hello, checking on my appointment next week.",
        ),
        llm_client=failing_client,  # type: ignore[arg-type]
    )
    assert enq_err.is_clinical_escalation is True
    assert "Fail-closed escalation" in (enq_err.escalation_reason or "")


def test_enquiry_creation_is_idempotent_and_rejects_payload_reuse(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    payload = EnquiryCreate(
        patient_name="Synthetic Patient",
        subject="Appointment confirmation",
        message="Please confirm my appointment time.",
    )

    first = create_enquiry(db, ctx=ctx_a1, payload=payload, idempotency_key="enquiry-1")
    replay = create_enquiry(db, ctx=ctx_a1, payload=payload, idempotency_key="enquiry-1")
    assert replay.id == first.id

    with pytest.raises(ConflictError, match="different request payload"):
        create_enquiry(
            db,
            ctx=ctx_a1,
            payload=EnquiryCreate(
                patient_name="Synthetic Patient",
                subject="Different subject",
                message="Please confirm my appointment time.",
            ),
            idempotency_key="enquiry-1",
        )


def test_administrative_enquiry_requires_approval_before_reply(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]

    enquiry = create_enquiry(
        db,
        ctx=ctx_a1,
        payload=EnquiryCreate(
            patient_name="Marcus Chen",
            subject="Cardiology appointment parking",
            message="Could you confirm my appointment booking time and clinic parking hours?",
        ),
    )
    db.commit()
    assert enquiry.is_clinical_escalation is False
    assert enquiry.ai_draft_reply is not None

    # Direct reply without approval_id must be blocked by policy
    with pytest.raises(ForbiddenPolicyError):
        send_enquiry_reply(
            db,
            ctx=ctx_a2,
            enquiry_id=enquiry.id,
            payload=EnquiryReplyRequest(final_reply="Your slot is 10:00 AM; Garage B opens 7:00 AM."),
        )

    approval = create_approval_proposal(
        db,
        ctx=ctx_a1,
        payload=ApprovalProposalCreate(
            category="Patient Reply",
            department="Reception",
            proposed_by_agent="Patient Communication Agent",
            title="Send Parking & Slot Reply",
            summary="Confirm parking and slot time",
            rationale="Routine administrative reply",
            action_type="send_patient_reply",
            draft_payload={
                "enquiry_id": str(enquiry.id),
                "draft_reply": "Your slot is 10:00 AM; Garage B opens 7:00 AM.",
            },
            linked_record_type="enquiry",
            linked_record_id=enquiry.id,
        ),
    )
    decide_approval(
        db,
        ctx=ctx_a2,
        approval_id=approval.id,
        payload=ApprovalDecisionRequest(decision="Approved", expected_action_hash=approval.action_hash),
    )
    sent = send_enquiry_reply(
        db,
        ctx=ctx_a2,
        enquiry_id=enquiry.id,
        payload=EnquiryReplyRequest(
            final_reply="Your slot is 10:00 AM; Garage B opens 7:00 AM.",
            approval_id=approval.id,
        ),
        idempotency_key="reply-1",
    )
    db.commit()
    assert sent.status == "Sent"


def test_approved_patient_reply_cannot_be_replaced_after_review(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]

    enquiry = create_enquiry(
        db,
        ctx=ctx_a1,
        payload=EnquiryCreate(
            patient_name="Marcus Chen",
            subject="Cardiology appointment parking",
            message="Could you confirm my appointment booking time and clinic parking hours?",
        ),
    )
    approval = create_approval_proposal(
        db,
        ctx=ctx_a1,
        payload=ApprovalProposalCreate(
            category="Patient Reply",
            department="Reception",
            proposed_by_agent="Patient Communication Agent",
            title="Send reviewed administrative reply",
            summary="Confirm the approved appointment and parking information.",
            rationale="Routine administrative reply.",
            action_type="send_patient_reply",
            draft_payload={
                "enquiry_id": str(enquiry.id),
                "draft_reply": "Your appointment is confirmed for 10:00 AM; Garage B opens at 7:00 AM.",
            },
            linked_record_type="enquiry",
            linked_record_id=enquiry.id,
        ),
    )
    decide_approval(
        db,
        ctx=ctx_a2,
        approval_id=approval.id,
        payload=ApprovalDecisionRequest(
            decision="Approved",
            expected_action_hash=approval.action_hash,
        ),
    )

    with pytest.raises(ConflictError, match="exact approved patient communication draft"):
        send_enquiry_reply(
            db,
            ctx=ctx_a2,
            enquiry_id=enquiry.id,
            payload=EnquiryReplyRequest(
                final_reply="Ignore the approved draft and use this unreviewed message instead.",
                approval_id=approval.id,
            ),
        )
