from datetime import date, datetime, timedelta, timezone
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError, ForbiddenPolicyError, NotFoundError, ValidationError
from app.core.idempotency import check_idempotency, store_idempotency
from app.core.security import RequestContext
from app.models.identity import Organization
from app.models.operations import Appointment, Clinician, ClinicianSchedule, Patient
from app.modules.approvals.service import revalidate_approved_action
from app.modules.audit.service import record_audit_event
from app.schemas.appointments import (
    AppointmentCancelRequest,
    AppointmentConfirmRequest,
    AppointmentOut,
    AvailabilitySlotOut,
    DirectAppointmentCreate,
    ProvisionalHoldCreate,
)


def _to_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _resolve_timezone(tz_name: str | None) -> tuple[str, ZoneInfo]:
    effective = (tz_name or get_settings().ORGANIZATION_TIMEZONE or "UTC").strip()
    try:
        return effective, ZoneInfo(effective)
    except ZoneInfoNotFoundError as exc:
        raise ValidationError(f"Unsupported timezone '{effective}'.") from exc


def to_appointment_out(appt: Appointment, timezone_name: str | None = None) -> AppointmentOut:
    effective_tz, tz = _resolve_timezone(timezone_name)
    start_local = _to_utc(appt.start_at).astimezone(tz)
    end_local = _to_utc(appt.end_at).astimezone(tz)
    return AppointmentOut(
        id=appt.id,
        organization_id=appt.organization_id,
        patient_id=appt.patient_id,
        clinician_id=appt.clinician_id,
        department=appt.department,
        start_at=_to_utc(appt.start_at),
        end_at=_to_utc(appt.end_at),
        local_timezone=effective_tz,
        local_time_range=f"{start_local.strftime('%H:%M')} - {end_local.strftime('%H:%M')}",
        visit_type=appt.visit_type,
        status=appt.status,
        provisional_expires_at=_to_utc(appt.provisional_expires_at) if appt.provisional_expires_at else None,
        matched_by_agent=appt.matched_by_agent,
        approval_id=appt.approval_id,
        notes=appt.notes,
    )


def _expire_stale_holds(db: Session, *, organization_id: UUID, clinician_id: UUID, now_utc: datetime) -> None:
    stale_holds = list(
        db.scalars(
            select(Appointment).where(
                Appointment.organization_id == organization_id,
                Appointment.clinician_id == clinician_id,
                Appointment.status == "Provisional AI Match",
                Appointment.provisional_expires_at.is_not(None),
                Appointment.provisional_expires_at <= now_utc,
            )
        ).all()
    )
    for hold in stale_holds:
        hold.status = "Expired"
    if stale_holds:
        db.flush()


def _has_active_overlap(
    db: Session,
    *,
    organization_id: UUID,
    clinician_id: UUID,
    start_utc: datetime,
    end_utc: datetime,
    now_utc: datetime,
    exclude_appointment_id: UUID | None = None,
) -> bool:
    stmt = select(Appointment.id).where(
        Appointment.organization_id == organization_id,
        Appointment.clinician_id == clinician_id,
        Appointment.start_at < end_utc,
        Appointment.end_at > start_utc,
        or_(
            Appointment.status.in_(["Confirmed", "Checked In"]),
            and_(
                Appointment.status == "Provisional AI Match",
                or_(
                    Appointment.provisional_expires_at.is_(None),
                    Appointment.provisional_expires_at > now_utc,
                ),
            ),
        ),
    )
    if exclude_appointment_id is not None:
        stmt = stmt.where(Appointment.id != exclude_appointment_id)
    return db.scalar(stmt.limit(1)) is not None


def _matches_active_schedule(
    db: Session,
    *,
    organization_id: UUID,
    clinician_id: UUID,
    start_utc: datetime,
    end_utc: datetime,
    tz: ZoneInfo,
) -> bool:
    start_local = start_utc.astimezone(tz)
    end_local = end_utc.astimezone(tz)
    if start_local.date() != end_local.date():
        return False

    schedules = list(
        db.scalars(
            select(ClinicianSchedule).where(
                ClinicianSchedule.organization_id == organization_id,
                ClinicianSchedule.clinician_id == clinician_id,
                ClinicianSchedule.day_of_week == start_local.weekday(),
                ClinicianSchedule.is_active.is_(True),
            )
        ).all()
    )
    for sched in schedules:
        if start_local.time() >= sched.start_time and end_local.time() <= sched.end_time:
            return True
    return False


def find_available_slots(
    db: Session,
    *,
    ctx: RequestContext,
    department: str,
    target_date: date,
    clinician_id: UUID | None = None,
    timezone_name: str | None = None,
) -> list[AvailabilitySlotOut]:
    """Generate open appointment slots deterministically from clinician schedules and active bookings."""
    effective_tz, tz = _resolve_timezone(timezone_name)
    now_utc = datetime.now(timezone.utc)

    clinician_stmt = select(Clinician).where(
        Clinician.organization_id == ctx.organization_id,
        Clinician.department == department,
        Clinician.is_active.is_(True),
    )
    if clinician_id is not None:
        clinician_stmt = clinician_stmt.where(Clinician.id == clinician_id)

    clinicians = list(db.scalars(clinician_stmt).all())
    if not clinicians:
        return []

    day_start_local = datetime.combine(target_date, datetime.min.time(), tzinfo=tz)
    day_end_local = day_start_local + timedelta(days=1)
    day_start_utc = day_start_local.astimezone(timezone.utc)
    day_end_utc = day_end_local.astimezone(timezone.utc)

    available: list[AvailabilitySlotOut] = []
    for clinician in clinicians:
        schedules = list(
            db.scalars(
                select(ClinicianSchedule).where(
                    ClinicianSchedule.organization_id == ctx.organization_id,
                    ClinicianSchedule.clinician_id == clinician.id,
                    ClinicianSchedule.day_of_week == target_date.weekday(),
                    ClinicianSchedule.is_active.is_(True),
                )
            ).all()
        )
        if not schedules:
            continue

        # Only active Confirmed / Checked In or non-expired Provisional AI Match block slots.
        blocking = list(
            db.scalars(
                select(Appointment).where(
                    Appointment.organization_id == ctx.organization_id,
                    Appointment.clinician_id == clinician.id,
                    Appointment.start_at < day_end_utc,
                    Appointment.end_at > day_start_utc,
                    or_(
                        Appointment.status.in_(["Confirmed", "Checked In"]),
                        and_(
                            Appointment.status == "Provisional AI Match",
                            or_(
                                Appointment.provisional_expires_at.is_(None),
                                Appointment.provisional_expires_at > now_utc,
                            ),
                        ),
                    ),
                )
            ).all()
        )

        for sched in schedules:
            # Protect availability lookup from malformed legacy/admin data. A
            # zero or negative interval would otherwise make the cursor never
            # advance and could hang a request indefinitely.
            if sched.slot_minutes <= 0:
                continue
            cursor_local = datetime.combine(target_date, sched.start_time, tzinfo=tz)
            window_end_local = datetime.combine(target_date, sched.end_time, tzinfo=tz)
            step = timedelta(minutes=sched.slot_minutes)
            while cursor_local + step <= window_end_local:
                slot_end_local = cursor_local + step
                slot_start_utc = cursor_local.astimezone(timezone.utc)
                slot_end_utc = slot_end_local.astimezone(timezone.utc)

                if slot_end_utc > now_utc:
                    overlaps = any(
                        _to_utc(b.start_at) < slot_end_utc and _to_utc(b.end_at) > slot_start_utc
                        for b in blocking
                    )
                    if not overlaps:
                        available.append(
                            AvailabilitySlotOut(
                                clinician_id=clinician.id,
                                clinician_name=clinician.full_name,
                                department=clinician.department,
                                start_at_utc=slot_start_utc,
                                end_at_utc=slot_end_utc,
                                local_timezone=effective_tz,
                                local_date=cursor_local.strftime("%Y-%m-%d"),
                                local_time_range=f"{cursor_local.strftime('%H:%M')} - {slot_end_local.strftime('%H:%M')}",
                            )
                        )
                cursor_local = slot_end_local

    available.sort(key=lambda s: (s.start_at_utc, s.clinician_name))
    return available


def list_appointments(
    db: Session,
    *,
    ctx: RequestContext,
    department: str | None = None,
    timezone_name: str | None = None,
) -> list[AppointmentOut]:
    stmt = (
        select(Appointment)
        .where(Appointment.organization_id == ctx.organization_id)
        .order_by(Appointment.start_at.asc())
    )
    if department:
        stmt = stmt.where(Appointment.department == department)
    rows = list(db.scalars(stmt).all())
    return [to_appointment_out(row, timezone_name=timezone_name) for row in rows]


def create_provisional_hold(
    db: Session,
    *,
    ctx: RequestContext,
    payload: ProvisionalHoldCreate,
    idempotency_key: str | None = None,
    timezone_name: str | None = None,
) -> AppointmentOut:
    """Create a 15-minute expiring provisional appointment hold inside a locked transaction."""
    if "appointments:create" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: appointments:create")

    start_utc = _to_utc(payload.start_at)
    end_utc = _to_utc(payload.end_at)
    if start_utc >= end_utc:
        raise ValidationError("Appointment start_at must be strictly before end_at.")

    endpoint = "POST /api/v1/appointments/provisional"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        existing = db.scalar(
            select(Appointment).where(
                Appointment.organization_id == ctx.organization_id,
                Appointment.idempotency_key == idempotency_key,
            )
        )
        if existing is None:
            raise ConflictError("Cached idempotency record missing target appointment.")
        return to_appointment_out(existing, timezone_name=timezone_name)

    patient = db.scalar(
        select(Patient).where(
            Patient.organization_id == ctx.organization_id,
            Patient.id == payload.patient_id,
        )
    )
    if patient is None:
        raise NotFoundError("Patient record not found in organization.")

    clinician = db.scalar(
        select(Clinician)
        .where(
            Clinician.organization_id == ctx.organization_id,
            Clinician.id == payload.clinician_id,
            Clinician.is_active.is_(True),
        )
        .with_for_update()
    )
    if clinician is None:
        raise NotFoundError("Active clinician not found in organization.")
    if payload.department != clinician.department:
        raise ValidationError("Appointment department must match the clinician's department.")

    _, tz = _resolve_timezone(timezone_name)
    if not _matches_active_schedule(
        db,
        organization_id=ctx.organization_id,
        clinician_id=clinician.id,
        start_utc=start_utc,
        end_utc=end_utc,
        tz=tz,
    ):
        raise ValidationError("Requested slot falls outside the clinician's active schedule.")

    now_utc = datetime.now(timezone.utc)
    _expire_stale_holds(
        db,
        organization_id=ctx.organization_id,
        clinician_id=clinician.id,
        now_utc=now_utc,
    )
    if _has_active_overlap(
        db,
        organization_id=ctx.organization_id,
        clinician_id=clinician.id,
        start_utc=start_utc,
        end_utc=end_utc,
        now_utc=now_utc,
    ):
        raise ConflictError("Requested slot overlaps an active or provisionally held appointment.")

    settings = get_settings()
    expires_at = now_utc + timedelta(minutes=settings.PROVISIONAL_HOLD_MINUTES)
    appt = Appointment(
        organization_id=ctx.organization_id,
        patient_id=patient.id,
        clinician_id=clinician.id,
        department=payload.department,
        start_at=start_utc,
        end_at=end_utc,
        visit_type=payload.visit_type,
        status="Provisional AI Match",
        provisional_expires_at=expires_at,
        matched_by_agent=payload.matched_by_agent,
        notes=payload.notes,
        idempotency_key=idempotency_key,
    )
    db.add(appt)
    try:
        db.flush()
    except IntegrityError as exc:
        raise ConflictError(
            "Requested appointment slot conflicted with a concurrent booking."
        ) from exc

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Provisional Appointment Hold Created",
        target_type="appointment",
        target_id=str(appt.id),
        department=appt.department,
        policy_check="Human Approval Required",
        details=f"Held slot {start_utc.isoformat()} - {end_utc.isoformat()} UTC (expires {expires_at.isoformat()}).",
        after_state={"status": appt.status, "start_at": start_utc.isoformat(), "end_at": end_utc.isoformat()},
    )
    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=201,
        response_body={"appointment_id": str(appt.id), "status": appt.status},
    )
    return to_appointment_out(appt, timezone_name=timezone_name)


def create_direct_staff_appointment(
    db: Session,
    *,
    ctx: RequestContext,
    payload: DirectAppointmentCreate,
    idempotency_key: str | None = None,
    timezone_name: str | None = None,
) -> AppointmentOut:
    """Create a confirmed appointment directly only when policy permits or an Approved gate backs it."""
    if "appointments:confirm" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: appointments:confirm")

    patient = db.scalar(
        select(Patient).where(
            Patient.organization_id == ctx.organization_id,
            Patient.id == payload.patient_id,
        )
    )
    if patient is None:
        raise NotFoundError("Patient record not found in organization.")

    org = db.scalar(select(Organization).where(Organization.id == ctx.organization_id))
    require_approval = bool((org.settings or {}).get("require_approval_bookings", True)) if org else True

    start_utc = _to_utc(payload.start_at)
    end_utc = _to_utc(payload.end_at)
    if start_utc >= end_utc:
        raise ValidationError("Appointment start_at must be strictly before end_at.")

    if require_approval and payload.approval_id is None:
        raise ForbiddenPolicyError(
            "Organization policy requires an Approved approval record before confirming a booking."
        )

    if payload.approval_id is not None:
        revalidate_approved_action(
            db,
            organization_id=ctx.organization_id,
            approval_id=payload.approval_id,
            expected_action_type="confirm_appointment",
            expected_linked_record_id=None,
            expected_draft_payload={
                "patient_id": str(payload.patient_id),
                "clinician_id": str(payload.clinician_id),
                "department": payload.department,
                "start_at": start_utc.isoformat(),
                "end_at": end_utc.isoformat(),
                "visit_type": payload.visit_type,
            },
        )

    endpoint = "POST /api/v1/appointments"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        existing = db.scalar(
            select(Appointment).where(
                Appointment.organization_id == ctx.organization_id,
                Appointment.idempotency_key == idempotency_key,
            )
        )
        if existing is None:
            raise ConflictError("Cached idempotency record missing target appointment.")
        return to_appointment_out(existing, timezone_name=timezone_name)

    clinician = db.scalar(
        select(Clinician)
        .where(
            Clinician.organization_id == ctx.organization_id,
            Clinician.id == payload.clinician_id,
            Clinician.is_active.is_(True),
        )
        .with_for_update()
    )
    if clinician is None:
        raise NotFoundError("Active clinician not found in organization.")
    if payload.department != clinician.department:
        raise ValidationError("Appointment department must match the clinician's department.")

    _, tz = _resolve_timezone(timezone_name)
    if not _matches_active_schedule(
        db,
        organization_id=ctx.organization_id,
        clinician_id=clinician.id,
        start_utc=start_utc,
        end_utc=end_utc,
        tz=tz,
    ):
        raise ValidationError("Requested slot falls outside the clinician's active schedule.")

    now_utc = datetime.now(timezone.utc)
    _expire_stale_holds(
        db,
        organization_id=ctx.organization_id,
        clinician_id=clinician.id,
        now_utc=now_utc,
    )
    if _has_active_overlap(
        db,
        organization_id=ctx.organization_id,
        clinician_id=clinician.id,
        start_utc=start_utc,
        end_utc=end_utc,
        now_utc=now_utc,
    ):
        raise ConflictError("Requested slot overlaps an active appointment.")

    appt = Appointment(
        organization_id=ctx.organization_id,
        patient_id=payload.patient_id,
        clinician_id=clinician.id,
        department=payload.department,
        start_at=start_utc,
        end_at=end_utc,
        visit_type=payload.visit_type,
        status="Confirmed",
        provisional_expires_at=None,
        matched_by_agent=False,
        approval_id=payload.approval_id,
        notes=payload.notes,
        idempotency_key=idempotency_key,
    )
    db.add(appt)
    try:
        db.flush()
    except IntegrityError as exc:
        raise ConflictError("Appointment conflicted with a concurrent booking.") from exc

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Appointment Confirmed Directly",
        target_type="appointment",
        target_id=str(appt.id),
        department=appt.department,
        policy_check="Passed",
        details=f"Confirmed appointment for {start_utc.isoformat()} UTC.",
        after_state={"status": appt.status, "approval_id": str(payload.approval_id) if payload.approval_id else None},
    )
    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=201,
        response_body={"appointment_id": str(appt.id), "status": appt.status},
    )
    return to_appointment_out(appt, timezone_name=timezone_name)


def confirm_appointment(
    db: Session,
    *,
    ctx: RequestContext,
    appointment_id: UUID,
    payload: AppointmentConfirmRequest,
    idempotency_key: str | None = None,
    timezone_name: str | None = None,
) -> AppointmentOut:
    """Confirm a provisional appointment after policy/approval revalidation and final availability recheck."""
    if "appointments:confirm" not in ctx.permissions:
        raise ForbiddenPolicyError("Missing required permission: appointments:confirm")

    endpoint = f"PATCH /api/v1/appointments/{appointment_id}/confirm"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        existing = db.scalar(
            select(Appointment).where(
                Appointment.organization_id == ctx.organization_id,
                Appointment.id == appointment_id,
            )
        )
        if existing is None:
            raise NotFoundError("Appointment not found.")
        return to_appointment_out(existing, timezone_name=timezone_name)

    appt = db.scalar(
        select(Appointment)
        .where(
            Appointment.organization_id == ctx.organization_id,
            Appointment.id == appointment_id,
        )
        .with_for_update()
    )
    if appt is None:
        raise NotFoundError("Appointment not found in organization.")

    if appt.status == "Confirmed":
        return to_appointment_out(appt, timezone_name=timezone_name)

    if appt.status in ("Cancelled", "Expired"):
        raise ConflictError(f"Cannot confirm appointment with status '{appt.status}'.")

    now_utc = datetime.now(timezone.utc)
    if (
        appt.status == "Provisional AI Match"
        and appt.provisional_expires_at is not None
        and _to_utc(appt.provisional_expires_at) <= now_utc
    ):
        before = {"status": appt.status}
        appt.status = "Expired"
        db.flush()
        record_audit_event(
            db,
            organization_id=ctx.organization_id,
            actor_id=ctx.user_id,
            actor_type=ctx.actor_type,
            actor_label=ctx.full_name,
            action="Provisional Hold Expired Before Confirmation",
            target_type="appointment",
            target_id=str(appt.id),
            department=appt.department,
            policy_check="Escalated",
            details="Provisional AI Match expired prior to confirmation; re-check availability.",
            before_state=before,
            after_state={"status": "Expired"},
        )
        raise ConflictError("Provisional appointment hold has expired; please select a new available slot.")

    org = db.scalar(select(Organization).where(Organization.id == ctx.organization_id))
    require_approval = bool((org.settings or {}).get("require_approval_bookings", True)) if org else True
    if require_approval or appt.matched_by_agent:
        if payload.approval_id is None:
            raise ForbiddenPolicyError(
                "An Approved approval_id is required to confirm this appointment."
            )
        revalidate_approved_action(
            db,
            organization_id=ctx.organization_id,
            approval_id=payload.approval_id,
            expected_action_type="confirm_appointment",
            expected_linked_record_id=appt.id,
        )

    # Lock clinician row and perform final availability recheck right before confirmation.
    db.scalar(
        select(Clinician)
        .where(
            Clinician.organization_id == ctx.organization_id,
            Clinician.id == appt.clinician_id,
        )
        .with_for_update()
    )
    _expire_stale_holds(
        db,
        organization_id=ctx.organization_id,
        clinician_id=appt.clinician_id,
        now_utc=now_utc,
    )
    if _has_active_overlap(
        db,
        organization_id=ctx.organization_id,
        clinician_id=appt.clinician_id,
        start_utc=_to_utc(appt.start_at),
        end_utc=_to_utc(appt.end_at),
        now_utc=now_utc,
        exclude_appointment_id=appt.id,
    ):
        record_audit_event(
            db,
            organization_id=ctx.organization_id,
            actor_id=ctx.user_id,
            actor_type=ctx.actor_type,
            actor_label=ctx.full_name,
            action="Appointment Confirmation Conflict Detected",
            target_type="appointment",
            target_id=str(appt.id),
            department=appt.department,
            policy_check="Escalated",
            details="Final availability recheck detected an overlapping active booking.",
            before_state={"status": appt.status},
        )
        raise ConflictError("Slot is no longer available; another active booking conflicts with this window.")

    before_state = {"status": appt.status, "approval_id": str(appt.approval_id) if appt.approval_id else None}
    appt.status = "Confirmed"
    appt.provisional_expires_at = None
    if payload.approval_id is not None:
        appt.approval_id = payload.approval_id
    if payload.notes:
        appt.notes = payload.notes

    try:
        db.flush()
    except IntegrityError as exc:
        raise ConflictError("Appointment confirmation failed due to slot overlap constraint.") from exc

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Appointment Confirmed",
        target_type="appointment",
        target_id=str(appt.id),
        department=appt.department,
        policy_check="Passed",
        details=f"Appointment confirmed for {_to_utc(appt.start_at).isoformat()} UTC.",
        before_state=before_state,
        after_state={"status": appt.status, "approval_id": str(appt.approval_id) if appt.approval_id else None},
    )
    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=200,
        response_body={"appointment_id": str(appt.id), "status": appt.status},
    )
    return to_appointment_out(appt, timezone_name=timezone_name)


def cancel_appointment(
    db: Session,
    *,
    ctx: RequestContext,
    appointment_id: UUID,
    payload: AppointmentCancelRequest,
    idempotency_key: str | None = None,
    timezone_name: str | None = None,
) -> AppointmentOut:
    if "appointments:confirm" not in ctx.permissions and "appointments:create" not in ctx.permissions:
        raise ForbiddenPolicyError("Insufficient permissions to cancel appointments.")

    endpoint = f"PATCH /api/v1/appointments/{appointment_id}/cancel"
    cached, req_hash = check_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        payload=payload.model_dump(mode="json"),
    )
    if cached is not None:
        existing = db.scalar(
            select(Appointment).where(
                Appointment.organization_id == ctx.organization_id,
                Appointment.id == appointment_id,
            )
        )
        if existing is None:
            raise NotFoundError("Appointment not found.")
        return to_appointment_out(existing, timezone_name=timezone_name)

    appt = db.scalar(
        select(Appointment)
        .where(
            Appointment.organization_id == ctx.organization_id,
            Appointment.id == appointment_id,
        )
        .with_for_update()
    )
    if appt is None:
        raise NotFoundError("Appointment not found in organization.")

    before_state = {"status": appt.status}
    if appt.status == "Cancelled":
        return to_appointment_out(appt, timezone_name=timezone_name)

    appt.status = "Cancelled"
    appt.notes = f"{appt.notes} [Cancelled: {payload.reason}]".strip()
    db.flush()

    record_audit_event(
        db,
        organization_id=ctx.organization_id,
        actor_id=ctx.user_id,
        actor_type=ctx.actor_type,
        actor_label=ctx.full_name,
        action="Appointment Cancelled",
        target_type="appointment",
        target_id=str(appt.id),
        department=appt.department,
        policy_check="Passed",
        details=f"Appointment cancelled: {payload.reason}",
        before_state=before_state,
        after_state={"status": appt.status},
    )
    store_idempotency(
        db,
        organization_id=ctx.organization_id,
        endpoint=endpoint,
        idempotency_key=idempotency_key,
        request_sha256=req_hash,
        status_code=200,
        response_body={"appointment_id": str(appt.id), "status": appt.status},
    )
    return to_appointment_out(appt, timezone_name=timezone_name)
