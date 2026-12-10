from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.core.errors import ConflictError, ForbiddenPolicyError, NotFoundError
from app.models.operations import Appointment, ClinicianSchedule
from app.modules.appointments.service import (
    cancel_appointment,
    confirm_appointment,
    create_direct_staff_appointment,
    create_provisional_hold,
    find_available_slots,
)
from app.modules.approvals.service import create_approval_proposal, decide_approval
from app.schemas.appointments import (
    AppointmentCancelRequest,
    AppointmentConfirmRequest,
    DirectAppointmentCreate,
    ProvisionalHoldCreate,
)
from app.schemas.approvals import ApprovalDecisionRequest, ApprovalProposalCreate


def test_availability_and_local_timezone_display(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    target_date = (datetime.now(timezone.utc) + timedelta(days=2)).date()

    slots = find_available_slots(
        db,
        ctx=ctx_a1,
        department="Cardiology",
        target_date=target_date,
        timezone_name="America/New_York",
    )
    assert len(slots) == 16  # 09:00-17:00 in 30-min intervals
    assert slots[0].local_timezone == "America/New_York"
    assert slots[0].local_time_range == "09:00 - 09:30"
    assert slots[0].start_at_utc.tzinfo == timezone.utc


def test_availability_skips_malformed_non_positive_slot_interval(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    target_date = (datetime.now(timezone.utc) + timedelta(days=2)).date()
    schedule = db.scalar(
        select(ClinicianSchedule).where(
            ClinicianSchedule.organization_id == ctx_a1.organization_id,
            ClinicianSchedule.clinician_id == phase2_db["clinician_a_id"],
            ClinicianSchedule.day_of_week == target_date.weekday(),
        )
    )
    assert schedule is not None
    schedule.slot_minutes = 0
    db.commit()

    assert find_available_slots(
        db,
        ctx=ctx_a1,
        department="Cardiology",
        target_date=target_date,
    ) == []


def test_provisional_hold_conflict_expiry_and_cancellation(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    clinician_id = phase2_db["clinician_a_id"]
    patient_1 = phase2_db["patient_a_id"]
    patient_2 = phase2_db["patient_a2_id"]

    target_day = (datetime.now(timezone.utc) + timedelta(days=2)).date()
    start_utc = datetime(target_day.year, target_day.month, target_day.day, 10, 0, tzinfo=timezone.utc)
    end_utc = start_utc + timedelta(minutes=30)

    # Create provisional hold for patient 1
    hold = create_provisional_hold(
        db,
        ctx=ctx_a1,
        payload=ProvisionalHoldCreate(
            patient_id=patient_1,
            clinician_id=clinician_id,
            department="Cardiology",
            start_at=start_utc,
            end_at=end_utc,
            visit_type="Echo Follow-Up",
            matched_by_agent=True,
        ),
        idempotency_key="hold-1",
    )
    db.commit()
    assert hold.status == "Provisional AI Match"
    assert hold.provisional_expires_at is not None

    # Idempotent replay returns same hold
    replay = create_provisional_hold(
        db,
        ctx=ctx_a1,
        payload=ProvisionalHoldCreate(
            patient_id=patient_1,
            clinician_id=clinician_id,
            department="Cardiology",
            start_at=start_utc,
            end_at=end_utc,
            visit_type="Echo Follow-Up",
            matched_by_agent=True,
        ),
        idempotency_key="hold-1",
    )
    assert replay.id == hold.id

    # Conflicting hold by patient 2 fails
    with pytest.raises(ConflictError):
        create_provisional_hold(
            db,
            ctx=ctx_a1,
            payload=ProvisionalHoldCreate(
                patient_id=patient_2,
                clinician_id=clinician_id,
                department="Cardiology",
                start_at=start_utc,
                end_at=end_utc,
                visit_type="Consult",
            ),
            idempotency_key="hold-conflict",
        )

    # Simulate expiry of hold 1 -> availability frees up & confirming expired hold fails
    row = db.scalar(select(Appointment).where(Appointment.id == hold.id))
    row.provisional_expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()

    slots_after_expiry = find_available_slots(
        db,
        ctx=ctx_a1,
        department="Cardiology",
        target_date=target_day,
    )
    assert any(s.start_at_utc == start_utc for s in slots_after_expiry)

    with pytest.raises(ConflictError, match="expired"):
        confirm_appointment(
            db,
            ctx=ctx_a2,
            appointment_id=hold.id,
            payload=AppointmentConfirmRequest(approval_id=uuid4()),
            idempotency_key="confirm-expired",
        )
    db.commit()
    assert db.scalar(select(Appointment).where(Appointment.id == hold.id)).status == "Expired"

    # Patient 2 can now hold and approve-confirm the freed slot
    hold2 = create_provisional_hold(
        db,
        ctx=ctx_a1,
        payload=ProvisionalHoldCreate(
            patient_id=patient_2,
            clinician_id=clinician_id,
            department="Cardiology",
            start_at=start_utc,
            end_at=end_utc,
            visit_type="Echo Follow-Up",
            matched_by_agent=True,
        ),
        idempotency_key="hold-2",
    )
    approval = create_approval_proposal(
        db,
        ctx=ctx_a1,
        payload=ApprovalProposalCreate(
            category="Appointment",
            department="Cardiology",
            proposed_by_agent="Appointment Agent",
            title="Confirm Cardiology Slot",
            summary="Confirm echo slot for Marcus Chen",
            rationale="Slot matched",
            action_type="confirm_appointment",
            draft_payload={"appointment_id": str(hold2.id)},
            linked_record_type="appointment",
            linked_record_id=hold2.id,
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
    confirmed = confirm_appointment(
        db,
        ctx=ctx_a2,
        appointment_id=hold2.id,
        payload=AppointmentConfirmRequest(approval_id=approval.id),
        idempotency_key="confirm-2",
    )
    db.commit()
    assert confirmed.status == "Confirmed"

    # Cancelling frees the slot again
    cancelled = cancel_appointment(
        db,
        ctx=ctx_a2,
        appointment_id=hold2.id,
        payload=AppointmentCancelRequest(reason="Patient requested reschedule"),
    )
    db.commit()
    assert cancelled.status == "Cancelled"
    slots_after_cancel = find_available_slots(
        db,
        ctx=ctx_a1,
        department="Cardiology",
        target_date=target_day,
    )
    assert any(s.start_at_utc == start_utc for s in slots_after_cancel)


def test_direct_appointment_cannot_bypass_approval_policy_and_final_recheck(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    clinician_id = phase2_db["clinician_a_id"]
    patient_1 = phase2_db["patient_a_id"]
    patient_2 = phase2_db["patient_a2_id"]

    with pytest.raises(NotFoundError, match="Patient record"):
        # Patient ownership is checked before any direct appointment can be persisted.
        create_direct_staff_appointment(
            db,
            ctx=ctx_a1,
            payload=DirectAppointmentCreate(
                patient_id=uuid4(),
                clinician_id=clinician_id,
                department="Cardiology",
                start_at=datetime.now(timezone.utc) + timedelta(days=3),
                end_at=datetime.now(timezone.utc) + timedelta(days=3, minutes=30),
                visit_type="Consult",
                approval_id=uuid4(),
            ),
        )

    target_day = (datetime.now(timezone.utc) + timedelta(days=3)).date()
    start_utc = datetime(target_day.year, target_day.month, target_day.day, 11, 0, tzinfo=timezone.utc)
    end_utc = start_utc + timedelta(minutes=30)

    # Direct creation without approval_id rejected under require_approval_bookings=True
    with pytest.raises(ForbiddenPolicyError):
        create_direct_staff_appointment(
            db,
            ctx=ctx_a1,
            payload=DirectAppointmentCreate(
                patient_id=patient_1,
                clinician_id=clinician_id,
                department="Cardiology",
                start_at=start_utc,
                end_at=end_utc,
                visit_type="Consult",
            ),
        )

    # Final availability recheck blocks confirming if another Confirmed booking overlaps
    hold = create_provisional_hold(
        db,
        ctx=ctx_a1,
        payload=ProvisionalHoldCreate(
            patient_id=patient_1,
            clinician_id=clinician_id,
            department="Cardiology",
            start_at=start_utc,
            end_at=end_utc,
            visit_type="Consult",
            matched_by_agent=True,
        ),
        idempotency_key="hold-recheck",
    )
    approval = create_approval_proposal(
        db,
        ctx=ctx_a1,
        payload=ApprovalProposalCreate(
            category="Appointment",
            department="Cardiology",
            proposed_by_agent="Appointment Agent",
            title="Confirm Slot",
            summary="Confirm",
            rationale="Matched",
            action_type="confirm_appointment",
            draft_payload={"appointment_id": str(hold.id)},
            linked_record_type="appointment",
            linked_record_id=hold.id,
        ),
    )
    decide_approval(
        db,
        ctx=ctx_a2,
        approval_id=approval.id,
        payload=ApprovalDecisionRequest(decision="Approved", expected_action_hash=approval.action_hash),
    )
    # Inject conflicting confirmed appointment directly into DB before final confirm runs
    db.add(
        Appointment(
            organization_id=ctx_a1.organization_id,
            patient_id=patient_2,
            clinician_id=clinician_id,
            department="Cardiology",
            start_at=start_utc,
            end_at=end_utc,
            visit_type="Emergency Override",
            status="Confirmed",
        )
    )
    db.flush()

    with pytest.raises(ConflictError, match="no longer available"):
        confirm_appointment(
            db,
            ctx=ctx_a2,
            appointment_id=hold.id,
            payload=AppointmentConfirmRequest(approval_id=approval.id),
        )


def test_direct_appointment_requires_approval_for_exact_requested_action(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    clinician_id = phase2_db["clinician_a_id"]
    patient_id = phase2_db["patient_a_id"]
    target_day = (datetime.now(timezone.utc) + timedelta(days=4)).date()
    start_utc = datetime(target_day.year, target_day.month, target_day.day, 10, 0, tzinfo=timezone.utc)
    end_utc = start_utc + timedelta(minutes=30)

    approval = create_approval_proposal(
        db,
        ctx=ctx_a1,
        payload=ApprovalProposalCreate(
            category="Appointment",
            department="Cardiology",
            proposed_by_agent="Appointment Agent",
            title="Confirm exact direct appointment",
            summary="Confirm a specific patient and slot",
            rationale="Deterministic availability matched",
            action_type="confirm_appointment",
            draft_payload={
                "patient_id": str(patient_id),
                "clinician_id": str(clinician_id),
                "department": "Cardiology",
                "start_at": start_utc.isoformat(),
                "end_at": end_utc.isoformat(),
                "visit_type": "Consult",
            },
        ),
    )
    decide_approval(
        db,
        ctx=ctx_a2,
        approval_id=approval.id,
        payload=ApprovalDecisionRequest(
            decision="Approved", expected_action_hash=approval.action_hash
        ),
    )

    with pytest.raises(ConflictError, match="payload"):
        create_direct_staff_appointment(
            db,
            ctx=ctx_a2,
            payload=DirectAppointmentCreate(
                patient_id=phase2_db["patient_a2_id"],
                clinician_id=clinician_id,
                department="Cardiology",
                start_at=start_utc,
                end_at=end_utc,
                visit_type="Different Visit",
                approval_id=approval.id,
            ),
        )

    confirmed = create_direct_staff_appointment(
        db,
        ctx=ctx_a2,
        payload=DirectAppointmentCreate(
            patient_id=patient_id,
            clinician_id=clinician_id,
            department="Cardiology",
            start_at=start_utc,
            end_at=end_utc,
            visit_type="Consult",
            approval_id=approval.id,
        ),
    )
    assert confirmed.status == "Confirmed"
