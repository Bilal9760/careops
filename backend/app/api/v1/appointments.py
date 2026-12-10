from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.permissions import require_permission
from app.core.security import RequestContext
from app.modules.appointments.service import (
    cancel_appointment,
    confirm_appointment,
    create_direct_staff_appointment,
    create_provisional_hold,
    find_available_slots,
    list_appointments,
)
from app.schemas.appointments import (
    AppointmentCancelRequest,
    AppointmentConfirmRequest,
    AppointmentOut,
    AvailabilitySlotOut,
    DirectAppointmentCreate,
    ProvisionalHoldCreate,
)

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.get("", response_model=list[AppointmentOut])
def get_appointments_endpoint(
    department: str | None = Query(default=None),
    timezone_name: str | None = Query(default=None, alias="timezone"),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    ctx: RequestContext = Depends(require_permission("appointments:read")),
    db: Session = Depends(get_db),
) -> list[AppointmentOut]:
    rows = list_appointments(
        db, ctx=ctx, department=department, timezone_name=timezone_name
    )
    return rows[offset : offset + limit]


@router.get("/availability", response_model=list[AvailabilitySlotOut])
def get_availability_endpoint(
    department: str = Query(min_length=2),
    target_date: date = Query(),
    clinician_id: UUID | None = Query(default=None),
    timezone_name: str | None = Query(default=None, alias="timezone"),
    ctx: RequestContext = Depends(require_permission("appointments:read")),
    db: Session = Depends(get_db),
) -> list[AvailabilitySlotOut]:
    return find_available_slots(
        db,
        ctx=ctx,
        department=department,
        target_date=target_date,
        clinician_id=clinician_id,
        timezone_name=timezone_name,
    )


@router.post("/provisional", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def create_provisional_hold_endpoint(
    payload: ProvisionalHoldCreate,
    timezone_name: str | None = Query(default=None, alias="timezone"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("appointments:create")),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    appt = create_provisional_hold(
        db,
        ctx=ctx,
        payload=payload,
        idempotency_key=idempotency_key,
        timezone_name=timezone_name,
    )
    db.commit()
    return appt


@router.post("", response_model=AppointmentOut, status_code=status.HTTP_201_CREATED)
def create_appointment_endpoint(
    payload: DirectAppointmentCreate,
    timezone_name: str | None = Query(default=None, alias="timezone"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("appointments:confirm")),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    appt = create_direct_staff_appointment(
        db,
        ctx=ctx,
        payload=payload,
        idempotency_key=idempotency_key,
        timezone_name=timezone_name,
    )
    db.commit()
    return appt


@router.patch("/{appointment_id}/confirm", response_model=AppointmentOut)
def confirm_appointment_endpoint(
    appointment_id: UUID,
    payload: AppointmentConfirmRequest,
    timezone_name: str | None = Query(default=None, alias="timezone"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("appointments:confirm")),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    appt = confirm_appointment(
        db,
        ctx=ctx,
        appointment_id=appointment_id,
        payload=payload,
        idempotency_key=idempotency_key,
        timezone_name=timezone_name,
    )
    db.commit()
    return appt


@router.patch("/{appointment_id}/cancel", response_model=AppointmentOut)
def cancel_appointment_endpoint(
    appointment_id: UUID,
    payload: AppointmentCancelRequest,
    timezone_name: str | None = Query(default=None, alias="timezone"),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: RequestContext = Depends(require_permission("appointments:create")),
    db: Session = Depends(get_db),
) -> AppointmentOut:
    appt = cancel_appointment(
        db,
        ctx=ctx,
        appointment_id=appointment_id,
        payload=payload,
        idempotency_key=idempotency_key,
        timezone_name=timezone_name,
    )
    db.commit()
    return appt
