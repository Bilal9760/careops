from datetime import date, datetime, timedelta, timezone
from uuid import UUID

from langchain_core.runnables import RunnableConfig
from sqlalchemy import func, select

from app.agents.nodes.common import (
    build_request_context_from_state,
    get_existing_step,
    node_db_session,
    record_step_idempotent,
)
from app.agents.orchestrator.state import CareOpsGraphState
from app.core.errors import CareOpsError
from app.models.operations import Appointment, Patient
from app.modules.appointments.service import create_provisional_hold, find_available_slots
from app.schemas.appointments import ProvisionalHoldCreate


def appointment_node(
    state: CareOpsGraphState,
    config: RunnableConfig | None = None,
) -> CareOpsGraphState:
    """Agent 3: Check deterministic clinician availability and place an expiring provisional hold."""
    run_id = UUID(state["workflow_run_id"])
    org_id = UUID(state["organization_id"])

    with node_db_session(state, config) as db:
        existing_step = get_existing_step(
            db, workflow_run_id=run_id, step_key="appointment"
        )
        if existing_step is not None and state.get("appointment_result"):
            return {}

        enquiry_result = state.get("enquiry_result") or {}
        if enquiry_result.get("is_clinical_escalation"):
            appt_result = {
                "skipped_due_to_clinical_escalation": True,
                "no_availability": False,
                "provisional_appointment_id": None,
            }
            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="appointment",
                step_order=3,
                title="Appointment Slot Matching (Paused for Clinical Escalation)",
                agent_code="appointment",
                agent_name="Appointment Agent",
                status="Completed",
                summary="Skipped automated slot matching because the enquiry was escalated for clinical triage.",
                output_payload=appt_result,
            )
            return {"appointment_result": appt_result}

        ctx = build_request_context_from_state(state)
        doc_result = state.get("documentation_result") or {}
        plan = state.get("execution_plan") or {}
        department = (
            doc_result.get("derived_department")
            or state.get("department")
            or str(plan.get("target_department", "Cardiology"))
        )
        visit_type = str(plan.get("visit_type") or "Outpatient Consultation")

        # Resolve patient_id inside organization
        patient_id_str = state.get("patient_id")
        patient = None
        if patient_id_str:
            patient = db.scalar(
                select(Patient).where(
                    Patient.organization_id == org_id,
                    Patient.id == UUID(patient_id_str),
                )
            )
        if patient is None and not patient_id_str:
            # Never attach a booking to an arbitrary first patient. Resolve
            # only a unique, organization-scoped name match from the explicit
            # request, document extraction, or enquiry record. If there is no
            # unique match, fail closed and leave the workflow for staff review.
            candidate_name = (
                state.get("patient_name")
                or (state.get("documentation_result") or {}).get("derived_patient_name")
                or enquiry_result.get("patient_name")
            )
            if candidate_name:
                normalized_name = " ".join(str(candidate_name).strip().split())
                if normalized_name.lower().endswith("(synthetic)"):
                    normalized_name = normalized_name[: -len("(synthetic)")].rstrip()
                name_candidates = {
                    normalized_name.casefold(),
                    f"{normalized_name} (synthetic)".casefold(),
                }
                matches = list(
                    db.scalars(
                        select(Patient).where(
                            Patient.organization_id == org_id,
                            func.lower(Patient.full_name).in_(name_candidates),
                        )
                    ).all()
                )
                if len(matches) == 1:
                    patient = matches[0]

        if patient is None:
            appt_result = {
                "no_availability": True,
                "conflict_reason": "No unique synthetic patient record matched the workflow details.",
                "provisional_appointment_id": None,
            }
            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="appointment",
                step_order=3,
                title="Check Deterministic Clinician Availability",
                agent_code="appointment",
                agent_name="Appointment Agent",
                status="Completed",
                summary="No patient record resolved for provisional booking.",
                output_payload=appt_result,
            )
            return {"appointment_result": appt_result}

        # Idempotent check in case step re-runs after hold creation
        hold_idem_key = f"wf:{run_id}:provisional_hold"
        existing_hold = db.scalar(
            select(Appointment).where(
                Appointment.organization_id == org_id,
                Appointment.idempotency_key == hold_idem_key,
            )
        )
        if existing_hold is not None:
            appt_result = {
                "available_slots_count": 1,
                "provisional_appointment_id": str(existing_hold.id),
                "clinician_id": str(existing_hold.clinician_id),
                "department": existing_hold.department,
                "start_at_utc": existing_hold.start_at.isoformat(),
                "end_at_utc": existing_hold.end_at.isoformat(),
                "provisional_expires_at": (
                    existing_hold.provisional_expires_at.isoformat()
                    if existing_hold.provisional_expires_at
                    else None
                ),
                "status": existing_hold.status,
                "no_availability": False,
            }
            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="appointment",
                step_order=3,
                title="Match Available Slot & Place Provisional Hold",
                agent_code="appointment",
                agent_name="Appointment Agent",
                status="Completed",
                summary="Reused existing idempotent provisional appointment hold.",
                output_payload=appt_result,
            )
            return {"appointment_result": appt_result, "patient_id": str(patient.id)}

        preferred_str = state.get("preferred_date")
        if preferred_str:
            search_dates = [date.fromisoformat(preferred_str)]
        else:
            today = datetime.now(timezone.utc).date()
            search_dates = [today + timedelta(days=offset) for offset in range(1, 6)]

        slots = []
        for search_day in search_dates:
            slots = find_available_slots(
                db,
                ctx=ctx,
                department=department,
                target_date=search_day,
            )
            if slots:
                break

        if not slots:
            appt_result = {
                "available_slots_count": 0,
                "no_availability": True,
                "conflict_reason": f"No open {department} slots found in deterministic schedule.",
                "provisional_appointment_id": None,
            }
            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="appointment",
                step_order=3,
                title="Check Deterministic Clinician Availability",
                agent_code="appointment",
                agent_name="Appointment Agent",
                status="Completed",
                summary=appt_result["conflict_reason"],
                output_payload=appt_result,
            )
            return {"appointment_result": appt_result, "patient_id": str(patient.id)}

        chosen = slots[0]
        try:
            hold = create_provisional_hold(
                db,
                ctx=ctx,
                payload=ProvisionalHoldCreate(
                    patient_id=patient.id,
                    clinician_id=chosen.clinician_id,
                    department=chosen.department,
                    start_at=chosen.start_at_utc,
                    end_at=chosen.end_at_utc,
                    visit_type=visit_type,
                    matched_by_agent=True,
                    notes=f"Provisional hold created by Appointment Agent for workflow {run_id}.",
                ),
                idempotency_key=hold_idem_key,
            )
        except CareOpsError as exc:
            appt_result = {
                "available_slots_count": len(slots),
                "no_availability": True,
                "conflict_reason": exc.message,
                "provisional_appointment_id": None,
            }
            record_step_idempotent(
                db,
                organization_id=org_id,
                workflow_run_id=run_id,
                step_key="appointment",
                step_order=3,
                title="Check Deterministic Clinician Availability",
                agent_code="appointment",
                agent_name="Appointment Agent",
                status="Completed",
                summary=f"Could not place provisional hold: {exc.message}",
                output_payload=appt_result,
            )
            return {"appointment_result": appt_result, "patient_id": str(patient.id)}

        appt_result = {
            "available_slots_count": len(slots),
            "provisional_appointment_id": str(hold.id),
            "clinician_id": str(hold.clinician_id),
            "clinician_name": chosen.clinician_name,
            "department": hold.department,
            "start_at_utc": hold.start_at.isoformat(),
            "end_at_utc": hold.end_at.isoformat(),
            "local_time_range": chosen.local_time_range,
            "provisional_expires_at": (
                hold.provisional_expires_at.isoformat() if hold.provisional_expires_at else None
            ),
            "status": hold.status,
            "no_availability": False,
        }
        summary = (
            f"Matched {chosen.clinician_name} ({hold.department}) at "
            f"{chosen.local_date} {chosen.local_time_range} {chosen.local_timezone}; "
            f"placed 15-min provisional hold (awaiting approval)."
        )
        record_step_idempotent(
            db,
            organization_id=org_id,
            workflow_run_id=run_id,
            step_key="appointment",
            step_order=3,
            title="Match Available Slot & Place Provisional Hold",
            agent_code="appointment",
            agent_name="Appointment Agent",
            status="Completed",
            summary=summary,
            output_payload=appt_result,
        )
        return {"appointment_result": appt_result, "patient_id": str(patient.id)}
