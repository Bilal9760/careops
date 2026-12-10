from datetime import datetime, timedelta, timezone
from dataclasses import replace
from uuid import uuid4

import pytest

from app.core.errors import ConflictError, ForbiddenPolicyError, NotFoundError, ValidationError
from app.core.idempotency import check_idempotency
from app.modules.appointments.service import confirm_appointment, create_provisional_hold
from app.modules.approvals.service import (
    create_approval_proposal,
    decide_approval,
    revalidate_approved_action,
)
from app.modules.documents.service import get_document, upload_and_process_document
from app.modules.enquiries.service import create_enquiry, get_enquiry
from app.modules.tasks.service import create_task, get_task, update_task_status
from app.schemas.appointments import AppointmentConfirmRequest, ProvisionalHoldCreate
from app.schemas.approvals import ApprovalDecisionRequest, ApprovalProposalCreate
from app.schemas.enquiries import EnquiryCreate
from app.schemas.tasks import StaffTaskCreate, StaffTaskStatusUpdate
from tests.conftest import FakeStorageBackend
from tests.test_document_processing import _make_pdf_bytes


def test_postgres_idempotency_check_serializes_same_key():
    class FakeDialect:
        name = "postgresql"

    class FakeBind:
        dialect = FakeDialect()

    class FakePostgresSession:
        def __init__(self):
            self.executed = []

        def get_bind(self):
            return FakeBind()

        def execute(self, statement, params):
            self.executed.append((str(statement), params))

        def scalar(self, _statement):
            return None

    db = FakePostgresSession()
    cached, _ = check_idempotency(
        db,
        organization_id=uuid4(),
        endpoint="POST /api/v1/tasks",
        idempotency_key="concurrent-retry",
        payload={"title": "same request"},
    )

    assert cached is None
    assert len(db.executed) == 1
    assert "pg_advisory_xact_lock" in db.executed[0][0]


def test_task_permissions_status_transitions_and_cross_org_isolation(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    ctx_b1 = phase2_db["ctx_b1"]

    # Invalid assignee from Org B rejected in Org A
    with pytest.raises(ValidationError, match="active member"):
        create_task(
            db,
            ctx=ctx_a1,
            payload=StaffTaskCreate(
                title="Cross-org assignee attempt",
                team="Reception",
                assignee_id=ctx_b1.user_id,
            ),
        )

    task = create_task(
        db,
        ctx=ctx_a1,
        payload=StaffTaskCreate(
            title="Confirm outpatient referral intake",
            team="Reception",
            assignee_id=ctx_a2.user_id,
            priority="High",
        ),
        idempotency_key="task-create-1",
    )
    db.commit()
    assert task.status == "Pending"

    # Idempotent retry returns same task
    replay = create_task(
        db,
        ctx=ctx_a1,
        payload=StaffTaskCreate(
            title="Confirm outpatient referral intake",
            team="Reception",
            assignee_id=ctx_a2.user_id,
            priority="High",
        ),
        idempotency_key="task-create-1",
    )
    assert replay.id == task.id

    # Cross-organization read & update denied
    with pytest.raises(NotFoundError):
        get_task(db, ctx=ctx_b1, task_id=task.id)
    with pytest.raises(NotFoundError):
        update_task_status(
            db,
            ctx=ctx_b1,
            task_id=task.id,
            payload=StaffTaskStatusUpdate(status="Completed"),
        )

    # Explicit transitions: Pending -> In Progress -> Completed
    in_prog = update_task_status(
        db,
        ctx=ctx_a2,
        task_id=task.id,
        payload=StaffTaskStatusUpdate(status="In Progress", expected_status="Pending"),
    )
    assert in_prog.status == "In Progress"

    # Expected status mismatch fails
    with pytest.raises(ConflictError, match="mismatch"):
        update_task_status(
            db,
            ctx=ctx_a2,
            task_id=task.id,
            payload=StaffTaskStatusUpdate(status="Completed", expected_status="Pending"),
        )

    completed = update_task_status(
        db,
        ctx=ctx_a2,
        task_id=task.id,
        payload=StaffTaskStatusUpdate(status="Completed", expected_status="In Progress"),
    )
    db.commit()
    assert completed.status == "Completed"

    # Terminal Completed -> Pending rejected
    with pytest.raises(ConflictError, match="Invalid task status transition"):
        update_task_status(
            db,
            ctx=ctx_a2,
            task_id=task.id,
            payload=StaffTaskStatusUpdate(status="Pending"),
        )


def test_idempotency_key_length_is_validated_before_persistence(phase2_db):
    with pytest.raises(ValidationError, match="128 characters or fewer"):
        create_task(
            phase2_db["db"],
            ctx=phase2_db["ctx_a1"],
            payload=StaffTaskCreate(title="Bounded key", team="Reception"),
            idempotency_key="x" * 129,
        )


def test_approval_hash_mismatch_self_approval_and_duplicate_decision(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    ctx_b1 = phase2_db["ctx_b1"]

    linked_id = uuid4()
    proposal = create_approval_proposal(
        db,
        ctx=ctx_a1,
        payload=ApprovalProposalCreate(
            category="Appointment",
            department="Cardiology",
            proposed_by_agent="Appointment Agent",
            title="Confirm Cardiology Booking",
            summary="Confirm Thu 10:30 slot",
            rationale="Deterministic availability matched",
            action_type="confirm_appointment",
            draft_payload={"slot": "2026-12-15T10:30:00Z", "clinician": "Dr. Priya Nair"},
            linked_record_type="appointment",
            linked_record_id=linked_id,
        ),
        proposed_by_user_id=ctx_a1.user_id,
    )
    db.commit()

    # Self-approval by proposing staff user rejected
    with pytest.raises(ForbiddenPolicyError, match="Self-approval"):
        decide_approval(
            db,
            ctx=ctx_a1,
            approval_id=proposal.id,
            payload=ApprovalDecisionRequest(
                decision="Approved",
                expected_action_hash=proposal.action_hash,
            ),
        )

    # Agent actor self-approval rejected
    agent_ctx = replace(ctx_a2, actor_type="ai_agent")
    with pytest.raises(ForbiddenPolicyError, match="Autonomous agents"):
        decide_approval(
            db,
            ctx=agent_ctx,
            approval_id=proposal.id,
            payload=ApprovalDecisionRequest(
                decision="Approved",
                expected_action_hash=proposal.action_hash,
            ),
        )

    # Cross-org decision attempt rejected
    with pytest.raises(NotFoundError):
        decide_approval(
            db,
            ctx=ctx_b1,
            approval_id=proposal.id,
            payload=ApprovalDecisionRequest(
                decision="Approved",
                expected_action_hash=proposal.action_hash,
            ),
        )

    # Hash mismatch rejected
    with pytest.raises(ConflictError, match="hash mismatch"):
        decide_approval(
            db,
            ctx=ctx_a2,
            approval_id=proposal.id,
            payload=ApprovalDecisionRequest(
                decision="Approved",
                expected_action_hash="0" * 64,
            ),
        )

    # Different authorized staff user approves with exact hash
    approved, decision_row = decide_approval(
        db,
        ctx=ctx_a2,
        approval_id=proposal.id,
        payload=ApprovalDecisionRequest(
            decision="Approved",
            expected_action_hash=proposal.action_hash,
            notes="Verified slot and patient.",
        ),
        idempotency_key="decide-1",
    )
    db.commit()
    assert approved.status == "Approved"
    assert decision_row.reviewer_id == ctx_a2.user_id

    # Duplicate decision with new key fails
    with pytest.raises(ConflictError, match="current status is 'Approved'"):
        decide_approval(
            db,
            ctx=ctx_a2,
            approval_id=proposal.id,
            payload=ApprovalDecisionRequest(
                decision="Rejected",
                expected_action_hash=proposal.action_hash,
            ),
            idempotency_key="decide-2",
        )

    # Revalidation rejects tampered execution payload
    with pytest.raises(ConflictError, match="exact approved payload"):
        revalidate_approved_action(
            db,
            organization_id=ctx_a1.organization_id,
            approval_id=proposal.id,
            expected_action_type="confirm_appointment",
            expected_linked_record_id=linked_id,
            expected_draft_payload={"slot": "2026-12-16T15:00:00Z", "clinician": "Dr. Priya Nair"},
        )


def test_cross_org_isolation_and_idempotency_payload_mismatch(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_b1 = phase2_db["ctx_b1"]
    clinician_id = phase2_db["clinician_a_id"]
    patient_id = phase2_db["patient_a_id"]

    # Enquiry & Document created in Org A cannot be read by Org B
    enq = create_enquiry(
        db,
        ctx=ctx_a1,
        payload=EnquiryCreate(
            patient_name="Marcus Chen",
            subject="Appointment slot",
            message="Please confirm my cardiology appointment schedule.",
        ),
    )
    doc = upload_and_process_document(
        db,
        ctx=ctx_a1,
        file_name="org_a_referral.pdf",
        mime_type="application/pdf",
        content=_make_pdf_bytes("Patient: Marcus Chen. Referral for Cardiology appointment."),
        document_type="GP Referral",
        department="Cardiology",
        storage_client=FakeStorageBackend(),
    )
    target_day = (datetime.now(timezone.utc) + timedelta(days=4)).date()
    start_utc = datetime(target_day.year, target_day.month, target_day.day, 14, 0, tzinfo=timezone.utc)
    hold = create_provisional_hold(
        db,
        ctx=ctx_a1,
        payload=ProvisionalHoldCreate(
            patient_id=patient_id,
            clinician_id=clinician_id,
            department="Cardiology",
            start_at=start_utc,
            end_at=start_utc + timedelta(minutes=30),
            visit_type="Echo",
        ),
        idempotency_key="idem-key-shared",
    )
    db.commit()

    with pytest.raises(NotFoundError):
        get_enquiry(db, ctx=ctx_b1, enquiry_id=enq.id)
    with pytest.raises(NotFoundError):
        get_document(db, ctx=ctx_b1, document_id=doc.id)
    with pytest.raises(NotFoundError):
        confirm_appointment(
            db,
            ctx=ctx_b1,
            appointment_id=hold.id,
            payload=AppointmentConfirmRequest(),
        )

    # Reusing the same Idempotency-Key with a DIFFERENT payload raises ConflictError
    with pytest.raises(ConflictError, match="different request payload"):
        create_provisional_hold(
            db,
            ctx=ctx_a1,
            payload=ProvisionalHoldCreate(
                patient_id=patient_id,
                clinician_id=clinician_id,
                department="Cardiology",
                start_at=start_utc + timedelta(minutes=30),
                end_at=start_utc + timedelta(minutes=60),
                visit_type="Echo",
            ),
            idempotency_key="idem-key-shared",
        )


def test_foreign_keys_cannot_reference_records_outside_current_organization(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_b1 = phase2_db["ctx_b1"]
    unknown_id = uuid4()

    with pytest.raises(NotFoundError, match="Patient record"):
        create_enquiry(
            db,
            ctx=ctx_a1,
            payload=EnquiryCreate(
                patient_id=unknown_id,
                patient_name="Synthetic Patient",
                subject="Appointment slot",
                message="Please confirm my appointment schedule.",
            ),
        )

    with pytest.raises(NotFoundError, match="Related workflow"):
        create_approval_proposal(
            db,
            ctx=ctx_a1,
            payload=ApprovalProposalCreate(
                workflow_run_id=unknown_id,
                category="Appointment",
                department="Cardiology",
                proposed_by_agent="Appointment Agent",
                title="Cross-tenant proposal",
                summary="Should be rejected",
                rationale="Tenant isolation regression test",
                action_type="confirm_appointment",
                draft_payload={},
            ),
        )

    with pytest.raises(NotFoundError, match="Patient record"):
        upload_and_process_document(
            db,
            ctx=ctx_a1,
            file_name="cross-tenant.pdf",
            mime_type="application/pdf",
            content=_make_pdf_bytes("Patient: Synthetic Patient. Cardiology referral details."),
            document_type="GP Referral",
            department="Cardiology",
            patient_id=unknown_id,
            storage_client=FakeStorageBackend(),
        )

    # A patient known to Org A must not be attachable by Org B either.
    with pytest.raises(NotFoundError, match="Patient record"):
        create_enquiry(
            db,
            ctx=ctx_b1,
            payload=EnquiryCreate(
                patient_id=phase2_db["patient_a_id"],
                patient_name="Eleanor Vance",
                subject="Appointment slot",
                message="Please confirm my appointment schedule.",
            ),
        )

