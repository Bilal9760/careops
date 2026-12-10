from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.agents.nodes.appointment import appointment_node
from app.core.errors import ConflictError
from app.models.operations import Appointment
from app.modules.appointments.service import confirm_appointment
from app.schemas.appointments import AppointmentConfirmRequest


def _appt_state(
    ctx,
    *,
    run_id: str | None = None,
    department: str = "Cardiology",
    preferred_date: str | None = None,
    patient_name: str | None = None,
) -> dict:
    return {
        "workflow_run_id": run_id or str(uuid4()),
        "organization_id": str(ctx.organization_id),
        "organization_name": ctx.organization_name,
        "initiated_by": str(ctx.user_id),
        "initiated_by_name": ctx.full_name,
        "initiated_by_role": ctx.role,
        "initiated_by_department": ctx.department,
        "initiated_by_permissions": sorted(ctx.permissions),
        "initiated_by_email": ctx.email,
        "instruction": "Find an available appointment slot",
        "department": department,
        "preferred_date": preferred_date,
        "patient_name": patient_name,
        "enquiry_result": {"is_clinical_escalation": False},
    }


def test_appointment_agent_slot_hold_duplicate_and_expiry(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    ctx_a2 = phase2_db["ctx_a2"]
    run_id = str(uuid4())
    target_day = (datetime.now(timezone.utc) + timedelta(days=2)).date()

    # 1. Finds available slot & creates provisional hold (never confirmed)
    state = _appt_state(
        ctx_a1,
        run_id=run_id,
        preferred_date=target_day.isoformat(),
        patient_name="Eleanor Vance",
    )
    out1 = appointment_node(state, config={"configurable": {"db": db}})
    res1 = out1["appointment_result"]
    assert res1["no_availability"] is False
    assert res1["status"] == "Provisional AI Match"
    hold_id = res1["provisional_appointment_id"]

    # 2. Duplicate execution for same workflow_run_id does NOT create a second hold
    out2 = appointment_node(state, config={"configurable": {"db": db}})
    assert out2["appointment_result"]["provisional_appointment_id"] == hold_id
    holds = list(
        db.scalars(
            select(Appointment).where(Appointment.organization_id == ctx_a1.organization_id)
        ).all()
    )
    assert len(holds) == 1

    # 3. Expired provisional hold cannot be confirmed
    hold_row = db.scalar(select(Appointment).where(Appointment.id == holds[0].id))
    hold_row.provisional_expires_at = datetime.now(timezone.utc) - timedelta(minutes=2)
    db.flush()
    with pytest.raises(ConflictError, match="expired"):
        confirm_appointment(
            db,
            ctx=ctx_a2,
            appointment_id=hold_row.id,
            payload=AppointmentConfirmRequest(approval_id=uuid4()),
        )


def test_appointment_agent_no_available_slot_and_conflicting_booking(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    clinician_id = phase2_db["clinician_a_id"]
    patient_id = phase2_db["patient_a_id"]

    # Department with zero clinicians -> no_availability=True
    out_none = appointment_node(
        _appt_state(ctx_a1, department="Neurology"),
        config={"configurable": {"db": db}},
    )
    assert out_none["appointment_result"]["no_availability"] is True
    assert out_none["appointment_result"]["provisional_appointment_id"] is None

    # Fill every slot on target_day -> no_availability=True on that day
    target_day = (datetime.now(timezone.utc) + timedelta(days=5)).date()
    for hour in range(9, 17):
        for minute in (0, 30):
            s = datetime(target_day.year, target_day.month, target_day.day, hour, minute, tzinfo=timezone.utc)
            db.add(
                Appointment(
                    organization_id=ctx_a1.organization_id,
                    patient_id=patient_id,
                    clinician_id=clinician_id,
                    department="Cardiology",
                    start_at=s,
                    end_at=s + timedelta(minutes=30),
                    visit_type="Booked",
                    status="Confirmed",
                )
            )
    db.flush()

    out_full = appointment_node(
        _appt_state(ctx_a1, preferred_date=target_day.isoformat()),
        config={"configurable": {"db": db}},
    )
    assert out_full["appointment_result"]["no_availability"] is True
    assert out_full["appointment_result"]["provisional_appointment_id"] is None


def test_appointment_agent_does_not_book_arbitrary_first_patient(phase2_db):
    db = phase2_db["db"]
    ctx_a1 = phase2_db["ctx_a1"]
    target_day = (datetime.now(timezone.utc) + timedelta(days=2)).date()

    result = appointment_node(
        _appt_state(
            ctx_a1,
            preferred_date=target_day.isoformat(),
            patient_name="Unknown Synthetic Patient",
        ),
        config={"configurable": {"db": db}},
    )

    assert result["appointment_result"]["no_availability"] is True
    assert result["appointment_result"]["provisional_appointment_id"] is None
    assert "No unique synthetic patient record" in result["appointment_result"]["conflict_reason"]
